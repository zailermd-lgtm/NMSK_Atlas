#!/usr/bin/env python3
"""Q511: the scan and injection-planning flows on a phone, end to end with real touches (Base pages).

Owner, 2026-12-29: a phone-comfortable interface, with emphasis on the scan mode and injection planning.
Scan: split view (model above, image below, >= 35 % of the screen for the model), tap and one-finger drag place the probe, rotate / tilt
buttons >= 44 px, play / freeze, names, save, swipe to either full screen. Injection: target, entry by tap, a compact card (depth, crossed,
nearest), entry moved by step buttons and by a one-finger drag, in-plane / out-of-plane, save, undo. No horizontal scroll, no page errors.

    python3 verify_phone_q511.py <build page dir> [<dir> ...] [--size 390x844 --size 360x640 --size 844x390] [--shots DIR]
"""
from __future__ import annotations
import argparse, math, socket, subprocess, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
# share of the screen at which the canvas itself is the element on top (a 60x60 grid of points)
SHARE = """(sel) => { let n = 0; const e = document.querySelector(sel); for (let i = 0; i < 60; i++) for (let j = 0; j < 60; j++) { const h = document.elementFromPoint((i + .5) / 60 * innerWidth, (j + .5) / 60 * innerHeight); if (h && (h === e || e.contains(h))) n++; } return n / 36; }"""
CTL = """(sels) => sels.map(s => { const all = [...document.querySelectorAll(s)].filter(e => e.getClientRects().length); if (!all.length) return s + ': not shown';
  for (const e of all) { const r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2; if (r.right > innerWidth + 1 || r.left < -1 || y < 0 || y > innerHeight) return s + ': off screen';
    const h = document.elementFromPoint(x, y); if (!h || !(h === e || e.contains(h))) return s + ': covered by ' + (h ? (h.getAttribute('class') || h.id || h.tagName) : '-');
    if (r.width < 43.5 || r.height < 43.5) return s + ': ' + Math.round(r.width) + 'x' + Math.round(r.height); } return null; }).filter(Boolean)"""


def serve(d):
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close()
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(p), "--bind", "127.0.0.1", "-d", str(d)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1); return srv, p


class R:
    def __init__(self, tag): self.tag, self.n, self.bad = tag, 0, 0
    def say(self, ok, what):
        self.n += 1; self.bad += 0 if ok else 1
        print(("  ok   " if ok else "  FAIL ") + f"[{self.tag}] {what}", flush=True)


def drag(pg, x, y, dx, dy, n=8):
    c = pg.context.new_cdp_session(pg)
    c.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]})
    for i in range(1, n + 1):
        c.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x + dx * i / n, "y": y + dy * i / n}]}); pg.wait_for_timeout(90)
    c.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []}); pg.wait_for_timeout(900)
    c.detach()


def load(b, port, W, H, errs):
    cx = b.new_context(viewport={"width": W, "height": H}, has_touch=True, is_mobile=True, device_scale_factor=1, accept_downloads=True)
    pg = cx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.route("**/*", lambda r: r.abort() if "fonts.g" in r.request.url else r.continue_())
    pg.goto(f"http://127.0.0.1:{port}/index.html", timeout=240000)
    pg.wait_for_function("window.NMSKUltrasound && window.NMSKClinicalTool && window.__poseApi && window.__poseApi.ready()", timeout=240000)
    pg.wait_for_timeout(1200)
    return cx, pg


def tap(pg, sel, wait=900):
    try:
        pg.locator(sel).first.tap(timeout=30000); pg.wait_for_timeout(wait); return True
    except Exception as e:
        print("       tap failed:", sel, str(e).split("\n")[0]); return False


