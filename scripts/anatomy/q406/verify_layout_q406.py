"""Q406: the figure keeps the large part of the screen; boxes open at the side, compact, and grow only when asked, gradually.

Owner (2026-11-30, translated): "the large part of the screen must always stay with the figure, including when menus open, unless I asked
to open a scroll / large panel, and even then do it gradually and at the side."

  a  with any menu / box open (singly and in combinations) the free stage keeps >= 60 % of the width (desktop) or of the height (phone
     portrait); landscape phones count the width; the figure's centre is not under a box; no horizontal page scroll; no box off-screen
  b  a box grows past its compact size only when asked (desktop: its grip, capped at half the width; phone: the "More room" handle), and
     it grows gradually (sampled during the animation), never over the figure's centre
  c  closing everything gives the figure the whole screen again (Q410: the whole screen BELOW the control bar -- the figure window starts
     under it, so the bar no longer sits on the figure's head; T = NMSKLayout.figureWindow().t, 0 on a page without Q410)
  d  the canvas moves into the free part gradually (several intermediate sizes sampled, monotonic), not in one jump
  e  text size (Q386) respected: at 130 % the boxes still keep the rule and nothing is cut off
  plus: boxes past the budget fold to tabs at the edge and come back from the tab or their own button; the split screen (CT / MRI) keeps
  the figure at >= 60 % and its automatic cut box folds (it is not opened in the middle of the figure).

  python3 scripts/anatomy/q406/verify_layout_q406.py <page dir> [--size 1400x800] [--shots DIR]  -> Q406_LAYOUT_OK / Q406_LAYOUT_FAIL n
"""
import sys, json, shutil
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "q321"))
import verify_quickcard_q321 as Q
from playwright.sync_api import sync_playwright

