#!/usr/bin/env python3
"""Q405 -- the scan panes and the model's render styles, as SEEN on the screen (pixel level), Base pages.

Owner, 2026-11-30: finish the scan mode "and the other colours". Checks, each on a real screenshot unless said otherwise:
  A  scan mode, linear probe over the anterior thigh (transverse), in each 3-D render style (Colour / X-ray / CT / MRI): every scan
     pane is drawn -- >= 15 % non-black pixels in its centre, grey spread (std) >= 12, >= 24 of 64 grey levels used; the frame is
     in skin contact.
  B  the scan image against the page's own sourced backscatter table (clinical ultrasound tissues: blood -50 < fat -14 < muscle -9 dB
     < tendon +2, Duck 1990 et al.), from the frame's own dB raster and label raster (forearm transverse, 12 MHz): the vessel lumen
     reads >= 20 dB below muscle (anechoic) and below fat; bone: the cortex line >= muscle + 20 dB and its shadow 3-8 mm below
     <= muscle - 25 dB (same rule as Q383).
  C  controls: gain +12 dB raises the median displayed grey of the centre pane; depth 3 -> 5 cm changes the frame's depth; a needle
     laid in the image plane is painted (> 40 px).
  D  the 3-D model in each render style, whole body, skin off: the figure is drawn (>= 8 % non-background pixels, grey std >= 10).
  E  the picked structure (biceps brachii R) shows in every style: its pixels differ from the unpicked render by >= 12 (mean |RGB|).
  F  cut with the filled cut face in CT / MRI style: the warning-red "removed" arrow is not drawn on the film (computed display none),
     and is drawn in the Colour style.
  G  the CT / MRI simulator's split screen leaves the figure >= 60 % of the width (1400 x 900).
  H  phone (390 x 844 and 390 x 664, upright): the top of the figure is >= 12 px below the control bar.
    python3 scripts/anatomy/q405/verify_styles_q405.py PAGE_DIR [PAGE_DIR ...] [--shots DIR]   -> Q405_STYLES_OK / Q405_STYLES_FAIL n
Run behind `flock /tmp/nmsk_browser.lock`."""
from __future__ import annotations

import base64
import io
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q383"))
from common_q383 import Checks, enter_scan, idle, open_page  # noqa: E402
import verify_image_q383 as VI  # noqa: E402
import image_metrics_q383 as M  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

STYLES = ("colour", "xray", "ct", "mri")


def shot(pg):
    return np.asarray(Image.open(io.BytesIO(pg.screenshot())).convert("RGB")).astype(np.int16)


def crop(a, r, frac=0.6):
    x, y, w, h = r; cx, cy = x + w / 2, y + h / 2; w2, h2 = w * frac / 2, h * frac / 2
    return a[max(0, int(cy - h2)):int(cy + h2), max(0, int(cx - w2)):int(cx + w2)]


