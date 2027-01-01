"""Q562: muscle carriers (helper segments with a tabulated motion) -- viewer/pose/pose.js carrierX against scripts/anatomy/q241/fk.py
carrier_X and the pose replica, on the committed rigs; rest = identity; the table is taken at its nodes."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_q402_helper import FK, NODE, REPO, js_fk, poses_for, rig_of  # noqa: E402

pytestmark = pytest.mark.skipif(NODE is None, reason="node not installed")


@pytest.mark.parametrize("key", ["base_m", "base_f"])
def test_carriers_match_python_and_rest_is_identity(key):
    import pose_replica_q384 as PR
    rig = rig_of(key); car = [h for h in rig["helpers"] if h.get("x")]
    assert len(car) == rig["q562"]["carriers"] > 0
    r, poses = poses_for(rig); got = js_fk(REPO / "viewer/pose/pose.js", rig, poses); seg = [h["seg"] for h in car]
    for p, g in zip(poses, got):
        E = FK.fk(r, p); G = np.asarray(g).reshape(-1, 3, 4)
        assert max(np.abs(G[s] - E[s][:3]).max() for s in seg) < 1e-7
    assert np.abs(np.asarray(got[0]).reshape(-1, 3, 4)[seg] - np.eye(4)[:3]).max() < 1e-9
    P = {"shoulder_r": {"flex": 70.0, "abd": 40.0, "rot": 20.0}}                        # the replica the verifiers pose with
    q = FK.default_pose(r)
    for j in r["joints"]:
        if j["id"] in P:
            q["joints"][j["id"]] = [P[j["id"]].get(d["k"], d["q0"]) for d in j["dof"]]
    A, B = PR.fk(dict(rig), P), FK.fk(r, q)
    assert max(np.abs(np.asarray(A[s]) - B[s]).max() for s in seg) < 1e-9


@pytest.mark.parametrize("key", ["base_m", "base_f"])
def test_carrier_tables(key):
    rig = rig_of(key); J = {j["id"]: j for j in rig["joints"]}
    for h in rig["helpers"]:
        x = h.get("x")
        if not x:
            continue
        nx = len(x["gx"]); assert len(x["t"]) == 6 * nx * len(x["gy"])
        q0 = [d["q0"] for d in J[h["src"]]["dof"]]
        n0 = x["gy"].index(q0[1]) * nx + x["gx"].index(q0[0])
        assert not any(x["t"][6 * n0:6 * n0 + 6])                                        # nothing moves at rest
        q = [x["gx"][3], x["gy"][1], 0.0]; X = FK.carrier_X(h, q); t = np.array(x["t"][6 * (nx + 3):6 * (nx + 3) + 6], float) * x["u"]
        p = np.array(x["p"]); assert np.allclose(X[:3, :3] @ p + X[:3, 3], p + t[3:])   # the carrier's point moves by the tabulated shift
