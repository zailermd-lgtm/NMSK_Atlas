#!/usr/bin/env python3
"""Q507 verifier: the ligaments crossing knee / hip / elbow keep both bony ends on their bone in POSE, nearly constant length, no new
vertices inside bone or outside skin (Base · Male / Base · Female; offline replica of the page's own pose rig).

    python3 scripts/anatomy/q507/verify_ligaments_q507.py DIR [DIR ...] --ref REFROOT [--json OUT]
      DIR = built viewer_zan_atlas / viewer_base_female; REFROOT = the baseline build root (e.g. $S/regen/r34) for the bone / skin
      comparison. Q507_RIG_M / Q507_RIG_F = rig.json override the rig read from the page.

Structures: every ligament / tract the Q507 rule names (ligament_anchor_q507.footprints, computed on the page's geometry - so the
same set is checked on a build without the rule).
Cells (limits rule-based / our convention):
  footprint   every footprint, every pose (knee 0/45/90/120/140, hip flexion 90, hip abduction 30, elbow 90/140, shoulder
              abduction 90): max drift from where its bone carries it <= 0.5 mm
  length cap  ligaments (not the tract): slab centre-line length (q384) in every pose of its joint <= rest x (1 + CAP).
              CAP = 4 %, rule-based / our convention; context: in vivo peak relative elongation of the ACL bundles under full body
              weight 4.4 +- 3.4 % (AM) / 5.9 +- 3.4 % (PL) (Hosseini, Gill & Li 2009, doi:10.1007/s00776-009-1325-z). Shortening
              (slack) is allowed. The attachment-to-attachment distance is printed with it.
  bone        vertices > 1 mm inside a posed bone of the joint, per structure and pose: <= max(ref, the same structure at rest) + 10 % (+2)
              (the rest count is the mesh as drawn - ligaments lying on bone, 3-mm distance grid - not caused by the pose)
  skin        vertices outside the posed skin (q394 test, eval_q399) at knee 90 / knee 140 / hip flexion 90 / elbow 140:
              <= ref + 10 % (+2)
  tract       iliotibial tract, knee 0..140: the tract vertices within 30 mm of the lateral femoral epicondyle stay lateral to it
              (mean lateral coordinate in the femur frame >= the epicondyle's - 2 mm)
  rigid       every bone mesh: max change of pairwise vertex distances <= 0.2 mm
  rest        every structure the rule changed is at rest where it was (<= 0.05 mm)
Prints the length table (centre line and attachment distance, % of rest) and Q507_LIG_OK / Q507_LIG_FAIL n.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for _p in (HERE, HERE.parent / "q497", HERE.parent / "q399"):
    sys.path.insert(0, str(_p))
import ligament_lib_q507 as LL  # noqa: E402
import ligament_anchor_q507 as RU  # noqa: E402
import verify_knee_glide_q497 as V  # noqa: E402

A = LL.A; G = LL.G
LIM = dict(drift=0.5, cap=0.04, rigid=0.2, rest=0.05, lat=2.0)
CACHE = Path(os.environ.get("Q507_CACHE") or Path(tempfile.gettempdir()) / "q507_vcache")
JP = {"knee": [("knee%d" % a, {"knee_l": {"flex": a}, "knee_r": {"flex": a}}) for a in (0, 45, 90, 120, 140)],
      "hip": [("hipflex45", {"hip_l": {"flex": 45}, "hip_r": {"flex": 45}}), ("hipflex90", {"hip_l": {"flex": 90}, "hip_r": {"flex": 90}}),
              ("hipabd30", {"hip_l": {"abd": 30}, "hip_r": {"abd": 30}}), ("hipext10", {"hip_l": {"flex": -10}, "hip_r": {"flex": -10}})],
      "elbow": [("elbow90", {"elbow_l": {"flex": 90}, "elbow_r": {"flex": 90}}), ("elbow140", {"elbow_l": {"flex": 140}, "elbow_r": {"flex": 140}})]}
SKIN_ST = {"q507k90": "knee", "q507k140": "knee", "q507h90": "hip", "q507e140": "elbow"}
BAD: list[str] = []


def say(ok, msg):
    print(("OK   " if ok else "FAIL ") + msg)
    if not ok:
        BAD.append(msg)


def jt_of(rg, ss):
    names = {rg.names[s["seg"]] for s in ss}
    if any(n.startswith("tib") or n.startswith("pat") for n in names):
        return "knee"
    if any(n.startswith("uln") or n.startswith("rad") for n in names):
        return "elbow"
    return "hip"


def measure(key, d, rigp):
    rg = LL.rig(key, d, rigp, str(CACHE))
    fps = RU.footprints(rg)
    P = LL.poses(); Ms = {pn: rg.M(p) for pn, p in P.items()}
    out = dict(drift={}, len={}, bone={}, skin={}, tract={})
    allfp = [s for ss in fps.values() for s in ss]
    for x in A.drift(rg, allfp, P):
        out["drift"]["%s|%s|%s" % (x["sid"], x["type"], x["bid"])] = (x["worst_mm"], x["pose"], len(x["verts"]))
    for sid, ss in fps.items():
        jt = jt_of(rg, ss); sd = sid[-1]; pl = JP[jt]
        L = LL.lengths(rg, sid, [{}] + [p for _, p in pl])
        segs = {s["seg"] for s in ss}
        sp = [LL.end_span(rg, sid, ss, p) for p in [{}] + [p for _, p in pl]] if len(segs) >= 2 else [0.0] * (len(pl) + 1)
        out["len"][sid] = dict(jt=jt, L0=L[0], S0=sp[0], rows={pn: (100 * (L[k + 1] / L[0] - 1), 100 * (sp[k + 1] / sp[0] - 1) if sp[0] else 0.0)
                                                           for k, (pn, _) in enumerate(pl)})
        for pn, p in [("rest", {})] + pl:
            M = rg.M(p); Pp = rg.posed(sid, M)
            segn = [s % sd if "%" in s else s for s in G.SEGS[jt]]
            dist = np.min([G.query(rg.grids["%s_%s" % (jt, sd), s], (Pp - M[rg.names.index(s)][:3, 3]) @ M[rg.names.index(s)][:3, :3]) for s in segn], 0)
            out["bone"]["%s|%s" % (sid, pn)] = int((dist < -1.0).sum())
        if RU.base(sid) in RU.TRACT:
            fem = rg.names.index("fem_" + sd); kn = rg.J["knee_" + sd]
            fb = [x for x in rg.S if x["sys"] == "bone" and x["id"].startswith("femur_" + sd)]
            fv = np.vstack([rg.V[x["id"]] for x in fb]); near = fv[np.linalg.norm(fv - kn, axis=1) < 60]
            sgn = 1.0 if rg.V[sid][:, 0].mean() > 0 else -1.0          # lateral = away from the midline (x)
            epi = near[np.argmax(sgn * near[:, 0])]
            for pn, p in JP["knee"]:
                M = rg.M(p); Af = M[fem]
                Pf = (rg.posed(sid, M) - Af[:3, 3]) @ Af[:3, :3]
                m = np.linalg.norm(Pf - epi, axis=1) < 30.0
                out["tract"]["%s|%s" % (sid, pn)] = (float(sgn * (Pf[m, 0].mean() - epi[0])) if m.any() else None, int(m.sum()))
    # skin
    import eval_q399 as EV
    for st, jt in SKIN_ST.items():
        a = {"q507k90": ("knee", 90), "q507k140": ("knee", 140), "q507h90": ("hip", 90), "q507e140": ("elbow", 140)}[st]
        EV.U.STATES[st] = {"j": {"%s_%s" % (a[0], s): {"flex": a[1]} for s in "lr"}}
    E = EV.Eval(Path(d).resolve(), str(rigp), states=list(SKIN_ST), cache=str(CACHE / ("skin_" + key)))
    for sid, ss in fps.items():
        jt = jt_of(rg, ss)
        for st, j2 in SKIN_ST.items():
            if j2 == jt:
                out["skin"]["%s|%s" % (sid, st)] = int(E.test(st, rg.posed(sid, rg.M(EV.U.STATES[st]["j"])))[0].sum())
    br = A.bone_rigidity(rg, P)
    out["rigid"] = max(e["worst_pair_mm"] for e in br.values())
    q = rg.rig.get("q507")
    if q:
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
            (Path(t) / tag.replace(" ", "_")).mkdir()
            rigp = os.environ.get("Q507_RIG_" + tag[0]) or V.rig_of(d, Path(t) / tag.replace(" ", "_"))
            r = measure(key, d, rigp)
            rf = None
            if ref:
                rd = Path(ref).resolve() / d.name
                (Path(t) / ("ref_" + key)).mkdir(exist_ok=True)
                rf = measure(key, rd, V.rig_of(rd, Path(t) / ("ref_" + key)))
            allres[tag] = dict(r, ref=rf)
            for k_, (w, pn, n) in sorted(r["drift"].items()):
                say(w <= LIM["drift"], "[%s] footprint %s (%d vertices): drift %.2f mm (%s) <= %g" % (tag, k_, n, w, pn, LIM["drift"]))
            print("LENGTH TABLE [%s]  (centre line %% / attachment distance %% of rest [ref centre line %%]; rest mm)" % tag)
            for sid, e in sorted(r["len"].items()):
                er = ((rf or {}).get("len") or {}).get(sid, {}).get("rows", {})
                cells = "  ".join("%s %+5.1f/%+5.1f [%s]" % (pn, c, s, "%+.1f" % er[pn][0] if pn in er else "-") for pn, (c, s) in e["rows"].items())
                print("  %-46s %-5s L0 %6.1f S0 %6.1f | %s" % (sid, e["jt"], e["L0"], e["S0"], cells))
            for sid, e in sorted(r["len"].items()):
                if RU.base(sid) in RU.TRACT:
                    continue
                mx = max(e["rows"].items(), key=lambda kv: kv[1][0])
                say(mx[1][0] <= 100 * LIM["cap"], "[%s] length cap %s: longest %+.1f %% of rest (%s; attachment distance %+.1f %%) <= +%g %%" % (
                    tag, sid, mx[1][0], mx[0], mx[1][1], 100 * LIM["cap"]))
            for k_, n in sorted(r["bone"].items()):
                if k_.endswith("|rest"):
                    continue
                n0 = (rf or {}).get("bone", {}).get(k_); nr = r["bone"].get(k_.split("|")[0] + "|rest", 0)
                if n0 is None:
                    print("REPORT [%s] %s: %d vertices > 1 mm inside bone (no ref)" % (tag, k_, n))
                else:
                    say(n <= 1.1 * max(n0, nr) + 2, "[%s] inside bone %s: %d <= max(ref %d, own rest %d) + 10 %% (+2)" % (tag, k_, n, n0, nr))
            for k_, n in sorted(r["skin"].items()):
                n0 = (rf or {}).get("skin", {}).get(k_)
                if n0 is None:
                    print("REPORT [%s] %s: %d vertices outside the skin (no ref)" % (tag, k_, n))
                else:
                    say(n <= 1.1 * n0 + 2, "[%s] outside skin %s: %d <= ref %d + 10 %% (+2)" % (tag, k_, n, n0))
            for k_, (lat, n) in sorted(r["tract"].items()):
                say(lat is not None and lat >= -LIM["lat"], "[%s] tract %s: %d vertices within 30 mm of the lateral epicondyle, mean %s mm lateral of it (>= -%g)" % (
                    tag, k_, n, "n/a" if lat is None else "%+.1f" % lat, LIM["lat"]))
            say(r["rigid"] <= LIM["rigid"], "[%s] bone rigidity: worst pairwise change %.3f mm <= %g" % (tag, r["rigid"], LIM["rigid"]))
            if "rest" in r:
                say(r["rest"] <= LIM["rest"], "[%s] rest pose: the rule's structures are where they were (max %.3f mm) <= %g" % (tag, r["rest"], LIM["rest"]))
            else:
                print("REPORT [%s] rig has no q507 rule" % tag)
    if jf:
        Path(jf).write_text(json.dumps(allres, indent=1, default=str))
    print("Q507_LIG_OK" if not BAD else "Q507_LIG_FAIL %d" % len(BAD))
    return 0 if not BAD else 1


if __name__ == "__main__":
    raise SystemExit(main())
