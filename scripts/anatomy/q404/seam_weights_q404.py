#!/usr/bin/env python3
"""Q404: one pose binding per skin seam ("the skin is one sheet"), Base · Male / Base · Female.

    python3 scripts/anatomy/q404/seam_weights_q404.py --page-dir DIR --rig RIG0.json --out RIG1.json [--r0 8 --r1 40] [--json REPORT]

The skin is ~250 region meshes (Q334) whose outer border vertices coincide exactly with the neighbour's. The pose rig gives
each piece its own weights; at 692 (Base·F) / 712 (Base·M) of the ~6500 / ~4700 seam groups the members' weights differ (L1/2 >
0.05), and in a pose the coincident vertices go to different places: the seam opens (Base·F lateral thorax | posterior arm: four
vertex pairs per side 150-260 mm apart in abduction 120 / flexion 120 -- the "skin tear in the axilla"; dorsal | plantar toe
pieces, wrist, ankle, umbilical seams: the "seams on toes / finger bases").

Rule (display rule of this project, no anatomy source; the technique is weight smoothing for linear / dual-quaternion skinning,
cf. Baran & Popovic, SIGGRAPH 2007 "Automatic rigging and animation of 3D characters", heat-diffusion weights; Jacobson et al.,
SIGGRAPH 2011, bounded biharmonic weights -- smooth weights are what keep a skinned surface fold-free):
  1. every seam group (skin vertices of different pieces within 0.05 mm at rest) takes ONE dense weight vector: the mean of its
     members' weights (rigid pieces count with their one segment);
  2. each piece carries its own change (mean - own) into its interior, faded: for a vertex v of the piece,
        dW(v) = sum_j k_j g_j dW_j / sum_j k_j,   k_j = 1 / (d_j^2 + 0.01),   g_j = (1 - (d_j / R_j)^2)^2 (0 beyond R_j),
        R_j = R0 + R1 x |dW_j|_1 / 2   (mm; a large change is spread wider)
     over the piece's K = 8 nearest seam vertices j (rest positions; seam vertices that already agree are anchors with dW = 0, so
     a seam that was right stays right). At a seam vertex dW is exactly its own change.
  3. weights clipped at 0, renormalised; the viewer's 3-influence quantisation (rig_weights_q392.quant3) is the same for every
     member of a group (same vector), so the members pose to the same point; the pose-space correctives (Q403) already give
     every member of a group the same rest-space offset.
Rest pose untouched (weights do not move rest vertices). Every other structure's bytes are kept. Judged with the Q401 fold /
tear guard, the Q394 census and the q384 / attachment verifiers (docs/Q404_anatomy_final.md).
"""
from __future__ import annotations

import argparse, json, sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
for _p in ("q394", "q384", "q241", "q398", "q392", "q402", "q403"):
    sys.path.insert(0, str(HERE.parent / _p))
import under_skin_q394 as U  # noqa: E402
import rig_q398 as RQ  # noqa: E402
import rig_weights_q392 as R  # noqa: E402
import helper_rig_q402 as H  # noqa: E402
import psd_q403 as P3  # noqa: E402

KNN = 8
TOL = 0.05


def solve(pg, W, nseg, r0, r1, skip=None, log=print):
    """-> {structure index: new dense (nv, nseg)}, report"""
    groups = P3.seam_groups(pg, TOL)
    D = {k: RQ.dense_of(W[pg.idx[k]], len(pg.V[k]), nseg) for k in pg.skin_ids}
    anchors = {}          # piece -> (vertex ids, dW)
    n_bad = 0; worst = 0.0
    for ks, vs in groups:
        ws = np.array([D[k][v] for k, v in zip(ks, vs)])
        mean = ws.mean(0)
        dev = np.abs(ws - mean).sum(1) / 2
        if skip is not None and any(skip.search(k) for k in ks):     # seams left as they are (measured: re-binding uncovers tissue there)
            dev[:] = 0
            mean = None
        if dev.max() > 1e-4:
            n_bad += 1; worst = max(worst, float(np.abs(ws[:, None] - ws[None]).sum(2).max() / 2))
        for (k, v), w, dv in zip(zip(ks, vs), ws, dev):
            a = anchors.setdefault(k, ([], []))
            a[0].append(v); a[1].append((mean - w) if (mean is not None and dv > 1e-4) else np.zeros(nseg))
    new = {}
    rep = dict(groups=len(groups), groups_changed=n_bad, worst_seam_L1_half=round(worst, 3), pieces=[])
    for k, (vi, dW) in anchors.items():
        vi = np.asarray(vi); dW = np.asarray(dW)
        mag = np.abs(dW).sum(1) / 2
        if mag.max() <= 1e-4:
            continue
        V = pg.V[k]
        Rj = r0 + r1 * mag
        kk = min(KNN, len(vi))
        d, j = cKDTree(V[vi]).query(V, k=kk)
        d = d.reshape(len(V), kk); j = j.reshape(len(V), kk)
        kw = 1.0 / (d * d + 0.01)
        g = np.clip(1 - (d / Rj[j]) ** 2, 0, None) ** 2
        dv = np.einsum("vk,vks->vs", kw * g, dW[j]) / kw.sum(1, keepdims=True)
        # a seam vertex gets exactly its own change (several members of one piece can coincide: the same group -> same change)
        dv[vi] = dW
        Wn = np.clip(D[k] + dv, 0, None)
        Wn /= np.maximum(Wn.sum(1, keepdims=True), 1e-12)
        ch = np.abs(Wn - D[k]).sum(1) / 2
        new[pg.idx[k]] = Wn
        rep["pieces"].append(dict(id=k, vertices=int(len(V)), changed=int((ch > 0.01).sum()), max_change=round(float(ch.max()), 3)))
    log(f"Q404 seams {pg.d.name}: {len(groups)} seam groups, {n_bad} re-bound (worst L1/2 {worst:.2f}); {len(new)} skin pieces, "
        f"{sum(p['changed'] for p in rep['pieces'])} vertices change > 0.01")
    return new, rep


