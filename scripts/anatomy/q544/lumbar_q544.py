"""Q544 faults 2 and 3: a lumbar root that is only a stub, and the join of the L1 root to its branches (see patch_nerves_q544.py)."""
from __future__ import annotations

import sys

import numpy as np
from scipy.spatial import cKDTree

import lib544 as X
from lib544 import HERE, L

sys.path.insert(0, str(HERE.parent / "q529"))
import build_q529 as B529  # noqa: E402

DEPTH = 1.0        # mm of muscle wanted round the join's tube wall
START_TOL = 8.0    # a stub: the tube begins further than this from its own foramen outlet ...
JOIN_TOL = 3.0     # ... AND does not end within this distance of a branch it feeds (Q529's own roots: 0.4 - 1.0 mm)
SEG = 10           # vertices per ring of a Q259 / Q529 tube; + 2 cap centres


class Page529(dict):
    """the page in the form build_q529 reads ({"v","f"})"""

    def __init__(self, D):
        super().__init__(); self.D = D

    def __contains__(self, k):
        return k in self.D

    def __missing__(self, k):
        m = self.D[k]; self[k] = v = dict(v=m["V"].astype(float), f=m["F"].astype(int), sys=m["sys"]); return v


_FOR = {}


def foramen(E, k, s):
    """Q529's foramen outlet, once per set of bones"""
    key = (k, s, E[f"zan_vertebra_l{k}"]["v"].tobytes()[:600])
    if key not in _FOR:
        _FOR[key] = B529.foramen(E, k, s)[0]
    return _FOR[key]


class Neg:
    """keeps a course INSIDE a mesh: the signed distance turned round"""

    def __init__(self, S):
        self.S = S

    def at(self, P):
        return -self.S.at(P)

    def grad(self, P):
        return -self.S.grad(P)


class Part:
    """a field that acts only on some stations of the course"""

    def __init__(self, S, w):
        self.S, self.w = S, w

    def at(self, P):
        return np.where(self.w, self.S.at(P), 99.0)

    def grad(self, P):
        return self.S.grad(P) * self.w[:, None]


def rings(m):
    V = m["V"].astype(float); n = (len(V) - 2) // SEG
    if n * SEG + 2 != len(V):
        raise SystemExit("Q544_REFUSED: a lumbar root is not a Q259 / Q529 tube (10 vertices per ring + 2 caps)")
    return V, V[:n * SEG].reshape(n, SEG, 3)


def lay_rings(m, C1, rad=None):
    """the tube's own rings on a new centreline (one station per ring), each turned with the course; caps with their end rings"""
    V, R = rings(m); C0 = R.mean(1); n = len(C0); T0, T1 = (np.gradient(C, axis=0) for C in (C0, C1)); out = np.empty_like(V)
    # a ring's own plane gives its direction (the stub's centreline is too short and bent to give one)
    for i in range(n):
        nrm = np.linalg.svd(R[i] - C0[i])[2][2]; nrm *= np.sign(nrm @ T0[i]) or 1.0; off = R[i] - C0[i]
        off = off - np.outer(off @ nrm, nrm); off *= (rad or np.linalg.norm(off, axis=1).mean()) / np.linalg.norm(off, axis=1)[:, None]
        out[i * SEG:(i + 1) * SEG] = C1[i] + off @ X.frame_rot(nrm, T1[i] / np.linalg.norm(T1[i])).T
    e = V[n * SEG:]; a = np.argmin([np.linalg.norm(e - C0[0], axis=1), np.linalg.norm(e - C0[-1], axis=1)], axis=0)
    out[n * SEG:] = [C1[0] if j == 0 else C1[-1] for j in a]
    return out


def box_fields(D, s, P, pad=14.0):
    lo, hi = P.min(0) - pad, P.max(0) + pad
    near = lambda k: np.all(D.meta[k]["hi"] > lo) and np.all(D.meta[k]["lo"] < hi)  # noqa: E731
    bones = [k for k in D.meta if D.meta[k]["sys"] == "bone" and near(k)]
    art = [k for k in D.meta if D.meta[k]["sys"] == "vessel" and ("arter" in k or "aorta" in k) and near(k)]
    return X.SDF([D[f"zan_psoas_major_{s}"]], lo, hi, 0.75), X.SDF([D[k] for k in bones], lo, hi, 0.75), X.SDF([D[k] for k in art], lo, hi, 0.75), bones, art


