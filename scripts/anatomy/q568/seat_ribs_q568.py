#!/usr/bin/env python3
"""Q568: seat the ribs of Base · Female in their joints with the vertebrae and take L5 out of the sacrum, with everything that hangs on them. Runs AFTER space_vertebrae_q564.py.

    python3 scripts/anatomy/q568/seat_ribs_q568.py --src <root with viewer_base_female, patched IN PLACE> [--male DIR] [--check] [--report out.json]

Causes, evidence and the rules: joints_q568.py. Steps:
  1. T5 - L5 as RIGID bodies: L5 10.4 mm forward and 5 degrees of tilt (her own CT), running out at T11; all 14 spaces T4/5 - L5/S1 = her own CT space + one equal remainder.
  2. The 24 ribs as RIGID bodies (size and shape unchanged): head, neck and tubercle 1 mm from their vertebrae, near the facets of the source model; the front end stays with its cartilage.
  3. Everything else through the smooth field of Q564; nodes and thin tubes keep their shape (Q564 step 4); where a
     thin structure is still folded, its displacement is evened out along it, its ends on the bones stay; a nerve or vessel that
     a rib head now touches is laid beside it.
  4. Discs, nuclei and the ligaments of the rib joints are filled again from the source mesh between the registrations of their two bones (Q560 'blend'), piece by piece;
     also the discs T1/2 - T3/4, whose edge had been drawn out sideways to the old places of the rib heads.
  5. Skin of the lower back: the crease that Q564 left between L1 and L3 is smoothed out (Taubin smoothing, border of the area fixed).
  6. Muscle layers that now show through one another are laid in the order of the source again (rule of Q556, muscles only).
Triangles, vertex order, ids and byte offsets stay. Refuses to write under build/ and to run twice."""
from __future__ import annotations

import argparse
import base64
import json
import re
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.sparse import coo_matrix, diags
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / "scripts/anatomy/q568"), str(REPO / "scripts/anatomy/q564"), str(REPO / "scripts/anatomy/q560"), str(REPO / "scripts/anatomy/q340")]
import joints_q568 as jo  # noqa: E402
import repair_collapsed_q560 as q560  # noqa: E402
import space_vertebrae_q564 as s564  # noqa: E402
import spine_q564 as sp  # noqa: E402
from conform_palm_q340 import LIT, dec, pages_of, ser_manifest, stem_of  # noqa: E402

LIGAMENTS = [f"zan_{n}_{s}" for n in ("intra_articular_ligament_of_head_of_rib", "radiate_ligament_of_head_of_rib", "costotransverse_ligament") for s in "lr"]
CREASE = dict(x=75.0, y=(150.0, 300.0), steps=20, weld=1.0)         # mm, the patch of back skin; smoothing steps; vertices of two patches closer than this are one


def discs(E):
    """[(id, upper bone, lower bone, which piece or None)]"""
    out = []
    for u, l in [("t1", "t2"), ("t2", "t3"), ("t3", "t4")] + list(zip(jo.UP_OF, jo.LOW_OF)):        # the upper three were drawn out sideways to the old rib heads
        for i in (f"intervertebral_disc_{u}_{l}", f"zan_intervertebral_disc_{u}_{l}", f"zan_nucleus_pulposus_{u}_{l}"):
            if i in E:
                out.append((i, sp.vid(u), sp.vid(l), "upper" if i == "intervertebral_disc_l4_l5" else None))
    return out + [("intervertebral_disc_l4_l5", "zan_vertebra_l5", "sacrum", "lower")]


