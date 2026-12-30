#!/usr/bin/env python3
"""Q394: what must lie under the skin, and where it does not -- the census library (Base · Male / Base · Female).

Owner, 2026-11-25: "make sure that all the structures that should be under the skin ARE under the skin".

    python3 scripts/anatomy/q394/under_skin_q394.py --page-dir DIR [--rig RIG.json] [--states rest,sh_abd,...] [--json OUT]

The test (the Q353 outside_count definition, unchanged; this file only makes it complete and fast):
  skin      every `sys: skin` piece of the page except the nail plates; each skin slab's faces are split into its OUTER sheet,
            INNER sheet and walls by Q353 `Geo.sheets` (computed once on the rest geometry; a face keeps its class in a pose).
  outside   a vertex of a structure is OUTSIDE when, against the closest outer-sheet triangle, it lies on the outer side
            (s_out > 0), against the closest inner-sheet triangle it is not deeper than the inner sheet (s_in < 0), and it lies
            over the skin surface, not beyond the border of a real opening (tangential offset from the closest point < TANG_MAX,
            Q353 `covered`).  Q353 only tested vertices within 12 mm of a skin vertex; here every vertex is tested (a structure
            further out than 12 mm would have been missed), with an exact point-triangle distance over the K nearest triangles.
  the set   every structure of the page that is not skin, minus EXCLUDE (what legitimately lies on or passes through the
            surface: rule + one-line reason each).
  poses     STATES: the page's own rig (data/anatomy/pose_rig_base_{m,f}.json), forward kinematics incl. the spine regions as
            viewer/pose/pose.js fk does them, the rig's blend (dual quaternion) -- the numpy port of scripts/anatomy/q384/
            pose_replica_q384.py (checked against the page by verify_pose_q384.py); skin and structures are posed by the same
            rig, then the same test.
Deterministic; reads only.
"""
from __future__ import annotations

import argparse, json, os, pickle, re, sys, time
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
for _p in ("q353", "q340", "q384", "q241"):
    if str(HERE.parent / _p) not in sys.path:
        sys.path.insert(0, str(HERE.parent / _p))
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

TANG_MAX = 2.0       # mm, Q353 `covered`
K_NEAR, K_FAR, FAR_MM = 24, 6, 15.0
DIRKEY = {"viewer_zan_atlas": "base_m", "viewer_base_female": "base_f"}
SKIN_SKIP = re.compile(r"nail_plate")
CLS_VER = "d"   # bump when the sheet labelling changes (cache key)
VIS_VER = "c"   # Q400 visibility labelling version (cache key)
SINGLE = os.environ.get("Q399_SINGLE", "1") != "0"   # Q399 single-sheet completion of the test (0: the Q394 / Q398 test)
Q400 = os.environ.get("Q400_TEST", "1") != "0"        # Q400: visibility-checked sheet labels + winding-number digit test (0: the Q399 test)

# What legitimately lies on / passes through the surface.  (regex on the structure id, reason)
EXCLUDE = [
    (r"(^|_)(eyeball|cornea|sclera|iris|lens|pupil|conjunctiva|bulbar_conj|choroid|retina|vitreous|anterior_chamber|ciliary_body|"
     r"eye_globe|globe|zonular_fibres|zonular|hyaloid|ora_serrata)(_|$)", "eye: its front (cornea / bulbar conjunctiva) is the body surface in the palpebral fissure"),
    (r"(^|_)(tarsal_plate|tarsus|superior_tarsus|inferior_tarsus|palpebral|eyelid|lacrimal_caruncle|caruncle|plica_semilunaris|"
     r"lacrimal_punct)", "eyelid margin / caruncle: the free lid margin and the caruncle are surface"),
    (r"(^|_)(tooth|teeth|incisor|canine|premolar|molar|crown|dental|gingiva|gum)", "teeth crowns and gingiva lie in the open mouth"),
    (r"(^|_)(tongue|lingual_mucosa|oral_mucosa|lip_mucosa|vermilion|palate|uvula|oral_vestibule|oral_cavity|buccal_mucosa)",
     "oral mucosa / tongue: the mouth opening"),
    (r"(^|_)(nasal_vestibule|nostril|naris|nares|nasal_cavity|nasal_mucosa|vibrissae)", "nostrils: the nasal opening"),
    (r"(^|_)(external_acoustic|external_auditory|ear_canal|auditory_canal|tympanic_membrane|auricular_cartilage)",
     "ear canal / auricle cartilage: the ear's skin side and canal open to the surface"),
    (r"(^|_)(glans|prepuce|foreskin|external_urethral|urethral_orifice|navicular_fossa|labia_minora|labium_minus|labium_majus|"
     r"labia_majora|clitoris|clitoral_hood|vestibule_of_vagina|vaginal_vestibule|vaginal_orifice|hymen|vagina\b|vulva|"
     r"anal_canal|anus|anal_verge|rectum_and_anal|perineal_opening|scrotum|penis|penile|corpus_spongiosum|corpora_cavernosa|"
     r"corpus_cavernosum)", "external genitalia / anus / urethral and vaginal orifices: perineal openings and genital surface parts"),
    (r"(^|_)(hair|eyelash|cilia|eyebrow_hair)", "hair (not modelled as structure under skin)"),
    (r"(^|_)nail(_|$)|nail_bed|nail_matrix|lunula|hyponychium|eponychium", "nail apparatus: the nail is surface"),
]
EXCLUDE_RE = [(re.compile(p, re.I), why) for p, why in EXCLUDE]

STATES = {
    "rest": {},
    "sh_abd": {"j": {"shoulder_l": {"abd": 120}, "shoulder_r": {"abd": 120}}},
    "sh_flex": {"j": {"shoulder_l": {"flex": 120}, "shoulder_r": {"flex": 120}}},
    "arm_elbow": {"j": {"shoulder_r": {"abd": 90, "flex": 30}, "elbow_r": {"flex": 120}, "elbow_l": {"flex": 120}}},
    "hipknee": {"j": {"hip_l": {"flex": 90}, "knee_l": {"flex": 90}, "hip_r": {"flex": 90}, "knee_r": {"flex": 90}}},
    "neck_flex_rot": {"r": {"cervical": {"flex": 45, "rot": 40}}},
    "neck_ext_lat": {"r": {"cervical": {"flex": -45, "lat": 30}}},
    "trunk": {"r": {"lumbar": {"flex": 45}, "thoracic": {"flex": 20, "rot": 20}}},
}


def excluded(sid):
    for rx, why in EXCLUDE_RE:
        if rx.search(sid):
            return why
    return None


# ------------------------------------------------------------------ geometry
def closest_on_tris(P, A, B, C):
    """exact closest point of each P[i] on triangle (A[i], B[i], C[i]) (Ericson, Real-Time Collision Detection 5.1.5), vectorised"""
    ab, ac, ap = B - A, C - A, P - A
    d1, d2 = (ab * ap).sum(-1), (ac * ap).sum(-1)
    bp = P - B; d3, d4 = (ab * bp).sum(-1), (ac * bp).sum(-1)
    cp = P - C; d5, d6 = (ab * cp).sum(-1), (ac * cp).sum(-1)
    va = d3 * d6 - d5 * d4; vb = d5 * d2 - d1 * d6; vc = d1 * d4 - d3 * d2
    den = va + vb + vc
    den = np.where(np.abs(den) < 1e-30, 1e-30, den)
    v = vb / den; w = vc / den
    Q = A + ab * v[..., None] + ac * w[..., None]                       # interior
    # edges / vertices (applied from the least to the most specific region, so the right one wins)
    with np.errstate(divide="ignore", invalid="ignore"):
        m = (vc <= 0) & (d1 >= 0) & (d3 <= 0); t = d1 / (d1 - d3); Q = np.where(m[..., None], A + ab * t[..., None], Q)
        m = (vb <= 0) & (d2 >= 0) & (d6 <= 0); t = d2 / (d2 - d6); Q = np.where(m[..., None], A + ac * t[..., None], Q)
        m = (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0); t = (d4 - d3) / ((d4 - d3) + (d5 - d6))
        Q = np.where(m[..., None], B + (C - B) * t[..., None], Q)
    Q = np.where(((d1 <= 0) & (d2 <= 0))[..., None], A, Q)
    Q = np.where(((d3 >= 0) & (d4 <= d3))[..., None], B, Q)
    Q = np.where(((d6 >= 0) & (d5 <= d6))[..., None], C, Q)
    return Q


