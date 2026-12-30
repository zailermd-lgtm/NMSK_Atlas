#!/usr/bin/env python3
"""Q513: structural check of the literature database (data/literature/README.md).

    python3 scripts/literature/check_lit_q513.py [--dir data/literature] [--parts build/q309/viewer_zan_atlas/parts_data.json]

FAIL: bad schema, duplicate ids, record -> untracked paper, n_records mismatch, number without unit, missing quote,
      a number not found in its quote (unless the locator is a table/figure), unknown atlas_id, abstract_only record on a
      full-text paper (or the reverse), an unverified record referenced from data/anatomy or viewer/.
Prints counts by kind / verification status / paper outcome. Exit 1 on any FAIL.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KINDS = {"crossing", "overlap", "footprint", "twist", "attachment_point"}
VSTAT = {"unverified", "verified", "mismatch", "abstract_only"}
OUTC = {"extracted", "no_usable_data", "rejected", "not_accessible"}
ACC = {"full_text", "abstract_only", "none"}
fails = []
WORDS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
         "seventeen eighteen nineteen twenty").split()


def fail(msg):
    fails.append(msg)
    print("FAIL " + msg)


def num_in(x, text):
    if x is None:
        return True
    s = ("%g" % x) if isinstance(x, (int, float)) else str(x)
    alts = {s, s.replace(".", ","), s.replace("-", "\u2212")}
    if isinstance(x, float) and x == int(x):
        alts |= {str(int(x)), "%.1f" % x}
    if isinstance(x, (int, float)) and x == int(x) and 0 <= x < len(WORDS):  # numbers written in words ("ten")
        alts.add(WORDS[int(x)])
    # a JSON float drops trailing zeros ("2.70" -> 2.7): allow them after a decimal value
    return any(re.search(r"(?i)(?<![\d.\w])" + re.escape(a) + (r"0*" if "." in a or "," in a else "") + r"(?![\d])", text) for a in alts)


def main(argv):
    d = ROOT / "data" / "literature"; parts = ROOT / "build" / "q309" / "viewer_zan_atlas" / "parts_data.json"
    if "--dir" in argv:
        d = Path(argv[argv.index("--dir") + 1])
    if "--parts" in argv:
        parts = Path(argv[argv.index("--parts") + 1])
    P = json.loads((d / "papers_q513.json").read_text(encoding="utf-8"))
    R = json.loads((d / "records_q513.json").read_text(encoding="utf-8"))
    if P.get("schema") != "q513-papers-1" or R.get("schema") != "q513-records-1":
        fail("schema tags")
    ids = set()
    if parts.exists():
        ids = {p["st"] for p in json.loads(parts.read_text(encoding="utf-8"))["parts"] if p.get("st")}
    papers = {}
    for p in P["papers"]:
        k = p.get("paper_id")
        if not k or k in papers:
            fail("paper id missing/duplicate: %s" % k)
        papers[k] = p
        if p.get("outcome") not in OUTC or p.get("access") not in ACC:
            fail("paper %s outcome/access %s/%s" % (k, p.get("outcome"), p.get("access")))
        if k.startswith("pmid:") and str(p.get("pmid")) != k[5:]:
            fail("paper %s pmid field %s" % (k, p.get("pmid")))
    per = Counter(); seen = set()
    for r in R["records"]:
        rid = r.get("rec_id", "?")
        if rid in seen:
            fail("duplicate rec_id %s" % rid)
        seen.add(rid)
        if r.get("kind") not in KINDS:
            fail("%s kind %s" % (rid, r.get("kind")))
        src = r.get("source") or {}; pid = src.get("paper_id"); per[pid] += 1
        if pid not in papers:
            fail("%s -> untracked paper %s" % (rid, pid)); continue
        q = (src.get("quote") or "").strip(); loc = src.get("locator") or ""
        if not q or not loc:
            fail("%s quote/locator missing" % rid)
        if len(q.split()) > 60:
            fail("%s quote %d words > 60" % (rid, len(q.split())))
        nums = [r.get(f) for f in ("value", "sd", "min", "max") if r.get(f) is not None]
        if nums and not r.get("unit"):
            fail("%s numbers without unit" % rid)
        tab = re.match(r"\s*(table|fig|figure|supplement)", loc, re.I)
        for x in nums:
            if not num_in(x, q) and not tab:
                fail("%s number %s not in its quote (locator %s)" % (rid, x, loc))
        for s in r.get("structures") or []:
            a = s.get("atlas_id")
            if a and ids and a not in ids:
                fail("%s unknown atlas_id %s" % (rid, a))
        v = (r.get("verification") or {}).get("status")
        if v not in VSTAT:
            fail("%s verification %s" % (rid, v))
        acc = papers[pid].get("access")
        if (v == "abstract_only") != (acc == "abstract_only"):
            fail("%s status %s but paper access %s" % (rid, v, acc))
    for k, p in papers.items():
        if p.get("outcome") == "extracted" and int(p.get("n_records") or 0) != per.get(k, 0):
            fail("paper %s n_records %s vs %d records" % (k, p.get("n_records"), per.get(k, 0)))
        if p.get("outcome") != "extracted" and per.get(k):
            fail("paper %s outcome %s but has %d records" % (k, p.get("outcome"), per[k]))
    ok = {r["rec_id"] for r in R["records"] if (r.get("verification") or {}).get("status") == "verified"}
    for base in ("data/anatomy", "viewer"):
        for f in (ROOT / base).rglob("*"):
            if f.is_file() and f.suffix in (".json", ".js", ".py"):
                for m in set(re.findall(r"q513_[a-z_]+_[a-z0-9_]+", f.read_text(encoding="utf-8", errors="ignore"))):
                    if m in seen and m not in ok:
                        fail("%s uses unverified record %s" % (f.relative_to(ROOT), m))
    print("papers %d: %s" % (len(papers), dict(Counter(p["outcome"] for p in papers.values()))))
    print("records %d: kind %s" % (len(R["records"]), dict(Counter(r["kind"] for r in R["records"]))))
    print("verification: %s" % dict(Counter((r.get("verification") or {}).get("status") for r in R["records"])))
    print("Q513_LIT_%s %d" % ("FAIL" if fails else "OK", len(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