def harmonic(pg, W, nseg, new, tear=0.3, rz=60.0, fix=None, skip=None, log=print):
    """seams that TEAR (members differ by L1/2 > tear): the weights of every skin vertex within rz mm (rest) of such a seam are
    re-solved as a harmonic field over the welded skin (all pieces; coincident seam vertices are one node; edge weight 1 / length),
    with the vertices just outside the zone fixed (Dirichlet) -- the smoothest field that meets the surrounding binding, one value
    per seam node (Baran & Popovic 2007 diffuse weights the same way). `new` (fade-rule result) is the start for the boundary."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.linalg import spsolve
    ks = pg.skin_ids
    off = np.cumsum([0] + [len(pg.V[k]) for k in ks]); N = off[-1]
    X = np.vstack([pg.V[k] for k in ks])
    D = np.vstack([new[pg.idx[k]] if pg.idx[k] in new else RQ.dense_of(W[pg.idx[k]], len(pg.V[k]), nseg) for k in ks])
    D0 = np.vstack([RQ.dense_of(W[pg.idx[k]], len(pg.V[k]), nseg) for k in ks])
    par = np.arange(N)
    pr = cKDTree(X).query_pairs(TOL, output_type="ndarray")
    own = np.repeat(np.arange(len(ks)), np.diff(off))
    pr = pr[own[pr[:, 0]] != own[pr[:, 1]]]
    def f(a):
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a
    for a, b in pr:
        ra, rb = f(a), f(b)
        if ra != rb:
            par[ra] = rb
    root = np.array([f(a) for a in range(N)])
    # tearing seam points (original weights)
    tears = []
    for a, b in pr:
        if skip is not None and (skip.search(ks[own[a]]) or skip.search(ks[own[b]])):
            continue
        if np.abs(D0[a] - D0[b]).sum() / 2 > tear:
            tears.append(X[a])
    if not tears:
        return new, dict(tear_points=0)
    tears = np.array(tears)
    zone = cKDTree(tears).query(X)[0] < rz
    nodes, inv = np.unique(root, return_inverse=True)
    nz = np.zeros(len(nodes), bool); np.logical_or.at(nz, inv, zone)
    E = np.vstack([np.stack([pg.F[k][:, a], pg.F[k][:, b]], 1) + off[i] for i, k in enumerate(ks) for a, b in ((0, 1), (1, 2), (2, 0))])
    L = np.linalg.norm(X[E[:, 0]] - X[E[:, 1]], axis=1)
    e = inv[E]; ok = e[:, 0] != e[:, 1]; e = e[ok]; w = 1.0 / np.maximum(L[ok], 0.05)
    n = len(nodes)
    # node values: mean of members (the fade rule already made seam members equal)
    cnt = np.bincount(inv, minlength=n).astype(float)
    Xn = np.zeros((n, nseg)); np.add.at(Xn, inv, D); Xn /= cnt[:, None]
    if fix:
        import re
        rx = re.compile(fix)
        fm = np.concatenate([np.full(len(pg.V[k]), bool(rx.search(k))) for k in ks])
        nf = np.zeros(n, bool); np.logical_or.at(nf, inv, fm)
        nz &= ~nf
        # a node with a member of a fixed piece keeps that member's ORIGINAL weights (the fixed side is not re-bound)
        Xn[inv[fm]] = D0[fm]
    I = np.where(nz)[0]; mapI = -np.ones(n, int); mapI[I] = np.arange(len(I))
    A = coo_matrix((np.r_[w, w], (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(n, n)).tocsr()
    deg = np.asarray(A.sum(1)).ravel()
    AII = A[I][:, I]; AIB = A[I][:, ~nz]
    from scipy.sparse import diags
    Lii = diags(deg[I]) - AII
    cols = np.where(np.abs(Xn[nz]).sum(0) + np.abs(AIB @ Xn[~nz]).sum(0) > 0)[0]
    rhs = AIB @ Xn[~nz][:, cols]
    has_b = np.asarray(AIB.sum(1)).ravel() > 0
    sol = np.zeros((len(I), len(cols)))
    from scipy.sparse.csgraph import connected_components
    nc, lab = connected_components(AII, directed=False)
    for c in range(nc):          # a component of the zone with no fixed neighbour keeps its values
        m = lab == c
        if not has_b[m].any():
            sol[m] = Xn[I[m]][:, cols]; continue
        mi = np.where(m)[0]
        sol[mi] = np.asarray(spsolve(Lii[mi][:, mi].tocsc(), np.asarray(rhs)[mi])).reshape(len(mi), len(cols))
    Xn2 = Xn.copy(); Xn2[I[:, None], cols[None]] = np.clip(sol, 0, None)
    Xn2 /= np.maximum(Xn2.sum(1, keepdims=True), 1e-12)
    Dn = Xn2[inv]
    changed = 0
    for i, k in enumerate(ks):
        sl = slice(off[i], off[i + 1])
        if zone[sl].any():
            new[pg.idx[k]] = Dn[sl]; changed += 1
    log(f"Q404 harmonic {pg.d.name}: {len(tears)} tearing seam pairs, zone {int(zone.sum())} skin vertices ({changed} pieces), rz {rz} mm")
    return new, dict(tear_points=len(tears), zone_vertices=int(zone.sum()), rz=rz)


def check(pg, new, W, nseg, skip=None):
    """every seam group: identical quantised weights after the change"""
    groups = P3.seam_groups(pg, TOL)
    Q = {}
    for k in pg.skin_ids:
        Dk = new.get(pg.idx[k])
        if Dk is None:
            Dk = RQ.dense_of(W[pg.idx[k]], len(pg.V[k]), nseg)
        top, q = R.quant3(Dk)
        Q[k] = (top, q)
    bad = 0
    for ks, vs in groups:
        if skip is not None and any(skip.search(k) for k in ks):
            continue
        sets = {tuple(sorted((int(t), int(w)) for t, w in zip(Q[k][0][v], Q[k][1][v]) if w > 0)) for k, v in zip(ks, vs)}
        bad += len(sets) > 1
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--page-dir", required=True)
    ap.add_argument("--rig", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--r0", type=float, default=8.0)
    ap.add_argument("--r1", type=float, default=40.0)
    ap.add_argument("--json")
    ap.add_argument("--rz", type=float, default=0.0, help="harmonic re-solve within RZ mm of tearing seams (0: off)")
    ap.add_argument("--tear", type=float, default=0.3)
    ap.add_argument("--skip", help="regex of skin pieces whose seams are not re-bound (and are no tear source)")
    ap.add_argument("--fix", help="regex of skin pieces whose weights stay (their seam nodes are fixed values of the harmonic solve)")
    a = ap.parse_args(argv)
    pg = U.Page(a.page_dir, a.rig, None)
    rig, W, _ = pg.rig()
    src = json.loads(Path(a.rig).read_text(encoding="utf-8"))
    rig2 = src["rig"]
    nseg = len(rig2["segs"])
    import re
    sk = re.compile(a.skip) if a.skip else None
    new, rep = solve(pg, W, nseg, a.r0, a.r1, sk)
    if a.rz > 0:
        new, rep["harmonic"] = harmonic(pg, W, nseg, new, a.tear, a.rz, a.fix, sk)
        rep["harmonic"]["fix"] = a.fix
    bad_groups = check(pg, new, W, nseg, sk)
    info = dict(rule="one pose binding per skin seam (scripts/anatomy/q404/seam_weights_q404.py; docs/Q404_anatomy_final.md)",
                source="weight smoothing for skinning: Baran & Popovic SIGGRAPH 2007; Jacobson et al. SIGGRAPH 2011 (technique); "
                       "mean-at-the-seam and the fade radius are this project's display convention",
                r0=a.r0, r1=a.r1, harmonic=rep.get("harmonic"), skip=a.skip, groups=rep["groups"], groups_rebound=rep["groups_changed"],
                pieces=len(new), seam_groups_still_split=bad_groups)
    rig2 = dict(rig2); rig2["q404"] = info
    mism = H.write_rig(src, rig2, pg, W, new, a.out, rig2.get("q402"))
    # write_rig sets rig["q402"] = its info argument; keep q402 as it was and add q404
    out = json.loads(Path(a.out).read_text(encoding="utf-8")); out["rig"]["q404"] = info
    Path(a.out).write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    if a.json:
        Path(a.json).write_text(json.dumps(rep, indent=1) + "\n")
    print(f"Q404_SEAMS {'OK' if not mism and not bad_groups else 'MISMATCH'} {pg.d.name}: {len(new)} pieces re-encoded, "
          f"seam groups still split {bad_groups}, encode mismatches {mism} -> {a.out}")
    return 0 if not mism and not bad_groups else 1


if __name__ == "__main__":
    sys.exit(main())