class Sheet:
    """one merged sheet (outer or inner) of the skin: closest triangle by exact distance over the K nearest triangle centroids"""

    def __init__(self, V, F, own):
        self.V, self.F, self.own = V, F, own
        A, B, C = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
        n = np.cross(B - A, C - A); ln = np.linalg.norm(n, axis=1)
        ok = ln > 1e-12
        self.F, self.own = F[ok], own[ok]
        self.N = n[ok] / ln[ok, None]
        self.A, self.B, self.C = A[ok], B[ok], C[ok]
        self.tree = cKDTree((self.A + self.B + self.C) / 3.0)
        self.vtree = cKDTree(V)

    def query(self, P, chunk=20000):
        """-> signed distance along the closest triangle's normal, closest point, triangle index, unsigned distance"""
        n = len(P)
        s = np.zeros(n); q = np.zeros((n, 3)); ti = np.zeros(n, np.int64); dist = np.zeros(n)
        dv, _ = self.vtree.query(P)
        for lo in range(0, n, chunk):
            hi = min(n, lo + chunk); p = P[lo:hi]
            far = dv[lo:hi] > FAR_MM
            for sel, k in ((~far, K_NEAR), (far, K_FAR)):
                ix = np.where(sel)[0]
                if not len(ix):
                    continue
                _, cand = self.tree.query(p[ix], k=k)
                pp = np.repeat(p[ix][:, None, :], k, 1)
                Qc = closest_on_tris(pp, self.A[cand], self.B[cand], self.C[cand])
                d2 = ((pp - Qc) ** 2).sum(-1)
                j = np.argmin(d2, 1); r = np.arange(len(ix))
                t = cand[r, j]; qq = Qc[r, j]
                ti[lo + ix] = t; q[lo + ix] = qq; dist[lo + ix] = np.sqrt(d2[r, j])
                s[lo + ix] = ((p[ix] - qq) * self.N[t]).sum(1)
        return s, q, ti, dist


RAYS = ((0, 1), (0, -1), (1, 1), (1, -1), (2, 1))   # (axis, direction): +x, -x, +y, -y, +z


def _axis_bins(V, F, axis, cell=4.0):
    """the triangles of (V, F) binned by their projection on the two axes other than `axis` (a cell grid)"""
    u, w = [i for i in range(3) if i != axis]
    A, B, C = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    lo = np.floor(np.minimum(np.minimum(A, B), C)[:, [u, w]] / cell).astype(np.int64)
    hi = np.floor(np.maximum(np.maximum(A, B), C)[:, [u, w]] / cell).astype(np.int64)
    base = lo.min(0); lo -= base; hi -= base
    W = int(hi[:, 1].max()) + 2
    nu, nw = hi[:, 0] - lo[:, 0] + 1, hi[:, 1] - lo[:, 1] + 1
    cnt = nu * nw
    tri = np.repeat(np.arange(len(F)), cnt)
    k = np.arange(cnt.sum()) - np.repeat(np.cumsum(cnt) - cnt, cnt)
    cu = lo[tri, 0] + k // np.repeat(nw, cnt); cw = lo[tri, 1] + k % np.repeat(nw, cnt)
    key = cu * W + cw
    o = np.argsort(key, kind="stable")
    return dict(axis=axis, u=u, w=w, cell=cell, base=base, W=W, key=key[o], tri=tri[o], A=A, B=B, C=C)


def _axis_hits(V, F, P, axis, sign, cell=4.0, bins=None):
    """number of triangles of (V, F) crossed by the ray from each P along +/- the given axis: the triangles are binned by their
    projection on the other two axes (a cell grid), each ray meets only the triangles of its own cell; exact 2-D barycentric test.
    `bins` (from _axis_bins, same V / F / axis / cell) skips the binning."""
    bn = bins if bins is not None else _axis_bins(V, F, axis, cell)
    u, w, base, W, key, tri = bn["u"], bn["w"], bn["base"], bn["W"], bn["key"], bn["tri"]
    A, B, C = bn["A"], bn["B"], bn["C"]
    qc = np.floor(P[:, [u, w]] / bn["cell"]).astype(np.int64) - base
    ok = (qc >= 0).all(1) & (qc[:, 1] < W - 1)
    qk = qc[:, 0] * W + qc[:, 1]
    s0 = np.searchsorted(key, qk, "left"); s1 = np.searchsorted(key, qk, "right")
    n = np.where(ok, s1 - s0, 0)
    out = np.zeros(len(P), np.int64)
    if n.sum() == 0:
        return out
    qi = np.repeat(np.arange(len(P)), n)
    ti = tri[np.repeat(s0, n) + (np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n))]
    p = P[qi]; a, b, c = A[ti], B[ti], C[ti]
    x, y = p[:, u] + 1.4142e-4, p[:, w] + 1.7321e-4      # a fixed sub-micron offset: a ray never runs exactly through a vertex / edge
    d = (b[:, w] - c[:, w]) * (a[:, u] - c[:, u]) + (c[:, u] - b[:, u]) * (a[:, w] - c[:, w])
    with np.errstate(divide="ignore", invalid="ignore"):
        l1 = ((b[:, w] - c[:, w]) * (x - c[:, u]) + (c[:, u] - b[:, u]) * (y - c[:, w])) / d
        l2 = ((c[:, w] - a[:, w]) * (x - c[:, u]) + (a[:, u] - c[:, u]) * (y - c[:, w])) / d
    l3 = 1 - l1 - l2
    inside = (np.abs(d) > 1e-12) & (l1 >= 0) & (l2 >= 0) & (l3 >= 0)
    z = l1 * a[:, axis] + l2 * b[:, axis] + l3 * c[:, axis]
    hit = inside & ((z - p[:, axis]) * sign > 0)
    np.add.at(out, qi[hit], 1)
    return out


def parity_outside(V, F, P, rays=RAYS, chunk=20000, bins=None):
    """independent inside / outside test of points P against the skin's OUTER sheet (V, F): a ray to infinity crosses the outer
    sheet an odd number of times from inside the body, an even number from outside (a fold -- the arm beside the chest, two toes
    -- adds two crossings). It needs only that ONE of a slab's two sheets is labelled outer, so it holds where the outer / inner
    labels of a patch are swapped. Seams leak a ray now and then: majority of five axis rays. -> bool (True = outside)"""
    votes = np.zeros(len(P), int)
    for lo in range(0, len(P), chunk):
        p = P[lo:lo + chunk]
        for ax, sg in rays:
            votes[lo:lo + chunk] += (_axis_hits(V, F, p, ax, sg, bins=None if bins is None else bins[ax]) % 2 == 0)
    return votes >= 3


