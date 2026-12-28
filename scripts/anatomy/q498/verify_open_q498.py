#!/usr/bin/env python3
"""Q498: open defects of the shell (Base pages).

    python3 scripts/anatomy/q498/verify_open_q498.py <page dir> [<page dir> ...] [--only msg,list,scale,use44] [--shots DIR]

  msg    phone 390x844, 360x640, 844x390: with the Search sheet open, the Undo / Redo notice is shown, inside the screen, and covers 0 px2 of
         the open sheet and 0 px2 of the figure window (layout.js --q410-fw-*) -- owner Q490 question 4: never over the figure either
  list   desktop 1400x800, 1920x1080: Search "gluteus" (16 rows): the list shows at least min(all rows, 10 rows) without its own scroll, ends
         inside the sheet, inside the screen and above the bottom strip (#sa-bar) where they share columns
  scale  1920x1080 against 1400x800: the Search button of the control bar is 1.1x - 1.35x as tall (a bounded scale-up), the bar stays
         centred (+-3 px) and keeps its two rows (height <= 1.35x), the open sheet starts below the bar
  use44  phone 390x844, injection mode, entry points suggested for rectus femoris: every "use" button (.mc-cand>button) is >= 44 px high
The limits (44 px, 10 rows, 1.1 - 1.35x, 0 px2) are this round's acceptance limits (our UI conventions). Exit 1 on any FAIL; regen/r27 must fail."""
import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q461")); sys.path.insert(0, str(REPO / "scripts/anatomy/q490"))
import q461lib as L            # noqa: E402
import verify_shell_q490 as Q            # noqa: E402
from playwright.sync_api import sync_playwright            # noqa: E402

OV = Q.OV
MSG = "() => { " + OV + """ const m = document.getElementById('hist-msg'); if (!shown(m)) return null; const r = m.getBoundingClientRect(), cs = getComputedStyle(document.documentElement);
  const fw = ['l', 't', 'r', 'b'].map(k => parseFloat(cs.getPropertyValue('--q410-fw-' + k))); const F = fw.every(isFinite) ? {left: fw[0], top: fw[1], right: fw[2], bottom: fw[3]} : null;
  const sheets = ['q301-sheet', 'cut-panel', 'ss-panel'].map(i => document.getElementById(i)).filter(shown);
  return {sheets: sheets.length, sheet: Math.round(sheets.reduce((a, s) => a + ov(r, s.getBoundingClientRect()), 0)), fig: F ? Math.round(ov(r, F)) : null,
    in: r.left >= 0 && r.top >= 0 && r.right <= innerWidth + 0.5 && r.bottom <= innerHeight + 0.5, at: [r.left, r.top, r.width, r.height].map(Math.round), txt: m.textContent}; }"""
LIST = "() => { " + OV + """ const l = document.getElementById('list'), s = document.getElementById('q301-sheet'); if (!shown(l) || !shown(s)) return null;
  const it = [...l.querySelectorAll('.item')].filter(shown); if (!it.length) return {rows: 0}; const rh = it[0].getBoundingClientRect().height, z = l.getBoundingClientRect().height / Math.max(1, l.clientHeight);
  const r = l.getBoundingClientRect(), sr = s.getBoundingClientRect(), sa = document.getElementById('sa-bar');
  const need = Math.min(l.scrollHeight, Math.ceil(10 * rh / z));
  return {rows: it.length, rowh: Math.round(rh), ch: l.clientHeight, sh: l.scrollHeight, need: need, ok10: l.clientHeight >= need - 2,
    inSheet: r.bottom <= sr.bottom + 1, inScreen: r.bottom <= innerHeight, sa: shown(sa) ? Math.round(ov(r, sa.getBoundingClientRect())) : 0, list: [r.top, r.bottom].map(Math.round), sheet: [sr.top, sr.bottom].map(Math.round)}; }"""
BAR = """() => { const b = document.getElementById('q301-bar'), m = document.getElementById('qg-mark'), s = document.getElementById('q301-sheet'); const r = b.getBoundingClientRect(), q = m.getBoundingClientRect();
  return {mh: q.height, bh: r.height, off: Math.round(Math.abs((r.left + r.right) / 2 - innerWidth / 2)), bar: [r.left, r.top, r.width, r.height].map(Math.round),
    sheetTop: s && !s.hidden && s.getClientRects().length ? Math.round(s.getBoundingClientRect().top) : null, barBottom: Math.round(r.bottom)}; }"""
CLOSE_TOUR = "() => { const t = document.getElementById('nmsk-tour'); if (t && !t.hidden) { const x = t.querySelector('.nt-x, .nt-skip'); if (x) x.click(); } }"


def phone_msg(pl, d, w, h, shots, bad):
    errs = []; R = Q.Run(d.name, w, h)
    srv, b, ctx, pg = L.open_phone(pl, d, w, h, errs)
    try:
        pg.evaluate(CLOSE_TOUR)
        pg.evaluate("() => document.getElementById('qg-mark').click()"); pg.wait_for_timeout(1500)
        pg.evaluate("() => { NMSKHistory.redo(); }"); pg.wait_for_timeout(300)
        t = pg.evaluate(MSG)
        if shots:
            pg.screenshot(path=str(shots / f"{d.name}_{w}x{h}_msg.png"))
        R.say(bool(t) and t["sheets"] > 0 and t["sheet"] == 0 and (t["fig"] == 0) and t["in"],
              f"msg: with the Search sheet open the Undo / Redo notice covers 0 px2 of the sheet and 0 px2 of the figure window, inside the screen ({t})")
        R.say(not errs, f"msg: 0 page errors ({errs[:2]})")
    finally:
        ctx.close(); b.close(); srv.terminate()
    bad.extend(R.bad); return R.n


