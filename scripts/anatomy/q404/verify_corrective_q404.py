#!/usr/bin/env python3
"""Q404 verifier: scripts/anatomy/q403/verify_corrective_q403.py (page = numpy port within 0.05 mm, rest exact, no non-finite
vertex) with the Q404 correctives' states added: the Q394 'hipknee' state (hips and knees at 90) and both elbows at 120 with the
shoulders at rest (the 1-D elbow corrective alone).
    python3 scripts/anatomy/q404/verify_corrective_q404.py --page-dir DIR [--rig RIG.json]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "q403"))
import verify_corrective_q403 as VC  # noqa: E402

VC.STATES.update({
    "hipknee": {"hip_l": {"flex": 90}, "knee_l": {"flex": 90}, "hip_r": {"flex": 90}, "knee_r": {"flex": 90}},
    "elbow120": {"elbow_l": {"flex": 120}, "elbow_r": {"flex": 120}},
})

if __name__ == "__main__":
    sys.exit(VC.main(sys.argv[1:]))
