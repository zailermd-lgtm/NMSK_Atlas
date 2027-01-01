#!/usr/bin/env python3
"""Q562: page geometry + rig posed as the viewer does (pose_replica_q384), and the tear measure: edge stretch of every skinned mesh.

A triangle counts as TORN when one of its edges is both longer than STRETCH x its rest length and at least GROW mm longer than at rest
(a short edge may triple without being seen; a long flat sheet may not). tear(mesh, pose) = the torn triangles' posed area (mm2);
also reported: the 99.9th percentile and the maximum of the edge stretch ratio, and the longest grown edge (mm).
STRETCH / GROW are rule-based / our convention."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
for _p in ("q384", "q241"):
    sys.path.insert(0, str(HERE.parent / _p))
import pose_replica_q384 as PR  # noqa: E402

STRETCH, GROW = 2.5, 12.0
LIMB = ("shoulder", "elbow", "hip", "knee", "ankle", "wrist")


class Page:
    def __init__(self, key, page_dir, rig_path, rig_blob=None):
        os.environ["Q241_SRC_" + key] = str(Path(page_dir).resolve())
        import model as MD
        self.key = key
        self.S = MD.Model(key).S
        self.by = {x["id"]: x for x in self.S}
        self.V = [np.asarray(x["v"], float) for x in self.S]
        self.F = [np.asarray(x["f"], int).reshape(-1, 3) for x in self.S]
        self.E = {}
        self.load(rig_path)

    def load(self, rig_path):
        self.rig, self.blob = PR.load_rig(rig_path)
        if self.rig["nv"] != [len(v) for v in self.V]:
            raise SystemExit("%s: the page geometry differs from the rig's" % self.key)
        self.W = PR.decode_all(self.rig, self.blob, self.S)
        self.names = [s[0] for s in self.rig["segs"]]
        self.blend = PR.blend_of(self.rig)
        self.J = {j["id"]: j for j in self.rig["joints"]}

    def edges(self, i):
        if i not in self.E:
            f = self.F[i]
            e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1)
            u, inv = np.unique(e, axis=0, return_inverse=True)
            self.E[i] = (u, inv.ravel().reshape(3, -1).T, np.linalg.norm(self.V[i][u[:, 0]] - self.V[i][u[:, 1]], axis=1))
        return self.E[i]

    def fk(self, pose):
        """pose {joint: {dof: value}}; {'regions': {region: [values]}} is taken through the q241 kinematics"""
        pose = dict(pose); reg = pose.pop("regions", None)
        if not reg:
            return PR.fk(self.rig, pose)
        import fk as FK
        rig = dict(self.rig); rig["segments"] = [dict(name=s[0], par=s[1]) for s in self.rig["segs"]]
        P = FK.default_pose(rig)
        for r, v in reg.items():
            P["regions"][r] = list(v)
        for j, d in pose.items():
            P["joints"][j] = [d.get(x["k"], x["q0"]) for x in self.J[j]["dof"]]
        M = FK.fk(rig, P)
        return PR.with_cor(self.rig, M, lambda j: P["joints"][j["id"]])

    def posed(self, i, M):
        o = self.W[i]; v = self.V[i]
        if o[0] == "rigid":
            return v @ M[o[1]][:3, :3].T + M[o[1]][:3, 3]
        return self.blend(PR.cor_apply(M, i, v), o[1], o[2], M)

    def tear(self, i, p):
        """-> dict(area, n, grow, rmax, r999) of posed vertices p of structure i"""
        u, fe, l0 = self.edges(i)
        if not len(u):
            return dict(area=0.0, n=0, grow=0.0, rmax=1.0, r999=1.0, faces=np.zeros(0, int))
        l = np.linalg.norm(p[u[:, 0]] - p[u[:, 1]], axis=1)
        r = l / np.maximum(l0, 0.5)
        bad = (r > STRETCH) & (l - l0 > GROW)
        t = bad[fe].any(1)
        f = self.F[i][t]
        a = 0.5 * np.linalg.norm(np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]]), axis=1).sum() if len(f) else 0.0
        return dict(area=float(a), n=int(t.sum()), grow=float((l - l0).max()), rmax=float(r.max()), r999=float(np.quantile(r, .999)), faces=np.where(t)[0])

    def skinned(self, segs=None):
        """skinned structures (those touching a segment of `segs` when given)"""
        out = []
        for i, o in self.W.items():
            if o[0] == "skin" and (segs is None or np.isin(o[1][o[2] > 0], list(segs)).any()):
                out.append(i)
        return sorted(out)


def shoulder_poses():
    P = {}
    for a in range(0, 181, 30):
        P["abd%d" % a] = dict(abd=a)
    for a in (-60, -30, 30, 60, 90, 120, 150, 179):
        P["flex%d" % a] = dict(flex=a)
    for r in (-93, 74):
        P["rot%d" % r] = dict(rot=r)
        for b in (90, 150):
            P["abd%d_rot%d" % (b, r)] = dict(abd=b, rot=r)
    for f in (45, 90, 135):
        for b in (45, 90, 135):
            P["flex%d_abd%d" % (f, b)] = dict(flex=f, abd=b)
    P["flex160_abd10"] = dict(flex=160, abd=10)
    P["abd-30"] = dict(abd=-30)
    return P
