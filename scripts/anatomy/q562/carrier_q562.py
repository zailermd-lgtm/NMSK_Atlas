#!/usr/bin/env python3
"""Q562: solved muscle shapes -> a few CARRIERS per muscle (helper segments with a tabulated rest-frame motion, q241/fk.py carrier_X) and a
binding to the muscle's bones and carriers, three per vertex (smooth skinning decomposition, Le & Deng 2012, technique only)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from scipy import sparse
from scipy.sparse.csgraph import dijkstra

HERE = Path(__file__).resolve().parent
for _p in ("q384", "q241"):
    sys.path.insert(0, str(HERE.parent / _p))
import fk as FK  # noqa: E402

TURN = 110.0  # degrees: two frames turned further apart than this never share a vertex
TURN_MM = 60.0       # mm: weight of the solved shape's own local turn in a carrier's fit (a free fit spins a carrier on a thin strip)
U = 1.0              # step of the tables: degrees and mm
GAP = 0.05           # other, where the blend of two rotations has no defined way round); the carriers fill the middle


def normals(v, f):
    n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]); N = np.zeros_like(v)
    for k in range(3):
        np.add.at(N, f[:, k], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def procrustes(a, b, w, R=None):
    """rigid motion a -> b with weights w -> 4x4; R (n, 3, 3): the solved shape's own local turns, held with TURN_MM"""
    w = w / w.sum(); ca, cb = w @ a, w @ b; H = (b - cb).T @ ((a - ca) * w[:, None])
    if R is not None:
        H = H + TURN_MM ** 2 * np.einsum("n,nab->ab", w, R)
    Us, _, Vt = np.linalg.svd(H); d = np.sign(np.linalg.det(Us @ Vt)); Q = Us @ np.diag([1, 1, d]) @ Vt
    M = np.eye(4); M[:3, :3] = Q; M[:3, 3] = cb - Q @ ca
    return M


def local_turns(m, P, reach=35.0):
    """{node: (n, 3, 3)} the turn of each vertex's neighbourhood (`reach` mm along the surface, positions and normals) from rest to P"""
    A = m.adj(m.e, m.n); g = dijkstra(A, directed=False, limit=reach); nb = [np.where(np.isfinite(r))[0] for r in g]; N0 = normals(m.v, m.f); out = {}; foot = np.zeros(m.n, bool); foot[getattr(m, "fd", [])] = True
    for c, p in P.items():
        N = normals(p, m.f); H = np.zeros((m.n, 3, 3))
        for k, q in enumerate(nb):
            r = q[~foot[q]]; q = r if len(r) > 7 else q                       # the muscle's own turn, not that of the bone it ends on
            H[k] = (p[q] - p[q].mean(0)).T @ (m.v[q] - m.v[q].mean(0)) / len(q) + 25.0 * N[q].T @ N0[q] / len(q) + 1e-6 * np.eye(3)
        U_, _, Vt = np.linalg.svd(H); d = np.sign(np.linalg.det(U_ @ Vt)); U_[:, :, 2] *= d[:, None]; out[c] = U_ @ Vt
    return out


def rotvec(R, near):
    """rotation vector (deg) of R, on the turn closest to the vector `near`"""
    q = FK.m2q(R); q = q / np.linalg.norm(q); s = np.linalg.norm(q[1:])
    ax = q[1:] / s if s > 1e-9 else np.array([1.0, 0, 0]); a = np.degrees(2 * np.arctan2(s, q[0]))
    c = [ax * (a + k * 360.0) for k in (-1, 0, 1)]
    return min(c, key=lambda r: np.linalg.norm(r - near))


def metric(m, RL):
    """edge graph whose lengths grow by 1 mm per degree the solved shape turns along the edge (worst node): carriers gather where it twists"""
    e = m.e; R = np.stack(list(RL.values())); t = np.einsum("cnab,cnab->cn", R[:, e[:, 0]], R[:, e[:, 1]])
    return sparse.coo_matrix((m.l + np.degrees(np.arccos(np.clip((t - 1) / 2, -1, 1))).max(0), (e[:, 0], e[:, 1])), shape=(m.n, m.n)).tocsr()