def scan(R_, pg, shots):
    E = pg.evaluate
    def shot(n):
        if shots: pg.screenshot(path=str(shots / f"{R_.tag}_scan_{n}.png"))
    E("() => document.querySelector('.mw-tile[data-mode=us]').click()"); pg.wait_for_timeout(2500); E("() => NMSKUltrasound.ready()"); pg.wait_for_timeout(1500)
    shot("0_open")
    c = E(CTL, ['[data-q511="split"]']); R_.say(not c, f"scan: a split-view button is there, >= 44 px, uncovered {c}")
    if c:
        return
    tap(pg, '[data-q511="split"]', 2000); shot("1_split")
    s = E(SHARE, "#view"); R_.say(s >= 35, f"scan split: the 3-D model has {s:.0f} % of the screen (>= 35)")
    s2 = E(SHARE, "#us-root"); R_.say(s2 >= 12, f"scan split: the scan image has {s2:.0f} % of the screen (>= 12)")
    keys = ["model", "scan", "freeze", "names", "save"]
    c = E(CTL, [f'[data-q511="{k}"]' for k in keys]); R_.say(not c, f"scan split: the bar's five buttons >= 44 px, uncovered {c}")
    r = E("() => { const r = document.getElementById('view').getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }")
    P0 = E("() => NMSKUltrasound.state().P")
    pg.touchscreen.tap(r[0] + r[2] * .5, r[1] + r[3] * .36); pg.wait_for_timeout(1800)
    P1 = E("() => NMSKUltrasound.state().P"); R_.say(P0 != P1, "scan: a tap on the skin places the probe")
    h = E("() => NMSKUltrasound.handles()")
    g = h.get("grip") or h.get("tip")
    if g:
        drag(pg, g[0], g[1], 0, 22)
    P2 = E("() => NMSKUltrasound.state().P"); R_.say(bool(g) and math.dist(P1, P2) > 2, f"scan: one finger drags the probe over the skin ({math.dist(P1, P2):.0f} mm)")
    pg.wait_for_timeout(800); c = E(CTL, ["#us-h-rl", "#us-h-rr", "#us-h-th", "#us-h-tt", "#us-h-tm", "#us-h-ta"])
    R_.say(not c, f"scan: rotate / tilt buttons at the probe >= 44 px {c}")
    s0 = E("() => [NMSKUltrasound.state().rot, NMSKUltrasound.state().mTilt]")
    tap(pg, "#us-h-rl"); tap(pg, "#us-h-th")
    s1 = E("() => [NMSKUltrasound.state().rot, NMSKUltrasound.state().mTilt]"); R_.say(s0[0] != s1[0] and s0[1] != s1[1], f"scan: rotate and tilt by buttons {s0} -> {s1}")
    tap(pg, '[data-q511="freeze"]', 1500); a = E("() => !!NMSKUltrasound.state().cine")
    tap(pg, '[data-q511="freeze"]', 1500); b = E("() => !!NMSKUltrasound.state().cine")
    R_.say(a and not b, f"scan: play then freeze ({a} -> {b})")
    t0 = pg.locator('[data-q511="names"]').inner_text(); tap(pg, '[data-q511="names"]'); t1 = pg.locator('[data-q511="names"]').inner_text()
    R_.say(t0 != t1, f"scan: names toggle ({t0} -> {t1})"); tap(pg, '[data-q511="names"]'); tap(pg, '[data-q511="names"]')
    try:
        with pg.expect_download(timeout=20000) as d:
            pg.locator('[data-q511="save"]').tap()
        R_.say(d.value.suggested_filename.endswith(".png"), f"scan: save gives an image file ({d.value.suggested_filename})")
    except Exception as e:
        R_.say(False, "scan: save gives an image file: " + str(e).split("\n")[0])
    shot("2_split_used")
    def bar():
        bb = pg.locator(".q511-vb").bounding_box(); return bb["x"] + 4, bb["y"] + bb["height"] / 2
    x, y = bar(); drag(pg, x, y, 0, -90, 4); pg.wait_for_timeout(600)
    sp = E("() => !!document.querySelector('.mm-hero.mm-split')"); s = E(SHARE, "#us-root"); R_.say(not sp and s >= 30, f"scan: swipe up gives the image the screen ({s:.0f} %)"); shot("3_full_image")
    if tap(pg, '[data-q511="split"]', 1500):
        x, y = bar(); drag(pg, x, y, 0, 90, 4); pg.wait_for_timeout(600)
        s = E(SHARE, "#view"); R_.say(not E("() => !!document.querySelector('.mm-hero.mm-split')") and s >= 35, f"scan: swipe down gives the model the screen ({s:.0f} %)"); shot("4_full_model")
    R_.say(E("() => document.documentElement.scrollWidth <= innerWidth"), "scan: no horizontal scroll")
    E("() => { try { localStorage.removeItem('nmsk-us-split'); } catch (e) {} }")


