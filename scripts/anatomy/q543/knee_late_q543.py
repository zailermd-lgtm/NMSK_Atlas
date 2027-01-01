#!/usr/bin/env python3
"""Q543 late knee pass: semimembranosus / sartorius / popliteus kept under the posed skin in deep knee flexion, the popliteus fold at
the end of the range spread, vastus lateralis kept out of the bones BETWEEN the Q509 nodes (Base · Male / Base · Female).

    python3 scripts/anatomy/q543/knee_late_q543.py base_m --page-dir DIR --rig IN.json --out OUT.json [--cache DIR] [--json REP]

Runs on the FINAL rig (after Q529 / Q539) and only appends one-dof knee correctives knee_<s>_q543 for the structures in PLAN: every
earlier weight, corrective and binding is kept byte for byte (checked before writing). Idempotent (rig["q543"]).

Causes (measured on the published rig, Q543 report):
  * semimembranosus: in deep flexion the skin of the popliteal fold (50-70 mm above the flexion axis) is pressed inwards; the Q509
    clearance could not follow it (its guard gives the move up where one vertex stays outside) and has no node between 120 and 140,
    while the thigh-twist corrective has one at 130 -> up to 16 vertices outside at knee 130 (Base M).
  * sartorius: 1-4 vertices < 0.3 mm outside over the medial tibial flare from knee 117 on (no clearance rule covered it).
  * popliteus: the turn to the femoral footprint sits on ONE 12-mm slab (added bend 40-42 deg at knee 140, Base F).
  * vastus lateralis (Base M right, the only side whose tendon is re-distributed by Q509): vertices slide 20-90 mm along the muscle;
    linear interpolation between the Q509 nodes cuts the corner through femur and patella (> 1 mm inside: rest 14, knee 130 40).
Rule (rule-based / our convention, not anatomy; no measured soft-tissue displacement is claimed):
  skin   at every node, with the hip at 0, 30, 60 and 90 deg: a vertex outside the posed skin (q394 test, eval_q399) that was not at rest
         asks to move to GAP_SKIN mm under the nearest outer skin; then a second pass moves the corners of faces whose centroid or edge
         midpoint is still outside, at most CAP_FACE mm from where it starts (what it cannot reach is in the record, not hidden);
  steady nodes are solved in order; each starts from RELAX x the last node's offsets (not vastus lateralis) and changes by at most STEP mm per degree, or the
         independent solutions of neighbouring nodes may leave the fold to opposite sides (8 mm jumps per 2.5 deg were measured);
  bone   a vertex deeper in a knee bone than at rest (exact distance to the bone meshes, not the 3-mm grid) asks to move out to PUSH mm
         outside (or its rest depth);
         vastus lateralis starts from a smooth (PCHIP) instead of a linear curve through its own Q509 nodes, moves at most CAP_BONE mm,
         and a side that is never worse than at rest (+10 %) is left alone. NOT solved by this: Q509 slides the belly of Base M's right
         vastus lateralis past the patella and had taken the nearest face of the patella node by node, so some vertices lie behind it at
         one node and in front at the next and must cross it in between (counts left are in the report). Tried and rejected: one shared
         way out and "always over the front face" (moves of 17-27 mm that tore the tendon off the patella's side in the pictures);
  spread the vertices of the same muscle within R = max(R0, CR x request) mm (rest distance) follow with (1 - (r/R)^2)^2 of the
         request, so a cross-section dents together (slope <= ~0.5 mm per mm); at most IT rounds;
  fold   popliteus only: where the added bend of a centre-line slab passes BEND deg, the free slabs move by the least amount that
         brings it to BEND (length of the muscle held to the rig's own at that pose, bone distance not reduced);
  held   every offset x (1 - s), s = the Q503 footprint blend (1 on the attachment, 0 beyond its fade): attachments do not move.
Error: solved at the nodes (hip 0 / 30 / 60 / 90), linear between them (nodes at most 7.5 deg apart where an offset acts); other hip
angles are covered by verify_knee_late_q543.py's cells only as listed there.
"""
from __future__ import annotations

