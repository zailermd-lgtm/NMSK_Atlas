#!/usr/bin/env python3
"""Q507: offline renders (pose replica, as pose.js) of the right knee ligaments + iliotibial tract (knee 120, lateral / back / medial) and
the right hip ligaments (hip flexion 90, front), drawn over the bones; a black ring = where the bone carries each footprint, a
coloured dot = where the footprint actually is (they coincide when the end is anchored).

    python3 scripts/anatomy/q507/shots_q507.py <page dir> <rig.json or -> <label> --shots DIR
"""
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "q497"))
import ligament_lib_q507 as LL  # noqa: E402
import ligament_anchor_q507 as RU  # noqa: E402
import verify_knee_glide_q497 as V  # noqa: E402

d, rigp, label = Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3]
out = Path(sys.argv[sys.argv.index("--shots") + 1]); out.mkdir(parents=True, exist_ok=True)
key = "base_f" if "female" in d.name else "base_m"; T = "F" if key == "base_f" else "M"
if rigp == "-":
    rigp = str(V.rig_of(d, Path(tempfile.mkdtemp())))
rg = LL.rig(key, d, rigp)
fps = RU.footprints(rg)
BONE = "#d9d2c0"
SCENES = {
    "knee120": (rg.M({"knee_r": {"flex": 120}}), rg.J["knee_r"], 90,
                [("femur_r", BONE), ("tibia_r", BONE), ("fibula_r", BONE), ("patella_r", BONE)],
                [("iliotibial_tract_r", "#e67e22"), ("anterior_cruciate_ligament_r", "#2980b9"), ("posterior_cruciate_ligament_r", "#8e44ad"),
                 ("fibular_collateral_ligament_r", "#27ae60"), ("tibial_collateral_ligament_r", "#16a085"), ("popliteofibular_ligament_r", "#c0392b")],
                {"lateral": (np.array([0, 0, -1.0]), np.array([0, 1.0, 0]), np.array([1.0, 0, 0])),
                 "back": (np.array([-1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, -1.0]))}),
    "hip90": (rg.M({"hip_r": {"flex": 90}}), rg.J["hip_r"], 90,
              [("hip_bone_r", BONE), ("femur_r", BONE)],
              [("zan_descending_part_of_iliofemoral_ligament_r", "#2980b9"), ("zan_transverse_part_of_iliofemoral_ligament_r", "#16a085"),
               ("zan_pubofemoral_ligament_r", "#8e44ad"), ("zan_ischiofemoral_ligament_r", "#c0392b")],
              {"front": (np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, 1.0]))}),
}


def shade(c, n, view_dir):
    k = 0.35 + 0.65 * abs(float(n @ view_dir))
    c = tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
    return tuple(int(x * k) for x in c)


W = 700
for scene, (M, J, R, bones, ligs, views) in SCENES.items():
    sc = W / (2.0 * R)
    for view, (ex, ey, ez) in views.items():
        # the view axes above are the Q503 convention (x lateral for the right side on this page); flip for a left-handed page
        tris, dots = [], []
        for sid, col in bones + ligs:
            if sid not in rg.by:
                continue
            p = rg.posed(sid, M); f = np.asarray(rg.by[sid]["f"], int)
            keep = np.all(np.linalg.norm(p[f] - J, axis=2) < R, axis=1)
            lig = col != BONE
            for t in f[keep]:
                P = p[t]; n = np.cross(P[1] - P[0], P[2] - P[0]); nn = np.linalg.norm(n)
                if nn < 1e-9:
                    continue
                n /= nn; z = float((P.mean(0) - J) @ ez) + (1000.0 if lig else 0.0)
                tris.append((z, [(W / 2 + sc * float((q - J) @ ex), W / 2 - sc * float((q - J) @ ey)) for q in P], shade(col, n, ez)))
            if lig and sid in fps:
                for s in fps[sid]:
                    A_ = M[s["seg"]]; v = rg.V[sid][s["verts"]]
                    cb = (v @ A_[:3, :3].T + A_[:3, 3]).mean(0); cp = p[s["verts"]].mean(0)
                    dots.append((cb, cp, col))
        tris.sort(key=lambda t: t[0])
        im = Image.new("RGB", (W, W), (255, 255, 255)); dr = ImageDraw.Draw(im)
        for _, poly, c in tris:
            dr.polygon(poly, fill=c)
        for cb, cp, col in dots:
            xb, yb = W / 2 + sc * float((cb - J) @ ex), W / 2 - sc * float((cb - J) @ ey)
            xp, yp = W / 2 + sc * float((cp - J) @ ex), W / 2 - sc * float((cp - J) @ ey)
            dr.line([(xb, yb), (xp, yp)], fill=(0, 0, 0), width=2)
            dr.ellipse([xb - 7, yb - 7, xb + 7, yb + 7], outline=(0, 0, 0), width=2)
            dr.ellipse([xp - 4, yp - 4, xp + 4, yp + 4], fill=col, outline=(0, 0, 0))
        dr.text((8, 8), "Base %s %s - right %s, %s view; ring = where the bone carries the footprint, dot = where it is (offline replica of pose.js)" % (
            T, label, scene, view), fill=(0, 0, 0))
        fn = out / ("q507_%s_%s_%s_%s.png" % (T, label, scene, view))
        im.save(fn); print(fn)
