"""Which of the six pages are in the build directory (Q549).

build/ is not in git, and since the freeze of the Combined and the Imaging-based models only the two Base pages are restored
into it. A test that reads pages runs on the pages that are there, never on fewer than both Base pages, and skips by name
what only a frozen page can answer."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
DIRS = {"own_m": "viewer_m_hr", "own_f": "viewer_f_hr", "base_m": "viewer_zan_atlas", "base_f": "viewer_base_female",
        "comb_m": "viewer_zan_vhm", "comb_f": "viewer_zan_female"}
BASE = ("base_m", "base_f")


def missing(root, keys=tuple(DIRS)) -> list[str]:
    return [k for k in keys if not (Path(root) / DIRS[k] / "index.html").is_file()]


def present(root, keys=tuple(DIRS)) -> list[str]:
    """the pages of `keys` that can be read. A missing Base page is a failure of the build, not a reason to test less."""
    gone = missing(root, keys)
    assert not [k for k in gone if k in BASE], f"{root} holds no {[DIRS[k] for k in gone if k in BASE]}"
    return [k for k in keys if k not in gone]


def need(root, *keys) -> None:
    """skip a test that only these pages can answer"""
    gone = missing(root, keys)
    if gone:
        pytest.skip(f"needs the frozen page(s) {', '.join(DIRS[k] for k in gone)}, not in {Path(root).parent.name}/{Path(root).name}")


def build_root() -> Path:
    """the current build directory, from the one place that names it (scripts/anatomy/q241/model.py, see test_q310)"""
    spec = importlib.util.spec_from_file_location("_model_q241", REPO / "scripts/anatomy/q241/model.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return REPO / m.build_root()
