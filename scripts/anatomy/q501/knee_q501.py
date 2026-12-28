"""Q501: knee flexion moment arms that can vary with the knee angle, computed on THIS body's own femur.

Why: the Q284 method (scripts/anatomy/q284/moments.py) holds the span across the knee on a cylinder about the rig's knee centre,
radius = where the muscle sits at rest. A path wrapped on a circle about the axis has a moment arm equal to the radius, so the knee
values of the quadriceps, popliteus, gastrocnemius and the hamstrings near extension came out (nearly) constant -- an artefact of the
method, not a measurement (Herzog & Read 1993, J Anat 182:213-30, measured them varying with angle). Rectus femoris also rode on the
rig's patella, which turns about the same centre at 0.6 x the knee angle (an assumption of the rig), so its arm was 0.6 x radius.

What this module does instead (per muscle, per knee):
  FROM THE BODY  * the muscle's own centre line (iterated principal curve of its mesh, Q284 moments.principal_curve);
                 * the knee centre and flexion axis of the page's pose rig (the axis the viewer bends);
                 * the obstacle: this body's femur vertices within ZONE of the axis, in a slab of +-SLAB mm along the axis around where
                   this muscle crosses (medial muscles wrap the medial condyle, the quadriceps the trochlea), projected on the plane
                   normal to the axis -> convex hull = the condyle profile of this femur (not a circle about the axis);
                 * the clearance d0: the closest approach of the muscle's own centre line to that profile at rest (the hull is grown by d0);
                 * the tibial attachment: the muscle's own vertices within CONTACT_T of the tibia / fibula.
  OURS (rule-based / our convention, values below)
                 * span anchors A (thigh, carried by the femur) and T (leg, carried by the tibia) = the centre-line points D_SPAN mm from
                   the axis on each side, or the attachment where the muscle ends nearer than that;
                 * the span is the shortest path from A to T that keeps the grown condyle profile on the far side from where the muscle
                   lies at rest (2-D convex chain, the axial run added as on an unrolled cylinder, as Q284 wrapped_cyl);
                 * quadriceps: the patella and patellar ligament are taken as an inextensible band riding on the condyles; its leg anchor is
                   the quadriceps' own tibial attachment as these meshes show it (pooled over the heads of the same side for rectus
                   femoris, whose mesh ends on the patella). The patella's own lever (thickness, tilt) is NOT modelled;
                 * sartorius: its mesh ends 2.6-3.2 mm off the tibia (Q284 needs >= 5 vertices within 3 mm), so CONTACT_T = 6 mm.
Moment arm r = -dL/dq, central difference +-1 deg through the rig's FK (scripts/anatomy/q241/fk.py); r > 0 = knee flexor."""
from __future__ import annotations
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import ConvexHull

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q284")); sys.path.insert(0, str(HERE.parent / "q241"))
import moments as MO  # noqa: E402
from fk import fk, default_pose  # noqa: E402

D_SPAN = 60.0      # mm, span anchors (rule)
SLAB = 12.0        # mm, half-width along the axis of the femur slab (rule)
MIN_SLAB_PTS = 60  # fewer femur points in the slab -> the MIN_SLAB_PTS nearest along the axis (a muscle beside the condyle wraps its edge)
ZONE = 45.0        # mm, the Q284 knee zone (articular region)
CONTACT_T = 6.0    # mm, tibial / fibular attachment contact (rule; Q284 uses 3 mm)
H_DEG = 1.0
ANGLES = [0.0, 45.0, 90.0]
FINE = [float(a) for a in range(0, 91, 15)]   # beyond ~100 deg the leg anchor of the quadriceps passes behind the condyle profile
METHOD_TEXT = ("Knee (Q501): the span across the knee runs over this femur's own condyle profile (its outline in the plane of the flexion "
               "axis, where the muscle crosses, grown by the muscle's clearance at rest) instead of a circle about the joint centre, so the "
               "knee moment arm can change with the angle. The anchors 60 mm from the axis, the 12 mm slab, the quadriceps taken as a band "
               "with the patella (its lever not modelled) and sartorius / gracilis held behind the axis (pes anserinus, as the pose shows "
               "them) are rule-based / our convention. Popliteus keeps the Q284 value.")
QUAD = ("rectus_femoris", "vastus_")


def _frame(u):
    t = np.array([0.0, 1.0, 0.0]) if abs(u[1]) < 0.9 else np.array([0.0, 0.0, 1.0])
    e1 = np.cross(u, t); e1 /= np.linalg.norm(e1)
    e2 = np.cross(u, e1)
    return e1, e2


def _cross2(a, b):
    return a[0] * b[1] - a[1] * b[0]


