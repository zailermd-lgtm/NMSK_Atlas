#!/usr/bin/env python3
"""Q404 rest-pose leftovers: the Q400 rules (scripts/anatomy/q400/fix_q400.py, its guards and eight-state acceptance) with the
Q403 `push` candidate (scripts/anatomy/q403/fix_q403.py) opened to the soft tubes / soft tissue that every Q400 / Q403 candidate
failed on (M dorsal digital veins of foot L, dorsal digital branches of the superficial fibular n. R, testicular veins; F
soft_unlabelled_thigh / plantar digital veins):

  --push      candidates are only `push` to 0.2 / 0.4 / 0.8 mm under the outer skin surface: ONLY the vertices the test calls
              outside move inward along the outer-skin normal, their neighbours following (0.3 mm per mm). gclamp / compress move
              whole cross-sections and tripped the flip / area / bone guards on these thin tubes; push moves a few vertices a few
              tenths of a millimetre. The guards (faces turned, area / volume, bone, eight states) are fix_q400's, unchanged.
  --no-digit  as fix_q403.
Badges: "Q404:" on each changed card; originals kept as *.q404.

    python3 scripts/anatomy/q404/fix_q404.py --page-dir DIR --cur-census CUR.json --only a,b [--push] [--no-digit] [--write]
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q400"))
sys.path.insert(0, str(HERE.parent / "q403"))
import fix_q400 as F4  # noqa: E402
import fix_q403 as F3  # noqa: E402  (defines push; its module body only sets TAG / SUFFIX)

F4.TAG = "Q404:"
F4.SUFFIX = ".q404"

if __name__ == "__main__":
    argv = sys.argv[1:]
    if "--push" in argv:
        argv.remove("--push")
        _note = F4.note
        F4.note = lambda kind, *a: _note(kind, *a).replace(_note(kind, *a).split(" (")[0], (
            "Q404: the vertices lying outside the skin's outer surface were moved inward along that surface's normal to %s mm "
            "under it, their neighbours following (fading 0.3 mm per mm); the skin is unchanged" % kind.split("_")[1][:-1]), 1)
        F4.compress = F3.push; F4.COMPRESS = ((0.2, True), (0.4, True), (0.8, True))
        F4.gclamp = lambda E, v0, f, K, th, bones: F3.push(E, v0, K, th, bones)      # tubes (vessel / nerve) take the gclamp slot
        F4.GCLAMP = ((0.2, True), (0.4, True), (0.8, True))
    if "--no-digit" in argv:
        argv.remove("--no-digit")
        F4.DIGIT_MARGINS = ()
    sys.exit(F4.main(argv))
