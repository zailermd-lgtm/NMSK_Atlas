#!/usr/bin/env python3
"""Q403: the Q394 open-defect list after the rest-pose leftovers and the axillary pose-space correctives -- every (state, structure)
still outside the skin, its numbers, its value on the Q402 page under the same test, and the reason (the earlier entry's reason when
it was listed; else why Q403 left it). Same logic as scripts/anatomy/q402/open_list_q402.py.

    python3 scripts/anatomy/q403/open_list_q403.py --before V_Q402.json --after V_Q403.json --page viewer_zan_atlas [--out FILE]

V_*.json: scripts/anatomy/q394/verify_under_skin_q394.py --json on the Q402 page and on the Q403 page (geometry + rig)."""
from __future__ import annotations

import argparse, json, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
TOL_N, TOL_MM = 0.02, 0.25
ARM = ("sh_abd", "sh_flex", "arm_elbow")
WORSE_ARM = ("the axillary pose-space corrective (skin moved out over what was outside at the sampled shoulder poses, then what was "
             "still outside moved in) changes the surroundings of this structure in this pose: between the grid's sample poses the "
             "corrective is interpolated, and a structure moved in at one node can sit differently at another; open")
WORSE_REST = ("the Q403 rest-pose placement of a neighbouring structure, or the re-decoded weights of a moved structure, changes it here; open")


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
                r = ("Q403: worse than on the Q402 page: " + (WORSE_ARM if s in ARM else WORSE_REST) + " (docs/Q403_axilla_corrective.md)" if w else
                     ("Q403: outside on the Q402 page too (it was not on the list); not changed by Q403; open" if b["n"] else
                      "Q403: newly outside, within the tolerance of the Q402 value; open"))
            rows.append(dict(state=s, id=k, n=v["n"], nv=v["nv"], max_mm=v["max_mm"], p95_mm=v["p95_mm"], region=v["region"],
                             q402_page_same_test={"n": b["n"], "max_mm": b["max_mm"]}, worse_than_before=bool(w), reason=r))
    now = {(r["state"], r["id"]) for r in rows}
    fixed = 0
    for e in old.get("open", []):                 # entries of the previous list that are no longer outside: kept, marked fixed
        if (e["state"], e["id"]) not in now:
            fixed += 1
            rows.append(dict(e, n=0, max_mm=0.0, p95_mm=0.0, fixed_by=e.get("fixed_by") or "Q403", reason=e["reason"] if e.get("fixed_by") else "Q403: no longer outside "
                             "(fixed by the rest-pose placement or the axillary pose-space corrective); kept for the record of the earlier census. Was: " + e.get("reason", "")))
    doc = dict(schema="nmsk.q394.open_defects.v4", page=a.page, generated="2026-11-30",
               note=old.get("note", "") + (" Updated by Q403 (rest-pose leftovers placed by rule; axillary pose-space correctives; values before = the Q402 page)." if "Q403" not in old.get("note", "") else ""),
               open=rows)
    out.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Q403_OPEN_LIST {a.page}: {len(rows) - fixed} residuals ({worse} worse than on the Q402 page) + {fixed} fixed entries kept -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