class Skin:
    """cls codes per face: +1 outer sheet, -1 inner sheet, 0 wall (Q353 / Q394); Q399 adds +2 = a single-sheet face that faces OUT
    of the body (a wall by Q353's slab test -- no partner sheet 0.8..6 mm behind it: thin skin, a skin hole's single surface, or a
    slab whose label the 6 mm window lost -- but facing outward, see `single_sheet`), -2 = such a face facing IN (inner side of a thin pair), +3 = the only sheet there, wound inward. +2 faces join the
    outer sheet (distance and parity) and, flipped, the inner sheet (thickness 0 where no inner sheet exists); -2 faces join the
    inner sheet; +3 faces join the outer sheet flipped and the inner sheet as they are."""

    def __init__(self, ids, pos, F, cls, seen=None):
        Vo, Fo, Oo, Fi, Oi, off = [], [], [], [], [], 0
        for i, k in enumerate(ids):
            v, f, c = pos[k], F[k], cls[k]
            Vo.append(v)
            fo = np.vstack([f[(c == 1) | (c == 2)], f[c == 3][:, [0, 2, 1]]])
            fi = np.vstack([f[(c == -1) | (c == -2) | (c == 3)], f[(c == 2) | (c == -3)][:, [0, 2, 1]]])
            Fo.append(fo + off); Oo.append(np.full(len(fo), i)); Fi.append(fi + off); Oi.append(np.full(len(fi), i))
            off += len(v)
        V = np.vstack(Vo)
        self.ids = list(ids)
        # single-sheet pieces (the auricle's surfaces, ~no sheet faces): not in the distance test (no outer / inner side), but they
        # close the outer surface for the parity test -- without them the ear is a hole and the tissue under the concha reads outside
        Fp, off = [np.vstack(Fo)], 0
        for k in ids:
            c = cls[k]
            if (np.abs(c) == 1).mean() < 0.2 and not (c >= 2).any():
                Fp.append(F[k][np.abs(c) != 1] + off)
            off += len(pos[k])
        self.parity_F = np.vstack(Fp)
        # Q400 winding surface: the outer sheet (oriented outward) + the faces of the single-sheet pieces (auricle) that are seen
        # from outside, oriented by the side they are seen from (their unseen faces are left out: no orientation is known)
        Fw, off = [Fp[0]], 0
        for k in ids:
            c = cls[k]
            if (np.abs(c) == 1).mean() < 0.2 and not (c >= 2).any() and seen is not None and k in seen:
                sn = seen[k]; f = F[k]
                Fw.append(np.vstack([f[(np.abs(c) != 1) & (sn > 0)], f[(np.abs(c) != 1) & (sn < 0)][:, [0, 2, 1]]]) + off)
            off += len(pos[k])
        self.wind_F = np.vstack(Fw)
        self.outer = Sheet(V, np.vstack(Fo), np.concatenate(Oo))
        self.inner = Sheet(V, np.vstack(Fi), np.concatenate(Oi))

    def test(self, P):
        """-> (outside mask, s_out, s_in, owner skin index of the closest outer triangle, tangential offset, closest outer point)"""
        so, q, t, _ = self.outer.query(P)
        si, _, _, _ = self.inner.query(P)
        tang = np.linalg.norm((P - q) - so[:, None] * self.outer.N[t], axis=1)
        # Q400: the "not deeper than the closest inner-sheet triangle" clause (si < 0) is dropped -- that triangle often belongs to
        # another part of the skin (the far side of a digit / the auricle, the arm against the flank), and the clause hid 7 % of
        # points pushed 0.5 mm outside a visible outer face (measured, Base·F; sensitivity 91.9 -> 96.9 %); the ray-parity
        # confirmation (census) is what keeps points under the skin out
        out = (so > 0) & (tang < TANG_MAX) & ((si < 0) | Q400)
        return out, so, si, self.outer.own[t], tang, q

    def confirm(self, P):
        if not hasattr(self, "_bins"):
            self._bins = {ax: _axis_bins(self.outer.V, self.parity_F, ax) for ax in {r[0] for r in RAYS}}
        ok = parity_outside(self.outer.V, self.parity_F, P, bins=self._bins)
        if Q400 and ok.any():
            # Q400: and the winding number about the same surface is < 0.5 (1 under the skin, 0 outside). Five axis rays can leak
            # together (a midline point runs along the seam of the left / right pieces; a cavity); the winding number changes
            # smoothly near a hole instead. Measured on points 0.5 mm off faces seen from outside (Base·F): parity alone reads
            # 98.6 % outside / 2.8 % of points under the skin; winding alone 99.5 % / 4.6 %; both, with the closest-triangle
            # clauses, 96-97 % / < 1 %.
            m = np.where(ok)[0]
            V, F = self.outer.V, self.wind_F
            ok[m] = winding(P[m], V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]) < 0.5
        return ok


# ------------------------------------------------------------------ page + rig
def sheet_vote(v, f, cls, g, agree=0.8):
    """Q353 `Geo.sheets` decides outer / inner per face from the direction away from the nearest bone vertices, smoothed over
    three rings of neighbours. Where a bone of ANOTHER segment is nearer than the body wall's own (the arm's humerus beside the
    lateral thoracic skin, measured on Base·F: a 1020-face patch of the inner sheet labelled outer, with the outer sheet above
    it labelled inner) that is the wrong way round. Q394 keeps Q353's per-face vote and its sheet / wall split, but decides the
    vote once per connected sheet patch (neighbouring sheet faces whose normals agree within acos(agree)), area-weighted, so a
    local error is outvoted by its own sheet. The new labels are kept for the piece only when they are more consistent with the
    slab than Q353's: across a slab the two sheets alternate, so a sheet face's PARTNER (the face its inward ray hits 0.8..6 mm
    behind it, Q353's own sheet test) must carry the other label. -> (cls, faces changed, partner agreement before, after)"""
    import trimesh
    from scipy import sparse
    from scipy.sparse.csgraph import connected_components
    t = trimesh.Trimesh(v, f, process=False)
    fn, c, ar, adj = t.face_normals, t.triangles_center, t.area_faces, t.face_adjacency
    _, idx = g.itree.query(c, k=24)
    u = c - g.interior[idx].mean(1)
    u /= np.linalg.norm(u, axis=1, keepdims=True) + 1e-12
    dot = (fn * u).sum(1)
    sh = cls != 0
    a_, b_ = adj[:, 0], adj[:, 1]
    e = sh[a_] & sh[b_] & ((fn[a_] * fn[b_]).sum(1) > agree)
    G = sparse.coo_matrix((np.ones(int(e.sum())), (a_[e], b_[e])), shape=(len(f), len(f)))
    _, lab = connected_components(G, directed=False)
    vote = np.bincount(lab, weights=np.where(sh, ar * dot, 0.0), minlength=lab.max() + 1)
    new = np.where(sh, np.where(vote[lab] > 0, 1, -1), 0)
    # partner of each sheet face (first hit of the inward ray, 0.8..6 mm)
    loc, ri, ti = trimesh.ray.ray_triangle.RayMeshIntersector(t).intersects_location(c - fn * 0.02, -fn, multiple_hits=False)
    dd = np.linalg.norm(loc - (c[ri] - fn[ri] * 0.02), axis=1)
    ok = (dd > 0.8) & (dd < 6.0) & sh[ri] & sh[ti]
    ri, ti, w = ri[ok], ti[ok], ar[ri[ok]]

    def agreement(cl):
        return float((w * (cl[ri] == -cl[ti])).sum() / max(w.sum(), 1e-12))
    a0, a1 = agreement(cls), agreement(new)
    if a1 <= a0:
        return cls, 0, a0, a0
    return new, int((new != cls).sum()), a0, a1


EAR_RE = re.compile(r"auric|helix|tragus|concha|scapha|lobule|triangular_fossa|antihelica|antihelix|eminentia|intertragic|notch_of_auricle")
# the skin round the palpebral fissure: its lid-margin / fornix faces face the (excluded) eyeball through an opening, and the
# parity check cannot tell their side (measured: medial rectus "5.5 mm outside" a completed face) -- kept as Q394 had it
NO_SINGLE_RE = re.compile(r"orbital_region|palpebral|eyelid|canth")
SINGLE_COS, SINGLE_VOTE = 0.3, 0.3


def single_sheet(v, f, cls, g):
    """Q399: Q353's slab test labels a face a wall (0) when no partner sheet lies 0.8..6 mm behind it. Measured (Base pages): whole
    skin areas are such single sheets or thin pairs -- Base·F dorsal toe skin R 88 % of its area, perionyx of the toes 61-67 %, the
    mental region 25-33 %, and faces a skin offset moved out of the window -- so the outside test had no skin there (a vertex under
    it was tested against a farther piece, e.g. the cheek, and read up to 6 mm "outside"). Rule: wall faces are grouped into
    patches (neighbours whose normals agree, cos > 0.5); the patch's area-weighted vote of Q353's direction (face normal against
    the direction away from the nearest bone vertices) gives its side; a face of a patch voting out (> SINGLE_VOTE) that itself faces
    out (> SINGLE_COS) is +2, the mirror -2. Rim walls of a slab (at openings / borders) face along the surface (|cos| small) and
    stay 0. The auricle pieces (single sheets by construction) keep Q394's treatment (parity only)."""
    import trimesh
    from scipy import sparse
    from scipy.sparse.csgraph import connected_components
    w = cls == 0
    if not w.any():
        return cls
    t = trimesh.Trimesh(v, f, process=False)
    fn, c, ar, adj = t.face_normals, t.triangles_center, t.area_faces, t.face_adjacency
    _, idx = g.itree.query(c, k=24)
    u = c - g.interior[idx].mean(1)
    u /= np.linalg.norm(u, axis=1, keepdims=True) + 1e-12
    dot = (fn * u).sum(1)
    a_, b_ = adj[:, 0], adj[:, 1]
    e = w[a_] & w[b_] & ((fn[a_] * fn[b_]).sum(1) > 0.5)
    G = sparse.coo_matrix((np.ones(int(e.sum())), (a_[e], b_[e])), shape=(len(f), len(f)))
    _, lab = connected_components(G, directed=False)
    num = np.bincount(lab, weights=np.where(w, ar * dot, 0.0), minlength=lab.max() + 1)
    den = np.bincount(lab, weights=np.where(w, ar, 0.0), minlength=lab.max() + 1)
    vote = num / np.maximum(den, 1e-12)
    out = cls.copy()
    out[w & (vote[lab] > SINGLE_VOTE) & (dot > SINGLE_COS)] = 2
    fin = w & (vote[lab] < -SINGLE_VOTE) & (dot < -SINGLE_COS)
    # a face that faces IN: the inner side of a thin pair when the slab's other sheet lies right outside it (along -normal, < 6 mm),
    # else the only sheet there with its winding reversed (measured: Base·M dorsal toe skin R, 219 of 233 faces) -> +3
    hb = np.full(len(f), np.inf)
    ix = np.where(fin)[0]
    if len(ix):
        loc, ri, _ = trimesh.ray.ray_triangle.RayMeshIntersector(t).intersects_location(c[ix] - fn[ix] * 0.02, -fn[ix], multiple_hits=False)
        hb[ix[ri]] = np.linalg.norm(loc - (c[ix[ri]] - fn[ix[ri]] * 0.02), axis=1)
    out[fin & (hb < 6.0)] = -2
    out[fin & ~(hb < 6.0)] = 3
    return out


