#!/usr/bin/env python3
"""Q569 late knee pass: everything that crosses the knee stays under the posed skin at knee 90-140, hip 0-90 (Base · Male / Base · Female).

    python3 scripts/anatomy/q569/knee_under_skin_q569.py base_m|base_f --page-dir DIR --rig IN.json --out OUT.json [--cache DIR] [--json REP] [--start RIG]

--start: a rig with these records already solved, whose knee skin is the same as IN's (checked); its offsets are the first guess, and are
tested and polished on IN (an hour instead of four).

Runs on ANY rig that carries the knee rounds (Q543 or later) and only appends one-dof knee correctives (knee_<s>_q569s = skin,
knee_<s>_q569 = tissue): every earlier weight and corrective is kept byte for byte (checked before writing). Idempotent (rig["q569"]).

Cause (measured, Q569 report): behind the bent knee the SKIN is pressed inwards, the tissue is not pushed out. Calf skin 35-85 mm below the
knee axis takes a share of the thigh's turn through its blended weights and sinks ~10 mm forward / 8 mm down into the calf, while the
gastrocnemius stays exactly with the tibia; the thigh skin sinks 13-21 mm into the thigh. The two skin walls do not touch there: the free
gap over the vertices that come out is 5-25 mm (median). That agrees with measured thigh-calf contact, which begins near 130 deg of flexion
(Zelle 2007, doi 10.1016/j.clinbiomech.2007.03.009) or 121 deg in males (Kingston & Acker 2018, doi 10.1016/j.jbiomech.2017.11.022).
Rule (rule-based / our convention, not anatomy; no measured soft-tissue displacement is claimed), at every node, sides apart:
  A skin    where a tissue vertex, or the centroid / an edge midpoint of a tissue face, lies outside the posed skin (q394 test) and did not
            at rest, the skin that lies over that point at rest is raised until it covers it by GAP mm, outwards (its posed normal plus
            TANG of the sideways way back to where it would be if it went with the muscle under it); neighbours follow within RS mm
            (rest distance); a vertex goes at most that way back + EXTRA mm. Muscles are tested as the page shows them too (q505 rule).
            A skin wall moves at most WALL (3/4) of the distance to the wall facing it less 0.3 mm; every round is checked for faces that turned
            over or went through the facing wall, and the skin goes back there.
            At the end the lift is lowered wherever the page would show more than MORE (2) skin faces more than before turned over (the test
            of the q401 / q404 guard) or inside the facing wall, at the nodes and half-way between them.
            Inner and outer sheet move together (thickness kept); coincident vertices of two skin pieces get one offset (seams closed).
  B tissue  only what A leaves, because the two walls meet there (real thigh-calf contact): each structure is pressed in under the skin,
            by at most 2.5, 5 or 8 mm (the smallest that does it) - attachments held on their footprint, bones respected.
  steady    nodes are solved in order; a correction that would change faster than 0.4 (skin) / 0.38 (tissue) mm per degree begins earlier.
Error: solved at the nodes, linear between them; what is left is in rig["q569"]["left"]."""
from __future__ import annotations

import argparse
import base64
import gc
import hashlib
import json
import pickle
import shutil
import sys
import tempfile
import zlib
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
for p in ("q401", "q543", "q505", "q403"):
    sys.path.insert(0, str(HERE.parent / p))
import knee_late_q543 as L  # noqa: E402
import verify_bulge_q505 as BU  # noqa: E402

G, KQ = L.G, L.KQ
import under_skin_q394 as U  # noqa: E402

ZERO = 70.0                     # deg: no correction up to here
NODES = [90.0 + 5 * i for i in range(8)] + [127.5, 130.0, 132.5, 135.0, 137.5, 140.0]
NODES_B = [float(x) for x in L.SKIN_NODES]; ZERO_B = 85.0
HIPS_A = (0, 90)
REACH = 200.0                   # mm from the knee centre: tissue looked at; skin corrected only within HOLD
HOLD, FADE = 170.0, 40.0        # mm: the skin lift fades to 0 over FADE mm towards HOLD from the knee centre
GAP = 0.6                       # mm of skin over the tissue after the lift
RS, SMOOTH, KF = 28.0, 18.0, 12   # mm: reach of a request (the skin mesh has ~10-mm edges), smoothing of the way back; muscle vertices per skin vertex
NB, EXTRA = 5.0, 2.0             # mm: weight of the outward normal in the direction; a skin vertex goes at most the way back + EXTRA
CROSS = 25.0                    # mm: a vertex behind the facing wall by less than this counts as overlapping it
SLOPE = 0.5                     # mm/mm: steepest change of a limit along the skin
TANG, GAIN = 0.3, 0.5           # share of the sideways part of the way back; share of a request answered per round
KEEP = 0.9                      # share of the last node's field a node starts from
STEP = 1.0                      # mm per degree, while solving from node to node
EASE_A, EASE_B = 0.4, 0.38      # mm per degree, final: skin / tissue; a larger change is started earlier (ease())
MORE, SETTLE = 2, 20            # skin faces more than in the rig in that may be turned over / inside the facing wall at any angle; most rounds to get there
VOL, VOL_END = 0.018, 0.019     # largest change of a muscle's volume, while solving / at the end (the limit of the verifiers is 2 %)
FAR = 18.0                      # mm: a point further than this from every skin vertex (mesh ~10 mm) is not just outside the skin
IT = 16
WALL = 0.75                     # share of the free distance to the facing wall that one wall may use
TRACE = None                    # for study: called every round
CAPS, GAP_B, IT_B = (2.5, 5.0, 8.0), 0.5, 20   # mm: largest move of a tissue vertex (the smallest that does it); cover; rounds

# tries of a node, in order: (cap, vertices before face points, share of the last node's field to start from); from the 4th on only while a vertex is out
TRIES = [(c, False, L.RELAX) for c in CAPS] + [(c, True, L.RELAX) for c in CAPS] + [(c, True, s) for s in (1.0, 0.0) for c in CAPS[1:]]


def smooth_edge(d):
    t = np.clip((HOLD - d) / FADE, 0.0, 1.0)
    return t * t * (3 - 2 * t)


