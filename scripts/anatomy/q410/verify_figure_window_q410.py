"""Q410: a protected figure window -- no menu, box, sheet, popup, toast or pane may cover the figure.

Owner (2026-12-03, translated): "it is enough that I open ONE menu and it covers more than half of the screen ... define an area in which
the figure is seen, and it will certainly not be covered by menus ... the figure can always be seen."

The window is NMSKLayout.figureWindow() (viewer/layout/layout.js); this script checks it against the guarantee and against what the screen
really shows, at one window size per run:
  g  the window keeps the guarantee: wide screens >= 60 % of the width (and >= 55 % of the height), narrow upright screens (phone,
     upright tablet) the band from under the control bar to >= 60 % of the height
  a  with each menu open alone, then three together: no visible box (fixed / absolute, opaque, >= 20 px) other than the canvas and a
     small allow-list (control bar, fold tabs, the 'More room' handle, the circled i, the R-L mark, the 'what is hidden' bar, the
     four-view captions) reaches into the window; the figure (NMSKQuick.box) lies in the window and under no box (<= 5 % of it)
  s  every box is on the screen, has no horizontal scroll, and scrolls inside when its content is longer than the box
  r  a resize / turn to another size re-flows everything (checked again with three boxes open), and back
  m  a box dragged towards the middle stops at the window's edge (NMSKMove keepOut); a saved position inside the window is re-clamped
     after a reload (desktop sizes)
  python3 scripts/anatomy/q410/verify_figure_window_q410.py <page dir> [--size 1400x800] [--shots DIR] [--no-reload]
      -> Q410_FIGURE_WINDOW_OK / Q410_FIGURE_WINDOW_FAIL n
"""
import sys, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "q321"))
import verify_quickcard_q321 as Q
from playwright.sync_api import sync_playwright

ALLOW = r"^#(abbr-pop|us-hdl|q301-bar|q406-tabs|q406-grow|qi-corner|q339-orient|q3-ch|nm-hidden|sa-bar|img-tab3d|us-tab3d)$"
MEASURE = r"""(allow) => { const vw = innerWidth, vh = innerHeight, AL = new RegExp(allow);
  const cv = document.getElementById('view'), out = [];
  const W = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT, {acceptNode: e => (e.tagName === 'svg' || e.tagName === 'CANVAS' || e.id === 'lab-layer' || e.id === 'boot' || e.hidden || e.tagName === 'UL' || e.tagName === 'OL' || e.tagName === 'SELECT' || e.getClientRects().length === 0) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT});
  let e;
  while ((e = W.nextNode())) {
    if (e === cv || e.contains(cv)) continue;
    const s = getComputedStyle(e); if (s.position !== 'fixed' && s.position !== 'absolute') continue;
    if (s.display === 'none' || s.visibility === 'hidden' || +s.opacity < 0.05) continue;
    const r = e.getBoundingClientRect(); const x0 = Math.max(0, r.left), x1 = Math.min(vw, r.right), y0 = Math.max(0, r.top), y1 = Math.min(vh, r.bottom);
    if (x1 - x0 < 20 || y1 - y0 < 20) continue;
    const bg = s.backgroundColor; let a = 0; { const m = bg.match(/rgba?\(([^)]+)\)/); if (/^color\(/.test(bg)) a = 1; else if (m) a = m[1].split(',').length > 3 ? +m[1].split(',')[3] : 1; }
    if (a < 0.3 && (s.backdropFilter || 'none') === 'none') continue;
    if (out.some(o => o.el.contains(e) && r.left >= o.l - 2 && r.right <= o.r + 2 && r.top >= o.t - 2 && r.bottom <= o.b + 2)) continue;
    const id = '#' + (e.id || (typeof e.className === 'string' ? e.className.split(' ')[0] : e.tagName));
    /* Q414 (option C): on wide screens the name card stays in its own corner beside the figure (not governed by the window) */
    const wide = (() => { try { return !NMSKLayout.sheetMode(); } catch (err) { return false; } })();
    const allow = AL.test(id) || !!e.querySelector('#sa-all') || !!e.closest('#q301-bar') || (wide && e.classList.contains('qc'));
    const sc = el => { const c = getComputedStyle(el); return /auto|scroll/.test(c.overflowY) && el.scrollHeight > el.clientHeight + 2; };
    const longc = e.scrollHeight > e.clientHeight + 2, scrolls = sc(e) || [...e.querySelectorAll('*')].slice(0, 800).some(sc);
    const hsc = /auto|scroll/.test(s.overflowX) && e.scrollWidth > e.clientWidth + 2;
    out.push({el: e, s: id, l: r.left, t: r.top, r: r.right, b: r.bottom, allow, long: longc && !/hidden|clip/.test(s.overflowY + '') ? !scrolls : false, hsc,
              off: r.left < -1 || r.top < -1 || r.right > vw + 1 || r.bottom > vh + 1});
  }
  let fw = null; try { fw = NMSKLayout.figureWindow(); } catch (err) {}
  const hit = p => fw && Math.min(p.r, fw.r) - Math.max(p.l, fw.l) > 6 && Math.min(p.b, fw.b) - Math.max(p.t, fw.t) > 6;
  let box = null; try { box = NMSKQuick.box(); } catch (err) {}
  let figOut = null;
  if (box && fw) { let n = 0, k = 0; const boxes = out.filter(p => !p.allow);
    for (let i = 0; i < 16; i++) for (let j = 0; j < 30; j++) { n++; const x = box.l + (box.r - box.l) * (i + .5) / 16, y = box.t + (box.b - box.t) * (j + .5) / 30;
      if (x < fw.l - 2 || x > fw.r + 2 || y < fw.t - 2 || y > fw.b + 2 || boxes.some(p => x >= p.l && x <= p.r && y >= p.t && y <= p.b)) k++; }
    figOut = k / n; }
  const sheet = (() => { try { return NMSKLayout.sheetMode(); } catch (err) { return null; } })();
  return {vw, vh, fw, sheet, figOut, box: box && [box.l, box.t, box.r, box.b].map(Math.round),
          ps: out.map(p => ({s: p.s, l: Math.round(p.l), t: Math.round(p.t), r: Math.round(p.r), b: Math.round(p.b), allow: p.allow, hit: !p.allow && hit(p), long: p.long, hsc: p.hsc, off: p.off})),
          hscroll: document.documentElement.scrollWidth > vw + 1 || document.body.scrollWidth > vw + 1}; }"""

