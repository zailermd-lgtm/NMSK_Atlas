#!/usr/bin/env python3
"""Q578: muscles and fasciae that tore into sheets at the hip, in the trunk wall and in the forearm get smooth weights between their attachments.

    python3 scripts/anatomy/q578/smooth_rule_q578.py base_m|base_f --page-dir PAGE_SRC --rig IN.json --out OUT.json [--only name,name] [--late]

Cause: the share of a bone in a muscle's weights jumped from 0 to 1 over one or two edges, set by where a vertex lies (near the joint's plane)
and not by where it is along the muscle; a turn of 127 degrees then drew those edges out to 130 mm. Some origins even went with the wrong bone.
Rule (weights, no carriers): the attachments stay on their bones, and in between
  hip      one number per vertex, the femur's share (share_q578.field: strain r ds / l spread evenly), kept under the skin by limits on its
           difference from the skin's share (adductor magnus: also from that of the hamstrings behind it); what still comes out there is put back by offsets (TUCK); the fascia lata follows the muscles under it and the skin over it where their shares are calm
  trunk    one number, the place along the spine (pelvis, L5 .. C1, head) in degrees of bend, not in vertebrae (TURN), given back as the two neighbouring vertebrae; the layers under the
           external oblique take its place, so that they stay under it
  forearm  two numbers: the share that bends with the elbow and the share that turns with the radius
Hip offsets (elbow / forearm offsets) of a changed structure were made for its old weights and are dropped. The Q509 cap on
tendon strain no longer holds for gluteus maximus / minimus, piriformis, gemellus inferior and anconeus: with stiff tendons the bellies tear again.
Hamstrings, gracilis, sartorius and the vasti are not touched (--late adds gracilis, sartorius and semitendinosus). A rig that carries the rule is copied unchanged. All limits are rule-based / our convention: a display shape."""
from __future__ import annotations

import argparse
import base64
import json
import sys
import zlib
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
for _p in ("q578", "q562", "q509", "q503", "q478", "q384", "q241"):
    sys.path.insert(0, str(HERE.parent / _p))
import anchor_lib_q503 as A  # noqa: E402
import anchor_rule_q503 as Q  # noqa: E402
import girdle_rule_q562 as R  # noqa: E402
import cover_q578 as CV  # noqa: E402
import share_q578 as SH  # noqa: E402
import tear_lib_q562 as T  # noqa: E402

FEM, PEL = ["femur_%s"], ["hip_bone_%s"]
# muscle -> (distal bones, proximal bones, distal contact counts as attachment from this share of the length on)
HIP = {
    "gluteus_maximus": (FEM, PEL + ["sacrum", "coccyx"], .7), "gluteus_medius": (FEM, PEL, .7), "gluteus_minimus": (FEM, PEL, .7),
    "tensor_fasciae_latae": (None, PEL, .93), "piriformis": (FEM, ["sacrum"] + PEL, .7), "gemellus_superior": (FEM, PEL, .7),
    "gemellus_inferior": (FEM, PEL, .7), "obturator_internus": (FEM, PEL, .7), "obturator_externus": (FEM, PEL, .7),
    "quadratus_femoris": (FEM, PEL, .75), "pectineus": (FEM, PEL, .5), "adductor_longus": (FEM, PEL, .5), "adductor_brevis": (FEM, PEL, .4),
    "adductor_magnus": (FEM, PEL, .4), "zan_adductor_minimus": (FEM, PEL, .5), "zan_iliacus_muscle": (FEM, PEL, .7),
}
SHEETS = ("zan_fascia_lata", "fascia_lata")
LIMB = ("rectus_femoris",)                                   # crosses the knee too: only its split between pelvis and limb is changed
LATE = ("gracilis", "sartorius", "semitendinosus")             # the same for these with --late (off: another rule works on them)
LIMB_MM = 190.0                                              # mm from the hip's centre beyond which they go wholly with the limb
SHARP = ("semitendinosus", "semimembranosus", "biceps_femoris")   # their own share still jumps: a sheet does not follow them
SHEET, CALM, KNN, LAG, ROOM = 3000.0, 0.8, 8, 5.0, 2.0       # pull of a sheet towards what it lies on; steepness (r ds / l) where the pull lets go; neighbours; limits: times the depth under the skin, least depth mm
BENDING, ROUND_ARM, LAG_ARM = ((0, 150.0),), 10.0, 1.0      # the same at the elbow (found by trial: wider limits let flexor carpi ulnaris and the triceps out through the skin at elbow 140)
ROUND = 200.0                                                # mm: radius of the thigh; a slide t along the skin comes out of the round by t^2 / (2 ROUND), which may use up the depth
MIX = 0.6                                                    # a sheet's wanted share: this much of the muscles and bones under it, the rest of the skin over it
TUCK = {"zan_fascia_lata": (30.0, 3.0), "fascia_lata": (30.0, 3.0), "adductor_magnus": (30.0, 9.0), "adductor_longus": (10.0, 3.0), "pectineus": (10.0, 3.0)}   # what still came out through the skin: largest offset
                                                             # (in the groin fold a larger one tears), depth under the skin it is put back to (less where it lay nearer at rest), mm
