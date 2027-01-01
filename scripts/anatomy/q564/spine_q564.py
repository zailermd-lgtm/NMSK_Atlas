"""Q564: geometry of the vertebral column of a Base page: bodies, disc spaces, the slide along the column that gives the spaces of Base · Female their width, and the
smooth field that carries everything around the moved vertebrae and ribs. Used by space_vertebrae_q564.py (page), patch_rig_q564.py (pose rig), patch_points_q564.py (placed
points) and tests/test_q564.py.  Frame: atlas mm, +X right, +Y up, +Z front.

Cause (docs: PROJECT_HISTORY Q185k, Q211, Q250). The female skeleton of this page was taken from ONE woman's CT. She has SIX lumbar vertebrae, the source model five: its L1
was fitted to her first two lumbar bodies together and its L2 - L5 to her third - sixth. Q250 then laid one smooth field through these targets and gave every vertebra ONE
scale. So the space of one whole vertebra is missing its vertebra (T12/L1, L1/2, L2/3 far too wide), and the thoracic bodies, 3 % too tall for her spacing, came out pressed
together. Her own CT shows normal spaces at every level."""
from __future__ import annotations

import copy
import re
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.spatial import cKDTree

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q340"))
from conform_palm_q340 import dec, read_page, stem_of  # noqa: E402

LEVELS = ["c3", "c4", "c5", "c6", "c7"] + [f"t{i}" for i in range(1, 13)] + [f"l{i}" for i in range(1, 6)] + ["s1"]
MOVED = ["t5", "t6", "t7", "t8", "t9", "t10", "t11", "t12", "l1", "l2", "l3", "l4"]
UP_OF = ["t4"] + MOVED                                             # upper vertebra of the 13 spaces that are set
LOW_OF = MOVED + ["l5"]
# Her own CT (Visible Human Female, torso series, 0.94 x 0.94 x 1 mm voxels): height of the disc space, half-maximum edges of the two end plates on 49 rays per level, median
# (scripts/anatomy/q564/measure_her_ct_q564.py; sd over the rays 0.7 - 1.9 mm; the same spaces in the segmentation labels differ by 0.4 mm on average, 1.0 at most).
# The sixth-lumbar variant: page L1/2 = her first / second lumbar, page L2/3, L3/4, L4/5 = the next three.
HER_GAP = dict(t4=2.9, t5=3.1, t6=3.4, t7=4.0, t8=4.8, t9=5.0, t10=5.2, t11=5.8, t12=6.1, l1=7.2, l2=9.5, l3=9.2, l4=9.6)
TRUNK = re.compile(r"^zan_(vertebra|axis|atlas)|_rib_|^(sacrum|coccyx|sternum|hip_bone|clavicle|scapula)|xiphoid")      # bones that count one by one in the field; the rest by limb / head
RIBS = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth", "eleventh", "twelfth"]
# share of the head's shift that the front end of the rib takes: fixed to the sternum above, free below (our convention)
FRONT = {5: 0.0, 6: 0.1, 7: 0.25, 8: 0.45, 9: 0.65, 10: 0.85, 11: 1.0, 12: 1.0}
TINY = ("oa_", "malleus", "incus", "stapes")
ARM = re.compile(r"^(humerus|radius|ulna)_|metacarp|_of_hand|^zan_(capitate|hamate|lunate|pisiform|scaphoid|trapezium|trapezoid|triquetrum)_bone")


def vid(level):
    return "sacrum" if level == "s1" else f"zan_vertebra_{level}"


def unit(v):
    return v / np.linalg.norm(v)


def _hits(t, o, d):
    loc = t.ray.intersects_location(o[None], d[None], multiple_hits=True)[0]
    return np.sort((loc - o) @ d)


GRID = [(a, b) for a in np.linspace(-.8, .8, 9) for b in np.linspace(-.6, .6, 7) if a * a + b * b < .85]
X = np.array([1.0, 0, 0])


