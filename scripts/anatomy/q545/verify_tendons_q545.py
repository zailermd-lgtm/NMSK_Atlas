#!/usr/bin/env python3
"""Q545: tendons are drawn white and opaque -- measured on the drawn pixels of the real page (headless Chromium, 1100x800).

For every muscle the Q545 rules paint, a few the source painted, and every tendon, aponeurosis, raphe and tendinous arch with a mesh of
its own: that structure alone is left drawn, the camera is aimed at its white part, and up to 12 points of it are read twice, over a
black and over a magenta backdrop. The backdrop showing through gives the opacity; the colour share (r, g, b of the sum) says whether
the pixel is the tendon colour or the muscle red. A point counts only when a ray from the eye meets nothing of the mesh before it and the
surface is not seen edge-on or within 1.5 pixels of the outline.

A  every sampled structure: at least 90 % of its points are nearer to the tendon colour than to the muscle red, opacity >= 0.98
B  the belly of a partly painted muscle is still red
C  opacity at load, unchanged settings: every tendon-type structure drawn at load is at 1.0 (engine's own value, __q464.alpha)
D  the painted share of the surface agrees between right and left within 0.03, for every painted muscle
   (the page's own left and right meshes of a few muscles, such as extensor digitorum longus, differ in surface by up to 10 %)
E  the card of each rule-painted muscle names its rule, value and source
F  no page errors

    flock LOCK python3 scripts/anatomy/q545/verify_tendons_q545.py PAGE_DIR... [--only ID,ID] [--json OUT]
Ends with Q545_TENDONS_OK or Q545_TENDONS_FAIL."""
from __future__ import annotations

import argparse
import base64
import io
import json
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q319"))
sys.path.insert(0, str(REPO / "scripts/anatomy/q545"))
import tendon_rules_q545 as R  # noqa: E402
import verify_search_q319 as V  # noqa: E402

SOURCE = ["gastrocnemius_r", "biceps_brachii_r", "flexor_digitorum_superficialis_r", "sternocleidomastoid_r", "tibialis_posterior_r"]
OWN = re.compile(r"tendon(?!_sheath)|aponeuros|raphe|tendinous_(arch|ring)|arcus_tendineus|linea_alba|iliotibial|levator_ani_[lr]$|inguinal_ligament|cruciate|patellar_lig|nuchal")
NOT = re.compile(r"sheath|bursa|_n_|nerve|artery|vein|node|branch")
BG = """(() => { for (const C of [window.WebGLRenderingContext, window.WebGL2RenderingContext]) { if (!C) continue; const f = C.prototype.clearColor;
  C.prototype.clearColor = function(r, g, b, a){ const o = window.__bg545; return o && a === 1 ? f.call(this, o[0], o[1], o[2], 1) : f.call(this, r, g, b, a); }; } })();"""
BAD: list[str] = []


def check(label, cond):
    print(("  OK   " if cond else "  FAIL ") + label)
    if not cond:
        BAD.append(label)


def clear_view(eye, pts, tri):
    """for each point: nothing of the mesh lies between the eye and it, and it is at least about 1.5 pixels inside the drawn outline"""
    a, e1, e2 = tri[:, 0], tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]

    def hits(d):
        h = np.cross(d, e2); det = (e1 * h).sum(1); ok = np.abs(det) > 1e-9; f = np.where(ok, 1 / np.where(ok, det, 1), 0)
        s = eye - a; u = f * (s * h).sum(1); q = np.cross(s, e1); v = f * (q @ d); t = f * (e2 * q).sum(1)
        return t[ok & (u > -1e-6) & (v > -1e-6) & (u + v < 1 + 1e-6) & (t > 1)]

    out = []
    for p in pts:
        d = p - eye; L = np.linalg.norm(d); d = d / L
        r = np.cross(d, [0.0, 1.0, 0.0]); r /= np.linalg.norm(r); w = np.cross(r, d); px = 1.5 * 2 * np.tan(0.425) / 800
        t = hits(d)
        out.append(not (t < L - max(0.15, 2e-4 * L)).any() and all(len(hits(d + o)) for o in (px * r, -px * r, px * w, -px * w)))
    return np.array(out, bool)


def shot(pg, bg):
    pg.evaluate("b => { window.__bg545 = b; __q339.api().redraw(); }", bg)
    pg.wait_for_timeout(120)
    pg.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => r(1))))")
    return np.asarray(Image.open(io.BytesIO(pg.screenshot())).convert("RGB")).astype(float)


