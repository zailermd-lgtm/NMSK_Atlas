#!/usr/bin/env python3
"""Q564: measure Base · Female before and after the spacing correction (read only).

    python3 scripts/anatomy/q564/verify_spacing_q564.py --before ROOT --after ROOT [--json OUT]        (ROOT holds viewer_base_female and viewer_zan_atlas)

Spaces and overlap of the vertebrae, rib heads, rigidity of the moved bones, attachments (soft vertices within 1 mm of a bone), vertices inside bones, folded surfaces, nerve
roots and their foramina. Prints OK / FAIL lines; exit 1 on a FAIL."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / "scripts/anatomy/q564"), str(REPO / "scripts/anatomy/q560")]
import repair_collapsed_q560 as q560  # noqa: E402
import spine_q564 as sp  # noqa: E402
from conform_palm_q340 import dec  # noqa: E402

ROOTS = ["zan_anterior_root_of_spinal_nerve", "zan_posterior_root_of_spinal_nerve", "zan_spinal_ganglion"]


def mesh(E, blob, i):
    return trimesh.Trimesh(*dec(E[i], blob), process=False)


def foramina(E, blob):
    """{(upper level, side): centre of the intervertebral foramen} = the middle between the notch under the pedicle of the upper and the notch over the pedicle of the lower
    vertebra. The pedicle is found on a grid of cross rays behind the body; 'x' of the centre = middle of the pedicle's width"""
    out = {}; C = sp.column(E, blob, [l for l in sp.LEVELS if l[0] in "tl"])
    def notch(v, side):
        best = None
        for back in np.linspace(1.15, 1.9, 7):
            for lat in np.linspace(.55, 1.05, 6):
                o = v.c - v.ap * v.hd * back + sp.X * side * v.hw * lat; a, b = sp._hits(v.t, o - 60 * v.up, v.up), None
                if len(a) < 2:
                    continue
                s = [(a[k] - 60, a[k + 1] - 60) for k in range(0, len(a) - 1, 2)]; s = [q for q in s if q[0] < .6 * 15 and q[1] > -4 and 4 < q[1] - q[0] < 32]
                if s and (best is None or s[0][1] - s[0][0] < best[0]):
                    best = (s[0][1] - s[0][0], o, s[0])
        return best
    ls = list(C)
    for u, l in zip(ls[:-1], ls[1:]):
        for side, n in ((-1, "l"), (1, "r")):
            a, b = notch(C[u], side), notch(C[l], side)
            if a and b:
                out[(u, n)] = ((a[1] + C[u].up * a[2][0]) + (b[1] + C[l].up * b[2][1])) / 2
    return out


