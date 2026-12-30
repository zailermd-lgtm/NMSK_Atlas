#!/usr/bin/env python3
"""Q504: pose rule for six muscles of Base · Male / Base · Female - pectineus, adductor longus, adductor brevis, adductor magnus (hip
flexion) and sartorius, gracilis (knee flexion) - so that their length changes with the pose the way their cited action says.

    python3 scripts/anatomy/q504/adductor_pes_q504.py base_m --page-dir DIR --rig RIG_IN.json --out RIG_OUT.json [--cache DIR] [--json REP]

Chain position: after scripts/anatomy/q502/popliteus_rule_q502.py. Changes ONLY the six muscles named above (both sides): it appends the
correctives hip_{l,r}_q504 and knee_{l,r}_q504 and the note rig["q504"]; every other structure, weight and corrective stays byte for byte.
Idempotent: a rig that already carries rig["q504"] is written out unchanged.

Owner 2026-12-29: "the tendon is anchored to the bone, but the bone cannot change shape when the posture changes"; "muscles must stretch
and shorten with the posture; the length is not constant". Measured on the live rig (Q502 audit, scripts/anatomy/q504/verify_hip_lengths_q504.py):
  * HIP. Both ends of each adductor sit on their bones in the posed mesh (pelvis / femur), except the female adductor magnus whose ischial
    origin is skinned to the femur (it travels 15 mm with the thigh at 90 deg). The straight line between the bone-carried ends gets
    SHORTER with hip flexion for pectineus, adductor longus and brevis and LONGER for adductor magnus, as the cited actions say (flexors /
    hamstring-part extensor), but the skinned belly bunches up at the groin (pectineus cross-section +27..+79 %), so its centre line got
    LONGER at 90 deg. Rule: per hip angle (NODES) the centre line moves as little as possible so that its two end slabs sit where their bones
    carry them (origin: pelvis, insertion: femur), it bends no more than at rest + B1, stays out of the bones, and its length follows the
    bone-carried ends: L = rest length + (change of the straight origin-insertion distance). No length is held: the length is what the
    bones give (the straight-line muscle model of Dostal, Soderberg & Andrews 1986, doi:10.1093/ptj/66.3.351, as a convention).
  * KNEE. Sartorius and gracilis pass the knee ~10 mm behind the flexion axis after Q497 and shorten only 1-2 %. Rule: the Q497 knee glide
    once more for these two muscles only, goal 20 mm behind the axis where they pass the knee (owner: "in knee flexion the pes anserinus
    muscles shift backwards at knee level"), no companions moved, skin ease at hip+knee 90 and knee 120.
THIS IS A DISPLAY RULE, NOT A SIMULATION (rule-based / our convention). Magnitudes are not cited (no moment-arm data were opened for these
muscles except adductor magnus: Nemeth & Ohlsen 1985, doi:10.1016/0021-9290(85)90005-3, extensor arm 15 mm at 0 deg, growing to 75 deg)."""
from __future__ import annotations

import argparse
import base64
import json
import shutil
import sys
import zlib
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

HERE = Path(__file__).resolve().parent
for _p in ("q478", "q497", "q502", "q403"):
    sys.path.insert(0, str(HERE.parent / _p))
import glide_q478 as G  # noqa: E402

HIP = ["pectineus_%s", "adductor_longus_%s", "adductor_brevis_%s", "adductor_magnus_%s"]
KNEE = ["sartorius_%s", "gracilis_%s"]
NODES = [30, 60, 90, 110, 132]                      # hip nodes (the Q478 grid)
KNEE_GOAL, KNEE_MA = -20.0, 10.0                    # mm behind the axis; mm/rad (the centre line kept no longer than rest - KNEE_MA x angle)
KNEE_MA_Q514 = 14.0                                 # Q514 knee (tibia turning inwards with flexion): sartorius came out -1.4 / -1.9 % at 90 / 120
                                                    # with 10, against the verifier's >= 2 % shorter (cited flexor) - a stronger pull, same cell
