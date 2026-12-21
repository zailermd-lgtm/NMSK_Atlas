#!/usr/bin/env python3
"""Q476: Pose is not stuck under a playing muscle action, and the page stays responsive (Base M / F, real headless Chromium).

Owner (2026-12-21, translated): "In POSE mode the application got stuck for me. Check and fix."
Owner's hint (same day): "I pressed the innervation entry first, then I think I went to Pose".
What was found (no JS hang anywhere -- every action returned, no infinite loop; two ways Pose stopped answering):
  a  phone, Pose open: q344.css forced the chip row's `bottom` above the panel but kept the `top` the layout had given it, so the fixed
     #sa-bar was stretched between the two -- after the innervation mode (row parked at the bottom) 254 px tall, y 295-549, an invisible
     box over the thighs and knees that took every touch meant for the model (no dot, no ring, no tap): Pose looked frozen. Fix: the lift
     also sets top:auto (q344.css), and the row's own box takes no touch, only its chips (q300.css).
  b  Q462's Play loops by default and drives the rig with apply() on every frame; with Pose open every turn, slider and preset was
     overwritten at the next frame (knee set to 90 read -2.7 1.5 s later), Undo recorded nothing. Fix: the user taking hold of the pose
     (opening Pose, a ring, a joint, a control of the panel; viewer/pose/pose.js take()) stops the action first (viewer/learn/learn.js).

From a fresh load that starts on the mode wall's INNERVATION tile:
  0  myotomes, dermatomes, cutaneous nerves with a nerve chosen; the mode's exit; Pose from the bar and a real drag on the knee's ring
     (the knee turns and stays); again after 'Muscles & nerves' > cutaneous, after Bones (attachments), with a cut on, with CT open;
Then, per page and size (1400x800 mouse; 390x844 touch context, finger drags through CDP):
  1  a muscle's action plays (desktop: the selection box's real ▶ button; phone: learnCtl.play, as the box closes there) and loops;
  2  Pose from the bar (real click / tap): the action stops, the history records again, the pose is the start pose again;
  3  the action again, then a real drag on the knee's ring: the action stops, the knee turned and STAYS turned 1.5 s later;
  4  the action again, then a real press on a slider of the panel: stops, the pose is no longer the start pose and does not move;
  5  the action again, then the panel's 'Anatomical position': stops, the pose stays there; Undo works (one step back);
  after EVERY action: the page answers (watchdog), no point of the screen hits the chip row's own empty box, a drag on empty background still turns the camera, and the
  longest task is reported. Long tasks: software GL (swiftshader) draws one frame of these pages in 0.4-2 s (the pre-Q476 plain
  Pose drags measured 1.1-2.3 s, all inside readPixels / the draw), so a task > 1 s is REPORTED and only a task > 3 s or a page
  that does not answer is a FAIL (a freeze is unbounded).

    python3 scripts/anatomy/q476/verify_pose_nofreeze_q476.py PAGE_DIR [PAGE_DIR ...] [--sizes=1400x800,390x844]
Prints OK / FAIL lines and Q476_POSE_OK or Q476_POSE_FAIL n.
"""
from __future__ import annotations

import os
import sys
import threading
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q321"))
import verify_quickcard_q321 as Q          # noqa: E402  (Q.V = serve / route / ARGS; Q.wait_ready; Q.page_copy)
from playwright.sync_api import sync_playwright  # noqa: E402

BAD: list[str] = []
LT_FAIL = 3000

HB = """() => { if (window.__q476hb) return true; const H = window.__q476hb = {max:0, last:performance.now(), lt:[]};
  setInterval(() => { const n = performance.now(), g = n - H.last; if (g > H.max) H.max = g; H.last = n; }, 50);
  try { new PerformanceObserver(l => l.getEntries().forEach(e => H.lt.push(Math.round(e.duration)))).observe({type:'longtask'}); } catch (e) {}
  return true; }"""
HBREAD = "() => { const H = window.__q476hb, r = {gap: Math.round(H.max), lt: Math.max(0, ...H.lt)}; H.max = 0; H.lt = []; return r; }"
PS = "() => { const s = learnCtl.playState(); return {on: s.on, phase: s.phase, cycles: s.cycles, held: !!(NMSKHistory.held && NMSKHistory.held())}; }"
PV = "() => { const p = document.getElementById('pose-panel'); return !!(p && !p.hidden && p.getClientRects().length); }"
POSE = "() => JSON.stringify(__poseApi.pose())"
CAM = "() => { const c = window.__q334.cam(); return [c.az, c.el, c.dist].map(v => Math.round(v * 1e4) / 1e4); }"
MUS = ("rectus_femoris_l", "rectus_femoris_r", "biceps_brachii_r")


