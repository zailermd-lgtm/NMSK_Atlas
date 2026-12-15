#!/usr/bin/env python3
"""Q462: Play beside a selected muscle shows its activity, and the anatomy screen's first-use aids (Base Male and Base Female).

Owner (2026-12-15, translated): "The anatomy interface is still not intuitive enough. Improve it. And if a muscle is selected there must be
an option to show its activity by pressing a play button next to it."

    python3 scripts/anatomy/q462/verify_play_q462.py <built Base page dir> [<another>] [--size WxH ...] [--part AB]

Each page dir (a built viewer_zan_atlas / viewer_base_female) is copied to /dev/shm/q462v/<dir> (big files symlinked) with this checkout's
learn, history (q294), quick card, selection and layout fragments pasted in and the engine's Q462 playTint hook pasted over the built engine.
A  Play (real pointer clicks on the buttons):
   for 3 muscles (biceps brachii, rectus femoris, tibialis anterior, right side): the name card opened for it shows a Play button on its
   name row; a click on it starts the action: a joint angle of the pose (NMSKHistory.snapshot().pose) changes over time, the muscle is
   painted in the contraction colour (its pixels on screen turn red), the caption names the action in Hebrew and a source; the action
   chips (biceps: >= 3 -- flexion, supination, long-head shoulder flexion, all together) switch the joint; Pause holds the pose, the speed
   buttons set the speed; Stop puts the pose back exactly, the selection and the fade are unchanged and the undo history has no new step;
   a muscle with no animated action (masseter) has a greyed button that states the data's reason; the selection box with exactly one
   marked muscle has the same button and plays; Learn's own simulate still runs; closing the card stops and restores.
B  first-use aids (see the checks printed; added with the Part B changes).
Prints OK / FAIL lines and Q462_PLAY_OK / Q462_PLAY_FAIL n.
"""
from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q321"))
import verify_quickcard_q321 as Q          # noqa: E402  (Q.V = serve / route / ERRS)
from playwright.sync_api import sync_playwright  # noqa: E402

BAD: list[str] = []
SHOTS = None          # --shots DIR: screenshots of the states checked (for the review), none by default
SYNCS = ("sync_learn_q283", "sync_q294", "sync_quickcard_q321", "sync_q227", "sync_layout_q382", "sync_q298", "sync_q301")


def shot(pg, name):
    if SHOTS:
        try:
            Path(SHOTS).mkdir(parents=True, exist_ok=True); pg.screenshot(path=str(Path(SHOTS) / name))
        except Exception:  # noqa: BLE001
            pass


def say(ok, msg):
    print(("  OK   " if ok else "  FAIL ") + msg, flush=True)
    if not ok:
        BAD.append(msg)
    return ok


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def engine_patch(text: str) -> str:
    """the Z engine's Q462 lines (viewer/zan_atlas.template.html) pasted over a built page that predates them"""
    t = (REPO / "viewer/zan_atlas.template.html").read_text(encoding="utf-8")
    a0 = "    function colOf(o) {\n      if (q301.grey){"
    i = t.index("    /* Q462: Play of a muscle's action"); j = t.index(a0[:24], i)
    head = t[i:j]                                     # the comment + var playT
    tint = "      if (playT && playT.has(o)) return playT.c;\n"
    s0 = "        selectedId:function(){ return selected ? (selected.id || null) : null; },"
    k = t.index(s0) + len(s0); k2 = t.index("\n        orbit:", k)
    hook = t[k:k2]
    if "var playT = null;" in text:
        return text
    if text.count(a0) != 1 or text.count(s0) != 1:
        raise SystemExit("engine anchors not found once in the built page")
    text = text.replace(a0, head + "    function colOf(o) {\n" + tint + "      if (q301.grey){")
    return text.replace(s0, s0 + hook)


def page_copy(src: Path, root: str = "/dev/shm/q462v") -> Path:
    """also used to make a patched copy for the guard verifiers: page_copy(src, "<dir>")"""
    dst = Path(root) / src.name
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    mods = [_load(n, REPO / "scripts" / (n + ".py")) for n in SYNCS]
    for f in src.iterdir():
        if f.suffix == ".html":
            text = f.read_text(encoding="utf-8")
            for m in mods:
                text = m.render(text)
            (dst / f.name).write_text(engine_patch(text), encoding="utf-8")
        else:
            (dst / f.name).symlink_to(f.resolve())
    return dst


