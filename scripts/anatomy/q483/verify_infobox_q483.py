#!/usr/bin/env python3
"""Q483 check: every explanation text is a collapsible box with an arrow at its side and a width handle, and the scan pane of a phone shows ONE picture.

Owner (2026-12-25, translated): "all explanation text, expansions and the like must be a collapsible window, for example with a small arrow button
at the side, plus the option to change the width of the window that opens"; "on a phone it is better to switch to one picture instead of nine".

    flock /tmp/nmsk_browser.lock python3 scripts/anatomy/q483/verify_infobox_q483.py <viewer dir> --tag M [--size 390x844 ...] [--only inn,scan]

Per screen (default 1400x800, 390x844, 360x640, 844x390), for every module that carries an explanation:
  - its box is there (looked up by the box's own key), folded on a phone / as its rule says on a desktop, the row >= 40 px on a phone, the arrow at the row's end;
  - one real tap on the arrow flips aria-expanded and shows / hides the text; opened, the text is not clipped and not covered;
  - every heading row shows its whole title and its badges (Q489: at 360-390 px the titles were cut with an ellipsis);
  - the honesty words of a folded text are on its row as badges (the topics of the information drawers name them in their titles;
    the attachments' how-to only links to its own "measured / convention" topic);
  - no explanation is left loose: no visible paragraph of >= LOOSE characters outside a box (warnings, data and the opened information excepted: ALLOW);
  - folded, every control of the module that is on the screen is reachable; with the text at its widest, no control of the panel is under it;
  - desktop and landscape: a drag of the handle changes the width by the drag, never under 160 px nor over 70 % of the screen (or the panel's own width where that is more); arrow keys work; a double click resets.
Then: folded state and width survive a reload, and work for the visit when the browser's storage throws; the scan pane shows 1 picture on a
phone (the step button and the grid reach the others) and 9 on a desktop. Negative control: the build before the round must fail."""
import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / "scripts/anatomy/q461"), str(REPO / "scripts/anatomy/q482"), str(REPO / "scripts/anatomy/q319")]
import q461lib as L                                                    # noqa: E402
import verify_phone_sheets_q482 as Q                                   # noqa: E402
import verify_search_q319 as V                                         # noqa: E402
from playwright.sync_api import sync_playwright                        # noqa: E402