class Side:
    """the structures of one knee"""

    def __init__(self, rg, sd):
        self.rg, self.sd = rg, sd; J = self.J = rg.J["knee_" + sd]; M0 = rg.M({})
        self.skins = [x["id"] for x in rg.S if x["sys"] == "skin"]
        self.ids, self.near, self.ro = [], {}, {}
        for x in rg.S:
            i = x["id"]
            if x["sys"] in ("skin", "bone") or i not in rg.V or not i.endswith("_" + sd) or rg.W[x["idx"]][0] == "rigid":
                continue
            n = np.linalg.norm(rg.V[i] - J, axis=1) < REACH
            if n.any():
                self.ids.append(i); self.near[i] = n
        pts = np.vstack([np.asarray(rg.V[i], np.float32).astype(float) for i in self.skins])
        lab = [(i, v) for i in self.skins for v in range(len(rg.V[i]))]; tree = (cKDTree(pts), lab)
        sysm = {x["id"] for x in rg.S if x["sys"] == "muscle"}
        self.rule = {i: o for i in self.ids if i in sysm for o in [BU.prep(rg.V[i], tree)] if o is not None}
        self.rest = {i: rg.posed(i, M0) for i in self.ids}

    def rest_out(self, E, sid, R0):
        """points of a structure that lie outside the skin at rest already (the source's own overlap: not ours to correct)"""
        if sid not in self.ro:
            self.ro[sid] = out_of(E, "rest", R0)
        return self.ro[sid]

    def shown(self, sid, P, SK):
        """the vertices as the page draws them: with the q505 thickening rule (None: the rule does not change this muscle)"""
        o = self.rule.get(sid)
        if o is None:
            return None
        p, s = BU.replica(o, P, SK)
        return None if abs(s - 1) < BU.BULGE["eps"] else p


def points(side, sid, P):
    """(points, corner vertices per point) : the vertices and the face points of a structure near the knee"""
    f = np.asarray(side.rg.by[sid]["f"], int); f = f[side.near[sid][f].all(1)]; n = np.where(side.near[sid])[0]
    return np.vstack([P[n], L.face_points(P, f).reshape(-1, 3)]) if len(f) else P[n]


def follow(side, M, V0, V, sel):
    """where each skin vertex would be if it went with the muscle under it: the rigid motions of the KF nearest muscle vertices (rest
    distance), averaged, then smoothed over SMOOTH mm of skin -> displacement from the posed skin (0 outside sel)"""
    rg = side.rg
    if not hasattr(side, "mus"):
        m = [i for i in side.ids if rg.by[i]["sys"] == "muscle"]
        side.mus = m; side.mt = cKDTree(np.vstack([side.rest[i][side.near[i]] for i in m])); side.nn = {}
    P = np.vstack([rg.posed(i, M)[side.near[i]] for i in side.mus]); T = np.vstack([rg.turn(i, M)[side.near[i]] for i in side.mus])
    R = np.vstack([side.rest[i][side.near[i]] for i in side.mus]); D = np.zeros_like(V)
    d, q = side.mt.query(V0[sel], k=KF); w = 1 / np.maximum(d, 2.0) ** 2; w /= w.sum(1, keepdims=True)
    y = np.einsum("nkij,nkj->nki", T[q], V0[sel][:, None] - R[q]) + P[q]
    D[sel] = (w[..., None] * y).sum(1) - V[sel]
    tr = cKDTree(V0[sel]); out = np.zeros_like(D)
    for k, nb in zip(sel, tr.query_ball_point(V0[sel], SMOOTH)):
        g = (1 - (np.linalg.norm(V0[sel][nb] - V0[k], axis=1) / SMOOTH) ** 2) ** 2; out[k] = (g[:, None] * D[sel][nb]).sum(0) / g.sum()
    return out


def inside(V, F, far, X):
    """q394 five-ray vote, faces outside F (which do not move) counted before in `far`"""
    return sum((f + U._axis_hits(V, F, X, ax, sg)) % 2 == 0 for f, (ax, sg) in zip(far, U.RAYS)) < 3


