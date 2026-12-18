#!/usr/bin/env python3
"""Q473: the scan image's colour layer (tissue tints, labels, pulse regions) must sit on the grey image's own structures, and the 3-D view
must not be cluttered with unexplained lines (owner 2026-12-18, translated: "the colour markings are shifted from where they belong;
many multiple lines on the model and it is not clear why").

Ground truth = the grey image's OWN mapping: simulate() samples, for output pixel (ox, oy), the raster point (plane x, plane y) of that
pixel (depth below the seat + the seat ysk = plane y), so the structure under a grey pixel is fr.sid at the same plane point. Per site
and zoom, single image and continuous CINE (a 'long' slide over the neck, where the seat ysk is several mm), per structure covering
>= 150 px: the centroid of its coloured fill (the tool's own per-pixel buffer, fr.q440.os, which is what the tint canvas is painted
from) is within 1.5 px of the structure's grey-image pixels' centroid, or lies on that structure; every label's anchor is on its
structure; the zoomed (re-simulated) grey canvas agrees with the colour layer at the same plane points (>= 97 % of the pixels where both
have a structure); the grey <img> canvas and the colour layer use the same box. 3-D: the tool's overlay objects stay <= 8 with <= 64
line segments by default (no other-frame outlines, no fibre lines), never grow over a CINE, the opt-in toggles still draw theirs, and
0 objects remain after the tool closes.

    python3 scripts/anatomy/q473/verify_overlay_registration_q473.py PAGE_DIR [PAGE_DIR ...] [--sizes 1400x800 390x844]
    -> Q473_REGISTRATION_OK / Q473_REGISTRATION_FAIL n      (run behind `flock /tmp/nmsk_browser.lock`)
"""
from __future__ import annotations
import argparse, json, socket, subprocess, sys, time
from pathlib import Path

ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
MAX_OBJ, MAX_SEGS, SHIFT_PX, MIN_N = 8, 64, 1.5, 150
SITES = [("exam", "neck", "long"), ("exam", "neck", "trans"), ("exam", "fem", "trans"), ("exam", "rf", "long"), ("place", "zan_left_common_carotid_artery", None)]
FAILS: list[str] = []


def say(ok, msg):
    print(("  ok   " if ok else "  FAIL ") + msg, flush=True)
    if not ok:
        FAILS.append(msg)