KNEE_RAMP = 90.0                                    # deg over which the goal is reached (Q497: 45; slower here so gracilis stays out of bone at 45 deg)
PAR = dict(G.W0, roi=(0, 1), clr=3.0, b1=0.25, wb=12.0, wd=2e-3, ws=0.05, wo=2.0, we=5.0, wm=1.0, wc=0.02, wt=0.02, lat=0.0, med=0.0)
SKIN_SIGMA = (8.0, 12.0, 16.0)


class HTube(G.Tube):
    """a hip muscle whose two end slabs are carried by their own bones (origin: pelvis, insertion: femur)"""

    def __init__(self, rg, sid, sd):
        super().__init__(rg, sid, sd, "hip", dict(PAR))
        self.free[:] = 1.0
        kn = rg.J["knee_%s" % sd]
        ins_last = np.linalg.norm(self.c0[-1] - kn) < np.linalg.norm(self.c0[0] - kn)
        self.ins, self.org = (self.n - 1, 0) if ins_last else (0, self.n - 1)
        self.pe, self.fe = rg.names.index("pelvis"), rg.names.index("fem_%s" % sd)
        self.ch0 = float(np.linalg.norm(self.c0[self.org] - self.c0[self.ins]))

    def ends(self, M):
        o = M[self.pe][:3, :3] @ self.c0[self.org] + M[self.pe][:3, 3]
        i = M[self.fe][:3, :3] @ self.c0[self.ins] + M[self.fe][:3, 3]
        return o, i

    def target_len(self, M):
        o, i = self.ends(M)
        return self.l0.sum() + float(np.linalg.norm(o - i)) - self.ch0

    def solve(self, ang, d0):
        P = self.par; M = self.rg.M({"hip_%s" % self.sd: {"flex": float(ang)}})
        c1 = G.PM._centres(self.rg.posed(self.id, M), self.sl)
        o, i = self.ends(M); Lt = self.target_len(M); n = self.n

        def E(z):
            d = z.reshape(n, 3); p = c1 + d
            l = np.linalg.norm(np.diff(p, axis=0), axis=1); lr = l / self.l0 - 1.0
            J = P["wb"] * (np.maximum(np.linalg.norm(self._turns(p), axis=1) - self.b0 - P["b1"], 0) ** 2).sum()
            J += P["wc"] * (np.minimum(lr, 0) ** 2).sum() + P["wt"] * (np.maximum(lr, 0) ** 2).sum()
            J += P["we"] * (((p[self.org] - o) ** 2).sum() + ((p[self.ins] - i) ** 2).sum())
            J += P["wm"] * (l.sum() - Lt) ** 2
            J += P["wd"] * (d ** 2).sum() + P["ws"] * (np.diff(d, axis=0) ** 2).sum()
            sd = np.min([G.query(g, (p - M[k][:3, 3]) @ M[k][:3, :3]) for k, g in self.g], 0)
            sd0 = np.min([G.query(g, (c1 - M[k][:3, 3]) @ M[k][:3, :3]) for k, g in self.g], 0)
            return J + P["wo"] * (np.maximum(np.minimum(self.clr, sd0) - sd, 0) ** 2).sum()
        r = minimize(E, d0.ravel(), method="L-BFGS-B", options=dict(maxiter=400, maxfun=200000))
        d = r.x.reshape(n, 3)
        self.d[ang] = d
        return d


def skin_E(page_dir, rig_path, cache):
    sys.path.insert(0, str(HERE.parent / "q399"))
    import eval_q399 as EV
    EV.U.STATES["hip90"] = {"j": {"hip_l": {"flex": 90}, "hip_r": {"flex": 90}}}
    return EV.Eval(Path(page_dir).resolve(), str(rig_path), states=["hip90", "hipknee"], cache=cache)


