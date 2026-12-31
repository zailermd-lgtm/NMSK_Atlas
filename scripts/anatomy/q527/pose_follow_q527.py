#!/usr/bin/env python3
"""Q527: do the moved plexus meshes follow the pose rig? (real headless Chromium; run behind `flock /tmp/nmsk_browser.lock_c`)

    python3 scripts/anatomy/q527/pose_follow_q527.py <out.json> <page_dir> [<page_dir> ...]

Poses: shoulder abduction 90 + elbow flexion 90 (right), hip flexion 90 + abduction 30 (right). Per moved structure (right side)
and a neighbour that is not moved: the posed displacement of each nerve vertex minus that of the nearest neighbour vertex
(rest), median / 95th percentile in mm -- 0 = moves exactly with its neighbour; and the posed gap at the junctions
(roots-trunks, divisions-cords) vs rest.
"""
import base64
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q319"))
import verify_search_q319 as V  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

PAIRS = [("brachial_cord_lateral_r", "zan_axillary_artery_r"), ("brachial_cord_medial_r", "zan_axillary_artery_r"),
         ("brachial_trunk_superior_r", "brachial_div_superior_ant_r"), ("zan_roots_of_brachial_plexus_r", "scalenus_medius_r"),
         ("median_n_lateral_root_r", "zan_brachial_artery_r"), ("obturator_n_r", "zan_obturator_membrane_r")]
JUNC = [("zan_roots_of_brachial_plexus_r", "brachial_trunk_middle_r"), ("brachial_div_inferior_ant_r", "brachial_cord_medial_r"),
        ("brachial_div_superior_ant_r", "brachial_cord_lateral_r")]
POSES = {"shoulder_abd90_elbow90": {"shoulder_r": {"abd": 90}, "elbow_r": {"flex": 90}},
         "hip_flex90_abd30": {"hip_r": {"flex": 90, "abd": 30}}}


def live(pg, i):
    s = pg.evaluate("(i) => window.__q384.b64(i)", i)
    return None if s is None else np.frombuffer(base64.b64decode(s), np.float32).reshape(-1, 3).astype(np.float64)


def set_pose(pg, st):
    pg.evaluate("() => window.__poseApi.reset()")
    for jid, d in st.items():
        for k, v in d.items():
            pg.evaluate("(a) => window.__poseApi.set(a[0], a[1], a[2])", [jid, k, v])
    pg.wait_for_timeout(1200)


def main():
    out = {}
    with sync_playwright() as pw:
        for d in map(Path, sys.argv[2:]):
            srv, b, pg = V.open_page(pw, d, 1400, 900)
            try:
                pg.wait_for_function("() => window.__q339 && window.__poseApi && window.__q384", timeout=240000); pg.wait_for_timeout(2000)
                ids = sorted({k for p in PAIRS + JUNC for k in p})
                idx = pg.evaluate("ids => { const L = __q339.api().list(); return ids.map(i => L.findIndex(r => r.id === i)); }", ids)
                I = dict(zip(ids, idx))
                pg.evaluate("() => window.__poseApi.reset()"); pg.wait_for_timeout(800)
                rest = {k: live(pg, I[k]) for k in ids if I[k] >= 0}
                res = {}
                for pn, st in POSES.items():
                    set_pose(pg, st)
                    po = {k: live(pg, I[k]) for k in rest}
                    r = {}
                    for a, nb in PAIRS:
                        if a not in rest or nb not in rest or rest[a] is None or po[a] is None:
                            continue
                        _, ii = cKDTree(rest[nb]).query(rest[a])
                        rel = np.linalg.norm((po[a] - rest[a]) - (po[nb][ii] - rest[nb][ii]), axis=1)
                        r[f"{a}~{nb}"] = [round(float(np.median(rel)), 1), round(float(np.percentile(rel, 95)), 1),
                                          round(float(np.linalg.norm(po[a] - rest[a], axis=1).max()), 1)]
                    for a, c in JUNC:
                        if a in rest and c in rest:
                            g0 = float(cKDTree(rest[a]).query(rest[c])[0].min()); g1 = float(cKDTree(po[a]).query(po[c])[0].min())
                            r[f"gap {a}|{c}"] = [round(g0, 1), round(g1, 1)]
                    res[pn] = r
                out[d.parent.name + "/" + d.name] = res
            finally:
                b.close(); srv.terminate()
    Path(sys.argv[1]).write_text(json.dumps(out, indent=1))
    print("Q527_POSE_FOLLOW_DONE")


if __name__ == "__main__":
    main()