JS = r"""() => { window.__q473 = {
  U() { return window.NMSKUltrasound; },
  measure() {
    const U = this.U(), si = U.state().sel, v = U.views()[si], fr = v.fr || U.frames()[si], g = U.geo();
    if (!fr || !fr.sim || !fr.sid || !v.imgData) return {err: 'no frame'};
    const q = fr.q440; if (!q) return {err: 'no colour layer (fr.q440)'};
    const sim = fr.sim, pl = fr.plan, Wo = sim.Wo, Ho = sim.Ho, id = v.imgData.data, st = {}, truth = new Int32Array(Wo * Ho);
    for (let oy = 0; oy < Ho; oy++) { const ry = Math.floor((pl.yo0 + (oy + 0.5) * pl.px - pl.yr0) / pl.px);
      for (let ox = 0; ox < Wo; ox++) { const k = oy * Wo + ox, rx = Math.floor((pl.xo0 + (ox + 0.5) * pl.px - pl.xr0) / pl.px);
        let t = -1; if (rx >= 0 && ry >= 0 && rx < pl.W && ry < pl.H && sim.db[k] > -150) { t = fr.sid[ry * pl.W + rx]; if (t >= 65534) t = -1; }
        truth[k] = t; const o = q.os[k], gr = id[k * 4];
        if (t >= 0) { const a = st[t] || (st[t] = {n: 0, x: 0, y: 0, m: 0, tn: 0, tx: 0, ty: 0, tg: 0}); a.n++; a.x += ox; a.y += oy; a.m += gr; }
        if (o >= 0) { const a = st[o] || (st[o] = {n: 0, x: 0, y: 0, m: 0, tn: 0, tx: 0, ty: 0, tg: 0}); a.tn++; a.tx += ox; a.ty += oy; a.tg += gr; }
      } }
    const list = Object.keys(st).map(Number).filter(s => st[s].n >= 150 || st[s].tn >= 150).map(s => { const a = st[s];
      const cx = a.tn ? a.tx / a.tn : -1, cy = a.tn ? a.ty / a.tn : -1, ci = Math.round(cy - 0.5) * Wo + Math.round(cx - 0.5);
      return {sid: s, id: String(g.recs[s].id), n: a.n, tn: a.tn, dx: a.tn && a.n ? cx - a.x / a.n : null, dy: a.tn && a.n ? cy - a.y / a.n : null,
        inside: a.tn > 0 && ci >= 0 && ci < truth.length && truth[ci] === s, grey: a.n ? a.m / a.n : null, tgrey: a.tn ? a.tg / a.tn : null}; });
    const ib = v.box, cs = v.img.style, imgBox = [parseFloat(cs.left), parseFloat(cs.top), parseFloat(cs.width), parseFloat(cs.height)];
    const px2 = ib.w / Wo, lbl = (v.lbl || []).map(l => { const ox = Math.floor((l.ax - ib.x) / px2), oy = Math.floor((l.ay - ib.y) / px2);
      return [l.sid, ox >= 0 && oy >= 0 && ox < Wo && oy < Ho ? truth[oy * Wo + ox] : -9]; });
    let hi = null;
    if (v.hiOn && v.hiM && v.hiM.sid && v.hiM.plan) {
      const M = v.hiM, zp = M.plan; let agree = 0, both = 0;
      for (let j = 0; j < M.Ho; j += 2) for (let i = 0; i < M.Wo; i += 2) {
        const X = zp.xo0 + (i + 0.5) * zp.px, Y = zp.yo0 + (j + 0.5) * zp.px, rx = Math.floor((X - zp.xr0) / zp.px), ry = Math.floor((Y - zp.yr0) / zp.px);
        if (rx < 0 || ry < 0 || rx >= zp.W || ry >= zp.H || M.sim.db[j * M.Wo + i] <= -150) continue;
        const t = M.sid[ry * zp.W + rx]; if (t >= 65534) continue;
        const ox = Math.floor((X - pl.xo0) / pl.px), oy = Math.floor((Y - pl.yo0) / pl.px); if (ox < 0 || oy < 0 || ox >= Wo || oy >= Ho) continue;
        const o = q.os[oy * Wo + ox]; if (o < 0) continue; both++; if (o === t) agree++; }
      const hs = v.hi.style, sc = ib.s / pl.px;
      hi = {both, agree, css: [parseFloat(hs.left), parseFloat(hs.top), parseFloat(hs.width)], want: [ib.x + (M.xa - pl.xo0) * sc, ib.y + (M.ya - pl.yo0) * sc, M.Wo * M.px * sc]};
    }
    return {ysk: sim.ysk, px: pl.px, Wo, Ho, k: v.z ? v.z.k : 1, ib: [ib.x, ib.y, ib.w, ib.h], imgBox, list, lbl, hi, cine: U.cineStatus().active};
  },
  stats() { const U = this.U(), s = U.overlayStats ? U.overlayStats() : (o => ({objects: o.filter(x => x[1] > 0).length, inScene: null, tris: Object.fromEntries(o.map(x => [x[0], x[1] / 3]))}))(U.overlayItems() || []), t = s.tris || {}; const L = ['sel', 'axis', 'lines', 'fibres', 'septa'];
    return {objects: s.objects, inScene: s.inScene, segs: L.reduce((a, k) => a + (t[k] || 0) / 8, 0), lines: t.lines || 0, fibres: t.fibres || 0, septa: t.septa || 0, names: Object.keys(t)}; }
}; }"""


def judge(tag, r):
    if r.get("err"):
        say(False, f"{tag}: {r['err']}"); return
    bad = []
    for s in r["list"]:
        if s["n"] < MIN_N or s["tn"] < MIN_N:
            if abs(s["n"] - s["tn"]) > max(40, 0.3 * max(s["n"], s["tn"])):
                bad.append(f"{s['id']} n {s['n']} vs fill {s['tn']}")
            continue
        sh = (s["dx"] ** 2 + s["dy"] ** 2) ** 0.5
        if not (sh <= SHIFT_PX or s["inside"]):
            bad.append(f"{s['id']} shift {s['dx']:+.1f},{s['dy']:+.1f} px")
    big = [s for s in r["list"] if s["n"] >= MIN_N]
    worst = max([((s["dx"] or 0) ** 2 + (s["dy"] or 0) ** 2) ** 0.5 for s in big if s["dx"] is not None] or [0])
    say(not bad and big, f"{tag}: ysk {r['ysk']:+.2f} mm, {len(big)} structures >= {MIN_N} px, colour fill centroid on its grey-image structure (max shift {worst:.2f} px){'; ' + '; '.join(bad[:4]) if bad else ''}")
    lb = r["lbl"]; okl = sum(1 for a, b in lb if a == b)
    say(okl == len(lb), f"{tag}: label anchors on their structure in the grey image {okl}/{len(lb)}")
    ib, im = r["ib"], r["imgBox"]
    say(all(abs(a - b) <= 0.6 for a, b in zip(ib, im)), f"{tag}: grey canvas box {[round(x, 1) for x in im]} = colour-layer box {[round(x, 1) for x in ib]}")
    if r["hi"]:
        h = r["hi"]; fr_ = h["agree"] / max(1, h["both"])
        say(h["both"] > 500 and fr_ >= 0.97 and all(abs(a - b) <= 0.6 for a, b in zip(h["css"], h["want"])),
            f"{tag}: zoomed grey (re-simulated) vs colour layer agree {fr_:.3f} on {h['both']} px, hi canvas at {[round(x, 1) for x in h['css']]}")
    vessels = [s for s in big if s["tn"] >= MIN_N and ("vein" in s["id"] or "artery" in s["id"]) and s["grey"] is not None and s["grey"] < 45]
    for s in vessels:   # an anechoic lumen: the fill must lie on the dark pixels
        say(abs(s["tgrey"] - s["grey"]) <= 6, f"{tag}: {s['id']} lumen grey {s['grey']:.0f}, under its colour fill {s['tgrey']:.0f}")