def read(pg, page, i, bits, want):
    """{'n', 'white' share, 'alpha' min, 'rgb'} at visible points inside the flagged (want = 1) or unflagged (0) triangles"""
    P, F = page.V(i), page.F(i)
    f = bits[F]
    T = F[(f == want).all(1)]
    if not len(T):
        return None
    tri = P[F]; c = P[T].mean(1); ar = np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1)
    rng = np.random.default_rng(545)
    mid = c[np.linalg.norm(c - np.median(c, axis=0), axis=1).argmin()]      # a long thin tendon is read around its middle, near enough to be several pixels wide
    near = np.linalg.norm(c - mid, axis=1) < 45
    pr = ar * near + 1e-9 * near
    pick = rng.choice(len(c), min(80, int(near.sum())), replace=False, p=pr / pr.sum())
    nrm = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])[pick]; nrm /= np.linalg.norm(nrm, axis=1)[:, None] + 1e-12; c = c[pick]
    mid = (c.min(0) + c.max(0)) / 2; dist = max(float(np.ptp(c, axis=0).max()) * 2, 45)
    best = None
    for k in range(4):
        pg.evaluate("([p, d, s]) => { const a = __q339.api(); if (s) a.orbit(s); a.focus(p, d); }", [mid.tolist(), dist, np.pi / 2 if k else 0])
        A = shot(pg, [0, 0, 0])
        v = pg.evaluate("ps => { const a = __q339.api(); return {eye:a.view().eye, s:ps.map(p => a.toScreen(p))}; }", c.tolist())
        s = np.array([q if q else [-9, -9] for q in v["s"]])
        look = c - np.array(v["eye"]); look /= np.linalg.norm(look, axis=1)[:, None]
        ok = (np.abs((look * nrm).sum(1)) > 0.3) & clear_view(np.array(v["eye"]), c, tri) & (s[:, 0] > 2) & (s[:, 0] < A.shape[1] - 3) & (s[:, 1] > 2) & (s[:, 1] < A.shape[0] - 3)
        if best is None or ok.sum() > best[0].sum():
            best = (ok, s, k)
        if ok.sum() >= 12:
            break
    ok, s, k = best
    if ok.sum() < 1:
        return {"n": 0}
    if k != 3 and ok.sum() < 12:
        for _ in range(k + 1):
            pg.evaluate("s => __q339.api().orbit(s)", np.pi / 2)
        A = shot(pg, [0, 0, 0])
    B = shot(pg, [1, 0, 1])
    q = np.round(s[ok][:12]).astype(int)
    a, b = A[q[:, 1], q[:, 0]], B[q[:, 1], q[:, 0]]
    alpha = 1 - np.abs(b - a)[:, [0, 2]].max(1) / 255
    lit = a.sum(1) > 45
    ch = a / np.maximum(a.sum(1), 1)[:, None]
    white = np.linalg.norm(ch - WHITE, axis=1) < np.linalg.norm(ch - RED, axis=1)
    gone = alpha < 0.01      # pure backdrop: the point fell beside the drawn edge; at most 1 in 10 may
    al = 0.0 if gone.sum() > 0.1 * len(gone) else float(alpha[~gone].min())
    return {"n": int(lit.sum()), "white": round(float(white[lit].mean()), 2) if lit.any() else 0.0, "alpha": round(al, 3), "beside": int(gone.sum()), "rgb": np.round(a[lit].mean(0) if lit.any() else [0, 0, 0]).astype(int).tolist()}


WHITE, RED = (np.array(x, float) / sum(x) for x in ((0xec, 0xe6, 0xd6), (0xb2, 0x48, 0x3d)))


