"""Q552: the measured numbers in the build badges come from the present mesh (scripts/zanatomy/patch_manifest_measured_q552.py)."""
import sys
from collections import Counter
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts/zanatomy"))
import patch_manifest_measured_q552 as pm  # noqa: E402

V = np.array([[x, y, z] for x in (0, 10.0) for y in (0, 10.0) for z in (0, 20.0)])      # a box of 2 cm3
F = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])


def run(badge, geom="", mesh=(V, F)):
    return pm.patch_record({"procedural_badge": badge, "geom_src": geom}, [mesh], Counter())


def test_present_tense_numbers_are_replaced():
    b, _ = run("Volume on this page 2.5620 cm3, end-to-end span 63.3 mm, 600 triangles.")
    assert b.startswith("Volume on this page 2.0000 cm3, end-to-end span ") and "63.3" not in b
    assert run("Volume 2.9 cm3 (voxels 3.1 cm3)", "Q1 fat from imaging: 2.9 cm3, 12 triangles") == ("Volume 2.00 cm3 (voxels 3.1 cm3)", "Q1 fat from imaging: 2.00 cm3, 12 triangles")


def test_build_records_keep_their_numbers_and_the_step_is_idempotent():
    b, _ = run("volume 2.90 -> 2.80 cm3. Source")
    assert b == "volume 2.90 -> 2.80 cm3. Source Measured at this build: the mesh on this page encloses 2.00 cm3."
    assert run(b)[0] == b
    assert run("volume 2.90 -> 2.00 cm3.")[0] == "volume 2.90 -> 2.00 cm3."


def test_an_open_mesh_gets_no_volume():
    assert pm.measure([(V, F[2:])])[0] is None and run("volume 2.90 -> 2.80 cm3.", mesh=(V, F[2:]))[0] == "volume 2.90 -> 2.80 cm3."