import argparse
import base64
import gc
import json
import shutil
import sys
import zlib
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import minimize
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
for _p in ("q514", "q503", "q403", "q399", "q394", "q392", "q384", "q241", "q478", "q497"):
    sys.path.insert(0, str(HERE.parent / _p))
import knee_q497 as KQ  # noqa: E402
import late_glide_q514 as LG  # noqa: E402
import under_skin_q394 as U  # noqa: E402

G = KQ.G
HIPS = (0, 30, 60, 90)
SKIN_NODES = [90, 95, 100, 105, 110] + [110 + 2.5 * i for i in range(1, 13)]      # the fold of the skin closes from 110 on
BONE_NODES = [10, 20, 30, 37.5, 45, 52.5, 60, 67.5, 75, 82.5, 90, 97.5, 105, 112.5, 120, 125, 130, 135, 140]
PLAN = {"semimembranosus": dict(nodes=SKIN_NODES, skin=True), "sartorius": dict(nodes=SKIN_NODES, skin=True),
        "popliteus": dict(nodes=SKIN_NODES, skin=True, fold=True), "vastus_lateralis": dict(nodes=BONE_NODES, skin=True, hips=(0,), bone=True)}
GAP_SKIN, PUSH = 0.5, 0.3       # mm
STEP, STEP_BONE, RELAX = 1.0, 0.65, 0.6     # mm per degree (vastus lateralis: STEP_BONE) of knee flexion an offset may change from node to node; share of the last node's offset a node starts from
CAP_FACE, IT_FACE = 3.0, 12      # mm, rounds: the second pass for faces that cut through the skin between corners that lie under it
CAP_BONE = 4.0                  # mm: largest move of the bone push of vastus lateralis
R0, CR = 10.0, 4.0              # mm, mm per mm
IT = 40
BEND = 36.0                     # deg (the q502 limit is 40)


def pose_of(sd, h, k):
    j = {}
    for s in "lr":
        if h:
            j["hip_" + s] = {"flex": float(h)}
        j["knee_" + s] = {"flex": float(k)}
    return j


def state(h, k):
    return "q543h%gk%g" % (h, k)


def skin_eval(page_dir, rig, poses, cache=None):
    import eval_q399 as EV
    st = {state(h, k): {"j": pose_of("l", h, k)} for h, k in poses}
    EV.U.STATES.update(st)
    return EV.Eval(Path(page_dir).resolve(), str(rig), states=["rest"] + list(st), cache=cache)


def face_points(P, f):
    """the centroid and the three edge midpoints of every face, (4, nf, 3): a face can cut through a skin fold between corners that lie under it"""
    T = P[f]
    return np.stack([T.mean(1), 0.5 * (T[:, 0] + T[:, 1]), 0.5 * (T[:, 1] + T[:, 2]), 0.5 * (T[:, 2] + T[:, 0])])


CORNERS = ((0, 1, 2), (0, 1), (1, 2), (2, 0))


def faces_out(E, st, P, f, so, near=6.0):
    """[(corner vertices, point), ...] arrays of the face points outside the posed skin, only faces with a corner within `near` mm of it"""
    q = np.where((so[f] > -near).any(1))[0]
    if not len(q):
        return [], np.zeros((0, 3)), q
    X = face_points(P, f[q]); o = E.test(st, X.reshape(-1, 3))[0].reshape(4, -1)
    a, b = np.where(o)
    return [f[q[j], list(CORNERS[i])] for i, j in zip(a, b)], X[a, b], q[o.any(0)]