def ease(rg, E, sid, sd, off):
    """ease the offsets off (Gaussian, SKIN_SIGMA, rest space) round vertices they would put outside the posed skin at hip 90 / hip+knee 90"""
    if E is None:
        return off, 0
    v = rg.V[sid]; held = np.zeros(len(v), bool); k = 90
    st = (("hip90", rg.M({"hip_%s" % sd: {"flex": 90}})), ("hipknee", rg.M({"hip_%s" % sd: {"flex": 90}, "knee_%s" % sd: {"flex": 90}})))
    o0 = [E.test(s, rg.posed(sid, M))[0] for s, M in st]
    for sg in SKIN_SIGMA + (None,):
        bad = np.zeros(len(v), bool)
        for (s, M), b0 in zip(st, o0):
            bad |= E.test(s, rg.posed(sid, M, off[k]))[0] & ~b0
        if not bad.any() or sg is None:
            return off, int(bad.sum())
        held |= bad
        w = 1.0 - np.max(np.exp(-(np.linalg.norm(v[:, None, :] - v[None, held, :], axis=2) / sg) ** 2), axis=1)
        off = {a: o * w[:, None] for a, o in off.items()}
    return off, int(bad.sum())


def hip_stage(key, page_dir, rig_in, rig_out, cache, report):
    G.SEGS = {"hip": ("pelvis", "fem_%s")}
    rg = G.Rig(key, page_dir, rig_in, None if cache is None else str(Path(cache) / "hip"))
    E = skin_E(page_dir, rig_in, None if cache is None else str(Path(cache) / ("skin_hip_%s" % key))) if cache is not None else None
    dof0 = {j["id"]: j["dof"][0] for j in rg.rig["joints"]}
    cors = []
    for sd in "lr":
        jid = "hip_%s" % sd
        pose = {a: rg.M({jid: {"flex": float(a)}}) for a in NODES}
        ent = {}
        for t in HIP:
            sid = t % sd
            if sid not in rg.by:
                continue
            tb = HTube(rg, sid, sd); d = np.zeros((tb.n, 3))
            M90 = pose[90]; c90 = G.PM._centres(rg.posed(sid, M90), tb.sl); o90, i90 = tb.ends(M90)
            dl = float(np.linalg.norm(np.diff(c90, axis=0), axis=1).sum()) / tb.l0.sum() - 1.0
            drift = max(np.linalg.norm(c90[tb.org] - o90), np.linalg.norm(c90[tb.ins] - i90))
            want = tb.target_len(M90) / tb.l0.sum() - 1.0
            if drift < 2.0 and dl * want > 0 and abs(dl) >= 0.8 * abs(want):
                # already right: both ends on their bones and the length change has the bone-given sign and >= 80 % of its size -> left as it is
                report[sid] = {"skipped": "already right", "hip 90": dict(before=round(100 * dl, 1), bone_ends=round(100 * want, 1), end_drift_mm=round(float(drift), 1))}
                print("%s %s: %s" % (key, sid, report[sid]), flush=True)
                continue
            for a in NODES:
                d = tb.solve(a, d)
            off = {a: np.einsum("nji,nj->ni", rg.turn(sid, pose[a]), tb.shift(a)) for a in NODES}
            off, left = ease(rg, E, sid, sd, off)
            ent[sid] = {i + 1: off[a] for i, a in enumerate(NODES)}
            rp = report.setdefault(sid, {"skin_left_hip90": left})
            for a in NODES:
                L0 = tb.l0.sum()
                c = G.PM._centres(rg.posed(sid, pose[a]), tb.sl); c2 = G.PM._centres(rg.posed(sid, pose[a], off[a]), tb.sl)
                rp["hip %d" % a] = dict(before=round(100 * (np.linalg.norm(np.diff(c, axis=0), axis=1).sum() / L0 - 1), 1),
                                       after=round(100 * (np.linalg.norm(np.diff(c2, axis=0), axis=1).sum() / L0 - 1), 1),
                                       bone_ends=round(100 * (tb.target_len(pose[a]) / L0 - 1), 1),
                                       max_mm=round(float(np.abs(off[a]).max()), 1))
            print("%s %s: %s" % (key, sid, {k: v for k, v in rp.items() if k.startswith("hip 90") or k.startswith("skin")}), flush=True)
        e2 = {}
        for sid, nd in ent.items():
            m = np.max([np.abs(o).max(1) for o in nd.values()], 0) > G.UNIT / 2
            if m.any():
                e2[rg.by[sid]["idx"]] = (np.where(m)[0], {n: o[m] for n, o in nd.items()})
        cors.append(dict(id="%s_q504" % jid, src=jid, gx=[float(dof0[jid]["q0"])] + [float(a) for a in NODES], gy=[0.0], ent=e2))
    import psd_q403 as P3
    new, blob = P3.pack(cors, unit=G.UNIT)
    src = json.loads(Path(rig_in).read_text(encoding="utf-8"))
    old = bytearray(zlib.decompress(base64.b64decode(src["corrective_zlib_b64"])))
    while len(old) % 4:
        old.append(0)
    for c in new:
        for e in c["ent"]:
            e[2] += len(old)
    src["rig"]["correctives_1d"] = list(src["rig"].get("correctives_1d") or []) + new
    src["corrective_zlib_b64"] = base64.b64encode(zlib.compress(bytes(old) + blob, 9)).decode("ascii")
    Path(rig_out).write_text(json.dumps(src, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


def knee_stage(key, page_dir, rig_in, rig_out, cache, report):
    import knee_glide_q497 as KG
    import popliteus_rule_q502  # noqa: F401  (side effect: KG.dent also eases the skin at knee 120)
    src0 = json.loads(Path(rig_in).read_text(encoding="utf-8"))
    q497 = src0["rig"].pop("q497"); n_before = len(src0["rig"]["correctives_1d"])
    tmp_in = Path(rig_out).with_suffix(".k_in.json")
    tmp_in.write_text(json.dumps(src0, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    keep = (KG.RULE, KG.ORDER, KG.GOAL, KG.MA_MIN, KG.RAMP, KG.G.companions)
    KG.RULE = {t: KG.RULE[t] for t in KNEE}; KG.ORDER = list(KNEE); KG.GOAL = KNEE_GOAL; KG.RAMP = KNEE_RAMP
    KG.MA_MIN = KNEE_MA_Q514 if src0["rig"].get("q514") else KNEE_MA
    KG.G.companions = lambda *a, **k: {}                  # only the two muscles move
    try:
        G.SEGS = {}
        rep = KG.run(key, page_dir, str(tmp_in), rig_out, cache, None)
    finally:
        KG.RULE, KG.ORDER, KG.GOAL, KG.MA_MIN, KG.RAMP, KG.G.companions = keep
        tmp_in.unlink()
    src = json.loads(Path(rig_out).read_text(encoding="utf-8"))
    for c in src["rig"]["correctives_1d"][n_before:]:
        c["id"] = c["id"].replace("_q497", "_q504")
    src["rig"]["q497"] = q497
    report["knee"] = {k: v.get("side") for k, v in rep.items()}
    return src


def run(key, page_dir, rig_in, out, cache=None, rep=None):
    src = json.loads(Path(rig_in).read_text(encoding="utf-8"))
    if src["rig"].get("q504"):
        print("%s already carries the Q504 rule: written unchanged" % rig_in)
        if out and Path(out).resolve() != Path(rig_in).resolve():
            shutil.copyfile(rig_in, out)
        return {}
    report = {}
    mid = Path(out).with_suffix(".hip.json")
    hip_stage(key, page_dir, rig_in, mid, cache, report)
    src = knee_stage(key, page_dir, mid, out, cache, report)
    mid.unlink()
    src["rig"]["q504"] = dict(
        rule="pose rule of pectineus, adductor longus / brevis / magnus (hip) and sartorius, gracilis (knee) (scripts/anatomy/q504/adductor_pes_q504.py)",
        note="display rule, not anatomy: at the hip the end slabs sit where their bones carry them and the length follows the straight origin-insertion distance (no length held); at the knee sartorius and gracilis pass 20 mm behind the flexion axis; the numbers are this project's convention",
        structures=HIP + KNEE, hip_nodes=NODES, knee_goal_mm=KNEE_GOAL, knee_ma_mm_per_rad=KNEE_MA, knee_ramp_deg=KNEE_RAMP)
    Path(out).write_text(json.dumps(src, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print("wrote %s" % out, flush=True)
    if rep:
        Path(rep).write_text(json.dumps(report, default=float, indent=1), encoding="utf-8")
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("key", choices=["base_m", "base_f"])
    ap.add_argument("--page-dir", required=True); ap.add_argument("--rig", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--cache"); ap.add_argument("--json")
    a = ap.parse_args(argv)
    run(a.key, a.page_dir, a.rig, a.out, a.cache, a.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
