#!/usr/bin/env python3
"""Q513: write data/literature/TRACKING_q513.md, the readable tracking list (every paper scanned, what was taken, status)."""
import json
from collections import Counter, defaultdict
from pathlib import Path

D = Path(__file__).resolve().parents[2] / "data" / "literature"
P = json.loads((D / "papers_q513.json").read_text(encoding="utf-8"))["papers"]
R = json.loads((D / "records_q513.json").read_text(encoding="utf-8"))["records"]
by = defaultdict(list)
for r in R:
    by[r["source"]["paper_id"]].append(r)
L = ["# Q513 literature tracking list", "", "Generated from papers_q513.json / records_q513.json by scripts/literature/tracking_md_q513.py. "
     "Only **verified** records may be used by the atlas; abstract-only facts carry the \"recalled / unverified\" badge.", "",
     "Papers: %d (%s). Records: %d (%s)." % (len(P), ", ".join("%s %d" % kv for kv in Counter(p["outcome"] for p in P).most_common()), len(R),
                                            ", ".join("%s %d" % kv for kv in Counter(r["verification"]["status"] for r in R).most_common())), "",
     "| paper | year | first author | topics | access | outcome | records (verified / total) | link | reason |", "|---|---|---|---|---|---|---|---|---|"]
for p in sorted(P, key=lambda p: (p["outcome"] != "extracted", -len(by[p["paper_id"]]), p["paper_id"])):
    rs = by[p["paper_id"]]; nv = sum(r["verification"]["status"] == "verified" for r in rs)
    link = ("https://doi.org/" + p["doi"]) if p.get("doi") else ("https://pubmed.ncbi.nlm.nih.gov/%s/" % p["pmid"] if p.get("pmid") else "")
    t = (p.get("title") or "").replace("|", "/")[:90]
    L.append("| %s %s | %s | %s | %s | %s | %s | %d / %d | %s | %s |" % (p["paper_id"], t, p.get("year") or "", p.get("first_author") or "", ",".join(p.get("topics") or []),
             p.get("access"), p.get("outcome"), nv, len(rs), link, (p.get("reason") or "").replace("|", "/")[:80]))
L += ["", "## Records by structure (verified only)", ""]
vs = defaultdict(list)
for r in R:
    if r["verification"]["status"] == "verified":
        for s in r["structures"]:
            vs[s.get("atlas_id") or ("(no atlas id) " + s["name"])].append(r["rec_id"])
for k in sorted(vs):
    L.append("- **%s**: %s" % (k, ", ".join(sorted(set(vs[k])))))
(D / "TRACKING_q513.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("TRACKING_OK", len(P), len(R))
