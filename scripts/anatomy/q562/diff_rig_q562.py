#!/usr/bin/env python3
"""Q562: proof that the rule touched only its own structures: every weight chunk, corrective chunk and rig entry of the two files compared.

    python3 scripts/anatomy/q562/diff_rig_q562.py BEFORE.json AFTER.json   -> DIFF_RIG_Q562_OK / _FAIL"""
import base64
import json
import sys
import zlib


def chunks(f):
    d = json.load(open(f, encoding="utf-8")); r = d["rig"]
    wb = zlib.decompress(base64.b64decode(d["weights_zlib_b64"])); cb = zlib.decompress(base64.b64decode(d["corrective_zlib_b64"]))
    W = {e[0]: (e[1], e[2], tuple(e[3]), e[5], wb[e[4]:e[4] + ((e[1] + 7) >> 3) + (2 * e[2] - 1) * e[5]]) for e in r["skin"]}
    C = {}
    for c in (r.get("correctives") or []) + (r.get("correctives_1d") or []):
        for si, nv, o, nn, nc in c["ent"]:
            n = 12 * nv + 2 * nn; p = (o + n) % 2
            C[(c["id"], si)] = (nv, nn, nc, cb[o:o + n], cb[o + n + p:o + n + p + 6 * nn * nc])
    head = {k: v for k, v in r.items() if k not in ("skin", "correctives", "correctives_1d", "q562")}
    hc = [{k: v for k, v in c.items() if k != "ent"} for c in (r.get("correctives") or []) + (r.get("correctives_1d") or []) if not c["id"].endswith("_q562")]
    return d, W, C, head, hc


def main():
    d0, W0, C0, h0, c0 = chunks(sys.argv[1]); d1, W1, C1, h1, c1 = chunks(sys.argv[2])
    q = d1["rig"].get("q562") or {}; n = len(q.get("structures") or [])
    w = [i for i in W0 if W0[i] != W1.get(i)]; cg = [k for k in C0 if k in C1 and C0[k] != C1[k]]; gone = [k for k in C0 if k not in C1]
    new = [k for k in C1 if k not in C0]; hd = [k for k in set(h0) | set(h1) if h0.get(k) != h1.get(k)]
    top = [k for k in set(d0) | set(d1) if k not in ("rig", "weights_zlib_b64", "corrective_zlib_b64") and d0.get(k) != d1.get(k)]
    add = {}
    for k in ("segs", "helpers"):                                            # the carriers are appended: what was there stays, in place
        a, b = h0.get(k) or [], h1.get(k) or []; add[k] = len(b) - len(a)
        if k in hd and b[:len(a)] == a and add[k] == q.get("carriers"):
            hd.remove(k)
    listed = set(q.get("indices") or [])
    ok = set(w) <= listed and not cg and all(k[1] in listed and k[0].startswith("axilla_") for k in gone) and all(k[0].endswith("_q562") and k[1] in listed for k in new) and not hd and not top and c0 == c1 and set(W0) == set(W1)
    print("weights: %d of %d chunks differ (all listed: %s); correctives: %d of %d kept chunks differ, %d dropped, %d new; %d segments and %d helpers appended; other rig keys changed: %s"
          % (len(w), len(W0), set(w) <= listed, len(cg), len(C0) - len(gone), len(gone), len(new), add["segs"], add["helpers"], hd + top or "none"))
    print("%s: %d structures listed" % ("DIFF_RIG_Q562_OK" if ok else "DIFF_RIG_Q562_FAIL", n))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
