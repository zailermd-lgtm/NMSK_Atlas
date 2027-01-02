#!/usr/bin/env python3
"""Q544: pose-rig weights of the nerves moved by patch_nerves_q544.py. Runs on any later rig of the same page (same structure order and vertex counts).

    python3 scripts/anatomy/q544/patch_rig_q544.py --rig IN.json --before <page dir before Q544> --after <page dir after Q544> --out OUT.json

Only the structures that carry a Q544 badge change; every other structure keeps its weight bytes (their offsets move, the blob stays without gaps). Refuses a second run.
Rule (a display rule, as Q392's; no anatomy source):
 - brachial roots and trunks: a vertex moves with what lies next to it -- inverse-square mean of the KNN = 4 nearest vertices of the two scalenes, the
   cervical vertebrae, T1, T2 and the first rib; along a trunk this fades from 3 to 15 mm away from them into the weights the trunk had (divisions stay joined);
 - a lumbar root that was laid again: the same from psoas major, the lumbar vertebrae and the femoral / obturator nerve it joins (it was rigid with one vertebra);
 - L1 root, iliohypogastric link, genitofemoral nerve (moved by a few mm): each vertex keeps its weights.
All are stored with every vertex a control vertex, so the viewer shows exactly these weights."""
from __future__ import annotations

import argparse
import base64
import json
import sys
import zlib
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "q388"), str(HERE.parent / "q392")]
import lib388 as L  # noqa: E402
from rig_weights_q392 import KNN, decode, dense_controls, encode_all, parse_skin, quant3  # noqa: E402

TAG = "Q544"
SPINE = ["zan_vertebra_c%d" % i for i in range(3, 8)] + ["zan_vertebra_t1", "zan_vertebra_t2"]


def patch(src, B, A):
    rig = src["rig"]; ids = list(A.meta)
    if "q544" in rig:
        raise SystemExit("Q544_REFUSED: this rig already carries q544")
    if ids != list(B.meta) or rig["count"] != len(ids):
        raise SystemExit("Q544_REFUSED: the pages and the rig do not list the same structures")
    new = [k for k in ids if TAG in (A.meta[k]["rec"].get("procedural_badge") or "")]
    if not new or any(TAG in (B.meta[k]["rec"].get("procedural_badge") or "") for k in new):
        raise SystemExit("Q544_REFUSED: --before must be the page without, --after the page with the Q544 nerves")
    blob = zlib.decompress(base64.b64decode(src["weights_zlib_b64"])); nseg = len(rig["segs"]); at = {k: n for n, k in enumerate(ids)}
    skin = {e[0]: e for e in rig["skin"]}; rigid = {n: seg for seg, ns in rig["rigid"] for n in ns}

    def old(k):
        n = at[k]; V = B[k]["V"].astype(float)
        if len(V) != rig["nv"][n]:
            raise SystemExit(f"Q544_REFUSED: {k}: {len(V)} vertices, the rig has {rig['nv'][n]}")
        if n in rigid:
            W = np.zeros((len(V), nseg)); W[:, rigid[n]] = 1.0; return W
        c, pi, wq, _ = parse_skin(skin[n], blob); return decode(V, c, dense_controls(pi, wq, skin[n][3], nseg))

    def near(donors, P):
        donors = [k for k in donors if k in A]; kd = cKDTree(np.vstack([A[k]["V"] for k in donors])); D = np.vstack([old(k) for k in donors])
        d, i = kd.query(P, k=KNN); d = np.maximum(d, 1e-3); w = 1.0 / (d * d); w /= w.sum(1, keepdims=True)
        return (D[i] * w[:, :, None]).sum(1), d[:, 0]

    out, log = {}, {}
    for k in new:
        s = k[-1]; P = A[k]["V"].astype(float)
        if "roots_of_brachial" in k or "brachial_trunk" in k:
            W, d = near([f"scalenus_anterior_{s}", f"scalenus_medius_{s}", f"zan_first_rib_{s}"] + SPINE, P); how = "neighbours"
            if "trunk" in k:
                f = np.clip(1 - (d - 3.0) / 12.0, 0, 1); f = (f * f * (3 - 2 * f))[:, None]; W = f * W + (1 - f) * old(k); how = "neighbours, fading into its own"
        elif at[k] in rigid or np.linalg.norm(P - B[k]["V"], axis=1).max() > 10.0:
            W, d = near([f"zan_psoas_major_{s}", f"femoral_n_{s}", f"obturator_n_{s}"] + ["zan_vertebra_l%d" % i for i in range(1, 6)], P); how = "neighbours"
        else:
            W = old(k); how = "kept"
        top, q = quant3(W); R = np.zeros_like(W); np.put_along_axis(R, top, q / 255.0, 1); out[at[k]] = R; log[k] = how
    # the blob again in the order of the skin list, without gaps (tests/test_q241_rig.py); every other structure keeps its bytes
    chunks, off, rows = [], 0, []
    for n in [e[0] for e in rig["skin"]] + sorted(n for n in out if n not in skin):
        if n in out:
            pal, K, b = encode_all(out[n]); row = [n, len(out[n]), K, pal, off, len(out[n])]
        else:
            e = skin[n]; b = blob[e[4]:e[4] + parse_skin(e, blob)[3]]; row = [n, e[1], e[2], e[3], off, e[5]]
        rows.append(row); chunks.append(b); off += len(b)
    blob2 = b"".join(chunks); rig2 = dict(rig); rig2["skin"] = rows; skin2 = {r[0]: r for r in rows}
    rig2["rigid"] = [[seg, [n for n in ns if n not in out]] for seg, ns in rig["rigid"]]; rig2["rigid"] = [r for r in rig2["rigid"] if r[1]]
    rig2["q544"] = dict(rule="nerve roots moved by Q544 follow their neighbours in the pose (scripts/anatomy/q544/patch_rig_q544.py)", structures=log)
    for n, W in out.items():
        c, pi, wq, _ = parse_skin(skin2[n], blob2); V = A[ids[n]]["V"].astype(float)
        if np.abs(decode(V, c, dense_controls(pi, wq, skin2[n][3], nseg)) - W).max() > 1.5 / 255:
            raise SystemExit(f"Q544_REFUSED: {ids[n]}: the stored weights do not read back")
    res = dict(src); res["rig"] = rig2; res["weights_zlib_b64"] = base64.b64encode(zlib.compress(blob2, 9)).decode("ascii")
    return res, log


def main(argv=None):
    ap = argparse.ArgumentParser()
    for a in ("--rig", "--before", "--after", "--out"):
        ap.add_argument(a, required=True)
    a = ap.parse_args(argv); t = Path(a.rig).read_text(encoding="utf-8"); res, log = patch(json.loads(t), L.LazyPage(a.before), L.LazyPage(a.after))
    nl = "\n" if t.endswith("\n") else ""
    Path(a.out).write_text(json.dumps(res, separators=(",", ":"), ensure_ascii=False) + nl, encoding="utf-8")
    for k, v in log.items():
        print("  ", k, "--", v)
    print(f"Q544_RIG_OK {len(log)} structures -> {a.out}")


if __name__ == "__main__":
    main()
