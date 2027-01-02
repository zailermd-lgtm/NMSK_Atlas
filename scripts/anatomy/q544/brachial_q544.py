"""Q544 fault 1: brachial plexus roots and trunks through the gap between scalenus anterior and scalenus medius (see patch_nerves_q544.py)."""
from __future__ import annotations

import numpy as np
from scipy.spatial import cKDTree

import lib544 as X
from lib544 import L

CLR = 0.3          # mm wanted between tube wall and muscle
STEP = 1.0         # mm between centreline stations
H = 0.75           # mm, route grid
OFF_PRICE = 0.35   # route price per mm away from the present course, per mm of route
TIGHT_PRICE = 4.0  # route price per mm where the gap is narrower than the tube (at its narrowest)
TWIG_PRICE = 6.0   # the same inside a thin artery: the route may cross it, the smoothing then leads the nerve round it on the nearer side
BIG = ("subclavian", "vertebral", "carotid", "axillary")
ORDER_PRICE = 20.0  # C5 stays above C6 and T1 below C8 in the front view, up to ORDER_FREE mm from their junction
ORDER_FREE = 3.0
BEHIND = 4.0       # mm: a point this far behind the front face of scalenus medius counts as behind it (the face is uneven and seen in 3 mm columns)
SOFT_PRICE, SOFT_W = 10.0, 3.0   # inside another muscle, a vein, the pleura or a nerve that does not arise here: route price, push of the smoothing
ARISE = ("spinal_nerve", "cervical_plexus", "dorsal_scapular", "long_thoracic", "suprascapular", "zan_subclavian_nerve", "brachial", "spinal_cord")
LINE_PRICE = 1.5   # the same next to another root or trunk
CUT_PRICE = 40.0   # route price per mm inside a muscle / bone / artery
TRUNKS = ("superior", "middle", "inferior")
# roots -> trunk they run into (Gray's Anatomy for Students: C5, C6 superior; C7 middle; C8, T1 inferior). The first root of each row
# is laid together with its trunk as one course; the second one then runs to the same junction.
BEND, LINE_W = 60.0, 4.0   # stiffness of a course; push away from another root or trunk (muscle 40, artery 25, bone 15)
CHAIN = (("inferior", "C8", "T1"), ("middle", "C7", None), ("superior", "C6", "C5"))


def name_pieces(R, s):
    """the 7 pieces of the roots mesh by the height of their medial end: C4, (C4-C5 link), C5, C6, C7, C8, T1."""
    c = X.components(R); V = R["V"].astype(float); rows = []
    for k in range(c.max() + 1):
        q = np.where(c == k)[0]; o = q[np.argsort(np.abs(V[q, 0]))[:8]]; m = V[o].mean(0); rows.append((m[1], abs(m[0]), k))
    if len(rows) != 7:
        raise SystemExit(f"Q544_REFUSED: the roots mesh of side {s} has {len(rows)} pieces, expected 7")
    link = max(rows, key=lambda r: r[1]); main = sorted([r for r in rows if r is not link], reverse=True)
    out = {n: np.where(c == r[2])[0] for n, r in zip(("C4", "C5", "C6", "C7", "C8", "T1"), main)}
    out["C4-C5"] = np.where(c == link[2])[0]
    return out


def obstacles(D, s, lo, hi):
    """ids of bones, arteries, other soft neighbours and known large overlaps in the box"""
    def near(k):
        m = D.meta[k]; return np.all(m["hi"] > lo) and np.all(m["lo"] < hi)
    bones = [k for k in D.meta if D.meta[k]["sys"] == "bone" and near(k)]
    art = [k for k in D.meta if D.meta[k]["sys"] == "vessel" and ("arter" in k or "trunk" in k or "aorta" in k) and near(k)]
    tubes = [D[f"zan_roots_of_brachial_plexus_{s}"]["V"]] + [D[f"brachial_trunk_{t}_{s}"]["V"] for t in TRUNKS]; soft, known = [], []
    for k, m in D.meta.items():
        ok = m["sys"] in ("muscle", "vessel", "nerve") or "pleura" in k
        if not ok or not near(k) or k in art or k.startswith("scalenus_anterior") or k.startswith("scalenus_medius") or (m["sys"] == "nerve" and any(a in k for a in ARISE)):
            continue
        n = sum(int(X.inside(D[k], V).sum()) for V in tubes)
        (known if n > 20 else soft).append(k)               # a mesh that overlaps the plexus heavily already is another fault: not solved here
    return bones, art, soft, known