def inj(R_, pg, shots):
    E = pg.evaluate
    def shot(n):
        if shots: pg.screenshot(path=str(shots / f"{R_.tag}_inj_{n}.png"))
    ENT = "() => window.NMSKClinicalTool.entry ? window.NMSKClinicalTool.entry.p.slice() : null"
    E("() => document.querySelector('.mw-tile[data-mode=inj]').click()"); pg.wait_for_timeout(2500)
    pg.locator(".mc-search").fill("biceps brachii"); pg.wait_for_timeout(600)
    tap(pg, ".mc-res button", 3500)
    R_.say(E("() => !!window.NMSKClinicalTool.target"), "inj: a target is picked from the search")
    E("() => [...document.querySelectorAll('.mc-mob button')].find(b => b.textContent.trim() === 'סמן ידנית').click()"); pg.wait_for_timeout(700)
    t = E("() => { const T = NMSKClinicalTool; return T.api.toScreen(T.target.p); }")
    for dx in (14, -14, 6, 0):
        pg.touchscreen.tap(t[0] + dx, t[1]); pg.wait_for_timeout(1800)
        if E(ENT): break
    E0 = E(ENT); R_.say(bool(E0), "inj: the entry is set by a tap on the skin"); shot("1_entry")
    if not E0:
        return
    c = E(CTL, ['[data-q511="depth"]']) if E("() => !!document.querySelector('.q511-qp')") else ["no card"]
    shown = E("() => { const q = document.querySelector('.q511-qp'); if (!q || !q.getClientRects().length) return null; return [...q.querySelectorAll('[data-q511=depth],[data-q511=crossed],[data-q511=risk]')].map(e => e.textContent); }")
    ok = bool(shown) and len(shown) == 3 and "מ\"מ" in shown[0]
    R_.say(ok, f"inj: a compact card with depth, structures crossed and nearest vessel / nerve {(shown or c)}")
    keys = ["left", "up", "down", "right", "inplane", "oop", "save", "library", "undo"]
    # the card may need the sheet scrolled: each button is brought into view, then must be uncovered and >= 44 px
    bad = []
    for k in keys:
        E("(k) => { const e = document.querySelector('[data-q511=' + k + ']'); if (e) e.scrollIntoView({block: 'nearest'}); }", k)
        bad += E(CTL, [f'[data-q511="{k}"]'])
    R_.say(not bad, f"inj: the card's nine buttons reachable and >= 44 px {bad[:3]}")
    small = E("() => [...document.querySelectorAll('.mc-right button, .mc-left button, #mode-bar button')].filter(e => e.getClientRects().length && e.getBoundingClientRect().width > 1).filter(e => e.getBoundingClientRect().height < 43.5).map(e => e.textContent.trim().slice(0, 18) + ' ' + Math.round(e.getBoundingClientRect().height))")
    R_.say(not small, f"inj: every button of the plan sheet and the top bar is >= 44 px high ({len(small)} smaller: {small[:4]})")
    if not ok:
        return
    def press(k): return tap(pg, f'[data-q511="{k}"]', 1200)
    E("() => { document.querySelector('.mc-right').scrollTop = 0; }")
    moved = 0.0
    for k in ("left", "right", "up", "down"):
        a = E(ENT); press(k); moved = math.dist(a, E(ENT))
        if moved > 0.5: break
    R_.say(0.5 < moved < 25, f"inj: a step button moves the entry ({k} {moved:.1f} mm)")
    d = pg.locator('[data-q511="depth"]').inner_text()
    B = E(ENT); press("undo"); pg.wait_for_timeout(800)
    R_.say(math.dist(B, E(ENT) or B) > 0.3, f"inj: undo takes the step back ({math.dist(B, E(ENT) or B):.1f} mm)")
    s = E("() => { const T = NMSKClinicalTool; return T.api.toScreen(T.entry.p); }")
    a = E(ENT); h = E("([x, y]) => (document.elementFromPoint(x, y) || {}).tagName", s)
    drag(pg, s[0], s[1], 0, 26)
    R_.say(h == "CANVAS" and math.dist(a, E(ENT)) > 2, f"inj: one finger drags the entry on the skin ({math.dist(a, E(ENT)):.1f} mm, under the finger {h}; depth was {d})")
    shot("2_card")
    for k, oop in (("inplane", False), ("oop", True)):
        E("(k) => document.querySelector('[data-q511=' + k + ']').scrollIntoView({block: 'nearest'})", k)
        press(k); pg.wait_for_timeout(2500)
        st = E("() => { const s = NMSKUltrasound.needleClip.state(); return {on: s.on, oop: s.oop}; }")
        R_.say(st["on"] and bool(st["oop"]) == oop, f"inj: the path in the scan view, {'out of' if oop else 'in'} plane {st}")
        shot("3_scan_" + k)
        E("() => NMSKUltrasound.needleClip.stop()"); pg.wait_for_timeout(1200)
    E("() => document.querySelector('[data-q511=save]').scrollIntoView({block: 'nearest'})")
    n0 = E("async () => (await NMSKLibrary.items()).length"); press("save"); pg.wait_for_timeout(6000)
    n1 = E("async () => (await NMSKLibrary.items()).length"); R_.say(n1 == n0 + 1, f"inj: save puts the plan in the library ({n0} -> {n1})")
    R_.say(E("() => document.documentElement.scrollWidth <= innerWidth"), "inj: no horizontal scroll")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dirs", nargs="+"); ap.add_argument("--size", action="append"); ap.add_argument("--shots", default=None); ap.add_argument("--flow", default="scan,inj")
    a = ap.parse_args()
    shots = Path(a.shots) if a.shots else None
    if shots: shots.mkdir(parents=True, exist_ok=True)
    total = bad = 0
    with sync_playwright() as pl:
        br = pl.chromium.launch(args=ARGS, executable_path="/opt/pw-browsers/chromium")
        for d in a.dirs:
            d = Path(d).resolve(); srv, port = serve(d)
            sex = "F" if "female" in d.name else "M"
            for size in a.size or ["390x844", "360x640", "844x390"]:
                W, H = map(int, size.split("x"))
                for flow, fn in (("scan", scan), ("inj", inj)):
                    if flow not in a.flow: continue
                    r = R(f"{sex}_{size}"); errs = []
                    cx, pg = load(br, port, W, H, errs)
                    try:
                        fn(r, pg, shots)
                    except Exception as e:
                        r.say(False, f"{flow}: stopped: {str(e).splitlines()[0][:200]}")
                    r.say(not errs, f"{flow}: no page errors {errs[:2]}")
                    cx.close(); total += r.n; bad += r.bad
            srv.kill()
        br.close()
    print(f"cells {total}, failed {bad}")
    print("Q511_PHONE_OK" if not bad else f"Q511_PHONE_FAIL {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
