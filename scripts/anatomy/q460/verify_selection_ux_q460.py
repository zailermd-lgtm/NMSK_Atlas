"""Q460: anatomy selection UX on the two Base pages -- Delete / Insert, HIDE beside FADE, the emphasis strip with the fade strength, systems kept
whole out of the fade, and a nerve's proximal / distal continuation.

Owner (2026-12-13, translated): "When I click on a structure, DELETE should make it disappear, and clicking again lets me choose another tissue.
INSERT brings it back. Also list this in the guidance." / "When clicking a nerve, there should be an option in ADJACENT to mark the distal and/or
proximal continuation of those nerves." / "For every selection of an organ there must be the option to HIDE, right next to FADE." / "... easy to
highlight them against a FADE of all the others, including control of the transparency strength, and to mark WHOLE SYSTEMS for emphasis, taking
them out of the FADE."

  A  real pointer + keyboard: a click on the model selects the frontmost structure X; Delete (focus on the page, not in a field) hides X (the
     engine's one-by-one hide: the "hidden" chip lists it), the card closes; the same pixel now picks another structure Y and a click selects
     Y; Insert brings X back; Delete on a marked set hides them all and clears the marks; Undo / Redo of a Delete; Shift+Insert brings back
     everything hidden one by one; Delete typed in the search box hides nothing; the keyboard entry is in the guidance (Controls) with its
     folded "i" and in the circled-i drawer; the "Del / Ins" hint is in the selection box (desktop pointer only).
  B  HIDE beside FADE: the selection box's main row and its emphasis strip, the name card (when Fade is shown, Hide sits beside it), the fade
     box of the innervation mode, of the injection plan card and of the attachments panel (each [Fade others][Hide others]); a real press on
     "Hide others" hides the others (the "hidden" chip lists it) and Undo takes it back.
  C  the emphasis strip: Fade others, the strength slider and the number box (state + the drawn opacity of an "other" muscle and pixels);
     keep whole: marking the biceps + "skeleton & joints" kept -> every bone of the page is drawn as the layers say while other muscles, skin
     and fat are faded; un-keeping fades the bones again; a preset; Hide others + keep (kept not hidden); Undo / Redo of a keep; kept after
     a reload (preferences).
  D  a nerve's continuation (the Adjacent row under the name and the card's ADD menu): sciatic -> distal marks tibial + common fibular,
     the count is the badge, the one-tap Undo restores; median (its page mesh) -> proximal marks the lateral root and the lateral cord;
     a nerve outside the registry is greyed with its reason.
  python3 scripts/anatomy/q460/verify_selection_ux_q460.py <built page dir> [--size 1400x800] [--part ABCD] [--keep-copy]
     -> Q460_UX_OK / Q460_UX_FAIL n     (the page dir is copied to /dev/shm/q460v/<name> with this checkout's viewer code injected)
"""
from __future__ import annotations

import importlib.util
import io
import json
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q321"))
import verify_quickcard_q321 as Q          # noqa: E402  (Q.V = serve / route / open_page / ERRS)
from playwright.sync_api import sync_playwright  # noqa: E402
import numpy as np                        # noqa: E402
from PIL import Image                     # noqa: E402


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def _cut(t: str, a: str, b: str) -> str:
    i = t.index(a); j = t.index(b, i) + len(b)
    return t[i:j]


def engine_patch(text: str) -> str:
    """the three Q460 pieces of the Base template that sit outside the synced blocks: the engine adaptor's hide hooks, the keyboard entry of
    the guidance, the circled-i drawer's keyboard section -- pasted into a page built before them (or left as they are)"""
    t = (REPO / "viewer/zan_atlas.template.html").read_text(encoding="utf-8")
    a0, a1 = "      clearHover:function(){ hovered = null; need = true; },\n", "      resetEngine:function(){\n"
    new = _cut(t, a0 + "      /* Q460", a1)
    if new not in text:
        old = a0 + a1
        if text.count(old) != 1:
            raise SystemExit("adaptor anchor not found once")
        text = text.replace(old, new)
    li0 = "      <li><code>Esc</code> clears the selection; <code>r</code> resets the camera.</li>\n"
    li = _cut(t, li0 + '      <li id="q460-keys"', "</p></li>\n")
    if 'id="q460-keys"' not in text:
        if text.count(li0) != 1:
            raise SystemExit("guidance anchor not found once")
        text = text.replace(li0, li)
    b0 = "      /* the cut face keeps its fat whatever the 3-D state is; this reports exactly the predicate the patched builder uses */\n"
    blk = _cut(t, "      /* Q460: the keyboard, behind the circled i", "      }});\n")
    if "NMSKInfo.add({key:\"keys\"" not in text:
        if text.count(b0) != 1:
            raise SystemExit("drawer anchor not found once")
        text = text.replace(b0, blk + b0)
    return text


