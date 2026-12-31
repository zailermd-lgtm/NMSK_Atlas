#!/usr/bin/env python3
"""Q539: measurements behind the two corrections of this round (Base pages, read only).

    python3 scripts/anatomy/q539/measure_q539.py <root with the page dirs> [--json out.json]

A. "Levator ani" (levator_ani_<s>) against its neighbours: bounding box, sheet thickness (2 x volume / area), distance of its vertices
   to the surface of obturator internus, iliococcygeus and pubococcygeus, and to the rule-based Q248 band tendinous_arch_levator_ani_<s>.
B. Every connected component (faces joined over shared or coincident vertices) of the two merged septum meshes against the meshes that
   carry the same structure on their own: vertex -> surface distance both ways, and against the mirrored left mesh.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

REPO = Path(__file__).resolve().parents[3]
for p in ("scripts/anatomy/q388", "scripts/anatomy/q340"):
    sys.path.insert(0, str(REPO / p))
from conform_palm_q340 import read_page, stem_of, dec  # noqa: E402

DIRS = {"base_m": "viewer_zan_atlas", "base_f": "viewer_base_female"}
SEPTA = {"lateral_intermuscular_septum_r": "lateral", "posterior_intermuscular_septum_leg_r": "leg"}


def components(V, F, tol=1e-3):
    """vertex index arrays of the connected components; vertices closer than tol are one vertex (seams)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    e = np.vstack([F[:, [0, 1]], F[:, [1, 2]]] + ([cKDTree(V).query_pairs(tol, output_type="ndarray")]))
    n = len(V)
    _, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n)), directed=False)
    return [np.where(lab == i)[0] for i in range(lab.max() + 1)]


def surf(P, V, F):
    return trimesh.proximity.closest_point(trimesh.Trimesh(V, F, process=False), P)[1]


def st(d):
    return dict(median=round(float(np.median(d)), 2), p95=round(float(np.percentile(d, 95)), 2), max=round(float(d.max()), 2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root"); ap.add_argument("--json")
    a = ap.parse_args()
    out = {}
    for key, d in DIRS.items():
        d = Path(a.root) / d
        man, blob, _ = read_page(d, stem_of(d))
        E = {m["id"]: m for m in man["meshes"]}
        G = lambda i: dec(E[i], blob)
        o = out[key] = {"arch": {}, "septa": {}}
        for s in "rl":
            V, F = G(f"levator_ani_{s}")
            T = trimesh.Trimesh(V, F, process=True)
            ev = np.linalg.eigh(np.cov(V.T))[1]
            ext = np.ptp((V - V.mean(0)) @ ev, axis=0)
            r = dict(vertices=len(V), area_mm2=round(T.area), volume_mm3=round(abs(T.volume)), principal_extent_mm=[round(float(x), 1) for x in ext[::-1]], components=len(components(V, F)))
            for n in (f"obturator_internus_{s}", f"zan_iliococcygeus_muscle_{s}", f"zan_pubococcygeus_muscle_{s}", f"coccygeus_{s}", f"tendinous_arch_levator_ani_{s}"):
                if n in E:
                    r["to_" + n] = st(surf(V, *G(n)))
            n = f"tendinous_arch_levator_ani_{s}"
            if n in E:
                Vr, Fr = G(n)
                r["rule_band_to_source_band"] = st(surf(Vr, V, F))
                r["rule_band_to_iliococcygeus"] = st(surf(Vr, *G(f"zan_iliococcygeus_muscle_{s}")))
                r["rule_band_to_obturator_internus"] = st(surf(Vr, *G(f"obturator_internus_{s}")))
            I, _ = G(f"zan_iliococcygeus_muscle_{s}")
            r["iliococcygeus_vertices_within_2mm_of_source_band"] = int((surf(I, V, F) < 2).sum())
            if n in E:
                r["iliococcygeus_vertices_within_2mm_of_rule_band"] = int((surf(I, *G(n)) < 2).sum())
            o["arch"][s] = r
        o["ids_like_levator"] = [i for i in E if any(x in i for x in ("coccyg", "rectalis", "analis", "levator_ani", "tendinous_arch"))]
        septal = [i for i in E if "sept" in i and E[i]["sys"] == "fascia" or "intermuscular" in i]
        o["septum_ids"] = {i: [E[i]["name"], E[i]["vc"]] for i in septal}
        for sid in SEPTA:
            V, F = G(sid)
            rows = []
            for c in components(V, F):
                m = np.isin(F, c).all(1)
                Vc = V[c]; mp = -np.ones(len(V), int); mp[c] = np.arange(len(c)); Fc = mp[F[m]]
                row = dict(vertices=len(c), faces=int(m.sum()), first=int(c.min()), last=int(c.max()), lo=[round(float(x), 1) for x in Vc.min(0)], hi=[round(float(x), 1) for x in Vc.max(0)], match={})
                for n in septal:
                    if n == sid or n.endswith("_l"):
                        continue
                    Vn, Fn = G(n)
                    if np.any(Vn.min(0) - 10 > Vc.max(0)) or np.any(Vn.max(0) + 10 < Vc.min(0)):
                        continue
                    dn, ix = cKDTree(Vn).query(Vc)
                    row["match"][n] = dict(vertex_to_surface=st(surf(Vc, Vn, Fn)), vertex_to_vertex=st(dn), distinct_partners=int(len(set(ix))), other_vertices=len(Vn), other_to_this=st(surf(Vn, Vc, Fc)))
                rows.append(row)
            o["septa"][sid] = rows
    s = json.dumps(out, indent=1)
    if a.json:
        Path(a.json).write_text(s)
    print(s)


if __name__ == "__main__":
    main()
