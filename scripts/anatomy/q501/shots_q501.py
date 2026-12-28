#!/usr/bin/env python3
"""Q501: screenshot the Learn panel's computed moment-arm card (knee rows) for rectus femoris, sartorius, gracilis on a page dir;
also prints the knee rows the card holds (window.learnCtl.moments()).  python3 shots_q501.py DIR TAG OUTDIR [--size WxH]"""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q283"))
import verify_q283 as V  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

d, tag, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
w, h = (int(x) for x in (sys.argv[5] if len(sys.argv) > 5 else "1400x900").split("x"))
phone = w < 700
srv, port = V.serve(d)
res = {}
try:
    with sync_playwright() as pl:
        b = pl.chromium.launch(args=V.LAUNCH_ARGS, executable_path="/opt/pw-browsers/chromium")
        ctx = b.new_context(viewport={"width": w, "height": h}, has_touch=phone, is_mobile=phone, device_scale_factor=1)
        pg = ctx.new_page(); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("**/*", V.route)
        pg.goto(f"http://127.0.0.1:{port}/{V.html_of(d)}", wait_until="load", timeout=90000)
        V.ready(pg)
        pg.wait_for_function("window.learnCtl.moments().loaded", timeout=60000)
        ev = pg.evaluate
        ev("() => { const t = document.getElementById('nmsk-tour'); if (t && !t.hidden) { const x = t.querySelector('.nt-x, .nt-skip'); if (x) x.click(); } }")
        pg.wait_for_timeout(500)
        for mus, q in (("rectus_femoris", "rectus femoris"), ("sartorius", "sartorius"), ("gracilis", "gracilis")):
            # the user's path: Search -> the structure's row -> its card -> Learn
            if not pg.is_visible("#search"):
                ev("() => { const e = [...document.querySelectorAll('button')].find(b => b.getClientRects().length && /^search$/i.test(b.innerText.trim())); if (e) e.click(); }")
                pg.wait_for_timeout(700)
            pg.fill("#search", q); pg.wait_for_timeout(900)
            ev("""(m) => { const rows = [...document.querySelectorAll('.ss-lrow')].filter(e => e.getClientRects().length);
                const id = e => { const x = e.querySelector('[data-id]'); return x ? x.getAttribute('data-id') : ''; };
                const r = rows.find(e => id(e) === m + '_r') || rows.find(e => id(e).indexOf(m) === 0) || rows[0];
                const t = r && [...r.querySelectorAll('button')].find(b => !/ss-mk|ss-q4b/.test(b.className)); if (t) t.click(); }""", mus)
            pg.wait_for_timeout(1500)
            res[mus + "_selected"] = ev("() => NMSKClinicalTool.api.selectedId()")
            if not ev("() => learnCtl.state().open"):
                ev("() => { const b = document.getElementById('t-learn'); if (b && !b.hidden) b.click(); }"); pg.wait_for_timeout(1200)
            if res[mus + "_selected"] and not str(res[mus + "_selected"]).endswith("_r"):
                ev("(m) => learnCtl.pickMuscle(m, 'r')", mus); pg.wait_for_timeout(600)
            res[mus + "_learn_open"] = ev("() => learnCtl.state().open")
            if pg.is_visible("#search"):         # fold the search box away so it does not cover the card
                ev("() => { const e = [...document.querySelectorAll('button')].find(b => b.getClientRects().length && /^search$/i.test(b.innerText.trim())); if (e) e.click(); }")
                pg.wait_for_timeout(700)
            card = ev("() => window.learnCtl.moments().card")
            res[mus] = {c["id"]: c["j"].get("knee_r") for c in card}
            ev("() => { const e = document.getElementById('ln-ma-wrap'); if (e) e.scrollIntoView({block:'start'}); }")
            pg.wait_for_timeout(300)
            el = pg.query_selector("#ln-ma-wrap")
            bb = el.bounding_box() if el else None
            vis = bool(bb and bb["width"] > 0 and bb["height"] > 0)
            pg.screenshot(path=str(out / f"{tag}_{mus}_{w}.png"))
            if vis:
                el.screenshot(path=str(out / f"{tag}_{mus}_{w}_card.png"))
            txt = ev("() => (document.getElementById('ln-ma')||{}).textContent || ''")
            res[mus + "_text_has_q501"] = "Q501" in txt
            res[mus + "_card_visible"] = vis
        res["page_errors"] = errs[:3]
        b.close()
finally:
    srv.terminate()
print(json.dumps(res))
