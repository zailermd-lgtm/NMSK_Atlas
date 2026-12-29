#!/usr/bin/env python3
"""Q509: offline renders (pose replica, as pose.js) of the right thigh muscles with the tendon parts drawn pale and the belly red
(junction = tendon_stiff_q509.split), over the bones: hip flexion 120 (hamstrings, lateral view) and knee flexion 140 (quadriceps,
lateral view). Shows where the length change goes.

    python3 scripts/anatomy/q509/shots_q509.py <page dir> <rig.json or -> <label> --shots DIR
"""
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
for _p in (HERE, HERE.parent / "q507", HERE.parent / "q497"):
    sys.path.insert(0, str(_p))
import ligament_lib_q507 as LL  # noqa: E402
import tendon_stiff_q509 as RU  # noqa: E402
import verify_knee_glide_q497 as V  # noqa: E402

d, rigp, label = Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3]
out = Path(sys.argv[sys.argv.index("--shots") + 1]); out.mkdir(parents=True, exist_ok=True)
key = "base_f" if "female" in d.name else "base_m"; T = "F" if key == "base_f" else "M"
if rigp == "-":
    rigp = str(V.rig_of(d, Path(tempfile.mkdtemp())))
rg = LL.rig(key, d, rigp)
G = LL.G
BONE = "#d9d2c0"; BELLY = "#c0392b"; TENDON = "#f3f0e0"
LAT = (np.array([0, 0, -1.0]), np.array([0, 1.0, 0]), np.array([1.0, 0, 0]))
SCENES = {
    "hip120": (rg.M({"hip_r": {"flex": 120}}), [("hip_bone_r", None), ("femur_r", None)],
               ["semimembranosus_r", "biceps_femoris_r", "semitendinosus_r"]),
    "knee140": (rg.M({"knee_r": {"flex": 140}}), [("femur_r", None), ("tibia_r", None), ("patella_r", None)],
                ["vastus_lateralis_r", "rectus_femoris_r", "vastus_intermedius_r"]),
}


def shade(c, n, view_dir):
    k = 0.35 + 0.65 * abs(float(n @ view_dir))
    c = tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
    return tuple(int(x * k) for x in c)


W = 760
for scene, (M, bones, mus) in SCENES.items():
    ex, ey, ez = LAT
    allp = np.vstack([rg.posed(s, M) for s in mus if s in rg.by])
    J = 0.5 * (allp.min(0) + allp.max(0)); R = 0.55 * float(np.max(allp.max(0) - allp.min(0)))
    sc = W / (2.0 * R); tris = []
    for sid, _ in bones:
        if sid not in rg.by:
            continue
        p = rg.posed(sid, M); f = np.asarray(rg.by[sid]["f"], int)
        for t in f[np.all(np.linalg.norm(p[f] - J, axis=2) < R, axis=1)]:
            P = p[t]; n = np.cross(P[1] - P[0], P[2] - P[0]); nn = np.linalg.norm(n)
            if nn > 1e-9:
                tris.append((float((P.mean(0) - J) @ ez), P, shade(BONE, n / nn, ez)))
    for sid in mus:
        if sid not in rg.by:
            continue
        sl, b0, b1, u, c0 = RU.split(G, rg.V[sid], rg.by[sid]["f"])
        p = rg.posed(sid, M); f = np.asarray(rg.by[sid]["f"], int)
        for t in f:
            P = p[t]; n = np.cross(P[1] - P[0], P[2] - P[0]); nn = np.linalg.norm(n)
            if nn < 1e-9:
                continue
            um = u[t].mean(); col = BELLY if b0 <= um <= b1 else TENDON
            tris.append((float((P.mean(0) - J) @ ez) + 1000.0, P, shade(col, n / nn, ez)))
    tris.sort(key=lambda t: t[0])
    im = Image.new("RGB", (W, W), (255, 255, 255)); dr = ImageDraw.Draw(im)
    for _, P, c in tris:
        dr.polygon([(W / 2 + sc * float((q - J) @ ex), W / 2 - sc * float((q - J) @ ey)) for q in P], fill=c)
    dr.text((8, 8), "Base %s %s - right %s, lateral; pale = tendon part, red = belly (offline replica of pose.js)" % (T, label, scene), fill=(0, 0, 0))
    dr.text((8, 22), ", ".join(mus), fill=(0, 0, 0))
    fn = out / ("q509_%s_%s_%s.png" % (T, label, scene))
    im.save(fn); print(fn)
