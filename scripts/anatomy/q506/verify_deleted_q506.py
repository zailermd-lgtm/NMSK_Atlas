#!/usr/bin/env python3
"""Q506: the structures a page hid at load because they are not current are DELETED (not drawn, picked, searched, listed, counted, brought
back by 'Show everything' or kept in a selection/set); only the rule-based variable muscle (psoas minor) stays hidden, listed.

    flock <lock> python3 scripts/anatomy/q506/verify_deleted_q506.py <viewer dir> [<viewer dir> ...] [--size WxH]
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q321"))
import verify_quickcard_q321 as Q          # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

DELETED = ["suspensory_ligament_ovary_r"] + [p + s for p in ("lactiferous_ducts_", "areola_", "nipple_", "breast_suspensory_ligaments_") for s in "lr"]
KEPT = ["psoas_minor_l", "psoas_minor_r"]
BAD: list[str] = []


def say(ok, msg):
    print(("  OK   " if ok else "  FAIL ") + msg, flush=True)
    if not ok:
        BAD.append(msg)


def run(pl, d: Path, w: int, h: int):
    female = "female" in d.name
    tag = f"{'F' if female else 'M'} {w}x{h}"
    srv, port = Q.V.serve(d)
    b = pl.chromium.launch(args=Q.V.ARGS, executable_path="/opt/pw-browsers/chromium")
    pg = b.new_context(viewport={"width": w, "height": h}, has_touch=w <= 460, is_mobile=w <= 460).new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.route("**/*", Q.V.route)
    ev = pg.evaluate
    try:
        pg.goto(f"http://127.0.0.1:{port}/{sorted(d.glob('atlas_viewer*.html'))[0].name}", wait_until="load", timeout=240000)
        pg.wait_for_function("window.NMSKSelectCtl && window.__q464 && window.__q300dbg && window.NMSKShowAll", timeout=240000)
        try:
            pg.wait_for_selector('.mw-tile[data-mode="anat"]', timeout=60000)
            ev("() => document.querySelector('.mw-tile[data-mode=\"anat\"]').click()"); pg.wait_for_timeout(2500)
        except Exception:  # noqa: BLE001
            pass
        Q.wait_ready(pg)
        ev("() => { try { localStorage.clear(); } catch (e) {} }")
        have = set(ev("() => window.__ANATOMY_MANIFEST__.meshes.map(m => m.id)"))
        gone = [i for i in DELETED if i in have]
        say(len(gone) == (9 if female else 0), f"[{tag}] the page's manifest carries {len(gone)} of the ids to delete (slots and geometry kept)")
        say(ev("() => window.__viewerState().hidden") == 2, f"[{tag}] hidden at load: {ev('() => window.__viewerState().hidden')} (the two psoas minor only)")
        for i in gone:
            r = ev("""(i) => { const C = NMSKSelectCtl; const marked = C.markIds([i], true, true, true); C.clear && C.clear();
              const name = window.__ANATOMY_MANIFEST__.meshes.find(m => m.id === i).name;
              const q298 = (window.NMSKQ298 && NMSKQ298.ready()) ? NMSKQ298.filter(name.replace(/\\s*\\(.*$/, '')).indexOf(i) >= 0 : false;
              return {inScene: window.__q464.alpha(i) !== null, marked: marked, q298: q298, name: name}; }""", i)
            say(not r["inScene"] and not r["marked"] and not r["q298"], f"[{tag}] {i}: in scene {r['inScene']}, markable {r['marked']}, search hit {r['q298']}")
        if female:
            for term in ("Areola", "Nipple", "Lactiferous", "Suspensory lig"):
                ev("(t) => { const s = document.getElementById('search'); s.value = t; s.dispatchEvent(new Event('input', {bubbles: true})); }", term)
                pg.wait_for_timeout(700)
                txt = ev("() => (document.getElementById('list') || {}).textContent || ''")
                bad = [n for n in ("Areola (", "Nipple (", "Lactiferous ducts", "Suspensory ligaments of the breast", "Suspensory ligament of the ovary (right)") if n in txt]
                say(not bad, f"[{tag}] list search '{term}' offers no deleted structure ({bad})")
            ev("() => { const s = document.getElementById('search'); s.value = ''; s.dispatchEvent(new Event('input', {bubbles: true})); }")
            pg.wait_for_timeout(500)
        title = ev("() => { const c = document.querySelector('#sa-bar .sa-chip[data-sa=hideone] .sa-t'); return c ? c.title : ''; }")
        say("rule-based" in title and "מפוסלות (sculpted" not in title and ("נמחקו מהעמוד 17" in title if female else "נמחקו" not in title),
            f"[{tag}] chip note: variants named, no deleted ones as hidden, deleted count {'17' if female else 'none'} ({title[:220]})")
        ev("() => { const c = document.querySelector('#sa-bar .sa-chip[data-sa=hideone] .sa-t'); if (c) c.click(); }"); pg.wait_for_timeout(700)
        vis = ev("() => Array.from(document.querySelectorAll('body *')).filter(e => e.children.length === 0 && e.offsetParent && /psoas minor|areola|nipple|lactiferous|ligaments? of the (breast|ovary)/i.test(e.textContent)).map(e => e.textContent.trim())")
        say(any("Psoas minor" in t for t in vis), f"[{tag}] the chip list still lists the psoas minor ({len(vis)} rows)")
        say(not [t for t in vis if "Areola" in t or "Nipple" in t or "Lactiferous" in t or "of the breast" in t], f"[{tag}] the chip list names no deleted structure ({[t for t in vis if 'Psoas' not in t][:4]})")
        ev("() => NMSKShowAll.clearAll()"); pg.wait_for_timeout(500)
        back = ev("(ids) => ({hidden: window.__viewerState().hidden, drawn: ids.filter(i => window.__q464.alpha(i) !== null)})", gone)
        say(back["hidden"] == 0 and not back["drawn"], f"[{tag}] Show everything: variants back, no deleted structure ({back})")
        say(not errs, f"[{tag}] no page errors ({errs[:2]})")
    finally:
        b.close(); srv.terminate()


def main():
    a = sys.argv[1:]
    w, h = 1400, 800
    if "--size" in a:
        i = a.index("--size"); w, h = map(int, a[i + 1].split("x")); del a[i:i + 2]
    with sync_playwright() as pl:
        for d in a:
            run(pl, Path(d), w, h)
    print("Q506_DELETED_OK" if not BAD else f"Q506_DELETED_FAIL {len(BAD)}")
    return 1 if BAD else 0


if __name__ == "__main__":
    raise SystemExit(main())