CLOSE = r"""() => { try { NMSKGroups.close(); } catch (e) {}
  try { const p = document.getElementById('lab-panel'); if (p && !p.hidden) __labCtl.openPanel(false); } catch (e) {}
  try { const p = document.getElementById('pose-panel'); if (p && !p.hidden && getComputedStyle(p).display !== 'none') document.getElementById('pz-close').click(); } catch (e) {}
  try { NMSKLayout.close(); } catch (e) {}
  try { NMSKInfo.close(); } catch (e) {}
  try { NMSKQuick.close(); } catch (e) {}
  try { NMSKSelectCtl.closePanel(); } catch (e) {}
  try { const n = document.getElementById('needle-panel'); if (n && !n.hidden) document.getElementById('ncl-close').click(); } catch (e) {}
  try { const m = document.getElementById('ms-bar'); if (m && !m.hidden) document.getElementById('ms-close').click(); } catch (e) {}
  try { const c = document.getElementById('t-cut'), p = document.getElementById('cut-panel'); if (c && (c.getAttribute('aria-pressed') === 'true' || (p && !p.hidden && getComputedStyle(p).display !== 'none'))) c.click(); } catch (e) {}
  try { ['#img-root', '#us-root'].forEach(s => { const r = document.querySelector(s); if (r && getComputedStyle(r).display !== 'none' && r.getClientRects().length) { const x = r.querySelector('[aria-label^=Close]'); x && x.click(); } }); } catch (e) {}
  ['#ref-root', '#xsp-panel', '#lab-legend', '#q301-info'].forEach(sel => { try { const p = document.querySelector(sel); if (!p || p.hidden || getComputedStyle(p).display === 'none') return;
    const x = [...p.querySelectorAll('button')].filter(b => /^[×✕x]$/i.test(b.textContent.trim()) || /close/i.test(b.getAttribute('aria-label') || b.title || ''))[0]; if (x) x.click(); } catch (e) {} });
  try { document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true})); } catch (e) {} }"""


def grp(k):
    return "() => { const b = document.getElementById('qg-%s'); if (!b || b.hidden || !b.getClientRects().length) return false; b.click(); return true; }" % k
def click(sel):
    return "() => { const b = document.querySelector('%s'); if (!b) return false; b.click(); return true; }" % sel
SCAN = "(rx) => { const b = [...document.querySelectorAll('.q301-scan')].filter(b => new RegExp(rx, 'i').test(b.textContent.trim()))[0]; if (!b) return false; b.click(); return true; }"
LABELS = "() => { const p = document.getElementById('lab-panel'); if (p.hidden) { if (window.__labCtl && __labCtl.openPanel) __labCtl.openPanel(true); else document.getElementById('qg-labels').click(); } return true; }"
LEGEND = "() => { const b = document.getElementById('lab-legend-btn'); if (!b) return false; b.click(); return true; }"
SEL = "() => { try { NMSKSelectCtl.openPanel(); return true; } catch (e) { return false; } }"
CARD = "() => { const b = NMSKQuick.box(); if (!b) return null; return {x: (b.l + b.r) / 2, y: b.t + (b.b - b.t) * 0.35}; }"
SETTINGS = "() => { NMSKLayout.open(); return true; }"