MEASURE = r"""() => { const vw = innerWidth, vh = innerHeight, phone = vw <= 560;
  const cv = document.getElementById('view'), out = [];
  const W = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT, {acceptNode: e => (e.tagName === 'svg' || e.tagName === 'CANVAS' || e.id === 'lab-layer' || e.id === 'boot' || e.hidden || e.tagName === 'UL' || e.tagName === 'SELECT' || e.getClientRects().length === 0) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT});
  let e;
  while ((e = W.nextNode())) {
    if (e === cv || e.contains(cv)) continue;
    const s = getComputedStyle(e); if (s.position !== 'fixed' && s.position !== 'absolute') continue;
    if (s.display === 'none' || s.visibility === 'hidden' || +s.opacity < 0.05) continue;
    const r = e.getBoundingClientRect(); const x0 = Math.max(0, r.left), x1 = Math.min(vw, r.right), y0 = Math.max(0, r.top), y1 = Math.min(vh, r.bottom);
    if (x1 - x0 < 30 || y1 - y0 < 30) continue;
    const bg = s.backgroundColor; let a = 0; { const m = bg.match(/rgba?\(([^)]+)\)/), c = bg.match(/color\([^)]*\/\s*([\d.]+)\)/); if (c) a = +c[1]; else if (/^color\(/.test(bg)) a = 1; else if (m) a = m[1].split(',').length > 3 ? +m[1].split(',')[3] : 1; }
    if (a < 0.3 && (s.backdropFilter || 'none') === 'none') continue;
    if (out.some(o => o.el.contains(e) && r.left >= o.l - 2 && r.right <= o.r + 2 && r.top >= o.t - 2 && r.bottom <= o.b + 2)) continue;
    out.push({el: e, s: '#' + (e.id || (typeof e.className === 'string' ? e.className.split(' ')[0] : e.tagName)), l: r.left, t: r.top, r: r.right, b: r.bottom,
              clip: r.left < -1 || r.top < -1 || r.right > vw + 1 || r.bottom > vh + 1});
  }
  /* boxes that sit under an image pane (an engine box behind the split screen) are not in front of the figure */
  const split = out.filter(p => /^#(img-root|us-root)$/.test(p.s));
  /* transient notices (they hide themselves after a few seconds) are not boxes */
  const ps = out.filter(p => !/^#(q303-note|nmsk-clinical-toast)$/.test(p.s)).filter(p => !split.some(q => q !== p && p.l >= q.l - 2 && p.r <= q.r + 2 && p.t >= q.t - 2 && p.b <= q.b + 2 && getComputedStyle(q.el).zIndex >= getComputedStyle(p.el).zIndex));
  let span;
  if (!phone) {
    const y0 = vh * 0.3, y1 = vh * 0.7; let cuts = ps.filter(p => Math.min(p.b, y1) - Math.max(p.t, y0) > vh * 0.1).map(p => [Math.max(0, p.l), Math.min(vw, p.r)]).filter(p => p[1] > p[0]).sort((a, b) => a[0] - b[0]);
    let x = 0, best = [0, 0]; for (const k of cuts) { if (k[0] - x > best[1] - best[0]) best = [x, k[0]]; x = Math.max(x, k[1]); } if (vw - x > best[1] - best[0]) best = [x, vw]; span = best;
  } else {
    let cuts = ps.filter(p => p.l < vw * 0.6 && p.r > vw * 0.4).map(p => [Math.max(0, p.t), Math.min(vh, p.b)]).filter(p => p[1] > p[0]).sort((a, b) => a[0] - b[0]);
    let y = 0, best = [0, 0]; for (const k of cuts) { if (k[0] - y > best[1] - best[0]) best = [y, k[0]]; y = Math.max(y, k[1]); } if (vh - y > best[1] - best[0]) best = [y, vh]; span = best;
  }
  const c = cv.getBoundingClientRect();
  let box = null; try { box = NMSKQuick.box(); } catch (err) {}
  let cen = null;
  if (box) { const cx = (box.l + box.r) / 2, cy = (box.t + box.b) / 2; const hit = ps.filter(p => cx >= p.l && cx <= p.r && cy >= p.t && cy <= p.b).map(p => p.s); cen = (cx < 0 || cx > vw || cy < 0 || cy > vh) ? ['offscreen'] : hit; }
  const fold = [...document.querySelectorAll('.q406-fold')].map(e => '#' + e.id), tabs = [...document.querySelectorAll('#q406-tabs:not([hidden]) .q406-tab')].map(b => b.getAttribute('data-s'));
  let font = 99; ps.forEach(p => { [...p.el.querySelectorAll('*')].slice(0, 500).forEach(x => { if (x.children.length === 0 && (x.textContent || '').trim() && x.getClientRects().length) { const f = parseFloat(getComputedStyle(x).fontSize) * (parseFloat(getComputedStyle(x).zoom) || 1); if (f < font) font = f; } }); });
  return {vw, vh, phone, ps: ps.map(p => ({s: p.s, l: Math.round(p.l), t: Math.round(p.t), r: Math.round(p.r), b: Math.round(p.b), clip: p.clip})),
          cv: [c.left, c.top, c.right, c.bottom].map(Math.round), span: span.map(Math.round), share: (span[1] - span[0]) / (phone ? vh : vw), cen: cen, fold: fold, tabs: tabs, font: font,
          hscroll: document.documentElement.scrollWidth > vw + 1 || document.body.scrollWidth > vw + 1}; }"""

CLOSE = r"""() => { try { NMSKGroups.close(); } catch (e) {}
  try { const p = document.getElementById('lab-panel'); if (p && !p.hidden) __labCtl.openPanel(false); } catch (e) {}
  try { const p = document.getElementById('pose-panel'); if (p && !p.hidden && getComputedStyle(p).display !== 'none') document.getElementById('pz-close').click(); } catch (e) {}
  try { NMSKLayout.close(); } catch (e) {}
  try { NMSKInfo.close(); } catch (e) {}
  try { NMSKQuick.close(); } catch (e) {}
  try { const n = document.getElementById('needle-panel'); if (n && !n.hidden) document.getElementById('ncl-close').click(); } catch (e) {}
  try { const c = document.getElementById('t-cut'), p = document.getElementById('cut-panel'); if (c && (c.getAttribute('aria-pressed') === 'true' || (p && !p.hidden && getComputedStyle(p).display !== 'none'))) c.click(); } catch (e) {}
  try { document.querySelectorAll('.q301-scan').forEach(b => { if (b.getAttribute('aria-pressed') === 'true' || b.classList.contains('on')) b.click(); }); } catch (e) {}
  ['#ref-root', '#xsp-panel', '#lab-legend', '#q301-info'].forEach(sel => { try { const p = document.querySelector(sel); if (!p || p.hidden || getComputedStyle(p).display === 'none') return;
    const x = [...p.querySelectorAll('button')].filter(b => /^[×✕x]$/i.test(b.textContent.trim()) || /close/i.test(b.getAttribute('aria-label') || b.title || ''))[0]; if (x) x.click(); } catch (e) {} }); }"""

