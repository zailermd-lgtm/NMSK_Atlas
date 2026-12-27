#!/usr/bin/env python3
"""Q482: on a phone no module hides the body, and its commonest controls are one tap away.

    python3 scripts/anatomy/q482/verify_phone_sheets_q482.py <page dir> [<page dir> ...] [--sizes 390x844,360x640,844x390] [--only inn,us,...] [--shots DIR]

Every module (the four workspace modes and the anatomy screen's own panels) x every size, with touch. Per module:
  size    the sheet as it opens: at most 40 % of the height (a phone held sideways: at most 45 % of the width)
  body    the body stays visible: at least 55 % of the screen is the 3-D canvas and nothing over it (an 8 px grid of elementFromPoint, the
          element a tap there would reach; what is drawn ON the model counts as the model: structure labels, pose rings, attachment tags and
          the transducer's own pad, the same list the Q410 figure-window rule leaves alone; the first-visit card counts as over it). Four modules show an IMAGE first by nature (scan
          mode, comparison, the CT / MR and scan panes): the picture and the canvas count together there, and the two modes must show
          >= 55 % canvas after ONE tap on their 3-D switch
  pic     in the CT / MR and scan panes the picture itself takes at least 35 % of the pane (it was a strip under four lines of text)
  ctl     the module's commonest controls: inside the screen, not covered (elementFromPoint at the centre), >= 40 px, without a scroll
  undo    with something hidden by the user and the sheet open, "Show all" stays in reach (a small row under the bar; the body >= 50 % then)
  more    (Q489) the "More room" handle stands above its sheet: 0 px2 of the sheet and no control under it, as opened and grown once
  hint    the first-visit card (left open on purpose) covers no part of the sheet
  size3   the title row's tap goes peek > half > full > peek, "-" folds to a <= 48 px row that keeps the title and the close, a drag snaps
  pick    a tap on the body while in the peek selects; the sheet stays in the peek and shows the result
The numbers 40 / 45 / 55 % / 40 px are the round's own acceptance limits (UI conventions). Exit 1 when anything fails: the build before the
round (regen/r20) must fail."""
import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q461"))
import q461lib as L            # noqa: E402
from playwright.sync_api import sync_playwright            # noqa: E402

VIS = """(ids) => { let n = 0, k = 0; const S = ids.concat(['lab-layer', 'pz-rings', 'att-tags', 'us-hdl']).map(i => document.getElementById(i)).filter(Boolean);
  const t = document.getElementById('nmsk-tour'), q = t && t.getClientRects().length ? t.getBoundingClientRect() : null;       /* taps pass through the first-visit card, so it is taken off by its box */
  for (let y = 4; y < innerHeight; y += 8) for (let x = 4; x < innerWidth; x += 8){ n++; if (q && x > q.left && x < q.right && y > q.top && y < q.bottom) continue; const e = document.elementFromPoint(x, y); if (e && S.some(s => s === e || s.contains(e))) k++; }
  return Math.round(1000 * k / n) / 10; }"""
BOX = """(s) => { const e = [...document.querySelectorAll(s)].filter(e => { const r = e.getBoundingClientRect(), c = getComputedStyle(e); return r.width > 2 && r.height > 2 && c.visibility !== 'hidden'; })[0];
  if (!e) return null; const r = e.getBoundingClientRect(); return {l:r.left, t:r.top, w:Math.min(r.right, innerWidth) - Math.max(r.left, 0), h:Math.min(r.bottom, innerHeight) - Math.max(r.top, 0), vw:innerWidth, vh:innerHeight}; }"""
CTL = """(sels) => sels.map(s => { const all = [...document.querySelectorAll(s)].filter(e => e.getClientRects().length); if (!all.length) return s + ': not shown';
  const e = all[0], r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
  if (r.left < -1 || r.top < -1 || r.right > innerWidth + 1 || r.bottom > innerHeight + 1) return s + ': off the screen (' + Math.round(r.left) + ',' + Math.round(r.top) + ' ' + Math.round(r.width) + 'x' + Math.round(r.height) + ')';
  const h = document.elementFromPoint(x, y); if (!h || !(h === e || e.contains(h))) return s + ': covered by ' + (h ? (h.id || h.className || h.tagName) : '-');
  if (Math.max(r.width, 0) < 39.5 || (r.height < 39.5 && e.type !== 'range')) return s + ': ' + Math.round(r.width) + 'x' + Math.round(r.height) + ' px'; return null; }).filter(Boolean)"""