def plan(E, k, s):
    """Q529's rule for a root: foramen outlet, entry into psoas, junction on a branch it feeds (build_q529.build_roots, steps a - c)"""
    F0 = foramen(E, k, s); ps = f"zan_psoas_major_{s}"
    Ein = B529.psoas_interior_near(E, ps, F0, rad=30.0, h=1.5); cand = []
    if Ein is None:
        Ein = E[ps]["v"][np.argmin(np.linalg.norm(E[ps]["v"] - F0, axis=1))]
    for b in B529.CONTRIB[k]:
        bid = f"{b}_{s}"
        if bid not in E:
            continue
        V = E[bid]["v"]; d = np.linalg.norm(V - Ein, axis=1) + 2.0 * np.maximum(0.0, V[:, 1] - F0[1]); i = int(np.argmin(d))
        loc = V[np.linalg.norm(V - V[i], axis=1) < 3.0].mean(0); cand.append((float(d[i]), bool(B529.inside(E, ps, loc)[0]), bid, loc))
    best = min(cand, key=lambda c: c[0]); inp = [c for c in cand if c[1] and c[0] <= best[0] + 10.0]
    return F0, Ein, min(inp, key=lambda c: c[0]) if inp else best


def course(P, n, bone, art, rad):
    C = X.resample(np.asarray(P, float), 40)
    return X.resample(X.relax(C, [(bone, 30.0), (art, 25.0)], rad, 0.3, k_bend=40.0, k_stay=0.03), n)


def state(D, E, s, k):
    """how a root lies now: distance of its start from the foramen outlet, of its end from the nearest branch it feeds, depth in psoas"""
    m = D[f"lumbar_root_L{k}_{s}"]; C = rings(m)[1].mean(1); F0 = foramen(E, k, s); ps = D[f"zan_psoas_major_{s}"]
    if np.linalg.norm(C[0] - F0) > np.linalg.norm(C[-1] - F0):
        C = C[::-1]
    ends = {b: float(cKDTree(D[f"{b}_{s}"]["V"]).query(C[-1])[0]) for b in B529.CONTRIB[k] if f"{b}_{s}" in D}
    d = float(cKDTree(X.surface_samples(ps)).query(C[-1])[0]); b = min(ends, key=ends.get)
    return dict(start_to_foramen=float(np.linalg.norm(C[0] - F0)), end_to_branch=ends[b], branch=b, end_depth_in_psoas=d if X.inside(ps, C[-1])[0] else -d,
                length=float(L.arclen(C)[-1]), share_in_psoas=float(X.inside(ps, X.resample(C, 60)).mean()), end=C[-1].round(2).tolist())


def fix_stub(D, E, s, k, rep):
    """fault 2: re-lay a root that does not run from its foramen to a branch, with the vertices it has"""
    now = state(D, E, s, k); nid = f"lumbar_root_L{k}_{s}"; rep[nid] = dict(before=now)
    if now["start_to_foramen"] <= START_TOL or now["end_to_branch"] <= JOIN_TOL:
        rep[nid]["status"] = "kept"; return {}
    F0, Ein, best = plan(E, k, s); m = D[nid]; n = len(rings(m)[1]); P = np.array([F0, Ein, best[3]]); _, bone, art, bones, _ = box_fields(D, s, P)
    C1 = course(P, n, bone, art, 1.0); V1 = lay_rings(m, C1, 1.0)
    rep[nid].update(status="re-laid", foramen=F0.tolist(), entry=Ein.tolist(), joins=best[2], junction=best[3].tolist(), rings=n, ring_step=float(L.arclen(C1)[-1] / (n - 1)))
    return {nid: V1}


