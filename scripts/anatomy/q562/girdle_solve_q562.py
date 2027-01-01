#!/usr/bin/env python3
"""Q562: target shapes of the shoulder-girdle muscles in an arm pose (used by girdle_rule_q562.py).

A muscle is a graph (its mesh edges + the nearest neighbours through its thickness). Its attachment vertices move with their bones;
the rest is solved as-rigid-as-possible (Sorkine & Alexa 2007, technique only) from the re-weighted shape, kept out of the bones it
passes over (trunk cage, scapula, clavicle, humerus: no vertex deeper than it lies at rest). Rule-based / our convention: a smooth
display shape, not a measured one."""
from __future__ import annotations

import re

import numpy as np
from scipy import sparse
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree

T = ["zan_vertebra_t%d" % i for i in range(1, 13)]
Lv = ["zan_vertebra_l%d" % i for i in range(1, 6)]
RIBN = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth", "eleventh", "twelfth"]


def ribs(a, b):
    return ["zan_%s_rib_%%s" % r for r in RIBN[a - 1:b]] + ["zan_costal_cartilage_of_%s_rib_%%s" % r for r in RIBN[a - 1:b]] + ["costal_cartilage_%s"]


CART = ["zan_costal_cartilage_of_%s_rib_%%s" % r for r in RIBN[:8]] + ["costal_cartilage_%s"]
NECK = ["zan_atlas_c1", "zan_axis_c2"] + ["zan_vertebra_c%d" % i for i in range(3, 8)]
# muscle -> (distal bones, proximal bones); standard attachments (Gray; recalled / unverified as citations, only used to say which
# bones may carry the muscle)
ATT = {
    "latissimus_dorsi": (["humerus_%s"], T[6:] + Lv + ["sacrum", "hip_bone_%s"]),
    "teres_major": (["humerus_%s"], ["scapula_%s"]),
    "teres_minor": (["humerus_%s"], ["scapula_%s"]),
    "infraspinatus": (["humerus_%s"], ["scapula_%s"]),
    "subscapularis": (["humerus_%s"], ["scapula_%s"]),
    "coracobrachialis": (["humerus_%s"], ["scapula_%s"]),
    "zan_sternocostal_head_of_pectoralis_major_muscle": (["humerus_%s"], ["sternum"] + CART),
    "zan_abdominal_part_of_pectoralis_major_muscle": (["humerus_%s"], ["sternum"] + ribs(5, 8)),
    "zan_clavicular_head_of_pectoralis_major_muscle": (["humerus_%s"], ["clavicle_%s"]),
    "zan_scapular_spinal_part_of_deltoid_muscle": (["humerus_%s"], ["scapula_%s"]),
    "trapezius": (["scapula_%s", "clavicle_%s"], ["occipital"] + NECK + T),
    "rhomboid_major": (["scapula_%s"], T[:6]),
    "rhomboid_minor": (["scapula_%s"], NECK[5:] + T[:2]),
    "serratus_anterior": (["scapula_%s"], ribs(1, 9)),
    "pectoralis_minor": (["scapula_%s"], ribs(2, 6)),
    "levator_scapulae": (["scapula_%s"], NECK[:5]),
}


def vnormals(v, f):
    n = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    if np.einsum("ij,ij->i", v[f[:, 0]], n).sum() < 0:      # outward
        n = -n
    o = np.zeros_like(v)
    for k in range(3):
        np.add.at(o, f[:, k], n)
    return o / np.maximum(np.linalg.norm(o, axis=1, keepdims=True), 1e-9)