def desk(pl, d, shots, only, bad):
    n = 0; bars = {}
    for w, h in ((1400, 800), (1920, 1080)):
        errs = []; R = Q.Run(d.name, w, h)
        srv, b, ctx, pg = Q.open_desktop(pl, d, w, h, errs)
        try:
            pg.evaluate(CLOSE_TOUR); pg.wait_for_timeout(300)
            if shots:
                pg.screenshot(path=str(shots / f"{d.name}_{w}x{h}_home.png"))
            bars[w] = pg.evaluate(BAR)
            pg.evaluate("() => document.getElementById('qg-mark').click()"); pg.wait_for_timeout(1500)
            pg.fill("#q301-sheet input[type=search]", "gluteus"); pg.wait_for_timeout(1500)
            bars[w]["sheetTop"] = pg.evaluate(BAR)["sheetTop"]
            if shots:
                pg.screenshot(path=str(shots / f"{d.name}_{w}x{h}_search.png"))
            if "list" in only:
                t = pg.evaluate(LIST)
                R.say(bool(t) and t["rows"] >= 10 and t["ok10"] and t["inSheet"] and t["inScreen"] and t["sa"] == 0,
                      f"list: Search 'gluteus': at least min(all, 10) rows without an inner scroll, inside the sheet and the screen, 0 px2 on the bottom strip ({t})")
            R.say(not errs, f"desktop: 0 page errors ({errs[:2]})")
        finally:
            ctx.close(); b.close(); srv.terminate()
        n += R.n; bad.extend(R.bad)
    if "scale" in only:
        R = Q.Run(d.name, 1920, 1080); a, z = bars[1400], bars[1920]; k = z["mh"] / max(1, a["mh"]); kb = z["bh"] / max(1, a["bh"])
        R.say(1.1 <= k <= 1.35 and z["off"] <= 3 and kb <= 1.35 and z["sheetTop"] is not None and z["sheetTop"] >= z["barBottom"],
              f"scale: at 1920x1080 the bar's Search button is {k:.2f}x its 1400x800 height (1.1 - 1.35), the bar {kb:.2f}x as tall (<= 1.35), centred (off {z['off']} px), "
              f"the sheet starts at {z['sheetTop']} under the bar's bottom {z['barBottom']} (1400: {a}; 1920: {z})")
        n += R.n; bad.extend(R.bad)
    return n


def use44(pl, d, shots, bad):
    errs = []; R = Q.Run(d.name, 390, 844)
    srv, port = L.V.serve(d)
    b = pl.chromium.launch(args=L.V.ARGS, executable_path="/opt/pw-browsers/chromium")
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
    ctx.add_init_script("try { localStorage.setItem('nmsk.q462.guide', JSON.stringify({hint: false, tour: 'done'})); } catch (e) {}")
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)[:150])); pg.route("**/*", L.V.route)
    try:
        html = sorted(d.glob("atlas_viewer*.html"))[0].name
        pg.goto(f"http://127.0.0.1:{port}/{html}", wait_until="load", timeout=240000)
        pg.wait_for_function("window.NMSKUltrasound && window.NMSKClinicalTool && window.__poseApi && window.__poseApi.ready()", timeout=240000); pg.wait_for_timeout(1500)
        pg.evaluate("el => el.click()", pg.query_selector('.mw-tile[data-mode="inj"]')); pg.wait_for_timeout(2500)
        pg.fill("input[placeholder*='חיפוש מבנה']", "rectus fem"); pg.wait_for_timeout(1200)
        pg.evaluate("() => { const rows = Array.from(document.querySelectorAll('li, [role=option], .row, button, div')).filter(e => e.children.length <= 3 && /^Rectus femoris\\s*ימין$/.test(e.textContent.trim().replace(/\\s+/g, ' '))); if (rows.length) rows[rows.length - 1].click(); return rows.length; }")
        pg.wait_for_timeout(2500)
        pg.evaluate("() => { const b = Array.from(document.querySelectorAll('button')).find(x => x.textContent.trim() === 'הצע נקודות כניסה' && x.offsetParent); if (b) b.click(); return !!b; }")
        pg.wait_for_function("() => document.querySelectorAll('.mc-cand>button').length > 0", timeout=60000); pg.wait_for_timeout(800)
        hs = pg.evaluate("() => [...document.querySelectorAll('.mc-cand>button')].filter(e => e.getClientRects().length).map(e => Math.round(e.getBoundingClientRect().height))")
        if shots:
            pg.screenshot(path=str(shots / f"{d.name}_390x844_use44.png"))
        R.say(bool(hs) and min(hs) >= 44, f"use44: injection mode, entry points suggested: every 'use' button >= 44 px high ({hs})")
        R.say(not errs, f"use44: 0 page errors ({errs[:2]})")
    except Exception as ex:  # noqa: BLE001
        R.say(False, f"use44: raised {type(ex).__name__}: {str(ex)[:200]}")
    finally:
        ctx.close(); b.close(); srv.terminate()
    bad.extend(R.bad); return R.n


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dirs", nargs="+"); ap.add_argument("--only", default="msg,list,scale,use44"); ap.add_argument("--shots")
    a = ap.parse_args(); only = a.only.split(","); shots = Path(a.shots) if a.shots else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    n = 0; bad = []
    with sync_playwright() as pl:
        for d in map(Path, a.dirs):
            if "msg" in only:
                for w, h in ((390, 844), (360, 640), (844, 390)):
                    n += phone_msg(pl, d, w, h, shots, bad)
            if "list" in only or "scale" in only:
                n += desk(pl, d, shots, only, bad)
            if "use44" in only:
                n += use44(pl, d, shots, bad)
    print(f"Q498 open: {n} cells, {len(bad)} FAIL", flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
