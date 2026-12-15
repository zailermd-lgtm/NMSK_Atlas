"""Q461: the Base pages on a phone -- tap targets, no sideways scroll, and the on-screen keyboard.

Owner (2026-12-15, translated): "The look on a smartphone is very uncomfortable to use. And the moment the keyboard opens most of the
screen is hidden, which makes search hard, for example. Fix it."

On one Base page at one phone size (touch, mobile viewport, device pixel ratio 2), on a copy of the built page with this checkout's
layout / groups / quick card / selection / search modules (q461lib.page_copy):
  T  tap targets: every control shown with nothing open, and the control bar + the window buttons of the selection box and the Search
     sheet, are >= 40 px in both directions (the R/L marker and other labels that are not controls are not counted);
  H  no sideways page scroll in any state (default, selection box, Search, keyboard up, name card);
  K  keyboard, emulated two ways (headless Chromium has no on-screen keyboard; real iOS Safari was not available):
       K1 the visual viewport shrinks (Chrome Android >= 108 / iOS Safari: window.visualViewport wrapped, 40 % of the height, once not
          panned and once panned down as the browser does to reach a field) with the layout viewport untouched;
       K2 the whole window shrinks (older browsers / a host frame resized: set_viewport_size) while the field has the focus;
     with Search open and a word typed: the field, the first 3 results and the close button are inside the visible part; the result
     list scrolls in the room left; the canvas rectangle and its drawing buffer are the same as before the keyboard (the figure is not
     re-laid out) and stay so for 2 s; when the keyboard goes the sheet is back where it was and the canvas has not moved;
  E  Escape in the field closes the Search sheet (keyboard state dropped, the sheet's own styles back);
  S  selection + Search: one structure marked, Search opened, a word typed with the keyboard up, the first result's check tapped: it is
     marked (two marked), the keyboard closed: the selection count shows 2;
  F  one bottom sheet at a time: the attachments window opened while the name card is up folds the card (it lay under it);
  L  the library's name field with the keyboard up: the field inside the visible part;
  P  no page errors.

  python3 scripts/anatomy/q461/verify_phone_q461.py <page dir> [--size 390x844] [--shots DIR] [--raw]  -> Q461_PHONE_OK / Q461_PHONE_FAIL n
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import q461lib as L                     # noqa: E402
from playwright.sync_api import sync_playwright

CANVAS = """() => { const c = document.getElementById('view'), r = c.getBoundingClientRect();
  return [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height), c.width, c.height]; }"""
VIS = """() => { const vv = window.visualViewport; return vv ? [vv.offsetTop, vv.height] : [0, innerHeight]; }"""
RECT = """(s) => { const e = typeof s === 'string' ? document.querySelector(s) : s; if (!e) return null; const r = e.getBoundingClientRect();
  if (!r.width && !r.height) return null; return [r.left, r.top, r.right, r.bottom]; }"""
RESULTS = """() => { const l = document.getElementById('list'); if (!l) return [];
  return Array.from(l.querySelectorAll('[data-id], .row, li, button')).filter(e => { const r = e.getBoundingClientRect(); return r.height > 12 && r.width > 40; })
    .filter((e, i, a) => !a.some(x => x !== e && x.contains(e))).slice(0, 3).map(e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }); }"""
CLOSE = """() => { const s = document.getElementById('q301-sheet'); if (!s) return null;
  const b = Array.from(s.querySelectorAll('button')).find(b => /close|×|✕/i.test((b.getAttribute('aria-label') || '') + b.textContent) && b.getBoundingClientRect().width > 0);
  if (!b) return null; const r = b.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom, Math.round(r.width), Math.round(r.height)]; }"""
OPEN = "() => { const s = document.getElementById('q301-sheet'); return !!s && !s.hidden && s.getClientRects().length > 0 && getComputedStyle(s).display !== 'none'; }"
HSCROLL = "() => document.documentElement.scrollWidth > innerWidth + 1 || document.body.scrollWidth > innerWidth + 1"
NOTCTRL = ("q339-orient",)       # the R / L marker: a label, not a control


def main():
    a = sys.argv[1:]; src = Path(a[0]); w, h = 390, 844
    if "--size" in a: w, h = [int(x) for x in a[a.index("--size") + 1].split("x")]
    shots = Path(a[a.index("--shots") + 1]) if "--shots" in a else None
    if shots: shots.mkdir(parents=True, exist_ok=True)
    bad = 0; errs = []

    def say(ok, msg):
        nonlocal bad
        print(("  OK   " if ok else "  FAIL ") + msg, flush=True); bad += 0 if ok else 1
        return ok

    def inside(r, v, m=1):
        return r is not None and r[1] >= v[0] - m and r[3] <= v[0] + v[1] + m and r[0] >= -m and r[2] <= w + m

    tag = f"{src.name} @ {w}x{h}"
    print("===", tag, "===", flush=True)
    with sync_playwright() as pl:
        srv, b, ctx, pg = L.open_phone(pl, L.page_copy(src, "--raw" not in a), w, h, errs, fake_vv=True)
        try:
            def shot(n):
                if shots: pg.screenshot(path=str(shots / f"{src.name}_{w}x{h}_{n}.png"))
            pg.evaluate("() => { NMSKSelectCtl.clear(); NMSKQuick.close(); NMSKGroups.close(); NMSKHistory.commit(); }"); pg.wait_for_timeout(1200)
            # T: the controls shown with nothing open
            taps = [t for t in pg.evaluate(L.TAPS) if t["id"] not in NOTCTRL]
            small = [f"{t['id'] or t['cls'][:18]}'{t['txt'][:10]}' {t['w']}x{t['h']}" for t in taps if min(t["w"], t["h"]) < 40]
            say(not small, f"T nothing open: {len(taps)} controls, all >= 40 px ({small[:8]})")
            say(not pg.evaluate(HSCROLL), "H default: no sideways scroll")
            shot("01_default")
            # S part 1: one marked, Search with the keyboard
            ids = pg.evaluate("() => NMSKSelectCtl.othersIds().filter(i => /biceps_brachii/i.test(i)).slice(0, 1)")
            pg.evaluate("(ids) => { NMSKSelectCtl.markIds(ids, true, true); NMSKHistory.commit(); }", ids); pg.wait_for_timeout(1800)
            taps = pg.evaluate(L.TAPS)
            sp = [t for t in taps if t["y"] >= 0 and (t["id"] in ("ss-x",) or "nm-" in t["cls"] or t["y"] < 60)]
            small = [f"{t['id'] or t['cls'][:18]}'{t['txt'][:10]}' {t['w']}x{t['h']}" for t in sp if min(t["w"], t["h"]) < 40]
            say(not small, f"T one marked: control bar and window buttons >= 40 px ({len(sp)} checked; {small[:8]})")
            say(not pg.evaluate(HSCROLL), "H selection box: no sideways scroll")
            shot("02_selected")
            for mode in ("K1", "K1pan", "K2"):
                pg.evaluate("() => { NMSKGroups.close(); }"); pg.wait_for_timeout(900)
                pg.tap("#qg-mark"); pg.wait_for_timeout(1500)
                foc = pg.evaluate("() => document.activeElement && document.activeElement.id")
                if foc != "search": pg.focus("#search")
                pg.keyboard.type("biceps"); pg.wait_for_timeout(1200)
                sh0 = pg.evaluate(RECT, "#q301-sheet"); cv0 = pg.evaluate(CANVAS)
                kbpx = round(h * 0.4)
                if mode == "K2":
                    pg.set_viewport_size({"width": w, "height": h - kbpx})
                else:
                    pg.evaluate("([k, t]) => window.__q461kb(k, t)", [kbpx, 120 if mode == "K1pan" else 0])
                pg.wait_for_timeout(900)
                v = pg.evaluate(VIS)
                inp = pg.evaluate(RECT, "#search"); res = pg.evaluate(RESULTS); cl = pg.evaluate(CLOSE)
                st = pg.evaluate("() => NMSKLayout.kb ? NMSKLayout.kb() : null")
                shot(f"03_search_{mode}")
                say(st and st["on"], f"{mode} keyboard seen by the page ({st})")
                say(inside(inp, v), f"{mode} the search field is inside the visible part {[round(x) for x in v]} ({[round(x) for x in inp] if inp else None})")
                say(len(res) >= 3 and all(inside(r, v) for r in res), f"{mode} the first 3 results are inside the visible part ({[[round(x) for x in r] for r in res]})")
                say(inside(cl, v), f"{mode} the close button is inside the visible part ({cl})")
                lst = pg.evaluate("() => { const l = document.querySelector('#q301-sheet .qg-sbody'); return l ? [l.scrollHeight, l.clientHeight] : null; }")
                say(lst and lst[1] >= 120, f"{mode} the sheet's list has room to scroll in (content {lst})")
                samples = []
                for _ in range(5):
                    pg.wait_for_timeout(400); samples.append(pg.evaluate(CANVAS))
                same = all(s == cv0 for s in samples) if mode != "K2" else all(s[:4] == cv0[:4] and s[4:] == cv0[4:] for s in samples)
                say(same, f"{mode} canvas rectangle and buffer unchanged by the keyboard for 2 s (before {cv0}, during {samples[-1]})")
                say(not pg.evaluate(HSCROLL), f"{mode} no sideways scroll with the keyboard up")
                # keyboard goes away, the field keeps the focus (the user hid the keyboard)
                if mode == "K2": pg.set_viewport_size({"width": w, "height": h})
                else: pg.evaluate("() => window.__q461kb(0)")
                pg.wait_for_timeout(1500)
                sh1 = pg.evaluate(RECT, "#q301-sheet"); cv1 = pg.evaluate(CANVAS)
                say(sh1 and sh0 and max(abs(x - y) for x, y in zip(sh0, sh1)) <= 2, f"{mode} keyboard gone: the sheet is back ({[round(x) for x in sh0]} -> {[round(x) for x in sh1] if sh1 else None})")
                say(cv1[:4] == cv0[:4], f"{mode} keyboard gone: the canvas did not move ({cv0} -> {cv1})")
                pg.evaluate("() => { const s = document.getElementById('search'); s.value = ''; s.dispatchEvent(new Event('input', {bubbles: true})); }")
            # E: Escape in the field with the keyboard up closes the sheet
            pg.evaluate("() => NMSKGroups.close()"); pg.wait_for_timeout(800)
            pg.tap("#qg-mark"); pg.wait_for_timeout(1200)
            if pg.evaluate("() => document.activeElement && document.activeElement.id") != "search": pg.focus("#search")
            pg.evaluate("() => window.__q461kb(%d, 0)" % round(h * 0.4)); pg.wait_for_timeout(700)
            pg.keyboard.press("Escape"); pg.wait_for_timeout(900)
            if pg.evaluate(OPEN):
                pg.keyboard.press("Escape"); pg.wait_for_timeout(900)
            pg.evaluate("() => window.__q461kb(0)"); pg.wait_for_timeout(800)
            gone = not pg.evaluate(OPEN)
            kbs = pg.evaluate("() => ({kb: NMSKLayout.kb(), attr: !!document.querySelector('[data-q461-kb]')})")
            say(gone, "E Escape closes Search with the keyboard up")
            say(not kbs["kb"]["on"] and not kbs["attr"] and not kbs["kb"]["pinned"], f"E keyboard state dropped, the canvas unpinned ({kbs})")
            # S: selection + Search
            if pg.evaluate(OPEN): pg.evaluate("() => NMSKGroups.close()"); pg.wait_for_timeout(800)
            pg.tap("#qg-mark"); pg.wait_for_timeout(1200)
            if pg.evaluate("() => document.activeElement && document.activeElement.id") != "search": pg.focus("#search")
            pg.evaluate("() => window.__q461kb(%d, 0)" % round(h * 0.4)); pg.keyboard.type("deltoid"); pg.wait_for_timeout(1200)
            n0 = pg.evaluate("() => NMSKSelectCtl.state().marks.length")
            hit = pg.evaluate("""() => { const l = document.getElementById('list'); const c = l && Array.from(l.querySelectorAll('.ss-mk, button, input[type=checkbox], [role=checkbox]')).find(e => { const r = e.getBoundingClientRect(); return r.width > 10 && r.height > 10; });
              if (!c) return null; const r = c.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }""")
            v = pg.evaluate(VIS)
            if hit and v[0] <= hit[1] <= v[0] + v[1]: pg.touchscreen.tap(hit[0], hit[1]); pg.wait_for_timeout(1200)
            n1 = pg.evaluate("() => NMSKSelectCtl.state().marks.length")
            dbg = pg.evaluate("() => ({open: (" + OPEN + ")(), focus: document.activeElement && document.activeElement.id, q: (document.getElementById('search') || {}).value, rows: document.querySelectorAll('#list .item').length})")
            say(hit is not None and n1 == n0 + 1, f"S {dbg} with the keyboard up a result's check is reachable and marks it ({n0} -> {n1}; tap at {hit}, visible {v})")
            pg.evaluate("() => { window.__q461kb(0); document.activeElement && document.activeElement.blur(); NMSKGroups.close(); }"); pg.wait_for_timeout(1500)
            say(not pg.evaluate("() => NMSKLayout.kb().on"), "S keyboard closed: the page knows")
            shot("04_after_search")
            # name card + no sideways scroll
            cvm = pg.evaluate("() => { const r = document.getElementById('view').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height * 0.4]; }")
            pg.touchscreen.tap(cvm[0], cvm[1]); pg.wait_for_timeout(1500)
            say(not pg.evaluate(HSCROLL), "H name card: no sideways scroll")
            shot("05_card")
            # one bottom sheet at a time: the attachments window opened over the name card folds the card (its buttons were out of reach)
            pg.evaluate("() => { try { NMSKAttach.open(); } catch (e) {} }"); pg.wait_for_timeout(1500)
            ov = pg.evaluate("""() => { const vis = e => e && !e.hidden && e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden';
              const a = document.getElementById('nm-att'), c = document.querySelector('.qc'); if (!vis(a)) return {att: false};
              if (!vis(c)) return {att: true, card: false};
              const r = a.getBoundingClientRect(), q = c.getBoundingClientRect();
              const w = Math.min(r.right, q.right) - Math.max(r.left, q.left), h = Math.min(r.bottom, q.bottom) - Math.max(r.top, q.top);
              return {att: true, card: true, overlap: Math.max(0, w) * Math.max(0, h)}; }""")
            say(ov.get("att") and (not ov.get("card") or ov.get("overlap", 0) < 400), f"F one sheet at a time: attachments over the name card leaves no card under it ({ov})")
            shot("05b_attachments")
            pg.evaluate("() => { try { NMSKAttach.close(); } catch (e) {} }"); pg.wait_for_timeout(600)
            # L: the library's name field
            pg.evaluate("() => { NMSKQuick.close(); NMSKLibrary.open(); }"); pg.wait_for_timeout(1200)
            f = pg.evaluate("() => { const p = document.querySelector('#lib-panel, .lib-panel, [id^=lib]'); const i = Array.from(document.querySelectorAll('input[type=text], input:not([type]), textarea')).find(e => e.closest('[id*=lib]') && e.getBoundingClientRect().width > 0); if (!i) return null; i.focus(); return i.id || i.className || 'field'; }")
            pg.evaluate("() => window.__q461kb(%d, 0)" % round(h * 0.4)); pg.wait_for_timeout(900)
            v = pg.evaluate(VIS); r = pg.evaluate("() => { const e = document.activeElement; const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }")
            shot("06_library_kb")
            say(f is not None and inside(r, v), f"L the library's field ({f}) is inside the visible part with the keyboard up ({[round(x) for x in r]} in {[round(x) for x in v]})")
            pg.evaluate("() => { window.__q461kb(0); document.activeElement && document.activeElement.blur(); NMSKLibrary.close(); }"); pg.wait_for_timeout(800)
            say(not errs, f"P no page errors ({errs[:3]})")
        finally:
            b.close(); srv.terminate()
    print(("Q461_PHONE_OK " if bad == 0 else f"Q461_PHONE_FAIL {bad} ") + tag, flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
