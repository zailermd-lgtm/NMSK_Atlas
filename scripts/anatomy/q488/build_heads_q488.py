#!/usr/bin/env python3
"""Q488: named heads of the multi-headed muscles (Base pages) -- which triangles of which mesh are which head, their names
(English, Latin, Hebrew, abbreviations) and origin sites, and the search forms.

Nothing is cut or drawn by us. Z-Anatomy models these heads as separate objects ("Long head of biceps femoris.r"); the page
build (Q157) concatenated the objects of one muscle into one mesh. Each object is still one unbroken run of triangles that
shares no vertex position with its neighbours, so a head is just (first triangle, count). The run -> name step is measured:
the run's bounding box against the named source object's (data/derived/zanatomy_inventory.json, Base male, raw frame).

    build_heads_q488.py --build DIR   DIR holds viewer_zan_atlas + viewer_base_female; writes data/anatomy/muscle_heads_q488.json
    build_heads_q488.py --inject DST  writes the page's nmsk-q488 block (fails if a mesh's triangle count is not the recorded one)
"""
from __future__ import annotations
import json, re, sys
from pathlib import Path
import numpy as np

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q298"))
import pagedata as P  # noqa: E402

OUT = REPO / "data/anatomy/muscle_heads_q488.json"
INV = REPO / "data/derived/zanatomy_inventory.json"
BEGIN, END = "<!-- NMSK-Q488 begin -->", "<!-- NMSK-Q488 end -->"
M = "Mannan's Regional Dissection and Surface Anatomy, 14th ed. 2017, p. "
S = "Sontakke, Textbook of Human Anatomy vol. 5, 2023, p. "

