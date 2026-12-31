#!/usr/bin/env python3
"""Q529: pose-rig entries for the Q529 structures (scripts/anatomy/q529/build_q529.py), Q392 weighting rule.

    python3 scripts/anatomy/q529/rig_q529.py --rig data/anatomy/pose_rig_base_m.json --before build/q309/viewer_zan_atlas \
        --after $Q/src/viewer_zan_atlas --build-report $Q/logs/build_base_m.json --out $Q/rig/pose_rig_base_m.json

Rule (a display rule, Q392's; no anatomy source): vertices that did not move keep the weights the viewer gave them before (decoded
at their rest position) -- the posterior femoral cutaneous nerve's kept vertices and the vertices split off into the posterior
cutaneous nerve of the forearm; every vertex of a NEW tube (the lumbar roots) takes the inverse-square average of the decoded
weights of the KNN=4 nearest vertices of the page's other nerves, then the 3 largest influences renormalised. Changed and new
structures are encoded with every vertex a control vertex (exact). Their pose-space corrective entries (Q478 glide at elbow / hip)
follow their vertices (index remapped; an entry whose vertices fall in both pieces is refused). New structures are appended
(existing indices unchanged). Checked: the new page's vertex counts equal the rig's `nv`; round trip of the re-encoded weights.
"""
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
sys.path.insert(0, str(HERE.parent / "q388"))
sys.path.insert(0, str(HERE.parent / "q392"))
import lib388 as L  # noqa: E402
from rig_weights_q392 import parse_skin, dense_controls, decode, quant3, encode_all, KNN  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--rig", required=True)
    ap.add_argument("--before", required=True)
    ap.add_argument("--after", required=True)
    ap.add_argument("--build-report", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    src = json.loads(Path(a.rig).read_text(encoding="utf-8"))
    rig = src["rig"]
    blob = zlib.decompress(base64.b64decode(src["weights_zlib_b64"]))
    cblob = bytearray(zlib.decompress(base64.b64decode(src["corrective_zlib_b64"]))) if src.get("corrective_zlib_b64") else None
    rep = json.loads(Path(a.build_report).read_text())
    B, A = L.LazyPage(a.before), L.LazyPage(a.after)
    idsB, idsA = list(B.meta), list(A.meta)
    assert rig["count"] == len(idsB) and idsA[:len(idsB)] == idsB, "page order differs from the rig's"
    new_ids = idsA[len(idsB):]
    nseg = len(rig["segs"])
    skin = {e[0]: e for e in rig["skin"]}
    segname = [s[0] for s in rig["segs"]]
    # decoded weights of every skinned nerve at its old rest position
    W = {}
    for n, k in enumerate(idsB):
        if B.meta[k]["sys"] != "nerve" or n not in skin:
            continue
        assert len(B[k]["V"]) == rig["nv"][n]
        ctrl, pi, wq, _ = parse_skin(skin[n], blob)
        W[n] = decode(B[k]["V"].astype(float), ctrl, dense_controls(pi, wq, skin[n][3], nseg))
    pf_n = {s: idsB.index(f"posterior_femoral_cutaneous_n_{s}") for s in "rl"}
    changed, report = {}, {}
    # 1. split: kept / forearm pieces keep their decoded weights
    for s in "rl":
        n = pf_n[s]
        keep = np.array(rep["pfcn"][f"posterior_femoral_cutaneous_n_{s}"]["kept_vertex_index"], int)
        fore = np.array(rep["pfcn"][f"posterior_cutaneous_n_forearm_{s}"]["source_vertex_index"], int)
        Vb = B[idsB[n]]["V"].astype(float)
        assert np.abs(A[idsB[n]]["V"] - Vb[keep]).max() < 0.05, "kept PFCN vertices moved"
        nf = idsA.index(f"posterior_cutaneous_n_forearm_{s}")
        assert np.abs(A[idsA[nf]]["V"] - Vb[fore]).max() < 0.05, "forearm piece vertices moved"
        changed[n] = W[n][keep]
        changed[nf] = W[n][fore]
        dom = np.bincount(np.argmax(W[n][fore], 1), minlength=nseg)
        report[idsA[nf]] = dict(rule="kept decoded weights (vertices unmoved)", vertices=int(len(fore)),
                                dominant_segments={segname[i]: int(c) for i, c in enumerate(dom) if c})
        report[idsB[n]] = dict(rule="kept decoded weights (vertices unmoved)", vertices=int(len(keep)))
        # correctives
        if cblob is not None:
            for c in list(rig.get("correctives") or []) + list(rig.get("correctives_1d") or []):
                for e in c["ent"]:
                    if e[0] != n:
                        continue
                    vi = np.frombuffer(bytes(cblob[e[2]:e[2] + 4 * e[1]]), "<u4").astype(np.int64)
                    ink, inf = np.isin(vi, keep), np.isin(vi, fore)
                    if ink.all():
                        pos = {int(v): i for i, v in enumerate(keep)}; tgt = n
                    elif inf.all():
                        pos = {int(v): i for i, v in enumerate(fore)}; tgt = nf
                    else:
                        raise SystemExit(f"Q529_RIG_REFUSED: corrective {c['id']} spans both pieces of {idsB[n]}")
                    nv2 = np.array([pos[int(v)] for v in vi], "<u4")
                    cblob[e[2]:e[2] + 4 * e[1]] = nv2.tobytes()
                    e[0] = tgt
                    report.setdefault(idsA[tgt], {}).setdefault("correctives", []).append(c["id"])
    # 2. new tubes: KNN-4 inverse-square from the other nerves' vertices
    ref_P = np.vstack([B[idsB[n]]["V"].astype(float) for n in W])
    ref_W = np.vstack([W[n] for n in W])
    kd = cKDTree(ref_P)
    for k in new_ids:
        if k.startswith("posterior_cutaneous_n_forearm"):
            continue
        nn_ = idsA.index(k)
        P = A[k]["V"].astype(float)
        d, nn = kd.query(P, k=KNN)
        d = np.maximum(d, 1e-3); ww = 1.0 / (d * d); ww /= ww.sum(1, keepdims=True)
        R = (ref_W[nn] * ww[:, :, None]).sum(1)
        top, q = quant3(R)
        R2 = np.zeros_like(R); np.put_along_axis(R2, top, q / 255.0, 1)
        changed[nn_] = R2
        dom = np.bincount(np.argmax(R2, 1), minlength=nseg)
        report[k] = dict(rule="Q392 KNN-4 inverse-square from the nearest nerve vertices", vertices=int(len(P)),
                         nearest_donor_mm_max=round(float(d[:, 0].max()), 1),
                         dominant_segments={segname[i]: int(c) for i, c in enumerate(dom) if c})
    # 3. rebuild blob / skin / nv
    nv = list(rig["nv"])
    for n, k in enumerate(idsA):
        if n < len(nv):
            nv[n] = len(A[k]["V"]) if n in changed else nv[n]
        else:
            nv.append(len(A[k]["V"]))
    chunks, off, new_skin = [], 0, []
    for e in rig["skin"]:
        n = e[0]
        if n in changed:
            pal, K, b = encode_all(changed[n])
            new_skin.append([n, len(changed[n]), K, pal, off, len(changed[n])])
        else:
            _, _, _, ln = parse_skin(e, blob)
            b = blob[e[4]:e[4] + ln]
            new_skin.append([n, e[1], e[2], e[3], off, e[5]])
        chunks.append(b); off += len(b)
    for n in range(len(idsB), len(idsA)):
        pal, K, b = encode_all(changed[n])
        new_skin.append([n, len(changed[n]), K, pal, off, len(changed[n])])
        chunks.append(b); off += len(b)
    blob2 = b"".join(chunks)
    rig2 = dict(rig)
    rig2["skin"] = new_skin; rig2["nv"] = nv; rig2["count"] = len(idsA)
    assert nv == [len(A[k]["V"]) for k in idsA], "nv differs from the new page"
    rig2["q529"] = dict(rule=("Q392 weighting rule: unmoved vertices keep their decoded weights (posterior femoral cutaneous nerve split into "
                              "itself + the posterior cutaneous nerve of the forearm, correctives follow their vertices); new lumbar root tubes "
                              "take the KNN-4 inverse-square weights of the nearest nerve vertices (scripts/anatomy/q529/rig_q529.py)"),
                        structures=sorted(report))
    out = dict(src); out["rig"] = rig2
    out["weights_zlib_b64"] = base64.b64encode(zlib.compress(blob2, 9)).decode("ascii")
    if cblob is not None:
        out["corrective_zlib_b64"] = base64.b64encode(zlib.compress(bytes(cblob), 9)).decode("ascii")
    bad = 0
    for e in new_skin:
        if e[0] in changed:
            ctrl, pi, wq, _ = parse_skin(e, blob2)
            Wd = decode(A[idsA[e[0]]]["V"].astype(float), ctrl, dense_controls(pi, wq, e[3], nseg))
            bad += int(np.abs(Wd - changed[e[0]]).max() > 1.5 / 255)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    Path(a.out).with_suffix(".report.json").write_text(json.dumps(dict(structures=report, roundtrip_mismatch=bad), indent=1))
    print(f"Q529_RIG {'OK' if not bad else 'MISMATCH'}: {len(report)} structures -> {a.out}")
    for k, v in sorted(report.items()):
        print(" ", k, v)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
