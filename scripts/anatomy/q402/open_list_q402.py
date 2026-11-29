#!/usr/bin/env python3
"""Q402: the Q394 open-defect list after the helper rig -- every (state, structure) still outside the skin, its numbers, its value
on the Q400 rig under the same test, and the reason (the Q400 entry's reason when it was listed; else why Q402 left it).

    python3 scripts/anatomy/q402/open_list_q402.py --before V_Q400.json --after V_Q402.json --page viewer_zan_atlas [--out FILE]

V_*.json: scripts/anatomy/q394/verify_under_skin_q394.py --json on the same page with the Q400 rig and with the Q402 rig."""
from __future__ import annotations

import argparse, json, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
TOL_N, TOL_MM = 0.02, 0.25


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--before", required=True)
    ap.add_argument("--after", required=True)
    ap.add_argument("--page", required=True)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    out = Path(a.out) if a.out else REPO / f"data/derived/Q394_open_defects_{a.page}.json"
    old = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {"open": []}
    why = {(e["state"], e["id"]): e.get("reason", "") for e in old.get("open", [])}
    B = json.loads(Path(a.before).read_text(encoding="utf-8"))["states"]
    A = json.loads(Path(a.after).read_text(encoding="utf-8"))["states"]
    rows, worse = [], 0
    for s, d in A.items():
        for k, v in d.items():
            b = B.get(s, {}).get(k, {"n": 0, "max_mm": 0.0})
            w = v["n"] > b["n"] + max(2, TOL_N * b["n"]) or v["max_mm"] > b["max_mm"] + TOL_MM
            worse += w
            r = why.get((s, k), "")
            if w or not r:
                r = ("Q402: worse than with the Q400 rig: the helper rig (per-plane weights of the skin and / or of structures round "
                     "it) moves its surroundings differently in this pose, and no per-plane skin-follow of its own was kept (refused "
                     "by a worse state or the tube guard, or not in the shoulder region); open (docs/Q402_axillary_helper.md)" if w else
                     ("Q402: outside with the Q400 rig too (it was not on the list); not changed by the helper rig; open" if b["n"] else
                      "Q402: newly outside with the helper rig, within the tolerance of the Q400 value; open"))
            rows.append(dict(state=s, id=k, n=v["n"], nv=v["nv"], max_mm=v["max_mm"], p95_mm=v["p95_mm"], region=v["region"],
                             q400_rig_same_test={"n": b["n"], "max_mm": b["max_mm"]}, worse_than_before=bool(w), reason=r))
    now = {(r["state"], r["id"]) for r in rows}
    fixed = 0
    for e in old.get("open", []):                 # entries of the previous list that are no longer outside: kept, marked fixed
        if (e["state"], e["id"]) not in now:
            fixed += 1
            rows.append(dict(e, n=0, max_mm=0.0, p95_mm=0.0, fixed_by="Q402", reason="Q402: no longer outside with the helper rig "
                             "(fixed); kept for the record of the earlier census. Was: " + e.get("reason", "")))
    doc = dict(schema="nmsk.q394.open_defects.v4", page=a.page, generated="2026-11-29",
               note=old.get("note", "") + " Updated by Q402 (axillary helper segments in the pose rig; values before = the Q400 rig).",
               open=rows)
    out.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Q402_OPEN_LIST {a.page}: {len(rows) - fixed} residuals ({worse} worse than with the Q400 rig) + {fixed} fixed entries kept -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