class Bones:
    """exact signed distance (mm, < 0 inside) and way out, to the bone meshes of the knee's segments (each in its own rest frame)"""

    def __init__(self, rg, sd, rad=170.0, far=12.0):
        import trimesh
        self.far, self.m = far, []
        self.prox = trimesh.proximity.closest_point
        seg = {i: g[0] for g in rg.rig["rigid"] for i in g[1]}
        for s in KQ.KNEE_SEGS:
            i = rg.names.index(s % sd)
            for x in rg.S:
                if x["sys"] != "bone" or seg.get(x["idx"]) != i:
                    continue
                v, f = rg.V[x["id"]], np.asarray(x["f"], int)
                self.m.append((i, v, f, trimesh.Trimesh(v, f, process=False)))

    def __call__(self, P, M):
        best, out = np.full(len(P), self.far), np.zeros_like(P)
        for i, v, f, t in self.m:
            R, T = M[i][:3, :3], M[i][:3, 3]
            L = (P - T) @ R
            k = np.where(((L > v.min(0) - self.far) & (L < v.max(0) + self.far)).all(1))[0]
            if not len(k):
                continue
            q, d, _ = self.prox(t, L[k])
            o = U.parity_outside(v, f, L[k])
            w = (q - L[k]) * np.where(o, -1.0, 1.0)[:, None] / np.maximum(d, 1e-6)[:, None]
            s = np.where(o, d, -d); m = s < best[k]
            best[k[m]] = s[m]; out[k[m]] = w[m] @ R.T
        return best, out


def spread(v, idx, req, mob):
    """request field: each vertex takes the largest request that reaches it, faded with rest distance"""
    r = np.linalg.norm(req, axis=1); keep = r > 1e-4; idx, req, r = idx[keep], req[keep], r[keep]
    out = np.zeros_like(v); w0 = np.zeros(len(v))
    for j, q, a in zip(idx, req, r):
        R = max(R0, CR * a); d = np.linalg.norm(v - v[j], axis=1)
        w = np.where(d < R, (1 - (d / R) ** 2) ** 2, 0.0) * a
        m = w > w0
        out[m] = q[None] * (w[m] / a)[:, None]; w0[m] = w[m]
    return out * mob[:, None]


def fold(rg, sid, M, bones, mob, x):
    """least shift of the centre line that brings every slab's added bend to <= BEND deg -> rest-space offsets"""
    s = rg.by[sid]; v = rg.V[sid]
    sl, h, _ = G.PM.slabs(v, s["f"], cluster=False)
    c0 = G.PM._centres(v, sl); b0 = G.PM._bends(c0, 0.35 * h)
    c = G.PM._centres(rg.posed(sid, M, x), sl); n = len(sl)
    fem = [rg.names.index("fem_%s" % sid[-1])]; o = rg.W[s["idx"]]
    wf = np.where(np.isin(o[1], fem), o[2], 0.0).sum(1); wfs = np.array([wf[k].mean() for k in sl])
    foot = np.array([wfs[min(k + 1, n - 1)] >= 0.9 for k in range(len(b0))])      # as verify_popliteus_q502: the exit angle is the femur's
    add0 = G.PM._bends(c, 0.35 * h) - b0
    if add0[~foot].max() <= BEND:
        return np.zeros_like(v), float(add0[~foot].max())
    lim = np.where(foot, np.maximum(add0, 0) + 3.0, np.maximum(BEND - 0.5, np.where(add0 > BEND, 0, 0)))   # the exit angle: at most 3 deg more
    free = np.array([mob[k].mean() for k in sl]); act = np.where(free > 0.5)[0]
    L0 = np.linalg.norm(np.diff(c, axis=0), axis=1).sum(); d0 = np.minimum(bones(c, M)[0], 3.0)
    g = [(rg.names.index(q % sid[-1]), rg.grids["knee_%s" % sid[-1], q % sid[-1]]) for q in KQ.KNEE_SEGS]

    def E(z):
        d = np.zeros((n, 3)); d[act] = z.reshape(-1, 3); p = c + d
        a = G.PM._bends(p, 0.35 * h) - b0
        sd = np.min([G.query(gg, (p[act] - M[i][:3, 3]) @ M[i][:3, :3]) for i, gg in g], 0)
        return (0.5 * (np.maximum(a - lim, 0) ** 2).sum() + 0.02 * (d ** 2).sum() + 0.02 * (np.diff(d, axis=0) ** 2).sum()
                + 0.5 * (np.linalg.norm(np.diff(p, axis=0), axis=1).sum() - L0) ** 2 + 2.0 * (np.maximum(d0[act] - sd, 0) ** 2).sum())
    r = minimize(E, np.zeros(3 * len(act)), method="L-BFGS-B", options=dict(maxiter=400, maxfun=200000))
    d = np.zeros((n, 3)); d[act] = r.x.reshape(-1, 3)
    q = v - v.mean(0); t = q @ np.linalg.svd(q, full_matrices=False)[2][0]
    tm = np.array([t[k].mean() for k in sl]); u = np.interp(t, tm, np.arange(n)) if tm[0] < tm[-1] else np.interp(-t, -tm, np.arange(n))
    D = PchipInterpolator(np.arange(n), d)(u) * mob[:, None]
    T = rg.turn(sid, M)
    return np.einsum("nji,nj->ni", T, D), float(add0[~foot].max())


