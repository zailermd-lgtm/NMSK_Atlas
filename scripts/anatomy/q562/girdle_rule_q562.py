#!/usr/bin/env python3
"""Q562: shoulder-girdle muscles follow the bones they are attached to, along their own length (Base · Male / Base · Female).

    python3 scripts/anatomy/q562/girdle_rule_q562.py base_m|base_f --page-dir DIR --rig IN.json --out OUT.json [--json REP]

Measured (scan_tears_q562.py): with the arm raised the muscles of the armpit tore into flat sheets on both pages (latissimus dorsi: 0.35-0.69
m2 of torn triangles, single edges + 300 mm). Cause: their skinning weights were set by PLACE (limb blend zone, nearest skin), not
along the muscle: of two neighbouring vertices one followed the chest and the next one the humerus (share 0 -> 0.6 .. 1 over one
edge, up to 200 mm below the joint), and teres major, which arises on the scapula, was bound to the humerus for 83 % of its length.

Rule (a display rule, not anatomy; numbers are rule-based / our convention):
  GIRDLE muscles (girdle_solve_q562.ATT): attachment vertices move 100 % with their bone; between the attachments a vertex shares the bones'
    motions in proportion to its distance along the muscle (share of the humerus also scaled by the lever arm, so the displacement and not
    the angle grows evenly). From there the shape of the muscle is solved at GX x GY shoulder poses and carried by CARRIERS (carrier_q562): display
    segments whose motion is tabulated over flexion x abduction, placed where the muscle twists; a vertex follows three of its bones / carriers.
  Solved shape: girdle_solve_q562 (as-rigid-as-possible between the posed attachments, kept out of the bones; latissimus dorsi and trapezius glide
    on the bed they lie on at rest, so that the deep back muscles stay covered).
  STRIP structures (attached to the trunk only / arm only): the share that followed a bone they are not attached to goes back to their own.
  WALL muscles (inside the rectus sheath): the binding of the external oblique aponeurosis over them, so that the two layers bend together
    (before: the muscle followed the vertebra at its height, the aponeurosis the pelvis - they slid 20-90 mm in a side bend).
  FOLLOW sheets (fascia on these muscles): each vertex goes with the four nearest vertices of the muscle or bone it lies on at rest, and the
    sheet keeps its own shape as far as it can where two of them part (HOLD).
  Their old axilla correctives (Q403 / Q408 skin-cover pushes, solved for the torn shapes) are dropped.
Only the structures listed in rig["q562"]["structures"] change; every other weight and corrective chunk is copied byte for byte.
Idempotent: a rig that lists them already is written back unchanged. Chain position: any place after Q408; independent of the knee,
hip and elbow rules."""
from __future__ import annotations

import argparse
import base64
import json
import pickle
import sys
import time
import zlib
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for _p in ("q562", "q503", "q403", "q384", "q241"):
    sys.path.insert(0, str(HERE.parent / _p))
import anchor_rule_q503 as Q  # noqa: E402
import carrier_q562 as C  # noqa: E402
import fk as FK  # noqa: E402
import girdle_solve_q562 as G  # noqa: E402
import make_pose_rig as MK  # noqa: E402
import pose_replica_q384 as PR  # noqa: E402
import tear_lib_q562 as T  # noqa: E402

GX = (-60.0, None, 60.0, 120.0, 179.0)      # shoulder flexion nodes (None = the model's own rest value)
GY = (-30.0, None, 60.0, 120.0, 180.0)      # abduction nodes
LEVER = True
TRUNK_ONLY = ("serratus_posterior_superior", "iliocostalis", "zan_iliocostalis_colli_muscle", "longissimus", "levatores_costarum",
              "external_intercostal_muscles", "internal_intercostal_muscles")


def trunk_segs(rig):
    """pelvis, vertebrae and head: segments reached without passing a limb"""
    hel = {h["seg"] for h in rig.get("helpers") or []}
    return [i for i, s in enumerate(rig["segs"]) if s[2] == "m" and i not in hel]


def dense(o, n):
    W = np.zeros((len(o[1]), n)); np.add.at(W, (np.repeat(np.arange(len(o[1])), o[1].shape[1]), o[1].ravel()), o[2].ravel())
    return W


def only(W, keep, v, idx):
    """the part of the weights on the segments `keep`, renormalised; a vertex with less than 0.25 of it takes the mean of its 8 nearest
    vertices that have it"""
    from scipy.spatial import cKDTree
    K = np.zeros_like(W); K[:, keep] = W[:, keep]; s = K.sum(1); ok = s >= 0.98
    if ok.sum() < 8:
        ok = s >= 0.25
    if ok.sum() < 8:
        K[:] = 0; K[:, idx] = 1.0
        return K
    K[ok] /= s[ok, None]
    d, n = cKDTree(v[ok]).query(v[~ok], k=8); w = 1.0 / np.maximum(d, 0.5) ** 2; w /= w.sum(1, keepdims=True)
    K[~ok] = np.einsum("nk,nkc->nc", w, K[ok][n])
    return K


def encode(v, W, exact, err=None):
    """control vertices where the field needs them (make_pose_rig.refine_controls); vertices `exact` are reproduced to 1/255"""
    ctrl = MK.control_set(W)
    old = MK.REFINE_ERR, MK.REFINE_ITERS
    MK.REFINE_ERR = err or ERR; ctrl = MK.refine_controls(v, W, ctrl)
    from scipy.spatial import cKDTree
    for _ in range(12):
        pal, K, b, cw = pack(W, ctrl)
        sg, w = MK.decode_weights(v, ctrl, pal, cw[0], cw[1])
        D = np.zeros_like(W); np.add.at(D, (np.repeat(np.arange(len(v)), sg.shape[1]), sg.ravel()), w.ravel())
        bad = exact & ~ctrl & (np.abs(D - W).max(1) > 0.003)
        if not bad.any():
            break
        ctrl = ctrl | bad
    MK.REFINE_ERR, MK.REFINE_ITERS = old
    return pal, K, b, int(ctrl.sum()), sg, w