def between_wall(G, SA, SM, s, step=0.5):
    """True where a point is on the wrong side of the two muscles at its own height: in front of scalenus anterior (or medial to it and
    in front of its medial edge), or more than BEHIND behind the front face of scalenus medius (so also between its slips)."""
    sg = 1.0 if s == "r" else -1.0; bad = np.zeros(len(G), bool); sa, sm = X.surface_samples(SA, 1.0), X.surface_samples(SM, 1.0)
    gx = np.round(sg * G[:, 0] / step) * step; gy = np.round(G[:, 1] / step) * step; xs = np.unique(gx)
    for y in np.unique(gy):
        q = np.where(gy == y)[0]; jx = np.searchsorted(xs, gx[q])
        for m, back in ((L.slab(sa, y, 1.5), False), (L.slab(sm, y, 1.5), True)):
            if len(m) <= 5:
                continue
            mx = sg * m[:, 0]; lim = np.full(len(xs), np.nan)         # front of SA / front of SM less BEHIND per x column
            for i in np.where((xs >= mx.min()) & (xs <= mx.max()))[0]:
                z = m[np.abs(mx - xs[i]) < 1.5, 2]; lim[i] = (z.max() - BEHIND if back else z.max()) if len(z) else np.nan
            if back:
                bad[q] |= G[q, 2] < lim[jx]
            else:
                bad[q] |= G[q, 2] > lim[jx]
                bad[q] |= (gx[q] < mx.min()) & (G[q, 2] > np.median(m[mx < mx.min() + 2.0, 2]))
    return bad


class Line:
    """another nerve's new centreline as an obstacle: distance to it minus 0.8 x its radius (neighbouring nerves may touch); its last `free` mm before a shared junction do not count"""

    def __init__(self, C, rad, junction=None, free=9.0):
        P = X.resample(C, max(2, int(L.arclen(C)[-1] / 0.4))); P = P if junction is None else P[np.linalg.norm(P - junction, axis=1) > free]
        self.P, self.r = (P if len(P) else np.full((1, 3), 1e6)), rad; self.kd = cKDTree(self.P)

    def at(self, Q):
        return self.kd.query(np.atleast_2d(Q))[0] - 0.8 * self.r

    def grad(self, Q):
        d, i = self.kd.query(np.atleast_2d(Q)); return (Q - self.P[i]) / np.maximum(d, 1e-6)[:, None]


