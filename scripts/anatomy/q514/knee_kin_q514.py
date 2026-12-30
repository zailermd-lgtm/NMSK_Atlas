#!/usr/bin/env python3
"""Q514: knee kinematics with tibial internal rotation about a medial axis and medial roll-back as functions of flexion (Base · Male /
Base · Female), plus the flexion hinge re-placed on that motion so the cruciate and collateral ligaments stay nearly isometric.
    python3 scripts/anatomy/q514/knee_kin_q514.py base_m --page-dir DIR --rig IN.json --out OUT.json [--json REP]
CHAIN: right after Q510 (AXES_JOINTS=elbow: the elbow hinge) and before Q478 / Q497 -> Q502 -> Q504 -> Q503 -> Q507 (they solve their
correctives on the knee's motion): scripts/anatomy/q510/chain_q510.sh with env KNEE_KIN=q514.

Why (Q510, PROJECT_STATE): a one-dof fixed hinge cannot hold the four knee ligaments: re-fitting the line alone left PCL +5.8 % and
FCL -17.8 % at 140 and turned biceps femoris into an extensor. The living knee does not flex about a fixed line relative to the tibia.
MOTION (in the tibia's own rest frame, applied before the flexion turn; viewer/pose/pose.js kinG, replicas q384 pose_replica kin_G,
q241 fk.kin_G, q394 under_skin fk): tibial internal rotation ROT(q) degrees about the tibial long axis (knee centre -> ankle centre)
through the centre of the medial femoral condyle (GCA circle of the medial condyle, scripts/anatomy/q510/axes_lib_q510.knee_landmarks),
then AP(q) mm forward along the tibia's anterior direction (= the femur moving back on the tibia, medially). Values from abstracts
read today in PubMed (numbers quoted as printed):
  Iwaki, Pinskerova & Freeman 2000, doi:10.1302/0301-620x.82b8.10717 (unloaded cadaver MRI): "The medial femoral condyle does not move
     anteroposteriorly with flexion to 110 degrees"; "internal rotation of the tibia around a medial axis with flexion. About 5 degrees
     of this rotation may be obligatory from 0 degrees to 10 degrees flexion; thereafter little rotation occurs to at least 45 degrees.
     Total rotation at 110 degrees is about 20 degrees".
  Johal et al. 2005, doi:10.1016/j.jbiomech.2004.02.008 (loaded living knee, interventional MRI): "from hyperextension to 120 degrees,
     the lateral femoral condyle moved posteriorly 22 mm"; "The medial femoral condyle demonstrated minimal posterior translation until
     120 degrees. Thereafter, it moved 9 mm posteriorly"; "during flexion of the knee to 120 degrees, the femur rotated externally
     through an angle of 20 degrees"; beyond 120 "both femoral condyles moved posteriorly to a similar degree".
  Nakagawa et al. 2000, doi:10.1302/0301-620x.82b8.10718 (living knee, 90 -> 162 degrees): "backward movement of the medial femoral
     condyle of 4.0 mm and ... laterally of 15 mm".
  Komistek, Dennis & Mahfouz 2003, doi:10.1097/01.blo.0000062384.79828.3b (fluoroscopy, deep flexion): lateral -12.7 mm, medial
     -2.9 mm, axial rotation > 13 degrees (context: the range between subjects is wide).
TABLE (rule-based / our convention, a smooth reading of those numbers; the ends of the range are ours): ROT 0 / 5 / 6 / 14 / 20 / 22
deg and AP 0 / 0 / 0 / 0 / 0 / 3 mm at flexion 0 / 10 / 45 / 90 / 120 / 140 (90: interpolated; 140: Johal's 120 -> full-squat
increments scaled to 20 of ~40 degrees, full-squat angle recalled / unverified). The lateral condyle then moves back ~14 mm by 120
(model's condyle spacing ~40 mm) - between Komistek's 12.7 and Johal's 22 mm.
HINGE (rule-based / our convention, as Q510): the fixed femoral line (c, a) about which the tibia turns, re-placed on top of that motion
to minimise the attachment-distance change of ACL, PCL, tibial and fibular collateral (Q507 footprints) over 0-140 in 5-degree steps,
lengthening weighted 1 (plus 3x past 3.5 %), shortening 0.3 (slack), distal bone kept >= 0.3 mm outside the femur, weak pull to the epicondylar line.
Patella keeps its own (old) coupled axis. Bones rigid (segment transforms only). Rest pose unchanged (G = I and the turn is q - q0 at
rest). Idempotent: a rig that already carries rig["q514"] is written out byte for byte.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q510"))
import axes_lib_q510 as X  # noqa: E402

KQ = [0.0, 10.0, 45.0, 90.0, 120.0, 140.0]
KROT = [0.0, 5.0, 6.0, 14.0, 20.0, 22.0]
KAP = [0.0, 0.0, 0.0, 0.0, 0.0, 3.0]
SHORT_W = 0.3
REG = 0.02
CLEAR, PEN_W = 0.3, 20.0
# popliteus (muscle-tendon unit, in vivo, uninjured knees; Kozanek et al. 2009, doi:10.1177/0363546508325664, as cited by
# scripts/anatomy/q502/verify_popliteus_q502.py): middle bundle -1.6 % at 30-60 deg, +10.2 % at 120 deg. Its femoral origin -> tibial
# belly chord (a proxy of the path, both ends pinned) is REPORTED against those length changes. Tried as a fit term (weight 1, % units):
# it moved the hinge 1.5 deg, took ACL past the 4 % cap and still left the chord ~23 % short at 120 deg - the ligaments and the
# popliteus want different hinges on this mesh - so the weight is 0 and the popliteus is handled by its own rule (Q502 floor on Q514).
POP_T = {45.0: -1.6, 120.0: 10.2}
POP_W = 0.0
SOFT_CAP, CAP_W = 3.5, 3.0      # % : lengthening past SOFT_CAP weighted CAP_W more (verify_axes_q510 cap is 4 %)
SOURCES = ["Iwaki 2000 doi:10.1302/0301-620x.82b8.10717", "Johal 2005 doi:10.1016/j.jbiomech.2004.02.008",
           "Nakagawa 2000 doi:10.1302/0301-620x.82b8.10718", "Komistek 2003 doi:10.1097/01.blo.0000062384.79828.3b",
           "Li 2004 doi:10.1177/0363546503262175", "Hosseini 2015 doi:10.1007/s00167-014-3306-9"]
NOTE = ("hinge about a femoral axis fitted to the cruciate and collateral ligament attachments on top of tibial internal rotation about "
        "a medial axis and medial roll-back with flexion (Q514; motion from Iwaki 2000 / Johal 2005 / Nakagawa 2000, hinge rule-based / our convention)")


def kin_of(rg, sd, c0):
    """the knee's glide frame on THIS page's bones: medial-condyle pivot p, internal-rotation axis u, tibial anterior f"""
    L = X.knee_landmarks(rg, sd, c0)
    a0 = np.array(X.joint(rg, "knee_" + sd)["dof"][0]["a"], float); a0 /= np.linalg.norm(a0)
    gc, ga = L["GCA"]; ga = ga if ga @ a0 > 0 else -ga
    sg = 1.0 if c0[0] > 0 else -1.0                                  # lateral = away from the midline
    p = gc - ga * 20.0 * sg * np.sign(ga[0])                         # medial condyle circle centre (slab 20 mm medial of the centre)
    ank = np.array(X.joint(rg, "ankle_" + sd)["c"], float)
    u = sg * (ank - c0) / np.linalg.norm(ank - c0)                   # right: down the leg; internal rotation positive about u
    f = np.array([0.0, 0.0, 1.0]); f -= (f @ u) * u; f /= np.linalg.norm(f)   # anterior = +z
    return dict(q=KQ, rot=KROT, ap=KAP, p=[round(float(x), 3) for x in p], u=[round(float(x), 5) for x in u],
                f=[round(float(x), 5) for x in f]), L


def pop_proxy(rg, sd):
    """popliteus: (femoral origin centroid, tibial belly centroid, rest centre-line length) - origin = its vertices within 2.5 mm of the
    femur, belly = those within 4 mm of the tibia and > 20 mm from the femur (rest); None if the page has no popliteus"""
    sid = "popliteus_" + sd
    if sid not in rg.V:
        return None
    v = rg.V[sid]
    df = X.G.query(rg.grids["knee_" + sd, "fem_" + sd], v); dt = X.G.query(rg.grids["knee_" + sd, "tib_" + sd], v)
    if (df < 2.5).sum() < 3 or ((dt < 4.0) & (df > 20.0)).sum() < 3:
        return None
    x = rg.by[sid]; sl = X.G.PM.slabs(v, x["f"], cluster=False)[0]; c = X.G.PM._centres(v, sl)
    return v[df < 2.5].mean(0), v[(dt < 4.0) & (df > 20.0)].mean(0), float(np.linalg.norm(np.diff(c, axis=0), axis=1).sum())


def glide(k, th, q0):
    ph = np.interp(th, k["q"], k["rot"]) - np.interp(q0, k["q"], k["rot"])
    ap = np.interp(th, k["q"], k["ap"]) - np.interp(q0, k["q"], k["ap"])
    R = X.rot(k["u"], ph); p = np.asarray(k["p"], float)
    return R, p - R @ p + ap * np.asarray(k["f"], float)


def solve_side(rg, sd, fps, kin=True):
    j = X.joint(rg, "knee_" + sd); c0 = np.array(j["c"], float); a0 = np.array(j["dof"][0]["a"], float); a0 /= np.linalg.norm(a0)
    q0 = j["dof"][0]["q0"]; prs = X.pairs(rg, "knee", sd, fps)
    k, L = kin_of(rg, sd, c0)
    dth = np.arange(j["dof"][0]["lo"], j["dof"][0]["hi"] + 1e-6, 5.0)
    Gs = [glide(k, th, q0) if kin else (np.eye(3), np.zeros(3)) for th in dth]
    tl, ta = L["TEA"]; ta = ta if ta @ a0 > 0 else -ta; land = np.array([tl - 25 * ta, tl + 25 * ta])
    grid = rg.grids["knee_" + sd, "fem_" + sd]; qv = X.bone_verts(rg, "tib_" + sd, c0, 45.0)

    pop = pop_proxy(rg, sd)
    ip = [(int(np.argmin(np.abs(dth - th))), tg) for th, tg in POP_T.items()]

    def pop_res(c, a):
        if pop is None:
            return np.zeros(0)
        P, Q, Lm = pop; d0 = np.linalg.norm(P - Q); out = []
        for i, tg in ip:
            R, t = T(c, a, i); out.append(POP_W * (100 * (np.linalg.norm(P - (R @ Q + t)) - d0) / Lm - tg))
        return np.array(out)

    def T(c, a, i):
        Rg, tg = Gs[i]; R = X.rot(a, dth[i] - q0); return R @ Rg, c + R @ (tg - c)

    def strains(c, a):
        out = []
        for _, P, Q in prs:
            d0 = np.linalg.norm(P - Q); row = []
            for i in range(len(dth)):
                R, t = T(c, a, i); row.append(np.linalg.norm(P - (R @ Q + t)) / d0 - 1)
            out.append(row)
        return np.array(out) * 100

    def pen(c, a):
        o = []
        for i in range(len(dth)):
            R, t = T(c, a, i); d = X.G.query(grid, qv @ R.T + t); o.append(PEN_W * np.sqrt(np.sum(np.maximum(0, CLEAR - d) ** 2)))
        return np.array(o)
    uu = np.cross(a0, [0, 1, 0]); uu /= np.linalg.norm(uu); ww = np.cross(a0, uu)

    def unpack(x):
        a = a0 + x[2] * uu + x[3] * ww; a = a / np.linalg.norm(a); return c0 + x[0] * uu + x[1] * ww, a

    def res(x):
        c, a = unpack(x); s0 = strains(c, a); s = np.where(s0 > 0, s0, SHORT_W * s0)
        return np.concatenate([s.ravel(), CAP_W * np.maximum(s0 - SOFT_CAP, 0).ravel(), REG * X.line_dist(c, a, land), pen(c, a),
                               pop_res(c, a)])
    r = least_squares(res, np.zeros(4), x_scale=[5, 5, 0.05, 0.05])
    c, a = unpack(r.x); c = c - ((c - c0) @ a) * a
    S0, S1 = strains(c0, a0), strains(c, a)
    rep = dict(c_old=c0.round(3).tolist(), a_old=a0.round(5).tolist(), c=c.round(3).tolist(), a=a.round(5).tolist(),
               moved=dict(zip(("deg", "mm"), np.round(X.axis_vs(c, a, c0, a0, c0), 2).tolist())),
               vs_TEA=np.round(X.axis_vs(c, a, tl, ta, c0), 1).tolist(), clearance_pen=round(float(pen(c, a).max()), 2),
               ligs={p[0]: dict(fixed_hinge_old=[round(float(S0[i].min()), 1), round(float(S0[i].max()), 1)],
                                new=[round(float(S1[i].min()), 1), round(float(S1[i].max()), 1)],
                                at={int(dth[n]): round(float(S1[i][n]), 1) for n in range(0, len(dth), 9)}) for i, p in enumerate(prs)},
               popliteus_proxy={"old_fixed_hinge": [round(float(x), 1) for x in pop_res(c0, a0)], "new": [round(float(x), 1) for x in pop_res(c, a)],
                                "note": "(chord change %% of the unit length) - Kozanek target, at %s deg" % [int(dth[i]) for i, _ in ip]},
               lateral_rollback_120_mm=round(float(np.sin(np.radians(np.interp(120, KQ, KROT))) * 40.0), 1))
    return c, a, k, rep


def run(key, page_dir, rig_in, out, rep_f=None):
    src = json.loads(Path(rig_in).read_text(encoding="utf-8"))
    report = {}
    if "q514" in src["rig"]:
        Path(out).write_bytes(Path(rig_in).read_bytes()); report["skipped"] = "rig already carries q514"
    else:
        rg = X.LL.rig(key, page_dir, rig_in)
        fps = X.RU.footprints(rg)
        new = {}
        for sd in "rl":
            c, a, k, r = solve_side(rg, sd, fps)
            new["knee_" + sd] = (c, a, k); report["knee_" + sd] = r
        for j in src["rig"]["joints"]:
            if j["id"] in new:
                c, a, k = new[j["id"]]
                j["c"] = [round(float(x), 3) for x in c]
                j["dof"][0]["a"] = [round(float(x), 5) for x in a]
                j["kin"] = k
                j["note"] = NOTE
        src["rig"]["q514"] = {
            "rule": "knee: tibial internal rotation about a medial axis + medial roll-back with flexion (cited table), hinge re-placed on "
                    "that motion to the ligament attachments (scripts/anatomy/q514/knee_kin_q514.py)",
            "note": "display rule: the rotation / roll-back table is a smooth reading of in-vivo MRI / fluoroscopy means (individuals differ "
                    "widely); the femoral hinge line is fitted (rule-based / our convention), not measured",
            "badge": "rule-based / our convention",
            "table": dict(q=KQ, rot_deg=KROT, ap_mm=KAP),
            "joints": {kk: dict(c=v["c"], a=v["a"], c_old=v["c_old"], a_old=v["a_old"], moved=v["moved"]) for kk, v in report.items()},
            "sources": SOURCES}
        Path(out).write_text(json.dumps(src, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    if rep_f:
        Path(rep_f).write_text(json.dumps(report, indent=1), encoding="utf-8")
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("key", choices=["base_m", "base_f"])
    ap.add_argument("--page-dir", required=True); ap.add_argument("--rig", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    rep = run(a.key, a.page_dir, a.rig, a.out, a.json)
    for kk, v in rep.items():
        if isinstance(v, dict):
            print(kk, "moved %.1f deg %.1f mm" % (v["moved"]["deg"], v["moved"]["mm"]), "pen %.2f" % v["clearance_pen"],
                  " ".join("%s %+.1f..%+.1f" % (n[:9], *x["new"]) for n, x in v["ligs"].items()))
    print("Q514_KNEE_KIN_OK", a.key)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