def smooth_q509(rg, sid, a):
    """what the structure's Q509 knee offsets at angle a would be on a smooth (PCHIP) curve through their nodes, minus the linear value"""
    import fk as FK
    lst = FK.cor_list(rg.rig); i = rg.by[sid]["idx"]; v = rg.V[sid]
    for ci, vi, nd, D in G.R._COR[id(rg.rig)][1].get(i, []):
        if lst[ci]["id"] != "knee_%s_q509" % sid[-1]:
            continue
        g = np.array(lst[ci]["gx"], float); Y = np.zeros((len(g), len(v), 3))
        for k, n in enumerate(nd):
            Y[n][vi] = D[k]
        j = int(np.clip(np.searchsorted(g, a, side="right") - 1, 0, len(g) - 2)); f = (a - g[j]) / (g[j + 1] - g[j])
        return PchipInterpolator(g, Y)(a) - ((1 - f) * Y[j] + f * Y[j + 1])
    return np.zeros_like(v)


def face_pass(rg, E, sid, a, bones, mob, x0, x1, MM, TT, F, o_rest, ref, row, lim):
    """second pass: faces that cut through the skin. Two starts - the vertex solution x1 (faces only) and the state before it, x0
    (vertices and faces together) - each never more than CAP_FACE mm away from its start; returns the round with the fewest face points
    outside among those with no vertex outside and none new in bone (x1 itself when no round is better). Without the cap it does not
    converge in the closed popliteal fold, where the two skin walls touch."""
    v = rg.V[sid]; best = None; stored = lambda y: np.round(y / G.UNIT) * G.UNIT       # what the page will show
    for start, both in ((x1, False), (x0, True)):
        x = stored(start)
        for it in range(IT_FACE):
            idx, req, n_v, n_f = [], [], 0, 0
            for h, M in MM.items():
                P = rg.posed(sid, M, x); o, so, _, _, _ = E.test(state(h, a), P); j = np.where(o & ~o_rest)[0]; n_v += len(j)
                fv, X, _ = faces_out(E, state(h, a), P, F, so); k = [i for i, c in enumerate(fv) if not o_rest[c].any()]; n_f += len(k)
                sk = E.sk[state(h, a)]
                if both and len(j):
                    q, t = sk.outer.query(P[j])[1:3]; idx += j.tolist()
                    req += np.einsum("nji,nj->ni", TT[h][j], q - GAP_SKIN * sk.outer.N[t] - P[j]).tolist()
                if not k:
                    continue
                q, t = sk.outer.query(X[k])[1:3]; w = (q - GAP_SKIN * sk.outer.N[t]) - X[k]
                for i, y in zip(k, w):                        # every corner follows the point's own way in
                    idx += fv[i].tolist(); req += np.einsum("nji,j->ni", TT[h][fv[i]], y).tolist()
            e = bones(rg.posed(sid, MM[0], x), MM[0])[0]; n_b = int(((e < -1) & (ref >= -1)).sum())
            if best is None:
                row["face_points_vertex_pass"] = n_f; best = (n_f, x.copy())
            elif n_v + n_b == 0 and n_f < best[0]:
                best = (n_f, x.copy())
            if not idx or best[0] == 0:
                break
            y = x + spread(v, np.array(idx), np.array(req), mob) - start; n = np.linalg.norm(y, axis=1, keepdims=True)
            x = stored(lim(start + y * np.minimum(1.0, CAP_FACE / np.maximum(n, 1e-9))))
        if best[0] == 0:
            break
    row["face_points_left"] = best[0]
    return best[1]