def centres(m, K, feet, A, end=True):
    """K carrier points: one in the middle of the distal attachment, the others by farthest-point sampling along the muscle's own surface"""
    out = [int(f[np.argmin(np.linalg.norm(m.v[f] - m.v[f].mean(0), axis=1))]) for f in (feet[:1] if end else [])]; fixed = np.concatenate(feet)
    d = dijkstra(A, directed=False, indices=fixed, min_only=True)
    for _ in range(K - len(out)):
        k = int(np.argmax(d)); out.append(k); d = np.minimum(d, dijkstra(A, directed=False, indices=k))
    for _ in range(3):                                                       # Lloyd: into the middle of their share
        G = np.stack([dijkstra(A, directed=False, indices=k) for k in out] + [dijkstra(A, directed=False, indices=fixed, min_only=True)])
        own = G.argmin(0)
        for j in range(int(end), K):
            q = np.where(own == j)[0]
            if len(q):
                out[j] = int(q[np.argmin(np.linalg.norm(m.v[q] - m.v[q].mean(0), axis=1))])
    return out


def shepard(D, k=3):
    """(n, f) distances to the frames -> weights on the k nearest, fading to nothing where the next one takes over (continuous)"""
    n, f = D.shape; k = min(k, f); o = np.argsort(D, 1, kind="stable"); d = np.take_along_axis(D, o, 1)
    R = d[:, k] if f > k else d[:, -1] * 1.5 + 1e-6
    w = (np.maximum(R[:, None] - d[:, :k], 0) / np.maximum(R[:, None] * np.maximum(d[:, :k], 1e-6), 1e-12)) ** 2
    w[d[:, :k] <= 1e-6] = 1e12; w = np.maximum(w, 1e-30); w /= w.sum(1, keepdims=True)
    W = np.zeros((n, f)); np.put_along_axis(W, o[:, :k], w, 1)
    return W


def simplex(Y):
    """rows projected onto the unit simplex"""
    n, f = Y.shape; s = -np.sort(-Y, 1); c = np.cumsum(s, 1) - 1; k = np.arange(1, f + 1); r = (s - c / k > 0).sum(1)
    th = c[np.arange(n), r - 1] / r
    return np.maximum(Y - th[:, None], 0)


def fit_weights(m, X, P, wn, W0, near, lam, rounds=4, steps=60):
    """frames' images X (c, f, n, 3) of every vertex, targets P (c, n, 3), node weights wn -> weights (n, f) on the simplex, close to their
    neighbours' mean (lam), only frames `near` (n, f) bool"""
    Gm = np.einsum("c,cfnx,cgnx->nfg", wn, X, X); b = np.einsum("c,cfnx,cnx->nf", wn, X, P); n, f = W0.shape
    # translation-free form: with sum w = 1 the error is that of the offsets from the target, better conditioned
    O = X - P[:, None]; Gm = np.einsum("c,cfnx,cgnx->nfg", wn, O, O) / wn.sum(); b = None
    W = np.where(near, W0 + 1e-6, 0); W /= W.sum(1, keepdims=True)
    L = np.trace(Gm, axis1=1, axis2=2) + lam
    for _ in range(rounds):
        av = m.smooth(W, 1)
        for _ in range(steps):
            g = np.einsum("nfg,ng->nf", Gm, W) + lam * (W - av)
            Y = W - g / L[:, None]; Y[~near] = -1e9; W = simplex(Y)
    return W


def top3(W):
    o = np.argsort(-W, 1, kind="stable")[:, :3]; w = np.take_along_axis(W, o, 1)
    return o, w / w.sum(1, keepdims=True)


