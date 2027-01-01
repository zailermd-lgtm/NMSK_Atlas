#!/usr/bin/env python3
"""Q564: the disc spaces of the woman the female skeleton comes from, measured in her own CT (read only; gives spine_q564.HER_GAP).

    python3 scripts/anatomy/q564/measure_her_ct_q564.py vhf_torso.nii.gz [--labels data/ct_sources/task_outputs/vhf_total_q185k.nii.gz] [--json OUT]      (needs scikit-image)

vhf_torso.nii.gz = the fresh-CT torso series of the Visible Human Female (0.94 x 0.94 x 1.0 mm, HU), rebuilt from the public image archive (docs/PROJECT_HISTORY.md, Q185k).
Body frames come from the segmentation labels (C7 - S1; 118 = her second lumbar vertebra). The space is then measured in the CT itself: on 49 rays per level, parallel to the
axis between the two bodies, from the darkest point of the disc to half the way up to the brightest point of either end plate; median and sd over the rays."""
from __future__ import annotations

import argparse
import gzip
import json
import struct
import sys
from pathlib import Path

import numpy as np
import trimesh
from scipy import ndimage as nd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import spine_q564 as sp  # noqa: E402

LABEL = {**{f"t{i}": 44 - i for i in range(1, 13)}, "l1": 31, "l2": 118, "l3": 30, "l4": 29, "l5": 28, "l6": 27, "s1": 26}


def nifti(p):
    b = gzip.open(p).read(); dim = struct.unpack("<8h", b[40:56]); T = {2: np.uint8, 4: np.int16, 512: np.uint16, 16: np.float32}[struct.unpack("<h", b[70:72])[0]]
    a = np.frombuffer(b, T, int(np.prod(dim[1:4])), int(struct.unpack("<f", b[108:112])[0])).reshape(dim[1:4], order="F"); return a, np.vstack([np.array(struct.unpack("<12f", b[280:328])).reshape(3, 4), [0, 0, 0, 1]])


def label_mesh(a, A, l):
    from skimage.measure import marching_cubes
    sl = tuple(slice(max(0, q.start - 3), q.stop + 3) for q in nd.find_objects((a == l).astype(np.uint8))[0]); L, n = nd.label(a[sl] == l); m = L == 1 + int(np.argmax(nd.sum(L > 0, L, range(1, n + 1))))
    v, f, _, _ = marching_cubes(nd.gaussian_filter(np.pad(m, 2).astype(np.float32), .6), .5); v = (v - 2 + [q.start for q in sl]) @ A[:3, :3].T + A[:3, 3]; t = trimesh.Trimesh(v[:, [0, 2, 1]], f, process=False)
    return t if t.volume > 0 else trimesh.Trimesh(t.vertices, f[:, ::-1], process=False)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("ct"); ap.add_argument("--labels", default=str(sp.REPO / "data/ct_sources/task_outputs/vhf_total_q185k.nii.gz")); ap.add_argument("--json"); q = ap.parse_args()
    a, A = nifti(q.labels); V = {}
    for l, n in LABEL.items():
        t = label_mesh(a, A, n); P = t.vertices; x0 = P[P[:, 2] > np.quantile(P[:, 2], .6)][:, 0].mean(); t.apply_translation([-x0, 0, 0]); V[l] = (sp.Vertebra(t, l == "s1"), x0)
    del a; c, B = nifti(q.ct); inv = np.linalg.inv(B); ls, res = list(LABEL), {}
    for u, l in zip(ls[:-1], ls[1:]):
        (U, xu), (L, xl) = V[u], V[l]; cu, cl = U.c + [xu, 0, 0], L.c + [xl, 0, 0]; d = cu - cl; n = np.linalg.norm(d); d = d / n; ap_ = np.cross(sp.X, d); ap_ = sp.unit(ap_ if ap_[2] > 0 else -ap_); t = np.arange(0, n, .1); G = []
        for x in np.linspace(-.5, .5, 7):
            for y in np.linspace(-.5, .5, 7):
                P = cl + np.outer(t, d) + x * min(U.hd, L.hd) * ap_ + y * min(U.hw, L.hw) * sp.X; w = np.c_[P[:, [0, 2, 1]], np.ones(len(P))] @ inv.T; p = nd.map_coordinates(c, w[:, :3].T, output=np.float32, order=1)
                s = np.convolve(p, np.ones(15) / 15, "same"); mid = np.where((t > n * .3) & (t < n * .7))[0]; i = mid[s[mid].argmin()]; up, dn = p[i:i + 120], p[:i + 1][::-1][:120]
                G.append((np.argmax(up > (up.max() + s[i]) / 2) + np.argmax(dn > (dn.max() + s[i]) / 2)) * .1)
        res[f"{u}/{l}"] = dict(ct_mm=round(float(np.median(G)), 1), sd=round(float(np.std(G)), 1), labels_mm=round(sp.gap(U, L)[3], 1), body_height_upper_mm=round(U.height()[3], 1)); print(u, l, res[f"{u}/{l}"], flush=True)
    if q.json:
        Path(q.json).write_text(json.dumps(dict(source="Visible Human Female, torso CT", levels=res), indent=1) + "\n")


if __name__ == "__main__":
    main()
