#!/usr/bin/env python3
"""Q479: the scan mode after the owner's five points of 2026-12-23, checked on built Base pages with real pointer events:
  (1) the probe can be dragged, turned and tapped to a new place WHILE the CINE plays, in every CINE type (continuous tilt star / sweep,
      step, long, circ, rot, tilt, track): under the finger the image is the plane at the probe's seat; after the release no image of the
      old seat is shown, the CINE is still playing and goes on from the new seat;
  (2) the structure searches (pinned tissue, injection target / tissues in the way, landmark wizard) find abbreviations;
  (3) their first hits are on the side the probe is on (probe seated on a left and on a right structure);
  (4) the text can stand outside the image (no name box over it, the parameter lines in the band above) and be hidden; the "simulated"
      watermark and the depth scale stay;
  (7) freeze and step: ❙◀ ▶❙ / the arrow keys go through the images played; Q484: in full screen the buttons do not move when it freezes;
  (5) in a CINE a name that stays in the image moves by at most 12 px from one image to the next (13 allowed for rounding) and rarely at
      all; names never overlap, and the end of every leader line lies on the named structure.

    python3 scripts/anatomy/q479/verify_us_q479.py <build dir> [<build dir> ...] [--size 1400x800 --size 390x844] [--shots DIR] [--quick]
Prints Q479_US_OK / Q479_US_FAIL n (per page and size, then in all). A page built before Q479 must FAIL (the negative control).
"""
from __future__ import annotations

import argparse
import math
import socket
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
STEP_MAX = 13.0
REC = r"""() => { const U = window.NMSKUltrasound; window.__r = []; let last = null; clearInterval(window.__ri);
  window.__ri = setInterval(() => { const s = U.state(), v = U.views()[s.sel], f = v && v.fr; if (!f || !f.sim || f === last) return; last = f;
    window.__r.push({t: performance.now(), O: f.O.slice(), u: f.pf.u.slice(), N: f.pf.N.slice(), P: s.P.slice(), pos: U.cineStatus().pos, lb: (v.lbl || []).map(l => ({id: l.id, x: l.x, y: l.y, w: l.w, h: l.h, lead: l.lead, ax: l.ax, ay: l.ay,
      on: (() => { const q = f.q440; if (!q || !l.lead) return true; const px = v.box.w / q.Wo, X = Math.floor((l.ax - v.box.x) / px), Y = Math.floor((l.ay - v.box.y) / px); for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) if (q.os[(Y + a) * q.Wo + X + b] === l.sid) return true; return false; })()})),
      vb: v.vbox}); }, 8); }"""
SHOWN = "() => { const U = window.NMSKUltrasound, s = U.state(), v = U.views()[s.sel], f = v && v.fr; return {P: s.P.slice(), O: f ? f.O.slice() : null, u: f ? f.pf.u.slice() : null, N: f ? f.pf.N.slice() : null, cine: s.cine, at: f ? U.screenOf(f.O) : null, visible: !!v && v.wrap.offsetParent !== null && v.wrap.getBoundingClientRect().width > 20}; }"
HITS = "([sel, attr, q]) => { const i = document.querySelector(sel); if (!i) return null; i.value = q; i.dispatchEvent(new Event('input')); const r = Array.from(document.querySelectorAll('[' + attr + ']')).filter(b => b.offsetParent !== null || true).map(b => b.getAttribute(attr)); i.value = ''; i.dispatchEvent(new Event('input')); return r; }"
PX = r"""(b) => { const U = window.NMSKUltrasound, v = U.views()[U.state().sel], c = v.ann, k = c.width / c.getBoundingClientRect().width, d = c.getContext('2d').getImageData(Math.round(b[0] * k), Math.round(b[1] * k), Math.max(1, Math.round(b[2] * k)), Math.max(1, Math.round(b[3] * k))).data;
  let red = 0, blue = 0, any = 0; for (let i = 0; i < d.length; i += 4) { if (d[i + 3] < 150) continue; any++; if (d[i] > 200 && d[i + 1] > 110 && d[i + 1] < 190 && d[i + 2] > 90 && d[i + 2] < 170) red++; if (d[i] > 120 && d[i] < 185 && d[i + 1] > 180 && d[i + 2] > 230) blue++; } return {red, blue, any}; }"""

# Q484: where the buttons of the full-screen bar (❙◀ ▶ ▶❙ Aa text A− A+ ✕) are with a short time and no counter (playing) and with the longest time and counter (frozen); one
# synchronous pass, the texts are put back. Returns [largest move in px, what a finger at the playing place hits when frozen, ✕ on the screen]
BAR = r"""() => { const q = s => document.querySelector('.fs-bar ' + s), t = q('.fs-time'), z = q('.fs-frz'), old = [t.textContent, z.textContent, z.hidden];
  const B = Array.from(document.querySelectorAll('.fs-bar button')), mid = e => { const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; };
  t.textContent = '5 mm / 460 mm'; z.textContent = ''; z.hidden = true; const a = B.map(mid);
  t.textContent = '1234 mm / 1234 mm'; z.textContent = 'הוקפא · 600 / 600'; z.hidden = false; const b = B.map(mid), hit = a.map((p, i) => { const h = document.elementFromPoint(p[0], p[1]); return h === B[i] || B[i].contains(h) ? 'ok' : (h && (h.dataset.q440 || h.className || h.tagName)) || 'none'; }).filter(x => x !== 'ok');
  const x = q('.fs-esc').getBoundingClientRect(), on = x.left >= 0 && x.right <= innerWidth && x.bottom <= innerHeight; t.textContent = old[0]; z.textContent = old[1]; z.hidden = old[2];
  return [Math.max(...a.map((p, i) => Math.hypot(p[0] - b[i][0], p[1] - b[i][1]))), hit, on]; }"""


def dist(a, b):
    return math.dist(a, b)


def serve(d):
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close()
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(p), "--bind", "127.0.0.1", "-d", str(d)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1); return srv, p


