#!/usr/bin/env python3
"""Q503 shared measures: bones move rigidly; muscle / tendon footprints move with their bone (Base · Male / Base · Female).

Owner 2026-12-29: "the tendon is anchored to the bone, but the bone cannot change shape when the posture changes".

Measures (offline replica of viewer/pose/pose.js, scripts/anatomy/q384/pose_replica_q384.py; rig correctives included):
  rigidity  per bone mesh and pose: max |pairwise vertex distance posed - rest| (mm) over all vertex pairs (<= 1500 vertices,
            else a fixed 1500-vertex subset), and the max residual of the best rigid fit (Kabsch).
  drift     per attachment footprint and pose: max distance (mm) between a posed footprint vertex and where its bone's own
            motion carries it. Footprints = the placed sites of data/derived/Q220_parts_z<page>.json (rule end_snap_bone; the
            same placements attachments_q451.json indexes): the structure's vertices within the site's patch radius (clipped to
            8..30 mm) of the site centre that lie within CONTACT mm of the bone surface (scripts/anatomy/q384/attach_q384.py).
            CONTACT = 10 mm is rule-based / our convention (the placement rule snaps an end touching the bone within 8-12 mm);
            its error: a vertex up to ~2 mm farther (tube radius) may belong to the footprint, a belly vertex up to 10 mm
            off the bone near the site may be counted with it.
  exit      popliteus femoral footprint: the added bend of the slab centre line at the footprint (the Q502 verifier's
            "angle change at the femoral footprint", slabs whose femur weight >= 0.9 and the next one).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
for _p in ("q478", "q497", "q384", "q241"):
    sys.path.insert(0, str(HERE.parent / _p))
import glide_q478 as G  # noqa: E402

REPO = HERE.parents[2]
R_MIN, R_MAX, CONTACT = 8.0, 30.0, 10.0
TIP_ONLY = {"popliteus": "femur"}
FILES = {"base_m": "Q220_parts_zbase_m.json", "base_f": "Q220_parts_zbase_f.json"}


def poses():
    P = {}
    for a in (0, 45, 90, 120, 140):
        P["knee%d" % a] = {"knee_l": {"flex": a}, "knee_r": {"flex": a}}
    P["hipflex90"] = {"hip_l": {"flex": 90}, "hip_r": {"flex": 90}}
    P["hipabd30"] = {"hip_l": {"abd": 30}, "hip_r": {"abd": 30}}
    for a in (90, 140):
        P["elbow%d" % a] = {"elbow_l": {"flex": a}, "elbow_r": {"flex": a}}
    P["shabd90"] = {"shoulder_l": {"abd": 90}, "shoulder_r": {"abd": 90}}
    return P


def load(key, page_dir, rig_path):
    return G.Rig(key, page_dir, rig_path)


def kabsch_res(a, b):
    ca, cb = a.mean(0), b.mean(0)
    H = (a - ca).T @ (b - cb); U, _, Vt = np.linalg.svd(H)
    d = np.sign(np.linalg.det(Vt.T @ U.T)); D = np.diag([1, 1, d])
    Rm = Vt.T @ D @ U.T
    return float(np.linalg.norm((a - ca) @ Rm.T + cb - b, axis=1).max())


def pair_change(a, b, nmax=1500):
    if len(a) > nmax:
        sel = np.random.default_rng(0).choice(len(a), nmax, replace=False); a, b = a[sel], b[sel]
    m = 0.0
    for i in range(0, len(a), 300):
        da = np.linalg.norm(a[i:i + 300, None] - a[None], axis=2); db = np.linalg.norm(b[i:i + 300, None] - b[None], axis=2)
        m = max(m, float(np.abs(da - db).max()))
    return m


def bone_rigidity(rg, P):
    """-> {bone id: dict(kind, worst_pair_mm, worst_fit_mm, pose)}"""
    out = {}
    Ms = {pn: rg.M(p) for pn, p in P.items()}
    for x in rg.S:
        if x["sys"] != "bone":
            continue
        sid = x["id"]; v = rg.V[sid]; o = rg.W[x["idx"]]
        e = dict(kind=o[0], worst_pair_mm=0.0, worst_fit_mm=0.0, pose=None)
        if o[0] == "skin":
            for pn, M in Ms.items():
                p = rg.posed(sid, M)
                pc = pair_change(v, p); fr = kabsch_res(v, p)
                if pc > e["worst_pair_mm"]:
                    e.update(worst_pair_mm=round(pc, 3), worst_fit_mm=round(fr, 3), pose=pn)
        out[sid] = e
    return out


def sites(rg, systems=None):
    """placed bony ends of every structure (muscles and tendons) on this page -> list of dict(sid, type, bid, seg, verts, r)"""
    d = json.loads((REPO / "data/derived" / FILES[rg.key]).read_text(encoding="utf-8"))
    seg_of = {i: g[0] for g in rg.rig["rigid"] for i in g[1]}
    out, trees = [], {}
    for p in d["placed"]:
        if p.get("rule") != "end_snap_bone" or p.get("part_type") not in ("origin_part", "insertion_point"):
            continue
        mid, bid = p["mesh_ids"][0], p.get("bone_mesh")
        if mid not in rg.by or bid not in rg.by or rg.by[bid]["idx"] not in seg_of:
            continue
        if systems and rg.by[mid]["sys"] not in systems:
            continue
        if rg.W[rg.by[mid]["idx"]][0] != "skin":
            continue
        v = rg.V[mid]; pos = np.array(p["position_mm"], float)
        r = float(np.clip(p.get("patch_radius_mm") or R_MIN, R_MIN, R_MAX))
        vi = np.where(np.linalg.norm(v - pos, axis=1) <= r)[0]
        if len(vi) < 3:
            continue
        if bid not in trees:
            trees[bid] = cKDTree(rg.V[bid])
        touch = vi[trees[bid].query(v[vi])[0] <= CONTACT]
        if len(touch) >= 3:
            vi = touch
        out.append(dict(sid=mid, type=p["part_type"], bid=bid, seg=seg_of[rg.by[bid]["idx"]], verts=vi, r=r, pos=pos))
    # popliteus, femur: LaPrade et al. 2003 (Am J Sports Med 31:854, doi:10.1177/03635465030310062101, abstract): the tendon attaches
    # at "the most proximal and anterior fifth of the popliteal sulcus"; the rest of its contact patch lies in the sulcus (not attached).
    # Footprint = the patch vertices within R_MIN (8 mm, rule-based / our convention) of the tendon tip (the patch vertex farthest from
    # the tibial site); error: the tip is the mesh end, +-the placement error bound (14.4 mm M) of the site.
    for s in out:
        if s["sid"][:-2] in TIP_ONLY and s["bid"].startswith(TIP_ONLY[s["sid"][:-2]]):
            far = [t for t in out if t["sid"] == s["sid"] and t is not s]
            if far:
                v = rg.V[s["sid"]][s["verts"]]
                tip = v[np.argmax(np.linalg.norm(v - far[0]["pos"], axis=1))]
                s["verts"] = s["verts"][np.linalg.norm(v - tip, axis=1) <= R_MIN]
                s["tip_only"] = True
    return out


def desc(rg, name):
    segs = rg.rig["segs"]; root = rg.names.index(name); keep = {root}
    for i, s in enumerate(segs):
        j = i
        while j >= 0:
            if j in keep:
                keep.add(i); break
            j = segs[j][1]
    return keep


def crossing(rg, st):
    """structure id -> set of joints (knee / hip / elbow) its placed ends lie on both sides of"""
    D = {}
    for sd in "lr":
        D["knee"] = D.get("knee", []) + [(sd, desc(rg, "tib_%s" % sd) | desc(rg, "pat_%s" % sd))]
        D["hip"] = D.get("hip", []) + [(sd, desc(rg, "fem_%s" % sd))]
        D["elbow"] = D.get("elbow", []) + [(sd, desc(rg, "uln_%s" % sd) | desc(rg, "rad_%s" % sd))]
    segs = {}
    for s in st:
        segs.setdefault(s["sid"], set()).add(s["seg"])
    out = {}
    for sid, ss in segs.items():
        for jt, L in D.items():
            for sd, dd in L:
                if any(g in dd for g in ss) and any(g not in dd for g in ss):
                    out.setdefault(sid, set()).add(jt)
    return out


def drift(rg, st, P):
    """-> list of dict(site..., worst_mm, mean_mm, pose) (worst over poses of the max over footprint vertices)"""
    Ms = {pn: rg.M(p) for pn, p in P.items()}
    cache = {}
    res = []
    for s in st:
        w = dict(worst_mm=0.0, mean_mm=0.0, pose=None)
        for pn, M in Ms.items():
            k = (s["sid"], pn)
            if k not in cache:
                cache[k] = rg.posed(s["sid"], M)
            A = M[s["seg"]]; v = rg.V[s["sid"]][s["verts"]]
            d = np.linalg.norm(cache[k][s["verts"]] - (v @ A[:3, :3].T + A[:3, 3]), axis=1)
            if d.max() > w["worst_mm"]:
                w.update(worst_mm=round(float(d.max()), 3), mean_mm=round(float(d.mean()), 3), pose=pn)
        res.append(dict(s, **w))
    return res


def exit_bend(rg, sid, sd, M):
    """added bend (deg) of the slab centre line at the femoral footprint of the popliteus, and the largest away from it"""
    x = rg.by[sid]
    sl, h, _ = G.PM.slabs(rg.V[sid], x["f"], cluster=False)
    fem = rg.names.index("fem_%s" % sd); o = rg.W[x["idx"]]
    wf = np.where(o[1] == fem, o[2], 0.0).sum(1); wfs = np.array([wf[s].mean() for s in sl])
    c0 = G.PM._centres(rg.V[sid], sl); c1 = G.PM._centres(rg.posed(sid, M), sl)
    add = G.PM._bends(c1, 0.35 * h) - G.PM._bends(c0, 0.35 * h)
    foot = np.array([wfs[min(k + 1, len(wfs) - 1)] >= 0.9 for k in range(len(add))])
    return (float(add[foot].max()) if foot.any() else 0.0), (float(add[~foot].max()) if (~foot).any() else 0.0)
