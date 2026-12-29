"""Q505: screenshots for the belly rule - right arm at elbow 140 (lateral), right thigh at knee 120 (lateral and medial), muscles + bones of
the right side only.

    python3 scripts/anatomy/q505/shots_q505.py <built page dir> [<another>] --shots DIR [--label NAME]
File names: q505_<M|F>_<label or build>_<view>.png."""
from __future__ import annotations

import math
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q497"))
import page_knee_q497 as P  # noqa: E402


def main():
    args = sys.argv[1:]; k = args.index("--shots"); shots = Path(args[k + 1]); del args[k:k + 2]; shots.mkdir(parents=True, exist_ok=True)
    label = None
    if "--label" in args:
        k = args.index("--label"); label = args[k + 1]; del args[k:k + 2]
    from playwright.sync_api import sync_playwright
    for a in args:
        d = Path(a).resolve(); key = "base_f" if "female" in d.name else "base_m"; tag = ("F_" if key == "base_f" else "M_") + (label or d.parent.name)
        tmp = Path(tempfile.mkdtemp(prefix="q505s_"))
        kn = P.K.Knee(key, str(d), str(P.VK.rig_of(d, tmp))); rg = kn.rg
        copy = P.PH.test_copy(d, tmp / d.name)
        with sync_playwright() as pl:
            srv, b, pg = P.PH.open_page(pl, copy, w=1400, h=900, errs=[])
            try:
                pg.wait_for_function("window.__poseApi && __poseApi.ready()", timeout=240000)
                pg.evaluate("() => { const P = window.__poseApi; P.open(false); P.rings(false); P.reset(); }")
                pg.add_style_tag(content="body.q497shot *{visibility:hidden !important} body.q497shot canvas{visibility:visible !important}")
                for jid, ang, seg, joint, views, dist in (("elbow_r", 140, "hum_r", "elbow_r", (("lateral", math.pi / 2),), 380.0),
                                                         ("knee_r", 120, "fem_r", "knee_r", (("lateral", math.pi / 2), ("medial", -math.pi / 2)), 620.0)):
                    pg.evaluate("([j, v]) => { window.__poseApi.reset(); window.__poseApi.set(j, 'flex', v); }", [jid, ang])
                    pg.wait_for_timeout(300)
                    M = rg.M({jid: {"flex": ang}})
                    pg.evaluate("() => document.body.classList.add('q497shot')")
                    c = rg.J[joint] if jid == "elbow_r" else rg.J["hip_r"] * 0.5 + rg.J["knee_r"] * 0.5
                    tgt = [float(v) for v in (M[kn.si[seg]][:3, :3] @ c + M[kn.si[seg]][:3, 3])]
                    pg.evaluate("() => window.__q338.defaults()")
                    for k_ in P.LK:
                        pg.evaluate("([k, v]) => window.__q338.layer(k, v)", [k_, 1])
                    pg.evaluate("(ids) => window.__q338.only(ids)", [i for i in rg.by if i.endswith("_r") and rg.by[i]["sys"] in ("bone", "muscle")])
                    for vn, az in views:
                        pg.evaluate("(c) => window.__q338.cam(c)", {"az": az, "el": 0.08, "dist": dist, "tgt": tgt})
                        pg.wait_for_timeout(500)
                        pg.screenshot(path=str(shots / ("q505_%s_%s%d_%s.png" % (tag, jid.split("_")[0], ang, vn))))
                    pg.evaluate("() => { window.__q338.showAllIn && window.__q338.showAllIn(); window.__q338.defaults(); document.body.classList.remove('q497shot'); }")
            finally:
                b.close(); srv.terminate()
    print("Q505_SHOTS_DONE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
