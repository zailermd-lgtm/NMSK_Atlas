#!/usr/bin/env python3
"""Q508: where the restored (sculpted, HRA reference) nipple and areola sit relative to her own breast surface (breast_ct_l/r,
from her CT) and the Z skin mesh of the mammary region. Read-only on the page data.  Usage: nipple_position_q508.py [page_dir]"""
import sys
from pathlib import Path
import numpy as np
import trimesh
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "q388"))
from lib388 import LazyPage, winding, REPO  # noqa: E402

d = sys.argv[1] if len(sys.argv) > 1 else str(REPO / "build/q309/viewer_base_female")
P = LazyPage(d)
for s in "lr":
    br = P["breast_ct_" + s]; tm = trimesh.Trimesh(br["V"], br["F"], process=False)
    sk = P.get("zan_skin_mammary_region_" + s)
    for k in ("nipple_" + s, "areola_" + s):
        if k not in P: print(k, "absent"); continue
        V = P[k]["V"].astype(float)
        _, dist, _ = trimesh.proximity.closest_point(tm, V)
        w = np.abs(winding(br["V"], br["F"], V))
        inside = w > 0.5
        sd = np.where(inside, -dist, dist)          # + outside the breast surface, - inside it
        line = (f"{k}: verts {len(V)}  centre {np.round(V.mean(0),1).tolist()}  signed distance to breast_ct_{s} (mm, + outside): "
                f"min {sd.min():.2f} median {np.median(sd):.2f} max {sd.max():.2f}  inside {inside.mean()*100:.0f}%  "
                f"farther than 2 mm outside {np.mean(sd > 2)*100:.0f}%")
        if sk is not None:
            ts = trimesh.Trimesh(sk["V"], sk["F"], process=False); _, ds, _ = trimesh.proximity.closest_point(ts, V)
            line += f"  | to Z skin mammary region: median {np.median(ds):.1f} mm"
        print(line)
