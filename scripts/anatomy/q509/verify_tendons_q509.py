#!/usr/bin/env python3
"""Q509 verifier: tendons of the muscles crossing knee / hip / elbow keep their rest length in POSE (<= CAP), the belly takes the unit's
length change, no new vertices inside bone / outside skin, bones rigid, footprints on their bone (Base · Male / Base · Female;
offline replica of the page's own pose rig).

    python3 scripts/anatomy/q509/verify_tendons_q509.py DIR [DIR ...] --ref REFROOT [--json OUT]
      DIR = built viewer_zan_atlas / viewer_base_female; REFROOT = baseline build root (e.g. $S/regen/r36).
      Q509_RIG_M / Q509_RIG_F = rig.json override the rig read from the page. Q507_CACHE = grid / skin cache dir.

Lengths: slab centre line smoothed (tendon_stiff_q509.smooth, 5-slab moving average, ends kept; the raw centres of a squeezed part
zigzag). Parts: tendon_stiff_q509.split (junction = first / last 8-mm slab of radius >= 50 % of the largest; rule-based / our convention);
a tendon part shorter than MIN_TENDON mm at rest is not checked (n/a). Same muscle set on a build without the rule.
Cells (limits rule-based / our convention):
  tendon   each tendon part, each pose of its joint (knee 90/120/140, hip flexion 90/120, elbow 90/140): centre-line lengthening <= CAP
           (a shortened tendon is slack - allowed, as Q507 allows slack ligaments; printed)
  unit     the unit's centre-line length change = the reference build's within 10 % (+1 mm): the belly takes the change, the
           unit's length (set by the bones) is not altered
  bone     vertices > 1 mm inside a posed bone of the joint, per muscle and pose: <= max(ref, own rest) + 10 % (+2)
  skin     vertices outside the posed skin (q394 test, eval_q399) at knee 90 / 140, hip flexion 90, elbow 140: <= ref + 10 % (+2)
  footprint every placed footprint of these muscles, Q503 poses: drift <= 0.5 mm (Q503 EXCLUDE: <= ref + 0.1 mm)
  rigid    every bone mesh: worst pairwise distance change <= 0.2 mm
  rest     the rule's muscles at rest where they were (<= 0.05 mm)
Prints Q509_TENDON_OK / Q509_TENDON_FAIL n.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for _p in (HERE, HERE.parent / "q507", HERE.parent / "q503", HERE.parent / "q497", HERE.parent / "q399"):
    sys.path.insert(0, str(_p))
import ligament_lib_q507 as LL  # noqa: E402
import tendon_stiff_q509 as RU  # noqa: E402
import anchor_rule_q503 as Q3  # noqa: E402
import verify_knee_glide_q497 as V  # noqa: E402

A = LL.A; G = LL.G
LIM = dict(cap=RU.CAP, unit=0.10, unit_mm=1.0, drift=0.5, rigid=0.2, rest=0.05)
CACHE = Path(os.environ.get("Q507_CACHE") or Path(tempfile.gettempdir()) / "q507_vcache")
ANG = {"knee": (90, 120, 140), "hip": (90, 120), "elbow": (90, 140)}
SKIN_ST = {"q509k90": ("knee", 90), "q509k140": ("knee", 140), "q509h90": ("hip", 90), "q509e140": ("elbow", 140)}
BAD: list[str] = []


def say(ok, msg):
    print(("OK   " if ok else "FAIL ") + msg)
    if not ok:
        BAD.append(msg)


def measure(key, d, rigp):
    rg = LL.rig(key, d, rigp, str(CACHE))
    st = A.sites(rg, ("muscle",)); cr = A.crossing(rg, st)
    cr = {k: v for k, v in cr.items() if RU.base(k) not in RU.EXCLUDE}
    out = dict(parts={}, bone={}, skin={}, drift={})
    for sid in sorted(cr):
        try:
            sl, b0, b1, u, c0 = RU.split(G, rg.V[sid], rg.by[sid]["f"])
        except Exception:  # noqa: BLE001
            continue
        s0 = RU.arc(RU.smooth(c0)); n = len(sl) - 1
        L0 = (s0[b0], s0[b1] - s0[b0], s0[n] - s0[b1])
        sd = sid[-1]
        for jt in sorted(cr[sid]):
            segn = [s % sd if "%" in s else s for s in G.SEGS[jt]]
            for pn, a in [("rest", 0)] + [("%s%d" % (jt, a), a) for a in ANG[jt]]:
                M = rg.M({} if pn == "rest" else {"%s_%s" % (jt, sd): {"flex": a}}); P = rg.posed(sid, M)
                if pn != "rest":
                    s1 = RU.arc(RU.smooth(G.PM._centres(P, sl)))
                    out["parts"]["%s|%s" % (sid, pn)] = (L0, (s1[b0], s1[b1] - s1[b0], s1[n] - s1[b1]))
                dist = np.min([G.query(rg.grids["%s_%s" % (jt, sd), s], (P - M[rg.names.index(s)][:3, 3]) @ M[rg.names.index(s)][:3, :3]) for s in segn], 0)
                out["bone"]["%s|%s|%s" % (sid, jt, pn)] = int((dist < -1.0).sum())
    import eval_q399 as EV
    for stn, (jt, a) in SKIN_ST.items():
        EV.U.STATES[stn] = {"j": {"%s_%s" % (jt, s): {"flex": a} for s in "lr"}}
    E = EV.Eval(Path(d).resolve(), str(rigp), states=list(SKIN_ST), cache=str(CACHE / ("skin_" + key)))
    for sid in sorted(cr):
        for stn, (jt, a) in SKIN_ST.items():
            if jt in cr[sid]:
                out["skin"]["%s|%s" % (sid, stn)] = int(E.test(stn, rg.posed(sid, rg.M(EV.U.STATES[stn]["j"])))[0].sum())
    P = LL.poses()
    for x in A.drift(rg, [s for s in st if s["sid"] in cr], P):
        exc = (key, x["sid"], x["bid"]) in Q3.EXCLUDE or (key, x["sid"][:-2], x["bid"][:-2]) in Q3.EXCLUDE
        out["drift"]["%s|%s|%s" % (x["sid"], x["type"], x["bid"])] = (x["worst_mm"], x["pose"], exc)
    out["rigid"] = max(e["worst_pair_mm"] for e in A.bone_rigidity(rg, P).values())
    q = rg.rig.get("q509")
    if q and q["structures"]:
        M0 = rg.M({})
        out["rest"] = max(float(np.linalg.norm(rg.posed(s, M0) - rg.V[s], axis=1).max()) for s in q["structures"])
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
            td = Path(t) / tag.replace(" ", "_"); td.mkdir()
            rigp = os.environ.get("Q509_RIG_" + tag[0]) or V.rig_of(d, td)
            r = measure(key, d, rigp); rf = None
            if ref:
                rd = Path(ref).resolve() / d.name; tr = Path(t) / ("ref_" + key); tr.mkdir(exist_ok=True)
                rf = measure(key, rd, V.rig_of(rd, tr))
            allres[tag] = dict(r, ref=rf)
            print("TABLE [%s] muscle|pose: tendon end0 %% | belly %% | tendon end1 %%  [unit dL mm, ref dL mm]" % tag)
            for k_, (L0, L1) in sorted(r["parts"].items()):
                e = [None if (i != 1 and L0[i] < RU.MIN_TENDON) or L0[i] <= 1e-6 else 100 * (L1[i] / L0[i] - 1) for i in range(3)]
                dL = sum(L1) - sum(L0)
                rp = ((rf or {}).get("parts") or {}).get(k_)
                dLr = None if rp is None else sum(rp[1]) - sum(rp[0])
                f = lambda x: "  n/a " if x is None else "%+6.1f" % x  # noqa: E731
                print("  %-42s %s | %s | %s   [%+.1f, %s]" % (k_, f(e[0]), f(e[1]), f(e[2]), dL, "-" if dLr is None else "%+.1f" % dLr))
                for i in (0, 2):
                    if e[i] is not None:
                        say(e[i] <= 100 * LIM["cap"], "[%s] tendon %s end%d: %+.1f %% of rest (%.0f mm) <= +%g %%%s" % (
                            tag, k_, i // 2, e[i], L0[i], 100 * LIM["cap"], " (shortened = slack, allowed)" if e[i] < -100 * LIM["cap"] else ""))
                if dLr is not None:
                    say(abs(dL - dLr) <= LIM["unit"] * abs(dLr) + LIM["unit_mm"], "[%s] unit %s: dL %+.1f mm vs ref %+.1f mm (10 %% + 1 mm)" % (tag, k_, dL, dLr))
            for k_, n in sorted(r["bone"].items()):
                if k_.endswith("|rest"):
                    continue
                n0 = ((rf or {}).get("bone") or {}).get(k_); nr = r["bone"].get(k_.rsplit("|", 1)[0] + "|rest", 0)
                if n0 is not None:
                    say(n <= 1.1 * max(n0, nr) + 2, "[%s] inside bone %s: %d <= max(ref %d, own rest %d) + 10 %% (+2)" % (tag, k_, n, n0, nr))
            for k_, n in sorted(r["skin"].items()):
                n0 = ((rf or {}).get("skin") or {}).get(k_)
                if n0 is not None:
                    say(n <= 1.1 * n0 + 2, "[%s] outside skin %s: %d <= ref %d + 10 %% (+2)" % (tag, k_, n, n0))
            for k_, (w, pn, exc) in sorted(r["drift"].items()):
                if exc:
                    w0 = ((rf or {}).get("drift") or {}).get(k_, (w,))[0]
                    say(w <= w0 + 0.1, "[%s] footprint %s (Q503 EXCLUDE): drift %.2f mm (%s) <= ref %.2f + 0.1" % (tag, k_, w, pn, w0))
                else:
                    say(w <= LIM["drift"], "[%s] footprint %s: drift %.2f mm (%s) <= %g" % (tag, k_, w, pn, LIM["drift"]))
            say(r["rigid"] <= LIM["rigid"], "[%s] bone rigidity: worst pairwise change %.3f mm <= %g" % (tag, r["rigid"], LIM["rigid"]))
            if "rest" in r:
                say(r["rest"] <= LIM["rest"], "[%s] rest pose: the rule's muscles where they were (max %.3f mm) <= %g" % (tag, r["rest"], LIM["rest"]))
            else:
                print("REPORT [%s] rig has no q509 rule" % tag)
    if jf:
        Path(jf).write_text(json.dumps(allres, indent=1, default=str))
    print("Q509_TENDON_OK" if not BAD else "Q509_TENDON_FAIL %d" % len(BAD))
    return 0 if not BAD else 1


if __name__ == "__main__":
    raise SystemExit(main())
