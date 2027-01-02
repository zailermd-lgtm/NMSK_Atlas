"""Q544: nerve roots through the scalene gap, the male L3 root, the L1 join in psoas.

The tests on the pages need NMSK_Q544_ROOT (the output root of patch_nerves_q544.py), NMSK_Q544_BEFORE (its --src root) and, for the rig tests,
NMSK_Q544_RIGS (a directory with the patched pose_rig_base_m.json / pose_rig_base_f.json) and NMSK_Q544_RIGS_BEFORE. They are skipped without them."""
import base64
import json
import os
import sys
import zlib
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts/anatomy/q544"))
trimesh = pytest.importorskip("trimesh")
import brachial_q544 as BR  # noqa: E402
import lib544 as X  # noqa: E402
import lumbar_q544 as LU  # noqa: E402
import patch_nerves_q544 as P  # noqa: E402
import patch_rig_q544 as PR  # noqa: E402

ROOT, BEFORE, RIGS, RIGS0 = (os.environ.get(k) for k in ("NMSK_Q544_ROOT", "NMSK_Q544_BEFORE", "NMSK_Q544_RIGS", "NMSK_Q544_RIGS_BEFORE"))
pages = pytest.mark.skipif(not (ROOT and BEFORE), reason="set NMSK_Q544_ROOT and NMSK_Q544_BEFORE")
rigs = pytest.mark.skipif(not (ROOT and BEFORE and RIGS and RIGS0), reason="set NMSK_Q544_RIGS and NMSK_Q544_RIGS_BEFORE too")
PAGE = {"m": "viewer_zan_atlas", "f": "viewer_base_female"}


def box(lo, hi):
    b = trimesh.creation.box(bounds=[lo, hi]).subdivide().subdivide().subdivide(); return dict(V=np.asarray(b.vertices), F=np.asarray(b.faces))


def tube(C, r=1.0, seg=10):
    T = np.gradient(C, axis=0); V = []
    for c, t in zip(C, T):
        a = np.cross(t, [0, 0, 1.0]); a /= np.linalg.norm(a); b = np.cross(t, a); b /= np.linalg.norm(b); w = np.arange(seg) * 2 * np.pi / seg
        V.append(c + r * (np.cos(w)[:, None] * a + np.sin(w)[:, None] * b))
    return np.vstack(V + [C[:1], C[-1:]])


def test_signed_distance_and_path_go_round_a_block():
    m = box([-5, -5, -5], [5, 5, 5]); S = X.SDF([m], [-15, -15, -15], [15, 15, 15], 1.0)
    assert S.at([[0, 0, 0]])[0] < -3 and abs(S.at([[8, 0, 0]])[0] - 3) < 0.3
    ax = np.arange(-15, 16.0); G = np.stack(np.meshgrid(ax, ax, ax, indexing="ij"), -1).reshape(-1, 3)
    path = X.grid_path((1 + 50 * (S.at(G) < 1)).reshape(31, 31, 31), np.full(3, -15.0), 1.0, [-12, 0, 0], [12, 0, 0])
    C = X.relax(X.resample(path, 40), [(S, 30.0)], 1.0, 0.3)
    assert not X.inside(m, C).any() and np.allclose(C[[0, -1]], [[-12, 0, 0], [12, 0, 0]], atol=0.05)


def test_wall_keeps_the_gap_open_and_closes_both_outer_sides():
    sa, sm = box([20, 0, 5], [30, 40, 12]), box([20, 0, -12], [30, 40, -3])
    G = np.array([[25, 20, 1.0], [25, 20, 14.0], [25, 20, -15.0], [18, 20, 14.0], [18, 20, -6.0]])
    assert BR.between_wall(G, sa, sm, "r").tolist() == [False, True, True, True, False]
    sa, sm = (dict(V=m["V"] * [-1, 1, 1], F=m["F"][:, ::-1]) for m in (sa, sm))
    assert BR.between_wall(G * [-1, 1, 1], sa, sm, "l").tolist() == [False, True, True, True, False]