def confirm_single(ids, V, F, cls, h=0.4):
    """Q399: a +2 face (single outer sheet) is kept only where the ray-parity test against the completed outer surface (outer
    sheets + the +2 candidates + the auricle pieces) agrees which side is out: 0.4 mm along its normal is outside, 0.4 mm against it
    inside. Inside a cavity (orbit, mouth, nose) the nearest-bone direction of `single_sheet` can point the wrong way and both
    sides read alike: such faces go back to walls (0)."""
    sk = Skin(ids, V, F, cls)
    C, N, where = [], [], []
    for k in ids:
        m = np.where(cls[k] >= 2)[0]
        if not len(m):
            continue
        v, f = V[k], F[k][m]
        f = np.where((cls[k][m] == 3)[:, None], f[:, [0, 2, 1]], f)
        a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
        n = np.cross(b - a, c - a); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        C.append((a + b + c) / 3); N.append(n); where.append((k, m))
    if not C:
        return cls
    C = np.vstack(C); N = np.vstack(N)
    po = sk.confirm(C + h * N); ne = sk.confirm(C - h * N)
    good = po & ~ne
    out = {k: c.copy() for k, c in cls.items()}
    o = 0
    for k, m in where:
        g = good[o:o + len(m)]; o += len(m)
        out[k][m[~g]] = 0
    return out


# ------------------------------------------------------------------ Q400: sheet labels checked by visibility from outside
VIS_DIRS, VIS_MIN, VIS_COS, VIS_EPS, VIS_PARTNER = 96, 6, 0.25, 0.05, 6.0


def _fib_dirs(n):
    i = np.arange(n) + 0.5
    ph = np.arccos(1 - 2 * i / n); th = np.pi * (1 + 5 ** 0.5) * i
    return np.stack([np.cos(th) * np.sin(ph), np.sin(th) * np.sin(ph), np.cos(ph)], 1)


def _frame(d):
    """rotation whose third row is d (so (X @ R.T)[:, 2] is the coordinate along d)"""
    return _rot_to(d)


def visibility(Vall, Fall, C, N, eps=VIS_EPS, dirs=VIS_DIRS):
    """for each oriented point (C, N): the number of directions d (of `dirs`, d . N > VIS_COS) along which the ray from C + eps N
    leaves the occluder mesh (Vall, Fall) without crossing any triangle -- seen from infinity. -> int array"""
    D = _fib_dirs(dirs)
    seen = np.zeros(len(C), np.int32)
    P = C + eps * N
    for d in D:
        m = np.where(N @ d > VIS_COS)[0]
        if not len(m):
            continue
        R = _frame(d)
        Vr = Vall @ R.T
        bn = _axis_bins(Vr, Fall, 2, cell=3.0)
        Pm = P[m] @ R.T
        for lo in range(0, len(m), 20000):
            h = _axis_hits(Vr, Fall, Pm[lo:lo + 20000], 2, 1, cell=3.0, bins=bn)
            seen[m[lo:lo + 20000]] += (h == 0)
    return seen


def _first_hit(tm, O, Dv, dmax, k=48, chunk=20000):
    """first hit of rays (O, Dv unit) on the triangle soup tm = (A, B, C, centroid tree) within dmax mm: Moeller-Trumbore against the
    k triangles whose centroids are nearest the ray's midpoint -> (hit triangle index or -1, distance)"""
    A, B, C, tree = tm
    face = np.full(len(O), -1); dist = np.full(len(O), np.inf)
    for lo in range(0, len(O), chunk):
        o, d = O[lo:lo + chunk], Dv[lo:lo + chunk]
        _, cand = tree.query(o + 0.5 * dmax * d, k=k)
        a, e1, e2 = A[cand], B[cand] - A[cand], C[cand] - A[cand]
        dd = np.repeat(d[:, None, :], k, 1)
        pv = np.cross(dd, e2); det = (e1 * pv).sum(2)
        ok = np.abs(det) > 1e-12
        inv = 1.0 / np.where(ok, det, 1.0)
        tv = o[:, None, :] - a
        u = (tv * pv).sum(2) * inv
        qv = np.cross(tv, e1)
        v = (dd * qv).sum(2) * inv
        t = (e2 * qv).sum(2) * inv
        hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-6) & (t < dmax)
        t = np.where(hit, t, np.inf)
        j = np.argmin(t, 1); r = np.arange(len(o))
        h = np.isfinite(t[r, j])
        face[lo:lo + chunk] = np.where(h, cand[r, j], -1); dist[lo:lo + chunk] = t[r, j]
    return face, dist


def visible_labels(ids, V, F, cls, occ_V, occ_F, skip=None):
    """Q400. Q353 / Q394 / Q399 decide a skin face's side (outer / inner sheet) from the direction away from the nearest BONE
    vertices. Measured on Base·F: both philtrum pieces (56 faces each) carry the two labels swapped -- the nearest "bone" vertices
    there are the alar cartilages and the incisors, in front of / below the lip -- so the maxilla 10 mm BEHIND the lip skin read
    "8.4 mm outside" (and the orbicularis oris 3.6-3.8 mm). A label-free check: a face side that is seen from infinity (a ray leaves
    it and crosses no skin and no surface structure -- eye, teeth, tongue, mucosa, nails, external genitalia: the occluders -- in at
    least VIS_MIN of VIS_DIRS directions) while the other side is seen from none IS the outer surface. Rules (rest geometry):
      seen on its normal side only  -> outer sheet: +1 if it was a sheet face or a slab face lies < 6 mm behind it, else +2
      seen on its back side only    -> the only sheet there, wound inward: +3
      not seen, labelled outer, and a ray along its normal (or against it) meets within 6 mm the BACK of a seen outer face
      facing the same way           -> it lies under the outer sheet: inner sheet, -3 (wound outward) or -1
      anything else                 -> unchanged (folds, webs, cavities: no evidence).
    Pieces matching `skip` (the auricle and the lids, as in Q399) are not relabelled. -> (cls, report)"""
    import trimesh
    out = {k: c.copy() for k, c in cls.items()}
    Cs, Ns, sl, o = [], [], {}, 0
    for k in ids:
        v, f = V[k], F[k]
        a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
        n = np.cross(b - a, c - a); ln = np.linalg.norm(n, axis=1, keepdims=True)
        Cs.append((a + b + c) / 3); Ns.append(n / np.maximum(ln, 1e-12)); sl[k] = slice(o, o + len(f)); o += len(f)
    C = np.vstack(Cs); N = np.vstack(Ns)
    vp = visibility(occ_V, occ_F, C, N); vm = visibility(occ_V, occ_F, C, -N)
    seen_p = (vp >= VIS_MIN) & (vm == 0); seen_m = (vm >= VIS_MIN) & (vp == 0)
    rep = dict(faces=int(len(C)), seen_normal_side=int(seen_p.sum()), seen_back_side=int(seen_m.sum()), changed={})
    rep["_seen"] = {k: (seen_p[sl[k]].astype(np.int8) - seen_m[sl[k]].astype(np.int8)) for k in ids}
    # all skin as one mesh for the cover test
    offs = np.r_[0, np.cumsum([len(V[k]) for k in ids])]
    Vs = np.vstack([V[k] for k in ids]); Fs = np.vstack([F[k] + offs[i] for i, k in enumerate(ids)])
    tm = (Vs[Fs[:, 0]], Vs[Fs[:, 1]], Vs[Fs[:, 2]], cKDTree(C))
    lab = np.concatenate([out[k] for k in ids])
    new = lab.copy()
    # seen faces
    back_f, back_d = _first_hit(tm, C[seen_p] - 0.02 * N[seen_p], -N[seen_p], VIS_PARTNER)
    ip = np.where(seen_p)[0]
    has_partner = back_f >= 0
    new[ip] = np.where((lab[ip] == 1) | (lab[ip] == -1) | has_partner, 1, 2)
    new[seen_m] = 3
    # unseen faces labelled outer that lie UNDER the outer sheet: a ray along +n or -n meets, within 6 mm, the back of a seen outer
    # face that faces the same way (cos > 0.5; a grazing hit is a slab wall: unchanged)
    lo = np.where(~seen_p & ~seen_m & (lab >= 1))[0]
    outn_all = np.where(seen_m[:, None], -N, N)
    seen = seen_p | seen_m
    for sgn, code in ((1.0, -3), (-1.0, -1)):
        if not len(lo):
            break
        hf, hd = _first_hit(tm, C[lo] + 0.02 * sgn * N[lo], sgn * N[lo], VIS_PARTNER)
        ok = hf >= 0
        cov = np.zeros(len(lo), bool)
        h = hf[ok]
        cov[ok] = seen[h] & (((sgn * N[lo])[ok] * outn_all[h]).sum(1) > 0.5)
        new[lo[cov]] = code
        lo = lo[~cov]
    rep["demoted_under_outer"] = int(((new == -3) | ((new == -1) & (lab >= 1))).sum())
    for k in ids:
        if skip is not None and skip(k):
            continue
        nk = new[sl[k]]
        ch = int((nk != out[k]).sum())
        if ch:
            rep["changed"][k] = dict(faces=int(len(nk)), changed=ch,
                                     before=np.bincount(out[k] + 3, minlength=7).tolist(), after=np.bincount(nk + 3, minlength=7).tolist())
            out[k] = nk
    return out, rep