class Girdle:
    """bones of one side: 'trunk' (static in an arm pose), 'scap', 'clav', 'hum' -> point trees with outward normals (rest frame)"""
    def __init__(self, pg, side):
        self.pg, self.side = pg, side
        seg = {i: g[0] for g in pg.rig["rigid"] for i in g[1]}
        grp = {"trunk": [], "scap": [pg.by["scapula_" + side]], "clav": [pg.by["clavicle_" + side]], "hum": [pg.by["humerus_" + side]]}
        for x in pg.S:
            if x["sys"] not in ("bone", "cartilage"):
                continue
            if re.search(r"(^|_)rib_[lr]$|costal_cartilage|^sternum$|vertebra_[tl]\d|^sacrum$|^hip_bone", x["id"]):
                grp["trunk"].append(x)
        self.seg = {"scap": pg.names.index("scap_" + side), "clav": pg.names.index("clav_" + side), "hum": pg.names.index("hum_" + side)}
        self.B = {}
        for k, L in grp.items():
            P = np.vstack([pg.V[x["idx"]] for x in L]); N = np.vstack([vnormals(pg.V[x["idx"]], pg.F[x["idx"]]) for x in L])
            if k == "trunk":                                             # the cage as a closed wall: only the surface that faces away from its axis
                ax = self.axis(P); r = P - ax; r /= np.maximum(np.linalg.norm(r, axis=1, keepdims=True), 1e-9)
                m = np.einsum("ij,ij->i", r, N) > 0.25; P, N = P[m], N[m]
            self.B[k] = (cKDTree(P), P, N)
            if k == "scap":                                              # a thin plate: its dorsal and its costal face are two walls
                ax = self.axis(self.B["trunk"][1]); y = self.B["trunk"][1][:, 1]; o = np.argsort(y)
                c = np.stack([np.interp(P[:, 1], y[o], ax[o, 0]), P[:, 1], np.interp(P[:, 1], y[o], ax[o, 2])], 1); r = P - c; r /= np.linalg.norm(r, axis=1, keepdims=True)
                d = np.einsum("ij,ij->i", r, N)
                for nm, m in (("scap_dorsal", d > 0.3), ("scap_costal", d < -0.3)):
                    self.B[nm] = (cKDTree(P[m]), P[m], N[m]); self.seg[nm] = self.seg["scap"]
        self.segof = seg

    @staticmethod
    def axis(P):
        """the middle of the trunk at the height of each point: x of the midline, z halfway between front and back bone"""
        y = np.linspace(P[:, 1].min(), P[:, 1].max(), 25); c = []
        for a in y:
            m = np.abs(P[:, 1] - a) < 30.0
            c.append([0.5 * (P[m, 0].min() + P[m, 0].max()), 0.5 * (P[m, 2].min() + P[m, 2].max())])
        c = np.array(c); return np.stack([np.interp(P[:, 1], y, c[:, 0]), P[:, 1], np.interp(P[:, 1], y, c[:, 1])], 1)

    def bone(self, name):
        n = name % self.side if "%s" in name else name
        return self.pg.by.get(n)

    def sd(self, k, p, M):
        """signed distance (+ outside) and outward normal of posed points against bone group k posed by M"""
        t, P, N = self.B[k]
        if k == "trunk":
            R, o = np.eye(3), np.zeros(3)
        else:
            m = M[self.seg[k]]; R, o = m[:3, :3], m[:3, 3]
        q = (p - o) @ R
        d, n = t.query(q, distance_upper_bound=60.0)
        s = np.full(len(p), 1e3); nn = np.zeros_like(p); ok = np.isfinite(d)
        s[ok] = np.einsum("ij,ij->i", q[ok] - P[n[ok]], N[n[ok]]); s[ok] = np.where(np.abs(s[ok]) < 0.5 * d[ok], np.sign(s[ok]) * d[ok], s[ok])
        nn[ok] = N[n[ok]] @ R.T
        return s, nn


