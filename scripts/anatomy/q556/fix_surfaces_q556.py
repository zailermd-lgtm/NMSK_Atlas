#!/usr/bin/env python3
"""Q556: spikes and swapped layers of the muscle / tendon / ligament / fascia meshes of the Base pages, repaired from the source mesh.

    python3 scripts/anatomy/q556/fix_surfaces_q556.py --key base_f --src ROOT [--source-m ROOT] [--fbx mus.fbx joints.fbx] --report out.json [--write]

Base·M was tried, not written: the same step takes 18 % off its swapped fascia area and pushes more of it through the skin, and its muscle
layers are the source's own or were set on purpose (palm Q340 / Q349, nerve yields Q392, gaps Q162). It is listed only.
ROOT holds viewer_zan_atlas / viewer_base_female; with --write the page is patched in place (never in build/). Vertex count, vertex
order and triangles are kept, so tendon masks, pose-rig weights and attachments keep their vertex numbers. Two steps:

1 SPIKES (Base·F; the source is the same-topology Base·M mesh). Cause: the body registration (Q250) sent single vertices elsewhere than
  their neighbours; Q366 put 3,421 of them back but left those within 1 mm of the refitted eyeballs, and those in rough neighbourhoods.
  A spike patch is re-solved so that its differential coordinates are the source's, carried by the local map (surfaces_q556.Spikes.solve);
  everything around it stays. A patch is taken only if the worst deviation falls to SPIKE_GAIN of what it was, it has at most SPIKE_MAX
  vertices, Q366's independent prediction (64 neighbours, similarity + affine) agrees on the place (or the deviation falls to SPIKE_CLEAR), its edges come closer to the source's lengths (or within EDGE), and no vertex of it enters a bone, a
  nerve or a vessel. Vertices that sit on a bone on both pages (ON_BONE mm) never move.
2 LAYER ORDER (rule-based displacement; both pages). Where the page shows A in front of its cover B and the source shows B in front of A,
  the two front surfaces are moved apart until B lies CLEAR mm in front again. All rays are solved together for the smallest total
  displacement (least squares with inequalities; B goes out and A goes in), and every pair that is in the right order is kept in it.
  Muscles first (bones and ligaments stand still), then the fasciae over the finished muscles. Vertices on a bone never move. Where the
  move would make a spike, bury a nerve or vessel or enter a bone, those vertices are held and the step is solved again. A swap
  deeper than DEEP mm (median) is a different shape, not a swapped layer: listed, not touched."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "q388"))
import surfaces_q556 as S      # noqa: E402
from reroute_sciatic_q388 import write_copy   # noqa: E402

TAG = "Q556"
SPIKE_GAIN, SPIKE_CLEAR, SPIKE_MAX, SPIKE_CAP, PASSES, GRAZE, EDGE = 0.6, 0.3, 20, 12.0, 3, 0.75, 0.25      # EDGE: 25 % off the source length is within the rule
ON_BONE = 1.5
CLEAR, CAP, DEEP, MIN_AREA, ROUNDS, KEEP, SWEEPS, SOFT, PULL, TRIALS = 0.5, 6.0, 4.0, 20.0, 10, 2.0, 80, 0.02, 2.0, 3
DEBUG = 0
KEEP_TAGS = re.compile(r"\bQ3(?:40|49)\b")      # the palm layers were laid by their own rule (Q340 / Q349)


def bone_tree(D, step=1.2):
    pts = []
    for v in D.values():
        if v["sys"] == "bone":
            t = trimesh.Trimesh(v["V"], v["F"], process=False); pts += [v["V"], trimesh.sample.sample_surface_even(t, max(200, int(t.area / step ** 2)), seed=556)[0]]
    return cKDTree(np.vstack(pts))


def stats(d):
    d = np.asarray(d); return dict(vertices=int(len(d)), mean_mm=round(float(d.mean()), 2), p95_mm=round(float(np.percentile(d, 95)), 2), max_mm=round(float(d.max()), 2))


# ------------------------------------------------------------------------------------------------ 1 spikes
class Contents:
    """nerves, vessels and bones near a patch: nothing may newly lie inside the muscle, and the patch may not enter a bone"""

    def __init__(self, D, M):
        self.k = [k for k, v in D.items() if v["sys"] in ("nerve", "vessel")]; self.P = np.vstack([D[k]["V"] for k in self.k]); self.T = cKDTree(self.P)
        self.Q = np.vstack([M[k]["V"] if S.twin(M, D, k) else np.full(D[k]["V"].shape, np.nan) for k in self.k]); self.bones = {k: v for k, v in D.items() if v["sys"] == "bone"}

    def ok(self, V0, V1, F, VM, moved):
        near = np.unique(np.concatenate(self.T.query_ball_point(np.vstack([V0[moved], V1[moved]]), 6.0)).astype(int))
        if len(near):
            w = lambda V, P: S.inside(V, F, P)
            new = near[w(V1, self.P[near]) & ~w(V0, self.P[near])]
            if len(new):                                   # it may run inside the muscle where it does so on the source, or graze the surface
                src = np.isfinite(self.Q[new, 0]); src[src] = w(VM, self.Q[new[src]]); new = new[~src]
            if len(new) and trimesh.proximity.closest_point(trimesh.Trimesh(V1, F, process=False), self.P[new])[1].max() > GRAZE:
                return "nerve or vessel"
        for v in self.bones.values():
            lo, hi = v["V"].min(0), v["V"].max(0); m = moved[((V1[moved] > lo) & (V1[moved] < hi)).all(1)]
            if len(m):
                a = S.inside(v["V"], v["F"], V0[m]); b = S.inside(v["V"], v["F"], V1[m])
                if (b & ~a).any():
                    return "bone"
        return ""


def stretch(K, P, x):
    """worst relative change of the edges around the patch, against the source"""
    W = K.g.A[P].tocoo(); a, b = P[W.row], W.col; l = lambda v: np.linalg.norm(v[a] - v[b], axis=1) + 0.5
    return float(np.abs(np.log(l(x) / l(K.m))).max())


def despike(M, F, log):
    bm, bf, box = bone_tree(M), bone_tree(F), Contents(F, M); geo = {}; rows = []
    for i, f in F.items():
        if f["sys"] not in S.SCOPE or not S.twin(M, F, i):
            continue
        K = S.Spikes(M[i]["V"], f["V"], f["F"]); g = K.g
        _, fl, r0, _, pred, _ = S.Q366.despike_structure(K.m, K.x, g.f); r0 = np.linalg.norm(K.x - pred, axis=1); K.seed |= fl & g.used      # Q366's own test, without its freeze
        if not K.seed.any():
            continue
        fixed = (bm.query(K.m)[0] < ON_BONE) & (bf.query(K.x)[0] < ON_BONE); start = K.x.copy(); s0 = K.s.copy(); seed0 = K.seed.copy(); why = {}
        for _ in range(PASSES):
            done = 0
            for P in sorted(K.patches(K.seed & ~fixed), key=lambda P: -K.s[P].max()):
                P = P[K.seed[P]]
                if not len(P):
                    continue
                for _g in range(4):
                    x = K.x.copy(); x[P] = K.solve(P); s = K.score(x); N = np.unique(np.r_[P, g.A[P].indices]); reason = ""
                    if s[N].max() <= SPIKE_GAIN * K.s[N].max():
                        break
                    reason = "on a bone, its neighbours are not" if fixed[N][np.argmax(s[N])] or fixed[N[s[N] > 0.5 * s[N].max()]].any() else "rough as a whole"
                    add = N[(s[N] > 0.5 * s[N].max()) & ~fixed[N]]; Q = np.union1d(P, add)
                    if len(Q) == len(P) or len(Q) > SPIKE_MAX:
                        break
                    P = Q
                if not reason:
                    clear = s[N].max() <= SPIKE_CLEAR * K.s[N].max()      # a lone spike that vanishes needs no second opinion
                    if not clear and np.linalg.norm(x[P] - pred[P], axis=1).max() > max(SPIKE_GAIN * r0[P].max(), 0.5):
                        reason = "the two tests disagree on the place"
                    elif stretch(K, P, x) > max(stretch(K, P, K.x), EDGE):
                        reason = "its edges are already the length of the source's"
                    elif np.linalg.norm(x[P] - start[P], axis=1).max() > SPIKE_CAP:
                        reason = "too far"
                    else:
                        reason = box.ok(K.x[g.inv], x[g.inv], f["F"], M[i]["V"].astype(float), g.first[P])
                if reason:
                    why[int(P[np.argmax(K.s[P])])] = reason; continue
                K.x = x; K.s = s; K.seed[P] = False; done += 1
            K.update(K.x)
            if not done:
                break
        mv = np.linalg.norm(K.x - start, axis=1); z = mv > 1e-9; left = K.seed
        r = dict(id=i, sys=f["sys"], spikes_before=int(seed0.sum()), spikes_after=int(left.sum()), worst_before_mm=round(float(s0[seed0].max()), 1), residual_before_mm=round(float(r0[seed0].max()), 1),
                 worst_after_mm=round(float(K.s[left].max()), 1) if left.any() else 0.0, left_because=sorted({why.get(int(k), "on a bone, its neighbours are not" if fixed[k] else "rough as a whole") for k in np.flatnonzero(left)}))
        w = int(np.argmax(np.where(seed0, s0, 0))); r["at"] = [round(float(x), 1) for x in start[w]]
        if z.any():
            V = f["V"].astype(float).copy(); u = z[g.inv]; V[u] = K.x[g.inv][u]; geo[i] = V; r["move"] = stats(mv[z])
        rows.append(r)
    rows.sort(key=lambda r: -r["worst_before_mm"])
    log["spikes"] = rows; return geo


# ------------------------------------------------------------------------------------------------ 2 layers
def setup(key, M, F, fbx, which, geo):
    return S.setup_f(M, F, which, geo) if key == "base_f" else S.setup_m(M, fbx, which, geo)


def settle(cur, H, free, w2i, n):
    """Joint minimum-norm displacement of all free vertices. A ray that is swapped asks: height of the cover B minus height of A >= CLEAR;
    a ray in the right order asks that the gap stays at min(gap, CLEAR). A surface displaced by D rises along the ray by D.n / |n.d|.
    Rays that contradict one another (the two orders inside one triangle pair, or a vertex held by a bone) are met half way: SOFT is the
    give of a ray, PULL mm the most one ray may pull."""
    d = H["d"]; rows = []
    for t, P in ((H["ta"], H["pa"]), (H["tb"], H["pb"])):
        k = cur.F[t]; w, m = S.bary(cur.V[k], P); c = np.einsum("ij,ij->i", m, d); m = np.where((c > 0)[:, None], -m, m); rows.append((k, w * free[k], m / np.maximum(np.abs(c), 0.3)[:, None]))
    (ka, wa, na), (kb, wb, nb) = rows; sg = np.where(H["sw"], -1.0, 1.0); need = np.where(H["sw"], H["g"] + CLEAR, np.minimum(H["g"], CLEAR) - H["g"])      # sg (rise A - rise B) >= need
    den = (wa ** 2).sum(1) * (na ** 2).sum(1) + (wb ** 2).sum(1) * (nb ** 2).sum(1); z = (den > 0.05) & (np.abs(np.einsum("ij,ij->i", na / np.linalg.norm(na, axis=1)[:, None], d)) > 0.5) & (np.abs(np.einsum("ij,ij->i", nb / np.linalg.norm(nb, axis=1)[:, None], d)) > 0.5)
    o = np.flatnonzero(z); key = H["ta"][o].astype(np.int64) * (len(cur.F) + 1) + H["tb"][o]; o = o[np.lexsort((-need[o], H["sw"][o], key))]; kk = H["ta"][o].astype(np.int64) * (len(cur.F) + 1) * 2 + H["tb"][o] * 2 + H["sw"][o]
    new = np.r_[True, kk[1:] != kk[:-1]]; rank = np.arange(len(o)) - np.maximum.accumulate(np.where(new, np.arange(len(o)), 0)); o = o[rank < 4]      # the 4 tightest rays of a triangle pair bind it
    o = o[np.argsort(-need[o])]; K = np.c_[w2i[ka[o]], w2i[kb[o]]]; A = (np.concatenate([wa[o], -wb[o]], 1)[..., None] * np.concatenate([np.repeat(na[o][:, None], 3, 1), np.repeat(nb[o][:, None], 3, 1)], 1)) * sg[o][:, None, None]
    nd, dn = need[o], den[o]; D = np.zeros((n, 3)); lam = np.zeros(len(o))
    # rows that share no vertex are solved together: greedy colouring, then Hildreth's row action colour by colour (exact minimum norm at convergence)
    last = np.zeros(n, int); col = np.zeros(len(o), int)
    for j, r in enumerate(K.tolist()):
        c = max(last[q] for q in r) + 1; col[j] = c
        for q in r:
            last[q] = c
    groups = [np.flatnonzero(col == c) for c in range(1, col.max() + 1)] if len(o) else []
    for _ in range(SWEEPS):
        worst = 0.0
        for g in groups:
            new_ = np.clip(lam[g] + (nd[g] - np.einsum("ijk,ijk->i", A[g], D[K[g]]) - SOFT * lam[g]) / (dn[g] + SOFT), 0, PULL); s_ = new_ - lam[g]; lam[g] = new_; worst = max(worst, float(np.abs(s_ * dn[g]).max()))
            np.add.at(D, K[g], A[g] * s_[:, None, None])
        if worst < 0.02:
            break
    return D, int(H["sw"][o].sum()), worst


def harm(D, M, box, i, g, v0, v1):
    """unique vertices of i whose move does harm: a new spike against the source, a nerve or vessel (that does not run inside the
    muscle on the source) newly covered by more than GRAZE mm of muscle (4 mm around it), or more than GRAZE mm into a bone. Each time with the ring around it."""
    F = D[i]["F"]; a, b = v0[g.first].astype(float), v1[g.first]; mv = np.linalg.norm(b - a, axis=1) > 0.05; out = np.zeros(g.n, bool)
    if not mv.any():
        return out
    ref = M[i]["V"] if M is not D and S.twin(M, D, i) else v0; sp = lambda v: (lambda k: k.seed[k.g.inv[g.first]])(S.Spikes(ref, v, F)); out |= sp(v1) & mv & ~sp(v0)
    if D[i]["sys"] == "muscle":
        near = np.unique(np.concatenate(box.T.query_ball_point(np.vstack([a[mv], b[mv]]), 6.0)).astype(int))
        if len(near):
            w = lambda V, P: S.inside(V, F, P); P, Q = box.P[near], box.Q[near]; z = w(v1, P) & ~w(v0, P); q = z & np.isfinite(Q[:, 0])
            if q.any():                                    # it runs inside the muscle on the source too
                z[q] = ~w(M[i]["V"], Q[q])
            new = P[z]
            if len(new):
                new = new[trimesh.proximity.closest_point(trimesh.Trimesh(v1, F, process=False), new)[1] > GRAZE]
            if len(new):
                out |= mv & (cKDTree(new).query(b)[0] < 4.0)
    for v in box.bones.values():
        lo, hi = v["V"].min(0), v["V"].max(0); m = np.flatnonzero(mv & ((b > lo) & (b < hi)).all(1))
        if len(m):
            m = m[S.inside(v["V"], v["F"], b[m]) & ~S.inside(v["V"], v["F"], a[m])]
            if len(m):
                out[m[trimesh.proximity.closest_point(trimesh.Trimesh(v["V"], v["F"], process=False), b[m])[1] > GRAZE]] = True
    return out | ((g.A @ out.astype(float)) > 0)


def relayer(key, M, F, fbx, geo0, log, steps=("muscle", "fascia")):
    D = F if key == "base_f" else M; geo = dict(geo0); bt = bone_tree(D); box = Contents(D, M); G, before, total, skip, drawn = {}, {}, {}, {}, {}
    for which in ("muscle", "fascia"):
        if which not in steps:
            cur, src, sV, mp = setup(key, M, F, fbx, which, geo); before[which] = S.ranked(S.swaps(cur, src, sV, mp), cur); continue
        block = {}; start = dict(geo), dict(total)
        for trial in range(TRIALS):
            geo, total = dict(start[0]), dict(start[1])
            movable = (which,); active = set()
            for rnd in range(ROUNDS):
                cur, src, sV, mp = setup(key, M, F, fbx, which, geo); H = S.swaps(cur, src, sV, mp, keep=KEEP); R = S.ranked(H, cur); sysof = [D[i]["sys"] for i in cur.ids]
                if rnd == 0:
                    before[which] = R
                bad = 0.0
                for r in R:
                    p, c = r["poking"], r["cover"]
                    if r["area_mm2"] < MIN_AREA:
                        continue
                    if not {D[p]["sys"], D[c]["sys"]} & set(movable):
                        why = "neither layer is one this step moves"
                    elif r["depth_median_mm"] > DEEP:
                        why = "deeper than a layer swap (different shape)"
                    elif any(KEEP_TAGS.search(str(D[q]["rec"].get("procedural_badge", ""))) for q in (p, c)):
                        why = "palm layers of Q340 / Q349"
                    else:
                        active |= {q for q in (p, c) if D[q]["sys"] in movable}; bad += r["area_mm2"]; continue
                    if which == "muscle" or "fascia" in (D[p]["sys"], D[c]["sys"]):
                        skip[(p, c)] = why
                if bad == 0 or (rnd and bad > 0.85 * last):       # no longer worth a further move: keep the state before the last step unless it was better
                    if rnd and bad > last:
                        geo, total = old
                    break
                last, old = bad, (dict(geo), dict(total))
                act = np.array([i in active for i in cur.ids]); free = np.zeros(len(cur.V), bool); w2i = np.zeros(len(cur.V), int); n = 0
                for i in cur.ids:
                    v0 = D[i]["V"]; o = cur.off[i]
                    if i not in G:
                        G[i] = S.Graph(v0.astype(float), D[i]["F"])
                    g = G[i]; w2i[o:o + len(v0)] = n + g.inv; n += g.n
                    if i in active:
                        free[o:o + len(v0)] = (bt.query(v0[g.first])[0] >= (ON_BONE if which == "muscle" else 0.3))[g.inv] & ~block.get(i, np.zeros(g.n, bool))[g.inv]
                ok = (act[H["a"]] | act[H["b"]]) & (~H["sw"] | (H["g"] <= DEEP)); z = ok & H["sw"]
                if not z.any():
                    break
                ok &= cKDTree(H["pa"][z]).query(H["pa"], distance_upper_bound=15.0)[0] < 15.0; X, rays, rest = settle(cur, {k: v[ok] for k, v in H.items()}, free, w2i, n); big = 0.0
                for i in active:
                    v0 = D[i]["V"]; o = cur.off[i]; g = G[i]; x = X[w2i[o + g.first]]
                    if not np.abs(x).any():
                        continue
                    T = total.get(i, np.zeros_like(x)) + x; l = np.linalg.norm(T, axis=1); T[l > CAP] *= (CAP / l[l > CAP])[:, None]; step = T - total.get(i, 0); total[i] = T
                    geo[i] = geo.get(i, v0).astype(float) + step[g.inv]; big = max(big, float(np.linalg.norm(step, axis=1).max()))
                print(f"  {which} round {rnd}: swapped {bad:.0f} mm2 in pairs over {MIN_AREA:.0f} mm2, {len(active)} structures, {rays} rays, unsolved {rest:.2f}, largest step {big:.2f} mm", [(r["poking"][-34:], r["cover"][-34:], r["area_mm2"]) for r in R][:DEBUG], flush=True)
                if big < 0.05:
                    break
            bad_v = {}
            for i in total:
                if D[i]["sys"] == which:
                    h = harm(D, M, box, i, G[i], np.asarray(start[0].get(i, D[i]["V"]), float), geo[i])
                    if h.any():
                        bad_v[i] = h
            print(f"  {which} trial {trial}: harm at", {i: int(h.sum()) for i, h in bad_v.items()}, flush=True)
            for i, h in bad_v.items():
                block[i] = block.get(i, np.zeros(G[i].n, bool)) | h
            if not bad_v:
                break
        else:                                                     # what still does harm after the last trial goes back
            for i, h in bad_v.items():
                total[i][h] = 0; geo[i] = np.asarray(start[0].get(i, D[i]["V"]), float) + total[i][G[i].inv]
        log.setdefault("held_back", {}).update({i: int(h.sum()) for i, h in block.items()})
    after = {}
    for which in ("muscle", "fascia"):
        cur, src, sV, mp = setup(key, M, F, fbx, which, geo); after[which] = S.ranked(S.swaps(cur, src, sV, mp), cur)
    if True:
        rows = []
        for which in ("muscle", "fascia"):
            a = {(r["poking"], r["cover"]): r for r in after[which]}; b = {(r["poking"], r["cover"]): r for r in before[which]}
            for k in sorted(set(a) | set(b)):
                if which == "fascia" and not any(D[q]["sys"] == "fascia" for q in k):
                    continue
                x, y = b.get(k), a.get(k); z = x or y
                if which not in steps:
                    skip.setdefault(k, "this step was not run")
                if max(x["area_mm2"] if x else 0, y["area_mm2"] if y else 0) < 5:
                    continue
                rows.append(dict(poking=k[0], cover=k[1], area_before_mm2=x["area_mm2"] if x else 0.0, area_after_mm2=y["area_mm2"] if y else 0.0, depth_before_mm=[z["depth_median_mm"], z["depth_max_mm"]],
                                 depth_after_mm=[y["depth_median_mm"], y["depth_max_mm"]] if y else [0, 0], view=z["view"], at=z["at"], not_moved_because=skip.get(k, "")))
        rows.sort(key=lambda r: -r["area_before_mm2"]); log["layers"] = rows
    log["raised"] = {i: stats(np.linalg.norm(T, axis=1)[np.linalg.norm(T, axis=1) > 0.01]) for i, T in total.items() if (np.linalg.norm(T, axis=1) > 0.01).any()}
    return geo


def hold_bones(D, M, geo, log):
    """last guard, over both steps: a moved vertex goes back where it was if it lay within 1 mm of a bone on this page and on the source (an
    attachment) and has left it, or if it went more than 0.5 mm deeper into a bone; the record of each structure is counted again"""
    T = bone_tree(D); TM = bone_tree(M) if M is not D else T; bones = [v for v in D.values() if v["sys"] == "bone"]; back = {}
    for i in geo:
        a, b = D[i]["V"].astype(float), np.asarray(geo[i], float).copy(); m = np.linalg.norm(a - b, axis=1) > 0.01; h = m & (T.query(a)[0] < 1.0) & (T.query(b)[0] > 1.45)
        if h.any() and S.twin(M, D, i):
            h &= TM.query(M[i]["V"])[0] < 1.0
        for v in bones:
            z = np.flatnonzero(m & ((b > v["V"].min(0)) & (b < v["V"].max(0))).all(1)); z = z[S.inside(v["V"], v["F"], b[z])] if len(z) else z
            if len(z):
                t = trimesh.Trimesh(v["V"], v["F"], process=False); d = trimesh.proximity.closest_point(t, b[z])[1] - np.where(S.inside(v["V"], v["F"], a[z]), trimesh.proximity.closest_point(t, a[z])[1], 0); h[z[d > 0.45]] = True
        if h.any():
            g = S.Graph(a, D[i]["F"]); u = np.zeros(g.n, bool); u[g.inv[h]] = True; h = u[g.inv]; b[h] = a[h]; geo[i] = b; back[i] = int(u.sum())
            sp = next((r for r in log.get("spikes", []) if r["id"] == i and "move" in r), None); d = np.linalg.norm(b - a, axis=1)[g.first]
            for box_, key in ((sp, "move"), (log["raised"], i)):
                if box_ is not None and key in box_:
                    if (sp is None) != (i not in log["raised"]) and (d > 0.01).any():
                        box_[key] = stats(d[d > 0.01])
                    else:                                  # both steps, or nothing left: only the count is known
                        box_[key]["vertices"] = max(0, box_[key]["vertices"] - back[i])
    log["back_to_the_bone"] = back; return geo


def through_skin(D, geo):
    """pixels where a muscle or fascia is drawn in front of the skin that lies within 12 mm behind it (whole body, 14 views)"""
    ids = [i for i, v in D.items() if v["sys"] in ("skin", "muscle", "fascia")]; c = S.Scene(D, ids, geo); sk = np.array([D[i]["sys"] == "skin" for i in ids]); n = 0
    lo, hi = c.V.min(0), c.V.max(0); mid = (lo + hi) / 2; co = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]) - mid
    for _, d in S.views():
        d, r, u = S.frame(d); hx, hy = np.abs(co @ r).max(), np.abs(co @ u).max(); X, Y = np.meshgrid(np.arange(-hx, hx, 2.0), np.arange(-hy, hy, 2.0))
        t, _, P = c.hit(mid + X.reshape(-1, 1) * r + Y.reshape(-1, 1) * u - d * 1500, d); a = c.lab[t]; k = ~sk[a]; l, *_ = c.next_other(P[k] + d * 0.01, d, a[k], 12.0); n += int(sk[l[l >= 0]].sum())
    return n


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--key", required=True, choices=sorted(S.DIRS)); ap.add_argument("--src", required=True); ap.add_argument("--source-m")
    ap.add_argument("--fbx", nargs="*", default=[]); ap.add_argument("--report", required=True); ap.add_argument("--write", action="store_true"); ap.add_argument("--steps", nargs="*", default=["muscle", "fascia"]); a = ap.parse_args(argv)
    root = Path(a.src).resolve()
    if a.write and "/build/" in str(root) + "/":
        raise SystemExit("Q556: refusing to write into build/")
    D = S.load(root, a.key)
    if any(TAG + " " in str((v["rec"] or {}).get("procedural_badge", "")) for v in D.values()):
        raise SystemExit("Q556: the page already carries this round")
    M = S.load(a.source_m or root, "base_m") if a.key == "base_f" else D; F = D; log = {"round": TAG, "page": a.key}; fbx = None; geo = {}
    if a.key == "base_f":
        geo = despike(M, F, log); print("spikes: structures", len(log["spikes"]), "changed", len(geo), "vertices", sum(r.get("move", {}).get("vertices", 0) for r in log["spikes"]), flush=True)
    else:
        if not a.fbx:
            raise SystemExit("Q556: Base·M is compared with the Z-Anatomy FBX files: give --fbx")
        fbx = S.Fbx(M, a.fbx)
    geo = relayer(a.key, M, F, fbx, geo, log, tuple(a.steps)); geo = hold_bones(D, M, geo, log); log["pixels_in_front_of_skin"] = [through_skin(D, {}), through_skin(D, geo)]; print("in front of skin", log["pixels_in_front_of_skin"])
    sp = {r["id"]: r for r in log.get("spikes", []) if "move" in r}; badge = {}
    for i in geo:
        b = []
        if i in sp and sp[i]["move"]["vertices"]:
            m = sp[i]["move"]; b.append(f"Q556 spikes: {m['vertices']} vertices put back to the shape of the Z-Anatomy source mesh, carried by this body's local warp (mean {m['mean_mm']} mm, 95 % {m['p95_mm']}, max {m['max_mm']}).")
        if i in log["raised"] and log["raised"][i]["vertices"]:
            m = log["raised"][i]; b.append(f"Q556 rule-based layer order: {m['vertices']} vertices moved so that the layers lie over one another in the order of the source (mean {m['mean_mm']} mm, 95 % {m['p95_mm']}, max {m['max_mm']}; clearance {CLEAR} mm is our choice).")
        badge[i] = "|| " + " ".join(b) if b else ""
    geo = {i: v for i, v in geo.items() if badge[i]}
    log["changed"] = sorted(geo); Path(a.report).write_text(json.dumps(log, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if a.write:
        d = root / S.DIRS[a.key]; print("wrote", write_copy(d, d, geo, D, badge))
    print("Q556_FIX", a.key, "structures changed:", len(geo))


if __name__ == "__main__":
    main()
