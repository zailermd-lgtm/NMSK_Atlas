#!/usr/bin/env python3
"""Q527: the seven Q517/Q521 plexus errors measured on a Base page (read-only; frame mm, +y up, +z anterior, +x body right).

    python3 scripts/anatomy/q527/measure_plexus_q527.py <page_dir> <out.json>

Per side:
 1 trunks: proximal-end distance to the interscalene groove point g(y) (patch rule's groove); stations of each trunk's
   centreline within 8 mm of both scalenes and inside neither (Q517 metric); vertices inside SA / SM / bone.
 2 lateral cord vs axillary artery 2nd part: offset in the artery frame (angle 0 lateral, 90 posterior, +-180 medial),
   centre distance; vertices inside the artery.
 3 medial cord: distal reach along the artery (station index of its nearest artery point vs the 2nd part's range), angle.
 4 lumbar roots L1-L4: mesh present?
 5 PFCN: faces of its components whose centre lies in the forearm (|x| > 150 mm, y between wrist and elbow).
 6 obturator: vertices inside the hip bone.
 7 median (lateral-root mesh): arm-stretch centreline inside biceps (mm), vertices inside biceps.
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q388"))
sys.path.insert(0, str(HERE))
import lib388 as L  # noqa: E402
import patch_plexus_q527 as PQ  # noqa: E402

P = L.LazyPage(sys.argv[1])
SG = {"r": 1.0, "l": -1.0}


def r1(x):
    return None if x is None else round(float(x), 1)


def inside(k, pts):
    m = P[k]
    lo, hi = m["V"].min(0) - 1, m["V"].max(0) + 1
    box = np.all((pts >= lo) & (pts <= hi), axis=1)
    out = np.zeros(len(pts), bool)
    if box.any():
        out[box] = np.abs(L.winding(m["V"], m["F"], pts[box])) > 0.5
    return out


out = {}
for s in ("r", "l"):
    sg = SG[s]; R = {}
    SA, SM = f"scalenus_anterior_{s}", f"scalenus_medius_{s}"
    G = PQ.groove_curve(P, s)
    gp = lambda y: np.array([np.interp(y, G[:, 0], G[:, 1]), y, np.interp(y, G[:, 0], G[:, 2])])
    for t in ("superior", "middle", "inferior"):
        k = f"brachial_trunk_{t}_{s}"
        C = L.centreline(P[k], 30)
        if sg * C[0, 0] > sg * C[-1, 0]:
            C = C[::-1]
        dA = cKDTree(P[SA]["V"]).query(C)[0]; dM = cKDTree(P[SM]["V"]).query(C)[0]
        inS, inM = inside(SA, C), inside(SM, C)
        groove = (~inS) & (~inM) & (dA <= 8) & (dM <= 8)
        V = P[k]["V"]
        R[f"trunk_{t}"] = {"prox_end": [r1(x) for x in C[0]], "prox_to_groove_mm": r1(np.linalg.norm(C[0] - gp(C[0, 1]))),
                           "stations_in_groove": f"{int(groove.sum())}/{len(C)}",
                           "verts_in_SA": int(inside(SA, V).sum()), "verts_in_SM": int(inside(SM, V).sum()),
                           "verts_in_rib1_clav": int(inside(f"zan_first_rib_{s}", V).sum() + inside(f"clavicle_{s}", V).sum())}
    Rv = P[f"zan_roots_of_brachial_plexus_{s}"]["V"]
    R["roots_verts_in_SA_SM_rib1"] = [int(inside(SA, Rv).sum()), int(inside(SM, Rv).sum()), int(inside(f"zan_first_rib_{s}", Rv).sum())]
    # cords
    A, T, Pz, Lt, ra, idx = PQ.artery_frame(P, s)
    Am = P[f"zan_axillary_artery_{s}"]
    R["artery_2nd_part_stations"] = [int(idx.min()), int(idx.max())] if len(idx) else None
    for c in ("lateral", "medial", "posterior"):
        m = P[f"brachial_cord_{c}_{s}"]; V = m["V"]
        kd = cKDTree(A)
        d, ii = kd.query(V)
        rel = V - A[ii]
        lat = np.einsum("ij,ij->i", rel, Lt[ii]); post = np.einsum("ij,ij->i", rel, Pz[ii])
        in2 = np.isin(ii, idx) if len(idx) else np.zeros(len(V), bool)
        rec = {"reach_station": int(ii.max()), "verts_in_artery": int(inside(f"zan_axillary_artery_{s}", V).sum())}
        if in2.any():
            o = np.c_[lat[in2].mean(), post[in2].mean()]
            # per-station centroid offset in the 2nd part
            cen = []
            for k in np.unique(ii[in2]):
                sel = ii == k
                cen.append((lat[sel].mean(), post[sel].mean()))
            cen = np.array(cen)
            ang = np.degrees(np.arctan2(cen[:, 1], cen[:, 0]))
            R_ = np.hypot(cen[:, 0], cen[:, 1])
            rec.update({"stations_along_2nd_part": f"{len(cen)}/{len(idx)}", "angle_deg_median": r1(np.median(ang)),
                        "centre_dist_mm_median": r1(np.median(R_)), "lateral_mm": r1(np.median(cen[:, 0])), "posterior_mm": r1(np.median(cen[:, 1]))})
        else:
            rec["stations_along_2nd_part"] = f"0/{len(idx)}"
        R[f"cord_{c}"] = rec
    # lumbar roots
    R["lumbar_roots_present"] = {lv: (f"lumbar_root_{lv}_{s}" in P) for lv in ("T12", "L1", "L2", "L3", "L4")}
    # PFCN forearm
    import trimesh
    m = P[f"posterior_femoral_cutaneous_n_{s}"]
    M = trimesh.Trimesh(m["V"], m["F"], process=False)
    cc = trimesh.graph.connected_components(M.face_adjacency, min_len=1)
    fa = 0
    for c in cc:
        cen = m["V"][np.unique(m["F"][c])].mean(0)
        if abs(cen[0]) > 150:
            fa += len(c)
    R["pfcn_forearm_faces"] = f"{fa}/{len(m['F'])}"
    # obturator
    R["obturator_verts_in_hip_bone"] = int(inside(f"hip_bone_{s}", P[f"obturator_n_{s}"]["V"]).sum())
    # median vs biceps
    hum = P[f"humerus_{s}"]["V"]; bb = f"biceps_brachii_{s}"
    C = L.centreline(P[f"median_n_lateral_root_{s}"], 120)
    yie = hum[:, 1].min() + 25
    arm = C[(C[:, 1] > yie + 40) & (C[:, 1] < hum[:, 1].max() - 40)]
    w = inside(bb, arm)
    seg = float(np.linalg.norm(np.diff(arm, axis=0), axis=1).mean()) if len(arm) > 1 else 0
    Vm = P[f"median_n_lateral_root_{s}"]["V"]
    R["median_arm_centre_in_biceps_mm"] = r1(w.sum() * seg)
    R["median_verts_in_biceps"] = int(inside(bb, Vm).sum())
    out[s] = R
Path(sys.argv[2]).write_text(json.dumps(out, indent=1))
print("Q527_MEASURE_DONE", sys.argv[1])
