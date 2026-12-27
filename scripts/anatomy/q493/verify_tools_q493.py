#!/usr/bin/env python3
"""Q493: the clinical tool windows after wave 2, on locally served template-only rebuilt Base pages.

  1  CT / MRI window, phone 390x844 and 360x640: the tool's own header is at most 80 px tall (was 107), every header button is at least
     44x44 and not covered (the layout button lay under the page's folded-box tab), the honesty badge shows its whole text, and the
     picture keeps at least 105 px (360x640: was 84) / 185 px (390x844: was 165)
  2  CT / MRI window, desktop 1400x800: the pictures keep at least 300 px of the window's height (was 232); every control heading is there
  3  injection window, desktop 1400x800, a target chosen: the primary action "suggest entry points" is at least 40 px tall (was 22) and
     "mark by hand" at least 36 (was 23); no name in the distance list is cut (scroll width <= client width)
  4  scan window, desktop, CPU slowed 6x: a picture that took longer than 0.35 s shows the busy line while the next one is computed
     (the line's own counter rises), and it is hidden again when the picture is there

    python3 scripts/anatomy/q493/verify_tools_q493.py PAGE_DIR [PAGE_DIR ...] [--parts 1234]      -> Q493_TOOLS_OK / Q493_TOOLS_FAIL n
"""
import socket, subprocess, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

