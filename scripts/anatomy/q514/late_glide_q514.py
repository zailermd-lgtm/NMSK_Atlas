#!/usr/bin/env python3
"""Q514 late pass: knee glide correctives of the hamstrings solved AGAIN after the Q503 anchors (Base · Male / Base · Female, rigs with
rig["q514"] only; any other rig is written out unchanged).

    python3 scripts/anatomy/q514/late_glide_q514.py base_m --page-dir DIR --rig IN.json --out OUT.json --cache DIR [--json REP]

Why: with the Q514 knee motion the fibular head comes forward as the knee bends. Q497 holds biceps femoris behind the axis and
shortening (a knee flexor, Mohamed, Perry & Hislop 2002, as Q497 cites), but the Q503 anchor rule then takes the corrective off the
footprint vertices and changes their weights, and the length curve lost its fall: measured on the round-1 chain (Q514 summary),
biceps femoris ma at knee 90 went from +7.0 to -0.8 mm (M) and +5.7 to -3.1 mm (F) across the Q503 step; on F the Q497 step itself
left k120 at -34.7 mm (the length rises past 105 deg). Semimembranosus: more vertices inside bone at 90 / 120, outside the skin at 140.
Rule (rule-based / our convention, the Q497 tube rule on the rig as it stands after Q503):
  * biceps femoris (and semitendinosus, out of bone only), both sides, the Q497 tube solve (knee_glide_q497.KTube) with the LATE parameters below;
  * slabs on a Q503 footprint are not free (free x (1 - max s of the slab)) and every offset is x (1 - s) per vertex, s = the Q503 blend
    (1 on the footprint, smoothstep to 0 at its fade) -> the footprints still move only with their bone (verify_anchor_q503);
  * skin: offsets eased where they would put a vertex outside the posed skin at hip 90 + knee 90, knee 90 and knee 140;
  * written as one more knee corrective entry per side (knee_<s>_q514late, nodes 30..140 as Q497), the earlier entries are kept.
Chain position: after Q503, before Q507 (scripts/anatomy/q510/chain_q510.sh with KNEE_KIN=q514). Idempotent (rig["q514late"]).
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
for _p in ("q497", "q503", "q478", "q392", "q384", "q241"):
    sys.path.insert(0, str(HERE.parent / _p))
import knee_glide_q497 as KG  # noqa: E402
import anchor_rule_q503 as Q3  # noqa: E402

W0 = KG.W0
LATE = {
    # Q497 biceps femoris rule with a free region reaching farther up the belly (roi 60..220 mm), a stiffer bend term (wb 40, b1 0.2),
    # a stronger length cap (ma 15 mm/rad, wm 1.0) and the per-node kink back-off at 50 deg added bend instead of 35 (the anchored footprint
    # already bends the tendon ~34 deg at 105-140: with 35 every offset there was backed off to zero). Chosen from 7 trials on the round-1
    # chain (Q514 round-2 report): verify_knee_glide_q497 ma k45 / k90 / k120 M r +4.5 / +2.6 / +7.2, l +5.2 / +1.2 / +5.7 (0 FAIL); F r +4.8 / -0.9 / -14.2, l +6.5 / +0.8 / -10.2: F still fails (length rises past
    # 100 deg in every trial). Semimembranosus left to the Q509 knee clearance.
    "biceps_femoris_%s": dict(W0, roi=(60, 220), wb=40.0, b1=0.2, wc=0.2, wt=2.0, wl=2.0, lmax=0.10, wd=3e-4, clr=3.0, ma=15.0, wm=1.0,
                              bend_lim=50.0),
    # Q514 round 4: F semitendinosus_l centre line 1 slab > 1 mm inside bone at knee 45 / 90 / 120 after the Q503 anchors (verify_knee_glide_q497,
    # q512c 0): held out of the bones only (no length / behind term), 1 mm farther than Q497 (clr 4, wo 8)
    "semitendinosus_%s": dict(W0, roi=(50, 130), wk=0.0, wm=0.0, wo=8.0, wc=0.5, wt=2.0, wl=2.0, lmax=0.12, wd=6e-4, clr=4.0),
}
if __import__("os").environ.get("Q514_LATE_PAR"):     # experiments only: JSON {"biceps_femoris_%s": {...overrides}}
    for _k, _v in json.loads(__import__("os").environ["Q514_LATE_PAR"]).items():
        LATE[_k] = dict(LATE.get(_k, W0), **_v) if _v is not None else None
    LATE = {k: v for k, v in LATE.items() if v is not None}
STATES = [("hipknee", {"hip_%s": {"flex": 90}, "knee_%s": {"flex": 90}}, 90), ("q514k90", {"knee_%s": {"flex": 90}}, 90),
          ("q514k140", {"knee_%s": {"flex": 140}}, 140)]


def footprint_s(key, page_dir, rig_path, sids):
    """per-vertex Q503 blend s of each structure (as anchor_rule_q503.run computes it; footprint 1, 0 beyond the fade)"""
    import anchor_lib_q503 as A
    L = Q3.Light(key, page_dir, rig_path)
    st = A.sites(L, Q3.SYSTEMS)
    out = {}
    for sid in sids:
        v = L.V[sid]; s_all = np.zeros(len(v))
        for s in st:
            if s["sid"] != sid or (key, sid[:-2], s["bid"][:-2]) in Q3.EXCLUDE or (key, sid, s["bid"]) in Q3.EXCLUDE:
                continue
            d = cKDTree(v[s["verts"]]).query(v)[0]
            fd = Q3.fade_of(key, sid[:-2], s["bid"][:-2], Q3.FADE)
            pl = Q3.SITE_PLATEAU.get((sid[:-2], s["bid"][:-2]), 0.0)
            s_all = np.maximum(s_all, 1.0 - Q3.sstep((d - pl) / max(fd - pl, 1e-6)))
        out[sid] = s_all
    return out


def run(key, page_dir, rig_in, out, cache, rep=None):
    src = json.loads(Path(rig_in).read_text(encoding="utf-8"))
    rig = src["rig"]
    if not rig.get("q514") or rig.get("q514late"):
        shutil.copyfile(rig_in, out)
        print("Q514_LATE %s: nothing to do (%s) -> %s" % (key, "already" if rig.get("q514late") else "no q514", out))
        return {}
    sids = [t % sd for t in LATE for sd in "lr"]
    mask = footprint_s(key, page_dir, rig_in, sids)
    meta = dict(rule="hamstring knee glide solved again after the Q503 anchors (scripts/anatomy/q514/late_glide_q514.py)",
                note="display rule, not anatomy: the Q497 tube rule for biceps femoris on the anchored rig; footprints "
                     "keep moving only with their bone; the numbers are this project's convention",
                badge="rule-based / our convention", structures=sids, nodes=KG.NODES,
                params={k: {p: v.get(p) for p in ("roi", "ma", "wm", "wb", "clr", "bend_lim")} for k, v in LATE.items()},
                skin_states=[s[0] for s in STATES])
    r = KG.run(key, page_dir, rig_in, out, cache, rep, late=dict(rule=LATE, tag="q514late", mask=mask, meta=("q514late", meta), states=STATES))
    print("Q514_LATE_OK %s -> %s" % (key, out))
    return r


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("key", choices=["base_m", "base_f"])
    for a in ("--page-dir", "--rig", "--out", "--cache"):
        ap.add_argument(a, required=True)
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    run(a.key, a.page_dir, a.rig, a.out, a.cache, a.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