class Vertebra:
    """the body (rays run 0.137 mm beside the mid-plane: the meshes have edges in it): centre c, axis up, half depth hd, half width hw, points and normals of the two end plates"""

    def __init__(self, t, sacrum=False):
        self.t = t; V = t.vertices; P = V[np.abs(V[:, 0]) < 9]
        if sacrum:
            f = P[(P[:, 1] > P[:, 1].max() - 25) & (P[:, 2] > P[:, 2].max() - 10)]; c = np.array([.137, f[:, 1].mean(), f[:, 2].max() - 10.0]); up = unit(np.array([0, 1, .7]))
        else:
            f = P[P[:, 2] > P[:, 2].max() - 10]; c = np.array([.137, (f[:, 1].max() + f[:, 1].min()) / 2, f[:, 2].max() - 10.0]); up = np.array([0, 1.0, 0])
        for _ in range(8):
            ap = np.cross(X, up); ap = unit(ap if ap[2] > 0 else -ap); h, w = self._span(c, ap), self._span(c, X)
            if h is None or w is None:                              # start point outside the body: the nearest grid point inside it
                G = c + np.array([(x, y, z) for x in (-8, -4, 0, 4, 8) for y in range(-16, 17, 4) for z in range(-12, 9, 4)], float); G = G[t.contains(G)]
                c = G[np.argmin(np.linalg.norm(G - c, axis=1))]; h, w = self._span(c, ap), self._span(c, X)
            c = c + ap * (h[0] + h[1]) / 2; self.hd = (h[1] - h[0]) / 2; w = self._span(c, X) or w; self.hw = min((w[1] - w[0]) / 2, 1.6 * self.hd)
            T, B, ok = self._plates(c, up, ap); n = []
            for Q in (T[ok], B[ok]):
                u = np.linalg.svd(Q - Q.mean(0))[2][2]; u[0] = 0; n.append(unit(u if u @ up > 0 else -u))
            self.nt, self.nb = n; c = c + up * (((T[ok].mean(0) + B[ok].mean(0)) / 2 - c) @ up); c[0] = .137; up = n[0] if sacrum else unit(n[0] + n[1])
        self.c, self.up = c, up; ap = np.cross(X, up); self.ap = unit(ap if ap[2] > 0 else -ap); self.T, self.B, self.ok = self._plates(c, up, self.ap)

    def _span(self, c, d):
        a, b = _hits(self.t, c, -d), _hits(self.t, c, d); a, b = a[a > 0], b[b > 0]
        return (-a[0], b[0]) if len(a) and len(b) else None

    def _plates(self, c, up, ap):
        T, B, ok = [], [], []
        for a, b in GRID:
            o = c + a * self.hd * ap + b * self.hw * X; q = self._span(o, up); ok.append(q is not None and 5 < q[1] - q[0] < 60); q = q or (0, 0); T.append(o + up * q[1]); B.append(o + up * q[0])
        return np.array(T), np.array(B), np.array(ok)

    def moved(self, R, t):
        w = copy.copy(self); w.t = trimesh.Trimesh(self.t.vertices @ R.T + t, self.t.faces, process=False)
        for k in ("c", "T", "B"):
            setattr(w, k, getattr(self, k) @ R.T + t)
        for k in ("up", "ap", "nt", "nb"):
            setattr(w, k, getattr(self, k) @ R.T)
        return w

    def height(self):
        return _front_mid_back(np.where(self.ok, (self.T - self.B) @ self.up, np.nan))


def _front_mid_back(v):
    a = np.array([g[0] for g in GRID]); k = np.isfinite(v); f = lambda m: float(np.median(v[m & k])) if (m & k).any() else float("nan")  # noqa: E731
    return f(a > .55), f(np.abs(a) < .25), f(a < -.55), f(a > -9)


def gap(U, L):
    """height of the space between the lower plate of U and the upper plate of L (mm; negative = the bodies overlap): front, middle, back, median of all rays"""
    up = unit(U.c - L.c); n = unit(U.nb + L.nt); up = n if n @ up > .8 else up; ap = np.cross(X, up); ap = unit(ap if ap[2] > 0 else -ap)
    bu, tl = U.B[U.ok].mean(0), L.T[L.ok].mean(0); lo = L.c + up * ((tl - L.c) @ up) * .3; hi = U.c + up * ((bu - U.c) @ up) * .3; m = (bu + tl) / 2
    hd, hw = min(U.hd, L.hd), min(U.hw, L.hw); val = []
    for a, b in GRID:
        o = m + a * hd * ap + b * hw * X; o1, o2 = o + up * ((lo - o) @ up), o + up * ((hi - o) @ up)
        h1 = _hits(L.t, o1, up); h1 = h1[h1 > 0]; h2 = _hits(U.t, o2, -up); h2 = h2[h2 > 0]
        val.append(((o2 - up * h2[0]) - (o1 + up * h1[0])) @ up if len(h1) % 2 and len(h2) % 2 else np.nan)
    return _front_mid_back(np.array(val))