def test_carry_is_the_identity_on_the_same_course_and_slim_only_shrinks():
    C = np.c_[np.linspace(0, 30, 31), np.zeros(31), np.zeros(31)]; V = tube(C); V1, cen = X.carry(V, C, C)
    assert np.abs(V1 - V).max() < 1e-9
    wall = box([-5, 0.5, -5], [35, 6, 5]); V2, t = X.slim(V, cen, [wall])
    assert not X.inside(wall, V2).any() and (np.linalg.norm(V2 - cen, axis=1) <= np.linalg.norm(V - cen, axis=1) + 1e-9).all() and (t < 1).any() and (t == 1).any()


def test_a_stub_is_laid_out_with_its_own_rings():
    a = np.c_[np.linspace(0, 11, 10), np.zeros(10), np.zeros(10)]; b = np.c_[np.linspace(0, 25, 10), np.linspace(0, -12, 10), np.zeros(10)]
    V = LU.lay_rings(dict(V=tube(a)), b, 1.0); R = V[:100].reshape(10, 10, 3)
    assert np.allclose(R.mean(1), b, atol=1e-6) and np.allclose(np.linalg.norm(R - b[:, None], axis=2), 1.0) and np.allclose(V[100:], b[[0, -1]])


@pages
@pytest.mark.parametrize("p", PAGE.values())
def test_page_passes_and_the_old_page_fails(p):
    import verify_nerves_q544 as VN
    B = X.L.LazyPage(Path(BEFORE) / p); fails, out = VN.verify(B, X.L.LazyPage(Path(ROOT) / p)); assert not fails, fails
    for s in "rl":
        assert all(sum(v["in_SA_SM_after"]) == 0 for v in out["neck"][s].values() if isinstance(v, dict) and "in_SA_SM_after" in v)
        assert sum(out["neck"][s][f"zan_roots_of_brachial_plexus_{s}"]["in_SA_SM_before"]) > 50          # the fault was there


@pages
@pytest.mark.parametrize("p", PAGE.values())
def test_a_second_run_is_refused(p, tmp_path):
    with pytest.raises(SystemExit, match="Q544_REFUSED"):
        P.patch_page(Path(ROOT) / p, tmp_path / p)


def end_to_end(rows, size, ln):
    end = 0
    for e in rows:
        assert e[4] == end; end += ln(e)
    return end == size


@rigs
@pytest.mark.parametrize("k", "mf")
def test_rig_changes_only_the_moved_nerves(k):
    old, new = (json.loads((Path(d) / f"pose_rig_base_{k}.json").read_text(encoding="utf-8")) for d in (RIGS0, RIGS)); a, b = (zlib.decompress(base64.b64decode(d["weights_zlib_b64"])) for d in (old, new))
    ids = list(X.L.LazyPage(Path(ROOT) / PAGE[k]).meta); ch = {ids.index(n) for n in new["rig"]["q544"]["structures"]}
    assert old.get("corrective_zlib_b64") == new.get("corrective_zlib_b64") and old["rig"]["nv"] == new["rig"]["nv"]
    o, n = ({e[0]: e for e in d["rig"]["skin"]} for d in (old, new)); ln = lambda e: (e[1] + 7) // 8 + e[5] * (2 * e[2] - 1)  # noqa: E731
    assert set(o) <= set(n) and set(n) - set(o) <= ch and end_to_end(new["rig"]["skin"], len(b), ln)
    for i in set(o) - ch:
        x, y = o[i], n[i]; assert x[:4] == y[:4] and x[5] == y[5] and a[x[4]:x[4] + ln(x)] == b[y[4]:y[4] + ln(y)]
    assert not ch & {i for _, ns in new["rig"]["rigid"] for i in ns}
    for key in old["rig"]:
        assert key in ("skin", "rigid") or old["rig"][key] == new["rig"][key], key
    with pytest.raises(SystemExit, match="Q544_REFUSED"):
        PR.patch(new, None, X.L.LazyPage(Path(ROOT) / PAGE[k]))
