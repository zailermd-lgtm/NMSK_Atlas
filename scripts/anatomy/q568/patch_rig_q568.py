#!/usr/bin/env python3
"""Q568: the centres of the spine joints C of the Base · Female pose rig follow the vertebrae T5 - L5. Touches nothing else. Run after patch_rig_q564.py.

    python3 scripts/anatomy/q568/patch_rig_q568.py IN.json OUT.json --page <viewer_base_female dir after seat_ribs_q568.py>

Rule of the rig (Q241): the centre of a level = the middle between the vertex means of its two vertebrae; for L5 the lower one is the mean of the top fifth of the sacrum. Only the 14 levels T4 - L5
move; the file is edited as text, so every other byte stays. Running it again changes nothing."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "q564"))
import patch_rig_q564 as r  # noqa: E402
import spine_q564 as sp  # noqa: E402

LEVELS = ["T%d" % n for n in range(4, 13)] + ["L%d" % n for n in range(1, 6)]
STAY = ("T1", "T2", "T3", "C4", "C5", "C6", "C7")


def centres(E, blob):
    s = sp.dec(E["sacrum"], blob)[0]; top = s[s[:, 1] > np.percentile(s[:, 1], 80)].mean(0); l5 = sp.dec(E["zan_vertebra_l5"], blob)[0].mean(0); return dict(r.centres(E, blob), L5=(top + l5) / 2)


def patch(text, E, blob):
    c, log, out, end = centres(E, blob), [], [], 0
    for h in r.LV.finditer(text):
        old, lab = json.loads(h.group(1)), h.group(2)
        if lab in STAY and np.abs(c[lab] - old).max() > .02:
            raise SystemExit(f"Q568_REFUSED: {lab}: the rule does not give the centre in this file ({old} / {c[lab].round(3).tolist()})")
        if lab not in LEVELS or np.abs((new := [round(float(v), 3) + 0.0 for v in c[lab]]) - np.array(old)).max() < .004:
            continue
        sep = ", " if ", " in h.group(1) else ","; out += [text[end:h.start(1)], "[" + sep.join(json.dumps(v) for v in new) + "]"]; end = h.end(1); log.append((lab, old, new))
    return "".join(out) + text[end:], log


def same_but_centres(a, b):
    """both files with the 14 centres blanked are the same bytes"""
    blank = lambda t: r.LV.sub(lambda h: h.group(0).replace(h.group(1), "[]") if h.group(2) in LEVELS else h.group(0), t)  # noqa: E731
    return blank(a) == blank(b)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("inp"); ap.add_argument("out"); ap.add_argument("--page", required=True); a = ap.parse_args()
    t = Path(a.inp).read_text(encoding="utf-8"); E, blob, *_ = sp.load(a.page); n, log = patch(t, E, blob)
    if not len(r.LV.findall(t)) >= 24 or not same_but_centres(t, n) or json.loads(n)["rig"]["nv"] != [m["vc"] for m in E.values()]:
        raise SystemExit("Q568_REFUSED: the file is not the Base · Female rig of this page")
    Path(a.out).write_text(n, encoding="utf-8")
    for x in log:
        print("  ", *x)
    print(f"Q568_RIG {len(log)} spine centres changed, every other byte identical")