def solve(rg, E, sid, a, bones, mob, par, o_rest, d_rest, prev=None):
    """rest-space offsets of one structure at knee angle a -> (offsets, report row)"""
    v = rg.V[sid]; sd = sid[-1]; x = smooth_q509(rg, sid, a) * mob[:, None] if par.get("bone") else np.zeros_like(v); row = {}

    def lim(y):                                # no twitch: an offset changes by at most STEP mm per degree from the last node
        if prev is None:
            return y
        d = y - prev[1]; n = np.linalg.norm(d, axis=1, keepdims=True)
        return prev[1] + d * np.minimum(1.0, (STEP_BONE if par.get("bone") else STEP) * (a - prev[0]) / np.maximum(n, 1e-9))
    if prev is not None:                       # ... and the way in is looked for from where the last node ended, so neighbours agree
        x = lim(x if par.get("bone") else RELAX * prev[1])       # vastus lateralis starts from its smooth curve: a carried offset lengthened its tendon
    F = np.asarray(rg.by[sid]["f"], int)
    MM = {h: rg.M(pose_of(sd, h, a)) for h in par.get("hips", HIPS)}
    TT = {h: rg.turn(sid, M) for h, M in MM.items()}
    M0 = MM[0]
    b_in = bones(rg.posed(sid, M0), M0)[0]
    row["bone_before"] = int((b_in < -1).sum())
    if par.get("fold"):
        for _ in range(3):
            dx, k0 = fold(rg, sid, M0, bones, mob, x)
            row.setdefault("fold_before", round(k0, 1))
            if not np.abs(dx).any():
                break
            x = lim(x + dx)
    x0 = x.copy()
    asked = {}                                # vertices that have once been outside keep the full gap
    for it in range(IT):
        idx, req = [], []
        n_out = 0
        for h, M in (MM.items() if par["skin"] else ()):
            P = rg.posed(sid, M, x); o, so, _, _, _ = E.test(state(h, a), P)
            o &= ~o_rest; n_out += int(o.sum())
            if it == 0:
                row["out_h%d_before" % h] = int((E.test(state(h, a), rg.posed(sid, M))[0] & ~o_rest).sum())
            A = asked.setdefault(h, np.zeros(len(v), bool)); A |= o
            near = np.where(o | (A & (so > -0.6 * GAP_SKIN)))[0]
            if len(near):
                sk = E.sk[state(h, a)]; q, t = sk.outer.query(P[near])[1:3]
                N = sk.outer.N[t]
                w = (q - GAP_SKIN * N) - P[near]
                idx += near.tolist(); req += np.einsum("nji,nj->ni", TT[h][near], w).tolist()
        P = rg.posed(sid, M0, x); e, w = bones(P, M0)
        ref = d_rest if par.get("bone") else np.minimum(b_in, d_rest)      # vastus lateralis: rest depth; the others: not deeper than now
        m = np.where((e < -0.5) & (e < ref - 0.25))[0]
        n_bone = int(((e < -1) & (d_rest >= -1)).sum()) if par.get("bone") else int(((e < -1) & (ref >= -1)).sum())
        if len(m):
            tg = np.minimum(ref[m], 0.0) + PUSH
            idx += m.tolist(); req += np.einsum("nji,nj->ni", TT[0][m], (tg - e[m])[:, None] * w[m]).tolist()
        row.update(rounds=it, out_left=n_out, bone_new_left=n_bone)
        if not idx or (n_out == 0 and n_bone == 0 and it > 0 and not len(m)):
            break
        dx = spread(v, np.array(idx), np.array(req), mob)
        if par.get("bone"):                    # small moves only: see the rule (a larger push tears the tendon round the patella)
            y = x + dx; n = np.linalg.norm(y, axis=1, keepdims=True); dx = y * np.minimum(1.0, CAP_BONE / np.maximum(n, 1e-9)) - x
        dx = lim(x + dx) - x
        if np.abs(dx).max() < 0.02:
            break
        x += dx
    if not par.get("bone"):
        x = face_pass(rg, E, sid, a, bones, mob, x0, x, MM, TT, F, o_rest, np.minimum(b_in, d_rest), row, lim)
    row["bone_after"] = int((bones(rg.posed(sid, M0, x), M0)[0] < -1).sum())
    row["max_mm"] = round(float(np.linalg.norm(x, axis=1).max()), 2)
    return x, row


