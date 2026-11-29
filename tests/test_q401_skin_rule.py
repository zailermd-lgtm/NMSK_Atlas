"""Q401: the skin-fold guard (a rigid turn is not a fold, a turned-over face is), and the round's decision as data: the skin rule
was measured and NOT adopted, so the published rigs carry no Q401 entries while the variant file records why."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts" / "anatomy" / "q401"))


def grid(n=6, h=5.0):
    xs, ys = np.meshgrid(np.arange(n) * h, np.arange(n) * h)
    V = np.c_[xs.ravel(), ys.ravel(), np.zeros(n * n)]
    F = []
    for i in range(n - 1):
        for j in range(n - 1):
            a = i * n + j
            F += [[a, a + 1, a + n], [a + 1, a + n + 1, a + n]]
    return V, np.array(F)


def test_rigid_turn_is_not_a_fold_and_a_turned_face_is():
    S = pytest.importorskip("skin_stretch_q401")
    V, F = grid()
    c, s = np.cos(1.2), np.sin(1.2)
    Rm = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    assert S.flips(V, V @ Rm.T + 7.0, F) == 0
    V2 = V.copy()
    V2[14, 2] = 0.0; V2[14, :2] = V[14, :2] + np.array([12.0, 12.0])    # one vertex dragged across its neighbours
    assert S.flips(V, V2, F) > 0


def test_decision_recorded_and_rigs_unchanged():
    f = REPO / "data" / "derived" / "Q401_skin_variants.json"
    if not f.exists():
        pytest.skip("Q401 variant file not present")
    d = json.loads(f.read_text())
    m = d["viewer_zan_atlas"]["full_verifier_t3_g1"]
    assert m["worse_than_q400"] and "NOT adopted" in m["verdict"]
    for key in ("base_m", "base_f"):
        rig = json.loads((REPO / "data" / "anatomy" / f"pose_rig_{key}.json").read_text())["rig"]
        assert "q401" not in rig
