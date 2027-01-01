#!/usr/bin/env python3
"""Q564: the centres of the spine joints C of the Base · Female pose rig follow the re-spaced vertebrae. Touches nothing else.

    python3 scripts/anatomy/q564/patch_rig_q564.py IN.json OUT.json --page <patched viewer_base_female dir>

Rule of the rig (Q241, checked here on the unmoved levels): the centre of a level = the middle between the vertex means of its two vertebrae. Only the 13 levels T4 - L4 move;
the file is edited as text, so every other byte (other agents' joints, weights, correctives) stays. Running it again changes nothing."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import spine_q564 as sp  # noqa: E402

NEXT = dict(zip(sp.LEVELS[:-1], sp.LEVELS[1:]))
LV = re.compile(r'\{"seg": ?\d+, ?"par": ?\d+, ?"c": ?(\[[^\]]*\]), ?"label": ?"([TLC]\d+)"\}')


def centres(E, blob):
    m = {l: sp.dec(E[sp.vid(l)], blob)[0].mean(0) for l in sp.LEVELS}; return {u.upper(): (m[u] + m[l]) / 2 for u, l in NEXT.items()}


def patch(text, E, blob):
    c, log, out, end = centres(E, blob), [], [], 0
    for h in LV.finditer(text):
        old, lab = json.loads(h.group(1)), h.group(2)
        if lab.lower() not in sp.UP_OF:
            if lab in ("T1", "T2", "T3", "C4", "C5", "C6", "C7") and np.abs(c[lab] - old).max() > .02:
                raise SystemExit(f"Q564_REFUSED: {lab}: the rule does not give the centre in this file ({old} / {c[lab].round(3).tolist()})")
            continue
        new = [round(float(v), 3) + 0.0 for v in c[lab]]
        if np.abs(np.array(new) - old).max() < .004:
            continue
        sep = ", " if ", " in h.group(1) else ","; out += [text[end:h.start(1)], "[" + sep.join(json.dumps(v) for v in new) + "]"]; end = h.end(1); log.append((lab, old, new))
    return "".join(out) + text[end:], log


def same_but_centres(a, b):
    """both files with the 13 centres blanked are the same bytes"""
    blank = lambda t: LV.sub(lambda h: h.group(0).replace(h.group(1), "[]") if h.group(2).lower() in sp.UP_OF else h.group(0), t)  # noqa: E731
    return blank(a) == blank(b)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("inp"); ap.add_argument("out"); ap.add_argument("--page", required=True); a = ap.parse_args()
    t = Path(a.inp).read_text(encoding="utf-8"); E, blob, *_ = sp.load(a.page); n, log = patch(t, E, blob)
    if not len(LV.findall(t)) >= 24 or not same_but_centres(t, n) or json.loads(n)["rig"]["nv"] != [m["vc"] for m in E.values()]:
        raise SystemExit("Q564_REFUSED: the file is not the Base · Female rig of this page")
    Path(a.out).write_text(n, encoding="utf-8")
    for r in log:
        print("  ", *r)
    print(f"Q564_RIG {len(log)} spine centres changed, every other byte identical")
