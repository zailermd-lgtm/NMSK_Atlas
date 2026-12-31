#!/usr/bin/env python3
"""Q542: the Base pages on a touch tablet, held upright (820x1180) and sideways (1180x820).

The rounds before this one were looked at at 1400 and 390 px only. Real headless Chromium with touch; every box is opened with real taps:
the systems tree, the name card (from a tap on the model, then More...), Muscles & nerves, the attachments panel, the pose panel, the
innervation screen and its two skin maps. For each of them:

  open     the box is drawn, not folded to a tab, and inside the screen; the page does not scroll sideways
  size     every control in it is at least 40 x 40 px (our floor, from Q461). A small tick box counts with its label. Not counted, printed as a
           note: the 30 levels of the dermatome axis (one 320 px row; the skin and the search pick a level too) and links inside a sentence
  reach    every control, scrolled into view in its own box, is the top element at its own centre (nothing covers it)
  text     the text of every button fits inside it
  overlap  no other box lies on it (0 px2 beyond a 2 px edge)
and once per page and size:
  bar      every button of the control bar and of the top-right row (Variants) is reachable
  fade     the card's "Fade out" is there after More..., its text and the text of the details have a contrast of at least 4.5 : 1 (WCAG AA),
           and a tap on it fades the muscle and ends with it hidden; on the short card it is not shown (Q409's choice)
  rings    the pose rings do not stay over a module
  errors   0 page errors

    python3 scripts/anatomy/q542/verify_tablet_q542.py PAGE_DIR [PAGE_DIR ...] [--size 820x1180 --size 1180x820] [--shots DIR]
Run behind a browser lock (flock). Ends with one line: Q542_TABLET_OK or Q542_TABLET_FAIL."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q461"))
import q461lib as L  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

V = L.V
FLOOR = 40
LIB = """
const vis = e => { if (!e || !e.getClientRects().length || !e.checkVisibility()) return false; let p = e; while (p && p !== document.documentElement){ const s = getComputedStyle(p);
  if (s.display === 'none' || s.visibility === 'hidden' || +s.opacity === 0) return false; p = p.parentElement; } return true; };
const nm = e => (e.id ? '#' + e.id : '') + '.' + String(e.className && e.className.baseVal === undefined ? e.className : '').split(' ').slice(0, 2).join('.') + ' "' + (e.getAttribute('aria-label') || e.textContent || e.value || '').trim().replace(/\\s+/g, ' ').slice(0, 24) + '"';
const top1 = e => { const r = getComputedStyle(e).display === 'inline' ? e.getClientRects()[0] : e.getBoundingClientRect(), t = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!t && (t === e || e.contains(t)) ? '' : (t ? nm(t) : 'off the screen'); };
const target = e => { const l = /^(checkbox|radio)$/.test(e.type || '') ? e.closest('label') : null; return l || e; };
const ctl = b => [...new Set([...b.querySelectorAll('button,[role=button],a[href],input,select,summary')].filter(vis).map(target))].filter(e => { const r = e.getBoundingClientRect(); return r.width > 1 && r.height > 1; });
const boxes = () => [...document.body.children].filter(e => { if (!vis(e) || /^(CANVAS|SCRIPT|STYLE|svg)$/.test(e.tagName) || /^(pm-layer|att-tags|pz-rings|lab-layer|view|mode-back|q339-orient|brand|foot)$/.test(e.id)) return false;
  const s = getComputedStyle(e), r = e.getBoundingClientRect(); return /fixed|absolute/.test(s.position) && s.pointerEvents !== 'none' && r.width > 20 && r.height > 16; });
