"""Q409: one selection box, one Invert scope switch, one row of actions, far fewer buttons.

Owner (2026-12-01): "Too many buttons open every time I click. What should open is the selected structure or the selected structures.
I want an invert button, and according to it I can perform the actions ... in the selection area I can cancel a selection. Much fewer
buttons, and it opens scrollable."

On one page at one size:
  * a click on a structure opens only the short name card (Select, More..., its grip / menu / close) and no selection box;
  * Select on the card -> the box appears with that one chip; marking 3 -> 3 chips, each with its x;
  * Show only / Hide / Fade in both scopes (Invert off = the selected, on = all the others) set the controller's display state
    (checked through NMSKSelectCtl.state() and rule(), not pixels), a second press puts it back, Undo takes back one press;
  * Colour in both scopes colours the selected / only the others; Invert twice is the same state; the marks never change;
  * x on a chip, Clear selection and Esc deselect; Undo brings the selection back;
  * with many marks the box scrolls inside, stays within 40 % of the width (desktop) / 40 % of the height (phone), the figure keeps
    >= 60 % of the width, no horizontal page scroll;
  * the Search sheet has one "Selection" entry and no Only marked / Invert / Fade others / Hide marked / Mark buttons.

  python3 scripts/anatomy/q409/verify_selection_q409.py <page dir> [--size 1400x800]   -> Q409_SELECTION_OK / Q409_SELECTION_FAIL n
"""
import sys, json, shutil, re
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "q321"))
import verify_quickcard_q321 as Q
from playwright.sync_api import sync_playwright

CARD_LIMIT = 6          # buttons visible on the name card right after a click (Select, More..., grip, menu, close + 1 spare)
BOX_LIMIT = 20   # Q499 (owner 2026-12-28): +2, the per-window collapse button (Q496) and Fade others in the box (Q495); Q460: +2 (owner asked for Fade others + Hide others always on); Q421: + the window controls (drag handle, minimise, close)          # buttons visible in the selection box with 3 marks, More closed (x, 3 chips, Invert, 4 actions, More, Clear)
VISIBLE = """(root, all) => { const R = root ? document.querySelector(root) : document; if (!R) return [];
  return [...R.querySelectorAll('button, input[type=color], select, summary')].filter(e => { const r = e.getBoundingClientRect(); if (r.width < 2 || r.height < 2) return false;
    const s = getComputedStyle(e); if (s.visibility === 'hidden' || s.display === 'none') return false;
    for (let p = e; p; p = p.parentElement) { if (p.hidden || getComputedStyle(p).display === 'none') return false; if (p.tagName === 'DETAILS' && p !== e.parentElement && !p.open) return false; }
    return all || (r.right > 0 && r.bottom > 0 && r.left < innerWidth && r.top < innerHeight); }).map(e => (e.getAttribute('data-a') || e.getAttribute('data-qc') || e.id || e.textContent || '').trim().slice(0, 24)); }"""
ST = "() => { const s = NMSKSelectCtl.state(); return {n: s.marks.length, marks: s.marks.slice().sort(), sel: s.sel, oth: s.oth, scope: s.scope, inv: s.inverted}; }"
BOX = """() => { const p = document.getElementById('ss-panel'); if (!p) return null; const r = p.getBoundingClientRect(), b = document.getElementById('ssp-body');
  const cv = document.getElementById('view').getBoundingClientRect();
  return {shown: !p.hidden && getComputedStyle(p).display !== 'none' && !p.classList.contains('q406-fold') && r.width > 20, chips: p.querySelectorAll('.ss-chip button[data-id]').length,
    l: r.left, r: r.right, t: r.top, b: r.bottom, w: r.width, h: r.height, sh: b.scrollHeight, ch: b.clientHeight, cvw: cv.width, cvl: cv.left, cvr: cv.right,
    hscroll: document.scrollingElement.scrollWidth > innerWidth + 1, vw: innerWidth, vh: innerHeight}; }"""


