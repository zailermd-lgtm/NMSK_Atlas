#!/usr/bin/env python3
"""Q529: numbers of the lumbar roots and the posterior cutaneous nerve of the forearm on a Base page (read-only).

    python3 scripts/anatomy/q529/measure_q529.py <page_dir> <out.json>

Roots (Q259/Q529 tubes: rings of 10 vertices, ring centres = the course): length, foramen-to-psoas arc length (start of the course to
its first point inside psoas major, winding > 0.5), fraction of the course in psoas, vertices inside bone (winding > 0.5 against
every bone whose box is near), end-to-branch distance (course end to the nearest vertex of the branch meshes of that level).
Forearm nerve: faces, vertices, course length, median / min distance to the posterior forearm skin, vertices inside bone; PFCN
faces left at |x| > 150 mm.
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q388"))
import lib388 as L  # noqa: E402

CONTRIB = {"T12": ("iliohypogastric_n",), "L1": ("iliohypogastric_n", "ilioinguinal_n", "genitofemoral_n"),
           "L2": ("genitofemoral_n", "lateral_femoral_cutaneous_n", "femoral_n", "obturator_n"),
           "L3": ("lateral_femoral_cutaneous_n", "femoral_n", "obturator_n"), "L4": ("femoral_n", "obturator_n", "lumbosacral_trunk")}
P = L.LazyPage(sys.argv[1])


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


def bones_near(V, pad=3.0):
    lo, hi = V.min(0) - pad, V.max(0) + pad
    return [k for k, m in P.meta.items() if m["sys"] == "bone" and np.all(m["lo"] <= hi) and np.all(m["hi"] >= lo)]


out = {}
for s in ("r", "l"):
    for lv in ("T12", "L1", "L2", "L3", "L4"):
        k = f"lumbar_root_{lv}_{s}"
        if k not in P:
            out[k] = None; continue
        V = P[k]["V"].astype(float)
        C = V[:-2].reshape(-1, 10, 3).mean(1)
        seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
        ins = inside(f"zan_psoas_major_{s}", C)
        vb = sum(int(inside(b, V).sum()) for b in bones_near(V))
        br = [f"{b}_{s}" for b in CONTRIB[lv] if f"{b}_{s}" in P]
        dj = min(float(cKDTree(P[b]["V"]).query(C[-1])[0]) for b in br) if br else None
        out[k] = dict(length_mm=r1(seg[-1]), start=[r1(x) for x in C[0]], end=[r1(x) for x in C[-1]],
                      foramen_to_psoas_mm=r1(seg[np.argmax(ins)]) if ins.any() else None, course_in_psoas=r1(ins.mean()),
                      verts_in_bone=vb, vertices=int(len(V)), end_to_branch_mm=r1(dj), q529="Q529" in (P.meta[k]["rec"].get("procedural_badge") or ""))
    k = f"posterior_cutaneous_n_forearm_{s}"
    if k in P:
        V = P[k]["V"].astype(float)
        sk = f"zan_skin_posterior_region_of_forearm_{s}"
        d = cKDTree(P[sk]["V"]).query(V)[0] if sk in P else None
        C = L.centreline(P[k], 60)
        vb = sum(int(inside(b, V).sum()) for b in bones_near(V))
        out[k] = dict(faces=int(len(P[k]["F"])), vertices=int(len(V)), length_mm=r1(np.linalg.norm(np.diff(C, axis=0), axis=1).sum()),
                      skin_dist_median_mm=r1(np.median(d)) if d is not None else None, skin_dist_min_mm=r1(d.min()) if d is not None else None,
                      verts_in_bone=vb, y_range=[r1(V[:, 1].min()), r1(V[:, 1].max())])
    m = P[f"posterior_femoral_cutaneous_n_{s}"]
    cen = m["V"][m["F"]].mean(1)
    out[f"posterior_femoral_cutaneous_n_{s}"] = dict(faces=int(len(m["F"])), faces_at_abs_x_gt_150=int((np.abs(cen[:, 0]) > 150).sum()))
Path(sys.argv[2]).write_text(json.dumps(out, indent=1))
print("Q529_MEASURE_DONE", sys.argv[1])
for k, v in out.items():
    print(" ", k, v)
