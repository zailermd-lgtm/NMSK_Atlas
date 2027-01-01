#!/usr/bin/env python3
"""Q553: the search used as a person uses it, on a desktop (1400x900, mouse and wheel), an upright tablet (820x1180) and a phone (390x844), both with
raw touch. Nothing is called in the page: the bar's Search is pressed, words are typed, the list is moved with a finger.

  open      one press on Search brings the box to the screen with the cursor in it
  rows      after typing, the first row can be pressed without scrolling (a phone showed none for "tibial": the count, a chip and a concept card filled it)
  last      the last of a long list (47 rows) and of a short one is reached with the finger and is the top element at its own centre; the
            strokes themselves mark nothing and do not arm Range (they did: one tap after a scroll marked 47 structures)
  pick      pressing it selects that structure and brings its name card; where Search is a bottom sheet it gives its place to the card
  again     Search brings back the same words and rows, and the box takes the next search without scrolling
  undo      Undo takes the pick back; Redo is then on the screen, uncovered, at the same bar position, and brings it back
  hold      (touch) a finger held still on a row still arms Range, and a tap on the next row marks the two
  clear     the x in the box empties it and the whole list is back
  concept   "pelvic tilt": the card's buttons have a contrast of at least 4.5 : 1, can be pressed, and mark in one undo step; on a
            touch screen the selection box that comes up for the mark does not cover the Search sheet
  keyboard  phone: with an on-screen keyboard (336 px) the box and the first row are above it
  errors    0 page errors

    python3 scripts/anatomy/q553/verify_search_walk_q553.py PAGE_DIR [...] [--size 390x844 ...] [--shots DIR]
Run behind a browser lock (flock). Ends with Q553_SEARCH_OK or Q553_SEARCH_FAIL."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
for p in ("scripts/anatomy/q461", "scripts/anatomy/q553"):
    sys.path.insert(0, str(REPO / p))
import q461lib as L  # noqa: E402
import search_hand_q553 as H  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

V = L.V
CONTRAST = """(sel) => { const c = document.createElement('canvas'); c.width = c.height = 1; const g = c.getContext('2d', {willReadFrequently: true});
  const rgba = s => { g.clearRect(0, 0, 1, 1); g.fillStyle = s; g.fillRect(0, 0, 1, 1); const d = g.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; };
  const lum = p => { const f = p.slice(0, 3).map(v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); }); return .2126 * f[0] + .7152 * f[1] + .0722 * f[2]; };
  return [...document.querySelectorAll(sel)].filter(e => e.getClientRects().length).map(e => { const st = []; let p = e; while (p) { const b = rgba(getComputedStyle(p).backgroundColor); if (b[3] > 0) st.push(b); if (b[3] >= 1) break; p = p.parentElement; }
    let bg = [255, 255, 255]; st.reverse().forEach(b => { bg = bg.map((v, i) => v * (1 - b[3]) + b[i] * b[3]); }); const a = lum(rgba(getComputedStyle(e).color)), b = lum(bg); return +((Math.max(a, b) + .05) / (Math.min(a, b) + .05)).toFixed(1); }); }"""


def open_page(pl, d: Path, w, h, touch, errs):
    srv, port = V.serve(d)
    b = pl.chromium.launch(args=V.ARGS, executable_path="/opt/pw-browsers/chromium")
    ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, is_mobile=touch, has_touch=touch)
    if touch:
        ctx.add_init_script(L.FAKE_VV)
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); pg.route("**/*", V.route)
    pg.goto("http://127.0.0.1:%d/%s" % (port, sorted(d.glob("atlas_viewer*.html"))[0].name), wait_until="load", timeout=240000)
    pg.wait_for_function("window.NMSKQ301 && window.NMSKSelectCtl && window.NMSKQ298 && NMSKQ298.ready()", timeout=240000)
    pg.wait_for_selector('.mw-tile[data-mode="anat"]', timeout=120000)
    pg.evaluate("() => document.querySelector('.mw-tile[data-mode=\"anat\"]').click()")
    pg.wait_for_function("window.NMSKQuick && window.NMSKHistory && NMSKHistory.active() && window.NMSKQ305 && NMSKQ305.ready()", timeout=240000)
    pg.wait_for_timeout(3000)
    return srv, b, ctx, pg


def walk(pl, d: Path, size: str, say, shots):
    w, h = map(int, size.split("x")); touch = w < 1000; errs: list = []
    srv, b, ctx, pg = open_page(pl, d, w, h, touch, errs)
    hand, T = H.Hand(pg, ctx, touch), f"{d.name} {size}"
    shot = lambda n: shots and pg.screenshot(path=str(shots / f"{d.name}_{w}_{n}.png"))
    try:
        p = hand.press("#qg-mark"); pg.wait_for_timeout(1000); box = pg.evaluate(H.HIT, "#search")
        say(p.get("ok") and box.get("ok") and pg.evaluate("() => document.activeElement.id") == "search", f"{T} open: one press on Search, the box is on the screen with the cursor in it ({box.get('r')})")
        for q in ("tibial", "soleus"):
            ok = hand.open(); hand.type(q); a = pg.evaluate(H.ROWS); shot(f"typed_{q}")
            say(ok and a["n"] > 1 and a["first"]["ok"], f"{T} rows: \"{q}\" gives {a['n']} rows, {a.get('pressable')} can be pressed without scrolling; the first is covered by {a['first']['hit'] if a['n'] and not a['first']['ok'] else 'nothing'}")
            if q == "tibial":
                say(a["n"] >= 40, f"{T} rows: \"tibial\" is the long list this check is about ({a['n']} rows)")
            n, a = hand.to_last_row(); shot(f"last_{q}"); last = a["last"]
            say(last["ok"], f"{T} last: after {n} strokes the last row \"{last['name']}\" is the top element at its own centre (hit {last['hit']})")
            pg.wait_for_timeout(900); last = pg.evaluate(H.ROWS)["last"]; arm = pg.evaluate("() => [document.getElementById('q8-range').getAttribute('aria-pressed') === 'true', NMSKQ298.state().marked]")
            say(arm == [False, 0], f"{T} last: moving the list marks nothing and does not arm Range (armed {arm[0]}, marked {arm[1]})")
            h0 = pg.evaluate(H.NOW)["hist"]["idx"]
            hand.at(last["x"], last["y"]) if last["ok"] else None
            pg.wait_for_timeout(2600); now = pg.evaluate(H.NOW); sheet = pg.evaluate(H.SHEET); low = pg.evaluate("() => NMSKLayout.sheetMode()"); shot(f"picked_{q}")
            say(now["selected"] == last["name"] and bool(now["card"]) and now["card"].startswith(last["name"][:20]), f"{T} pick: the press selects it and its card comes (selected {now['selected']}, card {now['card']})")
            over = pg.evaluate("""() => { const c = [...document.querySelectorAll('.qc')].filter(e => e.getClientRects().length)[0], s = document.getElementById('q301-sheet'); if (!c || !s || s.hidden || !s.getClientRects().length) return 0;
                const a = c.getBoundingClientRect(), b = s.getBoundingClientRect(); return Math.round(Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)) * Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top))); }""")
            say(over == 0 and sheet == (not low), f"{T} pick: the card and the Search sheet do not lie on each other ({over} px2); sheet open {sheet}, bottom-sheet screen {low}")
            say(now["hist"]["idx"] == h0 + 1, f"{T} undo: the pick is one step ({h0} -> {now['hist']['idx']})")
            x0 = pg.evaluate("() => document.getElementById('q301-bar').scrollLeft")
            u = hand.press("#q301-undo"); pg.wait_for_timeout(1900); un = pg.evaluate(H.NOW); r = pg.evaluate(H.HIT, "#q301-redo"); shot(f"undone_{q}")
            say(u.get("ok") and un["selected"] != last["name"], f"{T} undo: Undo takes the pick back (selected {un['selected']})")
            say(r.get("ok") is True and not r.get("disabled") and pg.evaluate("() => document.getElementById('q301-bar').scrollLeft") == x0, f"{T} undo: Redo is on the screen and uncovered without moving the bar ({r.get('r')}, hit {r.get('hit')})")
            hand.press("#q301-redo"); pg.wait_for_timeout(1900); re = pg.evaluate(H.NOW)
            say(re["selected"] == last["name"], f"{T} undo: Redo brings it back (selected {re['selected']})")
            ok = hand.open(); a2 = pg.evaluate(H.ROWS); shot(f"again_{q}")
            say(ok and pg.evaluate(H.NOW)["value"] == q and a2["n"] == a["n"], f"{T} again: Search shows the box with the same words and rows (\"{pg.evaluate(H.NOW)['value']}\", {a2['n']})")
        r = pg.evaluate(H.HIT, "#search"); hand.at(r["r"][0] + r["r"][2] - 22, r["y"]); pg.wait_for_timeout(900); a = pg.evaluate(H.ROWS)
        say(pg.evaluate(H.NOW)["value"] == "" and a["n"] > 100, f"{T} clear: the x empties the box and the whole list is back ({a['n']} rows)")
        hand.open(); hand.type("pelvic tilt"); shot("concept")
        con = pg.evaluate(CONTRAST, "#q8-q306 .q6-btn"); say(bool(con) and min(con) >= 4.5, f"{T} concept: the card's buttons can be read (contrast {con})")
        pg.evaluate("() => document.querySelector('#q8-q306 .q6-btn').scrollIntoView({block: 'center'})"); pg.wait_for_timeout(300)
        m0 = pg.evaluate("() => NMSKQ298.state().marked"); i0 = pg.evaluate(H.NOW)["hist"]["idx"]; p = hand.press("#q8-q306 .q6-btn"); pg.wait_for_timeout(1800)
        m1 = pg.evaluate("() => NMSKQ298.state().marked"); i1 = pg.evaluate(H.NOW)["hist"]["idx"]; shot("concept_marked")
        say(p.get("ok") and m1 > m0 and i1 == i0 + 1, f"{T} concept: one press marks its structures in one step ({m0} -> {m1}, hit {p.get('hit')})")
        if touch:
            r = pg.evaluate(H.HIT, "#search"); t = pg.evaluate(H.HIT, "#q301-sheet")
            say(pg.evaluate(H.SHEET) and t.get("ok") is True and hand.open(), f"{T} concept: after the mark the Search sheet is still on top, the selection box waits as its tab (middle of the sheet: {t.get('hit')}, box {r.get('state')})")
            hand.press("#q301-undo"); pg.wait_for_timeout(1800); hand.open(); hand.type("soleus"); a = pg.evaluate(H.ROWS)["first"]
            hand.hold(a["x"], a["y"]); armed = pg.evaluate("() => document.getElementById('q8-range').getAttribute('aria-pressed')"); m0 = pg.evaluate("() => NMSKQ298.state().marked")
            b2 = pg.evaluate("() => { const r = document.querySelectorAll('#list button.item')[1].getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }")
            hand.at(*b2); pg.wait_for_timeout(1500); m1 = pg.evaluate("() => NMSKQ298.state().marked")
            say(armed == "true" and (m0, m1) == (0, 2), f"{T} hold: a finger held still on a row still arms Range, and a tap on the next row marks the two (armed {armed}, {m0} -> {m1})")
        if w < 500:
            hand.press("#q301-undo"); pg.wait_for_timeout(1500); ok = hand.open(); hand.press("#search"); pg.evaluate("() => __q461kb(336)"); pg.wait_for_timeout(1200)
            hand.type("tibial"); pg.wait_for_timeout(600); shot("keyboard"); a = pg.evaluate(H.ROWS); r = pg.evaluate(H.HIT, "#search"); line = h - 336
            say(ok and r.get("ok") and r["y"] < line and a["first"]["ok"] and a["first"]["y"] < line, f"{T} keyboard: the box ({round(r.get('y', -1))}) and the first row ({round(a['first']['y'])}) are above the keyboard (line {line})")
            pg.evaluate("() => __q461kb(0)")
        say(not errs, f"{T} errors: 0 page errors ({errs[:2]})")
    finally:
        b.close(); srv.terminate()


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("pages", nargs="+"); ap.add_argument("--size", action="append"); ap.add_argument("--shots")
    a = ap.parse_args(argv); shots = Path(a.shots) if a.shots else None; n = [0, 0]
    if shots:
        shots.mkdir(parents=True, exist_ok=True)

    def say(ok, text):
        n[0 if ok else 1] += 1; print(("  OK   " if ok else "  FAIL ") + text, flush=True); return ok
    with sync_playwright() as pl:
        for d in a.pages:
            for s in a.size or ["1400x900", "820x1180", "390x844"]:
                walk(pl, Path(d), s, say, shots)
    print(f"{'Q553_SEARCH_OK' if not n[1] else 'Q553_SEARCH_FAIL'} {n[0]} OK, {n[1]} FAIL"); return 1 if n[1] else 0


if __name__ == "__main__":
    raise SystemExit(main())
