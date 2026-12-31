#!/usr/bin/env python3
"""Q451: ORIGIN and INSERTION of muscles, tendons, ligaments and fascia on the skeleton -- the Attachments panel's sidecar (Base pages).

Owner, 2026-12-11 (translated): "Allow ORIGIN and INSERTION of tendons, muscles and ligaments, and also fascia, according to the skeleton
[different colours for each group, and clicking one end of a tissue gives the location of its other end]."

Nothing here is new geometry. Every point is a placement the page ALREADY carries (its parts_data.json: Q219/Q220/Q256/Q323 attachment
parts placed on this body by a documented rule -- for origins / insertions always `end_snap_bone`, the nearest bone-surface point to the
contact patch of the structure's mesh end, with its error bound). This script only GROUPS and INDEXES them per structure and side, adds the
text the page has (bone + landmark per end, the cited actions / joints of the page's own Learn data, the ligament / tendon records), and
counts the coverage. In the browser the panel projects each stored point onto the nearest bone surface of the page (so it rides on the
bone mesh and follows the pose) and draws its footprint with the stated error bound.

Groups (OUR CONVENTION, from the sidecar's own structure class `sc` and the project's records -- said on the page's info card):
  mus  muscles: sc == "muscle"
  ten  tendons: sc == "tendon", and the project's tendon records (data/tendons/*.json). A tendon record names its parent muscle(s) and
       its bony attachment (bone + landmark); its BONY end is the parent muscle's own placed origin / insertion on that bone (the same
       documented point, not a new one); its other end is the muscle (the page does not separate tendon from muscle tissue): the parent
       muscle's placed musculotendinous junction where the page has one, else the parent muscle itself (no point).
  lig  ligaments: sc == "ligament" (retinacula excluded)
  fas  fascia, aponeuroses, retinacula, septa, membranes: sc == "fascia", and any structure whose name says retinaculum
For ligaments and fasciae "origin" / "insertion" is the sidecar's own wording "by convention" (a ligament has two attachments, not an
origin and an insertion); the page says so.

    python3 scripts/anatomy/q451/build_sidecar_q451.py base_m <page dir>     -> <page dir>/attachments_q451.json
    python3 scripts/anatomy/q451/build_sidecar_q451.py --audit base_m <dir> base_f <dir>   coverage table (markdown) on stdout
Reads only the page's own files (parts_data.json, the embedded manifest and Learn block) and committed data (data/tendons,
data/ligaments). Deterministic: same inputs, same bytes.
"""
from __future__ import annotations

import glob
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q219"))
from geomlib import Z_STRUCTURE  # noqa: E402
SCHEMA = "nmsk.attachments.v1"
GROUPS = [  # colours: four hues far apart, none of them the selection's light blue (Q441) or the parts markers' amber / blue
    {"k": "mus", "he": "שרירים", "en": "Muscles", "col": "#D7263D"},
    {"k": "ten", "he": "גידים", "en": "Tendons", "col": "#F49D37"},
    {"k": "lig", "he": "רצועות", "en": "Ligaments", "col": "#2E86AB"},
    {"k": "fas", "he": "פאסיות ואפונוירוזות", "en": "Fascia & aponeuroses", "col": "#3BB273"},
]
MAN_RE = re.compile(r"^window\.__ANATOMY_MANIFEST__=(.*);$", re.M)
LEARN_RE = re.compile(r'<script type="application/json" id="nmsk-learn">(.*?)</script>', re.S)
ROLE = {"origin_part": "o", "insertion_point": "i"}
LICENSE = ("Anatomy layer, CC BY-SA 4.0 compatible: an index of the page's own parts_data.json placements (rule-based, error bound "
           "stated) and cited text from the project's records. No new geometry.")


# the public pages never carry these words (tests q226 / q228); a cited source whose title holds one is left off the public card
FORBID = re.compile(r"ultrasound|hounsfield|t1_se|imaging_tissues|tissue table|nmskultrasound|acoustic|mrayl|b-mode", re.I)


def clean(s):
    if not isinstance(s, str) or not FORBID.search(s):
        return s
    return "; ".join(x for x in re.split(r";\s*", s) if not FORBID.search(x)) or None


def page_html(d: Path) -> Path:
    hs = sorted(d.glob("atlas_viewer*.html"))
    if len(hs) != 1:
        raise SystemExit(f"{d}: expected one atlas_viewer*.html, found {len(hs)}")
    return hs[0]


def side_of(mid: str):
    m = re.search(r"_([lr])$", mid or "")
    return m.group(1) if m else "m"


def base(s: str) -> str:
    return re.sub(r"_[lr]$", "", s or "")


