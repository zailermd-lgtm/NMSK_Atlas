#!/usr/bin/env python3
"""Q504: screenshots of the right hip at 90 deg (front, medial; pectineus, adductors, sartorius, gracilis + bones) and the right knee at
90 deg (medial; same muscles + bones), and the page's live pectineus / sartorius vertices against the offline replica of its rig (0.5 mm).

    python3 scripts/anatomy/q504/shots_q504.py <built page dir> [<another>] --shots DIR
Prints Q504_SHOTS_OK / Q504_SHOTS_FAIL n."""
from __future__ import annotations

import base64
import math
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q497"))
import page_knee_q497 as P  # noqa: E402

SIX = ["pectineus_r", "adductor_longus_r", "adductor_brevis_r", "adductor_magnus_r", "sartorius_r", "gracilis_r"]


def main():
    args = sys.argv[1:]; k = args.index("--shots"); shots = Path(args[k + 1]); del args[k:k + 2]; shots.mkdir(parents=True, exist_ok=True)
    from playwright.sync_api import sync_playwright
    for a in args:
        d = Path(a).resolve(); key = "base_f" if "female" in d.name else "base_m"; tag = ("F " if key == "base_f" else "M ") + d.parent.name
        tmp = Path(tempfile.mkdtemp(prefix="q504p_"))
        kn = P.K.Knee(key, str(d), str(P.VK.rig_of(d, tmp))); rg = kn.rg
        copy = P.PH.test_copy(d, tmp / d.name)
        with sync_playwright() as pl:
            srv, b, pg = P.PH.open_page(pl, copy, w=1400, h=900, errs=[])
            try:
                pg.wait_for_function("window.__poseApi && __poseApi.ready()", timeout=240000)
                pg.evaluate(P.VP.JS_LIB)
                idx = pg.evaluate("() => { const o = window.__poseIndex(), r = {}; for (const k in o) r[k] = o[k].index; return r; }")
                pg.evaluate("() => { const P = window.__poseApi; P.open(false); P.rings(false); P.reset(); }")
                pg.add_style_tag(content="body.q497shot *{visibility:hidden !important} body.q497shot canvas{visibility:visible !important}")
                for jid, ang, seg, views, chk in (("hip_r", 90, "fem_r", (("front", 0.0), ("medial", -math.pi / 2)), "pectineus_r"),
                                                  ("knee_r", 90, "fem_r", (("medial", -math.pi / 2),), "sartorius_r")):
                    pg.evaluate("([j, v]) => { window.__poseApi.reset(); window.__poseApi.set(j, 'flex', v); }", [jid, ang])
                    pg.wait_for_timeout(300)
                    M = rg.M({jid: {"flex": ang}})
                    s = pg.evaluate("(i) => window.__q384.b64(i)", idx[chk])
                    if s is None:
                        P.say(False, "[%s] %s %s %d: not moved by the pose" % (tag, chk, jid, ang))
                    else:
                        live = np.frombuffer(base64.b64decode(s), np.float32).reshape(-1, 3).astype(float)
                        diff = float(np.linalg.norm(live - rg.posed(chk, M), axis=1).max())
                        P.say(diff <= 0.5, "[%s] page: %s at %s %d deg = offline replica within 0.5 mm (max %.3f mm)" % (tag, chk, jid, ang, diff))
                    pg.evaluate("() => document.body.classList.add('q497shot')")
                    J = rg.J[jid]; tgt = [float(v) for v in (M[kn.si[seg]][:3, :3] @ J + M[kn.si[seg]][:3, 3])]
                    pg.evaluate("() => window.__q338.defaults()")
                    for k_ in P.LK:
                        pg.evaluate("([k, v]) => window.__q338.layer(k, v)", [k_, 1])
                    pg.evaluate("(ids) => window.__q338.only(ids)", [i for i in rg.by if i in SIX or (i.endswith("_r") and rg.by[i]["sys"] == "bone") or i == "pelvis" or rg.by[i]["sys"] == "bone" and "pelvi" in i])
                    for vn, az in views:
                        pg.evaluate("(c) => window.__q338.cam(c)", {"az": az, "el": 0.08, "dist": 520.0 if jid.startswith("hip") else 380.0, "tgt": tgt})
                        pg.wait_for_timeout(500)
                        pg.screenshot(path=str(shots / ("q504_%s_%s%d_%s.png" % (tag.replace(" ", "_"), jid.split("_")[0], ang, vn))))
                    pg.evaluate("() => { window.__q338.showAllIn && window.__q338.showAllIn(); window.__q338.defaults(); document.body.classList.remove('q497shot'); }")
            finally:
                b.close(); srv.terminate()
    print("Q504_SHOTS_OK" if not P.BAD else "Q504_SHOTS_FAIL %d" % len(P.BAD))
    return 0 if not P.BAD else 1


if __name__ == "__main__":
    raise SystemExit(main())
