#!/usr/bin/env python3
"""Q497 browser cells: the page itself (not only the offline replica) puts sartorius and gracilis behind the knee axis in knee flexion,
and Play of rectus femoris is hip flexion + knee extension. Medial / lateral screenshots of the right knee at 90 and 120 degrees.

    python3 scripts/anatomy/q497/page_knee_q497.py <built page dir> [<another>] [--shots DIR]

P  per page, knee_r at 45/90/120 (hip at rest): the page's live posed vertices of sartorius_r / gracilis_r (window.__poseLive, the pose
   engine's own output) -> centre line (q384 slabs of the rest mesh) -> side of the knee axis (knee_q497 frame): <= -5 mm (behind).
   Also: the live vertices agree with the offline replica of the same rig within 0.5 mm (the replica measured by verify_knee_glide_q497).
Q  learnCtl.playInfo('rectus_femoris_r'): an item 'extends knee' (Hebrew: יישור של הברך), an item 'flexes hip', and the 'All together'
   item, played, moves exactly hip_r flexion up and knee_r flexion down (extension).
Prints Q497_PAGE_OK / Q497_PAGE_FAIL n."""
from __future__ import annotations

import base64
import json
import math
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "scripts/anatomy/q338")); sys.path.insert(0, str(REPO / "scripts/anatomy/q384")); sys.path.insert(0, str(HERE))
import pagehook_q338 as PH  # noqa: E402
import verify_pose_q384 as VP  # noqa: E402
import knee_q497 as K  # noqa: E402
import verify_knee_glide_q497 as VK  # noqa: E402

BAD: list[str] = []
LK = ["bone", "cartilage", "joint", "insertion", "muscle", "fascia", "bursa", "nerve", "cns", "vessel", "lymph", "viscera", "fat", "skin"]


def say(ok, msg):
    print(("OK   " if ok else "FAIL ") + msg, flush=True)
    if not ok:
        BAD.append(msg)


