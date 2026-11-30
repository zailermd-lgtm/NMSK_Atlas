#!/usr/bin/env python3
"""Q403 part 2: pose-space correctives for the axilla ("keep the cover"), Base · Male / Base · Female.

    python3 scripts/anatomy/q403/psd_q403.py nodes --page-dir DIR --rig RIG0.json --out NODES_DIR [--part i/n] [--node FX,AB] [--cache C]
    python3 scripts/anatomy/q403/psd_q403.py build --page-dir DIR --rig RIG0.json --nodes-dir NODES_DIR --out RIG1.json

Q402 showed that no weight set and no helper (a fixed blend of rotations) puts the axilla right in every plane: in shoulder
flexion the axillary skin is carried in towards the joint and the upper-arm / axillary structures come out through it. A
pose-space corrective (pose-space deformation: Lewis, Cordner & Fong, SIGGRAPH 2000 -- correctives defined at sample poses in the
rest frame, interpolated over the pose space, then skinned) is added on top of the skinning, per shoulder:

  pose space   the shoulder's flexion and abduction values (the dofs of the slider); grid gx (flexion) x gy (abduction) holding the
               joint's rest values as a node, bilinear between nodes (fk.py cor_weights, pose.js corWeights). Axial rotation is
               not a coordinate (the correctives are computed at its rest value). Convention of this project, not a measured law.
  sample       at each node both arms are posed there (pose_replica / the page's rig with Q402 helpers) and, iterated:
    1. SKIN (keep the cover): every vertex of a tested structure near the shoulder that is outside the skin (the Q394/Q400 test:
       outer sheet distance, ray parity + winding number) asks the skin over it to move OUT along the outer-sheet normal by its
       excess + GAP_SKIN; a skin vertex takes the largest such request within a radius that grows with the request
       (k(r) = (1 - (r/R)^2)^2, R = max(R0, CR x request)), in the direction of the requests' weighted mean normal. ITER_SKIN rounds.
    2. STRUCTURES: what is still outside moves IN along the normal by its excess + GAP_IN, its own neighbours following with a
       slope SLOPE mm per mm (each cross-section together); bone / cartilage never.
  storage      the offsets are turned back into the REST frame of each vertex (inverse of its own dual-quaternion blend at that
               pose), so that pose.js adds them to the rest vertex before skinning; int16 at 0.01 mm, only vertices that move.
Only the shoulder region (within ROI mm of the shoulder centre, on that side) is corrected; the rest node carries nothing, so the
rest pose and every pose with the shoulders at rest are exactly as before. Display rule (rule-based), not a soft-tissue
simulation; the numbers are judged with the Q394 verifier and the Q401 fold / tear guard.
"""
from __future__ import annotations

import argparse, base64, json, os, sys, time, zlib
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
for _p in ("q394", "q384", "q241"):
    sys.path.insert(0, str(HERE.parent / _p))
import under_skin_q394 as U  # noqa: E402
import pose_replica_q384 as PR  # noqa: E402

ROI = 260.0          # mm from the shoulder centre (that side)
GAP_SKIN = 1.5       # mm: the skin moves out until the structure is this far under its outer surface
GAP_IN = 0.5         # mm: a structure still outside moves in to this depth
R0, CR = float(os.environ.get('Q403_R0', 25.0)), float(os.environ.get('Q403_CR', 4.0))   # skin request radius: max(R0, CR x request) mm
CAP_SKIN, CAP_IN = 40.0, 15.0
ITER_SKIN = int(os.environ.get('Q403_ITER', 3))
DEPTH = 35.0        # mm under the outer skin at rest: deeper vertices are not tested
NEAR = 12.0         # after round 0 only vertices outside or within NEAR mm under the skin are re-tested
SLOPE = 0.3
SMOOTH_R = float(os.environ.get('Q403_SMOOTH_R', 10.0))     # mm
REPAIR = os.environ.get('Q403_REPAIR', '0') == '1'   # measured, not used: the fold repair did not converge (docs)
SPUSH = int(os.environ.get('Q403_SPUSH', 2))   # rounds of the structure push
REPAIR_IT = int(os.environ.get('Q403_REPAIR_IT', 3))
REPAIR_R = float(os.environ.get('Q403_REPAIR_R', 12.0))
ALIGN = float(os.environ.get('Q403_ALIGN', 0))
RELAX_IT = int(os.environ.get('Q403_RELAX_IT', 0))
RELAX_R = float(os.environ.get('Q403_RELAX_R', 5.0))
SMOOTH_IT = int(os.environ.get('Q403_SMOOTH_IT', 4))
SMOOTH_KEEP = os.environ.get('Q403_SMOOTH_KEEP', '0') == '1'   # a vertex keeps its own request where the average is smaller
NO_MOVE = ("bone", "cartilage")
UNIT = 0.01
STORE_UNIT = float(os.environ.get('Q403_STORE_UNIT', 0.1))   # mm per int16 step in the page's blob
CTRL_H = float(os.environ.get('Q403_CTRL_H', 10.0))          # mm: control-vertex spacing of the stored offsets
CTRL_TOL = float(os.environ.get('Q403_CTRL_TOL', 1.0))      # mm: a vertex the controls miss by more becomes a control
MIN_OFF = float(os.environ.get('Q403_MIN_OFF', 0.1))        # mm: smaller node offsets are not stored