FREE = """(s) => { const p = [...document.querySelectorAll(s)].filter(e => e.getClientRects().length)[0]; if (!p) return 0;
  return [...p.querySelectorAll('button,select,summary,input,a[href]')].filter(e => { const r = e.getBoundingClientRect(); if (r.width < 8 || r.height < 8 || r.top < 0 || r.bottom > innerHeight + 1 || r.left < 0 || r.right > innerWidth + 1) return false;
    const h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return h && (h === e || e.contains(h) || (e.labels && [...e.labels].some(l => l.contains(h)))); }).length; }"""
TOUR = """(s) => { const t = document.getElementById('nmsk-tour'), p = [...document.querySelectorAll(s)].filter(e => e.getClientRects().length)[0]; if (!t || !p || !t.getClientRects().length) return 0;
  const a = t.getBoundingClientRect(), b = p.getBoundingClientRect(); return Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)) * Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top)); }"""
MORE = """(s) => { const g = document.getElementById('q406-grow'), p = [...document.querySelectorAll(s)].filter(e => e.getClientRects().length)[0]; if (!g || g.hidden || !g.getClientRects().length || !p) return null;
  const a = g.getBoundingClientRect(), ov = b => Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)) * Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top)), h = document.elementFromPoint(a.left + a.width / 2, a.top + a.height / 2);
  return {ov: Math.round(ov(p.getBoundingClientRect())), on: a.left >= 0 && a.top >= 0 && a.right <= innerWidth && (h === g || g.contains(h)), gap: Math.round(p.getBoundingClientRect().top - a.bottom),
    ctl: [...document.querySelectorAll('button,select,input,summary,a[href]')].filter(e => e !== g && e.checkVisibility({checkVisibilityCSS: true, checkOpacity: true}) && !e.closest('#lab-layer,#att-tags,#pz-rings') && ov(e.getBoundingClientRect()) > 4 && !e.closest('#nmsk-tour')).map(e => e.id || e.className || e.tagName).slice(0, 4)}; }"""
CLOSE = """() => { [() => NMSKGroups.close(), () => NMSKQuick.close(), () => NMSKInfo.close(), () => NMSKAttach.close(), () => NMSKLibrary.close(), () => NMSKLayout.close(), () => NMSKMuscleAccess.close(),
  () => NMSKImaging.close(), () => NMSKUltrasound.close(), () => NMSKReference.close(), () => NMSKSelectCtl.clear()].forEach(f => { try { f(); } catch (e){} }); }"""

MODES = {
    "inn": (".inn-side", [".inn-side .inn-q", "[data-layer=myo]", "[data-layer=derm]", "[data-layer=cut]", ".inn-side [data-by=root]", ".inn-side [data-by=plexus]", ".inn-side [data-by=nerve]", "#mxa-mb"]),
    "us": (".mm-side", [".mm-side .mm-play", ".mm-side .us-stp", ".mm-side [data-q479-scrub]", ".mm-side select[aria-label='בדיקה נפוצה']", ".mm-side .mm-sl input[type=range]", ".mm-swap-btn"]),
    "inj": (".mc-pick", [".mc-pick .mc-search", ".mc-pick .mc-res button", ".mc-pick .mc-close", ".mc-pick .q367-start-entry"]),
    "cmp": (".mm-foot", [".mm-foot .mb-tog", ".mm-foot .mb-tog:nth-child(3)", ".mm-foot .mm-ref", ".mm-3dm"]),
}
Q = "() => document.getElementById('%s').click()"
PANELS = [            # name, open, the box, close again (None: CLOSE does it), what counts as the picture
    ("selection", "() => { const C = NMSKSelectCtl; C.markIds(C.othersIds().filter(i => /deltoid|biceps|pectoralis/i.test(i)).slice(0, 3), true, true); }", "#ss-panel", None, []),
    ("search", Q % "qg-mark", "#q301-sheet", None, []), ("systems", Q % "qg-systems", "#q301-sheet", None, []), ("dissection", Q % "qg-cut", "#q301-sheet", None, []),
    ("imaging menu", Q % "qg-imaging", "#q301-sheet", None, []), ("muscles & nerves", "() => NMSKMuscleAccess.open()", ".nm-mxa", None, []),
    ("info", "() => NMSKInfo.open()", "#q301-info", None, []), ("attachments", "() => NMSKAttach.open()", "#nm-att", None, []), ("library", "() => NMSKLibrary.open()", "#nm-lib", None, []),
    ("settings", "() => NMSKLayout.open()", "#q382-panel", None, []), ("labels", Q % "t-labels", "#lab-panel", Q % "t-labels", []), ("pose", Q % "qg-pose", "#pose-panel", Q % "qg-pose", []),
    ("needle", Q % "t-needle", "#needle-panel", Q % "t-needle", []), ("CT / MR", Q % "t-imaging", "#img-root", None, ["img-root"]), ("scan", Q % "t-ultrasound", "#us-root", None, ["us-root"]),
    ("reference", Q % "t-reference", "#ref-root", None, []),
]


