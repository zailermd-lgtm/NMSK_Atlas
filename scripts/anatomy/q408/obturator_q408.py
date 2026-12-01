#!/usr/bin/env python3
"""Q408 item 3: the obturator nerve's thigh course from a sourced relation (rule-based, badged), Base · Male / Base · Female.

    python3 scripts/anatomy/q408/obturator_q408.py --page-dir DIR --out OUTDIR [--report-only]

Source (owner's book, knowledge only): Mannan's Regional Dissection and Surface Anatomy, PDF p. 227 -- the anterior branch of the
obturator nerve lies "in the gap between the pectineus and the adductor longus, as it descends behind them in front of the
adductor brevis"; p. 260 -- adductor brevis "is situated behind the pectineus and adductor longus". No published position
number exists for this (Q392 searched); the relation itself is the rule:

  stretch   the stations of the nerve's centreline whose closest adductor brevis surface is within NEAR_AB mm (the part that
            runs in front of adductor brevis); above and below it the course is the source's.
  ideal     at each such station, the middle of the interface between the pectineus / adductor longus surface and the adductor
            brevis surface nearest to the nerve (closest point on adductor brevis, and the closest pectineus / adductor
            longus vertex to that point).
  course    Q392's Viterbi chain through the slice occupancy (other muscles and bones are obstacles; pectineus, adductor longus
            and adductor brevis are not, because they yield next), ends fixed, the tube translated ring by ring (calibre kept).
  yield     pectineus, adductor longus and adductor brevis yield to the re-routed tube (Q392 muscle_yield: surface moves <= 8 mm
            along the tube -> muscle-centroid direction, so that the tube lies 0.5 mm outside) -- the meshes overlap the gap
            where the nerve belongs.
Guards (Q392's; a side failing any is not written): centre not deeper than 1.5 mm in any muscle (with the yielded muscles) on the
moved stretch and never in a bone; max move <= 15 mm; length change <= 6 %; turning angle <= max(35, source + 5).
Writes the patched page files to OUTDIR/<dir> and Q408_obturator_<dir>.json. Never writes into --page-dir.
"""
from __future__ import annotations

import argparse, json, sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q388"))
sys.path.insert(0, str(HERE.parent / "q392"))
import lib388 as L  # noqa: E402
import patch_nerves_q392 as P  # noqa: E402
from reroute_sciatic_q388 import write_copy  # noqa: E402

TAG = "Q408"
NEAR_AB = 12.0
CAP, LEN_TOL = 15.0, 6.0
SRC = ("Mannan's Regional Dissection and Surface Anatomy (owner's book; knowledge only), PDF p. 227 (anterior branch of the obturator "
       "nerve behind pectineus and adductor longus, in front of adductor brevis) and p. 260 (adductor brevis behind pectineus and "
       "adductor longus)")
YIELDERS = ("pectineus", "adductor_longus", "adductor_brevis")