def dq_rot(sg, w, M):
    """per-vertex rotation of the dual-quaternion blend (pose_replica dqs)"""
    Q = np.array([PR.m2q(m[:3, :3]) for m in M])
    b = np.zeros((len(sg), 4)); q0 = Q[sg[:, 0]]
    for k in range(sg.shape[1]):
        qk = Q[sg[:, k]]; sgn = np.where((qk * q0).sum(1) < 0, -1.0, 1.0)
        b += (w[:, k] * sgn)[:, None] * qk
    b /= np.linalg.norm(b, axis=1, keepdims=True)
    w_, x, y, z = b.T
    return np.stack([1 - 2*(y*y + z*z), 2*(x*y - w_*z), 2*(x*z + w_*y), 2*(x*y + w_*z), 1 - 2*(x*x + z*z), 2*(y*z - w_*x),
                     2*(x*z - w_*y), 2*(y*z + w_*x), 1 - 2*(x*x + y*y)], 1).reshape(-1, 3, 3)


class Ctx:
    def __init__(self, page, rig_path, cache=None, roi=ROI):
        t0 = time.time()
        U.DIGITS = False                      # the shoulder region has no digits; the digit test is not needed here
        self.pg = pg = U.Page(page, rig_path, cache)
        self.rig, self.W, self.blend = pg.rig()
        PR._COR.pop(id(self.rig), None)       # samples are taken on the rig WITHOUT correctives
        self.rig.pop("correctives", None); self.rig.pop("correctives_1d", None)   # Q404: and the one-dof ones
        J = {j["id"]: j for j in self.rig["joints"]}
        self.J = J
        self.sides = {s: np.array(J["shoulder_" + s]["c"]) for s in "lr"}
        self.cls = pg.cls(); self.seen = pg.seen()
        inc, _ = pg.tested()
        C = np.vstack(list(self.sides.values()))
        near = lambda v: np.min(np.linalg.norm(v[:, None, :] - C[None], axis=2), 1) < roi  # noqa: E731
        self.sids = [k for k in inc if self.W[pg.idx[k]][0] != "rigid" and pg.sys[k] not in NO_MOVE and near(pg.V[k]).any()]
        self.skin = pg.skin_ids
        # region vertices (that side, within ROI): the only ones a corrective may move
        self.reg = {}
        for k in self.skin + self.sids:
            if self.W[pg.idx[k]][0] == "rigid":
                continue
            v = pg.V[k]
            m = np.zeros(len(v), bool)
            for s, c in self.sides.items():
                m |= (np.linalg.norm(v - c, axis=1) < roi) & (np.sign(v[:, 0]) == np.sign(c[0]))
            if m.any():
                self.reg[k] = m
        self.sids = [k for k in self.sids if k in self.reg]
        self.ridx = {k: np.where(self.reg[k])[0] for k in self.reg}
        # test only what lies within DEPTH of the outer skin at rest (deeper tissue -- viscera, deep muscle -- cannot reach it)
        sk0 = U.Skin(self.skin, {k: pg.V[k] for k in self.skin}, pg.F, self.cls, seen=self.seen)
        for k in self.sids:
            so, _, _, _ = sk0.outer.query(pg.V[k][self.ridx[k]])
            self.ridx[k] = self.ridx[k][so > -DEPTH]
        self.sids = [k for k in self.sids if len(self.ridx[k])]
        print(f"Ctx {pg.d.name}: {len(self.sids)} structures, {sum(m.sum() for m in self.reg.values())} region vertices; "
              f"{time.time() - t0:.0f}s", flush=True)

    def smoother(self, keys, Ms_):
        """row-normalised Gaussian (sigma SMOOTH_R) over the region skin's REST positions within 2 SMOOTH_R (cached)"""
        if getattr(self, "_A", None) is None:
            from scipy.sparse import csr_matrix
            X = np.vstack([self.pg.V[k][m] for k, m in zip(keys, Ms_)])
            t = cKDTree(X)
            G = t.sparse_distance_matrix(t, 2 * SMOOTH_R, output_type="coo_matrix")
            w = np.exp(-(G.data / SMOOTH_R) ** 2)
            A = csr_matrix((w, (G.row, G.col)), shape=(len(X), len(X)))
            A.setdiag(1.0)
            sw = np.asarray(A.sum(1)).ravel()
            from scipy.sparse import diags
            self._A = diags(1.0 / sw) @ A
        return self._A

    def vnormals(self, k, P):
        """outward vertex normals of a skin piece posed at P (outer-sheet faces as wound, inner-sheet faces flipped, walls not
        counted; a vertex of no sheet face: 0)"""
        F = self.pg.F[k]; c = self.cls[k]
        sg = np.where(np.isin(c, (1, 2)), 1.0, np.where(np.isin(c, (-1, -2, 3)), -1.0, 0.0))
        fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]) * sg[:, None]
        N = np.zeros_like(P)
        for j in range(3):
            np.add.at(N, F[:, j], fn)
        return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)

    def state(self, fx, ab):
        return {"j": {"shoulder_l": {"flex": fx, "abd": ab}, "shoulder_r": {"flex": fx, "abd": ab}}}

    def pose(self, M, ids, off):
        out = {}
        for k in ids:
            o = self.W[self.pg.idx[k]]; v = self.pg.V[k]
            if k in off:
                v = v + off[k]
            out[k] = v @ M[o[1]][:3, :3].T + M[o[1]][:3, 3] if o[0] == "rigid" else self.blend(v, o[1], o[2], M)
        return out

    def rots(self, M, k):
        o = self.W[self.pg.idx[k]]
        return dq_rot(o[1], o[2], M)

    def test(self, sk, pos, keep=None):
        ids = self.sids
        P = np.vstack([pos[k][self.ridx[k]] for k in ids]); own = np.repeat(np.arange(len(ids)), [len(self.ridx[k]) for k in ids])
        if keep is not None:      # only these are tested (the others: far under the skin, reported as -inf)
            o_ = np.zeros(len(P), bool); so_ = np.full(len(P), -1e9); q_ = np.zeros_like(P)
            o_[keep], so_[keep], _, _, _, q_[keep] = sk.test(P[keep])
            out, so, q = o_, so_, q_
        else:
            out, so, si, sown, tang, q = sk.test(P)
        c = np.where(out)[0]
        if len(c):
            conf = sk.confirm(P[c]); out[c[~conf]] = False
        return P, own, out, so, q


