#!/usr/bin/env python3
"""Q510: offline side views (pose replica, as pose.js) of the right knee (0 / 90 / 140) and elbow (140): bones as grey points, each
two-ended ligament as a straight attachment-to-attachment line labelled with its distance change (% of rest), the flexion axis as a
red cross; left panel = REF rig, right panel = NEW rig.
    python3 scripts/anatomy/q510/shots_q510.py <page dir> <ref rig.json> <new rig.json> --shots DIR
"""
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import axes_lib_q510 as X  # noqa: E402

d, ref, new = Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3]
out = Path(sys.argv[sys.argv.index("--shots") + 1]); out.mkdir(parents=True, exist_ok=True)
key = "base_f" if "female" in d.name else "base_m"; T = "F" if key == "base_f" else "M"
COL = ["#d62728", "#1f77b4", "#2ca02c", "#9467bd"]
W, H, SC = 520, 560, 4.0


def panel(rgp, jt, ang, title):
    rg = X.LL.rig(key, d, rgp)
    fps = X.RU.footprints(rg)
    jid = jt + "_r"; j = X.joint(rg, jid); c = np.array(j["c"]); a = np.array(j["dof"][0]["a"])
    M = rg.M({jid: {"flex": ang}}); M0 = rg.M({})
    img = Image.new("RGB", (W, H), "white"); dr = ImageDraw.Draw(img)
    prs = X.pairs(rg, jt, "r", fps)
    ctr = np.mean([p for _, p, _ in prs], 0)       # fixed view centre: the proximal attachments (same in both panels)

    def P(p):                                   # lateral view of the right limb: look along -x, z (anterior) to the right, y up
        return (W / 2 + SC * (p[2] - ctr[2]) * (1 if jt == "knee" else -1), H / 2 - SC * (p[1] - ctr[1]))
    segs = [X.SEGS[jt][0] % "r"] + [s % "r" for s in X.SEGS[jt][1]] + (["pat_r"] if jt == "knee" else [])
    for s in segs:
        v = X.bone_verts(rg, s, ctr, 70.0); m = M[rg.names.index(s)]
        pv = v @ m[:3, :3].T + m[:3, 3]
        for p in pv:
            x, y = P(p); dr.rectangle([x, y, x + 1, y + 1], fill="#9a917e")
    for k, (nm, p, q) in enumerate(prs):
        sp, sq = rg.names.index(X.SEGS[jt][0] % "r"), None
        # distal footprint's segment: whichever distal segment carries it
        for sid, ss in fps.items():
            if X.RU.base(sid) == nm and sid.endswith("_r"):
                sq = [s["seg"] for s in ss if s["seg"] != sp][0]
        pp = M[sp][:3, :3] @ p + M[sp][:3, 3]; qq = M[sq][:3, :3] @ q + M[sq][:3, 3]
        q0 = M0[sq][:3, :3] @ q + M0[sq][:3, 3]
        pct = 100 * (np.linalg.norm(pp - qq) / np.linalg.norm(p - q0) - 1)
        dr.line([P(pp), P(qq)], fill=COL[k % 4], width=3)
        for z in (pp, qq):
            x, y = P(z); dr.ellipse([x - 4, y - 4, x + 4, y + 4], outline=COL[k % 4], width=2)
        dr.text((8, 40 + 16 * k), "%s %+.1f %%" % (nm.replace("_ligament", "").replace("_", " "), pct), fill=COL[k % 4])
    x, y = P(c); dr.line([x - 8, y, x + 8, y], fill="red", width=2); dr.line([x, y - 8, x, y + 8], fill="red", width=2)
    dr.text((8, 8), title, fill="black"); dr.text((8, 22), "%s %d deg, lateral view; + = flexion axis" % (jt, ang), fill="black")
    return img


for jt, ang in (("knee", 0), ("knee", 90), ("knee", 140), ("elbow", 140)):
    a = panel(ref, jt, ang, "%s %s" % (T, os.environ.get("SHOT_REF_LABEL", "r36 (old hinge)")))
    b = panel(new, jt, ang, "%s %s" % (T, os.environ.get("SHOT_NEW_LABEL", "Q510 (re-fitted hinge)")))
    im = Image.new("RGB", (2 * W + 10, H), "white"); im.paste(a, (0, 0)); im.paste(b, (W + 10, 0))
    f = out / ("pair_%s_%s%d.png" % (T, jt, ang)); im.save(f); print(f)