STATES = [
    ("search", [grp("mark")]), ("labels", [LABELS]), ("systems", [grp("systems")]), ("dissection", [grp("cut")]), ("cut", [click("#t-cut")]),
    ("slices", [click("#t-slices")]), ("pose", [grp("pose")]), ("measure", [click("#t-measure")]), ("needle", [click("#t-needle"), 600]),
    ("favorites", [grp("favorites")]), ("reference", [grp("ref")]), ("navigate", [grp("view")]), ("settings", [SETTINGS]),
    ("settings-tree", ["() => { NMSKLayout.open(); document.getElementById('q393-all').click(); return true; }"]), ("about", ["() => NMSKInfo.open()"]),
    ("bar-menu", [click("#nm-d-control")]), ("card", ["card"]), ("card-colour", ["card", "() => NMSKQuick.palOpen()"]),
    ("card-add", ["card", "() => NMSKQuick.addOpen()"]), ("selection", ["card", SEL]), ("legend", [LABELS, 600, LEGEND]),
    ("ctmri", [(SCAN, "ct|mri"), 4000]), ("scan", [(SCAN, "^(?!.*(ct|mri)).*$"), 4000]),
    # three together
    ("labels+pose+settings", [LABELS, 600, grp("pose"), 600, SETTINGS]), ("search+card+pose", ["card", grp("mark"), 600, grp("pose")]),
    ("card+selection+labels", ["card", SEL, 600, LABELS]), ("ctmri+labels+pose", [(SCAN, "ct|mri"), 4000, LABELS, 600, grp("pose")]),
]
OTHER = {"1400x800": (820, 1180), "1100x700": (1400, 800), "1920x1080": (1100, 700), "820x1180": (1180, 820), "390x844": (844, 390), "844x390": (390, 844)}


