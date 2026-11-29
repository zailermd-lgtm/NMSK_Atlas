"""Q241 forward kinematics of a rig dict (see rig.py header); the viewer (pose.js) implements the same maths."""
from __future__ import annotations
import numpy as np
from geom import rot, about, T4, unit


def joint_R(j, q):
    """R(q) = Rot(a1,q1) Rot(a2,q2) Rot(a3,q3)"""
    R = np.eye(3)
    for d, v in zip(j["dof"], q):
        R = R @ rot(d["a"], v)
    return R


def default_pose(rig):
    # Q319: "levels" holds, per region, one offset per dof per vertebra -- the per-level half of the
    # spine's motion. Absent in an older pose, which then simply keeps every level at its share.
    return {"joints": {j["id"]: [d["q0"] for d in j["dof"]] for j in rig["joints"]},
            "regions": {r["id"]: [0.0 for _ in r["dof"]] for r in rig["regions"]},
            "levels": {r["id"]: [[0.0 for _ in r["dof"]] for _ in r["levels"]] for r in rig["regions"]}}


def anatomical_pose(rig):
    """every displayed value = 0 (clamped to its range; driven joints follow)"""
    P = default_pose(rig)
    for j in rig["joints"]:
        P["joints"][j["id"]] = [min(max(0.0, d["lo"]), d["hi"]) if not d.get("drv") else d["q0"] for d in j["dof"]]
    return P


def elevation(rig, jid_vals, j):
    """humeral elevation e (deg) of a shoulder joint for displayed values: angle between R(q)(down) and down; down = -dof axis geometry is not stored, so use the humerus axis stored as the first dof's frame:
    the shoulder carries 'down' in j['down'] (model space unit vector of the anatomical arm direction)."""
    R = joint_R(j, jid_vals)
    dn = np.array(j["down"])
    v = R @ dn
    return float(np.degrees(np.arccos(np.clip(v @ dn, -1, 1))))


def m2q(R):
    """rotation matrix -> unit quaternion (w, x, y, z); the branches of pose.js m2q / dqPalette"""
    tr = R[0, 0] + R[1, 1] + R[2, 2]
    if tr > 0:
        s = np.sqrt(tr + 1.0) * 2; q = [0.25 * s, (R[2, 1] - R[1, 2]) / s, (R[0, 2] - R[2, 0]) / s, (R[1, 0] - R[0, 1]) / s]
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        s = np.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2; q = [(R[2, 1] - R[1, 2]) / s, 0.25 * s, (R[0, 1] + R[1, 0]) / s, (R[0, 2] + R[2, 0]) / s]
    elif R[1, 1] > R[2, 2]:
        s = np.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2; q = [(R[0, 2] - R[2, 0]) / s, (R[0, 1] + R[1, 0]) / s, 0.25 * s, (R[1, 2] + R[2, 1]) / s]
    else:
        s = np.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2; q = [(R[1, 0] - R[0, 1]) / s, (R[0, 2] + R[2, 0]) / s, (R[1, 2] + R[2, 1]) / s, 0.25 * s]
    return np.array(q)


def swing_twist(R, d):
    """R = swing * twist about the unit axis d -> (swing axis or None, swing angle rad, twist angle rad)"""
    q = m2q(R)
    if q[0] < 0:
        q = -q
    tv = float(q[1:] @ d)
    tn = np.hypot(q[0], tv)
    tw, tt = (q[0] / tn, tv / tn) if tn > 1e-12 else (1.0, 0.0)
    sw = q[0] * tw + tt * tv                                   # swing = q * conj(twist), twist = (tw, tt d)
    sv = tw * q[1:] - tt * q[0] * d - tt * np.cross(q[1:], d)
    sn = float(np.linalg.norm(sv))
    return (sv / sn if sn > 1e-12 else None), 2 * np.arctan2(sn, sw), 2 * np.arctan2(tt, tw)


SHARE_RAMP_DEG = 20.0


def plane_share(src, dR, f):
    """Q402: the share fs = f_flex cos^2 + f_abd sin^2 of the direction of the swing of dR (the humerus' rotation relative to the
    trunk, swing / twist about the arm's rest axis src['down']) between the flexion axis (dof 0) and the abduction axis (dof 1),
    f = [f_flex, f_abd]; within the first SHARE_RAMP_DEG of swing it rises smoothly from f_flex (the stored binding, also for a
    pure twist), so the helper is continuous through the rest pose. pose.js planeShare."""
    d = unit(src["down"])
    ax, th, _ = swing_twist(dR, d)
    if ax is None:
        return f[0]
    af = unit(np.asarray(src["dof"][0]["a"], float) - (np.asarray(src["dof"][0]["a"], float) @ d) * d)
    ab = unit(np.asarray(src["dof"][1]["a"], float) - (np.asarray(src["dof"][1]["a"], float) @ d) * d)
    cf, cb = float(ax @ af) ** 2, float(ax @ ab) ** 2
    fd = (f[0] * cf + f[1] * cb) / max(cf + cb, 1e-12)
    u = min(1.0, abs(th) / np.radians(SHARE_RAMP_DEG)); u = u * u * (3 - 2 * u)
    return f[0] + (fd - f[0]) * u