LOOSE = 110
CLICK = "() => document.getElementById('%s').click()"
MODE = "() => { NMSKModes.hide(); NMSKModes.enter('%s'); }"
INNPICK = "() => { const q = document.querySelector('.inn-q'); q.value = 'pectoralis major'; q.dispatchEvent(new Event('input', {bubbles:true})); }"
OPENALL = "() => document.querySelectorAll('%s').forEach(d => { d.open = true; })"
# name, open (list of (js, ms)), container, keys of the boxes to exercise, leave
MODS = [
    ("tour", [("() => NMSKTips.tour(0)", 600)], "#nmsk-tour", ["tour"], "() => NMSKTips.tour(false)"),
    ("inn", [(MODE % "inn", 6000)], ".inn-side", ["inn-rule", "inn-info"], None),
    ("inn card", [(INNPICK, 900), ("() => document.querySelector('.inn-res button').click()", 1500)], ".inn-side", ["inn-rule"], "() => NMSKModes.exit()"),
    ("scan mode", [(MODE % "us", 7000), (OPENALL % "#us-menu details.us-mg", 500)], ".mm-side", ["us-src"], "() => NMSKModes.exit()"),
    ("injection", [(MODE % "inj", 5000), ("() => { const b = document.querySelector('.mc-pick .mc-res button'); if (b) b.click(); }", 5000)], ".mc-right", ["inj-src|inj-hint|inj-how|note", "inj-rule"], "() => NMSKModes.exit()"),
    ("systems", [(CLICK % "qg-systems", 1500)], "#q301-sheet", ["help", "qg-sub"], None),
    ("muscles & nerves", [("() => NMSKMuscleAccess.open()", 900)], ".nm-mxa", ["mx"], None),
    ("info", [("() => NMSKInfo.open()", 1200)], "#q301-info", ["info:qi-resets"], None),
    ("attachments", [("() => NMSKAttach.open()", 1500)], "#nm-att", ["att-hint"], None),
    ("library", [("() => NMSKLibrary.open()", 1200)], "#nm-lib", ["lib-hint"], None),
    ("settings", [("() => NMSKLayout.open()", 1200), (OPENALL % "#q382-panel details", 400)], "#q382-panel", ["set"], None),
    ("labels", [(CLICK % "t-labels", 1500)], "#lab-panel", ["lab-help"], CLICK % "t-labels"),
    ("pose", [(CLICK % "qg-pose", 1800)], "#pose-panel", ["pose", "pose-help"], CLICK % "qg-pose"),
    ("needle", [(CLICK % "t-needle", 1500), ("() => { document.getElementById('needle-panel').classList.remove('ncl-collapsed'); const d = document.getElementById('ncl-notes'); if (d) d.open = true; }", 500)], "#needle-panel", ["note"], CLICK % "t-needle"),
    ("CT / MR", [(CLICK % "t-imaging", 3500)], "#img-root", [], None),
    ("CT / MR info", [(CLICK % "t-imaging", 3500), ("() => { const i = document.querySelector('.img-info'); i.classList.add('show'); }", 500)], ".img-info", ["img-info"], "() => document.querySelector('.img-info').classList.remove('show')"),
    ("scan", [(CLICK % "t-ultrasound", 4000)], "#us-root", ["us-hint"], None),
    ("scan info", [(CLICK % "t-ultrasound", 4000), ("() => { const i = document.querySelector('.us-info'); i.classList.add('show'); }", 500)], ".us-info", ["us-info"], "() => document.querySelector('.us-info').classList.remove('show')"),
    ("about", [("() => document.getElementById('modal').classList.add('open')", 900)], "#modal .sheet", ["about"], "() => document.getElementById('modal').classList.remove('open')"),
]
# visible and long on purpose: a warning, a result, a data line, the text of the item itself (never an explanation of the tool)
ALLOW = ".q411-warn,.q367-bad,.q367-own,.ncl-disc,[aria-live],[role=status],.inn-kv,.inn-path,.inn-conf,.inn-list,.inn-band,.inn-sub,.att-list,.ncl-status,.us-status,.img-status,table,pre,.licence,.nt-b,button,label,select,.img-read,.us-read,.lb-hint,[data-q367-missing],[data-q381]"
PICK = """([sel, keys]) => { const R = [...document.querySelectorAll(sel)].filter(e => e.getClientRects().length)[0]; if (!R) return {root:false};
  document.querySelectorAll('[data-vq]').forEach(e => e.removeAttribute('data-vq')); const K = keys.split('|');
  const L = [...R.querySelectorAll('.ibx')].concat(R.matches('.ibx') ? [R] : []).filter(b => { const k = b.getAttribute('data-ibx') || ''; return K.some(q => k === q || k.startsWith(q + ':') || k.startsWith(q + '#')) && b.getClientRects().length && b.checkVisibility(); });
  const b = L[0]; if (!b) return {root:true, n:0, all:[...R.querySelectorAll('.ibx')].map(x => x.getAttribute('data-ibx')).slice(0, 12)}; b.setAttribute('data-vq', '1');
  b.querySelector('.ibx-a').scrollIntoView({block:'center'}); return {root:true, n:L.length, key:b.getAttribute('data-ibx')}; }"""