def skin_follow(side, E, a, prev):
    """-> (rest-space offsets of every skin vertex of the page, report row); prev = (last node's angle, its share field, its offsets)"""
    rg, sd = side.rg, side.sd; pg = E.pg; rs = E.sk["rest"].outer; V0 = rs.V; nV = len(V0)
    if not hasattr(side, "grp"):
        import psd_q403 as P3
        off = dict(zip(pg.skin_ids, np.cumsum([0] + [len(pg.V[k]) for k in pg.skin_ids])))
        side.off = off; side.grp = [np.array([off[k] + int(v) for k, v in zip(ks, vs)]) for ks, vs in P3.seam_groups(pg)]
        side.edge = smooth_edge(np.linalg.norm(V0 - side.J, axis=1)); side.sel = np.where(side.edge > 0)[0]
        side.grp = [g for g in side.grp if side.edge[g].any()]; side.stree = cKDTree(V0)
    sel = side.sel; row = dict(out=0, out_shown=0, structures={}); cap = np.full(nV, 1e9); work = []; Dr = None
    for h in HIPS_A:
        M = rg.M(L.pose_of(sd, h, a)); o = E.sk[L.state(h, a)].outer; V = o.V
        fl = np.where(np.linalg.norm(V0[o.F].mean(1) - side.J, axis=1) < HOLD + 20)[0]; F = o.F[fl]; N = o.N[fl]
        T = np.vstack([rg.turn(k, M) for k in pg.skin_ids])
        outer = np.zeros(nV, bool); outer[np.unique(F)] = True; side.outer = outer; u = np.where(outer & (side.edge > 0))[0]
        n = np.zeros((nV, 3))
        for k in range(3):
            np.add.at(n, F[:, k], N)
        for g in side.grp:
            n[g] = n[g].sum(0)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        if Dr is None:                                 # direction of each vertex, kept in its own rest frame for all hip angles: the way
            D = follow(side, M, V0, V, sel)            # back to the muscle without its inward part, plus the outward normal (weight NB mm)
            dn = (D * n).sum(1)[:, None]; D = TANG * (D - dn * n) + np.maximum(dn, 0) * n; lim = (np.linalg.norm(D, axis=1) + EXTRA) * side.edge
            D = D + NB * n; Dr = np.einsum("nji,nj->ni", T, D)
            for g in side.grp:
                Dr[g] = Dr[g].mean(0); lim[g] = lim[g].min()
            Dr /= np.maximum(np.linalg.norm(Dr, axis=1, keepdims=True), 1e-9)
        D = np.einsum("nij,nj->ni", T, Dr)
        C0 = V0[F].mean(1); tr = cKDTree(V[F].mean(1))
        for i, nb in zip(u, tr.query_ball_point(V[u], 50.0)):           # towards a facing wall: at most half the distance to it
            nb = np.asarray(nb, int)
            if len(nb):
                nb = nb[(np.linalg.norm(C0[nb] - V0[i], axis=1) > 25) & (N[nb] @ n[i] < -0.2)]
            if len(nb):
                q = U.closest_on_tris(np.repeat(V[i][None], len(nb), 0), V[F[nb, 0]], V[F[nb, 1]], V[F[nb, 2]]) - V[i]
                d = np.linalg.norm(q, axis=1); m = int(d.argmin()); go = (q @ D[i]) / np.maximum(d, 1e-6)
                if d[m] < CROSS and q[m] @ N[nb[m]] > 0:                # already behind the facing wall (the two skins overlap there)
                    cap[i] = 0.0
                elif ((go > 1e-3) & (q @ n[i] > 0)).any():
                    k = (go > 1e-3) & (q @ n[i] > 0); cap[i] = min(cap[i], max(0.0, float(((WALL * d[k] - 0.3) / go[k]).min())))
        SK = {k: V[side.off[k]: side.off[k] + len(pg.V[k])] for k in pg.skin_ids}
        loc = U.Sheet(V, F, np.zeros(len(F), int)); pts, rst = [], []
        for sid in side.ids:
            P = rg.posed(sid, M); R0 = points(side, sid, side.rest[sid])
            for kind, Q in (("out", P), ("out_shown", side.shown(sid, P, SK))):
                if Q is None:
                    continue
                X = points(side, sid, Q); d = loc.vtree.query(X)[0]; c = np.where(d < 45)[0]
                if len(c):
                    c = c[loc.query(X[c])[0] > -2.0]
                if not len(c):
                    continue
                c = c[~side.rest_out(E, sid, R0)[c]]; st = E.test(L.state(h, a), X[c]) if len(c) else None
                if st is None:
                    continue
                c = c[st[0] | (st[1] < 0)]                  # not the points the ray test knows to be inside although the nearest face says out
                pts.append(X[c]); rst.append(R0[c]); k = int(st[0].sum()); row[kind] += k
                if k:
                    row["structures"][sid] = max(row["structures"].get(sid, 0), k)
        X = np.vstack(pts) if pts else np.zeros((0, 3)); pf = E.sk[L.state(h, a)].parity_F; mv = (side.edge[pf] > 0).any(1)
        far = [U._axis_hits(V, pf[~mv], X, ax, sg) for ax, sg in U.RAYS] if len(X) else None
        C = V[F].mean(1) + 0.3 * N; fc = [U._axis_hits(V, pf[~mv], C, ax, sg) for ax, sg in U.RAYS]; old = inside(V, pf[mv], fc, C)
        work.append((h, T, V, F, X, np.vstack(rst) if rst else X, pf[mv], far, N, fc, old))
    cap = np.minimum(cap, lim)
    for g in side.grp:
        cap[g] = cap[g].min()
    u = np.where(side.outer & (side.edge > 0))[0]; cap[u] = np.min(cap[u][None] + SLOPE * np.linalg.norm(V0[u][:, None] - V0[u][None], axis=2), 1)
    for g in side.grp:
        cap[g] = cap[g].min()
    # an inner-sheet vertex goes with the outer vertex over it
    u_ = np.where(side.outer & (side.edge > 0))[0]; u = np.where(side.outer)[0]; pair = u[cKDTree(V0[u]).query(V0)[1]]; cap = cap[pair]; Dr = Dr[pair]
    al = np.zeros(nV) if prev[1] is None else np.minimum(KEEP * prev[1], cap); tu = cKDTree(V0[u]); best = None

    def shift(al):
        x = Dr * al[:, None]
        if prev[2] is not None or prev[1] is None:
            x0 = prev[2] if prev[2] is not None else np.zeros_like(x); d = x - x0; m = np.linalg.norm(d, axis=1, keepdims=True)
            x = x0 + d * np.minimum(1.0, STEP * (a - prev[0]) / np.maximum(m, 1e-9))
        return np.round(x / G.UNIT) * G.UNIT

    for it in range(IT):
        x = shift(al); add = np.zeros(nV); worst = 0.0; n_left = n_bad = 0; bad = np.zeros(nV, bool)
        for h, T, V, F, X, R0, pf, far, N, fc, old in work:
            Vn = V + np.einsum("nij,nj->ni", T, x); nn = np.cross(Vn[F[:, 1]] - Vn[F[:, 0]], Vn[F[:, 2]] - Vn[F[:, 0]]); nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9)
            bf = F[((nn * N).sum(1) < 0.1) | (inside(Vn, pf, fc, Vn[F].mean(1) + 0.3 * nn) & ~old)]; n_bad += len(bf)      # faces turned over or through the facing wall
            bad[np.unique(bf)] = True
            if len(bf):                                # and the wall that came over them: the lifted vertices next to them in the pose
                k = np.unique(np.concatenate(cKDTree(Vn[u_]).query_ball_point(Vn[bf].mean(1), 12.0)).astype(int)); k = u_[k]; bad[k[al[k] > 0]] = True
            if not len(X):
                continue
            s = U.Sheet(Vn, F, np.zeros(len(F), int)).query(X)[0]; z = np.where(s > 0)[0]
            if len(z):                                 # nearest-face sign alone misreads points deep in the fold: the q394 ray test decides
                z = z[sum((f[z] + U._axis_hits(Vn, pf, X[z], ax, sg)) % 2 == 0 for f, (ax, sg) in zip(far, U.RAYS)) >= 3]
            n_left += len(z); worst = max(worst, float(s[z].max()) if len(z) else 0.0)
            if len(z):
                d, q = tu.query(R0[z], k=4)
                for dd, qq, ss in zip(d, q, s[z]):     # the skin that lies over the point at rest
                    for k in qq[dd < dd[0] + 12]:
                        add[u[k]] = max(add[u[k]], min(1.5, GAIN * (ss + GAP)))
        if TRACE is not None:
            TRACE(it, n_bad, n_left, al, bad)
        if best is None or (n_bad, n_left, worst) < best[:3]:
            best = (n_bad, n_left, worst, al.copy(), x)
        if (not add.any() and not n_bad) or it == IT - 1:
            break
        if n_bad:                                      # there the skin goes back, and stays back, by a fifth per round
            k = np.where(bad)[0]; k = np.unique(np.concatenate([k, pair[k]])); cap[k] = np.minimum(cap[k], 0.8 * al[k] - 0.1).clip(0)
            k = u_[np.isin(u_, k)]; cap[u_] = np.minimum(cap[u_], np.min(cap[k][None] + SLOPE * np.linalg.norm(V0[u_][:, None] - V0[k][None], axis=2), 1)) if len(k) else cap[u_]
            for g in side.grp:
                cap[g] = cap[g].min()
            cap = cap[pair]; al = np.minimum(al, cap)
        fld = np.zeros(nV)
        src = np.where(add > 0)[0]
        for v_, nb in zip(src, side.stree.query_ball_point(V0[src], RS)):
            nb = np.asarray(nb); d = np.linalg.norm(V0[nb] - V0[v_], axis=1); fld[nb] = np.maximum(fld[nb], (1 - (d / RS) ** 2) ** 2 * add[v_])
        new = np.minimum(al + fld, cap)
        for g in side.grp:                             # one lift for the coincident vertices of a seam
            new[g] = new[g].min()
        if np.abs(new - al).max() < 0.02 and not n_bad:
            break
        al = new
    n_bad, n_left, worst, al, x = best
    row.update(rounds=it, walls_crossed=n_bad, left=n_left, left_mm=round(max(worst, 0.0), 2), max_mm=round(float(np.linalg.norm(x, axis=1).max()), 2))
    return x, al, row


