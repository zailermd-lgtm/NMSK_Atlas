"""Q556: measuring library for two surface faults of the muscle / tendon / ligament / fascia meshes of the Base pages.

(a) SPIKE. The page mesh is compared with its source mesh (Base·F: the same-topology Base·M twin; Base·M: the Z-Anatomy FBX surface) in
    differential coordinates: d = vertex - mean of its edge neighbours. s = |d_page - L d_source|, L the local linear map of the 32
    nearest vertices (ridge-regularised similarity, Cauchy weights). A spike is s > S_MM and s > S_RATIO x the median s of the 3-ring:
    one vertex far off the surface its neighbours describe. A region that the body registration carried off as a whole scores low.
(b) LAYER SWAP. Parallel rays from 14 directions over the whole body, one per PX mm. At a pixel where A is drawn and B lies within GAP mm
    behind it, the same point of A is looked up on the source: if there B lies in FRONT of it, the order is swapped (A pokes out
    through B). Reported per pair as the area in the view that shows most of it, and the depth (front of A to front of B).
Frame: mm, +y up, +z front, +x = body right."""
from __future__ import annotations

import gc
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from trimesh.ray.ray_pyembree import RayMeshIntersector

REPO = Path(__file__).resolve().parents[3]
for _p in ("scripts/anatomy/q388", "scripts/anatomy/q366", "scripts/anatomy/q531"):
    sys.path.insert(0, str(REPO / _p))
import lib388 as L388          # noqa: E402  page decoding
import despike_q366 as Q366    # noqa: E402  neighbours, similarity fit, residual patches

DIRS = {"base_m": "viewer_zan_atlas", "base_f": "viewer_base_female"}
SCOPE = ("muscle", "fascia", "joint", "ligament", "insertion")
S_MM, S_RATIO, S_FLOOR = 2.0, 5.0, 0.2
GAP, SRC_GAP, PX, SURE = 12.0, 30.0, 1.25, 0.25
SYS = {"muscle": ("muscle", "bone", "joint", "ligament", "cartilage"),
       "fascia": ("muscle", "fascia", "bone", "joint", "ligament", "cartilage")}
FBX_AXES, FBX_SHIFT = np.array([-10.0, 10.0, 10.0]), np.array([0.0, -861.313, 4.881])   # FBX cm -> page mm (610 objects agree to 0.1 mm)


def load(root, key):
    return L388.load(key, page_dir=Path(root) / DIRS[key])


def twin(M, F, i):
    return i in M and i in F and M[i]["F"].shape == F[i]["F"].shape and len(M[i]["V"]) == len(F[i]["V"]) and bool((M[i]["F"] == F[i]["F"]).all())


# ---------------------------------------------------------------- (a) spikes
class Graph:
    """edge graph of a mesh with coincident vertices welded (by the source positions) and unreferenced vertices marked"""

    def __init__(self, X, F):
        _, inv = np.unique(np.round(X, 3), axis=0, return_inverse=True)
        self.inv = inv.ravel(); n = self.n = int(self.inv.max()) + 1
        self.first = np.zeros(n, int); self.first[self.inv[::-1]] = np.arange(len(self.inv))[::-1]
        f = self.inv[F]; e = np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]); e = np.vstack([e, e[:, ::-1]]); e = e[e[:, 0] != e[:, 1]]
        A = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)).tocsr(); A.data[:] = 1
        self.A, self.deg = A, np.asarray(A.sum(1)).ravel(); self.used = self.deg > 0; self.f = f
        self.W = A.multiply(1.0 / np.maximum(self.deg, 1)[:, None]).tocsr()

    def delta(self, X):
        return (X - self.W @ X) * self.used[:, None]

    def ring(self, k):
        B = self.A.copy()
        for _ in range(k - 1):
            B = B @ self.A + B
        B = B.tocsr(); B.setdiag(0); B.eliminate_zeros(); return B


