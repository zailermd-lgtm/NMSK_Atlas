#!/usr/bin/env python3
"""Q502: the popliteus in POSE follows the knee and its length FOLLOWS THE PATH (replaces verify_popliteus_q500.py's "within 5 % of
rest length", which the owner rejected 2026-12-29: "the length is not constant in every position").

    python3 scripts/anatomy/q502/verify_popliteus_q502.py <built page dir> [<another>] [--skin] [--json OUT]

Measured on the page's own rig blob (offline replica, knee_q497 frame), per side and knee angle 45 / 90 / 120 / 140 (hip at rest):
  behind    the centre line passes behind the knee's flexion axis (side < 0);
  bone      centre-line points inside a knee bone no more than at rest;
  kink      added bend along the tendon and belly <= 40 deg (q384 measure, the node AT the femoral footprint left out: the footprint is
            carried by the femur, so the angle at which the tendon leaves it must change with the knee - that angle is REPORTED);
  length    against the SOURCE, Kozanek et al. 2009 (doi:10.1177/0363546508325664, PMC3740358; in vivo, uninjured knees, popliteus
            muscle-tendon unit, apparent length): superior / middle / inferior bundle 0 -> 30-60 deg -4.2 / -1.6 / -1.7 %, 0 -> 120 deg
            +1.4 / +10.2 / +14.0 %. Cells: 45 deg  -6 % <= dlen <= +2 % (slightly shorter, a flexor sign near extension, -dL/dq >= -2 mm);
            120 deg  +1 % <= dlen <= +15 % and -dL/dq < 0 (it lengthens in deep flexion); 90 and 140 deg reported;
  skin      (--skin) no popliteus vertex outside the posed skin at knee 90 / 120 and hip + knee 90 (q394 test, eval_q399).
Prints Q502_POP_OK / Q502_POP_FAIL n."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q497"))
sys.path.insert(0, str(HERE.parent / "q478"))
import knee_q497 as K  # noqa: E402
import verify_knee_glide_q497 as V  # noqa: E402
import glide_q478 as G  # noqa: E402

LIM = dict(bend=40.0, d45=(-6.0, 2.0), ma45=-2.0, d120=(1.0, 15.0))
BAD: list[str] = []


def say(ok, msg):
    print(("OK   " if ok else "FAIL ") + msg)
    if not ok:
        BAD.append(msg)


def bends(kn, sid, sd, ang):
    """(largest added bend away from the femoral footprint, added bend at the footprint) in deg"""
    rg = kn.rg; x = rg.by[sid]
    sl, h, _ = G.PM.slabs(rg.V[sid], x["f"], cluster=False)
    fem = rg.names.index("fem_%s" % sd); o = rg.W[x["idx"]]
    wf = np.where(o[1] == fem, o[2], 0.0).sum(1); wfs = np.array([wf[s].mean() for s in sl])
    c0 = G.PM._centres(rg.V[sid], sl); c1 = G.PM._centres(rg.posed(sid, rg.M(K.pose_of({"knee": ang}, sd))), sl)
    b0, b1 = G.PM._bends(c0, 0.35 * h), G.PM._bends(c1, 0.35 * h)
    add = b1 - b0
    foot = np.array([wfs[min(k + 1, len(wfs) - 1)] >= 0.9 for k in range(len(add))])
    return float(add[~foot].max()) if (~foot).any() else 0.0, float(add[foot].max()) if foot.any() else 0.0


def skin(key, d, rig, out):
    sys.path.insert(0, str(HERE.parent / "q399"))
    import eval_q399 as EV
    EV.U.STATES["knee120"] = {"j": {"knee_l": {"flex": 120}, "knee_r": {"flex": 120}}}
    EV.U.STATES["knee90"] = {"j": {"knee_l": {"flex": 90}, "knee_r": {"flex": 90}}}
    E = EV.Eval(Path(d).resolve(), str(rig), states=["knee90", "knee120", "hipknee"])
    kn = K.Knee(key, str(d), str(rig))
    for sid in ("popliteus_r", "popliteus_l"):
        for st in ("knee90", "knee120", "hipknee"):
            n = int(E.test(st, kn.rg.posed(sid, kn.rg.M(EV.U.STATES[st]["j"])))[0].sum())
            out.setdefault(sid, {})[st] = n


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    jf = None; do_skin = "--skin" in args
    args = [a for a in args if a != "--skin"]
    if "--json" in args:
        k = args.index("--json"); jf = args[k + 1]; del args[k:k + 2]
    K.TISSUES = ["popliteus"]
    K.POSES = {"rest": {}, "k45": {"knee": 45}, "k90": {"knee": 90}, "k120": {"knee": 120}, "k140": {"knee": 140}}
    out = {}
    with tempfile.TemporaryDirectory() as t:
        for a in args:
            d = Path(a).resolve(); key = "base_f" if "female" in d.name else "base_m"; tag = ("F " if key == "base_f" else "M ") + d.parent.name
            rig = V.rig_of(d, Path(t))
            kn = K.Knee(key, str(d), str(rig))
            res = {sid: kn.measure(sid, sd) for sd in "rl" for sid in kn.ids(sd)}
            out[tag] = res
            for sid, x in sorted(res.items()):
                sd = sid[-1]
                for p in ("k45", "k90", "k120", "k140"):
                    v = x[p]; ang = K.POSES[p]["knee"]
                    say(v["side"] < 0, "[%s] %s %s: behind the knee axis (side %+.1f mm)" % (tag, sid, p, v["side"]))
                    say(v["bone"] <= x["rest"]["bone"], "[%s] %s %s: centre line in bone no more than at rest (%d vs %d)" % (tag, sid, p, v["bone"], x["rest"]["bone"]))
                    bi, bf = bends(kn, sid, sd, ang); v["bend_inner"], v["bend_foot"] = round(bi, 1), round(bf, 1)
                    say(bi <= LIM["bend"], "[%s] %s %s: no kink along tendon and belly, added bend <= %g deg (%.1f)" % (tag, sid, p, LIM["bend"], bi))
                    print("REPORT [%s] %s %s: length %+.1f %% of rest, moment arm -dL/dq %+.1f mm, angle change at the femoral footprint %.1f deg (whole-line q384 bend_add %s)"
                          % (tag, sid, p, v["dlen"], v["ma"], bf, v["bend_add"]))
                lo, hi = LIM["d45"]; v = x["k45"]
                say(lo <= v["dlen"] <= hi, "[%s] %s k45: slightly shorter than at rest as in vivo (Kozanek 2009: -1.6..-4.2 %% at 30-60 deg); %g..%+g %% (%+.1f %%)" % (tag, sid, lo, hi, v["dlen"]))
                say(v["ma"] >= LIM["ma45"], "[%s] %s k45: moment arm -dL/dq >= %g mm near extension (%+.1f)" % (tag, sid, LIM["ma45"], v["ma"]))
                lo, hi = LIM["d120"]; v = x["k120"]
                say(lo <= v["dlen"] <= hi, "[%s] %s k120: longer than at rest as in vivo (Kozanek 2009: +1.4..+14.0 %% at 120 deg); %+g..%+g %% (%+.1f %%) - the length is not held" % (tag, sid, lo, hi, v["dlen"]))
                say(v["ma"] < 0, "[%s] %s k120: lengthening in deep flexion, -dL/dq < 0 (%+.1f mm)" % (tag, sid, v["ma"]))
            if do_skin:
                sk = {}
                skin(key, d, rig, sk)
                for sid, st in sk.items():
                    for s, n in st.items():
                        say(n == 0, "[%s] %s %s: no vertex outside the skin (%d)" % (tag, sid, s, n))
                out[tag + " skin"] = sk
    if jf:
        Path(jf).write_text(json.dumps(out, indent=1))
    print("Q502_POP_OK" if not BAD else "Q502_POP_FAIL %d" % len(BAD))
    return 0 if not BAD else 1


if __name__ == "__main__":
    raise SystemExit(main())
