"""Q421: every window can be moved, minimized and closed -- keeping or discarding the changes made since it opened -- and the figure does
not jump.

Owner (2026-12-04, translated): "The model sometimes moves to different parts [of the screen]. Allow every window: moving, shrinking
(minimize), and in addition closing either keeping the current changes or closing WITHOUT saving the changes made now."

NMSKWin is viewer/layout/windows.js. One window size per run:
  w  every window that opens (side panels, the name card, settings, the information drawer, the selection box, learn, needle, the scan and
     imaging panes) has a way to move (a handle / title-row drag; a pane: its layout button), a minimize (ours or its own compact mode) and
     a close
  n  minimize: the window keeps its title row only (<= 80 px tall, or its own compact mode is on), the FIGURE does not move (its screen box
     and the canvas within 3 px) and no box reaches into the Q410 figure window; restore brings the body back (height within 8 px);
     a minimized window is still minimized when it is opened again
  c  close: with nothing changed since opening a window simply closes (no question); after a change made inside it the close asks
     (Hebrew) keep / discard / cancel -- cancel keeps it open, discard puts the captured value back (one Undo step brings the change back),
     keep keeps the change; checked on the pose panel and the labels panel
  f  the figure comes back home: after each window is closed the figure box and the canvas are where they were before it opened (3 px)
  python3 scripts/anatomy/q421/verify_windows_q421.py <page dir> [--size 1400x800] [--only k1,k2] -> Q421_WINDOWS_OK / Q421_WINDOWS_FAIL n
"""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "q410"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "q321"))
import verify_figure_window_q410 as F
import verify_quickcard_q321 as Q
from playwright.sync_api import sync_playwright

FIG = r"""() => { const cv = document.getElementById('view'), r = cv.getBoundingClientRect(); let b = null; try { b = NMSKQuick.box(); } catch (e) {}
  return {cv: [r.left, r.top, r.right, r.bottom].map(Math.round), fig: b && [b.l, b.t, b.r, b.b].map(Math.round)}; }"""
RECT = r"""(k) => { const w = NMSKWin.state().wins.filter(x => x.key === k)[0]; let e = null;
  try { if (k === 'img') e = document.getElementById('img-root'); else { const b = NMSKMove.box(k); e = typeof b.el === 'function' ? b.el() : document.getElementById(b.el); } } catch (err) {}
  if (!e) return null; const r = e.getBoundingClientRect(); return {w: w, h: Math.round(r.height), t: Math.round(r.top), l: Math.round(r.left)}; }"""
LEARN = "() => { const b = document.getElementById('t-learn'); if (!b) return false; b.click(); return true; }"
OPEN = [("pose", [F.grp("pose")]), ("labels", [F.LABELS]), ("slices", [F.click("#t-slices")]), ("measure", [F.click("#t-measure")]),
        ("needle", [F.click("#t-needle"), 600]), ("settings", [F.SETTINGS]), ("about", ["() => NMSKInfo.open()"]), ("card", ["card"]),
        ("selection", ["card", F.SEL]), ("legend", [F.LABELS, 600, F.LEGEND]), ("cut", [F.click("#t-cut")]), ("learn", [LEARN]),
        ("reference", [F.grp("ref")]), ("scan", [(F.SCAN, "^(?!.*(ct|mri)).*$"), 4000]), ("ctmri", [(F.SCAN, "ct|mri"), 4000])]
CHANGE = {  # a real change made inside the window: its first slider / its text-mode select
    "pose": r"""() => { const s = [...document.querySelectorAll('#pose-panel input[type=range]')].filter(x => x.getClientRects().length)[0]; if (!s) return 'no slider';
        const v = +s.value, lo = +s.min, hi = +s.max; s.value = String(v + (hi - v > (hi - lo) / 4 ? (hi - lo) / 4 : -(hi - lo) / 4));
        s.dispatchEvent(new Event('input', {bubbles: true})); s.dispatchEvent(new Event('change', {bubbles: true})); return s.id || 'slider'; }""",
    "labels": r"""() => { const r = document.getElementById('lab-text'); if (!r) return 'no row'; const b = [...r.querySelectorAll('button')].filter(b => !b.classList.contains('on') && b.getAttribute('aria-pressed') !== 'true')[0];
        if (!b) return 'no other choice'; b.click(); return b.textContent.trim(); }""",
}
PROV = {"pose": "pose", "labels": "labels"}


