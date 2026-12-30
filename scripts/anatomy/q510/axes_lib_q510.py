#!/usr/bin/env python3
"""Q510 shared measures: knee and elbow flexion axes of the Base pose rigs (Base · Male / Base · Female).

Owner 2026-12-29 (translated): "A muscle stretches; tendons and ligaments almost do not, unless they tear."
The rig's knee and elbow are one-dof hinges: the distal segment turns about the fixed line (joint c, dof a) - pose.js fk and its
offline replica scripts/anatomy/q384/pose_replica_q384.py; no translation, no screw-home. Q507 pinned both ligament ends to their
bones, so a ligament's attachment-to-attachment distance is set by that line alone: it is constant only if one attachment lies on it.

Landmark axes (measured on THIS page's bones, rest pose):
  knee  TEA   the most medial and the most lateral femur vertex within 45 mm of the joint centre, along the medio-lateral x axis
              (the epicondyle prominences; Churchill et al. 1998: the transepicondylar axis approximates the optimal flexion axis).
        GCA   cylindrical / geometric centre axis: per condyle, a circle fitted in the sagittal plane to the outermost femur vertices of
              the posterior-distal quadrant (5-degree bins), centre at the condyle's slab x (Eckhoff et al. 2005 cylindrical axis).
  elbow TEA   the most medial and the most lateral humerus vertex within 45 mm of the joint centre (epicondyles).
        CT    centres of spheres fitted to the humerus vertices facing the radial head (capitellum) and the ulna's trochlear notch
              (trochlea): the nearest 120 / 250 humerus vertices to those bones - London 1981: the flexion axis passes through the
              centres of the capitellum and of the trochlear sulcus. Weak on these meshes (bones 10-12 mm apart, sphere rms 3-4 mm):
              reported, not used as the fit's pull.
Fitted axis (rule-based / our convention): the line (c, a) minimising the attachment-distance change of the joint's two-ended
ligaments over the joint's range, lengthening weighted 1, shortening (slack, bowed by Q507) weighted SHORT_W, plus a small pull
(REG) towards the landmark axis so the solution is unique; residuals reported per ligament.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q507"))
import ligament_lib_q507 as LL  # noqa: E402
import ligament_anchor_q507 as RU  # noqa: E402

G = LL.G
LIGS = {"knee": ("anterior_cruciate_ligament", "posterior_cruciate_ligament", "tibial_collateral_ligament", "fibular_collateral_ligament"),
        "elbow": ("radial_collateral_ligament", "ulnar_collateral_ligament")}
SEGS = {"knee": ("fem_%s", ("tib_%s",)), "elbow": ("hum_%s", ("uln_%s", "rad_%s"))}
SHORT_W = 0.3
REG = 0.02          # per mm of landmark-axis distance, relative to one strain point of 1 %


def rot(a, deg):
    a = np.asarray(a, float); a = a / np.linalg.norm(a); t = np.radians(deg); c, s = np.cos(t), np.sin(t)
    K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + s * K + (1 - c) * K @ K


def joint(rg, jid):
    return {j["id"]: j for j in rg.rig["joints"]}[jid]


def pairs(rg, jt, sd, fps=None):
    """[(base name, proximal centroid, distal centroid)] of the joint's two-ended ligaments (rest; Q507 footprints)"""
    fps = fps if fps is not None else RU.footprints(rg)
    prox = rg.names.index(SEGS[jt][0] % sd); dist = {rg.names.index(s % sd) for s in SEGS[jt][1]}
    out = []
    for sid, ss in fps.items():
        b = RU.base(sid)
        if b not in LIGS[jt] or sid[-1] != sd:
            continue
        v = rg.V[sid]
        P = [s for s in ss if s["seg"] == prox]; D = [s for s in ss if s["seg"] in dist]
        if P and D:
            out.append((b, v[P[0]["verts"]].mean(0), v[D[0]["verts"]].mean(0)))
    return out


def sweep(jt, j):
    d = j["dof"][0]
    return np.arange(d["lo"], d["hi"] + 1e-6, 5.0) - d["q0"]          # turn from rest (rest = q0)


def strains(c, a, prs, dth):
    """attachment distance / rest - 1 (per ligament x angle), distal end turned about (c, a)"""
    out = []
    for _, p, q in prs:
        d0 = np.linalg.norm(p - q)
        out.append([np.linalg.norm(p - (c + rot(a, t) @ (q - c))) / d0 - 1 for t in dth])
    return np.array(out)