def flipmask(V0, V1, F, ring=12.0, faces=None):
    """faces folded by the pose (skin_stretch_q401.flips, per face): the posed normal against the rest normal carried by the rigid
    motion fitted to the face's 12 mm neighbourhood"""
    n0 = np.cross(V0[F[:, 1]] - V0[F[:, 0]], V0[F[:, 2]] - V0[F[:, 0]]); n1 = np.cross(V1[F[:, 1]] - V1[F[:, 0]], V1[F[:, 2]] - V1[F[:, 0]])
    a0 = np.linalg.norm(n0, axis=1); a1 = np.linalg.norm(n1, axis=1); c0 = V0[F].mean(1); tr = cKDTree(V0)
    bad = np.zeros(len(F), bool)
    for i in (np.where(a0 > 1e-8)[0] if faces is None else [f for f in faces if a0[f] > 1e-8]):
        nb = tr.query_ball_point(c0[i], ring)
        if len(nb) < 4:
            nb = tr.query(c0[i], k=min(6, len(V0)))[1]
        A = V0[nb] - V0[nb].mean(0); B = V1[nb] - V1[nb].mean(0)
        u, _, vt = np.linalg.svd(A.T @ B); dd = np.sign(np.linalg.det(u @ vt)); Rm = (u @ np.diag([1, 1, dd]) @ vt).T
        bad[i] = (Rm @ n0[i]) @ n1[i] < 0 or a1[i] < 1e-3 * a0[i]
    return bad


