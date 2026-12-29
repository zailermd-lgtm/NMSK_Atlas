#!/usr/bin/env python3
"""Q502 audit: does every muscle that crosses the knee, hip or elbow lengthen / shorten in POSE as its cited action says?

    python3 scripts/anatomy/q502/audit_lengths_q502.py base_m --page-dir DIR --rig LABEL=RIG.json [--rig LABEL2=RIG2.json ...]
            [--sides r] [--json OUT]

Cited action = data/anatomy/muscle_actions_q283.json rows with a (knee|hip|elbow, flex, sign) move: sign +1 (a flexor) -> its
centre line should SHORTEN in flexion, sign -1 (an extensor) -> LENGTHEN. Measured per structure (q384 slab centre line of the posed
mesh, the page's own rig): dlen (%) at knee 45 / 90 / 120, hip flexion 45 / 90, elbow flexion 45 / 90 / 120 (other joints at rest).
A rig label 'noc' made with --strip writes a copy of the first rig with every pose-space corrective removed (pure skinning), so a
display rule that holds a length shows up as a difference between the rig and its 'noc' copy.
Flags: SMALL = |dlen| < 2 % at the largest angle though the muscle crosses the moving joint; WRONG = sign opposite to the cited action.
Also the thickness: mean slab radius change (%) of the belly (the middle third of the slabs) - does the mesh get thinner when it
stretches, or does it only slide? Nothing here is anatomy: it is what the rig does."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "q478"))
import glide_q478 as G  # noqa: E402

POSES = {"knee": [45, 90, 120], "hip": [45, 90], "elbow": [45, 90, 120]}


def cited(sides):
    A = json.loads((REPO / "data/anatomy/muscle_actions_q283.json").read_text(encoding="utf-8"))
    out = {}
    for r in A["rows"]:
        for mv in r["mv"]:
            js = mv[0] if isinstance(mv[0], list) else [mv[0]]
            for j in js:
                if j in POSES and mv[1] == "flex":
                    out.setdefault((r["m"], r.get("c")), {})[j] = (mv[2], r["q"])
    return out


ALIAS = {("iliopsoas", "iliacus"): ["zan_iliacus_muscle_%s"], ("iliopsoas", "psoas_major"): ["zan_psoas_major_%s"],
         ("adductor_magnus", "hamstring_part"): ["adductor_magnus_%s"],
         ("triceps_brachii", None): ["zan_long_head_of_triceps_brachii_%s", "zan_lateral_head_of_triceps_brachii_%s", "zan_medial_head_of_triceps_brachii_%s"]}


def ids_for(rg, m, c, sd):
    if (m, c) in ALIAS:
        return [a % sd for a in ALIAS[(m, c)] if a % sd in rg.by]
    if c:
        cand = ["%s_%s_%s" % (m, c, sd), "%s_%s" % (c, sd)]
        return [s for s in cand if s in rg.by][:1]
    s = "%s_%s" % (m, sd)
    return [s] if s in rg.by else []


def measure(rg, sid, jt, sd):
    x = rg.by[sid]
    sl, _, _ = G.PM.slabs(rg.V[sid], x["f"], cluster=x["sys"] != "muscle")

    def geo(M):
        P = rg.posed(sid, M); c = G.PM._centres(P, sl)
        L = float(np.linalg.norm(np.diff(c, axis=0), axis=1).sum())
        mid = sl[len(sl) // 3: max(len(sl) // 3 + 1, 2 * len(sl) // 3)]
        rad = float(np.mean([np.linalg.norm(P[s] - P[s].mean(0), axis=1).mean() for s in mid if len(s)]))
        return L, rad
    L0, r0 = geo(rg.M({}))
    out = {}
    for a in POSES[jt]:
        L, r = geo(rg.M({"%s_%s" % (jt, sd): {"flex": float(a)}}))
        out[a] = dict(dlen=round(100 * (L / L0 - 1), 2), dthick=round(100 * (r / r0 - 1), 2), L=round(L, 1))
    return out


def strip(rig_path, out):
    src = json.loads(Path(rig_path).read_text(encoding="utf-8"))
    src["rig"]["correctives_1d"] = []
    for k in ("correctives_2d", "correctives"):
        if k in src["rig"]:
            src["rig"][k] = []
    Path(out).write_text(json.dumps(src, separators=(",", ":")), encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("key", choices=["base_m", "base_f"]); ap.add_argument("--page-dir", required=True)
    ap.add_argument("--rig", action="append", required=True); ap.add_argument("--strip")
    ap.add_argument("--sides", default="r"); ap.add_argument("--json")
    a = ap.parse_args(argv)
    rigs = [r.split("=", 1) for r in a.rig]
    if a.strip:
        strip(rigs[0][1], a.strip); rigs.append(["noc", a.strip])
    C = cited(a.sides)
    res = {}
    G.SEGS = {}
    for lab, path in rigs:
        rg = G.Rig(a.key, a.page_dir, path, None)
        for (m, c), js in sorted(C.items(), key=lambda t: (t[0][0], t[0][1] or "")):
            for sd in a.sides:
                for sid in ids_for(rg, m, c, sd):
                    for jt, (sg, q) in js.items():
                        r = res.setdefault("%s|%s" % (sid, jt), dict(sign=sg, quote=q))
                        r[lab] = measure(rg, sid, jt, sd)
    labs = [l for l, _ in rigs]
    print("%-34s %-5s %4s  " % ("structure", "joint", "sign") + "  ".join("%-34s" % l for l in labs) + "  flags(first rig)")
    for k, r in res.items():
        sid, jt = k.split("|"); top = POSES[jt][-1]
        cells = []
        for l in labs:
            d = r.get(l, {})
            cells.append(" ".join("%d:%+5.1f%%" % (an, d[an]["dlen"]) for an in POSES[jt] if an in d) + (" t%+.0f%%" % d[top]["dthick"] if top in d else ""))
        d = r.get(labs[0], {}).get(top)
        fl = []
        if d:
            if abs(d["dlen"]) < 2.0:
                fl.append("SMALL")
            if d["dlen"] * (-r["sign"]) < 0 and abs(d["dlen"]) >= 0.5:
                fl.append("WRONG")
        r["flags"] = fl
        print("%-34s %-5s %+4d  " % (sid, jt, r["sign"]) + "  ".join("%-34s" % c for c in cells) + "  " + ",".join(fl))
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