READ = r"""() => { const b = document.querySelector('[data-vq]'); if (!b) return null; const a = b.querySelector(':scope > .ibx-h > .ibx-a, :scope > .ibx-a'), p = b.querySelector(':scope > .ibx-p'), t = p.querySelector('.ibx-b'), h = p.querySelector(':scope > .ibx-w'), v = a.querySelector('.ibx-v');
  const r = e => { const q = e.getBoundingClientRect(); return {l:q.left, t:q.top, r:q.right, b:q.bottom, w:q.width, h:q.height}; }, A = r(a), P = r(p), H = r(h), W = r(v), rtl = getComputedStyle(a).direction === 'rtl';
  const hit = (x, y) => { const e = document.elementFromPoint(x, y); return !!e && (a === e || a.contains(e)); }, vis = P.w > 0 && P.h > 0 && (p.checkVisibility ? p.checkVisibility() : true);
  const T = t.textContent, HON = [/(^|[^t]\s|[^\s])simulat(ed|ion)|סימולצי/i, /recalled|unverified|לא אומת|לא מאומת/i, /rule-based|מבוסס-כלל/i, /kinematic approximation/i, /our (own )?convention|מוסכמה שלנו/i, /not clinical|לא הנחיה קלינית|לא המלצה/i];
  return {open:a.getAttribute('aria-expanded'), a:A, p:P, h:H, shown:vis && t.getBoundingClientRect().height > 4, handle:H.w > 0 && getComputedStyle(h).display !== 'none', hit:hit((W.l + W.r) / 2, (W.t + W.b) / 2), end:rtl ? W.l - A.l : A.r - W.r,
    clip:t.scrollWidth > t.clientWidth + 2 || t.scrollHeight > t.clientHeight + 2, vw:innerWidth, vh:innerHeight, side:b.getAttribute('data-side'), ctl:p.id && a.getAttribute('aria-controls') === p.id,
    honest:HON.some(x => x.test(T)), badges:[...a.querySelectorAll('.ibx-g > i')].filter(i => i.getClientRects().length).map(i => i.textContent), len:T.trim().length, x:(W.l + W.r) / 2, y:(W.t + W.b) / 2}; }"""
LOOSEJS = """([sel, allow, min]) => { const R = [...document.querySelectorAll(sel)].filter(e => e.getClientRects().length)[0]; if (!R) return [];
  return [...R.querySelectorAll('p,div,li,span')].filter(e => { if (!e.getClientRects().length || e.closest('.ibx') || e.closest(allow) || (e.checkVisibility && !e.checkVisibility({checkOpacity:true, checkVisibilityCSS:true}))) return false;
    const own = [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent.trim()).join(' '); return own.length >= min; }).map(e => (e.id || e.className || e.tagName) + ': ' + e.textContent.trim().slice(0, 60)); }"""
COVER = """([sel]) => { const R = [...document.querySelectorAll(sel)].filter(e => e.getClientRects().length)[0], b = document.querySelector('[data-vq]'), p = b.querySelector('.ibx-p'), bad = []; let n = 0;
  R.querySelectorAll('button,select,summary,input,a[href]').forEach(e => { if (p.contains(e) || !e.checkVisibility()) return; const r = e.getBoundingClientRect(); if (r.width < 8 || r.height < 8 || r.top < 0 || r.bottom > innerHeight || r.left < 0 || r.right > innerWidth) return;
    const x = r.left + r.width / 2, y = r.top + r.height / 2; for (let c = e.parentElement; c && c !== document.body; c = c.parentElement) if (getComputedStyle(c).overflowY !== 'visible') { const q = c.getBoundingClientRect(); if (y < q.top || y > q.bottom || x < q.left || x > q.right) return; }      /* scrolled out of its own list: not on the screen */
    n++;
    const h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); if (h && p.contains(h)) bad.push((e.id || e.className || e.tagName) + ''); }); return {n, bad}; }"""
