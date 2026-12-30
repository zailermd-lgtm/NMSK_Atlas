#!/usr/bin/env python3
"""Q510: knee and elbow flexion axes re-fitted so the ligaments crossing them stay nearly isometric (Base · Male / Base · Female).
    python3 scripts/anatomy/q510/joint_axes_q510.py base_m --page-dir DIR --rig IN.json --out OUT.json [--json REP]
CHAIN: FIRST, on the rig before any knee rule (git 25001fea, the Q478 rig = input of Q497), then Q497 -> Q502 -> Q504 -> Q503 -> Q507
(scripts/anatomy/q510/chain_q510.sh). Those rules solve their correctives on the joint kinematics, so they must run after this.

Owner 2026-12-29 (translated): "A muscle stretches; tendons and ligaments almost do not, unless they tear."
Cause (Q507, scripts/anatomy/q507/verify_ligaments_q507.py): with both ends pinned, attachment distance changed at knee 140 by ACL +33 %,
PCL +82 %, MCL +27 %, FCL +11 %, at elbow 140 by RCL +65 %, UCL +40 %. The rig's knee / elbow are one-dof hinges about a fixed line; a
pinned ligament keeps its length only if one attachment lies on that line, and the old lines missed the femoral / humeral footprints by
9-17 mm. In vivo the elbow lateral collateral ligament is nearly isometric (Moritomo et al. 2007, doi:10.2106/JBJS.F.00868), the
middle collateral fibres of the knee change little (Hosseini et al. 2015, doi:10.1007/s00167-014-3306-9) and the ACL bundles lengthen
4.4-5.9 % under body weight (Hosseini, Gill & Li 2009, doi:10.1007/s00776-009-1325-z).
RULE (rule-based / our convention, not a measured axis): the runtime (viewer/pose/pose.js fk) supports a fixed axis only - no femoral
roll-back, no screw-home - so each knee_<s> / elbow_<s> keeps one fixed hinge, re-placed (c moved in the plane normal to the old axis,
axis tilted) to minimise the attachment-distance change of its two-ended ligaments (knee: ACL, PCL, tibial and fibular collateral;
elbow: radial and ulnar collateral; Q507 footprints) over the joint's range in 5-degree steps, lengthening weighted 1, shortening
(slack: Q507 bows it) 0.3, with the distal bones kept >= 0.3 mm outside the proximal bone (no new bone overlap) and a weak pull to the
epicondylar line (a single fixed flexion axis near the transepicondylar axis: Churchill et al. 1998, doi:10.1097/00003086-199811000-00016;
Hollister et al. 1993, PMID 8472457: a fixed flexion axis through the origins of both collateral ligaments, running from
anterosuperior-medial to posteroinferior-lateral; elbow: London 1981, PMID 7217119: flexion about a single axis through the centres of
the trochlear sulcus and the capitellum). The patella keeps
its own (old) coupled axis: the patellofemoral track is unchanged. Bones stay rigid (segment transforms only). Rest pose unchanged
(the hinge turns by q - q0). Idempotent: a rig that already carries rig["q510"] is written out byte for byte.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import axes_lib_q510 as X  # noqa: E402

JOINTS = [("knee", "r"), ("knee", "l"), ("elbow", "r"), ("elbow", "l")]
NOTE = {"knee": "hinge about the axis fitted to the cruciate and collateral ligament attachments (Q510, rule-based / our convention; "
                "no femoral roll-back / screw-home in this preview)",
        "elbow": "hinge about the axis fitted to the collateral ligament attachments (Q510, rule-based / our convention)"}


def solve(rg, report, kinds=("knee", "elbow")):
    fps = X.RU.footprints(rg)
    out = {}
    for jt, sd in [x for x in JOINTS if x[0] in kinds]:
        jid = "%s_%s" % (jt, sd); j = X.joint(rg, jid)
        c0 = np.array(j["c"], float); a0 = np.array(j["dof"][0]["a"], float); a0 /= np.linalg.norm(a0)
        prs = X.pairs(rg, jt, sd, fps); dth = X.sweep(jt, j)
        if len(prs) < 2:
            raise SystemExit("%s %s: %d two-ended ligaments found, need >= 2" % (rg.key, jid, len(prs)))
        L = X.knee_landmarks(rg, sd, c0) if jt == "knee" else X.elbow_landmarks(rg, sd, c0)
        lc, la = L["TEA"]; la = la if la @ a0 > 0 else -la
        c, a = X.fit(c0, a0, prs, dth, np.array([lc - 25 * la, lc + 25 * la]), X.clearance_pen(rg, jt, sd, c0, dth))
        S0 = X.strains(c0, a0, prs, dth) * 100; S1 = X.strains(c, a, prs, dth) * 100
        r = dict(c_old=c0.round(3).tolist(), a_old=a0.round(5).tolist(), c=c.round(3).tolist(), a=a.round(5).tolist(),
                 moved=dict(zip(("deg", "mm"), np.round(X.axis_vs(c, a, c0, a0, c0), 2).tolist())),
                 ligs={p[0]: dict(old=[round(float(S0[i].min()), 1), round(float(S0[i].max()), 1)],
                                  new=[round(float(S1[i].min()), 1), round(float(S1[i].max()), 1)],
                                  axis_mm_old=round(float(X.line_dist(c0, a0, p[1][None])[0]), 1),
                                  axis_mm_new=round(float(X.line_dist(c, a, p[1][None])[0]), 1)) for i, p in enumerate(prs)},
                 landmarks={})
        for nm in ("TEA", "GCA", "CT"):
            if nm in L:
                lc2, la2 = L[nm]; la2 = la2 if la2 @ a0 > 0 else -la2
                r["landmarks"][nm] = dict(c=np.round(lc2, 2).tolist(), a=np.round(la2, 4).tolist(),
                                          old=np.round(X.axis_vs(c0, a0, lc2, la2, c0), 1).tolist(),
                                          new=np.round(X.axis_vs(c, a, lc2, la2, c0), 1).tolist())
        if "fits" in L:
            r["ct_fit"] = {k: dict(r=round(v["r"], 1), rms=round(v["rms"], 2), gap=round(v["gap"], 1)) for k, v in L["fits"].items()}
        if "gca_fit" in L:
            r["gca_fit"] = [dict(r=round(v["r"], 1), rms=round(v["rms"], 2), n=v["n"]) for v in L["gca_fit"]]
        report[jid] = r
        out[jid] = (c, a)
    return out


def run(key, page_dir, rig_in, out, rep=None, kinds=("knee", "elbow")):
    src = json.loads(Path(rig_in).read_text(encoding="utf-8"))
    report = {}
    if "q510" in src["rig"]:
        Path(out).write_bytes(Path(rig_in).read_bytes())
        report["skipped"] = "rig already carries q510"
    else:
        rg = X.LL.rig(key, page_dir, rig_in)
        new = solve(rg, report, kinds)
        for j in src["rig"]["joints"]:
            if j["id"] in new:
                c, a = new[j["id"]]
                j["c"] = [round(float(x), 3) for x in c]
                j["dof"][0]["a"] = [round(float(x), 5) for x in a]
                j["note"] = NOTE[j["id"].split("_")[0]]
        src["rig"]["q510"] = {
            "rule": "knee / elbow flexion axes fitted to the ligament attachments (scripts/anatomy/q510/joint_axes_q510.py)",
            "note": "display rule, not a measured axis: one fixed hinge per joint placed so the two-ended ligaments' attachment distance "
                    "changes least over the range (slack allowed), distal bones kept out of the proximal bone; no roll-back / screw-home",
            "badge": "rule-based / our convention",
            "joints": {k: dict(c=v["c"], a=v["a"], c_old=v["c_old"], a_old=v["a_old"], moved=v["moved"],
                               landmarks={n: dict(new=x["new"]) for n, x in v["landmarks"].items()}) for k, v in report.items()},
            "sources": ["Moritomo 2007 doi:10.2106/JBJS.F.00868", "Hosseini 2015 doi:10.1007/s00167-014-3306-9",
                        "Hosseini 2009 doi:10.1007/s00776-009-1325-z", "Churchill 1998 doi:10.1097/00003086-199811000-00016",
                        "Hollister 1993 PMID 8472457", "London 1981 PMID 7217119"]}
        Path(out).write_text(json.dumps(src, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    if rep:
        Path(rep).write_text(json.dumps(report, indent=1), encoding="utf-8")
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("key", choices=["base_m", "base_f"])
    ap.add_argument("--page-dir", required=True); ap.add_argument("--rig", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--json")
    ap.add_argument("--joints", default="knee,elbow", help="which hinges to re-fit (knee,elbow | elbow | knee); default both")
    a = ap.parse_args(argv)
    rep = run(a.key, a.page_dir, a.rig, a.out, a.json, tuple(a.joints.split(",")))
    for k, v in rep.items():
        if isinstance(v, dict):
            print(k, "moved %.1f deg %.1f mm" % (v["moved"]["deg"], v["moved"]["mm"]),
                  " ".join("%s %+.1f..%+.1f -> %+.1f..%+.1f" % (n[:8], *x["old"], *x["new"]) for n, x in v["ligs"].items()))
    print("Q510_AXES_OK", a.key)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
