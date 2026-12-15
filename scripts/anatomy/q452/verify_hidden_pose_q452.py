"""Q452: a status chip SHOWS what it stands for when pressed (its x still cancels it); in Pose, a turn that leaves the body lets the joint go.

Owner (2026-12-11, translated):
  B "If it says HIDDEN STRUCTURES or anything else -- it must be cancelled by clicking the X, and be SHOWN when I click the button itself."
  C "In POSE mode, as soon as I drag outside the body, release the current joint and let me choose another joint to move."

  b  every path of Q300's chip bar (NMSKShowAll.keys(), each driven into its active state): the chip's text is a button; a press on it
     opens the list of what it stands for (#sa-pop, key sa:<path>) inside the screen; a path that lists structures / tissues lists them
     (hidden ones are drawn as a ghost while the list is open, and no longer when it closes); a name turns the view to it; "Show" brings
     one back as ONE Undo step (Undo hides it again); Esc closes the list first and leaves the chip; the chip's x still cancels the path.
     The selection: the bar's entry (Q385) -- its count opens the list of the marked structures, its x clears them (Undo brings them
     back); a press on a selection-box chip's name turns the view to that structure and leaves the marks as they are.
  c  Pose rings (mouse at a desktop size, a finger at a phone size): a turn of the knee on its ring; the pointer leaves the body (no
     structure under it, beyond the ring's reach) -> the turn ends (dragging false), the knee is let go (held none, released + 1), moving
     back over the ring turns nothing, and the whole turn is ONE Undo step; the next press on the ankle's ring (mouse: hover, finger: its
     dot) turns the ankle, the knee stays; the camera does not move during any of it; with Pose's rings off a drag on empty background
     still orbits the camera.
  python3 scripts/anatomy/q452/verify_hidden_pose_q452.py <page dir> [--size 1400x800] [--part bc] -> Q452_OK / Q452_FAIL n
"""
import sys, json, math
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "q321"))
import verify_quickcard_q321 as Q
from playwright.sync_api import sync_playwright

LIB = r"""() => {
  const P = window.__poseApi;
  window.__q452v = {
    world(id){ const r = P.rig(), j = r.joints.filter(q => q.id === id)[0], par = r.segs[j.seg][1], M = P.matrices()[par], c = j.c;
      return [M[0]*c[0] + M[1]*c[1] + M[2]*c[2] + M[3], M[4]*c[0] + M[5]*c[1] + M[6]*c[2] + M[7], M[8]*c[0] + M[9]*c[1] + M[10]*c[2] + M[11]]; },
    at(id){ return P.screen(this.world(id)); },
    grab(j){ const G = [...document.querySelectorAll('#pz-rings .pz-grab')].filter(g => !j || g.dataset.j === j); const g = G[0]; if (!g) return null;
      let pts;
      if (g.dataset.bar){ const a = [+g.getAttribute('x1'), +g.getAttribute('y1')], b = [+g.getAttribute('x2'), +g.getAttribute('y2')]; pts = [];
        for (let i = 0; i < 17; i++){ const u = 0.70 + 0.28 * i / 16; pts.push([a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u]); } }
      else pts = g.getAttribute('points').trim().split(/\s+/).map(s => s.split(',').map(Number));
      return {pts, j: g.dataset.j, bar: !!g.dataset.bar}; },
    body(x, y){ const c = document.getElementById('view').getBoundingClientRect(); return window.__q334.pickAt(x - c.left, y - c.top); },
    cam(){ const c = window.__q334.cam(); return [c.az, c.el, c.dist].map(v => Math.round(v * 1e4) / 1e4).concat(c.tgt.map(v => Math.round(v * 100) / 100)); },
    hist(){ return NMSKHistory.state().idx; }
  };
  return true; }"""
POP = "() => NMSKShowAll.popState()"
LISTS = {"box", "hidegrp", "hideone", "layers", "preset", "q309sys", "q391mus"}       # the paths whose list names things
PEEK = {"hideone", "hidegrp", "q309sys", "q309peel", "q391mus"}                       # the paths whose listed structures are ghosted
MUST = {"hideone", "hidegrp", "layers", "solo", "box", "side", "cut"}                  # the engine's own paths: they must drive