GX, GY, ROUNDS = (45.0, 90.0, 112.0, 132.0), (39.0,), 6      # nodes of those offsets; passes
FRONT, BEHIND = ("adductor_magnus",), ("semitendinosus", "semimembranosus", "biceps_femoris", "gluteus_maximus")   # must stay in front of these, as at rest
BEHIND_MM, LAG_BEHIND, GAP_BEHIND = 30.0, 3.0, 3.0           # counts where one of them is this near; as LAG; depth in front of their outer surface it is put back to, mm
SWING = ((0, 127.0), (0, -23.0), (1, 40.0), (1, -29.0))      # hip flexion, extension, abduction, adduction from the rest pose, degrees
ARM = ("hand", "digit", "arm", "wrist", "palm", "nail", "perionyx", "elbow", "cubital", "bicipital", "foveola")
HIP_TEST = ({"flex": 132}, {"flex": 90, "abd": 39}, {"abd": 39}, {"rot": -40})
# trunk wall: one number per vertex, its place along the spine (pelvis 0, L5 1 .. C1, head), smoothed between the bones it touches
WALL = ("external_oblique", "internal_oblique", "transversus_abdominis", "rectus_abdominis", "iliocostalis", "transversalis_fascia", "zan_posterior_layer_of_thoracolumbar_fascia", "posterior_layer_tlf", "linea_alba")
TRUNK_TEST = ({"lumbar": [60, 0, 0]}, {"lumbar": [-25, 0, 0]}, {"lumbar": [0, 25, 0]}, {"lumbar": [0, -25, 0]}, {"thoracic": [30, 0, 0]}, {"thoracic": [0, 0, 35]}, {"lumbar": [45, 20, 5], "thoracic": [20, 10, 20]})
SHEATH = 25.0                                                # mm: this near to the external oblique they bend with it
PUBIS = 8.0                                                  # mm: a wall muscle this near to the pelvis is attached to it (the aponeuroses end some mm off the bone); pyramidalis, one rigid piece with the pelvis in the rig, counts as pelvis
UNDER = ("internal_oblique", "transversus_abdominis", "rectus_abdominis", "transversalis_fascia", "linea_alba")
TURN = {"lumbar": 12.0, "thoracic": 3.0, "cervical": 8.0}     # degrees one level turns at the end of its range: the place along the spine is counted in these, so that the bend is spread over the whole front
WALL_PULL = 30.0                                             # pull of a wall muscle towards its old place
# forearm: (share that bends with the elbow, share that turns with the radius)
FORE = ("extensor_digitorum", "extensor_digiti_minimi", "flexor_carpi_ulnaris", "flexor_carpi_radialis", "abductor_pollicis_longus", "extensor_indicis", "pronator_quadratus", "anconeus", "zan_lateral_head_of_triceps_brachii", "zan_antebrachial_fascia", "antebrachial_fascia")
FORE_TEST = (("elbow_", {"flex": 150}), ("forearm_", {"sup": -84}), ("forearm_", {"sup": 0}), ("elbow_", {"flex": 90}))
TRI_FREE = 70.0                                              # mm above the elbow over which the lateral head of triceps glides on the humerus
BEND = 130.0                                                 # mm from the elbow beyond which a forearm structure goes wholly with the forearm
DROP = {"share": ("hip",), "sheet": ("hip",), "limb": ("hip",), "place": ("-",), "elbow + twist": ("elbow", "forearm")}   # offsets made for the old weights: dropped for the joints whose shares change
KEEP = 300.0                                                 # mm2: a structure that tears less than this in the test poses is left as it is
ERRS = (0.08, 0.04, 0.02, 0.01)


