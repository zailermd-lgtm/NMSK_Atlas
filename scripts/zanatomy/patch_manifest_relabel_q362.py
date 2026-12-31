#!/usr/bin/env python3
"""Q362: display-name corrections from data/anatomy/relabels_q362.json applied to a built Base page's embedded manifest (at regen,
after patch_manifest_cards_q354.py; precedent patch_manifest_records_q327.py / patch_manifest_nerves_q350.py).

Per entry: the mesh's name and its record's name become `name`; the record gets `latin`, `source_label` (the Z-Anatomy label, shown on
the card through `notes`), `notes` = the page's one-sentence reason + the book facts, and `source` = the book citation. Id and geometry
unchanged. Idempotent (a record that already carries the entry's notes is left as is); only the manifest literal is rewritten.

    python3 scripts/zanatomy/patch_manifest_relabel_q362.py <page_dir>... [--check]"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "data/anatomy/relabels_q362.json"
DATAS = [DATA, REPO / "data/anatomy/relabels_q532.json",   # Q532: forearm / leg soft-tissue names (same schema; optional `set` = extra record fields)
         REPO / "data/anatomy/relabels_q539.json"]        # Q539: same schema plus the optional keys handled in extras_q539()
LIT = re.compile(r"^window\.__ANATOMY_MANIFEST__=(.*);$", re.M)
KEY = {"viewer_zan_atlas": "base_m", "viewer_base_female": "base_f"}


def ser(man):
    return json.dumps(man, separators=(",", ":")).replace("</", "<\\/")


CAT_OF = {"joint": "ligament"}   # layer -> totals.by_category key, where the two differ


def extras_q539(m, rec, e, key, totals):
    """Q539 keys: sys (move the mesh to this layer; the page totals follow), drop (record fields to remove), keep_compartments / set_compartments
    (the muscle record's parts this mesh really is), hd (pages where the shape is hidden at load, so that viewer/q300/superseded.js can remove it),
    badge_append (a sentence added once to the build badge)."""
    for k in e.get("drop", []):
        rec.pop(k, None)
    if "keep_compartments" in e and rec.get("compartments"):
        rec["compartments"] = [dict(c, **e.get("set_compartments", {})) for c in rec["compartments"] if c["id"] in e["keep_compartments"]]
    if e.get("badge_append") and e["badge_append"] not in (rec.get("procedural_badge") or ""):
        rec["procedural_badge"] = (rec.get("procedural_badge") or "") + e["badge_append"]
    if key in e.get("hd", []):
        m["hd"] = 1
    if e.get("sys") and m.get("sys") != e["sys"]:
        for tab, a, b in (("by_layer", m["sys"], e["sys"]), ("by_category", CAT_OF.get(m["sys"], m["sys"]), CAT_OF.get(e["sys"], e["sys"]))):
            t = (totals or {}).get(tab)
            if t and t.get(a):
                t[a] -= 1; t[b] = t.get(b, 0) + 1
        m["sys"] = e["sys"]


def patch_manifest(man, key, entries):
    n = 0
    for m in man["meshes"]:
        e = entries.get(m["id"])
        if not e or key not in e["reason"]:
            continue
        rec = dict(m.get("rec") or {})
        was = json.dumps(m, sort_keys=True)
        if e.get("partial"):       # Q539: name and record facts stay as they are
            extras_q539(m, rec, e, key, man.get("totals"))
            if rec:
                m["rec"] = rec
            n += json.dumps(m, sort_keys=True) != was
            continue
        notes = e["reason"][key] + " " + e["facts"]
        new = dict(rec, **e.get("set", {}), name=e["name"], latin=e["latin"], source_label=e["source_label"], notes=notes, source=e["source"])
        extras_q539(m, new, e, key, man.get("totals"))
        m["name"] = e["name"]; m["rec"] = new
        n += json.dumps(m, sort_keys=True) != was
    return n


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    entries = {e["id"]: e for f in DATAS if f.exists() for e in json.loads(f.read_text(encoding="utf-8"))["entries"]}
    bad = 0
    for d in map(Path, a.dirs):
        key = KEY.get(d.name)
        if not key:
            continue
        for p in [x for x in (*d.glob("atlas_viewer_*.html"), d / "index.html") if x.exists() and not x.name.endswith(".html.q362")]:
            t = p.read_text(encoding="utf-8")
            mm = LIT.search(t)
            if not mm:
                continue
            man = json.loads(mm.group(1))
            n = patch_manifest(man, key, entries)
            if a.check:
                bad += n; print(f"{p}: {n} to relabel"); continue
            if n:
                p.write_text(LIT.sub(lambda _m: "window.__ANATOMY_MANIFEST__=" + ser(man) + ";", t, count=1), encoding="utf-8")
            print(f"{p}: relabelled {n}")
    return 1 if (a.check and bad) else 0


if __name__ == "__main__":
    sys.exit(main())
