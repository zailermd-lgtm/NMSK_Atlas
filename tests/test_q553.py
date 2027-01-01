"""Q553: the search on a phone and a tablet -- the parts a static check can hold (the use of it: scripts/anatomy/q553/verify_search_walk_q553.py)."""
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PAGE = (REPO / "viewer/zan_atlas.template.html").read_text(encoding="utf-8")


def test_the_rows_have_one_scroller_and_the_box_stays():
    assert "html body #q301-sheet .qg-sbody #list{max-height:none;overflow:visible}" in PAGE
    assert "html body #q301-sheet .qg-sbody #search{position:sticky;top:0;" in PAGE


def test_a_scrolling_finger_does_not_arm_range():
    assert 'w.addEventListener("pointercancel", lpScroll);' in PAGE


def test_redo_stands_beside_undo_when_there_is_something_to_redo():
    assert ".qg-bar #q301-redo:not([disabled]){position:sticky;right:54px;" in PAGE


def test_the_name_card_gives_way_to_a_sheet_opened_after_it():
    assert '(x.f[0] === "#ss-panel" || (phone && x.f[0] === ".qc")) && sheetAt && sheetAt > opened[x.f[0]]' in PAGE


def test_the_verifiers_open_search_from_the_control_bar():
    for f in ("q298/verify_q298.py", "q553/search_hand_q553.py"):
        assert "#qg-mark" in (REPO / "scripts/anatomy" / f).read_text(encoding="utf-8")