# Q489: a heading row whose words do not fit (cut with an ellipsis, or badges running past the row)
CUTT = """([sel]) => { const R = [...document.querySelectorAll(sel)].filter(e => e.getClientRects().length)[0]; if (!R) return [];
  return [...R.querySelectorAll('.ibx-a')].filter(a => a.getClientRects().length && a.checkVisibility()).filter(a => { const t = a.querySelector('.ibx-t'), r = a.getBoundingClientRect(); if (!t) return false; const g = [...a.querySelectorAll('.ibx-g > i')].map(i => i.getBoundingClientRect());
    return t.scrollWidth > t.clientWidth + 1 || t.scrollHeight > t.clientHeight + 2 || g.some(q => q.left < r.left - 1 || q.right > r.right + 1); }).map(a => a.closest('.ibx').getAttribute('data-ibx') + ': ' + a.querySelector('.ibx-t').textContent.slice(0, 50)); }"""
PICS = "() => [...document.querySelectorAll('.us-views .us-view')].filter(v => { const r = v.getBoundingClientRect(); return r.width > 4 && r.height > 4; }).length"


class Run(Q.Run):
    pass


def opener(pl, d, w, h, errs, phone):
    if phone:
        return L.open_phone(pl, d, w, h, errs)
    srv, port = V.serve(d); b = pl.chromium.launch(args=V.ARGS, executable_path="/opt/pw-browsers/chromium")
    ctx = b.new_context(viewport={"width": w, "height": h}); pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append("page error: " + str(e))); pg.route("**/*", V.route)
    ctx.add_init_script("try{sessionStorage.setItem('nmsk.mode.v1','{\"choice\":\"anat\"}')}catch(e){}")
    pg.goto(f"http://127.0.0.1:{port}/index.html", wait_until="domcontentloaded", timeout=180000); ready(pg)
    return srv, b, ctx, pg


def ready(pg):
    pg.wait_for_function("() => window.NMSKModes && window.NMSKSelectCtl && window.NMSKAttach && window.NMSKHistory && NMSKHistory.active()", timeout=240000); pg.wait_for_timeout(6000)
    pg.evaluate("() => { const x = document.querySelector('.mw-tile[data-mode=\"anat\"]'); if (x && x.getClientRects().length) x.click(); }"); pg.wait_for_timeout(1500)


def tap(pg, phone, x, y):
    (pg.touchscreen.tap if phone else pg.mouse.click)(x, y); pg.wait_for_timeout(260)


GRIP = """() => { const h = document.querySelector('[data-vq] > .ibx-p > .ibx-w'); if (!h) return null; const at = () => { const r = h.getBoundingClientRect(), x = r.left + r.width / 2; for (let y = Math.max(r.top, 0) + 3; y < Math.min(r.bottom, innerHeight); y += 6) { const e = document.elementFromPoint(x, y); if (e === h) return [x, y]; } return null; };
  let p = at(); if (!p) { document.querySelector('[data-vq] .ibx-a').scrollIntoView({block:'start'}); p = at(); } if (!p) { h.scrollIntoView({block:'nearest'}); p = at(); } return p; }"""


def grip(pg):
    """where a finger can take the handle (scrolling the panel to it as a user would); -9, -9: nowhere"""
    p = pg.evaluate(GRIP); pg.wait_for_timeout(200); return pg.evaluate(GRIP) or p or [-9, -9]


def drag(pg, r, dx):
    x, y = grip(pg)
    pg.mouse.move(x, y); pg.mouse.down(); pg.mouse.move(x + dx / 2, y, steps=4); pg.mouse.move(x + dx, y, steps=4); pg.mouse.up(); pg.wait_for_timeout(250)


def goto(pg, steps):
    for js, ms in steps:
        pg.evaluate(js); pg.wait_for_timeout(ms)


