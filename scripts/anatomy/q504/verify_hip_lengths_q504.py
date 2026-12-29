#!/usr/bin/env python3
"""Q504: do pectineus, adductor longus / brevis / magnus (hip flexion) and sartorius, gracilis (knee flexion) change length in POSE as
their cited action says? (Base · Male / Base · Female; offline replica of the page's own pose rig, read from the built page.)

    python3 scripts/anatomy/q504/verify_hip_lengths_q504.py <built page dir> [<another> ...] [--ref <baseline page dir>] [--json OUT]

Length = q384 slab centre line of the posed mesh (as scripts/anatomy/q502/audit_lengths_q502.py), both sides, other joints at rest.
Cells (per side):
  pectineus, adductor longus   cited "flexes hip" (data/anatomy/muscle_actions_q283.json): shorter at hip 45 and at hip 90 by >= 2 %
                               (sign from the cited action; magnitude: no measured sagittal moment-arm data exist for these muscles -
                               Chen & Franklin 2025, doi:10.1007/s10439-025-03735-w, PMC12283864 - so ">= 2 %" = a visible change, our convention)
  adductor magnus              cited "extends hip"; Nemeth & Ohlsen 1985 (doi:10.1016/0021-9290(85)90005-3): extensor moment arm 15 mm at
                               0 deg, increasing up to 75 deg -> longer at hip 45, and at hip 90 by >= 15 mm x 1.571 rad = 23.6 mm
  adductor brevis              REPORT only (its cited action is adduction; no flexion action is cited)
  sartorius, gracilis          cited "flexes knee": shorter at knee 45, and at knee 90 / 120 by >= 2 % (visible change, our convention)
  skin                         no vertex of these muscles outside the posed skin at hip 90 / hip+knee 90 / knee 120 (q394 test, eval_q399),
                               or not more than in the --ref build
  bone                         vertices > 1 mm inside a posed bone of the moving joint not more than the --ref build + 10 % (+2)
Prints Q504_HIP_OK / Q504_HIP_FAIL n."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q497"))
sys.path.insert(0, str(HERE.parent / "q478"))
import glide_q478 as G  # noqa: E402
import verify_knee_glide_q497 as V  # noqa: E402

HIPM = ["pectineus", "adductor_longus", "adductor_brevis", "adductor_magnus"]
KNEEM = ["sartorius", "gracilis"]
CACHE = Path(tempfile.gettempdir()) / "q504_vcache"   # bone distance grids (rest geometry only)
BAD: list[str] = []


def say(ok, msg):
    print(("OK   " if ok else "FAIL ") + msg)
    if not ok:
        BAD.append(msg)


def measure(key, d, rig):
    G.SEGS = {"hip": ("pelvis", "fem_%s"), "knee": ("fem_%s", "tib_%s", "pat_%s")}
    G.GRID_R["knee"] = 150.0; G.DISTAL["knee"] = "ankle_%s"
    rg = G.Rig(key, str(d), str(rig), str(CACHE))
    sys.path.insert(0, str(HERE.parent / "q399"))
    import eval_q399 as EV
    EV.U.STATES["hip90"] = {"j": {"hip_l": {"flex": 90}, "hip_r": {"flex": 90}}}
    EV.U.STATES["knee120"] = {"j": {"knee_l": {"flex": 120}, "knee_r": {"flex": 120}}}
    E = EV.Eval(Path(d).resolve(), str(rig), states=["hip90", "hipknee", "knee120"], cache=str(CACHE / ("skin_" + key)))   # skin sheets, content-keyed
    out = {}
    for sd in "rl":
        for m in HIPM + KNEEM:
            sid = "%s_%s" % (m, sd)
            if sid not in rg.by:
                continue
            jt = "hip" if m in HIPM else "knee"
            x = rg.by[sid]; sl, _, _ = G.PM.slabs(rg.V[sid], x["f"], cluster=False)

            def L(M):
                c = G.PM._centres(rg.posed(sid, M), sl)
                return float(np.linalg.norm(np.diff(c, axis=0), axis=1).sum())
            L0 = L(rg.M({})); r = dict(L0=round(L0, 1))
            for a in ((45, 90) if jt == "hip" else (45, 90, 120)):
                M = rg.M({"%s_%s" % (jt, sd): {"flex": float(a)}}); P = rg.posed(sid, M); Lp = L(M)
                segs = [s % sd if "%" in s else s for s in G.SEGS[jt]]
                dist = np.min([G.query(rg.grids["%s_%s" % (jt, sd), s], (P - M[rg.names.index(s)][:3, 3]) @ M[rg.names.index(s)][:3, :3]) for s in segs], 0)
                r[a] = dict(dlen=round(100 * (Lp / L0 - 1), 2), dmm=round(Lp - L0, 1), bone=int((dist < -1.0).sum()))
            sk = {}
            for st in (("hip90", "hipknee") if jt == "hip" else ("hipknee", "knee120")):
                sk[st] = int(E.test(st, rg.posed(sid, rg.M(EV.U.STATES[st]["j"])))[0].sum())
            r["skin"] = sk
            out[sid] = r
    return out


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    jf = ref = None
    if "--json" in args:
        k = args.index("--json"); jf = args[k + 1]; del args[k:k + 2]
    if "--ref" in args:
        k = args.index("--ref"); ref = args[k + 1]; del args[k:k + 2]
    allres = {}
    with tempfile.TemporaryDirectory() as t:
        refs = {}
        if ref:
            for sub in ("viewer_zan_atlas", "viewer_base_female"):
                d = Path(ref).resolve() / sub
                if d.exists():
                    key = "base_f" if "female" in sub else "base_m"
                    (Path(t) / ("ref_" + key)).mkdir()
                    refs[key] = measure(key, d, V.rig_of(d, Path(t) / ("ref_" + key)))
        for a in args:
            d = Path(a).resolve(); key = "base_f" if "female" in d.name else "base_m"; tag = ("F " if key == "base_f" else "M ") + d.parent.name
            (Path(t) / tag.replace(" ", "_")).mkdir(exist_ok=True)
            res = measure(key, d, V.rig_of(d, Path(t) / tag.replace(" ", "_")))
            allres[tag] = res; rf = refs.get(key, {})
            for sid, r in sorted(res.items()):
                m = sid[:-2]
                if m in ("pectineus", "adductor_longus"):
                    say(r[45]["dlen"] < 0, "[%s] %s hip 45: shorter (cited: flexes hip) (%+.1f %%)" % (tag, sid, r[45]["dlen"]))
                    say(r[90]["dlen"] <= -2.0, "[%s] %s hip 90: shorter by >= 2 %% (cited: flexes hip) (%+.1f %%)" % (tag, sid, r[90]["dlen"]))
                elif m == "adductor_magnus":
                    say(r[45]["dlen"] > 0, "[%s] %s hip 45: longer (cited: extends hip) (%+.1f %%)" % (tag, sid, r[45]["dlen"]))
                    say(r[90]["dmm"] >= 23.6, "[%s] %s hip 90: longer by >= 23.6 mm (Nemeth & Ohlsen 1985: extensor arm >= 15 mm) (%+.1f mm, %+.1f %%)"
                        % (tag, sid, r[90]["dmm"], r[90]["dlen"]))
                elif m == "adductor_brevis":
                    print("REPORT [%s] %s hip 45 %+.1f %%, hip 90 %+.1f %% (no cited flexion action)" % (tag, sid, r[45]["dlen"], r[90]["dlen"]))
                else:
                    say(r[45]["dlen"] < 0, "[%s] %s knee 45: shorter (cited: flexes knee) (%+.1f %%)" % (tag, sid, r[45]["dlen"]))
                    for a in (90, 120):
                        say(r[a]["dlen"] <= -2.0, "[%s] %s knee %d: shorter by >= 2 %% (cited: flexes knee) (%+.1f %%)" % (tag, sid, a, r[a]["dlen"]))
                for st, n in r["skin"].items():
                    n0 = rf.get(sid, {}).get("skin", {}).get(st)
                    say(n == 0 or (n0 is not None and n <= n0), "[%s] %s %s: vertices outside the skin %d (ref %s)" % (tag, sid, st, n, n0))
                for a in [k for k in r if isinstance(k, int)]:
                    n0 = rf.get(sid, {}).get(a, {}).get("bone")
                    if n0 is None:
                        print("REPORT [%s] %s %d: %d vertices > 1 mm inside bone" % (tag, sid, a, r[a]["bone"]))
                    else:
                        say(r[a]["bone"] <= 1.1 * n0 + 2, "[%s] %s %d: inside bone %d <= ref %d + 10 %%" % (tag, sid, a, r[a]["bone"], n0))
    if jf:
        Path(jf).write_text(json.dumps(allres, indent=1, default=str))
    print("Q504_HIP_OK" if not BAD else "Q504_HIP_FAIL %d" % len(BAD))
    return 0 if not BAD else 1


if __name__ == "__main__":
    raise SystemExit(main())
