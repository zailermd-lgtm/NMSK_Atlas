"""Q560: the meshes of Base · Female that the change to the female skeleton (Q250) had flattened or turned inside out have their source shape.

Reads the pages of the build directory, or of the root named by NMSK_Q560_ROOT; skipped where they are not there (build/ is not in git)."""
import os
import re
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pages_on_disk import build_root  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
pytest.importorskip("trimesh")
sys.path.insert(0, str(REPO / "scripts/anatomy/q560"))
import repair_collapsed_q560 as q  # noqa: E402

LEFT = {"ulnar_n_r"} | {f"zan_{n}_{s}" for n in ("costotransverse_ligament", "internal_thoracic_veins", "posterior_circumflex_humeral_vein") for s in "lr"}  # reported, not repaired
IDS = sorted((set(q.PLAN) | set(q.TUBES) | {i if i.startswith("zan_") else f"zan_{i}" for i in q.NODES}) - LEFT)
NUCLEI = [i for i in IDS if "nucleus" in i]


@lru_cache(None)
def _load(root):
    out = []
    for d in ("viewer_base_female", "viewer_zan_atlas"):
        man, blob, _ = q.read_page(root / d, q.stem_of(root / d)); out.append(({m["id"]: m for m in man["meshes"]}, blob))
    return out


@pytest.fixture(scope="module")
def pages():
    root = Path(os.environ.get("NMSK_Q560_ROOT") or build_root())
    if not all((root / d / "index.html").is_file() for d in ("viewer_base_female", "viewer_zan_atlas")):
        pytest.skip(f"the two Base pages are not in {root}")
    return _load(root)


def _pair(pages, i):
    (E, b), (S, sb) = pages; (W, G), (V, F) = q.dec(E[i], b), q.dec(S[i], sb)
    assert len(W) == len(V) and np.array_equal(G, F), "vertex count or triangles changed"
    return (W, G if q.volume(V, F) > 0 else G[:, ::-1]), (V, F if q.volume(V, F) > 0 else F[:, ::-1])


@pytest.mark.parametrize("i", IDS)
def test_walls_face_outwards_as_in_the_source(pages, i):
    (W, G), (V, F) = _pair(pages, i)
    assert q.volume(W, G) > 0, "inside out"
    assert q.fold(W, G)[0] <= 0.05 + 2 * q.fold(V, F)[0], "walls pushed through each other"


@pytest.mark.parametrize("i", [i for i in IDS if i.endswith(("_nodes", "_nodes_l", "_nodes_r"))])
def test_every_lymph_node_is_whole(pages, i):
    (W, G), (V, F) = _pair(pages, i); lab = q.pieces(V, F)
    for c in np.unique(lab):
        j = lab == c; T = (np.cumsum(j) - 1)[G[j[G[:, 0]]]]; r = [np.linalg.norm(X[j] - X[j].mean(0), axis=1).max() for X in (W, V)]
        assert q.fold(W[j], T)[0] <= 0.06 and r[0] <= 2.6 * r[1], f"node {c} is folded or torn out"


@pytest.mark.parametrize("i", NUCLEI + ["sternoclavicular_ligament_l", "zan_articular_disc_of_temporomandibular_joint_l", "zan_articular_disc_of_acromioclavicular_joint_l"])
def test_the_card_gives_the_volume_of_the_mesh(pages, i):
    (W, G), _ = _pair(pages, i); txt = pages[0][0][i]["rec"]["procedural_badge"]
    m = re.search(r"Q560: .*?Volume now (-?[\d.]+) cm3", txt)
    assert m and abs(float(m.group(1)) - q.volume(W, G)) < 0.002


def test_it_refuses_to_write_into_build(tmp_path):
    for d in ("viewer_base_female", "viewer_zan_atlas"):
        (tmp_path / "build/r" / d).mkdir(parents=True)
    r = subprocess.run([sys.executable, q.__file__, "--src", str(tmp_path / "build/r")], capture_output=True, text=True)
    assert r.returncode and "refusing to write into build/" in r.stderr