def box(R, pg, phone, name, sel, key, default):
    f = pg.evaluate(PICK, [sel, key])
    if not f.get("n"):
        R.say(False, f"{name}: a box '{key}' in {sel} ({f})"); return
    pg.wait_for_timeout(350); tag = f"{name} / {f['key']}"; r = pg.evaluate(READ)
    R.say(r["ctl"] and 0 <= r["end"] <= 16 and (not phone or r["a"]["h"] >= 39.5), f"{tag}: the row has its arrow at the end ({r['end']:.0f} px from the edge), {r['a']['h']:.0f} px high, names its text")
    if default is not None and phone:
        R.say(r["open"] == default, f"{tag}: starts {'open' if default == 'true' else 'folded'} on a phone (aria-expanded {r['open']})")
    for _ in range(2):                                     # there and back, by the arrow
        pg.evaluate("() => document.querySelector('[data-vq] .ibx-a').scrollIntoView({block:'center'})"); pg.wait_for_timeout(200)
        a = pg.evaluate(READ); tap(pg, phone, a["x"], a["y"]); c = pg.evaluate(READ)
        R.say(a["hit"] and c["open"] != a["open"] and c["shown"] == (c["open"] == "true"), f"{tag}: one tap on the arrow {a['open']} -> {c['open']}, text {'shown' if c['shown'] else 'hidden'} (reachable {a['hit']})")
        if c["open"] == "true":
            R.say(not c["clip"] and c["p"]["w"] >= 100, f"{tag}: the open text is not clipped ({c['p']['w']:.0f} x {c['p']['h']:.0f} px, {c['len']} characters)")
        else:
            R.say(not c["honest"] or bool(c["badges"]) or key.startswith(("info", "about", "us-info", "img-info", "att-hint")), f"{tag}: folded, its honesty words stay on the row {c['badges']}")
            o = pg.evaluate(COVER, [sel]); R.say(not o["bad"], f"{tag}: folded, {o['n']} controls of the panel are free {o['bad'][:4]}")
    r = pg.evaluate(READ)
    if r["open"] != "true":
        pg.evaluate("() => document.querySelector('[data-vq] .ibx-a').scrollIntoView({block:'center'})"); r = pg.evaluate(READ); tap(pg, phone, r["x"], r["y"])
    pg.wait_for_timeout(200); r = pg.evaluate(READ); upright = phone and r["vh"] > r["vw"]
    if upright:
        R.say(not r["handle"], f"{tag}: an upright phone has the whole width and no handle"); tap(pg, phone, *[pg.evaluate(READ)[k] for k in "xy"]); return
    st = pg.evaluate("k => NMSKInfoBox.state().filter(x => x.key === k)[0]", f["key"]); mx = st["max"] or 0
    if mx <= 200:
        R.say(True, f"{tag}: no room for a wider text ({mx} px), no handle needed"); return
    R.say(r["handle"], f"{tag}: the open text has its width handle on the {r['side']} edge")
    if not r["handle"]:
        return
    out = -1 if r["side"] == "l" else 1; w0 = r["p"]["w"]; grow = w0 + 60 <= mx; d = 60 if grow else -60
    if not grow and w0 - 60 < 160:
        d = 0
    if d:
        drag(pg, r, out * d); c = pg.evaluate(READ); R.say(abs(c["p"]["w"] - (w0 + d)) <= 12, f"{tag}: a drag of {d} px changes the width {w0:.0f} -> {c['p']['w']:.0f} px"); R.say(not c["clip"], f"{tag}: not clipped at that width")
    c = pg.evaluate(READ); drag(pg, c, out * 1500); c = pg.evaluate(READ); lim = max(0.7 * c["vw"], w0)
    R.say(c["p"]["w"] <= lim + 2 and c["p"]["l"] >= -1 and c["p"]["r"] <= c["vw"] + 1, f"{tag}: widest {c['p']['w']:.0f} px <= 70 % of the screen or the panel ({lim:.0f}), inside it")
    o = pg.evaluate(COVER, [sel]); R.say(not o["bad"], f"{tag}: at its widest it covers none of the panel's {o['n']} controls {o['bad'][:4]}")
    drag(pg, c, -out * 1500); c = pg.evaluate(READ); R.say(158 <= c["p"]["w"] <= 176, f"{tag}: narrowest {c['p']['w']:.0f} px (160)")
    pg.evaluate("() => document.querySelector('[data-vq] .ibx-w').focus()"); pg.keyboard.press("ArrowLeft" if out < 0 else "ArrowRight"); pg.wait_for_timeout(120); k = pg.evaluate(READ)
    R.say(10 <= k["p"]["w"] - c["p"]["w"] <= 22, f"{tag}: an arrow key widens it by {k['p']['w'] - c['p']['w']:.0f} px")
    pg.mouse.dblclick(*grip(pg)); pg.wait_for_timeout(250); c = pg.evaluate(READ)
    R.say(abs(c["p"]["w"] - w0) <= 3, f"{tag}: a double click brings the panel's width back ({c['p']['w']:.0f} px)")


