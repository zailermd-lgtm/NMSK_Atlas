#!/usr/bin/env python3
"""Q539: recompute the placements of the structure levator_ani in data/derived/Q220_parts_zbase_{m,f}.json with the Q219 / Q323 rules on the real
muscle meshes (iliococcygeus, pubococcygeus, pubo-analis; geomlib.Z_STRUCTURE) instead of the tendinous arch. Only this structure's rows change; the
rest of the two files is left as it is (they were derived on older page builds).

    python3 scripts/anatomy/q219/build_parts.py                      # first: the parts table with the new mapping
    python3 scripts/anatomy/q539/parts_levator_q539.py <Base M page dir> <Base F page dir>"""
import json
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(REPO / "scripts/anatomy/q219"), str(REPO)]
import build_geometry as B  # noqa: E402
import geomlib as G  # noqa: E402

ST = "levator_ani"


def main() -> int:
    parts = [p for p in json.loads(B.TABLE.read_text())["parts"] if p["structure_id"] == ST]
    for key, d in zip(("zbase_m", "zbase_f"), sys.argv[1:]):
        G.BODIES[key] = dict(G.BODIES[key], path=sorted(Path(d).glob("atlas_viewer*.html"))[0])
        body = B.Body(key)
        f = REPO / f"data/derived/Q220_parts_{key}.json"
        doc = json.loads(f.read_text())
        old = {(r["part_id"], r["side"]): r for r in doc["placed"] if r["structure_id"] == ST}
        at = min(i for i, r in enumerate(doc["placed"]) if r["structure_id"] == ST)
        ids = {p["id"] for p in parts}
        doc["placed"] = [r for r in doc["placed"] if r["structure_id"] != ST]
        doc["text_only"] = [r for r in doc["text_only"] if r["part_id"] not in ids]
        new = []
        for p in parts:
            rule = (p["geometry"] or {}).get("rule")
            if not rule:
                doc["text_only"].append({"part_id": p["id"], "reason": "no geometry rule defined for this part (text-only part)"})
                continue
            p = dict(p, _zpats=[i[:-2] + "_{s}" for i in p["maps_to"]["part_ids"]["zan_m"] if i.endswith("_r")], _structure_zpats=[])
            why = {}
            for s in "rl":
                row, w = B.RULES[rule](body, p, s)
                if row is None:
                    why[s] = w; continue
                new.append({**row, "part_id": p["id"], "structure_id": ST, "side": s, "rule": rule, "part_type": p["part_type"], "verification": p["verification"]})
                o = old.get((p["id"], s))
                print(key, p["id"], s, row["position_mm"], "error", row["error_bound_mm"], "| was", o and (o["position_mm"], o["mesh_ids"]))
            if why:
                doc["text_only"].append({"part_id": p["id"], "reason": "; ".join(f"{k}: {v}" for k, v in why.items()), "rule_tried": rule, **({"partial": True} if len(why) < 2 else {})})
                print(key, p["id"], why)
        doc["placed"][at:at] = new
        c = doc["counts"]
        c["placed"], c["parts_with_a_placement"], c["text_only"] = len(doc["placed"]), len({r["part_id"] for r in doc["placed"]}), len(doc["text_only"])
        c["placed_by_rule"] = dict(Counter(r["rule"] for r in doc["placed"])); c["placed_by_class"] = dict(Counter(r["source_class"] for r in doc["placed"]))
        doc["levator_ani_q539"] = "placements of levator_ani recomputed on the muscle's own meshes (scripts/anatomy/q539/parts_levator_q539.py)"
        f.write_text(json.dumps(doc, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