def line_dist(c, a, pts):
    a = a / np.linalg.norm(a); r = pts - c
    return np.linalg.norm(r - np.outer(r @ a, a), axis=1)


def fit(c0, a0, prs, dth, land, pen=None):
    """least squares over (c moved in the plane normal to a0, a tilted) -> c, a; `pen(c, a)` = extra residuals (bone clearance)"""
    u = np.cross(a0, [0, 1, 0] if abs(a0[1]) < 0.9 else [1, 0, 0]); u /= np.linalg.norm(u); w = np.cross(a0, u)

    def unpack(x):
        a = a0 + x[2] * u + x[3] * w; a = a / np.linalg.norm(a)
        return c0 + x[0] * u + x[1] * w, a

    def res(x):
        c, a = unpack(x)
        s = strains(c, a, prs, dth) * 100
        s = np.where(s > 0, s, SHORT_W * s)
        return np.concatenate([s.ravel(), REG * line_dist(c, a, land)] + ([pen(c, a)] if pen else []))
    r = least_squares(res, np.zeros(4), x_scale=[5, 5, 0.05, 0.05])
    c, a = unpack(r.x)
    c = c - ((c - c0) @ a) * a              # the point nearest the old centre along the line
    return c, a


def axis_vs(c, a, c2, a2, at):
    """angle (deg) between two lines and their distance (mm) at the point `at` (nearest points to it)"""
    ang = np.degrees(np.arccos(min(1.0, abs(float(np.dot(a, a2) / np.linalg.norm(a) / np.linalg.norm(a2))))))
    p1 = c + ((at - c) @ a) * a; p2 = c2 + ((at - c2) @ a2) * a2
    return ang, float(np.linalg.norm(p1 - p2))


def bone_verts(rg, seg_name, near=None, rad=None, pref=None):
    seg_of = {i: g[0] for g in rg.rig["rigid"] for i in g[1]}
    si = rg.names.index(seg_name)
    vs = [rg.V[x["id"]] for x in rg.S if x["sys"] == "bone" and seg_of.get(x["idx"]) == si and (pref is None or x["id"].startswith(pref))]
    v = np.vstack(vs)
    if near is not None:
        v = v[np.linalg.norm(v - near, axis=1) < rad]
    return v


def sphere(p):
    A = np.c_[2 * p, np.ones(len(p))]; b = (p ** 2).sum(1)
    x = np.linalg.lstsq(A, b, rcond=None)[0]
    r = np.sqrt(x[3] + x[:3] @ x[:3])
    return x[:3], float(r), float(np.sqrt(np.mean((np.linalg.norm(p - x[:3], axis=1) - r) ** 2)))


def circle2(p):
    A = np.c_[2 * p, np.ones(len(p))]; b = (p ** 2).sum(1)
    x = np.linalg.lstsq(A, b, rcond=None)[0]
    r = np.sqrt(x[2] + x[:2] @ x[:2])
    return x[:2], float(r), float(np.sqrt(np.mean((np.linalg.norm(p - x[:2], axis=1) - r) ** 2)))


def knee_landmarks(rg, sd, c):
    fv = bone_verts(rg, "fem_" + sd, c, 45.0, "femur")
    sg = 1.0 if c[0] > 0 else -1.0        # lateral = away from the midline
    lat = fv[np.argmax(sg * fv[:, 0])]; med = fv[np.argmin(sg * fv[:, 0])]
    tea = (lat + med) / 2, (lat - med) / np.linalg.norm(lat - med)
    cen = []; info = []
    for off in (-1, 1):                    # medial / lateral condyle slab (10 mm thick) centred 20 mm from the joint centre
        xc = c[0] + off * sg * 20.0
        s = fv[np.abs(fv[:, 0] - xc) < 5.0]
        dy, dz = s[:, 1] - c[1], s[:, 2] - c[2]
        ang = np.degrees(np.arctan2(dz, dy))               # 0 = proximal (+y), 180 = distal; anterior = +z
        rr = np.hypot(dy, dz); pts = []
        for a0 in range(-175, -85, 5):                      # posterior (-z) .. distal (-y): angles -90 .. -180 (and wrap)
            m = (ang >= a0) & (ang < a0 + 5)
            if m.any():
                k = np.argmax(np.where(m, rr, -1)); pts.append(s[k])
        pts = np.array(pts)
        cc, r, rms = circle2(pts[:, 1:])
        cen.append(np.array([xc, cc[0], cc[1]])); info.append(dict(r=r, rms=rms, n=len(pts)))
    a = cen[1] - cen[0]; a /= np.linalg.norm(a)
    gca = (cen[0] + cen[1]) / 2, a
    return dict(TEA=tea, GCA=gca, tea_pts=(med, lat), gca_fit=info)


