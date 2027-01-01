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


def carrier_X(h, q):
    """Q562: the tabulated rest-frame motion X of a carrier (a helper with "x") at the source joint's values q -> 4x4: turn by the rotation
    vector r (deg) about the carrier's rest point p, then shift by d (mm); (r, d) bilinear on the grid gx x gy (node = iy * len(gx) + ix),
    stored in steps of `u`; the node at the joint's rest values is zero, so X = I there. viewer/pose/pose.js carrierX."""
    x = h["x"]; w = cor_weights(x, q); t = np.zeros(6)
    for n, a in w.items():
        t += a * x["u"] * np.asarray(x["t"][6 * n:6 * n + 6], float)
    X = np.eye(4); ang = float(np.linalg.norm(t[:3])); p = np.asarray(x["p"], float)
    if ang > 1e-9:
        X[:3, :3] = rot(t[:3] / ang, ang)
    X[:3, 3] = p + t[3:] - X[:3, :3] @ p
    return X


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
            if h.get("x"):
                M[i] = M[i] @ carrier_X(h, pose["joints"][src["id"]])      # Q562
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
            A = about(dR, c)
            Gk = None if j.get("driven") else kin_G(j, q)      # Q514: knee roll-back / tibial rotation (rigs without kin: none)
            M[i] = M[par] @ (A if Gk is None else A @ Gk)
    return M


def kin_G(j, q):
    """Q514: flexion-dependent glide of a joint's child segment (j["kin"]), same maths as scripts/anatomy/q384/pose_replica_q384.py
    kin_G and viewer/pose/pose.js kinG: rotation rot(q) deg about u through p, then ap(q) mm along f, in the child's rest frame, measured
    from the value at q0 (G = I at rest), piecewise linear in the first dof value. -> 4x4 or None"""
    k = j.get("kin")
    if not k:
        return None
    q0 = j["dof"][0]["q0"]
    ph = float(np.interp(q[0], k["q"], k["rot"]) - np.interp(q0, k["q"], k["rot"]))
    ap = float(np.interp(q[0], k["q"], k["ap"]) - np.interp(q0, k["q"], k["ap"]))
    R = rot(k["u"], ph); p = np.asarray(k["p"], float)
    G = np.eye(4); G[:3, :3] = R; G[:3, 3] = p - R @ p + ap * np.asarray(k["f"], float)
    return G


# ---------------------------------------------------------------- Q403: pose-space correctives (viewer/pose/pose.js corWeights / corApply)
# A corrective (rig["correctives"][c]) belongs to one joint (src, e.g. shoulder_l). Its pose space is the joint's first two dof
# values (shoulder: flexion, abduction); on the rectilinear grid gx x gy it carries, per node, a REST-SPACE offset for some
# vertices of some structures (the blob). The posed vertex is the skinned position of (rest vertex + sum over the four grid nodes
# around the pose of bilinear weight x node offset): pose-space deformation (Lewis, Cordner & Fong, SIGGRAPH 2000) with a bilinear
# kernel. The node at the joint's rest values carries no offset, so the rest pose (and every pose with that joint at rest) is the
# skinned rest geometry exactly. Blob per entry [si, nv, off, nn, nc] (little endian, off 4-aligned): nv uint32 vertex indices, nn uint16
# node ids, 3 nv uint16 control ids, 2 nv uint8 weights (/255, the first = 255 - the others), pad to 2, nn x nc x 3 int16 control
# offsets in units of c["unit"] mm; a vertex's offset = the weighted sum of its three controls' (scripts/anatomy/q403/psd_q403.py pack).

def cor_list(rig):
    """Q404: the rig's correctives in blob order: rig["correctives"] (two-dof joints) then rig["correctives_1d"] (one-dof joints:
    elbow, knee -- gy = [0], a single row; scripts/anatomy/q404/psd_q404.py)"""
    return list(rig.get("correctives") or []) + list(rig.get("correctives_1d") or [])


def cor_axis(g, v):
    """-> (i, t): v clamped to [g0, g_last] lies at g[i] + t (g[i+1] - g[i]); a one-value axis (Q404, one-dof joints): (0, 0)"""
    n = len(g)
    if n < 2:
        return 0, 0.0
    v = min(max(v, g[0]), g[-1])
    i = 0
    while i < n - 2 and v >= g[i + 1]:
        i += 1
    return i, (v - g[i]) / (g[i + 1] - g[i])


def cor_weights(cor, q):
    """bilinear weights {node id: w > 0} of corrective `cor` for the source joint's values q (node id = iy * len(gx) + ix)"""
    ix, tx = cor_axis(cor["gx"], q[0])
    iy, ty = cor_axis(cor["gy"], q[1] if len(q) > 1 else 0.0)
    nx = len(cor["gx"]); out = {}
    for dy, wy in ((0, 1.0 - ty), (1, ty)):
        for dx, wx in ((0, 1.0 - tx), (1, tx)):
            w = wx * wy
            if w > 0:
                out[(iy + dy) * nx + ix + dx] = out.get((iy + dy) * nx + ix + dx, 0.0) + w
    return out


def cor_decode(rig, cblob):
    """-> {structure index: [(corrective index, vertex indices, node ids, offsets (nn, nv, 3) mm)]}"""
    out = {}
    for ci, c in enumerate(cor_list(rig)):
        u = c.get("unit", 0.01)
        for si, nv, off, nn, nc in c["ent"]:
            vi = np.frombuffer(cblob, "<u4", nv, off).astype(np.int64); p = off + 4 * nv
            nd = np.frombuffer(cblob, "<u2", nn, p).astype(np.int64); p += 2 * nn
            cid = np.frombuffer(cblob, "<u2", 3 * nv, p).reshape(nv, 3).astype(np.int64); p += 6 * nv
            w = np.frombuffer(cblob, np.uint8, 2 * nv, p).reshape(nv, 2).astype(np.float64); p += 2 * nv
            p += p % 2
            Dc = np.frombuffer(cblob, "<i2", nn * nc * 3, p).reshape(nn, nc, 3).astype(np.float64) * u
            W3 = np.hstack([255.0 - w.sum(1, keepdims=True), w]) / 255.0
            D = np.einsum("vk,nvkc->nvc", W3, Dc[:, cid, :])      # each vertex: its 3 controls, weighted
            out.setdefault(si, []).append((ci, vi, nd, D))
    return out


def cor_offsets(rig, dec, qof):
    """{structure index: (vertex indices, rest-space offsets)} for the pose; qof(joint dict) -> its dof values"""
    jid = {j["id"]: j for j in rig["joints"]}
    W = [cor_weights(c, qof(jid[c["src"]])) for c in cor_list(rig)]
    res = {}
    for si, L in dec.items():
        acc = {}
        for ci, vi, nd, D in L:
            w = W[ci]
            for k, n in enumerate(nd):
                wn = w.get(int(n), 0.0)
                if wn <= 0:
                    continue
                if ci not in acc:
                    acc[ci] = [vi, np.zeros((len(vi), 3))]
                acc[ci][1] += wn * D[k]
        if acc:
            vi = np.concatenate([a[0] for a in acc.values()]); off = np.vstack([a[1] for a in acc.values()])
            res[si] = (vi, off)
    return res
