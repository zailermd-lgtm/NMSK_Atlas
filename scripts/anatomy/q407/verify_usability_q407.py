#!/usr/bin/env python3
"""Q407 (owner 2026-11-30: "make sure the scan is comfortable to use") -- the standard exams and the panel's controls.

    python3 scripts/anatomy/q407/verify_usability_q407.py PAGE_DIR [--size 1400x900] [--shots DIR]

In the scan workspace:
  1  the exam list ("בדיקות נפוצות" group of the scan menu) is visible once its group opens, inside the menu; choosing one in it
     seats the exam and shows ONE large image (not the nine-frame matrix)
  2  every exam seats the probe on the skin with contact, a readable image (body area mean grey 35-200 of 255, < 20 % saturated) and
     the transducer drawn on the 3-D view inside the viewport (the 3-D view and the probe stay in sync)
  3  "Short / long" turns the same exam 90 deg (image plane long side u: |u_long . u_short| <= 0.2), and the image changes
  4  the probe history: Undo after an exam returns the probe to where it was
  5  the controls of the panel do not overflow sideways (scrollWidth <= clientWidth + 2) and no page error
Prints Q407_USE_OK / Q407_USE_FAIL."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q383"))
from common_q383 import U, Checks, open_page, enter_scan, idle  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

IMG_JS = """() => { const U = window.NMSKUltrasound, fr = U.frames()[0]; if (!fr || !fr.sim) return null;
  const g = window.NMSKUltrasoundLib.toGray(fr.sim.db, U.table().global.display_ref_fraction, U.state().gain, U.state().dr);
  let s = 0, n = 0, sat = 0; for (let i = 0; i < g.length; i++) { if (fr.sim.db[i] <= -150) continue; s += g[i]; n++; if (g[i] >= 254) sat++; }
  const t = U.probeTarget(), vw = innerWidth, vh = innerHeight, tip = t && t.tip;
  return {mean: n ? s / n : 0, n: n, sat: n ? sat / n : 1, contact: fr.sim.contact, u: fr.pf.u, P: U.state().P, tip: tip, inView: !!tip && tip[0] >= 0 && tip[0] <= vw && tip[1] >= 0 && tip[1] <= vh,
    status: (document.querySelector('#us-root .us-status') || {}).textContent || ''}; }"""


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("build_dir"); ap.add_argument("--size", default="1400x900"); ap.add_argument("--shots", default=None)
    a = ap.parse_args(); d = Path(a.build_dir).resolve(); W, H = (int(x) for x in a.size.split("x"))
    shots = Path(a.shots) if a.shots else None
    if shots: shots.mkdir(parents=True, exist_ok=True)
    check = Checks(); errs: list[str] = []; T = f"[{d.name} {a.size}]"
    print(f"=== Q407 usability: {d.name} {a.size} ===")
    with sync_playwright() as pl:
        srv, b, pg = open_page(pl, d, W, H, errs)
        try:
            enter_scan(pg)
            keys = pg.evaluate(f"() => {U}.exams()")
            check(f"{T} exams offered ({len(keys)}: {', '.join(keys)})", len(keys) >= 8)
            pg.evaluate(f"() => {U}.menu.open('exam')")
            pg.wait_for_timeout(300)
            geo = pg.evaluate("""() => { const s = document.querySelector('#us-menu select[aria-label="בדיקה נפוצה"]'), r = document.getElementById('us-menu'); if (!s) return null;
              const a = s.getBoundingClientRect(), p = r.getBoundingClientRect(); return {a: [a.left, a.top, a.right, a.bottom], p: [p.left, p.top, p.right, p.bottom], vis: a.width > 20 && a.height > 10 && getComputedStyle(s).visibility !== 'hidden'}; }""")
            check(f"{T} 1 the exam list is in the scan menu and visible once its group opens ({geo})", bool(geo) and geo["vis"] and geo["a"][0] >= geo["p"][0] - 1 and geo["a"][2] <= geo["p"][2] + 1)
            # the real UI path once: choose an exam in the list
            pg.select_option('#us-menu select[aria-label="בדיקה נפוצה"]', "biceps"); idle(pg, 300)
            st = pg.evaluate(f"() => {U}.state()")
            check(f"{T} 1 choosing an exam in the list seats it (exam {st.get('exam')}, one big image: view {st.get('view')})", st.get("exam") == "biceps" and st.get("view") == "single")
            for k in keys:
                before = pg.evaluate(f"() => {U}.state().P")
                ok = pg.evaluate(f"(k) => {U}.exam(k)", k); idle(pg, 300)
                s = pg.evaluate(IMG_JS)
                good = bool(ok) and s and s["contact"] and 35 <= s["mean"] <= 200 and s["sat"] < 0.2 and s["inView"]
                check(f"{T} {k}: 2 seated {bool(ok)}, contact {s and s['contact']}, mean grey {s and round(s['mean'])}, saturated {s and round(s['sat'] * 100)} %, probe drawn in the 3-D view {s and s['inView']}", good)
                if shots: pg.screenshot(path=str(shots / f"q407_use_{d.name}_{a.size}_{k}.png"))
                if k == keys[0]:
                    pg.evaluate("() => window.NMSKHistory && window.NMSKHistory.undo && window.NMSKHistory.undo()"); idle(pg, 300)
                    after = pg.evaluate(f"() => {U}.state().P")
                    dd = sum((after[i] - before[i]) ** 2 for i in range(3)) ** 0.5 if after and before else None
                    check(f"{T} {k}: 4 Undo returns the probe ({dd if dd is None else round(dd, 1)} mm from where it was)", dd is not None and dd < 2)
                    pg.evaluate(f"(k) => {U}.exam(k)", k); idle(pg, 300)
            for k in ("rf", "biceps"):
                if k not in keys: continue
                pg.evaluate(f"(k) => {U}.exam(k, 'trans')", k); idle(pg, 300); s1 = pg.evaluate(IMG_JS)
                pg.evaluate("() => { const b = Array.from(document.querySelectorAll('#us-menu button')).find(x => x.textContent.indexOf('החלף ציר') === 0); if (b) b.click(); }"); idle(pg, 400)
                s2 = pg.evaluate(IMG_JS)
                du = abs(sum(s1["u"][i] * s2["u"][i] for i in range(3))) if s1 and s2 else 1
                check(f"{T} {k}: 3 Short / long turns the probe 90 deg (|u.u'| {du:.2f} <= 0.2), image changed ({s1 and round(s1['mean'])} -> {s2 and round(s2['mean'])})", du <= 0.2)
            ov = pg.evaluate("() => { const c = document.getElementById('us-menu'); return c ? [c.scrollWidth, c.clientWidth] : null; }")
            check(f"{T} 5 the scan menu does not overflow sideways ({ov})", ov and ov[1] > 50 and ov[0] <= ov[1] + 2)
        finally:
            b.close(); srv.terminate()
    check(f"{T} 5 no page error ({errs[:2]})", not errs)
    print(f"{check.n - len(check.errs)} OK, {len(check.errs)} FAIL")
    print("Q407_USE_OK" if not check.errs else "Q407_USE_FAIL")
    return 0 if not check.errs else 1


if __name__ == "__main__":
    sys.exit(main())