def pack(W, ctrl):
    Wc = W[ctrl]; top, q = Q.quant3(Wc)
    used = np.unique(top[q > 0]); pal = sorted(int(s) for s in used); pm = {s: n for n, s in enumerate(pal)}
    K = max(1, int((q > 0).any(0).nonzero()[0].max() + 1)); pi = np.zeros((len(Wc), K), np.uint8)
    for k in range(K):
        pi[:, k] = [pm.get(int(s), 0) for s in top[:, k]]
        if k:
            pi[q[:, k] == 0, k] = pi[q[:, k] == 0, 0]
    b = np.packbits(ctrl).tobytes() + b"".join([pi[:, k].tobytes() for k in range(K)] + [q[:, k].astype(np.uint8).tobytes() for k in range(1, K)])
    return pal, K, b, (pi.astype(np.int64), q[:, :K].astype(float))


def turn(blend, sg, w, M):
    n = len(sg); z = blend(np.zeros((n, 3)), sg, w, M)
    return z, np.stack([blend(np.tile(e, (n, 1)), sg, w, M) - z for e in np.eye(3)], 2)


def rest_offset(blend, sg, w, M, v, p):
    """the rest-space offset that brings the blended vertex to p"""
    z, R = turn(blend, sg, w, M)
    return np.einsum("nji,nj->ni", R, p - z) - v


def nodes(rig, side):
    J = {j["id"]: j for j in rig["joints"]}["shoulder_" + side]
    f0, a0 = J["dof"][0]["q0"], J["dof"][1]["q0"]
    gx = [f0 if g is None else max(J["dof"][0]["lo"], min(J["dof"][0]["hi"], g)) for g in GX]
    gy = [a0 if g is None else max(J["dof"][1]["lo"], min(J["dof"][1]["hi"], g)) for g in GY]
    return J, gx, gy


def solve_all(pg, g, m, W, M_of, gx, gy, log):
    """target shapes at every grid node, reached from the rest node outwards (neighbour first) -> {(ix, iy): posed vertices}"""
    top, q = Q.quant3(W); w = q / 255.0; blend = pg.blend
    r0 = (1, 1); D = {r0: np.zeros_like(m.v)}; P = {r0: m.v.copy()}
    order = sorted(((ix, iy) for ix in range(len(gx)) for iy in range(len(gy)) if (ix, iy) != r0), key=lambda c: abs(c[0] - 1) + abs(c[1] - 1))
    for c in order:
        pr = [d for d in D if abs(d[0] - c[0]) + abs(d[1] - c[1]) == 1]
        a = min(pr, key=lambda d: abs(d[0] - 1) + abs(d[1] - 1)); d0 = D[a]
        for h in (0.5, 1.0):
            M = M_of(gx[a[0]] + h * (gx[c[0]] - gx[a[0]]), gy[a[1]] + h * (gy[c[1]] - gy[a[1]]))
            p0 = blend(m.v + d0, top, w, M); p0[m.fix] = blend(m.v[m.fix], top[m.fix], w[m.fix], M)
            p = m.solve(p0, M, iters=20 if h < 1 else 30); d0 = rest_offset(blend, top, w, M, m.v, p)
        D[c] = d0; P[c] = p
    return P


def fit_share(pg, m, rest, dist, s0, P, M_of, gx, gy):
    """the distal share per vertex whose blend comes closest to the solved shapes (sum of squares over the nodes), smoothed"""
    S = np.linspace(0, 1, 21); E = np.zeros((len(S), m.n)); wn = {c: (0.25 if c[0] in (0,) or c[1] in (0,) or (c[0] > 2 and c[1] > 2) else 1.0) for c in P}
    for c, p in P.items():
        M = M_of(gx[c[0]], gy[c[1]])
        for k, s in enumerate(S):
            top, q = Q.quant3((1 - s) * rest + s * dist)
            E[k] += wn[c] * ((pg.blend(m.v, top, q / 255.0, M) - p) ** 2).sum(1)
    E += 40.0 * (S[:, None] - s0[None]) ** 2 * len(P)                          # where the poses cannot tell, the length rule stands
    s = S[np.argmin(E, 0)]; s[m.fd] = 1.0; s[m.fp] = 0.0; s[m.fx] = 0.0
    return m.smooth(s[:, None], 6, m.fix)[:, 0]


def girdle(pg, g, sid, log):
    """-> (dense weights (nv, nseg), exact mask, {node id: rest offsets (nv, 3)} or None, report)"""
    m = G.Muscle(g, sid); m.prepare(); rig = dict(pg.rig); nseg = len(rig["segs"]); side = sid[-1]
    J, gx, gy = nodes(rig, side); jid = "shoulder_" + side; cache = {}

    def M_of(f, a):
        k = (round(f, 4), round(a, 4))
        if k not in cache:
            cache[k] = PR.fk(rig, {jid: {"flex": f, "abd": a}})
        return cache[k]
    W0 = dense(pg.W[m.i], nseg)[m.first]; ts = trunk_segs(rig)
    oh = lambda seg, n: np.eye(nseg)[np.full(n, seg)]  # noqa: E731
    pb = m.seg_p[m.fp]
    if G.ATT[sid[:-2]][1][0].startswith(("scapula", "clavicle")):
        prox = oh(int(np.bincount(pb).argmax()), m.n)
    else:
        prox = only(W0, ts, m.v, pg.names.index("vT5"))
    ds = sorted(set(int(x) for x in m.seg_d[m.fd])); dist = np.zeros((m.n, nseg))
    if len(ds) == 1:
        dist[:, ds[0]] = 1.0
    else:                                                                    # trapezius: scapula and clavicle
        h = np.stack([1.0 / np.maximum(m.geo(m.fd[m.seg_d[m.fd] == k]), 1e-6) ** 2 for k in ds], 1); dist[:, ds] = h / h.sum(1, keepdims=True)
    sh = m.share.copy(); s0 = sh[:, 1]
    if LEVER and m.seg_d[m.fd[0]] == g.seg["hum"]:
        r = np.linalg.norm(m.v - np.array(J["c"]), axis=1); s0 = s0 * np.minimum(1.0, r[m.fd].mean() / r)
    rest = prox
    if len(m.fx):
        x = sh[:, 2] / np.maximum(sh[:, 0] + sh[:, 2], 1e-9); rest = (1 - x)[:, None] * prox + x[:, None] * oh(m.seg_x, m.n)
    s0 = m.smooth(s0[:, None], 4, m.fix)[:, 0]; s0[m.fd] = 1; s0[m.fp] = 0; s0[m.fx] = 0
    t0 = time.time()
    P = solve_all(pg, g, m, (1 - s0)[:, None] * rest + s0[:, None] * dist, M_of, gx, gy, log)
    s = fit_share(pg, m, rest, dist, s0, P, M_of, gx, gy)
    W = ((1 - s)[:, None] * rest + s[:, None] * dist)[m.inv]
    ex = np.zeros(m.n, bool); ex[m.fix] = True; ex = ex[m.inv]
    v = pg.V[m.i]; enc = encode(v, W, ex); sg, w = enc[4], enc[5]
    D, err, big = {}, 0.0, 0.0; nx = len(gx)
    for c, p in P.items():
        d = rest_offset(pg.blend, sg, w, M_of(gx[c[0]], gy[c[1]]), v, p[m.inv]); d[ex] = 0.0
        if c != (1, 1):
            D[c[1] * nx + c[0]] = d; big = max(big, float(np.linalg.norm(d, axis=1).max()))
            if not (c[0] > 2 and c[1] > 2):
                err = max(err, float(np.quantile(np.linalg.norm(d, axis=1), 0.99)))
    rep = dict(rule="girdle", attachment_vertices=[len(m.fd), len(m.fp), len(m.fx)], controls=enc[3], weights_miss_p99_mm=round(err, 1), largest_offset_mm=round(big, 1),
               seconds=round(time.time() - t0, 1))
    log("  %-52s feet %s  controls %d/%d  miss p99 %.1f max %.1f mm  %.0f s" % (sid, rep["attachment_vertices"], enc[3], len(v), err, big, time.time() - t0))
    return enc, D, rep


