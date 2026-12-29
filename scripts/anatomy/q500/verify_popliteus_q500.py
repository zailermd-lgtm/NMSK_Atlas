#!/usr/bin/env python3
"""Q500: the popliteus in POSE, measured on the page's own rig blob (offline replica, as verify_knee_glide_q497.py).

SUPERSEDED by scripts/anatomy/q502/verify_popliteus_q502.py (owner 2026-12-29: the length is not constant in every position): the
"within 5 % of rest" cells below encode the rejected Q500 goal and FAIL on purpose on the Q502 build. Kept for the record.

    python3 scripts/anatomy/q500/verify_popliteus_q500.py <built page dir> [<another>] [--json OUT]

Cells per side and knee angle 45 / 90 / 120 / 140 (hip at rest); the limits are this project's convention for the Q500 display rule:
  side < 0 (the centre line passes behind the flexion axis); length within 5 % of rest (near its rest length);
  added bend <= 40 deg (q384 measure);
  centre line inside a knee bone no more than at rest; moment arm -dL/dq >= -6 mm (no flip to a clear extensor) at 45-120 deg;
  at 140 deg (the slider bound, where -dL/dq would need 145 deg) the moment arm is only reported and the cell is: shorter than at 90 deg.
Prints Q500_POP_OK / Q500_POP_FAIL n."""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "q497"))
import knee_q497 as K  # noqa: E402
import verify_knee_glide_q497 as V  # noqa: E402

LIM = dict(dlen=5.0, bend=40.0, ma=-6.0)
BAD: list[str] = []


def say(ok, msg):
    print(("OK   " if ok else "FAIL ") + msg)
    if not ok:
        BAD.append(msg)


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    jf = None
    if "--json" in args:
        k = args.index("--json"); jf = args[k + 1]; del args[k:k + 2]
    K.TISSUES = ["popliteus"]
    K.POSES = {"rest": {}, "k45": {"knee": 45}, "k90": {"knee": 90}, "k120": {"knee": 120}, "k140": {"knee": 140}}
    out = {}
    with tempfile.TemporaryDirectory() as t:
        for a in args:
            d = Path(a).resolve(); key = "base_f" if "female" in d.name else "base_m"; tag = ("F " if key == "base_f" else "M ") + d.parent.name
            res = K.run(key, str(d), str(V.rig_of(d, Path(t))), cache=None, sides="rl"); out[tag] = res
            for sid, x in sorted(res.items()):
                for p in ("k45", "k90", "k120", "k140"):
                    v = x[p]
                    say(v["side"] < 0, "[%s] %s %s: behind the knee axis (side %+.1f mm)" % (tag, sid, p, v["side"]))
                    say(abs(v["dlen"]) <= LIM["dlen"], "[%s] %s %s: near its rest length, within %g %% (%+.1f %%)" % (tag, sid, p, LIM["dlen"], v["dlen"]))
                    say(v["bend_add"] is not None and v["bend_add"] <= LIM["bend"], "[%s] %s %s: added bend <= %g deg (%s)" % (tag, sid, p, LIM["bend"], v["bend_add"]))
                    say(v["bone"] <= x["rest"]["bone"], "[%s] %s %s: centre line in bone no more than at rest (%d vs %d)" % (tag, sid, p, v["bone"], x["rest"]["bone"]))
                    if p == "k140":                # -dL/dq from q +/- 5 deg reaches 145 deg, past the slider's 140 deg bound: reported, no cell
                        print("REPORT [%s] %s k140: moment arm %+.1f mm (from 135 / 145 deg; 145 is past the slider bound)" % (tag, sid, v["ma"]))
                        say(v["L"] < x["k90"]["L"], "[%s] %s k140: shorter than at 90 deg (%.1f < %.1f mm)" % (tag, sid, v["L"], x["k90"]["L"]))
                    else:
                        say(v["ma"] >= LIM["ma"], "[%s] %s %s: moment arm >= %g mm (%+.1f)" % (tag, sid, p, LIM["ma"], v["ma"]))
    if jf:
        Path(jf).write_text(json.dumps(out, indent=1))
    print("Q500_POP_OK" if not BAD else "Q500_POP_FAIL %d" % len(BAD))
    return 0 if not BAD else 1


if __name__ == "__main__":
    raise SystemExit(main())