def refill(S, sblob, E, blob):
    """{id: vertices} of discs, nuclei and rib-joint ligaments: source mesh between the registrations of its two bones on THIS page"""
    ribs = [jo.rid(n, s) for n in range(1, 13) for s in "lr"]; spine = [jo.vert(n) for n in range(13)] + [sp.vid(l) for l in sp.LEVELS[17:]]; src, page = q560.Body(S, sblob, ribs + spine), q560.Body(E, blob, ribs + spine)
    reg, out = q560.Registration(src, page), {}
    for i, a, b, piece in discs(E):
        V, F = dec(S[i], sblob); lab = q560.pieces(V, F); W = out.get(i, dec(E[i], blob)[0]).copy(); k = np.ones(len(V), bool)
        if piece:
            y = {c: V[lab == c][:, 1].mean() for c in np.unique(lab)}; assert len(y) == 2; k = lab == (max if piece == "upper" else min)(y, key=y.get)
        W[k] = q560.between(reg, V[k], b, a, "blend"); out[i] = W
    T = {i: cKDTree(src.V[i][0]) for i in ribs + spine}
    for i in LIGAMENTS:
        V, F = dec(S[i], sblob); W = np.zeros_like(V); lab = q560.pieces(V, F)
        for c in np.unique(lab):
            k = np.where(lab == c)[0]; f = np.searchsorted(k, F[np.isin(F[:, 0], k)]); d = lambda ids: sorted((float(T[b].query(V[k])[0].min()), b) for b in ids)  # noqa: E731
            r = d([b for b in ribs if b.endswith(i[-2:])])[0][1]; v = [b for x, b in d(spine) if x < 2.5][:2] or [d(spine)[0][1]]; X = [q560.between(reg, V[k], b, r, "blend") for b in v]     # two vertebrae in reach: the one that folds less
            W[k] = min(X, key=lambda x: round(q560.fold(x, f)[0], 2))
        out[i] = W
    return out


def folded(V, F):
    """q560.fold for a mesh of either winding (left and right twins are stored with opposite winding)"""
    f = q560.fold(V, F)[0]; return q560.fold(V, F[:, ::-1])[0] if f > .5 else f


def flipped(V, W, F):
    """share of the area whose triangles turned by more than 90 degrees between V and W (does not depend on the winding, so left and right count alike)"""
    n = lambda X: np.cross(X[F[:, 1]] - X[F[:, 0]], X[F[:, 2]] - X[F[:, 0]]); a, b = n(V), n(W); w = np.linalg.norm(a, axis=1); return float(w[(a * b).sum(1) < 0].sum() / max(w.sum(), 1e-9))  # noqa: E731