def course(D, sc, s):
    N = D[f"obturator_n_{s}"]
    Cs = P.stations(N); rad = P.tube_radius(N, Cs); S = L.arclen(Cs)
    AB = D[f"adductor_brevis_{s}"]["V"].astype(float)
    PL = np.vstack([D[f"{m}_{s}"]["V"].astype(float) for m in ("pectineus", "adductor_longus")])
    tAB, tPL = cKDTree(AB), cKDTree(PL)
    dAB, jAB = tAB.query(Cs)
    near = np.where(dAB < NEAR_AB)[0]
    if not len(near):
        return None
    lo, hi = max(int(near.min()) - 3, 1), min(int(near.max()) + 3, len(Cs) - 2)
    ideal, sig = {}, {}
    for i in range(lo + 1, hi):
        if dAB[i] < NEAR_AB:
            qb = AB[jAB[i]]; qa = PL[tPL.query(qb)[1]]
            m = 0.5 * (qa + qb)
            ideal[i] = (float(m[0]), float(m[2])); sig[i] = 3.0
        else:
            ideal[i] = (float(Cs[i, 0]), float(Cs[i, 2])); sig[i] = 6.0
    yid = {f"{m}_{s}" for m in YIELDERS}
    chosen = P.viterbi(sc, Cs, rad, lo, hi, ideal, sig, exclude=tuple(yid), dep_w=40.0)
    V1, disp = P.apply_course(N, Cs, chosen, lo, hi)
    return N, V1, disp, dict(rule="relation re-route (Mannan p. 227)", stations=[int(lo), int(hi)], near_ab=int(len(near)),
                             arc_mm=[round(float(S[lo]), 1), round(float(S[hi]), 1)])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--page-dir", required=True)
    ap.add_argument("--out")
    ap.add_argument("--report-only", action="store_true")
    a = ap.parse_args(argv)
    src = Path(a.page_dir).resolve()
    D = L.LazyPage(src)
    if any(TAG in (D[f"obturator_n_{s}"]["rec"].get("procedural_badge") or "") for s in "lr"):
        print("Q408_OBTURATOR_REFUSED: page already carries the Q408 obturator re-route"); return 2
    sc = L.Scene(D)
    replace, badges, report = {}, {}, {"page": src.name, "sides": {}, "source": SRC}
    for s in "rl":
        r = course(D, sc, s)
        if r is None:
            report["sides"][s] = dict(skipped="no station near adductor brevis"); continue
        N, V1, disp, rep = r
        tubes = [(V1, N["F"])]
        yv = {}
        for m in YIELDERS:
            mk = f"{m}_{s}"
            Vy, mv = P.muscle_yield(D[mk], tubes)
            v0, v1 = P.mesh_volume(D[mk]["V"].astype(float), D[mk]["F"]), P.mesh_volume(Vy, D[mk]["F"])
            yv[mk] = (Vy, dict(moved_vertices=int((mv > 0.05).sum()), max_move=round(float(mv.max()), 2),
                               volume_cm3=[round(v0 / 1000, 2), round(v1 / 1000, 2)]))
        # guards on a scene with the yielded muscles
        D2 = {k: D[k] for k in D.keys()}
        for mk, (Vy, _) in yv.items():
            D2[mk] = dict(D[mk], V=Vy)
        sc2 = L.Scene(D2)
        fails, g = P.guards(D2, sc2, s, N, V1, disp, CAP, LEN_TOL, bones=[f"hip_bone_{s}", f"femur_{s}"])
        rep.update(g); rep["fails"] = fails; rep["yields"] = {k: v[1] for k, v in yv.items()}
        rep["moved_vertices"] = int((np.linalg.norm(V1 - N["V"], axis=1) > 0.05).sum())
        report["sides"][s] = rep
        print(f"{src.name} {s}: stations {rep['stations']} ({rep['near_ab']} near AB), max move {rep.get('max_move', 0):.1f} mm, "
              f"length {rep.get('len_before', 0):.0f}->{rep.get('len_after', 0):.0f}, yields {rep['yields']}, guards {'OK' if not fails else fails}",
              flush=True)
        if fails:
            continue
        k = f"obturator_n_{s}"
        replace[k] = V1
        badges[k] = (f"{TAG} RULE-BASED RE-ROUTE (course only; the tube's cross-section and vertex order are kept): along adductor "
                     f"brevis the nerve now runs in the interface behind pectineus / adductor longus and in front of adductor brevis "
                     f"(the source centre lay 2-8 mm inside pectineus / adductor longus). Moved up to {rep['max_move']:.1f} mm; "
                     f"stated error: the grid of the free-space chain ({P.GRID} mm) -- no published position number exists. "
                     f"Source: {SRC}.")
        for mk, (Vy, info) in yv.items():
            if info["moved_vertices"]:
                replace[mk] = Vy
                badges[mk] = (f"{TAG} CONTACT CORRECTION: its surface yields (at most {P.YIELD_CAP:.0f} mm, {info['moved_vertices']} "
                              f"vertices) where the source mesh overlapped the course of the obturator nerve's anterior branch "
                              f"(behind pectineus / adductor longus, in front of adductor brevis). Volume {info['volume_cm3'][0]} -> "
                              f"{info['volume_cm3'][1]} cm3. Source: {SRC}.")
    report["replaced"] = sorted(replace)
    if a.out and not a.report_only and replace:
        out = Path(a.out).resolve()
        assert out != src and src not in out.parents
        report["written"] = write_copy(src, out / src.name, replace, D, badges)
    rp = Path(a.out or ".") / f"Q408_obturator_{src.name}.json"
    rp.parent.mkdir(parents=True, exist_ok=True)
    rp.write_text(json.dumps(report, indent=1, default=float))
    nfail = sum(1 for v in report["sides"].values() if v.get("fails"))
    print(("Q408_OBTURATOR_OK" if replace and not nfail else f"Q408_OBTURATOR_PARTIAL {nfail} sides held back"), "->", rp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
