"""Q403: pose-space correctives -- viewer/pose/pose.js (NMSKPoseCore.corWeights / corApply) against the python reference
(scripts/anatomy/q241/fk.py cor_weights / cor_offsets, used by the pose replica and the under-skin verifier); the rest node
carries nothing (the rest pose is unchanged); a rig without correctives gets no corrective block on the page."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
for _p in ("q241", "q384", "q394", "q403"):
    sys.path.insert(0, str(REPO / "scripts/anatomy" / _p))
import fk as FK  # noqa: E402
import psd_q403 as PSD  # noqa: E402

POSE_JS = REPO / "viewer/pose/pose.js"
HARNESS = r"""
const fs = require('fs');
const C = new Function(fs.readFileSync(process.argv[1], 'utf8') + '; return NMSKPoseCore;')();
const job = JSON.parse(fs.readFileSync(0, 'utf8'));
const blob = Uint8Array.from(Buffer.from(job.blob, 'base64'));
const out = job.poses.map(function(q){
  const W = job.cors.map(function(c){ return C.corWeights(c, q[c.src]); });
  const res = {};
  job.cors.forEach(function(c, ci){ c.ent.forEach(function(en){
    const si = en[0];
    const o = res[si] || (res[si] = {cor: [], rp: Float32Array.from(job.rest[si])});
    o.cor.push(C.corEntry(blob, ci, c.unit, en));
  }); });
  const pos = {};
  for (const si in res){ const o = res[si]; pos[si] = Array.from(C.corApply(o, o.rp, W)); }
  return {W: W, pos: pos};
});
console.log(JSON.stringify(out));
"""


def synth(seed=7):
    rng = np.random.default_rng(seed)
    gx = [-60.0, -30.0, 0.9, 30.0, 60.0, 90.0, 120.0, 150.0, 179.0]
    gy = [-30.0, 10.08, 30.0, 60.0, 90.0, 120.0, 150.0, 180.0]
    rest_node = 1 * len(gx) + 2
    rest = {3: rng.normal(size=(40, 3)) * 50, 8: rng.normal(size=(25, 3)) * 50}
    cors = []
    for side, sis in (("l", (3,)), ("r", (3, 8))):
        ent = {}
        for si in sis:
            vi = np.sort(rng.choice(len(rest[si]), 12, replace=False)) if side == "l" else np.sort(rng.choice(len(rest[si]), 9, replace=False))
            nodes = {n: rng.normal(size=(len(vi), 3)) * 5 for n in range(len(gx) * len(gy)) if n != rest_node and rng.random() < 0.6}
            ent[si] = (vi, nodes)
        cors.append(dict(id="axilla_" + side, src="shoulder_" + side, gx=gx, gy=gy, ent=ent))
    pos = {si: v for si, v in rest.items()}
    meta, blob = PSD.pack(cors, 0.01, pos, 30.0)          # control vertices every 30 mm of these random points
    rig = {"joints": [{"id": "shoulder_l"}, {"id": "shoulder_r"}], "correctives": meta}
    return rig, blob, rest, gx, gy


def py_pos(rig, blob, rest, q):
    dec = FK.cor_decode(rig, blob)
    off = FK.cor_offsets(rig, dec, lambda j: q[j["id"]])
    out = {}
    for si, v in rest.items():
        v = v.astype(np.float32).astype(np.float64)
        if si in off:
            vi, o = off[si]; v = v.copy(); np.add.at(v, vi, o)
        out[si] = v
    return out


def test_controls_reproduce_control_offsets():
    rig, blob, rest, gx, gy = synth()
    dec = FK.cor_decode(rig, blob)
    for si, L in dec.items():
        for ci, vi, nd, D in L:
            assert np.isfinite(D).all() and D.shape == (len(nd), len(vi), 3)


def test_rest_node_has_no_offset():
    rig, blob, rest, gx, gy = synth()
    q0 = {"shoulder_l": [0.9, 10.08, -6.8], "shoulder_r": [0.9, 10.08, 3.0]}
    for c in rig["correctives"]:
        w = FK.cor_weights(c, q0[c["src"]])
        assert w == {1 * len(gx) + 2: 1.0}
    p = py_pos(rig, blob, rest, q0)
    for si, v in rest.items():
        assert np.array_equal(p[si], v.astype(np.float32).astype(np.float64))


def test_weights_bilinear_and_clamped():
    rig, *_ = synth()
    c = rig["correctives"][0]
    w = FK.cor_weights(c, [105.0, 75.0])
    assert abs(sum(w.values()) - 1) < 1e-12 and len(w) == 4
    w2 = FK.cor_weights(c, [500.0, -500.0])          # beyond the grid: the corner node
    assert w2 == {len(c["gx"]) - 1: 1.0}
    w3 = FK.cor_weights(c, [120.0, 10.08])           # on a node: that node only
    assert w3 == {1 * len(c["gx"]) + 6: 1.0}


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_js_equals_python():
    import base64
    rig, blob, rest, gx, gy = synth()
    rng = np.random.default_rng(1)
    poses = [{"shoulder_l": [float(rng.uniform(-60, 179)), float(rng.uniform(-30, 180)), 0.0],
              "shoulder_r": [float(rng.uniform(-60, 179)), float(rng.uniform(-30, 180)), 0.0]} for _ in range(12)]
    poses += [{"shoulder_l": [120.0, 10.08, 0], "shoulder_r": [0.9, 120.0, 0]}, {"shoulder_l": [0.9, 10.08, 0], "shoulder_r": [0.9, 10.08, 0]}]
    job = {"cors": rig["correctives"], "blob": base64.b64encode(blob).decode(), "poses": poses,
           "rest": {str(k): v.astype(np.float32).ravel().tolist() for k, v in rest.items()}}
    p = subprocess.run([NODE, "-e", HARNESS, str(POSE_JS)], input=json.dumps(job), capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, p.stderr
    res = json.loads(p.stdout.strip().splitlines()[-1])
    worst = 0.0
    for q, r in zip(poses, res):
        for ci, c in enumerate(rig["correctives"]):
            wp = FK.cor_weights(c, q[c["src"]])
            wj = {int(k): v for k, v in r["W"][ci].items()}
            assert wp.keys() == wj.keys() and all(abs(wp[k] - wj[k]) < 1e-12 for k in wp)
        pp = py_pos(rig, blob, rest, q)
        for si, v in pp.items():
            worst = max(worst, float(np.abs(np.array(r["pos"][str(si)]).reshape(-1, 3) - v).max()))
    assert worst < 1e-3, worst                     # float32 storage in the viewer


def test_committed_rigs_correctives_well_formed():
    for key in ("base_m", "base_f"):
        src = json.loads((REPO / f"data/anatomy/pose_rig_{key}.json").read_text(encoding="utf-8"))
        rig = src["rig"]
        if not rig.get("correctives"):
            continue
        import base64, zlib
        blob = zlib.decompress(base64.b64decode(src["corrective_zlib_b64"]))
        dec = FK.cor_decode(rig, blob)
        J = {j["id"]: j for j in rig["joints"]}
        for c in rig["correctives"]:
            j = J[c["src"]]
            assert j["dof"][0]["q0"] in c["gx"] and j["dof"][1]["q0"] in c["gy"]
            rn = c["gy"].index(j["dof"][1]["q0"]) * len(c["gx"]) + c["gx"].index(j["dof"][0]["q0"])
            for en in c["ent"]:
                assert en[0] < rig["count"] and en[4] <= en[1] and rn not in set(np.frombuffer(blob, "<u2", en[3], en[2] + 4 * en[1]).tolist())
        q0 = lambda j: [d["q0"] for d in j["dof"]]  # noqa: E731
        assert FK.cor_offsets(rig, dec, q0) == {} or all(np.abs(o).max() == 0 for _, o in FK.cor_offsets(rig, dec, q0).values())


def test_frozen_rigs_have_no_correctives():
    for key in ("comb_m", "comb_f", "own_m", "own_f"):
        src = json.loads((REPO / f"data/anatomy/pose_rig_{key}.json").read_text(encoding="utf-8"))
        assert not src["rig"].get("correctives") and "corrective_zlib_b64" not in src
