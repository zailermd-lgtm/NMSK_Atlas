#!/usr/bin/env python3
"""Q507 census: footprint drift (mm, per pose) of every ligament / fascia crossing knee, hip or elbow (Base · Male / Base · Female).

    python3 scripts/anatomy/q507/census_q507.py DIR [DIR ...]      (DIR = built viewer_zan_atlas / viewer_base_female)
Footprints and drift: ligament_lib_q507 (placed sites as Q503; contact footprints for structures with no placed site).
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "q497"))
import ligament_lib_q507 as LL  # noqa: E402
import verify_knee_glide_q497 as V  # noqa: E402

import numpy as np  # noqa: E402


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    P = LL.poses(); names = list(P)
    with tempfile.TemporaryDirectory() as t:
        for a in args:
            d = Path(a).resolve(); key = "base_f" if "female" in d.name else "base_m"; tag = ("F " if key == "base_f" else "M ") + d.parent.name
            rg = LL.rig(key, d, os.environ.get("Q507_RIG_" + tag[0]) or V.rig_of(d, Path(t)), os.environ.get("Q507_CACHE"))
            pl, cr = LL.placed(rg); ct = LL.contact(rg, set(cr))
            Ms = {pn: rg.M(p) for pn, p in P.items()}
            print("[%s] pose columns: %s" % (tag, " ".join(names)))
            for s in sorted(pl + ct, key=lambda s: (s["src"], s["sid"], s["type"], s["bid"])):
                row = []
                for pn in names:
                    M = Ms[pn]; A_ = M[s["seg"]]; v = rg.V[s["sid"]][s["verts"]]
                    row.append(float(np.linalg.norm(rg.posed(s["sid"], M)[s["verts"]] - (v @ A_[:3, :3].T + A_[:3, 3]), axis=1).max()))
                print("[%s] %-7s %-5s %-52s %-15s %-14s n=%3d  max %6.2f  | %s" % (
                    tag, s["src"], rg.by[s["sid"]]["sys"][:5], s["sid"], s["type"], s["bid"], len(s["verts"]), max(row),
                    " ".join("%5.1f" % r for r in row)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
