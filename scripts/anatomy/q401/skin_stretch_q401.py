#!/usr/bin/env python3
"""Q401 guard: the skin pieces whose pose weights a round changed must not tear or fold more than before.

    python3 scripts/anatomy/q401/skin_stretch_q401.py --page-dir DIR --before RIG0.json --after RIG1.json [--json OUT]

For every skin piece whose weights differ between the two rigs, in the arm poses (abduction 90 / 120, flexion 120 both arms;
abduction 90 + flexion 30 with the elbow at 120), posed by the numpy port of the page's rig (pose_replica_q384):
  stretch   edge length posed / rest: the largest, the 99.9th percentile, the edges stretched over 1.5x / compressed under 0.5x
  flips     faces whose posed normal points against the rest normal carried by the rigid motion fitted (Kabsch) to the rest ->
            posed positions of the piece's vertices within 12 mm of the face (a fold of the sheet, not a turn of the whole patch)
  seam gap  border vertices of different skin pieces that coincide at rest (<= 0.05 mm): the distance between them posed (a tear)
Q403: the poses include the rig's pose-space correctives (pose_replica_q384 cor_apply); the pieces checked are the re-weighted ones
plus every skin piece a corrective of the AFTER rig moves.
Verdict Q401_SKIN_STRETCH_OK when, in every pose: the largest stretch is not above before x 1.05 (or <= 2), the flipped faces are
not more than before + max(5, 2 %), and the largest seam gap is <= 0.5 mm or not above before + 0.05 mm. Reads only."""
from __future__ import annotations

import argparse, json, sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
for p in ("q394", "q384", "q241", "q398"):
    sys.path.insert(0, str(HERE.parent / p))
import under_skin_q394 as U  # noqa: E402
import pose_replica_q384 as PR  # noqa: E402
import pose_metrics_q384 as PM  # noqa: E402

POSES = {
    "abd90": {"j": {"shoulder_l": {"abd": 90}, "shoulder_r": {"abd": 90}}},
    "abd120": {"j": {"shoulder_l": {"abd": 120}, "shoulder_r": {"abd": 120}}},
    "flex120": {"j": {"shoulder_l": {"flex": 120}, "shoulder_r": {"flex": 120}}},
    "arm_r": {"j": {"shoulder_r": {"abd": 90, "flex": 30}, "elbow_r": {"flex": 120}}},
}
RING = 12.0


def edges(F):
    e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); e.sort(1)
    return np.unique(e, axis=0)


def flips(V0, V1, F):
    n0 = np.cross(V0[F[:, 1]] - V0[F[:, 0]], V0[F[:, 2]] - V0[F[:, 0]])
    n1 = np.cross(V1[F[:, 1]] - V1[F[:, 0]], V1[F[:, 2]] - V1[F[:, 0]])
    a0 = np.linalg.norm(n0, axis=1); a1 = np.linalg.norm(n1, axis=1)
    c0 = V0[F].mean(1); tr = cKDTree(V0)
    bad = 0
    for i in np.where(a0 > 1e-8)[0]:
        nb = tr.query_ball_point(c0[i], RING)
        if len(nb) < 4:
            nb = tr.query(c0[i], k=min(6, len(V0)))[1]
        A = V0[nb] - V0[nb].mean(0); B = V1[nb] - V1[nb].mean(0)
        u, _, vt = np.linalg.svd(A.T @ B)
        dd = np.sign(np.linalg.det(u @ vt))
        Rm = (u @ np.diag([1, 1, dd]) @ vt).T
        bad += int((Rm @ n0[i]) @ n1[i] < 0 or a1[i] < 1e-3 * a0[i])
    return bad