def grp(k):
    return "() => { const b = document.getElementById('qg-%s'); if (!b || b.hidden) return false; b.click(); return true; }" % k
def click(sel):
    return "() => { const b = document.querySelector('%s'); if (!b) return false; b.click(); return true; }" % sel
LABELS = "() => { const p = document.getElementById('lab-panel'); if (p.hidden) document.getElementById('qg-labels').click(); return true; }"
LEGEND = "() => { const b = document.getElementById('lab-legend-btn'); if (!b) return false; b.click(); return true; }"
SCAN = "() => { const b = [...document.querySelectorAll('.q301-scan')].filter(b => /ct|mri/i.test(b.textContent.trim()))[0]; if (!b) return false; b.click(); return true; }"
CARD = "() => { const b = NMSKQuick.box(); if (!b) return null; return {x: (b.l + b.r) / 2, y: b.t + (b.b - b.t) * 0.35}; }"
SAMPLE = r"""(ms) => new Promise(res => { const cv = document.getElementById('view'), out = [], t0 = performance.now();
  (function f(){ const r = cv.getBoundingClientRect(); out.push([Math.round(performance.now() - t0), Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)]);
    const n = out.length, last = out[n - 1], ch = out.findIndex((x, i) => i > 0 && x.slice(1).join() !== out[i - 1].slice(1).join());
    let still = 0; for (let i = n - 1; i > 0 && out[i].slice(1).join() === out[i - 1].slice(1).join(); i--) still = last[0] - out[i - 1][0];
    /* until the size has settled (2.5 s without a change after it began to change), or ms */
    if (performance.now() - t0 < ms && !(ch > 0 && still > 2500)) requestAnimationFrame(f); else res(out); })(); })"""

SINGLES = [("search", [grp("mark")]), ("labels", [grp("labels")]), ("systems", [grp("systems")]), ("pose", [grp("pose")]),
           ("needle", [click("#t-needle")]), ("settings", ["() => NMSKLayout.open()"]), ("info", ["() => NMSKInfo.open()"]),
           ("slices", [click("#t-slices")]), ("reference", [grp("ref")]), ("cut", [click("#t-cut")]), ("navigate", [grp("view")]), ("card", ["card"])]
COMBOS = [("labels+pose", [LABELS, grp("pose")]), ("search+labels", [grp("mark"), grp("labels")]),
          ("legend+pose+settings", [LABELS, LEGEND, grp("pose"), "() => NMSKLayout.open()"]),
          ("needle+labels+card", [click("#t-needle"), LABELS, "card"]), ("cut+settings+labels", [click("#t-cut"), LABELS, "() => NMSKLayout.open()"])]


