#!/usr/bin/env python3
"""Q404 guard: scripts/anatomy/q401/skin_stretch_q401.py (stretch / folded faces / seam gaps of the skin pieces a round changed,
same verdict rule) with the Q404 joints' poses added to its four arm poses: elbows at 120, knees at 120, hips and knees at 90 (the
Q394 'hipknee' state) and hip flexion 120 / abduction 30. The pieces checked are the re-weighted ones plus every skin piece a
corrective of the AFTER rig moves (rig["correctives"] and rig["correctives_1d"]).

    python3 scripts/anatomy/q404/skin_stretch_q404.py --page-dir DIR --before RIG0.json --after RIG1.json [--json OUT] [--only-new]
--only-new: only the added poses (the arm poses are the Q401 guard's own run)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "q401"))
import skin_stretch_q401 as SS  # noqa: E402

NEW = {
    "elbow120": {"j": {"elbow_l": {"flex": 120}, "elbow_r": {"flex": 120}}},
    "knee120": {"j": {"knee_l": {"flex": 120}, "knee_r": {"flex": 120}}},
    "hipknee": {"j": {"hip_l": {"flex": 90}, "knee_l": {"flex": 90}, "hip_r": {"flex": 90}, "knee_r": {"flex": 90}}},
    "hip120abd": {"j": {"hip_l": {"flex": 120, "abd": 30}, "hip_r": {"flex": 120, "abd": 30}}},
}

if __name__ == "__main__":
    argv = sys.argv[1:]
    if "--only-new" in argv:
        argv.remove("--only-new")
        SS.POSES.clear()
    SS.POSES.update(NEW)
    sys.exit(SS.main(argv))