def ease(nodes, X, rate, walls=False):
    """{angle: offsets} with no vertex changing faster than `rate` mm per degree. A correction that grows too fast is begun earlier. One
    that shrinks too fast: walls=False (tissue) lets it go later, so the vertex stays deeper under the skin; walls=True (skin) ends it
    earlier, because a shrinking lift is the facing wall closing in"""
    N = [np.linalg.norm(X[a], axis=1) for a in nodes]; Y = [X[a].copy() for a in nodes]

    def pull(i, j, k):                         # node i moves towards node j where k, as far as the rate asks
        d = Y[i] - Y[j]; n = np.linalg.norm(d, axis=1); lim = rate * abs(nodes[i] - nodes[j]); k = k & (n > lim)
        Y[i][k] = Y[j][k] + d[k] * (lim / n[k])[:, None]; N[i] = np.linalg.norm(Y[i], axis=1)
    for i in range(len(nodes) - 2, -1, -1):
        pull(i, i + 1, np.ones(len(N[i]), bool) if walls else N[i + 1] >= N[i])
    if not walls:
        for i in range(1, len(nodes)):
            pull(i, i - 1, N[i] < N[i - 1])
        for i in range(len(nodes) - 2, -1, -1):    # where the direction turned as well: the rate holds everywhere
            pull(i, i + 1, np.ones(len(N[i]), bool))
    return dict(zip(nodes, Y))


def append(src, cors, tag):
    """append knee correctives to a rig source (in place); earlier bytes and entries are checked to be unchanged"""
    import psd_q403 as P3
    new, blob = P3.pack(cors, unit=G.UNIT); c0 = zlib.decompress(base64.b64decode(src["corrective_zlib_b64"])); old = bytearray(c0)
    while len(old) % 4:
        old.append(0)
    for c in new:
        for e in c["ent"]:
            e[2] += len(old)
    src["rig"]["correctives_1d"] = list(src["rig"]["correctives_1d"]) + new; final = bytes(old) + blob
    assert final[:len(c0)] == c0, "earlier correctives changed"
    src["corrective_zlib_b64"] = base64.b64encode(zlib.compress(final, 9)).decode("ascii")
    return len(blob)


def entry(off, nv):
    m = np.max([np.abs(o).max(1) for o in off.values()], 0) > G.UNIT / 2
    return (np.where(m)[0], {n: o[m] for n, o in off.items()}) if m.any() else None


def free(rg):
    """the decoder keeps the unpacked correctives of every rig it has seen: those of finished evaluators are let go, the working rig's stay
    (without them a rig is posed uncorrected, and no error is raised)"""
    for k in [k for k, v in G.R._COR.items() if v[0] is not rg.rig]:
        del G.R._COR[k]
    gc.collect(); assert id(rg.rig) in G.R._COR or not rg.rig.get("correctives_1d")


def solved(key, page_dir, rig, tag, nodes):
    """-> (rig, {side: {structure: {node: rest-space offsets}}}) of the knee records `tag` (q569s / q569) that a rig of this page already carries"""
    import fk as FK
    rg = KQ.Knee(key, page_dir, rig).rg; cl = FK.cor_list(rg.rig); names = {x["idx"]: x["id"] for x in rg.S}; out = {"l": {}, "r": {}}
    for si, lst in G.R._COR[id(rg.rig)][1].items():
        for ci, vi, nd, D in lst:
            if cl[ci]["id"] in ("knee_l_" + tag, "knee_r_" + tag):
                so = out[cl[ci]["id"][5]].setdefault(names[si], {a: np.zeros_like(rg.V[names[si]]) for a in nodes})
                for m, d in zip(nd, D):
                    so[nodes[m - 2]][vi] = d
    assert out["l"] and out["r"], "no %s records in %s" % (tag, rig)
    return rg, out


def turned(V0, V1, F, k):
    """of the faces k, those the skin stretch guard (q401 / q404) calls turned over: against the rest normal carried by the local rigid motion"""
    import skin_stretch_q401 as SS
    n0, n1 = (np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]) for V in (V0, V1)); a0, a1 = np.linalg.norm(n0, axis=1), np.linalg.norm(n1, axis=1)
    c0 = V0[F].mean(1); tr = cKDTree(V0); bad = []
    for i in k[a0[k] > 1e-8]:
        nb = tr.query_ball_point(c0[i], SS.RING)
        if len(nb) < 4:
            nb = tr.query(c0[i], k=min(6, len(V0)))[1]
        A = V0[nb] - V0[nb].mean(0); B = V1[nb] - V1[nb].mean(0); u, _, vt = np.linalg.svd(A.T @ B)
        R = (u @ np.diag([1, 1, np.sign(np.linalg.det(u @ vt))]) @ vt).T
        if (R @ n0[i]) @ n1[i] < 0 or a1[i] < 1e-3 * a0[i]:
            bad.append(i)
    return np.array(bad, int)


