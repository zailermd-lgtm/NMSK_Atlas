#!/usr/bin/env python3
"""Q556: the muscle and tendon surfaces of the built Base pages -- spikes and swapped layers, measured on the page's own geometry files.

    python3 scripts/anatomy/q556/verify_surfaces_q556.py BUILD_ROOT [--ref OLD_ROOT] [--fbx mus.fbx joints.fbx] [--json OUT]

A  Base·F: no spike on the seven muscles of either orbit (surfaces_q556: more than 2 mm and 5 x its surroundings off the source shape)
B  Base·F: spikes of the whole body at most LIMIT_SPIKES (those left sit on a bone or in a region that is rough as a whole: listed)
C  Base·F: right and left lower border of the chest muscles: swapped layers at most LIMIT_CHEST mm2 per side
D  Base·F: swapped muscle layers of the whole body, pairs of 20 mm2 and more that are not deeper than 4 mm, at most LIMIT_MUSCLE mm2
E  Base·M, with --fbx: the same at most LIMIT_M mm2 (a guard, the page was not changed; its source is the Z-Anatomy FBX, which is not committed)
F  both pages: every tendon mask still has the vertex count of its mesh
G  with --ref: same vertex counts and triangles; no vertex that lay within 1 mm of a bone there and on Base·M (an
   attachment) has left it; at most LIMIT_IN vertices went more than 0.5 mm deeper into a bone, none more than LIMIT_IN_MM
Ends with Q556_SURFACES_OK or Q556_SURFACES_FAIL n."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parent))
import surfaces_q556 as S      # noqa: E402

ORBIT = ("levator_palpebrae_superioris", "superior_rectus", "inferior_rectus", "medial_rectus", "lateral_rectus", "superior_oblique", "inferior_oblique")
CHEST = ("external_oblique", "rectus_abdominis", "zan_sternocostal_head_of_pectoralis_major_muscle", "zan_abdominal_part_of_pectoralis_major_muscle", "serratus_anterior")
LIMIT_SPIKES, LIMIT_CHEST, LIMIT_MUSCLE, LIMIT_M = 2400, 350, 1300, 1300      # before Q556: 3091; 2852 right, 592 left; 4918; 1241 (Base·M was not changed)
LIMIT_IN, LIMIT_IN_MM = 0, 0.5                                                # vertices more than 0.5 mm deeper in a bone than before, and the most
fails = []


def check(ok, text):
    print(("OK   " if ok else "FAIL ") + text, flush=True)
    if not ok:
        fails.append(text)


def area(R, D):
    return sum(r["area_mm2"] for r in R if r["area_mm2"] >= 20 and r["depth_median_mm"] <= 4 and "muscle" in (D[r["poking"]]["sys"], D[r["cover"]]["sys"]))


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("root"); ap.add_argument("--ref"); ap.add_argument("--fbx", nargs="*", default=[]); ap.add_argument("--json"); a = ap.parse_args(argv)
    P = {k: S.load(a.root, k) for k in S.DIRS}; M, F = P["base_m"], P["base_f"]; out = {}
    rows = []
    for i, f in F.items():
        if f["sys"] in S.SCOPE and S.twin(M, F, i):
            K = S.Spikes(M[i]["V"], f["V"], f["F"])
            if K.seed.any():
                w = int(np.argmax(np.where(K.seed, K.s, 0))); rows.append(dict(id=i, sys=f["sys"], spikes=int(K.seed.sum()), worst_mm=round(float(K.s[w]), 1), at=[round(float(x), 1) for x in K.x[w]]))
    rows.sort(key=lambda r: -r["worst_mm"]); out["spikes_base_f"] = rows; orb = [r for r in rows if r["id"][:-2] in ORBIT]
    check(not orb, f"A  spikes on the muscles of the orbits: {sum(r['spikes'] for r in orb)}" + "".join(f"; {r['id']} {r['spikes']} up to {r['worst_mm']} mm" for r in orb[:6]))
    n = sum(r["spikes"] for r in rows); check(n <= LIMIT_SPIKES, f"B  spikes on the whole body: {n} in {len(rows)} structures (limit {LIMIT_SPIKES})")
    cur, src, sV, mp = S.setup_f(M, F, "muscle"); R = S.ranked(S.swaps(cur, src, sV, mp), cur); out["layers_base_f"] = R
    for s, nm in (("r", "right"), ("l", "left")):
        v = sum(r["area_mm2"] for r in R if {r["poking"], r["cover"]} <= {f"{c}_{s}" for c in CHEST}); check(v <= LIMIT_CHEST, f"C  swapped layers of the {nm} chest and belly wall: {v:.0f} mm2 (limit {LIMIT_CHEST})")
    v = area(R, F); check(v <= LIMIT_MUSCLE, f"D  swapped muscle layers, whole body: {v:.0f} mm2 (limit {LIMIT_MUSCLE})")
    if a.fbx:
        cur, src, sV, mp = S.setup_m(M, S.Fbx(M, a.fbx), "muscle"); R = S.ranked(S.swaps(cur, src, sV, mp), cur); out["layers_base_m"] = R
        v = area(R, M); check(v <= LIMIT_M, f"E  Base·M swapped muscle layers, whole body: {v:.0f} mm2 (limit {LIMIT_M})")
    else:
        print("SKIP E  Base·M: no --fbx")
    for k, D in P.items():
        bad = [i for q in ("q531", "q545") for i, m in json.loads((S.REPO / f"data/anatomy/tendon_mask_{q}.json").read_text())["pages"][k].items() if i not in D or len(D[i]["V"]) != m[0]]
        check(not bad, f"F  {k}: tendon masks fit their meshes" + (f", not: {bad[:4]}" if bad else ""))
    if a.ref:
        from fix_surfaces_q556 import bone_tree
        OM = S.load(a.ref, "base_m")
        for k, D in P.items():
            O = S.load(a.ref, k); bad = [i for i in O if not S.twin(O, D, i)]; check(not bad and list(O) == list(D), f"G  {k}: {len(O)} meshes with the same vertices and triangles" + (f", not: {bad[:4]}" if bad else ""))
            T = bone_tree(O); B = {i: v for i, v in O.items() if v["sys"] == "bone"}; off = freed = moved = 0; ch = []; deeper = []; TM = bone_tree(OM) if k == "base_f" else T
            for i in O:
                if i in bad or np.array_equal(O[i]["V"], D[i]["V"]):
                    continue
                v0, v1 = O[i]["V"].astype(float), D[i]["V"].astype(float); m = np.linalg.norm(v1 - v0, axis=1) > 0.02; ch.append(i); moved += int(m.sum())
                if not m.any():
                    continue
                z = (T.query(v0)[0] < 1.0) & (T.query(v1)[0] > 1.5) & m; at = TM.query(OM[i]["V"])[0] < 1.0 if S.twin(OM, O, i) else np.ones(len(v0), bool); off += int((z & at).sum()); freed += int((z & ~at).sum()); v0, v1 = v0[m], v1[m]
                for b in B.values():
                    z = ((v1 > b["V"].min(0)) & (v1 < b["V"].max(0))).all(1)
                    w = S.inside(b["V"], b["F"], v1[z]) if z.any() else np.zeros(0, bool)
                    if w.any():
                        t = trimesh.Trimesh(b["V"], b["F"], process=False); q1, q0 = v1[z][w], v0[z][w]; d = trimesh.proximity.closest_point(t, q1)[1] - np.where(S.inside(b["V"], b["F"], q0), trimesh.proximity.closest_point(t, q0)[1], 0); deeper += d[d > 0.5].tolist()
            out[f"moved_{k}"] = dict(structures=len(ch), vertices=moved)
            check(off == 0, f"G  {k}: {moved} vertices of {len(ch)} structures moved; {off} attachment vertices left their bone ({freed} left a bone they do not touch on the source)")
            check(len(deeper) <= LIMIT_IN and max(deeper, default=0) <= LIMIT_IN_MM, f"G  {k}: {len(deeper)} vertices went more than 0.5 mm deeper into a bone, at most {max(deeper, default=0):.1f} mm (limits {LIMIT_IN}, {LIMIT_IN_MM})")
    if a.json:
        Path(a.json).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Q556_SURFACES_FAIL {len(fails)}" if fails else "Q556_SURFACES_OK"); return bool(fails)


if __name__ == "__main__":
    sys.exit(main())
