#!/usr/bin/env python3
"""Q510 verifier: knee / elbow ligaments nearly isometric, no new bone overlap, axis vs landmarks (Base · Male / Base · Female).
    python3 scripts/anatomy/q510/verify_axes_q510.py <page dirs: viewer_zan_atlas | viewer_base_female> [--ref <build dir>] [--json F]
    (rig read from the page; env Q510_RIG_M / Q510_RIG_F override it)
Cells
  length    per two-ended knee / elbow ligament (ACL, PCL, tibial + fibular collateral, elbow radial + ulnar collateral) and pose
            (knee 0/45/90/120/140, elbow 90/140): attachment-to-attachment distance (Q507 footprints, posed meshes) <= rest + CAP.
            CAP = 4 % (rule-based / our convention; context: ACL bundles 4.4-5.9 % under body weight, Hosseini 2009,
            doi:10.1007/s00776-009-1325-z). Shortening (slack, Q507 bows it) is allowed and only reported.
  overlap   femur-tibia, femur-patella, humerus-ulna, humerus-radius, knee 0..140 / elbow 0..150 in 10-degree steps: overlap volume
            (proximal bone's 3 mm grid cells inside both) <= ref + 27 mm^3 (one cell) and min signed distance >= min(ref, 0) - 0.5 mm.
  rest      every segment at rest exactly where it was (the hinge turns by q - q0).
  others    every joint except knee_l/r, elbow_l/r identical to ref (patella, hip, ankle, forearm, ...).
  axis      REPORT: fitted axis vs the landmark axes (recomputed on the page's bones around the pre-Q510 joint centre, rig.q510 c_old,
            since the landmark search region is placed by the centre) and vs the old axis (deg, mm).
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "q497"))
import axes_lib_q510 as X  # noqa: E402
import verify_knee_glide_q497 as V  # noqa: E402

CAP = 4.0
POSES = {"knee": [0, 45, 90, 120, 140], "elbow": [90, 140]}
SWEEP = {"knee": list(range(0, 141, 10)), "elbow": list(range(0, 151, 10))}
BAD: list[str] = []
CACHE = Path(os.environ.get("Q510_CACHE") or Path(tempfile.gettempdir()) / "q510_vcache")


def say(ok, msg):
    print(("OK   " if ok else "FAIL ") + msg)
    if not ok:
        BAD.append(msg)


def measure(key, d, rigp):
    rg = X.LL.rig(key, d, rigp, str(CACHE))
    fps = X.RU.footprints(rg)
    out = dict(len={}, over={}, joints={j["id"]: (j["c"], [x["a"] for x in j["dof"]]) for j in rg.rig["joints"]},
               rest=[m.tolist() for m in rg.M({})], q510=rg.rig.get("q510"))
    vc = {}
    for jt in ("knee", "elbow"):
        for sd in "lr":
            for s in X.SEGS[jt][1] + (X.SEGS[jt][0], "pat_%s") if jt == "knee" else X.SEGS[jt][1] + (X.SEGS[jt][0],):
                vc[s % sd] = X.bone_verts(rg, s % sd)
    for sid, ss in fps.items():
        b = X.RU.base(sid)
        jt = next((k for k, v in X.LIGS.items() if b in v), None)
        if not jt or len({s["seg"] for s in ss}) < 2:
            continue
        s0 = X.LL.end_span(rg, sid, ss, {})
        out["len"][sid] = dict(jt=jt, S0=s0, rows={a: 100 * (X.LL.end_span(rg, sid, ss, {"%s_%s" % (jt, s): {"flex": a} for s in "lr"}) / s0 - 1)
                                                for a in POSES[jt]})
    for jt in ("knee", "elbow"):
        for sd in "lr":
            for a in SWEEP[jt]:
                for k, v in X.overlap(rg, jt, sd, {"%s_%s" % (jt, sd): {"flex": a}}, vc).items():
                    out["over"]["%s|%s|%d" % (k, sd, a)] = v
    out["axis"] = {}
    for jt in ("knee", "elbow"):
        for sd in "lr":
            jid = "%s_%s" % (jt, sd); j = X.joint(rg, jid); c = np.array(j["c"]); a = np.array(j["dof"][0]["a"]); a /= np.linalg.norm(a)
            q = rg.rig.get("q510"); cl = np.array(q["joints"][jid]["c_old"]) if q and jid in q["joints"] else c      # landmarks found around the pre-Q510 centre
            L = X.knee_landmarks(rg, sd, cl) if jt == "knee" else X.elbow_landmarks(rg, sd, cl)
            out["axis"][jid] = {nm: X.axis_vs(c, a, L[nm][0], L[nm][1] if L[nm][1] @ a > 0 else -L[nm][1], c) for nm in ("TEA", "GCA", "CT") if nm in L}
    return out


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv); jf = ref = None
    if "--json" in args:
        k = args.index("--json"); jf = args[k + 1]; del args[k:k + 2]
    if "--ref" in args:
        k = args.index("--ref"); ref = args[k + 1]; del args[k:k + 2]
    allres = {}
    with tempfile.TemporaryDirectory() as t:
        for a in args:
            d = Path(a).resolve(); key = "base_f" if "female" in d.name else "base_m"; tag = ("F " if key == "base_f" else "M ") + d.parent.name
            (Path(t) / tag.replace(" ", "_")).mkdir()
            rigp = os.environ.get("Q510_RIG_" + tag[0]) or V.rig_of(d, Path(t) / tag.replace(" ", "_"))
            r = measure(key, d, rigp); rf = None
            if ref:
                rd = Path(ref).resolve() / d.name; (Path(t) / ("ref_" + key)).mkdir(exist_ok=True)
                rf = measure(key, rd, V.rig_of(rd, Path(t) / ("ref_" + key)))
            allres[tag] = dict(len=r["len"], over=r["over"], axis=r["axis"], ref=None if rf is None else dict(len=rf["len"], over=rf["over"], axis=rf["axis"]))
            print("LENGTH TABLE [%s] attachment distance %% of rest (ref in brackets)" % tag)
            for sid, e in sorted(r["len"].items()):
                er = ((rf or {}).get("len") or {}).get(sid, {}).get("rows", {})
                print("  %-40s %-5s S0 %5.1f | %s" % (sid, e["jt"], e["S0"], "  ".join("%d %+5.1f [%s]" % (p, v, "%+.1f" % er[p] if p in er else "-") for p, v in e["rows"].items())))
            for sid, e in sorted(r["len"].items()):
                p, v = max(e["rows"].items(), key=lambda kv: kv[1])
                say(v <= CAP, "[%s] length %s: longest %+.1f %% (%s %d; shortest %+.1f %%) <= +%g %%" % (tag, sid, v, e["jt"], p, min(e["rows"].values()), CAP))
            for k_, (mn, nin, vol) in sorted(r["over"].items()):
                if rf is None:
                    print("REPORT [%s] overlap %s: min %.1f mm, %d vertices > 0.5 mm in, %.0f mm^3" % (tag, k_, mn, nin, vol)); continue
                m0, _, v0 = rf["over"][k_]
                say(vol <= v0 + 27 and mn >= min(m0, 0) - 0.5, "[%s] overlap %s: %.0f mm^3 (ref %.0f), min distance %+.1f mm (ref %+.1f)" % (tag, k_, vol, v0, mn, m0))
            for jid, e in sorted(r["axis"].items()):
                print("REPORT [%s] axis %s vs landmarks: %s" % (tag, jid, ", ".join("%s %.1f deg %.1f mm" % (n, *x) for n, x in e.items())) +
                      ("" if rf is None else "  (ref: %s)" % ", ".join("%s %.1f deg %.1f mm" % (n, *x) for n, x in rf["axis"][jid].items())))
            if rf is not None:
                for jid, (c, a) in sorted(r["joints"].items()):
                    if jid in ("knee_l", "knee_r", "elbow_l", "elbow_r"):
                        c0, a0 = rf["joints"][jid]
                        ang, mm = X.axis_vs(np.array(c), np.array(a[0]) / np.linalg.norm(a[0]), np.array(c0), np.array(a0[0]) / np.linalg.norm(a0[0]), np.array(c0))
                        print("REPORT [%s] %s moved %.1f deg, %.1f mm from the ref axis" % (tag, jid, ang, mm))
                    else:
                        say((c, a) == tuple(rf["joints"][jid]), "[%s] joint %s unchanged vs ref" % (tag, jid))
                say(np.abs(np.array(r["rest"]) - np.array(rf["rest"])).max() < 1e-9, "[%s] rest pose: every segment where it was" % tag)
            print("REPORT [%s] rig q510: %s" % (tag, "present" if r["q510"] else "absent"))
    if jf:
        Path(jf).write_text(json.dumps(allres, indent=1, default=str))
    print("Q510_AXES_VERIFY_OK" if not BAD else "Q510_AXES_VERIFY_FAIL %d" % len(BAD))
    return 0 if not BAD else 1


if __name__ == "__main__":
    raise SystemExit(main())