def say(ok, msg):
    print(("  OK   " if ok else "  FAIL ") + msg, flush=True)
    if not ok:
        BAD.append(msg)
    return ok


def run(pl, src: Path, w: int, h: int):
    phone = w <= 460
    tag = f"{src.name} {w}x{h}"
    d = Q.page_copy(src, False)
    srv, port = Q.V.serve(d)
    b = pl.chromium.launch(args=Q.V.ARGS, executable_path="/opt/pw-browsers/chromium")
    ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, has_touch=phone, is_mobile=phone)
    pg = ctx.new_page(); errs: list[str] = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200])); pg.route("**/*", Q.V.route)
    worst = [0, ""]
    try:
        html = sorted(d.glob("atlas_viewer*.html"))[0]
        pg.goto(f"http://127.0.0.1:{port}/{html.name}", wait_until="load", timeout=240000)
        pg.wait_for_function("window.NMSKQ301 && window.NMSKSelectCtl", timeout=240000)
        try:
            pg.wait_for_selector('.mw-tile[data-mode="inn"]', timeout=120000)      # the owner's start: the innervation tile of the mode wall
            loc = pg.locator('.mw-tile[data-mode="inn"]'); (loc.tap() if phone else loc.click()); pg.wait_for_timeout(4000)
        except Exception:  # noqa: BLE001
            pass
        pg.wait_for_function("window.__poseApi && __poseApi.ready() && window.learnCtl && learnCtl.playState", timeout=240000)
        ev = pg.evaluate
        ev(HB); ev("() => window.__q334.cam({})"); pg.wait_for_timeout(1200); ev(HBREAD)
        cdp = ctx.new_cdp_session(pg) if phone else None

        def guarded(what, fn, secs=60):
            fired = []
            t = threading.Timer(secs, lambda: (fired.append(1), print(f"  FAIL [{tag}] {what}: no answer within {secs} s -- the page hangs", flush=True), os._exit(3)))
            t.daemon = True; t.start()
            try:
                return fn()
            finally:
                t.cancel()

        def tap(x, y):
            if phone: pg.touchscreen.tap(x, y)
            else: pg.mouse.click(x, y)

        def press(sel):      # a real click / tap; the phone's bar scrolls sideways, so the target is brought into view first
            loc = pg.locator(sel).first
            if not ev("(s) => { const e = document.querySelector(s); return !!(e && e.getClientRects().length); }", sel): return False
            loc.scroll_into_view_if_needed(timeout=10000)
            (loc.tap if phone else loc.click)(timeout=10000); return True

        def touch(kind, x=None, y=None):
            cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [] if x is None else [{"x": x, "y": y}]})

        def drag(x0, y0, x1, y1, n=10):
            if phone:
                touch("touchStart", x0, y0)
                for i in range(1, n + 1): touch("touchMove", x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n); pg.wait_for_timeout(16)
                touch("touchEnd")
            else:
                pg.mouse.move(x0, y0); pg.mouse.down()
                for i in range(1, n + 1): pg.mouse.move(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n); pg.wait_for_timeout(16)
                pg.mouse.up()

        def responsive(what):
            """the page answers (watchdog), the camera still turns on a drag on empty background; the longest task since the last check"""
            def chk():
                hb = ev(HBREAD)
                p = ev("""() => { const c = document.getElementById('view').getBoundingClientRect();
                  for (const fx of [0.06, 0.94, 0.12, 0.88, 0.2, 0.8]) for (const fy of [0.5, 0.35, 0.65, 0.25, 0.75]) {
                    const x = c.left + c.width * fx, y = c.top + c.height * fy, t = document.elementFromPoint(x, y);
                    if (t && t.id === 'view' && !window.__q334.pickAt(x - c.left, y - c.top)) return [x, y]; }
                  return null; }""")
                c0 = ev(CAM)
                if p: drag(p[0], p[1], p[0] + 50, p[1] + 8, 6); pg.wait_for_timeout(500)
                c1 = ev(CAM)
                return hb, p, c0, c1
            hb, p, c0, c1 = guarded(what + " (responsiveness)", chk)
            wall = ev("""() => { const out = []; for (let x = 10; x < innerWidth; x += 20) for (let y = 10; y < innerHeight; y += 20) {
                const e = document.elementFromPoint(x, y); if (e && (e.id === 'sa-bar' || e.id === 'q301-bar' && false)) out.push([x, y]); } return out.length ? [out.length, out[0], out[out.length - 1]] : null; }""")
            say(not wall, f"[{tag}] {what}: no empty box of the chip row takes the touches meant for the model (hits on #sa-bar itself: {wall})")
            big = max(hb["gap"], hb["lt"])
            if big > worst[0]: worst[0], worst[1] = big, what
            say(big <= LT_FAIL and (p is None or c0 != c1),
                f"[{tag}] {what}: answers; longest task {hb['lt']} ms, main-thread gap {hb['gap']} ms{' (> 1 s: software GL frame)' if big > 1000 else ''}; "
                f"camera turns on an empty-background drag ({'no free point' if p is None else str(c0 != c1)})")

        def ring_drag(j):
            def go():
                p = ev("""(id) => { const P = window.__poseApi, r = P.rig(), q = r.joints.filter(x => x.id === id)[0]; const M = P.matrices()[r.segs[q.seg][1]], c = q.c;
                  return P.screen([M[0]*c[0]+M[1]*c[1]+M[2]*c[2]+M[3], M[4]*c[0]+M[5]*c[1]+M[6]*c[2]+M[7], M[8]*c[0]+M[9]*c[1]+M[10]*c[2]+M[11]]); }""", j)
                if phone:
                    s = ev("() => __poseApi.ringState()"); dots = {x[0]: x[1:] for x in s.get("dots", [])}
                    if j not in dots: return "no dot for %s (dots %s, rings on %s)" % (j, sorted(dots), s.get("on"))
                    pg.touchscreen.tap(*dots[j]); pg.wait_for_timeout(600)
                else:
                    pg.mouse.move(p[0] + 30, p[1] + 4); pg.wait_for_timeout(150); pg.mouse.move(p[0] + 2, p[1] + 1); pg.wait_for_timeout(500)
                g = ev("""(j) => { const g = [...document.querySelectorAll('#pz-rings .pz-grab')].filter(g => g.dataset.j === j)[0]; if (!g) return null;
                    if (g.dataset.bar) { const a = [+g.getAttribute('x1'), +g.getAttribute('y1')], b = [+g.getAttribute('x2'), +g.getAttribute('y2')]; return [a, [(a[0]+b[0])/2, (a[1]+b[1])/2], b]; }
                    return g.getAttribute('points').trim().split(/\\s+/).map(s => s.split(',').map(Number)); }""", j)
                if not g: return "no ring for %s (held %s, joint %s, knee at %s over %s; chip row at %s)" % (j, ev("() => __poseApi.ringState().held"), ev("() => __poseApi.ringState().joint"),
                                                                                        p and [round(v) for v in p[:2]], p and ev("(p) => { const e = document.elementFromPoint(p[0], p[1]); return e ? e.tagName + '#' + e.id + '.' + String(e.className && e.className.baseVal !== undefined ? e.className.baseVal : e.className).slice(0, 40) : null; }", p[:2]), ev("() => { const e = document.getElementById('sa-bar'); if (!e) return null; const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom].map(Math.round); }"))
                a, z = g[len(g) // 3], g[len(g) // 2]
                drag(a[0], a[1], z[0], z[1], 10)
                return True
            return guarded("ring drag " + j, go)

        def play(ui):
            if ui and not phone:
                mid = ev("(L) => { const x = __poseIndex(); return L.filter(k => x[k])[0]; }", list(MUS))
                ev("(id) => { NMSKSelectCtl.markIds([id], true, true); NMSKSelectCtl.openPanel(); return 1; }", mid); pg.wait_for_timeout(1500)
                ok = press(f".lnp-go[data-id='{mid}']")
                say(ok, f"[{tag}] the selection box shows the ▶ of {mid} and it is pressed")
            else:
                mid = ev("(L) => { const x = __poseIndex(); return L.filter(k => x[k])[0]; }", list(MUS))
                ev("(id) => learnCtl.play(id)", mid)
            pg.wait_for_timeout(1800)
            return mid

        def stuck_after(what):
            """1.5 s apart the pose is the same and the action is off: the user's change stays"""
            p0 = ev(POSE); s0 = ev(PS); pg.wait_for_timeout(1500); p1 = ev(POSE); s1 = ev(PS)
            return p0 == p1 and not s0["on"] and not s1["on"] and not s1["held"], s1

        IS = "() => { try { const s = __innState(); return {on: s.on, layer: s.layer, mode: NMSKModes.current()}; } catch (e) { return {err: String(e)}; } }"

        def pose_turn(what):
            """Pose from the bar, a real drag on the knee's ring: the knee turns and stays; then Pose closed, the pose reset"""
            if not ev(PV):
                try: guarded("bar Pose", lambda: press("#qg-pose"))
                except Exception as e:  # noqa: BLE001  (an open window may cover the bar: then Pose's own entry, as the window's Pose button does)
                    print(f"  info [{tag}] {what}: the bar's Pose is covered ({str(e).splitlines()[0][:80]}); Pose opened by its own entry", flush=True)
                    ev("() => __poseApi.open(true)")
                pg.wait_for_timeout(1500)
            if not ev(PV) and press("#btn-pose"): pg.wait_for_timeout(1200)
            ev("() => { __poseApi.rings(true); __poseApi.ringHold(null); return 1; }"); pg.wait_for_timeout(500)
            for ty in (-250.0, -500.0, -100.0, -650.0, -800.0, 0.0):      # the knee in view (as Q452) and not under a bar of the page (the phone's chip row)
                ev("(c) => window.__q334.cam(c)", {"az": -1.1, "el": 0.05, "dist": 2300.0 if phone else 1500.0, "tgt": [-80.0, ty, 0.0]}); pg.wait_for_timeout(900)
                ok_ = ev("""() => { const P = window.__poseApi, r = P.rig(), q = r.joints.filter(x => x.id === 'knee_l')[0], M = P.matrices()[r.segs[q.seg][1]], c = q.c;
                    const p = P.screen([M[0]*c[0]+M[1]*c[1]+M[2]*c[2]+M[3], M[4]*c[0]+M[5]*c[1]+M[6]*c[2]+M[7], M[8]*c[0]+M[9]*c[1]+M[10]*c[2]+M[11]]);
                    if (!p) return false; return [[0, 0], [40, 0], [-40, 0], [0, 40], [0, -40]].every(d => { const e = document.elementFromPoint(p[0] + d[0], p[1] + d[1]); return e && (e.id === 'view' || e.closest('#pz-rings')); }) ? true : [Math.round(p[0]), Math.round(p[1])]; }""")
                if ok_ is True: break
                print(f"  info [{tag}] {what}: camera target y {ty}: the knee at {ok_} is covered", flush=True)
                if os.environ.get("Q476_DIAG"):
                    print("  diag", ev("() => { const e = document.getElementById('sa-bar'); return [e && e.innerText.slice(0, 400), e && e.className, JSON.stringify(NMSKShowAll.chips()).slice(0, 300), e && e.children.length]; }"), flush=True)
                    pg.screenshot(path=os.environ["Q476_DIAG"] + f"/diag_{w}.png"); os.environ.pop("Q476_DIAG")
            r = ring_drag("knee_l"); pg.wait_for_timeout(900)
            k1 = ev("() => __poseApi.pose().j.knee_l[0]"); pg.wait_for_timeout(1500); k2 = ev("() => __poseApi.pose().j.knee_l[0]")
            k0 = ev("() => __poseApi.restPose().j.knee_l[0]")
            say(ev(PV) and r is True and abs(k1 - k0) > 2 and abs(k2 - k1) < 1e-6,
                f"[{tag}] {what}: Pose opens ({ev(PV)}), a drag on the knee's ring ({r}) turns it ({k0:.1f} -> {k1:.1f}) and it stays ({k2:.1f} 1.5 s later)")
            responsive(what)
            ev("() => { __poseApi.ringHold(null); __poseApi.reset(); __poseApi.open(false); return 1; }"); pg.wait_for_timeout(1200)

        # ---------------- 0 the owner's sequence (Q476 hint): innervation first, then Pose
        say(ev("() => NMSKModes.current()") == "inn", f"[{tag}] 0 the mode wall's innervation tile entered the mode ({ev(IS)})")
        for lay in ("myo", "derm", "cut"):
            guarded("inn layer " + lay, lambda: press('.inn-ctl [data-layer="%s"]' % lay)); pg.wait_for_timeout(2500)
            ch = guarded("inn chip", lambda: ev("() => { const b = [...document.querySelectorAll('.inn-chip')].filter(b => /Femoral|Lateral femoral cutaneous/.test(b.textContent) && b.getClientRects().length)[0]; if (!b) return null; b.click(); return b.textContent.trim().slice(0, 40); }"))
            pg.wait_for_timeout(2000)
            say(ev(IS).get("layer") == lay, f"[{tag}] 0 innervation shows '{lay}', a nerve chosen ({ch})")
            responsive("0 innervation " + lay)
        guarded("mb-exit", lambda: press("#mb-exit") or press("#mb-exit-x")); pg.wait_for_timeout(3000)
        say(ev("() => NMSKModes.current()") in (None, "anat"), f"[{tag}] 0 the mode's exit leads to anatomy ({ev(IS)})")
        pose_turn("0 innervation -> exit -> Pose")
        # the mode left on: the innervation's 'Muscles & nerves' entry again, then Pose from inside the anatomy bar
        guarded("qg-muscles", lambda: press("#qg-muscles")); pg.wait_for_timeout(600)
        guarded("mx cut", lambda: press('#nm-mxa button[data-mx="cut"]')); pg.wait_for_timeout(2600)
        say(ev(IS).get("layer") == "cut", f"[{tag}] 0 'Muscles & nerves' > cutaneous from the bar ({ev(IS)})")
        if ev("() => NMSKModes.current() === 'inn'"):
            guarded("mb-exit", lambda: press("#mb-exit") or press("#mb-exit-x")); pg.wait_for_timeout(3000)
        pose_turn("0 cutaneous -> Pose")
        # other orders: bones (attachments) -> Pose, a cut -> Pose, CT -> Pose
        guarded("qg-muscles", lambda: press("#qg-muscles")); pg.wait_for_timeout(600)
        guarded("mx bones", lambda: press('#nm-mxa button[data-mx="bones"]')); pg.wait_for_timeout(2600)
        pose_turn("0 bones (attachments) -> Pose")
        guarded("cut", lambda: ev("() => { NMSKShowAll.clearAll(); return NMSKShowAll.drive('cut'); }")); pg.wait_for_timeout(1500)
        pose_turn("0 a cut on -> Pose")
        ev("() => NMSKShowAll.clearAll()"); pg.wait_for_timeout(800)
        if ev("() => !!(window.NMSKImaging && NMSKImaging.open)"):
            guarded("imaging", lambda: ev("() => { NMSKImaging.open(); NMSKImaging.set({modality: 'ct'}); return 1; }"), 120); pg.wait_for_timeout(3000)
            pose_turn("0 CT open -> Pose")
            ev("() => NMSKImaging.close()"); pg.wait_for_timeout(1500)

        # ---------------- 1 the action plays and loops
        rest0 = ev(POSE)
        ev("() => { __poseApi.reset(); NMSKSelectCtl.markIds([], true, true, true); return 1; }"); pg.wait_for_timeout(800); rest0 = ev(POSE)
        mid = guarded("play", lambda: play(True))
        s = ev(PS); p0 = ev(POSE); p1 = p0
        for _ in range(8):      # a software-GL frame can take over a second: look for up to ~4 s
            pg.wait_for_timeout(500); p1 = ev(POSE)
            if p1 != p0: break
        say(s["on"] and s["held"] and p0 != p1, f"[{tag}] 1 {mid}'s action plays (phase {s['phase']}), the pose moves frame to frame, the history is held")
        responsive("1 action playing")

        # ---------------- 2 Pose from the bar
        guarded("bar Pose", lambda: press("#qg-pose")); pg.wait_for_timeout(1500)
        if not ev(PV): guarded("btn-pose", lambda: press("#btn-pose")); pg.wait_for_timeout(1200)
        ok, s = stuck_after("pose open")
        say(ev(PV) and ok and ev(POSE) == rest0, f"[{tag}] 2 Pose opens ({ev(PV)}); the action stopped ({s}); the start pose is back and stays")
        ev("() => __poseApi.rings(true)"); pg.wait_for_timeout(400)
        responsive("2 Pose open")

        # ---------------- 3 the action again, then a turn on the knee's ring
        play(False)
        # paused mid-action: its frame loop still re-applies the pose every frame (the fight being tested), but the ring stays put --
        # at ~1 s per software-GL frame a moving knee carries its ring away between reading it and the press
        pg.wait_for_timeout(1200); ev("() => learnCtl.playSet('paused', true)"); pg.wait_for_timeout(800)
        k0 = ev("() => __poseApi.pose().j.knee_l[0]"); s = ev(PS)
        say(s["on"], f"[{tag}] 3 the action plays again while Pose is open ({s['phase']})")
        r = ring_drag("knee_l"); pg.wait_for_timeout(800)
        k1 = ev("() => __poseApi.pose().j.knee_l[0]"); ok, s = stuck_after("ring")
        k2 = ev("() => __poseApi.pose().j.knee_l[0]")
        say(r is True and ok and abs(k1 - ev("() => __poseApi.restPose().j.knee_l[0]")) > 2 and abs(k2 - k1) < 1e-6,
            f"[{tag}] 3 a drag on the knee's ring ({r}) stops the action and the knee stays turned ({k0:.1f} while playing -> {k1:.1f} -> {k2:.1f} 1.5 s later; {s})")
        responsive("3 ring turn")

        # ---------------- 4 the action again, then a press on a slider of the panel
        ev("() => { learnCtl.playSet('paused', false); __poseApi.ringHold(null); __poseApi.reset(); return 1; }"); pg.wait_for_timeout(1200)
        play(False)
        ev("() => { const r = [...document.querySelectorAll('#pz-body input[type=range]')].filter(r => r.getClientRects().length)[0]; if (r) r.scrollIntoView({block: 'center'}); }"); pg.wait_for_timeout(500)
        sl = ev("""() => { const R = [...document.querySelectorAll('#pz-body input[type=range]')].filter(r => { const q = r.getBoundingClientRect(); return q.width > 40 && q.top > 0 && q.bottom < innerHeight && document.elementFromPoint(q.left + q.width * 0.85, q.top + q.height / 2) === r; });
          if (!R.length) return null; const r = R[0], q = r.getBoundingClientRect(); return [r.getAttribute('aria-label'), q.left + q.width * 0.85, q.top + q.height / 2]; }""")
        if say(sl is not None, f"[{tag}] 4 a slider of the panel is on screen ({sl and sl[0]})"):
            guarded("slider", lambda: tap(sl[1], sl[2])); pg.wait_for_timeout(900)
            ok, s = stuck_after("slider")
            say(ok and ev(POSE) != rest0, f"[{tag}] 4 a press on it stops the action, the pose takes the slider's value and stays ({s})")
        responsive("4 slider")

        # ---------------- 5 the action again, then the panel's preset; Undo
        play(False)
        pr = ev("() => { const b = [...document.querySelectorAll('#pose-panel .pz-btn')].filter(b => b.textContent === 'Anatomical position' && b.getClientRects().length)[0]; if (!b) return null; b.scrollIntoView({block: 'nearest'}); const q = b.getBoundingClientRect(); return [q.left + q.width / 2, q.top + q.height / 2]; }")
        if say(pr is not None, f"[{tag}] 5 the panel's 'Anatomical position' is on screen"):
            guarded("preset", lambda: tap(*pr)); pg.wait_for_timeout(1000)
            ok, s = stuck_after("preset")
            anat = ev(POSE)
            say(ok and anat != rest0, f"[{tag}] 5 the preset stops the action and the pose stays anatomical ({s})")
            ev("() => NMSKHistory.commit()"); pg.wait_for_timeout(900)
            h0 = ev("() => NMSKHistory.state().idx"); ev("() => NMSKHistory.undo()"); pg.wait_for_timeout(1200)
            h1 = ev("() => NMSKHistory.state().idx")
            say(h1 == h0 - 1 and ev(POSE) != anat, f"[{tag}] 5 Undo steps back one entry ({h0} -> {h1}) and the pose changes back")
        responsive("5 preset + undo")
        say(not errs, f"[{tag}] no page errors {errs[:3]}")
        print(f"  [{tag}] longest task / gap over the run: {worst[0]} ms at '{worst[1]}'", flush=True)
    except Exception as e:  # noqa: BLE001
        import traceback
        say(False, f"[{tag}] exception {type(e).__name__}: {str(e)[:300]} at {traceback.format_exc().splitlines()[-3][:200]}")
    finally:
        b.close(); srv.terminate()


def main():
    a = sys.argv[1:]
    sizes = ["1400x800", "390x844"]
    for x in a:
        if x.startswith("--sizes="): sizes = x.split("=", 1)[1].split(",")
    pages = [Path(x) for x in a if not x.startswith("--")]
    with sync_playwright() as pl:
        for p in pages:
            for s in sizes:
                w, h = [int(v) for v in s.split("x")]
                print(f"== {p.name} {s}", flush=True)
                run(pl, p, w, h)
    print("Q476_POSE_OK" if not BAD else f"Q476_POSE_FAIL {len(BAD)}", flush=True)
    return 0 if not BAD else 1


if __name__ == "__main__":
    sys.exit(main())