def relax(E, blob, E2, blob2, ids):
    """{id: vertices}: a nerve, vessel, ligament or muscle that is still folded (folded or turned-over area + 0.02) gets its displacement evened out along the mesh; trunks, divisions and cords of a brachial
    plexus are treated as one net (joined where they touch). Vertices on a bone (< 1 mm) keep theirs, and so do those of a nerve or vessel that touch another one (< 0.6 mm, the branching points); if that
    does not help a nerve, the bone contact is given up. Fewest steps with the area + 0.03, never deeper in a bone"""
    near = [i for i, m in E.items() if m["sys"] == "bone" and m["min"][1] + m["span"][1] > -60 and m["min"][1] < 640]; page = q560.Body(E2, blob2, near); cloud = lambda i: np.vstack([dec(E[i], blob)[0], trimesh.sample.sample_surface(trimesh.Trimesh(*dec(E[i], blob), process=False), 4000, seed=1)[0]])  # noqa: E731
    T = cKDTree(np.vstack([cloud(i) for i in near])); box = lambda m: (np.array(m["min"]) - 1, np.array(m["min"]) + m["span"] + 1); out, rep = {}, {}  # noqa: E731
    net = [[i for i in ids if re.match(rf"brachial_(trunk|div|cord)_\w+_{s}$", i)] for s in "lr"]; ids = [i for i in ids if E[i]["sys"] in ("nerve", "vessel", "joint", "ligament", "cns", "muscle") and not any(i in g for g in net)]
    for unit in [g for g in net if g] + [[i] for i in ids]:
        P = [dec(E[i], blob) for i in unit]; c = np.cumsum([0] + [len(v) for v, _ in P]); V, W = np.vstack([v for v, _ in P]), np.vstack([dec(E2[i], blob2)[0] for i in unit]); F = np.vstack([f + o for (_, f), o in zip(P, c)]); kind = E[unit[0]]["sys"]
        if np.linalg.norm(W - V, axis=1).max() < .5:
            continue
        area = lambda X: np.array([max(folded(X[o:e], f), flipped(v, X[o:e], f)) for (v, f), o, e in zip(P, c[:-1], c[1:])]); g0 = area(V); fo = lambda X: float((area(X) - g0).max())  # noqa: E731
        if (f1 := fo(W)) <= .02:
            continue
        key = np.unique(np.round(V, 2), axis=0, return_inverse=True)[1].ravel(); m = key.max() + 1; e = np.vstack([key[F][:, [0, 1]], key[F][:, [1, 2]], key[F][:, [2, 0]]])
        if len(unit) > 1:
            part = np.repeat(np.arange(len(unit)), np.diff(c)); q = cKDTree(V).query_pairs(.6, output_type="ndarray"); e = np.vstack([e, key[q[part[q[:, 0]] != part[q[:, 1]]]]])
        e = e[e[:, 0] != e[:, 1]]; A = coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (m, m)).tocsr(); A.data[:] = 1; L = diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
        U = np.zeros((m, 3)); np.add.at(U, key, W - V); U /= np.bincount(key)[:, None]; d = lambda X: float(max(0, page.depth(X).max())); link = np.zeros(len(V), bool)  # noqa: E731
        if kind in ("nerve", "vessel"):
            lo, hi = V.min(0) - 1, V.max(0) + 1
            for j, n in E.items():
                if j not in unit and n["sys"] == kind and (box(n)[0] < hi).all() and (box(n)[1] > lo).all():
                    link |= cKDTree(cloud(j)).query(V)[0] < .6
        dw, best, bone = d(W), (f1, None, "-"), T.query(V)[0] < 1
        for name, hold in [("bones + branches", bone | link)] + ([("branches", link)] if kind == "nerve" and len(unit) == 1 else []):
            pin = np.zeros(m); np.maximum.at(pin, key, hold.astype(float)); D = U.copy()
            if best[0] <= .03 and best[1] is not None:
                break
            for k in range(1, 201):
                D = np.where(pin[:, None] > 0, U, L @ D)
                if k in (2, 3, 5, 8, 12, 20, 40, 80, 120, 200):
                    X = V + D[key]; f = fo(X)
                    if f < best[0] - .005 and d(X) <= max(dw, .3) + .3:
                        best = (f, X, f"{name}, {k}")
                        if f <= .03:
                            break
        r = area(W), area(best[1] if best[1] is not None else W)
        for x, i in enumerate(unit):
            rep[i] = (*(round(float(y), 3) for y in (g0[x], r[0][x], r[1][x])), best[2])
            if best[1] is not None:
                out[i] = best[1][c[x]:c[x + 1]]
    return out, rep


def push_out(E, blob, E2, blob2, ids):
    """{id: vertices}: a nerve or vessel that now lies deeper in a bone than before is laid beside it: the piece of it within 4 mm goes with its deepest vertex to 0.3 mm outside the surface"""
    near = [i for i, m in E.items() if m["sys"] == "bone" and m["min"][1] + m["span"][1] > -60 and m["min"][1] < 640]; old, page = q560.Body(E, blob, near), q560.Body(E2, blob2, near); out, rep = {}, {}
    for i in ids:
        if E[i]["sys"] not in ("nerve", "vessel"):
            continue
        V, F = dec(E[i], blob); W = dec(E2[i], blob2)[0]; a, d = old.depth(V), page.depth(W); n0, n1 = int((a > .5).sum()), int((d > .5).sum())
        if n1 <= n0 + 3 or d.max() <= max(a.max(), 0) + .2:
            continue
        X = W.copy(); f0 = q560.fold(W, F)[0]; best = (n1, W, float(d.max()))
        for _ in range(12):
            d = page.depth(X); bad = np.where(d > np.maximum(a, 0) + .1)[0]
            if not len(bad):
                break
            D, todo, move = np.zeros_like(X), set(bad.tolist()), np.zeros(len(X))
            for j in bad[np.argsort(-d[bad])]:
                if j not in todo:
                    continue
                b = max((b for b in page.V if ((X[j] >= page.V[b][0].min(0)) & (X[j] <= page.V[b][0].max(0))).all()), key=lambda b: float(page.depth(X[j:j + 1], [b])[0])); c = trimesh.proximity.closest_point(page.mesh(b), X[j:j + 1])[0][0]
                v = c - X[j]; v = v * (1 + .3 / max(np.linalg.norm(v), 1e-6)); r = np.linalg.norm(X - X[j], axis=1); w = np.where(r < 4, 1, np.clip(1 - (r - 4) / 8, 0, 1)); k = w > move; D[k] = w[k, None] * v; move[k] = w[k]; todo -= set(np.where(r < 4)[0].tolist())
            X = X + D; d = page.depth(X); n = int((d > .5).sum())
            if n < best[0] and q560.fold(X, F)[0] < f0 + .03:
                best = (n, X.copy(), float(d.max()))
        rep[i] = (n0, n1, best[0], round(float(max(0, a.max())), 2), round(best[2], 2), round(float(np.linalg.norm(best[1] - W, axis=1).max()), 1))
        if best[0] < n1:
            out[i] = best[1]
    return out, rep


