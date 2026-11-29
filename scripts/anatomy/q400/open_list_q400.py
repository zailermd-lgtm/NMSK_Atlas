#!/usr/bin/env python3
"""Q400: the verifier's open-defect list and the round's census summary (Base · Male / Base · Female).

    python3 scripts/anatomy/q400/open_list_q400.py --final FINAL.json --before BEFORE.json --fix FIX.json[,FIX2.json] [--rig RIG.json]
                                                    [--sanity-digits D.json] [--sanity-body "..."] --out OPEN.json --census CENSUS.json

FINAL.json: the verifier's --json of the patched page (Q400 test, the patched rig); BEFORE.json: the same test on the page as
published after Q399 (the values nothing may exceed without a reason). Every (state, structure) of FINAL is listed with its
numbers, its value before Q400 under the same test, whether it is worse, and the reason it is left.
"""
from __future__ import annotations

import argparse, json, re, time
from pathlib import Path

DIGIT_RE = re.compile(r"digits_of_(hand|foot)|perionyx|phalan|interphalangeal|digital")
MONITORED_RE = re.compile(r"^(zan_great_saphenous_vein|zan_femoral_artery|zan_femoral_vein|sciatic_n|rectus_femoris|gastrocnemius|"
                          r"zan_cephalic_vein|zan_basilic_vein|zan_brachial_artery|ulnar_n|biceps_brachii)_[lr]$")


