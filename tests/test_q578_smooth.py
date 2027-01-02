"""Q578: the share field between attachments (scripts/anatomy/q578/share_q578.py), and what the rule left in the committed rigs."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]
for p in ("q578", "q562", "q241"):
    sys.path.insert(0, str(REPO / "scripts/anatomy" / p))
import render_q578 as RD  # noqa: E402
import share_q578 as SH  # noqa: E402


class Strip:
    """a flat strip of 41 x 5 vertices, 5 mm apart"""
    def __init__(self):
        x, y = np.meshgrid(np.arange(41), np.arange(5), indexing="ij"); self.v = np.c_[x.ravel(), y.ravel(), 0 * x.ravel()] * 5.0; self.n = len(self.v); k = np.arange(self.n).reshape(41, 5)
        self.e = np.vstack([np.c_[k[:-1].ravel(), k[1:].ravel()], np.c_[k[:, :-1].ravel(), k[:, 1:].ravel()]]); self.l = np.linalg.norm(self.v[self.e[:, 0]] - self.v[self.e[:, 1]], axis=1)


def test_field_holds_attachments_and_spreads_the_stretch():
    m = Strip(); a, b = np.where(m.v[:, 0] == 0)[0], np.where(m.v[:, 0] == 200)[0]; held = np.r_[a, b]; val = np.r_[np.zeros(len(a)), np.ones(len(b))]
    s = SH.field(m, np.full(m.n, 100.0), held, val)
    assert np.array_equal(s[held], val) and s.min() >= 0 and s.max() <= 1
    step = np.abs(s[m.e[:, 0]] - s[m.e[:, 1]]); assert step.max() < 1.3 / 40                      # a jump would be 1; even is 1 / 40
    r = np.where(m.v[:, 0] < 100, 50.0, 150.0); s = SH.field(m, r, held, val); g = np.abs(s[m.e[:, 0]] - s[m.e[:, 1]])
    x = m.v[m.e[:, 0], 0]; assert g[x < 90].max() > 2 * g[x > 110].max()                         # less change where the path is long


def test_field_limits_are_kept_where_they_cost_little():
    m = Strip(); a, b = np.where(m.v[:, 0] == 0)[0], np.where(m.v[:, 0] == 200)[0]; lo = np.where(m.v[:, 0] > 100, 0.7, 0.0)
    s = SH.field(m, np.full(m.n, 100.0), np.r_[a, b], np.r_[np.zeros(len(a)), np.ones(len(b))], lo=lo); assert s[m.v[:, 0] == 105].min() > 0.6


def test_render_sees_the_layer_in_front():
    q = lambda w, z: np.array([[-w, -w, z], [w, -w, z], [w, w, z], [-w, w, z]], float); f = np.array([[0, 1, 2], [0, 2, 3]])  # noqa: E731
    P = [(0, q(30, 0), f), (1, q(10, 5), f)]; ids, _ = RD.draw(P, RD.view(0), ((0, 0, 0), 40), 1.0); assert abs((ids == 1).sum() - 400) <= 40 and abs((ids == 0).sum() - 3200) <= 120
    ids, _ = RD.draw(P, RD.view(180), ((0, 0, 0), 40), 1.0); assert not (ids == 1).any()           # from behind the big one hides it


@pytest.mark.parametrize("key", ["base_m", "base_f"])
def test_rig_carries_the_rule(key):
    r = json.loads((REPO / ("data/anatomy/pose_rig_%s.json" % key)).read_text(encoding="utf-8"))["rig"]; q = r["q578"]; ix = set(q["indices"])
    assert len(ix) == len(q["structures"]) >= 60 and q["torn_mm2"] < 30000
    new = [c for c in r["correctives"] if c["id"].endswith("_q578")]; assert [c["src"] for c in new] == ["hip_l", "hip_r"]
    assert all(e[0] in ix for c in new for e in c["ent"]) and all(c["gx"] == sorted(c["gx"]) for c in new)