class Neck:
    def __init__(self, D, s):
        self.D, self.s, self.sg = D, s, (1.0 if s == "r" else -1.0)
        self.RK = f"zan_roots_of_brachial_plexus_{s}"; self.R = D[self.RK]; self.V = self.R["V"].astype(float)
        self.T = {t: f"brachial_trunk_{t}_{s}" for t in TRUNKS}
        lo = np.minimum(self.V.min(0), np.min([D[k]["V"].min(0) for k in self.T.values()], 0)) - 6
        hi = np.maximum(self.V.max(0), np.max([D[k]["V"].max(0) for k in self.T.values()], 0)) + 6
        self.SA, self.SM = D[f"scalenus_anterior_{s}"], D[f"scalenus_medius_{s}"]
        self.bones, self.art, self.soft, self.known = obstacles(D, s, lo, hi); self.other = X.SDF([D[k] for k in self.soft], lo, hi, 1.5, band=5.0)
        self.mus = X.SDF([self.SA, self.SM], lo, hi); self.bone = X.SDF([D[k] for k in self.bones], lo, hi, 1.0)
        big = [k for k in self.art if any(b in k for b in BIG)]
        self.artery, self.twig = (X.SDF([D[k] for k in v], lo, hi, 1.0) for v in (big, [k for k in self.art if k not in big]))
        self.lo, self.hi = lo, hi

    def fields(self):
        return [(self.mus, 40.0), (self.bone, 15.0), (self.artery, 25.0), (self.twig, 25.0), (self.other, SOFT_W)]

    def route(self, C, rad, p0, p1, lines=(), order=None):
        """least-displacement route p0 -> p1 between the muscles, then a smooth centreline with clearance"""
        ax = [np.arange(max(self.lo[i], min(C[:, i].min(), p0[i], p1[i]) - 7), min(self.hi[i], max(C[:, i].max(), p0[i], p1[i]) + 7), H) for i in range(3)]
        G = np.stack(np.meshgrid(*ax, indexing="ij"), -1); sh = G.shape[:3]; G = G.reshape(-1, 3)
        cost = 1.0 + OFF_PRICE * np.minimum(cKDTree(C).query(G)[0], 15.0)
        for f in (self.mus, self.bone, self.artery):
            g = f.at(G); cost += TIGHT_PRICE * np.clip((rad + CLR - g) / (rad + CLR), 0, 1) ** 2 + CUT_PRICE * (g < 0)
        g = self.twig.at(G); cost += TWIG_PRICE * (g < 0) + 1.0 * np.clip((rad + CLR - g) / (rad + CLR), 0, 1) ** 2
        g = self.other.at(G); cost += SOFT_PRICE * (g < 0) + 1.0 * np.clip((rad - g) / rad, 0, 1) ** 2
        for f in lines:
            cost += LINE_PRICE * np.clip((rad + 0.1 - f.at(G)) / (rad + 0.1), 0, 1) ** 2
        if order is not None:
            A, up = order; x = self.sg * A[:, 0]; i = np.argsort(x); gx = self.sg * G[:, 0]; w = (gx > x.min()) & (gx < self.sg * p1[0] - ORDER_FREE)
            cost += ORDER_PRICE * (w & (up * (G[:, 1] - np.interp(gx, x[i], A[i, 1])) < 0))
        cost += 2 * CUT_PRICE * between_wall(G, self.SA, self.SM, self.s)
        return X.grid_path(cost.reshape(sh), np.array([a[0] for a in ax]), H, p0, p1)

    def centre(self, m):
        C = L.centreline(m, n=max(8, int(np.ptp(m["V"], axis=0).max() / 2.0)))
        if self.sg * C[0, 0] > self.sg * C[-1, 0]:
            C = C[::-1]
        n = max(8, int(round(L.arclen(C)[-1] / STEP))); return X.resample(C, n)

    def solve(self, log=None):
        out, rep = {}, {}; V1 = self.V.copy(); pc = name_pieces(self.R, self.s); new, lines = {}, []
        sub = {n: X.submesh(self.R, np.isin(np.arange(len(self.V)), ix)) for n, ix in pc.items()}
        cen = {n: self.centre(m) for n, (m, _) in sub.items()}
        wide = lambda m, C: float(np.percentile(cKDTree(C).query(m["V"])[0], 80))  # noqa: E731
        R = {n: wide(m, cen[n]) for n, (m, _) in sub.items()}

        def put(n, C1):
            m, ix = sub[n]; new[n] = (cen[n], C1); v, c = X.carry(m["V"], cen[n], C1); v, tt = self.slim(v, c, m["F"]); V1[ix] = v
            rep[f"{self.RK}:{n}"] = self.row(m["V"], v, cen[n], C1, R[n], tt)

        for t, lead, second in CHAIN:
            k = self.T[t]; m = self.D[k]; CT = self.centre(m); rt = wide(m, CT); CR = cen[lead]; both = np.vstack([CR, CT])
            P = self.route(both, max(R[lead], rt), CR[0], CT[-1], lines); n = len(both); P = X.resample(P, n); u = np.arange(n) / len(CR)
            C1 = X.relax(P, self.fields() + [(f, LINE_W) for f in lines], np.interp(u, [0.7, 1.1], [R[lead], rt]), CLR, k_stay=0.02, k_bend=BEND)
            S = L.arclen(C1); a, b = L.arclen(CR)[-1], L.arclen(CT)[-1]; j = int(np.argmin(np.abs(S - S[-1] * a / (a + b)))); J = C1[j]   # same share of the course as now
            A, B_ = X.resample(C1[:j + 1], len(CR)), X.resample(C1[j:], len(CT))
            f = np.clip((np.linspace(0, 1, len(CT)) - 0.65) / 0.25, 0, 1); f = (f * f * (3 - 2 * f))[:, None]
            B_ = (1 - f) * B_ + f * CT                      # the distal third runs back into the present course (divisions stay)
            v, c = X.carry(m["V"].astype(float), CT, B_); v, tt = self.slim(v, c, m["F"]); out[k] = v
            rep[k] = self.row(m["V"], v, CT, B_, rt, tt); rep[k]["start_shift"] = float(np.linalg.norm(J - CT[0]))
            put(lead, A); lines += [Line(A, R[lead]), Line(B_, rt)]
            if second:
                C0 = cen[second]; ln = lines[:-2] + [Line(A, R[lead], J), Line(B_, rt, J)]
                P = self.route(C0, R[second], C0[0], J, ln, (A, 1.0 if second == "C5" else -1.0))
                C2 = X.relax(X.resample(P, len(C0)), self.fields() + [(f, LINE_W) for f in ln], R[second], CLR, k_stay=0.02, k_bend=BEND)
                put(second, C2); lines += [Line(C2, R[second])]
        for n in ("C4", "C4-C5"):
            C0 = cen[n]; p0, p1 = C0[0].copy(), C0[-1].copy()
            if n == "C4-C5":                                # hangs between C4 and C5: both ends follow those two
                for e, o in ((p0, "C4"), (p1, "C5")):
                    c0, c1 = new[o]; i = int(np.argmin(np.linalg.norm(c0 - e, axis=1))); e += c1[i] - c0[i]
            C1 = X.relax(X.resample(self.route(C0, R[n], p0, p1), len(C0)), self.fields(), R[n], CLR, k_stay=0.02, k_bend=BEND, k_end=(1e3, 5.0 if n == "C4" else 30.0))
            put(n, C1)
        out[self.RK] = V1; self.follow(out, rep); rep["overlap"] = [self.overlap(self.V, {k: self.D[k]["V"] for k in self.T.values()}, pc, {t: cen[a][-1] for t, a, _ in CHAIN}),
                                             self.overlap(V1, out, pc, {t: new[a][1][-1] for t, a, _ in CHAIN})]
        rep["known_overlaps_not_solved"] = self.known
        return out, rep

    def follow(self, out, rep, reach=15.0):
        """a nerve that left the superior trunk goes with it: its end is set back on the trunk by the shift of the contact, fading out over `reach` mm"""
        k = self.T["superior"]; m = self.D[k]; s1 = X.surface_samples(dict(V=out[k], F=m["F"]), 0.4)
        for n in (f"suprascapular_n_{self.s}", f"zan_subclavian_nerve_{self.s}"):
            if n not in self.D:
                continue
            V = self.D[n]["V"].astype(float); d, _ = cKDTree(X.surface_samples(m, 0.4)).query(V); i = int(np.argmin(d)); d1, j = cKDTree(s1).query(V)
            if d[i] > 1.0 or d1.min() <= 0.3:
                continue
            f = np.clip(1 - np.linalg.norm(V - V[i], axis=1) / reach, 0, 1); out[n] = V + (f * f * (3 - 2 * f))[:, None] * (s1[j[i]] - V[i]); rep[n] = dict(contact_shift=float(d1[i]))

    def overlap(self, V, T, pc, J, free=9.0):
        """vertices of one root / trunk inside another one, further than `free` mm from a trunk's start and from a fixed distal end"""
        tube = {n: X.submesh(dict(V=V, F=self.R["F"]), np.isin(np.arange(len(V)), ix))[0] for n, ix in pc.items() if n != "C4-C5"}
        tube.update({t: dict(V=np.asarray(T[k], float), F=self.D[k]["F"]) for t, k in self.T.items()}); out = {}
        for a, A in tube.items():
            keep = np.min([np.linalg.norm(A["V"] - j, axis=1) for j in J.values()], axis=0) > free
            for b, B_ in tube.items():
                if a != b and (n := int((X.inside(B_, A["V"]) & keep).sum())):
                    out[f"{a} in {b}"] = n
        return out

    def slim(self, V1, cen, F):
        return X.slim(V1, cen, [self.SA, self.SM] + [self.D[k] for k in self.bones + self.art], F=F)

    def row(self, V0, V1, C0, C1, rad, tt):
        mv = np.linalg.norm(V1 - V0, axis=1); g = self.mus.at(C1)
        r = dict(verts=len(V0), radius=rad, max_move=float(mv.max()), moved=int((mv > 0.05).sum()), centre_to_muscle_min=float(g.min()),
                 slimmed=int((tt < 0.999).sum()), slim_min=float(tt.min()),
                 inSA=[int(X.inside(self.SA, V).sum()) for V in (V0, V1)], inSM=[int(X.inside(self.SM, V).sum()) for V in (V0, V1)],
                 bone=[int((self.bone.at(V) < 0).sum()) for V in (V0, V1)], artery=[int((np.minimum(self.artery.at(V), self.twig.at(V)) < 0).sum()) for V in (V0, V1)],
                 length=[float(L.arclen(C)[-1]) for C in (C0, C1)])
        return r