def pictures(R, pg, phone, where):
    n = pg.evaluate(PICS); R.say(n == (1 if phone else 9), f"{where}: {n} picture(s) (wanted {1 if phone else 9})")
    if not phone or n != 1:
        return
    g = pg.evaluate("() => { const b = document.querySelector('.us-gridb'); if (!b || !b.getClientRects().length) return null; const r = b.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2, e = document.elementFromPoint(x, y); return {x, y, w:r.width, h:r.height, hit:!!e && (e === b || b.contains(e))}; }")
    R.say(bool(g) and g["hit"] and min(g["w"], g["h"]) >= 39.5, f"{where}: a grid button of 40 px on the picture ({g})")
    if not g:
        return
    tap(pg, True, g["x"], g["y"]); pg.wait_for_timeout(500); n = pg.evaluate(PICS); R.say(n == 9, f"{where}: the grid button shows all ({n})")
    p = pg.evaluate("() => { const s = NMSKUltrasound.state().sel, v = [...document.querySelectorAll('.us-views .us-view')].filter(e => +e.getAttribute('data-i') !== s && e.getClientRects().length)[2], r = v.getBoundingClientRect(); return {i:+v.getAttribute('data-i'), x:r.left + r.width / 2, y:r.top + r.height / 2}; }")
    pg.wait_for_timeout(1500); tap(pg, True, p["x"], p["y"]); pg.wait_for_timeout(900); s, n = pg.evaluate("() => NMSKUltrasound.state().sel"), pg.evaluate(PICS); R.say(n == 1 and s == p["i"], f"{where}: a tap on picture {p['i'] + 1} brings it alone ({n} shown, #{s + 1})")
    pg.evaluate("() => NMSKUltrasound.set({sel: 0})"); pg.wait_for_timeout(500)


