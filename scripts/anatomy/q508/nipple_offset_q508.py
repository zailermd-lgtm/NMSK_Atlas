#!/usr/bin/env python3
"""Q508: the restored (sculpted HRA) nipple and areola lie 20-35 mm INSIDE her own CT breast (breast_ct_l/r) along the anterior axis.
Rule (our convention): translate them, unchanged in shape, along +z (anterior; page frame mm, +y superior, +x body right):
  areola: until its most anterior point lies on her breast surface (the outermost hit of an anterior ray from the areola centre);
  nipple: until its base (most posterior point) lies 2 mm under the areola's moved front, so it stands out of the areola.
Prints the offsets and the before / after gaps (mm; + = in front of the skin, - = under it). --write puts them into
data/anatomy/variants_q508.json -> illustrative.<id>.offset_mm.   Usage: nipple_offset_q508.py [page_dir] [--write]"""
import json, sys
from pathlib import Path
import numpy as np
import trimesh
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "q388"))
from lib388 import LazyPage, REPO  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
d = args[0] if args else "/home/user/NMSK_Atlas/build/q309/viewer_base_female"
P = LazyPage(d)
Z = np.array([0.0, 0.0, 1.0])


def skin_z(tm, x, y):
    """outermost breast-surface z on the anterior ray through (x, y)"""
    loc, _, _ = tm.ray.intersects_location([[x, y, -200.0]], [Z])
    return float(loc[:, 2].max()) if len(loc) else None


off, rep = {}, []
for s in "lr":
    br = P["breast_ct_" + s]; tm = trimesh.Trimesh(br["V"], br["F"], process=False)
    A = P["areola_" + s]["V"].astype(float); N = P["nipple_" + s]["V"].astype(float)
    ca, cn = A.mean(0), N.mean(0)
    za, zn = skin_z(tm, ca[0], ca[1]), skin_z(tm, cn[0], cn[1])
    da = za - A[:, 2].max()                              # areola front onto the skin
    dn = (A[:, 2].max() + da - 2.0) - N[:, 2].min()     # nipple base 2 mm under the moved areola front
    off["areola_" + s] = [0.0, 0.0, round(da, 2)]; off["nipple_" + s] = [0.0, 0.0, round(dn, 2)]
    # after: the gap of each mesh's rim / tip to the skin, sampled on anterior rays through its own vertices (every 10th)
    def gaps(V, dz):
        g = []
        for v in V[::10]:
            z = skin_z(tm, v[0], v[1])
            if z is not None: g.append(v[2] + dz - z)
        return np.array(g)
    ga0, ga1 = gaps(A, 0), gaps(A, da)
    rep.append(f"{s}: skin z at areola centre {za:.1f}; areola front before {A[:,2].max()-za:+.1f} mm -> moved {da:.1f} mm, front now on the skin "
               f"(vertex gaps to the skin after: max {ga1.max():+.1f}, median {np.median(ga1):+.1f}; farther than 2 mm in front: {np.mean(ga1>2)*100:.0f}%) | "
               f"nipple tip before {N[:,2].max()-zn:+.1f} mm -> moved {dn:.1f} mm, tip now {N[:,2].max()+dn-zn:+.1f} mm, base {N[:,2].min()+dn-zn:+.1f} mm vs the skin")
print("\n".join(rep)); print(json.dumps(off))
if "--write" in sys.argv:
    p = REPO / "data/anatomy/variants_q508.json"; D = json.loads(p.read_text(encoding="utf-8"))
    for k, v in off.items(): D["illustrative"][k]["offset_mm"] = v
    p.write_text(json.dumps(D, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"); print("written", p)