def main():
    args = sys.argv[1:]; shots = None
    if "--shots" in args:
        k = args.index("--shots"); shots = Path(args[k + 1]); del args[k:k + 2]; shots.mkdir(parents=True, exist_ok=True)
    from playwright.sync_api import sync_playwright
    for a in args:
        d = Path(a).resolve(); key = "base_f" if "female" in d.name else "base_m"; tag = ("F " if key == "base_f" else "M ") + d.parent.name
        tmp = Path(tempfile.mkdtemp(prefix="q497p_"))
        kn = K.Knee(key, str(d), str(VK.rig_of(d, tmp)))
        rg = kn.rg
        copy = PH.test_copy(d, tmp / d.name)
        with sync_playwright() as pl:
            srv, b, pg = PH.open_page(pl, copy, w=1400, h=900, errs=[])
            try:
                pg.wait_for_function("window.__poseApi && __poseApi.ready()", timeout=240000)
                pg.evaluate(VP.JS_LIB)
                idx = pg.evaluate("() => { const o = window.__poseIndex(), r = {}; for (const k in o) r[k] = o[k].index; return r; }")
                pg.evaluate("() => { const P = window.__poseApi; P.open(false); P.rings(false); if (P.bulge) P.bulge(false); P.reset(); }")
                for ang in (45, 90, 120):
                    pg.evaluate("(v) => { window.__poseApi.reset(); window.__poseApi.set('knee_r', 'flex', v); }", ang)
                    pg.wait_for_timeout(300)
                    M = rg.M({"knee_r": {"flex": ang}})
                    for sid in ("sartorius_r", "gracilis_r"):
                        s = pg.evaluate("(i) => window.__q384.b64(i)", idx[sid])
                        if s is None:
                            say(False, "[%s] %s knee %d: not moved by the pose" % (tag, sid, ang)); continue
                        live = np.frombuffer(base64.b64decode(s), np.float32).reshape(-1, 3).astype(float)
                        rep = rg.posed(sid, M); diff = float(np.linalg.norm(live - rep, axis=1).max())
                        x = rg.by[sid]; sl, _, _ = K.G.PM.slabs(rg.V[sid], x["f"], cluster=False)
                        c = K.G.PM._centres(live, sl)
                        J = M[kn.si["fem_r"]][:3, :3] @ rg.J["knee_r"] + M[kn.si["fem_r"]][:3, 3]
                        ax = M[kn.si["fem_r"]][:3, :3] @ kn.ax["r"]; ax /= np.linalg.norm(ax)
                        an = M[kn.si["fem_r"]][:3, :3] @ kn.ant0 + M[kn.si["tib_r"]][:3, :3] @ kn.ant0; an -= (an @ ax) * ax; an /= np.linalg.norm(an)
                        r = c - J; rp = r - np.outer(r @ ax, ax); kk = int(np.argmin(np.linalg.norm(rp, axis=1))); side = float(rp[kk] @ an)
                        say(side <= -5.0, "[%s] page: %s at knee %d deg passes %.1f mm %s the knee axis" % (tag, sid, ang, abs(side), "behind" if side < 0 else "in front of"))
                        say(diff <= 0.5, "[%s] page: %s at knee %d deg = offline replica within 0.5 mm (max %.3f mm)" % (tag, sid, ang, diff))
                    if shots and ang in (90, 120):
                        pg.add_style_tag(content="body.q497shot *{visibility:hidden !important} body.q497shot canvas{visibility:visible !important}")
                        pg.evaluate("() => document.body.classList.add('q497shot')")
                        tgt = [float(v) for v in (M[kn.si["fem_r"]][:3, :3] @ rg.J["knee_r"] + M[kn.si["fem_r"]][:3, 3])]
                        PES = ["sartorius_r", "gracilis_r", "semitendinosus_r", "saphenous_n_r", "zan_great_saphenous_vein_r", "semimembranosus_r"]
                        for lk, Lr in (("skin", {"fat": 0, "fascia": 0.15, "bursa": 0.6}), ("pes", {})):
                            pg.evaluate("() => window.__q338.defaults()")
                            for k_ in LK:
                                pg.evaluate("([k, v]) => window.__q338.layer(k, v)", [k_, Lr.get(k_, 1)])
                            pg.evaluate("(ids) => window.__q338.only(ids)", [i for i in rg.by if i.endswith("_r") and (lk == "skin" or i in PES or rg.by[i]["sys"] == "bone")])
                            for vn, az in (("medial", -math.pi / 2), ("lateral", math.pi / 2)):
                                pg.evaluate("(c) => window.__q338.cam(c)", {"az": az, "el": 0.08, "dist": 700.0 if lk == "skin" else 380.0, "tgt": tgt})
                                pg.wait_for_timeout(500)
                                pg.screenshot(path=str(shots / ("q497_%s_%s_knee%d_%s_%s.png" % (tag.replace(" ", "_"), key, ang, lk, vn))))
                        pg.evaluate("() => { window.__q338.showAllIn && window.__q338.showAllIn(); window.__q338.defaults(); document.body.classList.remove('q497shot'); }")
                pg.evaluate("() => window.__poseApi.reset()")
                info = pg.evaluate("() => window.learnCtl && learnCtl.playInfo('rectus_femoris_r')")
                if not info:
                    say(False, "[%s] Play: no playInfo for rectus femoris" % tag)
                else:
                    he = [i["he"] for i in info["items"]]; al = [i["he"] for i in info["items"] if i.get("all")]
                    say(any("יישור של הברך" in h for h in he), "[%s] Play rectus femoris: knee extension item (%s)" % (tag, he))
                    say(any("כפיפה של מפרק הירך" in h for h in he), "[%s] Play rectus femoris: hip flexion item" % tag)
                    ri = [k for k, i in enumerate(info["items"]) if i.get("all")]
                    if not ri:
                        say(False, "[%s] Play rectus femoris: no 'All together' item" % tag)
                    else:
                        pg.evaluate("(a) => learnCtl.play(a[0], a[1])", ["rectus_femoris_r", ri[0]]); pg.wait_for_timeout(600)
                        st = pg.evaluate("() => learnCtl.playState()") or {}
                        tr = {t["h"][1] + "." + str(t["h"][2]): t for t in (st.get("tracks") or [])}
                        hip, knee = tr.get("hip_r.0"), tr.get("knee_r.0")
                        say(bool(hip) and bool(knee) and hip["to"] > hip["from"] and knee["to"] < knee["from"] and len(tr) == 2,
                            "[%s] Play rectus femoris 'All together' moves the hip into flexion and the knee into extension, nothing else (%s)" % (
                                tag, {k: (round(v["from"], 1), round(v["to"], 1)) for k, v in tr.items()}))
                        pg.evaluate("() => learnCtl.playStop()")
            finally:
                b.close(); srv.terminate()
    print("Q497_PAGE_OK" if not BAD else "Q497_PAGE_FAIL %d" % len(BAD))
    return 0 if not BAD else 1


if __name__ == "__main__":
    raise SystemExit(main())