def one(pl, d, only, rep):
    key = "base_f" if "base_female" in d.name else "base_m"
    print(f"== {d}")
    page = R.Page(d); V.ERRS.clear()
    html = (d / "index.html").read_text(encoding="utf-8")
    block = json.loads(re.search(r'id="nmsk-tendons">(.*?)</script>', html, re.S).group(1))
    rules = json.loads(R.OUT.read_text(encoding="utf-8"))["pages"][key]
    unpack = lambda m: np.unpackbits(np.frombuffer(base64.b64decode(m[1]), np.uint8), bitorder="little")[:m[0]]
    srv, port = V.serve(d)
    b = pl.chromium.launch(args=V.ARGS, executable_path="/opt/pw-browsers/chromium")
    pg = b.new_page(viewport={"width": 1100, "height": 800})
    pg.on("pageerror", lambda e: V.ERRS.append("page error: " + str(e))); pg.route("**/*", V.route); pg.add_init_script(BG)
    pg.goto(f"http://127.0.0.1:{port}/index.html", wait_until="load", timeout=90000)
    pg.wait_for_function("window.__q339 && window.__q508E && window.__q464 && window.NMSKSelectCtl", timeout=180000)
    try:
        pg.wait_for_selector('.mw-tile[data-mode="anat"]', timeout=120000); pg.click('.mw-tile[data-mode="anat"]'); pg.wait_for_timeout(3000)
    except Exception:
        pass
    cat = {r["id"]: r["cat"] for r in pg.evaluate("() => __q339.api().list().map(r => ({id:r.id, cat:r.cat}))")}
    own = sorted(i for i in cat if i in page.m and OWN.search(i) and not NOT.search(i) and cat[i] not in ("nerve", "vessel", "bursa", "lymph", "cns") and (cat[i] != "muscle" or "raphe" in i or "ring" in i))
    # C
    ten = sorted(set(own) | set(block["m"]) | {i for i in cat if cat[i] in ("joint", "insertion")})
    al = pg.evaluate("ids => ids.map(i => { const a = __q464.alpha(i); return [i, a && a.a, a && a.why]; })", ten)
    low = [x for x in al if x[2] not in ("hidden", None) and not x[1] >= 0.999]
    check(f"C {len(al)} tendon-type structures (own meshes, painted muscles, all ligaments): {sum(x[2] == 'hidden' for x in al)} hidden at load, none drawn see-through {low[:5]}", not low)
    # D
    def share(i, m):
        P, F = page.V(i), page.F(i); ar = np.linalg.norm(np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]), axis=1)
        return float((unpack(m)[F].mean(1) * ar).sum() / ar.sum())
    fr = {i: share(i, m) for i, m in block["m"].items()}
    odd = [(i, round(v, 3), round(fr.get(i[:-2] + "_l", -1), 3)) for i, v in fr.items() if i.endswith("_r") and abs(v - fr.get(i[:-2] + "_l", -1)) > 0.03]
    check(f"D right = left: {len(fr)} painted meshes, pairs apart by more than 0.03: {odd}", not odd)
    pg.add_style_tag(content="body *{visibility:hidden!important} [data-zz545]{visibility:visible!important}")
    pg.evaluate("() => { const a = __q339.api(); a.canvas.setAttribute('data-zz545', '1'); __q508E.setHidden(a.list().map(r => r.id), true); }")
    out = {}
    todo = [i for i in sorted(rules) if i in cat] + [i for i in SOURCE if i in cat] + [i for i in own if i not in rules]
    if only:
        todo = [i for i in todo if i in only]
    for i in todo:
        m = block["m"].get(i) or rules.get(i)
        whole = m is None
        bits = np.ones(page.m[i]["vc"], np.uint8) if whole else unpack(m)
        pg.evaluate("([i, h]) => __q508E.setHidden([i], h)", [i, False])
        r = read(pg, page, i, bits, 1)
        q = read(pg, page, i, bits, 0) if not whole and bits.mean() < 0.95 else None
        pg.evaluate("([i, h]) => __q508E.setHidden([i], h)", [i, True])
        out[i] = {"tendon": r, "belly": q}
        check(f"A {i}: tendon {r}", bool(r and r["n"] >= 3 and r["white"] >= 0.9 and r["alpha"] >= 0.98))
        if q and q["n"] >= 3:
            check(f"B {i}: belly {q}", q["white"] <= 0.34 and q["alpha"] >= 0.98)
    # E
    names = sorted({R.base(i) for i in rules})
    miss = []
    for n in names:
        i = next(x for x in (n + "_r", n) if x in cat)
        t = pg.evaluate("i => window.NMSKTendonNote ? NMSKTendonNote.cardHtml(i) : ''", i)
        if not ('data-td="rule"' in t or 'data-td="whole"' in t) or " — " not in t:
            miss.append(n)
    check(f"E the card names rule, value and source for {len(names) - len(miss)} of {len(names)} (missing: {miss[:4]})", not miss)
    pg.evaluate("() => { __q508E.setHidden(['piriformis_r'], false); __q508E.select('piriformis_r'); }"); pg.wait_for_timeout(600)
    t = pg.evaluate("() => { const e = document.querySelector('#info .td-card, .td-card'); return e ? e.textContent : ''; }")
    check(f"E on the open card: {t[:140]!r}", "rule-based" in t and "22.8" in t)
    check(f"F page errors: {V.ERRS[:2]}", not V.ERRS)
    b.close(); srv.terminate()
    rep[key] = out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dirs", nargs="+", type=Path); ap.add_argument("--only", default=""); ap.add_argument("--json", type=Path)
    a = ap.parse_args(); rep = {}
    with sync_playwright() as pl:
        for d in a.dirs:
            one(pl, d.resolve(), set(filter(None, a.only.split(","))), rep)
    if a.json:
        a.json.write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print(f"Q545_TENDONS_{'FAIL ' + str(len(BAD)) if BAD else 'OK'}")
    return 1 if BAD else 0


if __name__ == "__main__":
    raise SystemExit(main())