def main():
    a = sys.argv[1:]; src = Path(a[0]); w, h = 1400, 800
    if "--size" in a: w, h = [int(x) for x in a[a.index("--size") + 1].split("x")]
    part = a[a.index("--part") + 1] if "--part" in a else "bc"
    phone = w <= 460
    d = Q.page_copy(src, False); bad = 0

    def say(ok, msg):
        nonlocal bad
        print(("  OK   " if ok else "  FAIL ") + msg, flush=True); bad += 0 if ok else 1
        return ok

    with sync_playwright() as pl:
        if phone:      # a finger: the Q384 touch context
            srv, port = Q.V.serve(d)
            b = pl.chromium.launch(args=Q.V.ARGS, executable_path="/opt/pw-browsers/chromium")
            ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1, has_touch=True, is_mobile=True)
            pg = ctx.new_page(); pg.on("pageerror", lambda e: Q.V.ERRS.append("page error: " + str(e))); pg.route("**/*", Q.V.route)
            html = sorted(d.glob("atlas_viewer*.html"))[0]
            pg.goto(f"http://127.0.0.1:{port}/{html.name}", wait_until="load", timeout=240000)
            pg.wait_for_function("window.NMSKQ301 && window.NMSKSelectCtl", timeout=240000)
            try:
                pg.wait_for_selector('.mw-tile[data-mode="anat"]', timeout=120000)
                pg.evaluate("() => document.querySelector('.mw-tile[data-mode=\"anat\"]').click()"); pg.wait_for_timeout(2500)
            except Exception:
                pass
            cdp = ctx.new_cdp_session(pg)
        else:
            srv, b, pg = Q.V.open_page(pl, d, w, h); cdp = None

        def press(sel):
            r = pg.evaluate("(s) => { const e = document.querySelector(s); if (!e || !e.getClientRects().length) return null; const q = e.getBoundingClientRect(); return [q.left + q.width / 2, q.top + q.height / 2]; }", sel)
            if not r: return False
            (pg.touchscreen.tap if phone else pg.mouse.click)(r[0], r[1]); return True

        def touch(kind, x=None, y=None):
            cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [] if x is None else [{"x": x, "y": y}]})

        try:
            Q.wait_ready(pg)
            pg.wait_for_function("window.NMSKShowAll && window.__q452 && window.__q334 && window.__poseApi && __poseApi.ready()", timeout=240000)
            pg.evaluate("() => window.__q334.cam({})")      # the turntable stops (any camera call stops it): nothing here moves by itself
            pg.evaluate(LIB); pg.wait_for_timeout(800)

            # ============================================================== B
            if "b" in part:
                keys = pg.evaluate("() => NMSKShowAll.keys()")
                if "--keys" in a: keys = [k for k in keys if k in a[a.index("--keys") + 1].split(",")]
                print("B. chip bar paths:", keys, flush=True)
                for k in keys:
                    pg.evaluate("() => { NMSKShowAll.popClose(); NMSKShowAll.clearAll(); }"); pg.wait_for_timeout(500)
                    ok = pg.evaluate("(k) => NMSKShowAll.drive(k)", k); pg.wait_for_timeout(900)
                    act = k in [c["key"] for c in pg.evaluate("() => NMSKShowAll.chips()")]
                    if not (ok and act):
                        say(k not in MUST, "b %s: driven into its active state (%s)%s" % (k, ok and act, "" if k in MUST else " -- a module path this page cannot drive here"))
                        continue
                    sel = '#sa-bar .sa-chip[data-sa="%s"] .sa-t' % k
                    tag = pg.evaluate("(s) => { const e = document.querySelector(s); return e ? e.tagName : null; }", sel)
                    say(tag == "BUTTON", "b %s: the chip's text is a button (%s)" % (k, tag))
                    g0 = pg.evaluate("() => __q452.ghosts()")
                    press(sel); pg.wait_for_timeout(900)
                    ps = pg.evaluate(POP)
                    box = pg.evaluate("() => { const e = document.getElementById('sa-pop'); if (!e || e.hidden) return null; const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom].map(Math.round); }")
                    inside = bool(box and box[0] >= 0 and box[1] >= 0 and box[2] <= w + 1 and box[3] <= h + 1)
                    say(ps["open"] and ps["key"] == "sa:" + k and inside, "b %s: a press on the chip shows its list %s at %s" % (k, json.dumps(ps), box))
                    if k in LISTS:
                        say(ps["n"] >= 1, "b %s: it lists what the chip stands for (%d: %s)" % (k, ps["n"], ps["ids"][:4]))
                    if k in PEEK:
                        g1 = pg.evaluate("() => __q452.ghosts()")
                        say(g1 >= 1 and g0 == 0, "b %s: the hidden structures are drawn as a ghost while the list is open (%d -> %d)" % (k, g0, g1))
                    if ps["frame"] and ps["n"]:
                        c0 = pg.evaluate("() => __q452v.cam()")
                        press("#sa-pop .sa-p-name"); pg.wait_for_timeout(900)
                        c1 = pg.evaluate("() => __q452v.cam()")
                        say(c1 != c0, "b %s: a name in the list turns the view to it (%s -> %s)" % (k, c0[2:], c1[2:]))
                    if ps["restore"] and ps["n"]:
                        n0 = ps["n"]; h0 = pg.evaluate("() => __q452v.hist()")
                        press("#sa-pop .sa-p-show"); pg.wait_for_timeout(1300)
                        h1 = pg.evaluate("() => __q452v.hist()")
                        p1 = pg.evaluate(POP); still = k in [c["key"] for c in pg.evaluate("() => NMSKShowAll.chips()")]
                        n1 = p1["n"] if p1["open"] else (0 if not still else -1)
                        say(n1 == n0 - 1 and h1 - h0 == 1, "b %s: 'Show' brings one back (%d -> %d listed), one Undo step (%d -> %d)" % (k, n0, n1, h0, h1))
                        pg.evaluate("() => { NMSKShowAll.popClose(); NMSKHistory.undo(); }"); pg.wait_for_timeout(1300)
                        back = k in [c["key"] for c in pg.evaluate("() => NMSKShowAll.chips()")]
                        press(sel); pg.wait_for_timeout(900); p2 = pg.evaluate(POP)
                        say(back and p2["n"] == n0, "b %s: Undo hides it again (%d listed)" % (k, p2["n"]))
                    if not pg.evaluate(POP)["open"]:
                        press(sel); pg.wait_for_timeout(700)
                    if pg.evaluate(POP)["open"]:
                        press("#sa-pop .sa-p-close"); pg.wait_for_timeout(700)
                        say(not pg.evaluate(POP)["open"] and not pg.evaluate("() => __q452.peeking()") and pg.evaluate("() => __q452.ghosts()") == 0,
                            "b %s: its x closes the list, and the ghost goes with it" % k)
                    if k == "hideone" and not phone:
                        press(sel); pg.wait_for_timeout(700); o1 = pg.evaluate(POP)["open"]; pg.keyboard.press("Escape"); pg.wait_for_timeout(700)
                        o2 = pg.evaluate(POP)["open"]; ch = [c["key"] for c in pg.evaluate("() => NMSKShowAll.chips()")]
                        say(o1 and not o2 and k in ch, "b %s: Esc closes the list first, the chip stays (open %s -> %s, chips %s)" % (k, o1, o2, ch))
                    press('#sa-bar .sa-chip[data-sa="%s"] .sa-x' % k); pg.wait_for_timeout(1000)
                    say(k not in [c["key"] for c in pg.evaluate("() => NMSKShowAll.chips()")], "b %s: the chip's x cancels it" % k)
                pg.evaluate("() => { NMSKShowAll.popClose(); NMSKShowAll.clearAll(); }"); pg.wait_for_timeout(600)

                # ---- the selection: the bar's entry (Q385) and the selection box's chips
                ids = pg.evaluate("() => { const x = window.__poseIndex(); return Object.keys(x).filter(k => x[k].layer === 'muscle' && /_r$/.test(k)).slice(0, 2); }")
                pg.evaluate("(ids) => { NMSKHistory.commit(); NMSKSelectCtl.markIds(ids, true, true); NMSKHistory.commit(); }", ids); pg.wait_for_timeout(1800)
                n = pg.evaluate("() => +document.getElementById('sel-count').textContent")
                txt = pg.evaluate("() => { const b = document.getElementById('sel-clear-bar'); return b && !b.hidden ? b.textContent : null; }")
                say(n == 2 and txt and txt.strip().endswith(("2 marked", "2 selected")), "s: 2 marked, the bar's entry reads %r" % txt)
                press("#sel-clear-bar .ss-cb-t"); pg.wait_for_timeout(900)
                ps = pg.evaluate(POP)
                say(ps["open"] and ps["key"] == "sel:marks" and sorted(ps["ids"]) == sorted(ids), "s: its count shows the list of the marked %s" % json.dumps(ps))
                c0 = pg.evaluate("() => __q452v.cam()"); press("#sa-pop .sa-p-name"); pg.wait_for_timeout(900); c1 = pg.evaluate("() => __q452v.cam()")
                say(c1 != c0 and pg.evaluate("() => +document.getElementById('sel-count').textContent") == 2, "s: a name turns the view to it, the marks stay")
                press("#sa-pop .sa-p-close"); pg.wait_for_timeout(500)
                pg.evaluate("() => NMSKSelectCtl.openPanel()"); pg.wait_for_timeout(1200)
                pg.evaluate("() => { const c = window.__q334.cam(); window.__q334.cam({dist: c.dist * 1.6}); }"); pg.wait_for_timeout(700)      # away from the last framing
                c0 = pg.evaluate("() => __q452v.cam()")
                hit = press(".ssp .ss-chip .t") or press("#sel-sec .ss-chip .t"); pg.wait_for_timeout(900)
                c1 = pg.evaluate("() => __q452v.cam()")
                say(hit and c1 != c0 and pg.evaluate("() => +document.getElementById('sel-count').textContent") == 2,
                    "s: a press on a selection-box chip's name turns the view to that structure, the marks stay (%s)" % hit)
                pg.evaluate("() => { try { NMSKSelectCtl.closePanel(); } catch (e) {} }"); pg.wait_for_timeout(600)
                press("#sel-clear-bar .ss-cb-x"); pg.wait_for_timeout(1000)
                n1 = pg.evaluate("() => +document.getElementById('sel-count').textContent")
                gone = pg.evaluate("() => { const b = document.getElementById('sel-clear-bar'); return !b || b.hidden; }")
                say(n1 == 0 and gone, "s: the entry's x clears every mark and the entry goes (%d marked)" % n1)
                pg.evaluate("() => NMSKHistory.undo()"); pg.wait_for_timeout(1000)
                say(pg.evaluate("() => +document.getElementById('sel-count').textContent") == 2, "s: Undo brings the 2 marks back")
                pg.evaluate("() => { NMSKSelectCtl.clear(); NMSKHistory.commit(); }"); pg.wait_for_timeout(600)

            # ============================================================== C
            if "c" in part:
                print("C. pose: a turn that leaves the body lets the joint go (%s)" % ("finger" if phone else "mouse"), flush=True)
                pg.evaluate("() => { const P = window.__poseApi; P.reset(); P.open(true); P.open(false); P.rings(true); }"); pg.wait_for_timeout(700)
                pg.evaluate("(c) => window.__q334.cam(c)", {"az": -1.1, "el": 0.05, "dist": 2300.0 if phone else 1500.0, "tgt": [-80.0, -250.0, 0.0]}); pg.wait_for_timeout(900)
                K, H = [pg.evaluate("(j) => __q452v.at(j)", x) for x in ("knee_l", "ankle_l")]
                cv = pg.evaluate("() => { const r = document.getElementById('view').getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }")
                off = None
                for dx, dy in ((260, 0), (-260, 0), (330, -120), (-330, -120), (200, 160), (-200, 160), (150, 0), (-150, 0), (120, -200), (-120, -200)):
                    x, y = K[0] + dx, K[1] + dy
                    if cv[0] + 6 < x < cv[2] - 6 and cv[1] + 6 < y < cv[3] - 6 and not pg.evaluate("(p) => __q452v.body(p[0], p[1])", [x, y]):
                        off = [x, y]; break
                say(off is not None, "c: a point off the body, beyond the knee's rings: %s (knee at %s)" % (off, [round(v) for v in K[:2]]))
                cam0 = pg.evaluate("() => __q452v.cam()")
                if phone:
                    s = pg.evaluate("() => __poseApi.ringState()"); dots = {x[0]: x[1:] for x in s.get("dots", [])}
                    if "knee_l" in dots: pg.touchscreen.tap(*dots["knee_l"]); pg.wait_for_timeout(600)
                else:
                    pg.mouse.move(K[0] + 30, K[1] + 4); pg.wait_for_timeout(150); pg.mouse.move(K[0] + 2, K[1] + 1); pg.wait_for_timeout(500)
                g = pg.evaluate("() => __q452v.grab('knee_l')")
                if say(g and off and len(g["pts"]) > 4, "c: the knee's ring is on the screen (%s)" % (g and ("bar" if g["bar"] else "ring"))):
                    pts = g["pts"]; m = len(pts) // 3; q0 = pg.evaluate("() => __poseApi.pose().j.knee_l[0]")
                    r0 = pg.evaluate("() => __poseApi.ringState().released")
                    pg.evaluate("() => NMSKHistory.commit()"); pg.wait_for_timeout(1600); h0 = pg.evaluate("() => __q452v.hist()")
                    down = (lambda x, y: touch("touchStart", x, y)) if phone else (lambda x, y: (pg.mouse.move(x, y), pg.mouse.down()))
                    move = (lambda x, y: touch("touchMove", x, y)) if phone else (lambda x, y: pg.mouse.move(x, y))
                    up = (lambda: touch("touchEnd")) if phone else (lambda: pg.mouse.up())
                    down(pts[m][0], pts[m][1])
                    for k in range(1, 7):
                        p = pts[min(len(pts) - 1, m + k)]; move(p[0], p[1]); pg.wait_for_timeout(40)
                    qa = pg.evaluate("() => __poseApi.pose().j.knee_l[0]"); sa = pg.evaluate("() => __poseApi.ringState()")
                    say(abs(qa - q0) > 3 and sa["dragging"] and sa["held"] == "knee_l", "c: a turn on the ring turns the knee (%.1f -> %.1f), dragging, held %s" % (q0, qa, sa["held"]))
                    for k in range(1, 13):
                        move(p[0] + (off[0] - p[0]) * k / 12, p[1] + (off[1] - p[1]) * k / 12); pg.wait_for_timeout(45)
                    pg.wait_for_timeout(250); move(off[0] + 2, off[1] + 1); pg.wait_for_timeout(250); move(off[0] + 4, off[1] + 2); pg.wait_for_timeout(400)
                    s = pg.evaluate("() => __poseApi.ringState()"); qr = pg.evaluate("() => __poseApi.pose().j.knee_l[0]")
                    say(not s["dragging"] and not s["held"] and s["released"] == r0 + 1,
                        "c: off the body the turn ends and the knee is let go (dragging %s, held %s, released %s -> %s)" % (s["dragging"], s["held"], r0, s["released"]))
                    st = pg.evaluate("() => (document.getElementById('pz-status') || {}).textContent || ''")
                    say("Let go" in st, "c: the status line says so: %r" % st[:90])
                    for k in range(1, 9):
                        q = pts[min(len(pts) - 1, m + 3)]; move(off[0] + (q[0] - off[0]) * k / 8, off[1] + (q[1] - off[1]) * k / 8); pg.wait_for_timeout(40)
                    qb = pg.evaluate("() => __poseApi.pose().j.knee_l[0]")
                    up(); pg.wait_for_timeout(1800)
                    say(abs(qb - qr) < 1e-6, "c: moving back over the ring turns nothing any more (%.2f -> %.2f)" % (qr, qb))
                    h1 = pg.evaluate("() => __q452v.hist()")
                    say(h1 - h0 == 1, "c: the turn is one Undo step (history %d -> %d)" % (h0, h1))
                    pg.evaluate("() => NMSKHistory.undo()"); pg.wait_for_timeout(1000)
                    qu = pg.evaluate("() => __poseApi.pose().j.knee_l[0]")
                    say(abs(qu - q0) < 0.6, "c: Undo takes the whole turn back (knee %.1f, was %.1f)" % (qu, q0))
                    pg.evaluate("() => NMSKHistory.redo()"); pg.wait_for_timeout(1000)
                    # the next press takes another joint
                    # the next joint: the ankle; with a finger, where two dots coincide (< 30 px) only the nearer is offered -- then the hip
                    J2 = "ankle_l"
                    if phone:
                        # ... and only a dot that is on top at its place (a phone's bottom bar can cover the foot)
                        rs = pg.evaluate("() => __poseApi.ringState()"); ds = {x[0]: x[1:] for x in rs.get("dots", [])}
                        print("     rings after the release: on %s, touch %s, joint %s, %d dots %s" % (rs.get("on"), rs.get("touch"), rs.get("joint"), len(ds), sorted(ds)[:12]))
                        top = lambda j: pg.evaluate("(p) => { const e = document.elementFromPoint(p[0], p[1]); return e && e.dataset ? e.dataset.j || null : null; }", ds[j])
                        # (seen from the side the right leg's dots cover the left leg's on the female page: any other joint's dot then)
                        cand = [j for j in ("ankle_l", "hip_l", "ankle_r", "hip_r") if j in ds] + sorted(j for j in ds if j not in ("knee_l", "ankle_l", "hip_l", "ankle_r", "hip_r"))
                        J2 = next((j for j in cand if top(j) == j), "ankle_l")
                        print("     next joint by finger: %s (of %s)" % (J2, cand[:6]))
                    kq = pg.evaluate("() => __poseApi.pose().j.knee_l[0]"); hq0 = pg.evaluate("(j) => __poseApi.pose().j[j].slice()", J2)
                    Hn = pg.evaluate("(j) => __q452v.at(j)", J2)
                    if phone:
                        s = pg.evaluate("() => __poseApi.ringState()"); dots = {x[0]: x[1:] for x in s.get("dots", [])}
                        if J2 in dots: pg.touchscreen.tap(*dots[J2]); pg.wait_for_timeout(600)
                    else:
                        # from off the body straight onto the ankle (a path past the toes would hand their rings over first: Q384 keeps the rings
                        # of the joint the pointer is inside)
                        pg.mouse.move(off[0], off[1]); pg.wait_for_timeout(400); pg.mouse.move(Hn[0] + 1, Hn[1] + 1, steps=1); pg.wait_for_timeout(600)
                    s = pg.evaluate("() => __poseApi.ringState()"); g2 = pg.evaluate("(j) => __q452v.grab(j)", J2)
                    say(s["joint"] == J2 and g2, "c: the %s is offered next (joint %s, held %s)" % (J2, s["joint"], s["held"]))
                    if g2:
                        p2 = g2["pts"]; m2 = len(p2) // 3
                        down(p2[m2][0], p2[m2][1])
                        for k in range(1, 7):
                            p = p2[min(len(p2) - 1, m2 + k)]; move(p[0], p[1]); pg.wait_for_timeout(40)
                        up(); pg.wait_for_timeout(900)
                        hq1 = pg.evaluate("(j) => __poseApi.pose().j[j].slice()", J2); kq1 = pg.evaluate("() => __poseApi.pose().j.knee_l[0]")
                        say(max(abs(x - y) for x, y in zip(hq0, hq1)) > 2 and abs(kq1 - kq) < 1e-6,
                            "c: the next press turns the %s (%s -> %s), the knee stays (%.1f)" % (J2, [round(v, 1) for v in hq0], [round(v, 1) for v in hq1], kq1))
                    cam1 = pg.evaluate("() => __q452v.cam()")
                    say(cam1 == cam0, "c: the camera did not move during the turns (%s / %s)" % (cam0[:3], cam1[:3]))
                # Pose's rings off: a drag on empty background still orbits
                pg.evaluate("() => { const P = window.__poseApi; P.rings(false); P.reset(); }"); pg.wait_for_timeout(600)
                if off and not phone:
                    c0 = pg.evaluate("() => __q452v.cam()")
                    pg.mouse.move(off[0], off[1]); pg.mouse.down()
                    for k in range(1, 9): pg.mouse.move(off[0] - 15 * k, off[1]); pg.wait_for_timeout(40)
                    pg.mouse.up(); pg.wait_for_timeout(700)
                    c1 = pg.evaluate("() => __q452v.cam()")
                    say(abs(c1[0] - c0[0]) > 0.05, "c: rings off, a drag on empty background orbits the camera (az %.3f -> %.3f)" % (c0[0], c1[0]))
                elif off:
                    c0 = pg.evaluate("() => __q452v.cam()")
                    touch("touchStart", off[0], off[1])
                    for k in range(1, 9): touch("touchMove", off[0] - 12 * k, off[1]); pg.wait_for_timeout(40)
                    touch("touchEnd"); pg.wait_for_timeout(700)
                    c1 = pg.evaluate("() => __q452v.cam()")
                    say(abs(c1[0] - c0[0]) > 0.05, "c: rings off, a finger drag on empty background orbits the camera (az %.3f -> %.3f)" % (c0[0], c1[0]))
            print("errors:", Q.V.ERRS[:5])
            say(not [e for e in Q.V.ERRS if "page error" in e], "no page errors")
        finally:
            b.close(); srv.terminate()
    print("Q452_OK" if not bad else "Q452_FAIL %d" % bad)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
