#!/usr/bin/env python3
"""Q403 part 1: rest-pose leftovers moved under the skin -- the Q400 rules (scripts/anatomy/q400/fix_q400.py: digit_M, gclamp,
compress, refit; its guards and its eight-state acceptance) run again on the Q402 pages, with two differences:

  --allow-cartilage   the listed cartilages (--only, ids containing 'cartilage'; the page files the alar cartilages under system
                      'bone') may be moved (Q400 never moved bone or cartilage). Used for the major alar cartilages only: the
                      decision (owner, delegated) is to move the cartilage INWARD under the unchanged nasal skin rather than thicken
                      the skin; the visible face surface is not touched. gclamp / compress move only the stretch outside (+ a fading
                      neighbourhood along the mesh), each cross-section as a whole; the bone guard still holds.
  --no-digit          no digit_M candidates (Q400 tries them first and stops after three; for a toe vein they did not help, so
                      the tube rule gclamp is tried instead)
                      Candidates: `push` (below) to 0.2 / 0.4 mm under the outer skin surface.
  --defer-arm         the three arm states are left out of the acceptance (they are judged after the pose-space corrective of
                      part 2, scripts/anatomy/q403/psd_q403.py, which is computed on the moved geometry). Used for Base·F
                      fat_subcut_thorax only (6.7 mm out at rest; its candidate was refused in Q400 for the arm / elbow state).
  badges              each changed card gets a "Q403:" note (same wording as Q400's: move, volume / area change, source); originals
                      kept as *.q403.

    python3 scripts/anatomy/q403/fix_q403.py --page-dir DIR --cur-census CUR.json --only a,b [--allow-cartilage] [--write] [--json R]

All other arguments as fix_q400.py. Deterministic."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "q400"))
import fix_q400 as F4  # noqa: E402
import numpy as np  # noqa: E402

ARM = ("sh_abd", "sh_flex", "arm_elbow")
PUSH_SLOPE = 0.3   # mm per mm: neighbours of a pushed vertex follow (a_i = max_j (a_j - slope x distance))


def push(E, v0, gap, use_th, bones):
    """Q403 cartilage rule: every vertex outside the OUTER skin surface (the Q400 test) moves inward along that surface's normal
    to `gap` under it; its neighbours within reach follow, fading by PUSH_SLOPE mm per mm. The skin is not touched."""
    s, q, t, _ = E.sk["rest"].outer.query(v0)
    n = E.sk["rest"].outer.N[t]
    out = E.test("rest", v0)[0]                   # only what the test calls outside is pushed (not every vertex near the thin skin)
    a = np.where(out, s + gap, 0.0)
    src = np.where(a > 0)[0]
    if not len(src):
        return v0.copy()
    d = np.linalg.norm(v0[:, None, :] - v0[src][None], axis=2)
    am = a[src][None] - PUSH_SLOPE * d
    j = np.argmax(am, 1); aa = np.clip(am[np.arange(len(v0)), j], 0, None)
    return v0 - n[src][j] * aa[:, None]

F4.TAG = "Q403:"
F4.SUFFIX = ".q403"

if __name__ == "__main__":
    argv = sys.argv[1:]
    if "--allow-cartilage" in argv:
        argv.remove("--allow-cartilage")
        only = argv[argv.index("--only") + 1].split(",") if "--only" in argv else []
        if not only or not all("cartilage" in k for k in only):
            raise SystemExit("--allow-cartilage needs --only with cartilage ids only")
        _note = F4.note
        F4.note = lambda kind, *a: _note(kind, *a).replace(_note(kind, *a).split(" (")[0], (
            "Q403: the cartilage vertices lying outside the nasal skin's outer surface were moved inward along "
            "that surface's normal to %s mm under it, their neighbours following (fading 0.3 mm per mm); the skin and the visible "
            "face surface are unchanged (decision: move the cartilage, do not thicken the skin)" % kind.split("_")[1][:-1]), 1)
        _inb = F4.Q.Geo.in_box      # the bone guard must not count the moved cartilage itself (filed as 'bone'; a 1 mm shell moved
        F4.Q.Geo.in_box = lambda self, lo, hi, sys_=None, exclude=(): _inb(self, lo, hi, sys_, tuple(exclude) + tuple(only))  # noqa: E731  -- inward lies in its own old volume)
        F4.compress = push; F4.COMPRESS = ((0.1, True), (0.2, True), (0.4, True)); F4.GCLAMP = ()
        F4.NO_MOVE = ()        # the page files the alar cartilages under system 'bone'; only the listed cartilages are judged here
    if "--defer-arm" in argv:
        argv.remove("--defer-arm")
        _score = F4.score
        F4.score = lambda c, ref, states: _score(c, ref, [x for x in states if x not in ARM])  # noqa: E731
    if "--no-digit" in argv:
        argv.remove("--no-digit")
        F4.DIGIT_MARGINS = ()
    sys.exit(F4.main(argv))