class Page:
    def __init__(self, d, rig_path=None, cache_dir=None):
        import conform_skin_q353 as Q
        self.d = Path(d).resolve()
        self.key = DIRKEY[self.d.name]
        self.g = Q.Geo(self.d)
        self.ids = list(self.g.M)
        self.idx = {k: i for i, k in enumerate(self.ids)}
        self.F = self.g.F
        self.V = {k: self.g.cur[k] for k in self.ids}
        self.sys = self.g.sys
        self.name = {k: self.g.M[k].get("name", k) for k in self.ids}
        self.skin_ids = [k for k in self.ids if self.sys[k] == "skin" and not SKIN_SKIP.search(k)]
        self.rig_path = Path(rig_path) if rig_path else REPO / f"data/anatomy/pose_rig_{self.key}.json"
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self._cls = None
        self._W = None

    def cls(self):
        if self._cls is None:
            cf = None
            if self.cache_dir:
                import hashlib
                h = hashlib.sha1(b"".join(np.ascontiguousarray(self.V[k]).tobytes() + self.F[k].tobytes() for k in self.skin_ids)).hexdigest()[:16]
                cf = self.cache_dir / (f"sheets400{CLS_VER}{VIS_VER}_{self.d.name}_{h}.pkl" if Q400 else f"sheets399{CLS_VER}_{self.d.name}_{h}.pkl")
                if cf.exists():
                    self._cls = pickle.load(open(cf, "rb"))
                    if isinstance(self._cls, tuple):
                        self._cls, self.vis_report = self._cls
                    return self._cls
            self._cls = {k: sheet_vote(self.V[k], self.F[k], self.g.sheets(k)[0], self.g)[0] for k in self.skin_ids}
            if SINGLE:
                for k in self.skin_ids:
                    if not EAR_RE.search(k) and not NO_SINGLE_RE.search(k):
                        self._cls[k] = single_sheet(self.V[k], self.F[k], self._cls[k], self.g)
                self._cls = confirm_single(self.skin_ids, self.V, self.F, self._cls)
            if Q400:
                self._cls, self.vis_report = visible_labels(self.skin_ids, self.V, self.F, self._cls, *self.occluders(),
                                                            skip=lambda k: bool(EAR_RE.search(k) or NO_SINGLE_RE.search(k)))
            if cf:
                cf.parent.mkdir(parents=True, exist_ok=True)
                pickle.dump((self._cls, self.vis_report) if Q400 else self._cls, open(cf, "wb"))
        return self._cls

    def seen(self):
        """Q400: per skin piece, per face: +1 seen from outside on its normal side, -1 on its back side, 0 not seen (None: Q399 test)"""
        self.cls()
        return getattr(self, "vis_report", {}).get("_seen") if Q400 else None

    def occluders(self):
        """Q400 visibility: every skin piece (nail plates included) and every EXCLUDED structure (what fills the openings: eye,
        teeth, tongue, mucosa, external genitalia) as one triangle soup"""
        ks = [k for k in self.ids if self.sys[k] == "skin" or excluded(k)]
        offs = np.r_[0, np.cumsum([len(self.V[k]) for k in ks])]
        return np.vstack([self.V[k] for k in ks]), np.vstack([self.F[k] + offs[i] for i, k in enumerate(ks)])

    def tested(self):
        """the set that must be under the skin, and the excluded structures with their reason"""
        inc, exc = [], {}
        for k in self.ids:
            if self.sys[k] == "skin":
                continue
            why = excluded(k)
            if why:
                exc[k] = why
            else:
                inc.append(k)
        return inc, exc

    # ---- rig
    def rig(self):
        if self._W is None:
            import pose_replica_q384 as PR
            rig, blob = PR.load_rig(self.rig_path)
            if rig["count"] != len(self.ids) or rig["nv"] != [len(self.V[k]) for k in self.ids]:
                raise SystemExit("pose rig out of step with the page (%s)" % self.rig_path)
            S = [dict(idx=i, id=k, v=self.V[k]) for i, k in enumerate(self.ids)]
            self._W = (rig, PR.decode_all(rig, blob, S), PR.blend_of(rig))
        return self._W

    def posed(self, state, ids=None):
        """{id: vertices} in a STATES entry (rest: the page's own vertices)"""
        st = STATES[state] if isinstance(state, str) else state
        if not st:
            return {k: self.V[k] for k in (ids or self.ids)}
        import pose_replica_q384 as PR
        rig, W, blend = self.rig()
        M = fk(rig, st)
        out = {}
        for k in (ids or self.ids):
            o = W[self.idx[k]]; v = self.V[k]
            out[k] = v @ M[o[1]][:3, :3].T + M[o[1]][:3, 3] if o[0] == "rigid" else blend(PR.cor_apply(M, self.idx[k], v), o[1], o[2], M)
        return out


def fk(rig, st):
    """viewer/pose/pose.js fk: joints (q0 unless given) and the spine regions (regional angle x the level's weight)"""
    import pose_replica_q384 as PR
    pose = st.get("j", {})
    reg = st.get("r", {})
    segs = rig["segs"]; byseg = {j["seg"]: j for j in rig["joints"]}; jid = {j["id"]: j for j in rig["joints"]}
    lev = {L["seg"]: (r, k) for r in rig["regions"] for k, L in enumerate(r["levels"])}

    def qof(j):
        return [pose.get(j["id"], {}).get(d["k"], d["q0"]) for d in j["dof"]]
    hel = {h["seg"]: h for h in rig.get("helpers") or []}
    M = [np.eye(4) for _ in segs]
    for i in range(len(segs)):
        par = segs[i][1]
        if par < 0:
            continue
        if i in hel:      # Q402 helper segment (pose.js fk)
            M[i] = PR.helper_M(rig, hel[i], jid, qof, M, par)
            continue
        if i in lev:
            r, k = lev[i]; c = np.array(r["levels"][k]["c"]); dR = np.eye(3)
            th = reg.get(r["id"], {})
            for d in r["dof"]:
                dR = dR @ PR.rot(d["a"], th.get(d["k"], 0.0) * d["w"][k])
        elif i in byseg:
            j = byseg[i]; c = np.array(j["c"])
            if j.get("driven"):
                d0 = j["dof"][0]; src = jid[d0["drv"]["src"]]; sq = qof(src)
                ang = d0["drv"]["k"] * ((PR.elevation(src, sq) - PR.elevation(src, [x["q0"] for x in src["dof"]])) if src.get("down")
                                         else (sq[0] - src["dof"][0]["q0"]))
                dR = PR.rot(d0["a"], ang)
            else:
                dR = PR.jointR(j, qof(j)) @ PR.jointR(j, [x["q0"] for x in j["dof"]]).T
            if j["ref"] >= 0:
                R = M[j["ref"]][:3, :3] @ dR; pos = M[par][:3, :3] @ c + M[par][:3, 3]
                m = np.eye(4); m[:3, :3] = R; m[:3, 3] = pos - R @ c; M[i] = m
                continue
        else:
            M[i] = M[par].copy()
            continue
        A = np.eye(4); A[:3, :3] = dR; A[:3, 3] = c - dR @ c
        if i in byseg and i not in lev and not byseg[i].get("driven"):
            Gk = PR.kin_G(byseg[i], qof(byseg[i]))      # Q514: knee roll-back / tibial rotation (pose.js kinG)
            if Gk is not None:
                A = A @ Gk
        M[i] = M[par] @ A
    return PR.with_cor(rig, M, qof)      # Q403: + the pose's corrective offsets (rigs without correctives: none)



