"""Q544 shared geometry: signed-distance grids of obstacles, a least-displacement path through free space, and the transport of
a tube mesh onto a new centreline. Base-page frame: mm, +y up, +z front, +x body right. Deterministic, numpy / scipy only."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from scipy import sparse
from scipy.ndimage import label, map_coordinates
from scipy.optimize import minimize
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
for _p in ("q388", "q392", "q527"):
    sys.path.insert(0, str(HERE.parent / _p))
import lib388 as L  # noqa: E402
from patch_plexus_q527 import frame_rot  # noqa: E402


def components(m):
    F = m["F"]; n = len(m["V"]); e = np.r_[F[:, [0, 1]], F[:, [1, 2]]]
    return connected_components(sparse.coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)), directed=False)[1]


def submesh(m, sel):
    ix = np.where(sel)[0]; mp = -np.ones(len(m["V"]), int); mp[ix] = np.arange(len(ix))
    F = mp[m["F"]]; F = F[(F >= 0).all(1)]
    return dict(V=m["V"][ix].astype(float), F=F), ix


def inside(m, P, pad=0.5):
    P = np.atleast_2d(np.asarray(P, float)); V = m["V"]
    box = np.all((P >= V.min(0) - pad) & (P <= V.max(0) + pad), axis=1)
    out = np.zeros(len(P), bool)
    if box.any():
        out[box] = np.abs(L.winding(V, m["F"], P[box])) > 0.5
    return out


def surface_samples(m, h=0.4, lo=None, hi=None):
    """points on the surface no further than about h apart (regular barycentric grid per face), of the faces that reach lo..hi."""
    V = m["V"].astype(float); F = m["F"]; T = V[F]
    if lo is not None:
        T = T[np.all(T.min(1) <= hi, axis=1) & np.all(T.max(1) >= lo, axis=1)]
        if not len(T):
            return np.full((1, 3), 1e6)
        V = T.reshape(-1, 3)
    edge = np.max([np.linalg.norm(T[:, i] - T[:, (i + 1) % 3], axis=1) for i in range(3)], axis=0)
    n = np.clip(np.ceil(edge / h).astype(int), 1, 60); out = [V]
    for k in np.unique(n):
        t = T[n == k]; ij = np.array([(i, j) for i in range(k + 1) for j in range(k + 1 - i)], float) / k
        w = np.c_[ij, 1 - ij.sum(1)]; out.append(np.einsum("wk,fkd->fwd", w, t).reshape(-1, 3))
    return np.vstack(out)


class SDF:
    """signed distance (+ outside) to a set of meshes on a regular grid, exact up to the surface sampling (0.4 mm) / grid step."""

    def __init__(self, meshes, lo, hi, h=0.75, band=9.0):
        self.lo = np.asarray(lo, float); self.h = h
        ax = [np.arange(lo[i], hi[i] + h, h) for i in range(3)]; self.shape = tuple(len(a) for a in ax)
        D = np.full(self.shape, band)
        for m in meshes:
            a = [int(np.searchsorted(ax[i], m["V"][:, i].min() - band)) for i in range(3)]; b = [int(np.searchsorted(ax[i], m["V"][:, i].max() + band)) for i in range(3)]
            if any(j - i < 2 for i, j in zip(a, b)):
                continue
            sl = tuple(slice(i, j) for i, j in zip(a, b)); G = np.stack(np.meshgrid(*[ax[i][sl[i]] for i in range(3)], indexing="ij"), -1); sh = G.shape[:3]; G = G.reshape(-1, 3)
            d = np.minimum(cKDTree(surface_samples(m, max(0.4, h / 2), self.lo - band, np.asarray(hi) + band)).query(G, distance_upper_bound=band)[0], band)
            # sign: one winding test per region that no surface crosses, and one per point next to a surface
            far = (d > 0.5 * h + 0.3).reshape(sh); lab, n = label(far); lab = lab.ravel(); sign = np.ones(len(G))
            if n:
                first = np.full(n + 1, -1); u, i = np.unique(lab, return_index=True); first[u] = i
                ins = np.zeros(n + 1, bool); ins[1:] = inside(m, G[first[1:]]); sign[ins[lab]] = -1
            nr = np.where(lab == 0)[0]; sign[nr[inside(m, G[nr])]] = -1
            D[sl] = np.minimum(D[sl], (d * sign).reshape(sh))
        self.D = D
        self.g = [np.gradient(self.D, h, axis=i) for i in range(3)]

    def at(self, P):
        c = ((np.atleast_2d(P) - self.lo) / self.h).T
        return map_coordinates(self.D, c, order=1, mode="nearest")

    def grad(self, P):
        c = ((np.atleast_2d(P) - self.lo) / self.h).T
        return np.stack([map_coordinates(g, c, order=1, mode="nearest") for g in self.g], 1)


def resample(C, n):
    S = L.arclen(C); t = np.linspace(0, S[-1], n)
    return np.stack([np.interp(t, S, C[:, k]) for k in range(3)], 1)


def grid_path(cost, lo, h, p0, p1):
    """cheapest 26-neighbour path p0 -> p1; cost = price per mm at each node."""
    sh = cost.shape; idx = np.arange(cost.size).reshape(sh); R, C, W = [], [], []
    for d in [(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1) if (i, j, k) > (0, 0, 0)]:
        a = tuple(slice(max(0, -q), sh[i] - max(0, q)) for i, q in enumerate(d)); b = tuple(slice(max(0, q), sh[i] - max(0, -q)) for i, q in enumerate(d))
        R.append(idx[a].ravel()); C.append(idx[b].ravel()); W.append((0.5 * (cost[a] + cost[b]) * h * np.linalg.norm(d)).ravel())
    G = sparse.coo_matrix((np.concatenate(W), (np.concatenate(R), np.concatenate(C))), shape=(cost.size,) * 2).tocsr()
    node = lambda p: int(np.ravel_multi_index(np.clip(np.round((np.asarray(p) - lo) / h).astype(int), 0, np.array(sh) - 1), sh))  # noqa: E731
    a, b = node(p0), node(p1); _, pred = dijkstra(G, directed=False, indices=a, return_predecessors=True)
    out = [b]
    while out[-1] != a:
        out.append(int(pred[out[-1]]))
    P = np.stack(np.unravel_index(out[::-1], sh), 1) * h + lo
    P[0], P[-1] = p0, p1
    return P


def relax(C, fields, rad, clr, k_bend=3.0, k_len=0.15, k_stay=0.0, anchor=None, k_end=(1e3, 1e3)):
    """smooth a centreline C while every station keeps distance rad + clr from each field's surface (soft, quadratic, weight w).
    fields = [(SDF, w)]; the two ends are held by springs k_end at their start positions."""
    n = len(C); C0 = C.copy(); rad = np.broadcast_to(rad, n); anchor = C0 if anchor is None else anchor

    def f(x):
        P = x.reshape(n, 3); G = np.zeros_like(P); E = 0.0
        b = P[:-2] - 2 * P[1:-1] + P[2:]; E += k_bend * (b * b).sum()
        G[:-2] += 2 * k_bend * b; G[1:-1] -= 4 * k_bend * b; G[2:] += 2 * k_bend * b
        s = np.diff(P, axis=0); E += k_len * (s * s).sum(); G[1:] += 2 * k_len * s; G[:-1] -= 2 * k_len * s
        if k_stay:
            r = P - anchor; E += k_stay * (r * r).sum(); G += 2 * k_stay * r
        for i, k in ((0, k_end[0]), (-1, k_end[1])):
            r = P[i] - C0[i]; E += k * (r @ r); G[i] += 2 * k * r
        for S, w in fields:
            q = np.maximum(0.0, rad + clr - S.at(P)); E += w * (q * q).sum(); G -= 2 * w * q[:, None] * S.grad(P)
        return E, G.ravel()

    return minimize(f, C.ravel(), jac=True, method="L-BFGS-B", options=dict(maxiter=600, maxfun=900)).x.reshape(n, 3)


def carry(V, C0, C1):
    """every vertex from centreline C0 to C1 (same station count): offset from its nearest point of C0, turned with the tangent.
    -> new vertices, their new centre points"""
    n = len(C0); T0, T1 = (np.gradient(C, axis=0) for C in (C0, C1))
    T0 /= np.linalg.norm(T0, axis=1)[:, None]; T1 /= np.linalg.norm(T1, axis=1)[:, None]
    a, ab = C0[:-1], np.diff(C0, axis=0); out, cen = np.empty_like(V), np.empty_like(V)
    for j, v in enumerate(V):
        t = np.clip(((v - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-12), 0, 1); P = a + t[:, None] * ab
        k = int(np.argmin(((P - v) ** 2).sum(1))); f = t[k]; i1 = min(k + 1, n - 1)
        ta, tb = T0[k] * (1 - f) + T0[i1] * f, T1[k] * (1 - f) + T1[i1] * f
        c1 = C1[k] * (1 - f) + C1[i1] * f
        cen[j] = c1; out[j] = c1 + frame_rot(ta / np.linalg.norm(ta), tb / np.linalg.norm(tb)) @ (v - P[k])
    return out, cen


def slim(V, cen, meshes, clr=0.15, tmin=0.0, steps=21, F=None, rounds=3, deep=0.3):
    """narrow the tube only where it would cut a mesh: each vertex goes back towards its centre point along its own radius, to the
    largest fraction t (1 = unchanged) at which it is outside every mesh by clr. With F the faces are looked at too: where the middle of a
    face or of an edge still lies more than `deep` mm inside a mesh, its vertices go 15 % further in, as long as they stay free. -> vertices, t"""
    t = np.ones(len(V)); ts = np.linspace(1, tmin, steps)
    near = [m for m in meshes if np.all(m["V"].max(0) > V.min(0) - 1) and np.all(m["V"].min(0) < V.max(0) + 1)]
    kds = [cKDTree(surface_samples(m, 0.3)) for m in near]
    todo = np.ones(len(V), bool); best = np.full(len(V), -1.0)
    for u in ts:
        ix = np.where(todo)[0]
        if not len(ix):
            break
        P = cen[ix] + u * (V[ix] - cen[ix]); ok = np.ones(len(ix), bool)
        for m, kd in zip(near, kds):
            ok &= (kd.query(P)[0] >= clr) & ~inside(m, P)
        best[ix[ok]] = u; todo[ix[ok]] = False
    t = np.where(best < 0, 1.0, best)          # no free place on the radius: left as it is, the guard reports it
    W = np.array([[1, 1, 1], [1, 1, 0], [1, 0, 1], [0, 1, 1], [3, 1, 0], [1, 3, 0], [3, 0, 1], [1, 0, 3], [0, 3, 1], [0, 1, 3]], float); W /= W.sum(1, keepdims=True)
    for _ in range(rounds if F is not None and near else 0):
        V1 = cen + t[:, None] * (V - cen); Q = np.einsum("wk,fkd->fwd", W, V1[F]); cut = np.zeros(Q.shape[:2], bool)
        for m, kd in zip(near, kds):
            d = kd.query(Q.reshape(-1, 3), distance_upper_bound=6.0)[0]; c = np.where((d > deep) & (d < 6.0))[0]; c = c[inside(m, Q.reshape(-1, 3)[c])] if len(c) else c
            cut.reshape(-1)[c] = True
        ix = np.unique(F[cut.any(1)])
        if not len(ix):
            break
        P = cen[ix] + 0.85 * t[ix, None] * (V[ix] - cen[ix]); ok = ~np.any([inside(m, P) for m in near], axis=0)
        if not ok.any():
            break
        t[ix[ok]] *= 0.85
    return cen + t[:, None] * (V - cen), t
