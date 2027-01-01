#!/usr/bin/env python3
"""Q562: scan of a posed page for torn sheets (tear_lib_q562): every shoulder direction, or every other joint over its range.

    python3 scripts/anatomy/q562/scan_tears_q562.py base_m|base_f --page-dir DIR --rig RIG.json --set shoulder|others --json OUT"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tear_lib_q562 as T  # noqa: E402


def other_poses(pg):
    P = {}
    for j in pg.rig["joints"]:
        if j.get("driven") or j["id"].startswith("shoulder"):
            continue
        for d in j["dof"]:
            for v in (d["lo"], d["hi"]) if "driver" not in d else ():
                P["%s.%s=%g" % (j["id"], d["k"], v)] = {j["id"]: {d["k"]: v}}
    for r in pg.rig["regions"]:
        for k, d in enumerate(r["dof"]):
            for v in (d["lo"], d["hi"]):
                q = [0.0] * len(r["dof"]); q[k] = v
                P["%s.%s=%g" % (r["id"], d["k"], v)] = {"regions": {r["id"]: q}}
    P["trunk_side"] = {"regions": {"lumbar": [0, 20, 5], "thoracic": [-10, 20, 20]}}
    return P


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("key"); ap.add_argument("--page-dir", required=True); ap.add_argument("--rig", required=True)
    ap.add_argument("--set", default="shoulder"); ap.add_argument("--json", required=True); ap.add_argument("--top", type=int, default=25)
    a = ap.parse_args(argv)
    pg = T.Page(a.key, a.page_dir, a.rig)
    if a.set == "shoulder":
        poses = {"%s_%s" % (n, s): {"shoulder_" + s: q} for s in "rl" for n, q in T.shoulder_poses().items()}
    else:
        poses = other_poses(pg)
    import numpy as np
    res = []; ids = pg.skinned(); rest = pg.fk({})
    for n, q in poses.items():
        M = pg.fk(q)
        mv = {k for k in range(len(M)) if not np.allclose(M[k], rest[k], atol=1e-9)}
        for i in ids:
            o = pg.W[i]
            if i not in M.cor and not np.isin(o[1], list(mv)).any():
                continue
            t = pg.tear(i, pg.posed(i, M)); t.pop("faces")
            if t["n"] or t["rmax"] > 3:
                res.append(dict(pose=n, id=pg.S[i]["id"], sys=pg.S[i]["sys"], **{k: round(v, 2) for k, v in t.items()}))
    Path(a.json).write_text(json.dumps(res))
    by = {}
    for r in res:
        by.setdefault(r["id"], []).append(r)
    rank = sorted(by, key=lambda k: -max(r["area"] for r in by[k]))[:a.top]
    print("%s %s: %d poses, %d (pose, mesh) pairs with torn triangles" % (a.key, a.set, len(poses), sum(r["n"] > 0 for r in res)))
    for k in rank:
        w = max(by[k], key=lambda r: r["area"])
        if w["n"]:
            print("  %-58s %-8s torn in %2d poses; worst %-18s %8.0f mm2 %5d tri, edge +%.0f mm, x%.1f" % (k, w["sys"], sum(r["n"] > 0 for r in by[k]), w["pose"], w["area"], w["n"], w["grow"], w["rmax"]))


if __name__ == "__main__":
    main()