ERR = 0.12                                  # weight controls: one more where interpolation misses the weights by more (make_pose_rig has 0.05)
FINE = {"latissimus_dorsi": 0.05}            # the muscle that is stretched most
KS = (3, 5, 8, 12, 16, 22)                  # carriers per muscle: the first number that is good enough
KMIN = {"trapezius": 8, "levator_scapulae": 5}   # at least so many: these span the neck, and few carriers hang far from the vertebra they pass
FIT_MM, FIT_TORN = 6.0, 500.0               # ... 95 % within this many mm of the solved shape, torn area at most this (mm2) above the solved one's


def posed_nodes(pg, m, enc, D, MM, nx):
    sg, w = enc[4][m.first], enc[5][m.first]
    return {c: pg.blend(m.v + (D[c[1] * nx + c[0]][m.first] if c != (1, 1) else 0), sg, w, M) for c, M in MM.items()}


def add_carriers(pg, g, sid, enc, D, gx, gy, log):
    """a solved muscle -> carriers appended to pg.rig and a binding to them and to its bones -> (enc, report)"""
    t0 = time.time(); m = G.Muscle(g, sid); side = sid[-1]; rig = pg.rig; nseg = len(rig["segs"]); nx = len(gx); base = dict(pg.rig)
    MM = {(a, b): PR.fk(base, {"shoulder_" + side: {"flex": gx[a], "abd": gy[b]}}) for a in range(nx) for b in range(len(gy))}
    P = posed_nodes(pg, m, enc, D, MM, nx); P[(1, 1)] = m.v.copy(); ts = trunk_segs(rig); trunk = not G.ATT[sid[:-2]][1][0].startswith(("scapula", "clavicle"))
    feet = [(m.fd[m.seg_d[m.fd] == k], int(k)) for k in sorted(set(int(x) for x in m.seg_d[m.fd]))]
    feet.append((m.fp, None) if trunk else (m.fp, int(np.bincount(m.seg_p[m.fp]).argmax())))
    if len(m.fx):
        feet.append((m.fx, int(m.seg_x)))
    rows = only(dense(pg.W[m.i], nseg)[m.first], ts, m.v, pg.names.index("vT5")) if trunk else None
    out, rep = bind(pg, g, m, P, MM, feet, rows, gx, gy, True)
    rep.update(rule="girdle", attachment_vertices=[len(m.fd), len(m.fp), len(m.fx)])
    log("  %-52s carriers %2d  miss p95 %.1f mm  torn %.0f (solved %.0f) mm2  controls %d/%d  %.0f s" % (sid, rep["carriers"], rep["miss_p95_mm"], rep["torn_mm2"], rep["torn_solved_mm2"], out[3], len(pg.V[m.i]), time.time() - t0))
    return out, rep


def between(pg, rows, cut, room):
    """Trunk rows with more bones than places left: a share of T12 and of the pelvis cannot both stay, and keeping the larger one alone makes
    neighbours jump over five vertebrae. Such a row goes to the vertebra(e) in between, at the weighted mean of its bones along the spine."""
    n = pg.names.index("head") + 1; x = cut.copy()                            # segments 0 .. head = pelvis, L5 .. C1, head, in this order
    bad = np.where(((rows > 0.002).sum(1) > np.maximum(room, 1)) & (rows[:, n:].sum(1) < 0.002))[0]
    s = rows[bad, :n] @ np.arange(n) / np.maximum(rows[bad, :n].sum(1), 1e-9); lo = np.minimum(np.floor(s).astype(int), n - 2); t = s - lo
    t = np.where(room[bad] >= 2, t, np.round(t)); x[bad] = 0; x[bad, lo] = 1 - t; x[bad, lo + 1] = t
    return x