# ------------------------------------------------------------------ Q399: per-digit test
PHAL_RE = re.compile(r"^zan_(proximal|middle|distal)_phalanx_of_(first|second|third|fourth|fifth)_finger_of_(hand|foot)_([lr])$")
DIGITS = os.environ.get("Q399_DIGITS", "1") != "0"
DIG_R, TUBE_R, T0_FRAC, TUBE_BACK = 14.0, 16.0, 0.4, 6.0
DIG_NAILS = False   # the nail plates lie under the digit skin's outer sheet here (measured: 116 of 206 doubled faces on a finger)
DIG_VOTES = 7   # of 8: a hole in the tube (the web, a missing face) can only make a vertex read outside, so outside needs 7 rays


def _rot_to(a):
    """orthonormal frame (rows e1, e2, a)"""
    a = a / np.linalg.norm(a)
    h = np.array([1.0, 0, 0]) if abs(a[0]) < 0.9 else np.array([0, 1.0, 0])
    e1 = np.cross(a, h); e1 /= np.linalg.norm(e1); e2 = np.cross(a, e1)
    return np.stack([e1, e2, a])


class Digits:
    """Q399 per-digit test. The toes (and fingers) touch, so the whole-body tests are ambiguous between neighbouring digits: the
    closest outer / inner sheet, and the five axis rays, can belong to the next digit (a toe's side skin seen from its neighbour),
    and rays leak through the web gap. Here a vertex that lies in a digit -- the nearest digit axis (segment through the digit's
    phalanges) is within DIG_R mm and it is distal of T0_FRAC of that digit's proximal phalanx (beyond the web) -- is tested against
    THAT digit's skin only: the outward-facing skin faces (outer sheet / single outer sheet, +1 / +2 / +3, and the nail plate's
    outward faces) whose nearest digit axis is the same, within TUBE_R mm, from TUBE_BACK mm proximal of the gate on. Inside / outside by
    ray parity with eight rays PERPENDICULAR to the digit's axis (a digit is a tube; a ray along it would run out through the
    tube's open base), majority; depth = distance to that digit's skin. Nothing else is changed."""

    def __init__(self, page, pos, cls):
        self.ok = False
        keys = {}
        for k in page.ids:
            m = PHAL_RE.match(k)
            if m and k in pos:
                keys.setdefault((m.group(3), m.group(4), m.group(2)), {})[m.group(1)] = pos[k]
        if not keys:
            return
        self.keys = sorted(keys)
        P, L = [], []
        self.frame, self.t0 = [], []
        for i, dk in enumerate(self.keys):
            ph = keys[dk]
            allv = np.vstack(list(ph.values()))
            a = ph["distal"].mean(0) - ph["proximal"].mean(0)
            R = _rot_to(a)
            tp = ph["proximal"] @ R[2]
            self.frame.append(R); self.t0.append(tp.min() + T0_FRAC * (tp.max() - tp.min()))
            P.append(allv); L.append(np.full(len(allv), i))
        self.P = np.vstack(P); self.L = np.concatenate(L)
        # each digit's axis segment (through its phalanges' centroid, along R[2], over their extent)
        self.ax = []
        for i in range(len(self.keys)):
            Pi = self.P[self.L == i]; R = self.frame[i]; t = Pi @ R[2]
            self.ax.append((Pi.mean(0), R[2], t.min(), t.max()))
        # Q400: the boundary between two digits is where the distances to their BONE SURFACES are equal (distance to the axis
        # minus the digit's median phalanx radius), not midway between the axes -- the hallux (radius ~6 mm) lies beside the
        # second toe (~3.5 mm): midway between the axes the hallux's whole lateral skin fell to the second toe
        self.rb = np.zeros(len(self.keys))
        if Q400:
            for i, (c0, a_, t0_, t1_) in enumerate(self.ax):
                Pi = self.P[self.L == i]; tt = np.clip((Pi - c0) @ a_, t0_ - c0 @ a_, t1_ - c0 @ a_)
                self.rb[i] = np.median(np.linalg.norm(Pi - (c0 + tt[:, None] * a_), axis=1))
        # outward-facing skin faces per digit
        Vs, Fs, off, src = [], [], 0, []
        for k in page.skin_ids:
            c = cls[k]; f = np.vstack([page.F[k][(c == 1) | (c == 2)], page.F[k][c == 3][:, [0, 2, 1]]])
            src += [(k, int(x)) for x in np.r_[c[(c == 1) | (c == 2)], c[c == 3]]]
            Vs.append(pos[k]); Fs.append(f + off); off += len(pos[k])
        nails = [k for k in page.ids if DIG_NAILS and SKIN_SKIP.search(k) and page.sys.get(k) == "skin" and k in pos]
        for k in nails:
            Vs.append(pos[k]); Fs.append(page.F[k] + off); off += len(pos[k]); src += [(k, 9)] * len(page.F[k])
        V = np.vstack(Vs); F = np.vstack(Fs)
        nail = np.zeros(len(F), bool); nail[len(F) - sum(len(page.F[k]) for k in nails):] = True
        A, B, C = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
        cen = (A + B + C) / 3; n = np.cross(B - A, C - A); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        lab = self.assign(cen, TUBE_R)
        self.V, self.tubes, self.tube_src = V, {}, {}
        for i in range(len(self.keys)):
            R = self.frame[i]
            m = np.where(lab == i)[0]
            if not len(m):
                continue
            t = cen[m] @ R[2]
            m = m[t >= self.t0[i] - TUBE_BACK]
            # radial direction from the digit's axis (through the phalanges' centroid line)
            ax0 = self.ax[i][0]
            r = cen[m] - ax0; r -= np.outer(r @ R[2], R[2]); r /= np.linalg.norm(r, axis=1, keepdims=True) + 1e-12
            rad = (n[m] * r).sum(1)
            keep = np.where(nail[m], rad > 0.3, rad > -0.3)
            m = m[keep]
            if len(m):
                u, inv = np.unique(F[m], return_inverse=True)
                Vt, Ftc = V[u], inv.reshape(-1, 3)
                rots = []
                for ang in (0.0, np.pi / 4):
                    c_, s_ = np.cos(ang), np.sin(ang)
                    Rz = np.array([[c_, s_, 0], [-s_, c_, 0], [0, 0, 1.0]]) @ R
                    Vr = Vt @ Rz.T
                    rots.append((Rz, Vr, {ax: _axis_bins(Vr, Ftc, ax, cell=2.0) for ax in (0, 1)}))
                self.tubes[i] = (Ftc, Sheet(Vt, Ftc, np.zeros(len(m), np.int64)), rots)
                self.tube_src[i] = [src[x] for x in m]
        self.ok = bool(self.tubes)

    def assign(self, X, rmax):
        """the digit whose axis segment is nearest (within rmax mm) -- between two touching digits the boundary is the plane
        midway between their axes, not the nearer bone surface; -1 = none"""
        D = np.full((len(X), len(self.ax)), np.inf)
        for i, (c0, a, t0, t1) in enumerate(self.ax):
            t = np.clip((X - c0) @ a, t0 - c0 @ a, t1 - c0 @ a)
            D[:, i] = np.linalg.norm(X - (c0 + t[:, None] * a), axis=1)
        j = np.argmin(D - self.rb[None, :], 1); dm = D[np.arange(len(X)), j]
        return np.where(dm < rmax, j, -1)

    def test(self, X):
        """-> (in_digit mask, outside mask, depth mm)"""
        n = len(X)
        ind = np.zeros(n, bool); out = np.zeros(n, bool); dep = np.zeros(n)
        if not self.ok or not n:
            return ind, out, dep
        lab = self.assign(X, DIG_R)
        for i, (Ft, sh, rots) in self.tubes.items():
            m = np.where(lab == i)[0]
            if not len(m):
                continue
            R = self.frame[i]
            m = m[X[m] @ R[2] >= self.t0[i]]
            if not len(m):
                continue
            votes = np.zeros(len(m), int)
            for Rz, Vr, bns in rots:
                Pr = X[m] @ Rz.T
                for ax, sg in ((0, 1), (0, -1), (1, 1), (1, -1)):
                    votes += (_axis_hits(Vr, Ft, Pr, ax, sg, cell=2.0, bins=bns[ax]) % 2 == 0)
            o = votes >= DIG_VOTES
            ind[m] = True
            if o.any():
                _, _, _, dist = sh.query(X[m[o]])
                out[m[o]] = True; dep[m[o]] = dist
        return ind, out, dep

