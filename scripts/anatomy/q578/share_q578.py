#!/usr/bin/env python3
"""Q578: the share field of a muscle or fascia between the bones it is attached to (used by smooth_rule_q578.py).

A vertex of share s follows the distal bone for s and the proximal bone for 1 - s. Two neighbours of different share part by r ds (r = distance
from the joint's main axis) per radian the joint turns, so the strain along an edge of length l is r ds / l. The field is the one that, with
the attachments held at 0 and 1, spreads that strain as evenly as the muscle's shape lets it: the least sum of (r ds / l)^P over the mesh
(P = 6: a p-Laplace field, solved by re-weighted least squares). Turns about one joint centre keep each vertex's distance from that centre, so layers that lie on one
another over the joint keep their order whatever their shares are. Rule-based / our convention: a smooth display shape, not a measured one."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
for _p in ("q562", "q503", "q384", "q241"):
    sys.path.insert(0, str(HERE.parent / _p))
import girdle_solve_q562 as G  # noqa: E402

P, ITERS = 6, 40
R_MIN = 15.0              # mm: nearer to the axis than this an edge counts as if it lay here
HARD = 1e2                # the limits' spring against the mesh's middle weight
OFF_AXIS = 0.3            # share of the distance along the axis that counts too (abduction, rotation: smaller angles)
FOOT = 3.0                # mm: a vertex this close to the bone (or within 2 mm of the closest approach) touches it


class Mesh(G.Muscle):
    """a welded mesh as one connected graph (surface edges + nearest neighbours through the thickness)"""
    def __init__(self, pg, sid):
        class S:
            pass
        S.pg = pg; super().__init__(S, sid)

    def start(self):
        pass


def radius(v, c, axis):
    """distance that turns an angle of the joint into a path: from the main axis, and a part of the distance along it"""
    d = v - np.asarray(c, float); a = np.asarray(axis, float); a = a / np.linalg.norm(a); t = d @ a
    return np.maximum(np.sqrt((d ** 2).sum(1) - t ** 2 + (OFF_AXIS * t) ** 2), R_MIN)


def field(m, r, held, value, stiff=None, soft=None, want=None, lo=None, hi=None, p=P, iters=ITERS):
    """share per vertex: `held` vertices at `value`, the strain r ds / l spread evenly in between. stiff: per-edge factor (tendon); soft, want:
    per-vertex pull `soft` towards the share `want` (a sheet towards what it lies on); lo, hi: limits per vertex (stay under the skin)"""
    e, l = m.e, m.l; re = 0.5 * (r[e[:, 0]] + r[e[:, 1]]); w0 = (re / l) ** 2
    if stiff is not None:
        w0 = w0 * stiff
    n = m.n; s = np.zeros(n); s[held] = value; free = np.setdiff1d(np.arange(n), held); mu = np.zeros(n) if soft is None else soft; b = mu * (0 if want is None else want)
    lo = np.zeros(n) if lo is None else lo; hi = np.ones(n) if hi is None else hi; w = w0.copy(); best = None; hard = HARD * np.median(w0)
    for k in range(iters):
        L = sparse.coo_matrix((np.r_[w, w, -w, -w], (np.r_[e[:, 0], e[:, 1], e[:, 0], e[:, 1]], np.r_[e[:, 0], e[:, 1], e[:, 1], e[:, 0]])), shape=(n, n)).tocsc()
        out = (s < lo) | (s > hi) if k else np.zeros(n, bool); at = np.clip(s, lo, hi); q = mu + 1e-9 + hard * out; rhs = b + hard * out * at
        x = splu((L[free][:, free] + sparse.diags(q[free])).tocsc()).solve(rhs[free] - (L[free][:, held] @ s[held] if len(held) else 0))
        s = s.copy(); s[free] = x if k == 0 else s[free] + (x - s[free]) / (p - 1.0)     # the step that makes re-weighting converge for p > 3
        g = re * np.abs(s[e[:, 0]] - s[e[:, 1]]) / l; cost = float((g ** p).sum()) + float((mu * (s - (0 if want is None else want)) ** 2).sum()) + float(hard * (np.clip(np.maximum(lo - s, s - hi), 0, None) ** 2).sum())
        if best is None or cost < best[0]:
            best = (cost, s)
        elif cost > best[0] * 1.5 and k > 10:
            break
        w = w0 * np.maximum(g / max(np.sqrt((g ** 2).mean()), 1e-9), 0.05) ** (p - 2)
    return np.clip(best[1], 0.0, 1.0)


def touch(pg, v, names, side):
    """distance of each vertex from the nearest of the named bones"""
    q = np.full(len(v), np.inf)
    for nm in names:
        x = pg.by.get(nm % side if "%s" in nm else nm)
        if x is not None:
            q = np.minimum(q, cKDTree(pg.V[x["idx"]]).query(v)[0])
    return q


def feet(pg, m, dist, prox, end, sites):
    """attachment vertices (distal, proximal): those that touch the named bones, without the gliding contact nearer than `end` of the muscle's
    length, and the placed footprints `sites` [(vertices, is distal)] of Q503 in any case"""
    side = m.sid[-1]; d, p = touch(pg, m.v, dist, side), touch(pg, m.v, prox, side)
    fp = np.where((p <= max(FOOT, p.min() + 2.0)) & (p <= d))[0]; fd = np.where((d <= max(FOOT, d.min() + 2.0)) & (d < p))[0]; sd = sp = np.zeros(0, int)
    for q, far in sites:
        q = np.unique(m.inv[q])
        if far:
            sd = np.union1d(sd, q)
        else:
            sp = np.union1d(sp, q)
    fp = np.union1d(fp, sp); g = m.geo(fp); fd = np.union1d(fd[g[fd] >= end * g[fd].max()] if len(fd) else fd, sd); fp = np.setdiff1d(fp, np.setdiff1d(fd, sp))
    return np.setdiff1d(fd, fp), fp
