#!/usr/bin/env python3
"""Q568: carry the placed points of Base · Female (committed data, not rebuilt by the page build) with the ribs and the lumbar vertebrae, by the same field as the meshes. Run after patch_points_q564.py.

    python3 scripts/anatomy/q568/patch_points_q568.py --before <root of the pages before seat_ribs_q568.py> IN OUT [IN OUT ...]

Files: clinical/data/motor_points.json, clinical/data/muscle_sites_q431.json, data/derived/Q322_iz_bands_base_f.json. Only numbers of points that move 0.05 mm or more change; all other text stays
byte for byte. Not repeatable: a second run on its own output would move the points again."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1] / "q564")]
import joints_q568 as jo  # noqa: E402
import patch_points_q564 as p  # noqa: E402
import spine_q564 as sp  # noqa: E402


def main(a):
    i = a.index("--before"); root = Path(a[i + 1]); a = a[:i] + a[i + 2:]; E, blob, *_ = sp.load(root / "viewer_base_female"); M, _ = jo.motions(E, blob, sp.load(root / "viewer_zan_atlas")[:2]); f = sp.Field(E, blob, M)
    for s, o in zip(a[::2], a[1::2]):
        t = Path(s).read_text(encoding="utf-8"); n, k, tot, mx = p.patch(t, f); x, y = json.loads(t), json.loads(n); assert json.dumps(x).count("[") == json.dumps(y).count("[")
        Path(o).write_text(n, encoding="utf-8"); print(f"Q568_POINTS {Path(s).name}: {k} of {tot} points moved, max {mx:.1f} mm")


if __name__ == "__main__":
    main(sys.argv[1:])
