#!/usr/bin/env python3
"""Q514 skin follow: the knee's femur / tibia skinning split re-centred on the Q514 hinge (Base · Male / Base · Female, rigs with
rig["q514"] only; any other rig is written out byte for byte).

    python3 scripts/anatomy/q514/skin_follow_q514.py base_m --page-dir DIR --rig IN.json --out OUT.json [--json REP] [--only a,b]

Why (Q514 round 2, measured): Q514 moved the knee hinge ~12 mm down and ~4 mm back (rig["q514"]["joints"]: c_old -> c), but the
skin weights of the soft tissue round the knee still split femur / tibia about the OLD hinge. Under the dual-quaternion blend a
vertex with a tibia share turns about the hinge by that share of the flexion: the vertices of the blend band that now lie ABOVE the
lowered hinge are carried forwards as the knee bends (points above a flexion axis move forwards), into the femur and away from the
skin. Measured on the round-1 chain: semimembranosus inside bone and outside the skin at the same time (k90-k140), biceps femoris
lengthening with flexion (no rule on top could make it a flexor again on F), the skin not following the tibia.
Rule (rule-based / our convention, not anatomy): for every skinned (non-rigid) structure, each vertex that has a femur or tibia
share on that side keeps its total femur + tibia share and its other shares (patella, hip, ...); its femur : tibia SPLIT is the split
of the same structure's rest mesh at the point DELTA higher, DELTA = the shift of the flexion axis (perpendicular from the old axis
line through c_old to the new one), i.e. the blend band moves with the hinge. Sampled as the inverse-distance mean of the K nearest
rest vertices of the same structure. A vertex whose split is the same at both points (all femur / all tibia) is unchanged, so only
the blend band round the knee changes (REPORT: vertices changed per structure). Rest shape unchanged (weights only act in a pose).
Chain position: right after Q514 / Q478, before every rule that solves on the knee (Q497 ...); Q503 / Q507 then pin the footprints
and ligaments on top. Idempotent (rig["q514"]["skin_follow"]).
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
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
for _p in ("q503", "q392", "q384", "q241"):
    sys.path.insert(0, str(HERE.parent / _p))
import anchor_rule_q503 as Q3  # noqa: E402

K_NN = 4
SCALE = 1.0          # share of the axis shift the band follows (rule-based / our convention)


def axis_shift(jq):
    """perpendicular from the old flexion line (c_old, a_old) to the new one (c, a), at the old centre"""
    c, a, c0 = (np.array(jq[k], float) for k in ("c", "a", "c_old"))
    a = a / np.linalg.norm(a)
    p = c + a * ((c0 - c) @ a)          # point of the new line nearest the old centre
    return p - c0


def run(key, page_dir, rig_in, out, rep=None, only=None, scale=SCALE):
    src = json.loads(Path(rig_in).read_text(encoding="utf-8"))
    rig = src["rig"]
    if not rig.get("q514") or rig["q514"].get("skin_follow"):
        shutil.copyfile(rig_in, out)
        print("Q514_SKIN %s: nothing to do (%s) -> %s" % (key, "already" if rig.get("q514") else "no q514", out))
        return {}
    L = Q3.Light(key, page_dir, rig_in)
    nseg = len(rig["segs"]); names = L.names
    rigid = {i for g in rig["rigid"] for i in g[1]}
    sh = {sd: scale * axis_shift(rig["q514"]["joints"]["knee_%s" % sd]) for sd in "rl"}
    newW, report = {}, {}
    for x in L.S:
        i = x["idx"]; sid = x["id"]
        if i in rigid or (only and sid not in only):
            continue
        o = L.W[i]; v = L.V[sid]; nv = len(v)
        W = np.zeros((nv, nseg)); np.add.at(W, (np.repeat(np.arange(nv), o[1].shape[1]), o[1].ravel()), o[2].ravel())
        W2 = W.copy(); nch = 0
        for sd in "rl":
            f, t = names.index("fem_" + sd), names.index("tib_" + sd)
            ft = W[:, f] + W[:, t]
            m = ft > 1e-6
            if not m.any():
                continue
            frac = np.where(m, W[:, t] / np.maximum(ft, 1e-9), 0.0)
            idx = np.where(m)[0]
            tree = cKDTree(v[idx])
            d, nn = tree.query(v[idx] - sh[sd], k=min(K_NN, len(idx)))
            d = np.atleast_2d(d.T).T if d.ndim == 1 else d; nn = nn if nn.ndim == 2 else nn[:, None]
            w = 1.0 / np.maximum(d, 0.5)
            fs = (frac[idx][nn] * w).sum(1) / w.sum(1)
            ch = np.abs(fs - frac[idx]) > 1e-3
            if not ch.any():
                continue
            k = idx[ch]
            W2[k, t] = ft[k] * fs[ch]; W2[k, f] = ft[k] * (1.0 - fs[ch])
            nch += int(ch.sum())
        if nch:
            newW[i] = W2; report[sid] = nch
    chunks, off, new_skin = [], 0, []
    for e in rig["skin"]:
        n = e[0]
        if n in newW:
            pal, K, b = Q3.encode_all(newW[n]); new_skin.append([n, e[1], K, pal, off, e[1]])
        else:
            b = L.blob[e[4]:e[4] + Q3.parse_skin(e, L.blob)]; new_skin.append([n, e[1], e[2], e[3], off, e[5]])
        chunks.append(b); off += len(b)
    rig["skin"] = new_skin
    src["weights_zlib_b64"] = base64.b64encode(zlib.compress(b"".join(chunks), 9)).decode("ascii")
    rig["q514"]["skin_follow"] = dict(
        rule="knee femur : tibia skinning split re-centred on the Q514 hinge (scripts/anatomy/q514/skin_follow_q514.py)",
        note="display rule, not anatomy: each vertex's femur : tibia split is the split of its own structure's rest mesh at the point "
             "shifted by the hinge's move; total shares kept; rest shape unchanged",
        badge="rule-based / our convention", shift_mm={sd: [round(float(c), 2) for c in sh[sd]] for sd in "rl"}, k_nn=K_NN, scale=scale,
        structures=len(report), vertices=int(sum(report.values())))
    Path(out).write_text(json.dumps(src, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    if rep:
        Path(rep).write_text(json.dumps(report, indent=1))
    print("Q514_SKIN_OK %s: %d structures, %d vertices re-split (shift r %s) -> %s" % (
        key, len(report), sum(report.values()), np.round(sh["r"], 1).tolist(), out))
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("key", choices=["base_m", "base_f"])
    for a in ("--page-dir", "--rig", "--out"):
        ap.add_argument(a, required=True)
    ap.add_argument("--json"); ap.add_argument("--only"); ap.add_argument("--scale", type=float, default=SCALE)
    a = ap.parse_args(argv)
    run(a.key, a.page_dir, a.rig, a.out, a.json, a.only.split(",") if a.only else None, a.scale)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
