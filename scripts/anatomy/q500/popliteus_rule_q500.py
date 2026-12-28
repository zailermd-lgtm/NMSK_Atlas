#!/usr/bin/env python3
"""Q500: knee-flexion display rule for the popliteus of Base · Male / Base · Female (the Q478 / Q497 corrective family).

    python3 scripts/anatomy/q500/popliteus_rule_q500.py base_m --page-dir DIR --rig RIG0.json --out RIG1.json [--cache DIR] [--json REP]

Cause (measured, popliteus_q500.py on the live build): the popliteus runs from the lateral femoral condyle (its two end slabs are skinned
to the femur) to the posterior proximal tibia (the rest to the tibia). In flexion the femoral end turns with the femur, so seen from the
tibia its tendon part swings round the knee centre to the FRONT of the axis and into the condyle / plateau: added bend 78-94 degrees,
length +10 % at 90 and +18 % at 120 degrees, moment arm -dL/dq from +14 mm at rest to -12..-22 mm in flexion, centre line inside bone.

THIS IS A DISPLAY RULE, NOT ANATOMY (badged "rule-based / our convention" on the page). Per knee angle (NODES) the free part of the centre
line - between the femoral origin (held, it stays on the condyle) and the belly on the tibia (held beyond ~50 mm from the knee centre) -
moves as little as possible so that, where it passes the knee (within BAND mm of the flexion axis), it lies GOAL mm behind the axis along
the joint's posed anterior direction, its length is drawn toward rest length - MA_MIN x flexion (rad) (a muscle behind the axis shortens in
flexion; with the belly held this is a soft aim, measured residual in the report), the added bend is soft-limited and the bone clearance kept; a node whose shift would put more of the muscle's surface inside bone
than skinning alone does (by more than BONE_TOL of its vertices) is scaled back (1, 0.75, 0.5, 0.25, 0). Nothing else moves
(no companions: the popliteal vessels and the tibial nerve already lie behind the axis, Q497). The rest pose carries no offset.
The knee action cited in this project for the popliteus is knee (tibial) rotation, which is not a degree of freedom of the rig
(data/anatomy/muscle_actions_q283.json none_lists.nodof); that it also flexes the knee weakly is recalled / unverified."""
from __future__ import annotations

import argparse
import base64
import json
import sys
import zlib
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q497"))
sys.path.insert(0, str(HERE.parent / "q478"))
import glide_q478 as G  # noqa: E402
import knee_glide_q497 as KG  # noqa: E402

NODES = KG.NODES
GOAL, BAND = -8.0, 30.0
MA_MIN = 4.0           # mm per radian: the centre line is kept no longer than rest length - MA_MIN x flexion (rad)
HOLD_ORIGIN, HOLD_BELLY = (2.0, 10.0), (40.0, 60.0)
PAR = dict(KG.W0, roi=(0, 1), wc=0.3, wt=2.0, wl=2.0, lmax=0.10, wd=6e-4, clr=3.0, wk=4.0, wm=10.0, b1=0.30, wb=12.0, ws=0.002, lat=6.0, wo=4.0)
IDS = ["popliteus_%s"]
BONE_TOL = 0.08        # share of the muscle's vertices: a node's shift may put up to this many more of them inside bone than skinning alone


class PTube(KG.KTube):
    def __init__(self, rg, sid, sd, par, ant0):
        super().__init__(rg, sid, sd, par, ant0)
        fem = rg.names.index("fem_%s" % sd); o = rg.W[rg.by[sid]["idx"]]
        wf = np.where(o[1] == fem, o[2], 0.0).sum(1)
        wfs = np.array([wf[s].mean() for s in self.sl])
        end = self.c0[int(np.argmax(wfs))]                               # the origin end (whole on the femur)
        d_or = np.linalg.norm(self.c0 - end, axis=1); d_j = np.linalg.norm(self.c0 - rg.J["knee_%s" % sd], axis=1)
        a0, a1 = HOLD_ORIGIN; b0, b1 = HOLD_BELLY
        self.free = G.sstep((d_or - a0) / (a1 - a0)) * (1.0 - G.sstep((d_j - b0) / (b1 - b0)))
        self.free[self.free < 0.02] = 0.0

    def goal(self, ang):
        return GOAL


_minimize = KG.minimize
_LAST = {}


def _spy(*a, **k):
    r = _minimize(*a, **k); _LAST["f"] = float(r.fun)
    return r


def solve_all(t):
    """forward over the nodes, then backward from the last one and once from no shift; per node the solution with the lower energy is
    kept (warm starts differ, the energy is not convex)"""
    KG.minimize = _spy
    try:
        f, d = {}, np.zeros((t.n, 3))
        for a in NODES:
            d = t.solve(a, d); f[a] = _LAST["f"]
        keep = {a: t.d[a] for a in NODES}
        for a in NODES[::-1][1:]:
            for d0 in (keep[NODES[NODES.index(a) + 1]], np.zeros((t.n, 3))):
                d = t.solve(a, d0)
                if _LAST["f"] < f[a] - 1e-9:
                    keep[a], f[a] = d, _LAST["f"]
        t.d.update(keep)
    finally:
        KG.minimize = _minimize


def in_bone(rg, sid, sd, M, off=None):
    """vertices of the posed structure deeper than 1 mm inside the posed femur / tibia / patella (3 mm distance grids)"""
    P = rg.posed(sid, M, off); best = np.full(len(P), 12.0)
    for s in KG.KNEE_SEGS:
        g = rg.grids.get(("knee_%s" % sd, s % sd))
        if g is not None:
            i = rg.names.index(s % sd); best = np.minimum(best, G.query(g, (P - M[i][:3, 3]) @ M[i][:3, :3]))
    return int((best < -1.0).sum())