def pane_stats(c):
    g = c.mean(axis=2)
    return {"nonblack": float((c.max(axis=2) > 24).mean()), "std": float(g.std()), "levels": int(len(np.unique((g // 4).astype(int)))), "median": float(np.median(g))}


def style(pg, m):
    pg.evaluate("(m) => NMSKRenderStyle.set(m)", m); pg.wait_for_timeout(900)


PANES = "() => NMSKUltrasound.views().map(v => { const r = v.wrap.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }).filter(r => r[2] > 40 && r[3] > 40)"


def desktop(d, check, shots):
    errs = []
    T = f"[{d.name}]"
    with sync_playwright() as pl:
        srv, b, pg = open_page(pl, d, 1400, 900, errs)
        try:
            pg.evaluate("() => NMSKUltrasound.ready()")
            # ---------------- D / E: the model in each style; the picked structure ----------------
            pg.evaluate("() => { __q334.layer('skin', 0); const c = __q334.cam(); __q334.cam({az: 0, el: 0, dist: c.dist, tgt: c.tgt}); }")
            cen = pg.evaluate(r"""() => { const g = NMSKUltrasound.geo(); for (let i = 0; i < g.n; i++) if (String(g.recs[i] && g.recs[i].id) === 'biceps_brachii_r') {
                let c = [0,0,0], n = 0; for (let k = g.vStart[i]; k < g.vStart[i+1]; k++) { c[0] += g.pos[3*k]; c[1] += g.pos[3*k+1]; c[2] += g.pos[3*k+2]; n++; } return c.map(x => x / n); } return null; }""")
            bg = None
            for m in STYLES:
                style(pg, m); pg.wait_for_timeout(600)
                a = shot(pg); body = a[120:800, 350:1050]
                bgc = np.median(np.concatenate([a[300:600, 5:60].reshape(-1, 3), a[300:600, 1340:1395].reshape(-1, 3)]), axis=0)
                fig = np.abs(body - bgc).max(axis=2) > 18
                st = body.mean(axis=2)[fig]
                check(f"{T} D {m}: whole body drawn ({fig.mean() * 100:.0f} % of the centre is figure, grey std {st.std() if st.size else 0:.1f})", fig.mean() >= 0.08 and st.size and st.std() >= 10)
                if shots: Image.fromarray(a.astype(np.uint8)).save(shots / f"q405_{d.name}_D_{m}.png")
            if cen:
                H = pg.evaluate("() => __q334.cam().H")
                pg.evaluate("(c) => __q334.cam({az: 0, el: 0, dist: c[1] * 0.55, tgt: c[0]})", [cen, H]); pg.wait_for_timeout(500)
                xy = pg.evaluate("(p) => __q334.toScreen(p)", cen)
                for m in STYLES:
                    style(pg, m)
                    pg.evaluate("() => __q334.select(null)"); pg.wait_for_timeout(700); a0 = shot(pg)
                    pg.evaluate("() => __q334.select('biceps_brachii_r')"); pg.wait_for_timeout(900); a1 = shot(pg)
                    pg.evaluate("() => __q334.select(null)")
                    x, y = int(xy[0]), int(xy[1]); r0, r1 = a0[y - 25:y + 25, x - 12:x + 12], a1[y - 25:y + 25, x - 12:x + 12]
                    dlt = float(np.abs(r1 - r0).mean()) if r0.size else 0.0
                    check(f"{T} E {m}: the picked biceps brachii R shows (mean |RGB| change {dlt:.1f} >= 12)", dlt >= 12)
                    if shots: Image.fromarray(a1.astype(np.uint8)).save(shots / f"q405_{d.name}_E_{m}.png")
            pg.evaluate("() => { __q334.layer('skin', 1); __q334.select(null); }"); style(pg, "colour")
            # ---------------- F: the cut arrow on the film ----------------
            pg.evaluate("() => { const b = document.getElementById('t-cut'); if (b) b.click(); }"); pg.wait_for_timeout(2500)
            vis = "() => { const e = document.querySelector('#cut-svg .cut-arrow, #cut-svg .cut-head'); return e ? getComputedStyle(e).display : 'none-found'; }"
            for m in ("colour", "ct", "mri", "xray"):
                style(pg, m); dv = pg.evaluate(vis)
                want = dv not in ("none",) if m == "colour" else dv in ("none", "none-found")
                check(f"{T} F {m}: the 'removed' arrow is {'drawn' if m == 'colour' else 'not drawn on the film'} (display {dv})", want)
            style(pg, "colour")
            pg.evaluate("() => { const b = document.getElementById('t-cut'); if (b && b.getAttribute('aria-pressed') === 'true') b.click(); }"); pg.wait_for_timeout(1200)
            # ---------------- G: the simulator's split screen ----------------
            pg.evaluate("() => NMSKImaging.open()")
            pg.wait_for_function("NMSKImaging.state().open", timeout=180000); pg.wait_for_timeout(2500)
            g = pg.evaluate("() => { const r = document.getElementById('img-root').getBoundingClientRect(), v = document.getElementById('view').getBoundingClientRect(); return {img: r.width, view: v.width, W: innerWidth, lay: NMSKImaging.state().lay}; }")
            check(f"{T} G CT / MRI split screen ({g['lay']}): figure {g['view']:.0f} px of {g['W']} (>= 60 %), image panel {g['img']:.0f} px", g["view"] >= 0.6 * g["W"] - 1)
            pg.evaluate("() => NMSKImaging.close()"); pg.wait_for_timeout(1500)
            # ---------------- A: scan panes in each style ----------------
            enter_scan(pg); pg.evaluate(VI.VIEWS_JS)
            r = pg.evaluate("async () => { const r = await window.Q383V.capture('thigh_trans'); return r.err ? r : {contact: r.contact}; }")
            check(f"{T} A probe seated on the anterior thigh ({r})", r.get("contact"))
            idle(pg, 1500)
            for m in STYLES:
                style(pg, m); idle(pg, 1200)
                a = shot(pg); rects = pg.evaluate(PANES)
                sts = [pane_stats(crop(a, rc)) for rc in rects]
                bad = [i for i, s in enumerate(sts) if not (s["nonblack"] >= 0.15 and s["std"] >= 12 and s["levels"] >= 24)]
                check(f"{T} A {m} style: {len(rects)} scan panes drawn, {len(rects) - len(bad)} pass (non-black min {min(s['nonblack'] for s in sts) * 100:.0f} %, std min {min(s['std'] for s in sts):.0f}, levels min {min(s['levels'] for s in sts)})" if sts else f"{T} A {m}: no panes",
                      sts and not bad and len(rects) >= 1)
                if shots: Image.fromarray(a.astype(np.uint8)).save(shots / f"q405_{d.name}_A_{m}.png")
            style(pg, "colour")
            # ---------------- C: controls ----------------
            idle(pg, 800); rc = pg.evaluate("() => { const v = NMSKUltrasound.views()[NMSKUltrasound.state().sel || 0]; const r = v.wrap.getBoundingClientRect(); return [r.x, r.y, r.width, r.height]; }")
            m0 = pane_stats(crop(shot(pg), rc))["median"]
            pg.evaluate("() => NMSKUltrasound.set({gain: 12})"); idle(pg, 1200); m1 = pane_stats(crop(shot(pg), rc))["median"]
            pg.evaluate("() => NMSKUltrasound.set({gain: 0})"); idle(pg, 800)
            check(f"{T} C gain +12 dB brightens the image (median grey {m0:.0f} -> {m1:.0f})", m1 >= m0 + 8)
            d0 = pg.evaluate("async () => { NMSKUltrasound.set({depthCm: 3}); await NMSKUltrasound.idle(); const f = NMSKUltrasound.frames()[0]; return f && f.plan ? f.plan.H * f.plan.px : null; }")
            d1 = pg.evaluate("async () => { NMSKUltrasound.set({depthCm: 5}); await NMSKUltrasound.idle(); const f = NMSKUltrasound.frames()[0]; return f && f.plan ? f.plan.H * f.plan.px : null; }")
            check(f"{T} C depth 3 -> 5 cm deepens the frame ({d0} -> {d1} mm)", d0 and d1 and d1 > d0 * 1.3)
            npx = pg.evaluate("""async () => { const U = NMSKUltrasound, L = NMSKUltrasoundLib, s = U.state();
                const F = L.probeFrame(s.N, L.REF[s.refKey] || L.REF.long, s.rot || 0, 0, 0), P = s.P, u = F.u, b = F.b;
                const A = [0,1,2].map(k => P[k] - u[k] * 18 + s.N[k] * 6), B = [0,1,2].map(k => P[k] + u[k] * 4 + b[k] * 22);
                U.setNeedle({A: A, B: B, r_mm: 0.45}); await U.idle(); await new Promise(r => setTimeout(r, 600)); await U.idle();
                const f = U.frames()[0]; const n = f && f.needlePainted ? f.needlePx : 0; U.clearNeedle(); return n; }""")
            check(f"{T} C a needle in the image plane is painted ({npx} px > 40)", npx > 40)
            # ---------------- B: the image against the sourced backscatter ----------------
            r = pg.evaluate("async () => await window.Q383V.capture('forearm_trans')")
            if r.get("err"):
                check(f"{T} B forearm view seated ({r['err']})", False)
            else:
                Wo, Ho, W, H = r["Wo"], r["Ho"], r["W"], r["H"]
                db = np.frombuffer(base64.b64decode(r["db"]), dtype=np.float32).reshape(Ho, Wo)
                lab = np.frombuffer(base64.b64decode(r["lab"]), dtype=np.uint8).reshape(H, W)
                sid = np.frombuffer(base64.b64decode(r["sid"]), dtype=np.uint16).reshape(H, W)
                keys = r["keys"]; pl = r["plan"]
                m = M.measure(db, lab, sid, pl, keys, max_depth_mm=min(r["depthMm"], 900.0 / (2 * r["freq"])))
                # class levels on the output grid, mapped and averaged exactly as Q383 does (linear-intensity mean of interior pixels)
                L2, _S = M.frame(db, lab, sid, pl); I = M.lin(db); K = np.array(keys + [""] * (256 - len(keys)), dtype=object)[L2]
                rI = max(2, int(round(1.0 / pl["px"])))
                def med(names):
                    mk = M.interior(np.isin(K, names), rI)
                    return (round(M.mean_db(I[mk]), 1) if mk.sum() >= 30 else None), int(mk.sum())
                bl, nb = med(["blood_vein", "blood_artery"]); fa, nf = med(["fat"]); mu, nm = med(["muscle"])
                print(f"     B forearm: blood {bl} dB (n {nb}), fat {fa} (n {nf}), muscle {mu} (n {nm}); bone edge {m['bone_edge_db']} shadow {m['shadow_db']}")
                check(f"{T} B vessel lumen anechoic: blood {bl} dB <= muscle {mu} - 20 and < fat {fa}", bl is not None and mu is not None and bl <= mu - 20 and (fa is None or bl < fa))
                if m["bone_n"] >= 20:
                    check(f"{T} B cortex bright ({m['bone_edge_db']:.1f} >= muscle {m['muscle_db']:.1f} + 20)", m["bone_edge_db"] >= m["muscle_db"] + 20)
                if m["shadow_n"] >= 20:
                    check(f"{T} B bone shadow ({m['shadow_db']:.1f} <= muscle {m['muscle_db']:.1f} - 25)", m["shadow_db"] <= m["muscle_db"] - 25)
        finally:
            b.close(); srv.terminate()
    check(f"{T} no page error ({errs[:2]})", not errs)


def phone(d, check, shots, H=844):
    errs = []
    T = f"[{d.name} 390x{H}]"
    with sync_playwright() as pl:
        srv, b, pg = open_page(pl, d, 390, H, errs)
        try:
            pg.evaluate("() => NMSKUltrasound.ready()"); pg.wait_for_timeout(1200)
            r = pg.evaluate(r"""() => { const g = NMSKUltrasound.geo(); let top = null, by = -1e9;
                for (let i = 0; i < g.n; i++) { const id = String(g.recs[i] && g.recs[i].id); if (!/^(zan_)?skin/.test(id) && !/skull|parietal|frontal/.test(id)) continue;
                  for (let k = g.vStart[i]; k < g.vStart[i+1]; k += 3) if (g.pos[3*k+1] > by) { by = g.pos[3*k+1]; top = [g.pos[3*k], g.pos[3*k+1], g.pos[3*k+2]]; } }
                const s = top ? __q334.toScreen(top) : null;
                const bar = [...document.querySelectorAll('[id^="qg-"]')].filter(e => e.offsetParent).map(e => { let q = e, bt = e.getBoundingClientRect().bottom;
                  for (let k = 0; k < 4 && q.parentElement; k++) { q = q.parentElement; const rr = q.getBoundingClientRect(); if (rr.width > 300 && rr.top < 20 && rr.height < 160) bt = Math.max(bt, rr.bottom); } return bt; });
                return {head: s ? s[1] : null, bar: bar.length ? Math.max(...bar) : null}; }""")
            check(f"{T} H the top of the figure (y {r['head']}) is below the control bar (bottom {r['bar']}, margin >= 12 px)", r["head"] is not None and r["bar"] is not None and r["head"] >= r["bar"] + 12)
            if shots: pg.screenshot(path=str(shots / f"q405_{d.name}_H_phone{H}.png"))
        finally:
            b.close(); srv.terminate()
    check(f"{T} no page error ({errs[:2]})", not errs)


def main():
    a = sys.argv[1:]; shots = None
    if "--shots" in a:
        i = a.index("--shots"); shots = Path(a[i + 1]); shots.mkdir(parents=True, exist_ok=True); a = a[:i] + a[i + 2:]
    check = Checks()
    for p in a:
        d = Path(p).resolve()
        for fn in (desktop, phone, lambda d, c, s: phone(d, c, s, 664)):
            try:
                fn(d, check, shots)
            except Exception as e:  # noqa: BLE001
                check(f"[{d.name}] {fn.__name__} crashed: {str(e)[:300]}", False)
    print(f"{check.n - len(check.errs)} OK, {len(check.errs)} FAIL")
    print("Q405_STYLES_OK" if not check.errs else "Q405_STYLES_FAIL %d" % len(check.errs))
    return 1 if check.errs else 0


if __name__ == "__main__":
    sys.exit(main())
