#!/usr/bin/env python3
"""Q568: rib joints and lumbosacral joint of the woman the female skeleton comes from, measured in her own CT (read only; evidence for joints_q568.GAP, FORWARD, TILT; HER_GAP["l5"] is the level l6/s1
of scripts/anatomy/q564/measure_her_ct_q564.py).

    python3 scripts/anatomy/q568/measure_her_joints_q568.py vhf_torso.nii.gz [--labels data/ct_sources/task_outputs/vhf_total_q185k.nii.gz] [--male <viewer_zan_atlas dir>] [--json OUT]      (needs scikit-image)

RIB JOINTS: the rib labels (92 - 103 left, 104 - 115 right) end at the tip of the transverse process. The rest of the rib = the bone without a label (HU > 230, more than 1 mm from a vertebra label)
that is connected with the label. Joint space = between the half-way points (valley / lower of the two cortices) of the density along the line rib - vertebra, median over the contact area; 0 = no
valley, the bones touch. Resolution 0.94 x 0.94 x 1.0 mm, so a value below 1 mm means only "about 1 mm or less".
LUMBOSACRAL: centre of her last (sixth) lumbar body against the first sacral one, and the slope of its lower end plate, from the labels.
--male: scale of every source rib fitted to her whole rib (label + neck + head; right side, the left labels are cut by the edge of the scan field)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy import ndimage as nd
from scipy.spatial import cKDTree

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1] / "q564")]
import joints_q568 as jo  # noqa: E402
from measure_her_ct_q564 import LABEL, label_mesh, nifti, sp  # noqa: E402

VERTEBRA = (32, 44)                                               # T12 - T1


class Scan:
    def __init__(self, ct, labels):
        self.a, self.A = nifti(labels); self.c, self.B = nifti(ct); self.iA, self.iB = np.linalg.inv(self.A), np.linalg.inv(self.B)

    def sample(self, P, lab=False):
        """P: x right, y up, z front (mm)"""
        m = self.iA if lab else self.iB; w = (P[..., [0, 2, 1]] @ m[:3, :3].T + m[:3, 3]).reshape(-1, 3).T
        return nd.map_coordinates(self.a if lab else self.c, w, order=0 if lab else 1, output=None if lab else np.float32).reshape(P.shape[:-1])

    def whole_rib(self, n, side, h):
        """(voxel centres of her rib n near the spine, labels there, grid, mask, mid-plane x)"""
        V = label_mesh(self.a, self.A, LABEL[f"t{n}"]).vertices; x0 = V[V[:, 2] > np.quantile(V[:, 2], .6)][:, 0].mean(); base = (91 if side == "l" else 103) + n
        g = np.stack(np.meshgrid(*[np.arange(a, b, h) for a, b in zip(V.min(0) - [40, 14, 10], V.max(0) + [40, 22, 25])], indexing="ij"), -1); l = self.sample(g, True); ver = (l >= VERTEBRA[0]) & (l <= VERTEBRA[1])
        L, _ = nd.label(nd.binary_opening((self.sample(g) > 230) & (nd.distance_transform_edt(~ver) * h > 1) & ~((l >= 92) & (l <= 115) & (l != base)) | (l == base))); own = np.bincount(L[(l == base) & (L > 0)])
        return g, l, L == int(own.argmax()), x0, base


def joints(s, n, side):
    g, l, m, x0, _ = s.whole_rib(n, side, .5); P = g[m]; lat = (P[:, 0] - x0) * (1 if side == "r" else -1); P, lat = P[lat > 0], lat[lat > 0]; out = dict(inner_x=round(float(lat.min()), 1)); head, tub = lat < lat.min() + 12, (lat > lat.min() + 12) & (lat < lat.min() + 40)
    for name, lab, z in (("own", 44 - n, head), ("above", 45 - n, head), ("tubercle", 44 - n, tub)):
        if not (l == lab).any() or not z.any():
            continue
        T = cKDTree(g[l == lab]); d, i = T.query(P[z]); k = d < d.min() + 1; a, b, w = P[z][k], T.data[i[k]], []
        for u, v in list(zip(a, b))[::max(1, int(k.sum()) // 60)]:
            r = np.linalg.norm(u - v); t = np.arange(-3, r + 3, .1); f = s.sample(v + t[:, None] * (u - v) / r); j = 10 + int(np.argmin(f[10:-10])); top = min(f[:j + 1].max(), f[j:].max()); half = (top + f[j]) / 2
            w.append((np.argmax(f[j:] > half) + np.argmax(f[:j + 1][::-1] > half)) * .1 if top - f[j] > 60 else 0)
        out[name] = round(float(np.median(w)), 1)
    return out


def size(s, n, E, blob):
    g, l, m, x0, base = s.whole_rib(n, "r", .8); k = nd.binary_dilation(m & (l != base)) & m; e = g[k & ~nd.binary_erosion(k, border_value=1)]; t = label_mesh(s.a, s.A, base); T = np.vstack([trimesh.sample.sample_surface(t, 4000, seed=0)[0], e[e[:, 0] - x0 > 8]])
    P = trimesh.sample.sample_surface(jo.tri(sp.dec(E[jo.rid(n, "r")], blob)), 6000, seed=1)[0]; tr = cKDTree(T); best = None
    for turn in (0, -15, 15):                                      # start: same inner end and centre, three tilts
        k, R, o = 1.0, sp._rotx(np.radians(turn)), np.zeros(3); o = T.mean(0) - P.mean(0) @ R.T
        for _ in range(150):
            U = k * P @ R.T + o; d1, i1 = tr.query(U); i2 = cKDTree(U).query(T)[1]; w = d1 < np.quantile(d1, .9) + .1; k, R, o = jo.q560.similarity(np.vstack([P[w], P[i2]]), np.vstack([T[i1[w]], T]))
        r = float(np.median(cKDTree(k * P @ R.T + o).query(T)[0]))
        best = min(best or (9e9, 0), (r, float(k)))
    return dict(scale=round(best[1], 3), median_residual_mm=round(best[0], 1))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("ct"); ap.add_argument("--labels", default=str(sp.REPO / "data/ct_sources/task_outputs/vhf_total_q185k.nii.gz")); ap.add_argument("--male"); ap.add_argument("--json"); q = ap.parse_args()
    s = Scan(q.ct, q.labels); res = dict(source="Visible Human Female, torso CT", joints_mm={}, rib_scale={}); V = {}
    for l in ("l6", "s1"):
        t = label_mesh(s.a, s.A, LABEL[l]); P = t.vertices; t.apply_translation([-P[P[:, 2] > np.quantile(P[:, 2], .6)][:, 0].mean(), 0, 0]); V[l] = sp.Vertebra(t, l == "s1")
    d = V["l6"].c - V["s1"].c; res["last_lumbar_over_s1"] = dict(forward_mm=round(float(d[2]), 1), up_mm=round(float(d[1]), 1), lower_plate_deg=round(float(np.degrees(np.arctan2(V["l6"].nb[2], V["l6"].nb[1]))), 1)); print(res["last_lumbar_over_s1"], flush=True)
    for n in range(1, 13):
        for side in "lr":
            r = res["joints_mm"][f"{n}{side}"] = joints(s, n, side); print("rib", n, side, r, flush=True)
    if q.male:
        E, blob, *_ = sp.load(q.male)
        for n in range(1, 13):
            r = res["rib_scale"][n] = size(s, n, E, blob); print("rib", n, r, flush=True)
    if q.json:
        Path(q.json).write_text(json.dumps(res, indent=1) + "\n")


if __name__ == "__main__":
    main()