def keep(R, pg, phone, throws):
    """the folded state and the width: over a reload, or (storage throwing) over closing and opening the panel"""
    say = "storage throws: " if throws else "reload: "; name, steps, sel, keys, leave = [m for m in MODS if m[0] == "attachments"][0]
    goto(pg, steps); f = pg.evaluate(PICK, [sel, keys[0]])
    if not f.get("n"):
        R.say(False, say + f"no box in {sel}"); return
    pg.wait_for_timeout(300); a = pg.evaluate(READ); tap(pg, phone, a["x"], a["y"]); b = pg.evaluate(READ); want = b["open"]; w = None
    if want == "true" and b["handle"]:
        pg.evaluate("k => NMSKInfoBox.width(k, 330)", f["key"]); w = pg.evaluate(READ)["p"]["w"]
    elif b["vw"] > b["vh"]:                                 # closed by the tap (desktop): set the width too, it must come back with the box
        pg.evaluate("k => { NMSKInfoBox.set(k, true); NMSKInfoBox.width(k, 330); }", f["key"]); w = pg.evaluate(READ)["p"]["w"]; pg.evaluate("k => NMSKInfoBox.set(k, false)", f["key"])
    pg.evaluate(Q.CLOSE); pg.wait_for_timeout(500)
    if not throws:
        pg.reload(wait_until="domcontentloaded", timeout=180000); ready(pg)
    goto(pg, steps); pg.evaluate(PICK, [sel, keys[0]]); pg.wait_for_timeout(300); c = pg.evaluate(READ)
    R.say(c["open"] == want and want != a["open"], say + f"the box comes back {'open' if want == 'true' else 'folded'} ({c['open']})")
    if w:
        pg.evaluate("k => NMSKInfoBox.set(k, true)", f["key"]); pg.wait_for_timeout(200); c = pg.evaluate(READ); R.say(abs(c["p"]["w"] - w) <= 4, say + f"and its width with it ({w:.0f} -> {c['p']['w']:.0f} px)")
    pg.evaluate("() => NMSKInfoBox.reset()"); pg.evaluate(Q.CLOSE)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dir"); ap.add_argument("--tag", default="M"); ap.add_argument("--size", nargs="*", default=["1400x800", "390x844", "360x640", "844x390"]); ap.add_argument("--only"); ap.add_argument("--shots")
    A = ap.parse_args(); d = Path(A.dir).resolve(); only = A.only.split(",") if A.only else None; bad = n = 0
    with sync_playwright() as pl:
        for size in A.size:
            w, h = map(int, size.split("x")); phone, errs = w <= 900, []; R = Run(A.tag, w, h, A.shots); srv, b, ctx, pg = opener(pl, d, w, h, errs, phone)
            try:
                for name, steps, sel, keys, leave in MODS:
                    if only and name not in only:
                        continue
                    try:
                        if name != "inn card":
                            pg.evaluate(Q.CLOSE); pg.wait_for_timeout(300)
                        goto(pg, steps); loose = pg.evaluate(LOOSEJS, [sel, ALLOW, LOOSE]); R.say(not loose, f"{name}: no loose explanation of {LOOSE}+ characters {loose[:4]}")
                        cut = pg.evaluate(CUTT, [sel]); R.say(not cut, f"{name}: every heading row shows its whole title and badges {cut[:6]}")
                        if A.shots:
                            pg.screenshot(path=f"{A.shots}/{A.tag}_{w}x{h}_{name.replace(' ', '').replace('/', '')}.png")
                        for key in keys:
                            box(R, pg, phone, name, sel, key, ("true" if key == "tour" else "false") if name != "inn card" else None)
                        if name in ("scan", "scan mode"):
                            pictures(R, pg, phone, name)
                    except Exception as e:                  # noqa: BLE001 -- one module's failure must not hide the others
                        R.say(False, f"{name}: {type(e).__name__} {str(e)[:140]}")
                    if leave and not (name == "inn" and not only):
                        try:
                            pg.evaluate(leave); pg.wait_for_timeout(1200 if "Modes" in leave else 300)
                        except Exception as e:              # noqa: BLE001
                            R.say(False, f"{name}: leaving it: {str(e)[:100]}")
                if not only or "keep" in only:
                    pg.evaluate(Q.CLOSE); pg.evaluate("() => { try { NMSKInfoBox.reset(); } catch (e){} }")
                    for throws in (False, True):
                        try:
                            if throws:
                                ctx.add_init_script("try{ const f = function(){ throw new Error('storage off'); }; Storage.prototype.setItem = f; Storage.prototype.getItem = f; }catch(e){}"); pg.reload(wait_until="domcontentloaded", timeout=180000); ready(pg)
                            keep(R, pg, phone, throws)
                        except Exception as e:              # noqa: BLE001
                            R.say(False, f"keep ({'storage throws' if throws else 'reload'}): {type(e).__name__} {str(e)[:140]}")
            finally:
                b.close(); srv.terminate()
            R.say(not errs, f"no page error {errs[:2]}"); bad += len(R.bad); n += R.n
            print(f"--- {A.tag} {size}: {R.n - len(R.bad)}/{R.n}", flush=True)
    print(f"{'Q483_INFOBOX_OK' if not bad else 'Q483_INFOBOX_FAIL'} {A.tag}: {n - bad}/{n}"); return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
