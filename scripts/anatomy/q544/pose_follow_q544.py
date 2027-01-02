#!/usr/bin/env python3
"""Q544: do the moved nerves still follow the pose, compared with the page before? (real headless Chromium; run behind `flock /tmp/nmsk_browser.lock_d`)

    python3 scripts/anatomy/q544/pose_follow_q544.py --before <page dir> --after <page dir> [--json OUT]

Poses: neck (flexion, lateral flexion, rotation), lumbar spine (flexion, lateral flexion), shoulder abduction 120, hip flexion 90. Per pose and side:
 - follow: posed displacement of each nerve vertex minus that of the nearest muscle / bone vertex at rest: median and 95th percentile (mm);
 - vertices inside the scalenes (roots, trunks) in the pose;
 - gaps at the joins (roots - trunks, trunks - divisions, L1 and L3 - their branches), rest -> pose;
 - the longest edge of a moved mesh in the pose against rest (a tear shows as a long edge).
Fails (exit 1) when a join opens by more than 2 mm more than on the page before and more than 2 mm in all, an edge grows more than 2.5-fold, or the 95th percentile of `follow` is above 10 mm and worse than before."""
from __future__ import annotations

import argparse
import base64
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "q319"), str(HERE.parent / "q384")]
import lib544 as X  # noqa: E402
import verify_pose_q384 as VP  # noqa: E402
import verify_search_q319 as V  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

POSES = {"neck_flex40": {"cervical": {"flex": 40}}, "neck_ext40": {"cervical": {"flex": -40}}, "neck_lat30": {"cervical": {"lat": 30}}, "neck_rot60": {"cervical": {"rot": 60}},
         "lumbar_flex40": {"lumbar": {"flex": 40}}, "lumbar_lat20": {"lumbar": {"lat": 20}},
         "shoulders_abd120": {"shoulder_r": {"abd": 120}, "shoulder_l": {"abd": 120}}, "hips_flex90": {"hip_r": {"flex": 90}, "hip_l": {"flex": 90}}}
T = ("superior", "middle", "inferior")


def names(s):
    R = f"zan_roots_of_brachial_plexus_{s}"; tr = [f"brachial_trunk_{t}_{s}" for t in T]; sc = [f"scalenus_anterior_{s}", f"scalenus_medius_{s}"]; ps = [f"zan_psoas_major_{s}"]
    follow = {R: sc, **{t: sc for t in tr}, f"lumbar_root_L1_{s}": ps, f"lumbar_root_L3_{s}": ps, f"genitofemoral_n_{s}": ps, f"femoral_n_{s}": ps}
    gaps = [(R, t) for t in tr] + [(t, f"brachial_div_{t.split('_')[2]}_{d}_{s}") for t in tr for d in ("ant", "post")] + [(f"lumbar_root_L1_{s}", f"iliohypogastric_n_{s}"), (f"lumbar_root_L1_{s}", f"genitofemoral_n_{s}"), (f"lumbar_root_L3_{s}", f"femoral_n_{s}")]
    return follow, gaps, [R] + tr, sc


def run(pw, page):
    D = X.L.LazyPage(page); out = {}; srv, b, pg = V.open_page(pw, Path(page), 1400, 900)
    try:
        pg.wait_for_function("() => window.__q339 && window.__poseApi", timeout=240000); VP.open_pose(pg); pg.wait_for_timeout(2000)
        N = [names(s) for s in "rl"]; ids = sorted({k for f, g, c, sc in N for k in list(f) + [x for v in f.values() for x in v] + [x for p in g for x in p]})
        I = dict(zip(ids, pg.evaluate("ids => { const L = __q339.api().list(); return ids.map(i => L.findIndex(r => r.id === i)); }", ids)))

        def live():
            o = {}                                            # null = the pose has not touched it: still at rest
            for k in ids:
                s = pg.evaluate("(i) => window.__q384.b64(i)", I[k]); o[k] = D[k]["V"].astype(float) if s is None else np.frombuffer(base64.b64decode(s), np.float32).reshape(-1, 3).astype(float)
            return o
        pg.evaluate("() => window.__poseApi.reset()"); pg.wait_for_timeout(800); rest = live()
        for k, v in rest.items():
            if len(v) != len(D[k]["V"]):
                raise SystemExit(f"Q544_POSE: {k} is not readable on the page")
        for name, st in POSES.items():
            pg.evaluate("() => window.__poseApi.reset()")
            for j, d in st.items():
                for q, v in d.items():
                    f = "setRegion" if j in ("cervical", "thoracic", "lumbar") else "set"                 # set() refuses a spine region without a word
                    if not pg.evaluate("(a) => window.__poseApi[a[3]](a[0], a[1], a[2])", [j, q, v, f]):
                        raise SystemExit(f"Q544_POSE: {name}: the page refused {j} {q}")
            pg.wait_for_timeout(1200); P = live(); r = {}
            for f, g, c, sc in N:
                for k, nb in f.items():
                    A0, A1 = np.vstack([rest[x] for x in nb]), np.vstack([P[x] for x in nb]); d, i = cKDTree(A0).query(rest[k]); w = d < 8.0
                    e = np.linalg.norm((P[k] - rest[k]) - (A1[i] - A0[i]), axis=1)[w]; F = D[k]["F"]; E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
                    ln = [np.linalg.norm(v[E[:, 0]] - v[E[:, 1]], axis=1).max() for v in (rest[k], P[k])]
                    r[k] = dict(follow=[round(float(np.percentile(e, q)), 2) for q in (50, 95)] if len(e) else None, moves=round(float(np.linalg.norm(P[k] - rest[k], axis=1).max()), 1), edge=round(float(ln[1] / ln[0]), 2))
                for k in c:
                    r[k]["in_scalenes"] = [int(sum(X.inside(dict(V=m[x], F=D[x]["F"]), m[k]).sum() for x in sc)) for m in (rest, P)]
                for a, b_ in g:
                    r[f"gap {a} | {b_}"] = [round(float(cKDTree(m[a]).query(m[b_])[0].min()), 2) for m in (rest, P)]
            out[name] = r
    finally:
        b.close(); srv.terminate()
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--before", required=True); ap.add_argument("--after", required=True); ap.add_argument("--json"); a = ap.parse_args(argv); bad = 0
    with sync_playwright() as pw:
        B, A = run(pw, a.before), run(pw, a.after)
    MOVES = {"neck": "zan_roots_of_brachial_plexus_", "lumb": "lumbar_root_L1_", "shou": "brachial_trunk_inferior_", "hips": "femoral_n_"}      # a pose that moves nothing proves nothing
    for pose in A:
        for s in "rl":
            mv = A[pose][MOVES[pose[:4]] + s]["moves"]; ok = mv >= 2.0; bad += not ok; print("OK  " if ok else "FAIL", pose, f"moves {MOVES[pose[:4]]}{s} by {mv} mm")
        for k, v in A[pose].items():
            o = B[pose][k]
            if isinstance(v, list):
                ok = v[1] <= max(2.0, o[1] + 2.0)
            else:
                ok = v["edge"] <= max(2.5, o["edge"]) and (v["follow"] is None or v["follow"][1] <= max(10.0, (o["follow"] or [0, 0])[1]))
            bad += not ok; print("OK  " if ok else "FAIL", pose, k, "before", o, "after", v)
    if a.json:
        Path(a.json).write_text(json.dumps(dict(before=B, after=A), indent=1))
    print("Q544_POSE_OK" if not bad else f"Q544_POSE_FAIL {bad}"); return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