def pull(m, r, want, k):
    """pull towards the wanted share: k where that is calm around a vertex, next to nothing where it is steep"""
    e = m.e; g = 0.5 * (r[e[:, 0]] + r[e[:, 1]]) * np.abs(want[e[:, 0]] - want[e[:, 1]]) / m.l; q = np.zeros(m.n); np.maximum.at(q, e[:, 0], g); np.maximum.at(q, e[:, 1], g)
    for _ in range(3):
        z = q.copy(); np.maximum.at(z, e[:, 0], 0.8 * q[e[:, 1]]); np.maximum.at(z, e[:, 1], 0.8 * q[e[:, 0]]); q = z
    return k / (1 + (q / CALM) ** 6)


def calm(m, y, n=20):
    """y averaged over the mesh neighbours, n passes"""
    a = np.r_[m.e[:, 0], m.e[:, 1]]; b = np.r_[m.e[:, 1], m.e[:, 0]]; c = np.maximum(np.bincount(a, minlength=m.n), 1)
    for _ in range(n):
        y = 0.5 * y + 0.5 * np.bincount(a, y[b], m.n) / c
    return y


class View:
    """what anchor_lib_q503.sites needs of a page"""
    def __init__(self, pg):
        self.key, self.S, self.by, self.rig, self.names, self.W = pg.key, pg.S, pg.by, pg.rig, pg.names, pg.W
        self.V = {x["id"]: pg.V[x["idx"]] for x in pg.S}


