"""Q453: the region -> dermatome table (data/anatomy/innervation_q450.json, built by scripts/anatomy/q450/build_q450.py) holds the
landmark anchors of the cited maps (Lee et al. 2008 evidence-based map; ISNCSCI key points).

The table is REGION-level: one dominant level per skin region of the Base pages, plus every level the region touches. An anchor that
falls inside a region the table cannot split (the thumb, middle and little finger share one 'digits of the hand' region) is asserted as
"the region touches that level and the ISNCSCI key point sits in it", never as a dominant level the region cannot have."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
DATA = REPO / "data/anatomy/innervation_q450.json"

# (region, dominant level) -- the landmark is the region's own dominant level on the map
DOM = [
    ("frontal_region", "CN V1"), ("infra_orbital_region", "CN V2"), ("mental_region", "CN V3"),  # forehead V1, cheek V2, chin V3
    ("occipital_region", "C2"),                       # occiput C2 (ISNCSCI C2)
    ("deltopectoral_triangle", "C4"),                 # top of the shoulder C4 (ISNCSCI: AC joint)
    ("deltoid_region", "C5"),                         # lateral upper arm C5
    ("lateral_border_of_forearm", "C6"),              # lateral forearm C6
    ("medial_border_of_forearm", "C8"),               # medial forearm C8
    ("medial_bicipital_groove", "T1"),                # medial arm T1
    ("mammary_region", "T4"),                         # nipple T4
    ("epigastric_region", "T7"),                      # xiphoid ~T6-T7
    ("umbilicus", "T10"),                             # umbilicus T10
    ("inguinal_region", "L1"),                        # inguinal L1
    ("anterior_region_of_thigh", "L2"),               # anterior thigh L2 (ISNCSCI L2: mid anterior-medial thigh)
    ("anterior_region_of_knee", "L3"),                # knee L3 (-L4)
    ("medial_malleolus", "L4"),                       # medial malleolus L4
    ("hallucial_eminence", "L5"), ("dorsum_of_foot", "L5"),   # big toe / dorsum L5
    ("lateral_border_of_foot", "S1"), ("heel_region", "S1"),  # lateral foot, heel S1
    ("popliteal_fossa", "S2"), ("posterior_region_of_thigh", "S2"),
]
# (region, levels it must touch)
SPANS = [
    ("dorsal_surfaces_of_digits_of_hand", {"C6", "C7", "C8"}),   # thumb C6, middle finger C7, little finger C8: one region here
    ("palmar_surfaces_of_digits_of_hand", {"C6", "C7", "C8"}),
    ("anterior_region_of_knee", {"L3", "L4"}),
    ("anal_region", {"S3", "S4", "S5"}),                        # perianal S3-S5
    ("lateral_region_of_thorax", {"T2"}),                        # axilla T2
    ("inguinal_region", {"T12", "L1"}),
    ("epigastric_region", {"T6", "T7"}),
]
# ISNCSCI key points: level -> the region the point lies in
KEYS = {"C6": "dorsal_surfaces_of_digits_of_hand", "C7": "dorsal_surfaces_of_digits_of_hand", "C8": "dorsal_surfaces_of_digits_of_hand",
        "T4": "mammary_region", "T10": "umbilicus", "L3": "anterior_region_of_knee", "L4": "medial_malleolus", "L5": "dorsum_of_foot",
        "S1": "lateral_border_of_foot", "S2": "popliteal_fossa", "C2": "occipital_region"}


@pytest.fixture(scope="module")
def derm():
    return json.loads(DATA.read_text(encoding="utf-8"))["dermatomes"]


@pytest.mark.parametrize("region,level", DOM)
def test_dominant_level_anchor(derm, region, level):
    r = derm["regions"][region]
    assert r["dom"] == level, f"{region}: dominant {r['dom']}, the map says {level}"
    assert level in r["spans"]


@pytest.mark.parametrize("region,levels", SPANS, ids=[s[0] for s in SPANS])
def test_region_touches_anchor_levels(derm, region, levels):
    r = derm["regions"][region]
    assert levels <= set(r["spans"]), f"{region} touches {r['spans']}, must include {sorted(levels)}"
    assert r["dom"] in r["spans"]


@pytest.mark.parametrize("level,region", sorted(KEYS.items()))
def test_isncsci_key_points(derm, level, region):
    kp = derm["key_points"][level]
    assert kp["region"] == region
    assert level in derm["regions"][region]["spans"], f"key point {level} lies in {region}, which does not touch {level}"


def test_every_key_point_inside_a_region_that_touches_it(derm):
    for lv, kp in derm["key_points"].items():
        assert lv in derm["regions"][kp["region"]]["spans"], (lv, kp)


def test_c1_has_no_skin_region(derm):
    """C1 usually has no sensory root: no skin region may claim it (the dermatome view greys C1 and says why)"""
    assert not [k for k, r in derm["regions"].items() if "C1" in r["spans"]]


def test_honest_labels(derm):
    assert "Region-level" in derm["error_bound"] and "overlap" in derm["error_bound"]
    assert set(derm["src"]) == {"lee2008", "isncsci2019"}


def test_committed_table_is_the_build_scripts(derm):
    spec = importlib.util.spec_from_file_location("b450", REPO / "scripts/anatomy/q450/build_q450.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    for k, r in derm["regions"].items():
        assert k in m.DERM and m.DERM[k][0] == r["dom"] and list(m.DERM[k][1]) == r["spans"], k