class Bed:
    """the bed a broad back muscle lies on at rest: over the area it covers, the depth (distance from the trunk's axis) of its deep face; gliding,
    no vertex gets closer to that bed than it was"""
    ARC, NEAR, REACH, SLACK = 150.0, 12.0, 15.0, 3.0                         # mm: radius that turns angle into length; neighbourhood of the deep face; edge of
                                                                             # the area; extra clearance once a vertex has glided 15 mm

    def __init__(self, m):
        self.v = m.v; B = m.G.B["trunk"][1]; o = np.argsort(B[:, 1]); self.Y, self.C = B[o, 1], m.G.axis(B)[o]; q, r, _ = self.flat(m.v); self.t = cKDTree(q)
        self.floor = np.array([r[n].min() for n in self.t.query_ball_point(q, self.NEAR)]); self.h = r - self.floor

    def flat(self, p):
        d = p - np.stack([np.interp(p[:, 1], self.Y, self.C[:, 0]), p[:, 1], np.interp(p[:, 1], self.Y, self.C[:, 2])], 1); r = np.linalg.norm(d, axis=1); n = d / np.maximum(r, 1e-9)[:, None]
        return np.stack([np.arctan2(d[:, 0], -d[:, 2]) * self.ARC, p[:, 1]], 1), r, n

    def lift(self, p):
        q, r, n = self.flat(p); d, k = self.t.query(q, k=6); w = 1.0 / np.maximum(d, 1.0) ** 2
        want = (self.floor[k] * w).sum(1) / w.sum(1) + self.h + self.SLACK * np.clip(np.linalg.norm(p - self.v, axis=1) / 15.0, 0, 1); fade = np.clip((2 * self.REACH - d[:, 0]) / self.REACH, 0, 1)
        return p + (np.clip(want - r, 0, 40.0) * fade)[:, None] * n


