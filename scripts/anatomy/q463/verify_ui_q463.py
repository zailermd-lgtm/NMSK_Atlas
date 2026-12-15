#!/usr/bin/env python3
"""Q463: the five remaining anatomy-interface improvements of the Q462 walk-through (Base Male and Base Female).

Owner (2026-12-15, translated): "Proceed with the rest of the interface improvements."

    python3 scripts/anatomy/q463/verify_ui_q463.py <built Base page dir> [<another>] [--size WxH ...] [--shots DIR]

Real pointer clicks / taps on the page (a phone size taps with touch); engine and controller state read back through the page's own
read-only APIs (NMSKSelectCtl.snapshot(), NMSKHistory.snapshot() / state(), __viewerState(), learnCtl.learnView()).
 1 (F4) Learn keeps the user's selection: a muscle is clicked on the model, Select (card) and "fade others" (selection box) are pressed;
   Learn opened on it shows its own highlight (learnView) while the selection snapshot, the engine's hidden / faded counts and the
   history stay exactly as they were, no "N selected" question is asked, the Learn panel does not lie under the selection box (both on
   screen), and after Learn's x the selection and fade are still the same and Learn's highlight is gone.
 2 (F3) one word for select: the visible UI text (text + button titles) of the states visited -- first load with the tour, the name
   card, the selection box with one and two selected, the Search sheet, Learn -- holds no 'mark / marked / unmark' (English) and no
   'סמן / מסומן / סומנו / סימון' (Hebrew); the select family is what is used.
 3 (F6) first load: the 'hidden' chip says the page hid them at load; pressing it lists them with a one-line reason; its title carries
   the reason too. (If a page hides nothing at load: no chip.)
 4 (F5) 'איפוס כלי', 'איפוס מודל', 'להתחלה' and both i buttons ('מידע') have a visible, non-empty Hebrew word inside the button and inside
   the window (not clipped), the English kept in the title; on a phone a long press on the model reset shows its title and does not run it.
 5 (F8) back to start: from a changed page (selection + fade, a structure hidden, isolation, a pose change, the card / box / Learn open)
   one press on 'להתחלה' gives the load snapshot of every history provider (NMSKModelReset.loaded()), closes the panels, puts the camera
   home, is exactly ONE undo step (Undo gives back the changed state), asks nothing, and a saved selection set is still there.
Prints OK / FAIL lines and Q463_UI_OK / Q463_UI_FAIL n.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q321"))
import verify_quickcard_q321 as Q          # noqa: E402  (serve / route / scan / card_info)
from playwright.sync_api import sync_playwright  # noqa: E402

BAD: list[str] = []
SHOTS = None
MUSCLES = r"^(Rectus abdominis|Pectoralis major|Sartorius|Rectus femoris|Vastus (lateralis|medialis)|Tibialis anterior|Biceps brachii|Deltoid|" \
          r"Gastrocnemius|External oblique|Gracilis|Adductor longus|Tensor fasciae latae|Brachioradialis|Serratus anterior|Latissimus dorsi)"
MARK_EN = re.compile(r"\b(mark|marked|marks|marking|unmark|unmarked)\b", re.I)
MARK_HE = re.compile(r"(סמן|מסומן|מסומנ|סומנ|סימון)")
TEXTS = """() => { const out = [];
  const vis = e => { if (!e.getClientRects().length) return false; const s = getComputedStyle(e); if (s.visibility === 'hidden' || s.display === 'none' || +s.opacity === 0) return false;
    const r = e.getBoundingClientRect(); return r.width > 1 && r.height > 1 && r.right > 0 && r.bottom > 0 && r.left < innerWidth && r.top < innerHeight; };
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n; while ((n = w.nextNode())) { const t = n.textContent.replace(/\\s+/g, ' ').trim(); if (!t) continue; const p = n.parentElement;
    if (!p || p.closest('script,style,template,noscript,[hidden]') || !vis(p)) continue; out.push(t); }
  document.querySelectorAll('button[title],[role=button][title],summary[title]').forEach(b => { if (vis(b)) out.push('title: ' + b.title); });
  return out; }"""
SNAP = """() => JSON.stringify({sel: NMSKSelectCtl.snapshot(), v: (() => { const s = window.__viewerState(); return {hidden: s.hidden, faded: s.faded, box: s.box.on}; })()})"""
RECT = """(s) => { const e = document.querySelector(s); if (!e || !e.getClientRects().length) return null; const cs = getComputedStyle(e);
  if (cs.display === 'none' || cs.visibility === 'hidden') return null; const q = e.getBoundingClientRect(); return {l: q.left, t: q.top, r: q.right, b: q.bottom, w: q.width, h: q.height}; }"""


def say(ok, msg):
    print(("  OK   " if ok else "  FAIL ") + msg, flush=True)
    if not ok:
        BAD.append(msg)
    return ok


def shot(pg, name):
    if SHOTS:
        try:
            Path(SHOTS).mkdir(parents=True, exist_ok=True); pg.screenshot(path=str(Path(SHOTS) / name))
        except Exception:  # noqa: BLE001
            pass


def overlap(a, b):
    if not a or not b:
        return 0.0
    w = min(a["r"], b["r"]) - max(a["l"], b["l"]); h = min(a["b"], b["b"]) - max(a["t"], b["t"])
    return max(0.0, w) * max(0.0, h)


def run(pl, d: Path, w: int, h: int):
    phone = w <= 460
    tag = f"{d.name} {w}x{h}"
    srv, port = Q.V.serve(d)
    b = pl.chromium.launch(args=Q.V.ARGS, executable_path="/opt/pw-browsers/chromium")
    ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, has_touch=phone, is_mobile=phone)
    pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.route("**/*", Q.V.route)
    html = sorted(d.glob("atlas_viewer*.html"))[0]
    ev = pg.evaluate
    seen: list[tuple[str, str]] = []

    def collect(where):
        for t in ev(TEXTS):
            seen.append((where, t))

    def tap(x, y):
        if phone:
            pg.touchscreen.tap(x, y)
        else:
            pg.mouse.click(x, y)
        pg.wait_for_timeout(600)

    def press(sel, into=True):
        if into:
            ev("(s) => { const e = document.querySelector(s); if (e) e.scrollIntoView({block: 'nearest', inline: 'nearest'}); }", sel)
            pg.wait_for_timeout(250)
        r = ev(RECT, sel)
        if not r or r["w"] < 2:
            return False
        tap(r["l"] + r["w"] / 2, r["t"] + r["h"] / 2); return True

    try:
        pg.goto(f"http://127.0.0.1:{port}/{html.name}", wait_until="load", timeout=240000)
        pg.wait_for_function("window.NMSKQ301 && window.NMSKSelectCtl && window.learnCtl && window.NMSKTips", timeout=240000)
        try:
            pg.wait_for_selector('.mw-tile[data-mode="anat"]', timeout=120000)
            ev("() => document.querySelector('.mw-tile[data-mode=\"anat\"]').click()"); pg.wait_for_timeout(2500)
        except Exception:  # noqa: BLE001
            pass
        Q.wait_ready(pg)
        pg.wait_for_function("NMSKHistory.keys().indexOf('pose') >= 0", timeout=120000)
        pg.wait_for_timeout(2500)
        L0 = ev("() => JSON.stringify(NMSKModelReset.loaded())")
        cam0 = ev("() => window.__viewerState().cam")
        shot(pg, f"{tag.replace(' ', '_')}_0load.png")
        collect("first load (tour)")
        ev("() => NMSKTips.tour(false)"); pg.wait_for_timeout(800)
        collect("first load (hint)")

        # ---------------- 3: the first-load chip ----------------
        hid = ev("() => window.__viewerState().hidden")
        chip = ev("""() => { const c = document.querySelector('#sa-bar .sa-chip[data-sa=hideone] .sa-t'); return c ? {t: c.textContent, title: c.title} : null; }""")
        if hid:
            say(chip is not None and "בטעינה" in chip["t"], f"[{tag}] 3 first load: the hidden chip says the page hid them at load ({chip and chip['t']})")
            say(chip is not None and ("rule-based" in chip["title"] or "replaced on this page" in chip["title"]) and "לא את/ה" in chip["title"], f"[{tag}] 3 its title carries the reason ({chip and chip['title'][:110]})")
            press("#sa-bar .sa-chip[data-sa=hideone] .sa-t", into=False); pg.wait_for_timeout(800)
            pop = ev("() => { const p = document.getElementById('sa-pop'); return p && !p.hidden ? p.innerText : null; }")
            shot(pg, f"{tag.replace(' ', '_')}_3chip.png")
            say(pop is not None and "הדף הסתיר" in pop and "rule-based" in pop and len(re.findall(r"(הצג / Show)", pop)) >= 1,
                f"[{tag}] 3 a press lists them with a one-line reason ({(pop or '')[:160]!r})")
            collect("hidden chip list")
            ev("() => NMSKShowAll.popClose()"); pg.wait_for_timeout(400)
        else:
            say(chip is None, f"[{tag}] 3 nothing hidden at load: no chip")

        # ---------------- 4: labels ----------------
        lab = ev("""() => { const out = {}; const vw = innerWidth, vh = innerHeight;
          for (const [k, s, ls] of [['model', '#q301-mr-model', '.qg-t'], ['module', '#q301-reset', '.qg-t'], ['home', '#q301-home', '.qg-t'], ['info-bar', '#q301-info-btn', '.qi-lb'], ['info-corner', '#qi-corner', '.qi-lb']]) {
            const b = document.querySelector(s); if (!b) { out[k] = null; continue; }
            b.scrollIntoView({block: 'nearest', inline: 'nearest'});
            const l = b.querySelector(ls), r = b.getBoundingClientRect(), q = l ? l.getBoundingClientRect() : null;
            out[k] = {text: l ? l.textContent.trim() : '', title: b.title, inView: r.left >= -0.5 && r.right <= vw + 0.5 && r.top >= -0.5 && r.bottom <= vh + 0.5 && r.width > 10,
                      inBtn: !!q && q.left >= r.left - 0.5 && q.right <= r.right + 0.5 && q.width > 4, clip: l ? l.scrollWidth > l.clientWidth + 1 : true, w: Math.round(r.width)}; }
          return out; }""")
        want = {"model": "איפוס מודל", "module": "איפוס כלי", "home": "להתחלה", "info-bar": "מידע", "info-corner": "מידע"}
        for k, t in want.items():
            x = lab.get(k)
            say(bool(x) and x["text"] == t and x["inView"] and x["inBtn"] and not x["clip"] and re.search(r"[A-Za-z]{4}", x["title"] or "") is not None,
                f"[{tag}] 4 {k}: visible word '{t}' inside the button, not clipped, English in the title ({x and {kk: x[kk] for kk in ('text', 'inView', 'inBtn', 'clip', 'w')}})")
        if phone:
            sel = "#q301-mr-model"
            ev("(s) => { const e = document.querySelector(s); e.scrollIntoView({block: 'nearest', inline: 'nearest'}); window.__q463runs = NMSKModelReset.state().runs; }", sel)
            pg.wait_for_timeout(300)
            cdp = pg.context.new_cdp_session(pg); st = {"open": False, "text": None}
            for _ in range(2):
                r = ev(RECT, sel)
                cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": r["l"] + r["w"] / 2, "y": r["t"] + r["h"] / 2}]})
                pg.wait_for_timeout(1200); st = ev("() => NMSKTips.state()")
                cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []}); pg.wait_for_timeout(700)
                if st["open"]:
                    break
            runs = ev("() => NMSKModelReset.state().runs - window.__q463runs")
            say(st["open"] and st["text"] == ev("(s) => document.querySelector(s).title", sel) and runs == 0,
                f"[{tag}] 4 long press on 'איפוס מודל' shows its help, does not run it ({(st['text'] or '')[:50]}, runs {runs})")
            ev("() => NMSKTips.hide()"); pg.wait_for_timeout(300)

        # ---------------- 1: Learn keeps the selection ----------------
        ev("() => { NMSKSelectCtl.clear(); NMSKQuick.close(); NMSKHistory.commit(); }"); pg.wait_for_timeout(700)
        hit = Q.scan(pg, MUSCLES, "muscle", grid=22)
        if not say(hit is not None, f"[{tag}] 1 a muscle clicked on the model ({hit and hit[2]['name']})"):
            raise RuntimeError("no muscle under a click")
        cur = ev("() => NMSKQuick.current()")
        collect("name card")
        press('.qc .qc-b[data-qc="sel"]'); pg.wait_for_timeout(900)
        if not ev("() => NMSKSelectCtl.state().marks.length") and ev("() => !!document.querySelector('.qc-more, .qc [data-qc=more]')"):
            press(".qc [data-qc=more]"); pg.wait_for_timeout(500); press('.qc .qc-b[data-qc="sel"]'); pg.wait_for_timeout(900)
        say(ev("() => NMSKSelectCtl.state().marks.length") == 1, f"[{tag}] 1 Select on the card selects it ({ev('() => NMSKSelectCtl.state().marks')})")
        ev("() => NMSKSelectCtl.openPanel && NMSKSelectCtl.openPanel()"); pg.wait_for_timeout(900)
        press('#ss-panel [data-a="e-fade"]'); pg.wait_for_timeout(1200)
        ev("() => NMSKHistory.commit()")
        st1 = ev("() => NMSKSelectCtl.state()")
        say(st1["oth"] == "fade", f"[{tag}] 1 'עמעם אחרים' in the selection box fades the others (oth={st1['oth']})")
        collect("selection box, one selected")
        s0, h0 = ev(SNAP), ev("() => NMSKHistory.state().idx")
        # open Learn as the user does: its toolbar button (shown while a structure's card is open), else the API the card hands over
        opened = False
        if ev("() => { const b = document.getElementById('t-learn'); return !!b && !b.hidden; }"):
            opened = press("#t-learn") and ev("() => learnCtl.state().open")
            if not opened:
                ev("() => document.getElementById('t-learn').click()"); pg.wait_for_timeout(800); opened = ev("() => learnCtl.state().open")
        if not opened:
            ev("(id) => learnCtl.openFor(id)", cur); pg.wait_for_timeout(800)
        pg.wait_for_timeout(1500)
        lv = ev("() => learnCtl.learnView()"); ls = ev("() => learnCtl.state()")
        s1 = ev(SNAP); ask = ev("() => NMSKSelectCtl.state().asking"); h1 = ev("() => NMSKHistory.state().idx")
        shot(pg, f"{tag.replace(' ', '_')}_1learn.png")
        say(ls["open"] and ls["cur"] is not None and lv["idx"] > 0 and lv["engine"] and lv["engine"]["n"] > 0,
            f"[{tag}] 1 Learn open on it with its own highlight ({ls['cur']}, {lv})")
        say(s1 == s0, f"[{tag}] 1 during Learn the selection, fade and hidden are exactly as the user left them")
        say(not ask and not ev("() => { const q = document.querySelector('#ss-panel .ssp-ask'); return !!q && !q.hidden && q.getClientRects().length > 0; }"),
            f"[{tag}] 1 no 'N selected' question")
        say(h1 == h0, f"[{tag}] 1 Learn adds no undo step ({h0} -> {h1})")
        rl, rs = ev(RECT, "#ln-panel"), ev(RECT, "#ss-panel")
        folded = ev("() => document.getElementById('ss-panel').classList.contains('q406-fold')")
        ov = overlap(rl, rs)
        say(rl is not None and (rs is None or folded or ov < 0.05 * min(rl["w"] * rl["h"], rs["w"] * rs["h"])),
            f"[{tag}] 1 the Learn panel is not under the selection box (learn {rl and [round(rl[k]) for k in 'ltrb']}, box {rs and [round(rs[k]) for k in 'ltrb']}, folded {folded}, overlap {ov:.0f} px2)")
        collect("Learn open")
        press("#ln-close"); pg.wait_for_timeout(1200)
        s2 = ev(SNAP); lv2 = ev("() => learnCtl.learnView()")
        say(s2 == s0 and not ev("() => learnCtl.state().open") and lv2["engine"] is None,
            f"[{tag}] 1 after Learn's x: selection and fade unchanged, Learn's highlight gone ({lv2})")

        # ---------------- 2: one word ----------------
        ev("(id) => NMSKSelectCtl.markIds([id], true)", ev("() => learnCtl.recsFor('sartorius', 'l', null)[0] || learnCtl.recsFor('gracilis', 'l', null)[0]"))
        pg.wait_for_timeout(1200)
        collect("two selected (question)")
        ev("() => NMSKGroups.open('mark')"); pg.wait_for_timeout(900)
        collect("Search sheet")
        ev("() => NMSKGroups.close()"); pg.wait_for_timeout(500)
        bad = sorted({(wh, t[:90]) for wh, t in seen if MARK_EN.search(t) or MARK_HE.search(t)})
        say(not bad, f"[{tag}] 2 no 'mark' / 'סמן' variant in the visible UI text of {len({x for x, _ in seen})} states ({len(seen)} strings){': ' + str(bad[:6]) if bad else ''}")
        sel_used = sum(1 for _, t in seen if re.search(r"\b[Ss]elect(ed|ion)?\b|נבחר|בחירה|בחר", t))
        say(sel_used >= 3, f"[{tag}] 2 the select family is the one used ({sel_used} strings)")

        # ---------------- 5: back to start ----------------
        ev("() => { NMSKSelectCtl.save('q463 kept set'); }")
        ev("""() => { window.__q463ask = 0; const c = window.confirm; window.confirm = function(){ window.__q463ask++; return c.apply(window, arguments); }; }""")
        # a pose change through the pose rig's own API, a hidden structure, an isolation box, Learn and the card open
        ev("""() => { try { const s = NMSKHistory.snapshot(); const p = JSON.parse(JSON.stringify(s.pose)); const g = p.j ? 'j' : 'r'; const k = Object.keys(p[g])[0];
               p[g][k][0] = (+p[g][k][0] || 0) + 25; NMSKHistory.restore({pose: p}); } catch (e) {} }""")
        ev("() => { const o = NMSKSelectCtl.state().marks[0]; if (window.NMSKQuick) NMSKQuick.open(o, null, null); }"); pg.wait_for_timeout(600)
        ev("() => NMSKHistory.commit()")
        press('.qc .qc-b[data-qc="hide"]') or ev("() => { const b = document.querySelector('.qc .qc-b[data-qc=\"hide\"]'); if (b) b.click(); }")
        pg.wait_for_timeout(800); ev("() => NMSKHistory.commit()")
        ev("(id) => learnCtl.openFor(id)", cur); pg.wait_for_timeout(900)
        ev("() => NMSKHistory.commit()"); pg.wait_for_timeout(400)
        before = ev("() => JSON.stringify(NMSKHistory.snapshot())"); hs0 = ev("() => NMSKHistory.state()")
        mess = ev("() => ({marks: NMSKSelectCtl.state().marks.length, v: window.__viewerState().hidden, learn: learnCtl.state().open})")
        say(before != L0, f"[{tag}] 5 the page is changed before the press ({mess})")
        shot(pg, f"{tag.replace(' ', '_')}_5before.png")
        press("#q301-home"); pg.wait_for_timeout(1800)
        after = ev("() => JSON.stringify(NMSKHistory.snapshot())"); hs1 = ev("() => NMSKHistory.state()")
        A, B0 = json.loads(after), json.loads(L0)
        diff = [k for k in B0 if json.dumps(B0[k], sort_keys=True) != json.dumps(A.get(k), sort_keys=True)]
        say(not diff, f"[{tag}] 5 'להתחלה' gives the load state of every provider ({len(B0)} providers; differ: {diff[:5]})")
        cam1 = ev("() => window.__viewerState().cam")
        dcam = max(abs(cam1["az"] - cam0["az"]), abs(cam1["el"] - cam0["el"]), abs(cam1["dist"] - cam0["dist"]) / max(1, cam0["dist"]),
                   max(abs(a - b) for a, b in zip(cam1["tgt"], cam0["tgt"])) / max(1, cam0["dist"]))
        print(f"  info [{tag}] 5 camera after 'להתחלה' {cam1} vs at load {cam0} (rel. diff {dcam:.4f})", flush=True)
        panels = ev("""() => ({card: !!document.querySelector('.qc') && !document.querySelector('.qc').hidden && document.querySelector('.qc').getClientRects().length > 0,
                     box: (() => { const e = document.getElementById('ss-panel'); return !!e && !e.hidden && e.getClientRects().length > 0; })(), learn: learnCtl.state().open,
                     lview: learnCtl.learnView().engine})""")
        say(not panels["card"] and not panels["box"] and not panels["learn"] and panels["lview"] is None, f"[{tag}] 5 the card, the selection box and Learn are closed ({panels})")
        say(hs1["idx"] == hs0["idx"] + 1 and hs1["len"] == hs0["idx"] + 2, f"[{tag}] 5 one undo step (idx {hs0['idx']} -> {hs1['idx']}, len {hs0['len']} -> {hs1['len']})")
        say(ev("() => window.__q463ask") == 0 and not ev("() => !!document.getElementById('nm-wq')") and "q463 kept set" in ev("() => NMSKSelectCtl.state().sets"),
            f"[{tag}] 5 nothing asked, the saved selection set is kept ({ev('() => NMSKSelectCtl.state().sets')})")
        shot(pg, f"{tag.replace(' ', '_')}_5after.png")
        press("#q301-undo"); pg.wait_for_timeout(1500)
        back = ev("() => JSON.stringify(NMSKHistory.snapshot())")
        Bk, Bf = json.loads(back), json.loads(before)
        d2 = [k for k in Bf if json.dumps(Bf[k], sort_keys=True) != json.dumps(Bk.get(k), sort_keys=True)]
        say(not d2, f"[{tag}] 5 one Undo brings the changed state back (differ: {d2[:5]})")
        # the camera: 'להתחלה' always lands on the same home view (the page's own Reset view, as the model reset): turn the figure by a
        # real drag, press again, compare
        cr = ev("() => { const r = document.querySelector('canvas').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }")
        if not phone:
            pg.mouse.move(cr[0], cr[1]); pg.mouse.down(); pg.mouse.move(cr[0] + 160, cr[1] + 40, steps=8); pg.mouse.up()
        else:
            ev("() => learnCtl.rotate(90, 1)"); pg.wait_for_timeout(3500)
        pg.wait_for_timeout(600)
        camT = ev("() => window.__viewerState().cam")
        press("#q301-home"); pg.wait_for_timeout(1500)
        cam2 = ev("() => window.__viewerState().cam")
        moved = abs(camT["az"] - cam1["az"]) + abs(camT["el"] - cam1["el"])
        same = abs(cam2["az"] - cam1["az"]) < 1e-6 and abs(cam2["el"] - cam1["el"]) < 1e-6 and abs(cam2["dist"] - cam1["dist"]) < 1e-3 * cam1["dist"]
        say(moved > 0.05 and same, f"[{tag}] 5 the camera goes home: turned by {moved:.2f} rad, 'להתחלה' brings it to the same home view ({cam2['az']:.3f}/{cam2['el']:.3f}/{cam2['dist']:.0f})")
        ev("() => { NMSKSelectCtl.del('q463 kept set'); NMSKHistory.home(); }"); pg.wait_for_timeout(800)
        say(not errs, f"[{tag}] no page errors ({errs[:2]})")
    except Exception as e:  # noqa: BLE001
        say(False, f"[{tag}] run completed ({type(e).__name__}: {str(e)[:200]})")
    finally:
        b.close(); srv.terminate()


def main() -> int:
    a = sys.argv[1:]
    vals = {a[i + 1] for i, x in enumerate(a) if x in ("--size", "--shots") and i + 1 < len(a)}
    dirs = [Path(x) for x in a if not x.startswith("--") and x not in vals and Path(x).is_dir()]
    sizes = [tuple(int(v) for v in a[i + 1].split("x")) for i, x in enumerate(a) if x == "--size" and i + 1 < len(a)] or [(1400, 800)]
    global SHOTS
    SHOTS = a[a.index("--shots") + 1] if "--shots" in a else None
    if not dirs:
        print(__doc__); return 2
    with sync_playwright() as pl:
        for d in dirs:
            for w, h in sizes:
                run(pl, d, w, h)
    print("Q463_UI_OK" if not BAD else f"Q463_UI_FAIL {len(BAD)}")
    return 0 if not BAD else 1


if __name__ == "__main__":
    raise SystemExit(main())
