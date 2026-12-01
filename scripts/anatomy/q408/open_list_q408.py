#!/usr/bin/env python3
"""Q408: the Q394 open-defect list after the fold-free re-solve of the pose-space correctives (shoulder: harmonic fill of the
corrective where it newly folds the skin, cover-checked per node; hip: solved and damped between the grid nodes too) and, on
Base · Female, the skin seam binding re-solved within 50 mm -- every (state, structure) still outside the skin, its numbers, its
value on the Q404 page under the same test, and the reason. Same logic as open_list_q404.py.

    python3 scripts/anatomy/q408/open_list_q408.py --before V_Q404.json --after V_Q408.json --page viewer_zan_atlas [--out FILE]"""
from __future__ import annotations

import argparse, json, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
TOL_N, TOL_MM = 0.02, 0.25
ARM = ("sh_abd", "sh_flex", "arm_elbow", "hipknee")
WORSE_ARM = ("the Q408 fold-free re-solve of a pose-space corrective (the skin is smoothed where the corrective folded it; shoulder "
             "nodes cover-checked, hip damped between the nodes) or, on Base · Female, the seam binding re-solved within 50 mm changes "
             "the surroundings of this structure in this pose; open")
WORSE_REST = ("the Q408 change of the skin binding changes it here; open")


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
                r = ("Q408: worse than on the Q404 page: " + (WORSE_ARM if s in ARM else WORSE_REST) + " (docs/Q408_posing.md)" if w else
                     ("Q408: outside on the Q404 page too (it was not on the list); not changed by Q408; open" if b["n"] else
                      "Q408: newly outside, within the tolerance of the Q404 value; open"))
            rows.append(dict(state=s, id=k, n=v["n"], nv=v["nv"], max_mm=v["max_mm"], p95_mm=v["p95_mm"], region=v["region"],
                             q404_page_same_test={"n": b["n"], "max_mm": b["max_mm"]}, worse_than_before=bool(w), reason=r))
    now = {(r["state"], r["id"]) for r in rows}
    fixed = 0
    for e in old.get("open", []):                 # entries of the previous list that are no longer outside: kept, marked fixed
        if (e["state"], e["id"]) not in now:
            fixed += 1
            rows.append(dict(e, n=0, max_mm=0.0, p95_mm=0.0, fixed_by=e.get("fixed_by") or "Q408", reason=e["reason"] if e.get("fixed_by") else "Q408: no longer outside "
                             "(after the fold-free corrective re-solve or the seam binding change); kept for the record of the earlier census. Was: " + e.get("reason", "")))
    doc = dict(schema="nmsk.q394.open_defects.v4", page=a.page, generated="2026-12-01",
               note=old.get("note", "") + (" Updated by Q408 (fold-free re-solve of the pose-space correctives; values before = the Q404 page)." if "Q408" not in old.get("note", "") else ""),
               open=rows)
    out.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Q408_OPEN_LIST {a.page}: {len(rows) - fixed} residuals ({worse} worse than on the Q404 page) + {fixed} fixed entries kept -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