def measure(pg, rig_path, ids):
    rig, blob = PR.load_rig(rig_path)
    S = [dict(idx=i, id=k, v=pg.V[k]) for i, k in enumerate(pg.ids)]
    W = PR.decode_all(rig, blob, S); blend = PR.blend_of(rig)
    skin = pg.skin_ids
    pairs = PM.border_pairs([(i, pg.V[k]) for i, k in enumerate(skin)])
    out = {}
    for pn, st in POSES.items():
        M = U.fk(rig, st)
        pos = {}
        for i, k in enumerate(skin):
            o = W[pg.idx[k]]; v = pg.V[k]
            pos[i] = v @ M[o[1]][:3, :3].T + M[o[1]][:3, 3] if o[0] == "rigid" else blend(PR.cor_apply(M, pg.idx[k], v), o[1], o[2], M)
        r = []; fl = 0
        for k in ids:
            i = skin.index(k); F = pg.F[k]; E = edges(F); V0 = pg.V[k]; V1 = pos[i]
            l0 = np.linalg.norm(V0[E[:, 0]] - V0[E[:, 1]], axis=1); l1 = np.linalg.norm(V1[E[:, 0]] - V1[E[:, 1]], axis=1)
            r.append(l1 / np.maximum(l0, 1e-6)); fl += flips(V0, V1, F)
        r = np.concatenate(r)
        g = PM.gaps(pos, pairs)
        sel = np.isin(pairs[0], [skin.index(k) for k in ids]) | np.isin(pairs[2], [skin.index(k) for k in ids])
        out[pn] = dict(stretch_max=round(float(r.max()), 3), stretch_p999=round(float(np.percentile(r, 99.9)), 3),
                       over_1_5=int((r > 1.5).sum()), under_0_5=int((r < 0.5).sum()), edges=len(r), flips=fl,
                       seam_gap_max=round(float(g[sel].max()) if sel.any() else 0.0, 3), seam_pairs=int(sel.sum()))
    return out, W


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--page-dir", required=True)
    ap.add_argument("--before", required=True)
    ap.add_argument("--after", required=True)
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    pg = U.Page(a.page_dir, a.after, None)
    r0, b0 = PR.load_rig(a.before); r1, b1 = PR.load_rig(a.after)
    S = [dict(idx=i, id=k, v=pg.V[k]) for i, k in enumerate(pg.ids)]
    W0 = PR.decode_all(r0, b0, S); W1 = PR.decode_all(r1, b1, S)
    nseg = max(len(r0["segs"]), len(r1["segs"]))      # Q402: a rig with helper segments has more
    import rig_q398 as RQ
    ids = [k for k in pg.skin_ids if np.abs(RQ.dense_of(W0[pg.idx[k]], len(pg.V[k]), nseg) - RQ.dense_of(W1[pg.idx[k]], len(pg.V[k]), nseg)).max() > 1e-6]
    cor = {e[0] for c in (r1.get("correctives") or []) + (r1.get("correctives_1d") or []) for e in c["ent"]}      # Q403: + the skin pieces a pose-space corrective moves
    ids += [k for k in pg.skin_ids if pg.idx[k] in cor and k not in ids]
    print(f"Q401 skin stretch: {pg.d.name}, {len(ids)} skin pieces re-weighted", flush=True)
    m0, _ = measure(pg, a.before, ids); m1, _ = measure(pg, a.after, ids)
    bad = []
    for pn in POSES:
        x, y = m0[pn], m1[pn]
        ok_s = y["stretch_max"] <= max(2.0, 1.05 * x["stretch_max"])
        ok_f = y["flips"] <= x["flips"] + max(5, int(0.02 * x["flips"]))
        ok_g = y["seam_gap_max"] <= 0.5 or y["seam_gap_max"] <= x["seam_gap_max"] + 0.05
        print(f"  {'OK  ' if ok_s and ok_f and ok_g else 'FAIL'} {pn:8s} stretch max {x['stretch_max']:7.2f} -> {y['stretch_max']:7.2f}, "
              f"p99.9 {x['stretch_p999']:6.2f} -> {y['stretch_p999']:6.2f}, >1.5x {x['over_1_5']} -> {y['over_1_5']}, <0.5x {x['under_0_5']} -> "
              f"{y['under_0_5']} (of {y['edges']} edges); flipped faces {x['flips']} -> {y['flips']}; seam gap max {x['seam_gap_max']:.3f} -> "
              f"{y['seam_gap_max']:.3f} mm ({y['seam_pairs']} pairs)", flush=True)
        if not (ok_s and ok_f and ok_g):
            bad.append(pn)
    if a.json:
        Path(a.json).write_text(json.dumps(dict(page=pg.d.name, pieces=ids, before=m0, after=m1, failed=bad), indent=1) + "\n")
    print(("Q401_SKIN_STRETCH_OK" if not bad else "Q401_SKIN_STRETCH_FAIL") + f" {pg.d.name}: {len(ids)} pieces, poses failed {bad}")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
