"""Q564: the vertebrae of Base · Female have the disc spaces of the woman the skeleton comes from (her own CT), and nothing overlaps.

Reads the pages of the build directory, or of the root named by NMSK_Q564_ROOT; skipped where they are not there (build/ is not in git)."""
import base64
import json
import os
import sys
import zlib
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pages_on_disk import build_root  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
pytest.importorskip("trimesh"); pytest.importorskip("embreex")
sys.path[:0] = [str(REPO / "scripts/anatomy/q564"), str(REPO / "scripts/anatomy/q560")]
import spine_q564 as sp  # noqa: E402

PAIRS = list(zip(sp.UP_OF, sp.LOW_OF))


@pytest.fixture(scope="module")
def pages():
    root = Path(os.environ.get("NMSK_Q564_ROOT") or build_root())
    if not all((root / d / "index.html").is_file() for d in ("viewer_base_female", "viewer_zan_atlas")):
        pytest.skip(f"the two Base pages are not in {root}")
    F, M = sp.load(root / "viewer_base_female"), sp.load(root / "viewer_zan_atlas"); return root, F, M, sp.column(F[0], F[1]), sp.column(M[0], M[1])


@pytest.mark.parametrize("u,l", PAIRS)
def test_space_is_her_own(pages, u, l):
    g = sp.gap(pages[3][u], pages[3][l]); assert abs(g[3] - sp.HER_GAP[u]) < 1.5 and min(g) > 1.5, f"{u}/{l}: front, middle, back, median {np.round(g, 2)} mm; her CT {sp.HER_GAP[u]}"


def test_spaces_grow_downwards_as_in_her(pages):
    g = np.array([sp.gap(pages[3][u], pages[3][l])[3] for u, l in PAIRS]); assert np.corrcoef(g, [sp.HER_GAP[u] for u, _ in PAIRS])[0, 1] > .97


@pytest.mark.parametrize("u,l", PAIRS)
def test_vertebrae_do_not_overlap_more_than_in_the_source(pages, u, l):
    v, s = (sp.overlap_mm3(c[u].t, c[l].t) for c in pages[3:5]); assert v <= max(40, s) + 5, f"{u}/{l}: {v:.0f} mm3, source {s:.0f}"


def test_bones_are_still_the_source_bones(pages):
    import repair_collapsed_q560 as q
    _, (E, b, *_), (S, sb, *_), *_ = pages
    for i in [sp.vid(l) for l in sp.MOVED] + [f"zan_{n}_rib_{s}" for n in sp.RIBS[4:] for s in "lr"]:
        A, B = sp.dec(S[i], sb)[0], sp.dec(E[i], b)[0]; k, Q, t = q.similarity(A, B); assert np.linalg.norm(k * A @ Q.T + t - B, axis=1).max() < .02, i


def test_discs_and_nuclei_fill_the_space(pages):
    import repair_collapsed_q560 as q
    _, (E, b, *_), *_ = pages
    for u, l in PAIRS:
        for i in (f"intervertebral_disc_{u}_{l}", f"zan_intervertebral_disc_{u}_{l}", f"zan_nucleus_pulposus_{u}_{l}"):
            if i in E:
                assert q.fold(*sp.dec(E[i], b))[0] < .02, i


def test_spine_joints_sit_between_their_vertebrae(pages):
    import re
    root, (E, b, *_), *_ = pages; import patch_rig_q564 as r
    t = (root / "viewer_base_female/index.html").read_text(encoding="utf-8"); m = re.search(r'id="nmsk-pose-rig"[^>]*>(.*?)</script>', t, re.S); rig = zlib.decompress(base64.b64decode(json.loads(m.group(1))["j"])).decode("utf-8")
    found = {h.group(2): json.loads(h.group(1)) for h in r.LV.finditer(rig)}
    c = r.centres(E, b); assert len(found) >= 24
    for u in sp.UP_OF:
        assert np.abs(c[u.upper()] - found[u.upper()]).max() < .03, u


def test_cards_say_it_is_a_rule(pages):
    _, (E, *_), *_ = pages
    for i in ["zan_vertebra_t9", "zan_vertebra_l1", "zan_eleventh_rib_l", "zan_nucleus_pulposus_t5_t6"]:
        t = E[i]["rec"]["procedural_badge"]; assert "Q564: RULE-BASED / our convention" in t and "error about 1 mm" in t, i