def main():
    a = sys.argv[1:]; src = Path(a[0]); w, h = 1400, 800
    if "--size" in a: w, h = [int(x) for x in a[a.index("--size") + 1].split("x")]
    only = a[a.index("--only") + 1].split(",") if "--only" in a else None
    d = Q.page_copy(src, False); bad = 0

    def say(ok, msg):
        nonlocal bad
        print(("  OK   " if ok else "  FAIL ") + msg, flush=True); bad += 0 if ok else 1

    def near(f0, f1, tol=3):
        if not f0 or not f1 or not f0["fig"] or not f1["fig"]: return False
        c0 = [(f0["fig"][0] + f0["fig"][2]) / 2, (f0["fig"][1] + f0["fig"][3]) / 2, f0["fig"][3] - f0["fig"][1]]
        c1 = [(f1["fig"][0] + f1["fig"][2]) / 2, (f1["fig"][1] + f1["fig"][3]) / 2, f1["fig"][3] - f1["fig"][1]]
        th = max(tol, 0.015 * c0[2])          # the drawn box's height wavers by a few px between frames (measured 4-5 px of 618 on F)
        return all(abs(x - y) <= tol for x, y in zip(c0[:2] + f0["cv"], c1[:2] + f1["cv"])) and abs(c0[2] - c1[2]) <= th     # where the figure is and how big: its centre and height

    with sync_playwright() as pl:
        srv, b, pg = Q.V.open_page(pl, d, w, h)

        def run(steps):
            for st in steps:
                if isinstance(st, int): pg.wait_for_timeout(st); continue
                if st == "card":
                    p = pg.evaluate(F.CARD)
                    if p: pg.mouse.click(p["x"], p["y"])
                    pg.wait_for_timeout(1000); continue
                try: pg.evaluate(st[0], st[1]) if isinstance(st, tuple) else pg.evaluate(st)
                except Exception as e: print("     step error:", str(e)[:120])
                pg.wait_for_timeout(700)
            pg.wait_for_timeout(1600)

        def closeall():
            # a window with changes since it opened would ask first: the harness closes those keeping the changes
            pg.evaluate("() => { try { NMSKWin.state().wins.forEach(w => { if (w.present && w.changed.length) NMSKWin.close(w.key, 'keep'); }); } catch (e) {} }")
            pg.evaluate(F.CLOSE); pg.wait_for_timeout(3000)

        try:
            Q.wait_ready(pg)
            pg.wait_for_function("window.NMSKWin && NMSKWin.ready() && window.NMSKLayout && NMSKLayout.ready()", timeout=30000)
            pg.evaluate("() => { try { localStorage.removeItem('nmsk.q421.min'); } catch (e) {} }")
            # Q452: the Z page opens with its turntable spin ON (since Q157: cam.az -= 0.0022 per drawn frame) and nothing in this run
            # touches the model, so the figure kept turning (measured on r1 and on the live Q440 build alike, no window open: az
            # 0.358 -> -0.203 rad in 92 s, the drawn box [585,139,821,772] -> [576,141,822,766]) and 'f' failed once the turn passed
            # 3 px -- a clock, not a window. The spin is stopped (its own button) before 'home' is read.
            pg.evaluate("() => { const b = document.getElementById('btn-spin'); if (b && b.classList.contains('on')) b.click(); }")
            pg.wait_for_timeout(1500)
            home = pg.evaluate(FIG); print("home", home, "spin", pg.evaluate("() => { const b = document.getElementById('btn-spin'); return b ? b.classList.contains('on') : null; }"))
            for name, steps in OPEN:
                if only and name not in only: continue
                closeall(); f0 = pg.evaluate(FIG)
                run(steps)
                # the handles come from two slow polls (NMSKMove 600 ms, NMSKWin 300 ms); on a loaded machine a window that just opened (and
                # re-sized the canvas, e.g. the measure bar's top inset) can be read before both have run: wait for them, up to 8 s
                t0 = pg.evaluate("() => performance.now()")
                try:
                    pg.wait_for_function("() => NMSKWin.state().wins.filter(w => w.present).every(w => (w.grip || w.head || w.pane) && w.minBtn)", timeout=8000)
                except Exception:
                    pass
                waited = pg.evaluate("(t) => Math.round(performance.now() - t)", t0)
                if waited > 300: print("     (handles settled after %d ms more)" % waited)
                st = pg.evaluate("() => NMSKWin.state()")
                pres = [x for x in st["wins"] if x["present"]]
                if not pres:
                    print("  --   %s: no window opened on this page" % name); continue
                for x in pres:
                    say((x["grip"] or x["head"] or x["pane"]) and x["minBtn"] and x["close"],
                        "w %s: %s -- move %s, minimize %s%s, close %s%s" % (name, x["key"], x["grip"] or x["head"] or ("pane layout" if x["pane"] else False),
                        x["minBtn"], " (its own)" if x["ownMin"] else "", x["close"], ", holds state" if x["stateful"] else ""))
                for x in pres:
                    k = x["key"]
                    r0 = pg.evaluate(RECT, k); fa = pg.evaluate(FIG)
                    pg.evaluate("(k) => NMSKWin.minimize(k, true)", k); pg.wait_for_timeout(1500)
                    r1 = pg.evaluate(RECT, k); fb = pg.evaluate(FIG); m = pg.evaluate(F.MEASURE, F.ALLOW)
                    hits = [p["s"] for p in m["ps"] if p["hit"]]
                    small = r1 and r1["w"]["min"] and (r1["w"]["ownMin"] or r1["h"] <= 80 or (r0 and r1["h"] <= 0.35 * r0["h"]))   # a pane's title row wraps on a phone
                    say(bool(small), "n %s: %s minimized: %s px tall (was %s)%s" % (name, k, r1 and r1["h"], r0 and r0["h"], " (its own compact mode)" if x["ownMin"] else ""))
                    say(near(fa, fb), "n %s: %s minimized -- the figure stays %s -> %s" % (name, k, fa, fb))
                    say(not hits, "n %s: %s minimized -- no box in the figure window %s" % (name, k, hits))
                    pg.evaluate("(k) => NMSKWin.minimize(k, false)", k); pg.wait_for_timeout(1500)
                    r2 = pg.evaluate(RECT, k)
                    if r0 and r0["w"]["min"] and x["ownMin"]:
                        print("  --   n %s: %s opens in its own compact mode on this screen (restore not asked)" % (name, k)); continue
                    say(r2 and not r2["w"]["min"] and (x["ownMin"] or abs(r2["h"] - r0["h"]) <= 8), "n %s: %s restored: %s px tall (was %s)" % (name, k, r2 and r2["h"], r0 and r0["h"]))
                closeall(); f2 = pg.evaluate(FIG)
                say(near(home, f2), "f %s: after closing, the figure is back home %s -> %s (before opening %s)" % (name, home, f2, f0))

            # ------------------------------------------------ remembered minimize (labels: no compact mode of its own)
            if not only or "labels" in only:
                closeall(); run([F.LABELS])
                pg.evaluate("() => NMSKWin.minimize('labels', true)"); pg.wait_for_timeout(800)
                closeall(); run([F.LABELS])
                r = pg.evaluate(RECT, "labels")
                say(bool(r and r["w"]["min"] and (r["w"]["ownMin"] or r["h"] <= 80)), "n labels: minimized, closed, opened again: still minimized (%s px)" % (r and r["h"]))
                pg.evaluate("() => NMSKWin.minimize('labels', false)"); pg.wait_for_timeout(600)

            # ------------------------------------------------ c: close keep / discard
            for key, opener in (("pose", [F.grp("pose")]), ("labels", [F.LABELS])):
                if only and key not in only: continue
                prov = PROV[key]
                closeall(); run(opener)
                v0 = pg.evaluate("(p) => JSON.stringify(NMSKHistory.snapshot()[p])", prov)
                xb = pg.evaluate("(k) => { const b = NMSKMove.box(k), e = document.getElementById(b.el); const x = [...e.querySelectorAll('button')].filter(x => /^close/i.test(x.getAttribute('aria-label') || x.title || '') && x.offsetParent)[0]; return x ? '#' + x.id : null; }", key)
                if not xb:
                    say(False, "c %s: no close button" % key); continue
                pg.click(xb); pg.wait_for_timeout(1200)
                ask = pg.evaluate("() => NMSKWin.asking()"); gone = pg.evaluate(RECT, key)
                say(ask is None and not (gone and gone["w"]["present"]), "c %s: nothing changed -- it closes at once, no question (asking %s)" % (key, ask))
                for how in ("cancel", "discard", "keep"):
                    closeall(); run(opener)
                    what = pg.evaluate(CHANGE[key]); pg.wait_for_timeout(1500)
                    v1 = pg.evaluate("(p) => JSON.stringify(NMSKHistory.snapshot()[p])", prov)
                    ch = pg.evaluate("(k) => NMSKWin.changed(k)", key)
                    say(v1 != v0 and prov in ch, "c %s/%s: a change inside the window (%s) is seen: changed %s" % (key, how, what, ch))
                    pg.click(xb); pg.wait_for_timeout(900)
                    ask = pg.evaluate("() => NMSKWin.asking()")
                    btns = pg.evaluate("() => [...document.querySelectorAll('#nm-wq button')].map(b => b.textContent)")
                    say(bool(ask) and len(btns) == 3 and all(any('֐' <= c <= '׿' for c in t) for t in btns), "c %s/%s: the close asks first: %s %s" % (key, how, ask, btns))
                    if not ask: continue
                    pg.click("#nm-wq button[data-a=%s]" % how); pg.wait_for_timeout(1800)
                    v2 = pg.evaluate("(p) => JSON.stringify(NMSKHistory.snapshot()[p])", prov)
                    open_ = (pg.evaluate(RECT, key) or {}).get("w", {}).get("present")
                    if how == "cancel":
                        say(open_ and v2 == v1, "c %s/cancel: still open, the change still there" % key)
                        pg.evaluate("(k) => NMSKWin.close(k, 'discard')", key); pg.wait_for_timeout(1500)
                    elif how == "discard":
                        say(not open_ and v2 == v0, "c %s/discard: closed, the value is the one it had when the window opened (%s)" % (key, "same" if v2 == v0 else "%s != %s" % (v2[:80], v0[:80])))
                        pg.evaluate("() => NMSKHistory.undo()"); pg.wait_for_timeout(1500)
                        v3 = pg.evaluate("(p) => JSON.stringify(NMSKHistory.snapshot()[p])", prov)
                        say(v3 == v1, "c %s/discard: one Undo brings the discarded change back" % key)
                        pg.evaluate("() => NMSKHistory.redo()"); pg.wait_for_timeout(800)
                    else:
                        say(not open_ and v2 == v1, "c %s/keep: closed, the change kept" % key)
                        pg.evaluate("() => NMSKHistory.reset()"); pg.wait_for_timeout(1500)
            closeall()
            print("errors:", Q.V.ERRS[:5])
            say(not [e for e in Q.V.ERRS if "page error" in e], "no page errors")
        finally:
            b.close(); srv.terminate()
    print("Q421_WINDOWS_OK" if not bad else "Q421_WINDOWS_FAIL %d" % bad)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
