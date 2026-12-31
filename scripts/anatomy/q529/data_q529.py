#!/usr/bin/env python3
"""Q529: calibre rows of the Q529 structures in data/anatomy/calibre.json (only those ids; every other row unchanged).

    python3 scripts/anatomy/q529/data_q529.py SRC_ROOT        # SRC_ROOT holds viewer_zan_atlas/ and viewer_base_female/ (the Q529 source)

Same measure and levels as scripts/anatomy/q240/make_calibre.py (tube_diameter, level_of) on the page's own mesh of each id.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "scripts/anatomy/q240"))
sys.path.insert(0, str(REPO / "scripts/anatomy/q388"))
import make_calibre as MC  # noqa: E402
import lib388 as L  # noqa: E402

IDS = ["lumbar_root_L1", "lumbar_root_L2", "lumbar_root_L3", "lumbar_root_L4", "posterior_cutaneous_n_forearm"]  # the posterior femoral cutaneous nerve keeps its row (its thigh part is unchanged)


def main() -> int:
    root = Path(sys.argv[1])
    doc = json.loads(MC.OUT.read_text(encoding="utf-8"))
    for d in ("viewer_zan_atlas", "viewer_base_female"):
        P = L.LazyPage(root / d)
        tab = doc["pages"][d]["c"]
        for b in IDS:
            for s in "rl":
                k = f"{b}_{s}"
                if k not in P:
                    continue
                r = MC.tube_diameter(P[k]["V"].astype(float), P[k]["F"].astype(np.int64))
                dm = r["diameter_mm"]
                lv, pr = MC.level_of("n", dm, k)
                old = tab.get(k)
                tab[k] = ["n", dm, lv, pr]
                print(d, k, old, "->", tab[k])
        MC.retally(doc["pages"][d])
    MC.OUT.write_text(json.dumps(doc, separators=(",", ":")) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