def signed(t, P):
    """distance to the surface of t, negative inside"""
    return np.where(t.contains(P), -1.0, 1.0) * trimesh.proximity.closest_point(t, P)[1]


def overlap_mm3(a, b, step=0.5):
    """volume inside both bones (regular 0.5 mm grid)"""
    lo, hi = np.maximum(a.bounds[0], b.bounds[0]), np.minimum(a.bounds[1], b.bounds[1])
    if (hi <= lo).any():
        return 0.0
    P = np.stack(np.meshgrid(*[np.arange(l + step / 2, h, step) for l, h in zip(lo, hi)], indexing="ij"), -1).reshape(-1, 3); P = P[a.contains(P)]
    return float(b.contains(P).sum() * step ** 3) if len(P) else 0.0


def load(d):
    """{id: manifest entry}, blob, manifest, files of a page dir"""
    d = Path(d); man, blob, files = read_page(d, stem_of(d)); return {m["id"]: m for m in man["meshes"]}, blob, man, files


def column(E, blob, levels=LEVELS):
    return {l: Vertebra(trimesh.Trimesh(*dec(E[vid(l)], blob), process=False), l == "s1") for l in levels}


# ------------------------------------------------------------------ the slide
def _rotx(a):
    c, s = np.cos(a), np.sin(a); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def targets(now):
    """her own space + the same remainder at every level: the length of the column (T4 to L5) is kept"""
    add = (sum(now.values()) - sum(HER_GAP.values())) / len(HER_GAP); return {k: HER_GAP[k] + add for k in now}, add


def slide(C):
    """{level: (R, t)} for MOVED: every vertebra slides as a rigid body along the present curve of the column (and turns with that curve) until each space has its target height."""
    order = ["t3", "t4"] + MOVED + ["l5", "s1"]; c = np.array([C[l].c for l in order]); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
    th = np.array([np.arctan2(C[l].up[2], C[l].up[1]) for l in order]); curve, tilt = CubicSpline(s, c[:, 1:]), PchipInterpolator(s, th)
    now = {u: gap(C[u], C[l])[3] for u, l in zip(UP_OF, LOW_OF)}; goal, add = targets(now); g1 = np.array([goal[u] for u in UP_OF]); d = np.zeros(12)

    def place(d):
        Y, M = dict(C), {}
        for l, x in zip(MOVED, d):
            i = order.index(l); R = _rotx(float(tilt(s[i] + x) - th[i])); p = np.r_[.137, curve(s[i] + x)] - R @ C[l].c; p[0] = 0; M[l] = (R, p); Y[l] = C[l].moved(*M[l])
        return Y, M
    A = np.zeros((13, 13)); A[:, 12] = 1; A[np.arange(12), np.arange(12)] = 1; A[np.arange(1, 13), np.arange(12)] = -1
    for _ in range(15):
        Y, M = place(d); x = np.linalg.solve(A, g1 - [gap(Y[u], Y[l])[3] for u, l in zip(UP_OF, LOW_OF)]); d = d + x[:12]
        if np.abs(x[:12]).max() < 1e-3:
            break
    Y, M = place(d); return Y, M, dict(zip(MOVED, d)), now, goal, add


def _kabsch(A, B, w):
    w = w / w.sum(); a, b = w @ A, w @ B; U, _, Vt = np.linalg.svd(((A - a) * w[:, None]).T @ (B - b)); D = np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))]); R = Vt.T @ D @ U.T
    return R, b - R @ a


def rib_motion(V, n, M):
    """rigid motion of rib n (vertices V): head 1/4 with the vertebra above and 3/4 with its own, neck and tubercle with its own vertebra, front end by FRONT"""
    one = (np.eye(3), np.zeros(3)); own, up = M.get(f"t{n}", one), M.get(f"t{n - 1}", one); go = lambda m, P: P @ m[0].T + m[1]  # noqa: E731
    r = np.abs(V[:, 0]) - np.abs(V[:, 0]).min(); head = V[r < 6]; neck = V[(r >= 6) & (r < 30)]; front = V[V[:, 2] > V[:, 2].max() - 8] if n < 11 else V[r > r.max() - 8]
    H = .25 * go(up, head) + .75 * go(own, head) if n < 11 else go(own, head); K = go(own, neck); F = front + FRONT[n] * (H - head).mean(0)
    w = np.r_[np.full(len(head), 1 / len(head)), np.full(len(neck), 1 / len(neck)), np.full(len(front), .5 / len(front))]
    return _kabsch(np.vstack([head, neck, front]), np.vstack([H, K, F]), w)


