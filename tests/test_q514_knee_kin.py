"""Q514: the knee's flexion-dependent glide (joint "kin": tibial internal rotation about a medial axis + roll-back) --
viewer/pose/pose.js (NMSKPoseCore.fk / kinG) against the python replicas (scripts/anatomy/q384/pose_replica_q384.py kin_G, used by the
offline verifiers, and scripts/anatomy/q241/fk.py kin_G); rest pose = identity; segment motion rigid; a rig without kin unchanged."""
import copy
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
for _p in ("q241", "q384", "q394"):
    sys.path.insert(0, str(REPO / "scripts/anatomy" / _p))
import fk as FK  # noqa: E402
import pose_replica_q384 as PR  # noqa: E402

HARNESS = r"""
const fs = require('fs');
const C = new Function(fs.readFileSync(process.argv[1], 'utf8') + '; return NMSKPoseCore;')();
const job = JSON.parse(fs.readFileSync(0, 'utf8'));
const P = C.prepare(job.rig);
const out = job.poses.map(function(pp){ const pose = C.defaultPose(P); for (const k in pp) pose.j[k] = pp[k]; const M = []; C.fk(P, pose, M); return M.map(function(m){ return Array.from(m); }); });
console.log(JSON.stringify(out));
"""
KIN = dict(q=[0.0, 10.0, 45.0, 90.0, 120.0, 140.0], rot=[0.0, 5.0, 6.0, 14.0, 20.0, 22.0], ap=[0.0, 0.0, 0.0, 0.0, 0.0, 3.0])


def rig_with_kin():
    rig = json.loads((REPO / "data/anatomy/pose_rig_base_m.json").read_text(encoding="utf-8"))["rig"]
    rig = {k: v for k, v in rig.items() if k not in ("skin", "rigid")}
    for j in rig["joints"]:
        if j["id"] in ("knee_r", "knee_l") and "kin" not in j:
            sg = 1.0 if j["c"][0] > 0 else -1.0
            j["kin"] = dict(KIN, p=[j["c"][0] - 20 * sg, j["c"][1] - 5.0, j["c"][2] - 10.0], u=[0.0, -sg, 0.0], f=[0.0, 0.0, 1.0])
    return rig


POSES = [{}, {"knee_r": [90.0], "knee_l": [130.0]}, {"knee_r": [5.0], "knee_l": [140.0]}, {"knee_r": [0.0], "knee_l": [60.0]}]


@pytest.mark.skipif(NODE is None, reason="node not installed")
def test_js_matches_python_replica():
    rig = rig_with_kin()
    p = subprocess.run([NODE, "-e", HARNESS, str(REPO / "viewer/pose/pose.js")], input=json.dumps({"rig": rig, "poses": POSES}),
                       capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, p.stderr
    js = json.loads(p.stdout.strip().splitlines()[-1])
    jid = {j["id"]: j for j in rig["joints"]}
    for pp, mj in zip(POSES, js):
        M = PR.fk(rig, {k: {jid[k]["dof"][0]["k"]: v[0]} for k, v in pp.items()})
        for s, m in enumerate(mj):
            assert np.abs(np.array(m).reshape(3, 4) - M[s][:3, :]).max() < 1e-9, (pp, s)


def test_rest_identity_rigid_and_q241_agrees():
    rig = rig_with_kin()
    for j in (x for x in rig["joints"] if "kin" in x):
        q0 = j["dof"][0]["q0"]
        assert np.allclose(PR.kin_G(j, [q0]), np.eye(4))
        assert np.allclose(FK.kin_G(j, [q0]), np.eye(4))
        for q in (10.0, 77.0, 140.0):
            G1, G2 = PR.kin_G(j, [q]), FK.kin_G(j, [q])
            assert np.allclose(G1, G2)
            assert np.allclose(G1[:3, :3] @ G1[:3, :3].T, np.eye(3)) and abs(np.linalg.det(G1[:3, :3]) - 1) < 1e-12
    M0 = PR.fk(rig, {})
    assert all(np.allclose(m, np.eye(4)) for m in M0)


def test_rig_without_kin_unchanged():
    rig = rig_with_kin(); bare = copy.deepcopy(rig)
    for j in bare["joints"]:
        j.pop("kin", None)
    M = PR.fk(bare, {"knee_r": {"flex": 90.0}})
    tib = [i for i, s in enumerate(bare["segs"]) if s[0] == "tib_r"][0]
    j = {x["id"]: x for x in bare["joints"]}["knee_r"]
    c = np.array(j["c"]); R = PR.rot(j["dof"][0]["a"], 90.0 - j["dof"][0]["q0"])
    assert np.allclose(M[tib][:3, :3], R) and np.allclose(M[tib][:3, 3], c - R @ c)
