#!/usr/bin/env python3
"""Q503 verifier: bones stay rigid, attachment footprints move with their bone, the popliteus leaves its femoral footprint without a flap.

    python3 scripts/anatomy/q503/verify_anchor_q503.py DIR [DIR ...] [--json OUT]     (DIR = viewer_zan_atlas / viewer_base_female)
    Q503_RIG_M=rig.json / Q503_RIG_F=rig.json override the rig read from the page (offline check of a rig before a build).

Poses (both sides at once): knee 0/45/90/120/140, hip flexion 90, hip abduction 30, elbow 90/140, shoulder abduction 90.
Cells (limits are rule-based / our convention):
  bone rigidity   every bone mesh: max change of pairwise vertex distances <= 0.2 mm
  footprint       every placed footprint (anchor_lib_q503.sites, CONTACT 10 mm) of every muscle crossing knee, hip or elbow,
                  both sides, both ends: max drift relative to its bone <= 0.5 mm
  exit            popliteus femoral footprint, knee 45/90/120/140: the tendon's exit direction (centre of the 0-4 mm band from the
                  footprint -> centre of the 8-12 mm band), in the femur's frame, changes <= 15 deg from rest
  no fold         popliteus, first 64 mm from the femoral footprint (4 mm bands): added bend between bands <= 60 deg
  rest            every structure the Q503 rule changed is at rest where it was (<= 0.05 mm)
Ligaments and fasciae crossing the joints are REPORTed (not in the brief's scope; listed as open).
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "q497"))
import anchor_lib_q503 as A  # noqa: E402
import verify_knee_glide_q497 as V  # noqa: E402

LIM = dict(rigid=0.2, drift=0.5, exit=15.0, fold=60.0, rest=0.05)
BAD: list[str] = []


def say(ok, msg):
    print(("OK   " if ok else "FAIL ") + msg)
    if not ok:
        BAD.append(msg)


def tendon_bands(rg, sid, fp, M, fem, B=4.0, nb=16):
    v = rg.V[sid]; d = cKDTree(v[fp["verts"]]).query(v)[0]; b = (d / B).astype(int)

    def cen(P):
        return np.array([P[b == k].mean(0) if (b == k).any() else np.full(3, np.nan) for k in range(nb)])
    c0 = cen(v); Af = M[fem]
    c1 = (cen(rg.posed(sid, M)) - Af[:3, 3]) @ Af[:3, :3]
    e0, e1 = c0[2] - c0[0], c1[2] - c1[0]
    ex = float(np.degrees(np.arccos(np.clip(e0 @ e1 / np.linalg.norm(e0) / np.linalg.norm(e1), -1, 1))))

    def bends(c):
        t = np.diff(c, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]
        return np.degrees(np.arccos(np.clip((t[1:] * t[:-1]).sum(1), -1, 1)))
    return ex, float(np.nanmax(bends(c1) - bends(c0)))


def check(d, rigp, out):
    key = "base_f" if "female" in d.name else "base_m"; tag = ("F " if key == "base_f" else "M ") + d.parent.name
    rg = A.G.Rig(key, str(d), str(rigp), cache=os.environ.get("Q503_CACHE"))
    P = A.poses(); Ms = {pn: rg.M(p) for pn, p in P.items()}
    br = A.bone_rigidity(rg, P)
    worst = max(br.items(), key=lambda kv: kv[1]["worst_pair_mm"])
    nskin = sum(1 for e in br.values() if e["kind"] == "skin")
    say(all(e["worst_pair_mm"] <= LIM["rigid"] for e in br.values()),
        "[%s] bone rigidity: %d bone meshes (%d rigid-bound, %d skinned), worst pairwise change %.3f mm (%s) <= %g" % (
            tag, len(br), len(br) - nskin, nskin, worst[1]["worst_pair_mm"], worst[0], LIM["rigid"]))
    st = A.sites(rg); cr = A.crossing(rg, st)
    mus = [s for s in st if s["sid"] in cr and rg.by[s["sid"]]["sys"] == "muscle"]
    oth = [s for s in st if s["sid"] in cr and rg.by[s["sid"]]["sys"] != "muscle"]
    import anchor_rule_q503 as RU
    exc = [s for s in mus if (key, s["sid"], s["bid"]) in RU.EXCLUDE or (key, s["sid"][:-2], s["bid"][:-2]) in RU.EXCLUDE]
    mus = [s for s in mus if s not in exc]
    for x in A.drift(rg, exc, P):
        print("EXCLUDED [%s] footprint %s %s on %s: drift %.2f mm (%s) - left as it is by the rule (anchoring it put its centre line into bone, Q497 cell)" % (
            tag, x["sid"], x["type"], x["bid"], x["worst_mm"], x["pose"]))
    dr = A.drift(rg, mus, P)
    for x in sorted(dr, key=lambda x: (x["sid"], x["type"])):
        say(x["worst_mm"] <= LIM["drift"], "[%s] footprint %s %s on %s (%d vertices): drift %.2f mm (%s) <= %g" % (
            tag, x["sid"], x["type"], x["bid"], len(x["verts"]), x["worst_mm"], x["pose"], LIM["drift"]))
    for x in sorted(A.drift(rg, oth, P), key=lambda x: -x["worst_mm"]):
        if x["worst_mm"] > LIM["drift"]:
            print("REPORT [%s] (%s, not in scope) %s %s on %s: drift %.2f mm (%s)" % (tag, rg.by[x["sid"]]["sys"], x["sid"], x["type"], x["bid"], x["worst_mm"], x["pose"]))
    res = dict(drift={"%s|%s|%s" % (x["sid"], x["type"], x["bid"]): x["worst_mm"] for x in dr}, popliteus={})
    for sd in "rl":
        sid = "popliteus_" + sd
        fp = [s for s in st if s["sid"] == sid and s["bid"].startswith("femur")][0]
        fem = rg.names.index("fem_" + sd)
        for a in (45, 90, 120, 140):
            ex, fo = tendon_bands(rg, sid, fp, rg.M({"knee_" + sd: {"flex": a}}), fem)
            res["popliteus"]["%s k%d" % (sid, a)] = dict(exit=round(ex, 1), fold=round(fo, 1))
            say(ex <= LIM["exit"], "[%s] %s knee %d: tendon exit direction at the femoral footprint changes %.1f deg <= %g" % (tag, sid, a, ex, LIM["exit"]))
            say(fo <= LIM["fold"], "[%s] %s knee %d: no fold within 64 mm of the femoral footprint, added bend %.1f deg <= %g" % (tag, sid, a, fo, LIM["fold"]))
    q = rg.rig.get("q503")
    if q:
        M0 = rg.M({}); w = 0.0
        for sid in q["structures"]:
            w = max(w, float(np.linalg.norm(rg.posed(sid, M0) - rg.V[sid], axis=1).max()))
        say(w <= LIM["rest"], "[%s] rest pose: the %d re-anchored structures are where they were (max %.3f mm) <= %g" % (tag, len(q["structures"]), w, LIM["rest"]))
    else:
        print("REPORT [%s] rig has no q503 rule" % tag)
    out[tag] = dict(res, bones={k: v for k, v in br.items() if v["kind"] == "skin"})


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv); jf = None
    if "--json" in args:
        k = args.index("--json"); jf = args[k + 1]; del args[k:k + 2]
    out = {}
    with tempfile.TemporaryDirectory() as t:
        for a in args:
            d = Path(a).resolve(); key = "F" if "female" in d.name else "M"
            rigp = os.environ.get("Q503_RIG_" + key) or V.rig_of(d, Path(t))
            check(d, rigp, out)
    if jf:
        Path(jf).write_text(json.dumps(out, indent=1))
    print("Q503_ANCHOR_OK" if not BAD else "Q503_ANCHOR_FAIL %d" % len(BAD))
    return 0 if not BAD else 1


if __name__ == "__main__":
    raise SystemExit(main())
