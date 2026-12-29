#!/usr/bin/env python3
"""Q507 measurement (no fix): strain of the tendon part vs the belly of every muscle crossing knee / hip / elbow in POSE
(Base · Male / Base · Female; offline replica of the page's own pose rig).

    python3 scripts/anatomy/q507/tendon_strain_q507.py DIR [DIR ...]      (DIR = built viewer_zan_atlas / viewer_base_female)

Owner 2026-12-29: "a muscle stretches; tendons and ligaments almost do not, unless they tear".
Split (rule-based / our convention): the mesh is cut into H_MM slabs along its long axis (q384 pose_metrics slabs); slab radius =
mean distance of its vertices from the slab centre; BELLY = from the first to the last slab whose radius >= BELLY_FRAC x the largest;
the slabs above / below it are the upper / lower TENDON part (between the bone footprint and where the belly starts).
Length of a part = centre-line polyline length through its slabs (the joining segment to the belly counted with the tendon).
Error: a mesh that is a uniform tube has no tendon part (n/a); a slab is H_MM wide, so a tendon shorter than ~2 slabs is coarse.
Poses: the crossing joint at 0 / 90 / 120 / 140 deg flexion (hip: 0 / 90 / 120), both sides at once, other joints at rest.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "q497"))
import ligament_lib_q507 as LL  # noqa: E402
import verify_knee_glide_q497 as V  # noqa: E402

A = LL.A; G = LL.G
H_MM, BELLY_FRAC = 8.0, 0.5
ANG = {"knee": (0, 90, 120, 140), "elbow": (0, 90, 120, 140), "hip": (0, 90, 120)}


def parts(rg, sid):
    v = rg.V[sid]; sl, _, _ = G.PM.slabs(v, rg.by[sid]["f"], h=H_MM, cluster=False)
    c = G.PM._centres(v, sl)
    r = np.array([np.linalg.norm(v[s] - c[k], axis=1).mean() for k, s in enumerate(sl)])
    big = np.where(r >= BELLY_FRAC * r.max())[0]
    return sl, int(big[0]), int(big[-1])


def plen(c, a, b):
    return float(np.linalg.norm(np.diff(c[a:b + 1], axis=0), axis=1).sum()) if b > a else 0.0


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    rows = []
    with tempfile.TemporaryDirectory() as t:
        for a in args:
            d = Path(a).resolve(); key = "base_f" if "female" in d.name else "base_m"; tag = "F" if key == "base_f" else "M"
            rg = LL.rig(key, d, os.environ.get("Q507_RIG_" + tag) or V.rig_of(d, Path(t)), os.environ.get("Q507_CACHE"))
            st = A.sites(rg, ("muscle",)); cr = A.crossing(rg, st)
            print("[%s] muscle (joint): pose  upper tendon part %% | belly %% | lower tendon part %%   (rest mm: upper / belly / lower)" % tag)
            for sid in sorted(cr):
                try:
                    sl, b0, b1 = parts(rg, sid)
                except Exception as e:  # noqa: BLE001
                    print("[%s] %s: no slabs (%s)" % (tag, sid, e)); continue
                n = len(sl); c0 = G.PM._centres(rg.V[sid], sl)
                L0 = (plen(c0, 0, b0), plen(c0, b0, b1), plen(c0, b1, n - 1))
                flip = c0[0][1] < c0[-1][1]          # report the UPPER end first (y is up in the rest pose)
                if flip:
                    L0 = L0[::-1]
                for jt in sorted(cr[sid]):
                    for ang in ANG[jt][1:]:
                        M = rg.M({"%s_%s" % (jt, s): {"flex": ang} for s in "lr"})
                        c1 = G.PM._centres(rg.posed(sid, M), sl)
                        L1 = (plen(c1, 0, b0), plen(c1, b0, b1), plen(c1, b1, n - 1))
                        if flip:
                            L1 = L1[::-1]
                        e = [100 * (L1[k] / L0[k] - 1) if L0[k] > 4.0 else None for k in range(3)]
                        f = lambda x: "  n/a " if x is None else "%+6.1f" % x  # noqa: E731
                        print("[%s] %-34s %-5s %3d | %s | %s | %s   (%.0f / %.0f / %.0f)" % (tag, sid, jt, ang, f(e[0]), f(e[1]), f(e[2]), *L0))
                        rows.append((tag, sid, jt, ang, e))
    ten = [(max(x for x in (r[4][0], r[4][2]) if x is not None), r) for r in rows if r[4][0] is not None or r[4][2] is not None]
    print("WORST tendon-part lengthening (tendon %, belly %):")
    for v_, r in sorted(ten, key=lambda z: -z[0])[:10]:
        print("  [%s] %s %s %d: tendon %+.1f %%, belly %s" % (r[0], r[1], r[2], r[3], v_, "n/a" if r[4][1] is None else "%+.1f %%" % r[4][1]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