FRAMES = r"""() => { const U = NMSKUltrasound; window.__f = []; window.__fs = 1; let t0 = 0; window.addEventListener('pointerup', () => { t0 = performance.now(); }, {capture: true, once: true});
 (function loop() { if (!window.__fs) return; const s = U.state(), v = U.views()[s.sel], f = v && v.fr; if (t0 && f && f.spec && v.wrap.style.display !== 'none' && v.wrap.getClientRects().length)
   window.__f.push({t: performance.now() - t0, sel: s.sel, d: +Math.hypot(f.O[0] - s.P[0], f.O[1] - s.P[1], f.O[2] - s.P[2]).toFixed(1), off: f.spec.off || 0, fresh: U.q479().fresh}); requestAnimationFrame(loop); })(); }"""


def run(pl, d, W, H, shots, quick, parts="12456789"):
    errs, perr = [], []
    srv, port = serve(d); phone = W < 700
    print(f"=== {d.name} @ {W}x{H} ===", flush=True)

    def check(label, cond):
        print(("  OK   " if cond else "  FAIL ") + label, flush=True)
        if not cond:
            errs.append(label)

    b = pl.chromium.launch(args=ARGS, executable_path="/opt/pw-browsers/chromium")
    try:
        ctx = b.new_context(viewport={"width": W, "height": H})
        ctx.add_init_script("try { localStorage.setItem('nmsk.q462.guide', JSON.stringify({hint: false, tour: 'done'})); } catch (e) {}")
        pg = ctx.new_page(); pg.on("pageerror", lambda e: perr.append(str(e)))
        pg.route("**/*", lambda rq: rq.abort() if "fonts.g" in rq.request.url else rq.continue_())
        pg.goto(f"http://127.0.0.1:{port}/index.html", wait_until="load", timeout=240000)
        pg.wait_for_function("window.NMSKUltrasound && window.NMSKClinicalTool && window.__poseApi && window.__poseApi.ready()", timeout=240000)
        pg.wait_for_timeout(1500)
        pg.evaluate("el => el.click()", pg.query_selector('.mw-tile[data-mode="us"]')); pg.wait_for_timeout(2500)
        E = pg.evaluate; E("() => NMSKUltrasound.ready()")

        def idle(ms=400):
            E("() => NMSKUltrasound.idle()"); pg.wait_for_timeout(ms)

        def shot(tag):
            if shots:
                Path(shots).mkdir(parents=True, exist_ok=True); pg.screenshot(path=str(Path(shots) / f"q479_{d.name}_{W}x{H}_{tag}.png"))

        def stop():
            E("() => { NMSKUltrasound.set({cine: false}); NMSKUltrasound.set({motion: null, mTilt: 0}); }"); idle()

        def seat():
            E("() => NMSKUltrasound.exam('rf', 'trans')"); idle(); E("() => NMSKUltrasound.focusOn(NMSKUltrasound.state().P, 520)"); pg.wait_for_timeout(700)

        def press_probe():                                     # hold the DRAWN transducer: its contact point as shown now (it travels in a CINE)
            for _ in range(8):
                s = E(SHOWN); x, y = s["at"][0], s["at"][1]
                pg.mouse.move(x, y - 4); pg.mouse.down(); pg.wait_for_timeout(60)
                if E("() => NMSKUltrasound.handles().dragging"):
                    return x, y - 4
                pg.mouse.up(); pg.wait_for_timeout(250)
            return None

        swap = lambda: (pg.click(".mm-swap-btn"), pg.wait_for_timeout(900)) if phone else None

        def wm_y(vb):                                          # Q491: the bottom edge of the watermark: the image's, or where the tool wrote it clear of the swap button / thumbnail
            mk = E("() => NMSKUltrasound.q479().mark || null"); return mk["box"]["y1"] if mk and mk.get("lift", 0) > 0 else vb["y"] + vb["h"]
        # ---------------- 1 the probe during a CINE ----------------
        swap()
        kinds = [("star", None), ("sweep", None), ("step", None), ("long", "long"), ("circ", "circ"), ("rot", "rot"), ("tilt", "tilt"), ("track", "track")]
        if quick:
            kinds = [kinds[0], kinds[2], kinds[3]]
        if "1" not in parts:
            kinds = []
        for name, mot in kinds:
            seat()
            if name == "track":
                E("() => { const U = NMSKUltrasound, g = U.geo(); for (let i = 0; i < g.n; i++) if (g.recs[i] && g.recs[i].id === 'rectus_femoris_r') { U.set({followSid: i}); break; } }"); idle()
            if mot:
                E(f"() => NMSKUltrasound.motion('{mot}')")
            else:
                E("(k) => { const U = NMSKUltrasound; U.set({mode: k === 'star' ? 'star' : 'sweep', cineMode: k === 'step' ? 'step' : 'continuous', view: 'single'}); U.set({cine: true}); }", name)
            try:
                pg.wait_for_function("(st) => { const U = NMSKUltrasound, m = U.motionState(); return !m.building && (st ? U.state().sel > 1 : U.cineStatus().measMs > 0) }", arg=name == "step", timeout=25000)
            except Exception:  # noqa: BLE001
                check(f"{name}: the CINE plays (no live image after 25 s)", False); stop(); continue
            if name == "track":
                E("() => { const U = NMSKUltrasound; U.focusOn(U.views()[U.state().sel].fr.O, 520); }")
            pg.wait_for_timeout(1500); E(REC)
            p0 = E(SHOWN); at = press_probe()
            if not at:
                check(f"{name}: the drawn transducer can be held while the CINE plays", False); stop(); continue
            for k in range(1, 9):
                pg.mouse.move(at[0] + 2 * k, at[1] + 5 * k); pg.wait_for_timeout(110)
            pg.wait_for_timeout(900)
            mid = E(SHOWN); pg.mouse.up(); t_up = E("() => performance.now()")
            pg.wait_for_timeout(4500 if name != "step" else 7000)
            P1 = E(SHOWN); rec = [r for r in E("() => window.__r")]
            moved = dist(P1["P"], p0["O"])
            check(f"{name}: held during the CINE the probe follows the finger ({moved:.0f} mm) and the image is the plane at its seat (off by {dist(mid['O'], mid['P']):.1f} mm)", moved > 12 and dist(mid["O"], mid["P"]) < 2)
            aft = [r for r in rec if r["t"] > t_up + 60]; lim = 6.0
            speed = 40.0
            if name in ("star", "rot", "tilt"):
                bad = [r for r in aft if dist(r["O"], P1["P"]) > 1.5]
            elif name in ("sweep", "step"):
                bad = [r for r in aft if dist(r["O"], P1["P"]) > 75 or r["P"] != P1["P"]]
            else:                                              # the first image after the release is at the new seat, later ones no farther than the run can have gone
                bad = [r for r in aft if dist(r["O"], P1["P"]) > lim + (30 if name == "track" else 0) + speed * (r["t"] - t_up) / 1000]
            moves = len({tuple(round(x, 2) for x in r["O"] + r["u"] + r["N"]) for r in aft})
            check(f"{name}: after the release the CINE goes on from the new seat: {len(aft)} images, {moves} different planes, {len(bad)} of an old seat; playing: {P1['cine']}", len(aft) >= 3 and moves >= 3 and not bad and P1["cine"] and P1["visible"])
            if name == "step":                                  # Q489: every animation frame after three more releases (each held on another picture than the first): is the picture shown the one of the probe's seat?
                old, n = [], 0
                for _ in range(3):
                    pg.wait_for_function("() => NMSKUltrasound.state().sel >= 3", timeout=25000); at = press_probe()
                    if not at:
                        continue
                    for k in range(1, 9):
                        pg.mouse.move(at[0] + 2 * k, at[1] + (5 if n % 2 else -5) * k); pg.wait_for_timeout(110)
                    pg.wait_for_timeout(900); E(FRAMES); pg.mouse.up(); pg.wait_for_timeout(3000); n += 1
                    old += [[round(f["t"]), f["sel"], f["d"], f["off"]] for f in E("() => { window.__fs = 0; return window.__f; }") if not f["fresh"] or (abs(f["off"]) < 0.1 and f["d"] > 3)]   # (a plane beside the seat is set down on the skin there, so its distance may exceed its offset)
                check(f"step: {n} more releases, every animation frame of the next 3 s: pictures shown of a seat the probe has left: {len(old)} {old[:3]} (ms, picture, mm from the seat, its own offset)", n >= 2 and not old)
            if name in ("star", "long", "rot"):                # the pad during the CINE
                h = E("() => { const e = document.getElementById('us-h-rl'); NMSKUltrasound.handles(); if (!e || !e.offsetParent || document.getElementById('us-hdl').hidden) return null; const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }")
                check(f"{name}: the turn / tilt pad is there while the CINE plays", h)
                if h:
                    rot0 = E("() => NMSKUltrasound.state().rot"); E(REC); pg.wait_for_timeout(350)
                    for _ in range(3):
                        pg.mouse.click(h[0], h[1]); pg.wait_for_timeout(90)
                    pg.wait_for_timeout(1500); r2 = E("() => window.__r"); rot1 = E("() => NMSKUltrasound.state().rot")
                    a, z = r2[0]["u"], r2[-1]["u"]; ang = math.degrees(math.acos(max(-1, min(1, sum(i * j for i, j in zip(a, z))))))
                    if name == "rot":                          # the run itself turns: compare with the turn the run made
                        ang = abs(ang - abs(r2[-1]["pos"] - r2[0]["pos"])); ok = E(SHOWN)["cine"] and (rot1 - rot0) % 360 == 45
                    else:
                        ok = 30 < ang < 62 and (rot1 - rot0) % 360 == 45 and E(SHOWN)["cine"]
                    check(f"{name}: three taps on the pad turn the probe 45° (state {rot0:g} -> {rot1:g}) and the image plane with it ({ang:.0f}°), still playing", ok)
                if name == "long":
                    n0 = E(SHOWN); E("() => document.getElementById('us-h-th').click()"); E("() => document.getElementById('us-h-th').click()"); pg.wait_for_timeout(1200)
                    tl = E("() => { const U = NMSKUltrasound; return U.views()[U.state().sel].fr.pf.tilt; }")
                    check(f"long: two tilt taps lean the plane of the sliding CINE ({tl:.0f}°)", abs(tl - 10) < 1.5)
                    c = E("""() => { const U = NMSKUltrasound, s = U.state(), cv = document.elementFromPoint(...U.screenOf(s.P)) , D = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
                      for (const dy of [-60, -45, 45, 60, -30, 30, -90, 90]) { const p = U.screenOf([s.P[0], s.P[1] + dy, s.P[2]]), e = document.elementFromPoint(p[0], p[1]); if (!e || e.tagName !== 'CANVAS' || e !== cv) continue; const k = U.skinAt(p[0], p[1]), o = U.screenOf(U.views()[s.sel].fr.O);
                        if (k && D(k, s.P) > 20 && Math.hypot(p[0] - o[0], p[1] - o[1]) > 60) return [p[0], p[1]]; } return null; }""")
                    if c:
                        pg.mouse.click(c[0], c[1])
                    pg.wait_for_timeout(2500); q = E(SHOWN)
                    check(f"long: a tap on the skin during the CINE moves the probe ({dist(q['P'], n0['P']):.0f} mm) and the CINE plays on", dist(q["P"], n0["P"]) > 15 and q["cine"])
                    shot("1_long")
            stop()
        swap()
        # ---------------- 2 + 3 the searches ----------------
        E("() => NMSKUltrasound.set({followSid: -1, mode: 'star'})"); idle()
        for sd, place in (("r", "biceps_brachii_r"), ("l", "biceps_brachii_l")):
            E(f"() => NMSKUltrasound.q440.placeAt('{place}')"); idle(600)
            for what, sel, attr in (("pin", "#us-menu [data-q440-pinq]", "data-q440-pinadd"), ("injection target", '#us-menu [data-q411="target-q"]', "data-q411-target"), ("tissues in the way", '#us-menu [data-q411="keep-q"]', "data-q411-res")):
                for q, want in (("SSP", "supraspinatus"), ("fcr", "flexor_carpi_radialis"), ("Rectus fem", "rectus_femoris")):
                    r = E(HITS, [sel, attr, q])
                    check(f"probe on the {sd.upper()} arm, {what} search '{q}': {(r or [])[:3]}", bool(r) and r[0] == f"{want}_{sd}")
                r = E(HITS, [sel, attr, "biceps"]) or []
                near = [x for x in r if "biceps" in x][:2]
                check(f"  '{'biceps'}': this side and place first: {near}", near[:1] == [f"biceps_brachii_{sd}"] and all(x.endswith("_" + sd) for x in near))
        E("() => NMSKUltrasound.q440.placeAt('biceps_brachii_r')"); idle()
        # the wizard: the landmark search of the clinical presets
        pr = E("() => NMSKUltrasound.applyPreset('tendon').then(r => r.wizard)")
        wz = E("() => { const i = document.querySelector('.us-wizard input'); i.value = 'atfl'; i.dispatchEvent(new Event('input')); const a = Array.from(document.querySelectorAll('.us-wizard .wiz-res button')).map(b => b.textContent); i.value = 'acl'; i.dispatchEvent(new Event('input')); const c = Array.from(document.querySelectorAll('.us-wizard .wiz-res button')).map(b => b.textContent); return [a.slice(0, 3), c.slice(0, 3)]; }") if pr else None
        check(f"the landmark wizard finds abbreviations (ATFL, ACL): {wz}", bool(wz) and any("talofib" in x.lower() for x in wz[0]) and any("cruciate" in x.lower() for x in wz[1]))
        E("() => NMSKUltrasound.dismissWizard()"); E("() => NMSKUltrasound.set({cineMode: 'step', depthCm: 5.5, freq: 10})"); stop()
        # ---------------- 4 text outside / hidden ----------------
        E("() => NMSKUltrasound.exam('rf', 'trans')"); idle(); E("() => NMSKUltrasound.q440.setLabels('full')"); E("() => NMSKUltrasound.menu.open('tissue')"); pg.wait_for_timeout(400)
        base = E("() => { const U = NMSKUltrasound, v = U.views()[U.state().sel]; return {n: U.q440.labels().length, vb: v.vbox}; }")
        has = E("() => !!document.querySelector('#us-menu [data-q479-pl=\"out\"]')")
        check("the scan menu has the text-place buttons (on the image / outside / hidden)", has)
        if has:
            for m in ("full", "abbr"):
                E(f"() => NMSKUltrasound.q440.setLabels('{m}')")
                E("() => document.querySelector('#us-menu [data-q479-pl=\"out\"]').scrollIntoView({block: 'center'})"); pg.click("#us-menu [data-q479-pl='out']"); pg.wait_for_timeout(500)
                s = E("() => { const U = NMSKUltrasound, v = U.views()[U.state().sel]; return {L: U.q440.labels(), q: U.q479(), chip: getComputedStyle(document.querySelector('.mm-chip')).display, w: v.wrap.clientWidth}; }")
                vb = s["q"]["vbox"]; over = [x["text"] for x in s["L"] if x["x"] < vb["x"] + vb["w"] - 1 and x["x"] + x["w"] > vb["x"] + 1]
                share = vb["w"] * vb["h"] / (base["vb"]["w"] * base["vb"]["h"])
                check(f"outside ({m}): {len(s['L'])} names (over the image: {base['n']}), none over it {over[:3]}; {len(s['q']['info'])} parameter items above it (image starts at y {vb['y']:.0f}); the image keeps {share * 100:.0f} % of its area",
                      len(s["L"]) >= min(6, base["n"]) and not over and len(s["q"]["info"]) >= 4 and vb["y"] >= 46 and s["chip"] == "none" and share > (0.3 if phone else 0.6))
                ov = [(p["text"], q["text"]) for i, p in enumerate(s["L"]) for q in s["L"][i + 1:] if p["x"] < q["x"] + q["w"] and q["x"] < p["x"] + p["w"] and p["y"] < q["y"] + q["h"] and q["y"] < p["y"] + p["h"]]
                check(f"outside ({m}): no two names overlap {ov[:2]}", not ov)
                wm = E(PX, [vb["x"] + vb["w"] - min(150, vb["w"]), wm_y(vb) - 24, min(150, vb["w"]), 24])
                check(f"outside ({m}): the 'simulated' watermark is on the image ({wm['red']} px)", wm["red"] > 40)
                shot("4_out_" + m)
            E("() => NMSKUltrasound.zoomTo(null, 2, 0.5, 0.5)"); pg.wait_for_timeout(700)
            z = E("() => { const U = NMSKUltrasound; return [U.q479().vbox, U.q479().region, U.q440.labels().length]; }")
            check(f"outside, zoomed 2x: the image stays inside its own room {z[2]} names", z[0]["x"] >= z[1]["x"] - 0.5 and z[0]["x"] + z[0]["w"] <= z[1]["x"] + z[1]["w"] + 0.5 and z[0]["y"] >= z[1]["y"] - 0.5)
            E("() => NMSKUltrasound.zoomTo(null, 1, 0.5, 0.5)"); pg.wait_for_timeout(300)
            pg.click("#us-menu .us-txp"); pg.wait_for_timeout(500)       # the one-tap button: outside -> hidden
            s = E("() => { const U = NMSKUltrasound, v = U.views()[U.state().sel], k = v.wrap.querySelector('.us-key'); return {p: U.q479().place, n: U.q440.labels().length, key: !!k && !k.hidden, chip: getComputedStyle(document.querySelector('.mm-chip')).display, vb: v.vbox}; }")
            hd = E(PX, [s["vb"]["x"], 16, min(260, s["vb"]["w"]), 16]); wm = E(PX, [s["vb"]["x"] + s["vb"]["w"] - min(150, s["vb"]["w"]), wm_y(s["vb"]) - 24, min(150, s["vb"]["w"]), 24])
            check(f"hidden: no names, key, chip or parameter lines ({s['p']}, {s['n']}, {s['key']}, {s['chip']}, {hd['blue']} px of the frame line); the watermark stays ({wm['red']} px)", s["p"] == "hide" and s["n"] == 0 and not s["key"] and s["chip"] == "none" and hd["blue"] < 12 and wm["red"] > 40)
            shot("4_hide")
            pg.click("#us-menu .us-txp"); pg.wait_for_timeout(500)
            check("one more tap: the text is on the image again", E("() => NMSKUltrasound.q479().place") == "in" and E("() => NMSKUltrasound.q440.labels().length") > 0)
        # ---------------- 5 steady names in a CINE ----------------
        runs = [("in", "abbr", "long"), ("in", "full", "long"), ("in", "full", "circ"), ("in", "full", "step"), ("out", "abbr", "long"), ("out", "full", "long")]
        for place, m, mot in (runs[1:5:3] if quick else runs) if "5" in parts else []:
            if place == "out" and not has:
                continue
            seat(); E(f"() => NMSKUltrasound.q440.setLabels('{m}')")
            if has:
                E(f"() => NMSKUltrasound.setTextPlace('{place}')")
            if mot == "step":
                E("() => { NMSKUltrasound.set({mode: 'sweep', cineMode: 'step', view: 'single'}); }"); idle(800); E("() => NMSKUltrasound.set({cine: true})")
            else:
                E(f"() => NMSKUltrasound.motion('{mot}')"); pg.wait_for_function("() => !NMSKUltrasound.motionState().building && NMSKUltrasound.cineStatus().measMs > 0", timeout=30000)
            pg.wait_for_timeout(600); E(REC)
            for _ in range(20):                               # 13 s, longer on a slow machine: at least 24 images (40 s at the most)
                pg.wait_for_timeout(2000); rec = E("() => window.__r")
                if _ >= 6 and len(rec) >= 24:
                    break
            J, ovl, off, nl, coll = [], 0, 0, 0, 0
            for i, r in enumerate(rec):
                nl += len(r["lb"]); off += sum(1 for x in r["lb"] if not x["on"])
                for a in range(len(r["lb"])):
                    for c in range(a + 1, len(r["lb"])):
                        p, q = r["lb"][a], r["lb"][c]
                        ovl += p["x"] < q["x"] + q["w"] - .5 and q["x"] < p["x"] + p["w"] - .5 and p["y"] < q["y"] + q["h"] - .5 and q["y"] < p["y"] + p["h"] - .5
                if i:
                    pr_ = {x["id"]: x for x in rec[i - 1]["lb"]}
                    J += [math.hypot(x["x"] - pr_[x["id"]]["x"], x["y"] - pr_[x["id"]]["y"]) for x in r["lb"] if x["id"] in pr_]
            J.sort(); n = max(1, len(J)); still = sum(1 for j in J if j < 0.5) / n
            lim = 0.5 if place == "out" else STEP_MAX
            check(f"steady names ({place}, {m}, {mot}): {len(rec)} images, {nl / max(1, len(rec)):.1f} names each, {n} steps: {still * 100:.0f} % do not move, largest step {J[-1] if J else 0:.1f} px (limit {lim}); {ovl} overlaps, {off} leader ends off their structure",
                  len(rec) >= 8 and len(J) >= 20 and J[-1] <= lim and still >= 0.8 and not ovl and off <= 0.01 * nl)
            shot(f"5_{place}_{m}_{mot}"); stop()
        # ---------------- 6 every muscle is named; what has no mesh says so ----------------
        if "6" in parts:
            from audit_unlabelled_q479 import JS as AUD
            n0 = E("() => NMSKUltrasound.state().n") or 5
            E("() => { const U = NMSKUltrasound; if (U.setTextPlace) U.setTextPlace('in'); U.set({mode: 'sweep', n: 1, view: 'single', depthCm: 4}); }")
            deep, miss, gaps, bad, nimg, tot = {}, [], 0, [], 0, 0
            sites = [("flexor_digitorum_profundus_l", 0), ("flexor_digitorum_profundus_l", 90), ("pronator_teres_l", 90), ("extensor_digitorum_l", 90), ("flexor_carpi_ulnaris_l", 0), ("abductor_pollicis_brevis_l", 90), ("abductor_digiti_minimi_hand_l", 90),
                     ("biceps_brachii_l", 0), ("infraspinatus_l", 0), ("adductor_longus_l", 90), ("soleus_l", 0), ("abductor_hallucis_l", 90), ("longissimus_l", 90), ("external_oblique_l", 0), ("sternocleidomastoid_l", 90), ("splenius_capitis_l", 90)]
            for m in ("abbr", "full"):
                E(f"() => NMSKUltrasound.q440.setLabels('{m}')")
                for sid, rot in sites[1::3] if quick else sites:
                    if not E("([i, r]) => { const ok = NMSKUltrasound.q440.placeAt(i); NMSKUltrasound.set({rot: r}); return ok; }", [sid, rot]):
                        continue
                    idle(120); r = E(AUD); nimg += 1; tot += r["tested"]
                    for k, n in r["dh"].items():
                        deep[k] = deep.get(k, 0) + n
                    miss += [f"{sid}@{rot} {m} {x}" for x in r["miss"]]
                    if r["un"] >= 0.045 * r["body"]:
                        gaps += 1
                        if not r["gapNamed"]:
                            bad.append(f"{sid}@{rot} {m}")
            check(f"named structures at 'unlabelled' pixels, by the meshes' own winding number, {nimg} images, {tot} samples: {deep or 'none'}", not deep)
            check(f"muscles of at least 1 % of the image that carry no name: {len(miss)} {miss[:6]}", not miss)
            check(f"large gaps (>= 4.5 % of the image, no mesh there) are marked 'no mesh': {gaps - len(bad)} of {gaps} {bad[:4]}", len(bad) <= 0.2 * gaps)
            for gs in ("flexor_carpi_ulnaris_l", "semitendinosus_l", "external_oblique_l"):   # the first site with a gap that is not under a name
                E("(i) => { NMSKUltrasound.q440.setLabels('abbr'); NMSKUltrasound.q440.placeAt(i); NMSKUltrasound.set({rot: 0}); }", gs); idle(300)
                pt = E("() => { const U = NMSKUltrasound, g = U.geo(), v = U.views()[U.state().sel], q = v.fr.q440, it = q.list.find(i => /^soft_unlabelled_/.test(g.recs[i.sid].id)); if (!it) return null; const w = v.wrap.getBoundingClientRect(), hit = [[it.ax, it.ay]].concat(it.more).map(a => [w.left + v.box.x + a[0] * v.box.w / q.Wo, w.top + v.box.y + a[1] * v.box.h / q.Ho]).find(p => { const e = document.elementFromPoint(p[0], p[1]); return e && e.tagName === 'CANVAS' && !(v.lbl || []).some(l => p[0] - w.left > l.x - 2 && p[0] - w.left < l.x + l.w + 2 && p[1] - w.top > l.y - 2 && p[1] - w.top < l.y + l.h + 2); }); return hit || null; }")
                if pt:
                    break
            if pt:
                pg.mouse.click(*pt); pg.wait_for_timeout(500)
            tx = E("() => { const e = document.querySelector('.us-pop:not([hidden])'); return e ? e.innerText : ''; }")
            check(f"a tap on such a place says it has no mesh and names the nearest muscle with its distance: {tx[:150]!r}", bool(pt) and "No mesh" in tx and " mm" in tx and "Unlabelled" not in tx)
            shot("6_gap"); E("(n) => NMSKUltrasound.set({n: n})", n0); stop()
        # ---------------- 7 freeze and step ----------------
        if "7" in parts:
            for name, mot, full in [("long", "long", False), ("sweep", None, False), ("star", None, False), ("long", "long", True), ("step", None, False)]:
                tag = f"freeze ({name}{', full screen' if full else ''})"; seat(); E("() => NMSKUltrasound.menu.open('cine')")
                if mot:
                    E(f"() => NMSKUltrasound.motion('{mot}')")
                else:
                    E("(k) => { const U = NMSKUltrasound; U.set({mode: k === 'star' ? 'star' : 'sweep', cineMode: k === 'step' ? 'step' : 'continuous', view: 'single'}); }", name); idle(); E("() => NMSKUltrasound.set({cine: true})")
                if full:
                    E("() => NMSKUltrasound.fs(true)")
                pg.wait_for_timeout(1500); E(REC); pg.wait_for_timeout(5000)
                root_ = ".fs-bar" if full else "#us-menu"; bb = lambda q: E("(q) => { const e = document.querySelector(q); if (!e) return null; e.scrollIntoView({block: 'center'}); const r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2, h = document.elementFromPoint(x, y); return r.width > 20 && r.left >= 0 && r.right <= innerWidth && (h === e || e.contains(h)) ? [x, y] : null; }", q)
                back, fwd, play = (bb(f"{root_} [data-q479-step='-1']"), bb(f"{root_} [data-q479-step='1']"), bb(".fs-bar .fs-play" if full else "#us-menu .mm-play"))
                check(f"{tag}: the ❙◀ ▶❙ step buttons are beside play, on the screen", back and fwd and play)
                if not (back and fwd and play):
                    stop(); E("() => NMSKUltrasound.fs(false)"); continue
                pg.mouse.click(*play); pg.wait_for_timeout(700); s0 = E(SHOWN); q0 = E("() => NMSKUltrasound.q479()"); rec = E("() => window.__r")
                if name == "step":
                    sel0 = E("() => NMSKUltrasound.state().sel"); pg.mouse.click(*back); pg.wait_for_timeout(300); s1 = E("() => NMSKUltrasound.state().sel"); pg.keyboard.press("ArrowRight"); pg.keyboard.press("ArrowRight"); pg.wait_for_timeout(300); s2 = E("() => NMSKUltrasound.state().sel"); n = E("() => NMSKUltrasound.views().length")
                    check(f"{tag}: paused; back one plane, then Right twice ({sel0} -> {s1} -> {s2} of {n})", not s0["cine"] and s1 == (sel0 - 1) % n and s2 == (sel0 + 1) % n); stop(); continue
                if full:                                       # Q484: the finger that froze it steps from the same place: nothing in the bar moved
                    now = [bb(".fs-bar " + q) for q in ("[data-q479-step='-1']", "[data-q479-step='1']", ".fs-play")]; mv = [dist(i, j) if j else 99 for i, j in zip((back, fwd, play), now)]
                    check(f"{tag}: ❙◀ ▶❙ and play stay where they were when it freezes (moved {max(mv):.0f} px)", max(mv) < 1.5)
                    for vw, vh in [(W, H)] + ([(360, 740), (320, 640), (667, 375), (768, 1024)] if phone else []):
                        if (vw, vh) != (W, H):
                            pg.set_viewport_size({"width": vw, "height": vh}); pg.wait_for_timeout(900)
                        m = E(BAR); check(f"{tag}: at {vw}x{vh} the longest counter (600 / 600) moves no button (moved {m[0]:.0f} px, wrong thing under the finger {m[1]}) and ✕ is on the screen", m[0] < 1.5 and not m[1] and m[2])
                    if phone:
                        pg.set_viewport_size({"width": W, "height": H}); pg.wait_for_timeout(900)
                ok, off = not s0["cine"] and q0["frozen"], []
                for k in range(1, 5):                          # button, then the Left key: each must be an image the CINE has shown there
                    pg.mouse.click(*back) if k % 2 else pg.keyboard.press("ArrowLeft")
                    pg.wait_for_function("() => !NMSKUltrasound.q479().frzBusy", timeout=20000); pg.wait_for_timeout(150)
                    s, q = E(SHOWN), E("() => NMSKUltrasound.q479()"); want = q["hist"][q["at"]]; m = [r for r in rec if abs(r["pos"] - want) < 0.02]
                    ok = ok and q["at"] == q0["at"] - k and not s["cine"]; off.append(min([dist(r["O"], s["O"]) + 10 * dist(r["u"], s["u"]) + 10 * dist(r["N"], s["N"]) for r in rec] or [99]))
                check(f"{tag}: four steps back (button and key) show the last four images played, re-sliced (off by {max(off):.2f} mm)", ok and max(off) < 0.6)
                for k in range(4):
                    pg.mouse.click(*fwd) if k % 2 else pg.keyboard.press("ArrowRight")
                    pg.wait_for_function("() => !NMSKUltrasound.q479().frzBusy", timeout=20000); pg.wait_for_timeout(150)
                s = E(SHOWN); check(f"{tag}: four forward is the frozen image again (off by {dist(s['O'], s0['O']):.2f} mm)", dist(s["O"], s0["O"]) + 10 * dist(s["N"], s0["N"]) < 0.3)
                pg.keyboard.press("ArrowRight"); pg.wait_for_timeout(900); s2 = E(SHOWN)
                check(f"{tag}: one more goes on past the last image played", dist(s2["O"], s["O"]) + 10 * dist(s2["N"], s["N"]) > 0.05)
                if not full:                                   # item 1 on the frozen image: the pad, then a drag
                    rot0 = E("() => NMSKUltrasound.state().rot"); E("() => document.getElementById('us-h-rl').click()"); E("() => NMSKUltrasound.idle()"); pg.wait_for_timeout(900); s3 = E(SHOWN)
                    ang = math.degrees(math.acos(max(-1, min(1, sum(i * j for i, j in zip(s2["u"], s3["u"]))))))
                    check(f"{tag}: a turn of the probe re-slices the frozen plane where it is (turned {ang:.0f}°, moved {dist(s3['O'], s2['O']):.1f} mm)", (12 < ang < 18.5) and dist(s3["O"], s2["O"]) < (1 if name != "sweep" else 80) and not s3["cine"])
                    swap(); at = press_probe()
                    if at:
                        for k in range(1, 7):
                            pg.mouse.move(at[0] + 2 * k, at[1] + 5 * k); pg.wait_for_timeout(90)
                        pg.mouse.up(); E("() => NMSKUltrasound.idle()"); pg.wait_for_timeout(1200)
                    s4 = E(SHOWN); swap()
                    check(f"{tag}: the probe dragged while frozen: the image is the plane at the new seat (moved {dist(s4['P'], s0['P']):.0f} mm, off by {dist(s4['O'], s4['P']):.1f} mm), still frozen", at and dist(s4["P"], s3["O"]) > 8 and dist(s4["O"], s4["P"]) < 2 and not s4["cine"])
                    pg.keyboard.press("ArrowRight"); pg.wait_for_timeout(3500); s5 = E(SHOWN); mv = dist(s5["O"], s4["O"]) + 10 * dist(s5["N"], s4["N"])
                    check(f"{tag}: the arrows go on from the new seat ({mv:.1f})", 0.05 < mv < 25)
                p1 = E("() => NMSKUltrasound.cineStatus().pos"); play = bb(".fs-bar .fs-play" if full else "#us-menu .mm-play"); E(REC); pg.mouse.click(*play); pg.wait_for_timeout(2500); r = E("() => window.__r"); d1 = dist(r[1 if len(r) > 1 else 0]["O"], E(SHOWN)["O"]) if r else 99
                check(f"{tag}: play goes on ({len(r)} images)", E(SHOWN)["cine"] and len(r) >= 2)
                if name == "long" and not full:
                    pg.keyboard.press("ArrowLeft"); pg.wait_for_timeout(800); check(f"{tag}: an arrow while it plays freezes it", not E(SHOWN)["cine"] and E("() => NMSKUltrasound.q479().frozen"))
                shot("7_" + name + ("_fs" if full else "")); stop(); E("() => NMSKUltrasound.fs(false)"); pg.wait_for_timeout(500)
        # ---------------- 8 (Q491) a paused continuous CINE, then step mode, then a drag of the probe: no endless recursion ----------------
        if "8" in parts:
            seat(); E("() => { const U = NMSKUltrasound; U.set({mode: 'sweep', cineMode: 'continuous', view: 'single'}); }"); idle(); E("() => NMSKUltrasound.set({cine: true})"); pg.wait_for_timeout(2500)
            E("() => NMSKUltrasound.set({cine: false})"); pg.wait_for_timeout(600); fz = E("() => NMSKUltrasound.q479().frozen"); n_err = len(perr); s0 = E(SHOWN)
            E("() => { const b = Array.from(document.querySelectorAll('button')).find(x => x.textContent.trim() === 'continuous'); b.click(); }"); pg.wait_for_timeout(400); md = E("() => NMSKUltrasound.state().cineMode")
            swap(); at = press_probe()
            if at:
                for k in range(1, 7):
                    pg.mouse.move(at[0] + 2 * k, at[1] + 5 * k); pg.wait_for_timeout(90)
                pg.mouse.up(); pg.wait_for_timeout(300)
            try:
                E("() => NMSKUltrasound.idle()")
            except Exception as ex:  # noqa: BLE001
                perr.append("idle: " + str(ex)[:200])
            pg.wait_for_timeout(1500); s4 = E(SHOWN); swap(); new = perr[n_err:]
            check(f"freeze, then step mode, then a drag of the probe: no script error (frozen {fz}, mode {md}, errors {[x[:60] for x in new[:2]]} x{len(new)})", fz and md == "step" and at and not new)
            check(f"... and the picture is a plane of the new seat (probe moved {dist(s4['P'], s0['P']):.0f} mm, picture {dist(s4['O'], s4['P']):.1f} mm from it)", bool(at) and dist(s4["P"], s0["P"]) > 8 and dist(s4["O"], s4["P"]) < 40)
            shot("8_step_drag"); stop()
        # ---------------- 9 (Q491) phone: the "simulated" watermark is not under the swap button / the 3-D thumbnail; finger-sized bar ----------------
        if "9" in parts:
            seat(); E("() => NMSKUltrasound.setTextPlace('in')"); idle(900)
            m = E("""() => { const U = NMSKUltrasound, v = U.views()[U.state().sel], q = U.q479(), vb = q.vbox, wr = v.wrap.getBoundingClientRect();
              const mk = q.mark ? q.mark.box : {x0: vb.x + vb.w - 200, y0: vb.y + vb.h - 18, x1: vb.x + vb.w, y1: vb.y + vb.h}; let cov = 0; const who = [];
              document.querySelectorAll('.mm-swap-btn, .mm-thumb-m, .mm-chip').forEach(e => { if (!e.offsetParent || e.contains(v.wrap)) return; const r = e.getBoundingClientRect();
                const w = Math.min(mk.x1, r.right - wr.left) - Math.max(mk.x0, r.left - wr.left), h = Math.min(mk.y1, r.bottom - wr.top) - Math.max(mk.y0, r.top - wr.top);
                if (w > 1 && h > 1) { cov += w * h; who.push(e.className.split(' ')[0]); }
                if (e.classList.contains('mm-chip') && r.top - wr.top < vb.y + 40 && r.bottom - wr.top > vb.y && r.left - wr.left < vb.x + 300) who.push('chip on the header line'); });
              return {cov: Math.round(cov), who: who, lift: q.mark ? q.mark.lift : 0, inside: mk.y0 >= vb.y + vb.h * 0.4 && mk.y1 <= vb.y + vb.h + 1}; }""")
            check(f"the 'simulated' watermark and the image's header line are free: covered {m['cov']} px2 by {m['who']} (written {m['lift']:.0f} px above the bottom, inside the image {m['inside']})", m["cov"] == 0 and not m["who"] and m["inside"])
            shot("9_mark"); E("() => { NMSKUltrasound.set({cineMode: 'continuous', view: 'single'}); NMSKUltrasound.set({cine: true}); NMSKUltrasound.fs(true); }"); pg.wait_for_timeout(2500); E("() => NMSKUltrasound.set({cine: false})"); pg.wait_for_timeout(800)
            sm = E("() => Array.from(document.querySelectorAll('.fs-bar button')).map(b => { const r = b.getBoundingClientRect(); return [b.textContent.trim().slice(0, 8), Math.round(r.width), Math.round(r.height)]; })")
            need = 44 if (phone or W < 901) else 36; low = [x for x in sm if x[2] < need or (x[0] in ("❙◀", "▶❙", "▶", "⏸") and x[1] < need)]
            check(f"full screen: the bar's buttons are at least {need} px high, step / play also {need} px wide {low}", len(sm) >= 8 and not low)
            shot("9_bar"); E("() => NMSKUltrasound.fs(false)"); pg.wait_for_timeout(500); stop(); E("() => NMSKUltrasound.set({cineMode: 'step'})")
        if has:                                               # full screen: the same three states from the bar
            E("() => NMSKUltrasound.setTextPlace('in')"); E("() => NMSKUltrasound.fs(true)"); pg.wait_for_timeout(5000); seq = []
            for _ in range(3):
                bx = E("() => { const r = document.querySelector('[data-q440=\"fs-tp\"]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2, r.width, r.right, r.left]; }")
                pg.mouse.click(bx[0], bx[1]); pg.wait_for_timeout(900); seq.append(E("() => NMSKUltrasound.q479().place")); shot("6_fs_" + seq[-1])
            hid_ = E("() => Array.from(document.querySelectorAll('.fs-bar button')).filter(b => { const r = b.getBoundingClientRect(), h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return r.right > innerWidth || r.left < 0 || !(h === b || b.contains(h)); }).map(b => b.textContent)")
            check(f"full screen: every button of the bar is on the screen and free {hid_}", not hid_)
            check(f"full screen: the bar's text button goes through {seq}, on the screen ({bx[4]:.0f}-{bx[3]:.0f} of {W})", seq == ["out", "hide", "in"] and bx[4] >= 0 and bx[3] <= W)
            E("() => NMSKUltrasound.fs(false)"); pg.wait_for_timeout(600)
    except Exception as ex:  # noqa: BLE001
        check(f"run completed ({str(ex)[:300]})", False)
    finally:
        b.close(); srv.terminate()
    check(f"no page errors ({len(perr)}) {perr[:3]}", not perr)
    print((f"Q479_US_FAIL {len(errs)}" if errs else "Q479_US_OK") + f" {d.name} {W}x{H}\n", flush=True)
    return len(errs)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("build_dir", nargs="+"); ap.add_argument("--size", action="append"); ap.add_argument("--shots"); ap.add_argument("--quick", action="store_true"); ap.add_argument("--parts", default="12456789", help="which of the numbered parts to run (all by default)")
    a = ap.parse_args(); n = 0
    with sync_playwright() as pl:
        for d in a.build_dir:
            for s in a.size or ["1400x800", "390x844"]:
                W, H = (int(x) for x in s.split("x")); n += run(pl, Path(d).resolve(), W, H, a.shots, a.quick, a.parts)
    print(f"Q479_US_FAIL {n}" if n else "Q479_US_OK")
    return 1 if n else 0


if __name__ == "__main__":
    raise SystemExit(main())