def bind(pg, g, m, P, MM, feet, rows, gx, gy, end):
    """feet [(vertices, segment or None = the trunk, by `rows`)] + the carriers the shapes P need, appended to pg.rig -> (enc, report)"""
    rig = pg.rig; nseg = len(rig["segs"]); side = g.side; trunk = any(k is None for _, k in feet); rows = None if rows is None else np.pad(rows, ((0, 0), (0, nseg - rows.shape[1])))
    ff = [{c: np.eye(4) if k is None else MM[c][k] for c in MM} for _, k in feet]
    wn = np.array([0.25 if c[0] > 2 and c[1] > 2 else 1.0 for c in P]); core = [c for c in P if not (c[0] > 2 and c[1] > 2)]; best = None
    for K in KS:
        if K < KMIN.get(pg.S[m.i]["id"][:-2], 0):
            continue
        cs, fr, W = C.decompose(pg, m, P, wn, K, [f for f, _ in feet], ff, end); e, t, ts0 = C.quality(pg, m, P, fr, W, core)
        q = max(e / FIT_MM, (t - ts0) / FIT_TORN)
        if best is None or q < best[0]:
            best = (q, K, cs, fr, W, e, t, ts0)
        if q <= 1:
            break
    q, K, cs, fr, W, e, t, ts0 = best; nf = len(feet); o, w = C.top3(W); W = np.zeros_like(W); np.put_along_axis(W, o, w, 1)
    F = np.zeros((m.n, nseg + K))
    for j, (_, k) in enumerate(feet):
        if k is not None:
            F[:, k] += W[:, j]
            continue
        room = 3 - (np.delete(W, j, 1) > 0.002).sum(1); r = np.argsort(np.argsort(-rows, 1, kind="stable"), 1, kind="stable"); x = np.where(r < np.maximum(room, 1)[:, None], rows, 0)
        x = between(pg, rows, x, room)
        F[:, :nseg] += W[:, j:j + 1] * x / np.maximum(x.sum(1, keepdims=True), 1e-9)
    F[:, nseg:] = W[:, nf:]; tr = pg.names.index("vT5")
    for j in range(K):
        p = m.v[cs[j]]; r = int(rows[cs[j]].argmax()) if trunk else tr; rho, f, x = C.table({c: fr[c][nf + j] for c in fr}, MM, g.seg, p, gx, gy, r, trunk)
        rig["helpers"].append(dict(id="mus%d_%d_%s" % (m.i, j, side), seg=len(rig["segs"]), src="shoulder_" + side, f=[f, f], rho=rho, tref=r, x=x))
        rig["segs"].append(["mus%d_%d_%s" % (m.i, j, side), g.seg["scap"], side, "Muscle carrier %s (display rule Q562, not a bone)" % side.upper()])
    ex = np.zeros(m.n, bool); ex[np.concatenate([f for f, _ in feet])] = True
    out = encode(pg.V[m.i], F[m.inv], ex[m.inv], FINE.get(m.sid[:-2]))
    return out, dict(carriers=K, miss_p95_mm=round(e, 1), torn_mm2=round(t), torn_solved_mm2=round(ts0), controls=out[3])


SPIN = [{"flex": f, "abd": a, "rot": r} for f, a in ((None, 90.0), (None, 150.0), (90.0, None), (None, None)) for r in (-93.0, 74.0)]


def spin(pg, g, sid, e, log):
    """How much of the arm's own rotation each carrier takes. The shapes are solved without rotation, and there the base of a carrier does not
    matter (its table makes up for it); with rotation it does. Tried: the base of the smallest table, and the humerus' share growing along the
    muscle to 0, 0.25, 0.5, 0.75 or 1; kept: the one that tears least over the poses SPIN."""
    rig = pg.rig; i = pg.by[sid]["idx"]; side = sid[-1]; hs = [h for h in rig["helpers"] if h["id"].startswith("mus%d_" % i)]
    if not hs:
        return None
    J, gx, gy = nodes(rig, side); sub = dict(rig); pal = sorted(set(e[4][e[5] > 0].tolist())); jid = "shoulder_" + side
    P = [{jid: {k: v for k, v in p.items() if v is not None}} for p in SPIN]

    def torn():
        return sum(pg.tear(i, pg.blend(pg.V[i], e[4], e[5], M))["area"] for M in (PR.fk(dict(sub), p) for p in P))
    MM = {(a, b): PR.fk(dict(sub), {jid: {"flex": gx[a], "abd": gy[b]}}) for a in range(len(gx)) for b in range(len(gy))}
    trunk = sid[:-2] not in G.ATT or not G.ATT[sid[:-2]][1][0].startswith(("scapula", "clavicle"))
    if sid[:-2] in G.ATT:
        m = G.Muscle(g, sid); d, p = m.geo(m.fd), m.geo(m.fp); s = p / np.maximum(p + d, 1e-9)
        sh = [float(s[np.argmin(np.linalg.norm(m.v - h["x"]["p"], axis=1))]) for h in hs]
    else:
        sh = [h["f"][0] for h in hs]
    fr = [{c: MM[c][h["seg"]].copy() for c in MM} for h in hs]; old = [(h["rho"], h["f"][0], h["x"]) for h in hs]; best = (torn(), "as it is", old); t0 = best[0]
    for lam in (0.0, 0.25, 0.5, 0.75, 1.0):
        new = [C.table(fr[j], MM, g.seg, np.array(h["x"]["p"]), gx, gy, h["tref"], trunk, round(lam * sh[j], 2)) for j, h in enumerate(hs)]
        for h, (rho, f, x) in zip(hs, new):
            h.update(rho=rho, f=[f, f], x=x)
        t = torn()
        if t < best[0] - 1:
            best = (t, lam, new)
    for h, (rho, f, x) in zip(hs, best[2]):
        h.update(rho=rho, f=[f, f], x=x)
    if t0 > 1:
        log("  %-52s rotation share %s: torn %.0f -> %.0f mm2 (sum of %d rotated poses)" % (sid, best[1], t0, best[0], len(P)))
    return best[1]


BRACE = {"lumbar": ([60, 0, 0], [0, 25, 0]), "thoracic": ([0, 0, 35], [0, 0, -35]), "cervical": ([0, 0, 81], [0, 0, -81])}
RHOS = (0.0, 0.25, 0.5, 0.75, 1.0)
LEVEL_MM2, LEVEL_OWN, LEVEL_STEPS = 1500.0, 0.5, 10   # level(): only a sheet that still tears more than this over BRACE; share of its own old rows; smoothing steps


