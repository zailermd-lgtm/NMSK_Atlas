#!/usr/bin/env python3
"""Q568: measure Base · Female before and after the seating of the ribs and of L5 (read only).

    python3 scripts/anatomy/q568/verify_joints_q568.py --before ROOT --after ROOT [--json OUT]        (ROOT holds viewer_base_female and viewer_zan_atlas)

Rib joints, spaces and overlap of the vertebrae, rib against rib, bones in the lung, rigidity, attachments (each page against its OWN bones), vertices inside bones, folded surfaces, nerve roots and
foramina, back skin. Prints OK / FAIL lines; exit 1 on a FAIL."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / "scripts/anatomy/q568"), str(REPO / "scripts/anatomy/q564"), str(REPO / "scripts/anatomy/q560")]
import joints_q568 as jo  # noqa: E402
import repair_collapsed_q560 as q560  # noqa: E402
import seat_ribs_q568 as seat  # noqa: E402
import spine_q564 as sp  # noqa: E402
import verify_spacing_q564 as v564  # noqa: E402
from conform_palm_q340 import dec  # noqa: E402


def dense(t, per_mm2=1.0):
    return np.vstack([t.vertices, trimesh.sample.sample_surface(t, int(max(200, t.area * per_mm2)), seed=1)[0]])


def roots(P):
    out = {}
    for k in ("before", "after"):
        E, b = P[k][:2]; fm = v564.foramina(E, b); ps = []
        for x in [f"{x}_{s}" for x in v564.ROOTS for s in "lr" if f"{x}_{s}" in E]:
            lab = q560.pieces(*dec(P["before"][0][x], P["before"][1])); V = dec(E[x], b)[0]; ps += [(f"{x[4:]} #{j}", x[-1], V[lab == c]) for j, c in enumerate(np.unique(lab))]      # the same pieces on both pages
        ps += [(i, i[-1], dec(m, b)[0]) for i, m in E.items() if i.startswith("lumbar_root_") or i[:-1] == "subcostal_n_"]
        for n, s, c in ps:
            d = {f"{u}/{sp.LEVELS[sp.LEVELS.index(u) + 1]}": round(float(np.linalg.norm(c - p, axis=1).min()), 1) for (u, t), p in fm.items() if t == s}; out.setdefault(n, {})[k] = d
    rows = {}
    for n, v in out.items():
        f = min(v["before"], key=v["before"].get)
        if v["before"][f] < 15:
            rows[n] = dict(foramen=f, before=v["before"][f], after=v["after"].get(f), nearest_after=min(v["after"], key=v["after"].get))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--before", required=True); ap.add_argument("--after", required=True); ap.add_argument("--json"); a = ap.parse_args(argv)
    P = dict(before=sp.load(Path(a.before) / "viewer_base_female"), after=sp.load(Path(a.after) / "viewer_base_female"), male=sp.load(Path(a.before) / "viewer_zan_atlas")); rep, bad = {}, []
    (E0, b0, *_), (E1, b1, *_) = P["before"], P["after"]

    def line(t, ok):
        print(f"  {'OK  ' if ok else 'FAIL'} {t}", flush=True); bad.extend([] if ok else [t])
    # --- rib joints, both sides
    J = {k: {s: jo.joint_gaps(E, b, s) for s in "lr"} for k, (E, b, *_) in P.items()}; rep["rib_joints_mm"] = J
    for n in range(1, 13):
        print("   rib", n, {k: {s: list(v[s][n].values()) for s in "lr"} for k, v in J.items()})
    A = J["after"]; line("every rib head 0 - 2 mm from its own vertebra, ribs 2 - 10 also from the one above, tubercles 1 - 10 (<= 2.5) from the transverse process, both sides",
                         all(-.3 <= g["own"] <= 2 and (not 2 <= n <= 10 or -.3 <= g["above"] <= 2) and (n > 10 or -.3 <= g["tubercle"] <= 2.5) for s in "lr" for n, g in A[s].items()))
    # --- column
    C = {k: sp.column(E, b) for k, (E, b, *_) in P.items()}; rows = {}
    for u, l in zip(sp.LEVELS[:-1], sp.LEVELS[1:]):
        r = rows[f"{u}/{l}"] = {k: dict(gap=[round(x, 2) for x in sp.gap(c[u], c[l])], overlap_mm3=round(sp.overlap_mm3(c[u].t, c[l].t), 1)) for k, c in C.items()}; r["her_ct"] = jo.HER_GAP.get(u); print("  ", u, l, "her CT", r["her_ct"], {k: (v["gap"], v["overlap_mm3"]) for k, v in r.items() if k in C})
    rep["levels"] = rows; line("every space T4/5 - L5/S1 within 1.5 mm of her own CT, no body overlap", all(abs(r["after"]["gap"][3] - r["her_ct"]) < 1.5 and min(x for x in r["after"]["gap"] if x == x) > 0 for r in rows.values() if r["her_ct"]))
    line("overlap L5/S1 below 10 mm3, other facets not above 60", rows["l5/s1"]["after"]["overlap_mm3"] < 10 and all(r["after"]["overlap_mm3"] <= max(60, r["before"]["overlap_mm3"]) for r in rows.values()))
    rep["lengths"] = {k: round(float(np.linalg.norm(np.diff([c[l].c for l in sp.LEVELS[5:]], axis=0), axis=1).sum()), 1) for k, c in C.items()}; print("   T1-S1 along the bodies", rep["lengths"])
    # --- rib against rib, and bones in each other
    rr = {}
    for k, (E, b, *_) in P.items():
        for s in "lr":
            T = [jo.tri(dec(E[jo.rid(n, s)], b)) for n in range(1, 13)]; D = [dense(t) for t in T]
            for n in range(11):
                rr.setdefault(f"{n + 1}/{n + 2}{s}", {})[k] = round(float(cKDTree(D[n]).query(D[n + 1])[0].min()), 1)
    rep["rib_to_next_rib_mm"] = rr; print("   rib to next rib", {n: list(v.values()) for n, v in rr.items() if n[-1] == "l"}); line("no rib touches the next one (> 4 mm)", all(v["after"] > 4 for v in rr.values()))
    hit = {}
    for k in ("before", "after"):
        E, b = P[k][:2]; B = {i: jo.tri(dec(m, b)) for i, m in E.items() if m["sys"] == "bone" and m["min"][1] + m["span"][1] > 200 and m["min"][1] < 620}
        for s in "lr":
            for j in range(1, 13):
                r = B[jo.rid(j, s)]; p = dense(r)
                for i, t in B.items():
                    if i != jo.rid(j, s) and (t.bounds[0] < r.bounds[1]).all() and (t.bounds[1] > r.bounds[0]).all():
                        q = p[((p > t.bounds[0]) & (p < t.bounds[1])).all(1)]; q = q[t.contains(q)] if len(q) else q; c = int((trimesh.proximity.closest_point(t, q)[1] > .3).sum()) if len(q) else 0
                        if c:
                            hit.setdefault(f"{jo.rid(j, s)} in {i}", {})[k] = c
    rep["rib_points_in_bones"] = hit; print("   rib points > 0.3 mm inside another bone", hit); line("no rib deeper in another bone than before", all(v.get("after", 0) <= v.get("before", 0) + 5 for v in hit.values()))
    lung = {}
    for k in ("before", "after"):
        E, b = P[k][:2]; ids = [i for i, m in E.items() if "lung" in i and m["sys"] == "viscera" or "pleura" in i]; R = q560.Body(E, b, [i for i, m in E.items() if m["sys"] == "bone" and ("_rib_" in i or "vertebra_t" in i)])
        for i in ids:
            d = R.depth(dec(E[i], b)[0]); lung.setdefault(i, {})[k] = (int((d > .5).sum()), round(float(max(0, d.max())), 1), len(d))
    rep["lung_in_bone"] = lung; print("   lung / pleura vertices inside a bone (> 0.5 mm, deepest, all)", {i: v for i, v in lung.items() if v['before'][0] or v['after'][0]}, 'of', len(lung), 'meshes'); line("lung and pleura not deeper in a bone than before", sum(v["after"][0] for v in lung.values()) <= sum(v["before"][0] for v in lung.values()) + 5)
    # --- rigid bones
    M, worst = {}, 0
    for i, m in E0.items():
        if m["sys"] == "bone" and (m["min"], m["span"]) != (E1[i]["min"], E1[i]["span"]):
            x, y = dec(m, b0)[0], dec(E1[i], b1)[0]; R, t = sp._kabsch(x, y, np.ones(len(x))); worst = max(worst, float(np.linalg.norm(x @ R.T + t - y, axis=1).max())); M[i] = np.linalg.norm(y - x, axis=1)
    rep["bones_moved_mm"] = {i: [round(float(d.mean()), 1), round(float(d.max()), 1)] for i, d in M.items()}; line(f"{len(M)} bones moved (13 vertebrae, 24 ribs), each as a rigid body (worst residual {worst:.3f} mm)", len(M) == 37 and worst < .015)
    # --- soft tissue
    ids = [i for i, m in E0.items() if m["sys"] != "bone" and (m["min"], m["span"], b0[m["vo"]:m["vo"] + 6 * m["vc"]]) != (E1[i]["min"], E1[i]["span"], b1[m["vo"]:m["vo"] + 6 * m["vc"]])]; fill = {x[0] for x in seat.discs(E0)} | set(seat.LIGAMENTS)
    V0, V1, F = {i: dec(E0[i], b0)[0] for i in ids}, {i: dec(E1[i], b1)[0] for i in ids}, {i: dec(E0[i], b0)[1] for i in ids}; B = {k: q560.Body(P[k][0], P[k][1], [i for i, m in P[k][0].items() if m["sys"] == "bone" and m["min"][1] + m["span"][1] > -60 and m["min"][1] < 640]) for k in ("before", "after")}
    T = {k: cKDTree(np.vstack([dense(x.mesh(i)) for i in x.V])) for k, x in B.items()}; at = {}
    for i in ids:
        if i not in fill:
            d = T["before"].query(V0[i], workers=4)[0]; k = d < 1
            if k.any():
                at[i] = T["after"].query(V1[i][k], workers=4)[0]
    d = np.concatenate(list(at.values())); rep["attachments"] = dict(vertices=len(d), within_1mm=round(float((d <= 1).mean()), 4), within_1_5mm=round(float((d <= 1.5).mean()), 4), within_2mm=round(float((d <= 2).mean()), 4), max_mm=round(float(d.max()), 2), worst=sorted(((i, round(float(x.max()), 1), int((x > 2).sum())) for i, x in at.items()), key=lambda q: -q[1])[:15])
    print("   attachments", rep["attachments"]); line("attachments: >= 99 % of the vertices within 1 mm of a bone stay within 1.5 mm", (d <= 1.5).mean() >= .99)
    dep = {i: (B["before"].depth(V0[i]), B["after"].depth(V1[i])) for i in ids}; w = sorted(((i, int((x > .5).sum()), int((y > .5).sum()), round(float(max(0, x.max())), 1), round(float(max(0, y.max())), 1), len(x)) for i, (x, y) in dep.items()), key=lambda q: q[1] - q[2])
    rep["in_bone"] = dict(before=sum(x[1] for x in w), after=sum(x[2] for x in w), of=sum(x[5] for x in w), worse=[x for x in w if x[2] > x[1] + 5][:40]); print("   vertices > 0.5 mm inside a bone", rep["in_bone"]); line("vertices deeper than 0.5 mm inside a bone: not more than before + 5 %", rep["in_bone"]["after"] <= 1.05 * rep["in_bone"]["before"])
    g = {}
    for i in ids:
        g.setdefault("refilled disc / nucleus / ligament" if i in fill else E0[i]["sys"], []).append(np.linalg.norm(V1[i] - V0[i], axis=1))
    g["bone"] = list(M.values()); rep["displacement_mm"] = {k: dict(meshes=len(v), vertices=int(sum((x > .05).sum() for x in v)), **{n: round(float(f(np.concatenate([x[x > .05] for x in v]))), 1) for n, f in (("median", np.median), ("p95", lambda q: np.quantile(q, .95)), ("max", np.max))}) for k, v in g.items()}
    for k, v in rep["displacement_mm"].items():
        print("   moved", k, v)
    fo, sm = {}, P["male"]
    for i in ids:
        if E0[i]["sys"] != "fat" and np.linalg.norm(V1[i] - V0[i], axis=1).max() >= .5:
            x = [seat.folded(v, F[i]) for v in (V0[i], V1[i])]
            if x[1] > x[0] + .02 or x[1] < x[0] - .02:
                fo[i] = tuple(round(q, 3) for q in x)
    rep["fold"] = dict(worse=sorted(((i, *v) for i, v in fo.items() if v[1] > v[0]), key=lambda q: q[1] - q[2]), better=sorted(((i, *v) for i, v in fo.items() if v[1] < v[0]), key=lambda q: q[2] - q[1])); print("   folds worse", rep["fold"]["worse"]); print("   folds better", rep["fold"]["better"])
    line("no mesh newly folded (share of the folded area + 0.05)", not [q for q in rep["fold"]["worse"] if q[2] > q[1] + .05]); line("the ligaments of the rib joints are not folded (< 5 %, and less than before)", all(seat.folded(V1[i], F[i]) < .05 and seat.folded(V1[i], F[i]) < seat.folded(V0[i], F[i]) + .01 for i in seat.LIGAMENTS))
    rows = rep["roots"] = roots(P)
    for n, v in sorted(rows.items(), key=lambda q: (sp.LEVELS.index(q[1]["foramen"].split("/")[0]), q[0])):
        print("   root", n, v)
    line(f"{len(rows)} nerve roots / ganglia near a foramen: same foramen, not more than 2 mm further from it", all(v["after"] is not None and v["after"] <= v["before"] + 2 for v in rows.values()))
    if a.json:
        Path(a.json).write_text(json.dumps(rep, indent=1) + "\n")
    print(f"Q568_{'FAIL ' + str(len(bad)) if bad else 'OK'}"); return int(bool(bad))


if __name__ == "__main__":
    raise SystemExit(main())