def main():
    a = sys.argv[1:]; src = Path(a[0]); w, h = 1400, 800
    if "--size" in a: w, h = [int(x) for x in a[a.index("--size") + 1].split("x")]
    phone = w <= 560
    d = Q.page_copy(src, False); bad = 0

    def say(ok, msg):
        nonlocal bad
        print(("  OK   " if ok else "  FAIL ") + msg, flush=True); bad += 0 if ok else 1

    with sync_playwright() as pl:
        srv, b, pg = Q.V.open_page(pl, d, w, h)
        try:
            Q.wait_ready(pg)
            pg.evaluate("() => { NMSKSelectCtl.clear(); NMSKQuick.close(); NMSKHistory.commit(); }"); pg.wait_for_timeout(700)
            st = lambda: pg.evaluate(ST)
            box = lambda: pg.evaluate(BOX)
            idle = len(pg.evaluate(VISIBLE, None))
            say(not box()["shown"], "nothing selected: no selection box")
            # 1. one click: the short card only
            m = Q.scan(pg, r"muscle|bone|nerve|artery|vein|^[A-Z]", None, grid=12)
            pg.wait_for_timeout(900)
            card = pg.evaluate(VISIBLE, ".qc")
            added = len(pg.evaluate(VISIBLE, None)) - idle
            # Q495, owner 2026-12-28: the action row (Hide / Fade / Mark / Fade others / Show only) must be there at once, so it is not counted
            extra = [c for c in card if c not in ("Hide", "Unhide", "Fade", "Unfade", "Fade others", "Show only", "sel")]
            say(m is not None and len(extra) <= CARD_LIMIT and "sel" in card, "a click opens the short name card: %d buttons %s (limit %d), %d added on screen" % (len(card), card, CARD_LIMIT, added))
            say(not any(x in card for x in ("only", "hide", "fade")), "the card has no Show only / Hide / Fade row")
            say(not box()["shown"], "a plain click opens no selection box")
            # 2. Select on the card -> the box with one chip
            pg.click('.qc .qc-b[data-qc="sel"]'); pg.wait_for_timeout(700)
            s, bx = st(), box()
            say(s["n"] == 1 and bx["shown"] and bx["chips"] == 1, "Select on the card: 1 marked, the box shows 1 chip  %s" % json.dumps([s["n"], bx["shown"], bx["chips"]]))
            # 3. three marks
            ids = pg.evaluate("""() => { const M = (window.__ANATOMY_MANIFEST__ || {}).meshes || [], seen = {}, out = [];
              for (const re of [/biceps_brachii|biceps/i, /deltoid/i, /femur|tibia/i]) { const m = M.find(x => re.test(x.id) && !seen[x.id]); if (m) { seen[m.id] = 1; out.push(m.id); } }
              return out; }""")
            pg.evaluate("(ids) => { NMSKHistory.commit(); NMSKSelectCtl.markIds(ids, true, true, true); NMSKHistory.commit(); }", ids); pg.wait_for_timeout(700)
            pg.evaluate("() => NMSKQuick.close()"); pg.wait_for_timeout(300)
            s, bx = st(), box()
            inbox = pg.evaluate(VISIBLE, "#ss-panel")
            say(s["n"] == 3 and bx["shown"] and bx["chips"] == 3, "3 marked: the box shows 3 chips  %s" % json.dumps([s["n"], bx["chips"]]))
            say(len(inbox) <= BOX_LIMIT, "the box with 3 marks shows %d buttons (limit %d): %s" % (len(inbox), BOX_LIMIT, inbox))
            marks0 = s["marks"]
            other = pg.evaluate("(ids) => NMSKSelectCtl.othersIds().find(x => ids.indexOf(x) < 0)", ids)
            rules = lambda: pg.evaluate("([a, o]) => [NMSKSelectCtl.rule(a), NMSKSelectCtl.look(a), NMSKSelectCtl.rule(o), NMSKSelectCtl.look(o)]", [ids[0], other])
            # 4. scope x action
            WANT = {("sel", "only"): ("show", "hide"), ("oth", "only"): ("hide", "show"), ("sel", "hide"): ("hide", "show"), ("oth", "hide"): ("show", "hide"),
                    ("sel", "fade"): ("fade", "show"), ("oth", "fade"): ("show", "fade")}
            for sc in ("sel", "oth"):
                if st()["scope"] != sc:
                    pg.click("#ssp-inv"); pg.wait_for_timeout(400)
                say(st()["scope"] == sc and pg.evaluate("() => document.getElementById('ssp-inv').getAttribute('aria-pressed')") == ("true" if sc == "oth" else "false"),
                    "Invert %s: scope = %s, the button's pressed state says so" % ("on" if sc == "oth" else "off", sc))
                for k in ("only", "hide", "fade"):
                    pg.click('#ss-panel [data-a="%s"]' % k); pg.wait_for_timeout(450)
                    s = st(); r = rules()
                    ok = (s["sel"], s["oth"]) == WANT[(sc, k)] and s["marks"] == marks0
                    say(ok, "%s / %s -> selected %s, others %s (rule/look marked %s, other %s)" % (sc, k, s["sel"], s["oth"], r[:2], r[2:]))
                    pressed = pg.evaluate("(k) => document.querySelector('#ss-panel [data-a=\"' + k + '\"]').getAttribute('aria-pressed')", k)
                    say(pressed == "true", "  the %s button is shown pressed" % k)
                    pg.evaluate("() => NMSKHistory.undo()"); pg.wait_for_timeout(450)
                    s = st()
                    say((s["sel"], s["oth"]) == ("show", "show") and s["marks"] == marks0, "  Undo takes back that one press (%s/%s, %d marks)" % (s["sel"], s["oth"], s["n"]))
                    pg.click('#ss-panel [data-a="%s"]' % k); pg.wait_for_timeout(350); pg.click('#ss-panel [data-a="%s"]' % k); pg.wait_for_timeout(350)
                    s = st()
                    say((s["sel"], s["oth"]) == ("show", "show"), "  a second press puts it back")
            # Invert twice = the same state
            pg.evaluate("() => { if (NMSKSelectCtl.scope() !== 'sel') NMSKSelectCtl.setScope('sel'); }")
            pg.click('#ss-panel [data-a="fade"]'); pg.wait_for_timeout(300)
            snap0 = pg.evaluate("() => JSON.stringify([NMSKSelectCtl.snapshot(), NMSKSelectCtl.scope()])")
            pg.click("#ssp-inv"); pg.wait_for_timeout(250); pg.click("#ssp-inv"); pg.wait_for_timeout(250)
            say(pg.evaluate("() => JSON.stringify([NMSKSelectCtl.snapshot(), NMSKSelectCtl.scope()])") == snap0, "Invert twice returns to the same state (marks, display, scope)")
            pg.click('#ss-panel [data-a="fade"]'); pg.wait_for_timeout(300)
            # 5. colour, both scopes
            pg.click('#ss-panel [data-a="colour"]'); pg.wait_for_timeout(300)
            pg.click('#ssp-col .ss-col-s[data-hex="#3f7fd6"]'); pg.wait_for_timeout(400)
            cs = pg.evaluate("(ids) => { const u = NMSKSelectCtl.colourState().user; return [ids.filter(i => u[i] === '#3f7fd6').length, Object.keys(u).length]; }", ids)
            say(cs[0] == 3 and cs[1] == 3, "Colour (selected): the 3 selected are coloured, nothing else  %s" % cs)
            pg.evaluate("() => NMSKHistory.undo()"); pg.wait_for_timeout(400)
            pg.click("#ssp-inv"); pg.wait_for_timeout(300)
            pg.click('#ssp-col .ss-col-s[data-hex="#4ca65a"]'); pg.wait_for_timeout(600)
            cs = pg.evaluate("(ids) => { const u = NMSKSelectCtl.colourState().user; return [ids.filter(i => u[i]).length, Object.keys(u).length, NMSKSelectCtl.othersIds().length]; }", ids)
            say(cs[0] == 0 and cs[1] > 0 and cs[1] == cs[2], "Colour (Invert: all others): %d others coloured, none of the selected  %s" % (cs[1], cs))
            pg.evaluate("() => NMSKHistory.undo()"); pg.wait_for_timeout(500)
            say(pg.evaluate("() => Object.keys(NMSKSelectCtl.colourState().user).length") == 0, "Undo takes the colour back")
            pg.click("#ssp-inv"); pg.wait_for_timeout(250)
            pg.click('#ss-panel [data-a="colour"]'); pg.wait_for_timeout(250)
            say(st()["marks"] == marks0, "the marks never changed through all of the above")
            # 6. deselect: x on a chip, Clear selection, Esc; Undo each
            pg.click('#ss-panel .ss-chip button[data-id="%s"]' % ids[0]); pg.wait_for_timeout(400)
            s = st(); say(s["n"] == 2 and ids[0] not in s["marks"], "x on a chip deselects that one (%d left)" % s["n"])
            pg.evaluate("() => NMSKHistory.undo()"); pg.wait_for_timeout(400)
            say(st()["n"] == 3, "Undo brings it back")
            pg.click("#ssp-clear"); pg.wait_for_timeout(500)
            s, bx = st(), box(); say(s["n"] == 0 and not bx["shown"], "Clear selection: nothing marked, the box goes")
            pg.evaluate("() => NMSKHistory.undo()"); pg.wait_for_timeout(500)
            s, bx = st(), box(); say(s["n"] == 3 and bx["shown"], "Undo brings the 3 marks and the box back")
            pg.mouse.move(5, h // 2); pg.keyboard.press("Escape"); pg.wait_for_timeout(500)
            s = st(); say(s["n"] == 0, "Esc deselects (%d left)" % s["n"])
            pg.evaluate("() => NMSKHistory.undo()"); pg.wait_for_timeout(500)
            say(st()["n"] == 3, "Undo after Esc brings the marks back")
            # 7. many marks: scrolls inside, keeps the figure's room
            many = pg.evaluate("() => NMSKSelectCtl.othersIds().slice(0, 60)")
            pg.evaluate("(ids) => { NMSKHistory.commit(); NMSKSelectCtl.markIds(ids, true, false, true); NMSKHistory.commit(); }", many); pg.wait_for_timeout(1500)
            bx = box()
            say(bx["shown"] and bx["sh"] > bx["ch"] + 4, "63 marks: the box scrolls inside (%d > %d)" % (bx["sh"], bx["ch"]))
            if phone:
                say(bx["h"] <= bx["vh"] * 0.42 and bx["l"] >= 0 and bx["r"] <= bx["vw"], "phone: a bottom sheet within 40 %% of the height (%d of %d)" % (bx["h"], bx["vh"]))
            else:
                say(bx["vw"] - bx["l"] <= bx["vw"] * 0.4 + 2, "desktop: the box takes %d px of %d (<= 40 %%)" % (bx["vw"] - bx["l"], bx["vw"]))
                say(bx["cvw"] >= bx["vw"] * 0.6 - 2, "the figure keeps %d px of %d (>= 60 %%)" % (bx["cvw"], bx["vw"]))
            say(not bx["hscroll"], "no horizontal page scroll")
            pg.evaluate("() => { NMSKHistory.undo(); }"); pg.wait_for_timeout(600)
            # 8. the Search sheet: one Selection entry, none of the old combination buttons
            pg.evaluate("() => NMSKGroups.open('mark')"); pg.wait_for_timeout(900)
            sh = pg.evaluate("(r) => (" + VISIBLE + ")(r, true)", "#q301-sheet")      # rendered in the sheet (a phone's sheet scrolls)
            old = [x for x in sh if re.match(r"^(Only marked|Invert|Fade others|Hide marked|Fade marked|Highlight marked|Mark( · \d+)?|Mark by tapping|Everything|Clear marks|Only selected|Hide selected|Fade selected|Highlight selected|Select( · \d+)?|Select by tapping|\+ Open card|All selected|From now on)$", x)]
            say("ssp-open" in sh and not old, "Search sheet: one Selection entry, no old selection buttons %s" % old)
            say(not box()["shown"] or not phone, "phone: the box gives way to the sheet (folded to its tab)" if phone else "desktop: sheet open")
            pg.click("#ssp-open"); pg.wait_for_timeout(900)
            say(box()["shown"] and not pg.evaluate("() => NMSKGroups.isOpen()"), "the Selection entry opens the box (and closes the sheet)")
            say(not Q.V.ERRS, "no page errors %s" % Q.V.ERRS[:2])
        except Exception as e:
            say(False, "crashed: %s" % (str(e).split("\n")[0][:200]))
        finally:
            b.close(); srv.terminate()
    shutil.rmtree(d, ignore_errors=True)
    print("Q409_SELECTION_OK" if not bad else "Q409_SELECTION_FAIL %d" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
