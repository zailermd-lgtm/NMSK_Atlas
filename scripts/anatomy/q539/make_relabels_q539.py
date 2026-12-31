#!/usr/bin/env python3
"""Q539: writes data/anatomy/relabels_q539.json (schema nmsk.relabels.v1 + the Q539 keys documented in patch_manifest_relabel_q362.py).

Part 1: the meshes levator_ani_l / _r are the tendinous arch of levator ani (measure_q539.py: source label, shape, distance to obturator
internus and iliococcygeus on both pages); the muscle is the iliococcygeus, pubococcygeus and pubo-analis meshes.
Part 2: the right lateral femoral and transverse crural septa no longer hold a copy of a second septum (split_septa_q539.py).

    python3 scripts/anatomy/q539/make_relabels_q539.py"""
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
OUT = REPO / "data/anatomy/relabels_q539.json"
B = ("base_m", "base_f")
GRAY18 = ("Gray's Anatomy 1918 (20th ed., public domain), 'The Fascia and Muscles of the Pelvis' (as already cited for the rule-based arch, "
          "page not re-opened); Terminologia Anatomica 'arcus tendineus musculi levatoris ani'")
STUD = "Gray's Anatomy for Students, 4th ed. (Drake, Vogl, Mitchell), pelvis (recalled, page not re-checked)"
NERVE_SRC = ("nerve: Barber et al. 2002 (doi:10.1067/mob.2002.124844), Grigorescu et al. 2008 (doi:10.1007/s00192-007-0395-8), "
             "Wallner et al. 2008 (doi:10.1016/j.eururo.2007.11.015), Loukas et al. 2016 (doi:10.1002/ca.22668), abstracts opened")
ABOVE = ("Nerve: the nerve to levator ani (S3-S5) usually runs on its upper (pelvic) surface (on the lower one in 42 % of 200 sides, Loukas 2016); it was found supplying the muscle in all 12 female cadavers of "
         "Barber 2002. ")
CONTEST = ("A pudendal supply from below is contested: none in 12 cadavers (Barber 2002), the main supply in 13 of 17 (Grigorescu 2008), a part "
           "of the supply in 10 of 18 fetal half-pelves (Wallner 2008).")

entries = []
for s in "lr":
    fit = {"base_m": ("1.7", "2.2"), "base_f": ("1.7", "2.2")}
    entries.append({
        "id": f"levator_ani_{s}", "name": "Tendinous arch of levator ani", "latin": "Arcus tendineus musculi levatoris ani",
        "source_label": "Tendinous arch of levator ani", "source": GRAY18,
        "facts": "A thickened line of the obturator fascia from the back of the pubis to the ischial spine; iliococcygeus arises from it. It is not a muscle and has no nerve of its own here.",
        "sys": "joint", "drop": ["origin", "insertion", "nerve", "compartments", "part_of", "part_of_id"], "set": {"folder": "ligaments", "region": "pelvis"},
        "reason": {k: f"Z-Anatomy source label: Tendinous arch of levator ani. A thin band, median {fit[k][0]} mm from obturator internus and {fit[k][1]} mm from iliococcygeus; "
                      "it was shown earlier as the levator ani muscle, which is the iliococcygeus, pubococcygeus and pubo-analis meshes." for k in B}})
    entries.append({"id": f"tendinous_arch_levator_ani_{s}", "partial": True, "hd": ["base_m"],
                    "reason": {"base_m": "Replaced by the source's own arch (levator_ani_%s): the rule-based band lies 8.5 mm (median) from it." % s}})
    parts = [
        ("iliococcygeus", "Iliococcygeus muscle", "Musculus iliococcygeus", "tendinous arch of levator ani and ischial spine", "coccyx and anococcygeal ligament",
         ["Nerve to levator ani"], ABOVE + "In 17 cadavers its main supply was direct S3 / S4 branches in 11 (Grigorescu 2008).", "nerve to levator ani (S3-S5)", ["nerve_to_levator_ani"]),
        ("pubococcygeus", "Pubococcygeus muscle", "Musculus pubococcygeus", "back of the body of the pubis", "coccyx, anococcygeal ligament and perineal body",
         ["Nerve to levator ani", "Pudendal nerve"], ABOVE + CONTEST, "nerve to levator ani (S3-S5); pudendal n. contested", ["nerve_to_levator_ani", "pudendal_n"]),
    ]
    for k, name, lat, o, i, nerve, facts, br, nid in parts:
        entries.append({
            "id": f"zan_{k}_muscle_{s}", "name": name, "latin": lat, "source_label": name, "source": STUD + "; " + NERVE_SRC, "facts": facts,
            "drop": ["part_of", "part_of_id"], "keep_compartments": [f"levator_ani_{s}_{k}"], "set_compartments": {"nerves": nid, "branch": br},
            "set": {"origin": o, "insertion": i, "nerve": nerve, "region": "pelvis"},
            "reason": {b: "One of the parts of levator ani. The pages carry no separate puborectalis mesh." for b in B}})
    entries.append({
        "id": f"zan_pubo_analis_muscle_{s}", "name": "Pubo-analis muscle", "latin": "Musculus puboanalis", "source_label": "Pubo-analis muscle",
        "source": "Kearney et al. 2004 (doi:10.1097/01.AOG.0000128906.61529.6b, abstract opened); " + NERVE_SRC,
        "facts": ABOVE + CONTEST + " These studies name pubococcygeus and puborectalis, not the puboanal part; it is read with pubococcygeus (our reading).",
        "set": {"folder": "trunk", "region": "pelvis", "nerve": ["Nerve to levator ani", "Pudendal nerve"]},
        "reason": {b: "One of the parts of levator ani (the puboanal part of pubococcygeus)." for b in B}})

