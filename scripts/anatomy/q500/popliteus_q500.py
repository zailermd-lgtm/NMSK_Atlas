#!/usr/bin/env python3
"""Q500: the popliteus in POSE (Base · Male / Base · Female), measured on the page's own rig, per knee angle.

    python3 scripts/anatomy/q500/popliteus_q500.py base_m --page-dir DIR --rig RIG.json [--cache DIR] [--json OUT] [--skin]
            [--ids popliteus_r,sartorius_r,...]

Per structure and knee angle (0..140 degrees, hip at rest; the knee_q497.py measures, same frame):
  side (mm, < 0 = behind the knee's flexion axis where the centre line passes it), dist (mm from the axis there),
  ma = -dL/dq (mm, knee flexion +; flexor > 0), dlen (% against rest), bend_add (deg, q384), bone (centre-line points inside a
  posed knee bone, within 60 mm of the knee centre), clr (mm: the least signed distance of the centre line to the posed femur /
  tibia / patella; < 0 = inside), skin (with --skin: vertices outside the posed skin at knee 90 / 120 and hip + knee 90, q394 test).
Nothing here is anatomy: it is what the rig does."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q497"))
sys.path.insert(0, str(HERE.parent / "q478"))
import knee_q497 as K  # noqa: E402
import glide_q478 as G  # noqa: E402

ANGLES = [0, 30, 45, 60, 90, 120, 140]
IDS = ["popliteus_r", "popliteus_l"]
GUARD = ["sartorius_r", "gracilis_r", "semitendinosus_r", "saphenous_n_r", "zan_great_saphenous_vein_r", "iliotibial_tract_r"]


def clearance(kn, sid, sd, M, c):
    rg = kn.rg; best = np.full(len(c), 12.0)
    for s in K.KNEE_SEGS:
        g = rg.grids.get(("knee_%s" % sd, s % sd))
        if g is None:
            continue
        i = kn.si[s % sd]
        best = np.minimum(best, G.query(g, (c - M[i][:3, 3]) @ M[i][:3, :3]))
    return float(best.min())


def run(key, page_dir, rig, cache=None, ids=None, skin=False):
    K.POSES = {("rest" if a == 0 else "k%d" % a): ({} if a == 0 else {"knee": a}) for a in ANGLES}
    K.POSES["h90k90"] = {"hip": 90, "knee": 90}
    kn = K.Knee(key, page_dir, rig, cache)
    E = EV = None
    if skin:
        sys.path.insert(0, str(HERE.parent / "q399"))
        import eval_q399 as EV
        EV.U.STATES["knee120"] = {"j": {"knee_l": {"flex": 120}, "knee_r": {"flex": 120}}}
        EV.U.STATES["knee90"] = {"j": {"knee_l": {"flex": 90}, "knee_r": {"flex": 90}}}
        E = EV.Eval(Path(page_dir).resolve(), str(rig), states=["knee90", "knee120", "hipknee"],
                    cache=None if cache is None else str(Path(cache) / ("skin_%s" % key)))
    res = {}
    for sid in ids or IDS:
        if sid not in kn.rg.by:
            continue
        sd = sid[-1]
        d = kn.measure(sid, sd)
        x = kn.rg.by[sid]; sl, _, _ = G.PM.slabs(kn.rg.V[sid], x["f"], cluster=x["sys"] != "muscle")
        for pn, p in K.POSES.items():
            M = kn.rg.M(K.pose_of(p, sd))
            d[pn]["clr"] = round(clearance(kn, sid, sd, M, G.PM._centres(kn.rg.posed(sid, M), sl)), 1)
        if E is not None:
            d["skin"] = {st: int(E.test(st, kn.rg.posed(sid, kn.rg.M(EV.U.STATES[st]["j"])))[0].sum()) for st in ("knee90", "knee120", "hipknee")}
        res[sid] = d
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("key", choices=["base_m", "base_f"])
    ap.add_argument("--page-dir", required=True); ap.add_argument("--rig", required=True)
    ap.add_argument("--cache"); ap.add_argument("--json"); ap.add_argument("--skin", action="store_true")
    ap.add_argument("--ids", default=",".join(IDS)); ap.add_argument("--guard", action="store_true", help="also the Q497 knee tissues")
    a = ap.parse_args(argv)
    ids = a.ids.split(",") + (GUARD if a.guard else [])
    res = run(a.key, a.page_dir, a.rig, a.cache, ids, a.skin)
    for sid, d in res.items():
        print(sid + "  " + ("skin " + str(d["skin"]) if "skin" in d else ""))
        for p, v in d.items():
            if p != "skin":
                print("   %-7s side %+6.1f dist %5.1f ma %+6.1f dlen %+6.2f%% bend %5s bone %d clr %+5.1f" % (p, v["side"], v["dist"], v["ma"], v["dlen"], v["bend_add"], v["bone"], v["clr"]))
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