def reason(k, e, state, rest_has, fix, rig, sysk):
    why = []
    if e["max_mm"] < 0.5:
        why.append("residual < 0.5 mm")
    f = fix.get(k)
    if state == "rest" or rest_has:
        if state != "rest":
            why.append("outside at rest too (see the rest entry)")
        if sysk in ("bone", "cartilage"):
            why.append("bone / cartilage is never moved: the skin lies on / inside it here (source fit of the skin); an outward skin "
                       "offset is the only correction and was not applied in Q400 (cap 4 mm total, Q398 / Q399 offsets kept as they are)")
        elif f is None:
            why.append("came to the list only with the final census (after the structure step): not tried in Q400")
        else:
            fits = f.get("fits") or {}
            failed = {n: x.get("fails") for n, x in fits.items() if x.get("fails")}
            passed = [n for n, x in fits.items() if not x.get("fails")]
            if f.get("best") and f["best"] != "cur":
                why.append(f"Q400 kept candidate '{f['best']}' (best over the eight states); what is left could not be cleared by any candidate")
            elif passed:
                why.append("candidates passed their guards (" + ", ".join(passed[:4]) + ") but none was better over the eight states without "
                           "making a state worse")
            if failed:
                n0 = sorted(failed)[0]
                why.append(f"{len(failed)} candidates failed their guards (e.g. {n0}: {'; '.join(failed[n0])[:140]})")
            if not fits:
                why.append("no candidate (not outside at rest when the structure step ran)")
        if DIGIT_RE.search(k) or DIGIT_RE.search(e.get("region", "").replace(" ", "_")):
            why.append("digit: the per-digit test reads 3-17 % of points UNDER the toe skin as outside (nail folds, coarse toe skin: "
                       "see the census sanity numbers), so a toe residual may be over-reported")
    else:
        r = (rig or {}).get(k)
        if MONITORED_RE.match(k):
            why.append("pose only; measured by the browser pose verifier (q384 part B list): its weights are not changed")
        elif sysk in ("bone", "cartilage"):
            why.append("pose only; a bone / cartilage is rigid: the skin's weights over it differ from the bone's segment")
        elif r is None:
            why.append("pose only; less than 5 mm further outside than at rest in every state: not re-weighted in Q400")
        elif r.get("kept"):
            why.append(f"pose only; re-weighted in Q400 ({r.get('rule')}), residual left")
        else:
            t = r.get("tried") or {}
            why.append("pose only; skin-follow weights refused: " + ("; ".join(
                f"{a}: {x['states_worse']} states worse{(', ' + x['tube']) if x.get('tube') else ''}" for a, x in list(t.items())[:3]) or
                r.get("taken_back", r.get("tube", "no variant better"))))
    return "; ".join(why)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--final", required=True)
    ap.add_argument("--before", required=True)
    ap.add_argument("--fix", required=True)
    ap.add_argument("--rig")
    ap.add_argument("--sys", required=True, help="json {structure id: system}")
    ap.add_argument("--sanity-digits")
    ap.add_argument("--sanity-body")
    ap.add_argument("--out", required=True)
    ap.add_argument("--census", required=True)
    a = ap.parse_args(argv)
    fin = json.loads(Path(a.final).read_text())
    bef = json.loads(Path(a.before).read_text())["states"]
    fix = {}
    for f in a.fix.split(","):
        for k, v in json.loads(Path(f).read_text())["structures"].items():
            if k not in fix or v.get("best") != "cur":
                fix[k] = v
    rig = json.loads(Path(a.rig).read_text())["structures"] if a.rig else {}
    sysm = json.loads(Path(a.sys).read_text())
    out = []
    for s, c in fin["states"].items():
        for k, e in sorted(c.items(), key=lambda kv: -kv[1]["max_mm"]):
            r = bef.get(s, {}).get(k)
            rv = {"n": r["n"], "max_mm": r["max_mm"]} if r else {"n": 0, "max_mm": 0.0}
            worse = e["n"] > rv["n"] or e["max_mm"] > rv["max_mm"] + 0.005
            out.append(dict(state=s, id=k, n=e["n"], nv=e["nv"], max_mm=e["max_mm"], p95_mm=e["p95_mm"], region=e["region"],
                            before_q400_same_test=rv, worse_than_before=worse,
                            reason=reason(k, e, s, k in fin["states"].get("rest", {}), fix, rig, sysm.get(k))))
    doc = dict(schema="nmsk.q394.open_defects.v4", page=fin["page"], generated=time.strftime("%Y-%m-%d"),
               note=("Q394 open-defect list, updated by Q400 (test made exact: sheet labels checked by visibility from outside, winding-"
                     "number digit test, ray parity + winding confirmation, the closest-inner-sheet clause dropped; structures placed "
                     "under the skin by rule; pose-rig weights). Every (state, structure) still outside the skin, its numbers, its value "
                     "on the Q399 page under the same test, and the reason. Read by scripts/anatomy/q394/verify_under_skin_q394.py."),
               open=out)
    Path(a.out).write_text(json.dumps(doc, indent=0) + "\n", encoding="utf-8")

    def tot(c):
        return [len(c), sum(v["n"] for v in c.values()), round(max([v["max_mm"] for v in c.values()] or [0.0]), 3)]
    cen = dict(schema="nmsk.q400.census.v1", page=fin["page"], generated=time.strftime("%Y-%m-%d"),
               test="Q400 test (scripts/anatomy/q394/under_skin_q394.py, Q400_TEST=1): Q353 outer-sheet rule, sheet labels checked by "
                    "visibility, ray parity + winding confirmation, per-digit winding test",
               columns="structures, vertices outside, deepest mm",
               before_q399_page={s: tot(c) for s, c in bef.items()}, after_q400={s: tot(c) for s, c in fin["states"].items()},
               worse_than_before={s: sorted(e["id"] for e in out if e["state"] == s and e["worse_than_before"]) for s in fin["states"]},
               final={s: {k: dict(n=v["n"], max_mm=v["max_mm"]) for k, v in c.items()} for s, c in fin["states"].items()},
               sanity=dict(digits=json.loads(Path(a.sanity_digits).read_text()) if a.sanity_digits else None,
                           body=json.loads(a.sanity_body) if a.sanity_body else None))
    Path(a.census).write_text(json.dumps(cen, indent=0) + "\n", encoding="utf-8")
    print(f"Q400 open list {fin['page']}: {len(out)} entries, worse than before {sum(e['worse_than_before'] for e in out)}, "
          f">= 0.5 mm {sum(e['max_mm'] >= 0.5 for e in out)} -> {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