def brace(pg, g, sid, e, log):
    """The same for the spine: a carrier that takes no share of the humerus hangs on a vertebra, on the scapula or between them (rho); in an arm
    pose that does not matter, when the trunk or neck bends it does. Tried: as it is, rho growing along the muscle to 0, 0.5 or 1, the same
    rho for all, and the carrier's vertebra taken at its own height; kept: the one that tears least over the poses BRACE."""
    rig = pg.rig; i = pg.by[sid]["idx"]; side = sid[-1]; hs = [h for h in rig["helpers"] if h["id"].startswith("mus%d_" % i) and h["f"][0] == 0]
    trunk = sid[:-2] not in G.ATT or not G.ATT[sid[:-2]][1][0].startswith(("scapula", "clavicle"))
    if not hs or not trunk:
        return None
    J, gx, gy = nodes(rig, side); jid = "shoulder_" + side; fr_ = dict(rig); fr_["segments"] = [dict(name=s[0], par=s[1]) for s in rig["segs"]]
    P = []
    for r, qs in BRACE.items():
        for q in qs:
            p = FK.default_pose(fr_); d = next(x for x in rig["regions"] if x["id"] == r)["dof"]; p["regions"][r] = [min(max(a, x["lo"]), x["hi"]) for a, x in zip(q, d)]; P.append(p)

    def torn():
        return sum(pg.tear(i, pg.blend(pg.V[i], e[4], e[5], M))["area"] for M in (FK.fk(fr_, p) for p in P))
    MM = {(a, b): PR.fk(dict(rig), {jid: {"flex": gx[a], "abd": gy[b]}}) for a in range(len(gx)) for b in range(len(gy))}
    if sid[:-2] in G.ATT:
        m = G.Muscle(g, sid); d, p = m.geo(m.fd), m.geo(m.fp); s = p / np.maximum(p + d, 1e-9)
        sh = [float(s[np.argmin(np.linalg.norm(m.v - h["x"]["p"], axis=1))]) for h in hs]
    else:
        sh = None
    lev = [(L["seg"], L["c"][1]) for r in rig["regions"] for L in r["levels"]]; own = [min(lev, key=lambda z: abs(z[1] - h["x"]["p"][1]))[0] for h in hs]
    fr = [{c: MM[c][h["seg"]].copy() for c in MM} for h in hs]; old = [(h["rho"], h["f"][0], h["x"], h["tref"]) for h in hs]; best = (torn(), "as it is", old); t0 = best[0]
    if t0 < 200:
        return None
    opt = [("%g along" % k, [min(RHOS, key=lambda r: abs(r - k * x)) for x in sh]) for k in (0.5, 1.0)] if sh else []
    opt += [("%g" % r, [r] * len(hs)) for r in (0.0, 0.25, 0.5, 1.0)]
    for nm, rho in opt:
        for tn, tr in (("", [h["tref"] for h in hs]), (" own height", own)):
            new = [C.table(fr[j], MM, g.seg, np.array(h["x"]["p"]), gx, gy, tr[j], True, 0.0, rho[j]) + (tr[j],) for j, h in enumerate(hs)]
            for h, (r, f, x, t) in zip(hs, new):
                h.update(rho=r, x=x, tref=t)
            t = torn()
            if t < best[0] - 1:
                best = (t, nm + tn, new)
    for h, (r, f, x, t) in zip(hs, best[2]):
        h.update(rho=r, x=x, tref=t)
    log("  %-52s spine base %s: torn %.0f -> %.0f mm2 (sum of %d spine poses)" % (sid, best[1], t0, best[0], len(P)))
    return best[1]


def level(pg, sid, e, W0, log):
    """A fascia sheet (FOLLOW) lies on muscles that are bound to different bones side by side, and its trunk part jumped with them (pelvis next
    to L2 over one edge: a torn strip in trunk flexion). Its trunk part is read as one number, the place along the spine (pelvis, L5 .. C1,
    head; half from the muscles under it, half from its own weights W0 before the rule), smoothed over the sheet and given back as the two
    neighbouring vertebrae. In an arm pose no trunk bone moves, so the shapes of the shoulder rule stay. Kept only if it tears less."""
    import scipy.sparse as sp
    rig = pg.rig; i = pg.by[sid]["idx"]; v = pg.V[i]; fr_ = dict(rig); fr_["segments"] = [dict(name=s[0], par=s[1]) for s in rig["segs"]]; P = []
    for r, qs in BRACE.items():
        for q in qs:
            p = FK.default_pose(fr_); d = next(x for x in rig["regions"] if x["id"] == r)["dof"]; p["regions"][r] = [min(max(a, x["lo"]), x["hi"]) for a, x in zip(q, d)]; P.append(FK.fk(fr_, p))

    def torn(x):
        return sum(pg.tear(i, pg.blend(v, x[4], x[5], M))["area"] for M in P)
    t0 = torn(e)
    if t0 <= LEVEL_MM2:
        return e
    ts = trunk_segs(rig); n, h = len(rig["segs"]), pg.names.index("head") + 1; W = dense((0, e[4], e[5]), n); O = only(np.pad(W0, ((0, 0), (0, n - W0.shape[1]))), ts, v, pg.names.index("vT5"))
    u, _, l0 = pg.edges(i); A = sp.coo_matrix((1 / np.maximum(l0, 1.0), (u[:, 0], u[:, 1])), shape=(len(v),) * 2); A = (A + A.T).tocsr(); d = np.maximum(np.asarray(A.sum(1)).ravel(), 1e-9)
    own = O[:, :h] @ np.arange(h); w = W[:, :h].sum(1); s = np.where(w > 0.02, (1 - LEVEL_OWN) * (W[:, :h] @ np.arange(h)) / np.maximum(w, 1e-9) + LEVEL_OWN * own, own)
    for _ in range(LEVEL_STEPS):
        s = 0.5 * s + 0.5 * (A @ s) / d
    N = W.copy(); N[:, ts] = 0; room = 3 - (N > 0.002).sum(1); c = N.sum(1); lo = np.clip(np.floor(s).astype(int), 0, h - 2); t = np.where(room >= 2, s - lo, np.round(s - lo)); k = np.arange(len(v))
    N[k, lo] += (1 - t) * (1 - c); N[k, lo + 1] += t * (1 - c); N[room < 1] = W[room < 1]; x = encode(v, N, np.zeros(len(v), bool)); t1 = torn(x)
    log("  %-52s place along the spine smoothed: torn %.0f -> %.0f mm2 (sum of %d spine poses)" % (sid, t0, t1, len(P)))
    return x if t1 < t0 else e