def components(V, F):
    lab = q560.pieces(V, F); return [V[lab == c] for c in np.unique(lab)]


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--before", required=True); ap.add_argument("--after", required=True); ap.add_argument("--json"); ap.add_argument("--no-fold", action="store_true"); a = ap.parse_args(argv)
    P = dict(before=sp.load(Path(a.before) / "viewer_base_female"), after=sp.load(Path(a.after) / "viewer_base_female"), male=sp.load(Path(a.before) / "viewer_zan_atlas")); rep, bad = {}, []

    def line(t, ok):
        print(f"  {'OK  ' if ok else 'FAIL'} {t}", flush=True); bad.extend([] if ok else [t])
    # --- spaces, overlap
    C = {k: sp.column(E, b) for k, (E, b, *_) in P.items()}; rows = {}
    for u, l in zip(sp.LEVELS[:-1], sp.LEVELS[1:]):
        rows[f"{u}/{l}"] = {k: dict(gap=[round(x, 2) for x in sp.gap(c[u], c[l])], overlap_mm3=round(sp.overlap_mm3(c[u].t, c[l].t), 1)) for k, c in C.items()}
        rows[f"{u}/{l}"]["her_ct"] = sp.HER_GAP.get(u); r = rows[f"{u}/{l}"]; print("  ", u, l, "her CT", r["her_ct"], {k: (v["gap"], v["overlap_mm3"]) for k, v in r.items() if isinstance(v, dict)})
    rep["levels"] = rows; rep["heights"] = {l: {k: [round(x, 1) for x in c[l].height()] for k, c in C.items()} for l in sp.LEVELS[:-1]}
    rep["lengths"] = {k: {n: round(float(np.linalg.norm(np.diff([c[l].c for l in ls], axis=0), axis=1).sum()), 1) for n, ls in (("T1-T12", sp.LEVELS[5:17]), ("L1-L5", sp.LEVELS[17:22]), ("T1-S1", sp.LEVELS[5:23]))} for k, c in C.items()}
    line("every space T4/5 - L4/5 within 1.5 mm of her own CT and > 2 mm", all(abs(r["after"]["gap"][3] - r["her_ct"]) < 1.5 and r["after"]["gap"][3] > 2 for r in rows.values() if r["her_ct"]))
    line("no body overlap at any level (front, middle, back > 0)", all(min(x for x in r["after"]["gap"] if x == x) > 0 for r in rows.values()))
    line("overlap of neighbouring vertebrae (facets) not above 60 mm3 and not above the page before / the source at the same level + 40",
         all(r["after"]["overlap_mm3"] <= 60 or r["after"]["overlap_mm3"] <= max(r["before"]["overlap_mm3"], r["male"]["overlap_mm3"]) + 40 for r in rows.values()))
    # --- bones: rigid, unmoved ones identical
    (E0, b0, *_), (E1, b1, *_) = P["before"], P["after"]; M = {}; worst = 0
    for i, m in E0.items():
        if m["sys"] == "bone" and (m["min"], m["span"]) != (E1[i]["min"], E1[i]["span"]):
            A, B = dec(m, b0)[0], dec(E1[i], b1)[0]; R, t = sp._kabsch(A, B, np.ones(len(A))); worst = max(worst, float(np.linalg.norm(A @ R.T + t - B, axis=1).max())); M[i] = np.linalg.norm(B - A, axis=1)
    rep["bones_moved_mm"] = {i: [round(float(d.mean()), 2), round(float(d.max()), 2)] for i, d in M.items()}; line(f"{len(M)} bones moved, each as a rigid body (worst residual {worst:.3f} mm)", len(M) == 28 and worst < .01)
    # --- rib heads
    rib = {}
    for n in range(2, 13):
        for s in "lr":
            i = f"zan_{sp.RIBS[n - 1]}_rib_{s}"; rib[f"{n}{s}"] = {}
            for k, (E, b, *_) in P.items():
                V = dec(E[i], b)[0]; V = V[np.abs(V[:, 0]) < np.abs(V[:, 0]).min() + 45]; rib[f"{n}{s}"][k] = [round(float(sp.signed(mesh(E, b, f"zan_vertebra_t{j}"), V).min()), 2) for j in (n - 1, n)]
    rep["rib_to_vertebrae_mm"] = rib; line("ribs 5 - 12: distance to the own vertebra not more than 0.5 mm larger than before", all(v["after"][1] <= max(0, v["before"][1]) + .5 for k, v in rib.items() if int(k[:-1]) > 4))
    # --- attachments and penetration
    ids = [i for i, m in E0.items() if m["sys"] != "bone" and (m["min"], m["span"], b0[m["vo"]:m["vo"] + 6 * m["vc"]]) != (E1[i]["min"], E1[i]["span"], b1[m["vo"]:m["vo"] + 6 * m["vc"]])]; refilled = {i for i in ids if ("disc_" in i and "disc_l4_l5" not in i or "nucleus_pulp" in i)}
    bones = {k: q560.Body(P[k][0], P[k][1], [i for i, m in P[k][0].items() if m["sys"] == "bone" and m["min"][1] + m["span"][1] > -60 and m["min"][1] < 620]) for k in ("before", "after")}; tr = {}
    V0 = {i: dec(E0[i], b0)[0] for i in ids}; V1 = {i: dec(E1[i], b1)[0] for i in ids}; F = {i: dec(E0[i], b0)[1] for i in ids}; Ps = {}
    for k, B in bones.items():
        pts, own = [], []
        for j, b in enumerate(B.V):
            t = B.mesh(b); p = np.vstack([t.vertices, trimesh.sample.sample_surface(t, int(max(100, t.area / 1.0)), seed=1)[0]]); pts.append(p); own.append(np.full(len(p), j))
        tr[k] = (cKDTree(np.vstack(pts)), np.concatenate(own), list(B.V))
    at, moved_off = {}, []
    for i in ids:
        if i in refilled:
            continue
        d0, j0 = tr["before"][0].query(V0[i], workers=4); k = d0 < 1.0
        if k.any():
            d1 = tr["after"][0].query(V1[i][k], workers=4)[0]; at[i] = (d0[k], d1)
    d1 = np.concatenate([x[1] for x in at.values()]); d0 = np.concatenate([x[0] for x in at.values()])
    rep["attachments"] = dict(vertices=int(len(d1)), within_1mm_after=round(float((d1 <= 1.0).mean()), 4), within_2mm_after=round(float((d1 <= 2.0).mean()), 4), max_mm=round(float(d1.max()), 2), median_before=round(float(np.median(d0)), 2), median_after=round(float(np.median(d1)), 2),
                              worst=sorted(((i, round(float(x[1].max()), 2), int((x[1] > 2).sum())) for i, x in at.items()), key=lambda q: -q[1])[:12])
    print("   attachments", rep["attachments"]); line("attachments: >= 99 % of the vertices within 1 mm of a bone stay within 1.5 mm", (d1 <= 1.5).mean() >= .99)
    dep = {}
    for i in ids:
        x, y = bones["before"].depth(V0[i]), bones["after"].depth(V1[i]); dep[i] = (int((x > .5).sum()), int((y > .5).sum()), round(float(max(0, x.max())), 2), round(float(max(0, y.max())), 2), len(x))
    rep["in_bone"] = dict(before=sum(v[0] for v in dep.values()), after=sum(v[1] for v in dep.values()), of=sum(v[4] for v in dep.values()), worse=sorted(((i, *v) for i, v in dep.items() if v[1] > v[0] + 3 and v[3] > v[2] + .5), key=lambda q: -q[4])[:25])
    print("   vertices > 0.5 mm inside a bone", rep["in_bone"]); line("vertices deeper than 0.5 mm inside a bone: not more than before + 5 %", rep["in_bone"]["after"] <= 1.05 * rep["in_bone"]["before"])
    # --- displacement per tissue group
    g = {}
    for i in ids:
        g.setdefault(E0[i]["sys"] + (" (refilled disc / nucleus)" if i in refilled else ""), []).append(np.linalg.norm(V1[i] - V0[i], axis=1))
    g["bone"] = list(M.values()); rep["displacement_mm"] = {k: dict(meshes=len(v), vertices=int(sum((x > .05).sum() for x in v)), **{n: round(float(f(np.concatenate([x[x > .05] for x in v]))), 1) for n, f in (("median", np.median), ("p95", lambda q: np.quantile(q, .95)), ("max", np.max))}) for k, v in g.items()}
    for k, v in rep["displacement_mm"].items():
        print("   moved", k, v)
    # --- folded surfaces
    if not a.no_fold:
        fo = {}
        for i in ids:
            if E0[i]["sys"] in ("fat",) or np.linalg.norm(V1[i] - V0[i], axis=1).max() < .5:
                continue
            f0, f1 = q560.fold(V0[i], F[i])[0], q560.fold(V1[i], F[i])[0]; f0, f1 = min(f0, 1 - f0), min(f1, 1 - f1); fo[i] = (round(f0, 3), round(f1, 3))
        rep["fold"] = dict(meshes=len(fo), worse=sorted(((i, *v) for i, v in fo.items() if v[1] > v[0] + .02), key=lambda q: q[1] - q[2])[:40], better=sorted(((i, *v) for i, v in fo.items() if v[1] < v[0] - .02), key=lambda q: q[2] - q[1])[:40])
        print("   folds worse", rep["fold"]["worse"]); print("   folds better", rep["fold"]["better"]); line("no mesh newly folded (share of the folded area + 0.05)", not [q for q in rep["fold"]["worse"] if q[2] > q[1] + .05])
    # --- nerve roots and foramina
    ro = {}
    for k in ("before", "after"):
        E, b = P[k][:2]; fm = foramina(E, b); ps = []
        for base in ROOTS:
            for s in "lr":
                if f"{base}_{s}" in E:
                    ps += [(f"{base[4:]}_{s} #{j}", s, c) for j, c in enumerate(components(*dec(E[f'{base}_{s}'], b)))]
        ps += [(i, i[-1], dec(m, b)[0]) for i, m in E.items() if i.startswith("lumbar_root_") or i.startswith("subcostal_n_") and i[:-1] == "subcostal_n_"]
        for n, s, c in ps:
            q = [(float(np.linalg.norm(c - p, axis=1).min()), f"{u}/{sp.LEVELS[sp.LEVELS.index(u) + 1]}") for (u, t), p in fm.items() if t == s]; ro.setdefault(n, {})[k] = (round(min(q)[0], 1), min(q)[1], dict((w, round(e, 1)) for e, w in q))
    rows = {n: dict(foramen=v["before"][1], before=v["before"][0], after=v["after"][2][v["before"][1]], nearest_after=v["after"][1]) for n, v in ro.items() if v["before"][0] < 15}; rep["roots"] = rows
    for n, v in sorted(rows.items(), key=lambda q: (sp.LEVELS.index(q[1]["foramen"].split("/")[0]), q[0])):
        print("   root", n, v)
    line(f"{len(rows)} nerve roots / ganglia near a foramen: same foramen, not more than 2 mm further from it", all(v["after"] <= v["before"] + 2 for v in rows.values()))
    if a.json:
        Path(a.json).write_text(json.dumps(rep, indent=1) + "\n")
    print(f"Q564_{'FAIL ' + str(len(bad)) if bad else 'OK'}"); return int(bool(bad))


if __name__ == "__main__":
    raise SystemExit(main())
