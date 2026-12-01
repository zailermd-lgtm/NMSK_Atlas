#!/usr/bin/env python3
"""Q407 (owner 2026-11-30: "keep the fibre direction") -- muscle / tendon echo texture follows the fibres; anisotropy.

    python3 scripts/anatomy/q407/verify_fibres_q407.py PAGE_DIR [--shots DIR]

  1  probe turned 90 deg: along the fibres (long axis) the bright perimysial marks run on as lines, across them (short axis) they are
     dots -- Q383's line-persistence measure (image_metrics_q383): long >= 0.18 and >= short + 0.10 (rectus femoris, biceps, FDS)
  2  the striations run in the FIBRE direction at the probe, not along the mesh: the dominant texture orientation in the long-axis image
     (structure tensor of the dB image inside the muscle, >= 2.5 mm from its boundaries, each beam line's median removed) is within 12 deg (speckle off: its grain is elongated laterally) of the page's own local fibre
     direction (NMSKUltrasound.fibreAt: architecture row, pennation, bundles) projected into the image plane (gastrocnemius, rectus
     femoris, biceps; a muscle without an architecture row is reported as rule-based: the mesh long axis)
  3  anisotropy, tendon (crass1988: isoechoic with muscle at 2-7 deg off perpendicular, hypoechoic beyond): Achilles long axis rocked
     -24..+24 deg in the image plane (deviation from square read from the frame and the tendon's axis): at the most square tilt the
     tendon is within 3 dB of its brightest, and 7 deg or more less square it is >= 10 dB darker on (power) mean and
     >= 8 dB at every tilt (beyond ~15 deg the auto-gain lifts a frame that the dark tendon fills)
  4  anisotropy, muscle (crass1988: muscle echogenicity unchanged with angle; ours a mild rule): the same rock over the rectus femoris
     long axis changes its mean echo by <= 6 dB
Prints Q407_FIBRE_OK / Q407_FIBRE_FAIL."""
from __future__ import annotations

import argparse
import base64
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "q383"))
import scan_q407 as SQ  # noqa: E402
import image_metrics_q383 as M  # noqa: E402
from common_q383 import U, Checks, open_page  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402


def rasters(r):
    Wo, Ho, W, H = r["Wo"], r["Ho"], r["W"], r["H"]; pl = r["plan"]
    db = np.frombuffer(base64.b64decode(r["db"]), dtype=np.float32).reshape(Ho, Wo)
    lab = np.frombuffer(base64.b64decode(r["lab"]), dtype=np.uint8).reshape(H, W)
    sid = np.frombuffer(base64.b64decode(r["sid"]), dtype=np.uint16).reshape(H, W)
    L, S = M.frame(db, lab, sid, pl)
    return db, lab, sid, L, S


def smooth(a, r):
    return M._box(M._box(a, r), r)


def orientation(db, mask, px):
    """coherence-weighted dominant LINE angle (deg, image x = probe u, y = depth) of the texture inside mask"""
    g = np.where(db > -150, db, -60.0).astype(float)
    # beam-line (column) offsets are not texture: remove each column's median inside the mask before the gradient
    med = np.array([np.median(g[mask[:, x], x]) if mask[:, x].any() else 0.0 for x in range(g.shape[1])])
    g = g - med[None, :]
    g = smooth(g, max(1, int(round(0.15 / px))))
    gy, gx = np.gradient(g)
    r = max(2, int(round(0.5 / px)))
    Jxx, Jyy, Jxy = smooth(gx * gx, r), smooth(gy * gy, r), smooth(gx * gy, r)
    m = mask
    # doubled-angle mean of the gradient direction, weighted by the tensor energy
    c, s = (Jxx - Jyy)[m].sum(), (2 * Jxy)[m].sum()
    coh = math.hypot(c, s) / max(1e-9, (Jxx + Jyy)[m].sum())
    th_grad = 0.5 * math.degrees(math.atan2(s, c))
    return (th_grad + 90 + 90) % 180 - 90, coh


