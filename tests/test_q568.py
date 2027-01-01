"""Q568: the ribs of Base · Female sit in their joints with the vertebrae, and the sacrum does not stand in the fifth lumbar vertebra.

Reads the pages of the build directory, or of the root named by NMSK_Q568_ROOT; skipped where they are not there (build/ is not in git)."""
import base64
import json
import os
import re
import sys
import zlib
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pages_on_disk import build_root  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
pytest.importorskip("trimesh"); pytest.importorskip("embreex")
sys.path[:0] = [str(REPO / "scripts/anatomy/q568")]
import joints_q568 as jo  # noqa: E402

sp, q = jo.sp, jo.q560
RIBS = [(n, s) for n in range(1, 13) for s in "lr"]


@pytest.fixture(scope="module")
def pages():
    root = Path(os.environ.get("NMSK_Q568_ROOT") or build_root())
    if not all((root / d / "index.html").is_file() for d in ("viewer_base_female", "viewer_zan_atlas")):
        pytest.skip(f"the two Base pages are not in {root}")
    F, M = (sp.load(root / d)[:2] for d in ("viewer_base_female", "viewer_zan_atlas")); return root, F, M, sp.column(*F), {s: jo.joint_gaps(*F, s) for s in "lr"}


@pytest.mark.parametrize("n,s", RIBS)
def test_rib_sits_in_its_joints(pages, n, s):
    """target 1 mm, error about 1 mm; the tubercle a little more"""
    g = pages[4][s][n]; assert 0 <= g["own"] <= 2, g
    if 2 <= n <= 10:
        assert 0 <= g["above"] <= 2, g
    if n <= 10:
        assert 0 <= g["tubercle"] <= 2.5, g
    assert g["inner_x"] < 23, g


def test_ribs_keep_their_shape_and_distance(pages):
    from scipy.spatial import cKDTree
    _, (E, b), (S, sb), *_ = pages
    for n, s in RIBS:
        A, B = sp.dec(S[jo.rid(n, s)], sb)[0], sp.dec(E[jo.rid(n, s)], b)[0]; k, R, t = q.similarity(A, B); assert np.linalg.norm(k * A @ R.T + t - B, axis=1).max() < .02, (n, s)
        if n < 12:
            assert cKDTree(sp.dec(E[jo.rid(n + 1, s)], b)[0]).query(B)[0].min() > 4, (n, s)


def test_sacrum_does_not_stand_in_l5(pages):
    C = pages[3]; assert sp.overlap_mm3(C["l5"].t, C["s1"].t) < 15; g = sp.gap(C["l5"], C["s1"]); assert abs(g[3] - jo.HER_GAP["l5"]) < 1.6 and min(g) > 3, np.round(g, 1)


def test_l5_stands_over_the_sacrum_as_in_her(pages):
    C = pages[3]; assert abs((C["l5"].c - C["s1"].c)[2] - 12.7) < 1.5


def test_discs_and_rib_ligaments_are_not_folded(pages):
    _, (E, b), *_ = pages
    for i in ["intervertebral_disc_l4_l5", "zan_intra_articular_ligament_of_head_of_rib_l", "zan_intra_articular_ligament_of_head_of_rib_r", "zan_radiate_ligament_of_head_of_rib_l", "zan_radiate_ligament_of_head_of_rib_r"]:
        if i in E:
            assert q.fold(*sp.dec(E[i], b))[0] < .05, i



def test_upper_discs_are_not_drawn_out_to_the_ribs(pages):
    _, (E, b), *_ = pages
    for i in ("intervertebral_disc_t1_t2", "intervertebral_disc_t2_t3", "intervertebral_disc_t3_t4"):
        assert np.abs(sp.dec(E[i], b)[0][:, 0]).max() < 21, i

def test_spine_joints_sit_between_their_vertebrae(pages):
    root, (E, b), *_ = pages; import patch_rig_q568 as r
    m = re.search(r'id="nmsk-pose-rig"[^>]*>(.*?)</script>', (root / "viewer_base_female/index.html").read_text(encoding="utf-8"), re.S); rig = zlib.decompress(base64.b64decode(json.loads(m.group(1))["j"])).decode("utf-8")
    found = {h.group(2): json.loads(h.group(1)) for h in r.r.LV.finditer(rig)}; c = r.centres(E, b); assert len(found) >= 24
    for u in r.LEVELS:
        assert np.abs(c[u] - found[u]).max() < .03, u


def test_cards_say_it_is_a_rule(pages):
    E = pages[1][0]
    for i in ("zan_fourth_rib_l", "zan_ninth_rib_r", "zan_vertebra_l5"):
        t = E[i]["rec"]["procedural_badge"]; assert "Q568: RULE-BASED / our convention" in t and " mm" in t, i