def page_copy(src: Path) -> Path:
    dst = Path("/dev/shm/q460v") / src.name
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    mods = [_load(n, REPO / "scripts" / (n + ".py")) for n in ("sync_q227", "sync_quickcard_q321", "sync_q298")]
    for f in src.iterdir():
        if f.suffix == ".html":
            text = f.read_text(encoding="utf-8")
            for m in mods:
                text = m.render(text)
            (dst / f.name).write_text(engine_patch(text), encoding="utf-8")
        else:
            (dst / f.name).symlink_to(f.resolve())
    return dst


CANVAS = """() => { const c = document.getElementById('view'); const r = c.getBoundingClientRect(); return {x: r.left, y: r.top, w: r.width, h: r.height}; }"""
FIND = """([fx0, fx1, fy0, fy1]) => { const c = document.getElementById('view').getBoundingClientRect(), H = window.__q334; const out = [];
  for (let fy = fy0; fy <= fy1 + 1e-9; fy += 0.04) for (let fx = fx0; fx <= fx1 + 1e-9; fx += 0.04) {
    const x = c.width * fx, y = c.height * fy, id = H.pickAt(x, y);
    /* Q499: only a point well inside the model (its 4 neighbours 12 px away also hit), so that hiding the front structure
       leaves one behind it; at the silhouette's edge there is nothing behind and the next click rightly selects nothing */
    if (id && [[12, 0], [-12, 0], [0, 12], [0, -12]].every(([dx, dy]) => H.pickAt(x + dx, y + dy))) out.push([c.left + x, c.top + y, id]); }
  return out; }"""
PICK = """([x, y]) => { const c = document.getElementById('view').getBoundingClientRect(); return window.__q334.pickAt(x - c.left, y - c.top); }"""
HID = """(id) => { const c = NMSKShowAll.chips().map(x => x.key); return {chip: c.indexOf('hideone') >= 0, chips: c}; }"""


