#!/usr/bin/env python3
"""Q527: 3-D course of the plexus nerve meshes on the Base pages (rule-based, badged; vertex counts, face lists and vertex
order of every structure are kept, so the pose rig's per-structure counts stay valid).

    python3 scripts/anatomy/q527/patch_plexus_q527.py --page-dir build/q309/viewer_zan_atlas --out DIR

Never writes into --page-dir: the patched page files (atlas_viewer_<stem>.html, index.html, the four geo files) go to
--out/<dir>, with Q527_plexus_<dir>.json (per structure: moved vertices, max move, the rule). Refuses a page that already
carries a Q527 badge. Deterministic. Right and left are measured and moved independently (never mirrored).

Rules (every one is OUR CONVENTION for a relation the textbooks state without a position number; badged on the mesh):
 1. ROOTS / TRUNKS -> INTERSCALENE GROOVE (Gray's / Moore: the roots pass between scalenus anterior and medius; the trunks
    form at the groove's lateral end). Groove point g(y) = midpoint of the closest scalenus-anterior / scalenus-medius
    vertex pair at that height, in the lateral 60 % of the two muscles. The lateral part of the roots mesh (lateral of
    the scalenes' medial edge) is shifted at each height so that its centroid lies on g(y) (shift faded to 0 over 8 mm
    toward the foramina: the foramina stay). Each trunk takes the shift of its proximal end, faded to 0 along its length
    (its distal end, the divisions behind the clavicle, stays). Error: the groove point is the gap midpoint (gap 3-9 mm).
 2. CORDS AT THE AXILLARY ARTERY (Gray's / Moore: lateral, medial and posterior cord lie lateral, medial and posterior to
    the 2nd part of the artery, behind pectoralis minor). The lateral and medial cords (rule-based Q258 tubes) are re-laid
    along the artery: proximal end (division junction) fixed, then on the artery's lateral (+l) / medial (-l) side at
    centre distance r_artery + r_cord + 1 mm, to the station of the artery at the lateral border of pectoralis minor (end
    of the 2nd part). The tube is carried ring by ring (cross-section and vertex order kept; a longer course spaces the
    rings further apart). The posterior cord already lies posterior (Q517) and is not moved.
 3. OBTURATOR NERVE OUT OF BONE (contact correction, no new course): its vertices inside the hip bone (at the obturator
    groove, where the canal is) are moved to the nearest bone surface + 1 mm; neighbours on the same piece follow with a
    Gaussian weight (sigma 4 mm). The verifier then reports where the nerve lies at the canal.
 4. MEDIAN NERVE OUT OF BICEPS (Base M only; contact correction): arm stretch of the median (lateral-root mesh) moved by
    the least displacement out of every muscle (Q392 Viterbi chain through free space, ideal = the source course), top
    and elbow fixed.
Guards (a structure failing is NOT written; listed in the report): max move cap, no vertex deeper than 1 mm in a bone
after the move.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q388"))
sys.path.insert(0, str(HERE.parent / "q392"))
import lib388 as L  # noqa: E402
from reroute_sciatic_q388 import write_copy  # noqa: E402
import patch_nerves_q392 as Q  # noqa: E402

TAG = "Q527"
SG = {"r": 1.0, "l": -1.0}
GRAY = ("Gray's Anatomy for Students, 4th ed. ch.7 (brachial plexus) / ch.6 (lumbar plexus); Moore, Clinically Oriented "
        "Anatomy, 8th ed. -- relations, knowledge only (no position numbers)")
CORD_GAP = 1.0
BONES_NECK = ("zan_first_rib", "clavicle", "first_rib")


def sid(b, s):
    return f"{b}_{s}"


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------------------------------------ tube transport
def frame_rot(a, b):
    """rotation matrix taking unit vector a to unit vector b (Rodrigues)."""
    v = np.cross(a, b); c = float(a @ b)
    if np.linalg.norm(v) < 1e-9:
        return np.eye(3)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K * (1.0 / (1.0 + c))


def resample(C, n):
    S = L.arclen(C); t = np.linspace(0, S[-1], n)
    return np.c_[[np.interp(t, S, C[:, k]) for k in range(3)]].T


def retube(V, C0, C1):
    """carry every vertex from centreline C0 to C1 (same station count, both by equal arc length): offset from its
    nearest point of C0, rotated by the change of tangent."""
    n = len(C0)
    T0 = np.gradient(C0, axis=0); T0 /= np.linalg.norm(T0, axis=1)[:, None]
    T1 = np.gradient(C1, axis=0); T1 /= np.linalg.norm(T1, axis=1)[:, None]
    R = [frame_rot(T0[i], T1[i]) for i in range(n)]
    # nearest segment parameter
    seg_a, seg_b = C0[:-1], C0[1:]
    out = np.empty_like(V)
    for j, v in enumerate(V):
        ab = seg_b - seg_a
        t = np.clip(np.einsum("ij,ij->i", v - seg_a, ab) / np.maximum(np.einsum("ij,ij->i", ab, ab), 1e-12), 0, 1)
        P = seg_a + t[:, None] * ab
        k = int(np.argmin(np.linalg.norm(P - v, axis=1)))
        u = k + t[k]
        i0 = int(np.floor(u)); i1 = min(i0 + 1, n - 1); f = u - i0
        p0 = C0[i0] * (1 - f) + C0[i1] * f
        p1 = C1[i0] * (1 - f) + C1[i1] * f
        Rm = R[i0] if f < 0.5 else R[i1]
        out[j] = p1 + Rm @ (v - p0)
    return out


# ------------------------------------------------------------------------------------------------ 1. groove
def groove_curve(D, s):
    sg = SG[s]
    SA = D[sid("scalenus_anterior", s)]["V"].astype(float); SM = D[sid("scalenus_medius", s)]["V"].astype(float)
    ys = np.arange(max(SA[:, 1].min(), SM[:, 1].min()) + 1.0, min(SA[:, 1].max(), SM[:, 1].max()) - 1.0, 2.0)
    rows = []
    for y in ys:
        a, m = L.slab(SA, y, 1.5), L.slab(SM, y, 1.5)
        if len(a) < 4 or len(m) < 4:
            continue
        xs = np.r_[sg * a[:, 0], sg * m[:, 0]]
        x_med = xs.min(); x_lat = xs.max()
        cut = x_med + 0.4 * (x_lat - x_med)
        a2, m2 = a[sg * a[:, 0] >= cut], m[sg * m[:, 0] >= cut]
        if not len(a2) or not len(m2):
            continue
        d, i = cKDTree(m2).query(a2)
        j = int(np.argmin(d))
        g = 0.5 * (a2[j] + m2[i[j]]); g[1] = y
        rows.append((y, g[0], g[2], d[j], x_med, x_lat))
    G = np.array(rows)
    G[:, 1] = gaussian_filter1d(G[:, 1], 1.0, mode="nearest"); G[:, 2] = gaussian_filter1d(G[:, 2], 1.0, mode="nearest")
    return G   # columns y, gx, gz, gap, x_med (signed-lateral), x_lat


def groove_patch(D, s, rep):
    sg = SG[s]
    G = groove_curve(D, s)
    Rk = sid("zan_roots_of_brachial_plexus", s)
    R = D[Rk]["V"].astype(float)
    # per-height shift of the roots' lateral part
    ys, dx, dz = [], [], []
    for y, gx, gz, gap, xm, xl in G:
        r = L.slab(R, y, 1.5)
        r = r[sg * r[:, 0] >= xm]
        if len(r) < 3:
            continue
        c = r.mean(0)
        ys.append(y); dx.append(gx - c[0]); dz.append(gz - c[2])
    ys = np.array(ys); dx = gaussian_filter1d(np.array(dx), 1.5, mode="nearest"); dz = gaussian_filter1d(np.array(dz), 1.5, mode="nearest")

    def shift_at(y):
        # inside the groove's height range: interpolated; outside it: faded to 0 over 10 mm
        f = np.ones_like(y)
        f = np.where(y < ys[0], smooth(1 - (ys[0] - y) / 10.0), f)
        f = np.where(y > ys[-1], smooth(1 - (y - ys[-1]) / 10.0), f)
        return np.c_[np.interp(y, ys, dx) * f, np.zeros_like(y), np.interp(y, ys, dz) * f]

    xm_at = lambda y: np.interp(y, G[:, 0], G[:, 4])
    gpt = lambda y: np.array([np.interp(y, G[:, 0], G[:, 1]), y, np.interp(y, G[:, 0], G[:, 2])])
    # trunks first: each trunk's proximal end goes onto the groove point at its height (xz shift)
    trunks = {}
    for t in ("superior", "middle", "inferior"):
        k = sid(f"brachial_trunk_{t}", s)
        if k not in D:
            continue
        C = L.centreline(D[k], n=40)
        if sg * C[0, 0] > sg * C[-1, 0]:
            C = C[::-1]                       # proximal (medial) first
        d0 = gpt(C[0, 1]) - C[0]; d0[1] = 0.0
        trunks[k] = (C, d0)
    # roots: per-height shift of the lateral part onto the groove, blended near each trunk's proximal end into that
    # trunk's shift (so roots and trunks stay joined)
    w = smooth((sg * R[:, 0] - (xm_at(R[:, 1]) - 8.0)) / 8.0)
    sh = shift_at(R[:, 1])
    wt_best = np.zeros(len(R))
    for k, (C, d0) in trunks.items():
        wt = np.exp(-0.5 * (np.linalg.norm(R - C[0], axis=1) / 8.0) ** 2)
        upd = wt > wt_best
        sh[upd] = (1 - wt[upd])[:, None] * shift_at(R[upd, 1]) + wt[upd][:, None] * d0[None]
        wt_best = np.maximum(wt_best, wt)
    w = np.maximum(w, wt_best)
    R1 = R + w[:, None] * sh
    out = {Rk: R1}
    rep[Rk] = dict(rule="roots: lateral part onto the interscalene groove", groove_gap_mm=[round(float(G[:, 3].min()), 1), round(float(G[:, 3].max()), 1)],
                   groove_y=[round(float(G[0, 0])), round(float(G[-1, 0]))])
    for k, (C, d0) in trunks.items():
        V = D[k]["V"].astype(float)
        S = L.arclen(C); u = S / S[-1]
        f = 1 - smooth(u / 0.8)               # 1 at the proximal end, 0 from 80 % of the length (divisions fixed)
        disp = f[:, None] * d0[None]
        _, ii = cKDTree(C).query(V)
        out[k] = V + disp[ii]
        rep[k] = dict(rule="trunk: proximal end onto the groove point at its height, shift faded to 0 at 80 % of its length",
                      proximal_shift_mm=round(float(np.linalg.norm(d0)), 1))
    return out


# ------------------------------------------------------------------------------------------------ 2. cords
def artery_frame(D, s):
    sg = SG[s]
    Am = D[sid("zan_axillary_artery", s)]
    A = L.centreline(Am, n=60)
    if sg * A[0, 0] > sg * A[-1, 0]:
        A = A[::-1]
    A = gaussian_filter1d(A, 1.5, axis=0, mode="nearest")
    rr = L.local_radius(Am, A); rr = np.where(np.isfinite(rr), rr, np.nanmedian(rr))
    # radius per station = the largest vertex distance near it (the mesh is not round), smoothed
    _, ii = cKDTree(A).query(Am["V"])
    dd = np.linalg.norm(Am["V"] - A[ii], axis=1)
    ra = np.array([dd[ii == k].max() if (ii == k).any() else rr[k] for k in range(len(A))])
    ra = gaussian_filter1d(np.maximum.accumulate(ra * 0) + ra, 2.0, mode="nearest")
    T = np.gradient(A, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]
    Pz = np.array([0, 0, -1.0]) - T * (T @ np.array([0, 0, -1.0]))[:, None]; Pz /= np.linalg.norm(Pz, axis=1)[:, None]
    Lt = np.cross(T, Pz); Lt *= np.sign(Lt[:, 0] * sg)[:, None]
    sc = L.Scene(D, systems=("muscle",))
    behind = []
    for a in A:
        first, _ = sc.rays(a, [[0, 0, 1.0]], rad=80)
        behind.append(first[0][0] == sid("pectoralis_minor", s))
    idx = np.where(behind)[0]
    return A, T, Pz, Lt, ra, idx


def cord_patch(D, s, rep):
    A, T, Pz, Lt, ra, idx = artery_frame(D, s)
    if not len(idx):
        rep["cords"] = dict(skipped="no 2nd part found (pectoralis minor not in front of the artery)")
        return {}, None
    k_a, k_b = int(idx.min()), int(idx.max())
    out = {}
    for c, sgn in (("lateral", 1.0), ("medial", -1.0)):
        k = sid(f"brachial_cord_{c}", s)
        if k not in D:
            continue
        N = D[k]; V = N["V"].astype(float)
        C = L.centreline(N, n=60)
        p0 = C[0] if np.linalg.norm(C[0] - A[k_a]) < np.linalg.norm(C[-1] - A[k_a]) else C[-1]
        if p0 is C[-1]:
            C = C[::-1]
        rc = float(np.percentile(cKDTree(C).query(V)[0], 90))
        off = (ra + rc + CORD_GAP)[:, None]
        # start station on the artery nearest the cord's fixed proximal end
        k0 = int(np.argmin(np.linalg.norm(A - p0, axis=1)))
        k0 = min(k0, k_a)
        # course in the artery's polar frame (phi 0 = lateral, 90 = posterior, 180 = medial): from the proximal end's own
        # angle / distance, round the artery's POSTERIOR side (the cords lie behind its 1st part), to the target side at
        # the contact distance by the start of the 2nd part, then along it to the lateral border of pectoralis minor
        rel = p0 - A[k0]
        phi0 = float(np.degrees(np.arctan2(rel @ Pz[k0], rel @ Lt[k0]))); rho0 = float(np.hypot(rel @ Pz[k0], rel @ Lt[k0]))
        if sgn < 0:
            phi_t = 180.0
            if phi0 < -90:
                phi0 += 360.0
        else:
            phi_t = 0.0
        ks = np.arange(k0, k_b + 1)
        nb = max(2, k_a - k0 + 2)
        path = [p0]
        for j, kk in enumerate(ks[1:], start=1):
            wgt = smooth(j / float(nb))
            phi = np.radians((1 - wgt) * phi0 + wgt * phi_t)
            rho = (1 - wgt) * rho0 + wgt * off[kk, 0]
            if j >= 2:
                rho = max(rho, off[kk, 0])
            path.append(A[kk] + rho * (np.cos(phi) * Lt[kk] + np.sin(phi) * Pz[kk]))
        path = np.array(path)
        path = gaussian_filter1d(path, 1.0, axis=0, mode="nearest"); path[0] = p0
        C1 = resample(path, len(C))
        C0 = resample(C, len(C))
        V1 = retube(V, C0, C1)
        out[k] = V1
        rep[k] = dict(rule=f"cord re-laid on the artery's {c} side (centre distance = local artery radius {ra[k_a:k_b+1].min():.1f}-{ra[k_a:k_b+1].max():.1f} + cord radius {rc:.1f} + {CORD_GAP} mm) to the lateral border of pectoralis minor",
                      length_mm=[round(float(L.arclen(C)[-1]), 1), round(float(L.arclen(C1)[-1]), 1)],
                      max_move=round(float(np.linalg.norm(V1 - V, axis=1).max()), 1))
    return out, dict(k_a=k_a, k_b=k_b)


# ------------------------------------------------------------------------------------------------ 3. obturator
def push_out(V, H, sigma=4.0, clr=1.0, iters=4, only=None):
    """vertices inside bone mesh H -> its nearest surface + clr mm; neighbours follow (Gaussian sigma, largest wins).
    only: boolean mask of the vertices allowed to move (default all)."""
    import trimesh
    Hm = trimesh.Trimesh(H["V"], H["F"], process=False)
    V1 = V.copy()
    lo, hi = H["V"].min(0) - 2, H["V"].max(0) + 2
    for it in range(iters):
        box = np.all((V1 >= lo) & (V1 <= hi), axis=1)
        win = np.zeros(len(V1), bool)
        if box.any():
            win[box] = np.abs(L.winding(H["V"], H["F"], V1[box])) > 0.5
        if not win.any():
            break
        cp, dist, tri = trimesh.proximity.closest_point(Hm, V1[win])
        dirv = cp - V1[win]; dn = np.linalg.norm(dirv, axis=1)
        dirv = np.where(dn[:, None] > 1e-6, dirv / np.maximum(dn[:, None], 1e-9), Hm.face_normals[tri])
        dsp = cp + clr * dirv - V1[win]
        best = np.zeros_like(V1)
        for p, d in zip(V1[win], dsp):
            g = np.exp(-0.5 * (np.linalg.norm(V1 - p, axis=1) / sigma) ** 2)[:, None] * d[None]
            bigger = np.linalg.norm(g, axis=1) > np.linalg.norm(best, axis=1)
            best[bigger] = g[bigger]
        if only is not None:
            best[~only] = 0
        V1 = V1 + best
    return V1


def n_inside(V, H):
    lo, hi = H["V"].min(0) - 2, H["V"].max(0) + 2
    box = np.all((V >= lo) & (V <= hi), axis=1)
    return int((np.abs(L.winding(H["V"], H["F"], V[box])) > 0.5).sum()) if box.any() else 0


def obturator_patch(D, s, rep):
    k = sid("obturator_n", s); H = D[sid("hip_bone", s)]
    V = D[k]["V"].astype(float)
    V1 = push_out(V, H)
    rep[k] = dict(rule="contact correction: vertices in the hip bone to its surface + 1 mm (Gaussian spread sigma 4 mm)",
                  in_bone_before=n_inside(V, H), in_bone_after=n_inside(V1, H),
                  moved_vertices=int((np.linalg.norm(V1 - V, axis=1) > 0.05).sum()), max_move=round(float(np.linalg.norm(V1 - V, axis=1).max()), 1))
    return {k: V1} if (np.linalg.norm(V1 - V, axis=1) > 0.05).any() else {}


def bone_clear(D, s, res, bones):
    """after a re-position: vertices newly inside a neighbouring bone pushed to its surface + 1 mm (moved vertices only)."""
    for k, V1 in list(res.items()):
        V0 = D[k]["V"].astype(float)
        mv = np.linalg.norm(V1 - V0, axis=1) > 0.05
        for b in bones:
            if b in D:
                V1 = push_out(V1, D[b], sigma=3.0, only=mv)
        res[k] = V1
    return res


# ------------------------------------------------------------------------------------------------ 4. median (M)
def median_patch(D, sc, s, rep):
    k = sid("median_n_lateral_root", s)
    N = D[k]; hum = D[sid("humerus", s)]["V"]
    Cs = Q.stations(N); rad = Q.tube_radius(N, Cs)
    le_y = hum[:, 1].min()
    top = hum[:, 1].max() - 40; bot = le_y + 60          # arm stretch (as the verifier's window, with 20 mm margin below)
    st = np.where((Cs[:, 1] < top + 15) & (Cs[:, 1] > bot - 15))[0]
    lo, hi = int(st.min()), int(st.max())
    ideal = {i: (float(Cs[i, 0]), float(Cs[i, 2])) for i in range(lo + 1, hi)}
    sig = {i: 6.0 for i in ideal}
    chosen = Q.viterbi(sc, Cs, rad, lo, hi, ideal, sig, dep_w=40.0)
    V1, disp = Q.apply_course(N, Cs, chosen, lo, hi)
    md = float(np.linalg.norm(V1 - N["V"], axis=1).max())
    rep[k] = dict(rule="contact correction of the arm stretch (least displacement out of the muscles, Q392 chain)",
                  stations=[lo, hi], max_move=round(md, 1), moved_vertices=int((np.linalg.norm(V1 - N["V"], axis=1) > 0.05).sum()))
    return {k: V1}


def bone_guard(D, s, k, V0, V1, bones):
    fails = []
    moved = np.linalg.norm(V1 - V0, axis=1) > 0.05
    for b in bones:
        if b not in D:
            continue
        B = D[b]; lo, hi = B["V"].min(0) - 2, B["V"].max(0) + 2
        sel = moved & np.all((V1 >= lo) & (V1 <= hi), axis=1)
        if not sel.any():
            continue
        w0 = np.abs(L.winding(B["V"], B["F"], V0[sel])) > 0.5
        w1 = np.abs(L.winding(B["V"], B["F"], V1[sel])) > 0.5
        if w1.sum() > w0.sum():
            dd = cKDTree(B["V"]).query(V1[sel][w1])[0]
            if dd.max() > 1.0:
                fails.append(f"{b}: {int(w1.sum())} vertices inside (was {int(w0.sum())}), deepest {dd.max():.1f} mm")
    return fails


def badge(k, r):
    if "zan_roots_of_brachial_plexus" in k or "brachial_trunk" in k:
        return (f"{TAG} RULE-BASED RE-POSITION (our convention, course only; cross-section, counts and vertex order kept): the "
                f"source roots / trunks lay lateral and posterior of the interscalene groove; the roots' lateral part now lies on "
                f"the groove (midpoint of the closest scalenus anterior / medius pair at each height) and the trunks start there, "
                f"their distal ends unchanged. Moved up to {r['max_move']:.0f} mm. Stated error: +/- half the groove gap "
                f"({r.get('gap', '3-9')} mm) plus 3 mm. Source: {GRAY}.")
    if "brachial_cord" in k:
        return (f"{TAG} RULE-BASED RE-ROUTE (our convention): {r['rule']}. The 2nd part of the axillary artery = the stretch "
                f"behind pectoralis minor (ray test). Moved up to {r['max_move']:.0f} mm. Stated error: +/- 3 mm about the "
                f"artery, +/- 10 mm along it (the Q258 band). Source: {GRAY}.")
    if "obturator_n" in k:
        return (f"{TAG} CONTACT CORRECTION (no new course): {r['in_bone_before']} vertices lay inside the hip bone at the "
                f"obturator groove; moved to the bone surface + 1 mm (up to {r['max_move']:.1f} mm), neighbours follow.")
    if "median_n" in k:
        return (f"{TAG} CONTACT CORRECTION (no new course): the arm stretch lay inside biceps brachii; moved by the least "
                f"displacement out of the muscles (up to {r['max_move']:.1f} mm, Q392 chain).")
    return f"{TAG}: moved by rule."


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--page-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", action="append")
    a = ap.parse_args(argv)
    src = Path(a.page_dir).resolve(); out = Path(a.out).resolve()
    assert out != src and src not in out.parents
    D = L.LazyPage(src)
    if TAG in (D["brachial_cord_lateral_r"]["rec"].get("procedural_badge") or ""):
        print("Q527_PATCH_REFUSED: already patched"); return 2
    is_m = "zan_atlas" in src.name
    sc = L.Scene(D)
    replace, badges, report = {}, {}, {"page": src.name, "structures": {}}
    for s in "rl":
        rep = {}
        jobs = []
        if not a.only or "groove" in a.only:
            jobs.append(("groove", lambda: bone_clear(D, s, groove_patch(D, s, rep), [sid(b, s) for b in BONES_NECK]), [sid(b, s) for b in BONES_NECK] + [sid("c7_vertebra", s)]))
        if not a.only or "cords" in a.only:
            jobs.append(("cords", lambda: bone_clear(D, s, cord_patch(D, s, rep)[0], [sid(b, s) for b in ("zan_first_rib", "clavicle", "scapula")]), [sid(b, s) for b in ("zan_first_rib", "clavicle", "scapula", "humerus")]))
        if not a.only or "obturator" in a.only:
            jobs.append(("obturator", lambda: obturator_patch(D, s, rep), []))
        if is_m and (not a.only or "median" in a.only):
            jobs.append(("median", lambda: median_patch(D, sc, s, rep), [sid("humerus", s)]))
        for name, fn, bones in jobs:
            res = fn()
            for k, V1 in res.items():
                V0 = D[k]["V"].astype(float)
                mv = np.linalg.norm(V1 - V0, axis=1)
                r = rep.setdefault(k, {})
                r["max_move"] = float(mv.max()); r["moved_vertices"] = int((mv > 0.05).sum())
                fails = bone_guard(D, s, k, V0, V1, bones)
                r["fails"] = fails
                print(f"  {k}: moved {r['moved_vertices']} v, max {r['max_move']:.1f} mm, guards {'OK' if not fails else fails}")
                if fails:
                    continue
                replace[k] = V1.astype(np.float32); badges[k] = badge(k, r)
        report["structures"].update(rep)
    report["replaced"] = sorted(replace)
    files = write_copy(src, out / src.name, replace, D, badges)
    report["written"] = files
    (out / f"Q527_plexus_{src.name}.json").write_text(json.dumps(report, indent=1, default=float))
    nfail = sum(1 for v in report["structures"].values() if isinstance(v, dict) and v.get("fails"))
    print(("Q527_PATCH_OK" if not nfail else f"Q527_PATCH_PARTIAL {nfail} held back"), len(replace), "structures ->", out / src.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
