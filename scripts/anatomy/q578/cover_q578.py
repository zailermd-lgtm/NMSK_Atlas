#!/usr/bin/env python3
"""Q578: layers in a pose. Does a layer that lies under another at rest come out through it?

Cover = the outer surface of some structures (the faces that face away from the bones), sampled every SAMPLE mm. A posed vertex is measured against
the nearest sample that lay within NEAR mm of it at rest (so that the thigh pressed against the belly is not taken for its own skin): height =
distance along the sample's normal, + outside. All limits are rule-based / our convention."""
from __future__ import annotations

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree

REACH, OUT, SAMPLE, NEAR, EDGE = 45.0, 2.0, 6.0, 80.0, 9.0      # mm: depth at rest that counts as under; height that counts as through; sampling; see above; foot point this far off the sample = beyond the edge

FADE, STIFF = 30.0, 1e2                                        # mm over which a push fades out; weight of "put it back" against "stay smooth"


def samples(v, f, step=SAMPLE):
    """points on the faces -> (face, barycentric)"""
    l = np.sqrt(np.linalg.norm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1)); F, B = [], []
    for k in range(1, 9):
        q = np.where(np.clip(np.ceil(l / step), 1, 8) == k)[0]
        if len(q):
            g = np.array([[i + 1 / 3, j + 1 / 3] for i in range(k) for j in range(k - i)] + [[i + 2 / 3, j + 2 / 3] for i in range(k) for j in range(k - 1 - i)]) / k
            g = np.c_[1 - g.sum(1), g]; F.append(np.repeat(q, len(g))); B.append(np.tile(g, (len(q), 1)))
    return np.concatenate(F), np.vstack(B)


class Cover:
    def __init__(self, pg, ids, inside):
        """ids: covering structures; inside: points (bones) the outer surface faces away from"""
        self.pg, self.L = pg, []; t = cKDTree(inside); R = []
        for s in ids:
            i = pg.by[s]["idx"]; v, f = pg.V[i], pg.F[i]; n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
            if np.einsum("ij,ij->i", v[f[:, 0]], n).sum() < 0:
                f = f[:, ::-1]; n = -n
            c = v[f].mean(1); _, k = t.query(c, k=12); f = f[np.einsum("ij,ij->i", c - inside[k].mean(1), n) > 0]
            if len(f):
                fa, b = samples(v, f); self.L.append((i, f, fa, b)); R.append((v[f[fa]] * b[..., None]).sum(1))
        self.rest = np.vstack(R); self.at = np.r_[0, np.cumsum([len(x[2]) for x in self.L])]

    def surface(self, posed):
        """posed(structure index) -> vertices; -> (tree, points, normals)"""
        P, N = [], []
        for i, f, fa, b in self.L:
            p = posed(i); P.append((p[f[fa]] * b[..., None]).sum(1)); n = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]]); N.append((n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9))[fa])
        P = np.vstack(P); return cKDTree(P), P, np.vstack(N)

    def height(self, S, p, v0):
        """-> height (mm, + outside), True where there is a foot point on the surface, number of its sample"""
        t, P, N = S; d, k = t.query(p, k=32, distance_upper_bound=120.0); ok = np.isfinite(d); kk = np.minimum(k, len(P) - 1)
        ok &= np.linalg.norm(self.rest[kk] - v0[:, None], axis=2) < NEAR; on = ok.any(1); j = kk[np.arange(len(p)), ok.argmax(1)]; a = p - P[j]; h = np.einsum("ij,ij->i", a, N[j])
        return h, on & (np.linalg.norm(a - h[:, None] * N[j], axis=1) < EDGE), j


def under(C, S0, v, edge=0.0):
    """(height at rest, True for a vertex that lies under the cover at rest)"""
    h, on, _ = C.height(S0, v, v); return h, on & (h < edge) & (h > -REACH)


def through(C, S, v, p, und):
    """-> (number of vertices more than OUT mm through, 95 % and largest height)"""
    h, on, _ = C.height(S, p, v); q = und & on & (h > OUT)
    return int(q.sum()), float(np.quantile(h[q], .95)) if q.any() else 0.0, float(h[q].max()) if q.any() else 0.0


class Push:
    """smoothest displacement of a welded mesh m (share_q578.Mesh) that moves given vertices by given amounts along given normals; `still` ones stay"""
    def __init__(self, m, still):
        n, e = m.n, m.e; w = 1.0 / m.l; w = w / np.median(w); self.n = n; free = np.setdiff1d(np.arange(n), still)
        L = sparse.coo_matrix((np.r_[w, w, -w, -w], (np.r_[e[:, 0], e[:, 1], e[:, 0], e[:, 1]], np.r_[e[:, 0], e[:, 1], e[:, 1], e[:, 0]])), shape=(n, n)).tocsr()
        self.dof = (free[:, None] * 3 + np.arange(3)).ravel(); self.K = sparse.kron(L + sparse.eye(n) * (np.median(m.l) / FADE) ** 2, sparse.eye(3)).tocsr()[self.dof][:, self.dof]

    def solve(self, q, nn, am):
        k = len(q); A = sparse.coo_matrix((nn.ravel(), (np.repeat(np.arange(k), 3), (q[:, None] * 3 + np.arange(3)).ravel())), shape=(k, 3 * self.n)).tocsr()[:, self.dof]; d = np.zeros(3 * self.n)
        d[self.dof] = splu((self.K + STIFF * A.T @ A).tocsc()).solve(STIFF * A.T @ am); return d.reshape(self.n, 3)