SRC_T = "Gray's Anatomy for Students, 4th ed. (Drake, Vogl, Mitchell), thigh (fascia lata and its septa)"
SRC_L = "Gray's Anatomy for Students, 4th ed. (Drake, Vogl, Mitchell), leg (crural fascia and its septa)"
entries.append({
    "id": "lateral_intermuscular_septum_r", "name": "Lateral femoral intermuscular septum", "latin": "Septum intermusculare femoris laterale",
    "source_label": "Lateral femoral intermuscular septum", "source": SRC_T, "set": {"region": "thigh"},
    "facts": "The lateral septum of the thigh runs from the fascia lata (iliotibial tract) to the lateral lip of the linea aspera and separates the anterior from the posterior compartment.",
    "reason": {b: "Z-Anatomy source label: Lateral femoral intermuscular septum. The mesh also held a copy of the lateral septum of the arm, which has its own mesh; the copy was removed." for b in B}})
entries.append({
    "id": "posterior_intermuscular_septum_leg_r", "name": "Transverse intermuscular septum of leg", "latin": "Septum intermusculare cruris transversum",
    "source_label": "Transverse intermuscular septum of leg", "source": SRC_L, "set": {"region": "leg"},
    "facts": "The transverse intermuscular septum (deep transverse fascia of the leg) separates the superficial posterior compartment (gastrocnemius, soleus, plantaris) from the deep one (popliteus, flexor digitorum longus, flexor hallucis longus, tibialis posterior).",
    "reason": {b: "Z-Anatomy source label: Transverse intermuscular septum of leg. The mesh also held a copy of the posterior septum of the leg, which has its own mesh; the copy was removed." for b in B}})
ADD = " || The source did hold this side's piece, inside another mesh; that piece coincided with this mesh (median %s mm) and was removed as a duplicate, so this shape also stands for the source's own right side."
for i, d in (("zan_lateral_intermuscular_septum_of_arm_r", "0.04"), ("zan_posterior_intermuscular_septum_of_leg_r", "0.1")):
    entries.append({"id": i, "partial": True, "badge_append": ADD % d, "reason": {b: "Q539" for b in B}})

doc = ("Q539 (owner, 2026-12-31): the 'Levator ani' meshes are the tendinous arch of levator ani; the muscle's facts moved to its real parts; two right-side septa "
       "without the second septum they were merged with. Written by scripts/anatomy/q539/make_relabels_q539.py; applied by scripts/zanatomy/patch_manifest_relabel_q362.py "
       "after relabels_q532.json (an entry here replaces the entry with the same id there). Ids are unchanged.")
OUT.write_text(json.dumps({"schema": "nmsk.relabels.v1", "round": "Q539", "doc": doc, "entries": entries}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
print(OUT, len(entries))
