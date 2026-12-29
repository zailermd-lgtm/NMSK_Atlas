#!/usr/bin/env python3
"""Q507 shared measures: ligaments and fasciae crossing the knee, the hip and the elbow - where do their bony ends go in POSE?

Owner 2026-12-29: "the tendon is anchored to the bone, but the bone cannot change shape when the posture changes"; next step:
"anchor the ligaments".

Footprints (both rule-based / our convention):
  placed     the placed sites of data/derived/Q220_parts_z<page>.json (rule end_snap_bone), exactly as Q503 reads them for the
             muscles (anchor_lib_q503.sites: patch radius 8..30 mm, vertices within CONTACT = 10 mm of the bone).
  contact    structures with no placed site: the vertices within GEO_CONTACT = 2.5 mm of a bone mesh of a segment the structure is
             skinned to (rest pose), one footprint per bone mesh with >= 3 such vertices. Error: a ligament lying on a bone it
             does not attach to (a capsule over a condyle) is counted as attached there; such footprints are listed, not pinned.
Drift = anchor_lib_q503.drift (max distance of a posed footprint vertex from where its bone carries it).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q503"))
import anchor_lib_q503 as A  # noqa: E402

G = A.G
SYSTEMS = ("joint", "fascia")
GEO_CONTACT = 2.5
JOINT_SEGS = {"knee": ("fem_%s", "tib_%s", "pat_%s"), "hip": ("pelvis", "fem_%s"), "elbow": ("hum_%s", "uln_%s", "rad_%s")}
SKIP = re.compile(r"phalang|metacarp|metatars|temporoman|radiocarpal|wrist|talo|tibiofibular|tibiotalar|calcaneo|navicul|"
                  r"fibular_retinac|iliolumbar|puboprostatic|sacro|acromio|sternoclav|radio_ulnar")


def poses():
    return A.poses()


def rig(key, page_dir, rig_path, cache=None):
    G.SEGS = {"hip": ("pelvis", "fem_%s"), "knee": ("fem_%s", "tib_%s", "pat_%s"), "elbow": ("hum_%s", "uln_%s", "rad_%s")}
    G.GRID_R.update(knee=150.0, hip=170.0, elbow=150.0); G.DISTAL.update(knee="ankle_%s")
    return G.Rig(key, str(page_dir), str(rig_path), cache)


def joint_segs(rg):
    """segment index -> set of (joint, side) whose segments it is"""
    out = {}
    for jt, ss in JOINT_SEGS.items():
        for sd in "lr":
            for s in ss:
                n = s % sd if "%" in s else s
                if n in rg.names:
                    out.setdefault(rg.names.index(n), set()).add((jt, sd))
    return out


def placed(rg):
    st = [s for s in A.sites(rg, SYSTEMS)]
    cr = A.crossing(rg, st)
    for s in st:
        s["src"] = "placed"
    return [s for s in st if s["sid"] in cr], cr


def contact(rg, have):
    """footprints of skinned joint / fascia structures crossing knee / hip / elbow that have no placed site"""
    seg_of = {i: g[0] for g in rg.rig["rigid"] for i in g[1]}
    js = joint_segs(rg)
    bones = {}
    for x in rg.S:
        if x["sys"] == "bone" and x["idx"] in seg_of:
            bones.setdefault(seg_of[x["idx"]], []).append(x["id"])
    trees = {}
    out = []
    for x in rg.S:
        sid = x["id"]
        if x["sys"] not in SYSTEMS or sid in have or SKIP.search(sid):
            continue
        o = rg.W[x["idx"]]
        if o[0] != "skin":
            continue
        segs = set(int(s) for s, w in zip(o[1].ravel(), o[2].ravel()) if w > 0.02)
        jts = {}
        for g in segs:
            for j in js.get(g, ()):
                jts.setdefault(j, set()).add(g)
        cross = [j for j, gg in jts.items() if len(gg) >= 2]
        if not cross:
            continue
        v = rg.V[sid]; fps = []
        for g in sorted(set().union(*[jts[j] for j in cross])):
            for bid in bones.get(g, []):
                if bid not in trees:
                    trees[bid] = cKDTree(rg.V[bid])
                vi = np.where(trees[bid].query(v)[0] <= GEO_CONTACT)[0]
                if len(vi) >= 3:
                    fps.append(dict(sid=sid, type="contact", bid=bid, seg=g, verts=vi, r=GEO_CONTACT, pos=v[vi].mean(0), src="contact"))
        if len({f["seg"] for f in fps}) >= 2:          # touches bones on both sides of the joint
            out.extend(fps)
    return out


def census(rg, P):
    pl, cr = placed(rg)
    ct = contact(rg, set(cr))
    rows = A.drift(rg, pl + ct, P)
    return rows


def lengths(rg, sid, P_list):
    """slab centre-line length (q384) of the posed mesh for each pose -> list"""
    x = rg.by[sid]; sl, _, _ = G.PM.slabs(rg.V[sid], x["f"], cluster=False)
    out = []
    for p in P_list:
        c = G.PM._centres(rg.posed(sid, rg.M(p)), sl)
        out.append(float(np.linalg.norm(np.diff(c, axis=0), axis=1).sum()))
    return out


def end_span(rg, sid, fps, p):
    """straight distance between the centroids of the two farthest-apart footprints of the structure (posed) - the attachment-to-
    attachment length; independent of the mesh's shape between the ends"""
    v = rg.V[sid]; c0 = [v[f["verts"]].mean(0) for f in fps]
    pr = max(((i, j) for i in range(len(c0)) for j in range(i + 1, len(c0)) if fps[i]["seg"] != fps[j]["seg"]),
             key=lambda ij: np.linalg.norm(c0[ij[0]] - c0[ij[1]]))
    P = rg.posed(sid, rg.M(p))
    return float(np.linalg.norm(P[fps[pr[0]]["verts"]].mean(0) - P[fps[pr[1]]["verts"]].mean(0)))