def local_linear(XM, XF, k=32, lam=0.3, iters=6):
    nb = Q366.neighbours(XM, k); v = nb >= 0; j = np.where(v, nb, 0); X, Y = XM[j], XF[j]
    d = Y - X; e = np.linalg.norm(d - np.median(d, axis=1)[:, None], axis=2)
    for _ in range(iters):
        s = np.maximum(1.48 * np.median(e, axis=1), 0.15)[:, None]; w = v / (1 + (e / (2.4 * s)) ** 2); ws = np.maximum(w.sum(1), 1e-12)
        u = X - (np.einsum("nk,nki->ni", w, X) / ws[:, None])[:, None]; y = Y - (np.einsum("nk,nki->ni", w, Y) / ws[:, None])[:, None]
        _, Svu, var = Q366._umeyama_batched(u, y, w); Suu = np.einsum("nk,nki,nkj->nij", w, u, u)
        U, Sg, Vt = np.linalg.svd(Svu); D = np.ones((len(U), 3)); D[:, 2] = np.sign(np.linalg.det(U @ Vt))
        sc = np.clip((Sg * D).sum(1) / np.maximum(var, 1e-9), 0.5, 1.6); L0 = sc[:, None, None] * np.einsum("nij,nj,njk->nik", U, D, Vt)
        reg = (lam * var / 3 + 1e-9)[:, None, None]
        A = np.transpose(np.linalg.solve(Suu + reg * np.eye(3)[None], np.transpose(Svu + reg * L0, (0, 2, 1))), (0, 2, 1))
        e = np.linalg.norm(np.einsum("nij,nkj->nki", A, u) - y, axis=2)
    return A


class Spikes:
    """XS: source position per page vertex; X: page position; F: triangles. s / seed per welded vertex"""

    def __init__(self, XS, X, F, identity=False):
        self.g = g = Graph(XS, F); self.m = XS[g.first].astype(float); self.x = X[g.first].astype(float)
        self.L = np.tile(np.eye(3), (g.n, 1, 1)) if identity or g.n < 13 else local_linear(self.m, self.x)
        self.want = np.einsum("nij,nj->ni", self.L, g.delta(self.m)); self.R3 = g.ring(3); self.update(self.x)

    def score(self, x):
        return np.linalg.norm(self.g.delta(x) - self.want, axis=1)

    def update(self, x):
        self.x = x; self.s = s = self.score(x); B = self.R3
        self.med = np.array([np.median(s[B.indices[B.indptr[i]:B.indptr[i + 1]]]) if B.indptr[i + 1] > B.indptr[i] else 0.0 for i in range(len(s))])
        self.seed = self.g.used & (s > S_MM) & (s > S_RATIO * np.maximum(self.med, S_FLOOR)); return self

    def patches(self, mask):
        E = self.g.A.tocoo(); k = mask[E.row] & mask[E.col]
        _, lab = connected_components(coo_matrix((np.ones(k.sum()), (E.row[k], E.col[k])), (self.g.n,) * 2), directed=False)
        return [np.flatnonzero(mask & (lab == q)) for q in np.unique(lab[mask])]

    def solve(self, P):
        """positions of the patch P whose differential coordinates are the source's (carried by the local map), everything else fixed"""
        W = self.g.W[P]; x0 = self.x.copy(); x0[P] = 0
        return np.linalg.solve(np.eye(len(P)) - W[:, P].toarray(), self.want[P] + W @ x0)


# ---------------------------------------------------------------- (b) layer order
def frame(d, up=None):
    d = np.asarray(d, float); d = d / np.linalg.norm(d); up = up if up is not None else ((0, 1, 0) if abs(d[1]) < 0.9 else (0, 0, 1))
    r = np.cross(d, up); r /= np.linalg.norm(r); return d, r, np.cross(r, d)


class Scene:
    def __init__(self, D, ids, geo=None):
        gc.collect()                                       # an old ray scene is a reference cycle of some 300 MB: free it now
        self.ids = list(ids); Vs, Fs, lab, o = [], [], [], 0; self.off = {}
        for j, i in enumerate(self.ids):
            V = (geo or {}).get(i, D[i]["V"]); self.off[i] = o
            Vs.append(V); Fs.append(D[i]["F"] + o); lab.append(np.full(len(D[i]["F"]), j)); o += len(V)
        self.V = np.vstack(Vs).astype(float); self.F = np.vstack(Fs); self.lab = np.concatenate(lab)
        self.r = RayMeshIntersector(trimesh.Trimesh(self.V, self.F, process=False))

    def hit(self, O, d):
        t, ri, P = self.r.intersects_id(O, np.broadcast_to(d, O.shape), multiple_hits=False, return_locations=True)
        return t, ri, P

    def next_other(self, O, d, own, maxd):
        """first hit of a structure other than own[i] within maxd along d: label, distance, triangle, point"""
        n = len(O); lab = np.full(n, -1); dist = np.full(n, np.inf); tri = np.full(n, -1); pt = np.full((n, 3), np.nan); act = np.arange(n); o = O.copy()
        for _ in range(14):
            if not len(act):
                break
            t, ri, P = self.hit(o[act], d)
            if not len(ri):
                break
            r = act[ri]; D = (P - O[r]) @ d; k = D <= maxd; r, t, P, D = r[k], t[k], P[k], D[k]; l = self.lab[t]; h = l != own[r]
            lab[r[h]], dist[r[h]], tri[r[h]], pt[r[h]] = l[h], D[h], t[h], P[h]
            act = r[~h]; o[act] = P[~h] + d * 0.02
        return lab, dist, tri, pt