def rig_joints(mv) -> list:
    out = []

    def walk(x):
        if isinstance(x, list) and len(x) >= 2 and isinstance(x[1], str) and not isinstance(x[0], (int, float)):
            j = x[0]
            for n in (j if isinstance(j, list) else [j]):
                if isinstance(n, str) and n not in out:
                    out.append(n)
            return
        if isinstance(x, list):
            for y in x:
                walk(y)
    for e in mv or []:
        walk(e.get("mv") if isinstance(e, dict) else e)
    return out


def load_records(folder: str) -> dict:
    out = {}
    for f in sorted(glob.glob(str(REPO / "data" / folder / "*.json"))):
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        L = d if isinstance(d, list) else next((v for v in d.values() if isinstance(v, list)), [])
        for r in L:
            if isinstance(r, dict) and r.get("id"):
                out[r["id"]] = r
    return out


def group_of(p: dict):
    st, sc = str(p.get("st") or ""), p.get("sc")
    if "retinac" in st:
        return "fas"
    return {"muscle": "mus", "tendon": "ten", "ligament": "lig", "fascia": "fas"}.get(sc)


def build(page: str, d: Path) -> dict:
    pdj = json.loads((d / "parts_data.json").read_text(encoding="utf-8"))
    html = page_html(d).read_text(encoding="utf-8")
    man = json.loads(MAN_RE.search(html).group(1))
    lm = LEARN_RE.search(html)
    learn = json.loads(lm.group(1)) if lm else {"m": {}}
    meshes = {m["id"]: m for m in man["meshes"]}
    P = pdj["parts"]
    placed = {}
    for x in pdj["placed"]:
        placed.setdefault(x["p"], []).append(x)
    reason = dict(pdj.get("text_only", {}))
    reason.update(pdj.get("partial", {}))
    # structure -> its carrier meshes (both sides), from the sidecar's mesh -> parts index
    st_mesh = {}
    for mid, mp in pdj["mesh_parts"].items():
        if mid not in meshes:
            continue
        for pi in mp["p"]:
            st_mesh.setdefault(P[pi]["st"], set()).add(mid)
    for x in pdj["placed"]:
        for mid in x.get("car") or []:
            if mid in meshes:
                st_mesh.setdefault(P[x["p"]]["st"], set()).add(mid)

    def region_of(mids, fallback=None):
        for mid in sorted(mids):
            r = (meshes[mid].get("rec") or {}).get("region")
            if r:
                return r
        return fallback or "other"

    def mesh_map(mids):
        out = {}
        for mid in sorted(mids):
            out.setdefault(side_of(mid), []).append(mid)
        return out

    def name_of(st, mids, fallback):
        if st in Z_STRUCTURE:      # Q539: a muscle shipped only as its parts keeps its own name, not that of its first part
            return (learn.get("m", {}).get(st) or {}).get("n") or fallback.capitalize()
        for mid in sorted(mids):
            r = meshes[mid].get("rec") or {}
            if r.get("name"):
                return r["name"]
        for mid in sorted(mids):
            if meshes[mid].get("name"):
                return re.sub(r"\s*\((left|right)\)\s*$", "", meshes[mid]["name"])
        return fallback

    def end_of(pi, role):
        p = P[pi]
        an = p.get("an") or {}
        e = {"r": role, "pid": p["id"], "bone": an.get("bone"), "lm": an.get("landmark"), "t": p.get("n"), "src": p.get("r") or [],
             "u": 1 if p.get("u") else 0, "ev": p.get("ev")}
        if p.get("sc") in ("ligament", "fascia"):
            e["conv"] = 1  # "Origin (by convention)"
        pts = {}
        for x in placed.get(pi, []):
            pts[x["s"]] = {"xyz": x["xyz"], "e": x["e"], "c": x["c"], "rule": x["rule"], "eb": x.get("eb"), "car": x.get("car") or []}
        e["pts"] = pts
        if not pts:
            e["why"] = reason.get(p["id"]) or "no placed point for this part on this body"
        elif p["id"] in reason:
            e["why"] = reason[p["id"]]
        return e

    items, by_st = [], {}
    for pi, p in enumerate(P):
        g = group_of(p)
        if not g:
            continue
        st = p["st"]
        it = by_st.get(st)
        if it is None:
            mids = st_mesh.get(st, set())
            it = {"k": st, "g": g, "n": name_of(st, mids, st.replace("_", " ")), "rg": region_of(mids), "m": mesh_map(mids), "ends": []}
            lr = learn.get("m", {}).get(st)
            if lr and g == "mus":
                it["act"] = {"a": lr.get("a") or [], "j": rig_joints(lr.get("mv")), "s": lr.get("s") or ""}
            by_st[st] = it
            items.append(it)
        role = ROLE.get(p["ty"])
        if role:
            it["ends"].append(end_of(pi, role))
        elif p["ty"] == "muscle_tendon_junction" and placed.get(pi):
            it.setdefault("mtj", {})
            for x in placed[pi]:
                it["mtj"][x["s"]] = {"xyz": x["xyz"], "e": x["e"], "c": x["c"], "rule": x["rule"], "eb": x.get("eb")}
    # ligament records: the joint and the function text (cited) for the card
    ligs = load_records("ligaments")
    for it in items:
        if it["g"] != "lig":
            continue
        r = ligs.get(it["k"] + "_r") or ligs.get(it["k"] + "_l") or ligs.get(it["k"])
        if r:
            it["rec"] = {"joint": base(r.get("joint") or "") or None, "fn": clean(r.get("function")), "s": clean(r.get("source")), "rg": r.get("region")}
            if it["rg"] == "other" and r.get("region"):
                it["rg"] = r["region"]
    # tendon records: one item per tendon (both sides); bony end = the parent muscle's own placed origin / insertion on the record's bone
    tens = load_records("tendons")
    tmesh = {}
    for mid, m in meshes.items():
        if m.get("sys") == "insertion":
            tmesh.setdefault((m.get("rec") or {}).get("name") or m.get("name"), []).append(mid)
    tgroups = {}
    for tid, r in tens.items():
        tgroups.setdefault(base(tid), []).append(r)
    for tk in sorted(tgroups):
        recs = tgroups[tk]
        r0 = recs[0]
        if tk in by_st:  # the sidecar already has this tendon as a structure (sc == tendon): add the record's text to it
            it = by_st[tk]
        else:
            it = {"k": tk, "g": "ten", "n": r0.get("name_common") or tk.replace("_", " "), "rg": r0.get("region") or "other", "m": {}, "ends": []}
            items.append(it)
            by_st[tk] = it
        mids = set(tmesh.get(r0.get("name_common"), []))
        for mid in sorted(mids):
            it["m"].setdefault(side_of(mid), [])
            if mid not in it["m"][side_of(mid)]:
                it["m"][side_of(mid)].append(mid)
        da, pa = r0["attachments"]["distal_attachment"], r0["attachments"]["proximal_attachment"]
        bone = base(da.get("ref") or "")
        parents = sorted({base(x) for rr in recs for x in rr.get("parent_muscles", [])}, key=lambda s: [base(x) for x in r0.get("parent_muscles", [])].index(s)
                         if s in [base(x) for x in r0.get("parent_muscles", [])] else 99)
        it["rec"] = {"type": r0.get("tendon_type"), "fn": clean(r0.get("function")), "s": clean(r0.get("source")), "via": parents,
                     "prox": pa.get("landmark"), "dist": da.get("landmark"), "bone": bone}
        bony = []
        for pm in parents:
            for pi, p in enumerate(P):
                if p["st"] != pm or p["ty"] not in ROLE or (p.get("an") or {}).get("bone") != bone:
                    continue
                e = end_of(pi, ROLE[p["ty"]])
                e["via"] = pm
                e["lm"] = da.get("landmark") or e["lm"]
                e["mlm"] = (p.get("an") or {}).get("landmark")
                bony.append(e)
        if not bony:
            bony.append({"r": "i", "bone": bone, "lm": da.get("landmark"), "t": "Bony attachment: " + str(da.get("landmark")), "src": [],
                         "pts": {}, "why": "none of its parent muscles (" + ", ".join(parents) + ") has an origin or insertion part on the " +
                         bone.replace("_", " ") + " in this page's attachment data"})
        it["bony"] = 1
        it["ends"] = [e for e in it["ends"] if e.get("pts")] + bony
        mtj = {}
        for pm in parents:
            mt = by_st.get(pm, {}).get("mtj") or {}
            for s, v in mt.items():
                mtj.setdefault(s, dict(v, via=pm))
        it["muscle_end"] = {"lm": pa.get("landmark"), "via": parents, "pts": mtj,
                            "why": None if mtj else "the page does not separate tendon from muscle: no musculotendinous-junction point is placed for "
                            + ", ".join(parents) + " (the other end is the muscle itself)"}
        for pm in parents:  # the parent muscles' meshes, for highlighting when the tendon has no mesh of its own
            for s, ids in (by_st.get(pm, {}).get("m") or {}).items():
                it.setdefault("pm", {}).setdefault(s, [])
                it["pm"][s] += [i for i in ids if i not in it["pm"][s]]
    items.sort(key=lambda it: (["mus", "ten", "lig", "fas"].index(it["g"]), it["n"].lower()))
    used = sorted({k for it in items for e in it["ends"] for k in e.get("src") or []})
    refs = {k: pdj["refs"][k] for k in used if k in pdj["refs"]}
    blob = json.dumps(items, ensure_ascii=False)
    if FORBID.search(blob):
        raise SystemExit("a word the public pages must not carry reached the attachments sidecar: " + FORBID.search(blob).group(0))
    doc = {"schema": SCHEMA, "round": "Q451", "page": page, "body": pdj.get("body"), "generated": pdj.get("generated"), "license": LICENSE,
           "frame": pdj.get("frame"), "groups": GROUPS, "refs": refs, "items": items, "coverage": coverage(items),
           "rules": {"end_snap_bone": "the end of the structure's own mesh that touches the bone; point = the nearest bone-surface point to "
                                      "the centre of the contact patch; error bound = max(contact-patch radius, median gap) + 1 mm"}}
    # Q535: several origins / insertions per structure and fascial targets (data/anatomy/attachments_q535.json), then the coverage again
    sys.path.insert(0, str(REPO / "scripts" / "anatomy" / "q535"))
    import multi_q535
    multi_q535.apply(doc, d, html, man, pdj.get("refs") or {})
    doc["coverage"] = coverage(items)
    doc["rules"].update({k: v for k, v in doc["q535"]["rules"].items() if k != "part"})
    blob = json.dumps(doc, ensure_ascii=False)
    if FORBID.search(blob):
        raise SystemExit("a word the public pages must not carry reached the attachments sidecar (Q535): " + FORBID.search(blob).group(0))
    return doc