def gate(Dg, fr, nodes, nf, k=6):
    """frames a vertex may use: its nearest carrier, then the k nearest frames (nf attachment bones first in the list), each only if it is turned by less than TURN against all those
    taken before it, at every node -> (n, F) bool"""
    R = np.stack([np.stack([M[:3, :3] for M in fr[c]]) for c in nodes]); tr = np.einsum("cfab,cgab->cfg", R, R)
    bad = (np.degrees(np.arccos(np.clip((tr - 1) / 2, -1, 1))) > TURN).any(0); E = Dg.copy(); E[np.arange(len(Dg)), nf + Dg[:, nf:].argmin(1)] = -1; o = np.argsort(E, 1, kind="stable"); n = len(Dg)
    ok = np.zeros(Dg.shape, bool); ok[np.arange(n), o[:, 0]] = True
    for j in range(1, min(k, Dg.shape[1])):
        f = o[:, j]; c = ~(ok & bad[f]).any(1); ok[np.arange(n)[c], f[c]] = True
    return ok


def decompose(pg, m, P, wn, K, feet, foot_frames, end=True, lam=30.0, iters=24):
    """P {node: (n, 3)}; feet: vertex groups, foot_frames[j] {node: 4x4} (their bones' motion) -> carrier points, {node: [4x4] * K}, W (n, F).
    The viewer blends dual quaternions, not matrices: the linear fit is made to the target less the difference of the two blends."""
    v = m.v; nodes = list(P); allf = np.concatenate(feet); RL = local_turns(m, P); A = metric(m, RL); cs = centres(m, K, feet, A, end)
    Dg = np.stack([dijkstra(A, directed=False, indices=f, min_only=True) for f in feet] + [dijkstra(A, directed=False, indices=c) for c in cs], 1)
    W = m.smooth(shepard(Dg), 2); F = W.shape[1]; nf = len(feet)
    free = np.ones(m.n); free[feet[0] if end else []] = 0.02
    fr = {c: [foot_frames[j][c] for j in range(nf)] + [procrustes(v, P[c], free * W[:, nf + j] ** 2 + 1e-12, RL[c]) for j in range(K)] for c in nodes}
    pin = np.zeros_like(W)
    for j, f in enumerate(feet):
        pin[f, j] = 1.0
    PP = np.stack([P[c] for c in nodes]); dl = np.zeros_like(PP); best = None
    img = lambda c: np.stack([v @ M[:3, :3].T + M[:3, 3] for M in fr[c]])  # noqa: E731
    X = np.stack([img(c) for c in nodes])
    for c in nodes:
        if np.abs(P[c] - v).max() < 1e-6:                                     # the rest node: nothing moves, and nothing may
            fr[c] = [np.eye(4)] * F
    still = {c for c in nodes if fr[c][0] is fr[c][-1]}
    for it in range(iters):
        near = gate(Dg, fr, nodes, nf)
        W = fit_weights(m, X, PP - dl, wn, W, near, lam, 3, 40); W[allf] = pin[allf]
        if it >= 3:                                                           # from here on only what the viewer can hold
            o, w = top3(W); W = np.zeros_like(W); np.put_along_axis(W, o, w, 1)
        for h, c in enumerate(nodes):                                         # each carrier in turn: best rigid motion for what the others leave over
            for j in range(nf, F) if c not in still else ():
                a = W[:, j]; q = a > 0.02
                if q.sum() < 6:
                    continue
                oth = np.einsum("nf,fnx->nx", W, X[h]) - a[:, None] * X[h][j]
                fr[c][j] = procrustes(v[q], (PP[h] - dl[h] - oth)[q] / a[q, None], free[q] * a[q] ** 2, RL[c][q]); X[h][j] = v @ fr[c][j][:3, :3].T + fr[c][j][:3, 3]
        o, w = top3(W); Q = np.stack([pg.blend(v, o, w, fr[c]) for c in nodes]); L = np.einsum("nf,cfnx->cnx", W, X)
        e = np.linalg.norm(Q - PP, axis=2); cost = float((wn[:, None] * e ** 2).mean())
        if it >= 3 and (best is None or cost < best[0]):
            best = (cost, {c: list(fr[c]) for c in nodes}, W.copy())
        dl = 0.5 * dl + 0.5 * (Q - L)
    return cs, best[1], best[2]