def bary(T, P):
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); nn = np.maximum((n * n).sum(1), 1e-18)
    a = np.einsum("ij,ij->i", np.cross(T[:, 1] - P, T[:, 2] - P), n) / nn; b = np.einsum("ij,ij->i", np.cross(T[:, 2] - P, T[:, 0] - P), n) / nn
    return np.c_[a, b, 1 - a - b], n / np.sqrt(nn)[:, None]


def inside(V, F, P):
    """points inside a closed mesh (winding number), a few at a time: points x triangles is what the memory holds"""
    P = np.asarray(P, float); n = max(1, 1500000 // max(len(F), 1))
    return np.concatenate([np.abs(L388.winding(V, F, P[q:q + n])) > 0.5 for q in range(0, len(P), n)]) if len(P) else np.zeros(0, bool)


def views():
    V = []
    for az in range(0, 360, 45):
        for el in (-35, 0, 35):
            if el and az % 90:
                continue
            a, e = np.radians(az), np.radians(el); V.append((f"az{az}el{el}", np.array([np.sin(a) * np.cos(e), np.sin(e), np.cos(a) * np.cos(e)])))
    return V + [("top", np.array([0, -1, 0.001])), ("bottom", np.array([0, 1, 0.001]))]


def swaps(cur, src, srcV, idmap, only=None, px=PX, keep=0.0):
    """every swapped pixel (sw True), and with keep > 0 also the pixels in the right order whose two layers are closer than keep mm:
    dict of arrays view, a, b (labels: drawn, next behind), g (depth), ta / pa, tb / pb (triangle and point on A, B), d (view direction), sw"""
    lo, hi = cur.V.min(0), cur.V.max(0); c = (lo + hi) / 2; out = []
    co = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]) - c
    for nv, (nm, d) in enumerate(views()):
        d, r, u = frame(d); hx, hy = np.abs(co @ r).max(), np.abs(co @ u).max()
        X, Y = np.meshgrid(np.arange(-hx, hx, px), np.arange(-hy, hy, px)); O = c + X.reshape(-1, 1) * r + Y.reshape(-1, 1) * u - d * 1500
        for q in range(0, len(O), 400000):
            t, _, P = cur.hit(O[q:q + 400000], d)
            if not len(t):
                continue
            w, n = bary(cur.V[cur.F[t]], P); k = np.abs(n @ d) > 0.3; t, P, w = t[k], P[k], w[k]; A = cur.lab[t]
            b, bd, bt, bp = cur.next_other(P + d * 0.01, d, A, GAP)
            k = b >= 0
            if only is not None:
                k &= only[A, np.maximum(b, 0)]
            ps = np.einsum("ij,ijk->ik", w, srcV[cur.F[t]]); un = ~np.isfinite(ps[:, 0]); k &= ~un | (bd < keep); ps = np.where(un[:, None], 0.0, ps)
            t, P, A, b, bd, bt, bp, ps, un = (x[k] for x in (t, P, A, b, bd, bt, bp, ps, un))
            cov = np.zeros(len(t), bool); act = np.flatnonzero(~un); o0 = ps - d * 0.02; o = o0.copy()
            for _ in range(14):
                if not len(act):
                    break
                tt, ri, loc = src.hit(o[act], -d)
                if not len(ri):
                    break
                rr = act[ri]; D = (o0[rr] - loc) @ d; z = D <= SRC_GAP; rr, tt, loc = rr[z], tt[z], loc[z]; m = idmap[b[rr], src.lab[tt]]
                cov[rr[m]] = (o0[rr[m]] - loc[m]) @ d > SURE; act = rr[~m]; o[act] = loc[~m] - d * 0.02
            z = cov.copy()
            if keep > 0:                                   # of the pixels in the right order the tightest of each pair of triangles is enough
                q_ = np.flatnonzero(~cov & (bd < keep)); q_ = q_[np.argsort(bd[q_])]; z[q_[np.unique(t[q_].astype(np.int64) * len(cur.F) + bt[q_], return_index=True)[1]]] = True
            if z.any():
                out.append((np.full(z.sum(), nv), A[z], b[z], bd[z], t[z], P[z], bt[z], bp[z], np.tile(d, (z.sum(), 1)), cov[z]))
    names = ("view", "a", "b", "g", "ta", "pa", "tb", "pb", "d", "sw")
    if not out:
        i, r, v = np.zeros(0, int), np.zeros(0), np.zeros((0, 3)); return dict(zip(names, (i, i, i, r, i, v, i, v, v, np.zeros(0, bool))))
    return dict(zip(names, (np.concatenate(x) for x in zip(*out))))