def polish(E, blob, E2, blob2, ids):
    """{id: vertices}: a nerve or vessel whose folded area is still 0.01 above what it was gets up to 16 damped steps (one twentieth each) of the same evening; a vertex that a step would take
    deeper than 0.5 mm (or than it was) into a bone does not take that step; the least folded state is kept"""
    page = q560.Body(E2, blob2, [i for i, m in E2.items() if m["sys"] == "bone" and m["min"][1] + m["span"][1] > -60 and m["min"][1] < 640]); out, rep = {}, {}
    for i in ids:
        if E[i]["sys"] not in ("nerve", "vessel"):
            continue
        V, F = dec(E[i], blob); W = dec(E2[i], blob2)[0]; f0, f1 = folded(V, F), folded(W, F)
        if f1 <= f0 + .01:
            continue
        key = np.unique(np.round(V, 2), axis=0, return_inverse=True)[1].ravel(); m = key.max() + 1; e = np.vstack([key[F][:, [0, 1]], key[F][:, [1, 2]], key[F][:, [2, 0]]]); e = e[e[:, 0] != e[:, 1]]
        A = coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (m, m)).tocsr(); A.data[:] = 1; L = diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
        D = np.zeros((m, 3)); np.add.at(D, key, W - V); D /= np.bincount(key)[:, None]; lim = np.maximum(.5, page.depth(W)) + .02; best = (f1, None, 0)
        for k in range(1, 17):
            N = .95 * D + .05 * (L @ D); bad = np.unique(key[page.depth(V + N[key]) > lim]); N[bad] = D[bad]; D = N; X = V + D[key]; f = folded(X, F)
            if f < best[0]:
                best = (f, X, k)
        rep[i] = (round(f0, 3), round(f1, 3), round(best[0], 3), best[2])
        if best[1] is not None:
            out[i] = best[1]
    return out, rep


def layer_order(d, male, ids):
    """step 6: the muscle layers that now show through one another are laid in the order of the source again by the rule of Q556 (scripts/anatomy/q556/fix_surfaces_q556.py, muscles only), written for the
    meshes this round moved and that lie below the chin"""
    sys.path.insert(0, str(REPO / "scripts/anatomy/q556")); import fix_surfaces_q556 as fx
    log = {}; M, D = (fx.S.L388.load(k, page_dir=p) for k, p in (("base_m", male), ("base_f", d)))
    geo = fx.hold_bones(D, M, fx.relayer("base_f", M, D, None, {}, log, ("muscle",)), log); geo = {i: v for i, v in geo.items() if i in ids and D[i]["V"][:, 1].max() < 620 and log["raised"].get(i, {}).get("vertices")}
    say = lambda m: f"Q568 rule-based layer order (rule of Q556): {m['vertices']} vertices moved so that the muscle layers lie over one another in the order of the source (mean {m['mean_mm']} mm, 95 % {m['p95_mm']}, max {m['max_mm']}; clearance {fx.CLEAR} mm is our choice)."  # noqa: E731
    fx.write_copy(d, d, geo, D, {i: "|| " + say(log["raised"][i]) for i in geo}); return {i: log["raised"][i] for i in geo}


