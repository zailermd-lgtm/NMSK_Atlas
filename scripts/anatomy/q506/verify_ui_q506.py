#!/usr/bin/env python3
"""Q506 UI: (a) desktop Search -- the result list does not move when the count / group chips appear; (b) Compare is part of saved sets,
export / import and the share link, and is restored; (c) the name card, Selected and Labels boxes scale on big screens.

    flock <lock> python3 scripts/anatomy/q506/verify_ui_q506.py <viewer dir> [<viewer dir> ...]
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q321"))
import verify_quickcard_q321 as Q          # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

BAD: list[str] = []
CMP = "() => { const c = NMSKSelectCtl.compare(); return c && [c.a.slice().sort(), c.b.slice().sort()]; }"


def say(ok, msg):
    print(("  OK   " if ok else "  FAIL ") + msg, flush=True)
    if not ok:
        BAD.append(msg)


def open_page(pl, d, w, h):
    srv, port = Q.V.serve(d)
    b = pl.chromium.launch(args=Q.V.ARGS, executable_path="/opt/pw-browsers/chromium")
    pg = b.new_context(viewport={"width": w, "height": h}).new_page()
    errs: list[str] = []
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.route("**/*", Q.V.route)
    url = f"http://127.0.0.1:{port}/{sorted(d.glob('atlas_viewer*.html'))[0].name}"
    return srv, b, pg, errs, url


def ready(pg, url):
    pg.goto(url, wait_until="load", timeout=240000)
    pg.wait_for_function("window.NMSKSelectCtl && window.NMSKShowAll", timeout=240000)
    try:
        pg.wait_for_selector('.mw-tile[data-mode="anat"]', timeout=30000)
        pg.evaluate("() => document.querySelector('.mw-tile[data-mode=\"anat\"]').click()"); pg.wait_for_timeout(2000)
    except Exception:  # noqa: BLE001
        pass
    Q.wait_ready(pg)


def run(pl, d: Path):
    who = "F" if "female" in d.name else "M"
    for w, h in ((1400, 800), (1920, 1080)):
        srv, b, pg, errs, url = open_page(pl, d, w, h)
        try:
            ready(pg, url)
            pg.locator("#qg-mark").click(); pg.wait_for_timeout(900)
            top = "() => Math.round(document.getElementById('list').getBoundingClientRect().top)"
            for term in ("biceps", "hamstrings"):
                pg.locator("#search").fill(""); pg.wait_for_timeout(700)
                y0 = pg.evaluate(top)
                pg.locator("#search").fill(term); pg.wait_for_timeout(1200)
                y1 = pg.evaluate(top)
                say(abs(y1 - y0) <= 2, f"[{who} {w}x{h}] a '{term}': list top {y0} -> {y1} px")
                vis = pg.evaluate("""() => { const b = document.getElementById('q8-all'); b.scrollIntoView({block: 'nearest'}); const r = b.getBoundingClientRect();
                  const e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return r.height > 0 && r.bottom <= innerHeight && (e === b || b.contains(e)); }""")
                say(vis, f"[{who} {w}x{h}] a '{term}': 'Select all' is on screen and pressable")
            say(not errs, f"[{who} {w}x{h}] no page errors ({errs[:2]})")
        finally:
            b.close(); srv.terminate()
    srv, b, pg, errs, url = open_page(pl, d, 1400, 800)
    try:
        ready(pg, url)
        ev = pg.evaluate
        ev("() => { try { localStorage.clear(); } catch (e) {} }")
        ev("() => NMSKSelectCtl.pairDo('compare', ['biceps_brachii_r'], ['sciatic_n_r', 'femur_r'])")
        want = ev(CMP)
        say(want == [["biceps_brachii_r"], ["femur_r", "sciatic_n_r"]], f"[{who}] b compare made {want}")
        link = ev("() => NMSKSelectCtl.link()")
        ev("() => { const n = document.getElementById('sel-name'); n.value = 'cmp506'; document.getElementById('sel-save').click(); }")
        ev("() => document.getElementById('sel-export').click()")
        text = ev("() => document.getElementById('sel-io').value")
        clear = "() => NMSKSelectCtl.pairDo('replace', [], ['femur_l'])"
        ev(clear); say(ev(CMP) is None, f"[{who}] b a replaced selection ends the comparison")
        ev("() => { const s = document.getElementById('sel-sets'); s.value = 'cmp506'; document.getElementById('sel-load').click(); }")
        say(ev(CMP) == want, f"[{who}] b the saved set restores the comparison ({ev(CMP)})")
        ev(clear)
        ev("() => { const s = document.getElementById('sel-sets'); s.value = 'cmp506'; document.getElementById('sel-del').click(); }")
        ev("(t) => { document.getElementById('sel-io').value = t; document.getElementById('sel-import').click(); const s = document.getElementById('sel-sets'); s.value = 'cmp506'; document.getElementById('sel-load').click(); }", text)
        say(ev(CMP) == want, f"[{who}] b export + import restores it ({ev(CMP)})")
        ev(clear)
        ev("(t) => { document.getElementById('sel-io').value = t; document.getElementById('sel-import').click(); }", link)
        say(ev(CMP) == want, f"[{who}] b pasting the link restores it ({ev(CMP)}; {link[-90:]})")
        pg2 = b.new_context(viewport={"width": 1400, "height": 800}).new_page(); pg2.route("**/*", Q.V.route)
        ready(pg2, url + "#" + link.split("#", 1)[1])
        pg2.wait_for_timeout(800)
        say(pg2.evaluate(CMP) == want, f"[{who}] b opening the link in a new browser restores it ({pg2.evaluate(CMP)})")
        say(not errs, f"[{who}] b no page errors ({errs[:2]})")
    finally:
        b.close(); srv.terminate()


ZOOM = """() => { const eff = e => { let z = 1; for (let x = e; x; x = x.parentElement) z *= parseFloat(getComputedStyle(x).zoom) || 1; return z * parseFloat(getComputedStyle(e).fontSize); };
  return ['.qc', '#ss-panel', '#lab-panel'].map(s => { const b = Array.from(document.querySelectorAll(s + ' button')).filter(e => e.getClientRects().length); return b.length ? +Math.min(...b.map(eff)).toFixed(1) : 0; }); }"""


def big(pl, d: Path):
    who = "F" if "female" in d.name else "M"
    got = {}
    for w, h in ((1400, 800), (2560, 1440)):
        srv, b, pg, errs, url = open_page(pl, d, w, h)
        try:
            ready(pg, url)
            pg.locator("#qg-mark").click(); pg.wait_for_timeout(600)
            pg.locator("#search").fill("biceps"); pg.wait_for_timeout(1000)
            pg.evaluate("() => NMSKSelectCtl.pairDo('start', [], ['biceps_brachii_r'])")
            pg.locator("#list .item").first.click(); pg.wait_for_timeout(900)
            pg.locator("#qg-labels").click(); pg.wait_for_timeout(900)
            got[w] = pg.evaluate(ZOOM)
        finally:
            b.close(); srv.terminate()
    for i, name in enumerate(("name card", "Selected box", "Labels box")):
        a, z = got[1400][i], got[2560][i]
        say(a > 0 and z >= a * 1.2, f"[{who}] c {name}: smallest button text {a} px at 1400 -> {z} px at 2560")


def main():
    with sync_playwright() as pl:
        for d in sys.argv[1:]:
            run(pl, Path(d))
            big(pl, Path(d))
    print("Q506_UI_OK" if not BAD else f"Q506_UI_FAIL {len(BAD)}")
    return 1 if BAD else 0


if __name__ == "__main__":
    raise SystemExit(main())