def run(key, page_dir, rig_path, out=None, cache=None, rep=None):
    KG.setup(); KG.MA_MIN = MA_MIN; KG.BAND = BAND
    segs, G.SEGS = G.SEGS, {"knee": KG.KNEE_SEGS}
    try:
        rg = G.Rig(key, page_dir, rig_path, None if cache is None else str(Path(cache) / "knee"))
    finally:
        G.SEGS = segs
    if rg.rig.get("q500"):
        raise SystemExit("%s already carries the Q500 correctives" % rig_path)
    E = KG.skin_eval(page_dir, rig_path, None if cache is None else str(Path(cache) / ("skin_%s" % key))) if cache is not None else None
    pat = rg.V["patella_r"].mean(0); ant0 = np.array([0.0, 0.0, np.sign(pat[2] - rg.J["knee_r"][2])])
    dof0 = {j["id"]: j["dof"][0] for j in rg.rig["joints"]}
    cors, report = [], {}
    for sd in "lr":
        jid = "knee_%s" % sd
        pose = {a: rg.M({jid: {"flex": a}}) for a in NODES}
        ent = {}
        for t in [PTube(rg, s % sd, sd, PAR, ant0) for s in IDS if s % sd in rg.by]:
            solve_all(t)
            disp = {a: t.shift(a) for a in NODES}
            off = {a: np.einsum("nji,nj->ni", rg.turn(t.id, pose[a]), disp[a]) for a in NODES}
            off, left = KG.dent(rg, E, t.id, sd, off)
            lam_of = {}
            for a in NODES:                    # a node whose shift puts more of the muscle's surface inside bone than skinning alone: scaled back
                n0 = in_bone(rg, t.id, sd, pose[a]) + BONE_TOL * len(rg.V[t.id]); o = off[a]
                for lam in G.LAMBDA:
                    if in_bone(rg, t.id, sd, pose[a], lam * o) <= n0:
                        break
                off[a] = lam * o; lam_of[a] = lam
            m1 = {a: G.tube_of(rg, t.id, pose[a], off[a]) for a in NODES}
            ent[t.id] = {i + 1: off[a] for i, a in enumerate(NODES)}
            r = report.setdefault(t.id, {})
            for a in NODES:
                m0 = G.tube_of(rg, t.id, pose[a])
                c = G.PM._centres(rg.posed(t.id, pose[a], off[a]), t.sl)
                r["%s %d" % (jid, a)] = dict(before=[round(m0[k], 2) for k in ("bend_add", "xsec", "dlen")] if m0 else None,
                                             after=[round(m1[a][k], 2) for k in ("bend_add", "xsec", "dlen")] if m1[a] else None,
                                             side=round(t.frame(pose[a])[3](c[t.free > 0.5]), 1), shift=round(float(np.linalg.norm(disp[a], axis=1).max()), 1),
                                             lam=lam_of[a], in_bone=[in_bone(rg, t.id, sd, pose[a]), in_bone(rg, t.id, sd, pose[a], off[a])])
            r["skin_new_hipknee"] = left
            r["free"] = [round(float(x), 2) for x in t.free]
        e2 = {}
        for sid, nd in ent.items():
            m = np.max([np.abs(o).max(1) for o in nd.values()], 0) > G.UNIT / 2
            if m.any():
                e2[rg.by[sid]["idx"]] = (np.where(m)[0], {n: o[m] for n, o in nd.items()})
        cors.append(dict(id="%s_q500" % jid, src=jid, gx=[float(dof0[jid]["q0"])] + [float(a) for a in NODES], gy=[0.0], ent=e2))
        print("%s %s: popliteus vertices %d" % (key, jid, sum(len(v[0]) for v in e2.values())), flush=True)
    import psd_q403 as P3
    new, blob = P3.pack(cors, unit=G.UNIT)
    src = json.loads(Path(rig_path).read_text(encoding="utf-8"))
    old = bytearray(zlib.decompress(base64.b64decode(src["corrective_zlib_b64"])))
    while len(old) % 4:
        old.append(0)
    for c in new:
        for e in c["ent"]:
            e[2] += len(old)
    src["rig"]["correctives_1d"] = list(src["rig"].get("correctives_1d") or []) + new
    src["rig"]["q500"] = dict(rule="knee display rule of the popliteus (scripts/anatomy/q500/popliteus_rule_q500.py)",
                              note="display rule, not anatomy: least shift of the popliteus tendon part (origin and belly held) that keeps it behind the knee's flexion axis, no longer than rest length, without a kink and out of the bones; the numbers are this project's convention",
                              structures=IDS, nodes=NODES, goal_mm=GOAL, band_mm=BAND, min_moment_arm_mm=MA_MIN)
    if out:
        src["corrective_zlib_b64"] = base64.b64encode(zlib.compress(bytes(old) + blob, 9)).decode("ascii")
        Path(out).write_text(json.dumps(src, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
        print("wrote %s (+%.0f KB raw)" % (out, len(blob) / 1024), flush=True)
    if rep:
        Path(rep).write_text(json.dumps(report, default=float, indent=1), encoding="utf-8")
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("key", choices=["base_m", "base_f"])
    for a in ("--page-dir", "--rig"):
        ap.add_argument(a, required=True)
    ap.add_argument("--out"); ap.add_argument("--cache"); ap.add_argument("--json")
    a = ap.parse_args(argv)
    run(a.key, a.page_dir, a.rig, a.out, a.cache, a.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