def ranked(H, cur, px=PX):
    nmv = [v[0] for v in views()]; out = []
    H = {k: v[H["sw"]] for k, v in H.items()}; key = H["a"].astype(np.int64) * 100000 + H["b"]
    for k in np.unique(key):
        m = key == k; c = np.bincount(H["view"][m], minlength=len(nmv)); v = int(c.argmax()); z = m & (H["view"] == v); p = H["pa"][z]; g = H["g"][z]
        out.append(dict(poking=cur.ids[k // 100000], cover=cur.ids[k % 100000], area_mm2=round(float(c[v] * px * px), 1), view=nmv[v], depth_median_mm=round(float(np.median(g)), 2),
                        depth_max_mm=round(float(g.max()), 2), at=[round(float(x), 1) for x in p[np.argmin(np.linalg.norm(p - np.median(p, 0), axis=1))]]))
    return sorted(out, key=lambda r: (-r["area_mm2"], r["poking"], r["cover"]))


def setup_f(M, F, which, geo=None):
    """Base·F against Base·M: the source point of a page point is the same barycentric point of the same triangle"""
    ids = [i for i, v in F.items() if v["sys"] in SYS[which]]; cur = Scene(F, ids, geo)
    sV = np.vstack([M[i]["V"] if twin(M, F, i) else np.full(F[i]["V"].shape, np.nan) for i in ids]).astype(float)
    sid = [i for i, v in M.items() if v["sys"] in SYS[which]]; src = Scene(M, sid); ix = {i: j for j, i in enumerate(sid)}
    mp = np.zeros((len(ids), len(sid)), bool)
    for j, i in enumerate(ids):
        if i in ix:
            mp[j, ix[i]] = True
    return cur, src, sV, mp


class Fbx:
    """the Z-Anatomy objects in the page frame, and which of them each Base·M structure was made from (by distance, else by name)"""

    def __init__(self, M, paths):
        import collections
        import tendon_mask_q531 as T
        from scipy.spatial import cKDTree
        self.D = {}
        for p in paths:
            for k, (V, t, _f) in T.fbx_meshes(p).items():
                self.D[k] = dict(V=V * FBX_AXES + FBX_SHIFT, F=t, sys="source")
        ks = list(self.D); pts = [np.vstack([self.D[k]["V"], self.D[k]["V"][self.D[k]["F"]].mean(1)]) for k in ks]
        own = np.concatenate([np.full(len(p), j) for j, p in enumerate(pts)]); tree = cKDTree(np.vstack(pts)); self.src, self.near = {}, {}
        for i, m in M.items():
            if m["sys"] not in SCOPE:
                continue
            d, q = tree.query(m["V"], k=12); vote = collections.Counter(own[q[d < 3]].tolist()); tv = cKDTree(m["V"]); good = []
            for a, _c in vote.most_common(12):
                V = self.D[ks[a]]["V"]
                if np.median(tv.query(V[::max(1, len(V) // 500)])[0]) < 2.5:
                    good.append(ks[a])
            if not good:
                s = m["side"]; good = [k for k in T.fbx_parts(self.D, m["name"]) if s not in ("l", "r") or k.lower().endswith("." + s)]
                if good:
                    self.src[i] = good
                continue
            o, Vs, Fs = 0, [], []
            for k in good:
                Vs.append(self.D[k]["V"]); Fs.append(self.D[k]["F"] + o); o += len(Vs[-1])
            cp, dd, _ = trimesh.proximity.closest_point(trimesh.Trimesh(np.vstack(Vs), np.vstack(Fs), process=False), m["V"].astype(float))
            self.src[i] = good; self.near[i] = (cp, dd)


def setup_m(M, fbx, which, geo=None):
    """Base·M against the FBX: the source point is the closest point of the structure's own FBX object"""
    ids = [i for i, v in M.items() if v["sys"] in SYS[which]]; cur = Scene(M, ids, geo)
    sV = np.vstack([fbx.near[i][0] if i in fbx.near else M[i]["V"] for i in ids]).astype(float)
    D = {("page", i): M[i] for i in ids if M[i]["sys"] in ("bone", "cartilage")}; own = {}
    for i, v in fbx.src.items():
        for k in v:
            own.setdefault(k, set()).add(i)
    for k in own:
        D[k] = fbx.D[k]
    ix = {i: j for j, i in enumerate(ids)}; mp = np.zeros((len(ids), len(D)), bool)
    for j, k in enumerate(D):
        for i in ([k[1]] if isinstance(k, tuple) else own[k]):
            if i in ix:
                mp[ix[i], j] = True
    return cur, Scene(D, list(D)), sV, mp
