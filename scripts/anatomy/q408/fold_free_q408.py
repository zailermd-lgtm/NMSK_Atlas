#!/usr/bin/env python3
"""Q408: a fold-free re-solve of pose-space corrective nodes (Q404 open items 1-3), Base · Male / Base · Female.

    python3 scripts/anatomy/q408/fold_free_q408.py solve --joint shoulder|hip --page-dir DIR --rig RIG.json --nodes-dir NODES
            --out OUT [--part i/n] [--unfold] [--rings N] [--cover]
    python3 scripts/anatomy/q408/fold_free_q408.py count --joint J --page-dir DIR --rig RIG.json --nodes-dir NODES [--node FX,AB]

Q403 / Q404 made each node's skin offsets by a kernel splat ("keep the cover"), then Q404 damped them (scaled them towards 0) where
they newly folded the skin. Damping the shoulder lost cover (Q404 section 3). Here the offsets are kept and only the SHAPE of the
corrected skin is re-solved where it folds:

  zone      the vertices of every face the node's offsets newly fold (posed at the node with and without them; the fold test is
            skin_stretch_q401.flips, vectorised), grown by `rings` mesh rings over the WELDED skin (coincident seam vertices of the
            pieces are one node, so a seam cannot open).
  solve     inside the zone the posed positions X minimise  sum_i | (L X)_i - R_i (L (V + D))_i |^2  with X fixed outside the zone
            (Laplacian surface editing: Sorkine et al., SGP 2004; L = edge weight 1 / rest length, as the Q404 seam solve; R_i = the
            vertex's own dual-quaternion rotation at the node, D = the node's rest-space offsets). The corrected rest shape's detail
            (its bumps over what it covers) is kept, rotated; the zone border keeps its offsets, so the cover around it is kept.
            The new rest-space offset is R_i^T (X_i - skin(V_i)) (dual-quaternion skinning is one rigid motion per vertex).
  iterate   faces still newly folded grow their zone by one ring, up to `rings` + 4 rounds; a face the solve cannot open keeps the
            solve's result (counted in the report).
  --unfold  also the faces the plain skinning already folds at that node, within UNFOLD_R mm of the joint centre (the folds the
            weights make, e.g. where the Q404 seam binding closed the Base·F axilla tear): the same solve with D = 0 there.
  --cover   report the Q394 / Q403 cover test (structures outside the posed skin near the joint) before and after, per node.
Writes node files in the Q403 / Q404 format (rest-space offsets per structure) with rep["fold_free"]; scripts/anatomy/q404/psd_q404.py
build packs them. Display rule (rule-based), not a soft-tissue simulation."""
from __future__ import annotations

import argparse, json, sys, time
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix, csr_matrix, diags
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
for _p in ("q403", "q404"):
    sys.path.insert(0, str(HERE.parent / _p))
import psd_q403 as P3  # noqa: E402
import psd_q404 as P4  # noqa: E402

U = P3.U
RING = 12.0
REGION = {"shoulder": 300.0, "hip": 320.0, "elbow": 200.0, "knee": 240.0}
UNFOLD_R = {"shoulder": 220.0, "hip": 260.0, "elbow": 150.0, "knee": 170.0}
TOL = 0.05


class FlipPrep:
    """skin_stretch_q401.flips for one piece, vectorised: per face, its rest 12 mm neighbourhood as a sparse row"""
    def __init__(self, V0, F, faces):
        self.faces = faces = np.asarray(faces, np.int64)
        self.F = F[faces]
        n0 = np.cross(V0[self.F[:, 1]] - V0[self.F[:, 0]], V0[self.F[:, 2]] - V0[self.F[:, 0]])
        self.n0 = n0; self.a0 = np.linalg.norm(n0, axis=1)
        c0 = V0[self.F].mean(1); tr = cKDTree(V0)
        nb = tr.query_ball_point(c0, RING)
        rows, cols = [], []
        for i, L in enumerate(nb):
            if len(L) < 4:
                L = np.atleast_1d(tr.query(c0[i], k=min(6, len(V0)))[1]).tolist()
            rows.extend([i] * len(L)); cols.extend(L)
        self.S = csr_matrix((np.ones(len(rows)), (rows, cols)), shape=(len(faces), len(V0)))
        self.cnt = np.asarray(self.S.sum(1)).ravel()
        self.m0 = (self.S @ V0) / self.cnt[:, None]
        self.V0 = V0

    def bad(self, V1):
        """bool per prepared face: folded (posed normal against the rest normal carried by the fitted rigid motion) or collapsed"""
        S, V0 = self.S, self.V0
        m1 = (S @ V1) / self.cnt[:, None]
        H = np.empty((len(self.faces), 3, 3))
        for a in range(3):
            for b in range(3):
                H[:, a, b] = S @ (V0[:, a] * V1[:, b]) - self.cnt * self.m0[:, a] * m1[:, b]
        u, _, vt = np.linalg.svd(H)
        d = np.sign(np.linalg.det(u @ vt))
        u[:, :, 2] *= d[:, None]
        Rm = np.transpose(u @ vt, (0, 2, 1))
        F = self.F
        n1 = np.cross(V1[F[:, 1]] - V1[F[:, 0]], V1[F[:, 2]] - V1[F[:, 0]]); a1 = np.linalg.norm(n1, axis=1)
        rn0 = np.einsum("fij,fj->fi", Rm, self.n0)
        return (self.a0 > 1e-8) & (((rn0 * n1).sum(1) < 0) | (a1 < 1e-3 * self.a0))


