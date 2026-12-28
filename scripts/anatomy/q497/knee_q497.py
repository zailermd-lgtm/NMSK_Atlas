#!/usr/bin/env python3
"""Q497: where the soft tissues that cross the knee lie in POSE (Base · Male / Base · Female), measured on the page's own rig.

    python3 scripts/anatomy/q497/knee_q497.py base_m --page-dir DIR --rig RIG.json [--cache DIR] [--json OUT]

Per tissue and pose (rest; knee flexion 45/90/120 with the hip at rest; hip flexion 90 with the knee at 0 and 90; hip extension 15):
  * side  - where its centre line passes the knee: the centre-line point nearest the knee's flexion axis, its component (mm) along
            the posed "anterior" of the joint (the bisector of the femur's and the tibia's anterior directions); < 0 = behind the axis;
  * ma    - moment arm r = -dL/dq (mm, knee flexion +), from the posed centre-line length at q -/+ 5 degrees (flexor > 0);
  * dlen  - length change (%) against the rest pose; bend_add (deg) - added bend of the centre line (q384 measures);
  * bone  - centre-line points within 60 mm of the knee centre that lie inside the posed femur / tibia / patella (3 mm distance grids).
Nothing here is anatomy: it is what the rig does. What the anatomy should be is in verify_knee_glide_q497.py (cited)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q478"))
import glide_q478 as G  # noqa: E402

TISSUES = ["sartorius", "gracilis", "semitendinosus", "semimembranosus", "biceps_femoris", "gastrocnemius", "popliteus", "plantaris",
           "rectus_femoris", "vastus_medialis", "vastus_lateralis", "vastus_intermedius", "iliotibial_tract",
           "zan_popliteal_artery", "zan_popliteal_vein", "tibial_n", "common_fibular_n", "zan_great_saphenous_vein", "saphenous_n"]
POSES = {"rest": {}, "k45": {"knee": 45}, "k90": {"knee": 90}, "k120": {"knee": 120},
         "h90k0": {"hip": 90, "knee": 0}, "h90k90": {"hip": 90, "knee": 90}, "hm15": {"hip": -15}}
KNEE_SEGS = ("fem_%s", "tib_%s", "pat_%s")
NEAR = 60.0


def pose_of(p, sd, dk=0.0):
    out = {}
    if "hip" in p:
        out["hip_%s" % sd] = {"flex": p["hip"]}
    if "knee" in p or dk:
        out["knee_%s" % sd] = {"flex": p.get("knee", KQ0) + dk}
    return out


KQ0 = -2.74


class Knee:
    def __init__(self, key, page_dir, rig, cache=None):
        global KQ0
        G.SEGS.setdefault("knee", KNEE_SEGS); G.GRID_R.setdefault("knee", 150.0)
        segs, G.SEGS = G.SEGS, {"knee": KNEE_SEGS}
        try:
            self.rg = G.Rig(key, page_dir, rig, None if cache is None else str(Path(cache) / "knee"))
        finally:
            G.SEGS = segs
        rg = self.rg
        jk = {j["id"]: j for j in rg.rig["joints"]}
        KQ0 = jk["knee_r"]["dof"][0]["q0"]
        self.ax = {sd: np.array(jk["knee_%s" % sd]["dof"][0]["a"], float) for sd in "lr"}
        pat = rg.V["patella_r"].mean(0) if "patella_r" in rg.V else None
        J = rg.J["knee_r"]
        self.ant0 = np.array([0.0, 0.0, np.sign(pat[2] - J[2]) if pat is not None else 1.0])
        self.si = {n: rg.names.index(n) for n in rg.names}

    def ids(self, sd):
        return [t + "_" + sd for t in TISSUES if t + "_" + sd in self.rg.by]

    def measure(self, sid, sd):
        rg = self.rg; x = rg.by[sid]
        sl, h, _ = G.PM.slabs(rg.V[sid], x["f"], cluster=x["sys"] != "muscle")
        c0 = G.PM._centres(rg.V[sid], sl); L0 = np.linalg.norm(np.diff(c0, axis=0), axis=1).sum()
        fem, tib = self.si["fem_%s" % sd], self.si["tib_%s" % sd]
        out = {}
        for pn, p in POSES.items():
            def length(dk=0.0):
                M = rg.M(pose_of(p, sd, dk)); c = G.PM._centres(rg.posed(sid, M), sl)
                return np.linalg.norm(np.diff(c, axis=0), axis=1).sum(), M, c
            L, M, c = length()
            ma = -(length(5.0)[0] - length(-5.0)[0]) / np.radians(10.0)
            J = M[fem][:3, :3] @ rg.J["knee_%s" % sd] + M[fem][:3, 3]
            a = M[fem][:3, :3] @ self.ax[sd]; a /= np.linalg.norm(a)
            an = M[fem][:3, :3] @ self.ant0 + M[tib][:3, :3] @ self.ant0; an -= (an @ a) * a; an /= np.linalg.norm(an)
            r = c - J; rp = r - np.outer(r @ a, a); k = int(np.argmin(np.linalg.norm(rp, axis=1)))
            m = G.tube_of(rg, sid, M)
            near = np.linalg.norm(c - J, axis=1) < NEAR
            inb = 0
            if near.any():
                sd_ = np.min([G.query(rg.grids[("knee_%s" % sd, s % sd)], (c[near] - M[self.si[s % sd]][:3, 3]) @ M[self.si[s % sd]][:3, :3])
                              for s in KNEE_SEGS if ("knee_%s" % sd, s % sd) in rg.grids], 0)
                inb = int((sd_ < -1.0).sum())
            out[pn] = dict(side=round(float(rp[k] @ an), 1), dist=round(float(np.linalg.norm(rp[k])), 1), ma=round(float(ma), 1),
                           L=round(float(L), 1), dlen=round(float(100 * (L / L0 - 1)), 2),
                           bend_add=round(m["bend_add"], 1) if m else None, bone=inb)
        return out


def run(key, page_dir, rig, cache=None, sides="r"):
    K = Knee(key, page_dir, rig, cache)
    res = {}
    for sd in sides:
        for sid in K.ids(sd):
            res[sid] = K.measure(sid, sd)
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("key", choices=["base_m", "base_f"])
    ap.add_argument("--page-dir", required=True); ap.add_argument("--rig", required=True)
    ap.add_argument("--cache"); ap.add_argument("--json"); ap.add_argument("--sides", default="r")
    a = ap.parse_args(argv)
    res = run(a.key, a.page_dir, a.rig, a.cache, a.sides)
    for sid, d in res.items():
        print("%-28s " % sid + "  ".join("%s:%+6.1f/%5.1f/%+5.1f%%/b%s/x%d" % (p, v["side"], v["ma"], v["dlen"], v["bend_add"], v["bone"]) for p, v in d.items()))
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