def repair(ctx, M, R, off, log=print):
    """the skin corrective must not fold the skin where the plain skinning did not: on every face that the corrective folds, the
    corrective of its vertices is replaced by its Gaussian mean over REPAIR_R mm of posed skin (all pieces together); REPAIR_IT
    rounds, then any face still newly folded keeps the plain skinning on its vertices, faded over REPAIR_R"""
    pg = ctx.pg
    keys = [k for k in ctx.skin if k in off]
    if not keys:
        return off, {}
    p0 = ctx.pose(M, keys, {})
    b0 = {k: flipmask(pg.V[k], p0[k], pg.F[k]) for k in keys}
    hist = []
    for r in range(REPAIR_IT + 1):
        p1 = ctx.pose(M, keys, off)
        bad = {}
        for k in keys:
            mv = np.linalg.norm(off[k], axis=1) > UNIT
            fc = np.where(mv[pg.F[k]].any(1))[0]
            b1 = flipmask(pg.V[k], p1[k], pg.F[k], faces=fc)
            nf = np.where(b1 & ~b0[k])[0]
            if len(nf):
                bad[k] = np.unique(pg.F[k][nf])
        hist.append(sum(len(np.unique(v)) for v in bad.values()))
        log(f"    repair {r}: {len(bad)} pieces, {hist[-1]} vertices of newly folded faces")
        if not bad:
            break
        S = np.vstack([p0[k] for k in keys]); Dp = np.vstack([p1[k] - p0[k] for k in keys])
        o0 = np.r_[0, np.cumsum([len(p0[k]) for k in keys])]
        tgt = np.concatenate([o0[keys.index(k)] + v for k, v in bad.items()])
        tS = cKDTree(S)
        nb = tS.query_ball_point(S[tgt], REPAIR_R)
        if r < REPAIR_IT:
            new = np.array([(np.exp(-(np.linalg.norm(S[j] - S[t], axis=1) / (REPAIR_R / 2)) ** 2)[:, None] * Dp[j]).sum(0) /
                            np.exp(-(np.linalg.norm(S[j] - S[t], axis=1) / (REPAIR_R / 2)) ** 2).sum() for t, j in zip(tgt, nb)])
            Dp[tgt] = new
        else:
            ring = np.unique(np.concatenate(nb))
            d = cKDTree(S[tgt]).query(S[ring])[0]
            Dp[ring] *= np.clip(d / REPAIR_R, 0, 1)[:, None]
        for i, k in enumerate(keys):
            off[k] = np.einsum("nji,nj->ni", R[k], Dp[o0[i]:o0[i + 1]])
    return off, {"newly_folded_vertices": hist}