ARGS = ["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
FAILS = []


def check(msg, ok):
    print(("  OK   " if ok else "  FAIL ") + msg, flush=True)
    if not ok:
        FAILS.append(msg)


IMG = r"""() => { const R = document.getElementById('img-root'), H = R.querySelector('.img-head'), V = R.querySelector('.img-views'), B = R.querySelector('.img-badge');
  const hr = H.getBoundingClientRect(), vr = V.getBoundingClientRect(), br = B.getBoundingClientRect(), bad = [];
  H.querySelectorAll('button').forEach(e => { const r = e.getBoundingClientRect(); if (r.width < 2) return; const h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
    if (r.width < 43.5 || r.height < 43.5 || !(h === e || e.contains(h))) bad.push((e.textContent || '').trim().slice(0, 10) + ' ' + Math.round(r.width) + 'x' + Math.round(r.height) + (h === e || e.contains(h) ? '' : ' under ' + (h && (h.id || h.className)))); });
  const hb = document.elementFromPoint(br.left + br.width / 2, br.top + br.height / 2);
  return {head: Math.round(hr.height), views: Math.round(vr.height), bad, badge: B.textContent, badgeOk: B.scrollWidth <= B.clientWidth + 1 && (hb === B) && br.left >= 0 && br.right <= innerWidth,
          heads: R.querySelectorAll('.img-ctl details.q393-acc').length}; }"""


def page(ctx, port):
    pg = ctx.new_page()
    pg.route("**/*", lambda rq: rq.abort() if "fonts.g" in rq.request.url else rq.continue_())
    pg.goto(f"http://127.0.0.1:{port}/index.html", wait_until="load", timeout=240000)
    pg.wait_for_function("window.NMSKUltrasound && window.NMSKClinicalTool && window.__poseApi && window.__poseApi.ready()", timeout=240000)
    pg.wait_for_timeout(1500)
    pg.evaluate("() => { const c = document.getElementById('mw-close'); if (c && c.offsetParent) c.click(); }"); pg.wait_for_timeout(600)
    return pg


def open_imaging(pg):
    if not pg.evaluate("() => { const b = document.getElementById('t-imaging'); if (b && b.offsetParent) { b.click(); return true; } return false; }"):
        pg.evaluate("() => NMSKImaging.open()")
    pg.wait_for_function("NMSKImaging.state().open && NMSKImaging.views().cut.labels.length > 0", timeout=240000)
    pg.wait_for_timeout(2500); pg.evaluate("() => NMSKImaging.idle()")


def run(d, parts):
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1"], cwd=str(d), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
    tag = d.name
    try:
        with sync_playwright() as pl:
            b = pl.chromium.launch(args=ARGS, executable_path="/opt/pw-browsers/chromium")
            def ctx_of(W, H):
                c = b.new_context(viewport={"width": W, "height": H}, has_touch=W < 900)
                c.add_init_script("try { localStorage.setItem('nmsk.q462.guide', JSON.stringify({hint: false, tour: 'done'})); } catch (e) {}")
                return c
            if "1" in parts:
                for (W, H, vmin) in ((390, 844, 185), (360, 640, 105)):
                    c = ctx_of(W, H); pg = page(c, port); open_imaging(pg); m = pg.evaluate(IMG)
                    check(f"{tag}@{W}x{H} 1: CT / MRI header {m['head']} px (<= 80), header buttons under 44 px or covered: {m['bad']}, badge whole and visible ({m['badgeOk']}: '{m['badge']}'), "
                          f"the picture keeps {m['views']} px (>= {vmin})", m["head"] <= 80 and not m["bad"] and m["badgeOk"] and "not a scan" in m["badge"] and m["views"] >= vmin)
                    c.close()
            if "2" in parts or "3" in parts or "4" in parts:
                c = ctx_of(1400, 800)
                if "2" in parts:
                    pg = page(c, port); open_imaging(pg); m = pg.evaluate(IMG)
                    check(f"{tag}@1400x800 2: the CT / MRI pictures keep {m['views']} px of the window (>= 300), {m['heads']} control headings (>= 6), badge '{m['badge']}' visible ({m['badgeOk']})",
                          m["views"] >= 300 and m["heads"] >= 6 and m["badgeOk"])
                    pg.close()
                if "3" in parts:
                    pg = page(c, port)
                    pg.evaluate("el => el.click()", pg.query_selector('.mw-tile[data-mode="inj"]')); pg.wait_for_timeout(2500)
                    pg.fill("input[placeholder*='חיפוש מבנה']", "rectus fem"); pg.wait_for_timeout(1200)
                    pg.evaluate("() => { const rows = Array.from(document.querySelectorAll('li, [role=option], .row, button, div')).filter(e => e.children.length <= 3 && /^Rectus femoris\\s*ימין$/.test(e.textContent.trim().replace(/\\s+/g, ' '))); if (rows.length) rows[rows.length - 1].click(); return rows.length; }")
                    pg.wait_for_timeout(3000)
                    m = pg.evaluate("""() => { const p = document.querySelector('.mc-right > .mc-primary'), s = Array.from(document.querySelectorAll('.mc-right > .mc-sec.mc-desk')).filter(e => e.offsetParent).pop();
                        const cut = Array.from(document.querySelectorAll('.mc-left .mc-drow .nm')).filter(n => n.scrollWidth > n.clientWidth + 1).map(n => n.firstChild.textContent);
                        return {p: p ? Math.round(p.getBoundingClientRect().height) : 0, s: s ? Math.round(s.getBoundingClientRect().height) : 0, st: s ? s.textContent : '', rows: document.querySelectorAll('.mc-left .mc-drow .nm').length, cut}; }""")
                    check(f"{tag}@1400x800 3: injection plan: the primary action is {m['p']} px tall (>= 40), '{m['st']}' {m['s']} px (>= 36); distance list {m['rows']} rows, names cut: {m['cut']}",
                          m["p"] >= 40 and m["s"] >= 36 and m["rows"] >= 3 and not m["cut"])
                    pg.close()
                if "4" in parts:
                    pg = page(c, port); U = "window.NMSKUltrasound"
                    pg.evaluate(f"() => {U}.ready()"); pg.evaluate("() => document.getElementById('t-ultrasound').click()"); pg.wait_for_timeout(1500); pg.evaluate(f"() => {U}.idle()")
                    has = pg.evaluate(f"() => typeof {U}.busyLine === 'function'")
                    cdp = c.new_cdp_session(pg); cdp.send("Emulation.setCPUThrottlingRate", {"rate": 6})
                    seen = []; ms = []
                    for depth in (8, 5, 9):
                        pg.evaluate(f"() => {{ {U}.set({{depth: {depth}}}); }}"); pg.wait_for_timeout(300); pg.evaluate(f"() => {U}.idle()")
                        ms.append(pg.evaluate(f"() => {{ const f = {U}.frames()[{U}.state().sel]; return f ? Math.round(f.ms) : -1; }}"))
                        seen.append(pg.evaluate(f"() => {U}.busyLine ? {U}.busyLine().shown : -1"))
                    cdp.send("Emulation.setCPUThrottlingRate", {"rate": 1}); pg.wait_for_timeout(400)
                    on = pg.evaluate(f"() => {U}.busyLine ? {U}.busyLine().on : null")
                    slow = sum(1 for x in ms[:-1] if x > 350)
                    check(f"{tag}@1400x800 4: CPU slowed 6x, three pictures took {ms} ms; the busy line was shown {seen} times in all (counter; the tool has one: {has}) -- at least once after a picture slower than 0.35 s ({slow} such), "
                          f"and it is hidden when the picture is there ({on is False})", bool(has) and (slow == 0 or seen[-1] >= 1) and slow >= 1 and on is False)
                    pg.close()
                c.close()
            b.close()
    finally:
        srv.terminate()


if __name__ == "__main__":
    a = sys.argv[1:]; parts = "1234"
    if "--parts" in a:
        i = a.index("--parts"); parts = a[i + 1]; a = a[:i] + a[i + 2:]
    for d in a:
        print(f"=== {d} ===", flush=True); run(Path(d), parts)
    print("Q493_TOOLS_OK" if not FAILS else f"Q493_TOOLS_FAIL {len(FAILS)}")
    sys.exit(1 if FAILS else 0)
