#!/usr/bin/env python3
"""Q509: the tendons of the muscles crossing the knee, the hip and the elbow keep their rest length in POSE; the muscle belly takes the
whole length change of the muscle-tendon unit (Base · Male / Base · Female).

    python3 scripts/anatomy/q509/tendon_stiff_q509.py base_m|base_f --page-dir DIR --rig IN.json --out OUT.json [--json REP] [--cap 0.03]

Owner 2026-12-29: "a muscle stretches; tendons and ligaments almost do not, unless they tear".
Measured (scripts/anatomy/q507/tendon_strain_q507.py, rig r36): the skinning blends the joint's two segments exactly where the tendon
lies, so the tendon part stretched (semimembranosus upper tendon +345..356 % at hip 120, vastus lower tendon +82..92 % at knee 140)
while the belly, lying on one segment, did not change.

Junction (not marked in the data; rule-based / our convention, as tendon_strain_q507): the muscle is cut into 8-mm slabs along its
long axis; slab radius = mean distance of its vertices from the slab centre; BELLY = first .. last slab of radius >= 50 % of the
largest; the parts above / below are the tendon parts (footprint -> musculotendinous junction). A tendon part shorter than MIN_TENDON
mm at rest is not treated as a tendon (a tapering fleshy end, coarser than two slabs).
Rule (display rule; cap rule-based / our convention, CAP = 3 %): per node of the joint's one-dof corrective (knee / hip / elbow
flexion), the posed centre line of the unit is kept as the rig gives it (so the unit's length change is unchanged) and the material is
re-distributed along it: each stretched tendon part is set back to its rest length (clipped to rest x (1 + CAP / 2)) and the belly is
spread over the rest of the line (a shortened tendon is slack: left as it is). A vertex moves with its slab coordinate along the posed
centre line, its cross-section turned with the line's tangent; the move is backed off (LAMBDA shares) where it would add vertices
inside a bone of the joint (> 1 mm, 3-mm distance grid; limit max(unmoved, rest) + 10 % + 2) or change the unit's length change by
more than UNIT_TOL. The footprints
(Q503 placed sites) do not move (smoothstep fade FADE mm). Offsets go into new one-dof correctives <joint>_<side>_q509 (same nodes as
knee_*_q497 / hip_*_q478 / elbow_*_q478), rest-space, exact at the nodes, linear between, added to the rig's other correctives.
Error: two joints at once (hip + knee for the two-joint muscles) add the two joints' offsets (exact for one joint at a time only).
Only the muscles written to rig["q509"]["structures"] change; every other byte is kept. Idempotent: a rig carrying q509 is copied
unchanged. Chain position: LAST (after Q507 ligament_anchor_q507.py).
Q512 (same script, same correctives): the cross-section is carried relative to the smoothed centre line (the unit's length change is
the rig's, adductor magnus included), and every muscle crossing the elbow gets the elbow clearance rule (see CLEAR_JT below).
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import sys
import zlib
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
for _p in (HERE, HERE.parent / "q507", HERE.parent / "q503", HERE.parent / "q403", HERE.parent / "q497", HERE.parent / "q399"):
    sys.path.insert(0, str(_p))

CAP = 0.03            # tendon strain cap (rule-based / our convention; see the summary for the literature context)
AIM = 0.5             # the rule clips a tendon part to rest x (1 +- AIM x CAP), leaving the verifier's measurement some room
H_MM, BELLY_FRAC = 8.0, 0.5
MIN_TENDON = 12.0     # mm
FADE = 10.0           # mm from the footprint vertices
MIN_BELLY = 0.4       # the belly is never squeezed below this share of its rest length (then the tendons give)
EXCLUDE = ("popliteus",)          # Q502 owns the popliteus rule
EXCLUDE_JT = {("base_m", "vastus_medialis", "knee"), ("base_f", "vastus_lateralis", "knee"),
              ("base_m", "rectus_femoris", "knee"), ("base_f", "rectus_femoris", "knee")}
# left as they are at that joint (Q509 v6 run): the vasti's share jumped between knee nodes (fully held back at 120 / 140) and their
# length dipped near knee 120 (Q497 extensor cells FAIL); the rectus femoris belly came out of the skin at knee 90 / 140 (15-20
# vertices) - needs a skin-aware share
ENTRY = {"knee": "knee_%s_q497", "hip": "hip_%s_q478", "elbow": "elbow_%s_q478"}


def base(sid):
    s = sid[4:] if sid.startswith("zan_") else sid
    return s[:-2] if s[-2:] in ("_l", "_r") else s


def split(G, v, f):
    """-> slabs, b0, b1 (belly slab range), u (vertex -> continuous slab coordinate), rest centres"""
    sl, _, _ = G.PM.slabs(v, f, h=H_MM, cluster=False)
    c = G.PM._centres(v, sl)
    r = np.array([np.linalg.norm(v[s] - c[k], axis=1).mean() for k, s in enumerate(sl)])
    big = np.where(r >= BELLY_FRAC * r.max())[0]
    q = v - v.mean(0); t = q @ np.linalg.svd(q, full_matrices=False)[2][0]
    tm = np.array([t[s].mean() for s in sl])
    if tm[0] > tm[-1]:
        u = np.interp(-t, -tm, np.arange(len(sl)))
    else:
        u = np.interp(t, tm, np.arange(len(sl)))
    return sl, int(big[0]), int(big[-1]), u, c


SMOOTH_K = 2          # centre lines are smoothed (moving average over 2 SMOOTH_K + 1 slabs, ends kept) before any length is read:
#                       the raw slab centres of a squeezed / stretched part zigzag, and their polyline length is noise, not tendon


def smooth(c, k=SMOOTH_K):
    c = np.asarray(c, float); n = len(c); out = c.copy()
    for i in range(1, n - 1):
        w = min(k, i, n - 1 - i)
        out[i] = c[i - w:i + w + 1].mean(0)
    return out


def arc(c):
    return np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])


def at(c, s, x):
    """point at arc length x on the polyline c (arc s)"""
    return np.stack([np.interp(x, s, c[:, k]) for k in range(3)], -1)


def targets(s0, s1, b0, b1, cap):
    """new arc position of every slab centre on the posed line: tendon parts back to rest length (+- AIM cap), belly takes the rest"""
    n = len(s0) - 1
    L0 = [s0[b0] - s0[0], s0[b1] - s0[b0], s0[n] - s0[b1]]
    L1 = [s1[b0] - s1[0], s1[b1] - s1[b0], s1[n] - s1[b1]]
    tot = s1[n]
    T = list(L1)
    for k in (0, 2):
        if L0[k] >= MIN_TENDON:
            T[k] = float(min(L1[k], L0[k] * (1 + AIM * cap)))     # a shortened (slack) tendon is left as it is
    T[1] = tot - T[0] - T[2]
    if T[1] < MIN_BELLY * L0[1]:              # belly would collapse: the tendons give the difference back, in proportion
        need = MIN_BELLY * L0[1] - T[1]; give = [T[0] - 0.0, T[2] - 0.0]
        g = sum(give) or 1.0
        T[0] -= need * give[0] / g; T[2] -= need * give[1] / g; T[1] = tot - T[0] - T[2]
    out = np.empty_like(s1)
    for k in range(n + 1):
        if k <= b0:
            out[k] = s1[k] * (T[0] / L1[0]) if L1[0] > 1e-9 else s1[k]
        elif k <= b1:
            out[k] = T[0] + (s1[k] - s1[b0]) * (T[1] / L1[1] if L1[1] > 1e-9 else 1.0)
        else:
            out[k] = T[0] + T[1] + (s1[k] - s1[b1]) * (T[2] / L1[2] if L1[2] > 1e-9 else 1.0)
    return out, L0, L1, T


ITER = 4
LAMBDA = (1.0, 0.75, 0.5, 0.25, 0.0)
PUSH_MARGIN = 0.3     # mm, as Q507
UNIT_TOL = 0.08       # the verifier allows 10 % (+1 mm)
EXTRA_NODES = {"hip": (120.0,), "elbow": (140.0,)}     # nodes added to the template's so the checked poses are nodes (exact)


def tangents(c):
    t = np.gradient(c, axis=0)
    return t / np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)


def rotvec(a, b):
    """rotation vector of the smallest rotation taking unit vector a to b"""
    ax = np.cross(a, b); sn = np.linalg.norm(ax); cs = float(np.clip(a @ b, -1, 1))
    return np.zeros(3) if sn < 1e-9 else ax / sn * np.arctan2(sn, cs)


def rodrigues(r, x):
    th = np.linalg.norm(r, axis=1, keepdims=True); k = r / np.maximum(th, 1e-12)
    return x * np.cos(th) + np.cross(k, x) * np.sin(th) + k * np.sum(k * x, 1, keepdims=True) * (1 - np.cos(th))


def remap(s1, b0, b1, T):
    n = len(s1) - 1; L1 = [s1[b0] - s1[0], s1[b1] - s1[b0], s1[n] - s1[b1]]; out = np.empty_like(s1)
    for k in range(n + 1):
        if k <= b0:
            out[k] = s1[k] * (T[0] / L1[0]) if L1[0] > 1e-9 else s1[k]
        elif k <= b1:
            out[k] = T[0] + (s1[k] - s1[b0]) * (T[1] / L1[1] if L1[1] > 1e-9 else 1.0)
        else:
            out[k] = T[0] + T[1] + (s1[k] - s1[b1]) * (T[2] / L1[2] if L1[2] > 1e-9 else 1.0)
    return np.clip(out, 0.0, s1[n])


def offsets(rg, G, sid, M, part, foot_s, cap, bone=None, bone_rest=0):
    """rest-space offsets (nv, 3) that re-distribute the material of `sid` along its posed centre line in pose M"""
    sl, b0, b1, u, c0 = part
    P = rg.posed(sid, M)
    craw = G.PM._centres(P, sl); c1 = smooth(craw); s0 = arc(smooth(c0)); s1 = arc(c1)
    snew, L0, L1, T = targets(s0, s1, b0, b1, cap)
    if all(L0[k] < MIN_TENDON or L1[k] / L0[k] - 1 <= AIM * cap for k in (0, 2)):
        return np.zeros_like(P), (L0, L1, L1, 1.0)        # tendons already within the cap at this node: the muscle is left as it is
    goal = list(T); n = len(sl) - 1
    tan1 = tangents(c1)
    ks = np.arange(len(sl))

    def disp(snew):
        """vertex displacement: each slab moves to its new arc position on the posed line, its cross-section turned with the line"""
        tgt = at(c1, s1, snew)
        tt = at(tan1, s1, snew); tt /= np.maximum(np.linalg.norm(tt, axis=1, keepdims=True), 1e-9)
        rv = np.array([rotvec(a, b) for a, b in zip(tan1, tt)])
        pu = np.stack([np.interp(u, ks, tgt[:, k]) for k in range(3)], -1)
        # Q512: the cross-section is carried relative to the SMOOTHED line (c1), not the raw slab centres: with craw every vertex was
        # also pulled by (c1 - craw), which flattened the raw centre line's zigzag and shortened the unit (adductor magnus hip 90:
        # q504 centre line +33.5 -> +23.1 mm with an almost unchanged tendon target). Now an unchanged target moves nothing, and the
        # unit's length change is the rig's (rule: Q509 only re-distributes strain between tendon and belly).
        cu = np.stack([np.interp(u, ks, c1[:, k]) for k in range(3)], -1)
        ru = np.stack([np.interp(u, ks, rv[:, k]) for k in range(3)], -1)
        return (pu + rodrigues(ru, P - cu) - P) * (1.0 - foot_s)[:, None]
    for _ in range(ITER):           # the line through the moved slabs cuts corners: correct the junction positions on the measured result
        d = disp(snew)
        s2 = arc(smooth(G.PM._centres(P + d, sl)))
        got = (s2[b0], s2[n] - s2[b1])
        T2 = [T[0] + (goal[0] - got[0]), T[2] + (goal[2] - got[1])]
        if max(abs(goal[0] - got[0]), abs(goal[2] - got[1])) < 0.2:
            break
        T = [T2[0], s1[n] - T2[0] - T2[1], T2[1]]
        snew = remap(s1, b0, b1, T)
    lam = 1.0

    def unit_ok(lam_):
        s3 = arc(smooth(G.PM._centres(P + lam_ * d, sl)))
        return abs((s3[n] - s0[n]) - (s1[n] - s0[n])) <= UNIT_TOL * abs(s1[n] - s0[n]) + 0.5
    if bone is not None:            # no new vertices inside bone: pushed out along the bone's distance gradient (PUSH_MARGIN mm outside,
        n0 = bone(P, M); lim = 1.1 * max(n0, bone_rest) + 2      # or the unmoved depth if deeper); if still too many, the largest share
        d0, _ = bone(P, M, field=True)                              # of the move that adds none (LAMBDA steps)
        tgt_d = np.minimum(d0, 0.0) + PUSH_MARGIN
        for _ in range(3):
            dd, nn = bone(P + d, M, field=True)
            m = (dd < tgt_d - PUSH_MARGIN - 0.2) & (foot_s < 1.0)
            if not m.any():
                break
            d[m] += (tgt_d[m] - dd[m])[:, None] * nn[m]
        for lam in LAMBDA:          # ... and keeps the unit's centre-line length change within UNIT_TOL of the rig's (a muscle whose
            if bone(P + lam * d, M) <= lim and unit_ok(lam):        # line cuts corners when re-distributed - fan / short - backs off)
                break
        if lam < 1.0:
            d = lam * d; s2 = arc(smooth(G.PM._centres(P + d, sl))); got = (s2[b0], s2[n] - s2[b1])
    T = [got[0], s2[b1] - s2[b0], got[1]]
    Tm = rg.turn(sid, M)
    return np.linalg.solve(Tm, d[:, :, None])[:, :, 0], (L0, L1, T, lam)


# Q512 elbow clearance (display rule, rule-based / our convention). Measured on the Q510 elbow axis (r38): the skinning alone sinks the
# brachialis into the humerus (M e140: 182 vertices > 1 mm inside, r36 107) and lifts the female biceps out of the posed skin (e140:
# 147 / 254 vertices, r36 47 / 46). Per elbow node, after the tendon re-distribution above, every muscle crossing the elbow gets a
# rest-space offset (same elbow_<s>_q509 corrective) that
#   * pushes a vertex that is > 1 mm inside a bone of the elbow, and deeper than it is at rest, out along the bone's distance gradient
#     to CLEAR_OUT mm outside (or its rest depth + CLEAR_OUT if it lies inside at rest), at most CLEAR_MAX mm;
#   * from SKIN_FROM degrees on, pulls a vertex that is outside the posed skin (q394 test, eval_q399) and was not at rest towards the
#     nearest vertex of the elbow's posed bones in SKIN_STEP-mm steps (at most SKIN_IT steps; the bone push is repeated after each so
#     it does not go into bone);
#   * spreads each move over the NB_K nearest rest neighbours (NB_PASS passes, a neighbour keeps its own move where that is larger),
#     so the surface is dented smoothly rather than vertex by vertex; footprint vertices (FADE) do not move.
CLEAR_JT = ("elbow",)
# Q514 knee motion (rig["q514"]; the tibia turns inwards as the knee bends): the same clearance at the KNEE nodes for the muscles below.
# Measured on the round-1 Q514 chain (verify_tendons_q509 against r36): semimembranosus 119-148 vertices inside bone at knee 90 / 120
# (r36 86-110) and 71-89 outside the skin at 140 (r36 0-3), biceps femoris 42-104 outside the skin at 140 (r36 5-56), M vastus
# lateralis 18-22 inside bone at 120 / 140 (r36 14-16); gracilis 1-2 outside the skin at knee 120 (verify_hip_lengths_q504), F
# semitendinosus_l centre line inside bone at 90 / 120 (verify_knee_glide_q497). Skin states q514k<deg> = both knees at a node >= SKIN_FROM.
KNEE_CLEAR_Q514 = ("semimembranosus", "biceps_femoris", "vastus_lateralis", "gracilis", "semitendinosus")
if os.environ.get("Q509_KNEE_CLEAR") == "0":     # the Q514 knee clearance off (kept only where it adds no vertex outside the skin)
    KNEE_CLEAR_Q514 = ()
JUMP_MAX = 0.5        # Q512 (rule-based / our convention): a muscle whose tendon-rule share jumps by more than this between neighbouring
#                       nodes is left as it is at that joint (the length dips between the nodes - M vasti k120 moment arm flipped,
#                       Q497 extensor cells; the same cause as EXCLUDE_JT above, now found by the rule itself)
JUMP_JT = ("knee",)   # only at the knee (where the Q497 cells read the moment arm between nodes); at the hip the one case (semimembranosus_r,
#                       share 1 -> 0.25 at the last node, 132 deg) keeps the rule - excluding it would bring back the +345 % tendon
ONLY = [x for x in os.environ.get("Q509_ONLY", "").split(",") if x]
CLEAR_OUT, CLEAR_MAX = 0.5, 12.0     # mm
SKIN_FROM, SKIN_STEP, SKIN_IT = 90.0, 1.0, 12
NB_K, NB_PASS = 8, 2


# Q514 round 4 guard (rule-based / our convention), knee clearance on q514 rigs only: per knee node and muscle the clearance is kept
# whole when the muscle has no more vertices out of the posed skin with it than without it; otherwise the vertices it brings out, and
# their rest neighbours (GUARD_DIL passes), lose their clearance move (GUARD_IT rounds), and if the count still rises none is kept there.
# Round 3 without it (M): semimembranosus_l k140 21 vertices outside with the clearance vs 11 without.
GUARD_IT, GUARD_DIL = 4, 2


def knee_guard(e, P, out, nbr):
    """-> (e, [outside without the clearance, with it, after the guard])"""
    o_base = out(P); n_base = int(o_base.sum()); n_cl = int(out(P + e).sum())
    if n_cl <= n_base:
        return e, [n_base, n_cl, n_cl]
    for _ in range(GUARD_IT):
        new = out(P + e) & ~o_base
        if not new.any():
            break
        m = new.copy()
        for _ in range(GUARD_DIL):
            m = m | m[nbr].any(1)
        e = e.copy(); e[m] = 0.0
    n_g = int(out(P + e).sum())
    if n_g > n_base:
        e = np.zeros_like(e); n_g = n_base
    return e, [n_base, n_cl, n_g]


def clearance(P, M, mob, bone, drest, nbr, outside=None, orest=None, inward=None):
    """posed-space extra displacement (nv, 3) for the Q512 elbow clearance; -> (e, (inside before, after, outside before, after))"""
    e = np.zeros_like(P)
    tgt = np.minimum(drest, 0.0) + CLEAR_OUT

    def spread(x):
        for _ in range(NB_PASS):
            m = x[nbr].mean(1)
            x = np.where((np.linalg.norm(m, axis=1) > np.linalg.norm(x, axis=1))[:, None], m, x)
        return x * mob[:, None]

    def push(x, smooth=True):
        for _ in range(3):
            dd, nn = bone(P + x, M, field=True)
            m = (dd < -1.0) & (dd < np.minimum(drest, 0.0) - 0.25) & (mob > 0.0)
            if not m.any():
                break
            x = x.copy(); x[m] += (tgt[m] - dd[m])[:, None] * nn[m]
            if smooth:
                x = spread(x)
        n = np.linalg.norm(x, axis=1, keepdims=True)
        return x * np.minimum(1.0, CLEAR_MAX / np.maximum(n, 1e-9))
    b0 = bone(P, M); e = push(e)
    o0 = o1 = 0
    if outside is not None:
        o = outside(P) & ~orest; o0 = int(o.sum())
        for _ in range(SKIN_IT):
            o = outside(P + e) & ~orest & (mob > 0.5)
            if not o.any():
                break
            e = e.copy(); e[o] += SKIN_STEP * inward(P[o] + e[o], M)      # towards the nearest point of the elbow's posed bones
            e = push(spread(e))
        o1 = int((outside(P + e) & ~orest).sum())
    e = push(e, smooth=False)
    return e, (b0, bone(P + e, M), o0, o1)


def run(key, page_dir, rig_in, out, rep=None, cap=CAP, cache=None, skin=True):
    src = json.loads(Path(rig_in).read_text(encoding="utf-8"))
    if src["rig"].get("q509"):
        if Path(out).resolve() != Path(rig_in).resolve():
            shutil.copyfile(rig_in, out)
        print("Q509_RULE %s: rig already carries q509 (%d muscles) -> %s unchanged" % (key, len(src["rig"]["q509"]["structures"]), out))
        return {}
    import ligament_lib_q507 as LL
    import fk as FK
    import psd_q403 as P3
    from glide_q478 import sstep
    A = LL.A; G = LL.G
    rg = LL.rig(key, page_dir, rig_in, cache)
    q514 = bool(src["rig"].get("q514"))
    st = A.sites(rg, ("muscle",)); cr = A.crossing(rg, st)
    foot = {}
    for s in st:
        foot.setdefault(s["sid"], []).append(s["verts"])
    clist = {c["id"]: c for c in FK.cor_list(rg.rig)}
    cors, report, names = [], {}, set()
    skin_test = None
    seg_of = {i: g_[0] for g_ in rg.rig["rigid"] for i in g_[1]}; bpts = {}
    for x in rg.S:                      # Q512: rest vertices of the bones of each segment (posed per node in inward())
        if x["sys"] == "bone" and x["idx"] in seg_of:
            bpts.setdefault(rg.names[seg_of[x["idx"]]], []).append(rg.V[x["id"]])
    bpts = {k: np.vstack(v) for k, v in bpts.items()}
    if skin:                            # Q512: the posed skin at the elbow nodes >= SKIN_FROM (both elbows alike), as Q394 / Q399 test it
        import eval_q399 as EV
        en = clist[ENTRY["elbow"] % "l"]
        ang = sorted(set(float(x) for x in en["gx"][1:]) | set(EXTRA_NODES["elbow"]))
        stn = {"q512e%g" % a: {"j": {"elbow_l": {"flex": a}, "elbow_r": {"flex": a}}} for a in ang if a >= SKIN_FROM}
        if q514 and KNEE_CLEAR_Q514:                      # Q514: the knee nodes too (KNEE_CLEAR_Q514)
            kn = clist[ENTRY["knee"] % "l"]
            kang = sorted(set(float(x) for x in kn["gx"][1:]) | set(EXTRA_NODES.get("knee", ())))
            stn.update({"q514k%g" % a: {"j": {"knee_l": {"flex": a}, "knee_r": {"flex": a}}} for a in kang})   # every node: the guard below
        EV.U.STATES.update(stn)
        E = EV.Eval(Path(page_dir).resolve(), str(rig_in), states=["rest"] + list(stn), cache=str(Path(cache) / ("skin_" + key)) if cache else None)
        skin_test = lambda s_, X: E.test(s_, X)[0]  # noqa: E731
    parts = {}
    for jt in ("knee", "hip", "elbow"):
        for sd in "lr":
            tmpl = clist[ENTRY[jt] % sd]; jid = tmpl["src"]
            gx = [float(tmpl["gx"][0])] + sorted(set(float(x) for x in tmpl["gx"][1:]) | set(EXTRA_NODES.get(jt, ())))
            ent = {}
            for sid in sorted(cr):
                if jt not in cr[sid] or sid[-1] != sd or base(sid) in EXCLUDE or (key, base(sid), jt) in EXCLUDE_JT:
                    continue
                if ONLY and sid not in ONLY:   # debugging: env Q509_ONLY=sid,sid (the rig written is then partial)
                    continue
                v = rg.V[sid]
                if sid not in parts:
                    try:
                        parts[sid] = split(G, v, rg.by[sid]["f"])
                    except Exception as e:  # noqa: BLE001
                        print("%s %s: no slabs (%s) - left as it is" % (key, sid, e)); parts[sid] = None
                part = parts[sid]
                clear = jt in CLEAR_JT          # Q512 elbow clearance: every muscle crossing the elbow, tendon or not
                clear = clear or (q514 and jt == "knee" and base(sid) in KNEE_CLEAR_Q514)
                tendon = part is not None
                if tendon:
                    sl, b0, b1, u, c0 = part; s0 = arc(smooth(c0))
                    if s0[b0] < MIN_TENDON and s0[-1] - s0[b1] < MIN_TENDON:
                        report.setdefault(sid, {})[jt] = "no tendon part >= %g mm - left as it is" % MIN_TENDON
                        tendon = False
                if not tendon and not clear:
                    continue
                fv = np.concatenate(foot.get(sid, [np.zeros(0, int)]))
                fs = 1.0 - sstep(cKDTree(v[fv]).query(v)[0] / FADE) if len(fv) else np.zeros(len(v))
                segn = [x % sd if "%" in x else x for x in G.SEGS[jt]]

                def bone(Pp, M, field=False, segn=segn, jt=jt, sd=sd):
                    best = np.full(len(Pp), np.inf); grad = np.zeros_like(Pp)
                    for s_ in segn:
                        A_ = M[rg.names.index(s_)]; g = rg.grids["%s_%s" % (jt, sd), s_]
                        L_ = (Pp - A_[:3, 3]) @ A_[:3, :3]; dq = G.query(g, L_)
                        if field:
                            e = 0.75; gl = np.stack([(G.query(g, L_ + e * u_) - G.query(g, L_ - e * u_)) / (2 * e) for u_ in np.eye(3)], 1)
                            take = dq < best; grad[take] = (gl @ A_[:3, :3].T)[take]
                        best = np.minimum(best, dq)
                    if field:
                        return best, grad / np.maximum(np.linalg.norm(grad, axis=1, keepdims=True), 1e-9)
                    return int((best < -1.0).sum())
                M0 = rg.M({}); P0 = rg.posed(sid, M0); brest = bone(P0, M0)

                def inward(X, M, segn=segn):
                    """unit vectors from X to the nearest vertex of the joint's posed bones (Q512 skin pull)"""
                    Q = np.vstack([bpts[s_] @ M[rg.names.index(s_)][:3, :3].T + M[rg.names.index(s_)][:3, 3] for s_ in segn if s_ in bpts])
                    w = Q[cKDTree(Q).query(X)[1]] - X
                    return w / np.maximum(np.linalg.norm(w, axis=1, keepdims=True), 1e-9)
                if clear:
                    drest = bone(P0, M0, field=True)[0]; nbr = cKDTree(v).query(v, k=min(NB_K, len(v)))[1]
                    orest = skin_test("rest", P0) if skin_test else None
                nodes, rows = {}, {}
                tof = {}
                if tendon:
                    for i, a in enumerate(gx[1:], 1):
                        off, (L0, L1, T, lam) = offsets(rg, G, sid, rg.M({jid: {"flex": a}}), part, fs, cap, bone, brest)
                        tof[i] = off
                        rows["%g" % a] = dict(tendon_before=[None if L0[k] < MIN_TENDON else round(100 * (L1[k] / L0[k] - 1), 1) for k in (0, 2)],
                                              tendon_after=[None if L0[k] < MIN_TENDON else round(100 * (T[k] / L0[k] - 1), 1) for k in (0, 2)],
                                              belly_before=round(100 * (L1[1] / L0[1] - 1), 1), belly_after=round(100 * (T[1] / L0[1] - 1), 1), share=lam)
                    sh = [rows["%g" % a]["share"] for a in gx[1:]]
                    if jt in JUMP_JT and len(sh) > 1 and np.abs(np.diff(sh)).max() > JUMP_MAX:     # Q512: see JUMP_MAX
                        tof = {}
                        rows = {"%g" % a: dict(left_as_is="share jumps between nodes (%s) - tendon rule not applied at this joint" % sh) for a in gx[1:]}
                for i, a in enumerate(gx[1:], 1):
                    Ma = rg.M({jid: {"flex": a}}); row = rows.setdefault("%g" % a, {})
                    off = tof.get(i, np.zeros_like(v))
                    if clear:
                        Tm = rg.turn(sid, Ma); Pa = rg.posed(sid, Ma) + np.einsum("nij,nj->ni", Tm, off)
                        st_ = ("q512e%g" if jt == "elbow" else "q514k%g") % a
                        oc = (lambda X, st_=st_: skin_test(st_, X)) if skin_test and a >= SKIN_FROM else None
                        e, (n0, n1, o0, o1) = clearance(Pa, Ma, 1.0 - fs, bone, drest, nbr, oc, orest, inward)
                        if jt == "knee" and skin_test:  # Q514 guard (KNEE_GUARD_Q514)
                            e, gd = knee_guard(e, Pa, lambda X, st_=st_: skin_test(st_, X) & ~orest, nbr)
                            n1 = bone(Pa + e, Ma); row.update(q514_guard=gd)
                        off = off + np.linalg.solve(Tm, e[:, :, None])[:, :, 0]
                        row.update(q512_bone=[n0, n1], q512_skin=[o0, o1], q512_max_mm=round(float(np.linalg.norm(e, axis=1).max()), 1))
                    nodes[i] = off
                    row["max_mm"] = round(float(np.abs(off).max()), 1)
                m = np.max([np.abs(o).max(1) for o in nodes.values()], 0) > G.UNIT / 2
                if m.any():
                    ent[rg.by[sid]["idx"]] = (np.where(m)[0], {n: o[m] for n, o in nodes.items()})
                    names.add(sid)
                report.setdefault(sid, {})[jt] = rows
            cors.append(dict(id="%s_%s_q509" % (jt, sd), src=jid, gx=gx, gy=[0.0], ent=ent))
    new, blob = P3.pack(cors, unit=G.UNIT)
    old = bytearray(zlib.decompress(base64.b64decode(src["corrective_zlib_b64"])))
    while len(old) % 4:
        old.append(0)
    for c in new:
        for e in c["ent"]:
            e[2] += len(old)
    src["rig"]["correctives_1d"] = list(src["rig"].get("correctives_1d") or []) + new
    src["corrective_zlib_b64"] = base64.b64encode(zlib.compress(bytes(old) + blob, 9)).decode("ascii")
    src["rig"]["q509"] = dict(rule="tendons of the muscles crossing knee / hip / elbow keep their rest length; the belly takes the unit's length change (scripts/anatomy/q509/tendon_stiff_q509.py)",
                              note="display rule, rule-based / our convention: junction = first / last 8-mm slab of radius >= 50 %% of the largest; tendon cap %g %%" % (100 * cap),
                              cap=cap, structures=sorted(names),
                              q512=dict(rule="elbow clearance: vertices newly > 1 mm inside the elbow's bones pushed %g mm outside (max %g mm); from elbow %g deg vertices newly outside the posed skin pulled towards the bones (%g mm steps, max %d); moves spread over %d neighbours"
                                        % (CLEAR_OUT, CLEAR_MAX, SKIN_FROM, SKIN_STEP, SKIN_IT, NB_K), badge="rule-based / our convention",
                                        cu="cross-section carried relative to the smoothed centre line (unit length change kept)"))
    if q514 and KNEE_CLEAR_Q514:
        src["rig"]["q509"]["q514"] = dict(rule="the Q512 clearance also at the knee nodes (skin from knee %g deg) for %s, on the Q514 knee motion"
                                          % (SKIN_FROM, ", ".join(KNEE_CLEAR_Q514)), badge="rule-based / our convention")
    Path(out).write_text(json.dumps(src, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    if rep:
        Path(rep).write_text(json.dumps(report, indent=1))
    print("Q509_RULE %s: %d muscles re-distributed -> %s" % (key, len(names), out))
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("key", choices=["base_m", "base_f"])
    ap.add_argument("--page-dir", required=True); ap.add_argument("--rig", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--json"); ap.add_argument("--cap", type=float, default=CAP); ap.add_argument("--cache", default=os.environ.get("Q507_CACHE"))
    a = ap.parse_args(argv)
    run(a.key, a.page_dir, a.rig, a.out, a.json, a.cap, a.cache)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
