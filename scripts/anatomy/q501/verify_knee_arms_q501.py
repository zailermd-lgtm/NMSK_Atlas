#!/usr/bin/env python3
"""Q501: offline check of the knee moment arms the page carries (its own nmsk-moments block, decoded as the Learn panel does).
    python3 scripts/anatomy/q501/verify_knee_arms_q501.py DIR...     (Base M / Base F page dirs)
Cells: sartorius has a knee row and is a flexor at 0/45/90; gracilis is a flexor at every angle with no 'ambiguous' flag; rectus femoris and
each vastus are extensors whose arm changes >= 2 mm over 0/45/90 (not the wrap-radius constant); hamstrings flexors and not equal to the wrap
radius at 0 deg; left and right agree within 3 mm; every Q501 row is badged 'rule-based / our convention' and the method text says so."""
import base64, json, re, sys, zlib
from pathlib import Path

def block(d):
    for h in sorted(Path(d).glob("*.html")):
        s = h.read_text(encoding="utf-8")
        m = re.search(r'<script type="application/json" id="nmsk-moments">(.*?)</script>', s, re.S)
        if m:
            return json.loads(zlib.decompress(base64.b64decode(json.loads(m.group(1))["z"])))
    raise SystemExit("no nmsk-moments block in %s" % d)

def main(dirs):
    bad = 0
    for d in dirs:
        P = block(d); S = P["s"]; tag = Path(d).parent.name + "/" + Path(d).name
        def cell(name, ok, info=""):
            nonlocal bad
            print("%s %s: %s %s" % ("OK  " if ok else "FAIL", tag, name, info)); bad += (not ok)
        def kn(sid):
            e = S.get(sid, {}).get("j", {}).get("knee_" + sid[-1])
            return e[3]["flex"] if e else None
        for sd in "lr":
            v = kn("sartorius_" + sd); cell("sartorius_%s knee flexor at 0/45/90" % sd, bool(v) and all(x > 0 for x in v), v)
            v = kn("gracilis_" + sd); fl = [f for f in S["gracilis_" + sd]["f"] if "ambiguous" in f]
            cell("gracilis_%s knee flexor at 0/45/90, side not ambiguous" % sd, bool(v) and all(x > 0 for x in v) and not fl, v)
            for m in ("rectus_femoris", "vastus_intermedius", "vastus_lateralis", "vastus_medialis"):
                v = kn(m + "_" + sd)
                cell("%s_%s knee extensor varying >= 2 mm" % (m, sd), bool(v) and all(x < 0 for x in v) and max(v) - min(v) >= 2.0, v)
            for m in ("biceps_femoris", "semimembranosus", "semitendinosus"):
                v = kn(m + "_" + sd); w = S[m + "_" + sd].get("w", {}).get("knee_" + sd)
                cell("%s_%s knee flexor, 0-deg arm not the wrap radius" % (m, sd), bool(v) and all(x > 0 for x in v) and (w is None or abs(v[0] - w) > 0.5), "%s w=%s" % (v, w))
        for m in ("sartorius", "gracilis", "rectus_femoris", "vastus_intermedius", "vastus_lateralis", "semimembranosus", "semitendinosus", "biceps_femoris"):
            a, b = kn(m + "_l"), kn(m + "_r")
            cell("%s left/right within 3 mm" % m, bool(a and b) and max(abs(x - y) for x, y in zip(a, b)) <= 3.0, "%s %s" % (a, b))
        q5 = [f for x in S.values() for f in x["f"] if "(Q501)" in f]
        cell("every Q501 knee row badged 'rule-based / our convention' (%d rows)" % len(q5), bool(q5) and all("rule-based / our convention" in f for f in q5))
        t = P.get("method", {}).get("text", "")
        cell("method text names Q501 and 'rule-based / our convention', keeps 'not a measurement'", "Q501" in t and "rule-based / our convention" in t and "not a measurement" in t)
    print("Q501_KNEE_OK" if not bad else "Q501_KNEE_FAIL %d" % bad)
    return 1 if bad else 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