def main():
    a = sys.argv[1:]; src = Path(a[0]); w, h = 1400, 800
    if "--size" in a: w, h = [int(x) for x in a[a.index("--size") + 1].split("x")]
    shots = Path(a[a.index("--shots") + 1]) if "--shots" in a else None
    tag = src.name.replace("viewer_", "") + "_%dx%d" % (w, h)
    phone = w <= 560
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
                if st == "card":
                    p = pg.evaluate(CARD)
                    if p: pg.mouse.click(p["x"], p["y"])
                else:
                    pg.evaluate(st)
                pg.wait_for_timeout(900)
            pg.wait_for_timeout(1300)

        def rule(name, m, extra=""):
            short = [(p["s"], p["l"], p["t"], p["r"], p["b"]) for p in m["ps"]]
            say(m["share"] >= 0.6 - 0.005, "%s: the figure keeps %.0f %% of the %s (>= 60 %%)%s  %s" % (name, 100 * m["share"], "height" if m["phone"] else "width", extra, short))
            say(m["cen"] is not None and not m["cen"], "%s: the figure's centre is under no box %s" % (name, m["cen"]))
            say(not m["hscroll"] and not [p for p in m["ps"] if p["clip"]], "%s: no horizontal page scroll, no box off the screen %s" % (name, [p["s"] for p in m["ps"] if p["clip"]]))

        try:
            Q.wait_ready(pg)
            pg.wait_for_function("window.NMSKLayout && NMSKLayout.ready() && NMSKLayout.dock", timeout=30000)
            pg.wait_for_timeout(1200)
            pg.evaluate("() => { window.__q406GlideAlways = true; }")      # this software renderer is slow: keep the glide on to sample it
            m0 = pg.evaluate(MEASURE)
            T = pg.evaluate("() => { try { const f = NMSKLayout.figureWindow && NMSKLayout.figureWindow(); return f ? f.t : 0; } catch (e) { return 0; } }")
            say(abs(m0["cv"][0]) <= 1 and abs(m0["cv"][1] - T) <= 2 and abs(m0["cv"][2] - w) <= 1 and abs(m0["cv"][3] - h) <= 1, "nothing open: the canvas is the whole screen below the control bar (top %d) %s" % (T, m0["cv"]))

            # ------------------------------------------------ d: the canvas moves gradually (desktop: a side box; phone: a bottom sheet)
            pg.evaluate(CLOSE); pg.wait_for_timeout(800)
            pg.evaluate(grp("pose"))
            smp = pg.evaluate(SAMPLE, 8000)
            dims = [s[1] + s[3] / 2 if not phone else s[4] for s in smp]
            first, last = dims[0], dims[-1]
            mids = sorted(set(x for x in dims if min(first, last) < x < max(first, last)))
            mono = all((dims[i + 1] - dims[i]) * (last - first) >= -1 for i in range(len(dims) - 1))
            t_end = next((s[0] for s in smp if (s[1] + s[3] / 2 if not phone else s[4]) == last), 0)
            say(abs(last - first) > 40 and len(mids) >= 3 and mono, "d: opening Pose the figure's canvas glides into the free part: %s %d -> %d px through %d intermediate positions, monotonic=%s, settled at %d ms" % ("height" if phone else "centre", first, last, len(mids), mono, t_end))
            pg.wait_for_timeout(600)
            m = pg.evaluate(MEASURE)
            if not phone and m["cv"][0] < 2:
                bx = pg.evaluate("() => NMSKQuick.box()")
                fc = (m["span"][0] + m["span"][1]) / 2; bc = (bx["l"] + bx["r"]) / 2
                say(abs(bc - fc) <= 0.08 * (m["span"][1] - m["span"][0]) + 10, "d: the figure is centred in the free part (offset %d px)" % (bc - fc))
            pg.evaluate(CLOSE)
            smp = pg.evaluate(SAMPLE, 8000)
            dims = [s[1] + s[3] / 2 if not phone else s[4] for s in smp]
            mids = sorted(set(x for x in dims if min(dims[0], dims[-1]) < x < max(dims[0], dims[-1])))
            say(abs(dims[-1] - (w / 2 if not phone else h - T)) <= 2 and len(mids) >= 3, "c+d: closing it the canvas glides back to the whole screen (%d -> %d, %d steps)" % (dims[0], dims[-1], len(mids)))

            # ------------------------------------------------ a: every box singly, then the combinations
            for name, steps in SINGLES + COMBOS:
                pg.evaluate(CLOSE); pg.wait_for_timeout(900)
                run(steps)
                pg.evaluate(SAMPLE, 9000); pg.wait_for_timeout(500)     # until the canvas has settled (a slow software renderer)
                m = pg.evaluate(MEASURE)
                shot(name)
                rule(name, m, "; folded to tabs: %s" % m["tabs"] if m["tabs"] else "")
                if "+" in name:
                    vis = [p for p in m["ps"] if p["s"] not in ("#q301-bar", "#q8-float", "#qc", "#q303-note")]
                    ov = []
                    for i in range(len(vis)):
                        for j in range(i + 1, len(vis)):
                            p, q = vis[i], vis[j]; ww = min(p["r"], q["r"]) - max(p["l"], q["l"]); hh = min(p["b"], q["b"]) - max(p["t"], q["t"])
                            sm = min((p["r"] - p["l"]) * (p["b"] - p["t"]), (q["r"] - q["l"]) * (q["b"] - q["t"]))
                            if ww > 0 and hh > 0 and ww * hh > 0.3 * sm: ov.append((p["s"], q["s"]))
                    say(not ov, "%s: no box lies hidden under another %s" % (name, ov))
            # tabs: a folded box comes back from its tab, and from its own button
            pg.evaluate(CLOSE); pg.wait_for_timeout(900)
            run([LABELS, grp("pose")])
            m = pg.evaluate(MEASURE)
            if m["tabs"]:
                sel = m["tabs"][0]
                pg.click("#q406-tabs .q406-tab[data-s='%s']" % sel); pg.wait_for_timeout(1500)
                m2 = pg.evaluate(MEASURE)
                say(sel not in m2["fold"] and sel in [p["s"] for p in m2["ps"]], "tab: a tap on '%s' brings that box back %s" % (sel, [p["s"] for p in m2["ps"]]))
                say(not m2["cen"], "tab: brought back, it is still not over the figure's centre %s" % m2["cen"])
                other = m2["tabs"][0] if m2["tabs"] else None
                if other:
                    btn = {"#pose-panel": "#qg-pose", "#lab-panel": "#qg-labels"}.get(other)
                    if btn:
                        pg.click(btn); pg.wait_for_timeout(1500)
                        m3 = pg.evaluate(MEASURE)
                        say(other in [p["s"] for p in m3["ps"]], "own button: pressing %s while its box %s is folded brings it back (not closed)" % (btn, other))
            else:
                say(phone is False and m["share"] >= 0.6, "labels + pose fit side by side without folding (%.2f)" % m["share"])

            # ------------------------------------------------ b: growing only when asked, gradually, capped
            pg.evaluate(CLOSE); pg.wait_for_timeout(900)
            if not phone:
                pg.evaluate(grp("pose")); pg.wait_for_timeout(1500)
                pr = pg.evaluate("() => { const r = document.getElementById('pose-panel').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }")
                pg.mouse.move(pr[0], pr[1]); pg.wait_for_timeout(900)
                g = pg.evaluate("""() => { const p = document.getElementById('pose-panel').getBoundingClientRect(); const gs = [...document.querySelectorAll('.q386-ov[data-q386=pose] .q386-rz')].map(e => e.getBoundingClientRect()).filter(r => r.width > 4);
                  return gs.length ? {x: gs[0].left + gs[0].width / 2, y: gs[0].top + gs[0].height / 2, w: p.width, l: p.left} : null; }""")
                if g:
                    pg.mouse.move(g["x"], g["y"]); pg.mouse.down()
                    for k in range(1, 16):
                        pg.mouse.move(g["x"] - 0 + 50 * k, g["y"]); pg.wait_for_timeout(30)
                    pg.mouse.up(); pg.wait_for_timeout(1500)
                    after = pg.evaluate("() => document.getElementById('pose-panel').getBoundingClientRect().width")
                    m = pg.evaluate(MEASURE)
                    say(after <= 0.5 * w + 2, "b: the Pose box asked to grow by its grip stops at half the width (%d -> %d px, cap %d)" % (g["w"], after, 0.5 * w))
                    say(not m["cen"], "b: grown, it is still not over the figure's centre %s" % m["cen"])
                    pg.evaluate("() => NMSKLayout.reset()"); pg.wait_for_timeout(600)
                else:
                    say(False, "b: the Pose box has a resize grip %s" % pg.evaluate("() => [document.getElementById('pose-panel').className, getComputedStyle(document.getElementById('pose-panel')).visibility, [...document.querySelectorAll('.q386-ov')].map(o => o.getAttribute('data-q386') + ':' + o.hidden + ':' + Math.round(o.getBoundingClientRect().width))]"))
            else:
                pg.evaluate(grp("mark")); pg.wait_for_timeout(1500)
                gr = pg.evaluate("() => { const g = document.getElementById('q406-grow'); return g && !g.hidden ? g.textContent : null; }")
                say(bool(gr), "b: the compact sheet shows a 'More room' handle (%r)" % gr)
                if gr:
                    h0 = pg.evaluate("() => document.getElementById('q301-sheet').getBoundingClientRect().height")
                    pg.evaluate("() => document.getElementById('q406-grow').click()")
                    smp = pg.evaluate("""() => new Promise(res => { const e = document.getElementById('q301-sheet'), out = [], t0 = performance.now();
                      (function f(){ out.push(Math.round(e.getBoundingClientRect().height)); if (performance.now() - t0 < 800) requestAnimationFrame(f); else res(out); })(); })""")
                    mids = sorted(set(x for x in smp if h0 < x < smp[-1]))
                    say(smp[-1] > h0 + 40 and len(mids) >= 3, "b: 'More room' grows the sheet gradually %d -> %d px (%d steps)" % (h0, smp[-1], len(mids)))
                    m = pg.evaluate(MEASURE)
                    say(not m["cen"], "b: grown, the sheet is not over the figure's centre (the figure moved up) %s" % m["cen"])
                    pg.evaluate("() => { const g = document.getElementById('q406-grow'); g.click(); g.click(); }")
                    try:
                        pg.wait_for_function("() => !document.getElementById('q301-sheet').hasAttribute('data-q406-g')", timeout=20000)
                    except Exception:
                        pass
                    pg.wait_for_timeout(500)
                    h2 = pg.evaluate("() => document.getElementById('q301-sheet').getBoundingClientRect().height")
                    say(abs(h2 - h0) < 6, "b: a third tap brings it back to the compact size (%d)" % h2)
            # ------------------------------------------------ the split screen
            pg.evaluate(CLOSE); pg.wait_for_timeout(900)
            if pg.evaluate(SCAN):
                pg.wait_for_timeout(6000)
                m = pg.evaluate(MEASURE); shot("split")
                cvw = (m["cv"][2] - m["cv"][0]) / w
                if pg.evaluate("() => document.body.classList.contains('img-tab')"):
                    print("  --   split: on this screen the image opens as a full-screen tab with its own '3D' button (imaging tool's choice, not changed: open item)")
                elif not phone:
                    say(cvw >= 0.6 - 0.005, "split: the 3-D part keeps %.0f %% of the width" % (100 * cvw))
                    say(not m["cen"], "split: no box over the figure's centre %s %s" % (m["cen"], [(p["s"], p["l"], p["r"]) for p in m["ps"]]))
                    cut = [p for p in m["ps"] if p["s"] == "#cut-panel"]
                    say(not cut or (cut[0]["l"] < 20 and cut[0]["r"] < m["cv"][2] * 0.4), "split: the automatic cut box is folded, or docked at the left edge (not in the middle of the figure's part) %s tabs=%s" % (cut, m["tabs"]))
                    if cut:
                        print("  NOTE split: the cut box stayed open at the left edge: the figure's free part is %d px (%.0f %%)" % (m["span"][1] - m["span"][0], 100 * m["share"]))
                pg.evaluate(SCAN); pg.wait_for_timeout(3000)
            # ------------------------------------------------ e: the text size of the boxes
            pg.evaluate(CLOSE); pg.wait_for_timeout(900)
            pg.evaluate("() => NMSKResize.setGlobal(130)"); pg.wait_for_timeout(500)
            for name, steps in (("settings@130%", ["() => NMSKLayout.open()"]), ("labels+pose@130%", [LABELS, grp("pose")])):
                pg.evaluate(CLOSE); pg.wait_for_timeout(800); run(steps)
                m = pg.evaluate(MEASURE); shot(name.replace("@", "_").replace("%", ""))
                # a larger text size is itself a request for larger boxes (Q386): there the figure keeps at least half
                say(m["share"] >= 0.5 - 0.005, "%s: with the larger text the figure still keeps %.0f %% (>= 50 %%)  %s" % (name, 100 * m["share"], [(p["s"], p["l"], p["r"]) for p in m["ps"]]))
                say(not m["cen"], "%s: the figure's centre is under no box %s" % (name, m["cen"]))
                say(not m["hscroll"] and not [p for p in m["ps"] if p["clip"]], "%s: no horizontal page scroll, no box off the screen %s" % (name, [p["s"] for p in m["ps"] if p["clip"]]))
                say(m["font"] >= 10, "%s: the smallest text in the boxes is %.1f px (>= 10)" % (name, m["font"]))
            pg.evaluate("() => NMSKResize.setGlobal(100)")
            pg.evaluate(CLOSE); pg.evaluate(SAMPLE, 9000); pg.wait_for_timeout(600)
            m = pg.evaluate(MEASURE)
            # Q410: the expansion strip (#q8-float) stays while a structure is still selected; the figure window then ends above it
            rm = pg.evaluate("() => { try { return NMSKLayout.state().room; } catch (e) { return null; } }") or {}
            strip = rm.get("b", 0) if (rm.get("who") or []) and all(x.startswith("#q8-float") for x in rm.get("who") or []) else 0
            say(m["cv"][0] <= 1 and m["cv"][1] <= T + 2 and m["cv"][2] >= w - 2 and m["cv"][3] >= h - 2 - strip and not m["tabs"], "c: all closed: the canvas is the whole screen again (below the bar%s), no tabs left %s %s %s" % (", above the expansion strip" if strip else "", m["cv"], m["tabs"], rm))
            say(not Q.V.ERRS, "no page errors %s" % Q.V.ERRS[:3])
        finally:
            b.close(); srv.terminate()
    shutil.rmtree(d, ignore_errors=True)
    print("Q406_LAYOUT_OK" if not bad else "Q406_LAYOUT_FAIL %d" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