"""
BOX = "(sel) => { " + LIB + """
  const b = [...document.querySelectorAll(sel)].filter(vis)[0], out = {open: !!b, hs: Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - innerWidth};
  if (!b) { const f = document.querySelector(sel); out.why = f ? (f.classList.contains('q406-fold') ? 'folded to a tab' : 'hidden') : 'missing'; return out; }
  const r = b.getBoundingClientRect(); out.r = [r.left, r.top, r.right, r.bottom].map(Math.round);
  out.inside = r.left >= -1 && r.top >= -1 && r.right <= innerWidth + 1 && r.bottom <= innerHeight + 1;
  const L = ctl(b); out.n = L.length; out.small = []; out.note = []; out.cov = []; out.cut = [];
  L.forEach(e => { if (/^(BUTTON|SUMMARY)$/.test(e.tagName) && (e.scrollHeight > e.clientHeight + 3 || e.scrollWidth > e.clientWidth + 3)) out.cut.push(nm(e) + ' +' + (e.scrollWidth - e.clientWidth) + 'x' + (e.scrollHeight - e.clientHeight)); });
  L.forEach(e => { const q = e.getBoundingClientRect(); if (q.width >= FLOOR - .5 && q.height >= FLOOR - .5) return;
    (e.matches('.inn-axc') || (e.tagName === 'A' && getComputedStyle(e).display === 'inline') ? out.note : out.small).push(nm(e) + ' ' + Math.round(q.width) + 'x' + Math.round(q.height)); });
  const root = b.closest('body > *'), rr = b.getBoundingClientRect();
  out.over = boxes().filter(e => e !== root && !e.contains(b) && !b.contains(e)).map(e => { const q = e.getBoundingClientRect(), w = Math.min(q.right, rr.right) - Math.max(q.left, rr.left) - 2, h = Math.min(q.bottom, rr.bottom) - Math.max(q.top, rr.top) - 2;
    return w > 0 && h > 0 ? nm(e).slice(0, 40) + ' ' + Math.round(w) + 'x' + Math.round(h) : null; }).filter(Boolean);
  const sc = []; b.querySelectorAll('*').forEach(e => { if (e.scrollTop || e.scrollHeight > e.clientHeight + 2) sc.push([e, e.scrollTop]); }); sc.push([b, b.scrollTop]);
  L.forEach(e => { e.scrollIntoView({block: 'center', inline: 'nearest'}); const c = top1(e); if (c) out.cov.push(nm(e) + ' by ' + c); });
  sc.forEach(x => { x[0].scrollTop = x[1]; }); return out; }""".replace("FLOOR", str(FLOOR))
BAR = "() => { " + LIB + """ const L = [...document.querySelectorAll('#q301-bar button, #topright button')].filter(vis), out = {n: L.length, small: [], cov: [], variants: vis(document.getElementById('t-variants'))};
  L.forEach(e => { const r = e.getBoundingClientRect(); if (r.width < 39.5 || r.height < 39.5) out.small.push(nm(e) + ' ' + Math.round(r.width) + 'x' + Math.round(r.height)); const c = top1(e); if (c) out.cov.push(nm(e) + ' by ' + c); }); return out; }"""
# contrast of an element's text against what is painted behind it (the grounds of its ancestors, composited)
CONTRAST = """(sel) => { const c = document.createElement('canvas'); c.width = c.height = 1; const g = c.getContext('2d', {willReadFrequently: true});
  const rgba = s => { g.clearRect(0, 0, 1, 1); g.fillStyle = s; g.fillRect(0, 0, 1, 1); const d = g.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255]; };
  const lum = p => { const f = p.slice(0, 3).map(v => { v /= 255; return v <= .03928 ? v / 12.92 : Math.pow((v + .055) / 1.055, 2.4); }); return .2126 * f[0] + .7152 * f[1] + .0722 * f[2]; };
  return [...document.querySelectorAll(sel)].filter(e => e.getClientRects().length && e.textContent.trim()).map(e => { const st = []; let p = e; while (p) { const b = rgba(getComputedStyle(p).backgroundColor); if (b[3] > 0) st.push(b); if (b[3] > .995) break; p = p.parentElement; }
    let bg = [255, 255, 255]; st.reverse().forEach(b => { bg = bg.map((v, i) => v * (1 - b[3]) + b[i] * b[3]); }); const t = rgba(getComputedStyle(e).color), fg = bg.map((v, i) => v * (1 - t[3]) + t[i] * t[3]);
    const a = lum(fg), b = lum(bg); return +((Math.max(a, b) + .05) / (Math.min(a, b) + .05)).toFixed(1); }); }"""
FDS = "() => NMSKSysMap.regions(NMSKMusHide.state().system).filter(r => r.key === 'forearm_ant')[0].layers[1].ids[0]"


def open_page(pl, d: Path, w: int, h: int, errs: list):
    srv, port = V.serve(d)
    b = pl.chromium.launch(args=V.ARGS, executable_path="/opt/pw-browsers/chromium")
    ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, is_mobile=True, has_touch=True)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("**/*", V.route)
    pg.goto("http://127.0.0.1:%d/%s" % (port, sorted(d.glob("atlas_viewer*.html"))[0].name), wait_until="load", timeout=180000)
    pg.wait_for_selector('.mw-tile[data-mode="anat"]', timeout=180000)
    pg.evaluate("() => document.querySelector('.mw-tile[data-mode=\"anat\"]').click()")
    pg.wait_for_function("window.NMSKQuick && window.NMSKHistory && NMSKHistory.active() && window.NMSKQ309 && NMSKQ309.ready() && window.NMSKMuscleAccess && NMSKMuscleAccess.avail()", timeout=180000)
    pg.wait_for_timeout(3000)
    pg.evaluate("() => { const b = document.getElementById('btn-spin'); if (b && b.classList.contains('on')) b.click(); }")
    return srv, b, pg


class Run:
    def __init__(self, tag, shots):
        self.tag, self.shots, self.n, self.bad = tag, shots, 0, []

    def say(self, ok, what):
        self.n += 1
        if not ok:
            self.bad.append(f"[{self.tag}] {what}")
        print(("  ok   " if ok else "  FAIL ") + f"[{self.tag}] {what}", flush=True)
        return bool(ok)


def tap(R, pg, sel, what, wait=1500):
    r = pg.evaluate("(sel) => { " + LIB + """ const e = [...document.querySelectorAll(sel)].filter(vis)[0]; if (!e) return {why: 'not shown'}; e.scrollIntoView({block: 'nearest', inline: 'nearest'});
        const q = e.getBoundingClientRect(); return {x: q.left + q.width / 2, y: q.top + q.height / 2, why: top1(e)}; }""", sel)
    if not R.say(not r["why"], f"{what}: {sel} can be tapped {r['why']}"):
        return False
    pg.touchscreen.tap(r["x"], r["y"])
    pg.wait_for_timeout(wait)
    return True


def box(R, pg, sel, what):
    if R.shots:
        pg.screenshot(path=str(R.shots / f"{R.tag}_{what.replace(' ', '_')}.png"))
    b = pg.evaluate(BOX, sel)
    if not R.say(b["open"] and b.get("inside") and b["hs"] <= 1, f"{what}: open, inside the screen, no sideways scroll ({b.get('why') or b.get('r')}, +{max(0, b['hs'])} px)"):
        if not b["open"]:
            return
    R.say(not b["small"], f"{what}: {b['n']} controls >= {FLOOR} px; too small {len(b['small'])} {b['small'][:6]}")
    R.say(not b["cov"], f"{what}: each control is the top element at its centre; covered {len(b['cov'])} {b['cov'][:5]}")
    R.say(not b["over"], f"{what}: no other box on it {b['over'][:5]}")
    R.say(not b["cut"], f"{what}: the text of each button fits in it {b['cut'][:5]}")
    if b["note"]:
        print(f"       note [{R.tag}] {what}: {len(b['note'])} under {FLOOR} px, known: {b['note'][:2]}")


def bar(R, pg, when):
    b = pg.evaluate(BAR)
    R.say(b["variants"] and not b["small"] and not b["cov"], f"bar ({when}): {b['n']} buttons with Variants reachable and >= {FLOOR} px; small {b['small'][:4]}, covered {b['cov'][:4]}")


def card(R, pg):
    # a tap on the model: chest, then a few points around it until a name card opens
    c = pg.evaluate("() => { const r = document.getElementById('view').getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }")
    ok = False
    for fx, fy in ((.5, .35), (.48, .4), (.52, .3), (.5, .55)):
        pg.touchscreen.tap(c[0] + c[2] * fx, c[1] + c[3] * fy)
        pg.wait_for_timeout(1800)
        ok = pg.evaluate("() => { const q = document.querySelector('.qc'); return !!q && !q.hidden && q.getClientRects().length > 0; }")
        if ok:
            break
    R.say(ok, "card: a tap on the model opens the name card")
    fid = pg.evaluate(FDS)
    pg.evaluate("(id) => NMSKQuick.open(id, null, null)", fid)
    pg.wait_for_timeout(1500)
    box(R, pg, ".qc", "name card")
    R.say(not pg.evaluate("() => { const e = document.getElementById('mh-card-hide'); return !!e && e.getClientRects().length > 0; }"), "fade: the short card does not show Fade out (Q409)")
    if not tap(R, pg, ".qc .qc-more", "card: More...", 2500):
        return
    box(R, pg, ".qc", "name card open")
    k = pg.evaluate(CONTRAST, "#mh-card-hide")
    R.say(bool(k) and min(k) >= 4.5, f"fade: the text of Fade out has a contrast of {k} (>= 4.5)")
    k = pg.evaluate(CONTRAST, ".qc-det #info dd, .qc-det #info .facts dt")
    R.say(bool(k) and min(k) >= 4.5, f"card: the details' text has a contrast of at least {min(k) if k else None} (>= 4.5; {len(k)} lines)")
    d0 = pg.evaluate("(id) => NMSKQ309.drawnOf([id])", fid)
    if tap(R, pg, "#mh-card-hide", "fade", 60):
        mid = pg.evaluate("() => NMSKMusHide.state().fading")
        for _ in range(200):
            if pg.evaluate("() => NMSKMusHide.state().fading") == 0:
                break
            pg.wait_for_timeout(50)
        end = pg.evaluate("(id) => [NMSKQ309.drawnOf([id]), NMSKMusHide.hidden().indexOf(id) >= 0]", fid)
        R.say(d0 > 0 and mid > 0 and end == [0, True], f"fade: the muscle fades ({mid} fading) and ends hidden ({d0} -> {end[0]} drawn, listed {end[1]})")
    pg.evaluate("() => NMSKMusHide.clear()")
    pg.wait_for_timeout(1200)
    tap(R, pg, ".qc .qc-x", "card: close")


def run(pl, d: Path, w: int, h: int, shots):
    R = Run(f"{d.name}_{w}x{h}", shots)
    errs: list = []
    srv, b, pg = open_page(pl, d, w, h, errs)
    print(f"\n--- {R.tag} ---", flush=True)
    try:
        bar(R, pg, "at load")
        if tap(R, pg, "#qg-systems", "systems", 2200):
            tap(R, pg, "#mh-open", "systems: Muscle by muscle", 700)
            box(R, pg, "#q301-sheet", "systems tree")
            bar(R, pg, "systems open")
            tap(R, pg, "#q301-sheet .qg-sx", "systems: close")
        card(R, pg)
        # the structure is still selected here, so the strip of related structures is on the screen when the next boxes open
        if tap(R, pg, "#qg-muscles", "muscles & nerves"):
            box(R, pg, "#nm-mxa", "muscles and nerves")
            if tap(R, pg, '#nm-mxa [data-mx="bones"]', "attachments", 3500):
                box(R, pg, "#nm-att", "attachments panel")
                bar(R, pg, "attachments open")
                tap(R, pg, "#nm-att-x", "attachments: close")
                # the window asks first when something was marked since it opened; "save" keeps the marks
                if pg.evaluate("() => !!document.querySelector('.nm-wq')"):
                    tap(R, pg, ".nm-wq button", "attachments: close and keep")
                R.say(pg.evaluate("() => document.getElementById('nm-att').hidden"), "attachments: the x closes it")
        if tap(R, pg, "#qg-pose", "pose", 3000):
            box(R, pg, "#pose-panel", "pose panel")
            sl = pg.evaluate("""() => { const e = [...document.querySelectorAll('#pose-panel .pz-sl')].filter(x => x.getClientRects().length)[0]; if (!e) return null;
                const mid = c => parseFloat(c.top) + parseFloat(c.height) / 2; return [e.offsetHeight / 2, mid(getComputedStyle(e, '::before')), mid(getComputedStyle(e.querySelector('.pz-band')))]; }""")
            R.say(bool(sl) and max(sl) - min(sl) <= 1, f"pose panel: the slider's row, track and normal band share one middle line ({sl} px)")
            bar(R, pg, "pose open")
        # the pose panel stays open on purpose: the module hides it, and its rings must go with it
        for k, name in (("myo", "innervation muscles"), ("derm", "skin map dermatomes"), ("cut", "skin map nerves")):
            if not tap(R, pg, "#mxa-mb" if k != "myo" else "#qg-muscles", name + ": the entry"):
                continue
            if tap(R, pg, f'#nm-mxa [data-mx="{k}"]', name, 4500):
                box(R, pg, "#mode-shell", name)
        R.say(not pg.evaluate("() => { const e = document.getElementById('pz-rings'); return !!e && getComputedStyle(e).display !== 'none'; }"), "rings: the pose rings do not stay over the module")
    except Exception as e:  # a crash is a FAIL with its reason, never a silent pass
        R.say(False, "the run completed: " + str(e).splitlines()[0][:200])
    finally:
        R.say(not errs, f"errors: 0 page errors {errs[:2]}")
        b.close()
        srv.terminate()
    return R


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pages", nargs="+")
    ap.add_argument("--size", action="append", default=[])
    ap.add_argument("--shots", default="")
    a = ap.parse_args()
    shots = Path(a.shots) if a.shots else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    runs = []
    with sync_playwright() as pl:
        for p in a.pages:
            for s in a.size or ["820x1180", "1180x820"]:
                w, h = map(int, s.split("x"))
                runs.append(run(pl, Path(p), w, h, shots))
    bad = [x for r in runs for x in r.bad]
    print(f"\nQ542 TABLET: {sum(r.n for r in runs) - len(bad)} OK / {len(bad)} FAIL")
    for x in bad:
        print("  FAIL " + x[:420])
    print("Q542_TABLET_FAIL" if bad else "Q542_TABLET_OK")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