# head: (key, English head, source object or mesh base id, Latin, Hebrew head, [abbr], [other names], origin site, book page)
# muscle: id -> (English, Latin, Hebrew names, abbr, heads); the source object is named "<object>.r / .l"
SPLIT = {
 "biceps_femoris": ("Biceps femoris", "Musculus biceps femoris", ["השריר הדו-ראשי של הירך", "ביצפס פמוריס"], ["BF"], [
   ("long_head", "Long head", "Long head of biceps femoris", "Caput longum", "ראש ארוך", ["BFLH"], [], "ischial tuberosity (common tendon with semitendinosus) and lower part of the sacrotuberous ligament", M + "239"),
   ("short_head", "Short head", "Short head of biceps femoris", "Caput breve", "ראש קצר", ["BFSH"], [], "lateral lip of the linea aspera, upper half of the lateral supracondylar line, lateral intermuscular septum", M + "240")]),
 "gastrocnemius": ("Gastrocnemius", "Musculus gastrocnemius", ["שריר התאומים", "גסטרוקנמיוס"], [], [
   ("medial_head", "Medial head", "Medial head of gastrocnemius", "Caput mediale", "ראש מדיאלי", ["MG"], ["medial gastrocnemius", "medial gastroc"], "popliteal surface of the femur just above the medial condyle; knee joint capsule", M + "263"),
   ("lateral_head", "Lateral head", "Lateral head of gastrocnemius", "Caput laterale", "ראש לטרלי", ["LG"], ["lateral gastrocnemius", "lateral gastroc"], "lateral surface of the lateral femoral condyle, lower lateral supracondylar line; knee joint capsule", M + "263")]),
 "biceps_brachii": ("Biceps brachii", "Musculus biceps brachii", ["השריר הדו-ראשי של הזרוע", "ביצפס"], ["BB"], [
   ("long_head", "Long head", "Long head of biceps brachii", "Caput longum", "ראש ארוך", ["LHB", "LHBT"], ["LHB tendon"], "supraglenoid tubercle of the scapula", M + "130"),
   ("short_head", "Short head", "Short head of biceps brachii", "Caput breve", "ראש קצר", ["SHB"], [], "tip of the coracoid process, with coracobrachialis", M + "130")]),
 "pronator_teres": ("Pronator teres", "Musculus pronator teres", ["מפנה לפנים העגול", "פרונטור טרס"], ["PT"], [
   ("humeral_head", "Humeral (superficial) head", "Superficial head of pronator teres", "Caput humerale", "ראש הומרלי", [], ["humeral head of pronator teres", "superficial head of pronator teres"], "medial epicondyle and the common flexor tendon", M + "140"),
   ("ulnar_head", "Ulnar (deep) head", "Deep head of pronator teres", "Caput ulnare", "ראש אולנרי", [], ["ulnar head of pronator teres", "deep head of pronator teres"], "medial margin of the coronoid process of the ulna", M + "140")]),
 "flexor_carpi_ulnaris": ("Flexor carpi ulnaris", "Musculus flexor carpi ulnaris", ["כופף השורש הגומדי"], ["FCU"], [
   ("humeral_head", "Humeral head", "Humeral head of flexor carpi ulnaris", "Caput humerale", "ראש הומרלי", [], [], "medial epicondyle, common flexor tendon", M + "143"),
   ("ulnar_head", "Ulnar head", "Ulnar head of flexor carpi ulnaris", "Caput ulnare", "ראש אולנרי", [], [], "medial margin of the olecranon and upper two thirds of the posterior border of the ulna", M + "144")]),
 "extensor_carpi_ulnaris": ("Extensor carpi ulnaris", "Musculus extensor carpi ulnaris", ["פושט השורש הגומדי"], ["ECU"], [
   ("humeral_head", "Humeral head", "Humeral head of extensor carpi ulnaris", "Caput humerale", "ראש הומרלי", [], [], "lateral epicondyle, common extensor tendon", M + "155"),
   ("ulnar_head", "Ulnar head", "Ulnar head of extensor carpi ulnaris", "Caput ulnare", "ראש אולנרי", [], [], "posterior border of the ulna, by an aponeurosis", M + "155")]),
 "flexor_pollicis_brevis": ("Flexor pollicis brevis", "Musculus flexor pollicis brevis", ["כופף האגודל הקצר"], ["FPB"], [
   ("superficial_head", "Superficial head", "Superficial head of flexor pollicis brevis", "Caput superficiale", "ראש שטחי", [], [], "flexor retinaculum and tubercle of the trapezium", M + "173"),
   ("deep_head", "Deep head", "Deep head of flexor pollicis brevis", "Caput profundum", "ראש עמוק", [], [], "trapezoid and capitate, palmar ligaments of the distal carpal row", M + "173")]),
 "adductor_pollicis": ("Adductor pollicis", "Musculus adductor pollicis", ["מקרב האגודל"], ["AP"], [
   ("oblique_head", "Oblique head", "Oblique head of adductor pollicis", "Caput obliquum", "ראש אלכסוני", [], [], "capitate and trapezoid, bases of the 2nd and 3rd metacarpals", M + "174"),
   ("transverse_head", "Transverse head", "Transverse head of adductor pollicis", "Caput transversum", "ראש רוחבי", [], [], "distal two thirds of the palmar surface of the 3rd metacarpal", M + "174")]),
 "flexor_hallucis_brevis": ("Flexor hallucis brevis", "Musculus flexor hallucis brevis", ["כופף הבוהן הקצר"], ["FHB"], [
   ("medial_head", "Medial head", "Medial head of flexor hallucis brevis", "Caput mediale", "ראש מדיאלי", [], [], "", ""),
   ("lateral_head", "Lateral head", "Lateral head of flexor hallucis brevis", "Caput laterale", "ראש לטרלי", [], [], "", "")]),
 "adductor_hallucis": ("Adductor hallucis", "Musculus adductor hallucis", ["מקרב הבוהן"], ["AdH"], [
   ("oblique_head", "Oblique head", "Oblique head of adductor hallucis", "Caput obliquum", "ראש אלכסוני", [], [], "bases of the 2nd to 4th metatarsals, sheath of the fibularis longus tendon", M + "290"),
   ("transverse_head", "Transverse head", "Transverse head of adductor hallucis", "Caput transversum", "ראש רוחבי", [], [], "plantar metatarsophalangeal ligaments of toes 3 to 5, deep transverse metatarsal ligaments", M + "290")]),
 # the source has these two names the wrong way round: its "Descending part" runs from T3-T12 up to the scapular spine and its "Ascending
 # part" from the neck down to the clavicle (attach_check_q488.py). The names here follow the fibres (Mannan p. 92), not the source label.
 "trapezius": ("Trapezius", "Musculus trapezius", ["שריר הטרפז", "טרפזיוס"], [], [
   ("descending_part", "Descending (upper) part", "Ascending part of trapezius muscle", "Pars descendens", "חלק יורד (עליון)", [], ["upper trapezius", "upper traps"], "insertion: posterior border of the lateral clavicle", M + "92"),
   ("transverse_part", "Transverse (middle) part", "Transverse part of trapezius muscle", "Pars transversa", "חלק רוחבי (אמצעי)", [], ["middle trapezius", "middle traps"], "", ""),
   ("ascending_part", "Ascending (lower) part", "Descending part of trapezius muscle", "Pars ascendens", "חלק עולה (תחתון)", [], ["lower trapezius", "lower traps"], "insertion: tubercle at the apex of the smooth triangular area of the scapular spine", M + "92")]),
 "digastric": ("Digastric", "Musculus digastricus", ["השריר הדו-בטני", "דיגסטריקוס"], [], [
   ("anterior_belly", "Anterior belly", "Anterior belly of digastric muscle", "Venter anterior", "בטן קדמית", [], [], "digastric fossa of the mandible", M + "74"),
   ("posterior_belly", "Posterior belly", "Posterior belly of digastric muscle", "Venter posterior", "בטן אחורית", [], [], "mastoid notch of the temporal bone", M + "74")]),
 "lateral_pterygoid": ("Lateral pterygoid", "Musculus pterygoideus lateralis", ["פטריגואיד לטרלי"], [], [
   ("superior_head", "Superior (upper) head", "Superior head of lateral pterygoid muscle", "Caput superius", "ראש עליון", [], ["superior head of lateral pterygoid", "upper head of lateral pterygoid"], "infratemporal surface and crest of the greater wing of the sphenoid", S + "126"),
   ("inferior_head", "Inferior (lower) head", "Inferior head of lateral pterygoid muscle", "Caput inferius", "ראש תחתון", [], ["inferior head of lateral pterygoid", "lower head of lateral pterygoid"], "lateral surface of the lateral pterygoid plate", S + "126")]),
 "masseter": ("Masseter", "Musculus masseter", ["שריר הלעיסה", "מסטר"], [], [
   ("superficial_part", "Superficial part", "Superficial part of masseter", "Pars superficialis", "חלק שטחי", [], [], "", ""),
   ("deep_part", "Deep part", "Deep part of masseter", "Pars profunda", "חלק עמוק", [], [], "", "")]),
 "orbicularis_oculi": ("Orbicularis oculi", "Musculus orbicularis oculi", ["השריר העגול של העין"], [], [
   ("orbital_part", "Orbital part", "Orbital part of orbicularis oculi", "Pars orbitalis", "חלק ארובתי", [], [], "medial palpebral ligament, frontal process of the maxilla, nasal part of the frontal bone", M + "33"),
   ("palpebral_part", "Palpebral part", "Palpebral part of orbicularis oculi", "Pars palpebralis", "חלק עפעפי", [], [], "", "")]),
 "cricothyroid": ("Cricothyroid", "Musculus cricothyroideus", ["קריקותירואיד"], [], [
   ("straight_part", "Straight part", "Straight part of cricothyroid muscle", "Pars recta", "חלק ישר", [], [], "", ""),
   ("oblique_part", "Oblique part", "Oblique part of cricothyroid muscle", "Pars obliqua", "חלק אלכסוני", [], [], "", "")]),
}
# heads that already are meshes of their own; here for the "whole muscle" entry and the per-head search names only
WHOLE = {
 "triceps_brachii": ("Triceps brachii", "Musculus triceps brachii", ["השריר התלת-ראשי של הזרוע", "טריצפס", "טרייספס"], ["TB"], [
   ("long_head", "Long head", "zan_long_head_of_triceps_brachii", "Caput longum", "ראש ארוך", [], []),
   ("lateral_head", "Lateral head", "zan_lateral_head_of_triceps_brachii", "Caput laterale", "ראש לטרלי", [], []),
   ("medial_head", "Medial head", "zan_medial_head_of_triceps_brachii", "Caput mediale", "ראש מדיאלי", [], [])]),
 "deltoid": ("Deltoid", "Musculus deltoideus", ["שריר הדלתא", "דלתואיד"], [], [
   ("clavicular_part", "Clavicular part", "zan_clavicular_part_of_deltoid_muscle", "Pars clavicularis", "חלק קלביקולרי (קדמי)", [], ["anterior deltoid"]),
   ("acromial_part", "Acromial part", "zan_acromial_part_of_deltoid_muscle", "Pars acromialis", "חלק אקרומיאלי (אמצעי)", [], ["middle deltoid", "lateral deltoid"]),
   ("spinal_part", "Spinal part", "zan_scapular_spinal_part_of_deltoid_muscle", "Pars spinalis", "חלק ספינלי (אחורי)", [], ["posterior deltoid", "spinal part of deltoid"])]),
 "pectoralis_major": ("Pectoralis major", "Musculus pectoralis major", ["שריר החזה הגדול", "פקטורליס מייג'ור"], [], [
   ("clavicular_head", "Clavicular head", "zan_clavicular_head_of_pectoralis_major_muscle", "Pars clavicularis", "ראש קלביקולרי", [], ["upper pec"]),
   ("sternocostal_head", "Sternocostal head", "zan_sternocostal_head_of_pectoralis_major_muscle", "Pars sternocostalis", "ראש סטרנוקוסטלי", [], ["lower pec"]),
   ("abdominal_part", "Abdominal part", "zan_abdominal_part_of_pectoralis_major_muscle", "Pars abdominalis", "חלק בטני", [], ["abdominal head of pectoralis major"])]),
 "flexor_digitorum_superficialis": ("Flexor digitorum superficialis", "Musculus flexor digitorum superficialis", ["כופף האצבעות השטחי"], ["FDS"], [
   ("humeroulnar_head", "Humero-ulnar head", "zan_humero_ulnar_head_of_flexor_digitorum_superficialis", "Caput humeroulnare", "ראש הומרו-אולנרי", [], []),
   ("radial_head", "Radial head", "flexor_digitorum_superficialis", "Caput radiale", "ראש רדיאלי", [], ["radial head of flexor digitorum superficialis"])]),
 "rectus_femoris": ("Rectus femoris", "Musculus rectus femoris", ["השריר הישר של הירך", "רקטוס פמוריס"], ["RF"], [
   ("straight_head", "Straight (direct) head", "rectus_femoris", "Caput rectum", "ראש ישר", [], ["straight head of rectus femoris", "direct head of rectus femoris"]),
   ("reflected_head", "Reflected (indirect) head", "rectus_femoris_reflected_head", "Caput reflexum", "ראש מוחזר", [], ["reflected head of rectus femoris", "indirect head of rectus femoris"])]),
}