def node(ctx: Ctx, fx, ab, log=print):
    """the corrective at one node -> {structure id: rest-space offsets (nv, 3)} and a report"""
    pg = ctx.pg
    M = U.fk(ctx.rig, ctx.state(fx, ab))
    R = {k: ctx.rots(M, k) for k in ctx.reg}
    off = {}
    rep = {"node": [fx, ab], "rounds": []}
    allids = ctx.skin + ctx.sids
    extra = [k for k in pg.ids if U.SKIN_SKIP.search(k) and pg.sys.get(k) == "skin"]
    keep = None
    repaired = False
    for it in range(ITER_SKIN + SPUSH + 1):
        if it == ITER_SKIN and REPAIR:
            off, rep["repair"] = repair(ctx, M, R, off, log); repaired = True
        pos = ctx.pose(M, allids + extra, off)
        sk = U.Skin(ctx.skin, pos, pg.F, ctx.cls, seen=ctx.seen)
        P, own, out, so, q = ctx.test(sk, pos, keep)
        if keep is None:
            keep = np.where(so > -NEAR)[0]
        nout = int(out.sum()); mx = float(so[out].max()) if nout else 0.0
        per = {}
        for i in np.unique(own[out]):
            per[ctx.sids[i]] = int((own[out] == i).sum())
        rep["rounds"].append(dict(it=it, outside=nout, structures=len(per), max_mm=round(mx, 3)))
        log(f"  node {fx:g},{ab:g} round {it}: {len(per)} structures / {nout} vertices outside, deepest {mx:.1f} mm")
        if it == ITER_SKIN + SPUSH or not nout:
            break
        ix = np.where(out)[0]
        _, _, t, _ = sk.outer.query(P[ix])
        n = sk.outer.N[t]; e = so[ix]; qo = q[ix]
        if it < ITER_SKIN:
            # ---- 1. skin out over what is outside
            # one request per 2 mm voxel (the deepest)
            key = np.floor(qo / 2.0).astype(np.int64)
            _, inv = np.unique(key, axis=0, return_inverse=True)
            inv = inv.ravel()
            best = {}
            for j, g in enumerate(inv):
                if g not in best or e[j] > e[best[g]]:
                    best[g] = j
            sel = np.array(sorted(best.values()))
            req = np.minimum(e[sel] + GAP_SKIN, CAP_SKIN); Rp = np.maximum(R0, CR * req)
            tq = cKDTree(qo[sel]); rmax = float(Rp.max())
            keys = [k for k in ctx.skin if k in ctx.reg]
            Ms_ = [np.where(ctx.reg[k])[0] for k in keys]
            S = np.vstack([pos[k][m] for k, m in zip(keys, Ms_)])
            D = cKDTree(S).sparse_distance_matrix(tq, rmax, output_type="coo_matrix")
            if D.nnz == 0:
                continue
            r, c, d = D.row, D.col, D.data
            kk = np.clip(1 - (d / Rp[c]) ** 2, 0, None) ** 2
            if ALIGN:
                # a request acts only on skin that faces the same way (the chest skin, not the arm skin across the axilla)
                NV = np.vstack([ctx.vnormals(k, pos[k])[m] for k, m in zip(keys, Ms_)])
                kk = kk * np.clip((NV[r] * n[sel][c]).sum(1), 0, None) ** ALIGN
            av = req[c] * kk
            amax = np.zeros(len(S)); np.maximum.at(amax, r, av)
            dirv = np.zeros((len(S), 3)); np.add.at(dirv, r, av[:, None] * n[sel][c])
            ln = np.linalg.norm(dirv, axis=1); ok = (amax > 1e-3) & (ln > 1e-9)
            Dp = np.zeros((len(S), 3)); Dp[ok] = dirv[ok] / ln[ok, None] * amax[ok, None]
            if SMOOTH_IT:
                # the request field is smoothed ALONG THE SKIN: Gaussian average over the REST-pose neighbourhood (SMOOTH_R; all pieces
                # together, so seams stay closed; the arm and the chest skin are not neighbours at rest, so the axilla does not mix them)
                A = ctx.smoother(keys, Ms_)
                for _ in range(SMOOTH_IT):
                    Dp = A @ Dp
            if RELAX_IT:
                # relax the skin where it is moved (and around it): each vertex goes half way to the Gaussian mean of the posed skin
                # within RELAX_R (all pieces together) -- a fold of the collapsed sheet is opened, not pushed out folded
                zone = np.where(np.linalg.norm(Dp, axis=1) > 0)[0]
                if len(zone):
                    X = S + Dp
                    tS = cKDTree(S)
                    zone = np.unique(np.concatenate(tS.query_ball_point(S[zone], RELAX_R)))
                    for _ in range(RELAX_IT):
                        G = cKDTree(X).sparse_distance_matrix(cKDTree(X[zone]), RELAX_R, output_type="coo_matrix")
                        wg = np.exp(-(G.data / (RELAX_R / 2)) ** 2)
                        A = np.zeros((len(zone), 3)); np.add.at(A, G.col, wg[:, None] * X[G.row])
                        sw = np.zeros(len(zone)); np.add.at(sw, G.col, wg)
                        X[zone] = X[zone] + 0.5 * (A / sw[:, None] - X[zone])
                    Dp = X - S
            o0 = 0
            for k, m in zip(keys, Ms_):
                Dk = Dp[o0:o0 + len(m)]; o0 += len(m)
                if not np.abs(Dk).max() > 0:
                    continue
                Dr = np.einsum("nji,nj->ni", R[k][m], Dk)          # posed -> rest frame: R^T d
                o = off.setdefault(k, np.zeros_like(pg.V[k]))
                o[m] += Dr
        else:
            # ---- 2. structures in over what is still outside
            for i in np.unique(own[ix]):
                k = ctx.sids[i]
                if k not in ctx.reg:
                    continue
                sel = ix[own[ix] == i]
                base = np.where(own == i)[0][0]
                vi = ctx.ridx[k][sel - base]
                a0 = np.minimum(e[np.isin(ix, sel)] + GAP_IN, CAP_IN); nn = n[np.isin(ix, sel)]
                Pk = pos[k]
                tv = cKDTree(Pk[vi]); rad = float(a0.max()) / SLOPE
                cand = np.where(ctx.reg[k])[0]
                d, j = tv.query(Pk[cand], k=min(8, len(vi)), distance_upper_bound=rad)
                d = np.atleast_2d(d.T).T if d.ndim == 1 else d; j = np.atleast_2d(j.T).T if j.ndim == 1 else j
                valid = np.isfinite(d)
                aa = np.where(valid, a0[np.minimum(j, len(vi) - 1)] - SLOPE * np.where(valid, d, 0), 0)
                jb = np.argmax(aa, 1); am = aa[np.arange(len(cand)), jb]
                mv = am > 1e-3
                if not mv.any():
                    continue
                Dp = -nn[j[np.arange(len(cand)), jb][mv]] * am[mv, None]
                Dr = np.einsum("nji,nj->ni", R[k][cand[mv]], Dp)
                o = off.setdefault(k, np.zeros_like(pg.V[k]))
                o[cand[mv]] += Dr
    if REPAIR and not repaired:
        off, rep["repair"] = repair(ctx, M, R, off, log)
    rep["final"] = rep["rounds"][-1]
    return {k: v for k, v in off.items() if np.abs(v).max() > UNIT}, rep