def put_weights(src, rig, blob, enc):
    """new weight chunks for the structures of enc, every other chunk copied"""
    chunks, off, sk = [], 0, []
    for e in rig["skin"]:
        if e[0] in enc:
            pal, K, b, nc = enc[e[0]][:4]; sk.append([e[0], e[1], K, pal, off, nc])
        else:
            b = blob[e[4]:e[4] + Q.parse_skin(e, blob)]; sk.append([e[0], e[1], e[2], e[3], off, e[5]])
        chunks.append(b); off += len(b)
    rig["skin"] = sk
    src["weights_zlib_b64"] = base64.b64encode(zlib.compress(b"".join(chunks), 9)).decode("ascii")


def relevel(key, page_dir, rig_in, before, out, log=print):
    """only the level() step, on a rig that has the rule; before: the rig the rule was given (a full run does the same at its end)"""
    src = json.loads(Path(rig_in).read_text(encoding="utf-8")); pg = T.Page(key, page_dir, rig_in); old = T.Page(key, page_dir, before); enc = {}
    for sid in [b + "_" + s for b in LEVEL for s in "lr" if b + "_" + s in src["rig"]["q562"]["structures"]]:
        i = pg.by[sid]["idx"]; o = pg.W[i]; e = (None,) * 4 + (o[1], o[2]); x = level(pg, sid, e, dense(old.W[i], len(old.rig["segs"])), log)
        if x is not e:
            enc[i] = x
    put_weights(src, src["rig"], pg.blob, enc); Path(out).write_text(json.dumps(src, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


LEVEL = ("zan_investing_abdominal_fascia",)
FOLLOW = ("clavipectoral_fascia", "zan_clavipectoral_fascia", "pectoral_fascia", "deltoid_fascia", "zan_investing_abdominal_fascia",
          "zan_medial_intermuscular_septum_of_arm", "brachial_fascia", "zan_brachial_fascia")
HOLD = 0.35                                 # pull of a sheet towards the muscles it lies on, against 1 for keeping its own shape


WALL = ("rectus_abdominis", "pyramidalis")     # take the binding of the external oblique (its aponeurosis) where that covers them
WALL_MM = (10.0, 25.0)                      # mm from the external oblique: fully its binding / fully their own


def wall(pg, sid, nseg):
    """-> dense weights of a muscle inside the rectus sheath: those of the nearest external-oblique vertices, fading to its own where it
    is not covered (costal end)"""
    from scipy.spatial import cKDTree
    i = pg.by[sid]["idx"]; e = pg.by["external_oblique_" + sid[-1]]["idx"]; v = pg.V[i]
    d, n = cKDTree(pg.V[e]).query(v, k=12); w = 1.0 / np.maximum(d, 2.0) ** 2; w /= w.sum(1, keepdims=True)
    A = np.einsum("nk,nkc->nc", w, dense(pg.W[e], nseg)[n]); a = 1.0 - Q.sstep((d[:, 0] - WALL_MM[0]) / (WALL_MM[1] - WALL_MM[0]))
    W = a[:, None] * A + (1 - a)[:, None] * dense(pg.W[i], nseg)
    _, k = cKDTree(v).query(v, k=9)
    for _ in range(6):                                                       # even out the steps between neighbouring picks
        W = 0.5 * W + 0.5 * W[k].mean(1)
    return W, a


class Hosts:
    """muscles and bones a sheet can lie on (its side + midline), posed at every node with the new binding"""
    def __init__(self, pg, side, enc, cor, gx, gy):
        from scipy.spatial import cKDTree
        o = "_l" if side == "r" else "_r"
        self.L = [x["idx"] for x in pg.S if x["sys"] in ("muscle", "bone") and not x["id"].endswith(o) and "platysma" not in x["id"]]
        self.pg, self.enc, self.cor, self.side, self.gx, self.gy = pg, enc, cor, side, gx, gy
        self.P = np.vstack([pg.V[i] for i in self.L]); self.own = np.repeat(np.arange(len(self.L)), [len(pg.V[i]) for i in self.L])
        self.at = np.r_[0, np.cumsum([len(pg.V[i]) for i in self.L])]; self.tree = cKDTree(self.P); self.M = {}
        self.sub = {}; self.KD = cKDTree

    def bind(self, v, k=4):
        """each point -> k nearest vertices of the one nearest host (host number, global ids, weights)"""
        _, n = self.tree.query(v); h = self.own[n]; ids = np.zeros((len(v), k), int); w = np.zeros((len(v), k))
        for a in np.unique(h):
            m = h == a
            if a not in self.sub:
                self.sub[a] = self.KD(self.P[self.at[a]:self.at[a + 1]])
            d, j = self.sub[a].query(v[m], k=k); ids[m] = j + self.at[a]; w[m] = 1.0 / np.maximum(d, 0.3) ** 2
        return h, ids, w / w.sum(1, keepdims=True)

    def weights(self, a, nseg):
        i = self.L[a]
        if i in self.enc:
            return dense((0, self.enc[i][4], self.enc[i][5]), nseg)
        o = self.pg.W[i]
        return dense(o, nseg) if o[0] == "skin" else np.eye(nseg)[np.full(len(self.pg.V[i]), o[1])]

    def posed(self, a, c):
        """-> posed vertices and turns of host a at node c"""
        pg = self.pg; i = self.L[a]
        if c not in self.M:
            self.M[c] = PR.fk(pg.rig, {"shoulder_" + self.side: {"flex": self.gx[c[0]], "abd": self.gy[c[1]]}})
        M = self.M[c]; v = pg.V[i]; o = pg.W[i]
        if i in self.enc:
            sg, w = self.enc[i][4], self.enc[i][5]; D = self.cor.get(i)
            if D and c != (1, 1):
                v = v + D[c[1] * len(self.gx) + c[0]]
        elif o[0] == "rigid":
            R = M[o[1]][:3, :3]; return v @ R.T + M[o[1]][:3, 3], np.broadcast_to(R, (len(v), 3, 3))
        else:
            sg, w = o[1], o[2]; v = PR.cor_apply(M, i, v)
        return pg.blend(v, sg, w, M), turn(pg.blend, sg, w, M)[1]


def follow(pg, g, sid, hs, log):
    """a sheet of fascia goes with the muscles and bones it lies on at rest; where two of them part it stretches evenly between them"""
    t0 = time.time(); m = G.Sheet(g, sid); nseg = len(pg.rig["segs"]); h, ids, w = hs.bind(m.v); rig = dict(pg.rig); jid = "shoulder_" + sid[-1]
    W = np.zeros((m.n, nseg))
    for a in np.unique(h):
        q = h == a; W[q] = np.einsum("nk,nkc->nc", w[q], hs.weights(a, nseg)[ids[q] - hs.at[a]])
    W = m.smooth(W, 8); m.prepare(HOLD); P, MM = {}, {}
    for ix in range(len(hs.gx)):
        for iy in range(len(hs.gy)):
            c = (ix, iy); MM[c] = PR.fk(rig, {jid: {"flex": hs.gx[ix], "abd": hs.gy[iy]}})
            if c == (1, 1):
                P[c] = m.v.copy(); continue
            tg = np.zeros_like(m.v)
            for a in np.unique(h):
                q = np.where(h == a)[0]; p, R = hs.posed(a, c); j = ids[q] - hs.at[a]; off = m.v[q][:, None] - hs.P[ids[q]]
                tg[q] = np.einsum("nk,nkc->nc", w[q], p[j] + np.einsum("nkab,nkb->nka", R[j], off))
            P[c] = m.hold(tg)
    wn = np.array([0.25 if c[0] > 2 and c[1] > 2 else 1.0 for c in P]); core = [c for c in P if not (c[0] > 2 and c[1] > 2)]
    use = np.where((W * (W >= -np.sort(-W, 1)[:, 7:8])).max(0) > 1e-3)[0]; fr = {c: [MM[c][k] for k in use] for c in P}
    B = C.rebind(pg, m, P, wn, fr, W[:, use]); e, t, ts0 = C.quality(pg, m, P, fr, B, core); W0 = W; W = np.zeros_like(W); W[:, use] = B
    if e > FIT_MM or t - ts0 > FIT_TORN:                                     # the hosts' carriers do not take the sheet there: its own
        ts = trunk_segs(rig); miss = {}
        for k in (None, g.seg["hum"], g.seg["scap"], g.seg["clav"]):
            X = {c: np.eye(4) if k is None else MM[c][k] for c in P}
            miss[k] = np.max([np.linalg.norm(m.v @ X[c][:3, :3].T + X[c][:3, 3] - P[c], axis=1) for c in P], 0)
        feet = [(np.where(x < 1.5)[0], k) for k, x in miss.items() if (x < 1.5).sum() >= 12]
        if not feet:                                                         # lies still on no bone: the four vertices that come closest to it
            k = min(miss, key=lambda k: np.sort(miss[k])[3]); feet = [(np.argsort(miss[k])[:4], k)]
        rows = only(W0, ts, m.v, pg.names.index("vT5")) if feet[0][1] is None else None; own = bind(pg, g, m, P, MM, feet, rows, hs.gx, hs.gy, False)
        log("  %-52s own carriers %d on %s  miss p95 %.1f mm  torn %.0f (solved %.0f; on its hosts' %.1f mm, %.0f) mm2  %.0f s"
            % (sid, own[1]["carriers"], [len(f) for f, _ in feet], own[1]["miss_p95_mm"], own[1]["torn_mm2"], ts0, e, t, time.time() - t0))
        return own[0], dict(rule="follow", **own[1])
    enc = encode(pg.V[m.i], W[m.inv], np.zeros(len(m.inv), bool))
    log("  %-52s follow, %d frames  miss p95 %.1f mm  torn %.0f (solved %.0f) mm2  controls %d/%d  %.0f s" % (sid, len(use), e, t, ts0, enc[3], len(m.inv), time.time() - t0))
    return enc, dict(rule="follow", frames=len(use), miss_p95_mm=round(e, 1), torn_mm2=round(t), torn_solved_mm2=round(ts0), controls=enc[3])


def run(key, page_dir, rig_in, out, rep=None, log=print, only_ids=None, cache=None):
    src = json.loads(Path(rig_in).read_text(encoding="utf-8"))
    rig = src["rig"]; done = set((rig.get("q562") or {}).get("structures") or [])
    names = [b + "_" + s for b in list(G.ATT) + list(TRUNK_ONLY) for s in "lr"]
    if only_ids:
        names = [n for n in names if n in only_ids]
    if done:                                                                 # already patched: the output is the input, byte for byte
        Path(out).write_bytes(Path(rig_in).read_bytes()); log("Q562_RULE %s: 0 structures (%d already) -> %s" % (key, len(done), out))
        return {}
    pg = T.Page(key, page_dir, rig_in); nseg0 = len(rig["segs"]); g = {s: G.Girdle(pg, s) for s in "lr"}
    enc, report = {}, {}
    for sid in names:
        if sid not in pg.by or pg.W[pg.by[sid]["idx"]][0] != "skin":
            log("  %s: not on this page / rigid, skipped" % sid); continue
        i = pg.by[sid]["idx"]
        if sid[:-2] in G.ATT:
            f = Path(cache) / (key + "_" + sid + ".pkl") if cache else None      # development only
            if f and f.exists():
                e, D, report[sid] = pickle.load(open(f, "rb"))
            else:
                e, D, report[sid] = girdle(pg, g[sid[-1]], sid, log)
                if f:
                    pickle.dump((e, D, report[sid]), open(f, "wb"))
            _, gx, gy = nodes(rig, sid[-1]); n0 = len(pg.rig["segs"]); f = Path(cache) / ("%s_%s_c%d.pkl" % (key, sid, n0)) if cache else None
            if f and f.exists():
                enc[i], report[sid], a, b = pickle.load(open(f, "rb")); pg.rig["segs"] += a; pg.rig["helpers"] += b
                continue
            h0 = len(pg.rig["helpers"]); enc[i], report[sid] = add_carriers(pg, g[sid[-1]], sid, e, D, gx, gy, log)
            if f:
                pickle.dump((enc[i], report[sid], pg.rig["segs"][n0:], pg.rig["helpers"][h0:]), open(f, "wb"))
        else:
            W0 = dense(pg.W[i], len(rig["segs"])); ts = trunk_segs(rig); f = 1 - W0[:, ts].sum(1)
            if f.max() < 0.02:
                continue
            W = only(W0, ts, pg.V[i], pg.names.index("vT5")); enc[i] = encode(pg.V[i], W, np.zeros(len(W), bool))
            report[sid] = dict(rule="strip", vertices_changed=int((f > 0.02).sum()), controls=enc[i][3])
    for sid in [b + "_" + s for b in WALL for s in "lr"]:
        if sid in pg.by and pg.W[pg.by[sid]["idx"]][0] == "skin" and (not only_ids or sid in only_ids) and "external_oblique_" + sid[-1] in pg.by:
            i = pg.by[sid]["idx"]; W, a = wall(pg, sid, len(rig["segs"])); enc[i] = encode(pg.V[i], W, np.zeros(len(W), bool))
            report[sid] = dict(rule="wall", covered=round(float((a > 0.5).mean()), 2), controls=enc[i][3])
    for s in "lr":
        fs = [b + "_" + s for b in FOLLOW if b + "_" + s in pg.by and (not only_ids or b + "_" + s in only_ids) and pg.W[pg.by[b + "_" + s]["idx"]][0] == "skin"]
        if fs:
            _, gx, gy = nodes(rig, s); hs = Hosts(pg, s, dict(enc), {}, gx, gy)
        for sid in fs:
            i = pg.by[sid]["idx"]; n0, h0 = len(pg.rig["segs"]), len(pg.rig["helpers"]); f = Path(cache) / ("%s_%s_c%d.pkl" % (key, sid, n0)) if cache else None
            if f and f.exists():
                enc[i], report[sid], a, b = pickle.load(open(f, "rb")); pg.rig["segs"] += a; pg.rig["helpers"] += b
                continue
            enc[i], report[sid] = follow(pg, g[s], sid, hs, log)
            if f:
                pickle.dump((enc[i], report[sid], pg.rig["segs"][n0:], pg.rig["helpers"][h0:]), open(f, "wb"))
    for sid in report:
        if "carriers" in report[sid]:
            report[sid]["rotation_share"] = spin(pg, g[sid[-1]], sid, enc[pg.by[sid]["idx"]], log)
            report[sid]["spine_base"] = brace(pg, g[sid[-1]], sid, enc[pg.by[sid]["idx"]], log)
        if sid[:-2] in LEVEL:
            i = pg.by[sid]["idx"]; enc[i] = level(pg, sid, enc[i], dense(pg.W[i], nseg0), log)
    # ---- weights: new chunks for these structures, every other chunk copied
    put_weights(src, rig, pg.blob, enc)
    # ---- correctives: the structures' shoulder entries out, own grid in (after the shoulder / hip ones, before the one-dof list)
    cblob = zlib.decompress(base64.b64decode(src["corrective_zlib_b64"])); buf = bytearray()
    dropped = 0
    for c in (rig.get("correctives") or []) + (rig.get("correctives_1d") or []):
        ents = []
        for si, nv, o, nn, nc in c["ent"]:
            if si in enc and c["src"].startswith("shoulder"):
                dropped += 1; continue
            buf += b"\0" * (-len(buf) % 4); ents.append([si, nv, len(buf), nn, nc]); buf += cblob[o:o + Q.cor_chunk_len(nv, o, nn, nc)]
        c["ent"] = ents
    rig["segs"], rig["helpers"] = pg.rig["segs"], pg.rig["helpers"]          # the carriers, appended after the existing ones
    src["corrective_zlib_b64"] = base64.b64encode(zlib.compress(bytes(buf), 9)).decode("ascii")
    rig["q562"] = dict(rule="shoulder-girdle muscles share their bones' motion along their own length, attachments 100 % on the bone (scripts/anatomy/q562/girdle_rule_q562.py)",
                       note="display rule, not anatomy: rule-based / our convention - solved as-rigid-as-possible shape at %d shoulder poses, carried by display segments whose motion is tabulated in steps of %g deg / mm" % (len(GX) * len(GY) - 1, C.U),
                       structures=sorted(report), indices=sorted(enc), first_segment=nseg0, carriers=len(rig["segs"]) - nseg0,
                       miss_p95_mm=max(r.get("miss_p95_mm", 0) for r in report.values()))
    Path(out).write_text(json.dumps(src, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    if rep:
        Path(rep).write_text(json.dumps(report, indent=1))
    log("Q562_RULE %s: %d structures, %d carriers, %d old shoulder entries dropped; weights %.0f KB, rig %.0f KB, correctives %.0f KB -> %s"
        % (key, len(report), len(rig["segs"]) - nseg0, dropped, len(src["weights_zlib_b64"]) * .75 / 1024,
           len(zlib.compress(json.dumps(rig, separators=(",", ":")).encode(), 9)) / 1024, len(src["corrective_zlib_b64"]) * .75 / 1024, out))
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("key", choices=["base_m", "base_f"]); ap.add_argument("--page-dir", required=True); ap.add_argument("--rig", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--json"); ap.add_argument("--cache", help="development: keep the solved muscles here"); ap.add_argument("--only", help="experiments: structure ids, comma separated")
    ap.add_argument("--relevel", metavar="BEFORE", help="only the last step (level) on a rig that has the rule; BEFORE = the rig the rule was given")
    a = ap.parse_args(argv)
    if a.relevel:
        return relevel(a.key, a.page_dir, a.rig, a.relevel, a.out, lambda *x: print(*x, flush=True))
    run(a.key, a.page_dir, a.rig, a.out, a.json, lambda *x: print(*x, flush=True), set(a.only.split(",")) if a.only else None, a.cache)


if __name__ == "__main__":
    main()