def smooth_back(E, blob):
    """{skin id: vertices}: the patch of back skin faired (Taubin steps, which keep the volume); weight 1 in the middle, 0 at the border of the patch; the patches of the skin stay welded"""
    ids = [i for i, m in E.items() if m["sys"] == "skin" and m["min"][2] < -60 and m["min"][1] < CREASE["y"][1] and m["min"][1] + m["span"][1] > CREASE["y"][0]]; out = {}
    if not ids:
        return out
    P = [dec(E[i], blob) for i in ids]; n = np.cumsum([0] + [len(v) for v, _ in P]); V = np.vstack([v for v, _ in P]); F = np.vstack([f + a for (_, f), a in zip(P, n)])
    pr = cKDTree(V).query_pairs(CREASE["weld"], output_type="ndarray"); key = connected_components(coo_matrix((np.ones(len(pr)), (pr[:, 0], pr[:, 1])), (len(V), len(V))), directed=False)[1]
    m = key.max() + 1; X = np.zeros((m, 3)); np.add.at(X, key, V); X /= np.bincount(key)[:, None]; G = key[F]; G = G[(G[:, 0] != G[:, 1]) & (G[:, 1] != G[:, 2]) & (G[:, 2] != G[:, 0])]; X0 = X.copy()
    e = np.vstack([G[:, [0, 1]], G[:, [1, 2]], G[:, [2, 0]]]); A = coo_matrix((np.ones(2 * len(e)), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (m, m)).tocsr(); A.data[:] = 1; L = diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
    N = np.zeros((m, 3)); f = np.cross(X[G[:, 1]] - X[G[:, 0]], X[G[:, 2]] - X[G[:, 0]]); [np.add.at(N, G[:, c], f) for c in range(3)]; N /= np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]
    y0, y1 = CREASE["y"]; w = np.clip(1 - np.abs(X[:, 0]) / CREASE["x"], 0, 1) * np.clip(1 - np.abs(X[:, 1] - (y0 + y1) / 2) / ((y1 - y0) / 2), 0, 1); w = (np.clip(2 * w, 0, 1) * (N[:, 2] < -.4))[:, None]
    for _ in range(CREASE["steps"]):
        for c in (.5, -.51):
            X = X + c * w * (L @ X - X)
    U = (X - X0)[key]
    for i, a, b in zip(ids, n[:-1], n[1:]):
        if np.abs(U[a:b]).max() > .02:
            out[i] = V[a:b] + U[a:b]
    return out