POSE = "() => { const s = NMSKHistory.snapshot(); return s.pose ? JSON.stringify(s.pose) : null; }"
STATE = "() => learnCtl.playState()"
SEL = "() => JSON.stringify(NMSKSelectCtl.snapshot())"
HIST = "() => { const s = NMSKHistory.state(); return [s.idx, s.len]; }"
RECT = """(s) => { const e = document.querySelector(s); if (!e || !e.getClientRects().length) return null; e.scrollIntoView({block: 'nearest'});
  const q = e.getBoundingClientRect(); return [q.left + q.width / 2, q.top + q.height / 2, q.width, q.height]; }"""

def pose_dist(a, b):
    import json
    if not a or not b:
        return 999.0
    A, B = json.loads(a), json.loads(b)
    m = 0.0
    for g in ("j", "r"):
        for k, v in (A.get(g) or {}).items():
            w = (B.get(g) or {}).get(k) or []
            for x, y in zip(v, w):
                m = max(m, abs(float(x) - float(y)))
    return m


def run(pl, d: Path, w: int, h: int, part: str):
    phone = w <= 460
    tag = f"{d.name} {w}x{h}"
    srv, port = Q.V.serve(d)
    b = pl.chromium.launch(args=Q.V.ARGS, executable_path="/opt/pw-browsers/chromium")
    ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, has_touch=phone, is_mobile=phone)
    pg = ctx.new_page(); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.route("**/*", Q.V.route)
    html = sorted(d.glob("atlas_viewer*.html"))[0]
    try:
        pg.goto(f"http://127.0.0.1:{port}/{html.name}", wait_until="load", timeout=240000)
        pg.wait_for_function("window.NMSKQ301 && window.NMSKSelectCtl && window.learnCtl", timeout=240000)
        try:
            pg.wait_for_selector('.mw-tile[data-mode="anat"]', timeout=120000)
            pg.evaluate("() => document.querySelector('.mw-tile[data-mode=\"anat\"]').click()"); pg.wait_for_timeout(2500)
        except Exception:
            pass
        Q.wait_ready(pg)
        pg.wait_for_function("NMSKHistory.keys().indexOf('pose') >= 0", timeout=120000)
        ev = pg.evaluate

        def tap(x, y):
            if phone:
                pg.touchscreen.tap(x, y)
            else:
                pg.mouse.click(x, y)
            pg.wait_for_timeout(500)

        def press(sel):
            r = ev(RECT, sel)
            if not r or r[2] < 2:
                return False
            tap(r[0], r[1]); return True

        if "B" in part:          # first: the tour is checked on the first visit, and is out of the way afterwards
            partb(pg, ev, tag, phone, press)
            pg.wait_for_function("NMSKHistory.keys().indexOf('pose') >= 0", timeout=120000)
        else:
            ev("() => NMSKTips.tour && NMSKTips.tour(false)")
        if "A" in part:
            ev("() => { NMSKSelectCtl.clear(); NMSKHistory.commit(); }"); pg.wait_for_timeout(800)
            for base, want in (("biceps_brachii", "elbow"), ("rectus_femoris", "knee"), ("tibialis_anterior", "ankle")):
                rid = ev("(b) => { const r = learnCtl.recsFor(b, 'r', null); return r.length ? r[0] : null; }", base)
                if not say(rid is not None, f"[{tag}] {base}: a right-side structure on this page ({rid})"):
                    continue
                ev("(id) => NMSKQuick.open(id, null, null)", rid); pg.wait_for_timeout(900)
                info = ev("(id) => learnCtl.playInfo(id)", rid)
                okb = ev(RECT, ".qc .qc-head .lnp-go")
                nm = ev("() => { const a = document.querySelector('.qc .qc-head .lnp-go'), n = document.querySelector('.qc .qc-name'); return a && n ? Math.abs(a.getBoundingClientRect().top - n.getBoundingClientRect().top) : null; }")
                say(okb is not None and okb[2] >= 30 and nm is not None and nm < 40, f"[{tag}] {base}: Play button on the name row of the card ({okb and [round(v) for v in okb]}, row offset {nm})")
                p0, s0, h0 = ev(POSE), ev(SEL), ev(HIST)
                press(".qc .qc-head .lnp-go"); pg.wait_for_timeout(300)
                samples = []
                for _ in range(5):
                    pg.wait_for_timeout(450); samples.append(ev(POSE))
                st = ev(STATE)
                shot(pg, f"{tag.replace(' ', '_')}_A_{base}_play.png")
                moved = max(pose_dist(p0, s) for s in samples)
                distinct = len({s for s in samples})
                say(st["on"] and moved > 5 and distinct >= 3, f"[{tag}] {base}: playing, the pose changes over time (max {moved:.1f} deg, {distinct}/5 distinct samples)")
                tr = st.get("tracks") or []
                say(any(want in t["h"][1] for t in tr), f"[{tag}] {base}: the {want} is driven ({[t['h'][1] for t in tr]})")
                say(st["tint"] > 0, f"[{tag}] {base}: the muscle is painted in the contraction colour ({st['tint']} meshes)")
                cap = ev("() => { const h = document.querySelector('.qc [data-lnp-host=card]'); return h ? {cap: (h.querySelector('[data-lnp=cap]') || {}).textContent || '', src: (h.querySelector('[data-lnp=src]') || {}).textContent || ''} : null; }")
                say(cap and len(cap["cap"]) > 5 and any("֐" <= ch <= "׿" for ch in cap["cap"]) and "טווח" in cap["cap"]
                    and "מקור" in cap["src"] and len(cap["src"]) > 20,
                    f"[{tag}] {base}: Hebrew caption with range and a source ({cap and cap['cap'][:70]} | {cap and cap['src'][:70]})")
                if base == "biceps_brachii":
                    chips = ev("() => [...document.querySelectorAll('.qc .lnp-acts .lnp-a')].map(b => b.textContent)")
                    say(len(chips) >= 3, f"[{tag}] biceps: action chips {chips}")
                    if len(chips) >= 2:
                        press(".qc .lnp-acts .lnp-a[data-ri='1']"); pg.wait_for_timeout(1200)
                        st2 = ev(STATE)
                        say(st2["on"] and st2["ri"] == 1 and any("forearm" in t["h"][1] for t in (st2.get("tracks") or [])),
                            f"[{tag}] biceps: the second chip plays supination ({[t['h'][1] for t in (st2.get('tracks') or [])]})")
                    press(".qc [data-lnp=play]"); pg.wait_for_timeout(400)
                    a1 = ev(POSE); pg.wait_for_timeout(900); a2 = ev(POSE)
                    say(ev(STATE)["paused"] and pose_dist(a1, a2) < 0.01, f"[{tag}] biceps: Pause holds the pose ({pose_dist(a1, a2):.3f})")
                    press(".qc [data-lnp=play]"); pg.wait_for_timeout(200)
                    press(".qc .lnp-spd[data-sp='2']"); pg.wait_for_timeout(200)
                    say(not ev(STATE)["paused"] and ev(STATE)["speed"] == 2, f"[{tag}] biceps: resumed, speed 2x")
                    press(".qc .lnp-spd[data-sp='1']")
                press(".qc [data-lnp=stop]"); pg.wait_for_timeout(1200)
                p1, s1, h1, st3 = ev(POSE), ev(SEL), ev(HIST), ev(STATE)
                say(not st3["on"] and pose_dist(p0, p1) < 1e-6, f"[{tag}] {base}: Stop puts the pose back (max diff {pose_dist(p0, p1):.2e})")
                say(s0 == s1 and st3["tint"] == 0, f"[{tag}] {base}: selection / fade unchanged, colour cleared")
                say(h0 == h1, f"[{tag}] {base}: no undo step added (history {h0} -> {h1})")
            # a muscle with no animated action
            mid = ev("() => { const r = learnCtl.recsFor('masseter', 'r', null); return r.length ? r[0] : null; }")
            if say(mid is not None, f"[{tag}] masseter on the page ({mid})"):
                ev("(id) => NMSKQuick.open(id, null, null)", mid); pg.wait_for_timeout(900)
                g = ev("() => { const b = document.querySelector('.qc .qc-head .lnp-go'); return b ? {dis: b.getAttribute('aria-disabled'), t: b.title} : null; }")
                press(".qc .qc-head .lnp-go"); pg.wait_for_timeout(600)
                why = ev("() => { const e = document.querySelector('.qc [data-lnp=why]'); return e ? e.textContent : null; }")
                shot(pg, f"{tag.replace(' ', '_')}_A_masseter.png")
                say(g and g["dis"] == "true" and why and "בובה" in why and not ev(STATE)["on"],
                    f"[{tag}] masseter: greyed button with the data's reason ({why and why[:80]})")
            # closing the card mid-play restores
            rid = ev("() => learnCtl.recsFor('biceps_brachii', 'r', null)[0]")
            ev("(id) => NMSKQuick.open(id, null, null)", rid); pg.wait_for_timeout(800)
            p0 = ev(POSE); press(".qc .qc-head .lnp-go"); pg.wait_for_timeout(1500)
            ev("() => NMSKQuick.close()"); pg.wait_for_timeout(900)
            say(not ev(STATE)["on"] and pose_dist(p0, ev(POSE)) < 1e-6, f"[{tag}] closing the card mid-play stops and restores the pose")
            # the selection box with exactly one marked muscle
            ev("(id) => { NMSKSelectCtl.markIds([id], true, true, true); NMSKSelectCtl.openPanel(); }", rid); pg.wait_for_timeout(1500)
            okss = ev(RECT, "#lnp-ss .lnp-go")
            if say(okss is not None, f"[{tag}] selection box (one marked muscle): Play button ({okss and [round(v) for v in okss]})"):
                p0 = ev(POSE); press("#lnp-ss .lnp-go"); pg.wait_for_timeout(1800)
                st = ev(STATE); moved = pose_dist(p0, ev(POSE))
                say(st["on"] and moved > 3 and "ss" in st["hosts"], f"[{tag}] selection box: Play runs (moved {moved:.1f} deg)")
                press("#lnp-ss [data-lnp=stop]"); pg.wait_for_timeout(900)
                say(pose_dist(p0, ev(POSE)) < 1e-6, f"[{tag}] selection box: Stop restores")
            ev("() => { NMSKSelectCtl.closePanel && NMSKSelectCtl.closePanel(); NMSKSelectCtl.clear(); NMSKQuick.close(); NMSKHistory.commit(); }"); pg.wait_for_timeout(600)
            # Learn's own simulate still works
            # (checked at once: with no structure selected the Learn panel closes itself within 0.4 s -- Q312, unchanged)
            ok = ev("() => { learnCtl.open(true); learnCtl.pickMuscle('biceps_brachii', 'r'); const a = learnCtl.simulateRow(0); const s = learnCtl.animState(); return [a, !!s, s ? s.tracks : null]; }")
            say(ok[0] and ok[1], f"[{tag}] Learn: its own action rows still animate ({ok})")
            ev("() => learnCtl.open(false)")
        say(not errs, f"[{tag}] no page errors ({errs[:2]})")
    except Exception as e:  # noqa: BLE001
        say(False, f"[{tag}] run completed ({type(e).__name__}: {str(e)[:200]})")
    finally:
        b.close(); srv.terminate()