class Run:
    def __init__(self, tag, w, h, shots):
        self.tag, self.w, self.h, self.side, self.shots, self.bad, self.n = tag, w, h, w > h, shots, [], 0

    def say(self, ok, what):
        self.n += 1
        if not ok:
            self.bad.append(what)
        print(("ok    " if ok else "FAIL  ") + f"[{self.tag} {self.w}x{self.h}] {what}", flush=True)

    def size(self, pg, name, sel, pics, lim=55):
        b, v = pg.evaluate(BOX, sel), pg.evaluate(VIS, ["view"] + pics)
        if not b:
            self.say(False, f"{name}: its sheet {sel} is not shown"); return
        s = 100 * (b["w"] / b["vw"] if self.side else b["h"] / b["vh"])
        self.say(s <= (45.5 if self.side else 40.5), f"{name} size: {s:.0f} % of the {'width' if self.side else 'height'}")
        self.say(v >= lim, f"{name} body: {v} % visible")
        ov = pg.evaluate(TOUR, sel)
        self.say(ov < 1, f"{name} hint: card over the sheet {ov:.0f} px2")

    def shot(self, pg, name):
        if self.shots:
            pg.screenshot(path=str(self.shots / f"{self.tag}_{self.w}x{self.h}_{name.replace(' ', '').replace('/', '')}.png"))


def tap_body(pg, fx=0.5, fy=0.42, dx=0.0):            # dx: a part of the canvas height, as the figure's own width is
    r = pg.evaluate("() => { const r = document.getElementById('view').getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }")
    pg.touchscreen.tap(r[0] + r[2] * fx + r[3] * dx, r[1] + r[3] * fy); pg.wait_for_timeout(1200)


def drag(pg, x, y, dx, dy):
    c = pg.context.new_cdp_session(pg)
    c.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
    for i in range(1, 9):
        c.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x + dx * i / 8, "y": y + dy * i / 8}]}); pg.wait_for_timeout(16)
    c.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []}); pg.wait_for_timeout(500)


def sizes3(R, pg, name, sel):
    def ext():
        b = pg.evaluate(BOX, sel); return 0 if not b else 100 * (b["w"] / b["vw"] if R.side else b["h"] / b["vh"])
    if not pg.evaluate("() => !!document.querySelector('.mq-title')"):
        R.say(False, f"{name} size3: no title row to tap"); return
    seq = [ext()]
    for _ in range(3):
        pg.locator(".mq-title").tap(timeout=15000); pg.wait_for_timeout(450); seq.append(ext())
    R.say(seq[0] < seq[1] - 3 and seq[1] < seq[2] - 3 and abs(seq[3] - seq[0]) < 1.5, f"{name} size3: taps on the title row {[round(x) for x in seq]} %")
    pg.locator(".mq-min").tap(); pg.wait_for_timeout(450)
    b = pg.evaluate(BOX, sel); c = pg.evaluate(CTL, [".mq-title", ".mq-x"])
    R.say(bool(b) and b["h"] <= 49 and not c, f"{name} size3: folded to {b and round(b['h'])} px, title and close reachable {c}")
    pg.locator(".mq-title").tap(); pg.wait_for_timeout(450)
    t = pg.evaluate(BOX, ".mq-title")
    drag(pg, t["l"] + t["w"] / 2, t["t"] + 24, -0.12 * R.w if R.side else 0, 0 if R.side else -0.2 * R.h)
    st = pg.evaluate("() => NMSKModes.sheet().st")
    R.say(st != "peek", f"{name} size3: a drag snaps to '{st}'")
    pg.evaluate("() => NMSKModes.sheet('peek')"); pg.wait_for_timeout(400)