def text(i, E2, M, info, fill, mv, mx, v0, v1, rep):
    rest = info["rest"]
    if i in M and "_rib_" in i:
        n = next(k for k in range(1, 13) if jo.rid(k, i[-1]) == i); g, h = rep["gaps_before"][n], rep["gaps"][n]; d = lambda x: f"{x:.1f}"  # noqa: E731
        also = f", to T{n - 1} {d(g['above'])} -> {d(h['above'])}" if 2 <= n <= 10 else ""; also += f", tubercle to its transverse process {d(g['tubercle'])} -> {d(h['tubercle'])}" if n <= 10 else ""
        return (f"Q568: RULE-BASED / our convention: this rib was turned and shifted as one rigid body (mean {mv:.1f} mm, max {mx:.1f} mm; size and shape unchanged) so that it sits in its joints: head to T{n} {d(g['own'])} -> {d(h['own'])} mm{also} mm. "
                f"Target 1 mm; in the CT of the woman the skeleton comes from these joint spaces are 0 - 1.8 mm (the second rib to T1: 2.0 and 4.2 mm). Reason: the rib labels of that CT end 12 - 20 mm short of the true head and the rib had been fitted to the label end. "
                f"The place on the joint surface follows the source model and can be off by up to {max(1, round(rep['seat'][n]))} mm; the direction of the shaft is not measured.")
    if i in M:
        l = i[-2:].upper() if i[-3] == "_" else i[-3:].upper()
        why = ("L5 went forward over the sacrum as in the CT of the woman the skeleton comes from (10.4 mm, 5 degrees; before, the joint processes of the sacrum stood in its hind wall), and this change runs out at T11. " if l[0] == "L" or l == "T12" else "")
        return (f"Q568: RULE-BASED / our convention: {l} moved as one rigid body: mean {mv:.1f} mm, max {mx:.1f} mm; size and shape unchanged. {why}The 14 spaces T4/5 - L5/S1 are now her own CT space + {rest:.2f} mm each (error about 1 mm; before {sp.targets({k: v for k, v in info['now'].items() if k != 'l5'})[1]:.2f} mm at 13 spaces).")
    if i in fill:
        what = "the ligament runs between the rib and the vertebra as in the source model" if i in LIGAMENTS else "it fills the space between its two bones"
        if i.endswith(("t1_t2", "t2_t3", "t3_t4")):
            return f"Q568: RULE-BASED / our convention: filled again from the source mesh between its two vertebrae, which did not move; before, its edge was drawn out sideways (up to {mx:.0f} mm) to the old places of the rib heads. Not a measured outline; volume {v0:.3f} -> {v1:.3f} cm3."
        return f"Q568: RULE-BASED / our convention: filled again from the source mesh between its two bones in their corrected places: {what} and is not a measured outline; volume {v0:.3f} -> {v1:.3f} cm3."
    return f"Q568: carried with the vertebrae and ribs when the rib joints and L5/S1 were corrected (rule-based / our convention: smooth field, bone-bound parts move with their bone): mean {mv:.1f} mm, max {mx:.1f} mm."


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--src", required=True); ap.add_argument("--male"); ap.add_argument("--check", action="store_true"); ap.add_argument("--report")
    a = ap.parse_args(argv); d = Path(a.src).resolve() / "viewer_base_female"; male = next(p for p in ([Path(a.male)] if a.male else [d.parent / "viewer_zan_atlas", REPO / "build/q309/viewer_zan_atlas"]) if p.is_dir())
    if "/build/" in str(d) + "/" and not a.check:
        raise SystemExit("Q568: refusing to write into build/")
    E, blob, man, files = sp.load(d); S, sblob, _, _ = sp.load(male); gaps = jo.joint_gaps(E, blob); bad = [n for n, g in gaps.items() if abs(g["own"]) > 2 or (2 <= n <= 10 and abs(g["above"]) > 2) or (n <= 10 and abs(g["tubercle"]) > 2)]
    if a.check:
        print(json.dumps(gaps)); print("Q568_OK" if not bad else f"Q568_WRONG ribs {bad}"); return int(bool(bad))
    badge = (E["zan_vertebra_t9"].get("rec") or {}).get("procedural_badge") or ""
    if "Q568:" in badge or not bad:
        print("Q568_NOTHING_TO_DO"); return 0
    if "Q564:" not in badge:
        raise SystemExit("Q568_REFUSED: run space_vertebrae_q564.py first")
    M, info = jo.motions(E, blob, (S, sblob)); blob2 = bytearray(blob); man2 = dict(man, meshes=[dict(m) for m in man["meshes"]]); E2 = {m["id"]: m for m in man2["meshes"]}
    still = re.compile("(%s)$" % "|".join(f"{u}_{l}" for u, l in zip(sp.LEVELS, sp.LEVELS[1:]) if u not in jo.UP_OF)); U = {i: u for i, u in s564.soft_field(E, blob, M).items() if not (("intervertebral_disc" in i or "nucleus_pulposus" in i) and still.search(i))}     # discs between two vertebrae that stay
    new = {i: dec(E[i], blob)[0] + u for i, u in U.items()}; new.update({i: dec(E[i], blob)[0] @ R.T + t for i, (R, t) in M.items()})
    for i, V in new.items():
        s564.put(E2[i], blob2, V)
    shaped, shape_rep = s564.keep_shape(E, blob, {i: new[i] for i in U}, E2, blob2); print("fold before, carried, kept shape, width:", shape_rep)
    for i, V in shaped.items():
        s564.put(E2[i], blob2, V)
    even, even_rep = relax(E, blob, E2, blob2, [i for i in U if i not in LIGAMENTS]); print("fold before, now, evened, steps:", even_rep)
    for i, V in even.items():
        s564.put(E2[i], blob2, V)
    laid, laid_rep = push_out(E, blob, E2, blob2, list(U)); print("vertices > 0.5 mm in a bone before, now, laid beside it, deepest before, now, moved:", laid_rep)
    for i, V in laid.items():
        s564.put(E2[i], blob2, V)
    fine, fine_rep = polish(E, blob, E2, blob2, list(U)); print("polished:", fine_rep)
    for i, V in fine.items():
        s564.put(E2[i], blob2, V)
    fill = refill(S, sblob, E2, blob2); skin = smooth_back(E2, blob2)
    for i, V in {**fill, **skin}.items():
        s564.put(E2[i], blob2, V)
    rep = dict(gaps_before=gaps, gaps=jo.joint_gaps(E2, blob2), seat={n: max(float(np.linalg.norm((s.at(x[1]) - x[2]).mean(0))) for x in s.j) for n, s in info["ribs"].items()}); tab = {}; page = q560.Body(E2, blob2, [i for i, m in E2.items() if m["sys"] == "bone"])
    for i in {**new, **fill, **skin}:
        V, F = dec(E[i], blob); W = dec(E2[i], blob2)[0]; u = np.linalg.norm(W - V, axis=1); mv, mx = float(u.mean()), float(u.max()); m = E2[i]; r = m["rec"] = dict(m.get("rec") or {"name": m["name"]})
        A0, A1, v0, v1 = q560.area(V, F), q560.area(W, F), q560.volume(V, F), q560.volume(W, F); tab[i] = dict(sys=m["sys"], mean_mm=round(mv, 2), max_mm=round(mx, 2), area=round(A1 / max(A0, 1e-9), 3))
        if mx >= .05 and s564.Q560_NOW.search(r.get("procedural_badge") or ""):
            r["procedural_badge"] = s564.Q560_NOW.sub(lambda h: f"{h.group(1)}{abs(v1):.3f}{h.group(2)}{round(max(0.0, float(page.depth(W).max())), 2)} mm", r["procedural_badge"], count=1)
        if mx < .5:
            continue
        if i not in M and r.get("build_note"):
            if i in fill:
                s = dict(area_cm2=q560.area(*dec(S[i], sblob)), volume_cm3=abs(q560.volume(*dec(S[i], sblob)))); r["build_note"] = q560.refresh_ratios(r["build_note"], s, dict(area_cm2=A1, volume_cm3=abs(v1)))
            else:
                r["build_note"] = s564.scale_note(r["build_note"], A1 / max(A0, 1e-9), v1 / v0 if abs(v0) > 1e-3 and .3 < v1 / v0 < 3 else 0)
        t = text(i, E2, M, info, fill, mv, mx, v0, v1, rep) + (" The skin of the lower back was smoothed where the earlier step had left a crease." if i in skin else "")
        r["procedural_badge"] = (r["procedural_badge"].rstrip().rstrip("|").rstrip() + " || " if r.get("procedural_badge") else "") + t
    blob2 = bytes(blob2); off, changed = 0, []
    for f in files:
        raw = base64.b64decode((d / f["path"]).read_bytes()); n = blob2[off:off + len(raw)]; off += len(raw)
        if n != raw:
            (d / f["path"]).write_bytes(base64.b64encode(n)); changed.append(f["path"])
    for p in pages_of(d, stem_of(d)):
        s = p.read_text(encoding="utf-8"); old = LIT["manifest"].search(s).group(1); assert old == ser_manifest(man), f"{p.name}: another manifest"
        p.write_text(s.replace(old, ser_manifest(man2), 1), encoding="utf-8"); changed.append(p.name)
    layers = layer_order(d, male, {i for i, t in tab.items() if t["max_mm"] >= .5}); print("layer order:", layers)
    if a.report:
        r2 = lambda x: {k: round(float(v), 2) for k, v in x.items()}  # noqa: E731
        Path(a.report).write_text(json.dumps(dict(round="Q568", her_ct_gap_mm=jo.HER_GAP, remainder_mm=round(info["rest"], 3), gap_before_mm=r2(info["now"]), gap_after_mm=r2(info["new"]), slide_mm=r2(info["slide"]), rib_joints=rep, kept_shape=shape_rep, evened=even_rep, laid_beside=laid_rep, polished=fine_rep, layer_order=layers,
                                  motion={i: dict(R=np.round(R, 7).tolist(), t=np.round(t, 4).tolist()) for i, (R, t) in M.items()}, skin_smoothed=list(skin), structures=tab), indent=1) + "\n", encoding="utf-8")
    print(f"Q568_SEATED {len(M)} bones, {len(fill)} discs, nuclei and ligaments, {len(U)} other meshes, {len(skin)} skin patches smoothed: " + " ".join(changed)); return 0


if __name__ == "__main__":
    raise SystemExit(main())
