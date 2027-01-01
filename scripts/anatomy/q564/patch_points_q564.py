#!/usr/bin/env python3
"""Q564: carry the placed points of Base · Female (committed data, not rebuilt by the page build) with the vertebrae and ribs, by the same field as the meshes.

    python3 scripts/anatomy/q564/patch_points_q564.py --before <viewer_base_female dir before the correction> IN OUT [IN OUT ...]

Files: clinical/data/motor_points.json (viewers.base_f ... pos), clinical/data/muscle_sites_q431.json (viewers.base_f ... p), data/derived/Q322_iz_bands_base_f.json (every point).
Only numbers of points that move 0.05 mm or more change (rounded as in the file); directions, other bodies and all other text stay byte for byte."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import spine_q564 as sp  # noqa: E402

N = r"-?\d+(?:\.\d+)?(?:e-?\d+)?"
TRI = re.compile(rf"\[(\s*){N}\s*,\s*{N}\s*,\s*{N}\s*\]")
KEY = re.compile(r'"([^"\\]+)"\s*:\s*$')
NOT_POINTS = ("normal", "ax", "axis", "dir", "range", "pct")


def spans(text):
    """character ranges that belong to Base · Female"""
    d = json.loads(text)
    if "viewers" not in d:
        return [(0, len(text))]
    a = text.index('"base_f"', text.index('"viewers"')); b = text.index("{", a); return [(b, b + json.JSONDecoder().raw_decode(text[b:])[1])]


def patch(text, field):
    hit = []
    for a, b in spans(text):
        for m in TRI.finditer(text, a, b):
            k = KEY.search(text, max(0, m.start() - 60), m.start())
            if not (k and k.group(1) in NOT_POINTS):
                hit.append(m)
    P = np.array([json.loads(m.group(0)) for m in hit], float); U = field(P); out, end, n = [], 0, 0
    for m, p, u in zip(hit, P, U):
        if np.abs(u).max() < .05 or np.linalg.norm(p) < 5:
            continue
        nums = iter((p + u).tolist()); dp = iter([max(1, len(x.split(".")[1]) if "." in x else 1) for x in re.findall(N, m.group(0))])
        out += [text[end:m.start()], re.sub(N, lambda _: json.dumps(round(next(nums), next(dp))), m.group(0))]; end = m.end(); n += 1
    return "".join(out) + text[end:], n, len(P), float(np.linalg.norm(U, axis=1).max())


def main(a):
    i = a.index("--before"); d = a[i + 1]; a = a[:i] + a[i + 2:]; E, blob, *_ = sp.load(d); M, _ = sp.motions(E, blob); f = sp.Field(E, blob, M)
    for s, o in zip(a[::2], a[1::2]):
        t = Path(s).read_text(encoding="utf-8"); n, k, tot, mx = patch(t, f); x, y = json.loads(t), json.loads(n); assert json.dumps(x).count("[") == json.dumps(y).count("[")
        Path(o).write_text(n, encoding="utf-8"); print(f"Q564_POINTS {Path(s).name}: {k} of {tot} points moved, max {mx:.1f} mm")


if __name__ == "__main__":
    main(sys.argv[1:])