FLAG = {"trapezius": "The model's source has the names of the upper and the lower part the wrong way round; here they follow the fibres.",
        "flexor_pollicis_brevis": "Head names as in the model's source. Their depth fits, but here the deep head starts at the trapezium, not at the trapezoid and capitate as the book says."}


def full(head_en, muscle_en):
    return f"{head_en} of {muscle_en[0].lower()}{muscle_en[1:]}"


def runs(v, f, n):
    """The n-1 cuts of the triangle list into runs that share no vertex index or position; None unless exactly n big runs."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    g = np.arange(len(v))[f]      # by index: one source object's vertices are never another's
    A = coo_matrix((np.ones(2 * len(g)), (np.r_[g[:, 0], g[:, 1]], np.r_[g[:, 1], g[:, 2]])), shape=(len(v), len(v)))
    fl = connected_components(A, directed=False)[1][g[:, 0]]
    first, last = {}, {}
    for t, c in enumerate(fl):
        first.setdefault(c, t); last[c] = t
    out, s, reach = [], 0, -1      # merge components whose triangle spans interleave
    for c in sorted(first, key=first.get):
        if out and first[c] <= reach:
            reach = max(reach, last[c]); out[-1][1] = reach + 1
        else:
            out.append([first[c], last[c] + 1]); reach = last[c]
    return [(a, b - a) for a, b in out]


def build(root: Path):
    inv = {}
    for o in json.loads(INV.read_text())["objects"]:
        if o["system"] == "Muscular":
            a, b = o["bbox_min_mm"], o["bbox_max_mm"]
            inv[o["name"]] = np.array([-b[0], a[2], -b[1], -a[0], b[2], -a[1]])
    pages, geo = {}, {}
    want = {f"{m}_{s}" for m in SPLIT for s in "rl"}
    for key in ("base_m", "base_f"):
        geo[key] = {i: (v, f) for _, i, v, f in P.meshes(key, str(root)) if i in want}
        assert set(geo[key]) == want, want - set(geo[key])
    # frame shift page <-> source: one translation for the whole body, from the unsplit muscle boxes (median)
    D = []
    for i, (v, f) in geo["base_m"].items():
        hs = [inv[h[2] + "." + i[-1]] for h in SPLIT[i[:-2]][4]]
        hs = np.array(hs); box = np.r_[hs[:, :3].min(0), hs[:, 3:].max(0)]
        D.append(np.r_[v.min(0), v.max(0)] - box)
    sh = np.median(np.array(D).reshape(-1, 3), axis=0)
    print("frame shift mm", sh.round(2))
    rec, worst = {}, 0
    for i in sorted(want):
        heads, n = SPLIT[i[:-2]][4], len(SPLIT[i[:-2]][4])
        v, f = geo["base_m"][i]
        R = runs(v, f, n)
        cost = np.array([[np.abs(np.r_[v[np.unique(f[s:s + c])].min(0), v[np.unique(f[s:s + c])].max(0)] - inv[h[2] + "." + i[-1]] - np.r_[sh, sh]).max()
                          for h in heads] for s, c in R])
        big = [k for k in range(len(R)) if R[k][1] >= 20]
        assert len(big) == n, (i, R)
        who = {k: int(cost[k].argmin()) for k in big}
        assert sorted(who.values()) == list(range(n)), (i, cost)
        cuts = []
        for j, k in enumerate(big):      # a stray fragment (< 20 triangles) stays with the run it follows (or precedes, at the start)
            a = 0 if j == 0 else R[k][0]
            b = R[big[j + 1]][0] if j + 1 < len(big) else len(f)
            second = float(np.sort(cost[k])[1])
            cuts.append((who[k], a, b - a, round(float(cost[k].min()), 2), round(second, 1)))
            worst = max(worst, float(cost[k].min()))
        vf, ff = geo["base_f"][i]
        assert np.array_equal(f, ff), f"{i}: the female mesh has another triangle list"
        rec[i] = {"tris": len(f), "heads": {heads[w][0]: {"run": [a, c], "box_mm": e, "next_mm": e2} for w, a, c, e, e2 in cuts}}
    print("worst box mismatch mm", round(worst, 2), "of", sum(len(r["heads"]) for r in rec.values()), "heads")
    js = {"schema": "nmsk.muscle_heads.v1", "round": "Q488",
          "doc": "Named heads inside the muscle meshes of the two Base pages. run = [first triangle, count] in the page's own mesh; "
                 "the runs are Z-Anatomy's own separate objects, concatenated by the page build. box_mm = largest bounding-box difference "
                 "to the source object of that name (after one whole-body shift), next_mm = the same to the next best head. Both sexes "
                 "have the same triangle lists. Origin sites: read in the book named; empty = not read, none given. Hebrew = project translation.",
          "frame_shift_mm": [round(float(x), 2) for x in sh], "muscles": rec}
    OUT.write_text(json.dumps(js, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def block(key, page_dir: Path):
    rec = json.loads(OUT.read_text())["muscles"]
    man = json.loads(re.search(r"^window\.__ANATOMY_MANIFEST__=(.*);$", next(page_dir.glob("atlas_viewer*.html")).read_text(encoding="utf-8"), re.M).group(1))
    ic = {m["id"]: m["ic"] for m in man["meshes"]}
    out = []
    for m, (en, la, he, ab, heads) in SPLIT.items():
        row = {"m": m, "n": en, "la": la, "he": he, "ab": ab, "ids": {}, "h": []}
        if m in FLAG:
            row["flag"] = FLAG[m]
        for s in "rl":
            i = f"{m}_{s}"
            if ic.get(i) != rec[i]["tris"]:
                raise SystemExit(f"q488: {i} has {ic.get(i)} triangles on {page_dir.name}, recorded {rec[i]['tris']}; rebuild muscle_heads_q488.json")
            row["ids"][s] = i
        for k, hn, obj, hla, hhe, hab, alt, site, ref in heads:
            row["h"].append({"k": k, "n": full(hn, en), "s": hn, "la": hla, "he": hhe, "ab": hab, "alt": alt, "o": site, "ref": ref, "src": obj,
                             "r": rec[f"{m}_r"]["heads"][k]["run"], "l": rec[f"{m}_l"]["heads"][k]["run"]})
        out.append(row)
    for m, (en, la, he, ab, heads) in WHOLE.items():
        row = {"m": m, "n": en, "la": la, "he": he, "ab": ab, "h": []}
        for k, hn, base, hla, hhe, hab, alt in heads:
            for s in "rl":
                if f"{base}_{s}" not in ic:
                    raise SystemExit(f"q488: {base}_{s} is not on {page_dir.name}")
            row["h"].append({"k": k, "n": full(hn, en), "s": hn, "la": hla, "he": hhe, "ab": hab, "alt": alt, "b": base})
        out.append(row)
    return BEGIN + '<script type="application/json" id="nmsk-q488">' + json.dumps({"v": 1, "m": out}, separators=(",", ":"), ensure_ascii=False) + "</script>" + END


def inject(d: Path):
    b = block(P.DIRKEY[d.name], d)
    for h in sorted(d.glob("*.html")):
        t = h.read_text(encoding="utf-8")
        if t.count(BEGIN) != 1 or t.count(END) != 1:
            raise SystemExit(f"q488: {h} lacks the NMSK-Q488 markers")
        i, j = t.index(BEGIN), t.index(END) + len(END)
        h.write_text(t[:i] + b + t[j:], encoding="utf-8")
        print(f"q488: {h.name} {len(b) / 1024:.0f} KB")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("--build", "--inject"):
        raise SystemExit(__doc__)
    (build if sys.argv[1] == "--build" else inject)(Path(sys.argv[2]))
