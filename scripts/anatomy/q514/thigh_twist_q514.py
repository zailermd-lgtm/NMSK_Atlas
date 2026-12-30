#!/usr/bin/env python3
"""Q514 soft-tissue follow: the tibia's own turn (Q514 kin: internal rotation about the medial tibial axis + roll-back) is kept off
the THIGH side of the knee's skin blend (Base · Male / Base · Female, rigs with rig["q514"] only; any other rig is written out byte
for byte).

    python3 scripts/anatomy/q514/thigh_twist_q514.py base_m --page-dir DIR --rig IN.json --out OUT.json [--json REP]

Why (Q514 round 2/3, measured): the soft tissue round the knee (skin, muscles, fat, vessels) is dual-quaternion skinned on femur and
tibia. Q514 puts its tibial turn G(q) into the tibia's transform, so every vertex with a tibia share turns about the tibial long axis
by that share - also the vertices of the blend band ABOVE the joint, which belong to the thigh. Measured on the round-1 rig
(biceps femoris, knee 120, centre-line segment lengths, scripts in the Q514 round-3 report): the length change moved from the joint
(-15 mm at -20..+20 mm from the hinge, old knee) to the band 0..80 mm ABOVE the hinge (+26 mm): the muscle lengthened with flexion
(an extensor, against the cited flexor action) and semimembranosus came into bone and out of the skin at once (k90..k140).
Rule (rule-based / our convention, not anatomy): one more one-dof knee corrective per side (knee_<s>_q514tw, nodes NODES) for every
skinned structure, on its vertices that have a tibia share: offset = s(h) x (the vertex posed with the knee as it was before Q514 -
old hinge line rig["q514"]["joints"] c_old / a_old, no turn - minus posed with the Q514 knee), in rest space (exact at the nodes,
linear between); h = height of the rest vertex above the Q514 flexion axis along the thigh (hip centre - knee centre), s = 1 at
h >= H1, smoothstep to 0 at h <= H0. So the thigh side of the blend moves as it did before Q514 (where it passed the Q384 / Q394 /
Q509 checks), the shank side follows the tibia's full Q514 motion, and the joint band blends between them. Tried (biceps femoris_r
M, centre-line length knee 30 -> 140, before Q497): no rule +36 mm; blend band re-centred on the new hinge (weights) +29 mm; Q514
hinge without the turn on the thigh side +20 mm; this rule +0.2 mm (pre-Q514 rig: -10 mm). MODE "hinge" keeps the second variant.
Rest shape unchanged (G = I and the offsets are 0 at rest). Chain position: right after Q514 / Q478, before every rule that solves
on the knee (Q497 ...). Idempotent (rig["q514"]["thigh_twist"]).
"""
from __future__ import annotations

import argparse
import base64
import json
import shutil
import sys
import zlib
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for _p in ("q497", "q478", "q403", "q392", "q384", "q241"):
    sys.path.insert(0, str(HERE.parent / _p))

H0, H1 = -25.0, 5.0          # mm above the flexion axis (rule-based / our convention): the joint line lies ~15-20 mm below it
MODE = __import__("os").environ.get("Q514_TW_MODE", "old")   # "old": thigh side on the pre-Q514 hinge; "hinge": Q514 hinge without the turn
# popliteus: Q502 / Q503 own its path (as Q509 leaves it out). Round-3 chain with it included (M, verify_anchor_q503 measure): exit
# direction at the femoral footprint 31.6 / 39.6 deg at knee 120 / 140 (limit 15; 11.6 / 9.9 without this rule), fold 69 deg (limit 60),
# 54-57 vertices outside the skin at knee 120 (q512c 0): its femoral end is thigh side here but pinned to the femur by Q503.
# gastrocnemius / plantaris (heads on the femoral condyles, same position): with it, verify_pose_q384 hipknee gastrocnemius kink
# +66 deg (limit 35) on the b3 build (M). Excluded (round 3, not yet re-run): they follow the Q514 knee as in round 1.
EXCLUDE = ("popliteus", "gastrocnemius", "plantaris")
NODES = [10, 20, 30, 45, 60, 75, 90, 105, 120, 130, 140]


