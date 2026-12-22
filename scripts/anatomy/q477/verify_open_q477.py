#!/usr/bin/env python3
"""Q477: the open items left after Q476 (Base M / F, real headless Chromium, 1400x800 mouse and 390x844 touch).

Owner (2026-12-21): "solve the open ones".
  1  "x 0 selected" (#sel-clear-bar) stayed in the bar after the innervation mode with nothing selected. Cause: on a phone
     (pointer coarse, <= 560 px) viewer/layout/layout.css forced `display:inline-flex !important` on the chip, which beat
     selection.css's `#sel-clear-bar[hidden]{display:none}`; the JS hid it, the CSS showed it. Checked: the chip is on screen
     exactly when something is selected -- through the innervation layers and its exit, after marking, after the chip's own x
     (a real press), after Undo of a marking, and after a clear from the API.
  2  With CT / MRI open, its pane (z 80, docked at the right from the top) lay over the right half of the control bar (z 62):
     Pose, Measure, Needle, Favourites, View, Settings ... Cause: the bar was centred over the whole screen (Q393) while the pane
     took its right 40 %; viewer/q301/groups.js place() now centres it over the part the pane leaves. Checked: every bar button
     (scrolled into view on a phone) is the element at its own centre, and a REAL click / tap on the bar's Pose opens Pose.
  3  The needle tool's posture preview started from the rest pose and a playing muscle action (Q462 Play) overwrote it at the
     next frame. clinical/needle_tool.js applyPosture() now stops the action where it is (the page's "nmsk-pose-take", keep)
     and puts the pattern on top of the body's current pose; off brings that pose back. Checked with a Play frame and with a
     pose edited by hand.
  4  (q384's flaky touch checks) On a phone the pose banner ("the pose is changed: Reset / Open"), which appears with the first turn of
     a joint, was docked by the figure-window guard in the bottom band: the canvas shrank from 844 to 502 px DURING the drag, the ring
     moved away under the finger, the chip row jumped to the middle of the figure and the Q452 off-body rule let the joint go there.
     viewer/layout/layout.js now leaves the banner where it is (ALLOW). Checked: the figure's box is the same before and after a turn.

    python3 scripts/anatomy/q477/verify_open_q477.py PAGE_DIR [PAGE_DIR ...] [--sizes=1400x800,390x844] [--part=123]
Prints OK / FAIL lines and Q477_OPEN_OK or Q477_OPEN_FAIL n.
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q321"))
import verify_quickcard_q321 as Q          # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

BAD: list[str] = []
CB = """() => { const e = document.getElementById('sel-clear-bar'), n = NMSKSelectCtl.state().marks.length;
  if (!e) return {n, vis: false, none: true};
  const r = e.getBoundingClientRect(), vis = !!(e.getClientRects().length && r.width > 2 && r.height > 2 && getComputedStyle(e).visibility !== 'hidden');
  return {n, vis, txt: e.innerText.replace(/\\s+/g, ' ').trim(), disp: getComputedStyle(e).display, hidden: e.hidden}; }"""
PV = "() => { const p = document.getElementById('pose-panel'); return !!(p && !p.hidden && p.getClientRects().length); }"
POSE = "() => __poseApi.pose()"


def say(ok, msg):
    print(("  OK   " if ok else "  FAIL ") + msg, flush=True)
    if not ok:
        BAD.append(msg)
    return ok


def run(pl, src: Path, w: int, h: int, parts: str):
    phone = w <= 460
    tag = f"{src.name} {w}x{h}"
    d = Q.page_copy(src, False)
    srv, port = Q.V.serve(d)
    b = pl.chromium.launch(args=Q.V.ARGS, executable_path="/opt/pw-browsers/chromium")
    ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, has_touch=phone, is_mobile=phone)
    pg = ctx.new_page(); errs: list[str] = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200])); pg.route("**/*", Q.V.route)
    ev = pg.evaluate
    try:
        html = sorted(d.glob("atlas_viewer*.html"))[0]
        pg.goto(f"http://127.0.0.1:{port}/{html.name}", wait_until="load", timeout=240000)
        pg.wait_for_function("window.NMSKQ301 && window.NMSKSelectCtl", timeout=240000)
        pg.wait_for_selector('.mw-tile[data-mode="inn"]', timeout=120000)

        def press(sel):
            loc = pg.locator(sel).first
            if not ev("(s) => { const e = document.querySelector(s); return !!(e && e.getClientRects().length); }", sel): return False
            loc.scroll_into_view_if_needed(timeout=10000)
            (loc.tap if phone else loc.click)(timeout=10000); return True

        def chip(what):
            c = ev(CB)
            bar = ev("() => { const b = document.getElementById('q301-bar'); return !!(b && b.getClientRects().length && getComputedStyle(b).visibility !== 'hidden'); }")
            # a workspace mode hides the whole control bar: there only 'no chip without a selection' can be seen
            say(c["vis"] == (c["n"] > 0) if bar else not (c["vis"] and c["n"] == 0),
                f"[{tag}] 1 {what}: the '× n selected' chip is on screen exactly when something is selected ({c}; control bar shown {bar})")
            return c

        # ---------------- 1 the clear chip: innervation, its exit, then each way back to an empty selection
        if parts:
            loc = pg.locator('.mw-tile[data-mode="inn"]'); (loc.tap() if phone else loc.click()); pg.wait_for_timeout(4000)
            pg.wait_for_function("window.__poseApi && __poseApi.ready() && window.learnCtl && learnCtl.playState", timeout=240000)
        if "1" in parts:
            chip("innervation entered")
            for lay in ("myo", "derm", "cut"):
                press('.inn-ctl [data-layer="%s"]' % lay); pg.wait_for_timeout(2500)
                ev("() => { const b = [...document.querySelectorAll('.inn-chip')].filter(b => /Femoral|Lateral femoral cutaneous/.test(b.textContent) && b.getClientRects().length)[0]; if (b) b.click(); }")
                pg.wait_for_timeout(2000)
                chip("innervation '%s' with a nerve chosen" % lay)
            press("#mb-exit") or press("#mb-exit-x"); pg.wait_for_timeout(3000)
            c = chip("after the mode's exit (the owner's report)")
            say(c["n"] == 0 and not c["vis"], f"[{tag}] 1 after the innervation mode nothing is selected and no '× 0 selected' is shown ({c})")
            ids = ev("() => { const x = __poseIndex(); return ['rectus_femoris_l', 'sartorius_l', 'biceps_brachii_r'].filter(k => x[k]); }")
            ev("(ids) => NMSKSelectCtl.markIds(ids, true, true)", ids); pg.wait_for_timeout(1200)
            c = chip("two structures marked")
            say(c["vis"] and str(len(ids)) in c.get("txt", ""), f"[{tag}] 1 marked: the chip shows the count ({c.get('txt')})")
            ok = press("#sel-clear-bar .ss-cb-x"); pg.wait_for_timeout(1200)
            c = chip("after the chip's own × (real %s)" % ("tap" if phone else "click"))
            say(ok and c["n"] == 0 and not c["vis"], f"[{tag}] 1 the × clears the selection and the chip goes ({ok}, {c})")
            ev("() => NMSKHistory.commit && NMSKHistory.commit()"); pg.wait_for_timeout(600)
            ev("(ids) => NMSKSelectCtl.markIds(ids, true, true)", ids); pg.wait_for_timeout(500)
            ev("() => NMSKHistory.commit && NMSKHistory.commit()"); pg.wait_for_timeout(900)
            chip("marked again")
            ev("() => NMSKHistory.undo()"); pg.wait_for_timeout(1500)
            c = chip("after Undo of the marking")
            say(c["n"] == 0 and not c["vis"], f"[{tag}] 1 Undo back to no selection hides the chip ({c})")
            ev("(ids) => NMSKSelectCtl.markIds(ids, true, true)", ids); pg.wait_for_timeout(800)
            ev("() => NMSKSelectCtl.markIds([], true, true, true)"); pg.wait_for_timeout(1000)
            chip("after a clear from the API")

        # ---------------- 2 CT open: the bar's buttons are reachable, a real press on Pose opens it
        if "2" in parts:
            ev("() => { __poseApi.open(false); NMSKSelectCtl.markIds([], true, true, true); return 1; }"); pg.wait_for_timeout(600)
            ev("() => { NMSKImaging.open(); NMSKImaging.set({modality: 'ct'}); return 1; }"); pg.wait_for_timeout(4500)
            pane = ev("() => { const p = document.getElementById('img-root'), r = p.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom].map(Math.round).concat([document.body.className.split(' ').filter(c => /^img-/.test(c)).join(' ')]); }")
            say(ev("() => document.body.classList.contains('nmsk-img')"), f"[{tag}] 2 CT is open (pane at {pane})")
            ids = ev("() => [...document.querySelectorAll('#q301-bar button[id], #q301-bar .qg-h[id]')].filter(b => b.getClientRects().length).map(b => b.id)")
            covered = []
            for i in ids:
                if phone: pg.locator("#" + i).first.scroll_into_view_if_needed(timeout=5000); pg.wait_for_timeout(120)
                r = ev("""(id) => { const b = document.getElementById(id), r = b.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
                    if (x < 0 || x > innerWidth || y < 0 || y > innerHeight) return 'off screen ' + [x, y].map(Math.round);
                    const e = document.elementFromPoint(x, y); return e && (e === b || b.contains(e)) ? true : (e ? e.tagName + '#' + e.id + '.' + String(e.className).slice(0, 24) + ' at ' + [x, y].map(Math.round) : 'nothing'); }""", i)
                if r is not True: covered.append((i, r))
            say(len(ids) >= 6 and not covered, f"[{tag}] 2 with CT open every one of the bar's {len(ids)} buttons is the element at its own centre (covered: {covered[:6]})")
            ok = False
            try: ok = press("#qg-pose")
            except Exception as e:  # noqa: BLE001
                ok = "covered: " + str(e).splitlines()[0][:120]
            pg.wait_for_timeout(1800)
            if not ev(PV) and ev("() => !!document.getElementById('btn-pose') && document.getElementById('btn-pose').getClientRects().length > 0"):
                press("#btn-pose"); pg.wait_for_timeout(1500)
            say(ok is True and ev(PV), f"[{tag}] 2 a real {'tap' if phone else 'click'} on the bar's Pose with CT open opens Pose ({ok}, panel {ev(PV)})")
            wn = ev("() => { const W = window.NMSKWin; if (!W || !W.wins) return null; const w = W.wins(); return Array.isArray(w) ? w.map(x => x.key || x) : Object.keys(w); }")
            say(wn is None or "pose" in str(wn), f"[{tag}] 2 the Pose window is still one of the movable windows (Q421: {str(wn)[:120]})")
            ev("() => { __poseApi.open(false); NMSKImaging.close(); return 1; }"); pg.wait_for_timeout(2000)

        # ---------------- 3 the needle tool's posture preview on the body's current pose
        if "3" in parts:
            ev("() => { __poseApi.reset(); return 1; }"); pg.wait_for_timeout(600)
            mid = ev("() => { const x = __poseIndex(); return ['biceps_brachii_r', 'rectus_femoris_l'].filter(k => x[k])[0]; }")
            ev("(id) => learnCtl.play(id)", mid); pg.wait_for_timeout(2500)
            s0 = ev("() => learnCtl.playState()")
            r = ev("() => { const out = NeedlePath.posture('ll', 'r'); return {out: out && out.applied.length, pose: __poseApi.pose(), on: learnCtl.playState().on}; }")
            pg.wait_for_timeout(1500)
            p1 = ev(POSE); s1 = ev("() => learnCtl.playState()")
            frame = r["pose"]
            moved = [k for k, v in frame["j"].items() if not k.startswith(("hip_r", "knee_r", "ankle_r", "subtalar_r")) and v != ev("(k) => __poseApi.restPose().j[k]", k)]
            say(s0["on"] and r["out"] and not s1["on"] and p1 == frame, f"[{tag}] 3 Play of {mid} on ({s0['phase']}); the posture preview stops it and the pose stays ({r['out']} angles; play on after: {s1['on']}; stable 1.5 s: {p1 == frame})")
            say(len(moved) > 0, f"[{tag}] 3 the preview kept the Play frame on the joints it does not set ({moved[:4]} away from rest)")
            ank = ev("() => { const r = __poseApi.rig().joints.filter(j => j.id === 'ankle_r')[0]; const x = r.dof.map(d => d.k).indexOf('dp'); return [__poseApi.pose().j.ankle_r[x], r.dof[x].lo, r.dof[x].hi]; }")
            say(abs(ank[0] - max(ank[1], min(ank[2], -35))) < 1e-6, f"[{tag}] 3 and the pattern's own joints are set (ankle_r dp {ank[0]})")
            ev("() => NeedlePath.posture('rest', 'r')"); pg.wait_for_timeout(1200)
            back = ev(POSE)
            say(all(back["j"][k] == frame["j"][k] for k in moved) and not ev("() => __poseApi.isRest()"),
                f"[{tag}] 3 preview off: the Play frame is back (not the rest pose) on {len(moved)} joints")
            # an edited pose
            ev("() => { __poseApi.reset(); __poseApi.set('elbow_l', 'flex', 70); __poseApi.set('knee_l', 'flex', 40); return 1; }"); pg.wait_for_timeout(800)
            e0 = ev(POSE)
            ev("() => NeedlePath.posture('ul', 'r')"); pg.wait_for_timeout(1200)
            e1 = ev(POSE)
            el = ev("() => { const r = __poseApi.rig().joints.filter(j => j.id === 'elbow_r')[0]; return __poseApi.pose().j.elbow_r[r.dof.map(d => d.k).indexOf('flex')]; }")
            say(e1["j"]["elbow_l"] == e0["j"]["elbow_l"] and e1["j"]["knee_l"] == e0["j"]["knee_l"] and abs(el - 100) < 1e-6,
                f"[{tag}] 3 on an edited pose the preview keeps the user's elbow_l / knee_l ({e1['j']['elbow_l'][:1]} {e1['j']['knee_l'][:1]}) and flexes elbow_r to {el}")
            ev("() => NeedlePath.posture('ll', 'r')"); pg.wait_for_timeout(800)
            e2 = ev(POSE)
            say(e2["j"]["elbow_r"] == e0["j"]["elbow_r"] and e2["j"]["elbow_l"] == e0["j"]["elbow_l"], f"[{tag}] 3 switching pattern starts again from the user's pose (elbow_r back to {e2['j']['elbow_r'][:1]})")
            ev("() => NeedlePath.posture('rest', 'r')"); pg.wait_for_timeout(800)
            say(ev(POSE) == e0, f"[{tag}] 3 preview off: the edited pose exactly as it was")
            ev("() => __poseApi.reset()")
        # ---------------- 4 (q384 touch flake) the pose banner appearing with the first turn does not re-lay the figure out
        if "4" in parts:
            if ev("() => !!(window.NMSKModes && NMSKModes.current() && NMSKModes.current() !== 'anat')"):
                press("#mb-exit") or press("#mb-exit-x"); pg.wait_for_timeout(3000)
            ev("() => { __poseApi.reset(); __poseApi.rings(true); return 1; }"); pg.wait_for_timeout(2500)
            VR = "() => { const r = document.getElementById('view').getBoundingClientRect(), s = document.getElementById('sa-bar'), q = s && s.getClientRects().length ? s.getBoundingClientRect() : null; return [[r.left, r.top, r.right, r.bottom].map(Math.round), q && Math.round(q.top)]; }"
            v0 = ev(VR)
            ev("() => __poseApi.set('knee_l', 'flex', 40)"); pg.wait_for_timeout(2500)
            bn = ev("() => { const b = document.getElementById('pose-banner'); return !!(b && !b.hidden && b.getClientRects().length); }")
            v1 = ev(VR)
            say(bn and v0[0] == v1[0], f"[{tag}] 4 the pose banner shows with the first turn ({bn}) and the figure keeps its place ({v0[0]} -> {v1[0]}; chip row top {v0[1]} -> {v1[1]})")
            ev("() => { __poseApi.reset(); __poseApi.rings(false); return 1; }"); pg.wait_for_timeout(800)
        say(not errs, f"[{tag}] no page errors {errs[:3]}")
    except Exception as e:  # noqa: BLE001
        import traceback
        say(False, f"[{tag}] exception {type(e).__name__}: {str(e)[:300]} at {traceback.format_exc().splitlines()[-3][:200]}")
    finally:
        b.close(); srv.terminate()


def main():
    a = sys.argv[1:]
    sizes, parts = ["1400x800", "390x844"], "1234"
    for x in a:
        if x.startswith("--sizes="): sizes = x.split("=", 1)[1].split(",")
        if x.startswith("--part="): parts = x.split("=", 1)[1]
    pages = [Path(x) for x in a if not x.startswith("--")]
    with sync_playwright() as pl:
        for p in pages:
            for s in sizes:
                w, h = [int(v) for v in s.split("x")]
                print(f"== {p.name} {s}", flush=True)
                run(pl, p, w, h, parts)
    print("Q477_OPEN_OK" if not BAD else f"Q477_OPEN_FAIL {len(BAD)}", flush=True)
    return 0 if not BAD else 1


if __name__ == "__main__":
    sys.exit(main())