# ------------------------------------------------------------------ Q400: per-digit test by winding number
W_BACK, W_NEIGH, W_RAD, W_VOTES = 12.0, 2, 0.3, 4
ENV_DT, ENV_NA, W_ENV_TOL = 2.0, 24, 1.0


def winding(X, A, B, C, chunk=None):
    """generalised winding number of points X about the oriented triangle soup (A, B, C) (Van Oosterom & Strackee 1983 solid angle,
    summed / 4 pi): 1 inside a closed outward-oriented surface, 0 outside, and -- unlike ray parity -- it changes smoothly near a hole,
    so a missing face or a coarse facet shifts it a little instead of flipping the answer"""
    w = np.zeros(len(X))
    chunk = chunk or max(1, int(3e6 // max(len(A), 1)))
    for lo in range(0, len(X), chunk):
        x = X[lo:lo + chunk][:, None, :]
        a, b, c = A[None] - x, B[None] - x, C[None] - x
        la, lb, lc = np.linalg.norm(a, axis=2), np.linalg.norm(b, axis=2), np.linalg.norm(c, axis=2)
        num = (a * np.cross(b, c)).sum(2)
        den = la * lb * lc + (a * b).sum(2) * lc + (b * c).sum(2) * la + (c * a).sum(2) * lb
        w[lo:lo + chunk] = (2 * np.arctan2(num, den)).sum(1) / (4 * np.pi)
    return w


class DigitsW(Digits):
    """Q400 per-digit test. Q399's used eight rays perpendicular to the digit against the faces LABELLED outer; on the coarse toe
    meshes it read only 22-87 % of points 0.5-1.5 mm outside the skin as outside (a ray through a missing / mislabelled face flips
    the parity). Here the digit's skin is every skin face nearest that digit's axis (outer sheet, inner sheet, single sheets -- no
    label is used), each oriented radially away from the axis, from W_BACK mm proximal of the gate on; a point is OUTSIDE when its
    winding number about that surface is < 0.5 for its own digit and for the next-nearest digit (under one sheet it is ~1, under a
    slab's two sheets ~2, outside ~0). Depth = distance to that digit's skin. Validated with points pushed known distances off
    the skin (`digit_sanity`)."""

    def __init__(self, page, pos, cls):
        self.ok = False
        Digits.__init__(self, page, pos, cls)
        if not getattr(self, "keys", None):
            return
        Vs, Fs, off = [], [], 0
        for k in page.skin_ids:
            Vs.append(pos[k]); Fs.append(page.F[k] + off); off += len(pos[k])
        lab_all = [cls[k] for k in page.skin_ids]
        # the nail plates close the hole the digit skin has at the nail (measured: without them the winding number near the
        # nail folds is ~0.5 and a third of the points 0.5 mm UNDER the hallux skin there read outside)
        for k in page.ids:
            if SKIN_SKIP.search(k) and page.sys.get(k) == "skin" and k in pos:
                Vs.append(pos[k]); Fs.append(page.F[k] + off); off += len(pos[k]); lab_all.append(np.full(len(page.F[k]), 9))
        V = np.vstack(Vs); F = np.vstack(Fs)
        lab_all = np.concatenate(lab_all)
        A, B, C = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
        cen = (A + B + C) / 3; n = np.cross(B - A, C - A)
        ok = np.linalg.norm(n, axis=1) > 1e-12
        lab = self.assign(cen, TUBE_R)
        self.wt, self.env = {}, {}
        for i in range(len(self.keys)):
            c0, a, t0, t1 = self.ax[i]
            m = np.where((lab == i) & ok)[0]
            if not len(m):
                continue
            m = m[cen[m] @ a >= self.t0[i] - W_BACK]
            if not len(m):
                continue
            t = np.clip((cen[m] - c0) @ a, t0 - c0 @ a, t1 - c0 @ a)
            r = cen[m] - (c0 + t[:, None] * a)
            rad = (n[m] * r).sum(1) / (np.linalg.norm(n[m], axis=1) * np.linalg.norm(r, axis=1) + 1e-12)
            keep = np.abs(rad) >= W_RAD        # slab walls (between the dorsal and the plantar piece, rims) face along the surface:
            keep |= lab_all[m] != 0
            m, r, rad = m[keep], r[keep], rad[keep]   # left out -- two coincident walls would be oriented alike and add up
            if not len(m):
                continue
            # orientation (which side of the face is away from the digit): the label where the labelling knows it -- a seen face,
            # or one under a seen face (visible_labels) -- else radial. Radial alone is wrong at the nail folds (their under-
            # surface faces the nail), the labels alone are unknown in the webs.
            L = lab_all[m]
            flip = np.where(np.isin(L, (1, 2, -3)), False, np.where(np.isin(L, (3, -1, -2)), True, rad < 0))
            Am, Bm, Cm = A[m], np.where(flip[:, None], C[m], B[m]), np.where(flip[:, None], B[m], C[m])
            u, inv = np.unique(F[m], return_inverse=True)
            self.wt[i] = (Am, Bm, Cm, Sheet(V[u], inv.reshape(-1, 3), np.zeros(len(m), np.int64)), lab_all[m], flip)
            # the digit skin's outer envelope in the digit's cylindrical frame: the outermost skin point per (t, angle) cell
            X = np.vstack([(Am + Bm + Cm) / 3, (Am + Bm) / 2, (Bm + Cm) / 2, (Cm + Am) / 2, Am, Bm, Cm])
            tlo = self.t0[i] - W_BACK - c0 @ a
            tx = (X - c0) @ a; rr = (X - c0) - np.outer(tx, a); rho = np.linalg.norm(rr, axis=1)
            R = self.frame[i]; th = np.arctan2(rr @ R[1], rr @ R[0])
            nt = max(int(np.ceil((tx.max() - tlo) / ENV_DT)) + 1, 2)
            it = np.floor((tx - tlo) / ENV_DT).astype(int); ia = np.floor((th + np.pi) / (2 * np.pi) * ENV_NA).astype(int) % ENV_NA
            okc = (it >= 0) & (it < nt)
            G = np.full((nt, ENV_NA), -1.0); np.maximum.at(G, (it[okc], ia[okc]), rho[okc])
            for _ in range(nt + ENV_NA):
                miss = G < 0
                if not miss.any():
                    break
                nb = np.stack([np.roll(G, 1, 1), np.roll(G, -1, 1), np.vstack([G[:1], G[:-1]]), np.vstack([G[1:], G[-1:]])])
                cnt = (nb >= 0).sum(0)
                mean = np.where(cnt > 0, np.where(nb >= 0, nb, 0).sum(0) / np.maximum(cnt, 1), -1.0)
                G = np.where(miss, mean, G)
            self.env[i] = (tlo, nt, G, t1 - c0 @ a)
        self.ok = bool(self.wt)

    def beyond_envelope(self, i, X, tol):
        """True where X lies within `tol` mm of, or beyond, digit i's outermost skin radius in its (t, angle) cell; True also
        distal of the axis segment's end (the tip cap is not a height field of the axis) and outside the grid"""
        c0, a, _, _ = self.ax[i]; R = self.frame[i]
        tlo, nt, G, tend = self.env[i]
        tx = (X - c0) @ a; rr = (X - c0) - np.outer(tx, a); rho = np.linalg.norm(rr, axis=1)
        th = np.arctan2(rr @ R[1], rr @ R[0])
        it = np.floor((tx - tlo) / ENV_DT).astype(int); ia = np.floor((th + np.pi) / (2 * np.pi) * ENV_NA).astype(int) % ENV_NA
        inside_grid = (it >= 0) & (it < nt) & (tx <= tend)
        g = G[np.clip(it, 0, nt - 1), ia]
        return ~inside_grid | (g < 0) | (rho > g - tol)

    def near2(self, X):
        D = np.full((len(X), len(self.ax)), np.inf)
        for i, (c0, a, t0, t1) in enumerate(self.ax):
            t = np.clip((X - c0) @ a, t0 - c0 @ a, t1 - c0 @ a)
            D[:, i] = np.linalg.norm(X - (c0 + t[:, None] * a), axis=1)
        o = np.argsort(D - self.rb[None, :], 1)[:, :W_NEIGH]
        return o, np.take_along_axis(D, o, 1)

    def test(self, X):
        n = len(X)
        ind = np.zeros(n, bool); out = np.zeros(n, bool); dep = np.zeros(n)
        if not self.ok or not n:
            return ind, out, dep
        o, d = self.near2(X)
        own = np.where(d[:, 0] < DIG_R, o[:, 0], -1)
        wmax = np.zeros(n)
        for i, (A, B, C, sh, _, _) in self.wt.items():
            a = self.ax[i][1]
            m = np.where(own == i)[0]
            if len(m):
                m = m[X[m] @ a >= self.t0[i]]
            if len(m):
                ind[m] = True
                wmax[m] = np.maximum(wmax[m], winding(X[m], A, B, C))
        # the next-nearest digit (two toes touch: a point just outside its own toe's side skin may lie inside its neighbour)
        for i, (A, B, C, sh, _, _) in self.wt.items():
            m = np.where(ind & (wmax < 0.5) & (o[:, 1] == i) & (d[:, 1] < DIG_R))[0]
            if len(m):
                wmax[m] = np.maximum(wmax[m], winding(X[m], A, B, C))
        out = ind & (wmax < 0.5)
        # and at least W_VOTES of Q399's eight rays agree (measured on faces seen from outside, Base·F: fingers 99.7 % of points
        # 0.25-1.5 mm outside read outside and 0.2-0.6 % of points under the skin; toes 98.6 % and 9-14 % -- the toe skins have
        # nail folds and no faces between the toes; winding alone 20-43 % there, Q399's 7-of-8 rays 54-68 % / 4-6 %)
        for i, (Ft, sh, rots) in self.tubes.items():
            m = np.where(out & (own == i))[0]
            if not len(m):
                continue
            votes = np.zeros(len(m), int)
            for Rz, Vr, bns in rots:
                Pr = X[m] @ Rz.T
                for ax, sg in ((0, 1), (0, -1), (1, 1), (1, -1)):
                    votes += (_axis_hits(Vr, Ft, Pr, ax, sg, cell=2.0, bins=bns[ax]) % 2 == 0)
            out[m[votes < W_VOTES]] = False
        # and it is not well inside the digit skin's own outer envelope (measured, Base·M toes: 50-70 % of the vertices the two
        # clauses above call outside lay MORE than 2 mm inside the outermost skin radius of their cell -- the toe skins' faces
        # cannot all be oriented, their winding numbers there are 0.2 or negative)
        for i in self.env:
            m = np.where(out & (own == i))[0]
            if len(m):
                out[m[~self.beyond_envelope(i, X[m], W_ENV_TOL)]] = False
        for i, (A, B, C, sh, _, _) in self.wt.items():
            m = np.where(out & (own == i))[0]
            if len(m):
                dep[m] = sh.query(X[m])[3]
        return ind, out, dep


def digit_sanity(page, pos=None, cls=None, steps=(-1.5, -0.5, -0.25, 0.25, 0.5, 1.0, 1.5), old=False):
    """validation of the per-digit test with synthetic points: centroids of each digit's skin faces that are seen from outside
    (visible_labels; distal of the gate) pushed `steps` mm along the outward normal; -> {digit: {step: fraction read
    outside}} (+ = outside the skin: should read 1; - = under the outer surface: should read 0)"""
    pos = pos or {k: page.V[k] for k in page.ids}
    cls = cls or page.cls()
    dg = (Digits if old else DigitsW)(page, pos, cls)
    res = {}
    if not dg.ok:
        return res
    Vs, Fs, off, L = [], [], 0, []
    for k in page.skin_ids:
        Vs.append(pos[k]); Fs.append(page.F[k] + off); off += len(pos[k]); L.append(cls[k])
    V = np.vstack(Vs); F = np.vstack(Fs); L = np.concatenate(L)
    A, B, C = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    cen = (A + B + C) / 3; n = np.cross(B - A, C - A); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    n = np.where((L == 3)[:, None], -n, n)
    seen = getattr(page, "vis_report", {}).get("_seen")
    SN = np.concatenate([seen[k] != 0 for k in page.skin_ids]) if seen else (L >= 1)
    lab = dg.assign(cen, TUBE_R)
    for i, dk in enumerate(dg.keys):
        c0, a, t0, t1 = dg.ax[i]
        m = np.where((lab == i) & SN & (cen @ a >= dg.t0[i] + 1.0))[0]
        if not len(m):
            continue
        row = {"faces": int(len(m))}
        for s in steps:
            X = cen[m] + s * n[m]
            ind, out, dep = dg.test(X)
            row[str(s)] = round(float(out[ind].mean()), 3) if ind.any() else None
        res["_".join(dk)] = row
    return res


# ------------------------------------------------------------------ census
def region_of(skin_id):
    return re.sub(r"^zan_skin_", "", skin_id).replace("_", " ")


def census(page: Page, state="rest", ids=None, pos=None):
    """-> {structure: dict(n, nv, max_mm, p95_mm, region, verts[list], s_out[list])} for structures with vertices outside"""
    inc, _ = page.tested()
    ids = inc if ids is None else ids
    if pos is None:
        pos = page.posed(state, ids=list(ids) + page.skin_ids)
    sk = Skin(page.skin_ids, pos, page.F, page.cls(), seen=page.seen())
    P = np.vstack([pos[k] for k in ids]); own = np.repeat(np.arange(len(ids)), [len(pos[k]) for k in ids])
    off = np.r_[0, np.cumsum([len(pos[k]) for k in ids])]
    out, so, si, sown, tang, _ = sk.test(P)
    cand = np.where(out)[0]
    conf = sk.confirm(P[cand])
    suspect = np.zeros(len(P), bool); suspect[cand[~conf]] = True
    out[cand[~conf]] = False
    dig_in = np.zeros(len(P), bool)
    if DIGITS:
        need = [k for k in page.ids if (PHAL_RE.match(k) or (SKIN_SKIP.search(k) and page.sys.get(k) == "skin")) and k not in pos]
        if need:
            pos = dict(pos); pos.update(page.posed(state, ids=need))
        dg = (DigitsW if Q400 else Digits)(page, pos, page.cls())
        dig_in, dig_out, dig_d = dg.test(P)
        out[dig_in] = dig_out[dig_in]; so = so.copy(); so[dig_in] = dig_d[dig_in]
        suspect[dig_in] = False
    res = {}
    for i in np.unique(own[out]):
        m = np.where(out & (own == i))[0]
        k = ids[i]; s = so[m]
        j = m[np.argmax(s)]
        res[k] = dict(n=int(len(m)), nv=int(len(pos[k])), max_mm=round(float(s.max()), 3), p95_mm=round(float(np.percentile(s, 95)), 3),
                      region=region_of(sk.ids[sown[j]]), verts=(m - off[i]).tolist(), s_out=[round(float(x), 4) for x in s])
    res["__suspect__"] = {ids[i]: int((suspect & (own == i)).sum()) for i in np.unique(own[suspect])}
    # Q398: outside by the ray-parity test and over the skin (s_out > 0, tangential < TANG_MAX) but deeper than the CLOSEST inner
    # sheet triangle -- which there belongs to another part of the skin (the next toe / finger, the far side of a thin digit, or
    # the rim of an opening): the definition above (Q353's) does not count these; reported apart, not in `res`
    h = np.where((so > 0) & (si >= 0) & (tang < TANG_MAX) & ~dig_in & (not Q400))[0]   # Q400 counts these (Skin.test)
    hid = {}
    if len(h):
        hp = sk.confirm(P[h]); h = h[hp]
        for i in np.unique(own[h]):
            m = h[own[h] == i]
            hid[ids[i]] = dict(n=int(len(m)), max_mm=round(float(so[m].max()), 3))
    res["__hidden__"] = hid
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--page-dir", required=True)
    ap.add_argument("--rig")
    ap.add_argument("--states", default=",".join(STATES))
    ap.add_argument("--json")
    ap.add_argument("--cache")
    a = ap.parse_args(argv)
    pg = Page(a.page_dir, a.rig, a.cache)
    inc, exc = pg.tested()
    rep = dict(page=pg.d.name, tested=len(inc), excluded={k: v for k, v in sorted(exc.items())}, states={})
    for s in a.states.split(","):
        t = time.time()
        c = census(pg, s)
        c.pop("__suspect__", None); c.pop("__hidden__", None)
        rep["states"][s] = c
        tot = sum(x["n"] for x in c.values())
        print(f"{pg.d.name} {s}: {len(c)} structures, {tot} vertices outside ({time.time() - t:.0f}s)", flush=True)
        for k, x in sorted(c.items(), key=lambda kv: -kv[1]["max_mm"])[:12]:
            print(f"   {k:55s} {x['n']:5d}  max {x['max_mm']:6.2f}  p95 {x['p95_mm']:6.2f}  {x['region']}")
    if a.json:
        Path(a.json).write_text(json.dumps(rep, indent=0) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
