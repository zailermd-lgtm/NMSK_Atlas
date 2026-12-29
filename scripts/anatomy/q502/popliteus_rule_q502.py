#!/usr/bin/env python3
"""Q502: knee-flexion display rule for the popliteus of Base · Male / Base · Female, length FREE (replaces the Q500 rule).

    python3 scripts/anatomy/q502/popliteus_rule_q502.py base_m --page-dir DIR --rig RIG0.json --out RIG1.json [--cache DIR] [--json REP]

RIG0 = a rig WITHOUT the Q500 correctives (the Q497 rig, git 48225c7c data/anatomy/pose_rig_base_*.json).

Owner 2026-12-29: "you must let the muscles stretch and shorten according to the posture; the length is not constant in every position".
Q500 drew the popliteus length toward rest length - 4 mm x flexion (rad) (energy term wm, plus the +-10 % band wl) - an imposed length.
Q502 removes both terms: the origin (femoral condyle) is carried by the femur, the belly / insertion by the tibia, and the tendon part
between them takes the least shift that keeps it behind the knee's flexion axis where it passes the knee, out of the bones and without
a kink; its length is whatever that path gives (the per-segment stretch terms only spread a length change evenly, they hold no total).
Sourced reference for the result (data/anatomy/muscle_actions_q283.json cites kozanek2009): in vivo, uninjured knees, the popliteus
muscle-tendon unit shortens slightly to 30-60 deg and then lengthens to 120 deg (middle bundle 92.3 -> 90.8 -> 101.7 mm).
THIS IS A DISPLAY RULE, NOT A SIMULATION (badged "rule-based / our convention" on the page)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q500"))
import popliteus_rule_q500 as R  # noqa: E402

# length free: no total-length aim (wm), no +-10 % band (wl); stretch / compression per segment weak (wt, wc), so a length change
# spreads evenly instead of being resisted; the kink term a little stronger (wb, b1) because the free tendon otherwise folds where it
# leaves the femoral footprint; the belly may slide (held only beyond 60-100 mm from the knee centre instead of 40-60 mm).
# Chosen from 13 trial settings on Base M (see the Q502 summary): longer free length went with a sharper fold at the footprint.
R.PAR = dict(R.PAR, wm=0.0, wl=0.0, wt=0.3, wc=0.3, wb=40.0, b1=0.2)
R.MA_MIN = 0.0
R.HOLD_BELLY = (60.0, 100.0)

KG = R.KG
_dent = KG.dent


def dent(rg, E, sid, sd, off):
    """the Q497 skin ease (hip + knee 90), then the same at knee 120 (the q394 'knee120' state is in E; a free length lets the tendon
    reach the skin there): the offsets are eased off round the vertices they would put outside the posed skin"""
    off, left = _dent(rg, E, sid, sd, off)
    if E is None:
        return off, left
    import numpy as np
    M = rg.M({"knee_%s" % sd: {"flex": 120}}); v = rg.V[sid]; held = np.zeros(len(v), bool)
    o0 = E.test("knee120", rg.posed(sid, M))[0]
    for sg in KG.SKIN_SIGMA + (None,):
        bad = E.test("knee120", rg.posed(sid, M, off[120]))[0] & ~o0
        if not bad.any() or sg is None:
            return off, left + int(bad.sum())
        held |= bad
        w = 1.0 - np.max(np.exp(-(np.linalg.norm(v[:, None, :] - v[None, held, :], axis=2) / sg) ** 2), axis=1)
        off = {a: o * w[:, None] for a, o in off.items()}
    return off, left + int(bad.sum())


KG.dent = dent
_run = R.run


def run(key, page_dir, rig_path, out=None, cache=None, rep=None):
    import json
    rp = _run(key, page_dir, rig_path, out, cache, rep)
    if out:                                   # rename the Q500 bookkeeping to Q502 (ids and the rig note the page reads)
        src = json.loads(Path(out).read_text(encoding="utf-8"))
        for c in src["rig"]["correctives_1d"]:
            if c.get("id", "").endswith("_q500"):
                c["id"] = c["id"][:-5] + "_q502"
        q = src["rig"].pop("q500")
        q.update(rule="knee display rule of the popliteus, length free (scripts/anatomy/q502/popliteus_rule_q502.py)",
                 note="display rule, not anatomy: least shift of the popliteus tendon part (origin carried by the femur, belly by the tibia) that keeps it behind the knee's flexion axis, without a kink and out of the bones; its length is not held - it follows the path",
                 min_moment_arm_mm=None, length="free",
                 ref=dict(cite="kozanek2009", middle_bundle_mm={"0": 92.3, "30": 90.8, "120": 101.7},
                          superior_bundle_mm={"0": 80.4, "60": 77.0, "120": 81.5}, inferior_bundle_mm={"0": 102.9, "30": 101.2, "120": 117.3}))
        src["rig"]["q502"] = q
        Path(out).write_text(json.dumps(src, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    return rp


def main(argv=None):
    R.run = run
    return R.main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