def main() -> int:
    a = sys.argv[1:]
    src = Path(a[0]); w, h = 1400, 800
    if "--size" in a:
        w, h = [int(x) for x in a[a.index("--size") + 1].split("x")]
    part = a[a.index("--part") + 1] if "--part" in a else "ABCD"
    phone = w <= 460
    d = page_copy(src)
    tag = f"{src.name} {w}x{h}"
    bad = 0

    def say(ok, msg):
        nonlocal bad
        print(("  OK   " if ok else "  FAIL ") + msg, flush=True)
        bad += 0 if ok else 1
        return ok

    with sync_playwright() as pl:
        if phone:
            srv, port = Q.V.serve(d)
            b = pl.chromium.launch(args=Q.V.ARGS, executable_path="/opt/pw-browsers/chromium")
            ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, has_touch=True, is_mobile=True)
            # Q499: the first-visit guide (Q462) opened its step card over the picked pixel on the second tap; it is not what is tested here
            ctx.add_init_script("try { localStorage.setItem('nmsk.q462.guide', JSON.stringify({hint: false, tour: 'done'})); } catch (e) {}")
            pg = ctx.new_page(); pg.on("pageerror", lambda e: Q.V.ERRS.append("page error: " + str(e))); pg.route("**/*", Q.V.route)
            html = sorted(d.glob("atlas_viewer*.html"))[0]
            pg.goto(f"http://127.0.0.1:{port}/{html.name}", wait_until="load", timeout=240000)
            pg.wait_for_function("window.NMSKQ301 && window.NMSKSelectCtl", timeout=240000)
            try:
                pg.wait_for_selector('.mw-tile[data-mode="anat"]', timeout=120000)
                pg.evaluate("() => document.querySelector('.mw-tile[data-mode=\"anat\"]').click()"); pg.wait_for_timeout(2500)
            except Exception:
                pass
        else:
            srv, b, pg = Q.V.open_page(pl, d, w, h)
        try:
            Q.wait_ready(pg)
            pg.wait_for_function("window.NMSKSysMap && NMSKSysMap.ready()", timeout=60000)
            ev = pg.evaluate

            def reset():
                ev("() => { const C = NMSKSelectCtl; NMSKShowAll.clearAll(); C.clear(); ['skeletal','muscular','nervous','arteries','veins','vascular','integument','adipose','fascial','lymphatic','visceral'].forEach(k => C.setKeep(k, false)); C.setFade(0.15); if (window.NMSKQuick) NMSKQuick.close(); NMSKHistory.commit(); }")
                pg.wait_for_timeout(500)

            def blur():
                ev("() => { if (document.activeElement && document.activeElement.blur) document.activeElement.blur(); }")

            def click_at(x, y):
                if phone:
                    pg.touchscreen.tap(x, y)
                else:
                    pg.mouse.click(x, y)
                pg.wait_for_timeout(900)

            def press_el(sel):
                r = ev("(s) => { const e = document.querySelector(s); if (!e || !e.getClientRects().length) return null; e.scrollIntoView({block: 'center'}); const q = e.getBoundingClientRect(); return [q.left + q.width / 2, q.top + q.height / 2, q.width, q.height]; }", sel)
                if not r or r[2] < 2:
                    return False
                click_at(r[0], r[1])
                return True

            reset()
            # ---------------- A: Delete / Insert ----------------
            if "A" in part:
                cands = ev(FIND, [0.30, 0.70, 0.25, 0.75])
                X = None
                for x, y, i in cands:
                    blur(); click_at(x, y)
                    cur = ev("() => NMSKQuick.current()")
                    if cur == i:
                        X = (x, y, i); break
                    ev("() => NMSKQuick.close()")
                if not say(X is not None, f"A a click on the model selects the frontmost structure ({X and X[2]})"):
                    raise SystemExit(1)
                x, y, xid = X
                blur(); pg.keyboard.press("Delete"); pg.wait_for_timeout(900)
                s1 = ev("(id) => ({hid: NMSKSelectCtl.state().deleted, card: NMSKQuick.current(), list: (NMSKShowAll.present('hideone'), NMSKShowAll.popState())})", xid)
                ev("() => NMSKShowAll.popClose()")
                say(s1["card"] is None and xid in s1["list"]["ids"] and s1["list"]["key"] == "sa:hideone",
                    f"A Delete hid {xid}: the card closed ({s1['card']}), the 'hidden' chip lists it ({s1['list']['n']} listed)")
                y2 = ev(PICK, [x, y])
                say(y2 != xid, f"A the same pixel now picks another structure ({y2})")
                blur(); click_at(x, y)
                cur2 = ev("() => NMSKQuick.current()")
                say(y2 is not None and cur2 == y2, f"A the next click selects that one ({cur2})")
                blur(); pg.keyboard.press("Insert"); pg.wait_for_timeout(900)
                back = ev("(id) => NMSKShowAll.chips().map(x => x.key).indexOf('hideone') < 0", xid)
                # Q499: the card opened by the second tap is taller (Q495 action row) and the camera reframes above it, so the
                # pixel may now show another place; the structure is found again wherever it is now drawn
                def where(i):
                    for cx, cy, ci in ev(FIND, [0.05, 0.95, 0.05, 0.95]):
                        if ci == i:
                            return cx, cy
                    return None
                p2 = where(xid)
                say(back and ev("() => NMSKSelectCtl.state().deleted") == 0 and p2 is not None, f"A Insert brought {xid} back (picked again at {p2})")
                # undo / redo of a Delete
                ev("() => { NMSKQuick.close(); NMSKHistory.commit(); }"); pg.wait_for_timeout(700)
                p3 = where(xid) or (x, y)
                blur(); click_at(*p3)
                pg.keyboard.press("Delete"); pg.wait_for_timeout(700)
                hid1 = ev(HID, xid)["chip"]
                ev("() => NMSKHistory.undo()"); pg.wait_for_timeout(700)
                hid2 = ev(HID, xid)["chip"]
                ev("() => NMSKHistory.redo()"); pg.wait_for_timeout(700)
                hid3 = ev(HID, xid)["chip"]
                say(hid1 and not hid2 and hid3, f"A a Delete is one Undo step (hidden {hid1} -> undo {hid2} -> redo {hid3})")
                blur(); pg.keyboard.press("Shift+Insert"); pg.wait_for_timeout(700)
                say(not ev(HID, xid)["chip"], "A Shift+Insert brings back everything hidden one by one")
                # a marked set
                ids2 = [i for _, _, i in cands if i != xid][:0]
                two = ev("""(ex) => { const L = NMSKSysMap.ids('muscular').filter(i => /biceps_brachii|deltoid/i.test(i)).slice(0, 2); NMSKSelectCtl.markIds(L, true, true); NMSKHistory.commit(); return L; }""", xid)
                pg.wait_for_timeout(500); blur()
                pg.keyboard.press("Delete"); pg.wait_for_timeout(800)
                s2 = ev("(L) => ({marks: NMSKSelectCtl.state().marks.length, hidden: (NMSKShowAll.present('hideone'), NMSKShowAll.popState().ids)})", two)
                ev("() => NMSKShowAll.popClose()")
                say(len(two) == 2 and s2["marks"] == 0 and all(i in s2["hidden"] for i in two), f"A Delete on a marked set hides all {len(two)} ({two}) and clears the marks ({s2['marks']})")
                pg.keyboard.press("Insert"); pg.wait_for_timeout(700)
                say(not ev(HID, xid)["chip"], "A Insert brings the marked set back")
                # never while typing
                ev("() => { NMSKQuick.close(); NMSKHistory.commit(); }")
                blur(); click_at(x, y)
                sel_now = ev("() => NMSKQuick.current()")
                typed = ev("""() => { let s = document.getElementById('search'); if (s) s.focus();
                  if (!s || document.activeElement !== s) { s = document.createElement('input'); s.type = 'text'; s.id = 'q460-probe'; s.style.cssText = 'position:fixed;left:4px;top:4px;z-index:99999;width:80px'; document.body.appendChild(s); s.focus(); }
                  return document.activeElement === s ? s.id : false; }""")
                pg.keyboard.press("Delete"); pg.wait_for_timeout(600)
                say(typed and sel_now and not ev(HID, xid)["chip"], f"A Delete typed in the search box hides nothing (focused {typed}, selected {sel_now})")
                blur(); ev("() => { NMSKQuick.close(); const p = document.getElementById('q460-probe'); if (p) p.remove(); }")
                # guidance + drawer + hint
                g = ev("""() => { const li = document.getElementById('q460-keys'); const i = li && (li.querySelector('.ibx-a') || li.closest('.ibx'));
                  NMSKInfo.open && NMSKInfo.open('keys'); const sec = document.getElementById('qi-keys');
                  const out = {li: !!li, he: li ? /Delete/.test(li.textContent) && /Insert/.test(li.textContent) && /מקלדת/.test(li.textContent) : false, i: !!i,
                    drawer: !!sec && /Insert/.test(sec.textContent), dri: !!(sec && sec.querySelector('.ibx-a'))};
                  NMSKInfo.close && NMSKInfo.close(); return out; }""")
                say(g["li"] and g["he"] and g["i"] and g["drawer"], f"A the keyboard entry: in the guidance with its folded i, in the circled-i drawer ({json.dumps(g)})")
                ev("() => { NMSKSelectCtl.markIds([NMSKSysMap.ids('muscular')[0]], true, true); NMSKSelectCtl.openPanel(); NMSKHistory.commit(); }"); pg.wait_for_timeout(600)
                kh = ev("() => { const e = document.getElementById('ssp-keyhint'); if (!e) return null; return {txt: e.textContent, shown: getComputedStyle(e).display !== 'none' && e.getClientRects().length > 0, fine: matchMedia('(hover:hover) and (pointer:fine)').matches}; }")
                say(kh is not None and "Del" in kh["txt"] and kh["shown"] == kh["fine"], f"A the hint '{kh and kh['txt']}' is shown only with a desktop pointer ({json.dumps(kh)})")
                reset()
            # ---------------- B: HIDE beside FADE ----------------
            if "B" in part:
                ev("() => { NMSKSelectCtl.markIds([NMSKSysMap.ids('muscular').find(i => /biceps_brachii/.test(i))], true, true); NMSKSelectCtl.openPanel(); NMSKHistory.commit(); }"); pg.wait_for_timeout(700)
                adj = ev("""() => { const n = (s) => document.querySelector(s); const h = n('#ss-panel .ssp-main [data-a="hide"]'), f = n('#ss-panel .ssp-main [data-a="fade"]');
                  const eh = n('#ssp-emph [data-a="e-hide"]'), ef = n('#ssp-emph [data-a="e-fade"]');
                  return {main: !!(h && f && (h.nextElementSibling === f || f.nextElementSibling === h)), emph: !!(eh && ef && (ef.nextElementSibling === eh || eh.nextElementSibling === ef)),
                    emphShown: !!(n('#ssp-emph') && n('#ssp-emph').getClientRects().length)}; }""")
                say(adj["main"] and adj["emph"] and adj["emphShown"], f"B the selection box: Hide beside Fade in the main row and in the emphasis strip ({json.dumps(adj)})")
                card = ev("""() => { const id = NMSKSelectCtl.state().marks[0]; NMSKQuick.open(id); const p = NMSKQuick.prefs(); const sh = Object.assign({}, p.show, {fade: true, hide: false}); NMSKQuick.set('show', sh);
                  const h = document.querySelector('.qc [data-qc="hide"]'), f = document.querySelector('.qc [data-qc="fade"]');
                  const r = {hide: !!h && !h.hidden, fade: !!f && !f.hidden, next: !!(h && f && h.nextElementSibling === f)}; NMSKQuick.set('show', p.show); NMSKQuick.close(); return r; }""")
                say(card["hide"] and card["fade"] and card["next"], f"B the name card: with Fade shown, Hide sits beside it ({json.dumps(card)})")
                # the modes' boxes
                for mode, box in (("inn", ".inn-ctl .ssfb"), ("inj", ".mc-right .ssfb")):
                    ok = ev(f"() => {{ try {{ const c = document.getElementById('mw-close'); if (c) c.click(); NMSKModes.enter('{mode}'); }} catch (e) {{ return false; }} return NMSKModes.current() === '{mode}'; }}")
                    pg.wait_for_timeout(2500)
                    if not ok:
                        say(False, f"B mode {mode} entered"); continue
                    if mode == "inj":
                        ev("""() => { const T = NMSKClinicalTool; let i = T.recs.findIndex(r => /biceps brachii/i.test(r.name)); if (i < 0) i = 0; T.planPick(i); }""")
                    else:
                        ev("""() => { const C = NMSKSelectCtl, ids = C.othersIds(); C.markIds([ids.find(i => /biceps|deltoid/i.test(i)) || ids[0]], true, true); C.setGroup('oth', 'fade', true); NMSKHistory.commit(); }""")
                    pg.wait_for_timeout(1200)
                    bx = ev(f"""() => {{ const b = document.querySelector('{box}'); if (!b) return null; const f = b.querySelector('[data-fbact="fade"]'), h = b.querySelector('[data-fbact="hide"]');
                      return {{shown: !b.hidden && b.getClientRects().length > 0, beside: !!(f && h && f.nextElementSibling === h), kp: !!b.querySelector('.sskp'), num: !!b.querySelector('[data-fb="fadeN"]')}}; }}""")
                    say(bx and bx["shown"] and bx["beside"] and bx["num"], f"B mode {mode}: its fade box carries [Fade others][Hide others] side by side and the number box ({json.dumps(bx)})")
                    if mode == "inn":
                        ev(f"() => {{ const e = document.querySelector('{box} [data-fbact=\"hide\"]'); if (e) e.scrollIntoView({{block: 'nearest'}}); NMSKHistory.commit(); }}")
                        pressed = press_el(f"{box} [data-fbact=\"hide\"]")
                        st = ev("() => ({oth: NMSKSelectCtl.state().oth, chip: NMSKShowAll.chips().map(x => x.key).indexOf('hidegrp') >= 0, box: !document.querySelector('.inn-ctl .ssfb').hidden})")
                        ev("() => { NMSKHistory.commit(); NMSKHistory.undo(); }"); pg.wait_for_timeout(600)
                        st2 = ev("() => NMSKSelectCtl.state().oth")
                        say(pressed and st["oth"] == "hide" and st["chip"] and st["box"] and st2 == "fade",
                            f"B a real press on 'Hide others' (innervation): others {st['oth']}, the chip lists it {st['chip']}, the box stays {st['box']}; Undo -> {st2}")
                    ev("() => NMSKModes.exit()"); pg.wait_for_timeout(1500)
                    reset()
                att = ev("""() => { const A = window.NMSKAttach || null; return A ? Object.keys(A).slice(0, 30) : null; }""")
                bxa = ev("""() => { const b = document.querySelector('.att-fb'); if (!b) return null; const f = b.querySelector('[data-fbact="fade"]'), h = b.querySelector('[data-fbact="hide"]'); return {beside: !!(f && h && f.nextElementSibling === h)}; }""")
                if bxa is None:
                    opened = ev("""() => { const A = window.NMSKAttach; if (!A) return false; try { A.open(); } catch (e) { return false; } return true; }""")
                    pg.wait_for_timeout(1500)
                    bxa = ev("""() => { const b = document.querySelector('.att-fb'); if (!b) return null; const f = b.querySelector('[data-fbact="fade"]'), h = b.querySelector('[data-fbact="hide"]'); return {beside: !!(f && h && f.nextElementSibling === h)}; }""")
                say(bxa is not None and bxa["beside"], f"B the attachments panel's fade box: [Fade others][Hide others] side by side ({bxa}; api {att})")
                ev("() => { const A = window.NMSKAttach; try { A && A.close && A.close(); } catch (e) {} }")
                reset()
            # ---------------- C: emphasis strip, strength, keep whole ----------------
            if "C" in part:
                info = ev("""() => { const M = NMSKSysMap, mus = M.ids('muscular'), bic = mus.filter(i => /^biceps_brachii/.test(i) || /biceps_brachii/.test(i)).slice(0, 2);
                  NMSKSelectCtl.markIds(bic, true, true); NMSKSelectCtl.openPanel(); NMSKHistory.commit(); return {bic: bic, nb: M.ids('skeletal').length}; }""")
                pg.wait_for_timeout(700)
                press_el('#ssp-emph [data-a="e-fade"]')
                LOOK = """() => { const C = NMSKSelectCtl, M = NMSKSysMap, set = new Set(C.state().marks); const cnt = (k, want) => { const L = M.ids(k).filter(i => !set.has(i)); return [L.filter(i => C.look(i) === want).length, L.length]; };
                  return {bone: cnt('skeletal', ''), boneF: cnt('skeletal', 'fade'), mus: cnt('muscular', 'fade'), skin: cnt('integument', 'fade'), fat: cnt('adipose', 'fade'), musH: cnt('muscular', 'hide'), skinH: cnt('integument', 'hide'), boneH: cnt('skeletal', 'hide'),
                    oth: C.state().oth, fade: C.state().fade, keep: C.state().keep, mA: C.fadeAlpha('muscle')}; }"""
                l0 = ev(LOOK)
                say(l0["oth"] == "fade" and l0["mus"][0] == l0["mus"][1] and l0["mus"][1] > 50, f"C 'Fade others' from the emphasis strip: others faded ({l0['mus'][0]}/{l0['mus'][1]} other muscles faded)")
                # the strength: slider (input events = live) and the number box; pixels
                def shot():
                    r = ev(CANVAS)
                    ev("() => { document.querySelectorAll('#ss-panel,.qc,#sa-bar,#q8-float').forEach(e => e.style.opacity = '0'); }"); pg.wait_for_timeout(700)
                    png = pg.screenshot(clip={"x": r["x"], "y": r["y"], "width": min(r["w"], w - r["x"]), "height": min(r["h"], h - r["y"])})
                    ev("() => { document.querySelectorAll('#ss-panel,.qc,#sa-bar,#q8-float').forEach(e => e.style.opacity = ''); }")
                    return np.asarray(Image.open(io.BytesIO(png)).convert("RGB")).astype(np.int16)
                p15 = shot()
                ev("""() => { const s = document.querySelector('#ssp-fade [data-fb="fade"]'); s.value = '20'; s.dispatchEvent(new Event('input', {bubbles: true})); }""")      # Q464: the box reads TRANSPARENCY: 20 % = opacity 0.80
                pg.wait_for_timeout(600)
                live = ev("() => NMSKSelectCtl.state().fade")
                ev("""() => { const s = document.querySelector('#ssp-fade [data-fb="fade"]'); s.dispatchEvent(new Event('change', {bubbles: true})); }""")
                p80 = shot()
                dpx = float((np.abs(p80 - p15).max(axis=2) > 12).mean())
                l1 = ev(LOOK)
                say(abs(live - 0.80) < 0.006 and abs(l1["mA"] - 0.80) < 0.006 and dpx > 0.01,
                    f"C the strength slider is live: fade {live}, an other muscle drawn at {l1['mA']}, {dpx*100:.1f} % of the figure's pixels changed")
                nb = ev("""() => { const n = document.querySelector('#ssp-fade [data-fb="fadeN"]'); return n ? n.value : null; }""")
                ok_n = False
                if nb is not None:
                    pg.fill('#ssp-fade [data-fb="fadeN"]', "60"); pg.keyboard.press("Enter"); pg.wait_for_timeout(500)      # 60 % transparency = opacity 0.40
                    ev("""() => { const n = document.querySelector('#ssp-fade [data-fb="fadeN"]'); n.dispatchEvent(new Event('change', {bubbles: true})); n.blur(); }""")
                    pg.wait_for_timeout(400)
                    ok_n = abs(ev("() => NMSKSelectCtl.state().fade") - 0.40) < 0.006
                say(nb == "20" and ok_n, f"C the number box follows the slider ({nb}) and typing 60 (% transparency) sets the level ({ev('() => NMSKSelectCtl.state().fade')})")
                # keep whole: skeleton & joints
                ev("() => NMSKHistory.commit()")
                kdiag = ev("""() => { const k = document.querySelector('#ssp-keep'), c = document.querySelector('#ssp-keep [data-keep="skeletal"]');
                  return {box: !!k, hidden: k ? k.hidden : null, chips: k ? k.querySelectorAll('[data-keep]').length : 0, rect: c ? [c.getBoundingClientRect().left, c.getBoundingClientRect().top, c.getBoundingClientRect().width] : null,
                    offer: NMSKSelectCtl.keepOffer().length, at: c ? (() => { const q = c.getBoundingClientRect(); const e = document.elementFromPoint(q.left + q.width / 2, q.top + q.height / 2); return e ? (e.className || e.tagName) : null; })() : null}; }""")
                kp = press_el('#ssp-keep [data-keep="skeletal"]')
                print("     keep diag:", json.dumps(kdiag), "pressed", kp, "keep", ev("() => NMSKSelectCtl.state().keep"), "kept(bone0)", ev("() => [NMSKSysMap.ids('skeletal')[0], NMSKSelectCtl.keepOf(NMSKSysMap.ids('skeletal')[0]), NMSKSelectCtl.kept(NMSKSysMap.ids('skeletal')[0]), NMSKSelectCtl.look(NMSKSysMap.ids('skeletal')[0])]"), flush=True)
                l2 = ev(LOOK)
                say(l2["keep"] == ["skeletal"] and l2["bone"][0] == l2["bone"][1] and l2["bone"][1] > 100 and l2["mus"][0] == l2["mus"][1] and l2["skin"][0] == l2["skin"][1] and l2["fat"][0] == l2["fat"][1],
                    f"C biceps marked + 'skeleton & joints' kept: every bone drawn as the layers say ({l2['bone'][0]}/{l2['bone'][1]}), other muscles {l2['mus'][0]}/{l2['mus'][1]}, skin {l2['skin'][0]}/{l2['skin'][1]}, fat {l2['fat'][0]}/{l2['fat'][1]} faded")
                pkp = shot()
                dk = float((np.abs(pkp - shot()).max(axis=2) > 12).mean())
                ev("() => NMSKHistory.undo()"); pg.wait_for_timeout(600)
                l3 = ev(LOOK)
                ev("() => NMSKHistory.redo()"); pg.wait_for_timeout(600)
                l4 = ev(LOOK)
                say(l3["keep"] == [] and l3["boneF"][0] == l3["boneF"][1] and l4["keep"] == ["skeletal"], f"C keep is one Undo step (undo: keep {l3['keep']}, bones faded {l3['boneF'][0]}/{l3['boneF'][1]}; redo: {l4['keep']})")
                pbk = shot()
                press_el('#ssp-keep [data-keep="skeletal"]')
                l5 = ev(LOOK)
                pnb = shot()
                dpx2 = float((np.abs(pbk - pnb).max(axis=2) > 12).mean())
                say(l5["keep"] == [] and l5["boneF"][0] == l5["boneF"][1] and dpx2 > 0.002, f"C un-keeping fades the bones again ({l5['boneF'][0]}/{l5['boneF'][1]}; {dpx2*100:.2f} % of pixels changed, noise {dk*100:.2f} %)")
                press_el('#ssp-keep [data-kpre="mlb"]')
                l6 = ev(LOOK)
                say(sorted(l6["keep"]) == ["muscular", "skeletal"] and l6["bone"][0] == l6["bone"][1] and ev("() => NMSKSysMap.ids('muscular').filter(i => !NMSKSelectCtl.isMarked(i) && NMSKSelectCtl.look(i) !== '').length") == 0,
                    f"C preset 'muscles + ligaments + bones': keep {l6['keep']}, bones and muscles out of the fade, skin {l6['skin'][0]}/{l6['skin'][1]} faded")
                press_el('#ssp-keep [data-kpre="bones"]')
                press_el('#ssp-emph [data-a="e-hide"]')
                l7 = ev(LOOK)
                say(l7["oth"] == "hide" and l7["keep"] == ["skeletal"] and l7["boneH"][0] == 0 and l7["skinH"][0] == l7["skinH"][1] and l7["musH"][0] == l7["musH"][1],
                    f"C 'Hide others' + bones kept: bones not hidden ({l7['boneH'][0]} hidden), skin {l7['skinH'][0]}/{l7['skinH'][1]} and muscles {l7['musH'][0]}/{l7['musH'][1]} hidden")
                ar = ev("""() => { const o = NMSKSelectCtl.keepOffer().map(x => x.key); return o; }""")
                say("arteries" in ar and "veins" in ar and "vascular" in ar, f"C the chips offered: {ar}")
                if not phone and src.name == "viewer_zan_atlas":
                    Q.reload(pg); Q.wait_ready(pg); pg.wait_for_function("window.NMSKSysMap && NMSKSysMap.ready()", timeout=60000)
                    kr = ev("() => NMSKSelectCtl.state().keep")
                    say(kr == ["skeletal"], f"C keep whole is a preference: after a reload {kr}")
                reset()
            # ---------------- D: nerve continuation ----------------
            if "D" in part:
                def cont(nid, key):
                    ev(f"() => {{ NMSKSelectCtl.clear(); window.__q334.select('{nid}'); NMSKHistory.commit(); }}"); pg.wait_for_timeout(600)
                    pg.wait_for_function(f"() => {{ const L = NMSKQuick.cont('{nid}'); return L && !L.some(x => x.key === 'cont-load'); }}", timeout=30000)
                    pg.wait_for_timeout(1000)
                    items = ev(f"() => NMSKQuick.cont('{nid}').map(x => ({{key: x.key, off: !!x.off, badge: x.badge || null, why: x.why || null}}))")
                    row = ev("() => { const r = document.getElementById('q8-cont'); return r && !r.hidden && r.getClientRects().length ? [...r.querySelectorAll('[data-cont]')].map(b => b.getAttribute('data-cont')) : null; }")
                    pressed = press_el(f'#q8-cont [data-cont="{key}"]')
                    pg.wait_for_timeout(500)
                    m = ev("() => NMSKSelectCtl.state().marks")
                    return items, row, pressed, m
                for nid, key, want in (("sciatic_n_r", "cont-dn", ["tibial_n_r", "common_fibular_n_r"]), ("zan_muscular_branches_of_median_nerve_r", "cont-up", ["median_n_lateral_root_r", "brachial_cord_lateral_r"])):
                    items, row, pressed, m = cont(nid, key)
                    it = [x for x in items if x["key"] == key]
                    badge = int(it[0]["badge"]) if it and it[0]["badge"] else -1
                    say(row is not None and pressed and all(x in m for x in want) and len(m) == badge,
                        f"D {nid} -> {key}: the Adjacent row offers {row}; marked {len(m)} (badge {badge}) incl. {want}: {[x for x in want if x in m]}")
                    st = ev("() => { const u = document.getElementById('qc-cont-undo'); return !!u; }")
                    ev("() => { const u = document.getElementById('qc-cont-undo'); if (u) u.click(); }"); pg.wait_for_timeout(600)
                    m2 = ev("() => NMSKSelectCtl.state().marks")
                    say(st and len(m2) == 0, f"D the one-tap Undo takes the marking back ({len(m2)} marked)")
                both = ev("() => { const L = NMSKQuick.cont('sciatic_n_r'); const b = L.find(x => x.key === 'cont-both'), u = L.find(x => x.key === 'cont-up'), d = L.find(x => x.key === 'cont-dn'); return [b && b.badge, u && u.badge, d && d.badge, L.find(x => x.key === 'cont-src').why]; }")
                say(both[0] and both[3] and "plexus_groups.json" in both[3] and "convention" in both[3].lower(), f"D sciatic: both {both[0]} (proximal {both[1]}, distal {both[2]}); the source and our rule are named: '{(both[3] or '')[:120]}...'")
                nod = ev("""() => { const L = NMSKSysMap.ids('nervous'); for (const id of L) { const c = NMSKQuick.cont(id); if (c && c.some(x => x.key === 'cont-nodata')) return [id, c.find(x => x.key === 'cont-nodata').why]; } return null; }""")
                say(nod is not None and nod[1] and "registry" in nod[1], f"D a nerve outside the registry is greyed with its reason ({nod and nod[0]}: '{nod and nod[1][:90]}')")
                ad = ev("""() => { NMSKQuick.open('sciatic_n_r'); const it = NMSKQuick.addItems(); const a = it.find(x => x.key === 'adj'), c = it.find(x => x.key === 'cont'); NMSKQuick.close();
                  return {cont: !!c, inAdj: !!(a && a.items && a.items.some(x => /^adj-cont-/.test(x.key)))}; }""")
                say(ad["cont"] and ad["inAdj"], f"D the card's ADD menu carries it too (own entry {ad['cont']}, first rows of Adjacent tissues {ad['inAdj']})")
                reset()
            errs = [e for e in Q.V.ERRS if "page error" in e]
            say(not errs, f"no page errors ({errs[:2]})")
        finally:
            b.close(); srv.kill()
    print(("Q460_UX_OK" if not bad else f"Q460_UX_FAIL {bad}") + f"  [{tag}, part {part}]", flush=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