def faces_left(report):
    """{structure: {knee angle: face points still outside the skin, summed over the solved hip angles}}"""
    d = {s: {a: r["face_points_left"] for a, r in rows.items() if r.get("face_points_left")} for s, rows in report.items()}
    return {s: v for s, v in d.items() if v}


def run(key, page_dir, rig_in, out, cache=None, rep=None, only=None):
    src = json.loads(Path(rig_in).read_text(encoding="utf-8")); rig = src["rig"]
    if rig.get("q543") or not rig.get("q509"):
        if Path(out).resolve() != Path(rig_in).resolve():
            shutil.copyfile(rig_in, out)
        print("Q543_LATE %s: nothing to do (%s) -> %s" % (key, "already" if rig.get("q543") else "no q509", out))
        return {}
    import psd_q403 as P3
    rg = KQ.Knee(key, page_dir, rig_in).rg
    ids = ["%s_%s" % (b, s) for b in PLAN for s in "lr" if not only or b in only]
    fs = LG.footprint_s(key, page_dir, rig_in, ids)
    jq = {j["id"]: j["dof"][0]["q0"] for j in rg.rig["joints"]}
    cors, report, sols, skip, todo = [], {}, {}, set(), {}
    bones = {sd: Bones(rg, sd) for sd in "lr"}; Mr = rg.M({})
    for sid in [i for i in ids if PLAN[i[:-2]].get("bone")]:       # a side without the fault (never more vertices > 1 mm inside than at rest) is left alone
        deep = lambda M: int((bones[sid[-1]](rg.posed(sid, M), M)[0] < -1).sum())
        n0 = deep(Mr)
        if max(deep(rg.M(pose_of(sid[-1], 0, a))) for a in PLAN[sid[:-2]]["nodes"]) <= 1.1 * n0:
            print(sid, "left as it is (never above rest: %d)" % n0, flush=True); skip.add(sid)
    for i in ids:
        for a in PLAN[i[:-2]]["nodes"] if i not in skip else ():
            todo.setdefault(float(a), []).append(i)
    angs = sorted(todo); gx0 = lambda par: 2 * par["nodes"][0] - par["nodes"][1]      # one step before the first node nothing is moved
    for k in range(0, len(angs), 2):                               # two angles at a time: a posed skin is ~100 MB per pose
        E = None; gc.collect()
        E = skin_eval(page_dir, rig_in, sorted({(h, a) for a in angs[k:k + 2] for i in todo[a] for h in PLAN[i[:-2]].get("hips", HIPS)}), cache)
        for a in angs[k:k + 2]:
            for sid in todo[a]:
                par = PLAN[sid[:-2]]; Pr = rg.posed(sid, Mr)
                sol = sols.setdefault(sid, {}); k0 = max(sol) if sol else None
                prev = (k0, sol[k0]) if sol else (gx0(par), np.zeros_like(Pr))
                sol[a], report.setdefault(sid, {})["%g" % a] = solve(
                    rg, E, sid, a, bones[sid[-1]], 1.0 - fs[sid], par, E.test("rest", Pr)[0], bones[sid[-1]](Pr, Mr)[0], prev)
                print(sid, a, report[sid]["%g" % a], flush=True)
    for sd in "lr":
        ent = {}
        gx = sorted({float(a) for i in ids for a in PLAN[i[:-2]]["nodes"]})
        for sid in [i for i in ids if i[-1] == sd]:
            P0 = rg.V[sid]; sol = sols.get(sid)
            if not sol:
                continue
            if max(np.abs(x).max() for x in sol.values()) < G.UNIT:
                continue
            ks = [float(rg.rig and jq["knee_" + sd])] + sorted(sol)         # nodes of the other structures: linear, so the grid can be shared
            Z = np.stack([np.zeros_like(P0)] + [sol[a] for a in sorted(sol)])
            nodes = {}
            for k, a in enumerate(gx, 1):
                j = int(np.clip(np.searchsorted(ks, a, side="right") - 1, 0, len(ks) - 2)); f = (a - ks[j]) / (ks[j + 1] - ks[j])
                nodes[k] = (1 - f) * Z[j] + f * Z[j + 1]
            m = np.max([np.abs(o).max(1) for o in nodes.values()], 0) > G.UNIT / 2
            ent[rg.by[sid]["idx"]] = (np.where(m)[0], {n: o[m] for n, o in nodes.items()})
        if ent:
            cors.append(dict(id="knee_%s_q543" % sd, src="knee_%s" % sd, gx=[float(jq["knee_" + sd])] + gx, gy=[0.0], ent=ent))
    new, blob = P3.pack(cors, unit=G.UNIT)
    c0 = zlib.decompress(base64.b64decode(src["corrective_zlib_b64"])); old = bytearray(c0)
    while len(old) % 4:
        old.append(0)
    for c in new:
        for e in c["ent"]:
            e[2] += len(old)
    rig["correctives_1d"] = list(rig.get("correctives_1d") or []) + new
    names = {x["idx"]: x["id"] for x in rg.S}
    touched = sorted({names[e[0]] for c in new for e in c["ent"]})
    rig["q543"] = dict(rule="late knee pass: deep-flexion skin clearance, popliteus fold, vastus lateralis out of bone between the Q509 nodes (scripts/anatomy/q543/knee_late_q543.py)",
                       note="display rule, not anatomy: least smooth move of the muscle's own vertices under the posed skin / out of the posed bone; attachments held; no measured soft-tissue displacement is claimed",
                       badge="rule-based / our convention", structures=touched, hips=list(HIPS), gap_skin_mm=GAP_SKIN, push_mm=PUSH, step_mm_per_deg=dict(skin=STEP, vastus_lateralis=STEP_BONE), cap_mm=dict(face_pass=CAP_FACE, vastus_lateralis=CAP_BONE),
                       spread_mm=[R0, CR], bend_deg=BEND, error="solved at the knee nodes for hip 0 / 30 / 60 / 90, linear between nodes; faces_still_cutting_skin = what is left",
                       max_mm={s: max(r["max_mm"] for r in report[s].values()) for s in touched},
                       faces_still_cutting_skin=faces_left(report))
    final = bytes(old) + blob
    assert final[:len(c0)] == c0, "earlier correctives changed"
    src["corrective_zlib_b64"] = base64.b64encode(zlib.compress(final, 9)).decode("ascii")
    Path(out).write_text(json.dumps(src, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    if rep:
        Path(rep).write_text(json.dumps(report, indent=1))
    print("Q543_LATE_OK %s: %s (+%.0f KB raw) -> %s" % (key, ", ".join(touched), len(blob) / 1024, out))
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("key", choices=["base_m", "base_f"])
    for a in ("--page-dir", "--rig", "--out"):
        ap.add_argument(a, required=True)
    ap.add_argument("--cache"); ap.add_argument("--json"); ap.add_argument("--only")
    a = ap.parse_args(argv)
    run(a.key, a.page_dir, a.rig, a.out, a.cache, a.json, a.only.split(",") if a.only else None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