def m2dq(M):
    q = m2q(M[:3, :3]); t = M[:3, 3]; w, x, y, z = q
    return np.r_[q, 0.5 * np.array([-t[0]*x - t[1]*y - t[2]*z, t[0]*w + t[1]*z - t[2]*y, -t[0]*z + t[1]*w + t[2]*x, t[0]*y - t[1]*x + t[2]*w])]


def dq_mix(A, B, t):
    """the dual-quaternion blend (1 - t) A + t B of two rigid 4x4 motions, normalised -- what the viewer's skinDQ does to a vertex
    bound to A and B with these weights -> 4x4"""
    if t <= 0:
        return A.copy()
    if t >= 1:
        return B.copy()
    a, b = m2dq(A), m2dq(B)
    if a[:4] @ b[:4] < 0:
        b = -b
    m = (1 - t) * a + t * b
    m = m / np.linalg.norm(m[:4])
    w, x, y, z, dw, dx, dy, dz = m
    out = np.eye(4)
    out[:3, :3] = [[1 - 2*(y*y + z*z), 2*(x*y - w*z), 2*(x*z + w*y)], [2*(x*y + w*z), 1 - 2*(x*x + z*z), 2*(y*z - w*x)], [2*(x*z - w*y), 2*(y*z + w*x), 1 - 2*(x*x + y*y)]]
    out[:3, 3] = 2 * np.array([-dw*x + dx*w - dy*z + dz*y, -dw*y + dx*z + dy*w - dz*x, -dw*z - dx*y + dy*x + dz*w])
    return out


def helper_M(Mref, Mpar, Mhum, rho, fs):
    """Q402 helper segment: base = dq_mix(trunk reference, parent (scapula), rho); helper = dq_mix(base, humerus, fs)"""
    return dq_mix(dq_mix(Mref, Mpar, rho), Mhum, fs)


def fk(rig, pose):
    segs, joints, regions = rig["segments"], rig["joints"], rig["regions"]
    hel = {h["seg"]: h for h in rig.get("helpers") or []}
    byseg = {j["seg"]: j for j in joints}
    lev = {}
    for r in regions:
        for k, L in enumerate(r["levels"]):
            lev[L["seg"]] = (r, k, L)
    Jid = {j["id"]: j for j in joints}
    M = [np.eye(4) for _ in segs]
    for i in range(1, len(segs)):
        par = segs[i]["par"]
        if i in lev:
            r, k, L = lev[i]
            th = pose["regions"][r["id"]]
            # Q319: the level's share of the regional angle, plus that one vertebra's own offset, exactly as
            # NMSKPoseCore.fk composes them in viewer/pose/pose.js. `levels` is absent from an older pose.
            lof = (pose.get("levels") or {}).get(r["id"])
            off = lof[k] if lof and k < len(lof) else None
            R = np.eye(3)
            for di, (d, t) in enumerate(zip(r["dof"], th)):
                R = R @ rot(d["a"], t * d["w"][k] + (off[di] if off and di < len(off) else 0.0))
            M[i] = M[par] @ about(R, np.array(L["c"]))
            continue
        if i in hel:
            # Q402: helper segment (after the humerus it follows): part of the way from its base to the humerus, the share by plane
            h = hel[i]; src = Jid[h["src"]]
            dR = joint_R(src, pose["joints"][src["id"]]) @ joint_R(src, [d["q0"] for d in src["dof"]]).T
            M[i] = helper_M(M[h.get("tref", src["ref"])], M[par], M[src["seg"]], h.get("rho", 0.0), plane_share(src, dR, h["f"]))
            continue
        j = byseg.get(i)
        if j is None:
            M[i] = M[par].copy(); continue
        q = pose["joints"][j["id"]]
        c = np.array(j["c"])
        if j.get("driven"):
            d = j["dof"][0]; src = Jid[d["drv"]["src"]]
            sq = pose["joints"][src["id"]]
            if src["id"].startswith("shoulder"):
                ang = d["drv"]["k"] * (elevation(rig, sq, src) - elevation(rig, [dd["q0"] for dd in src["dof"]], src))
            else:
                ang = d["drv"]["k"] * (sq[0] - src["dof"][0]["q0"])
            dR = rot(d["a"], ang)
        else:
            dR = joint_R(j, q) @ joint_R(j, [d["q0"] for d in j["dof"]]).T
        if j["ref"] >= 0:
            Rref = M[j["ref"]][:3, :3]
            Rt = Rref @ dR
            pos = M[par][:3, :3] @ c + M[par][:3, 3]
            Mi = np.eye(4); Mi[:3, :3] = Rt; Mi[:3, 3] = pos - Rt @ c
            M[i] = Mi
        else:
            M[i] = M[par] @ about(dR, c)
    return M
