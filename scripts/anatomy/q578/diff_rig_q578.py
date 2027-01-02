#!/usr/bin/env python3
"""Q578: proof that the rule touched only its own structures: every weight chunk, offset chunk and rig entry of the two files compared.

    python3 scripts/anatomy/q578/diff_rig_q578.py BEFORE.json AFTER.json   -> DIFF_RIG_Q578_OK / _FAIL"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "q562"))
from diff_rig_q562 import chunks  # noqa: E402


def main():
    d0, W0, C0, h0, c0 = chunks(sys.argv[1]); d1, W1, C1, h1, c1 = chunks(sys.argv[2]); q = d1["rig"].get("q578") or {}; listed = set(q.get("indices") or [])
    w = [i for i in W0 if W0[i] != W1.get(i)]; cg = [k for k in C0 if k in C1 and C0[k] != C1[k]]; gone = [k for k in C0 if k not in C1]; new = [k for k in C1 if k not in C0]
    hd = [k for k in set(h0) | set(h1) if k != "q578" and h0.get(k) != h1.get(k)] + ([] if d0["rig"].get("q562") == d1["rig"].get("q562") else ["q562"])
    top = [k for k in set(d0) | set(d1) if k not in ("rig", "weights_zlib_b64", "corrective_zlib_b64") and d0.get(k) != d1.get(k)]; c1 = [c for c in c1 if not c["id"].endswith("_q578")]
    ok = bool(q) and set(w) <= listed and set(W0) == set(W1) and not cg and not hd and not top and c0 == c1 and all(k[1] in listed and k[0].startswith(("hip_", "elbow_", "forearm_")) for k in gone) and all(k[1] in listed and k[0].endswith("_q578") for k in new)
    print("weights: %d of %d chunks differ (all listed: %s); offsets: %d of %d kept chunks differ, %d dropped, %d new; other rig keys changed: %s" % (len(w), len(W0), set(w) <= listed, len(cg), len(C0) - len(gone), len(gone), len(new), hd + top or "none"))
    print("%s: %d structures listed" % ("DIFF_RIG_Q578_OK" if ok else "DIFF_RIG_Q578_FAIL", len(q.get("structures") or []))); return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