def coverage(items) -> dict:
    out = {}
    for g in ("mus", "ten", "lig", "fas"):
        L = [it for it in items if it["g"] == g]
        c = {"structures": len(L), "o_text": 0, "i_text": 0, "both_text": 0, "o_placed": 0, "i_placed": 0, "both_placed": 0,
             "o_placed_both_sides": 0, "i_placed_both_sides": 0, "no_point": 0, "points": 0}
        for it in L:
            o = [e for e in it["ends"] if e["r"] == "o"]
            i = [e for e in it["ends"] if e["r"] == "i"]
            if g == "ten":  # a tendon: muscle end + bony end
                ot, it_ = bool(it.get("muscle_end")), bool(it["ends"])
                op = bool((it.get("muscle_end") or {}).get("pts"))
                ip = any(e.get("pts") for e in it["ends"])
                o2 = len((it.get("muscle_end") or {}).get("pts") or {}) >= 2
                i2 = any(len(e.get("pts") or {}) >= 2 for e in it["ends"])
            else:
                ot, it_ = any(e.get("bone") or e.get("lm") for e in o), any(e.get("bone") or e.get("lm") for e in i)
                op, ip = any(e.get("pts") for e in o), any(e.get("pts") for e in i)
                o2, i2 = any(len(e.get("pts") or {}) >= 2 for e in o), any(len(e.get("pts") or {}) >= 2 for e in i)
            c["o_text"] += ot; c["i_text"] += it_; c["both_text"] += (ot and it_)
            c["o_placed"] += op; c["i_placed"] += ip; c["both_placed"] += (op and ip)
            c["o_placed_both_sides"] += o2; c["i_placed_both_sides"] += i2
            c["no_point"] += not (op or ip)
            c["points"] += sum(len(e.get("pts") or {}) for e in it["ends"])
        out[g] = c
    return out


