"""Q495: the actions of a selected structure on tap AND on a Search pick (Hide, Fade, Mark, Fade others, Show only: one row on the name
card, phone and desktop), and add / replace / compare with the previous selection (second tap, second Search pick, a group).
  python3 scripts/anatomy/q495/verify_select_q495.py <built page dir>... [--size 390x844]... [--shots DIR]   -> Q495_OK n / Q495_FAIL n"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q461"))
sys.path.insert(0, str(REPO / "scripts/anatomy/q490"))
import q461lib as L                                   # noqa: E402
from verify_shell_q490 import open_desktop            # noqa: E402
from playwright.sync_api import sync_playwright       # noqa: E402

ACTS = ["hide", "fade", "mark", "others", "only"]
ROW = """() => { const C = document.querySelector('.qc'); const out = {};
  const u = [document.getElementById('q301-bar'), document.getElementById('q301-undo')].filter(e => e && e.getClientRects().length).map(e => e.getBoundingClientRect());
  for (const k of ['hide','fade','mark','others','only']) { const e = C && !C.hidden && C.querySelector('[data-act="' + k + '"]'); if (!e || !e.getClientRects().length) { out[k] = null; continue; }
    const r = e.getBoundingClientRect(), h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    out[k] = {w: Math.round(r.width), h: Math.round(r.height), reach: !!h && (h === e || e.contains(h)), in: r.left >= 0 && r.top >= 0 && r.right <= innerWidth + .5 && r.bottom <= innerHeight + .5,
      top: u.some(q => Math.min(q.right, r.right) - Math.max(q.left, r.left) > 1 && Math.min(q.bottom, r.bottom) - Math.max(q.top, r.top) > 1), on: e.getAttribute('aria-pressed') === 'true'}; }
  return out; }"""
ST = "() => { const s = NMSKSelectCtl.state(); return {marks: s.marks.slice().sort(), sel: s.sel, oth: s.oth, card: NMSKQuick.current(), scope: NMSKQuick.current() ? NMSKQuick.scope() : [], cmp: NMSKSelectCtl.compare ? NMSKSelectCtl.compare() : null}; }"
PAIR = """() => { const out = []; document.querySelectorAll('.sp [data-pair]').forEach(e => { const r = e.getBoundingClientRect(); if (!r.width) return; const h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
  if (h === e) out.push({k: e.getAttribute('data-pair'), h: Math.round(r.height), w: Math.round(r.width)}); }); return out; }"""
CLEAN = "() => { try { NMSKHistory.commit(); NMSKSelectCtl.markIds([], true, true, true); NMSKSelectCtl.closePanel(); } catch (e) {} NMSKQuick.close(); const s = document.getElementById('search'); if (s) { s.value = ''; s.dispatchEvent(new Event('input', {bubbles: true})); } NMSKHistory.commit(); }"


def run(pl, d, w, h, shots, bad, count):
    phone = w < 900 or h < 500
    errs = []
    srv, b, ctx, pg = (L.open_phone if phone else open_desktop)(pl, d, w, h, errs)
    ev = pg.evaluate
    tag = f"{d.name} {w}x{h}"

    def say(ok, what):
        count[0] += 1
        if not ok:
            bad.append(tag + ": " + what)
        print(("ok    " if ok else "FAIL  ") + f"[{tag}] {what}", flush=True)

    def shot(n):
        if shots:
            pg.screenshot(path=str(shots / f"{d.name}_{w}x{h}_{n}.png"))

    def wait(ms=700):
        pg.wait_for_timeout(ms)

    def tap(x, y):
        (pg.touchscreen.tap if phone else pg.mouse.click)(x, y); wait(900)

    used = []

    def tap_structure(skip=()):
        if not skip:
            used.clear()                  # a second tap never lands where the first did (a tap on the picked structure deselects it)
        for fx, fy in [(.5, .3), (.49, .36), (.51, .42), (.5, .48), (.48, .4), (.52, .33), (.5, .26), (.47, .28), (.53, .46), (.46, .5)]:
            if (fx, fy) in used:
                continue
            used.append((fx, fy))
            hit = ev("([x, y]) => { const e = document.elementFromPoint(x, y); return !!e && e.tagName === 'CANVAS'; }", [w * fx, h * fy])
            if not hit:
                continue
            tap(w * fx, h * fy)
            c = ev("() => NMSKQuick.current()")
            if c and c not in skip:
                return c
        return None

    def search(q):
        if not pg.is_visible("#search"):
            ev("() => { const e = [...document.querySelectorAll('button')].find(b => b.getClientRects().length && /^search$/i.test(b.innerText.trim())); if (e) e.click(); }"); wait()
        pg.fill("#search", q); wait(900)
        ev("() => { const r = [...document.querySelectorAll('.ss-lrow')].find(e => e.getClientRects().length); const t = r && [...r.querySelectorAll('button')].find(b => !/ss-mk|ss-q4b/.test(b.className)); if (t) t.click(); }"); wait(1800)
        return ev("() => NMSKQuick.current()")

    def press(sel):
        ok = ev("(s) => { const e = [...document.querySelectorAll(s)].find(x => x.getClientRects().length); if (!e) return false; e.click(); return true; }", sel); wait(); return ok

    def row_ok(where):
        r = ev(ROW)
        for k in ACTS:
            q = r.get(k)
            say(bool(q) and q["reach"] and q["in"] and not q["top"] and (not phone or min(q["w"], q["h"]) >= 44),
                f"{where}: '{k}' is one tap away, uncovered, clear of the top bar / Undo{', >= 44 px' if phone else ''} ({q})")

    def flag(cid, k):
        return ev("([i, k]) => { const C = document.querySelector('.qc [data-act=\"' + k + '\"]'); return C ? C.getAttribute('aria-pressed') : null; }", [cid, k])

    try:
        ev("() => { const t = document.getElementById('nmsk-tour'); if (t && !t.hidden) { const x = t.querySelector('.nt-x, .nt-skip'); if (x) x.click(); } }"); wait(300)
        ev("() => NMSKHistory.commit()")
        # A: a tap
        a = tap_structure()
        say(bool(a), f"tap: a structure's card opens ({a})")
        shot("1tap"); row_ok("tap")
        for k in ACTS:
            s0 = ev(ST)
            if not press(f'.qc [data-act="{k}"]'):
                say(False, f"tap: action '{k}' works and is undone (no button)"); continue
            s1, on = ev(ST), flag(a, k)
            st = ev("(i) => { const o = NMSKSelectCtl.state(); return {m: o.marks, s: o.sel, o: o.oth, mode: o.mode}; }", a)
            shot("act_" + k)
            eff = {"hide": on == "true", "fade": on == "true", "mark": a in st["m"], "others": a in st["m"] and st["o"] == "fade" and st["s"] == "show",
                   "only": st["mode"] == "only"}[k]
            say(bool(eff) and on == "true", f"tap: '{k}' takes effect and shows as pressed ({st}, pressed={on})")
            ev("() => NMSKHistory.undo()"); wait(600)
            s2 = ev(ST)
            say(s2["marks"] == s0["marks"] and s2["oth"] == s0["oth"] and flag(a, k) != "true", f"tap: one Undo takes '{k}' back")
            if ev("() => NMSKQuick.current()") != a:
                ev("(i) => NMSKQuick.open(i, null, null)", a); wait(300)
        # B: a second tap without marking -> the offer
        ev(CLEAN); wait()
        a = tap_structure(); c2 = tap_structure(skip=(a,))
        for _ in range(3):
            if ev("() => !!document.querySelector('.qc .sp [data-pair]')"):
                break
            a = c2 or tap_structure(); c2 = tap_structure(skip=(a,))       # a miss on empty space closes the card: two structures in a row
        p = ev(PAIR)
        say(bool(c2) and {"add", "replace", "compare"} <= {x["k"] for x in p}, f"second tap ({a} -> {c2}): Add / Replace / Compare offered ({p})")
        # C: Search pick
        ev(CLEAN); wait()
        a = search("biceps brachii")
        say(bool(a) and "biceps" in a, f"search: 'biceps brachii' picked, its card opens ({a})")
        shot("2search"); row_ok("search pick")
        press('.qc [data-act="mark"]')
        ma = ev(ST)["marks"]
        say(len(ma) >= 1, f"search: Mark marks it ({ma})")
        box = ev("""() => ['only', 'hide', 'fade', 'oth-fade'].filter(k => { const e = [...document.querySelectorAll('#ss-panel .ssp-main [data-a="' + k + '"], .qc [data-act="' + (k === 'oth-fade' ? 'others' : k) + '"]')]
            .find(x => { const r = x.getBoundingClientRect(), h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return r.width && h === x; }); return !e; })""")
        say(not box, f"search pick, after Mark: Show only / Hide / Fade / Fade others are still one tap away (selection box or card; missing {box})")
        # D: second Search pick -> add / replace / compare
        c2 = search("triceps brachii")
        p = ev(PAIR); shot("3offer"); row_ok("second search pick")
        say({"add", "replace", "compare"} <= {x["k"] for x in p} and (not phone or all(x["h"] >= 44 and x["w"] >= 44 for x in p)),
            f"second pick ({c2}): Add / Replace / Compare reachable{', >= 44 px' if phone else ''} ({p})")
        nb = ev("() => NMSKQuick.current() ? NMSKQuick.scope() : []")
        press('.sp [data-pair="add"]')
        s = ev(ST)
        say(set(s["marks"]) == set(ma) | set(nb) and len(s["marks"]) > len(ma), f"Add: the union is selected ({s['marks']})")
        ev("() => NMSKHistory.undo()"); wait()
        say(ev(ST)["marks"] == ma, "Add: one Undo gives the previous selection back")
        ev("(i) => { NMSKQuick.close(); }", None); c2 = search("triceps brachii")
        press('.sp [data-pair="replace"]')
        say(set(ev(ST)["marks"]) == set(nb), "Replace: only the new one is selected")
        ev("() => NMSKHistory.undo()"); wait()
        say(ev(ST)["marks"] == ma, "Replace: one Undo gives the previous selection back")
        ev("() => NMSKQuick.close()"); c2 = search("triceps brachii")
        press('.sp [data-pair="compare"]')
        s = ev(ST); shot("4compare")
        cm = s["cmp"]
        say(bool(cm) and set(cm["a"]) == set(ma) and set(cm["b"]) == set(nb) and s["oth"] == "fade" and s["sel"] == "show", f"Compare: two sides, the others transparent ({s['oth']}, {cm})")
        cols = ev("([a, b]) => [NMSKSelectCtl.userHex(a), NMSKSelectCtl.userHex(b)]", [ma[0], nb[0]])
        say(cols[0] is not None and cols[1] is not None and cols[0] != cols[1], f"Compare: the two sides are drawn in distinct colours ({cols})")
        t = ev("() => { const e = [...document.querySelectorAll('[data-pair-cmp]')].find(x => x.getClientRects().length && getComputedStyle(x).visibility !== 'hidden' && x.innerText); if (!e) return null; const r = e.getBoundingClientRect(); return {cols: e.querySelectorAll('.sp-col').length, text: e.innerText.slice(0, 600), vis: r.height > 40 && r.top < innerHeight}; }")
        say(bool(t) and t["cols"] == 2 and t["vis"] and "Nerve" in t["text"] and "sources:" in t["text"] and "cited" in t["text"], f"Compare: the card shows two columns with names and the page's facts with their sources ({t and t['text'][:200]!r})")
        row_ok("compare on screen")
        ev("() => NMSKHistory.undo()"); wait()
        s = ev(ST)
        say(s["marks"] == ma and not s["cmp"] and ev("(a) => NMSKSelectCtl.userHex(a)", ma[0]) is None, "Compare: one Undo ends it, the previous selection and its colour are back")
        ev("() => NMSKHistory.redo()"); wait()
        say(bool(ev(ST)["cmp"]), "Compare: Redo brings it back")
        # a third pick: to one side or start over
        c3 = search("deltoid")
        p = ev(PAIR); shot("5third")
        say({"toA", "toB", "start"} <= {x["k"] for x in p}, f"third pick ({c3}): add to either side or start over ({p})")
        n3 = ev("() => NMSKQuick.current() ? NMSKQuick.scope() : []")
        press('.sp [data-pair="toB"]'); cm = ev(ST)["cmp"]
        say(bool(cm) and set(n3) <= set(cm["b"]) and set(nb) <= set(cm["b"]), f"third pick: added to the orange side ({cm})")
        # E: a group (Search 'Select all') with something marked
        ev(CLEAN); wait()
        search("biceps brachii"); press('.qc [data-act="mark"]'); ma = ev(ST)["marks"]; ev("() => NMSKQuick.close()")
        pg.fill("#search", "hamstring"); wait(900)
        if not pg.is_visible("#q8-all"):
            pg.fill("#search", "gluteus"); wait(900)
        press("#q8-all"); wait(600)
        p = ev(PAIR); shot("6group")
        say({"add", "replace", "compare"} <= {x["k"] for x in p}, f"a group picked: Add / Replace / Compare reachable ({p})")
        over = ev("() => { const u = document.getElementById('q301-undo'), p = document.getElementById('ss-panel'); if (!u || !p || p.hidden) return 0; const a = u.getBoundingClientRect(), b = p.getBoundingClientRect(); return Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)) * Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top)); }")
        say(over == 0, f"a group picked: the selection box covers {over} px2 of Undo")
        press('.sp [data-pair="compare"]')
        s = ev(ST); shot("7groupcmp")
        say(bool(s["cmp"]) and set(s["cmp"]["a"]) == set(ma) and len(s["cmp"]["b"]) > 1, f"a group picked: Compare ({s['cmp'] and len(s['cmp']['b'])} on the new side)")
    except Exception as ex:                             # noqa: BLE001
        say(False, f"run: {type(ex).__name__}: {str(ex)[:300]}")
    finally:
        real = [e for e in errs if "page error" in e]
        say(not real, f"no page errors ({real[:3]})")
        b.close(); srv.kill()


def main():
    args, sizes, shots, dirs = sys.argv[1:], [], None, []
    i = 0
    while i < len(args):
        if args[i] == "--size":
            sizes.append(tuple(map(int, args[i + 1].split("x")))); i += 2
        elif args[i] == "--shots":
            shots = Path(args[i + 1]); shots.mkdir(parents=True, exist_ok=True); i += 2
        else:
            dirs.append(Path(args[i]).resolve()); i += 1
    sizes = sizes or [(390, 844), (360, 640), (844, 390), (1400, 800)]
    bad, count = [], [0]
    with sync_playwright() as pl:
        for d in dirs:
            for w, h in sizes:
                run(pl, d, w, h, shots, bad, count)
    print(f"{count[0] - len(bad)}/{count[0]} pass")
    print(f"Q495_OK {count[0]}" if not bad else f"Q495_FAIL {len(bad)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