def rebind(pg, m, P, wn, fr, W0, lam=30.0, iters=10):
    """a sheet on frames that exist already (bones and its hosts' carriers): only weights are fitted, from W0 (n, F)"""
    v = m.v; nodes = list(P); W = W0 / W0.sum(1, keepdims=True); PP = np.stack([P[c] for c in nodes]); dl = np.zeros_like(PP); best = None
    near = gate(np.where(W0 > 1e-3, 1 - W0, 9.0), fr, nodes, 0) & (W0 > 1e-3)
    X = np.stack([np.stack([v @ M[:3, :3].T + M[:3, 3] for M in fr[c]]) for c in nodes])
    for it in range(iters):
        W = fit_weights(m, X, PP - dl, wn, W, near, lam, 3, 40)
        if it >= 2:
            o, w = top3(W); W = np.zeros_like(W); np.put_along_axis(W, o, w, 1)
        o, w = top3(W); Q = np.stack([pg.blend(v, o, w, fr[c]) for c in nodes]); L = np.einsum("nf,cfnx->cnx", W, X)
        cost = float((wn[:, None] * ((Q - PP) ** 2).sum(2)).mean())
        if it >= 2 and (best is None or cost < best[0]):
            best = (cost, W.copy())
        dl = 0.5 * dl + 0.5 * (Q - L)
    return best[1]


def quality(pg, m, P, fr, W, core):
    """-> worst 95 % miss (mm) and worst torn area (mm2) of the bound muscle and of the solved shape, over the nodes `core`"""
    o, w = top3(W); e = t = t0 = 0.0
    for c in core:
        q = pg.blend(m.v, o, w, fr[c]); e = max(e, float(np.quantile(np.linalg.norm(q - P[c], axis=1), 0.95)))
        t = max(t, pg.tear(m.i, q[m.inv])["area"]); t0 = max(t0, pg.tear(m.i, P[c][m.inv])["area"])
    return e, t, t0


def table(fr_j, M, seg, p, gx, gy, tref, trunk, only_f=None, only_rho=None):
    """the motion of one carrier {node: 4x4} -> its base (rho, f) and table {gx, gy, p, u, t}: of the possible bases the one it leaves least;
    only_f: with this share of the humerus; only_rho: with this share of the scapula"""
    nx, ny = len(gx), len(gy); best = None
    bases = [(r, 0.0) for r in ((0.0, 0.25, 0.5, 0.75, 1.0) if trunk else (1.0,))]
    if only_f is None:
        bases += [(1.0, x) for x in (0.2, 0.4, 0.6, 0.8, 1.0)]
    elif only_f > 0:
        bases = [(1.0, only_f)]
    if only_rho is not None and bases[0][1] == 0.0:
        bases = [(only_rho, 0.0)]
    for rho, f in bases:
        T = {}; cost = 0.0
        for c in sorted(fr_j, key=lambda c: abs(c[0] - 1) + abs(c[1] - 1)):
            B = FK.helper_M(M[c][tref], M[c][seg["scap"]], M[c][seg["hum"]], rho, f); X = np.linalg.inv(B) @ fr_j[c]
            nb = [T[d] for d in T if abs(d[0] - c[0]) + abs(d[1] - c[1]) == 1]
            r = rotvec(X[:3, :3], nb[0][:3] if nb else np.zeros(3)); T[c] = np.r_[r, X[:3, :3] @ p + X[:3, 3] - p]; cost += np.abs(T[c]).sum()
        if best is None or cost < best[0]:
            best = (cost, rho, f, T)
    _, rho, f, T = best; t = []
    for iy in range(ny):
        for ix in range(nx):
            t += [int(x) for x in np.round(T[(ix, iy)] / U)] if (ix, iy) != (1, 1) else [0] * 6
    return rho, f, dict(gx=[float(g) for g in gx], gy=[float(g) for g in gy], p=[round(float(x), 1) for x in p], u=U, t=t)
