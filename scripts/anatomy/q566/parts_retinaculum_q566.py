#!/usr/bin/env python3
"""Q566: take the structure peroneal_retinaculum (superior fibular retinaculum) out of the placed rows of data/derived/Q220_parts_zbase_{m,f}.json.

The Z meshes with that source label (peroneal_retinaculum_r, zan_superior_fibular_retinaculum_l) are the inferior extensor retinaculum: they never
reach the fibula (closest 6.5 mm), see data/anatomy/relabels_q532.json. geomlib.Z_STRUCTURE says so, and the two placements derived from that mesh go.
Only this structure's rows change.  Idempotent.

    python3 scripts/anatomy/q219/build_parts.py                      # first: the parts table with the new mapping
    python3 scripts/anatomy/q566/parts_retinaculum_q566.py"""
import json
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ST = "peroneal_retinaculum"
WHY = "no mesh of the superior fibular retinaculum on this body: the mesh with that source label is the inferior extensor retinaculum (Q566)"


def main() -> int:
    for key in ("zbase_m", "zbase_f"):
        f = REPO / f"data/derived/Q220_parts_{key}.json"
        doc = json.loads(f.read_text())
        gone = sorted({r["part_id"] for r in doc["placed"] if r["structure_id"] == ST})
        doc["placed"] = [r for r in doc["placed"] if r["structure_id"] != ST]
        for r in doc["text_only"]:
            if r["part_id"] in gone or (r["part_id"].startswith(ST + ".") and r.get("rule_tried")):
                r["reason"] = WHY
                r.pop("partial", None)
        c = doc["counts"]
        c["placed"], c["parts_with_a_placement"], c["text_only"] = len(doc["placed"]), len({r["part_id"] for r in doc["placed"]}), len(doc["text_only"])
        c["placed_by_rule"] = dict(Counter(r["rule"] for r in doc["placed"])); c["placed_by_class"] = dict(Counter(r["source_class"] for r in doc["placed"]))
        f.write_text(json.dumps(doc, indent=1) + "\n")
        print(key, "removed", gone)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
