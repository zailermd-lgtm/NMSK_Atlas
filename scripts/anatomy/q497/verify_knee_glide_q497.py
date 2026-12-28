#!/usr/bin/env python3
"""Q497 verifier: do the soft tissues that cross the knee sit and change length in POSE the way their cited knee action says?
(Base · Male / Base · Female; offline replica of the page's own pose rig, read from the built page's nmsk-pose-rig block.)

    python3 scripts/anatomy/q497/verify_knee_glide_q497.py <built page dir> [<another>] [--json OUT]

Measures: scripts/anatomy/q497/knee_q497.py (side = mm along the knee's posed anterior direction where the centre line passes the flexion
axis, < 0 behind; ma = -dL/dq, flexor > 0; L = centre-line length). Cells (OK / FAIL), per side r and l:
  A  pes anserinus (sartorius, gracilis, semitendinosus) - cited knee FLEXORS (data/anatomy/muscle_actions_q283.json rows "flexes knee";
     Mohamed O, Perry J, Hislop H. Clin Biomech 2002;17:569-79, doi:10.1016/s0268-0033(02)00070-0: "six knee flexor muscles ...
     semitendinosus, semimembranosus, long and short head of the biceps femoris, gracilis and sartorious"):
     at knee 45/90/120: behind the axis by >= BEHIND mm (5 mm: our convention for "not right beside the knee"), ma > 0, length below rest
     and falling 45 -> 90 -> 120; added bend <= 35 deg (the Q384/Q478 limit); no more centre-line points inside bone near the knee than at rest.
  B  hamstrings (semimembranosus, biceps femoris), gastrocnemius, plantaris (same source / muscle_actions_q283 "flexes knee"): behind, ma > 0
     at 45/90/120. Popliteal artery / vein, tibial and common fibular nerves: behind the axis at every pose (recalled / unverified: they
     run through the popliteal fossa behind the knee - textbook, not checked today).
  C  quadriceps (rectus femoris, vasti) - cited knee EXTENSORS (muscle_actions_q283 "extends knee"; Herzog W, Read LJ. J Anat 1993;182:213-30,
     PMID 8376196, measured the quadriceps' sagittal moment arm against knee angle): in front of the axis, ma < 0 and longer at 45/90/120.
  D  rectus femoris, biarticular (muscle_actions_q283: "extends knee" + "flexes hip (only quadriceps head crossing the hip joint)"):
     hip flexion 90 shortens it (knee 0), hip extension 15 lengthens it, knee 90 with the hip at 90 lengthens it again.
  R  report only (no cell): popliteus, iliotibial tract (its fore-aft movement over the epicondyle is disputed in the literature, recalled /
     unverified), great saphenous vein, saphenous nerve.
Under-skin is not measured here: run scripts/anatomy/q394 (census) on the same pages.
Prints Q497_KNEE_OK / Q497_KNEE_FAIL n."""
from __future__ import annotations

import base64
import json
import sys
import tempfile
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import knee_q497 as K  # noqa: E402

BEHIND = 5.0
BAD: list[str] = []


def say(ok, msg):
    print(("OK   " if ok else "FAIL ") + msg)
    if not ok:
        BAD.append(msg)


def rig_of(d: Path, tmp: Path) -> Path:
    s = (d / "index.html").read_text(encoding="utf-8")
    i = s.index('id="nmsk-pose-rig">') + len('id="nmsk-pose-rig">'); j = s.index("</script>", i)
    blk = json.loads(s[i:j])
    src = {"rig": json.loads(zlib.decompress(base64.b64decode(blk["j"]))), "weights_zlib_b64": blk["w"]}
    if blk.get("c"):
        src["corrective_zlib_b64"] = blk["c"]
    f = tmp / ("rig_%s.json" % d.name); f.write_text(json.dumps(src)); return f


