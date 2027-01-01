"""Q568: the joints of the ribs with the vertebrae and the lumbosacral joint of Base · Female: new rigid positions of the vertebrae T5 - L5 and of all 24 ribs. Used by
seat_ribs_q568.py (page), patch_rig_q568.py, patch_points_q568.py, verify_joints_q568.py and tests/test_q568.py.  Runs on the page that Q564 left.  Frame: atlas mm, +X right, +Y up, +Z front.

Causes. RIBS: in the segmentation of her CT the rib labels end at the tip of the transverse process, 12 - 20 mm short of the true head; Q250 fitted the heads to these label ends, so they
stood 27 - 32 mm from the mid-plane instead of 12 - 18. In the CT itself (bone without a label) every head touches its own vertebra (joint space 0 - 1.8 mm; rib 2 to T1 2.0 and 4.2); her whole ribs 2 - 10 (right side, label +
neck + head) have 0.84 - 1.00 of the size of the source ribs, the page 0.87 - 0.96: the size is right, the POSITION was wrong. L5/S1: Q250 took the lumbar vertebrae from her CT and the pelvis from a mean
pelvis; her last lumbar vertebra stands 12.7 mm in front of the first sacral one, on the page L5 only 2.3 mm (source model 24 mm): the upper articular processes of the sacrum stood in the hind wall of L5."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy import ndimage as nd
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / "scripts/anatomy/q564"), str(REPO / "scripts/anatomy/q560")]
import repair_collapsed_q560 as q560  # noqa: E402
import spine_q564 as sp  # noqa: E402
from conform_palm_q340 import dec  # noqa: E402

# ------------------------------------------------------------------ the column
MOVED = sp.MOVED + ["l5"]                                          # T5 - L5; T4 and up, the sacrum and the pelvis stay
UP_OF, LOW_OF = ["t4"] + MOVED, MOVED + ["s1"]                     # the 14 spaces
HER_GAP = dict(sp.HER_GAP, l5=8.7)                                 # her last lumbar space (sixth lumbar / first sacral), same measurement as Q564 (sd over the rays 1.7 mm)
FORWARD, TILT = 10.4, 5.0                                          # L5 over S1, her CT against the page: 12.7 - 2.3 mm forward; lower plate 27.2 against 22.4 degrees


def column_motion(E, blob):
    """{level: (R, t)} of T5 - L5: L5 goes forward and tilts as in her CT, the change runs out smoothly (cubic) at T11; then every vertebra slides along the column until the 14 spaces are her own CT
    spaces + one equal remainder"""
    order = ["t3", "t4"] + MOVED + ["s1"]; C = sp.column(E, blob, order); c = np.array([C[l].c for l in order]); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
    th = np.array([np.arctan2(C[l].up[2], C[l].up[1]) for l in order]); curve, tilt = CubicSpline(s, c[:, 1:]), PchipInterpolator(s, th)
    y0, h, m = C["l5"].c[1], C["t11"].c[1] - C["l5"].c[1], np.tan(np.radians(TILT)); cl = lambda y: np.clip((y - y0) / h, -.05, 1)  # noqa: E731
    fwd = lambda y: (lambda u: FORWARD * (2 * u**3 - 3 * u**2 + 1) + h * m * (u**3 - 2 * u**2 + u))(cl(y))  # noqa: E731
    turn = lambda y: np.arctan((lambda u: FORWARD * (6 * u * u - 6 * u) / h + m * (3 * u * u - 4 * u + 1))(cl(y)))  # noqa: E731
    now = {u: sp.gap(C[u], C[l])[3] for u, l in zip(UP_OF, LOW_OF)}; n = len(MOVED); d, her = np.zeros(n), np.array([HER_GAP[u] for u in UP_OF])

    def place(d):
        Y, M = dict(C), {}
        for l, x in zip(MOVED, d):
            i = order.index(l); y, z = curve(s[i] + x); R = sp._rotx(float(tilt(s[i] + x) - th[i] + turn(y))); p = np.array([.137, y, z + fwd(y)]) - R @ C[l].c; p[0] = 0; M[l] = (R, p); Y[l] = C[l].moved(*M[l])
        return Y, M
    A = np.zeros((n + 1, n + 1)); A[:, n] = -1; A[np.arange(n), np.arange(n)] = 1; A[np.arange(1, n + 1), np.arange(n)] = -1
    for _ in range(25):
        Y, M = place(d); x = np.linalg.solve(A, her - [sp.gap(Y[u], Y[l])[3] for u, l in zip(UP_OF, LOW_OF)]); d = d + .9 * x[:n]
        if np.abs(x[:n]).max() < 2e-3:
            break
    Y, M = place(d); new = {u: sp.gap(Y[u], Y[l])[3] for u, l in zip(UP_OF, LOW_OF)}
    return Y, M, dict(now=now, new=new, rest=float(np.mean([new[u] - HER_GAP[u] for u in UP_OF])), before=C, slide=dict(zip(MOVED, d)))


# ------------------------------------------------------------------ the ribs
GAP = 1.0                                                          # mm between the bones at every rib joint (her CT: 0 - 1.8, rib 2 to T1 2.0 and 4.2; source model 0 - 2)
HEAD, NECK = 12, 55                                                # a rib's head = the first 12 mm from its inner end (in x), neck + tubercle up to 55 mm
SEAT = {1: 3., 2: 3., 11: 3., 12: 3.}                              # mm, how tightly the head keeps to its own facet (others 6)
FRONT = lambda n: 2.0 if n == 2 else 1.5 if n < 8 else 2.5 if n < 11 else 6.0  # noqa: E731       mm, how tightly the front end stays (junction with the cartilage)
SHAFT, NEIGHBOUR = 15.0, 3.0                                       # mm, weak springs: a shaft stays where it is, and moves like its neighbours


def rid(n, side="l"):
    return f"zan_{sp.RIBS[n - 1]}_rib_{side}"


def vert(n):
    return "zan_vertebra_c7" if n == 0 else f"zan_vertebra_t{n}"


def tri(V_F):
    return trimesh.Trimesh(*V_F, process=False)


class Near:
    """signed distance to a vertebra (left half and a little more) on a 0.6 mm grid, negative inside"""

    def __init__(self, t, h=.6, pad=14):
        lo, hi = t.bounds[0] - pad, t.bounds[1] + pad; hi[0] = min(hi[0], 4); ax = [np.arange(a, b, h) for a, b in zip(lo, hi)]; self.lo, self.h = lo, h
        O = np.stack(np.meshgrid(ax[0], ax[1], indexing="ij"), -1).reshape(-1, 2); O = np.c_[O, np.full(len(O), lo[2] - 5)] + [1e-4, 1e-4, 0]
        loc, ray, _ = t.ray.intersects_location(O, np.tile([0, 0, 1.0], (len(O), 1)), multiple_hits=True); n = np.zeros((len(O), len(ax[2]) + 1), int); np.add.at(n, (ray, np.searchsorted(ax[2], loc[:, 2])), 1)
        i = (np.cumsum(n, 1)[:, :-1] % 2 == 1).reshape([len(a) for a in ax]); self.g = ((nd.distance_transform_edt(~i) - nd.distance_transform_edt(i) + np.where(i, .5, -.5)) * h).astype(np.float32)

    def __call__(self, P):
        return nd.map_coordinates(self.g, ((P - self.lo) / self.h).T, order=1, mode="nearest")


def facets(src, page_vertebra, rib_now, n):
    """[(name, points of the rib on the page, where the source model puts them on the vertebra of the page)]: the points of the source rib that lie within 1.5 mm of the closest approach"""
    from scipy.spatial import cKDTree
    (S, sb) = src; r = tri(dec(S[rid(n)], sb)); p, f = trimesh.sample.sample_surface(r, 8000, seed=0); b = trimesh.triangles.points_to_barycentric(r.triangles[f], p); q = (rib_now[r.faces[f]] * b[:, :, None]).sum(1)
    lat = np.abs(p[:, 0]); head, tub = lat < lat.min() + HEAD + 2, (lat > lat.min() + HEAD) & (lat < lat.min() + NECK); out = []
    for name, v, z in [("own", n, head)] + ([("above", n - 1, head)] if 2 <= n <= 10 else []) + ([("tubercle", n, tub)] if n <= 10 else []):
        t = tri(dec(S[vert(v)], sb)); d = cKDTree(np.vstack([t.vertices, trimesh.sample.sample_surface(t, int(t.area * 6), seed=1)[0]])).query(p[z])[0] * np.where(t.contains(p[z]), -1, 1)
        k = d < max(d.min(), 0) + 1.5; s, R, o = q560.similarity(t.vertices, page_vertebra[v]); out.append((name, q[z][k], s * p[z][k] @ R.T + o))
    return out


class Rib:
    """left rib n at its present place; q = (rotation vector x 50, shift) about the front end"""

    def __init__(self, n, V, F, joints, near):
        self.n, self.V, self.j, self.near = n, V, joints, near; p = np.vstack([V, trimesh.sample.sample_surface(tri((V, F)), 5000, seed=3)[0]]); x = np.abs(p[:, 0]); x0 = x.min()
        self.head, self.tub, self.inner = p[x < x0 + HEAD], p[(x > x0 + HEAD) & (x < x0 + NECK)], p[x < x0 + 70]; self.shaft = p[x > 45][::20]
        self.front = V[V[:, 2] > V[:, 2].max() - 8] if n < 11 else V[np.abs(V[:, 0]) > np.abs(V[:, 0]).max() - 8]; self.c = self.front.mean(0); a = np.arctan2(np.abs(p[:, 0]), p[:, 2] + 45.0)
        self.stations = np.array([p[np.abs(a - f) < .09].mean(0) if (np.abs(a - f) < .09).sum() > 10 else [np.nan] * 3 for f in np.linspace(.5, 2.6, 9)]); self.q = np.zeros(6)

    def R(self, q=None):
        return Rotation.from_rotvec((self.q if q is None else q)[:3] / 50.0).as_matrix()

    def at(self, P, q=None):
        q = self.q if q is None else q; return (P - self.c) @ self.R(q).T + self.c + q[3:]

    def motion(self):
        R = self.R(); return R, self.c + self.q[3:] - R @ self.c

    def start(self, w):
        P, T = [x[1] for x in self.j] + [self.front], [x[2] for x in self.j] + [self.front]; w = np.concatenate([np.full(len(x), c / len(x)) for x, c in zip(P, [1] * len(self.j) + [w])])
        R, t = sp._kabsch(np.vstack(P), np.vstack(T), w); return np.r_[Rotation.from_matrix(R).as_rotvec() * 50, R @ self.c + t - self.c]

    def cost(self, q, others):
        n, own, up = self.n, self.near[self.n], self.near[self.n - 1]; h = self.at(self.head, q); g = lambda d: (np.sort(d)[:5].mean() - GAP) / .3; r = [g(own(h))]  # noqa: E731
        if 2 <= n <= 10:
            r.append(g(up(h)))
        if n <= 10:
            r.append(g(own(self.at(self.tub, q))))
        N = self.at(self.inner, q); r.append(np.sqrt((np.minimum(0, np.minimum(own(N), up(N)) - .5) ** 2).sum()) / .5)
        for name, a, b in self.j:
            r += list((self.at(a, q) - b).mean(0) / (SEAT.get(n, 6.0) * (1.5 if name == "tubercle" else 1)))
        r += list((self.at(self.front, q) - self.front).mean(0) / FRONT(n)) + list(((self.at(self.shaft, q) - self.shaft) / SHAFT / np.sqrt(len(self.shaft))).ravel()); D = self.at(self.stations, q) - self.stations
        for o in others:
            w = NEIGHBOUR if max(n, o.n) < 11 else 5.0 if max(n, o.n) < 12 else 15.0; r += list(np.nan_to_num((D - (o.at(o.stations) - o.stations)) / w).ravel() / 2)
        return np.array(r)


def rib_motions(E, blob, src, V_new):
    """{rib id: (R, t)} of both sides; V_new = {number of the thoracic vertebra (0 = C7): vertices on the corrected page}"""
    near = {n: Near(tri((V_new[n], dec(E[vert(n)], blob)[1]))) for n in range(13)}; G = {}
    for n in range(1, 13):
        V, F = dec(E[rid(n)], blob); G[n] = Rib(n, V, F, facets(src, V_new, V, n), near)
    for k in range(6):
        for n in list(G)[::1 if k % 2 == 0 else -1]:
            s = G[n]; o = [G[j] for j in (n - 1, n + 1) if j in G and (k or j < n)]; starts = [s.q] if k > 1 else [s.q, s.start(1.0), s.start(.3), [0, 5, 0, 1, 0, 0], [3, 8, 0, 0, 0, 0], [-3, 8, 0, 0, 0, 0]]
            s.q = min((least_squares(s.cost, np.array(x, float), args=(o,), diff_step=1e-3, max_nfev=60) for x in starts), key=lambda z: z.cost).x
    out, m = {}, np.diag([-1.0, 1, 1])
    for n, s in G.items():
        R, t = s.motion(); out[rid(n)] = (R, t); out[rid(n, "r")] = (m @ R @ m, m @ t)
    return out, G


def motions(E, blob, src):
    """every moved bone -> (R, t); src = (entries, blob) of the male page"""
    Y, M, info = column_motion(E, blob); out = {sp.vid(l): M[l] for l in MOVED}; V = {n: dec(E[vert(n)], blob)[0] for n in range(13)}
    for n in range(5, 13):
        R, t = M[f"t{n}"]; V[n] = V[n] @ R.T + t
    ribs, G = rib_motions(E, blob, src, V); out.update(ribs); info.update(column=Y, ribs=G); return out, info


# ------------------------------------------------------------------ measurement
def joint_gaps(E, blob, side="l"):
    """{rib: dict(own, above, tubercle, inner_x)}: smallest distance (mm, negative = one bone in the other) of the head to its own vertebra and the one above, of neck + tubercle to its own vertebra"""
    from scipy.spatial import cKDTree
    T = {}
    for n in range(13):
        t = tri(dec(E[vert(n)], blob)); T[n] = (t, cKDTree(np.vstack([t.vertices, trimesh.sample.sample_surface(t, int(t.area * 6), seed=1)[0]])))
    d = lambda n, P: round(float((T[n][1].query(P)[0] * np.where(T[n][0].contains(P), -1, 1)).min()), 2); out = {}  # noqa: E731
    for n in range(1, 13):
        p = trimesh.sample.sample_surface(tri(dec(E[rid(n, side)], blob)), 20000, seed=0)[0]; x = np.abs(p[:, 0]); x0 = x.min(); h, t = p[x < x0 + HEAD], p[(x > x0 + HEAD) & (x < x0 + NECK)]
        out[n] = dict(own=d(n, h), above=d(n - 1, h), tubercle=d(n, t), inner_x=round(float(x0), 1))
    return out