def modes(R, pg, only):
    for m, (sel, ctl) in MODES.items():
        if only and m not in only:
            continue
        pg.evaluate("() => NMSKModes.show()"); pg.wait_for_timeout(500)
        c = pg.evaluate(CTL, [f'.mw-tile[data-mode="{k}"]' for k in ("anat", "inj", "us", "cmp", "inn")])
        if m == "inn":
            R.shot(pg, "home"); R.say(not c, f"home: all five tiles in view, uncovered {c}")
        try:
            pg.locator(f'.mw-tile[data-mode="{m}"]').tap(timeout=15000)
        except Exception:
            R.say(False, f"{m}: its tile could not be tapped"); pg.evaluate("(m) => { NMSKModes.hide(); NMSKModes.enter(m); }", m)
        pg.wait_for_timeout(5000)
        R.shot(pg, m)
        R.size(pg, m, sel, {"us": ["us-root"], "cmp": ["us-root", "ref-root"]}.get(m, []))
        bad = pg.evaluate(CTL, ctl); R.say(not bad, f"{m} ctl: {len(ctl)} commonest controls in the first view {bad}")
        bar = pg.evaluate(CTL, ["#mb-end .hist-b", "#mb-end .hist-b:last-child", "#mb-exit-x"]); R.say(not bar, f"{m} ctl: the bar's undo / reset / close on the screen {bar}")
        if m == "inn":
            pg.evaluate("() => NMSKModes.sheet && NMSKModes.sheet('peek')")
            tap_body(pg)
            sid, sh = pg.evaluate("() => [NMSKModes.state().selected, NMSKModes.sheet ? NMSKModes.sheet() : null]"); R.shot(pg, "inn_pick")
            t = sh and pg.evaluate("() => document.querySelector('.mq-t').textContent + ' | ' + document.querySelector('.mq-s').textContent")
            R.say(bool(sid) and bool(sh) and sh["st"] == "peek" and bool(sh["sub"]), f"inn pick: tapped the body -> {sid}; sheet {sh and sh['st']}; shows '{t}'")
            v = pg.evaluate(VIS, ["view"]); R.say(v >= 55, f"inn body after the tap: {v} % visible")
        if m == "us":
            if pg.evaluate("() => !!document.querySelector('.mm-swap-btn')") and not pg.evaluate(CTL, [".mm-swap-btn"]):
                pg.locator(".mm-swap-btn").tap(); pg.wait_for_timeout(900); R.shot(pg, "us_body")
                v = pg.evaluate(VIS, ["view"]); R.say(v >= 55, f"us body: one tap on the 3-D switch -> {v} % canvas")
                P0 = pg.evaluate("() => JSON.stringify(NMSKUltrasound.state().P)"); tap_body(pg)
                P1 = pg.evaluate("() => JSON.stringify(NMSKUltrasound.state().P)"); st = pg.evaluate("() => NMSKModes.sheet ? NMSKModes.sheet().st : null")
                R.say(P0 != P1 and st == "peek", f"us pick: a tap on the body seats the probe ({P0 != P1}), sheet {st}")
                pg.locator(".mm-swap-btn").tap(); pg.wait_for_timeout(500)
            else:
                R.say(False, "us body: no reachable 3-D switch")
        if m == "cmp":
            if not pg.evaluate(CTL, [".mm-3dm"]):
                pg.locator(".mm-3dm").tap(); pg.wait_for_timeout(900); v = pg.evaluate(VIS, ["view"]); R.say(v >= 55, f"cmp body: one tap on the 3-D switch -> {v} % canvas")
                R.shot(pg, "cmp_body"); tap_body(pg, 0.5, 0.62, -0.036)            # a thigh: the transducer sits on the trunk
                sid = pg.evaluate("() => NMSKModes.state().selected"); st = pg.evaluate("() => NMSKModes.sheet ? NMSKModes.sheet().st : null")
                R.say(bool(sid) and st == "peek", f"cmp pick: {sid}, sheet {st}")
            else:
                R.say(False, "cmp body: no reachable 3-D switch")
        if m == "inj":
            try:
                pg.locator(".mc-pick .mc-res button").first.tap(timeout=15000)
            except Exception:
                R.say(False, "inj: the first result could not be tapped"); pg.evaluate("() => document.querySelector('.mc-pick .mc-res button').click()")
            pg.wait_for_timeout(2500); R.shot(pg, "inj_target")
            R.size(pg, "inj target", ".mc-right", [])
            bad = pg.evaluate(CTL, [".mc-tgt", ".mc-right .mc-primary", ".mc-right .mc-mob .mc-sec:nth-child(1)", ".mc-right .mc-mob .mc-sec:nth-child(2)", ".mc-right .mc-mob .mc-sec:nth-child(3)"])
            R.say(not bad, f"inj target ctl: target, suggest, by hand, halo, more in the first view {bad}")
            pg.evaluate("() => document.querySelector('.mc-right .mc-primary').click()"); pg.wait_for_timeout(2500); R.shot(pg, "inj_suggest")
        sizes3(R, pg, m, {"inj": ".mc-right"}.get(m, sel))
        pg.evaluate("() => NMSKModes.exit()"); pg.wait_for_timeout(1500)
        left = pg.evaluate("() => document.querySelectorAll('.mq-sheet').length + (document.documentElement.style.getPropertyValue('--mq-h') ? 1 : 0)")
        R.say(left == 0, f"{m}: nothing of the sheet left after the exit ({left})")