class Rule:
    def __init__(self, key, page_dir, rig, log=print):
        self.pg = T.Page(key, page_dir, rig); self.n = len(self.pg.rig["segs"]); self.sites = A.sites(View(self.pg)); self.enc, self.rep, self.src, self.cor, self.held, self.log = {}, {}, {}, {}, {}, log

    def seg(self, n):
        return self.pg.names.index(n)

    def torn(self, i, sg, w, Ms):
        return [self.pg.tear(i, self.pg.blend(self.pg.V[i], sg, w, M))["area"] for M in Ms]

    def put(self, sid, W, exact, Ms, rule):
        """encode with as few control vertices as keep the torn area of the exact field"""
        i = self.pg.by[sid]["idx"]; v = self.pg.V[i]; top, q = Q.quant3(W); want = self.torn(i, top, q / 255.0, Ms)
        o = self.pg.W[i]; old = [self.pg.tear(i, self.pg.posed(i, M))["area"] for M in Ms]
        for err in ERRS:
            e = R.encode(v, W, exact, err); got = self.torn(i, e[4], e[5], Ms)
            if all(g <= max(300.0, 1.1 * a + 100) for g, a in zip(got, want)):
                break
        self.enc[i] = e; self.src[i] = DROP[rule]; self.rep[sid] = dict(rule=rule, before=[round(x) for x in old], after=[round(x) for x in got], controls=e[3])
        self.log("  %-36s %-8s torn %s -> %s (exact %s) err %.2f controls %d/%d" % (sid, rule, [round(x) for x in old], [round(x) for x in got], [round(x) for x in want], err, e[3], len(v)))

    def now(self, i):
        """current (new where it has one) dense weights"""
        if i in self.enc:
            return R.dense((0, self.enc[i][4], self.enc[i][5]), self.n)
        o = self.pg.W[i]
        return R.dense(o, self.n) if o[0] == "skin" else np.eye(self.n)[np.full(len(self.pg.V[i]), o[1])]

    def cover(self, s, v, limb, joint="hip_"):
        """share of the skin over each vertex, and the limits of a vertex' own share that keep it under that skin: a difference ds carries it
        angle x ds x (axis x radius) away from the skin it lies under; the part of that along the skin's normal may use up its depth, no more"""
        pg = self.pg; J = pg.J[joint + s]; c = np.array(J["c"]); P, N, H = [], [], []; hip = joint == "hip_"; swing, rnd, lag = (SWING, ROUND, LAG) if hip else (BENDING, ROUND_ARM, LAG_ARM); tv = cKDTree(v); o = "_" + ("l" if s == "r" else "r")
        for x in pg.S:
            if x["sys"] == "skin" and not x["id"].endswith(o) and not (hip and any(w in x["id"] for w in ARM)):
                u = pg.V[x["idx"]]; q = (u[:, 1] < 260) & (u[:, 1] > -520) if hip else tv.query(u, distance_upper_bound=60.0)[0] < 60.0
                if q.any():
                    P.append(u[q]); N.append(SH.G.vnormals(u, pg.F[x["idx"]])[q]); H.append(self.now(x["idx"])[q][:, limb].sum(1))
        P, N, H = np.vstack(P), np.vstack(N), np.concatenate(H); d, k = cKDTree(P).query(v, k=KNN); w = 1 / np.maximum(d, 1.0) ** 2; w /= w.sum(1, keepdims=True)
        n = P[k[:, 0]] - v; n = n / np.maximum(d[:, :1], 1e-6) + 0.02 * N[k[:, 0]]; n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        ws = (w * H[k]).sum(1); lo, hi = np.zeros(len(v)), np.ones(len(v)); room = np.maximum(d[:, 0], ROOM)
        for dof, ang in swing:
            g = np.radians(ang) * np.cross(np.asarray(J["dof"][dof]["a"], float), v - c); side = np.sqrt(2 * rnd * room) / np.maximum(np.linalg.norm(g, axis=1), 1e-6); hi, lo = np.minimum(hi, ws + side), np.maximum(lo, ws - side); g = (g * n).sum(1); lim = lag * room / np.maximum(np.abs(g), 1e-6)
            hi = np.where(g > 0, np.minimum(hi, ws + lim), hi); lo = np.where(g < 0, np.maximum(lo, ws - lim), lo)
        return ws, lo, hi

    def behind(self, s, v, limb, lo, hi):
        """the same for a muscle that lies in front of the hamstrings and gluteus maximus (BEHIND): where one of them is between it and the skin, it stays in front of it"""
        pg = self.pg; J = pg.J["hip_" + s]; c = np.array(J["c"]); ids = [pg.by[b + "_" + s]["idx"] for b in BEHIND]; P = np.vstack([pg.V[i] for i in ids]); H = np.concatenate([self.now(i)[:, limb].sum(1) for i in ids]); d, k = cKDTree(P).query(v, k=KNN)
        K = np.vstack([pg.V[x["idx"]] for x in pg.S if x["sys"] == "skin" and x["id"].endswith("_" + s) and not any(w in x["id"] for w in ARM)]); out = K[cKDTree(K).query(v)[1]] - v; n = P[k[:, 0]] - v
        q = (d[:, 0] < BEHIND_MM) & ((n * out).sum(1) > 0.3 * d[:, 0] * np.linalg.norm(out, axis=1)) & (v[:, 2] < c[2]); w = 1 / np.maximum(d, 1.0) ** 2; ws = (w * H[k]).sum(1) / w.sum(1); u = n / np.maximum(d[:, :1], 1e-6)
        for dof, ang in SWING:
            g = (np.radians(ang) * np.cross(np.asarray(J["dof"][dof]["a"], float), v - c) * u).sum(1); lim = LAG_BEHIND * np.maximum(d[:, 0], ROOM) / np.maximum(np.abs(g), 1e-6)
            hi = np.where(q & (g > 0), np.minimum(hi, ws + lim), hi); lo = np.where(q & (g < 0), np.maximum(lo, ws - lim), lo)
        return np.minimum(lo, 1.0), np.maximum(hi, np.minimum(lo, 1.0))

    def hip(self, s, only=None, late=()):
        pg = self.pg; J = pg.J["hip_" + s]; fem, pel = self.seg("fem_" + s), self.seg("pelvis"); Ms = [pg.fk({"hip_" + s: p}) for p in HIP_TEST]
        limb = [self.seg(x + s) for x in ("fem_", "pat_", "tib_")]
        for b in LIMB + tuple(late):
            sid = b + "_" + s
            if sid not in pg.by or (only and b not in only):
                continue
            m = SH.Mesh(pg, sid); _, fp = SH.feet(pg, m, [], PEL, 0, [(x["verts"], False) for x in self.sites if x["sid"] == sid and x["seg"] == pel]); W0 = self.now(m.i)[m.first]
            fd = np.setdiff1d(np.where((np.linalg.norm(m.v - J["c"], axis=1) > LIMB_MM) & (W0[:, limb].sum(1) > 0.98))[0], fp); held = np.r_[fd, fp]; _, lo, hi = self.cover(s, m.v, limb)
            x = SH.field(m, SH.radius(m.v, J["c"], J["dof"][0]["a"]), held, np.r_[np.ones(len(fd)), np.zeros(len(fp))], lo=lo, hi=hi); W = x[:, None] * R.only(W0, limb, m.v, fem); W[:, pel] += 1 - x
            ex = np.zeros(m.n, bool); ex[held] = True; self.put(sid, W[m.inv], ex[m.inv], Ms, "limb")
        for b, (dist, prox, end) in HIP.items():
            sid = b + "_" + s
            if sid not in pg.by or (only and b not in only):
                continue
            m = SH.Mesh(pg, sid); fd, fp = SH.feet(pg, m, dist or [], prox, end, [(x["verts"], x["seg"] == fem) for x in self.sites if x["sid"] == sid])
            if dist is None:                                                  # ends in the iliotibial tract: its far end goes with the femur
                g = m.geo(fp); fd = np.where(g >= end * g.max())[0]
            held = np.r_[fd, fp]; r = SH.radius(m.v, J["c"], J["dof"][0]["a"]); _, lo, hi = self.cover(s, m.v, limb)
            if b in FRONT:
                lo, hi = self.behind(s, m.v, limb, lo, hi)
            x = SH.field(m, r, held, np.r_[np.ones(len(fd)), np.zeros(len(fp))], lo=lo, hi=hi)
            W = np.zeros((m.n, self.n)); W[:, pel] = 1 - x; W[:, fem] = x; ex = np.zeros(m.n, bool); ex[held] = True
            self.held[sid] = held; self.put(sid, W[m.inv], ex[m.inv], Ms, "share")
        for b in SHEETS:
            sid = b + "_" + s
            if sid not in pg.by or (only and b not in only):
                continue
            m = SH.Mesh(pg, sid); i = m.i; P, H = [], []
            for x in pg.S:
                if x["sys"] in ("muscle", "bone") and not x["id"].endswith("_" + ("l" if s == "r" else "r")) and not x["id"].startswith(tuple(k for k in SHARP if k not in late)):
                    v = pg.V[x["idx"]]; q = (v[:, 1] < 260) & (v[:, 1] > -520)
                    if q.any():
                        P.append(v[q]); H.append(self.now(x["idx"])[q][:, limb].sum(1))
            P, H = np.vstack(P), np.concatenate(H); d, k = cKDTree(P).query(m.v, k=KNN); w = 1 / np.maximum(d, 1.0) ** 2; want = (w * H[k]).sum(1) / w.sum(1)
            r = SH.radius(m.v, J["c"], J["dof"][0]["a"]); ws, lo, hi = self.cover(s, m.v, limb); want = np.clip(MIX * want + (1 - MIX) * ws, lo, hi)
            t = SH.touch(pg, m.v, PEL + ["sacrum"], s); held = np.where((t < SH.FOOT) & (want < 0.25))[0]
            want[held] = 0; x = SH.field(m, r, held, np.zeros(len(held)), soft=pull(m, r, want, SHEET), want=want)
            D = R.only(R.dense(pg.W[i], self.n)[m.first], limb, m.v, fem); W = x[:, None] * D; W[:, pel] += 1 - x; ex = np.zeros(m.n, bool); ex[held] = True
            self.held[sid] = held; self.put(sid, W[m.inv], ex[m.inv], Ms, "sheet")

    def posed(self, i, M):
        """structure i with its new weights (no corrective of this rule yet)"""
        pg = self.pg
        return pg.blend(pg.V[i], self.enc[i][4], self.enc[i][5], M) if i in self.enc else pg.posed(i, M)

    def tuck(self, s):
        """offsets at the hip's nodes for the structures TUCK: where one comes out through the skin (FRONT: or through a muscle it lies in front of) it goes back under it, smoothly"""
        pg = self.pg; J = pg.J["hip_" + s]; gx = [J["dof"][0]["q0"]] + list(GX); gy = [J["dof"][1]["q0"]] + list(GY); end = "_" + s; o = "_l" if s == "r" else "_r"
        inside = np.vstack([pg.V[pg.by[x]["idx"]] for x in ("femur" + end, "hip_bone" + end, "sacrum")])
        skin = CV.Cover(pg, [x["id"] for x in pg.S if x["sys"] == "skin" and not x["id"].endswith(o) and not any(w in x["id"] for w in ARM) and -560 < pg.V[x["idx"]][:, 1].mean() < 300], inside); C = [skin, CV.Cover(pg, [b + end for b in BEHIND if b + end in pg.by], inside)]; S0 = [c.surface(lambda i: pg.V[i]) for c in C]
        L = {b + end: SH.Mesh(pg, b + end) for b in TUCK if b + end in self.held}; on_ = {k: (0, 1) if k[:-2] in FRONT else (0,) for k in L}; U = {k: [[x[m.first] for x in CV.under(C[c], S0[c], pg.V[m.i])] for c in on_[k]] for k, m in L.items()}; PU = {k: CV.Push(m, self.held[k]) for k, m in L.items()}; D = {k: {} for k in L}
        for iy, a in enumerate(gy):
            for ix, f in enumerate(gx):
                if ix == iy == 0:
                    continue
                M = pg.fk({"hip_" + s: {"flex": f, "abd": a}}); SS = [c.surface(lambda i: self.posed(i, M)) for c in C]
                for sid, m in L.items():
                    e = self.enc[m.i]; p = pg.blend(pg.V[m.i], e[4], e[5], M); q0 = p[m.first]; cap, gap = TUCK[sid[:-2]]; lim = [np.clip(h0, -g, -0.5) for (h0, _), g in zip(U[sid], (gap, GAP_BEHIND))]; d = np.zeros_like(q0); act = [np.zeros(m.n, bool) for _ in lim]; best = None
                    for k in range(ROUNDS + 1):
                        out, new, Q, N, A = 0.0, False, [], [], []
                        for c in on_[sid]:
                            h, on, j = C[c].height(SS[c], q0 + d, m.v); w = U[sid][c][1] & on; more = w & (h > lim[c] + 0.5); out += float(np.maximum(h - lim[c], 0)[w].sum()); new |= more.any(); act[c] |= more
                            q = np.where(act[c] & on)[0]; n = SS[c][2][j[q]]; Q.append(q); N.append(n); A.append(np.clip((d[q] * n).sum(1) + np.minimum(lim[c][q] - h[q], 0), -cap, 0))
                        if best is None or out < best[0]:
                            best = (out, d)
                        if not new or k == ROUNDS:
                            break
                        d = PU[sid].solve(np.concatenate(Q), np.vstack(N), np.concatenate(A)); d = d * np.minimum(1, cap / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9))
                    d = best[1]
                    if np.abs(d).max() > 0.2:
                        z = d[m.inv]; x = R.rest_offset(pg.blend, e[4], e[5], M, pg.V[m.i], p + z); x[np.linalg.norm(z, axis=1) < 0.2] = 0; D[sid][iy * len(gx) + ix] = x; self.rep[sid]["tuck_mm"] = max(self.rep[sid].get("tuck_mm", 0), round(float(np.linalg.norm(z, axis=1).max()), 1))
        self.cor[s] = dict(id="hip_%s_q578" % s, src="hip_" + s, gx=[float(x) for x in gx], gy=[float(x) for x in gy], unit=0.1, D={k: x for k, x in D.items() if x})

    def tears(self, sid, Ms):
        i = self.pg.by[sid]["idx"]; return max(self.pg.tear(i, self.pg.posed(i, M))["area"] for M in Ms) > KEEP

    def trunk(self, only=None):
        pg = self.pg; nh = self.seg("head") + 1; Ms = [pg.fk({"regions": p}) for p in TRUNK_TEST]; lv = pg.rig["regions"][0]["levels"]; top = np.array(lv[-1]["c"]); low = np.array(lv[0]["c"])
        at = np.zeros(nh)                                                                # turn up to each segment
        for g in pg.rig["regions"]:
            for q in g["levels"]:
                at[q["seg"]] = TURN[g["id"]]
        at = np.cumsum(at); sc = at[-1] / SWING[0][1]; at /= at[-1]; ax = (top - low) / np.linalg.norm(top - low)
        B = [(pg.V[x["idx"]], self.now(x["idx"])) for x in pg.S if (x["sys"] == "bone" or x["id"].startswith("pyramidalis")) and -60 < pg.V[x["idx"]][:, 1].mean() < 560]; B = [(v, W) for v, W in B if W[:, :nh].sum() > 0.99 * len(v)]
        bt, bp = cKDTree(np.vstack([v for v, _ in B])), np.concatenate([W[:, :nh] @ at for _, W in B])
        for b in WALL:
            for sid in (b, b + "_l", b + "_r"):
                if sid not in pg.by or (only and b not in only) or not (b in UNDER or self.tears(sid, Ms)):
                    continue
                m = SH.Mesh(pg, sid); W0 = self.now(m.i)[m.first]; n = W0[:, :nh].sum(1); other = n < 0.98; want = W0[:, :nh] @ at / np.maximum(n, 1e-9)
                d, k = bt.query(m.v); foot = d < np.where(bp[k] < 0.001, PUBIS, SH.FOOT); under = np.zeros(m.n, bool)
                eo = [pg.by[x]["idx"] for x in ("external_oblique_l", "external_oblique_r") if x in pg.by]
                if b in UNDER and eo:                                       # layers of one wall bend together, rectus with its sheath (Q562)
                    u, j = cKDTree(np.vstack([pg.V[i] for i in eo])).query(m.v, k=KNN); y = (np.vstack([self.now(i) for i in eo])[:, :nh] @ at)[j]; w = 1 / np.maximum(u, 1.0) ** 2; y = (w * y).sum(1) / w.sum(1)
                    under = u[:, 0] < SHEATH; want = np.where(under, calm(m, y), want); foot &= ~under | (b != "rectus_abdominis") | (bp[k] < 0.001); under &= ~foot
                want = np.where(foot & ~other, bp[k], want); held = np.where(foot | other)[0]
                u = m.v - low; r = np.maximum(np.linalg.norm(u - np.outer(u @ ax, ax), axis=1), 30.0) * sc
                x = SH.field(m, r, held, want[held], soft=np.where(under, SHEET, pull(m, r, want, WALL_PULL)), want=want); x = np.interp(x, at, np.arange(nh)); lo = np.minimum(np.floor(x).astype(int), nh - 2); W = np.zeros((m.n, self.n)); q = np.arange(m.n)
                W[q, lo] = 1 - (x - lo); W[q, lo + 1] += x - lo; W[other] = W0[other]; ex = np.zeros(m.n, bool); ex[held] = True; self.put(sid, W[m.inv], ex[m.inv], Ms, "place")

    def fore(self, s, only=None):
        pg = self.pg; hum, uln, rad = (self.seg(x + s) for x in ("hum_", "uln_", "rad_")); Ms = [pg.fk({j + s: p}) for j, p in FORE_TEST]; E, F = pg.J["elbow_" + s], pg.J["forearm_" + s]
        far = [j for j, x in enumerate(pg.names) if x.startswith(("hand_", "th_", "f2_", "f3_", "f4_", "f5_")) and x.endswith("_" + s)]; arm = [hum, uln, rad] + far
        for b in FORE:
            sid = b + "_" + s
            if sid not in pg.by or (only and b not in only) or not self.tears(sid, Ms):
                continue
            m = SH.Mesh(pg, sid); W0 = self.now(m.i)[m.first]; hand = W0[:, far].sum(1); keep = (hand > 0.5) | (W0[:, arm].sum(1) < 0.98); a0 = 1 - W0[:, hum] - (1 - W0[:, arm].sum(1)); b0 = hand + W0[:, rad]
            val = {}                                                          # held vertices: (elbow share, radius share)
            for x in self.sites:
                if x["sid"] == sid and x["seg"] in (hum, uln, rad):
                    val.update({int(q): (float(x["seg"] != hum), float(x["seg"] == rad)) for q in np.unique(m.inv[x["verts"]])})
            val.update({int(q): (a0[q], b0[q]) for q in np.where(keep)[0]})
            if b == "zan_lateral_head_of_triceps_brachii":                    # its origin is the whole back of the humerus
                val.update({int(q): (0.0, 0.0) for q in np.where((SH.touch(pg, m.v, ["humerus_%s"], s) < SH.FOOT) & (W0[:, hum] > 0.98) & (np.linalg.norm(m.v - E["c"], axis=1) > TRI_FREE))[0]})
            held = np.array(sorted(val)); A_ = np.array([val[q] for q in held]); re = SH.radius(m.v, E["c"], E["dof"][0]["a"])
            u = m.v - np.array(F["c"]); ax = np.array(F["dof"][0]["a"], float); ax /= np.linalg.norm(ax); rt = np.maximum(np.linalg.norm(u - np.outer(u @ ax, ax), axis=1), 8.0)
            far_ = np.setdiff1d(np.where((np.linalg.norm(m.v - E["c"], axis=1) > BEND) & (a0 > 0.98))[0], held)      # the bend stays near the elbow
            _, lo, hi = self.cover(s, m.v, [uln, rad] + far, "elbow_")
            a = SH.field(m, re, np.r_[held, far_], np.r_[A_[:, 0], np.ones(len(far_))], lo=lo, hi=hi); t = np.minimum(SH.field(m, rt, held, A_[:, 1]), a); t = np.maximum(t, hand); a = np.maximum(a, t)
            W = np.zeros((m.n, self.n)); W[:, hum], W[:, uln], W[:, rad] = 1 - a, a - t, t - hand; W[:, far] = W0[:, far]; W[keep] = W0[keep]; ex = np.zeros(m.n, bool); ex[held] = True; self.put(sid, W[m.inv], ex[m.inv], Ms, "elbow + twist")


