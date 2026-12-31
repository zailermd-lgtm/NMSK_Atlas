import json

from engine import validators


def test_every_entity_has_a_citation():
    problems = validators.validate_source_coverage()
    assert not problems, "\n".join(problems)


def _put(d, rel, payload):
    p = d / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(payload), encoding="utf-8")


def test_the_check_catches_a_missing_citation(tmp_path, monkeypatch):
    """Q549: the check was red from the day scripts began writing data/derived, so a real gap could not be seen. Entities are
    still checked one by one, a curated table must cite something, and only script output is left out."""
    monkeypatch.setattr(validators, "DATA_DIR", tmp_path)
    _put(tmp_path, "muscles/arm.json", [{"id": "good_r", "source": "a book"}, {"id": "bad_r", "source": ""}])
    _put(tmp_path, "anatomy/cited.json", {"schema": "x", "rows": [{"id": "a", "refs": ["R1"]}]})
    _put(tmp_path, "anatomy/bare.json", {"schema": "x", "rows": [{"id": "a", "refs": []}]})
    _put(tmp_path, "derived/report.json", {"schema": "x"})
    got = validators.validate_source_coverage()
    assert len(got) == 2 and any("bad_r" in g for g in got) and any("bare.json" in g for g in got), got


def test_every_excused_table_exists_and_has_a_reason():
    for name, why in validators._TABLES_WITHOUT_CITATION.items():
        path = validators.DATA_DIR / "anatomy" / name
        assert path.exists() and len(why) > 12, name
        assert not validators._cites(json.loads(path.read_text(encoding="utf-8"))), f"{name} cites now: take it off the list"