def _map(X, ctrl):
    k = min(3, len(ctrl))
    d, j = cKDTree(X[ctrl]).query(X, k=k)
    d = d.reshape(len(X), k); j = j.reshape(len(X), k)
    if k < 3:
        d = np.hstack([d, np.full((len(X), 3 - k), np.inf)]); j = np.hstack([j, np.repeat(j[:, :1], 3 - k, 1)])
    w = 1.0 / np.maximum(d, 1e-3) ** 2; w[~np.isfinite(d)] = 0
    w[d[:, 0] < 1e-6] = [1, 0, 0]
    w /= w.sum(1, keepdims=True)
    return j, w


def controls_fit(X, h, Ds, tol, force=None):
    """controls() refined: every vertex whose offset the controls miss by more than tol mm at any node becomes a control itself;
    `force` (positions in X): always controls (the seam vertices, so that coincident vertices of two pieces stay together)"""
    ctrl, cid, w = controls(X, h)
    if force is not None and len(force):
        ctrl = np.unique(np.concatenate([ctrl, force])); cid, w = _map(X, ctrl)
    for _ in range(4):
        err = np.zeros(len(X))
        for D in Ds:
            err = np.maximum(err, np.linalg.norm(np.einsum("vk,vkc->vc", w, D[ctrl][cid]) - D, axis=1))
        add = np.where(err > tol)[0]
        if not len(add):
            break
        ctrl = np.unique(np.concatenate([ctrl, add]))
        cid, w = _map(X, ctrl)
    return ctrl, cid, w


def controls(X, h):
    """control vertices of a point set (one per h-mm voxel, the vertex nearest the voxel centre of its points) and, per point, its
    3 nearest controls with inverse-square-distance weights (a control: itself, weight 1) -> (ctrl ids, cid (n, 3), w (n, 3))"""
    if h <= 0 or len(X) <= 3:
        c = np.arange(len(X))
        cid = np.repeat(c[:, None], 3, 1); w = np.zeros((len(X), 3)); w[:, 0] = 1
        return c, cid, w
    key = np.floor(X / h).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel()
    ctrl = []
    for g in range(inv.max() + 1):
        m = np.where(inv == g)[0]
        ctrl.append(m[np.argmin(np.linalg.norm(X[m] - X[m].mean(0), axis=1))])
    ctrl = np.array(sorted(ctrl))
    k = min(3, len(ctrl))
    d, j = cKDTree(X[ctrl]).query(X, k=k)
    d = d.reshape(len(X), k); j = j.reshape(len(X), k)
    if k < 3:
        d = np.hstack([d, np.full((len(X), 3 - k), np.inf)]); j = np.hstack([j, np.repeat(j[:, :1], 3 - k, 1)])
    w = 1.0 / np.maximum(d, 1e-3) ** 2; w[~np.isfinite(d)] = 0
    w[d[:, 0] < 1e-6] = [1, 0, 0]
    w /= w.sum(1, keepdims=True)
    return ctrl, j, w