def settle(key, page_dir, rig_in, rg, S, sol, cache):
    """the lift as the page will show it, at the nodes and half-way between them: where it turns a skin face over, or takes one into the
    facing wall, that the rig in does not, the lift is lowered around it (and eased again) until at most MORE such faces are left"""
    ang = sorted(set(a for a in NODES if a >= 100) | {(a + b) / 2 for a, b in zip(NODES, NODES[1:]) if a >= 110}); base = {}; todo = [(sd, a) for sd in "lr" for a in ang]; note = {}; eva = {}
    for rnd in range(SETTLE):
        bad = []
        for a in sorted({a for _, a in todo}):
            if a not in eva:                                    # only the arrays are kept: an evaluator is large
                E = L.skin_eval(page_dir, rig_in, [(0, a)], cache); sk = E.sk[L.state(0, a)]
                eva[a] = tuple(np.array(z) for z in (E.sk["rest"].outer.V, sk.outer.V, sk.outer.F, sk.parity_F)); ids = list(E.pg.skin_ids); E = sk = None; free(rg)
            V0, V, F, pF = eva[a]
            for sd in [q for q, b in todo if b == a]:
                side = S[sd]; M = rg.M(L.pose_of(sd, 0, a)); i = int(np.searchsorted(NODES, a)); j = [i] if NODES[i] == a else [i - 1, i]
                w = [1.0] if len(j) == 1 else [(NODES[i] - a) / (NODES[i] - NODES[i - 1]), (a - NODES[i - 1]) / (NODES[i] - NODES[i - 1])]
                x = sum(c * np.round(sol[sd][NODES[q]] / G.UNIT) * G.UNIT for c, q in zip(w, j)); Vn = V + np.einsum("nij,nj->ni", np.vstack([rg.turn(k, M) for k in ids]), x)
                f = F[(np.linalg.norm(V0 - side.J, axis=1) < 220)[F].all(1)]; through = []
                for W in (V, Vn):
                    nn = np.cross(W[f[:, 1]] - W[f[:, 0]], W[f[:, 2]] - W[f[:, 0]]); nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-12)
                    through.append(~U.parity_outside(W, pF, W[f].mean(1) + 0.3 * nn))
                t0 = t1 = 0; vt = []
                for k in ids:
                    o = side.off[k]; y = x[o: o + len(rg.V[k])]
                    if np.abs(y).max() > G.UNIT / 2:
                        fk = np.asarray(rg.by[k]["f"], int); near = np.where(np.linalg.norm(rg.V[k][fk].mean(1) - side.J, axis=1) < REACH + 20)[0]
                        A = base.setdefault((a, k), turned(rg.V[k], V[o: o + len(y)], fk, near) if (a, k) not in base else None); B = turned(rg.V[k], Vn[o: o + len(y)], fk, near)
                        t0 += len(A); t1 += len(B); vt.append(fk[np.setdiff1d(B, A)].ravel() + o)
                c0, c1 = int(through[0].sum()), int(through[1].sum()); note["%s %g" % (sd, a)] = dict(turned=[t0, t1], through=[c0, c1])
                fc = f[through[1] & ~through[0]] if c1 > c0 + MORE else f[:0]; lift = np.where(np.linalg.norm(x, axis=1) > G.UNIT)[0]
                facing = lift[cKDTree(Vn[fc].mean(1)).query(Vn[lift])[0] < 8] if len(fc) and len(lift) else []         # the wall that came to meet it
                vs = np.unique(np.concatenate((vt if t1 > t0 + MORE else []) + [fc.ravel(), facing, np.zeros(0, int)]).astype(int))
                if len(vs):
                    bad.append((sd, a)); d = cKDTree(V0[vs]).query(V0)[0]; g = 1 - 0.2 * np.clip(1 - d / 12.0, 0, 1)
                    for q in j:
                        sol[sd][NODES[q]] = sol[sd][NODES[q]] * g[:, None]
        print("settle", rnd, [(p, note["%s %g" % p]) for p in bad], flush=True)
        if not bad:
            if len(todo) == 2 * len(ang):
                break
            todo = [(sd, a) for sd in "lr" for a in ang]; continue          # all clear where it was not: look at every angle again
        for sd in {p[0] for p in bad}:
            sol[sd] = ease(NODES, sol[sd], EASE_A, walls=True)
        todo = bad
    return note


