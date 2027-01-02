#!/usr/bin/env python3
"""Q544: do placed points of the committed data lie on a stretch of nerve that moved? (read only)

    python3 scripts/anatomy/q544/points_on_moved_q544.py --before <page dir> --after <page dir> FILE.json [...]

Every [x, y, z] in the files that lies within 1.5 mm of a moved stretch (> 1 mm) of a moved mesh is listed, with its distance to that mesh before and after."""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib544 as X  # noqa: E402


def triples(o, path=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from triples(v, f"{path}/{k}")
    elif isinstance(o, list):
        if len(o) == 3 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in o):
            yield path, o
        else:
            for i, v in enumerate(o):
                yield from triples(v, f"{path}/{i}")


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--before", required=True); ap.add_argument("--after", required=True); ap.add_argument("files", nargs="+"); a = ap.parse_args(argv)
    B, A = X.L.LazyPage(a.before), X.L.LazyPage(a.after); moved = {}
    for k, m in A.meta.items():
        if "Q544" in (m["rec"].get("procedural_badge") or "") and (w := np.linalg.norm(A[k]["V"] - B[k]["V"], axis=1) > 1.0).any():
            moved[k] = (cKDTree(B[k]["V"][w]), X.surface_samples(B[k], 0.7), X.surface_samples(A[k], 0.7))
    n = 0
    for f in a.files:
        T = list(triples(json.loads(Path(f).read_text(encoding="utf-8")))); P = np.array([t[1] for t in T], float).reshape(-1, 3); hit = 0
        for k, (near, s0, s1) in moved.items():
            if not len(P):
                continue
            q = np.where(near.query(P)[0] < 3.0)[0]
            for i, d0, d1 in zip(q, cKDTree(s0).query(P[q])[0], cKDTree(s1).query(P[q])[0]):
                if d0 < 1.5:
                    hit += 1; print(f"  {Path(f).name} {T[i][0]} {T[i][1]} on {k}: {d0:.1f} -> {d1:.1f} mm")
        n += hit; print(f"{Path(f).name}: {len(T)} points, {hit} on a moved stretch")
    print("Q544_POINTS", n)


if __name__ == "__main__":
    main()