def _seg_dist(p, a, b):
    ab = b - a
    t = np.clip(((p - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
    return np.linalg.norm(p - (a + t * ab))


def _poly_signed(p, poly):
    """signed distance of 2-D point p to the convex polygon poly (CCW vertices): > 0 outside"""
    n = len(poly)
    d = min(_seg_dist(p, poly[i], poly[(i + 1) % n]) for i in range(n))
    inside = all(_cross2(poly[(i + 1) % n] - poly[i], p - poly[i]) >= 0 for i in range(n))
    return -d if inside else d


def _project_out(p, poly):
    """nearest point on the boundary of the convex polygon when p is inside it, else p"""
    if _poly_signed(p, poly) > 0:
        return p, 0.0
    best, bd = p, 1e18
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ab = b - a
        t = np.clip(((p - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
        q = a + t * ab
        d = np.linalg.norm(p - q)
        if d < bd:
            best, bd = q, d
    return best, bd


def _hull(pts):
    h = ConvexHull(pts)
    return pts[h.vertices]          # CCW in 2-D


def chain_len(a, b, K, m_dir):
    """shortest 2-D path a -> b around the convex polygon K on the muscle's side (m_dir = from the axis toward the muscle):
    of the two boundary chains of hull(K + {a, b}) from a to b, the one that does not go round the femur's far side (the chain whose
    lowest vertex along m_dir is highest); the straight segment when it clears K on the muscle's side, else (the line would pass on the
    femur's far side: a tendon held on its side by retinaculum / fascia) the chain round the muscle's side. -> (length, chain points)"""
    P = np.vstack([a, b, K])
    ring = list(ConvexHull(P).vertices)
    if 0 not in ring or 1 not in ring:
        return float(np.linalg.norm(b - a)), [a, b]
    n = len(ring)
    i, j = ring.index(0), ring.index(1)
    c1 = [ring[(i + k) % n] for k in range((j - i) % n + 1)]
    c2 = [ring[(i - k) % n] for k in range((i - j) % n + 1)]
    def score(c):
        inner = [P[k] @ m_dir for k in c[1:-1]]
        return min(inner) if inner else None
    s1, s2 = score(c1), score(c2)
    if s1 is None or s2 is None:                      # the straight segment clears K
        cen = K.mean(0)
        q = a + np.clip(((cen - a) @ (b - a)) / max((b - a) @ (b - a), 1e-12), 0, 1) * (b - a)
        straight_ok = (q - cen) @ m_dir > 0
        c = (c1 if s1 is None else c2) if straight_ok else (c2 if s1 is None else c1)
    else:
        c = c1 if s1 >= s2 else c2
    pts = P[c]
    return float(np.linalg.norm(np.diff(pts, axis=0), axis=1).sum()), pts


class Knee:
    """the knee of one side: centre, axis, femur / tibia segments, femur and leg bone vertices"""

    def __init__(self, rig, bones, jid):
        self.rig, self.jid = rig, jid
        j = next(x for x in rig["joints"] if x["id"] == jid)
        self.j = j
        self.c = np.array(j["c"], float)
        self.u = np.array(j["dof"][0]["a"], float); self.u /= np.linalg.norm(self.u)
        self.e1, self.e2 = _frame(self.u)
        self.par, self.child = j["par"], j["seg"]
        keys = np.array(bones.keys)
        bk = keys[bones.bone]
        side = jid[-1]
        self.fem = bones.v[(bones.seg == self.par) & np.char.startswith(bk.astype(str), "femur")]
        legm = (bones.seg == self.child) & (np.char.startswith(bk.astype(str), "tibia") | np.char.startswith(bk.astype(str), "fibula"))
        self.leg = bones.v[legm]
        from scipy.spatial import cKDTree
        self.legtree = cKDTree(self.leg)
        self.side = side

    def to2(self, p):
        r = np.atleast_2d(p) - self.c
        return np.c_[r @ self.e1, r @ self.e2]

    def rho(self, p):
        r = np.atleast_2d(p) - self.c
        ax = r @ self.u
        return np.linalg.norm(r - np.outer(ax, self.u), axis=1), ax

    def posterior(self):
        """2-D unit vector toward the back of the knee: where the shank points at 90 deg of flexion"""
        Rl = self.rel(90.0)
        p = self.to2(Rl[:3, :3] @ self.leg.mean(0) + Rl[:3, 3])[0]
        return p / np.linalg.norm(p)

    def rel(self, q):
        """femur-frame transform of the tibia at knee flexion q (deg), every other joint at rest"""
        P = default_pose(self.rig)
        P = {"joints": dict(P["joints"]), "regions": dict(P["regions"])}
        P["joints"][self.jid] = [float(q)]
        M = fk(self.rig, P)
        return np.linalg.inv(M[self.par]) @ M[self.child]


def tibial_contacts(knee, v):
    d, _ = knee.legtree.query(v)
    return v[d <= CONTACT_T]


def knee_span(knee, v, pooled_T=None, pes=False):
    """-> dict(A, T, K, m_dir, d0, ...) on this muscle's own mesh, or None with a reason"""
    P = MO.resample(MO.principal_curve(v), 120)
    rho, ax = knee.rho(P)
    near = (rho < ZONE) & (np.abs(ax) < 1.2 * ZONE)
    if not near.any():
        return None, "the centre line does not pass within %g mm of the knee axis" % ZONE
    leg_dir = knee.leg.mean(0) - knee.c; leg_dir /= np.linalg.norm(leg_dir)
    if (P[-1] - knee.c) @ leg_dir > (P[0] - knee.c) @ leg_dir:
        P, rho, ax, near = P[::-1], rho[::-1], ax[::-1], near[::-1]     # P[0] = distal end (the end farther down the leg)
    k = int(np.argmin(np.where(near, rho, np.inf)))
    a_idx = next((i for i in range(k, len(P)) if rho[i] >= D_SPAN), None)
    t_idx = next((i for i in range(k, -1, -1) if rho[i] >= D_SPAN), None)
    notes = []
    A = P[a_idx] if a_idx is not None else P[-1]
    if a_idx is None:
        notes.append("thigh anchor = the muscle's femoral end (it starts within %g mm of the axis)" % D_SPAN)
        a_idx = len(P) - 1
    if t_idx is not None:
        T = P[t_idx]
    else:
        tc = tibial_contacts(knee, v)
        if len(tc) >= 5:
            T = tc.mean(0); notes.append("leg anchor = its own tibial attachment (%d vertices within %g mm)" % (len(tc), CONTACT_T))
        elif pooled_T is not None:
            T = pooled_T; notes.append("leg anchor = the tibial attachment of the quadriceps heads of this side (its mesh ends on the patella)")
        else:
            return None, "no tibial attachment within %g mm and the centre line stops within %g mm of the axis" % (CONTACT_T, D_SPAN)
        t_idx = 0
    span = P[t_idx:a_idx + 1]
    sp_r, sp_ax = knee.rho(span)
    z = sp_r < ZONE
    a_star = float(np.mean(sp_ax[z])) if z.any() else float(np.mean(sp_ax))
    fr, fax = knee.rho(knee.fem)
    fz = knee.fem[fr < ZONE]
    fzax = fax[fr < ZONE]
    sel = np.abs(fzax - a_star) <= SLAB
    if sel.sum() < MIN_SLAB_PTS:
        sel = np.argsort(np.abs(fzax - a_star))[:MIN_SLAB_PTS]
        notes.append("the muscle crosses %.0f mm beyond the condyle along the axis: wraps the condyle's edge" % float(np.min(np.abs(fzax - a_star))))
    K0 = _hull(knee.to2(fz[sel]))
    s2 = knee.to2(span[z]) if z.any() else knee.to2(span)
    sd = np.array([_poly_signed(p, K0) for p in s2])
    d0 = float(max(0.0, sd[sd > 0].min())) if (sd > 0).any() else 0.0
    t = np.linspace(0, 2 * np.pi, 33)[:-1]
    K = _hull((K0[:, None, :] + d0 * np.c_[np.cos(t), np.sin(t)][None]).reshape(-1, 2)) if d0 > 0 else K0
    a2, b2 = knee.to2(A)[0], knee.to2(T)[0]
    if pes:      # rule (Q497 display geometry): sartorius / gracilis are held behind the axis -> their side is posterior
        m_dir = knee.posterior()
        notes.append("side set by rule: held behind the knee axis (pes anserinus, Q497 display geometry), not measured")
    else:
        m = s2.mean(0)
        m_dir = m / max(np.linalg.norm(m), 1e-9)                # from the axis toward where this muscle crosses at rest
    rest_len = float(np.linalg.norm(np.diff(span, axis=0), axis=1).sum())
    return dict(A=A, T=T, K=K, m_dir=m_dir, d0=d0, a_star=a_star, inside=int((sd <= 0).sum()), notes=notes, rest_len=rest_len), None


def span_len(knee, sp, q):
    Rl = knee.rel(q)
    Tf = Rl[:3, :3] @ sp["T"] + Rl[:3, 3]
    a2, _ = _project_out(knee.to2(sp["A"])[0], sp["K"])
    b2, off = _project_out(knee.to2(Tf)[0], sp["K"])
    L2, _ = chain_len(a2, b2, sp["K"], sp["m_dir"])
    dz = (Tf - sp["A"]) @ knee.u
    return float(np.sqrt((L2 + off) ** 2 + dz * dz))


def arms(knee, sp, angles):
    h = np.radians(H_DEG)
    return [round(-(span_len(knee, sp, a + H_DEG) - span_len(knee, sp, a - H_DEG)) / (2 * h), 2) for a in angles]


def is_quad(sid):
    s = sid.lower()
    return any(k in s for k in QUAD) and "reflected" not in s