def fold(a):
    return (a + 90) % 180 - 90


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("build_dir"); ap.add_argument("--shots", default=None)
    a = ap.parse_args(); d = Path(a.build_dir).resolve(); shots = Path(a.shots) if a.shots else None
    if shots: shots.mkdir(parents=True, exist_ok=True)
    check = Checks(); errs: list[str] = []; T = f"[{d.name}]"
    print(f"=== Q407 fibres: {d.name} ===")
    with sync_playwright() as pl:
        srv, b, pg = open_page(pl, d, 1400, 900, errs)
        try:
            pg.evaluate(f"() => {U}.ready()"); pg.evaluate(SQ.VIEWS_JS)
            cap = lambda nm, ex=None: pg.evaluate("async ([nm, ex]) => await window.Q407V.capture(nm, ex)", [nm, ex])
            # 1 long vs short
            for mus in ("rf", "biceps", "forearm_fds"):
                lp = {}
                for ax in ("long", "trans"):
                    r = cap(f"{mus}_{ax}")
                    if not r or r.get("err"): lp[ax] = None; continue
                    db, lab, sid, L, S = rasters(r)
                    m = M.measure(db, lab, sid, r["plan"], r["keys"])
                    lp[ax] = m.get("line_persistence")
                    if shots: Image.frombytes("L", (r["Wo"], r["Ho"]), base64.b64decode(r["gray"])).save(shots / f"q407_fib_{d.name}_{mus}_{ax}.png")
                if lp.get("long") is None or lp.get("trans") is None:
                    check(f"{T} {mus}: 1 both axes measured ({lp})", False); continue
                check(f"{T} {mus}: 1 probe turned 90 deg -- along the fibres lines persist {lp['long']:.2f}, across them {lp['trans']:.2f} (long >= 0.18 and >= short + 0.10)",
                      lp["long"] >= 0.18 and lp["long"] >= lp["trans"] + 0.10)
            # 2 striation angle = local fibre direction
            for nm in ("gastroc_long", "rf_long", "biceps_long"):
                r = cap(nm, {"speckle": False})                                  # the speckle grain is itself elongated across the beam: off for the orientation measure
                if not r or r.get("err"): check(f"{T} {nm}: 2 seated", False); continue
                db, lab, sid, L, S = rasters(r); pl_ = r["plan"]; px = pl_["px"]; tgt = r["target"]
                mask = (S == tgt)
                mask = M.interior(mask, max(2, int(round(2.5 / px)))) & (np.arange(db.shape[0])[:, None] * px > 3)
                if mask.sum() < 200: check(f"{T} {nm}: 2 enough muscle interior ({int(mask.sum())} px)", False); continue
                ys, xs = np.nonzero(mask); pick = np.linspace(0, len(ys) - 1, 60).astype(int)
                O, u, bb = np.array(r["O"]), np.array(r["u"]), np.array(r["b"])
                pts = [list(O + u * (pl_["xo0"] + (xs[i] + 0.5) * px) + bb * (pl_["yo0"] + (ys[i] + 0.5) * px)) for i in pick]
                fa = pg.evaluate("([sid, pts]) => pts.map(p => window.NMSKUltrasound.fibreAt(sid, p))", [tgt, pts])
                info = pg.evaluate("(sid) => window.NMSKUltrasound.archInfo(sid).label", tgt)
                if not fa or fa[0] is None:
                    exp = None; src = "rule-based: mesh long axis (no architecture row)"
                    A = pg.evaluate("(sid) => window.NMSKUltrasoundLib.pcaAxis(window.NMSKUltrasound.geo().pos, window.NMSKUltrasound.geo().vStart[sid], window.NMSKUltrasound.geo().vStart[sid + 1]).a", tgt)
                    vecs = [np.array(A)] * len(pick)
                else:
                    src = "architecture row"; vecs = [np.array(q["f"]) for q in fa]
                ang = np.array([math.degrees(math.atan2(np.dot(v, bb), np.dot(v, u))) for v in vecs])
                c2, s2 = np.cos(np.radians(2 * ang)).mean(), np.sin(np.radians(2 * ang)).mean(); exp = fold(0.5 * math.degrees(math.atan2(s2, c2)))
                got, coh = orientation(db, mask, px)
                diff = abs(fold(got - exp))
                check(f"{T} {nm}: 2 striations at {got:+.1f} deg in the image, local fibre direction {exp:+.1f} deg ({src}; coherence {coh:.2f}) -> |diff| {diff:.1f} <= 12 [{info.strip(' |')[:90]}]", diff <= 12)
            # 3 / 4 anisotropy rock: in-plane tilt; the deviation of the beam from square to the fibre axis is read from the frame itself
            for nm, cls, kind, rng in (("achilles_long", "tendon_ligament", "tendon", range(-24, 25, 3)), ("rf_long", "muscle", "muscle", range(-12, 13, 3))):
                vals = []
                for tl in rng:
                    r = cap(nm, {"spec": {"tilt": abs(tl), "dir": 0 if tl >= 0 else 180}, "speckle": False})
                    if not r or r.get("err"): continue
                    db, lab, sid, L, S = rasters(r); px = r["plan"]["px"]
                    K = np.array(r["keys"] + [""] * (256 - len(r["keys"])), dtype=object)[L]
                    msk = M.interior((S == r["target"]) & (K == cls), max(1, int(round(0.4 / px))))
                    A = pg.evaluate("(sid) => { const g = window.NMSKUltrasound.geo(); return window.NMSKUltrasoundLib.pcaAxis(g.pos, g.vStart[sid], g.vStart[sid + 1]).a; }", r["target"])
                    dev = math.degrees(math.asin(min(1.0, abs(float(np.dot(np.array(r["b"]), np.array(A)))))))
                    I = np.where(db > -150, 10.0 ** (db / 10.0), 0.0)
                    if msk.sum() > 30: vals.append((tl, dev, M.mean_db(I[msk])))
                if len(vals) < 6: check(f"{T} {nm}: {3 if kind == 'tendon' else 4} rock measured ({len(vals)} tilts)", False); continue
                tv = np.array(vals); txt = " ".join(f"{int(t):+d}/{d:.0f}°:{v:.0f}" for t, d, v in tv)
                if kind == "tendon":
                    best = tv[np.argmin(tv[:, 1])]; far = tv[tv[:, 1] >= best[1] + 7]
                    check(f"{T} {nm}: 3 tendon rock [tilt/deviation from square: dB] {txt}: at the most square tilt ({int(best[0]):+d}, {best[1]:.1f}°) within 3 dB of the brightest, "
                          f">= 7° less square: mean <= that - 10 dB, every one <= that - 8 dB ({len(far)} tilts)", best[2] >= tv[:, 2].max() - 3 and len(far) >= 2 and M.mean_db(10 ** (far[:, 2] / 10)) <= best[2] - 10 and far[:, 2].max() <= best[2] - 8)
                else:
                    check(f"{T} {nm}: 4 muscle rock [{txt}] dB: range {tv[:, 2].max() - tv[:, 2].min():.1f} dB (<= 6)", tv[:, 2].max() - tv[:, 2].min() <= 6)
        finally:
            b.close(); srv.terminate()
    check(f"no page error ({errs[:2]})", not errs)
    print(f"{check.n - len(check.errs)} OK, {len(check.errs)} FAIL")
    print("Q407_FIBRE_OK" if not check.errs else "Q407_FIBRE_FAIL")
    return 0 if not check.errs else 1


if __name__ == "__main__":
    sys.exit(main())