NOTE = "weights between true attachments; display rule, our convention, not a simulation"


def write(src, rule, out):
    rig = src["rig"]; R.put_weights(src, rig, rule.pg.blob, rule.enc)
    cblob = zlib.decompress(base64.b64decode(src["corrective_zlib_b64"])); buf = bytearray(); dropped = 0
    for c in (rig.get("correctives") or []) + (rig.get("correctives_1d") or []):
        ents = []
        for si, nv, o, nn, nc in c["ent"]:
            if si in rule.enc and c["src"].startswith(rule.src[si]):
                dropped += 1; continue
            buf += b"\0" * (-len(buf) % 4); ents.append([si, nv, len(buf), nn, nc]); buf += cblob[o:o + Q.cor_chunk_len(nv, o, nn, nc)]
        c["ent"] = ents
    for c in rule.cor.values():
        ents = []
        for sid, D in c.pop("D").items():
            nd = sorted(D); vi = np.where(np.max([np.abs(D[n]).max(1) for n in nd], 0) > 0)[0]; buf += b"\0" * (-len(buf) % 4); o = len(buf)
            buf += Q.cor_chunk(vi, nd, np.stack([D[n][vi] for n in nd]), c["unit"], o); ents.append([rule.pg.by[sid]["idx"], len(vi), o, len(nd), len(vi)])
        rig["correctives"].append(dict(c, ent=ents))
    src["corrective_zlib_b64"] = base64.b64encode(zlib.compress(bytes(buf), 9)).decode("ascii")
    rig["q578"] = dict(rule="share", note=NOTE, structures=sorted(rule.rep), indices=sorted(rule.enc), dropped=dropped, torn_mm2=max(max(x["after"]) for x in rule.rep.values()))
    Path(out).write_text(json.dumps(src, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    return dropped


def kb(s):
    return len(s) * 0.75 / 1024


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("key"); ap.add_argument("--page-dir", required=True); ap.add_argument("--rig", required=True); ap.add_argument("--out", required=True); ap.add_argument("--only")
    ap.add_argument("--late", action="store_true", help="also gracilis, sartorius and semitendinosus (hip part of their weights only)")
    a = ap.parse_args(argv); txt = Path(a.rig).read_text(encoding="utf-8"); src = json.loads(txt)
    if "q578" in src["rig"]:
        if Path(a.out).resolve() != Path(a.rig).resolve():
            Path(a.out).write_text(txt, encoding="utf-8")
        print("SMOOTH_RULE_Q578_OK %s: the rig carries the rule already, copied unchanged" % a.key); return 0
    r = Rule(a.key, a.page_dir, a.rig, lambda *x: print(*x, flush=True)); only = a.only and a.only.split(","); w0, c0 = kb(src["weights_zlib_b64"]), kb(src["corrective_zlib_b64"])
    for s in "lr":
        r.hip(s, only, LATE if a.late else ()); r.tuck(s); r.fore(s, only)
    r.trunk(only); d = write(src, r, a.out)
    print("SMOOTH_RULE_Q578_OK %s: %d structures; weights %.0f -> %.0f KB, correctives %.0f -> %.0f KB, %d offset entries dropped" % (a.key, len(r.rep), w0, kb(src["weights_zlib_b64"]), c0, kb(src["corrective_zlib_b64"]), d))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