def audit(pairs) -> str:
    rows = ["| page | group | structures | origin text | insertion text | origin placed | insertion placed | both placed | both sides (O / I) | no point at all | points |",
            "|---|---|---|---|---|---|---|---|---|---|---|"]
    for page, d in pairs:
        cov = build(page, Path(d))["coverage"]
        for g, c in cov.items():
            rows.append(f"| {page} | {g} | {c['structures']} | {c['o_text']} | {c['i_text']} | {c['o_placed']} | {c['i_placed']} | {c['both_placed']} | "
                        f"{c['o_placed_both_sides']} / {c['i_placed_both_sides']} | {c['no_point']} | {c['points']} |")
    return "\n".join(rows)


def main(argv) -> int:
    if argv and argv[0] == "--audit":
        a = argv[1:]
        print(audit([(a[i], a[i + 1]) for i in range(0, len(a), 2)]))
        return 0
    if len(argv) != 2 or argv[0] not in ("base_m", "base_f"):
        raise SystemExit(__doc__)
    d = Path(argv[1])
    doc = build(argv[0], d)
    (d / "attachments_q451.json").write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n", encoding="utf-8")
    c = doc["coverage"]
    print(f"{argv[0]}: attachments_q451.json  " + "  ".join(f"{g}:{v['structures']}/{v['both_placed']}" for g, v in c.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