def judge_lines(tag, st):
    say(st["objects"] <= MAX_OBJ and st["segs"] <= MAX_SEGS and st["lines"] == 0 and st["fibres"] == 0 and st["septa"] == 0,
        f"{tag}: 3-D overlay {st['objects']} objects (<= {MAX_OBJ}), {st['segs']:.0f} line segments (<= {MAX_SEGS}), other-frame outlines {st['lines']}, fibres {st['fibres']} ({st['names']})")


def serve(d):
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close()
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(p), "--bind", "127.0.0.1", "-d", str(d)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1); return srv, p


def run(d: Path, W: int, H: int, shots: str | None):
    from playwright.sync_api import sync_playwright
    phone = min(W, H) < 520
    srv, port = serve(d)
    perr: list[str] = []
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(args=ARGS, executable_path="/opt/pw-browsers/chromium")
            ctx = b.new_context(viewport={"width": W, "height": H}, has_touch=phone)
            ctx.add_init_script("try { localStorage.setItem('nmsk.q462.guide', JSON.stringify({hint: false, tour: 'done'})); } catch (e) {}")
            pg = ctx.new_page(); pg.on("pageerror", lambda e: perr.append(str(e)))
            pg.route("**/*", lambda rq: rq.abort() if "fonts.g" in rq.request.url else rq.continue_())
            html = sorted(d.glob("atlas_viewer*.html"))
            print(f"=== {d.name} @ {W}x{H} ===", flush=True)
            pg.goto(f"http://127.0.0.1:{port}/{html[0].name if html else 'index.html'}", wait_until="load", timeout=240000)
            pg.wait_for_function("window.NMSKUltrasound && window.NMSKClinicalTool && window.__poseApi && window.__poseApi.ready()", timeout=240000)
            pg.wait_for_timeout(1500)
            E = pg.evaluate
            pg.evaluate("el => el.click()", pg.query_selector('.mw-tile[data-mode="us"]')); pg.wait_for_timeout(2500)
            E("() => window.NMSKUltrasound.ready()"); E(JS)
            idle = lambda: (E("() => window.NMSKUltrasound.idle()"), pg.wait_for_timeout(400))
            for gk in ["mus", "art", "vein", "nerve", "ten"]:
                E(f"() => window.NMSKUltrasound.q440.setClass('{gk}', 'tint')")
            E("() => window.NMSKUltrasound.q440.setLabels('abbr')")
            st0 = E("() => window.NMSKUltrasound.state()")
            say(not st0.get("fibres3d") and not st0.get("planes3d"), f"defaults: fibre lines (3D) {st0.get('fibres3d')}, all frame planes {st0.get('planes3d')} -> both off")
            for kind, a1, a2 in SITES:
                ok = E(f"() => window.NMSKUltrasound.exam('{a1}', '{a2}')") if kind == "exam" else E(f"() => window.NMSKUltrasound.q440.placeAt('{a1}')")
                tag0 = f"{a1}/{a2}" if kind == "exam" else f"placed on {a1}"
                if not ok:
                    say(False, f"{tag0}: probe seated"); continue
                idle()
                for k in (1.0, 1.3):
                    E(f"() => {{ const U = window.NMSKUltrasound; U.zoomTo(null, 1, 0.5, 0.5); if ({k} > 1) U.zoomTo(null, {k}, 0.5, 0.5); }}")
                    if k > 1:
                        E("() => window.NMSKUltrasound.zoomNow()")
                    pg.wait_for_timeout(400)
                    judge(f"{tag0} single {k}x", E("() => window.__q473.measure()"))
                judge_lines(f"{tag0} single", E("() => window.__q473.stats()"))
                E("() => window.NMSKUltrasound.zoomTo(null, 1, 0.5, 0.5)")
            # the owner's case: a continuous 'long' slide from the left common carotid artery, zoom 1.0 and 1.3
            E("() => window.NMSKUltrasound.q440.placeAt('zan_left_common_carotid_artery')"); idle()
            E("() => window.NMSKUltrasound.set({rot: (window.NMSKUltrasound.state().rot + 90) % 360})"); idle()
            E("() => window.NMSKUltrasound.motion('long')")
            yseen, objs = [], []
            for i in range(10):
                if i == 5:
                    E("() => window.NMSKUltrasound.zoomTo(null, 1.3, 0.5, 0.5)")
                pg.wait_for_timeout(1400)
                r = E("() => window.__q473.measure()")
                if r.get("err"):
                    continue
                yseen.append(r["ysk"]); judge(f"continuous long #{i} {r['k']:.1f}x (CINE {r['cine']})", r)
                s = E("() => window.__q473.stats()"); objs.append(s["objects"]); judge_lines(f"continuous long #{i}", s)
            say(yseen and max(abs(y) for y in yseen) > 1.0, f"the continuous slide exercised a non-zero skin seat (|ysk| up to {max([abs(y) for y in yseen] or [0]):.2f} mm) -- the case the colour layer was shifted in")
            say(objs and max(objs) <= MAX_OBJ, f"3-D overlay objects over the CINE {objs}: bounded, not accumulating")
            E("() => window.NMSKUltrasound.set({cine: false})"); E("() => window.NMSKUltrasound.zoomTo(null, 1, 0.5, 0.5)"); pg.wait_for_timeout(600)
            # a continuous sweep CINE of the step mode (no motion type)
            E("() => window.NMSKUltrasound.exam('neck', 'trans')"); idle()
            E("() => { const U = window.NMSKUltrasound; U.set({cineMode: 'continuous'}); U.set({cine: true}); }")
            for i in range(3):
                pg.wait_for_timeout(1500)
                judge(f"continuous sweep #{i}", E("() => window.__q473.measure()")); judge_lines(f"continuous sweep #{i}", E("() => window.__q473.stats()"))
            E("() => window.NMSKUltrasound.set({cine: false})"); pg.wait_for_timeout(600)
            if shots:
                Path(shots).mkdir(parents=True, exist_ok=True); pg.screenshot(path=str(Path(shots) / f"q473_{d.name}_{W}x{H}.png"))
            # the opt-in layers still work, and go again when switched off
            E("() => window.NMSKUltrasound.exam('rf', 'trans')"); idle()
            E("() => window.NMSKUltrasound.set({mode: 'star'})"); idle()
            nfr = E("() => window.NMSKUltrasound.frames().length")
            E("() => { window.NMSKUltrasound.set({planes3d: true}); }"); idle(); s1 = E("() => window.__q473.stats()")
            E("() => { window.NMSKUltrasound.set({planes3d: false, fibres3d: true}); }"); idle(); s2 = E("() => window.__q473.stats()")
            E("() => { window.NMSKUltrasound.set({fibres3d: false}); }"); idle(); s3 = E("() => window.__q473.stats()")
            say((nfr < 2 or s1["lines"] > 0) and s2["fibres"] > 0 and s3["lines"] == 0 and s3["fibres"] == 0,
                f"opt-in: 'all frame planes' draws the other {nfr - 1} frames' outlines ({s1['lines']} tris), 'fibre lines (3D)' its fibres ({s2['fibres']} tris); both gone when off")
            lg = E("() => { const e = document.querySelector('#us-root .us-legend3d'); return e ? e.textContent : null; }")
            say(bool(lg) and "green" in lg and "yellow" in lg, f"the tool explains the 3-D lines ({(lg or '')[:70]}...)")
            E("() => window.NMSKUltrasound.close()"); pg.wait_for_timeout(800)
            s4 = E("() => window.__q473.stats()")
            say(s4["objects"] == 0 and (s4["inScene"] or 0) == 0, f"after closing the tool: {s4['objects']} overlay objects, {s4['inScene']} in the 3-D scene")
            say(not perr, f"no page errors ({perr[:2]})")
            b.close()
    finally:
        srv.kill()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pages", nargs="+")
    ap.add_argument("--sizes", nargs="+", default=["1400x800"])
    ap.add_argument("--shots", default=None)
    a = ap.parse_args()
    for p in a.pages:
        for sz in a.sizes:
            W, H = (int(x) for x in sz.split("x"))
            run(Path(p).resolve(), W, H, a.shots)
    print(f"Q473_REGISTRATION_OK" if not FAILS else f"Q473_REGISTRATION_FAIL {len(FAILS)}", flush=True)
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
