#!/usr/bin/env python3
"""Q322: the MUSCLE INNERVATION mode's per-page sidecar `innervation_q322.json` (public anatomy layer, committed data only).

Merges the public record `data/anatomy/innervation_q322.json` (nerve, branch, part-nerves, roots with per-source evidence,
IZ bands as % along named lines, conflicts) with this page's rule-based band placement `data/derived/Q322_iz_bands_<page>.json`
(scripts/anatomy/q322/place_iz_q322.py), plus the colour keys the mode draws with (nerve trunks, root levels). No geometry is
recomputed. Source titles are not copied (short labels + DOI / PMID only); the private clinical layer is never read.

    python3 scripts/anatomy/q322/build_sidecar_q322.py base_m build/q309/viewer_zan_atlas      # writes <dir>/innervation_q322.json
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
DATA = REPO / "data" / "anatomy" / "innervation_q322.json"
BANDS = REPO / "data" / "derived" / "Q322_iz_bands_{page}.json"
REGISTRY = [REPO / "data" / "nerves" / "brachial_plexus.json", REPO / "data" / "nerves" / "lumbosacral_plexus.json"]
# Q450: the committed extension table (face, neck, trunk, pelvis, bladder, sole; plexus hierarchy; dermatomes) and the whole nerve
# registry for its chains (cranial, cervical, thoracic, dorsal rami, autonomic). The Q322 records keep the two-file registry above.
DATA450 = REPO / "data" / "anatomy" / "innervation_q450.json"
DATA475 = REPO / "data" / "anatomy" / "innervation_q475.json"     # Q475: the skin by peripheral cutaneous nerve (scripts/anatomy/q475/build_q475.py)
DATA480 = REPO / "data" / "anatomy" / "innervation_q480.json"     # Q480: muscles with two nerves, the plexus levels' colours (scripts/anatomy/q480/build_q480.py)
SPLITS480 = REPO / "data" / "derived" / "Q480_splits_{page}.json"  # Q480: where the parts and bands lie on this page's meshes
MESH573 = REPO / "data" / "anatomy" / "nerve_mesh_q573.json"     # Q573: motor nerve meshes that no muscle record names
SKIN516 = REPO / "data" / "derived" / "Q516_skin_{page}.json"     # Q516: per-vertex dermatome / cutaneous nerve labels of this page's skin (scripts/anatomy/q516/build_q516.py)
REGISTRY_ALL = REGISTRY + [REPO / "data" / "nerves" / f for f in ("cranial_and_cervical_nerves.json", "thoracic_segmental_nerves.json",
                                                                 "dorsal_rami.json", "autonomic_nervous_system.json")]
NAME = "innervation_q322.json"
PAGES = ("base_m", "base_f")

# One hue per nerve TRUNK (the named peripheral nerve below the plexus); a branch takes its trunk's hue (walk up the registry's
# parent_id). Tibial and common fibular count as trunks of their own (the sciatic nerve is their common sheath); nerves that
# leave the plexus directly as a muscle's only supply are grouped (pectoral, subscapular), the psoas rami form "lumbar plexus".
TRUNKS = [
    ("musculocutaneous", "Musculocutaneous n.", ["musculocutaneous_n"], "#2a9d8f"),
    ("radial", "Radial n.", ["radial_n"], "#3f7fd6"),
    ("median", "Median n.", ["median_n", "median_n_lateral_root"], "#e8892b"),
    ("ulnar", "Ulnar n.", ["ulnar_n"], "#8e5bc9"),
    ("pectoral", "Pectoral nn.", ["lateral_pectoral_n", "medial_pectoral_n"], "#e36fa6"),
    ("subscapular", "Subscapular nn.", ["upper_subscapular_n", "lower_subscapular_n"], "#b5651d"),
    ("thoracodorsal", "Thoracodorsal n.", ["thoracodorsal_n"], "#5b8c2a"),
    ("femoral", "Femoral n.", ["femoral_n"], "#d64545"),
    ("obturator", "Obturator n.", ["obturator_n"], "#2bb0d8"),
    ("sciatic", "Sciatic n.", ["sciatic_n"], "#6b4f2a"),
    ("tibial", "Tibial n.", ["tibial_n"], "#1f9e5a"),
    ("fibular", "Common fibular n.", ["common_fibular_n"], "#c9a227"),
    ("piriformis", "Nerve to piriformis", ["nerve_to_piriformis"], "#7a7ad6"),
    ("lumbar", "Lumbar plexus (direct)", ["lumbar_root_T12", "lumbar_root_L1", "lumbar_root_L2", "lumbar_root_L3", "lumbar_root_L4"], "#a0522d"),
]
# Q450: trunks of the added records (matched after the Q322 ones, so a Q322 muscle keeps its trunk). Order = the legend order.
TRUNKS_Q450 = [
    ("facial", "Facial n. (CN VII)", ["facial_n_trunk"], "#0f8b8d"),
    ("trigeminal", "Trigeminal n., motor (CN V3)", ["trigeminal_n_v3_trunk"], "#d4a017"),
    ("eye", "Eye-muscle nerves (CN III, IV, VI)", ["oculomotor_n", "trochlear_n", "abducens_n"], "#6d5bd0"),
    ("hypoglossal", "Hypoglossal n. (CN XII)", ["hypoglossal_n"], "#a0522d"),
    ("glossopharyngeal", "Glossopharyngeal n. (CN IX)", ["glossopharyngeal_n"], "#5f9ea0"),
    ("vagus", "Vagus n. (CN X: pharyngeal, laryngeal)", ["vagus_n_trunk", "vagus_n_pharyngeal_contribution"], "#2f6f73"),
    ("accessory", "Accessory n. (CN XI)", ["accessory_n"], "#7a5c3a"),
    ("phrenic", "Phrenic n.", ["phrenic_n"], "#c2185b"),
    # Q517: + the C5-C8 root twigs to the scalenes / longus colli (brachial roots), so a scalene keeps one colour key
    ("cervical", "Cervical plexus + C5-C8 root twigs (ansa, scalenes, prevertebrals)", ["cervical_plexus_root_C1", "cervical_plexus_root_C2", "cervical_plexus_root_C3", "cervical_plexus_root_C4",
                                                                             "brachial_roots_to_scalenes_and_longus_colli"], "#5c6bc0"),
    ("dorsal_scapular", "Dorsal scapular n.", ["dorsal_scapular_n"], "#26a69a"),
    ("long_thoracic", "Long thoracic n.", ["long_thoracic_n"], "#9ccc65"),
    ("suprascapular", "Suprascapular n.", ["suprascapular_n"], "#00897b"),
    ("subclavius", "Nerve to subclavius", ["nerve_to_subclavius"], "#4db6ac"),
    ("axillary", "Axillary n.", ["axillary_n"], "#1565c0"),
    ("intercostal", "Intercostal / thoracoabdominal / subcostal nn.", ["intercostal_n_t%d" % i for i in range(1, 7)] + ["thoracoabdominal_n_t%d" % i for i in range(7, 12)] + ["subcostal_n"], "#43a047"),
    ("ilio", "Iliohypogastric / ilioinguinal nn.", ["iliohypogastric_n", "ilioinguinal_n"], "#ef6c00"),
    ("dorsal_rami", "Dorsal rami (segmental)", ["dorsal_rami_of_spinal_nerves"], "#8d6e63"),
    ("sup_gluteal", "Superior gluteal n.", ["superior_gluteal_n"], "#ad1457"),
    ("inf_gluteal", "Inferior gluteal n.", ["inferior_gluteal_n"], "#6a1b9a"),
    ("to_oi", "Nerve to obturator internus", ["nerve_to_obturator_internus"], "#00838f"),
    ("to_qf", "Nerve to quadratus femoris", ["nerve_to_quadratus_femoris"], "#558b2f"),
    ("pudendal", "Pudendal n.", ["pudendal_n"], "#d81b60"),
    ("sacral_direct", "Sacral plexus (direct S3-S4)", ["sacral_root_S3", "sacral_root_S4", "sacral_root_S2"], "#4e342e"),
    ("autonomic", "Autonomic (sympathetic / parasympathetic)", ["superior_cervical_ganglion_l", "superior_cervical_ganglion_r", "superior_hypogastric_plexus"], "#9b6fb0"),
]
ROOT_ORDER = ["C4", "C5", "C6", "C7", "C8", "T1", "T12", "L1", "L2", "L3", "L4", "L5", "S1", "S2", "S3", "S4"]
ROOT_COL = {"C4": "#5b6bbf", "C5": "#3366cc", "C6": "#2a9d8f", "C7": "#7cb342", "C8": "#e0b030", "T1": "#e76f51",
            "T12": "#4b3f8f", "L1": "#6a4c93", "L2": "#8e5bc9", "L3": "#c06cc7", "L4": "#e36fa6", "L5": "#f08a5d",
            "S1": "#d64545", "S2": "#9c2f2f", "S3": "#6b1f1f", "S4": "#4a1515"}
KIND = {"iz": "innervation zone", "terminal_nerve_endings": "terminal nerve endings", "endplate_band": "endplate band",
        "endplate_zone": "endplate zone", "motor_point": "nerve entry point", "motor_points": "nerve entry points",
        "motor_entry_point": "nerve entry point", "motor_entry_points": "nerve entry points", "motor_branch_entry": "branch entry"}
# never in the public layer: the public-template ban list + injection vocabulary
BAN = re.compile(r"ultrasound|hounsfield|t1_se|imaging_tissues|tissue table|nmskultrasound|acoustic|mrayl|b-mode|inject|botul|toxin|needle|"
                 r"bont|\bdose|motor.point|sonograph", re.I)


def plain(o):
    """Free text in the public layer says "nerve entry point" where a source says "motor point" (the private layer's term)."""
    if isinstance(o, str):
        return re.sub(r"\b([Mm])otor point", lambda m: ("N" if m.group(1) == "M" else "n") + "erve entry point", o)
    if isinstance(o, list):
        return [plain(x) for x in o]
    if isinstance(o, dict):
        return {k: plain(v) for k, v in o.items()}
    return o


def main_of(per):
    """Q521: the root(s) a source names as the main (key-muscle / dominant) root -- [{lv, src}], shown beside the adopted range, never merged."""
    return [{"lv": l, "src": p["src"]} for p in per if p.get("main") for l in p["levels"]]


def registry():
    R = {}
    for f in REGISTRY:
        for e in json.loads(f.read_text(encoding="utf-8")):
            R[e["id"]] = e.get("parent_id")
    return R


def chain(nid, R):
    out, seen = [], set()
    while nid and nid not in seen:
        out.append(nid); seen.add(nid)
        nid = R.get(nid)
    return out


def trunk_of(nid, R, trunks=None):
    for x in chain(nid, R):
        for key, _l, members, _c in (trunks or TRUNKS):
            if x in members:
                return key
    return None


def short_label(key, s):
    c = s.get("citation") or ""
    if key == "repo_textbook":
        return "Textbook registry (this repository's nerve / muscle records)"
    if key == "repo":
        return "This repository's muscle record"
    first = re.split(r",| et al", c, maxsplit=1)[0].strip()
    first = re.sub(r"\s+[A-Z]{1,3}$", "", first)            # drop the initials
    yr = re.search(r"(19|20)\d{2}", key) or re.search(r"\b(19|20)\d{2}\b", c)
    return f"{first} et al." + (f" {yr.group(0)}" if yr else "")


def build(page: str) -> dict:
    d = json.loads(DATA.read_text(encoding="utf-8"))
    bands = json.loads(Path(str(BANDS).format(page=page)).read_text(encoding="utf-8"))
    R = registry()
    used_src = set()
    muscles = {}
    for mk, m in d["muscles"].items():
        nerves = [{"id": n["id"], "label": n["label"], "parent": n.get("parent")} for n in m["nerve"]]
        part_nerves = [p["nerve"] for p in m.get("parts", []) if p.get("nerve")]
        ids = [n["id"] for n in m["nerve"]] + part_nerves
        ch = sorted({x for i in ids for x in chain(i, R)})
        trunks = []
        for i in ids:
            t = trunk_of(i, R)
            if t and t not in trunks:
                trunks.append(t)
        roots = m["roots"]
        per = [{"src": p["src"], "levels": p["levels"], "note": p.get("note", ""), **({"main": True} if p.get("main") else {})} for p in roots.get("per_source", [])]
        used_src.update(p["src"] for p in per)
        iz = []
        for b in m.get("iz", []):
            iz.append({k: b[k] for k in ("part", "line", "pct", "src", "cite", "note") if k in b})
            used_src.update(b.get("src", []))
        other = []
        for o in m.get("iz_other_sources", []):
            other.append({"src": o["src"], "line": o.get("line"), "pct": o.get("pct"), "kind": KIND.get(o.get("kind"), (o.get("kind") or "").replace("_", " ")),
                          "same_line": o.get("same_line"), "agreement": o.get("agreement"), "part": o.get("part"), "note": o.get("note", "")})
            used_src.add(o["src"])
        muscles[mk] = {
            "name": m["name"], "region": m["region"], "structures": m["structures"].get(page, []),
            "parts": [{k: p[k] for k in ("id", "structures", "nerve", "note") if p.get(k)} for p in m.get("parts", [])],
            "nerve": nerves, "branch": m.get("branch"), "chain": ch, "trunks": trunks,
            "nerve_structures": m.get("nerve_structures_on_page", {}).get(page, []),
            "roots": {"adopted": roots.get("adopted", []), "text": roots.get("adopted_text"), "range": roots.get("range_across_sources"),
                      "per_source": per, "main": main_of(per), "conflict": roots.get("conflict", []), "rule": roots.get("rule")},
            "iz": iz, "iz_other": other, "iz_decision": m.get("iz_decision"), "conflicts": m.get("conflicts", []), "guide_cite": m.get("guide_cite"),
        }
    srcs = {k: {"label": short_label(k, s), "doi": s.get("doi"), "pmid": s.get("pmid")} for k, s in d["sources"].items() if k in used_src}
    if DATA450.exists():
        for k, s in json.loads(DATA450.read_text(encoding="utf-8"))["sources"].items():
            if k not in srcs:
                srcs[k] = {"label": s["label"], "doi": s.get("doi"), "pmid": s.get("pmid"), **({"recalled": True} if s.get("recalled") else {})}
    lines = {k: {"label": v["label"], "from": v["from"], "to": v["to"], "mode": v["mode"]} for k, v in d["lines"].items()}
    lms = {k: {"label": v.get("label"), "kind": v.get("kind"), **({"proxy": v.get("definition")} if v.get("kind") == "soft_tissue" else {})}
           for k, v in d["landmarks"].items()}
    out_bands = []
    for b in bands["bands"]:
        o = {"m": b["muscle"], "iz": b["iz"], "part": b["part"], "s": b["side"], "st": b["status"]}
        for k in ("dot", "rings", "level_pct", "snap_mm", "shifted_mm", "note", "reason", "same_as", "proxy", "line_len_mm", "proj"):
            if k in b:
                o[k] = b[k]
        if b["status"] == "qualitative":
            o["from_pt"], o["to_pt"] = b["from_pt"], b["to_pt"]
        out_bands.append(o)
    q450 = merge_q450(page, muscles, used_src, d["sources"]) if DATA450.exists() else None
    order = q450["root_order"] if q450 else ROOT_ORDER
    roots_present = sorted({r for m in muscles.values() for r in m["roots"]["adopted"]}, key=lambda r: order.index(r) if r in order else 99)
    res = {
        "schema": "nmsk.innervation.page.v1", "round": "Q322", "page": page,
        "primary": {"label": short_label("guv2026", d["sources"]["guv2026"]), "doi": d["sources"]["guv2026"].get("doi"),
                    "journal": "Eur J Phys Rehabil Med 2026;62(5):441-59", "licence": "CC BY-NC-ND 4.0 (facts only)"},
        "rule": bands["rule"], "fail_mm": bands["fail_mm"],
        "colour_rules": {
            "nerve": "One colour per nerve trunk; a branch takes its trunk's colour. A muscle with two nerves is coloured by the first listed and lists both.",
            "root": "A muscle is coloured by the middle level of its adopted root range (for an even count, the more cranial of the two middle levels); its card shows the whole range.",
        },
        "trunks": [{"key": k, "label": l, "colour": c, "nerves": mem} for k, l, mem, c in TRUNKS + (TRUNKS_Q450 if q450 else [])],
        "roots": [{"level": r, "colour": (q450["root_colours"] if q450 else ROOT_COL).get(r, "#888888")} for r in roots_present],
        "muscles": muscles, "lines": lines, "landmarks": lms, "sources": srcs,
        "bands": out_bands, "counts": bands["counts"], "landmark_failures": bands["landmark_failures"],
    }
    if q450:
        res["colour_rules"]["root"] += (" A cranial-nerve muscle is coloured by its cranial nerve, an autonomic (smooth) muscle in the autonomic colour; a record whose"
                                         " source gives no level is grey. A segmental muscle (erector spinae, intercostals, abdominal wall) spans many roots: its colour is"
                                         " the middle one, its bar on the roots axis shows the whole range.")
        res["colour_rules"]["plexus"] = ("One colour per nerve where it leaves its plexus (cervical, brachial, lumbar, sacral), the colours running in exit order,"
                                         " proximal to distal; a muscle takes the colour of the most distal named nerve of its path. Nerves outside the four plexuses"
                                         " (cranial, thoracic ventral rami, dorsal rami, autonomic) have one colour per group.")
        res["q450"] = {k: q450[k] for k in ("regions", "root_order", "root_colours", "cn_order", "cn_colours", "autonomic_colour", "plexus", "plexus_sources", "outside",
                                           "dermatomes", "not_muscle", "coverage")}
        if DATA475.exists():          # Q475: the third layer ("cut"), as committed; the page keeps the structure ids it has
            res["q475"] = json.loads(DATA475.read_text(encoding="utf-8"))
        s516 = Path(str(SKIN516).format(page=page))
        if s516.exists():             # Q516: the skin layers per vertex; the region tables become this page's area-weighted summaries of them
            merge_q516(res, json.loads(s516.read_text(encoding="utf-8")))
        if MESH573.exists():
            merge_q573(res, json.loads(MESH573.read_text(encoding="utf-8")))
        g480 = Path(str(SPLITS480).format(page=page))
        if DATA480.exists() and g480.exists():
            q8 = json.loads(DATA480.read_text(encoding="utf-8"))
            q8["structures"] = json.loads(g480.read_text(encoding="utf-8"))["structures"]
            res["q480"] = q8
            for p in res["q450"]["plexus"]:
                for n in p["nodes"]:
                    n["colour"] = q8["node_colours"].get(n["id"], n["colour"])
            res["colour_rules"] = {
                "nerve": "One colour per nerve trunk. A muscle with two nerves carries both colours: fixed parts as solid areas, a double supply without fixed parts as equal stripes,"
                         " a common variant (or a proprioceptive supply) as thin stripes.",
                "root": "Myotome: spinal roots only. A muscle with several roots is drawn in equal bands, the more cranial root at the upper (proximal) end; the band positions are our"
                        " convention, not measured territories. A cranial-nerve muscle takes its cranial nerve, a smooth muscle the autonomic colour, a record without a level is grey.",
                "plexus": "Each muscle in the colour of the root, trunk, division, cord or nerve its supply runs through (the level chosen above); several = stripes or bands. The lumbar,"
                          " sacral and cervical plexuses have no cords (the sacral plexus' one trunk is the lumbosacral trunk, L4-L5): at the trunk and cord levels a muscle"
                          " there takes its plexus' colour (at the division level: anterior / posterior).",
            }
    res = plain(res)
    txt = json.dumps(res, ensure_ascii=False)
    hit = BAN.search(txt)
    if hit:
        i = hit.start()
        raise SystemExit(f"{page}: public sidecar would carry a banned term {hit.group(0)!r}: ...{txt[max(0, i - 80):i + 40]}...")
    return res


def merge_q573(res, k):
    """Q573: nerve meshes that carry motor fibres but are not named in a muscle record -> the records each one marks."""
    M, out = res["muscles"], {}
    nodes = {n["id"]: n["muscles"] for p in (res.get("q450") or {}).get("plexus", []) for n in p["nodes"]}
    for mesh, r in k["mesh"].items():
        ms = {m for m in r.get("muscles", []) if m in M} | {m for m in nodes.get(r.get("node"), []) if m in M}
        ms |= {m for m, rec in M.items() if set(rec["chain"]) & set(r.get("chain", [])) or (r.get("prefix") and any(c.startswith(tuple(r["prefix"])) for c in rec["chain"]))} if (r.get("chain") or r.get("prefix")) else set()
        if not ms:
            raise SystemExit(f"Q573: {mesh} names no record")
        out[mesh] = sorted(ms)
    res["q573"] = out


def merge_q516(res, k):
    """Q516: per-vertex labels (one byte per vertex, base64, the page's vertex order) + the region tables re-derived from them, so a
    region card lists the levels / nerves actually painted on it (shares by area) instead of a recalled region-level guess."""
    res["q516"] = {x: k[x] for x in ("derm_levels", "cut_nerves", "derm_colours", "cut_colours", "bands_mm", "borders", "sources",
                                     "key_points", "key_points_left", "meshes", "counts")}
    dm = res["q450"]["dermatomes"]
    regs = {}
    for b, sh in k["regions_derm"].items():
        regs[b] = {"dom": sh[0][0], "spans": [lv for lv, f in sh if f >= 0.03] or [sh[0][0]], "shares": sh}
    dm["regions"] = regs
    dm["src"] = ["isncsci2019", "lee2008"]
    dm["convention"] = ("Each skin VERTEX of this page carries one dermatome, from rules between landmarks located on this body: the 28 ISNCSCI key "
                        "sensory points (each carries its own level), the band layout between them as on Lee et al. 2008 (recalled). A region card "
                        "lists the levels painted on it with their share of its area. Rule-based / our convention.")
    dm["error_bound"] = "; ".join(f"{b.replace('derm_', '')}: ±{v['error_mm']} mm" for b, v in k["borders"].items() if b.startswith("derm_")) + \
        (". Dermatomes overlap by about one level and vary between people (Lee et al. 2008); a click within the border band "
         f"({k['bands_mm']['derm']} mm) also names the neighbouring level.")
    dm["missing_regions"] = []
    if "q475" in res:
        c = res["q475"]
        for key, col in k.get("cut_colours", {}).items():
            if key in c["nerves"]:
                c["nerves"][key]["colour"] = col
        cr = {}
        for b, sh in k["regions_cut"].items():
            also = [n for n, f in sh[1:] if f >= 0.03]
            cr[b] = {"dom": sh[0][0], "also": also, "status": "mixed" if also else "single", "shares": sh,
                     "note": "Painted per vertex: " + ", ".join(f"{c['nerves'][n]['label'] if n in c['nerves'] else n} {round(100 * f)} %" for n, f in sh[:4]) + "."}
        c["regions"] = cr
        c["missing_regions"] = []
        c["convention"] = ("Each skin VERTEX of this page carries one named cutaneous nerve, from textbook territories drawn as rules between landmarks "
                           "on this body (digit rays from the metacarpals / metatarsals and phalanges, limb axes from the joints). Fingers, toes and "
                           "nail beds are resolved per vertex. Rule-based / our convention; the territories themselves are recalled unless a source says otherwise.")
        c["error_bound"] = "; ".join(f"{b.replace('cut_', '')}: ±{v['error_mm']} mm" for b, v in k["borders"].items() if b.startswith("cut_")) + \
            f". Territories overlap at their borders and vary; a click within {k['bands_mm']['cut']} mm of a border also names the neighbour."
        c["coverage"] = dict(c.get("coverage", {}), regions=len(cr), single=sum(1 for v in cr.values() if v["status"] == "single"),
                             mixed=sum(1 for v in cr.values() if v["status"] == "mixed"), not_resolved=0)


def above(byid, nid, tier, R):
    """innervation.js above(): the ancestors of a node at one tier, only through parents whose roots meet R; all ancestors when none does"""
    def walk(strict):
        out, front, seen = [], [nid], set()
        while front:
            nxt = []
            for x in front:
                n = byid.get(x)
                if not n or x in seen:
                    continue
                seen.add(x)
                if n["tier"] == tier:
                    out.append(x); continue
                nxt += [q for q in n["parents"] if q in byid and (not strict or not R or not byid[q]["roots"] or set(byid[q]["roots"]) & R)]
            front = nxt
        return out
    return set(walk(True) or walk(False))


def P_roots(nodes, nid):
    return set(next(n for n in nodes if n["id"] == nid)["roots"])


def merge_q450(page, muscles, used_src, q322_sources):
    """Q450: add the extension records to `muscles` (same shape as a Q322 record; no IZ data), place every record in an owner
    region (`group`), and work out the plexus bar: each node's downstream records and each record's exit nerve and colour."""
    q = json.loads(DATA450.read_text(encoding="utf-8"))
    RA = {}
    for f in REGISTRY_ALL:
        for e in json.loads(f.read_text(encoding="utf-8")):
            RA[e["id"]] = e.get("parent_id")
    allt = TRUNKS + TRUNKS_Q450
    q8 = json.loads(DATA480.read_text(encoding="utf-8")) if DATA480.exists() else {"muscles": {}}
    for k, m in muscles.items():
        m["group"] = q["q322_region"].get(k, m["region"])
        m["kind"] = "spinal"
    for k, m in q["muscles"].items():
        ids = [n["id"] for n in m["nerve"]]
        ch = sorted({x for i in ids for x in chain(i, RA)})
        trunks = []
        for i in ids:
            t = trunk_of(i, RA, allt)
            if t and t not in trunks:
                trunks.append(t)
        ad = m["roots"]["adopted"]
        rec = {
            "name": m["name"], "he": m.get("he"), "region": m["region"], "group": m["region"], "structures": m["structures"].get(page, []), "parts": [],
            "nerve": [{"id": n["id"], "label": n["label"], "parent": n.get("parent")} for n in m["nerve"]], "branch": None, "chain": ch, "trunks": trunks,
            "nerve_structures": m.get("nerve_structures_on_page", {}).get(page, []),
            "roots": {"adopted": ad, "text": m["roots"].get("adopted_text"), "range": (ad[0] + "-" + ad[-1]) if len(ad) > 1 else (ad[0] if ad else None),
                      "per_source": [{"src": p["src"], "levels": p["levels"], "note": p.get("note", ""), **({"main": True} if p.get("main") else {})} for p in m["roots"]["per_source"]],
                      "main": main_of(m["roots"]["per_source"]),
                      "conflict": [], "rule": m["roots"].get("rule"), "proprioceptive": m["roots"].get("proprioceptive", [])},
            "iz": [], "iz_other": [], "iz_decision": "No innervation-zone data for this muscle (Q450 adds its nerve and roots only).", "conflicts": [], "guide_cite": None,
            "kind": m["kind"], "cranial": m["cranial"], "segmental": m["segmental"], "src": m["src"], "recalled": m["recalled"], "q450": True,
        }
        for f in ("autonomic", "note", "rule_based"):
            if m.get(f):
                rec[f] = m[f]
        used_src.update(m["src"])
        muscles[k] = rec
    # Q521: what a plexus node marks must be what the colouring shows. The muscle's own chain stops at the sciatic n. for the hamstrings
    # (the registry hangs their branches on the sciatic trunk), but the Q480 parts colour them by DIVISION (tibial / common fibular):
    # the part nerves join the membership chain. Geniohyoid / thyrohyoid are C1 fibres carried by CN XII: they belong to the C1 root.
    memb = {}
    for k, m in muscles.items():
        extra = [n["node"] for p in q8["muscles"].get(k, {}).get("parts", []) for n in p.get("nerves", []) if n.get("node") and n["node"][0] != "@" and not n["node"].startswith("outside:")]
        if "hypoglossal_n" in m["chain"] and m["roots"]["adopted"] == ["C1"]:
            extra.append("cervical_plexus_root_C1"); m["c1_via_xii"] = True
        memb[k] = set(m["chain"]) | set(extra)
    # a Q480 part drawn in an outside-plexus colour (internal oblique / transversus main part: thoracic ventral rami) is marked by that chip too
    memb_out = {k: {n["node"] for p in q8["muscles"].get(k, {}).get("parts", []) for n in p.get("nerves", []) if (n.get("node") or "").startswith("outside:")} for k in muscles}
    # the plexus bar: nodes with colours in exit order and their downstream records
    import colorsys
    PH = {"cervical": (230, 285), "brachial": (175, 330), "lumbar": (20, 60), "sacral": (330, 400)}
    plex = []
    for pk, P in q["plexus"].items():
        nodes = P["nodes"]
        kids = {}
        for n in nodes:
            for p in n["parents"]:
                kids.setdefault(p, []).append(n["id"])
        def down(nid, seen=None):
            seen = seen if seen is not None else set()
            if nid in seen:
                return seen
            seen.add(nid)
            for c in kids.get(nid, []):
                down(c, seen)
            return seen
        exits = [n for n in nodes if n["tier"] in ("branch", "distal")]
        h0, h1 = PH[pk]
        # Q521: a brachial trunk / division / cord (and the lumbosacral trunk) marks a muscle only along the muscle's own roots (its parts' roots included) -- the rule the colouring uses
        # (innervation.js above(): ancestors whose roots meet the muscle's; all ancestors when none does). Before, the Upper trunk
        # chip marked every radial-nerve muscle (C7-C8 ones too), since the posterior cord takes all three trunks.
        strict = {}
        byid = {n["id"]: n for n in nodes}
        if pk in ("brachial", "sacral"):              # (sacral: the lumbosacral trunk, L4-L5)
            for t in (("trunk", "division", "cord") if pk == "brachial" else ("trunk",)):
                for k, m in muscles.items():
                    R = set(m["roots"]["adopted"]) | {r for p in q8["muscles"].get(k, {}).get("parts", []) for r in p.get("roots", [])}
                    if pk == "brachial":        # the very walk of the colouring, per part nerve with the part's roots
                        ends = [(n["node"], set(p.get("roots") or m["roots"]["adopted"])) for p in q8["muscles"].get(k, {}).get("parts", []) for n in p.get("nerves", [])
                                if n.get("node") in byid] or [(c, R) for c in m["chain"] if c in byid and byid[c]["tier"] not in ("root", "trunk", "division", "cord")]
                        strict[(t, k)] = set().union(*[above(byid, e, t, RR) for e, RR in ends]) if ends else set()
                        continue
                    on = [n["id"] for n in nodes if n["tier"] == t and memb[k] & down(n["id"])]
                    ok = [i for i in on if not R or not P_roots(nodes, i) or R & P_roots(nodes, i)]
                    strict[(t, k)] = set(ok or on)
        out = []
        for n in nodes:
            ds = down(n["id"])
            if n["tier"] == "root":
                lv = n["roots"][0]
                ms = [k for k, m in muscles.items() if lv in m["roots"]["adopted"] and (n["id"] in memb[k] or (memb[k] & (ds - {n["id"]})))]
            elif (n["tier"], next(iter(muscles))) in strict:
                ms = [k for k in muscles if n["id"] in strict[(n["tier"], k)]]
            else:
                ms = [k for k, m in muscles.items() if memb[k] & ds]
            if n in exits:
                i = exits.index(n)
                h = (h0 + (h1 - h0) * i / max(1, len(exits) - 1)) % 360
                r, g, b = colorsys.hls_to_rgb(h / 360, 0.40 if i % 2 == 0 else 0.55, 0.60)
                col = "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))
            elif n["tier"] == "root":
                col = q["root_colours"].get(n["roots"][0], "#888888")
            else:
                col = "#6b7280"
            nd = {"id": n["id"], "label": n["label"], "tier": n["tier"], "parents": n["parents"], "roots": n["roots"], "colour": col, "muscles": sorted(ms)}
            if n.get("note"):                                   # Q517: the node's variation note and its sources
                nd["note"] = n["note"]; nd["src"] = n.get("src", [])
            out.append(nd)
        plex.append({"key": pk, "label": P["label"], "he": P["he"], "nodes": out})
    exit_ids = {n["id"]: (p["key"], i, n) for p in plex for i, n in enumerate(p["nodes"]) if n["tier"] in ("branch", "distal")}
    root_ids = {n["id"]: (p["key"], i, n) for p in plex for i, n in enumerate(p["nodes"]) if n["tier"] == "root"}
    OUTC = {"cranial": "#0f8b8d", "thoracic": "#43a047", "dorsal": "#8d6e63", "autonomic": q["autonomic_colour"]}
    for k, m in muscles.items():
        best = None
        for x in m["chain"]:
            if x in exit_ids and (best is None or exit_ids[x][1] > exit_ids[best][1] or exit_ids[x][2]["tier"] == "distal" and exit_ids[best][2]["tier"] != "distal"):
                best = x
        if best is None and m.get("kind") != "cranial":      # a cranial-nerve muscle's spinal roots are proprioceptive only (trapezius, SCM)
            best = next((x for x in m["chain"] if x in root_ids), None)
        if best is None and m.get("c1_via_xii"):               # Q521: C1 fibres in CN XII leave the plexus at the C1 root
            best = "cervical_plexus_root_C1"
        if best:
            m["exit"] = best
        else:
            grp = ("autonomic" if m.get("kind") == "autonomic" else "cranial" if m.get("kind") == "cranial" or "hypoglossal_n" in m["chain"] else
                   "thoracic" if any(x.startswith(("intercostal_n", "thoracoabdominal_n", "subcostal_n")) for x in m["chain"]) else
                   "dorsal" if any(x.startswith("dorsal_ram") or x == "suboccipital_n" for x in m["chain"]) else None)
            m["exit"] = ("outside:" + grp) if grp else None
    outside = [{"key": o["key"], "label": o["label"], "he": o["he"], "colour": OUTC[o["key"]],
                "muscles": sorted(k for k, m in muscles.items() if m.get("exit") == "outside:" + o["key"] or "outside:" + o["key"] in memb_out.get(k, ()))} for o in q["outside_plexus"]]
    return {"regions": q["regions"], "root_order": q["root_order"], "root_colours": q["root_colours"], "cn_order": q["cn_order"], "cn_colours": q["cn_colours"],
            "autonomic_colour": q["autonomic_colour"], "plexus": plex, "plexus_sources": q.get("plexus_sources", {}), "outside": outside, "dermatomes": q["dermatomes"], "not_muscle": q["not_muscle"],
            "coverage": {"records": len(muscles), "q450_records": len(q["muscles"]),
                                                                    "page_muscles_without_record": q["coverage"]["page_muscles_without_record"].get(page, [])}}


def main() -> int:
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if len(a) != 2 or a[0] not in PAGES:
        print(__doc__); return 2
    res = build(a[0])
    out = Path(a[1]) / NAME
    out.write_text(json.dumps(res, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{a[0]}: {out} ({out.stat().st_size // 1024} KB, {len(res['muscles'])} muscles, {sum(1 for b in res['bands'] if b['st'] == 'placed')} placed bands)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