def motions(E, blob, C=None):
    """every moved bone of the page -> rigid motion (R, t)"""
    C = C or column(E, blob, ["t3", "t4"] + MOVED + ["l5", "s1"]); Y, M, d, now, goal, add = slide(C); out = {vid(l): M[l] for l in MOVED}
    for n in range(5, 13):
        L, Rr = (f"zan_{RIBS[n - 1]}_rib_{s}" for s in "lr"); R, t = rib_motion(dec(E[L], blob)[0], n, M); S = np.diag([-1.0, 1, 1]); out[L] = (R, t); out[Rr] = (S @ R @ S, S @ t)
    return out, dict(column=Y, slide=d, now=now, goal=goal, add=add)


# ------------------------------------------------------------------ the field
class Field:
    """u(x) = sum_b w_b(x) (T_b x - x) / sum_b w_b(x),  w_b = 1 / (d_b(x)^2 + 0.25)^2, d_b = distance to the surface of bone b, T_b its rigid motion (identity for the bones that
    stay; the arm bones count ten times, so an arm beside the trunk stays). On a bone this is the bone's own motion, between two bones a smooth mean of their motions; it never
    overshoots. Below a 1 % share of moved bones it is exactly 0."""

    def __init__(self, E, blob, M, seed=0):
        self.M, self.b, S, done, group = M, [], np.array([-1.0, 1, 1]), {}, {}
        for i, m in E.items():
            if m["sys"] != "bone" or i.startswith(TINY):
                continue
            V, F = dec(m, blob); j = i[:-2] + "_l" if i.endswith("_r") else None
            if V[:, 1].max() < -120:
                continue
            pair = j in done and E[j]["vc"] == m["vc"] and np.abs(np.r_[np.array(E[j]["span"]) - m["span"], dec(E[j], blob)[0].mean(0) * S - V.mean(0)]).max() < .05
            P = done[j] * S if pair else None
            if P is None:                                          # samples of the two sides are mirror images: the page is mirror-symmetric and stays so
                t = trimesh.Trimesh(V, F, process=False); P = trimesh.sample.sample_surface(t, int(min(40000, max(200, t.area / (1.0 if i in M else 2.0)))), seed=seed)[0]; P = np.vstack([V, P])
                if not i.endswith(("_l", "_r")) and abs(V[:, 0].min() + V[:, 0].max()) < .1:
                    P = np.vstack([P, P * S])
            done[i] = P; k = i if i in M or TRUNK.search(i) else ("arm" if ARM.search(i) else "leg" if V[:, 1].max() < 60 else "head") + str(int(np.sign(round(V[:, 0].mean()))))
            group.setdefault(k, []).append(P)
        for k, P in group.items():
            P = np.vstack(P); self.b.append((k, M.get(k), cKDTree(P), P.min(0), P.max(0), 10.0 if k.startswith("arm") else 1.0))
        self.lo = min(b[3][1] for b in self.b if b[1]) - 220; self.hi = max(b[4][1] for b in self.b if b[1]) + 120

    def __call__(self, P):
        P = np.asarray(P, float); U = np.zeros_like(P); k = np.where((P[:, 1] > self.lo) & (P[:, 1] < self.hi))[0]
        for a in range(0, len(k), 50000):
            j = k[a:a + 50000]; x = P[j]; s = np.zeros(len(j)); sm = np.zeros(len(j)); u = np.zeros((len(j), 3)); best = np.full(len(j), np.inf)
            box = [np.linalg.norm(np.maximum(np.maximum(lo - x, x - hi), 0), axis=1) for _, _, _, lo, hi, _ in self.b]
            for (i, M, tr, *_, f), bd in sorted(zip(self.b, box), key=lambda q: q[1].mean()):
                q = np.where(bd < 6 * best + 1)[0]                     # further than six times the nearest bone: below 1/1000 of its weight
                if not len(q):
                    continue
                d = tr.query(x[q], workers=4)[0]; best[q] = np.minimum(best[q], d); w = f / (d * d + .25) ** 2; s[q] += w
                if M:
                    sm[q] += w; u[q] += w[:, None] * (x[q] @ M[0].T + M[1] - x[q])
            h = np.clip((sm / s - .01) / .05, 0, 1); U[j] = u / s[:, None] * (h * h * (3 - 2 * h))[:, None]
        return U