def pack(cors, unit=UNIT, pos=None, h=0.0, force=None):
    """cors: [dict(id, src, gx, gy, ent={structure index: (vertex ids, {node id: rest offsets (nv, 3) mm})})] ->
    (rig["correctives"] list, blob bytes). Per entry [si, nv, off, nn, nc] (off 4-aligned): nv uint32 vertex ids, nn uint16 node ids,
    3 nv uint16 control ids (the vertex's 3 nearest controls), 2 nv uint8 weights (/255; the first = 255 - the others), pad to 2,
    nn x nc x 3 int16 control offsets (unit mm). Controls: one vertex per h-mm voxel of the entry's rest vertices (pos[si]; h = 0: every
    vertex is a control); a control's offset is its own (the field is smooth over several mm: the skin request is smoothed over 10 mm)."""
    out, buf = [], bytearray()
    for c in cors:
        ent = []
        for si in sorted(c["ent"]):
            vi, nodes = c["ent"][si]
            nd = sorted(n for n, D in nodes.items() if np.abs(np.round(D / unit)).max() > 0)
            if not nd:
                continue
            X = pos[si][vi] if pos is not None else np.zeros((len(vi), 3))
            fv = np.where(np.isin(vi, list(force.get(si, ()))))[0] if force else None
            ctrl, cid, w = controls_fit(X, h if pos is not None else 0.0, [nodes[n] for n in nd], CTRL_TOL, fv)
            wq = np.round(w * 255).astype(np.int64)
            w12 = np.clip(wq[:, 1:], 0, 255); w12 = np.where(w12.sum(1, keepdims=True) > 255, (w12 * 255 // np.maximum(w12.sum(1, keepdims=True), 1)), w12)
            while len(buf) % 4:
                buf.append(0)
            off = len(buf)
            buf += np.asarray(vi, "<u4").tobytes() + np.asarray(nd, "<u2").tobytes()
            buf += cid.astype("<u2").tobytes() + w12.astype(np.uint8).tobytes()
            if len(buf) % 2:
                buf.append(0)
            buf += np.clip(np.round(np.stack([nodes[n][ctrl] for n in nd]) / unit), -32767, 32767).astype("<i2").tobytes()
            ent.append([int(si), int(len(vi)), off, len(nd), int(len(ctrl))])
        out.append(dict(id=c["id"], src=c["src"], gx=[float(x) for x in c["gx"]], gy=[float(x) for x in c["gy"]], unit=unit, ent=ent))
    return out, bytes(buf)


def grid(rig, side="l"):
    """the pose grid of one shoulder: its own rest values are a node (the sample poses are taken at the left shoulder's grid with
    both arms alike; the right shoulder's rest differs by <= 0.02 deg, same node positions)"""
    J = {j["id"]: j for j in rig["joints"]}["shoulder_" + side]
    f0, a0 = J["dof"][0]["q0"], J["dof"][1]["q0"]
    gx = sorted(set([-60.0, 45.0, 90.0, 120.0, 150.0, float(J["dof"][0]["hi"]), f0]))
    gy = sorted(set([-30.0, 45.0, 90.0, 120.0, 150.0, float(J["dof"][1]["hi"]), a0]))
    return gx, gy, (f0, a0)


def seam_groups(pg, tol=0.05):
    """skin vertices of different pieces that coincide at rest (<= tol mm; the seams the page welds): [(piece ids, vertex ids)]"""
    ks = pg.skin_ids
    X = np.vstack([pg.V[k] for k in ks]); own = np.repeat(np.arange(len(ks)), [len(pg.V[k]) for k in ks])
    loc = np.concatenate([np.arange(len(pg.V[k])) for k in ks])
    pr = cKDTree(X).query_pairs(tol, output_type="ndarray")
    pr = pr[own[pr[:, 0]] != own[pr[:, 1]]]
    par = np.arange(len(X))
    def f(a):
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a
    for a, b in pr:
        ra, rb = f(a), f(b)
        if ra != rb:
            par[ra] = rb
    roots = np.array([f(a) for a in np.unique(pr)]) if len(pr) else np.zeros(0, int)
    out = {}
    for a, r in zip(np.unique(pr), roots):
        out.setdefault(r, []).append(a)
    return [([ks[own[i]] for i in g], loc[g]) for g in out.values()]


def seam_average(pg, Dn, groups):
    """the same corrective for every vertex of a seam group (a seam must not open between nodes, where each vertex's own rotation
    carries its rest-space offset): the mean over the group (a piece without an entry counts as no offset)"""
    for ks, vs in groups:
        if not any(k in Dn for k in ks):
            continue
        m = np.mean([Dn[k][v] if k in Dn else np.zeros(3) for k, v in zip(ks, vs)], axis=0)
        for k, v in zip(ks, vs):
            if k not in Dn:
                Dn[k] = np.zeros_like(pg.V[k])
            Dn[k][v] = m


def build(page, rig_path, nodes_dir, out, cache=None, log=print, allow_missing=False):
    """the node npz files -> a rig json with rig["correctives"] (one per shoulder) + corrective_zlib_b64"""
    pg = U.Page(page, rig_path, cache)
    rig, W, _ = pg.rig()
    gx, gy, rest = grid(rig)
    J = {j["id"]: j for j in rig["joints"]}
    cors = {s: dict(id="axilla_" + s, src="shoulder_" + s, gx=grid(rig, s)[0], gy=grid(rig, s)[1], ent={}) for s in "lr"}
    assert all(len(cors[s]["gx"]) == len(gx) and len(cors[s]["gy"]) == len(gy) for s in "lr")
    sx = {s: np.sign(J["shoulder_" + s]["c"][0]) for s in "lr"}
    nodes_used = []
    groups = seam_groups(pg)
    side = {k: np.sign(pg.V[k][:, 0]) for k in pg.ids}
    for ks, vs in groups:               # a seam group on the midline goes to ONE side (its members are a hair either side of x = 0)
        sg_ = np.sign(np.mean([pg.V[k][v, 0] for k, v in zip(ks, vs)])) or 1.0
        for k, v in zip(ks, vs):
            side[k][v] = sg_
    for iy, ab in enumerate(gy):
        for ix, fx in enumerate(gx):
            if (fx, ab) == rest:
                continue
            f = Path(nodes_dir) / f"node_{fx:g}_{ab:g}.npz"
            if not f.exists():
                if allow_missing:          # development preview only: a missing node counts as no offset
                    continue
                raise SystemExit(f"missing node {f}")
            z = np.load(f)
            nodes_used.append(json.loads(str(z["rep"])))
            Dn = {str(k): z[f"o{i}"].astype(np.float64) for i, k in enumerate(z["ids"])}
            seam_average(pg, Dn, groups)
            for k, D in Dn.items():
                si = pg.idx[k]
                for s in "lr":
                    m = (side[k] == sx[s]) & (np.linalg.norm(D, axis=1) >= MIN_OFF)
                    if not m.any():
                        continue
                    e = cors[s]["ent"].setdefault(si, {})
                    e[iy * len(gx) + ix] = (np.where(m)[0], D[m])
    packed = []
    for s in "lr":
        ent = {}
        for si, nodes in cors[s]["ent"].items():
            vi = np.unique(np.concatenate([v for v, _ in nodes.values()]))
            pos = {v: i for i, v in enumerate(vi)}
            full = {}
            for n, (v, D) in nodes.items():
                A = np.zeros((len(vi), 3)); A[[pos[x] for x in v]] = D; full[n] = A
            ent[si] = (vi, full)
        cors[s]["ent"] = ent
        packed.append(cors[s])
    force = {}
    for ks, vs in groups:
        for k, v in zip(ks, vs):
            force.setdefault(pg.idx[k], set()).add(int(v))
    meta, blob = pack(packed, STORE_UNIT, {pg.idx[k]: pg.V[k] for k in pg.ids}, CTRL_H, force)
    src = json.loads(Path(rig_path).read_text(encoding="utf-8"))
    src["rig"]["correctives"] = meta
    src["rig"]["q403"] = dict(rule="pose-space correctives of the axilla (scripts/anatomy/q403/psd_q403.py; docs/Q403_axilla_corrective.md)",
                             source="pose-space deformation: Lewis, Cordner & Fong, SIGGRAPH 2000 (technique); bilinear kernel and the "
                                    "keep-the-cover rule are this project's display convention",
                             grid=dict(flexion=gx, abduction=gy), structures=len({e[0] for c in meta for e in c["ent"]}),
                             vertices=int(sum(e[1] for c in meta for e in c["ent"])),
                             nodes=[dict(node=r["node"], before=r["rounds"][0], after=r["final"]) for r in nodes_used])
    src["corrective_zlib_b64"] = base64.b64encode(zlib.compress(blob, 9)).decode("ascii")
    Path(out).write_text(json.dumps(src, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    log(f"Q403_BUILD {pg.d.name}: {src['rig']['q403']['structures']} structures, {src['rig']['q403']['vertices']} vertex entries, "
        f"blob {len(blob) / 1024:.0f} KB raw / {len(src['corrective_zlib_b64']) / 1024:.0f} KB b64 -> {out}")
    return src


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["nodes", "build", "list"])
    ap.add_argument("--part", default="0/1", help="i/n: every n-th node from the i-th (nodes without --node)")
    ap.add_argument("--page-dir", required=True)
    ap.add_argument("--rig", required=True)
    ap.add_argument("--cache")
    ap.add_argument("--node", action="append", help="FX,AB (repeatable)")
    ap.add_argument("--out", required=True, help="directory for the node npz files")
    ap.add_argument("--nodes-dir")
    ap.add_argument("--allow-missing", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "build":
        build(a.page_dir, a.rig, a.nodes_dir, a.out, a.cache, allow_missing=a.allow_missing)
        return 0
    if not a.node:
        src = json.loads(Path(a.rig).read_text(encoding="utf-8"))["rig"]
        gx, gy, rest = grid(src)
        L = [(fx, ab) for ab in gy for fx in gx if (fx, ab) != rest]
        L.sort(key=lambda p: (abs(p[0] - 120) + abs(p[1] - 10), p))       # the census states first
        i_, n_ = (int(x) for x in a.part.split("/"))
        a.node = [f"{fx},{ab}" for fx, ab in L[i_::n_]]
        if a.cmd == "list":
            print(len(L), a.node); return 0
    ctx = Ctx(a.page_dir, a.rig, a.cache)
    od = Path(a.out); od.mkdir(parents=True, exist_ok=True)
    for nd in a.node:
        fx, ab = (float(x) for x in nd.split(","))
        f = od / f"node_{fx:g}_{ab:g}.npz"
        if f.exists():
            continue
        t0 = time.time()
        off, rep = node(ctx, fx, ab)
        rep["seconds"] = round(time.time() - t0, 1)
        np.savez_compressed(f, ids=np.array(list(off)), **{f"o{i}": v.astype(np.float32) for i, v in enumerate(off.values())},
                            rep=np.array(json.dumps(rep)))
        print(f"NODE {fx:g},{ab:g}: {len(off)} structures moved, {rep['seconds']}s; {rep['rounds'][0]} -> {rep['final']}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
