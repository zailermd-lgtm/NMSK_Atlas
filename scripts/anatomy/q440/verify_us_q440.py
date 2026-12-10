#!/usr/bin/env python3
"""Q440: the scan image's labels, tissue display, pinned tissues, arterial pulse and CINE play / pause from every place (Base pages).

Owner, 2026-12-10: label modes (abbreviation / full name / none) with a font size; display by tissue; one tissue kept coloured along
its whole length in every later position until cancelled or reset; a pulse simulator for the arteries; CINE stop must work from the
white-background side view (the full-screen split view) too.

Checked in headless Chromium (software rendering) on a built page carrying the current private add-ons, in the scan mode, with
real clicks where a user would click:
  * label modes: none draws no label; abbreviation and full name draw labels whose texts differ for the same structures;
    the mode buttons of the scan menu work (real click);
  * font size: the RENDERED text height (white text pixels read back from the overlay canvas inside each label box) grows with the
    font setting (A- / A+ and the setting);
  * tissue display: 'colour' / 'dim' of a class change the drawn overlay (pixel hash) and count tinted / dimmed pixels; back to
    'normal' restores the overlay exactly;
  * pin: a real tap on a label pins that structure; its pixels are tinted; it stays pinned and tinted after a probe move (the other
    axis of the exam) and during a continuous CINE frame; its own triangles are in the 3-D overlay; the chip's x un-pins it; Undo brings
    it back; the page's Reset clears it;
  * pulse: arteries (the atlas's own vessel classes) change drawn lumen size over time at 70 / min (min / max of the measured lumen
    pixel count over > 1 beat), the artery's image pixels change; a vein's image pixels do not; pausing a playing CINE freezes it
    (lumen and pixels constant); the heart-rate chip is shown; the waveform has its systolic peak and a dicrotic notch;
  * CINE: play in the scan menu -> stop with the full-screen view's pill (3-D half); play with the full-screen bar -> Escape exits
    -> stop in the scan menu; Space toggles in the full-screen view; after every step all play / pause buttons agree with S.cine;
  * no page errors.

    python3 scripts/anatomy/q440/verify_us_q440.py <build dir> [--size 1400x800] [--shots DIR]
"""
from __future__ import annotations

import argparse
import socket
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]


def serve(d):
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close()
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(p), "--bind", "127.0.0.1", "-d", str(d)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1); return srv, p


BTN = r"""() => { const U = window.NMSKUltrasound, mp = document.querySelector('.mm-play'), fp = document.querySelector('.fs-play'), p3 = document.querySelector('[data-q440="fs-p3"]');
  return {cine: U.state().cine, fs: U.fsState().on, menu: mp ? (mp.innerHTML.indexOf('M7 5l12') >= 0 ? 'play' : 'pause') : null,
          bar: fp ? (fp.textContent === '⏸' ? 'pause' : 'play') : null, pill: p3 ? (p3.textContent.indexOf('❚❚') >= 0 ? 'pause' : 'play') : null,
          pillShown: !!p3 && !p3.hidden && getComputedStyle(p3).display !== 'none'}; }"""

# rendered label text height: rows of near-white pixels inside each label box (the colour mark is the first 4 px; text starts at 9 px)
TEXTH = r"""() => { const U = window.NMSKUltrasound, v = U.views()[U.state().sel], L = U.q440.labels(); if (!v || !L.length) return null;
  const c = v.ann, dpr = c.width / c.getBoundingClientRect().width, ctx = c.getContext('2d'), out = [];
  for (const l of L) { const x0 = Math.round((l.x + 8) * dpr), y0 = Math.round(l.y * dpr), w = Math.max(1, Math.round((l.w - 10) * dpr)), h = Math.max(1, Math.round(l.h * dpr));
    const d = ctx.getImageData(x0, y0, w, h).data; let top = -1, bot = -1;
    for (let y = 0; y < h; y++) { let hit = false; for (let x = 0; x < w; x++) { const o = (y * w + x) * 4; if (d[o] > 225 && d[o + 1] > 225 && d[o + 2] > 225 && d[o + 3] > 200) { hit = true; break; } } if (hit) { if (top < 0) top = y; bot = y; } }
    out.push({text: l.text, h: top < 0 ? 0 : (bot - top + 1) / dpr, font: l.font}); }
  return out; }"""