def run_skin(key, page_dir, rig_in, out, cache=None, rep=None, start=None):
    src = json.loads(Path(rig_in).read_text(encoding="utf-8")); rg = KQ.Knee(key, page_dir, rig_in).rg
    jq = {j["id"]: j["dof"][0]["q0"] for j in rg.rig["joints"]}; report = {}; sol = {"l": {}, "r": {}}
    S = {sd: Side(rg, sd) for sd in "lr"}; prev = {sd: (ZERO, None, None) for sd in "lr"}
    if start:                                                   # the offsets solved on a rig whose skin is the same at the knee
        r0, got = solved(key, page_dir, start, "q569s", NODES); E = L.skin_eval(page_dir, rig_in, [(0, NODES[0])], cache); ids = E.pg.skin_ids
        off = dict(zip(ids, np.cumsum([0] + [len(E.pg.V[k]) for k in ids])))
        for sd in "lr":
            S[sd].off = off; here = [np.linalg.norm(rg.V[k] - S[sd].J, axis=1) < REACH for k in ids]
            for a in NODES:
                sol[sd][a] = np.vstack([got[sd][k][a] if k in got[sd] else np.zeros_like(rg.V[k]) for k, w in zip(ids, here)])
                report["%s %g" % (sd, a)] = dict(start=True, max_mm=round(float(np.linalg.norm(sol[sd][a], axis=1).max()), 2))
                for h in HIPS_A:                                # (the test poses bend both knees)
                    M, M0 = rg.M(L.pose_of(sd, h, a)), r0.M(L.pose_of(sd, h, a))
                    for k, w in zip(ids, here):
                        if w.any():
                            e = np.linalg.norm(rg.posed(k, M) - r0.posed(k, M0) + np.einsum("nij,nj->ni", rg.turn(k, M), sum(got[q][k][a] for q in "lr" if k in got[q]) + np.zeros_like(rg.V[k])), axis=1)[w].max()
                            assert e < 0.06, "the skin at the knee differs from that of --start: %s %g/%g %.2f mm; solve it again without --start" % (k, h, a, e)
    for a in () if start else NODES:
        E = None; free(rg); E = L.skin_eval(page_dir, rig_in, [(h, a) for h in HIPS_A], cache)
        for sd in "lr":
            x, w, row = skin_follow(S[sd], E, a, prev[sd]); prev[sd] = (a, w, x); sol[sd][a] = x; report["%s %g" % (sd, a)] = row
            print(sd, a, row, flush=True)
    ids = E.pg.skin_ids; off = S["l"].off; cors = []
    for sd in "lr":
        sol[sd] = ease(NODES, sol[sd], EASE_A, walls=True)
    report["settle"] = settle(key, page_dir, rig_in, rg, S, sol, cache)
    for sd in "lr":
        ent = {}
        for k in ids:
            e = entry({i: sol[sd][a][off[k]: off[k] + len(rg.V[k])] for i, a in enumerate(NODES, 2)}, 0)
            if e:
                assert rg.W[rg.by[k]["idx"]][0] != "rigid", k
                ent[rg.by[k]["idx"]] = e
        if ent:
            cors.append(dict(id="knee_%s_q569s" % sd, src="knee_" + sd, gx=[float(jq["knee_" + sd]), ZERO] + NODES, gy=[0.0], ent=ent))
    n = append(src, cors, "q569s") if cors else 0
    Path(out).write_text(json.dumps(src, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    if rep:
        Path(rep).write_text(json.dumps(report, indent=1))
    print("Q569_SKIN_OK %s (+%.0f KB raw) -> %s" % (key, n / 1024, out), flush=True)
    return report


class Quick:
    """the q394 test of eval_q399 for a structure that is moved a little at a time: a point whose depth under the skin is more than it has
    moved since it was last tested (+ 1 mm) cannot have come out, so only the others are tested again (same answers, much faster)"""

    def __init__(self, E):
        self.E, self.sk, self.pg, self.last, self.bins = E, E.sk, E.pg, {}, E.__dict__.setdefault("q569bins", {})

    def test(self, st, P):
        o = self.last.get((st, len(P))); n = len(P)
        if o is None:
            X, out, so = np.full((n, 3), 1e6), np.zeros(n, bool), np.zeros(n)
        else:
            X, out, so = o
        d = np.linalg.norm(P - X, axis=1); k = np.where((so > -(d + 1.0)) | out)[0]
        if len(k):
            sk = self.E.sk[st]; X[k] = P[k]; out[k] = False; so[k] = -30.0; c = k[sk.outer.vtree.query(P[k])[0] < FAR]
            if len(c):
                so[c] = sk.outer.query(P[c])[0]; c = c[so[c] > 0]
            if len(c):                             # while iterating: the five-ray vote; every result is judged with the full test (outside())
                if st not in self.bins:
                    self.bins[st] = {ax: U._axis_bins(sk.outer.V, sk.parity_F, ax) for ax in range(3)}
                out[c] = U.parity_outside(sk.outer.V, sk.parity_F, P[c], bins=self.bins[st])
        self.last[st, n] = (X, out, so); return out.copy(), so.copy(), None, None, None


class QuickBones:
    """the same saving for the bone distance, for one pose of the bones: a vertex further from bone than it has moved (+ 1 mm) stays out"""

    def __init__(self, bones):
        self.b, self.o = bones, None

    def __call__(self, P, M):
        if self.o is None or self.o[3] is not M or len(P) != len(self.o[0]):
            e, w = self.b(P, M); self.o = [P.copy(), e, w, M]; return e.copy(), w.copy()
        X, e, w, _ = self.o; d = np.linalg.norm(P - X, axis=1); k = np.where((d > 0) & (e < d + 1.0))[0]
        if len(k):
            e[k], w[k] = self.b(P[k], M); X[k] = P[k]
        return e.copy(), w.copy()


def out_of(E, st, X):
    """outside mask; points far from every skin vertex are inside"""
    o = np.zeros(len(X), bool); sk = E.sk[st].outer; c = np.where(sk.vtree.query(X)[0] < FAR)[0]
    if len(c):
        c = c[sk.query(X[c])[0] > 0]
    if len(c):
        o[c] = E.test(st, X[c])[0]
    return o


def outside(side, E, a, sid, h, M, x=None):
    """(vertices outside, vertices outside as the page shows them, face points outside) of one structure, without those outside at rest"""
    rg = side.rg; st = L.state(h, a); n = side.near[sid]; P = rg.posed(sid, M, x); nv = int(n.sum()); R0 = points(side, sid, side.rest[sid])
    ro = side.rest_out(E, sid, R0); o = out_of(E, st, points(side, sid, P)) & ~ro
    V = E.sk[st].outer.V; Q = side.shown(sid, P, {k: V[side.off[k]: side.off[k] + len(E.pg.V[k])] for k in E.pg.skin_ids}) if sid in side.rule else None
    return int(o[:nv].sum()), 0 if Q is None else int((out_of(E, st, Q[n]) & ~ro[:nv]).sum()), int(o[nv:].sum())


def loss(rg, sid, M, x):
    """share of its volume that a muscle loses or gains by the offsets x (0 for the other systems: sheets and tubes)"""
    if rg.by[sid]["sys"] != "muscle":
        return 0.0
    f = np.asarray(rg.by[sid]["f"], int); v = []
    for P in (rg.posed(sid, M), rg.posed(sid, M, x)):
        v.append(np.einsum("ij,ij->i", P[f[:, 0]], np.cross(P[f[:, 1]], P[f[:, 2]])).sum())
    return abs(v[1] / v[0] - 1)


def volume_guard(rg, sols):
    """last: where easing and polishing together still took a muscle past VOL_END, its offsets at that node are scaled back to it"""
    done = {}
    for sid, so in sols.items():
        for a, x in so.items():
            M = rg.M(L.pose_of(sid[-1], 0, a))
            if np.abs(x).any() and loss(rg, sid, M, x) > VOL_END:
                f = 1.0
                while loss(rg, sid, M, x * f) > VOL_END:
                    f -= 0.01
                so[a] = np.round(x * f / G.UNIT) * G.UNIT; done.setdefault(sid, {})["%g" % a] = round(f, 2)
    return done


def press(side, E, a, sid, MM, mob, prev, bones, cap, d_rest, first=False, start=L.RELAX, x0=None, nxt=None):
    """rest-space offsets that bring one structure under the skin at knee angle a, each vertex moved at most cap mm -> (offsets, score)
    vertices, vertices as shown (q505) and face points outside ask for the way to the closest skin face + GAP_B, spread over the
    neighbours (Q543 spread rule); a vertex that the push drives into bone is pushed back; the best round is kept (fewest vertices, then
    fewest face points, outside): in the fold the closest wall can change from round to round and a longer search only wanders"""
    rg = side.rg; sd = side.sd; v = rg.V[sid]; near = side.near[sid]; M0 = MM[0]; best = None; prv = prev[1]
    F = np.asarray(rg.by[sid]["f"], int); F = F[near[F].all(1)]; vn = np.where(near)[0]; ro = side.ro[sid]; corner = [[c] for c in vn] + [list(F[q][list(c)]) for c in L.CORNERS for q in range(len(F))]
    TT = {h: rg.turn(sid, M) for h, M in MM.items()}; b_in = bones(rg.posed(sid, M0), M0)[0]; ref = np.minimum(b_in, d_rest)

    def ball(y, c, rad):
        d = y - c; return c + d * np.minimum(1.0, rad / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9))

    def lim(y):
        if nxt is None:
            y = ball(y, prv, STEP * (a - prev[0]))
        else:                                          # polishing: between two settled neighbours
            for _ in range(4):
                y = ball(ball(y, nxt[1], EASE_B * (nxt[0] - a)), prv, EASE_B * (a - prev[0]))
        return np.round(y * np.minimum(1.0, cap / np.maximum(np.linalg.norm(y, axis=1, keepdims=True), 1e-9)) / G.UNIT) * G.UNIT

    x = lim(start * prv if x0 is None else x0); asked = {}
    for it in range(IT_B):
        idx, req, n = [], [], [0, 0]
        for h, M in MM.items():
            st = L.state(h, a); sk = E.sk[st].outer; P = rg.posed(sid, M, x); V = sk.V
            for kind, Q in enumerate((P, side.shown(sid, P, {k: V[side.off[k]: side.off[k] + len(E.pg.V[k])] for k in E.pg.skin_ids}) if sid in side.rule else None)):
                if Q is None:
                    continue
                X = points(side, sid, Q) if kind == 0 else Q[vn]; o, so = E.test(st, X)[:2]; o &= ~ro[:len(X)]; jo = np.where(o)[0]
                A = asked.setdefault((h, kind), np.zeros(len(X), bool)); A |= o; j = np.where(o | (A & (so > -0.6 * GAP_B)))[0]      # once out: keeps its cover
                n[0] += int((jo < len(vn)).sum()); n[1] += int((jo >= len(vn)).sum())
                if first and kind == 0 and (jo < len(vn)).any():          # vertices first: face points wait until no vertex is out
                    j = j[j < len(vn)]
                if len(j):
                    q, t = sk.query(X[j])[1:3]; w = q - GAP_B * sk.N[t] - X[j]
                    for jj, y in zip(j, w):
                        for c in corner[jj]:
                            idx.append(c); req.append(TT[h][c].T @ y)
        e, w = bones(rg.posed(sid, M0, x), M0); m = np.where((e < -0.5) & (e < ref - 0.25))[0]; nb = int(((e < -1) & (ref >= -1)).sum())
        if best is None or (n[0] + nb, n[1]) < best[0]:
            best = ((n[0] + nb, n[1]), x.copy())
        if best[0] == (0, 0):
            break
        if len(m):
            idx += m.tolist(); req += np.einsum("nji,nj->ni", TT[0][m], (np.minimum(ref[m], 0.0) + L.PUSH - e[m])[:, None] * w[m]).tolist()
        y = lim(x + L.spread(v, np.array(idx), np.array(req), mob)) if idx else x
        if np.abs(y - x).max() < 0.02:
            break
        x = y
    return best[1]


def run_tissue(key, page_dir, rig_in, out, cache=None, rep=None, start=None):
    """B: what the skin pass leaves; runs on the rig that carries the new skin"""
    src = json.loads(Path(rig_in).read_text(encoding="utf-8")); rg = KQ.Knee(key, page_dir, rig_in).rg; report = {}
    jq = {j["id"]: j["dof"][0]["q0"] for j in rg.rig["joints"]}; S = {sd: Side(rg, sd) for sd in "lr"}
    bones = {sd: L.Bones(rg, sd) for sd in "lr"}; fs = L.LG.footprint_s(key, page_dir, rig_in, [i for sd in "lr" for i in S[sd].ids]); sols = {}; Mr = rg.M({})
    ck = Path(cache) / ("q569_sweep1_%s.pkl" % hashlib.sha1(Path(rig_in).read_bytes()).hexdigest()[:16]) if cache else None
    if start:
        got = solved(key, page_dir, start, "q569", NODES_B)[1]; sols = {**got["l"], **got["r"]}; ck = None; print("first sweep: the %d structures solved in" % len(sols), start, flush=True)
    elif ck and ck.exists():                                    # an interrupted run goes on from the end of the first sweep
        sols, report = pickle.loads(ck.read_bytes()); print("first sweep read from", ck.name, flush=True)
    ready = bool(sols)
    for k in range(0, 0 if ready else len(NODES_B), 2):
        E = None; free(rg); E = L.skin_eval(page_dir, rig_in, [(h, a) for a in NODES_B[k:k + 2] for h in HIPS_A], cache)
        for sd in "lr":
            side = S[sd]; side.off = dict(zip(E.pg.skin_ids, np.cumsum([0] + [len(E.pg.V[q]) for q in E.pg.skin_ids])))
        for a in NODES_B[k:k + 2]:
            for sd in "lr":
                MM = {h: rg.M(L.pose_of(sd, h, a)) for h in HIPS_A}
                for sid in S[sd].ids:
                    before = np.max([outside(S[sd], E, a, sid, h, M) for h, M in MM.items()], 0); sol = sols.get(sid, {}); k0 = max(sol) if sol else None
                    if not before.any() and (not sol or not np.abs(sol[k0]).any()):
                        continue
                    Pr = S[sd].rest[sid]; prev = (k0, sol[k0]) if sol else (ZERO_B if a == NODES_B[0] else NODES_B[NODES_B.index(a) - 1], np.zeros_like(Pr))
                    if sol and k0 < a and NODES_B.index(a) - NODES_B.index(k0) > 1:       # the nodes between are zero
                        prev = (NODES_B[NODES_B.index(a) - 1], np.zeros_like(Pr))
                    best = None
                    qe = Quick(E); d_rest = bones[sd](Pr, Mr)[0]; qb = QuickBones(bones[sd])
                    for cap, first, start in TRIES:      # the smallest allowance that does it
                        if first and not best[1][:2].any():
                            break
                        x = press(S[sd], qe, a, sid, MM, 1.0 - fs[sid], prev, qb, cap, d_rest, first, start)
                        dv = loss(rg, sid, MM[0], x)
                        left = np.max([outside(S[sd], E, a, sid, h, M, x) for h, M in MM.items()], 0); k2 = (dv > VOL, int(left[:2].sum()), int(left[2]) + 2 * cap)
                        if best is None or k2 < best[0]:
                            best = (k2, left, x, cap)
                        if not left.any() and dv <= VOL:
                            break
                    _, left, x, cap = best; sols.setdefault(sid, {})[a] = x; e = [int((bones[sd](rg.posed(sid, MM[0], y), MM[0])[0] < -1).sum()) for y in (None, x)]
                    report.setdefault(sid, {})["%g" % a] = dict(before=before.tolist(), left=left.tolist(), cap=cap, max_mm=round(float(np.linalg.norm(x, axis=1).max()), 2), bone=e)
                    print(sid, a, report[sid]["%g" % a], flush=True)
    if not ready:
        for sid in sols:
            sols[sid] = {a: np.round(x / G.UNIT) * G.UNIT for a, x in ease(NODES_B, {a: sols[sid].get(a, np.zeros_like(rg.V[sid])) for a in NODES_B}, EASE_B).items()}
        if ck:
            ck.write_bytes(pickle.dumps((sols, report)))
    for a in NODES_B:                                           # polishing: what the easing let out again, now for all four hip angles
        E = None; free(rg); E = L.skin_eval(page_dir, rig_in, [(h, a) for h in L.HIPS], cache); qe = Quick(E); ia = NODES_B.index(a)
        for sd in "lr":
            S[sd].off = dict(zip(E.pg.skin_ids, np.cumsum([0] + [len(E.pg.V[q]) for q in E.pg.skin_ids])))
            MM = {h: rg.M(L.pose_of(sd, h, a)) for h in L.HIPS}; qb = QuickBones(bones[sd]); Z = lambda sid: np.zeros_like(rg.V[sid])
            for sid in S[sd].ids:
                x0 = sols[sid][a] if sid in sols else Z(sid); left0 = np.max([outside(S[sd], E, a, sid, h, M, x0) for h, M in MM.items()], 0)
                if not left0.any():
                    if "%g" % a in report.get(sid, {}):
                        report[sid]["%g" % a].update(left=[0, 0, 0], max_mm=round(float(np.linalg.norm(x0, axis=1).max()), 2))
                    continue
                d_rest = bones[sd](S[sd].rest[sid], Mr)[0]; so = sols.setdefault(sid, {b: Z(sid) for b in NODES_B}); qe.last = {}; qb.o = None
                prev = (NODES_B[ia - 1], so[NODES_B[ia - 1]]) if ia else (ZERO_B, Z(sid)); nxt = (NODES_B[ia + 1], so[NODES_B[ia + 1]]) if ia + 1 < len(NODES_B) else (a + 20, x0)
                best = ((loss(rg, sid, MM[0], x0) > VOL, int(left0[:2].sum()), int(left0[2])), left0, x0)
                for first in (False, True):
                    x = press(S[sd], qe, a, sid, MM, 1.0 - fs[sid], prev, qb, CAPS[-1], d_rest, first, x0=x0, nxt=nxt)
                    left = np.max([outside(S[sd], E, a, sid, h, M, x) for h, M in MM.items()], 0); k2 = (loss(rg, sid, MM[0], x) > VOL, int(left[:2].sum()), int(left[2]))
                    if k2 < best[0]:
                        best = (k2, left, x)
                    if not best[1].any():
                        break
                so[a] = best[2]; report.setdefault(sid, {}).setdefault("%g" % a, dict(before=left0.tolist(), cap=CAPS[-1], bone=[])).update(left=best[1].tolist(), max_mm=round(float(np.linalg.norm(best[2], axis=1).max()), 2))
                print("polish", sid, a, left0.tolist(), "->", best[1].tolist(), report[sid]["%g" % a]["max_mm"], flush=True)
    for sid, c in volume_guard(rg, sols).items():
        print("volume", sid, c, flush=True)
    cors = []
    for sd in "lr":
        ent = {}
        for sid in S[sd].ids:
            e = None
            if sid in sols:
                e = entry({i: sols[sid][a] for i, a in enumerate(NODES_B, 2)}, 0)
            if e:
                ent[rg.by[sid]["idx"]] = e
        if ent:
            cors.append(dict(id="knee_%s_q569" % sd, src="knee_" + sd, gx=[float(jq["knee_" + sd]), ZERO_B] + NODES_B, gy=[0.0], ent=ent))
    n = append(src, cors, "q569") if cors else 0
    Path(out).write_text(json.dumps(src, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    if rep:
        Path(rep).write_text(json.dumps(report, indent=1))
    print("Q569_TISSUE_OK %s: %d structures (+%.0f KB raw) -> %s" % (key, len(sols), n / 1024, out), flush=True)
    return report


def run(key, page_dir, rig_in, out, cache=None, rep=None, start=None):
    src = json.loads(Path(rig_in).read_text(encoding="utf-8"))
    if src["rig"].get("q569"):
        if Path(out).resolve() != Path(rig_in).resolve():
            shutil.copyfile(rig_in, out)
        print("Q569 %s: nothing to do (already) -> %s" % (key, out))
        return
    with tempfile.TemporaryDirectory() as td:
        mid = str(Path(td) / "skin.json"); ra = run_skin(key, page_dir, rig_in, mid, cache, None, start); rb = run_tissue(key, page_dir, mid, out, cache, None, start)
    record(out, ra, rb)
    if rep:
        Path(rep).write_text(json.dumps(dict(skin=ra, tissue=rb), indent=1))


def record(path, ra, rb):
    """the rule, its values and its error, in the rig's own record"""
    src = json.loads(Path(path).read_text(encoding="utf-8")); last = lambda s: [v for k, v in ra.items() if k.startswith(s)]
    src["rig"]["q569"] = dict(
        rule="everything that crosses the knee stays under the posed skin at knee 90-140 (scripts/anatomy/q569/knee_under_skin_q569.py)",
        note="display rule, not anatomy: the skin that the blended weights press into the calf and the distal thigh is raised until it covers the tissue, at most 3/4 of the way to the skin wall facing it, never through it; what is left where the two walls meet is pressed in by at most 8 mm, attachments held; no measured soft-tissue displacement is claimed",
        badge="rule-based / our convention", hips=list(HIPS_A), nodes=dict(skin=NODES, tissue=NODES_B), gap_mm=dict(skin=GAP, tissue=GAP_B),
        step_mm_per_deg=dict(skin=EASE_A, tissue=EASE_B), volume_max=VOL_END, wall_share=WALL, skin_faces_more_than_before=MORE, tissue_cap_mm=list(CAPS), reach_mm=dict(field=RS, hold=HOLD, fade=FADE), error="solved at the nodes for hip 0 / 90 (tissue also 30 / 60), linear between; left = [vertices, vertices as shown, face points] outside after the pass",
        skin_max_mm={s: max((v["max_mm"] for v in last(s)), default=0) for s in "lr"}, tissue_max_mm={s: max(r["max_mm"] for r in v.values()) for s, v in rb.items()},
        left={s: d for s, v in rb.items() for d in [{a: r["left"] for a, r in v.items() if any(r["left"])}] if d})
    Path(path).write_text(json.dumps(src, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("key", choices=["base_m", "base_f"]); ap.add_argument("--page-dir", required=True)
    ap.add_argument("--rig", required=True); ap.add_argument("--out", required=True); ap.add_argument("--cache"); ap.add_argument("--json")
    ap.add_argument("--start", help="a rig that already carries the solved records for the same skin at the knee: they are the first guess, tested and polished on --rig")
    ap.add_argument("--pass", dest="only", choices=["skin", "tissue"], help="one pass alone (no record written)"); a = ap.parse_args()
    {"skin": run_skin, "tissue": run_tissue, None: run}[a.only](a.key, a.page_dir, a.rig, a.out, a.cache, a.json, a.start)
