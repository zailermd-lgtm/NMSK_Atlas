#!/usr/bin/env python3
"""Q502: screenshots of the right knee at 90 and 120 degrees (lateral, medial; popliteus + bones only), the right hip at 90 and the right
elbow at 120 degrees (the side's muscles + bones), and the page's live popliteus vertices against the offline replica of its rig (0.5 mm).

    python3 scripts/anatomy/q502/shots_q502.py <built page dir> [<another>] --shots DIR
Prints Q502_SHOTS_OK / Q502_SHOTS_FAIL n."""
from __future__ import annotations

import base64
import math
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q497"))
sys.path.insert(0, str(HERE.parent / "q500"))
import page_knee_q497 as P  # noqa: E402


def main():
    args = sys.argv[1:]; k = args.index("--shots"); shots = Path(args[k + 1]); del args[k:k + 2]; shots.mkdir(parents=True, exist_ok=True)
    from playwright.sync_api import sync_playwright
    for a in args:
        d = Path(a).resolve(); key = "base_f" if "female" in d.name else "base_m"; tag = ("F " if key == "base_f" else "M ") + d.parent.name
        tmp = Path(tempfile.mkdtemp(prefix="q502p_"))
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
                for ang in (90, 120):
                    pg.evaluate("(v) => { window.__poseApi.reset(); window.__poseApi.set('knee_r', 'flex', v); }", ang)
                    pg.wait_for_timeout(300)
                    M = rg.M({"knee_r": {"flex": ang}})
                    s = pg.evaluate("(i) => window.__q384.b64(i)", idx["popliteus_r"])
                    if s is None:
                        P.say(False, "[%s] popliteus_r knee %d: not moved by the pose" % (tag, ang))
                    else:
                        live = np.frombuffer(base64.b64decode(s), np.float32).reshape(-1, 3).astype(float)
                        diff = float(np.linalg.norm(live - rg.posed("popliteus_r", M), axis=1).max())
                        P.say(diff <= 0.5, "[%s] page: popliteus_r at knee %d deg = offline replica within 0.5 mm (max %.3f mm)" % (tag, ang, diff))
                    pg.evaluate("() => document.body.classList.add('q497shot')")
                    tgt = [float(v) for v in (M[kn.si["fem_r"]][:3, :3] @ rg.J["knee_r"] + M[kn.si["fem_r"]][:3, 3])]
                    pg.evaluate("() => window.__q338.defaults()")
                    for k_ in P.LK:
                        pg.evaluate("([k, v]) => window.__q338.layer(k, v)", [k_, 1])
                    pg.evaluate("(ids) => window.__q338.only(ids)", [i for i in rg.by if i.endswith("_r") and (i == "popliteus_r" or rg.by[i]["sys"] == "bone")])
                    for vn, az in (("lateral", math.pi / 2), ("medial", -math.pi / 2)):
                        pg.evaluate("(c) => window.__q338.cam(c)", {"az": az, "el": 0.08, "dist": 300.0, "tgt": tgt})
                        pg.wait_for_timeout(500)
                        pg.screenshot(path=str(shots / ("q502_%s_knee%d_%s.png" % (tag.replace(" ", "_"), ang, vn))))
                    pg.evaluate("() => { window.__q338.showAllIn && window.__q338.showAllIn(); window.__q338.defaults(); document.body.classList.remove('q497shot'); }")
                for jid, ang, seg, joint, az in (("hip_r", 90, "fem_r", "hip_r", math.pi / 2), ("elbow_r", 120, "hum_r", "elbow_r", math.pi / 2)):
                    pg.evaluate("([j, v]) => { window.__poseApi.reset(); window.__poseApi.set(j, 'flex', v); }", [jid, ang])
                    pg.wait_for_timeout(300)
                    M = rg.M({jid: {"flex": ang}})
                    pg.evaluate("() => document.body.classList.add('q497shot')")
                    tgt = [float(v) for v in (M[kn.si[seg]][:3, :3] @ rg.J[joint] + M[kn.si[seg]][:3, 3])]
                    pg.evaluate("() => window.__q338.defaults()")
                    for k_ in P.LK:
                        pg.evaluate("([k, v]) => window.__q338.layer(k, v)", [k_, 1])
                    pg.evaluate("(ids) => window.__q338.only(ids)", [i for i in rg.by if i.endswith("_r") and rg.by[i]["sys"] in ("bone", "muscle")])
                    pg.evaluate("(c) => window.__q338.cam(c)", {"az": az, "el": 0.08, "dist": 420.0, "tgt": tgt})
                    pg.wait_for_timeout(500)
                    pg.screenshot(path=str(shots / ("q502_%s_%s%d_lateral.png" % (tag.replace(" ", "_"), jid.split("_")[0], ang))))
                    pg.evaluate("() => { window.__q338.showAllIn && window.__q338.showAllIn(); window.__q338.defaults(); document.body.classList.remove('q497shot'); }")
            finally:
                b.close(); srv.terminate()
    print("Q502_SHOTS_OK" if not P.BAD else "Q502_SHOTS_FAIL %d" % len(P.BAD))
    return 0 if not P.BAD else 1


if __name__ == "__main__":
    raise SystemExit(main())
