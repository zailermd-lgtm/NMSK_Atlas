#!/usr/bin/env python3
"""Q464 evidence for viewer/q300/superseded.js: for every superseded shape of a Base page, (1) the page flags it hidden at load (manifest
hd), (2) every replacing id is on that page, and (3) the replacing shape lies where it does (nearest-vertex distance from the old shape to
the new one, centroid shift), printed for the record; for every 'withheld' id, whether a page carries it and whether it is hidden at load.

    python3 scripts/anatomy/q464/superseded_check_q464.py build/q309/viewer_base_female [build/q309/viewer_zan_atlas]
Prints one line per id and SUPERSEDED_CHECK_OK / SUPERSEDED_CHECK_FAIL n (a failure = a listed shape whose replacement is missing on a page
that would remove it, or a removal of a shape the page does not hide).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q219"))
import geomlib as GL  # noqa: E402


def table():
    js = (REPO / "viewer/q300/superseded.js").read_text(encoding="utf-8")
    sup = {m.group(1): re.findall(r'"([^"]+)"', m.group(2)) for m in re.finditer(r'"([a-z0-9_]+)":\s*\{by:\[([^\]]*)\]', js)}
    wh = set(re.findall(r'"([a-z0-9_]+)":\s*\{kind:', js))      # withheld and (Q506) deleted entries
    for p in re.findall(r'\["(lactiferous_ducts_)", "(breast_suspensory_ligaments_)"\]', js):      # Q508: areola_ / nipple_ restored
        for q in p:
            wh |= {q + "l", q + "r"}
    return sup, wh


def main():
    sup, wh = table()
    bad = 0
    for d in [Path(a) for a in sys.argv[1:]]:
        html = sorted(d.glob("atlas_viewer*.html"))[0]
        D = GL.load_zan(html)
        t = html.read_text(encoding="utf-8"); i = t.index("__ANATOMY_MANIFEST__={") + len("__ANATOMY_MANIFEST__=")
        man, _ = json.JSONDecoder().raw_decode(t, i)
        hd = {m["id"] for m in man["meshes"] if m.get("hd")}
        print(f"== {d.name}: {len(D)} meshes")
        for k, by in sup.items():
            if k not in D:
                print(f"  -    {k}: not on this page"); continue
            have = all(b in D for b in by)
            if not have:
                print(f"  keep {k}: replacement {by} not on this page -> not removed here"); continue
            va = np.asarray(D[k]["v"]); vb = np.vstack([np.asarray(D[b]["v"]) for b in by])
            dist, _ = cKDTree(vb).query(va)
            flag = "" if hd is None else (" hd" if k in hd else " NOT-hd")
            if hd is not None and k not in hd:
                bad += 1
            print(f"  gone {k} -> {by}: nn median {np.median(dist):.1f} mm, max {dist.max():.1f} mm, centroid shift {np.linalg.norm(va.mean(0) - vb.mean(0)):.1f} mm{flag}")
        for k in sorted(wh):
            if k in D:
                print(f"  held {k}" + ("" if hd is None else (" (hd)" if k in hd else " (shown at load)")))
    print("SUPERSEDED_CHECK_OK" if not bad else f"SUPERSEDED_CHECK_FAIL {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