def check(tag, res):
    A = {"sartorius", "gracilis", "semitendinosus"}
    for sd in "rl":
        g = lambda b: res.get("%s_%s" % (b, sd))                         # noqa: E731
        for b in sorted(A):
            x = g(b)
            if not x:
                say(False, "[%s] %s_%s: no such structure" % (tag, b, sd)); continue
            for p in ("k45", "k90", "k120"):
                say(x[p]["side"] <= -BEHIND, "[%s] %s_%s %s: behind the knee axis by >= %g mm (side %+.1f mm)" % (tag, b, sd, p, BEHIND, x[p]["side"]))
                say(x[p]["ma"] > 0, "[%s] %s_%s %s: knee flexor in the pose, moment arm -dL/dq > 0 (%+.1f mm)" % (tag, b, sd, p, x[p]["ma"]))
                say(x[p]["bend_add"] is not None and x[p]["bend_add"] <= 35.0, "[%s] %s_%s %s: added bend <= 35 deg (%s)" % (tag, b, sd, p, x[p]["bend_add"]))
                say(x[p]["bone"] <= x["rest"]["bone"], "[%s] %s_%s %s: centre line inside bone near the knee no more than at rest (%d vs %d)" % (tag, b, sd, p, x[p]["bone"], x["rest"]["bone"]))
            L = [x[p]["L"] for p in ("rest", "k45", "k90", "k120")]
            say(all(L[k + 1] < L[k] for k in range(3)), "[%s] %s_%s: length falls with knee flexion rest/45/90/120 = %s mm" % (tag, b, sd, L))
        for b in ("semimembranosus", "biceps_femoris", "gastrocnemius", "plantaris"):
            x = g(b)
            if x:
                for p in ("k45", "k90", "k120"):
                    say(x[p]["side"] < 0 and x[p]["ma"] > 0, "[%s] %s_%s %s: behind the axis and a flexor (side %+.1f, ma %+.1f)" % (tag, b, sd, p, x[p]["side"], x[p]["ma"]))
        for b in ("zan_popliteal_artery", "zan_popliteal_vein", "tibial_n", "common_fibular_n"):
            x = g(b)
            if x:
                say(all(v["side"] < 0 for v in x.values()), "[%s] %s_%s: behind the knee axis at every pose (%s)" % (tag, b, sd, [v["side"] for v in x.values()]))
        for b in ("rectus_femoris", "vastus_medialis", "vastus_lateralis", "vastus_intermedius"):
            x = g(b)
            if x:
                for p in ("k45", "k90", "k120"):
                    say(x[p]["side"] > 0 and x[p]["ma"] < 0 and x[p]["L"] > x["rest"]["L"],
                        "[%s] %s_%s %s: in front of the axis, an extensor, longer than at rest (side %+.1f, ma %+.1f, dlen %+.1f %%)" % (tag, b, sd, p, x[p]["side"], x[p]["ma"], x[p]["dlen"]))
        x = g("rectus_femoris")
        if x:
            say(x["h90k0"]["L"] < x["rest"]["L"], "[%s] rectus_femoris_%s: hip flexion 90 shortens it (%.1f < %.1f mm)" % (tag, sd, x["h90k0"]["L"], x["rest"]["L"]))
            say(x["hm15"]["L"] > x["rest"]["L"], "[%s] rectus_femoris_%s: hip extension 15 lengthens it (%.1f > %.1f mm)" % (tag, sd, x["hm15"]["L"], x["rest"]["L"]))
            say(x["h90k90"]["L"] > x["h90k0"]["L"], "[%s] rectus_femoris_%s: knee flexion with the hip flexed lengthens it (%.1f > %.1f mm)" % (tag, sd, x["h90k90"]["L"], x["h90k0"]["L"]))
        for b in ("popliteus", "iliotibial_tract", "zan_great_saphenous_vein", "saphenous_n"):
            x = g(b)
            if x:
                print("REPORT [%s] %s_%s: " % (tag, b, sd) + "  ".join("%s side %+.1f ma %+.1f dlen %+.1f%% bend %s bone %d" % (p, v["side"], v["ma"], v["dlen"], v["bend_add"], v["bone"]) for p, v in x.items()))


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    jf = None
    if "--json" in args:
        k = args.index("--json"); jf = args[k + 1]; del args[k:k + 2]
    out = {}
    with tempfile.TemporaryDirectory() as t:
        for a in args:
            d = Path(a).resolve(); key = "base_f" if "female" in d.name else "base_m"; tag = ("F " if key == "base_f" else "M ") + d.parent.name
            res = K.run(key, str(d), str(rig_of(d, Path(t))), cache=None, sides="rl")
            out[tag] = res
            check(tag, res)
    if jf:
        Path(jf).write_text(json.dumps(out, indent=1))
    print("Q497_KNEE_OK" if not BAD else "Q497_KNEE_FAIL %d" % len(BAD))
    return 0 if not BAD else 1


if __name__ == "__main__":
    raise SystemExit(main())