class Muscle:
    def __init__(self, G, sid):
        pg = G.pg; self.sid, self.G = sid, G
        self.i = pg.by[sid]["idx"]; v = pg.V[self.i]; f = pg.F[self.i]
        key = np.round(v / 0.01).astype(np.int64)
        _, self.first, self.inv = np.unique(key, axis=0, return_index=True, return_inverse=True); self.inv = self.inv.ravel()
        self.v = v[self.first]; n = len(self.v)
        ff = self.f = self.inv[f]
        e = np.sort(np.concatenate([ff[:, [0, 1]], ff[:, [1, 2]], ff[:, [2, 0]]]), 1)
        tr = cKDTree(self.v); d, nn = tr.query(self.v, k=min(9, n))
        kn = np.stack([np.repeat(np.arange(n), nn.shape[1] - 1), nn[:, 1:].ravel()], 1)
        e = np.unique(np.concatenate([e, np.sort(kn, 1)]), axis=0); e = e[e[:, 0] != e[:, 1]]
        while True:                                                    # one piece: join the components by their closest pair
            nc, lab = connected_components(self.adj(e, n), directed=False)
            if nc == 1:
                break
            a = np.where(lab == np.argmax(np.bincount(lab)))[0]; b = np.where(lab != lab[a[0]])[0]
            d, k = cKDTree(self.v[a]).query(self.v[b]); j = np.argsort(d)[:1]
            e = np.vstack([e, np.sort(np.stack([a[k[j]], b[j]], 1), 1)])
        self.e = e; self.n = n
        self.l = np.maximum(np.linalg.norm(self.v[e[:, 0]] - self.v[e[:, 1]], axis=1), 0.3)
        self.start()

    def start(self):
        self.feet()

    def adj(self, e, n):
        l = np.maximum(np.linalg.norm(self.v[e[:, 0]] - self.v[e[:, 1]], axis=1), 1e-3)
        return sparse.coo_matrix((l, (e[:, 0], e[:, 1])), shape=(n, n)).tocsr()

    def feet(self):
        """distal / proximal attachment vertices: within FOOT mm of a named bone (or of the closest approach to it + 2 mm)"""
        b = self.sid[:-2]; dist, prox = ATT[b]; pg = self.G.pg
        self.foot = {}
        for end, names in (("d", dist), ("p", prox)):
            best = np.full(self.n, np.inf); seg = np.full(self.n, -1)
            for nm in names:
                x = self.G.bone(nm)
                if x is None:
                    continue
                dd = cKDTree(pg.V[x["idx"]]).query(self.v)[0]; m = dd < best
                best[m] = dd[m]; seg[m] = self.G.segof.get(x["idx"], -1)
            self.foot[end] = (best, seg)
        bd, bp = self.foot["d"][0], self.foot["p"][0]
        fd = np.where((bd <= max(FOOT, bd.min() + 2.0)) & (bd < bp))[0]
        fp = np.where((bp <= max(FOOT, bp.min() + 2.0)) & (bp <= bd))[0]
        g = self.geo(fp); fd = fd[g[fd] >= END_D * g[fd].max()]            # gliding contact (humeral head, ribs) is not attachment:
        g = self.geo(fd); fp = fp[g[fp] >= END_P.get(b, 0.0) * g[fp].max()]  # only the far end of the muscle is
        if b in MIDLINE:                                                     # these arise along the whole midline (spinous processes, ligaments)
            fp = np.union1d(fp, np.setdiff1d(np.where(np.abs(self.v[:, 0]) < MIDLINE_MM)[0], fd))
        self.fd, self.fp, self.fx = fd, fp, np.zeros(0, int)
        if b in EXTRA:                                                       # a third, small attachment (point of the bone named there)
            x = self.G.bone(EXTRA[b][0]); q = pg.V[x["idx"]]; q = q[q[:, 1] < q[:, 1].min() + EXTRA[b][1]]
            d = cKDTree(q).query(self.v)[0]; m = d <= max(FOOT, d.min() + 3.0); m[fd] = m[fp] = False
            self.fx = np.where(m)[0]; self.seg_x = self.G.segof[x["idx"]]; self.dx = float(d.min())
        self.seg_d, self.seg_p = self.foot["d"][1], self.foot["p"][1]
        h = [1.0 / np.maximum(self.geo(f), 1e-6) for f in (fp, fd)] + ([1.0 / np.maximum(self.geo(self.fx), 1e-6)] if len(self.fx) else [])
        self.share = np.stack(h, 1); self.share /= self.share.sum(1, keepdims=True)    # proximal, distal(, extra): linear along the way between two

    def geo(self, src):
        return dijkstra(self.adj(self.e, self.n), directed=False, indices=src, min_only=True)

    def smooth(self, X, k, fixed=None):
        """k rounds of neighbour averaging of a per-vertex field (rows `fixed` keep their value)"""
        w = sparse.coo_matrix((np.ones(len(self.e)), (self.e[:, 0], self.e[:, 1])), shape=(self.n, self.n)).tocsr(); w = w + w.T
        D = sparse.diags(1.0 / np.asarray(w.sum(1)).ravel()); A = D @ w; X = np.array(X, float); X0 = X.copy()
        for _ in range(k):
            X = 0.5 * X + 0.5 * (A @ X)
            if fixed is not None:
                X[fixed] = X0[fixed]
        return X

    # ------------------------------------------------------------------ as-rigid-as-possible solve
    def prepare(self, mu=0.5):
        n, e = self.n, self.e; w = 1.0 / self.l; self.w = w / np.median(w)
        L = sparse.coo_matrix((np.r_[self.w, self.w, -self.w, -self.w], (np.r_[e[:, 0], e[:, 1], e[:, 0], e[:, 1]], np.r_[e[:, 0], e[:, 1], e[:, 1], e[:, 0]])), shape=(n, n)).tocsc()
        self.fix = np.unique(np.r_[self.fd, self.fp, self.fx]); self.free = np.setdiff1d(np.arange(n), self.fix)
        self.L = L; self.mu = mu
        self.lu = splu((L[self.free][:, self.free] + mu * sparse.eye(len(self.free))).tocsc())
        self.Lfx = L[self.free][:, self.fix]
        self.walls = ["trunk", "hum", "clav"] + SCAP_WALL.get(self.sid[:-2], ["scap_dorsal"])
        self.bed = Bed(self) if self.sid[:-2] in COVER else None
        self.sd0 = {k: self.G.sd(k, self.v, REST_M(self.G))[0] for k in self.walls}

    def rigid_rhs(self, p):
        """the local step: each vertex's best rotation -> right-hand side of the global step"""
        e, w = self.e, self.w; i, j = e[:, 0], e[:, 1]; d0 = self.v[i] - self.v[j]; dp = p[i] - p[j]
        if not hasattr(self, "inc"):
            k = np.arange(len(i)); o = np.ones(len(i))
            self.inc = [sparse.coo_matrix((np.r_[o, g * o], (np.r_[i, j], np.r_[k, k])), shape=(self.n, len(i))).tocsr() for g in (1.0, -1.0)]
        S = (self.inc[0] @ (w[:, None, None] * dp[:, :, None] * d0[:, None, :]).reshape(-1, 9)).reshape(-1, 3, 3)
        U, _, Vt = np.linalg.svd(S); dt = np.linalg.det(U @ Vt); U[:, :, 2] *= np.where(dt < 0, -1.0, 1.0)[:, None]
        R = U @ Vt; rhs = self.inc[1] @ (0.5 * w[:, None] * np.einsum("nab,nb->na", R[i] + R[j], d0))
        return rhs

    def solve(self, p0, M, iters=40, lim=2.0, tol=0.03):
        """p0: start shape (its rows `fix` are the attachment vertices' posed places); M: segment matrices -> posed vertices"""
        p = p0.copy(); pf = p0[self.fix]; u = np.zeros_like(p)
        for it in range(iters):
            rhs = self.rigid_rhs(p)
            z = p + u                                                    # contact (ADMM): back out to the rest clearance (at most `lim` mm)
            for k in self.walls:
                s, nn = self.G.sd(k, z, M); want = np.minimum(self.sd0[k], lim); m = (s < want) & (s > -40.0)
                z[m] += (want[m] - s[m])[:, None] * nn[m]
            if self.bed is not None:
                z = self.bed.lift(z)
            u = p + u - z
            r = rhs[self.free] + self.mu * (z - u)[self.free] - self.Lfx @ pf
            x = self.lu.solve(r); st = np.abs(x - p[self.free]).max(); p[self.free] = x
            if st < tol:
                break
        return p