def main():
    a = sys.argv[1:]; src = Path(a[0]); w, h = 1400, 800
    if "--size" in a: w, h = [int(x) for x in a[a.index("--size") + 1].split("x")]
    shots = Path(a[a.index("--shots") + 1]) if "--shots" in a else None
    only = a[a.index("--only") + 1].split(",") if "--only" in a else None
    tag = src.name.replace("viewer_", "") + "_%dx%d" % (w, h)
    d = Q.page_copy(src, False); bad = 0

    def say(ok, msg):
        nonlocal bad
        print(("  OK   " if ok else "  FAIL ") + msg, flush=True); bad += 0 if ok else 1

    with sync_playwright() as pl:
        srv, b, pg = Q.V.open_page(pl, d, w, h)

        def shot(name):
            if shots:
                shots.mkdir(parents=True, exist_ok=True); pg.screenshot(path=str(shots / ("%s_%s.png" % (tag, name.replace("+", "_")))))

        def run(steps):
            for st in steps:
                if isinstance(st, int):
                    pg.wait_for_timeout(st); continue
                if st == "card":
                    p = pg.evaluate(CARD)
                    if p: pg.mouse.click(p["x"], p["y"])
                    pg.wait_for_timeout(1000); continue
                try:
                    pg.evaluate(st[0], st[1]) if isinstance(st, tuple) else pg.evaluate(st)
                except Exception as e:
                    print("     step error:", str(e)[:120])
                pg.wait_for_timeout(700)
            pg.wait_for_timeout(1600)

        def check(name, m, sizes=True):
            fw = m["fw"]; vw, vh = m["vw"], m["vh"]
            if fw is None:
                say(False, "%s: no figure window" % name); return
            if sizes:
                if m["sheet"]:
                    say(fw["b"] >= 0.6 * vh - 2 and fw["b"] - fw["t"] >= 0.4 * vh, "g %s: upright narrow screen: the window is the band %d..%d px of %d (>= 60 %% of the height, the bar above it)" % (name, fw["t"], fw["b"], vh))
                else:
                    say(fw["r"] - fw["l"] >= 0.6 * vw - 2 and fw["b"] - fw["t"] >= 0.55 * vh, "g %s: the window is %d x %d px of %d x %d (>= 60 %% of the width)" % (name, fw["r"] - fw["l"], fw["b"] - fw["t"], vw, vh))
            hits = [(p["s"], p["l"], p["t"], p["r"], p["b"]) for p in m["ps"] if p["hit"]]
            say(not hits, "a %s: no box reaches into the window %s %s" % (name, [fw["l"], fw["t"], fw["r"], fw["b"]], hits))
            say(m["figOut"] is not None and m["figOut"] <= 0.05, "a %s: the figure lies in the window, under no box (%.1f %% outside / covered) fig=%s" % (name, 100 * (m["figOut"] or 0), m["box"]))
            off = [p["s"] for p in m["ps"] if p["off"] and not p["allow"]]; hsc = [p["s"] for p in m["ps"] if p["hsc"] and not p["allow"]]; lng = [p["s"] for p in m["ps"] if p["long"] and not p["allow"]]
            say(not off and not hsc and not lng and not m["hscroll"], "s %s: every box on the screen %s, no horizontal scroll %s, long content scrolls inside %s, page hscroll=%s" % (name, off, hsc, lng, m["hscroll"]))

        try:
            Q.wait_ready(pg)
            pg.wait_for_function("window.NMSKLayout && NMSKLayout.ready() && NMSKLayout.figureWindow", timeout=30000)
            pg.wait_for_timeout(1500)
            m = pg.evaluate(MEASURE, ALLOW); check("nothing open", m); shot("none")
            for name, steps in STATES:
                if only and name not in only:
                    continue
                pg.evaluate(CLOSE); pg.wait_for_timeout(900)
                run(steps)
                m = pg.evaluate(MEASURE, ALLOW)
                check(name, m); shot(name)

            # ------------------------------------------------ r: resize / turn re-flows, then back
            if not only:
                pg.evaluate(CLOSE); pg.wait_for_timeout(900)
                run([LABELS, 600, grp("pose"), 600, "card"])
                ow, oh = OTHER.get("%dx%d" % (w, h), (h, w))
                pg.set_viewport_size({"width": ow, "height": oh}); pg.wait_for_timeout(3500)
                m = pg.evaluate(MEASURE, ALLOW); check("r turned to %dx%d" % (ow, oh), m); shot("resized")
                pg.set_viewport_size({"width": w, "height": h}); pg.wait_for_timeout(3500)
                m = pg.evaluate(MEASURE, ALLOW); check("r back to %dx%d" % (w, h), m)

                # ------------------------------------------------ m: a dragged box stops at the window's edge
                pg.evaluate(CLOSE); pg.wait_for_timeout(900)
                pg.evaluate("() => { try { NMSKMove.lock(false); } catch (e) {} }")
                run([grp("pose")])
                g = pg.evaluate("() => { const g = document.getElementById('nm-g-pose'); if (!g || !g.getClientRects().length) return null; const r = g.getBoundingClientRect(); return {x: r.left + r.width / 2, y: r.top + r.height / 2}; }")
                fw = pg.evaluate("() => NMSKLayout.figureWindow()")
                if g and fw:
                    cx, cy = (fw["l"] + fw["r"]) / 2, (fw["t"] + fw["b"]) / 2
                    pg.mouse.move(g["x"], g["y"]); pg.mouse.down()
                    for k in range(1, 13):
                        pg.mouse.move(g["x"] + (cx - g["x"]) * k / 12, g["y"] + (cy - g["y"]) * k / 12); pg.wait_for_timeout(40)
                    pg.mouse.up(); pg.wait_for_timeout(1500)
                    m = pg.evaluate(MEASURE, ALLOW)
                    pose = [p for p in m["ps"] if p["s"] == "#pose-panel"]
                    say(bool(pose) and not pose[0]["hit"], "m: Pose dragged to the middle of the window stops at its edge %s window %s" % (pose and [pose[0][k] for k in "ltrb"], m["fw"]))
                    shot("dragged")
                    if "--no-reload" not in a and not m["sheet"]:
                        Q.reload(pg); pg.wait_for_function("window.NMSKLayout && NMSKLayout.ready()", timeout=30000); pg.wait_for_timeout(1500)
                        run([grp("pose")])
                        m = pg.evaluate(MEASURE, ALLOW)
                        pose = [p for p in m["ps"] if p["s"] == "#pose-panel"]
                        say(bool(pose) and not pose[0]["hit"], "m: after a reload the saved position is clamped again %s" % (pose and [pose[0][k] for k in "ltrb"]))
                    pg.evaluate("() => { try { NMSKLayout.reset(); } catch (e) {} }")
                else:
                    say(False, "m: no Pose grip to drag %s" % g)
            print("errors:", Q.V.ERRS[:5])
            say(not [e for e in Q.V.ERRS if "page error" in e], "no page errors")
        finally:
            b.close(); srv.terminate()
    print("Q410_FIGURE_WINDOW_OK" if not bad else "Q410_FIGURE_WINDOW_FAIL %d" % bad)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