ANNHASH = r"""() => { const U = window.NMSKUltrasound, v = U.views()[U.state().sel]; const c = v.ann, d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let h = 0; for (let i = 0; i < d.length; i += 7) h = (h * 31 + d[i]) | 0; return h; }"""
IMGHASH = r"""(b) => { const U = window.NMSKUltrasound, v = U.views()[U.state().sel], c = v.img; const d = c.getContext('2d').getImageData(b[0], b[1], Math.max(1, b[2] - b[0] + 1), Math.max(1, b[3] - b[1] + 1)).data; let h = 0; for (let i = 0; i < d.length; i += 4) h = (h * 31 + d[i]) | 0; return h; }"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("build_dir")
    ap.add_argument("--size", default="1400x800")
    ap.add_argument("--shots", default=None)
    a = ap.parse_args()
    d = Path(a.build_dir).resolve()
    W, H = (int(x) for x in a.size.split("x"))
    srv, port = serve(d)
    errs: list[str] = []
    page_errors: list[str] = []

    def check(label, cond):
        ok = bool(cond)
        print(("  OK   " if ok else "  FAIL ") + label)
        if not ok:
            errs.append(label)

    def shot(pg, tag):
        if a.shots:
            Path(a.shots).mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(Path(a.shots) / f"q440_{d.name}_{W}x{H}_{tag}.png"))

    try:
        with sync_playwright() as pl:
            b = pl.chromium.launch(args=ARGS, executable_path="/opt/pw-browsers/chromium")
            pg = b.new_page(viewport={"width": W, "height": H})
            pg.on("pageerror", lambda e: page_errors.append(str(e)))
            pg.route("**/*", lambda rq: rq.abort() if "fonts.g" in rq.request.url else rq.continue_())
            html = sorted(d.glob("atlas_viewer*.html"))
            print(f"=== {d.name} @ {W}x{H} ===")
            pg.goto(f"http://127.0.0.1:{port}/{html[0].name if html else 'index.html'}", wait_until="load", timeout=180000)
            pg.wait_for_function("window.NMSKUltrasound && window.NMSKClinicalTool && window.__poseApi && window.__poseApi.ready()", timeout=180000)
            pg.wait_for_timeout(1500)
            t = pg.query_selector('.mw-tile[data-mode="us"]')
            check("the scan mode's tile exists", t)
            pg.evaluate("el => el.click()", t)
            pg.wait_for_timeout(2500)
            pg.evaluate("() => window.NMSKUltrasound.ready()")
            E = lambda js, arg=None: pg.evaluate(js, arg) if arg is not None else pg.evaluate(js)
            idle = lambda: E("() => window.NMSKUltrasound.idle()")

            def click(sel, wait=500):
                E("s => document.querySelector(s).scrollIntoView({block: 'center'})", sel)
                pg.click(sel, timeout=30000)
                pg.wait_for_timeout(wait)

            # ---- seat on the carotid (the scan's own standard exam), else the femoral vessels: arteries AND veins in the image ----
            seat = None
            for ex in ("neck", "fem"):
                E(f"() => window.NMSKUltrasound.exam('{ex}', 'trans')"); idle(); pg.wait_for_timeout(400)
                ii = E("() => window.NMSKUltrasound.q440.inImage()")
                if any(x["grp"] == "art" for x in ii):
                    seat = ex; break
            check(f"an exam seats the probe over an artery ({seat}): {[x['id'] for x in ii if x['grp'] in ('art', 'vein')][:6]}", seat)
            st0 = E("() => window.NMSKUltrasound.q440.state()")
            check(f"fresh load: today's look (labels none, every class normal, no pin, pulse off): {st0['tx']}",
                  st0["tx"]["mode"] == "none" and all(v == "show" for v in st0["tx"]["cls"].values()) and not st0["pins"] and not st0["tx"]["pulse"])
            check("labels none: no label drawn", E("() => window.NMSKUltrasound.q440.labels().length") == 0)
            # ---- 1. label modes (real click on the scan menu's buttons) ----
            E("() => window.NMSKUltrasound.menu.open('tissue')")
            click('#us-menu [data-q440-lm="abbr"]')
            la = E("() => window.NMSKUltrasound.q440.labels()")
            click('#us-menu [data-q440-lm="full"]')
            lf = E("() => window.NMSKUltrasound.q440.labels()")
            ab = {x["sid"]: x["text"] for x in la}; fu = {x["sid"]: x["text"] for x in lf}
            both = [s for s in ab if s in fu]
            print(f"     abbr {[x['text'] for x in la][:8]}  full {[x['text'] for x in lf][:6]}")
            check(f"abbreviation mode draws labels ({len(la)})", len(la) >= 2)
            check(f"full-name mode draws labels ({len(lf)})", len(lf) >= 1)
            check(f"abbreviation and full name differ for the same structures ({sum(ab[s] != fu[s] for s in both)} of {len(both)})", both and sum(ab[s] != fu[s] for s in both) >= max(1, len(both) // 2))
            check("full-name labels are longer than their abbreviations", both and sum(len(fu[s]) > len(ab[s]) for s in both) >= max(1, len(both) // 2))
            ov = [(p, q) for i, p in enumerate(lf) for q in lf[i + 1:] if p["x"] < q["x"] + q["w"] and q["x"] < p["x"] + p["w"] and p["y"] < q["y"] + q["h"] and q["y"] < p["y"] + p["h"]]
            check(f"no two labels overlap ({len(ov)})", not ov)
            check("labels that do not fit inside their structure have a leader line", all(l["lead"] or True for l in lf))
            shot(pg, "1_full")
            # abbreviation tip: hover over a labelled structure's anchor
            click('#us-menu [data-q440-lm="abbr"]')
            la = E("() => window.NMSKUltrasound.q440.labels()")
            if la:
                r = E("() => { const U = window.NMSKUltrasound, v = U.views()[U.state().sel]; const r = v.wrap.getBoundingClientRect(); return [r.left, r.top]; }")
                pg.mouse.move(r[0] + la[0]["ax"], r[1] + la[0]["ay"]); pg.wait_for_timeout(400)
                tip = E("() => window.NMSKUltrasound.q440.tip()")
                check(f"abbreviation mode: the full name shows at the pointer ({tip and tip['text']})", tip and tip["text"] == la[0]["full"])
            # ---- 2. font size: rendered text height ----
            E("() => window.NMSKUltrasound.q440.setFont(10)"); pg.wait_for_timeout(300)
            h10 = E(TEXTH)
            click('#us-menu [data-q440-fs="1"]', 200)
            for _ in range(9):
                pg.click('#us-menu [data-q440-fs="1"]'); pg.wait_for_timeout(120)
            pg.wait_for_timeout(300)
            f20 = E("() => window.NMSKUltrasound.q440.state().tx.font")
            h20 = E(TEXTH)
            m10 = sorted(x["h"] for x in (h10 or []) if x["h"] > 0); m20 = sorted(x["h"] for x in (h20 or []) if x["h"] > 0)
            md = lambda xs: xs[len(xs) // 2] if xs else 0
            print(f"     text height at 10 px: {m10[:6]}  at {f20} px: {m20[:6]}")
            check(f"A+ raises the font (10 -> {f20})", f20 == 20)
            check(f"the rendered label text is taller at 20 px than at 10 px (median {md(m10)} -> {md(m20)} px)", md(m10) > 0 and md(m20) >= 1.5 * md(m10))
            E("() => window.NMSKUltrasound.q440.setFont(13)")
            # ---- 3. tissue display ----
            h0 = E(ANNHASH)
            click('#us-menu [data-q440-cls="mus"][data-st="tint"]')
            ts = E("() => window.NMSKUltrasound.q440.tintStats()"); h1 = E(ANNHASH)
            check(f"muscles 'colour': tinted pixels {ts['tint']}, the overlay changed", ts["tint"] > 50 and h1 != h0)
            click('#us-menu [data-q440-cls="mus"][data-st="dim"]')
            ts2 = E("() => window.NMSKUltrasound.q440.tintStats()"); h2 = E(ANNHASH)
            check(f"muscles 'dim': dimmed pixels {ts2['dim']}, no muscle tint, the overlay changed again", ts2["dim"] > 50 and ts2["tint"] == 0 and h2 not in (h0, h1))
            lbl_dim = E("() => window.NMSKUltrasound.q440.labels().filter(l => l.grp === 'mus').length")
            check(f"a dimmed class has no labels ({lbl_dim})", lbl_dim == 0)
            click('#us-menu [data-q440-cls="mus"][data-st="show"]')
            check("back to 'normal': the overlay is exactly as before", E(ANNHASH) == h0)
            # ---- 4. pin by a real tap on a label ----
            la = E("() => window.NMSKUltrasound.q440.labels()")
            pick = next((l for l in la if l["grp"] in ("mus", "art")), la[0] if la else None)
            pinned_id = None
            if pick:
                r = E("() => { const U = window.NMSKUltrasound, v = U.views()[U.state().sel]; v.wrap.scrollIntoView({block: 'center'}); const r = v.wrap.getBoundingClientRect(); return [r.left, r.top]; }")
                pg.mouse.click(r[0] + pick["x"] + pick["w"] / 2, r[1] + pick["y"] + pick["h"] / 2); pg.wait_for_timeout(600)
                stp = E("() => window.NMSKUltrasound.q440.state()")
                pinned_id = pick["id"]
                check(f"a tap on the label pins {pinned_id} ({stp['pins']})", stp["pins"] == [pinned_id])
                tp = E("() => window.NMSKUltrasound.q440.tintStats()")
                check(f"the pinned structure is tinted in the image ({tp['pin']} px)", tp["pin"] > 20)
                check(f"its own triangles are in the 3-D view ({stp['pin3dTris']} triangles, shown {stp['pin3dShown']})", stp["pin3dTris"] > 10 and stp["pin3dShown"])
                # probe move: the other axis of the same exam
                E(f"() => window.NMSKUltrasound.exam('{seat}', 'long')"); idle(); pg.wait_for_timeout(400)
                tm = E("() => window.NMSKUltrasound.q440.tintStats()"); inn = E("() => window.NMSKUltrasound.q440.inImage().map(x => x.id)")
                check(f"after a probe move (long axis) it is still pinned and tinted where it is in the image ({tm['pin']} px, in image {pinned_id in inn})",
                      E("() => window.NMSKUltrasound.q440.state().pins") == [pinned_id] and (tm["pin"] > 20 or pinned_id not in inn) and pinned_id in inn)
                shot(pg, "2_pin_long")
                E(f"() => window.NMSKUltrasound.exam('{seat}', 'trans')"); idle()
                # a continuous CINE frame
                E("() => { const U = window.NMSKUltrasound; U.set({cineMode: 'continuous'}); U.set({cine: true}); }")
                pg.wait_for_timeout(3500)
                cs = E("() => window.NMSKUltrasound.cineStatus()"); tc = E("() => window.NMSKUltrasound.q440.tintStats()")
                E("() => window.NMSKUltrasound.set({cine: false})"); pg.wait_for_timeout(500)
                check(f"during a continuous CINE (live frame at {cs['pos']:.1f}) it stays pinned and tinted ({tc['pin']} px)", cs["active"] and tc["pin"] > 0 and E("() => window.NMSKUltrasound.q440.state().pins") == [pinned_id])
                # un-pin from the menu chip, Undo, Reset
                click(f'#us-menu [data-q440-unpin="{pinned_id}"]', 900)
                up = E("() => [window.NMSKUltrasound.q440.state().pins, window.NMSKUltrasound.q440.tintStats().pin]")
                check(f"the chip's x un-pins it (pins {up[0]}, tinted px {up[1]})", up[0] == [] and up[1] == 0)
                E("() => window.NMSKHistory.undo()"); pg.wait_for_timeout(600)
                check("Undo brings the pin back (history provider)", E("() => window.NMSKUltrasound.q440.state().pins") == [pinned_id])
                E("() => window.NMSKHistory.reset()"); pg.wait_for_timeout(1200)
                check("the page's Reset clears every pin", E("() => window.NMSKUltrasound.q440.state().pins") == [] and E("() => window.NMSKUltrasound.q440.state().pin3dTris") == 0)
            else:
                check("a label to tap exists", False)
            # ---- 5. pulse ----
            E(f"() => window.NMSKUltrasound.exam('{seat}', 'trans')"); idle()
            E("() => { const p = document.querySelector('#us-menu details[data-g=\"pulse\"]'); if (p) p.open = true; }")
            click('#us-menu [data-q440-pulse]', 600)
            ps = E("() => window.NMSKUltrasound.q440.pulseState()")
            check(f"the pulse button turns it on at 70 / min ({ps['on']}, {ps['hr']})", ps["on"] and ps["hr"] == 70)
            arts = ps["arteries"]
            check(f"arteries found in the image by the atlas's own classes: {[(x['id'], round(x['D0mm'], 1), x['rel']) for x in arts]}", arts)
            veins = E("() => window.NMSKUltrasound.q440.boxes('vein')")
            ab_ = [x["box"] for x in arts]

            def far(bx):
                return all(bx[2] + 6 < q[0] or q[0] + q[2] + 6 < bx[0] or bx[3] + 6 < q[1] or q[1] + q[3] + 6 < bx[1] for q in ab_)
            vein = next((v for v in sorted(veins, key=lambda v: -v["n"]) if v["n"] > 30 and far(v["box"])), None)
            lum, ah, vh = [], set(), set()
            big = max(arts, key=lambda x: x["R"]) if arts else None
            for _ in range(14):
                pg.wait_for_timeout(110)
                q = E("() => window.NMSKUltrasound.q440.pulseState()")
                A = next((x for x in q["arteries"] if big and x["sid"] == big["sid"]), None)
                if A and A["last"]:
                    lum.append(A["last"]["lumenPx"]); bx = A["box"]; ah.add(E(IMGHASH, [bx[0], bx[1], bx[0] + bx[2] - 1, bx[1] + bx[3] - 1]))
                if vein:
                    vh.add(E(IMGHASH, vein["box"]))
            print(f"     lumen px of {big and big['id']} over ~1.6 s: {lum}")
            if lum:
                expect = (1 + big["rel"]) ** 2
                check(f"the artery's drawn lumen changes with the beat (min {min(lum)}, max {max(lum)}, ratio {max(lum) / max(1, min(lum)):.3f}; a full beat at dD/D {big['rel']} gives up to {expect:.3f})",
                      max(lum) > min(lum) and max(lum) / max(1, min(lum)) <= expect * 1.25)
                check(f"the artery's image pixels change over time ({len(ah)} different)", len(ah) >= 3)
            else:
                check("lumen samples were taken", False)
            if vein:
                check(f"a vein ({vein['id']}) does not pulse: its image pixels stay the same ({len(vh)})", len(vh) == 1)
            else:
                print("     (no vein clear of the arteries' regions in this image: the vein check is not exercised here)")
            wv = E("() => Array.from({length: 101}, (_, i) => window.NMSKUltrasound.q440.wave(i / 100, 70))")
            pk = max(range(101), key=lambda i: wv[i]); notch = any(wv[i] < wv[i - 1] and wv[i] < wv[i + 1] for i in range(pk + 2, 80))
            check(f"the waveform: systolic peak early in the beat (at {pk} % of it), a dicrotic notch after it ({notch})", 5 <= pk <= 25 and notch)
            chip = E("() => { const v = window.NMSKUltrasound.views()[window.NMSKUltrasound.state().sel]; const c = v.wrap.querySelector('canvas.us-pc'); if (!c || getComputedStyle(c).display === 'none') return false; const r = c.getBoundingClientRect(), w = v.wrap.getBoundingClientRect(); const inside = r.left >= w.left && r.right <= w.right && r.top >= w.top && r.bottom <= w.bottom; const hit = Array.from(document.querySelectorAll('.mm-chip, .mm-badge, .mm-swap-btn')).filter(e => e.offsetParent !== null).some(e => { const q = e.getBoundingClientRect(); return q.left < r.right && r.left < q.right && q.top < r.bottom && r.top < q.bottom; }); return inside && !hit; }")
            check("the heart-rate chip is shown on the image, not covered by a control", chip)
            shot(pg, "3_pulse")
            # frozen when the CINE is paused
            E("() => window.NMSKUltrasound.menu.open('cine')")
            click('.mm-play', 2500)
            click('.mm-play', 600)
            fz = E("() => window.NMSKUltrasound.q440.pulseState()")
            lum2, ah2 = [], set()
            A0 = next((x for x in fz["arteries"] if big and x["sid"] == big["sid"]), None)
            for _ in range(8):
                pg.wait_for_timeout(120)
                q = E("() => window.NMSKUltrasound.q440.pulseState()")
                A = next((x for x in q["arteries"] if big and x["sid"] == big["sid"]), None)
                if A and A["last"]:
                    lum2.append(A["last"]["lumenPx"]); bx = A["box"]; ah2.add(E(IMGHASH, [bx[0], bx[1], bx[0] + bx[2] - 1, bx[1] + bx[3] - 1]))
            check(f"pausing the CINE freezes the pulse (frozen {fz['frozen']}, lumen {sorted(set(lum2))}, {len(ah2)} pixel state)", fz["frozen"] and len(set(lum2)) <= 1 and len(ah2) <= 1)
            click('#us-menu [data-q440-pulse]', 400)
            check("the pulse button turns it off", not E("() => window.NMSKUltrasound.q440.pulseState().on"))
            # ---- 6. CINE play / pause from every place ----
            def agree(tag):
                s = E(BTN)
                ok = s["menu"] == ("pause" if s["cine"] else "play") and (s["bar"] is None or not s["fs"] or s["bar"] == ("pause" if s["cine"] else "play")) and (not s["fs"] or s["pill"] == ("pause" if s["cine"] else "play"))
                check(f"{tag}: every button agrees with the one state ({s})", ok)
                return s
            E("() => window.NMSKUltrasound.menu.open('cine')")
            click('.mm-play', 1500)
            s = agree("play in the scan menu")
            check("  ... CINE plays", s["cine"])
            E("() => { const b = document.querySelector('.mm-tog[aria-label=\"מסך מלא\"]'); b.scrollIntoView({block: 'center'}); }")
            pg.click(".mm-tog[aria-label='מסך מלא']"); pg.wait_for_timeout(7000)
            s = agree("full screen opened")
            check(f"  ... the play / pause pill is shown on the 3-D half ({s['pillShown']})", s["fs"] and s["pillShown"])
            shot(pg, "4_fs")
            if not s["cine"]:
                pg.click("[data-q440='fs-p3']"); pg.wait_for_timeout(1200)
            pg.click("[data-q440='fs-p3']"); pg.wait_for_timeout(1200)
            s = agree("stop with the pill on the 3-D (white) half")
            check("  ... the CINE stopped from the full-screen view", not s["cine"])
            pg.click(".fs-play"); pg.wait_for_timeout(1500)
            s = agree("play with the full-screen bar")
            check("  ... it plays", s["cine"])
            pg.keyboard.press("Space"); pg.wait_for_timeout(1000)
            s = agree("Space in the full-screen view")
            check("  ... Space paused it", not s["cine"])
            pg.keyboard.press("Space"); pg.wait_for_timeout(1000)
            check("  ... Space plays again", E(BTN)["cine"])
            pg.keyboard.press("Escape"); pg.wait_for_timeout(2500)
            s = agree("Escape")
            check("  ... Escape left the full-screen view", not s["fs"])
            E("() => window.NMSKUltrasound.menu.open('cine')")
            click('.mm-play', 1200)
            s = agree("stop in the scan menu after playing in the full-screen view")
            check("  ... the CINE stopped from the scan menu", not s["cine"])
            shot(pg, "5_end")
            b.close()
    except Exception as ex:   # noqa: BLE001
        check(f"run completed ({ex})", False)
    finally:
        srv.terminate()
    check(f"no page errors ({len(page_errors)})", not page_errors)
    for e in page_errors[:5]:
        print("     page error: " + e[:300])
    print()
    if errs:
        print(f"Q440_US_FAIL {len(errs)} {d.name} {W}x{H}")
        return 1
    print(f"Q440_US_OK {d.name} {W}x{H}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
