"""Q549: every script that puts module code into the viewer's templates still describes what is there.

A patch script finds its place by the text around it. When a later round changes that text the script goes stale, and
nobody notices until it is run again: then it stops, or -- the glue files of Q301 and Q303, the `structs` hook of Q323 --
it quietly takes the later round's work out of the template."""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]


def _scripts():
    out = subprocess.run(["git", "ls-files", "scripts/anatomy/**/patch_*.py", "scripts/sync_*.py"], cwd=REPO,
                         capture_output=True, text=True, check=True).stdout.split()
    return [f for f in out if "--check" in (REPO / f).read_text(encoding="utf-8")]


SCRIPTS = _scripts()


def _check(root: Path, script: str):
    return subprocess.run([sys.executable, script, "--check"], cwd=root, capture_output=True, text=True, timeout=300)


def test_the_list_is_not_empty():
    assert len(SCRIPTS) >= 50, SCRIPTS


@pytest.mark.parametrize("script", SCRIPTS)
def test_the_script_is_up_to_date_with_the_viewer(script):
    r = _check(REPO, script)
    assert r.returncode == 0, (r.stdout + r.stderr)[-2000:]


Z, OWN, CAP = "viewer/zan_atlas.template.html", "viewer/atlas_viewer.template.html", "viewer/cut_cap/cut_cap.js"


@pytest.mark.parametrize("script, file, hook", [
    ("scripts/anatomy/q299/patch_cutcap_q299.py", CAP, "function strokeItem(S, g, ids, code, half){"),
    ("scripts/anatomy/q301/patch_engines_q301.py", Z, "#q460-keys"),
    ("scripts/anatomy/q303/patch_engines_q303.py", Z, "camStore"),
    ("scripts/anatomy/q323/patch_q323.py", Z, "structs:function(){ return OBJ.filter(function(o){ return !o.gone; })"),
    ("scripts/anatomy/q334/patch_seams_q334.py", Z, "function q334Walls(){"),
    ("scripts/anatomy/q339/patch_mirror_q339.py", Z, "x=[-x[0],-x[1],-x[2]];"),
    ("scripts/anatomy/q344/patch_ui_q344.py", Z, "esc(NMSKHuman.line(a.insertion))"),
])
def test_the_check_notices_a_hook_that_is_gone(script, file, hook, tmp_path):
    d = Path(script).parent
    shutil.copytree(REPO / d, tmp_path / d, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(REPO / "viewer", tmp_path / "viewer")
    ok = _check(tmp_path, script)
    assert ok.returncode == 0, (ok.stdout + ok.stderr)[-2000:]
    f = tmp_path / file
    t = f.read_text(encoding="utf-8")
    assert hook in t, hook
    f.write_text(t.replace(hook, "/*gone*/"), encoding="utf-8")
    assert _check(tmp_path, script).returncode != 0