def elbow_landmarks(rg, sd, c):
    hv = bone_verts(rg, "hum_" + sd, c, 45.0, "humerus")
    rv = bone_verts(rg, "rad_" + sd, c, 45.0, "radius"); uv = bone_verts(rg, "uln_" + sd, c, 45.0, "ulna")
    t = cKDTree(hv)
    out = {}
    for nm, other, n in (("capitellum", rv, 120), ("trochlea", uv, 250)):
        d, _ = cKDTree(other).query(hv)
        p = hv[np.argsort(d)[:n]]
        cc, r, rms = sphere(p)
        out[nm] = dict(c=cc, r=r, rms=rms, gap=float(np.sort(d)[n - 1]))
    a = out["capitellum"]["c"] - out["trochlea"]["c"]; a /= np.linalg.norm(a)
    sg = 1.0 if c[0] > 0 else -1.0
    lat = hv[np.argmax(sg * hv[:, 0])]; med = hv[np.argmin(sg * hv[:, 0])]
    return dict(CT=((out["capitellum"]["c"] + out["trochlea"]["c"]) / 2, a), fits=out,
                TEA=((lat + med) / 2, (lat - med) / np.linalg.norm(lat - med)), tea_pts=(med, lat))


CLEAR = 0.3         # mm: the distal bone's vertices are kept at least this far outside the proximal bone over the sweep (fit only)
PEN_W = 20.0        # residual per mm of clearance missing, per vertex (normalised by sqrt of the vertex count)


def clearance_pen(rg, jt, sd, c0, dth, rad=45.0):
    """-> pen(c, a): per angle, the distal bones' vertices near the joint that come closer than CLEAR to the proximal bone (rest frame of
    the proximal segment = world at rest, since the proximal segment does not move in this sweep)"""
    prox = SEGS[jt][0] % sd
    grid = rg.grids["%s_%s" % (jt, sd), prox]
    q = np.vstack([bone_verts(rg, s % sd, c0, rad) for s in SEGS[jt][1]])

    def pen(c, a):
        out = []
        for t in dth:
            d = G.query(grid, c + (q - c) @ rot(a, t).T)
            out.append(PEN_W * np.sqrt(np.sum(np.maximum(0, CLEAR - d) ** 2)))
        return np.array(out)
    return pen


# --- bone overlap (rest-frame signed-distance grids of Q478, h = 3 mm) -----------------------------------------------------------
OVER = {"knee": (("fem_%s", "tib_%s"), ("fem_%s", "pat_%s")), "elbow": (("hum_%s", "uln_%s"), ("hum_%s", "rad_%s"))}


def overlap(rg, jt, sd, pose, verts=None):
    """per bone pair: (min signed distance of B's vertices to A's surface [mm, < 0 = inside], vertices of B > 0.5 mm inside A,
    overlap volume mm^3 from A's grid cells inside both)"""
    M = rg.M(pose); out = {}
    for a, b in OVER[jt]:
        a, b = a % sd, b % sd; ia, ib = rg.names.index(a), rg.names.index(b)
        vb = verts[b] if verts else bone_verts(rg, b)
        Ma, Mb = M[ia], M[ib]
        pb = vb @ Mb[:3, :3].T + Mb[:3, 3]
        loc = (pb - Ma[:3, 3]) @ Ma[:3, :3]
        da = G.query(rg.grids["%s_%s" % (jt, sd), a], loc)
        lo, h, D = rg.grids["%s_%s" % (jt, sd), a]
        idx = np.argwhere(D < 0); pa = lo + idx * h
        wa = pa @ Ma[:3, :3].T + Ma[:3, 3]
        lb = (wa - Mb[:3, 3]) @ Mb[:3, :3]
        db = G.query(rg.grids["%s_%s" % (jt, sd), b], lb)
        out["%s-%s" % (a[:3], b[:3])] = (float(da.min()), int((da < -0.5).sum()), float((db < 0).sum() * h ** 3))
    return out