def panels(R, pg, only):
    seen = 0
    for name, op, sel, cl, pics in PANELS:
        if only and name not in only:
            continue
        pg.evaluate(CLOSE); pg.wait_for_timeout(500)
        pg.evaluate("() => window.NMSKTips && NMSKTips.tour && NMSKTips.tour(0)")            # the first-visit card, open on purpose
        try:
            pg.evaluate(op)
        except Exception as e:
            R.say(False, f"{name}: did not open ({str(e)[:60]})"); continue
        pg.wait_for_timeout(2600 if pics else 1500); R.shot(pg, name)
        R.size(pg, name, sel, pics)
        if pics:
            p = pg.evaluate("(s) => { const p = document.querySelector(s), v = p.querySelector('.img-views,.us-views'); return Math.round(100 * v.getBoundingClientRect().height / p.getBoundingClientRect().height); }", sel); R.say(p >= 35, f"{name} pic: the picture takes {p} % of the pane's height")
        for k in ("as opened", "grown once"):                            # Q489
            g = pg.evaluate(MORE, sel)
            if not g:
                break
            seen += 1; R.say(g["ov"] == 0 and g["on"] and not g["ctl"] and g["gap"] <= 6, f"{name} more, {k}: the handle covers {g['ov']} px2 of its sheet, {g['gap']} px above it, reachable {g['on']}, over no control {g['ctl']}")
            if k == "as opened":
                pg.evaluate("() => document.getElementById('q406-grow').click()"); pg.wait_for_timeout(1500)
        if g:
            pg.evaluate("() => document.getElementById('q406-grow').click()"); pg.wait_for_timeout(1200); pg.evaluate("() => document.getElementById('q406-grow').click()"); pg.wait_for_timeout(1200)
        n = pg.evaluate(FREE, sel); R.say(n >= 3, f"{name} ctl: {n} controls in the first view, uncovered")
        if cl:
            pg.evaluate(cl); pg.wait_for_timeout(300)
    if not only and not R.side:
        R.say(seen >= 4, f"more: the handle was there to check ({seen} looks)")
    if not only or "undo" in only:
        pg.evaluate(CLOSE); pg.wait_for_timeout(400); pg.evaluate(PANELS[0][1]); pg.wait_for_timeout(600); pg.evaluate("() => NMSKShowAll.drive('hideone')"); pg.wait_for_timeout(1800); R.shot(pg, "undo")
        up = pg.evaluate("() => { const e = document.getElementById('ss-panel'); return !!e && e.getClientRects().length > 0; }"); bad = pg.evaluate(CTL, ["#sa-all", "#sa-bar .sa-chip .sa-x"])
        v = pg.evaluate(VIS, ["view"]); R.say(up and not bad and v >= 50, f"undo: a structure hidden, its sheet open ({up}): 'Show all' and the chip's x in reach {bad}, body {v} %")
        pg.evaluate("() => NMSKShowAll.clearAll()"); pg.wait_for_timeout(400)
    pg.evaluate(CLOSE); pg.wait_for_timeout(600); v = pg.evaluate(VIS, ["view"]); R.say(v >= 55, f"nothing open, body: {v} % visible")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dirs", nargs="+"); ap.add_argument("--sizes", default="390x844,360x640,844x390"); ap.add_argument("--only", default=""); ap.add_argument("--shots", default="")
    a = ap.parse_args(); only = [x for x in a.only.split(",") if x]; bad = n = 0
    shots = Path(a.shots) if a.shots else None
    if shots:
        shots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pl:
        for d in map(Path, a.dirs):
            for s in a.sizes.split(","):
                w, h = map(int, s.split("x")); errs = []; srv, b, ctx, pg = L.open_phone(pl, d, w, h, errs)
                R = Run("F" if "female" in d.name else "M", w, h, shots)
                try:
                    if not only or set(only) & set(MODES):
                        modes(R, pg, only)
                    if not only or set(only) - set(MODES):
                        panels(R, pg, only)
                    R.say(not errs, f"page errors {errs[:3]}")
                finally:
                    b.close(); srv.terminate()
                bad += len(R.bad); n += R.n; print(f"== {R.tag} {s}: {R.n - len(R.bad)}/{R.n}", flush=True)
    print(f"Q482 {'PASS' if not bad else 'FAIL'} {n - bad}/{n}"); return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