def l1_join(D, E, s, rep):
    """fault 3: the join of the L1 root with its branches (iliohypogastric link, genitofemoral) goes into psoas, by the least move.
    Branch stretches away from the join, and the trunk of the iliohypogastric and ilioinguinal nerves, stay."""
    nid = f"lumbar_root_L1_{s}"; now = state(D, E, s, 1); rep.setdefault(nid, {})["before"] = now; rad = 1.0
    if now["end_depth_in_psoas"] >= rad + 0.5:
        rep[nid]["status"] = "kept (join already in psoas)"; return {}
    ih, gf = f"iliohypogastric_n_{s}", f"genitofemoral_n_{s}"; J0 = np.array(now["end"]); out = {}

    def piece(k, p):
        """the connected piece of mesh k nearest to p, as (mesh, vertex index, centreline that starts at the end nearer to p)"""
        c = X.components(D[k]); V = D[k]["V"]; m, ix = X.submesh(D[k], c == c[int(np.argmin(np.linalg.norm(V - p, axis=1)))])
        C = L.centreline(m, n=max(12, int(np.ptp(m["V"], axis=0).max() / 1.5))); C = C if np.linalg.norm(C[0] - p) < np.linalg.norm(C[-1] - p) else C[::-1]
        return m, ix, X.resample(C, max(16, int(L.arclen(C)[-1])))
    m, ix, C0 = piece(ih, J0); C0 = C0 if C0[0, 1] < C0[-1, 1] else C0[::-1]         # from its lower end (the plexus) up to the nerve
    ps, bone, art, bones, _ = box_fields(D, s, np.vstack([C0, J0[None], rings(D[nid])[1].mean(1)]), 20.0); r1 = float(np.percentile(cKDTree(C0).query(m["V"])[0], 80))
    sd = ps.at(C0); arc = L.arclen(C0); top = arc[-1]; free = np.where(sd > 3.5)[0]; a_out = arc[free.min()] if len(free) else top   # from here up it has left the muscle
    jj = int(np.argmin(np.linalg.norm(C0 - J0, axis=1))); a_in = min(max(a_out - 6.0, arc[jj] + 1.0), top - 8.0); w = arc <= a_in
    C1 = X.relax(C0, [(Part(Neg(ps), w), 30.0), (bone, 20.0), (art, 20.0)], r1, DEPTH, k_bend=10.0, k_len=0.02, k_stay=0.05, k_end=(0.05, 1e3))
    V = D[ih]["V"].astype(float).copy(); V[ix], _ = X.carry(m["V"], C0, C1); out[ih] = V
    J1 = C1[jj]; low = C1[0] - C0[0]
    g, gx, G0 = piece(gf, C0[0]); r2 = float(np.percentile(cKDTree(G0).query(g["V"])[0], 80)); ag = L.arclen(G0)
    if np.linalg.norm(G0[0] - C0[0]) <= JOIN_TOL:                                                 # the genitofemoral nerve starts at the link's lower end
        f = np.clip(1 - ag / 15.0, 0, 1); f = (f * f * (3 - 2 * f))[:, None]; G1 = G0 + f * low
        V = D[gf]["V"].astype(float).copy(); V[gx], _ = X.carry(g["V"], G0, G1); out[gf] = V
    R = D[nid]; C = rings(R)[1].mean(1); rev = np.linalg.norm(C[0] - J0) < np.linalg.norm(C[-1] - J0); C = C[::-1] if rev else C
    Ein = B529.psoas_interior_near(E, f"zan_psoas_major_{s}", C[0], rad=30.0, h=1.5); mid = [Ein] if np.linalg.norm(Ein - J1) > 4.0 else []
    P = course(np.array([C[0]] + mid + [J1]), len(C), bone, art, rad); out[nid] = lay_rings(R, P[::-1] if rev else P)
    rep[nid].update(status="join moved into psoas", join_move=float(np.linalg.norm(J1 - J0)), link_radius=r1, gf_radius=r2, junction=J1.tolist(), stretch_in_psoas_mm=float(a_in))
    return out


def solve(D, s):
    E = Page529(D); rep, out = {}, {}
    for k in (2, 3, 4):
        out.update(fix_stub(D, E, s, k, rep))
    out.update(l1_join(D, E, s, rep))
    return out, rep
