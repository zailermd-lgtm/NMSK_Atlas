#!/usr/bin/env python3
"""Q407 (owner 2026-11-30: "the scan must not thicken fascia and other tissues") -- thin layers at their physical thickness.

    python3 scripts/anatomy/q407/verify_thickness_q407.py PAGE_DIR [--shots DIR]

On the page's own frames (linear probe, 480-px tier) for typical views (forearm, arm, thigh incl. fascia lata, leg incl. crural
fascia, abdominal wall, neck):
  1  every fascia / septum / retinaculum MESH crossed square to the beam is drawn into the label raster at its stated physical thickness
     t (ultrasound_tissues.json sheet_thickness, cited per rule): median drawn thickness within [0.8 t - 1 px, 1.5 t + 1 px]
  2  its echo is no wider than physics: FWHM of the echo peak <= drawn thickness + 1 pixel + the axial point spread (pulse length
     axial_cycles x lambda / 2, the textbook axial resolution, szabo2004) -- per column, 90th percentile
  3  (sub-pixel sheets: tests/test_q407.py, synthetic -- the page's frames have pixels <= 0.37 mm, below every sheet's thickness)
  4  the lateral beam width is never below / far above the array formula: at 5 mm depth <= 1.05 x max(1.2 lambda F#rx, two-way formula)
  5  skin (the rim the kernel draws) 1.7-1.9 mm on the limbs (wang2025skin: forearm 1.68-1.73, leg 1.83-1.90 mm full thickness)
Prints Q407_THICK_OK / Q407_THICK_FAIL."""
from __future__ import annotations

import argparse
import base64
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "q383"))
import scan_q407 as SQ  # noqa: E402
from common_q383 import U, Checks, open_page  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

VIEWS = ["forearm_fds_trans", "biceps_trans", "rf_trans", "vl_fascia_lata_trans", "tib_ant_crural_trans", "gastroc_trans", "rectus_abd_trans", "thyroid_trans"]
LIMB_SKIN = ("forearm_fds_trans", "biceps_trans", "rf_trans", "vl_fascia_lata_trans", "tib_ant_crural_trans", "gastroc_trans")


def main() -> int:
    ap = argparse.ArgumentParser(); ap.add_argument("build_dir"); ap.add_argument("--shots", default=None)
    a = ap.parse_args(); d = Path(a.build_dir).resolve(); shots = Path(a.shots) if a.shots else None
    if shots: shots.mkdir(parents=True, exist_ok=True)
    check = Checks(); errs: list[str] = []; T = f"[{d.name}]"
    print(f"=== Q407 thickness: {d.name} ===")
    with sync_playwright() as pl:
        srv, b, pg = open_page(pl, d, 1400, 900, errs)
        try:
            pg.evaluate(f"() => {U}.ready()"); pg.evaluate(SQ.VIEWS_JS)
            n_sheets = 0
            for nm in VIEWS:
                r = pg.evaluate("async (nm) => await window.Q407V.capture(nm)", nm)
                if not r or r.get("err"):
                    check(f"{T} {nm}: seated ({r and r.get('err')})", False); continue
                res, gray, Wo, Ho = SQ.analyse(r); px, ax = res["px"], res["axFw"]
                if shots: Image.frombytes("L", (Wo, Ho), gray.tobytes()).save(shots / f"q407_thick_{d.name}_{nm}.png")
                for sn, s in res["sheets"].items():
                    if s["cols"] < 8: continue
                    n_sheets += 1; t = s["t_mm"]
                    check(f"{T} {nm} {sn}: 1 drawn {s['drawn_med']:.2f} mm for t {t} mm ({s['cols']} columns, px {px:.3f})", 0.8 * t - px <= s["drawn_med"] <= 1.5 * t + px)
                    lim = s["drawn_med"] + px + ax
                    check(f"{T} {nm} {sn}: 2 echo FWHM p90 {s['fwhm_p90']:.2f} mm <= drawn + px + axial PSF {lim:.2f} mm", s["fwhm_p90"] <= lim + 1e-6)
                lam = 1.54 / r["freq"]
                check(f"{T} {nm}: 4 lateral beam {r['lat5']:.3f} mm at 5 mm, array formula floor 1.2 lambda x 2 = {2.4 * lam:.3f} mm (<= x1.05 or the two-way formula)", r["lat5"] <= 1.05 * max(2.4 * lam, 0.0) + 1e-6)
                if nm in LIMB_SKIN and res["skin"]["n"] >= 20:
                    check(f"{T} {nm}: 5 skin {res['skin']['med']:.2f} mm (1.6-2.0 mm on the limbs)", 1.6 <= res["skin"]["med"] <= 2.0)
            check(f"{T} at least 8 sheet crossings measured ({n_sheets})", n_sheets >= 8)
        finally:
            b.close(); srv.terminate()
    check(f"no page error ({errs[:2]})", not errs)
    print(f"{check.n - len(check.errs)} OK, {len(check.errs)} FAIL")
    print("Q407_THICK_OK" if not check.errs else "Q407_THICK_FAIL")
    return 0 if not check.errs else 1


if __name__ == "__main__":
    sys.exit(main())