class Weld:
    """the region's skin pieces as one welded graph (coincident seam vertices = one node; edge weight 1 / rest length)"""
    def __init__(self, pg, keys):
        self.keys = keys
        self.off = np.cumsum([0] + [len(pg.V[k]) for k in keys]); N = self.off[-1]
        X = np.vstack([pg.V[k] for k in keys])
        own = np.repeat(np.arange(len(keys)), np.diff(self.off))
        pr = cKDTree(X).query_pairs(TOL, output_type="ndarray")
        pr = pr[own[pr[:, 0]] != own[pr[:, 1]]]
        par = np.arange(N)

        def f(a):
            while par[a] != a:
                par[a] = par[par[a]]; a = par[a]
            return a
        for a, b in pr:
            ra, rb = f(a), f(b)
            if ra != rb:
                par[ra] = rb
        root = np.array([f(a) for a in range(N)])
        self.nodes, self.inv = np.unique(root, return_inverse=True)
        n = self.n = len(self.nodes)
        E = np.vstack([np.stack([pg.F[k][:, a], pg.F[k][:, b]], 1) + self.off[i] for i, k in enumerate(keys) for a, b in ((0, 1), (1, 2), (2, 0))])
        Lr = np.linalg.norm(X[E[:, 0]] - X[E[:, 1]], axis=1)
        e = self.inv[E]; ok = e[:, 0] != e[:, 1]; e = e[ok]; w = 1.0 / np.maximum(Lr[ok], 0.05)
        A = coo_matrix((np.r_[w, w], (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(n, n)).tocsr()
        A.sum_duplicates()
        self.A = A; self.deg = np.asarray(A.sum(1)).ravel()
        self.L = diags(self.deg) - A                     # (L X)_i = deg_i X_i - sum_j w_ij X_j
        self.first = np.zeros(n, np.int64); self.first[self.inv[::-1]] = np.arange(N)[::-1]
        self.B = (A > 0).astype(np.int8)                 # adjacency for ring growth

    def to_nodes(self, per):
        """{piece: (nv, 3)} -> (n, 3): the value of the node's first member"""
        X = np.vstack([per[k] for k in self.keys])
        return X[self.first]

    def grow(self, m, r):
        for _ in range(r):
            m = m | (self.B @ m.astype(np.int8) > 0)
        return m


def _flipmask(V0, V1, F, ring=12.0, faces=None):
    """psd_q403.flipmask, vectorised (FlipPrep): bool per face of F"""
    fc = np.arange(len(F)) if faces is None else np.asarray(faces, np.int64)
    out = np.zeros(len(F), bool)
    if len(fc):
        out[fc] = FlipPrep(V0, F, fc).bad(V1)
    return out


P3.flipmask = _flipmask     # psd_q404.fold_damp calls it per round


def node_list(rig, joint):
    gx, gy, rest = P4.grid(rig, joint)
    return [(fx, ab) for ab in gy for fx in gx if (fx, ab) != rest]


class Solver:
    def __init__(self, a):
        self.a = a
        self.joint = a.joint
        self.pg = pg = U.Page(a.page_dir, a.rig, a.cache)
        rig, W, _ = pg.rig()
        P3.PR._COR.pop(id(rig), None); rig = dict(rig); rig.pop("correctives", None); rig.pop("correctives_1d", None)
        self.rig, self.W = rig, W
        self.blend = P3.PR.blend_of(rig)
        J = {j["id"]: j for j in rig["joints"]}
        self.C = {s: np.array(J[f"{a.joint}_{s}"]["c"]) for s in "lr"}
        R = REGION[a.joint]
        self.keys = [k for k in pg.skin_ids if W[pg.idx[k]][0] != "rigid"
                     and min(np.linalg.norm(pg.V[k] - c, axis=1).min() for c in self.C.values()) < R]
        self.groups = P3.seam_groups(pg)
        self.weld = Weld(pg, self.keys)
        self.prep = {}
        for k in self.keys:
            V = pg.V[k]; F = pg.F[k]
            c = V[F].mean(1)
            d = np.min([np.linalg.norm(c - cc, axis=1) for cc in self.C.values()], 0)
            fc = np.where(d < R)[0]
            if len(fc):
                self.prep[k] = FlipPrep(V, F, fc)
        Xr = np.vstack([pg.V[k] for k in self.keys])
        self.dist = np.min([np.linalg.norm(Xr - cc, axis=1) for cc in self.C.values()], 0)   # per (piece-concatenated) vertex
        self.chain = None if a.joint == "shoulder" else {s: P4.chain_mask(pg, rig, W, a.joint, s) for s in "lr"}
        self.ctx = None
        self.cls_ = None
        if getattr(a, "cover_pin", 0):
            self.cls_ = pg.cls()
            inc, _ = pg.tested()
            P0r = self.outer_sheet({k: pg.V[k] for k in self.keys})
            self.cov_ids, self.cov_idx = [], {}
            for k in inc:
                o = W[pg.idx[k]]
                if o[0] == "rigid" or pg.sys[k] in P3.NO_MOVE:
                    continue
                v = pg.V[k]
                dd = np.min([np.linalg.norm(v - c, axis=1) for c in self.C.values()], 0)
                m = np.where(dd < R)[0]
                if not len(m):
                    continue
                so, _, _, _ = P0r.query(v[m])
                m = m[so > -P3.DEPTH]
                if len(m):
                    self.cov_ids.append(k); self.cov_idx[k] = m
            print(f"  cover proxy: {len(self.cov_ids)} structures, {sum(len(v) for v in self.cov_idx.values())} vertices", flush=True)
        print(f"Solver {a.joint} {pg.d.name}: {len(self.keys)} skin pieces, {sum(len(p.faces) for p in self.prep.values())} faces "
              f"tested, weld {self.weld.n} nodes", flush=True)

    def load(self, fx, ab):
        z = np.load(Path(self.a.nodes_dir) / f"node_{fx:g}_{ab:g}.npz")
        rep = json.loads(str(z["rep"]))
        Dn = {str(k): z[f"o{i}"].astype(np.float64) for i, k in enumerate(z["ids"])}
        if self.chain is not None:
            for k in Dn:
                Dn[k][~(self.chain["l"][k] | self.chain["r"][k])] = 0.0
        P3.seam_average(self.pg, Dn, self.groups)
        return Dn, rep

    def pose(self, M):
        pg = self.pg; P0, R = {}, {}
        for k in self.keys:
            o = self.W[pg.idx[k]]
            P0[k] = self.blend(pg.V[k], o[1], o[2], M)
            R[k] = P3.dq_rot(o[1], o[2], M)
        return P0, R

    def outer_sheet(self, pos):
        """the outer sheet (under_skin_q394.Skin's rule) of the region's skin pieces posed at pos"""
        Vo, Fo, Oo, off = [], [], [], 0
        for i, k in enumerate(self.keys):
            f, c = self.pg.F[k], self.cls_[k]
            Vo.append(pos[k]); fo = np.vstack([f[(c == 1) | (c == 2)], f[c == 3][:, [0, 2, 1]]])
            Fo.append(fo + off); Oo.append(np.full(len(fo), i)); off += len(pos[k])
        return U.Sheet(np.vstack(Vo), np.vstack(Fo), np.concatenate(Oo))

    def struct_pos(self, M, Dn):
        out = []
        for k in self.cov_ids:
            o = self.W[self.pg.idx[k]]; v = self.pg.V[k][self.cov_idx[k]]
            if k in Dn:
                v = v + Dn[k][self.cov_idx[k]]
            out.append(self.blend(v, o[1][self.cov_idx[k]], o[2][self.cov_idx[k]], M))
        return np.vstack(out)

    def folds(self, P0, R, D):
        """{piece: bool per prepared face} folded with offsets D (None: plain skinning)"""
        out = {}
        for k, fp in self.prep.items():
            V1 = P0[k] if D is None or k not in D else P0[k] + np.einsum("nij,nj->ni", R[k], D[k])
            out[k] = fp.bad(V1)
        return out

    def count(self, fx, ab):
        Dn, _ = self.load(fx, ab)
        M = U.fk(self.rig, P4.node_state(self.joint, fx, ab))
        P0, R = self.pose(M)
        b0 = self.folds(P0, R, None); b1 = self.folds(P0, R, Dn)
        return sum(int(v.sum()) for v in b0.values()), sum(int(v.sum()) for v in b1.values()), \
            sum(int((b1[k] & ~b0[k]).sum()) for k in b0)

    def solve_node(self, fx, ab):
        Dn, rep = self.load(fx, ab)
        st = P4.node_state(self.joint, fx, ab)
        out, ff = self.solve_at(st, Dn)
        if self.a.cover_exact and ff["best"] < ff["corrected"]:
            # the exact Q394 / Q403 node test: a structure vertex the re-solve leaves outside that was not outside with the corrective
            # as it was pins the skin within cover_exact mm of it, and the node is solved again (3 rounds); still worse: not changed
            c0 = self.cover(fx, ab, Dn, full=True); pts = []
            ff["cover_rounds"] = []
            for r in range(3):
                c1 = self.cover(fx, ab, out, full=True)
                new = (c1[3] & ~c0[3]) | (c1[3] & c0[3] & (c1[5] > c0[5] + 0.1))      # newly outside, or outside and deeper
                worse = self.worse(c0, c1, new)
                ff["cover_rounds"].append([c1[0], c1[1], int(new.sum()), ff["best"]])
                if not worse:
                    break
                pts.append(c1[4][new])
                out, ff2 = self.solve_at(st, Dn, pin_pts=np.vstack(pts)); ff2["cover_rounds"] = ff["cover_rounds"]; ff = ff2
            else:
                c1 = self.cover(fx, ab, out, full=True)
                if self.worse(c0, c1, (c1[3] & ~c0[3]) | (c1[3] & c0[3] & (c1[5] > c0[5] + 0.25))):
                    out = {k: v for k, v in Dn.items() if np.abs(v).max() > P3.UNIT}; ff["rejected"] = True; ff["best"] = ff["corrected"]
            ff["cover_before"] = c0[:3]; ff["cover_after"] = (c1[:3] if not ff.get("rejected") else c0[:3])
        rep["fold_free"] = ff
        return out, rep

    def worse(self, c0, c1, new):
        """the node's cover is worse: strict (--cover-tol strict) any vertex newly outside or deeper; else the Q394 open-list
        tolerance applied to the node: more than max(2, 2 %) vertices outside than before, or the deepest > 0.25 mm deeper"""
        if self.a.cover_tol == "strict":
            return c1[0] > c0[0] or c1[1] > c0[1] + 0.25 or new.sum() > 0
        agg = c1[0] > c0[0] + max(2, 0.02 * c0[0]) or c1[1] > c0[1] + 0.25
        if self.a.cover_tol == "q394" or len(c1) < 7:
            return agg
        # q394s: the same tolerance for every structure as well (the open-list rule is per (state, structure))
        for st in np.unique(c1[6][c1[3]]):
            m0 = c0[3] & (c0[6] == st); m1 = c1[3] & (c1[6] == st)
            n0, n1 = int(m0.sum()), int(m1.sum())
            d0 = float(c0[5][m0].max()) if n0 else 0.0; d1 = float(c1[5][m1].max()) if n1 else 0.0
            if n1 > n0 + max(2, 0.02 * n0) or d1 > d0 + 0.25:
                return True
        return agg

    def solve_at(self, state, Dn, pin_pts=None):
        """the fold-free re-solve of offsets Dn (rest space, {structure: (nv, 3)}) posed at `state` -> (offsets, report)"""
        pg, wd = self.pg, self.weld
        M = U.fk(self.rig, state)
        P0, R = self.pose(M)
        D = {k: (Dn[k] if k in Dn else np.zeros_like(pg.V[k])) for k in self.keys}
        b0 = self.folds(P0, R, None)
        b1 = self.folds(P0, R, D)
        n_plain = sum(int(v.sum()) for v in b0.values()); n_cor = sum(int(v.sum()) for v in b1.values())
        n_new = sum(int((b1[k] & ~b0[k]).sum()) for k in b0)
        # node quantities
        P0n = wd.to_nodes(P0)
        Rn = np.vstack([R[k] for k in self.keys])[wd.first]
        Dnode = wd.to_nodes(D)
        Vn = wd.to_nodes({k: pg.V[k] for k in self.keys})
        if self.a.delta == "disp":       # harmonic fill of the posed displacement: L (X - skin(V)) = 0 in the zone
            delta = wd.L @ P0n
        else:                            # rotated rest Laplacian coordinates of V + D (cor) or of V (rest)
            delta = np.einsum("nij,nj->ni", Rn, wd.L @ (Vn + (Dnode if self.a.delta == "cor" else 0.0)))
        X = P0n + np.einsum("nij,nj->ni", Rn, Dnode)                      # posed with the offsets
        distn = self.dist[wd.first]
        d1 = X - P0n; dmag = np.linalg.norm(d1, axis=1); udir = d1 / np.maximum(dmag, 1e-9)[:, None]
        udir[dmag < 0.1] = 0.0; dmag = np.where(dmag < 0.1, -1e9, dmag)
        if self.a.keep_mode == "normal":
            # the outward normal of the corrected posed skin: no vertex may sink below the corrected surface (it may slide along it)
            if not hasattr(self, "_cls"):
                self._cls = pg.cls()
            Nn = np.zeros((wd.n, 3))
            for i, k in enumerate(self.keys):
                F = pg.F[k]; c = self._cls[k]
                sg = np.where(np.isin(c, (1, 2)), 1.0, np.where(np.isin(c, (-1, -2, 3)), -1.0, 0.0))
                P1 = P0[k] + np.einsum("nij,nj->ni", R[k], D[k])
                fn = np.cross(P1[F[:, 1]] - P1[F[:, 0]], P1[F[:, 2]] - P1[F[:, 0]]) * sg[:, None]
                Nv = np.zeros_like(P1)
                for j in range(3):
                    np.add.at(Nv, F[:, j], fn)
                np.add.at(Nn, wd.inv[wd.off[i]:wd.off[i + 1]], Nv)
            udir = Nn / np.maximum(np.linalg.norm(Nn, axis=1, keepdims=True), 1e-12)
            dmag = (d1 * udir).sum(1)

        def target(b1_, b0_):
            m = np.zeros(wd.n, bool)
            for k, fp in self.prep.items():
                i = self.keys.index(k)
                sel = b1_[k] & ~b0_[k]
                if self.a.unfold:
                    sel = sel | (b1_[k] & b0_[k] & (np.min([np.linalg.norm(pg.V[k][fp.F].mean(1) - c, axis=1) for c in self.C.values()], 0)
                                                     < UNFOLD_R[self.joint]))
                if sel.any():
                    m[wd.inv[fp.F[sel].ravel() + wd.off[i]]] = True
            return m
        zone0 = wd.grow(target(b1, b0), self.a.rings)
        hist = []
        Dbest, bestn = D, n_cor
        cpin = np.zeros(wd.n, bool)
        if pin_pts is not None and len(pin_pts):
            near = cKDTree(X).query_ball_point(pin_pts, self.a.cover_exact)
            cpin[np.unique(np.concatenate([np.asarray(x, np.int64) for x in near] + [np.zeros(0, np.int64)]))] = True
        if self.cls_ is not None:
            PS = self.struct_pos(M, Dn)
            so_ref = self.outer_sheet({k: P0[k] + np.einsum("nij,nj->ni", R[k], D[k]) for k in self.keys}).query(PS)[0]
        for cround in range(4 if self.cls_ is not None else 1):
          zone = zone0 & ~cpin
          Dcur, ncur = None, None
          for it in range(self.a.rings + self.a.iters):
            if not zone.any():
                break
            pin = cpin.copy()
            for _a in range(12 if self.a.keep_out is not None else 1):
                zz = zone & ~pin
                I = np.where(zz)[0]; Bm = ~zz
                Lii = (wd.L[I][:, I] + self.a.lam * diags(wd.deg[I])).tocsc(); LiB = wd.L[I][:, np.where(Bm)[0]]
                rhs = delta[I] - LiB @ X[Bm] + self.a.lam * wd.deg[I][:, None] * X[I]      # lam: screened towards the corrected pose
                from scipy.sparse.csgraph import connected_components
                nc, lab = connected_components(wd.A[I][:, I], directed=False)
                has_b = np.asarray((wd.A[I][:, np.where(Bm)[0]]).sum(1)).ravel() > 0
                Xi = X[I].copy()
                for c in range(nc):
                    mm = lab == c
                    if not has_b[mm].any():
                        continue
                    mi = np.where(mm)[0]
                    Xi[mi] = np.asarray(spsolve(Lii[mi][:, mi].tocsc(), rhs[mi])).reshape(len(mi), 3)
                if self.a.keep_out is None:
                    break
                # keep the cover: no vertex may sink below its corrected position along its corrective's direction (active set:
                # a violating vertex is pinned at the corrected pose and the zone solved again)
                viol = ((Xi - P0n[I]) * udir[I]).sum(1) < dmag[I] - self.a.keep_out
                if not viol.any():
                    break
                pin[I[viol]] = True
            if self.a.keep_out is not None and viol.any():
                Xi[viol] = X[I[viol]]
            Xs = X.copy(); Xs[I] = Xi
            Dnew_n = np.einsum("nji,nj->ni", Rn, Xs - P0n)
            Dc = {}
            for i, k in enumerate(self.keys):
                sl = slice(wd.off[i], wd.off[i + 1])
                own = np.einsum("nji,nj->ni", R[k], Xs[wd.inv[sl]] - P0[k])     # each member in its own frame
                Dc[k] = own
            b2 = self.folds(P0, R, Dc)
            rem = target(b2, b0)
            nn = sum(int((b2[k] & ~b0[k]).sum()) for k in b0); nt = sum(int(v.sum()) for v in b2.values())
            hist.append(dict(it=it, zone=int(zone.sum()), pinned=int(pin.sum()), newly_folded=nn, folded=nt))
            if ncur is None or nt < ncur:
                Dcur, ncur = Dc, nt
            if not rem.any():
                break
            zone = (zone | wd.grow(rem, 1 + it // 2)) & ~cpin
          if Dcur is None or ncur >= bestn:      # the offsets change only where that folds fewer faces than the corrective as it was
              break
          if self.cls_ is None:
              Dbest, bestn = Dcur, ncur
              break
          # local cover proxy: no tested structure near the joint may come closer than 1 mm under the outer skin sheet than it was
          # with the corrective as it was (by > 0.2 mm); where one does, the skin within cover_pin mm of it is pinned, solved again
          so_new = self.outer_sheet({k: P0[k] + np.einsum("nij,nj->ni", R[k], Dcur[k]) for k in self.keys}).query(PS)[0]
          thr = (so_new > 0.0) & (so_new > so_ref + 0.1)
          hist.append(dict(cover_round=cround, threatened=int(thr.sum()), folded=ncur))
          if not thr.any():
              Dbest, bestn = Dcur, ncur
              break
          near = cKDTree(X).query_ball_point(PS[thr], self.a.cover_pin)
          cpin[np.unique(np.concatenate([np.asarray(x, np.int64) for x in near]))] = True
        out = {k: v for k, v in Dbest.items() if np.abs(v).max() > P3.UNIT}
        # structures (non-skin) keep their offsets
        for k, v in Dn.items():
            if k not in self.keys:
                out[k] = v
        return out, dict(plain=n_plain, corrected=n_cor, newly=n_new, rounds=hist, unfold=bool(self.a.unfold), rings=self.a.rings,
                         best=bestn)

    def cover(self, fx, ab, off, full=False):
        """the Q403 node test (structures outside the posed skin near the joint) with these offsets"""
        if self.ctx is None:
            self.ctx = P3.Ctx(self.a.page_dir, self.a.rig, self.a.cache) if self.joint == "shoulder" else \
                P4.Ctx(self.a.page_dir, self.a.rig, self.joint, self.a.cache)
        ctx = self.ctx
        M = U.fk(ctx.rig, P4.node_state(self.joint, fx, ab))
        allids = ctx.skin + ctx.sids
        extra = [k for k in ctx.pg.ids if U.SKIN_SKIP.search(k) and ctx.pg.sys.get(k) == "skin"]
        pos = ctx.pose(M, allids + extra, off)
        sk = U.Skin(ctx.skin, pos, ctx.pg.F, ctx.cls, seen=ctx.seen)
        P, own, out, so, q = ctx.test(sk, pos)
        r = (int(out.sum()), round(float(so[out].max()) if out.any() else 0.0, 2), len(np.unique(own[out])))
        return r + (out, P, so, own) if full else r


def bilinear(gx, gy, fx, ab):
    """{(gx value, gy value): weight} of a pose inside the grid (fk.py cor_weights)"""
    cor = dict(gx=gx, gy=gy)
    nx = len(gx); out = {}
    import fk as FK241
    for n, w in FK241.cor_weights(cor, [fx, ab]).items():
        out[(gx[n % nx], gy[n // nx])] = w
    return out


def samples(gx, gy, fr=(1 / 3, 1 / 2, 2 / 3)):
    """poses inside the grid's cells and on its edges (not the nodes)"""
    out = []
    ys = [(iy, u) for iy in range(max(len(gy) - 1, 1)) for u in ((0.0,) + tuple(fr) if len(gy) > 1 else (0.0,))]
    if len(gy) > 1:
        ys.append((len(gy) - 2, 1.0))
    for ix in range(len(gx) - 1):
        for t in (0.0,) + tuple(fr):
            for iy, u in ys:
                if t == 0.0 and u in (0.0, 1.0):
                    continue
                fx = gx[ix] + t * (gx[ix + 1] - gx[ix])
                ab = gy[iy] + u * (gy[iy + 1] - gy[iy]) if len(gy) > 1 else gy[0]
                out.append((round(fx, 3), round(ab, 3)))
    return sorted(set(out))


def grid_cmd(s, a):
    """per node: the fold-free solve; then poses BETWEEN the nodes (cell interiors and edges, samples()): the interpolated offsets
    are solved there too and the change is spread over the cell's corner nodes by their bilinear weights (w_n / sum w^2: the
    interpolated field at the sample becomes the solved one); --damp: what still folds newly is damped (psd_q404.fold_damp) at
    the nodes and at the samples (a sample's damping factors scale its corner nodes)"""
    joint = a.joint
    gx, gy, rest = P4.grid(s.rig, joint)
    nodes = {n: s.load(*n) for n in node_list(s.rig, joint)}
    D = {n: v[0] for n, v in nodes.items()}; rep = {n: v[1] for n, v in nodes.items()}
    keys = set(s.keys)
    st = lambda fx, ab: P4.node_state(joint, fx, ab)  # noqa: E731
    log = {"nodes": {}, "samples": {}}
    if not a.no_node_solve:
        for n in D:
            out, ff = s.solve_at(st(*n), D[n]); D[n] = out
            log["nodes"][f"{n[0]:g},{n[1]:g}"] = [ff["plain"], ff["corrected"], ff["best"]]
            print(f"GRID node {n}: plain {ff['plain']} corrected {ff['corrected']} -> {ff['best']}", flush=True)
    S_ = samples(gx, gy, tuple(float(x) for x in a.fr.split(",")))
    def interp(w):
        Dq = {}
        for n, wn in w.items():
            if n == rest or n not in D:
                continue
            for k, v in D[n].items():
                if k not in Dq:
                    Dq[k] = np.zeros_like(v)
                Dq[k] += wn * v
        return Dq
    for sw in range(a.sweeps):
        for q in S_:
            w = bilinear(gx, gy, *q)
            Dq = interp(w)
            if not Dq:
                continue
            out, ff = s.solve_at(st(*q), Dq)
            log["samples"].setdefault(f"{q[0]:g},{q[1]:g}", []).append([ff["plain"], ff["corrected"], ff["best"]])
            if ff["best"] >= ff["corrected"]:
                continue
            cn = [n for n in w if n != rest and n in D]
            s2 = sum(w[n] ** 2 for n in cn)
            for k in keys:
                if k not in out and k not in Dq:
                    continue
                dk = out.get(k, 0.0) - Dq.get(k, 0.0)
                if not np.any(dk):
                    continue
                for n in cn:
                    if k not in D[n]:
                        D[n][k] = np.zeros_like(s.pg.V[k])
                    D[n][k] = D[n][k] + (w[n] / s2) * dk
            print(f"GRID sweep {sw} sample {q}: plain {ff['plain']} interpolated {ff['corrected']} -> {ff['best']}", flush=True)
    if a.damp:
        pg = s.pg; groups = s.groups
        for q in list(D) + S_:
            isnode = q in D
            w = {q: 1.0} if isnode else bilinear(gx, gy, *q)
            Dq = dict(D[q]) if isnode else interp(w)
            if not Dq:
                continue
            Dq = {k: v.copy() for k, v in Dq.items()}
            ref = {k: v.copy() for k, v in Dq.items()}
            hist = P4.fold_damp(pg, s.rig, s.W, s.blend, st(*q), Dq, groups)
            log["samples" if not isnode else "nodes"].setdefault(f"damp {q[0]:g},{q[1]:g}", hist)
            if not hist or hist[0] == 0:
                continue
            for k in Dq:
                nr = np.linalg.norm(ref[k], axis=1)
                f = np.where(nr > 1e-9, np.linalg.norm(Dq[k], axis=1) / np.maximum(nr, 1e-9), 1.0)
                if np.all(f > 0.999):
                    continue
                for n in ([q] if isnode else [n for n in w if n != rest and n in D]):
                    if k in D[n]:
                        D[n][k] = D[n][k] * f[:, None]
    od = Path(a.out); od.mkdir(parents=True, exist_ok=True)
    for n, Dn in D.items():
        r = rep[n]; r["fold_free_grid"] = dict(node=log["nodes"].get(f"{n[0]:g},{n[1]:g}"), damp=bool(a.damp), sweeps=a.sweeps)
        Dn = {k: v for k, v in Dn.items() if np.abs(v).max() > P3.UNIT}
        np.savez_compressed(od / f"node_{n[0]:g}_{n[1]:g}.npz", ids=np.array(list(Dn)),
                            **{f"o{i}": v.astype(np.float32) for i, v in enumerate(Dn.values())}, rep=np.array(json.dumps(r)))
    (od / "grid_log.json").write_text(json.dumps(log, indent=0))
    print(f"GRID_DONE {joint} {s.pg.d.name}: {len(D)} nodes, {len(S_)} samples x {a.sweeps} sweeps, damp {bool(a.damp)}", flush=True)


def fold_damp_t(s, state, Dn, log=print):
    """psd_q404.fold_damp, first on the TANGENTIAL part of the offsets only (the part along the rest outward skin normal -- the push
    that covers what lies under the skin -- is kept); only if faces are still newly folded after its rounds, the whole offset is
    damped as in Q404. -> (tangential-phase history, full-phase history)"""
    pg = s.pg
    if s.cls_ is None:
        s.cls_ = pg.cls()
    M = U.fk(s.rig, state)
    keys = [k for k in Dn if k in s.prep and s.W[pg.idx[k]][0] != "rigid"]
    Nr = {}
    for k in keys:
        V = pg.V[k]; F = pg.F[k]; c = s.cls_[k]
        sg = np.where(np.isin(c, (1, 2)), 1.0, np.where(np.isin(c, (-1, -2, 3)), -1.0, 0.0))
        fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]) * sg[:, None]
        N = np.zeros_like(V)
        for j in range(3):
            np.add.at(N, F[:, j], fn)
        Nr[k] = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    P0 = {}; R = {}
    for k in keys:
        o = s.W[pg.idx[k]]; P0[k] = s.blend(pg.V[k], o[1], o[2], M); R[k] = P3.dq_rot(o[1], o[2], M)
    b0 = {k: s.prep[k].bad(P0[k]) for k in keys}
    from scipy.spatial import cKDTree as KD
    hists = []
    for phase in ("tangential", "full"):
        fac = {k: np.ones(len(pg.V[k])) for k in keys}
        hist = []
        for it in range(P4.FOLD_IT + P4.FOLD_ZERO + 1):
            nnew = 0
            for k in keys:
                D = Dn[k]
                if phase == "tangential":
                    dn = (D * Nr[k]).sum(1, keepdims=True) * Nr[k]; Dk = dn + fac[k][:, None] * (D - dn)
                else:
                    Dk = fac[k][:, None] * D
                b1 = s.prep[k].bad(P0[k] + np.einsum("nij,nj->ni", R[k], Dk))
                new = np.where(b1 & ~b0[k])[0]
                nnew += len(new)
                if not len(new) or it == P4.FOLD_IT + P4.FOLD_ZERO:
                    continue
                Fv = s.prep[k].F[new]
                d = KD(pg.V[k][np.unique(Fv)]).query(pg.V[k], distance_upper_bound=P4.FOLD_R)[0]
                ramp = np.clip(np.nan_to_num(d, posinf=P4.FOLD_R) / P4.FOLD_R, 0, 1)
                lo = 0.5 if it < P4.FOLD_IT else 0.0
                fac[k] = np.minimum(fac[k], fac[k] * (lo + (1 - lo) * ramp))
            hist.append(nnew)
            if not nnew:
                break
            for ks, vs in s.groups:
                if not any(k in fac for k in ks):
                    continue
                m = min(fac[k][v] if k in fac else 1.0 for k, v in zip(ks, vs))
                for k, v in zip(ks, vs):
                    if k in fac:
                        fac[k][v] = m
        for k in keys:
            D = Dn[k]
            if phase == "tangential":
                dn = (D * Nr[k]).sum(1, keepdims=True) * Nr[k]; Dn[k] = dn + fac[k][:, None] * (D - dn)
            else:
                Dn[k] = fac[k][:, None] * D
        hists.append(hist)
        log(f"    damp-t {state}: {phase} newly folded per round {hist}")
        if not hist[-1]:
            break
    return hists


def damp_t_cmd(s, a):
    od = Path(a.out); od.mkdir(parents=True, exist_ok=True)
    L = node_list(s.rig, a.joint)
    i_, n_ = (int(x) for x in a.part.split("/"))
    for n in L[i_::n_]:
        g = od / f"node_{n[0]:g}_{n[1]:g}.npz"
        if g.exists():
            continue
        Dn, rep = s.load(*n)
        if a.cover:
            c0 = s.cover(n[0], n[1], {k: v.copy() for k, v in Dn.items()})
        rep["fold_damp_t"] = fold_damp_t(s, P4.node_state(a.joint, *n), Dn)
        if a.cover:
            rep["cover_t"] = [c0, s.cover(n[0], n[1], Dn)]
        Dn = {k: v for k, v in Dn.items() if np.abs(v).max() > P3.UNIT}
        np.savez_compressed(g, ids=np.array(list(Dn)), **{f"o{i}": v.astype(np.float32) for i, v in enumerate(Dn.values())},
                            rep=np.array(json.dumps(rep)))
        print(f"DAMPT {a.joint} {n}: {rep['fold_damp_t']} cover {rep.get('cover_t')}", flush=True)


def keep_cover(s, a):
    """--nodes-dir = the re-solved / damped node files, --ref-dir = the files they came from: every node whose exact cover test
    (scripts/anatomy/q403 / q404 node test) is worse than the reference node's by more than the Q394 open-list tolerance keeps
    the reference node; -> --out (merged)"""
    import shutil
    od = Path(a.out); od.mkdir(parents=True, exist_ok=True)
    src = a.nodes_dir
    for n in node_list(s.rig, a.joint):
        name = f"node_{n[0]:g}_{n[1]:g}.npz"
        a.nodes_dir = a.ref_dir; D0, _ = s.load(*n)
        a.nodes_dir = src; D1, _ = s.load(*n)
        c0 = s.cover(n[0], n[1], D0); c1 = s.cover(n[0], n[1], D1)
        bad = s.worse(c0, c1, np.zeros(1, bool))
        shutil.copy(Path(a.ref_dir if bad else src) / name, od / name)
        print(f"KEEPCOVER {a.joint} {n}: ref {c0} new {c1} -> {'REFERENCE' if bad else 'new'}", flush=True)


def count_at(s, a):
    """folded faces at given poses with the offsets interpolated from the node files (no packing): plain / with offsets"""
    gx, gy, rest = P4.grid(s.rig, a.joint)
    D = {n: s.load(*n)[0] for n in node_list(s.rig, a.joint)}
    for q in [tuple(float(x) for x in p.split(",")) for p in a.poses.split(";")]:
        w = bilinear(gx, gy, *q)
        Dq = {}
        for n, wn in w.items():
            if n == rest:
                continue
            for k, v in D[n].items():
                Dq[k] = Dq.get(k, 0.0) + wn * v
        M = U.fk(s.rig, P4.node_state(a.joint, *q))
        P0, R = s.pose(M)
        b0 = s.folds(P0, R, None); b1 = s.folds(P0, R, {k: Dq[k] for k in s.keys if k in Dq})
        print(f"COUNT_AT {a.joint} {q}: plain {sum(int(v.sum()) for v in b0.values())} with offsets {sum(int(v.sum()) for v in b1.values())}",
              flush=True)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["solve", "count", "grid", "count-at", "damp-t", "keep-cover"])
    ap.add_argument("--ref-dir")
    ap.add_argument("--sweeps", type=int, default=1)
    ap.add_argument("--damp", action="store_true")
    ap.add_argument("--no-node-solve", action="store_true")
    ap.add_argument("--poses", default="")
    ap.add_argument("--fr", default="0.3333333,0.5,0.6666667", help="cell fractions of the samples between the nodes")
    ap.add_argument("--joint", required=True)
    ap.add_argument("--page-dir", required=True)
    ap.add_argument("--rig", required=True)
    ap.add_argument("--cache")
    ap.add_argument("--nodes-dir", required=True)
    ap.add_argument("--out")
    ap.add_argument("--part", default="0/1")
    ap.add_argument("--node")
    ap.add_argument("--rings", type=int, default=2)
    ap.add_argument("--unfold", action="store_true")
    ap.add_argument("--cover", action="store_true")
    ap.add_argument("--delta", choices=["cor", "rest", "disp"], default="cor")
    ap.add_argument("--lam", type=float, default=0.0)
    ap.add_argument("--cover-exact", type=float, default=0.0, help="mm: exact node cover test; skin pinned within this of a newly exposed vertex")
    ap.add_argument("--cover-tol", choices=["strict", "q394", "q394s"], default="q394s")
    ap.add_argument("--cover-pin", type=float, default=0.0, help="mm: local cover proxy, skin pinned within this of a structure it would expose")
    ap.add_argument("--keep-mode", choices=["dir", "normal"], default="dir")
    ap.add_argument("--keep-out", type=float, default=None, help="mm: no skin vertex sinks more than this below its corrected position")
    ap.add_argument("--iters", type=int, default=6)
    a = ap.parse_args(argv)
    s = Solver(a)
    if a.cmd == "grid":
        grid_cmd(s, a); return 0
    if a.cmd == "count-at":
        count_at(s, a); return 0
    if a.cmd == "keep-cover":
        keep_cover(s, a); return 0
    if a.cmd == "damp-t":
        damp_t_cmd(s, a); return 0
    L = node_list(s.rig, a.joint)
    if a.node:
        fx, ab = (float(x) for x in a.node.split(","))
        L = [n for n in L if abs(n[0] - fx) < 0.1 and abs(n[1] - ab) < 0.1]
    i_, n_ = (int(x) for x in a.part.split("/"))
    L = L[i_::n_]
    if a.cmd == "count":
        for fx, ab in L:
            print(f"COUNT {fx:g},{ab:g}: plain / corrected / newly folded {s.count(fx, ab)}", flush=True)
        return 0
    od = Path(a.out); od.mkdir(parents=True, exist_ok=True)
    for fx, ab in L:
        g = od / f"node_{fx:g}_{ab:g}.npz"
        if g.exists():
            continue
        t0 = time.time()
        off, rep = s.solve_node(fx, ab)
        if a.cover and not a.cover_exact:
            D0, _ = s.load(fx, ab)
            rep["fold_free"]["cover_before"] = s.cover(fx, ab, D0)
            rep["fold_free"]["cover_after"] = s.cover(fx, ab, off)
        np.savez_compressed(g, ids=np.array(list(off)), **{f"o{i}": v.astype(np.float32) for i, v in enumerate(off.values())},
                            rep=np.array(json.dumps(rep)))
        ff = rep["fold_free"]
        print(f"FOLDFREE {a.joint} {fx:g},{ab:g}: plain {ff['plain']} corrected {ff['corrected']} (new {ff['newly']}) -> "
              f"{ff['rounds'][-1] if ff['rounds'] else 'no zone'}; cover {ff.get('cover_before')} -> {ff.get('cover_after')}; "
              f"{time.time() - t0:.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
