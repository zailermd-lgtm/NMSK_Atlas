#!/usr/bin/env python3
"""Q503: offline renders (pose replica, as pose.js) of the right popliteus with femur / tibia / fibula at knee 120 deg, back and lateral views.

    python3 scripts/anatomy/q503/shots_q503.py <page dir> <rig.json or -> <label> --shots DIR   (- = the rig of the page)
"""
import sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "q497"))
import anchor_lib_q503 as A  # noqa: E402
import verify_knee_glide_q497 as V  # noqa: E402

d, rigp, label = Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3]
out = Path(sys.argv[sys.argv.index("--shots") + 1]); out.mkdir(parents=True, exist_ok=True)
key = "base_f" if "female" in d.name else "base_m"
if rigp == "-":
    rigp = str(V.rig_of(d, Path(tempfile.mkdtemp())))
rg = A.G.Rig(key, str(d), rigp)
ang = 120; M = rg.M({"knee_r": {"flex": ang}}); J = rg.J["knee_r"]
parts = [("femur_r", "#d9d2c0", 0.35), ("tibia_r", "#d9d2c0", 0.35), ("fibula_r", "#d9d2c0", 0.35), ("popliteus_r", "#c0392b", 1.0)]
def shade(c, n, view_dir):
    k = 0.35 + 0.65 * abs(float(n @ view_dir))
    c = tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))
    return tuple(int(x * k) for x in c)


W = 700; sc = W / 160.0
views = {"back": (np.array([-1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, -1.0])),      # (screen x, screen y up, toward the camera)
         "lateral": (np.array([0, 0, -1.0]), np.array([0, 1.0, 0]), np.array([1.0, 0, 0]))}
for view, (ex, ey, ez) in views.items():
    tris = []
    for sid, col, al in parts:
        if sid not in rg.by:
            continue
        p = rg.posed(sid, M); f = np.asarray(rg.by[sid]["f"], int)
        keep = np.all(np.linalg.norm(p[f] - J, axis=2) < 80, axis=1)
        for t in f[keep]:
            P = p[t]; n = np.cross(P[1] - P[0], P[2] - P[0]); nn = np.linalg.norm(n)
            if nn < 1e-9:
                continue
            n /= nn; z = float((P.mean(0) - J) @ ez)
            if sid.startswith("popliteus"):
                z += 1000.0                         # drawn over the bones (bones drawn translucent-free behind it)
            tris.append((z, [(W / 2 + sc * float((q - J) @ ex), W / 2 - sc * float((q - J) @ ey)) for q in P], shade(col, n, ez)))
    tris.sort(key=lambda t: t[0])
    im = Image.new("RGB", (W, W), (255, 255, 255)); dr = ImageDraw.Draw(im)
    for _, poly, c in tris:
        dr.polygon(poly, fill=c)
    dr.text((8, 8), "%s %s - right popliteus (red, drawn over the bones), knee %d deg, %s view (offline replica of pose.js)" % (
        "Base F" if key == "base_f" else "Base M", label, ang, view), fill=(0, 0, 0))
    fn = out / ("q503_%s_%s_knee%d_%s.png" % ("F" if key == "base_f" else "M", label, ang, view))
    im.save(fn); print(fn)