def sstep(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * (3 - 2 * u)


def run(key, page_dir, rig_in, out, rep=None):
    src = json.loads(Path(rig_in).read_text(encoding="utf-8"))
    if not src["rig"].get("q514") or src["rig"]["q514"].get("thigh_twist"):
        shutil.copyfile(rig_in, out)
        print("Q514_TWIST %s: nothing to do -> %s" % (key, out))
        return {}
    import knee_q497 as KQ
    import psd_q403 as P3
    G = KQ.G; R = G.R
    rg = KQ.Knee(key, page_dir, rig_in).rg
    jk = {j["id"]: j for j in rg.rig["joints"]}
    rigid = {i for g in rg.rig["rigid"] for i in g[1]}
    cors, report = [], {}
    for sd in "lr":
        jid = "knee_%s" % sd; j = jk[jid]; tib = rg.names.index("tib_%s" % sd)
        c = np.array(j["c"], float); up = np.array(jk["hip_%s" % sd]["c"], float) - c; up /= np.linalg.norm(up)
        q0 = float(j["dof"][0]["q0"]); hi = float(j["dof"][0]["hi"])
        assert NODES[-1] == round(hi), (jid, hi)
        Ms, Mn = {}, {}
        for a in NODES:
            Ms[a] = rg.M({jid: {"flex": a}})
            kin = j.pop("kin"); c_, a_ = j["c"], j["dof"][0]["a"]
            if MODE == "old":                  # the thigh side follows the knee as it was before Q514 (old hinge line, no turn)
                jq = rg.rig["q514"]["joints"][jid]; j["c"], j["dof"][0]["a"] = jq["c_old"], jq["a_old"]
            try:
                Mn[a] = rg.M({jid: {"flex": a}})
            finally:
                j["kin"] = kin; j["c"], j["dof"][0]["a"] = c_, a_
        ent = {}
        for x in rg.S:
            i = x["idx"]; sid = x["id"]; o = rg.W[i]
            if i in rigid or o[0] != "skin" or sid[:-2] in EXCLUDE:
                continue
            wt = np.where(o[1] == tib, o[2], 0.0).sum(1)
            v = rg.V[sid]; s = sstep(((v - c) @ up - H0) / (H1 - H0))
            m = (wt > 1e-4) & (s > 1e-3)
            if not m.any():
                continue
            nodes = {}
            for k, a in enumerate(NODES, 1):
                D = s[:, None] * (rg.posed(sid, Mn[a]) - rg.posed(sid, Ms[a]))
                T = rg.turn(sid, Ms[a])
                nodes[k] = np.einsum("nji,nj->ni", T, D)
            mx = np.max([np.abs(o_).max(1) for o_ in nodes.values()], 0)
            keep = mx > G.UNIT / 2
            if keep.any():
                ent[i] = (np.where(keep)[0], {n: o_[keep] for n, o_ in nodes.items()})
                report.setdefault(sid, {})[sd] = dict(vertices=int(keep.sum()), max_mm=round(float(mx.max()), 1))
        cors.append(dict(id="%s_q514tw" % jid, src=jid, gx=[q0] + [float(a) for a in NODES], gy=[0.0], ent=ent))
        print("%s %s: %d structures, %d vertices" % (key, jid, len(ent), sum(len(e[0]) for e in ent.values())), flush=True)
    new, blob = P3.pack(cors, unit=G.UNIT)
    old = bytearray(zlib.decompress(base64.b64decode(src["corrective_zlib_b64"])))
    while len(old) % 4:
        old.append(0)
    for cc in new:
        for e in cc["ent"]:
            e[2] += len(old)
    src["rig"]["correctives_1d"] = list(src["rig"].get("correctives_1d") or []) + new
    src["corrective_zlib_b64"] = base64.b64encode(zlib.compress(bytes(old) + blob, 9)).decode("ascii")
    src["rig"]["q514"]["thigh_twist"] = dict(
        rule="the tibia's Q514 turn kept off the thigh side of the knee's skin blend (scripts/anatomy/q514/thigh_twist_q514.py)",
        note="display rule, not anatomy: knee corrective = s(h) x (pre-Q514 knee pose - Q514 knee pose) on vertices with a tibia "
             "share; s = 1 from H1 mm above the flexion axis, 0 below H0 mm",
        badge="rule-based / our convention", h0_mm=H0, h1_mm=H1, nodes=NODES, mode=MODE, exclude=list(EXCLUDE), structures=len(report))
    Path(out).write_text(json.dumps(src, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    if rep:
        Path(rep).write_text(json.dumps(report, indent=1))
    print("Q514_TWIST_OK %s: %d structures -> %s" % (key, len(report), out))
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("key", choices=["base_m", "base_f"])
    for a in ("--page-dir", "--rig", "--out"):
        ap.add_argument(a, required=True)
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    run(a.key, a.page_dir, a.rig, a.out, a.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