def partb(pg, ev, tag, phone, press):
    """B: the first-use aids -- tour (auto on the first visit, step 1 -> 2 by selecting, Next, Done, remembered after a reload), the
    "what can I do now" line (adapts: none / muscle / many / play; kept out of the figure window; steps aside on a phone while the card is
    open), long-press help on touch (the title shows, the press does nothing else), Esc stops a playing action and restores"""
    G = "() => NMSKTips.guide()"
    ev("() => { NMSKSelectCtl.clear(); NMSKQuick.close(); learnCtl.playStop(); }"); pg.wait_for_timeout(1500)
    g = ev(G)
    shot(pg, f"{tag.replace(' ', '_')}_B_tour1.png")
    say(g["tourShown"] and g["step"] == 0, f"[{tag}] B tour: shown on the first visit, step 1 ({g})")
    rid = ev("() => learnCtl.recsFor('biceps_brachii', 'r', null)[0]")
    ev("(id) => NMSKQuick.open(id, null, null)", rid); pg.wait_for_timeout(1800)
    g = ev(G)
    shot(pg, f"{tag.replace(' ', '_')}_B_tour2.png")
    say(g["tourShown"] and g["step"] == 1, f"[{tag}] B tour: selecting a structure moves it to step 2 ({g['step']})")
    press("#nmsk-tour .nt-next"); pg.wait_for_timeout(500)
    say(ev(G)["step"] == 2, f"[{tag}] B tour: Next -> step 3")
    press("#nmsk-tour .nt-next"); pg.wait_for_timeout(900)
    g = ev(G)
    say(not g["tourShown"] and g["tour"] == "done", f"[{tag}] B tour: Done closes it and remembers ({g['tour']})")
    # the hint line
    ev("() => NMSKQuick.close()"); pg.wait_for_timeout(1600)
    g = ev(G)
    fw = ev("() => window.NMSKLayout && NMSKLayout.figureWindow ? NMSKLayout.figureWindow() : null")
    hr = ev("() => { const e = document.getElementById('nmsk-hint'); if (!e || e.hidden) return null; const r = e.getBoundingClientRect(); return {l: r.left, t: r.top, r: r.right, b: r.bottom}; }")
    over = bool(fw and hr and not (hr["r"] <= fw["l"] or hr["l"] >= fw["r"] or hr["b"] <= fw["t"] or hr["t"] >= fw["b"]))
    say(g["hintShown"] and g["hintKind"] == "none" and "על מבנה" in (g["hintText"] or ""), f"[{tag}] B hint, nothing selected: {g['hintText'][:70] if g['hintText'] else None}")
    # Q410's rule: an opaque overlay must stay out of the figure window; a translucent one (background alpha < 0.3, no backdrop
    # filter) may lie over the figure -- the hint is translucent so it never shrinks the window
    tr = ev("() => { const e = document.getElementById('nmsk-hint'); if (!e) return null; const cs = getComputedStyle(e); const m = cs.backgroundColor.match(/rgba?\\(([^)]+)\\)/); const p = m ? m[1].split(',').map(Number) : []; const a = p.length > 3 ? p[3] : 1; return a < 0.3 && (cs.backdropFilter || 'none') === 'none'; }")
    say(hr is not None and (not over or tr), f"[{tag}] B hint: out of the figure window, or translucent over it (over={over}, translucent={tr}; {hr and [round(v) for v in hr.values()]} vs {fw})")
    ev("(id) => NMSKQuick.open(id, null, null)", rid); pg.wait_for_timeout(1600)
    g = ev(G)
    if phone:
        say(not g["hintShown"], f"[{tag}] B hint steps aside on a phone while the card is open")
    else:
        say(g["hintShown"] and g["hintKind"] == "muscle" and "▶" in (g["hintText"] or ""), f"[{tag}] B hint, a muscle on the card: {(g['hintText'] or '')[:80]}")
    ev("() => { NMSKQuick.close(); const C = NMSKSelectCtl; C.markIds(learnCtl.recsFor('biceps_brachii', 'r', null).concat(learnCtl.recsFor('rectus_femoris', 'r', null), learnCtl.recsFor('tibialis_anterior', 'r', null)), true, true, true); C.closePanel && C.closePanel(); }")
    pg.wait_for_timeout(1600)
    g = ev(G)
    shot(pg, f"{tag.replace(' ', '_')}_B_hint_many.png")
    say(g["hintKind"] == "many" and "מסומנים" in (g["hintText"] or ""), f"[{tag}] B hint, several marked: {(g['hintText'] or '')[:70]}")
    ev("() => { NMSKSelectCtl.clear(); NMSKHistory.commit(); }"); pg.wait_for_timeout(800)
    # Esc stops a playing action
    p0 = ev(POSE)
    ev("(id) => learnCtl.play(id, 0)", rid)
    for _ in range(8):
        pg.wait_for_timeout(500); g = ev(G)
        if g["hintKind"] == "play":
            break
    if not phone:
        say(g["hintKind"] == "play", f"[{tag}] B hint while playing: {(g['hintText'] or '')[:70]} (shown {g['hintShown']}, playing {ev(STATE)['on']})")
    ev("() => document.activeElement && document.activeElement.blur && document.activeElement.blur()")
    pg.keyboard.press("Escape"); pg.wait_for_timeout(900)
    say(not ev(STATE)["on"] and pose_dist(p0, ev(POSE)) < 1e-6, f"[{tag}] B Esc stops the action and restores the pose")
    # collapse to "?" and back
    press("#nmsk-hint .nh-x"); pg.wait_for_timeout(900)
    g1 = ev(G)
    press("#nmsk-hint .nh-q"); pg.wait_for_timeout(900)
    g2 = ev(G)
    say(g1["hintKind"] == "min" and g1["hint"] is False and g2["hint"] is True and g2["hintShown"], f"[{tag}] B hint: x folds it to '?', '?' opens it again")
    if phone:
        # long-press help on a button with a title (CDP touch events: a real touch press, no click handler runs)
        sel = "#nmsk-hint .nh-q"
        r = ev(RECT, sel)
        ev("(s) => { window.__q462c = 0; document.querySelector(s).addEventListener('click', () => { window.__q462c++; }); }", sel)
        cdp = pg.context.new_cdp_session(pg)
        st = {"open": False, "text": None}
        for _ in range(2):          # a second press if the first was taken by a passing re-layout (load-sensitive)
            r = ev(RECT, sel)
            cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": r[0], "y": r[1]}]})
            pg.wait_for_timeout(1200)
            st = ev("() => NMSKTips.state()")
            cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
            pg.wait_for_timeout(700)
            if st["open"]:
                break
        title = ev("(s) => document.querySelector(s).title", sel)
        say(st["open"] and st["text"] == title and ev("() => window.__q462c") == 0 and not ev(G)["tourShown"],
            f"[{tag}] B long-press shows the button's help and does not press it ({(st['text'] or '')[:50]}, clicks {ev('() => window.__q462c')})")
    # remembered after a reload
    pg.reload(wait_until="load", timeout=240000)
    pg.wait_for_function("window.NMSKQ301 && window.NMSKSelectCtl && window.NMSKTips && NMSKTips.guide", timeout=240000)
    try:
        pg.wait_for_selector('.mw-tile[data-mode="anat"]', timeout=120000)
        ev("() => document.querySelector('.mw-tile[data-mode=\"anat\"]').click()")
    except Exception:
        pass
    pg.wait_for_timeout(4000)
    g = ev(G)
    say(not g["tourShown"] and g["tour"] == "done" and g["hintShown"], f"[{tag}] B after a reload: no tour, the hint line is there ({g['tour']})")


def main() -> int:
    a = sys.argv[1:]
    vals = {a[i + 1] for i, x in enumerate(a) if x in ("--size", "--part", "--shots") and i + 1 < len(a)}
    dirs = [Path(x) for x in a if not x.startswith("--") and x not in vals and Path(x).is_dir()]
    sizes = []
    for i, x in enumerate(a):
        if x == "--size" and i + 1 < len(a):
            w, h = a[i + 1].split("x"); sizes.append((int(w), int(h)))
    part = a[a.index("--part") + 1] if "--part" in a else "AB"
    global SHOTS
    SHOTS = a[a.index("--shots") + 1] if "--shots" in a else None
    sizes = sizes or [(1400, 800)]
    if not dirs:
        print(__doc__); return 2
    with sync_playwright() as pl:
        for src in dirs:
            d = page_copy(src)
            for w, h in sizes:
                run(pl, d, w, h, part)
    print("Q462_PLAY_OK" if not BAD else f"Q462_PLAY_FAIL {len(BAD)}")
    return 0 if not BAD else 1


if __name__ == "__main__":
    raise SystemExit(main())
