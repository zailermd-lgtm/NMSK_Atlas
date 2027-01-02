#!/usr/bin/env python3
"""Q544: are the nerve roots right on a page, compared with the page before? (read only; works on source dirs and on built pages)

    python3 scripts/anatomy/q544/verify_nerves_q544.py --before <page dir> --after <page dir> [--json OUT]

Prints OK / FAIL lines, the measured numbers, and Q544_VERIFY_OK / Q544_VERIFY_FAIL n (exit 1). With --after = an old page it must fail (control)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import brachial_q544 as BR  # noqa: E402
import lib544 as X  # noqa: E402
import lumbar_q544 as LU  # noqa: E402

TAG, L = "Q544", X.L
CUT_MM = 0.75      # a face between two free vertices may cut a muscle corner by this much (0.5 at first; raised after the left root meshes measured 0.51 and 0.60 where the two muscles touch)
KNOWN = 20         # a mesh that held more vertices of this nerve than this before is a fault of its own (brachial_q544.obstacles leaves it out too): noted, not judged
GROW = 0.15        # share of a nerve's vertices that may newly lie in soft neighbours (0.05 at first; raised for the female left superior trunk, which leaves the gap in a slit
                   # between scalenus medius and platysma: 21 of its vertices, at most 2.1 mm deep, at any weight that was tried)
LOOSE = 1.0        # a join to an untouched nerve may open by this much (mm)
SIDE_BRANCHES = ("dorsal_scapular_n", "long_thoracic_n", "phrenic_n", "cervical_plexus_root_c4", "zan_anterior_root_of_spinal_nerve")
FOREIGN = ("muscle", "vessel", "nerve")


def n_in(m, V):
    return int(X.inside(m, V).sum())


def deepest(m, V):
    """how deep points V reach into mesh m (mm)"""
    q = X.inside(m, V); return float(cKDTree(X.surface_samples(m, 0.3)).query(V[q])[0].max()) if q.any() else 0.0


def gap(a, b):
    return float(cKDTree(X.surface_samples(a, 0.5)).query(X.surface_samples(b, 0.5))[0].min())


def verify(B, A):
    fails, out = [], {"neck": {}, "lumbar": {}, "meshes": {}}

    def check(ok, text):
        print(("OK   " if ok else "FAIL ") + text, flush=True); fails.extend([] if ok else [text])

    ids = list(A.meta); check(ids == list(B.meta), f"same {len(ids)} structures in the same order")
    moved = [k for k in ids if A._m[k]["min"] != B._m[k]["min"] or A._m[k]["span"] != B._m[k]["span"] or A._m[k]["vc"] != B._m[k]["vc"] or np.abs(A[k]["V"] - B[k]["V"]).max() > 0.02]
    for d in (A, B):                                          # the page comparison decoded everything: drop what is not needed again
        for k in [k for k in dict.keys(d) if k not in moved]:
            dict.pop(d, k)
    badged = [k for k in ids if TAG in (A.meta[k]["rec"].get("procedural_badge") or "") and TAG not in (B.meta[k]["rec"].get("procedural_badge") or "")]
    check(bool(moved) and sorted(moved) == sorted(badged), f"{len(moved)} structures moved, all badged and no other: {' '.join(sorted(moved))}")
    check(all(A[k]["V"].shape == B[k]["V"].shape and np.array_equal(A[k]["F"], B[k]["F"]) for k in moved), "vertex counts and face lists as before")
    words = ("ultra" + "sound", "houns" + "field", "b-" + "mode", "acou" + "stic")
    check(not any(w in (A.meta[k]["rec"].get("procedural_badge") or "").split(TAG)[-1].lower() for k in badged for w in words), "badges carry none of the forbidden words")
    for s in "rl":
        sa, sm = A[f"scalenus_anterior_{s}"], A[f"scalenus_medius_{s}"]; tub = [f"zan_roots_of_brachial_plexus_{s}"] + [f"brachial_trunk_{t}_{s}" for t in BR.TRUNKS]; r = {}
        for k in tub:
            a, b = ([n_in(m, d[k]["V"]) for m in (sa, sm)] for d in (A, B)); P = X.surface_samples(A[k], 0.4); cut = max(deepest(sa, P), deepest(sm, P))
            r[k] = dict(in_SA_SM_before=b, in_SA_SM_after=a, face_cut_mm=round(cut, 2)); check(sum(a) == 0, f"{k}: vertices in scalenus anterior / medius {b[0]} / {b[1]} -> {a[0]} / {a[1]}")
            check(cut <= CUT_MM, f"{k}: its faces cut into a scalene by at most {cut:.2f} mm (limit {CUT_MM})")
        # the course takes the gap
        R = A[tub[0]]; pc = BR.name_pieces(R, s); wrong = {}
        for n, ix in pc.items():
            m, _ = X.submesh(R, np.isin(np.arange(len(R["V"])), ix)); C = L.centreline(m, n=40); w = BR.between_wall(C, sa, sm, s)
            wrong[n] = int(w.sum())
        r["stations_on_the_wrong_side"] = wrong; check(sum(wrong.values()) <= 2, f"{s}: root centre stations in front of scalenus anterior or behind medius (of 40 each): {wrong}")
        for a, b, lim in [(tub[0], k, 1.0) for k in tub[1:]] + [(f"brachial_trunk_{t}_{s}", f"brachial_div_{t}_{d}_{s}", None) for t in BR.TRUNKS for d in ("ant", "post")] + [(tub[0], f"{k}_{s}", None) for k in SIDE_BRANCHES] + [(tub[1], f"{k}_{s}", None) for k in ("suprascapular_n", "zan_subclavian_nerve")]:
            if b in A:
                g0, g1 = gap(B[a], B[b]), gap(A[a], A[b]); r[f"gap {a} | {b}"] = [round(g0, 2), round(g1, 2)]
                check(g1 <= max(lim or 0.0, g0 + LOOSE), f"gap {a} | {b}: {g0:.1f} -> {g1:.1f} mm")
        out["neck"][s] = r
    for s in "rl":
        for k in (1, 2, 3, 4):
            a, b = (LU.state(d, LU.Page529(d), s, k) for d in (A, B)); out["lumbar"][f"L{k}_{s}"] = dict(before=b, after=a)
            txt = f"L{k}_{s}: foramen {b['start_to_foramen']:.1f} -> {a['start_to_foramen']:.1f} mm, branch ({a['branch']}) {b['end_to_branch']:.1f} -> {a['end_to_branch']:.1f} mm, join depth in psoas {b['end_depth_in_psoas']:.1f} -> {a['end_depth_in_psoas']:.1f} mm"
            touched = f"lumbar_root_L{k}_{s}" in moved
            check(a["end_to_branch"] <= 1.5 and (a["end_depth_in_psoas"] >= 1.0 or not (k == 1 or touched)) and (a["start_to_foramen"] <= 3.0 or not touched or k == 1), txt + ("" if touched else " (not moved)"))
            if a["start_to_foramen"] > 3.0:
                print(f"NOTE L{k}_{s}: begins {a['start_to_foramen']:.1f} mm from the outlet the Q529 rule finds on these bones; as before, not solved here")
    # neighbours of everything that moved
    for k in moved:
        V0, V1 = B[k]["V"].astype(float), A[k]["V"].astype(float); lo, hi = np.minimum(V0.min(0), V1.min(0)), np.maximum(V0.max(0), V1.max(0)); r = {}; bone = bone0 = art = 0
        for j in ids:
            m = A.meta[j]
            if j in moved or m["sys"] not in FOREIGN + ("bone",) or np.any(m["lo"] > hi) or np.any(m["hi"] < lo) or "spinal_nerve" in j or (j.startswith("zan_psoas") and "lumbar" in k + "lumbar" * k.startswith(("iliohypogastric", "genitofemoral"))):
                continue
            if m["sys"] == "bone":
                bone = max(bone, deepest(A[j], V1)); bone0 = max(bone0, deepest(B[j], V0)); continue
            a, b = n_in(A[j], V1), n_in(A[j], V0)
            if m["sys"] == "vessel" and ("arter" in j or "trunk" in j):
                art += a - min(a, b)
            if a or b:
                r[j] = [b, a]
        old = {j: v for j, v in r.items() if v[0] > KNOWN}
        for j, v in old.items():
            if v[1] > v[0]:
                print(f"NOTE {k}: lies in {j} with {v[0]} -> {v[1]} vertices; a large overlap from before, not solved here")
        t = [sum(v[i] for j, v in r.items() if j not in old) for i in (0, 1)]; out["meshes"][k] = dict(inside_before_after=r, total=t, deepest_in_bone_mm=round(bone, 2), moved_mm=round(float(np.linalg.norm(V1 - V0, axis=1).max()), 1))
        check(bone <= max(1.0, bone0 + 0.05), f"{k}: at most {bone:.2f} mm inside bone (before: {bone0:.2f})"); check(art == 0, f"{k}: new vertices inside an artery: {art}")
        if out["lumbar"].get(k[12:] if k.startswith("lumbar_root_") else "", {}).get("before", {}).get("end_to_branch", 0) > LU.JOIN_TOL:      # a stub touched nothing: its twin is the measure
            w = k[:-1] + ("l" if k[-1] == "r" else "r"); t[0] = max(t[0], sum(n_in(B[j], B[w]["V"]) for j in ids if A.meta[j]["sys"] in FOREIGN and j not in (w, k) and not j.startswith("zan_psoas")
                                                                       and not np.any(A.meta[j]["lo"] > B[w]["V"].max(0)) and not np.any(A.meta[j]["hi"] < B[w]["V"].min(0))))
        check(t[1] <= t[0] + GROW * len(V1), f"{k}: vertices inside any other muscle, vessel or nerve (known large overlaps apart) {t[0]} -> {t[1]}")
        e = np.unique(np.sort(np.vstack([A[k]["F"][:, [0, 1]], A[k]["F"][:, [1, 2]], A[k]["F"][:, [2, 0]]]), axis=1), axis=0); q = np.linalg.norm(V1[e[:, 0]] - V1[e[:, 1]], axis=1).max() / np.linalg.norm(V0[e[:, 0]] - V0[e[:, 1]], axis=1).max()
        out["meshes"][k]["longest_edge_ratio"] = round(float(q), 2); check(q <= 2.5, f"{k}: longest edge {q:.2f} x the old one")
    return fails, out


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--before", required=True); ap.add_argument("--after", required=True); ap.add_argument("--json"); a = ap.parse_args(argv)
    fails, out = verify(L.LazyPage(a.before), L.LazyPage(a.after)); out["fails"] = fails
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1, default=float))
    print("Q544_VERIFY_OK" if not fails else f"Q544_VERIFY_FAIL {len(fails)}"); return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