class Sheet(Muscle):
    """a fascia: no attachments of its own, pulled softly to where its hosts take it"""
    def start(self):
        pass

    def prepare(self, mu):
        n, e = self.n, self.e; w = 1.0 / self.l; self.w = w / np.median(w); self.mu = mu
        L = sparse.coo_matrix((np.r_[self.w, self.w, -self.w, -self.w], (np.r_[e[:, 0], e[:, 1], e[:, 0], e[:, 1]], np.r_[e[:, 0], e[:, 1], e[:, 1], e[:, 0]])), shape=(n, n)).tocsc()
        self.lu = splu((L + mu * sparse.eye(n)).tocsc())

    def hold(self, tg, iters=40, tol=0.05):
        p = tg.copy()
        for _ in range(iters):
            x = self.lu.solve(self.rigid_rhs(p) + self.mu * tg); st = np.abs(x - p).max(); p = x
            if st < tol:
                break
        return p


def REST_M(G):
    return [np.eye(4) for _ in G.pg.names]


FOOT = 3.0                  # mm: a vertex this close to the bone (or within 2 mm of the closest approach) belongs to the attachment
END_D = 0.75                # the distal attachment lies in the last quarter of the muscle's length
END_P = {"serratus_anterior": 0.5, "pectoralis_minor": 0.6, "zan_abdominal_part_of_pectoralis_major_muscle": 0.6}
SCAP_WALL = {"subscapularis": ["scap_costal"], "serratus_anterior": ["scap_costal"], "pectoralis_minor": [], "coracobrachialis": [],
             "rhomboid_major": [], "rhomboid_minor": [], "levator_scapulae": []}
# latissimus dorsi: the slip from the inferior angle of the scapula (Gray; recalled / unverified): keeps the muscle's upper border on the
# angle when the scapula turns upwards, instead of sliding up over the blade
MIDLINE, MIDLINE_MM = ("trapezius", "latissimus_dorsi", "rhomboid_major", "rhomboid_minor"), 6.0      # mm from the median plane (x = 0 on both pages)
COVER = ("latissimus_dorsi", "trapezius")      # sheets that cover the deep back muscles: they glide on their own rest bed (Bed)
EXTRA = {"latissimus_dorsi": ("scapula_%s", 12.0)}
