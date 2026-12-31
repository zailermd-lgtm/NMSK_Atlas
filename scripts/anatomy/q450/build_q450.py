#!/usr/bin/env python3
"""Q450 data builder: writes data/anatomy/innervation_q450.json, the COMMITTED extension table of the MUSCLE INNERVATION mode.

Owner, 2026-12-11: the mode covered the 60 limb muscles of Q322 only; "missing: the face, neck, shoulders, upper posterior trunk,
intercostal muscles, diaphragm, abdomen, posterior pelvis, internal pelvis, urinary bladder, soles of the feet". This table adds
one record per page structure group of those regions (and the remaining limb muscles), plus the plexus hierarchy (roots ->
trunks -> divisions -> cords -> branches, in exit order) and a region-level dermatome map of the Base skin regions.

Sources (no value is invented; where a source gives no segmental level the record says so and the mode greys it):
  repo_textbook       the repository's own muscle / nerve records (data/muscles/*, data/nerves/*): Gray's Anatomy for Students
                      4th ed., Moore's Clinically Oriented Anatomy 8th ed., Mannan 2017 where a record cites it. Read here, as is.
  textbook_recalled   a textbook fact entered for a page structure that has no repo record (e.g. corrugator supercilii,
                      the tarsal muscles, the bladder): Gray's for Students / Moore, recalled, page not re-checked this round;
                      the page badges these "recalled / unverified".
  lee2008             Lee MWL, McPhee RW, Stringer MD. An evidence-based approach to human dermatomes. Clin Anat 2008;21(5):363-73
                      (citation verified on PubMed, PMID 18470936; the map figure itself not opened here).
  isncsci2019         ISNCSCI key sensory points (Rupp et al. 2021, PMID 34108832).
The skin-region -> dermatome assignment is OUR convention (the dominant level by our reading of those maps, plus every level a
region touches); it is region-level, so its error bound is a whole region, and dermatomes overlap by about one level anyway.

    python3 scripts/anatomy/q450/build_q450.py          # reads the two Base pages' structure lists, writes the table
The regen never runs this script: scripts/anatomy/q322/build_sidecar_q322.py merges the committed table into each sidecar.
"""
from __future__ import annotations

import datetime
import glob
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
BUILD = Path(__import__('os').environ.get('NMSK_BUILD') or (REPO / 'build' if (REPO / 'build').is_dir() else '/home/user/NMSK_Atlas/build'))   # Q521: read-only; a worktree has no build/
PAGES = {"base_m": BUILD / "q309/viewer_zan_atlas/atlas_viewer_zan_atlas.html",
         "base_f": BUILD / "q309/viewer_base_female/atlas_viewer_base_female.html"}
OUT = REPO / "data/anatomy/innervation_q450.json"
REC = re.compile(r'\{"name":"([^"]*)","id":"([^"]+)","side":"(\w*)","sys":"([a-z_]+)"')

ORDER = [f"C{i}" for i in range(1, 9)] + [f"T{i}" for i in range(1, 13)] + [f"L{i}" for i in range(1, 6)] + [f"S{i}" for i in range(1, 6)] + ["Co1"]
CN_ORDER = ["CN III", "CN IV", "CN V1", "CN V2", "CN V3", "CN VI", "CN VII", "CN IX", "CN X", "CN XI", "CN XII"]


def root_colours():
    """One colour per level, in order: hue runs C (blue) -> T (green) -> L (orange) -> S (red); adjacent levels alternate in
    lightness so two neighbours never look alike. A display convention, nothing measured."""
    import colorsys
    groups = [("C", 8, 190, 300), ("T", 12, 70, 185), ("L", 5, 15, 50), ("S", 5, 360, 315)]
    out = {}
    for g, n, h0, h1 in groups:
        for i in range(n):
            h = (h0 + (h1 - h0) * (i / max(1, n - 1))) % 360
            light = 0.42 if i % 2 == 0 else 0.56
            r, gg, b = colorsys.hls_to_rgb(h / 360, light, 0.62)
            out[f"{g}{i + 1}"] = "#%02x%02x%02x" % (round(r * 255), round(gg * 255), round(b * 255))
    out["Co1"] = "#5a2a2a"
    return out


CN_COL = {"CN III": "#6d5bd0", "CN IV": "#8b7bd8", "CN V1": "#b8860b", "CN V2": "#d4a017", "CN V3": "#e0b84a", "CN VI": "#4a3fa0",
          "CN VII": "#0f8b8d", "CN IX": "#5f9ea0", "CN X": "#2f6f73", "CN XI": "#7a5c3a", "CN XII": "#a0522d"}
AUTONOMIC_COL = "#9b6fb0"


def levels_of(text: str):
    """Spinal levels named in a record's root text: ranges ("C5-C6", "T7-T12, L1", "C8-T11"), words ("thoracic dorsal rami").
    Returns (motor levels, proprioceptive-only levels, cranial nerves)."""
    motor, prop, cn = [], [], []
    for part in re.split(r"\s\+\s", text):
        outside = re.sub(r"\([^)]*\)", " ", part)
        for c in re.findall(r"CN\s*(XII|XI|IX|X|VII|VI|V\d?|IV|III)", outside):
            cn.append("CN " + c)
        toks = outside if re.search(r"[CTLS]\d", outside) else part
        found = []
        for a, b in re.findall(r"\b([CTLS]\d{1,2})(?:\s*-\s*([CTLS]?\d{1,2}))?", toks):
            if a not in ORDER:
                continue
            if b:
                b = b if b[0].isalpha() else a[0] + b
                if b in ORDER and ORDER.index(b) >= ORDER.index(a):
                    found += ORDER[ORDER.index(a):ORDER.index(b) + 1]
                    continue
            found.append(a)
        if not found and "dorsal rami" in part:
            if "thoracic" in part:
                found = [f"T{i}" for i in range(1, 13)]
            elif "cervical" in part:
                found = [f"C{i}" for i in range(1, 9)]
        if re.search(r"propriocep|sensory", part, re.I):
            prop += found
        else:
            motor += found
    uniq = lambda L: sorted(set(L), key=ORDER.index)
    return uniq(motor), uniq(prop), list(dict.fromkeys(cn))


# ------------------------------------------------------------------------------------------------ regions (owner's list + limbs)
REGIONS = [
    ("face", "Face", "פנים", True), ("neck", "Neck", "צוואר", True), ("shoulder", "Shoulder girdle", "חגורת הכתף", True),
    ("upper_back", "Upper posterior trunk", "גב עליון", True), ("intercostal", "Intercostal muscles", "שרירי בין הצלעות", True),
    ("diaphragm", "Diaphragm", "סרעפת", True), ("abdomen", "Abdominal wall", "דופן הבטן", True),
    ("posterior_pelvis", "Posterior pelvis", "אגן אחורי", True), ("internal_pelvis", "Internal pelvis / pelvic floor", "אגן פנימי / רצפת האגן", True),
    ("bladder", "Urinary bladder", "שלפוחית השתן", True), ("sole", "Sole of the foot", "כף הרגל (סוליה)", True),
    ("upper_limb", "Upper limb", "גפה עליונה", False), ("lower_limb", "Lower limb", "גפה תחתונה", False),
]
# the Q322 records, placed in the owner's regions where they belong (the rest stay in their limb)
Q322_REGION = {"subscapularis": "shoulder", "teres_major": "shoulder", "pectoralis_major": "shoulder", "pectoralis_minor": "shoulder",
               "latissimus_dorsi": "shoulder", "piriformis": "posterior_pelvis", "flexor_digitorum_brevis": "sole",
               "flexor_hallucis_brevis": "sole", "psoas_major": "abdomen"}

R = "repo_textbook"
X = "textbook_recalled"
# Q521: the root a source names as the MAIN (dominant / key-muscle) root of a muscle; shown next to the adopted range, never merged into it
LEV = "Levin et al. 1996 (surgically proven single-root cervical lesions, EMG): "
MAIN = {
    "deltoid": [{"src": "levin1996", "levels": ["C5"], "note": LEV + "deltoid in the C5 pattern", "main": True}],
    "supraspinatus": [{"src": "levin1996", "levels": ["C5"], "note": LEV + "spinati in the C5 pattern", "main": True}],
    "infraspinatus": [{"src": "levin1996", "levels": ["C5"], "note": LEV + "spinati in the C5 pattern", "main": True}],
    "anconeus": [{"src": "levin1996", "levels": ["C7"], "note": LEV + "anconeus in the C7 pattern", "main": True}],
    "abductor_digiti_minimi_hand": [{"src": "isncsci2019m", "levels": ["T1"], "note": "ISNCSCI key muscle group for T1: finger abductors (little finger)", "main": True},
                                    {"src": "levin1996", "levels": ["C8"], "note": LEV + "abductor digiti minimi in the C8 pattern", "main": True}],
    "gluteus_maximus": [{"src": "phillips1991", "levels": ["S1"], "note": "Phillips & Park 1991 (ventral-root stimulation L2-S2): major root S1; each muscle had 3 or more roots", "main": True}],
}
# key, display name, Hebrew (or ""), region, page structure bases (side suffix added), repo record id (or None), override
ROWS = [
    # ---- face (facial nerve branches, trigeminal motor, eye and tongue muscles)
    ("frontalis", "Frontalis (occipitofrontalis, frontal belly)", "שריר המצח", "face", ["frontalis"], "occipitofrontalis", {}),
    ("occipitalis", "Occipitalis (occipitofrontalis, occipital belly)", "שריר העורף (הבטן העורפית)", "face", ["zan_occipitalis_muscle"], None,
     dict(nerve=["facial_n_posterior_auricular_branch"], roots="CN VII", src=X, note="Posterior auricular branch of the facial nerve (the repo record names only the temporal branch, for the frontal belly).")),
    ("temporoparietalis", "Temporoparietalis", "", "face", ["zan_temporoparietalis_muscle"], None, dict(nerve=["facial_n_temporal_branch"], roots="CN VII", src=X)),
    ("procerus", "Procerus", "", "face", ["procerus"], "procerus", {}),
    ("corrugator_supercilii", "Corrugator supercilii", "", "face", ["zan_corrugator_supercilii"], None, dict(nerve=["facial_n_temporal_branch"], roots="CN VII", src=X)),
    ("orbicularis_oculi", "Orbicularis oculi", "השריר הטבעתי של העין", "face", ["orbicularis_oculi"], "orbicularis_oculi", {}),
    ("nasalis", "Nasalis", "", "face", ["nasalis"], "nasalis", {}),
    ("depressor_septi_nasi", "Depressor septi nasi", "", "face", ["depressor_septi_nasi"], "depressor_septi_nasi", {}),
    ("levator_labii_superioris", "Levator labii superioris", "", "face", ["levator_labii_superioris"], "levator_labii_superioris", {}),
    ("levator_labii_superioris_alaeque_nasi", "Levator labii superioris alaeque nasi (levator nasolabialis)", "", "face", ["zan_levator_nasolabialis"], None,
     dict(nerve=["facial_n_zygomatic_branch", "facial_n_buccal_branch"], roots="CN VII", src=X)),
    ("zygomaticus_major", "Zygomaticus major", "השריר הזיגומטי הגדול", "face", ["zygomaticus_major"], "zygomaticus_major", {}),
    ("zygomaticus_minor", "Zygomaticus minor", "השריר הזיגומטי הקטן", "face", ["zygomaticus_minor"], "zygomaticus_minor", {}),
    ("levator_anguli_oris", "Levator anguli oris", "", "face", ["levator_anguli_oris"], "levator_anguli_oris", {}),
    ("risorius", "Risorius", "", "face", ["risorius"], "risorius", {}),
    ("buccinator", "Buccinator", "שריר הלחי", "face", ["zan_bucinator"], "buccinator", {}),
    ("orbicularis_oris", "Orbicularis oris", "השריר הטבעתי של הפה", "face", ["orbicularis_oris"], "orbicularis_oris", {}),
    ("depressor_anguli_oris", "Depressor anguli oris", "", "face", ["depressor_anguli_oris"], "depressor_anguli_oris", {}),
    ("depressor_labii_inferioris", "Depressor labii inferioris", "", "face", ["depressor_labii_inferioris"], "depressor_labii_inferioris", {}),
    ("mentalis", "Mentalis", "", "face", ["mentalis"], "mentalis", {}),
    ("masseter", "Masseter", "שריר הלעיסה (מסטר)", "face", ["masseter"], "masseter", {}),
    ("temporalis", "Temporalis", "שריר הרקה", "face", ["zan_temporalis_muscle"], "temporalis", {}),
    ("medial_pterygoid", "Medial pterygoid", "", "face", ["medial_pterygoid"], "medial_pterygoid", {}),
    ("lateral_pterygoid", "Lateral pterygoid", "", "face", ["lateral_pterygoid"], "lateral_pterygoid", {}),
    ("levator_palpebrae_superioris", "Levator palpebrae superioris", "מרים העפעף העליון", "face", ["levator_palpebrae_superioris"], "levator_palpebrae_superioris", {}),
    ("superior_rectus", "Superior rectus", "", "face", ["superior_rectus"], "superior_rectus", {}),
    ("inferior_rectus", "Inferior rectus", "", "face", ["inferior_rectus"], "inferior_rectus", {}),
    ("medial_rectus", "Medial rectus", "", "face", ["medial_rectus"], "medial_rectus", {}),
    ("lateral_rectus", "Lateral rectus", "", "face", ["lateral_rectus"], "lateral_rectus", {}),
    ("superior_oblique", "Superior oblique", "", "face", ["superior_oblique"], "superior_oblique", {}),
    ("inferior_oblique", "Inferior oblique", "", "face", ["inferior_oblique"], "inferior_oblique", {}),
    ("tarsal_muscles", "Superior / inferior tarsal muscle (smooth)", "", "face", ["zan_superior_tarsus", "zan_inferior_tarsus"], None,
     dict(nerve=["superior_cervical_ganglion_l", "superior_cervical_ganglion_r"], roots="", kind="autonomic", src=X,
          autonomic={"sympathetic": "postganglionic fibres from the superior cervical ganglion", "parasympathetic": None},
          note="Smooth muscle: sympathetic supply only. No segmental (preganglionic) level is stated in the records this project holds, so no root is given.")),
    ("stapedius", "Stapedius", "", "face", ["oa_stapedius"], "stapedius", {}),
    ("genioglossus", "Genioglossus", "", "face", ["genioglossus"], "genioglossus", {}),
    ("hyoglossus", "Hyoglossus", "", "face", ["hyoglossus"], "hyoglossus", {}),
    # ---- neck
    ("platysma", "Platysma", "פלטיסמה", "neck", ["platysma"], "platysma", {}),
    ("sternocleidomastoid", "Sternocleidomastoid", "שריר הסטרנוקלידומסטואיד", "neck", ["sternocleidomastoid"], "sternocleidomastoid", {}),
    ("digastric", "Digastric", "", "neck", ["digastric"], "digastric", {}),
    ("mylohyoid", "Mylohyoid", "", "neck", ["mylohyoid"], "mylohyoid", {}),
    ("stylohyoid", "Stylohyoid", "", "neck", ["stylohyoid"], "stylohyoid", {}),
    ("geniohyoid", "Geniohyoid", "", "neck", ["geniohyoid"], "geniohyoid", {}),
    ("omohyoid", "Omohyoid", "", "neck", ["omohyoid"], "omohyoid", {}),
    ("sternohyoid", "Sternohyoid", "", "neck", ["sternohyoid"], "sternohyoid", {}),
    ("sternothyroid", "Sternothyroid", "", "neck", ["sternothyroid"], "sternothyroid", {}),
    ("thyrohyoid", "Thyrohyoid", "", "neck", ["thyrohyoid"], "thyrohyoid", {}),
    ("scalenus_anterior", "Anterior scalene", "הסקלנוס הקדמי", "neck", ["scalenus_anterior"], "scalenus_anterior", dict(nerve=["cervical_plexus_to_scalenes_and_prevertebrals", "brachial_roots_to_scalenes_and_longus_colli"])),   # Q517: C4 cervical + C5-C6 brachial roots
    ("scalenus_medius", "Middle scalene", "הסקלנוס האמצעי", "neck", ["scalenus_medius"], "scalenus_medius", dict(nerve=["cervical_plexus_to_scalenes_and_prevertebrals", "brachial_roots_to_scalenes_and_longus_colli"])),
    ("scalenus_posterior", "Posterior scalene", "הסקלנוס האחורי", "neck", ["scalenus_posterior"], "scalenus_posterior", dict(nerve=["brachial_roots_to_scalenes_and_longus_colli"])),   # Q517: C6-C8 = brachial roots only
    ("longus_colli", "Longus colli", "", "neck", ["longus_colli"], "longus_colli", dict(nerve=["cervical_plexus_to_scalenes_and_prevertebrals", "brachial_roots_to_scalenes_and_longus_colli"])),
    ("longus_capitis", "Longus capitis", "", "neck", ["longus_capitis"], "longus_capitis", {}),
    ("rectus_capitis_anterior", "Rectus capitis anterior", "", "neck", ["rectus_capitis_anterior"], "rectus_capitis_anterior", {}),
    ("rectus_capitis_lateralis", "Rectus capitis lateralis", "", "neck", ["rectus_capitis_lateralis"], "rectus_capitis_lateralis", {}),
    ("rectus_capitis_posterior_major", "Rectus capitis posterior major", "", "neck", ["rectus_capitis_posterior_major"], "rectus_capitis_posterior_major", {}),
    ("rectus_capitis_posterior_minor", "Rectus capitis posterior minor", "", "neck", ["rectus_capitis_posterior_minor"], "rectus_capitis_posterior_minor", {}),
    ("obliquus_capitis_superior", "Obliquus capitis superior", "", "neck", ["obliquus_capitis_superior"], "obliquus_capitis_superior", {}),
    ("obliquus_capitis_inferior", "Obliquus capitis inferior", "", "neck", ["obliquus_capitis_inferior"], "obliquus_capitis_inferior", {}),
    ("splenius_capitis", "Splenius capitis", "", "neck", ["splenius_capitis"], "splenius_capitis", {}),
    ("splenius_cervicis", "Splenius cervicis (colli)", "", "neck", ["zan_splenius_colli_muscle"], "splenius_cervicis", {}),
    ("semispinalis_cervicis", "Semispinalis cervicis (colli)", "", "neck", ["zan_semispinalis_colli_muscle"], "semispinalis_cervicis",
     dict(roots="C2-C8, segmental (medial branches of the cervical dorsal rami)", src=X,   # Q533: 'cervical dorsal rami' was read as C1-C8
          note="Q533: the C1 dorsal ramus is the suboccipital nerve (suboccipital muscles); it does not reach semispinalis cervicis. The repo text 'cervical dorsal rami (medial branches)' was read as C1-C8 (textbook, recalled / unverified).")),
    ("longissimus_capitis_cervicis", "Longissimus capitis / cervicis", "", "neck", ["zan_longissimus_capitis_muscle", "zan_longissimus_colli_muscle"], "longissimus",
     dict(roots="C2-T5, segmental (dorsal rami, lateral branches)", src=X, rule=True,   # Q521: the note promised the upper levels, the data took all of C1-L5
          note="Q521, rule-based: the segments its attachments span (longissimus capitis / cervicis: transverse processes T1-T5 and articular processes C4-C7 to the mastoid and C2-C6), dorsal rami of those levels (textbook, recalled). The repo record is the whole longissimus (C1-L5).")),
    ("iliocostalis_cervicis", "Iliocostalis cervicis (colli)", "", "neck", ["zan_iliocostalis_colli_muscle"], "iliocostalis",
     dict(roots="C4-T6, segmental (dorsal rami, lateral branches)", src=X, rule=True,   # Q521: as longissimus capitis / cervicis
          note="Q521, rule-based: the segments its attachments span (ribs 3-6 to the transverse processes of C4-C6), dorsal rami of those levels (textbook, recalled). The repo record is the whole iliocostalis (C4-L1).")),
    ("spinalis_cervicis", "Spinalis cervicis (colli)", "", "neck", ["zan_spinalis_colli_muscle"], "spinalis",
     dict(roots="C2-T2, segmental (dorsal rami)", src=X, rule=True,   # Q521: was grey ("no level in source")
          note="Q521, rule-based: the segments its attachments span (spinous processes C7-T2 and the nuchal ligament to C2-C4), dorsal rami of those levels (textbook, recalled). The repo record names no level range.")),
    ("superior_pharyngeal_constrictor", "Superior pharyngeal constrictor", "", "neck", ["superior_pharyngeal_constrictor"], "superior_pharyngeal_constrictor", {}),
    ("middle_pharyngeal_constrictor", "Middle pharyngeal constrictor", "", "neck", ["middle_pharyngeal_constrictor"], "middle_pharyngeal_constrictor", {}),
    ("inferior_pharyngeal_constrictor", "Inferior pharyngeal constrictor", "", "neck", ["inferior_pharyngeal_constrictor"], "inferior_pharyngeal_constrictor", {}),
    ("stylopharyngeus", "Stylopharyngeus", "", "neck", ["stylopharyngeus"], "stylopharyngeus", {}),
    ("palatopharyngeus", "Palatopharyngeus", "", "neck", ["palatopharyngeus"], "palatopharyngeus", {}),
    ("cricothyroid", "Cricothyroid", "", "neck", ["cricothyroid"], "cricothyroid", {}),
    ("transverse_arytenoid", "Transverse arytenoid", "", "neck", ["transverse_arytenoid"], "transverse_arytenoid", dict(nerve=["vagus_n_recurrent_laryngeal_branch_l", "vagus_n_recurrent_laryngeal_branch_r"], note="Q521: unpaired muscle: both recurrent laryngeal nn. (the repo record names the right only).")),
    ("oblique_arytenoid", "Oblique arytenoid (ary-epiglottic part)", "", "neck", ["zan_ary_epiglottic_part_of_oblique_arytenoid_muscle"], "oblique_arytenoid", dict(nerve=["vagus_n_recurrent_laryngeal_branch_l", "vagus_n_recurrent_laryngeal_branch_r"], note="Q521: recurrent laryngeal n. of its own side (the repo record names one side only); the page card shows the side clicked.")),
    ("thyroarytenoid", "Thyro-arytenoid (external and thyro-epiglottic parts)", "", "neck",
     ["zan_external_part_of_thyro_arytenoid_muscle", "zan_thyro_epiglottic_part_of_thyro_arytenoid_muscle"], "thyroarytenoid", dict(nerve=["vagus_n_recurrent_laryngeal_branch_l", "vagus_n_recurrent_laryngeal_branch_r"], note="Q521: recurrent laryngeal n. of its own side (the repo record names one side only); the page card shows the side clicked.")),
    ("lateral_cricoarytenoid", "Lateral crico-arytenoid", "", "neck", ["zan_lateral_crico_arytenoid_muscle"], "lateral_cricoarytenoid", dict(nerve=["vagus_n_recurrent_laryngeal_branch_l", "vagus_n_recurrent_laryngeal_branch_r"], note="Q521: recurrent laryngeal n. of its own side (the repo record names one side only); the page card shows the side clicked.")),
    ("posterior_cricoarytenoid", "Posterior crico-arytenoid", "", "neck", ["zan_posterior_crico_arytenoid_muscle"], "posterior_cricoarytenoid", dict(nerve=["vagus_n_recurrent_laryngeal_branch_l", "vagus_n_recurrent_laryngeal_branch_r"], note="Q521: recurrent laryngeal n. of its own side (the repo record names one side only); the page card shows the side clicked.")),
    # ---- shoulder girdle
    ("deltoid", "Deltoid", "שריר הדלתא", "shoulder", ["zan_clavicular_part_of_deltoid_muscle", "zan_acromial_part_of_deltoid_muscle", "zan_scapular_spinal_part_of_deltoid_muscle"], "deltoid", {}),
    ("supraspinatus", "Supraspinatus", "שריר על-הקוץ", "shoulder", ["supraspinatus"], "supraspinatus", {}),
    ("infraspinatus", "Infraspinatus", "שריר תת-הקוץ", "shoulder", ["infraspinatus"], "infraspinatus", {}),
    ("teres_minor", "Teres minor", "השריר העגול הקטן", "shoulder", ["teres_minor"], "teres_minor", {}),
    ("subclavius", "Subclavius", "שריר תת-הבריח", "shoulder", ["subclavius"], "subclavius", {}),
    ("serratus_anterior", "Serratus anterior", "השריר המשורי הקדמי", "shoulder", ["serratus_anterior"], "serratus_anterior", {}),
    ("coracobrachialis", "Coracobrachialis", "", "shoulder", ["coracobrachialis"], "coracobrachialis", {}),
    # ---- upper posterior trunk
    ("trapezius", "Trapezius", "שריר הטרפז", "upper_back", ["trapezius"], "trapezius", {}),
    ("rhomboid_major", "Rhomboid major", "המעוין הגדול", "upper_back", ["rhomboid_major"], "rhomboid_major", {}),
    ("rhomboid_minor", "Rhomboid minor", "המעוין הקטן", "upper_back", ["rhomboid_minor"], "rhomboid_minor", {}),
    ("levator_scapulae", "Levator scapulae", "מרים השכמה", "upper_back", ["levator_scapulae"], "levator_scapulae", {}),
    ("serratus_posterior_superior", "Serratus posterior superior", "", "upper_back", ["serratus_posterior_superior"], "serratus_posterior_superior", {}),
    ("serratus_posterior_inferior", "Serratus posterior inferior", "", "upper_back", ["serratus_posterior_inferior"], "serratus_posterior_inferior", {}),
    ("iliocostalis", "Iliocostalis (erector spinae)", "זוקף הגו – איליוקוסטליס", "upper_back", ["iliocostalis"], "iliocostalis",
     dict(roots="T1-L4, segmental (dorsal rami, lateral branches)", src=["bogduk1982", X],   # Q521: C4-L1 put cervical bands on the thoracolumbar mesh and left out L2-L4
          note="Q521: this mesh is iliocostalis thoracis + lumborum (the cervical part is a mesh of its own). Lumbar part: lateral branches of the L1-L4 dorsal rami (Bogduk et al. 1982); thoracic part: thoracic dorsal rami (textbook, recalled). The repo record is C4-L1.")),
    ("longissimus", "Longissimus (erector spinae)", "זוקף הגו – לונגיסימוס", "upper_back", ["longissimus"], "longissimus",
     dict(roots="T1-L5, segmental (dorsal rami, intermediate branches)", src=["bogduk1982", X],   # Q521: the capitis / cervicis parts are a mesh of their own
          note="Q521: this mesh is longissimus thoracis (the capitis / cervicis parts are a mesh of their own). Lumbar fascicles: intermediate branches of the L1-L5 dorsal rami (Bogduk et al. 1982); thoracic: thoracic dorsal rami (textbook, recalled). The repo record is the whole longissimus, C1-L5.")),
    ("spinalis", "Spinalis (erector spinae)", "זוקף הגו – ספינליס", "upper_back", ["spinalis"], "spinalis",
     dict(roots="T1-T12, segmental (thoracic dorsal rami)", src=X, rule=True,   # Q521: was grey ("no level in source")
          note="Q521, rule-based: spinalis thoracis, thoracic dorsal rami (textbook, recalled); the repo record names no level range.")),
    ("semispinalis_thoracis", "Semispinalis thoracis", "", "upper_back", ["semispinalis_thoracis"], "semispinalis_thoracis", {}),
    ("multifidus", "Multifidus", "מולטיפידוס", "upper_back", ["multifidus"], "multifidus", {}),
    ("rotatores", "Rotatores", "", "upper_back", ["rotatores"], "rotatores", {}),
    ("interspinales", "Interspinales", "", "upper_back", ["interspinales"], "interspinales",
     dict(roots="C2-T1, T11-L5 (medial branches of the posterior rami; segmental)", src=X, fill=False,   # Q521: was grey; cervical and lumbar pairs only
          note="Q521: interspinales are paired in the cervical (C2-T1) and lumbar (T11-L5) regions and mostly absent in the mid-thoracic spine; each pair takes its own segment's dorsal ramus (textbook, recalled).")),
    ("levatores_costarum", "Levatores costarum", "", "upper_back", ["levatores_costarum"], "levatores_costarum", {}),
    ("intertransversarii_lumborum", "Lateral intertransversarii lumborum (dorsal and ventral parts)", "", "upper_back",
     ["zan_dorsal_parts_of_lateral_intertransversarii_lumborum_muscles", "zan_ventral_parts_of_lateral_intertransversarii_lumborum_muscles"], "intertransversarii",
     dict(nerve=["lumbar_root_L1", "lumbar_root_L2", "lumbar_root_L3", "lumbar_root_L4"], roots="L1-L4, segmental (lumbar ventral rami)", src=X,
          note="Q521: the LATERAL lumbar intertransversarii (both parts) take the lumbar ventral rami; only the medial ones take dorsal rami. The repo record is all intertransversarii, and its words gave C1-C8 (textbook, recalled).")),
    # ---- intercostal
    ("external_intercostals", "External intercostal muscles", "שרירי בין הצלעות החיצוניים", "intercostal", ["zan_external_intercostal_muscles"], "external_intercostals", {}),
    ("internal_intercostals", "Internal intercostal muscles", "שרירי בין הצלעות הפנימיים", "intercostal", ["zan_internal_intercostal_muscles"], "internal_intercostals", {}),
    ("innermost_intercostals", "Innermost intercostal muscles", "שרירי בין הצלעות הפנימיים ביותר", "intercostal", ["zan_innermost_intercostal_muscles"], "innermost_intercostals", {}),
    ("transversus_thoracis", "Transversus thoracis", "", "intercostal", ["transversus_thoracis"], "transversus_thoracis",
     dict(nerve=["intercostal_n_t%d_muscular" % i for i in range(2, 7)], roots="T2-T6, segmental (intercostal nn.)", src=X,   # Q521: was grey ("adjacent intercostal nerves")
          note="Q521: intercostal nn. T2-T6, the spaces its slips lie in (Moore, recalled). The repo record says only 'adjacent intercostal nerves'.")),
    # ---- diaphragm
    ("diaphragm", "Diaphragm", "סרעפת", "diaphragm", ["diaphragm"], "diaphragm", {}),
    # ---- abdominal wall
    ("rectus_abdominis", "Rectus abdominis", "שריר הבטן הישר", "abdomen", ["rectus_abdominis"], "rectus_abdominis", {}),
    ("external_oblique", "External oblique", "האלכסוני החיצוני של הבטן", "abdomen", ["external_oblique"], "external_oblique", {}),
    ("internal_oblique", "Internal oblique", "האלכסוני הפנימי של הבטן", "abdomen", ["internal_oblique"], "internal_oblique", {}),
    ("transversus_abdominis", "Transversus abdominis", "שריר הבטן הרוחבי", "abdomen", ["transversus_abdominis"], "transversus_abdominis",
     dict(nerve=["subcostal_n_abdominal_wall_muscular"] + ["thoracoabdominal_n_t%d_abdominal_wall_muscular" % i for i in (10, 11, 7, 8, 9)] + ["iliohypogastric_n", "ilioinguinal_n"],
          note="Q521: the L1 fibres (iliohypogastric + ilioinguinal nn.) were in the roots but not in the nerve list; added as for internal oblique (textbook).")),
    ("pyramidalis", "Pyramidalis", "", "abdomen", ["pyramidalis"], "pyramidalis", {}),
    ("quadratus_lumborum", "Quadratus lumborum", "השריר המרובע של המותן", "abdomen", ["quadratus_lumborum"], "quadratus_lumborum", {}),
    ("psoas_minor", "Psoas minor", "", "abdomen", ["psoas_minor"], None, dict(nerve=["lumbar_root_L1"], roots="L1", src=X, note="Ventral ramus of L1 (lumbar plexus, direct).")),
    # ---- posterior pelvis
    ("gluteus_maximus", "Gluteus maximus", "שריר העכוז הגדול", "posterior_pelvis", ["gluteus_maximus"], "gluteus_maximus", {}),
    ("gluteus_medius", "Gluteus medius", "שריר העכוז האמצעי", "posterior_pelvis", ["gluteus_medius"], "gluteus_medius", {}),
    ("gluteus_minimus", "Gluteus minimus", "שריר העכוז הקטן", "posterior_pelvis", ["gluteus_minimus"], "gluteus_minimus", {}),
    ("tensor_fasciae_latae", "Tensor fasciae latae", "מותח רחבת הירך", "posterior_pelvis", ["tensor_fasciae_latae"], "tensor_fasciae_latae", {}),
    ("obturator_internus", "Obturator internus", "החוסם הפנימי", "posterior_pelvis", ["obturator_internus"], "obturator_internus", {}),
    ("obturator_externus", "Obturator externus", "החוסם החיצוני", "posterior_pelvis", ["obturator_externus"], "obturator_externus", {}),
    ("gemellus_superior", "Superior gemellus", "התאום העליון", "posterior_pelvis", ["gemellus_superior"], "gemellus_superior", {}),
    ("gemellus_inferior", "Inferior gemellus", "התאום התחתון", "posterior_pelvis", ["gemellus_inferior"], "gemellus_inferior", {}),
    ("quadratus_femoris", "Quadratus femoris", "השריר המרובע של הירך", "posterior_pelvis", ["quadratus_femoris"], "quadratus_femoris", {}),
    # ---- internal pelvis / pelvic floor / perineum
    ("levator_ani", "Levator ani (iliococcygeus, pubococcygeus, puboanalis)", "מרים פי הטבעת", "internal_pelvis",
     # Q539: without the meshes levator_ani_l / _r, which are the tendinous arch; roots S3-S5 (was S2-S4), the nerve first, the pudendal n. as contested
     ["zan_iliococcygeus_muscle", "zan_pubococcygeus_muscle", "zan_pubo_analis_muscle"], "levator_ani",
     dict(nerve=["nerve_to_levator_ani", "sacral_root_S3", "sacral_root_S4", "pudendal_n"], roots="S3-S5 (nerve to levator ani)",
          src=["barber2002", "loukas2016"],
          note="The nerve to levator ani (S3-S5) usually runs on the upper surface (on the lower one in 42 % of 200 sides, Loukas 2016). It supplied iliococcygeus, pubococcygeus and puborectalis in 12 female cadavers, from S4 alone in 30 %, S3-S4 in 40 %, S4-S5 in 30 %"
               " (Barber 2002); in 200 sides it came from S4-S5 in 50 %, S5 in 19 %, S4 in 16 %, S3-S4 in 11 %, S3-S5 in 4 % (Loukas 2016). The pudendal supply from below is contested: found in none of 12 cadavers (Barber 2002);"
               " the main supply of pubococcygeus and puborectalis in 13 of 17, while iliococcygeus had direct S3 / S4 branches as its main supply in 11 of 17 (Grigorescu 2008, doi 10.1007/s00192-007-0395-8); a part of the supply in 10 of 18 fetal"
               " half-pelves (Wallner 2008, doi 10.1016/j.eururo.2007.11.015). Abstracts opened, not the full papers. The puboanal part is read with pubococcygeus (our reading). The pages have no puborectalis mesh.")),
    ("coccygeus", "Coccygeus (ischiococcygeus)", "שריר העוקץ", "internal_pelvis", ["coccygeus"], "coccygeus", dict(nerve=["sacral_root_S3", "sacral_root_S4", "nerve_to_levator_ani"],
     roots="S3-S5 (ventral rami S3-S4 and S4-S5; the sources differ)", src=["repo_textbook", X],   # Q533: roots S4-S5 under nerves S3 / S4 were inconsistent
     note="Q533: Gray's gives the ventral rami of S3-S4, Moore (the repo record) S4-S5 (both recalled / unverified). Dissection: branches of S3 and/or S4 enter coccygeus in 94 % of 14 female cadavers (Florian-Rodriguez et al. 2016, doi 10.1016/j.ajog.2016.06.025); nerves from S3, S4, S5 cross it in 21 (Roshanravan et al. 2007, doi 10.1016/j.ajog.2007.08.061). Adopted = S3-S5.")),
    ("external_anal_sphincter", "External anal sphincter", "הסוגר החיצוני של פי הטבעת", "internal_pelvis", ["external_anal_sphincter", "external_anal_sphincter_ct_vhf"], "external_anal_sphincter", {}),
    ("bulbospongiosus", "Bulbospongiosus", "", "internal_pelvis", ["bulbospongiosus_cvh"], "bulbospongiosus", {}),
    ("ischiocavernosus", "Ischiocavernosus", "", "internal_pelvis", ["ischiocavernosus_cvh"], "ischiocavernosus", {}),
    ("superficial_transverse_perineal", "Superficial transverse perineal", "", "internal_pelvis", ["superficial_transverse_perineal_cvh"], "superficial_transverse_perineal", {}),
    ("deep_transverse_perineal", "Deep transverse perineal", "", "internal_pelvis", ["deep_perineal_muscle_cvh"], "deep_transverse_perineal", {}),
    ("external_urethral_sphincter", "External urethral sphincter (with compressor urethrae, urethrovaginal sphincter)", "הסוגר החיצוני של השופכה", "internal_pelvis",
     ["urethral_sphincter_cvh", "urethral_sphincter_raphe_cvh", "urethral_compressor_cvh", "urethrovaginal_sphincter_cvh"], None,
     dict(nerve=["pudendal_n"], roots="S2-S4", src=X, note="Perineal branch of the pudendal nerve (somatic, voluntary).")),
    # ---- urinary bladder (autonomic)
    ("urinary_bladder", "Urinary bladder (detrusor, smooth muscle)", "שלפוחית השתן", "bladder", ["urinary_bladder", "zan_urinary_bladder"], None,
     dict(one_of=True, nerve=["inferior_hypogastric_plexus_l", "inferior_hypogastric_plexus_r"], roots="", kind="autonomic", src=X,
          autonomic={"sympathetic": "T11-L2 (lumbar splanchnic nerves -> superior / inferior hypogastric plexus); sources give T10-L2 to T12-L2",
                     "parasympathetic": "S2-S4 (pelvic splanchnic nerves -> inferior hypogastric (vesical) plexus): contracts the detrusor",
                     "somatic": "External urethral sphincter: pudendal nerve S2-S4 (its own record)",
                     "sympathetic_levels": ["T11", "T12", "L1", "L2"], "parasympathetic_levels": ["S2", "S3", "S4"]},
          note="Smooth muscle: autonomic, not a myotome. The levels are those of the preganglionic neurons; the colour key shows them as autonomic.")),
    # ---- sole of the foot (and the dorsum of the foot)
    ("abductor_hallucis", "Abductor hallucis", "מרחיק הבוהן", "sole", ["abductor_hallucis"], "abductor_hallucis", {}),
    ("abductor_digiti_minimi_foot", "Abductor digiti minimi (foot)", "מרחיק הזרת (כף רגל)", "sole", ["abductor_digiti_minimi_foot"], "abductor_digiti_minimi_foot", {}),
    ("quadratus_plantae", "Quadratus plantae", "מרובע כף הרגל", "sole", ["quadratus_plantae"], "quadratus_plantae", {}),
    ("lumbricals_foot", "Lumbricals (foot)", "שרירי התולעת (כף רגל)", "sole", ["zan_lumbrical_muscles_of_foot"], "lumbricals_foot",
     dict(nerve=["medial_plantar_n_muscular_branches"],   # Q533: the only mesh lies between the 1st and 2nd metatarsals = 1st lumbrical (Q480 'l1')
          note="Q533: this page's mesh is the 1st lumbrical only (it lies between the 1st and 2nd metatarsals): medial plantar n. Lumbricals 2-4 (lateral plantar n., deep branch) have no mesh here, so the lateral plantar chip no longer marks it.")),
    ("adductor_hallucis", "Adductor hallucis", "מקרב הבוהן", "sole", ["adductor_hallucis"], "adductor_hallucis", {}),
    ("flexor_digiti_minimi_brevis_foot", "Flexor digiti minimi brevis (foot)", "", "sole", ["flexor_digiti_minimi_brevis_foot"], "flexor_digiti_minimi_brevis_foot", {}),
    ("opponens_digiti_minimi_foot", "Opponens digiti minimi (foot)", "", "sole", ["opponens_digiti_minimi_foot"], None,
     dict(nerve=["lateral_plantar_n"], roots="S1-S3", src=X, note="Inconstant slip of flexor digiti minimi brevis; lateral plantar nerve as that muscle (registry roots S1-S3).")),
    ("plantar_interossei", "Plantar interossei", "שרירי בין העצמות הכפיים", "sole", ["plantar_interossei"], "plantar_interossei", {}),
    ("dorsal_interossei_foot", "Dorsal interossei (foot)", "שרירי בין העצמות הגביים (כף רגל)", "sole", ["dorsal_interossei_foot"], "dorsal_interossei_foot", {}),
    ("extensor_digitorum_brevis", "Extensor digitorum brevis", "", "lower_limb", ["extensor_digitorum_brevis"], "extensor_digitorum_brevis",
     dict(roots="L5-S1", src=X, note="Q521: deep fibular n. (L5, S1) as Moore (recalled). The repo record's S1-S2 lies outside the roots of its own nerve (deep fibular n., L4-S1 in the registry); Gray's for Students gives S1-S2.")),
    ("extensor_hallucis_brevis", "Extensor hallucis brevis", "", "lower_limb", ["extensor_hallucis_brevis"], "extensor_hallucis_brevis",
     dict(roots="L5-S1", src=X, note="Q521: deep fibular n. (L5, S1) as Moore (recalled). The repo record's S1-S2 lies outside the roots of its own nerve (deep fibular n., L4-S1 in the registry); Gray's for Students gives S1-S2.")),
    # ---- the remaining limb muscles
    ("anconeus", "Anconeus", "", "upper_limb", ["anconeus"], "anconeus", {}),
    ("supinator", "Supinator", "", "upper_limb", ["supinator"], "supinator", dict(page_nerves=["zan_posterior_interosseous_nerve_of_forearm"])),   # Q541: that mesh marked the extensors but not supinator
    ("abductor_digiti_minimi_hand", "Abductor digiti minimi (hand)", "", "upper_limb", ["abductor_digiti_minimi_hand"], "abductor_digiti_minimi_hand", {}),
    ("flexor_digiti_minimi_brevis_hand", "Flexor digiti minimi brevis (hand)", "", "upper_limb", ["flexor_digiti_minimi_brevis_hand"], "flexor_digiti_minimi_brevis_hand", {}),
    ("opponens_digiti_minimi", "Opponens digiti minimi (hand)", "", "upper_limb", ["opponens_digiti_minimi"], "opponens_digiti_minimi", {}),
    ("pectineus", "Pectineus", "", "lower_limb", ["pectineus"], "pectineus", {}),
    ("adductor_minimus", "Adductor minimus (upper part of adductor magnus)", "", "lower_limb", ["zan_adductor_minimus"], None,
     dict(nerve=["obturator_n_posterior_division"], roots="L2-L4", src=X, note="As the adductor part of adductor magnus (obturator nerve, posterior division; registry L2-L4).")),
    ("plantaris", "Plantaris", "", "lower_limb", ["plantaris"], "plantaris",
     dict(roots="S1-S2", src=X, note="Q521: tibial n. (S1, S2) as Moore / Gray's for Students and the registry's branch to plantaris (recalled). The repo muscle record has L4-S1; clinical tables that include L4-L5 are the minority.")),
    ("popliteus", "Popliteus", "", "lower_limb", ["popliteus"], "popliteus", {}),
    ("fibularis_tertius", "Fibularis tertius", "", "lower_limb", ["fibularis_tertius"], "fibularis_tertius", {}),
]
NOT_MUSCLE = {"zan_common_tendinous_ring": "tendinous ring of the extraocular muscles (no muscle fibres)",
              "zan_cruciform_part_of_fibrous_sheath_of_digit_of_hand": "fibrous digital sheath (no muscle fibres)",
              "zan_iliopectineal_arch": "fascial arch (no muscle fibres)",
              "levator_ani": "tendinous arch of levator ani (no muscle fibres; the muscle is iliococcygeus, pubococcygeus and pubo-analis)"}

# ------------------------------------------------------------------------------------------------ plexus hierarchy (textbook)
# tier: root | trunk | division | cord | branch (leaves the plexus) | distal (a named continuation of a branch). Order = the
# standard exit sequence, proximal to distal (Gray's for Students / Moore). Parents may be several (a cord from divisions).
# Q517 (owner 2026-12-30: "the plexus is not correct; improve and make it precise"): audited node by node against the Benes et al.
# brachial-plexus meta-analyses (I-III), Katritsis 1980, Loukas 2016, Mahan 2017 (PLEX_SRC; PMIDs from PubMed). Changes: ansa
# cervicalis split into its superior (C1) and inferior (C2-C3) roots; the C5-C8 muscular branches to the scalenes / longus colli
# (brachial roots, not the cervical plexus); lumbar exit order (femoral before obturator) and the accessory obturator variant;
# the lumbosacral trunk (L4-L5) as the sacral plexus' trunk; S5 / Co1 roots, nerve to levator ani, perforating cutaneous n.,
# coccygeal plexus; plantar roots aligned with the registry; superficial / deep fibular as distal nodes. Notes per node: PLEX_NOTE.
_LST = "lumbosacral_trunk"
PLEX = {
    "cervical": {"label": "Cervical plexus", "he": "מקלעת צווארית", "nodes": [
        *[(f"cervical_plexus_root_C{i}", f"C{i}", "root", [], [f"C{i}"]) for i in range(1, 5)],
        ("cervical_plexus_to_scalenes_and_prevertebrals", "Muscular branches (prevertebral, scalenes; C1-C4)", "branch", ["cervical_plexus_root_C1", "cervical_plexus_root_C2", "cervical_plexus_root_C3", "cervical_plexus_root_C4"], ["C1", "C2", "C3", "C4"]),
        ("ansa_cervicalis_superior_root", "Ansa cervicalis, superior root (C1, with CN XII)", "branch", ["cervical_plexus_root_C1"], ["C1"]),
        ("ansa_cervicalis_inferior_root", "Ansa cervicalis, inferior root (C2-C3)", "branch", ["cervical_plexus_root_C2", "cervical_plexus_root_C3"], ["C2", "C3"]),
        ("ansa_cervicalis_loop", "Ansa cervicalis (loop)", "distal", ["ansa_cervicalis_superior_root", "ansa_cervicalis_inferior_root"], ["C1", "C2", "C3"]),
        ("lesser_occipital_n", "Lesser occipital n.", "branch", ["cervical_plexus_root_C2"], ["C2"]),
        ("great_auricular_n", "Great auricular n.", "branch", ["cervical_plexus_root_C2", "cervical_plexus_root_C3"], ["C2", "C3"]),
        ("transverse_cervical_n", "Transverse cervical n.", "branch", ["cervical_plexus_root_C2", "cervical_plexus_root_C3"], ["C2", "C3"]),
        ("supraclavicular_n", "Supraclavicular nn.", "branch", ["cervical_plexus_root_C3", "cervical_plexus_root_C4"], ["C3", "C4"]),
        ("phrenic_n", "Phrenic n. (C3-C5; C5 from the brachial root)", "branch", ["cervical_plexus_root_C3", "cervical_plexus_root_C4"], ["C3", "C4", "C5"]),
    ]},
    "brachial": {"label": "Brachial plexus", "he": "מקלעת הזרוע", "nodes": [
        *[(f"brachial_root_{r}", r, "root", [], [r]) for r in ("C5", "C6", "C7", "C8", "T1")],
        ("brachial_trunk_superior", "Upper trunk", "trunk", ["brachial_root_C5", "brachial_root_C6"], ["C5", "C6"]),
        ("brachial_trunk_middle", "Middle trunk", "trunk", ["brachial_root_C7"], ["C7"]),
        ("brachial_trunk_inferior", "Lower trunk", "trunk", ["brachial_root_C8", "brachial_root_T1"], ["C8", "T1"]),
        ("brachial_div_superior_ant", "Upper trunk, anterior division", "division", ["brachial_trunk_superior"], ["C5", "C6"]),
        ("brachial_div_middle_ant", "Middle trunk, anterior division", "division", ["brachial_trunk_middle"], ["C7"]),
        ("brachial_div_inferior_ant", "Lower trunk, anterior division", "division", ["brachial_trunk_inferior"], ["C8", "T1"]),
        ("brachial_div_superior_post", "Upper trunk, posterior division", "division", ["brachial_trunk_superior"], ["C5", "C6"]),
        ("brachial_div_middle_post", "Middle trunk, posterior division", "division", ["brachial_trunk_middle"], ["C7"]),
        ("brachial_div_inferior_post", "Lower trunk, posterior division", "division", ["brachial_trunk_inferior"], ["C8", "T1"]),
        ("brachial_cord_lateral", "Lateral cord", "cord", ["brachial_div_superior_ant", "brachial_div_middle_ant"], ["C5", "C6", "C7"]),
        ("brachial_cord_posterior", "Posterior cord", "cord", ["brachial_div_superior_post", "brachial_div_middle_post", "brachial_div_inferior_post"], ["C5", "C6", "C7", "C8", "T1"]),
        ("brachial_cord_medial", "Medial cord", "cord", ["brachial_div_inferior_ant"], ["C8", "T1"]),
        ("brachial_roots_to_scalenes_and_longus_colli", "Muscular branches from the roots (scalenes, longus colli; C5-C8)", "branch", ["brachial_root_C5", "brachial_root_C6", "brachial_root_C7", "brachial_root_C8"], ["C5", "C6", "C7", "C8"]),
        ("dorsal_scapular_n", "Dorsal scapular n.", "branch", ["brachial_root_C5"], ["C5"]),
        ("long_thoracic_n", "Long thoracic n.", "branch", ["brachial_root_C5", "brachial_root_C6", "brachial_root_C7"], ["C5", "C6", "C7"]),
        ("suprascapular_n", "Suprascapular n.", "branch", ["brachial_trunk_superior"], ["C5", "C6"]),
        ("nerve_to_subclavius", "Nerve to subclavius", "branch", ["brachial_trunk_superior"], ["C5", "C6"]),
        ("lateral_pectoral_n", "Lateral pectoral n.", "branch", ["brachial_cord_lateral"], ["C5", "C6", "C7"]),
        ("musculocutaneous_n", "Musculocutaneous n.", "branch", ["brachial_cord_lateral"], ["C5", "C6", "C7"]),
        ("upper_subscapular_n", "Upper subscapular n.", "branch", ["brachial_cord_posterior"], ["C5", "C6"]),
        ("thoracodorsal_n", "Thoracodorsal n.", "branch", ["brachial_cord_posterior"], ["C6", "C7", "C8"]),
        ("lower_subscapular_n", "Lower subscapular n.", "branch", ["brachial_cord_posterior"], ["C5", "C6"]),
        ("axillary_n", "Axillary n.", "branch", ["brachial_cord_posterior"], ["C5", "C6"]),
        ("radial_n", "Radial n.", "branch", ["brachial_cord_posterior"], ["C5", "C6", "C7", "C8", "T1"]),
        ("medial_pectoral_n", "Medial pectoral n.", "branch", ["brachial_cord_medial"], ["C8", "T1"]),
        ("medial_cutaneous_n_arm", "Medial cutaneous n. of arm", "branch", ["brachial_cord_medial"], ["C8", "T1"]),
        ("medial_cutaneous_n_forearm", "Medial cutaneous n. of forearm", "branch", ["brachial_cord_medial"], ["C8", "T1"]),
        ("ulnar_n", "Ulnar n.", "branch", ["brachial_cord_medial"], ["C8", "T1"]),
        ("median_n", "Median n. (lateral + medial roots)", "branch", ["brachial_cord_lateral", "brachial_cord_medial"], ["C5", "C6", "C7", "C8", "T1"]),
        ("posterior_interosseous_n", "Posterior interosseous n.", "distal", ["radial_n"], ["C7", "C8"]),
        ("posterior_cutaneous_n_forearm", "Posterior cutaneous n. of forearm", "distal", ["radial_n"], ["C5", "C6", "C7", "C8"]),   # Q529 (repo Q475 row)
        ("anterior_interosseous_n", "Anterior interosseous n.", "distal", ["median_n"], ["C8", "T1"]),
    ]},
    "lumbar": {"label": "Lumbar plexus", "he": "מקלעת מותנית", "nodes": [
        *[(f"lumbar_root_{r}", r, "root", [], [r]) for r in ("T12", "L1", "L2", "L3", "L4")],
        ("iliohypogastric_n", "Iliohypogastric n.", "branch", ["lumbar_root_T12", "lumbar_root_L1"], ["T12", "L1"]),
        ("ilioinguinal_n", "Ilioinguinal n.", "branch", ["lumbar_root_L1"], ["L1"]),
        ("genitofemoral_n", "Genitofemoral n.", "branch", ["lumbar_root_L1", "lumbar_root_L2"], ["L1", "L2"]),
        ("lateral_femoral_cutaneous_n", "Lateral femoral cutaneous n. (posterior divisions)", "branch", ["lumbar_root_L2", "lumbar_root_L3"], ["L2", "L3"]),
        ("femoral_n", "Femoral n. (posterior divisions)", "branch", ["lumbar_root_L2", "lumbar_root_L3", "lumbar_root_L4"], ["L2", "L3", "L4"]),
        ("obturator_n", "Obturator n. (anterior divisions)", "branch", ["lumbar_root_L2", "lumbar_root_L3", "lumbar_root_L4"], ["L2", "L3", "L4"]),
        ("accessory_obturator_n", "Accessory obturator n. (anterior divisions) - variant, ~13 %", "branch", ["lumbar_root_L3", "lumbar_root_L4"], ["L3", "L4"]),
    ]},
    "sacral": {"label": "Sacral plexus", "he": "מקלעת עצה", "nodes": [
        *[(f"sacral_root_{r}", r, "root", [], [r]) for r in ("L4", "L5", "S1", "S2", "S3", "S4", "S5")],
        ("coccygeal_root_Co1", "Co1", "root", [], ["Co1"]),
        (_LST, "Lumbosacral trunk (L4-L5)", "trunk", ["sacral_root_L4", "sacral_root_L5"], ["L4", "L5"]),
        ("superior_gluteal_n", "Superior gluteal n. (posterior divisions)", "branch", [_LST, "sacral_root_S1"], ["L4", "L5", "S1"]),
        ("inferior_gluteal_n", "Inferior gluteal n. (posterior divisions)", "branch", [_LST, "sacral_root_S1", "sacral_root_S2"], ["L5", "S1", "S2"]),
        ("nerve_to_piriformis", "Nerve to piriformis", "branch", ["sacral_root_S1", "sacral_root_S2"], ["S1", "S2"]),
        ("nerve_to_quadratus_femoris", "Nerve to quadratus femoris (anterior divisions)", "branch", [_LST, "sacral_root_S1"], ["L4", "L5", "S1"]),
        ("nerve_to_obturator_internus", "Nerve to obturator internus (anterior divisions)", "branch", [_LST, "sacral_root_S1", "sacral_root_S2"], ["L5", "S1", "S2"]),
        ("posterior_femoral_cutaneous_n", "Posterior femoral cutaneous n.", "branch", ["sacral_root_S1", "sacral_root_S2", "sacral_root_S3"], ["S1", "S2", "S3"]),
        ("perforating_cutaneous_n", "Perforating cutaneous n.", "branch", ["sacral_root_S2", "sacral_root_S3"], ["S2", "S3"]),
        ("pudendal_n", "Pudendal n. (anterior divisions)", "branch", ["sacral_root_S2", "sacral_root_S3", "sacral_root_S4"], ["S2", "S3", "S4"]),
        ("nerve_to_levator_ani", "Nerve to levator ani and coccygeus (S3-S5)", "branch", ["sacral_root_S3", "sacral_root_S4", "sacral_root_S5"], ["S3", "S4", "S5"]),
        ("coccygeal_plexus", "Coccygeal plexus (S4-Co1; anococcygeal nn.)", "branch", ["sacral_root_S4", "sacral_root_S5", "coccygeal_root_Co1"], ["S4", "S5", "Co1"]),
        ("sciatic_n", "Sciatic n.", "branch", [_LST, "sacral_root_S1", "sacral_root_S2", "sacral_root_S3"], ["L4", "L5", "S1", "S2", "S3"]),
        ("tibial_n", "Tibial n. (anterior divisions)", "distal", ["sciatic_n"], ["L4", "L5", "S1", "S2", "S3"]),
        ("common_fibular_n", "Common fibular n. (posterior divisions)", "distal", ["sciatic_n"], ["L4", "L5", "S1", "S2"]),
        ("deep_fibular_n", "Deep fibular n.", "distal", ["common_fibular_n"], ["L4", "L5", "S1"]),
        ("superficial_fibular_n", "Superficial fibular n.", "distal", ["common_fibular_n"], ["L4", "L5", "S1"]),
        ("medial_plantar_n", "Medial plantar n.", "distal", ["tibial_n"], ["L4", "L5", "S1", "S2", "S3"]),
        ("lateral_plantar_n", "Lateral plantar n.", "distal", ["tibial_n"], ["S1", "S2", "S3"]),
    ]},
}
# Q517: sources for the plexus audit (PMIDs / DOIs as PubMed returned them) and a note per node (variation goes here, not into the tree)
PLEX_SRC = {
    "benes2021a": {"citation": "Benes M, Kachlik D, Belbl M, et al. A meta-analysis on the anatomical variability of the brachial plexus: Part I - Roots, trunks, divisions and cords. Ann Anat 2021;238:151751.",
                   "doi": "10.1016/j.aanat.2021.151751", "pmid": "33940116"},
    "benes2021b": {"citation": "Benes M, Kachlik D, Belbl M, et al. ... Part II - Branching of the supraclavicular part. Ann Anat 2021;238:151788.",
                   "doi": "10.1016/j.aanat.2021.151788", "pmid": "34186202"},
    "benes2022": {"citation": "Benes M, Kachlik D, Belbl M, et al. ... Part III - Branching of the infraclavicular part. Ann Anat 2022;244:151976.",
                  "doi": "10.1016/j.aanat.2022.151976", "pmid": "35787441"},
    "yazar2009": {"citation": "Yazar F, Kilic C, Acar HI, et al. The long thoracic nerve: its origin, branches, and relationship to the middle scalene muscle. Clin Anat 2009;22:476-80.",
                  "doi": "10.1002/ca.20794", "pmid": "19306316"},
    "katritsis1980": {"citation": "Katritsis E, Anagnostopoulou S, Papadopoulos N. Anatomical observations on the accessory obturator nerve (based on 1000 specimens). Anat Anz 1980;148:440-5.",
                      "doi": None, "pmid": "7235265"},
    "loukas2016": {"citation": "Loukas M, Joseph S, Etienne D, et al. Topography and landmarks for the nerve supply to the levator ani. Clin Anat 2016;29:516-23.",
                   "doi": "10.1002/ca.22668", "pmid": "26579995"},
    "mahan2017": {"citation": "Mahan MA, Sanders LE, Guan J, et al. Anatomy of psoas muscle innervation: cadaveric study. Clin Anat 2017;30:479-86.",
                  "doi": "10.1002/ca.22879", "pmid": "28321940"},
    "textbook_recalled": {"citation": "Gray's Anatomy for Students 4th ed. / Moore, Clinically Oriented Anatomy 8th ed. -- recalled, page not re-checked (recalled / unverified)."},
}
PLEX_NOTE = {
    "brachial_root_C5": ("Prefixed plexus (C4 contributes) in 11 % and postfixed (T2) in 1 % (pooled, 3055 limbs); regular root -> trunk pattern 84 %.", ["benes2021a"]),
    "brachial_root_T1": ("Postfixed plexus (T2 contributes) in about 1 % (pooled).", ["benes2021a"]),
    "brachial_cord_lateral": ("Divisions -> cords as drawn in 96 % (pooled); lateral cord = anterior divisions of the upper and middle trunks.", ["benes2021a"]),
    "brachial_cord_medial": ("Medial cord = anterior division of the lower trunk (96 % regular, pooled).", ["benes2021a"]),
    "brachial_cord_posterior": ("Posterior cord = the three posterior divisions (96 % regular, pooled).", ["benes2021a"]),
    "brachial_roots_to_scalenes_and_longus_colli": ("Direct muscular twigs of the C5-C8 ventral rami (textbook). They are not part of the cervical plexus: before Q517 the scalenes and longus colli were drawn as cervical-plexus muscles only.", ["textbook_recalled"]),
    "dorsal_scapular_n": ("From the C5 root in 85 % (pooled); C4 contribution is the commonest variant.", ["benes2021b"]),
    "long_thoracic_n": ("C5-C7 roots in 78 % (pooled); C5-C6 run through / behind scalenus medius, C7 in front of it; C4 or C8 twigs occur.", ["benes2021b", "yazar2009"]),
    "suprascapular_n": ("From the upper trunk in 90 % (pooled); C4 contribution common.", ["benes2021b"]),
    "nerve_to_subclavius": ("From the upper trunk in 98 % (pooled); from C5 in 2 %. Often gives an accessory phrenic n. (textbook).", ["benes2021b"]),
    "lateral_pectoral_n": ("Usual lateral-cord origin in 77 % (pooled); otherwise from the anterior divisions.", ["benes2022"]),
    "musculocutaneous_n": ("Lateral-cord origin in 99 % (pooled).", ["benes2022"]),
    "medial_pectoral_n": ("Medial-cord origin in 91 % (pooled).", ["benes2022"]),
    "medial_cutaneous_n_arm": ("Medial-cord origin in 91 % (pooled); communicates with the intercostobrachial n. (T2).", ["benes2022"]),
    "medial_cutaneous_n_forearm": ("Medial-cord origin in 88 % (pooled).", ["benes2022"]),
    "ulnar_n": ("Medial-cord origin in 98 % (pooled). A lateral root carrying C7 to the ulnar n. is a common textbook variant.", ["benes2022", "textbook_recalled"]),
    "median_n": ("Lateral + medial roots in 90 % (pooled).", ["benes2022"]),
    "upper_subscapular_n": ("Posterior-cord origin in 91 % (pooled).", ["benes2022"]),
    "lower_subscapular_n": ("Posterior-cord origin in 76 % (pooled); otherwise from the axillary n. or thoracodorsal n.", ["benes2022"]),
    "thoracodorsal_n": ("Posterior-cord origin in 90 % (pooled).", ["benes2022"]),
    "axillary_n": ("Posterior-cord origin in 80 % (pooled).", ["benes2022"]),
    "radial_n": ("Posterior-cord origin in 99 % (pooled).", ["benes2022"]),
    "phrenic_n": ("C3-C5. The C5 fibres come from the brachial plexus root C5 (or as an accessory phrenic n. with the nerve to subclavius); the tree draws the cervical part.", ["textbook_recalled"]),
    "ansa_cervicalis_superior_root": ("C1 fibres that run with the hypoglossal n. (CN XII) before leaving it as the superior root.", ["textbook_recalled"]),
    "lumbar_root_L4": ("L4 splits: one part joins L2-L3 (femoral, obturator), the rest joins L5 as the lumbosacral trunk (sacral plexus).", ["textbook_recalled"]),
    "accessory_obturator_n": ("Present in 13.2 % of 1000 sides (L3-L4 anterior primary divisions in 63.6 % of those). Supplies pectineus / the hip joint when present; no page muscle is assigned to it.", ["katritsis1980"]),
    "femoral_n": ("Leaves the lateral border of psoas, in the groove between psoas and iliacus.", ["textbook_recalled"]),
    "obturator_n": ("Leaves the medial border of psoas at the pelvic brim; through the obturator canal.", ["textbook_recalled"]),
    "lumbar_root_L1": ("Psoas major: twigs from L1-L4, L2-L3 the most robust and always present, L1 the least constant (24 specimens).", ["mahan2017"]),
    "lumbosacral_trunk": ("Part of the L4 ventral ramus with all of L5; crosses the ala of the sacrum to join S1.", ["textbook_recalled"]),
    "nerve_to_levator_ani": ("Origin S4-S5 in 50 %, S5 19 %, S4 16 %, S3-S4 11 %, S3-S5 4 % (200 female hemipelves). A pudendal supply of levator ani from below is contested (see the muscle's card).", ["loukas2016"]),
    "coccygeal_plexus": ("S4, S5 and Co1; anococcygeal nn. to the skin over the coccyx (textbook).", ["textbook_recalled"]),
    "medial_plantar_n": ("Roots as the repository registry (L4-S3); textbooks differ (L4-L5 for the nerve, S2-S3 for its muscles).", ["textbook_recalled"]),
}
# the groups outside the four plexuses (for the plexus colour key)
OUTSIDE = [("cranial", "Cranial nerves", "עצבים גולגולתיים"), ("thoracic", "Thoracic ventral rami (intercostal, subcostal)", "ענפים קדמיים חזיים"),
           ("dorsal", "Dorsal rami (segmental)", "ענפים אחוריים"), ("autonomic", "Autonomic", "אוטונומי")]

# ------------------------------------------------------------------------------------------------ dermatomes (region level)
# base skin id (without side): (dominant, [every level the region touches]). Face = trigeminal divisions (V1-V3), concha = vagus.
AUR = ("C2", ["C2", "C3", "CN V3"])
DERM = {
    "frontal_region": ("CN V1", ["CN V1"]), "parietal_region": ("CN V1", ["CN V1", "C2"]), "temporal_region": ("CN V3", ["CN V2", "CN V3"]),
    "occipital_region": ("C2", ["C2", "C3"]), "eyebrow": ("CN V1", ["CN V1"]), "orbital_region": ("CN V1", ["CN V1", "CN V2"]),
    "infra_orbital_region": ("CN V2", ["CN V2"]), "nasal_region": ("CN V1", ["CN V1", "CN V2"]), "zygomatic_region": ("CN V2", ["CN V2"]),
    "buccal_region": ("CN V3", ["CN V2", "CN V3"]), "parotideomasseteric_region": ("CN V3", ["CN V3", "C2", "C3"]),
    "oral_region": ("CN V2", ["CN V2", "CN V3"]), "philtrum": ("CN V2", ["CN V2"]), "tubercle_of_upper_lip": ("CN V2", ["CN V2"]),
    "angle_of_mouth": ("CN V3", ["CN V2", "CN V3"]), "labial_commissure": ("CN V3", ["CN V2", "CN V3"]), "nasolabial_sulcus": ("CN V2", ["CN V2"]),
    "mental_region": ("CN V3", ["CN V3"]), "mentolabial_sulcus": ("CN V3", ["CN V3"]),
    "tragus": ("CN V3", ["CN V3"]), "anterior_notch_of_auricle": ("CN V3", ["CN V3"]),
    "concha_of_auricle": ("CN X", ["CN X", "C2", "C3"]), "cavity_of_concha": ("CN X", ["CN X", "C2", "C3"]), "cymba_conchae": ("CN X", ["CN X", "C2", "C3"]),
    "eminentia_conchae": AUR, "helix": AUR, "antihelix": AUR, "crura_of_antihelix": AUR, "scapha": AUR, "fossa_antihelica": AUR,
    "triangular_fossa": AUR, "eminentia_fossae_triangularis": AUR, "eminentia_scaphae": AUR, "apex_of_auricle": AUR, "auricular_tubercle": AUR,
    "antitragus": AUR, "intertragic_incisure": AUR, "lobule_of_auricle": AUR, "auricular_region": AUR, "posterior_auricular_groove": AUR,
    "mastoid_region": ("C2", ["C2", "C3"]),
    "submental_triangle": ("C3", ["C2", "C3"]), "submandibular_triangle": ("C2", ["C2", "C3"]), "carotid_triangle": ("C3", ["C2", "C3"]),
    "muscular_triangle": ("C3", ["C3", "C4"]), "sternocleidomastoid_region": ("C3", ["C2", "C3", "C4"]), "lateral_region_of_neck": ("C3", ["C3", "C4"]),
    "lesser_supraclavicular_fossa": ("C3", ["C3", "C4"]), "greater_supraclavicular_fossa": ("C3", ["C3", "C4"]), "posterior_region_of_neck": ("C3", ["C2", "C3", "C4"]),
    "infraclavicular_fossa": ("C4", ["C4", "T2"]), "deltopectoral_triangle": ("C4", ["C4", "C5", "T2"]), "pectoral_region": ("T3", ["T2", "T3", "T4"]),
    "mammary_region": ("T4", ["T3", "T4", "T5"]), "inframammary_region": ("T5", ["T5", "T6"]), "presternal_region": ("T4", ["T2", "T3", "T4", "T5", "T6"]),
    "epigastric_region": ("T7", ["T6", "T7", "T8"]), "hypochondriac_region": ("T8", ["T7", "T8", "T9"]), "umbilical_region": ("T10", ["T9", "T10", "T11"]),
    "umbilicus": ("T10", ["T10"]), "lateral_region_of_abdomen": ("T11", ["T10", "T11", "T12"]), "hypogastric_region": ("T12", ["T11", "T12", "L1"]),
    "inguinal_region": ("L1", ["T12", "L1"]), "lateral_region_of_thorax": ("T5", ["T2", "T3", "T4", "T5", "T6", "T7", "T8", "T9"]),
    "scapular_region": ("T3", ["C4", "T2", "T3", "T4", "T5", "T6", "T7"]), "interscapular_region": ("T4", ["T1", "T2", "T3", "T4", "T5", "T6"]),
    "infrascapular_region": ("T8", ["T7", "T8", "T9"]), "triangle_of_auscultation": ("T6", ["T5", "T6", "T7"]),
    "vertebral_region": ("T6", [f"T{i}" for i in range(1, 13)]), "lumbar_region": ("L1", ["T11", "T12", "L1", "L2"]),
    "sacral_region": ("S3", ["S2", "S3", "S4"]), "gluteal_region": ("S2", ["L1", "L2", "L3", "S1", "S2", "S3"]), "gluteal_fold": ("S2", ["S2", "S3"]),
    "anal_region": ("S4", ["S3", "S4", "S5"]), "urogenital_region": ("S3", ["L1", "S2", "S3", "S4"]),
    "deltoid_region": ("C5", ["C4", "C5"]), "anterior_region_of_arm": ("C5", ["C5", "C6", "T1", "T2"]), "posterior_region_of_arm": ("C5", ["C5", "T1", "T2"]),
    "lateral_bicipital_groove": ("C5", ["C5", "C6"]), "medial_bicipital_groove": ("T1", ["T1", "T2"]),
    "anterior_region_of_elbow": ("C5", ["C5", "C6", "T1"]), "cubital_fossa": ("C5", ["C5", "C6", "T1"]), "posterior_region_of_elbow": ("C7", ["C6", "C7", "C8", "T1"]),
    "anterior_region_of_forearm": ("C6", ["C6", "C7", "C8", "T1"]), "posterior_region_of_forearm": ("C7", ["C6", "C7", "C8"]),
    "lateral_border_of_forearm": ("C6", ["C6"]), "medial_border_of_forearm": ("C8", ["C8", "T1"]), "radial_foveola": ("C6", ["C6"]),
    "anterior_region_of_wrist": ("C7", ["C6", "C7", "C8"]), "posterior_region_of_wrist": ("C7", ["C6", "C7", "C8"]),
    "dorsum_of_hand": ("C7", ["C6", "C7", "C8"]), "palm": ("C7", ["C6", "C7", "C8"]), "palmar_surfaces_of_digits_of_hand": ("C7", ["C6", "C7", "C8"]),
    "dorsal_surfaces_of_digits_of_hand": ("C7", ["C6", "C7", "C8"]), "nail_plate": ("C7", ["C6", "C7", "C8"]), "perionyx": ("C7", ["C6", "C7", "C8"]),
    "anterior_region_of_thigh": ("L2", ["L1", "L2", "L3"]), "femoral_triangle": ("L1", ["L1", "L2"]), "hip_region": ("L2", ["T12", "L1", "L2"]),
    "posterior_region_of_thigh": ("S2", ["S1", "S2", "S3"]), "anterior_region_of_knee": ("L3", ["L3", "L4"]), "posterior_region_of_knee": ("S2", ["S1", "S2"]),
    "popliteal_fossa": ("S2", ["S2"]), "anterior_region_of_leg": ("L5", ["L4", "L5"]), "posterior_region_of_leg": ("S1", ["S1", "S2"]),
    "anterior_region_of_ankle": ("L5", ["L4", "L5"]), "medial_malleolus": ("L4", ["L4"]), "lateral_malleolus": ("S1", ["L5", "S1"]),
    "medial_retromalleolar_region": ("L4", ["L4", "S1"]), "lateral_retromalleolar_region": ("S1", ["S1"]),
    "dorsum_of_foot": ("L5", ["L4", "L5", "S1"]), "dorsal_surfaces_of_digits_of_foot": ("L5", ["L4", "L5", "S1"]),
    "medial_border_of_foot": ("L4", ["L4", "L5"]), "lateral_border_of_foot": ("S1", ["S1"]), "heel_region": ("S1", ["S1", "S2"]),
    "sole": ("S1", ["L4", "L5", "S1"]), "hallucial_eminence": ("L5", ["L4", "L5"]), "metatarsal_region": ("L5", ["L5", "S1"]),
    "medial_part_of_longitudinal_arch_of_foot": ("L5", ["L4", "L5"]), "lateral_part_of_longitudinal_arch_of_foot": ("S1", ["S1"]),
    "proximal_transverse_arch_of_foot": ("L5", ["L5", "S1"]), "distal_transverse_arch_of_foot": ("L5", ["L5", "S1"]),
    "plantar_surfaces_of_digits_of_foot": ("S1", ["L5", "S1"]), "nail_plate_foot": ("L5", ["L5", "S1"]), "perionyx_foot": ("L5", ["L5", "S1"]),
}
# ISNCSCI key sensory points (Rupp et al. 2021): the one point per level the standard tests; shown in the card of the region that holds it
KEY_POINTS = {
    "C2": ("occipital_region", "at least 1 cm lateral to the occipital protuberance"), "C3": ("greater_supraclavicular_fossa", "supraclavicular fossa, midclavicular line"),
    "C4": ("deltopectoral_triangle", "over the acromioclavicular joint"), "C5": ("anterior_region_of_elbow", "lateral antecubital fossa"),
    "C6": ("dorsal_surfaces_of_digits_of_hand", "thumb, dorsal proximal phalanx"), "C7": ("dorsal_surfaces_of_digits_of_hand", "middle finger, dorsal proximal phalanx"),
    "C8": ("dorsal_surfaces_of_digits_of_hand", "little finger, dorsal proximal phalanx"), "T1": ("anterior_region_of_elbow", "medial antecubital fossa"),
    "T2": ("lateral_region_of_thorax", "apex of the axilla"), "T4": ("mammary_region", "4th intercostal space, midclavicular line (nipple line)"),
    "T10": ("umbilicus", "10th intercostal space level, midclavicular line (umbilicus)"), "T12": ("inguinal_region", "inguinal ligament, mid-point"),
    "L2": ("anterior_region_of_thigh", "anterior-medial thigh, half way down"), "L3": ("anterior_region_of_knee", "medial femoral condyle"),
    "L4": ("medial_malleolus", "medial malleolus"), "L5": ("dorsum_of_foot", "dorsum of foot at the 3rd MTP joint"),
    "S1": ("lateral_border_of_foot", "lateral heel (calcaneus)"), "S2": ("popliteal_fossa", "popliteal fossa, mid-line"),
    "S3": ("gluteal_fold", "ischial tuberosity / infragluteal fold"), "S4": ("anal_region", "perianal area (S4-S5, one point)"),
}

SOURCES = {
    "repo_textbook": {"citation": "Repository registry (data/muscles/*, data/nerves/*): Gray's Anatomy for Students 4th ed. (Drake, Vogl, Mitchell); Moore, Dalley, Agur, Clinically Oriented Anatomy 8th ed.; Mannan's Regional Dissection 14th ed. where a record cites it.",
                      "label": "Textbook registry (this repository's nerve / muscle records)", "doi": None, "pmid": None},
    "textbook_recalled": {"citation": "Gray's Anatomy for Students 4th ed. / Moore, Clinically Oriented Anatomy 8th ed. -- recalled for a page structure without a repo record; page not re-checked this round.",
                          "label": "Textbook, recalled / unverified (page not re-checked)", "doi": None, "pmid": None, "recalled": True},
    "lee2008": {"citation": "Lee MWL, McPhee RW, Stringer MD. An evidence-based approach to human dermatomes. Clin Anat 2008;21(5):363-73.",
                "label": "Lee et al. 2008 (evidence-based dermatome map)", "doi": "10.1002/ca.20636", "pmid": "18470936",
                "note": "Citation verified on PubMed; the map figure was not opened this round, so the region assignment is recalled from it and labelled so."},
    "keegan1948": {"citation": "Keegan JJ, Garrett FD. The segmental distribution of the cutaneous nerves in the limbs of man. Anat Rec 1948;102(4):409-37.",
                   "label": "Keegan & Garrett 1948 (not used for values; the older map Lee et al. reviewed)", "doi": None, "pmid": "18102849"},
    "isncsci2019": {"citation": "Rupp R, Biering-Sorensen F, Burns SP, et al. International Standards for Neurological Classification of Spinal Cord Injury: revised 2019. Top Spinal Cord Inj Rehabil 2021;27(2):1-22.",
                    "label": "ISNCSCI 2019 key sensory points", "doi": "10.46292/sci2702-1", "pmid": "34108832"},
    # Q521: myotome sources (PMIDs / DOIs from PubMed)
    "isncsci2019m": {"citation": "Rupp R, Biering-Sorensen F, Burns SP, et al. International Standards for Neurological Classification of Spinal Cord Injury: revised 2019. Top Spinal Cord Inj Rehabil 2021;27(2):1-22.",
                     "label": "ISNCSCI 2019 key muscles", "doi": "10.46292/sci2702-1", "pmid": "34108832"},
    "levin1996": {"citation": "Levin KH, Maggiano HJ, Wilbourn AJ. Cervical radiculopathies: comparison of surgical and EMG localization of single-root lesions. Neurology 1996;46(4):1022-5.",
                  "label": "Levin et al. 1996", "doi": "10.1212/wnl.46.4.1022", "pmid": "8780083"},
    "phillips1991": {"citation": "Phillips LH, Park TS. Electrophysiologic mapping of the segmental anatomy of the muscles of the lower extremity. Muscle Nerve 1991;14(12):1213-8.",
                     "label": "Phillips & Park 1991", "doi": "10.1002/mus.880141213", "pmid": "1766452"},
    # Q539: levator ani (PubMed, abstracts opened)
    "barber2002": {"citation": "Barber MD, Bremer RE, Thor KB, Dolber PC, Kuehl TJ, Coates KW. Innervation of the female levator ani muscles. Am J Obstet Gynecol 2002;187(1):64-71.",
                   "label": "Barber et al. 2002", "doi": "10.1067/mob.2002.124844", "pmid": "12114890"},
    "loukas2016": {"citation": "Loukas M, Joseph S, Etienne D, et al. Topography and landmarks for the nerve supply to the levator ani. Clin Anat 2016;29:516-23.",
                    "label": "Loukas et al. 2016", "doi": "10.1002/ca.22668", "pmid": "26579995"},
    "bogduk1982": {"citation": "Bogduk N, Wilson AS, Tynan W. The human lumbar dorsal rami. J Anat 1982;134(Pt 2):383-97.",
                   "label": "Bogduk et al. 1982", "doi": None, "pmid": "7076562"},
}


def main() -> int:
    page = {}
    for k, p in PAGES.items():
        page[k] = {m[1]: (m[0], m[3]) for m in REC.findall(p.read_text(encoding="utf-8"))}
    repo = {}
    for f in glob.glob(str(REPO / "data/muscles/*/*.json")):
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(d, dict) and "id" in d:
            repo[d["id"]] = d
    nreg = {}
    for f in glob.glob(str(REPO / "data/nerves/*.json")):
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        if isinstance(d, list):
            for n in d:
                nreg[n["id"]] = n

    def struct(bases):
        out = {}
        for pg, ids in page.items():
            out[pg] = sorted(i for b in bases for i in (b + "_l", b + "_r", b) if i in ids)
        return out

    PLEX_LABEL = {nid: lab for P in PLEX.values() for nid, lab, *_ in P["nodes"]}     # Q517: label of a plexus node outside the registry
    muscles, problems = {}, []
    for key, name, he, region, bases, rid, ov in ROWS:
        r = repo.get(rid + "_l") or repo.get(rid) if rid else None
        if rid and not r:
            problems.append(f"{key}: repo record {rid} missing")
        inn = (r or {}).get("innervation", {})
        nerve = ov.get("nerve") or inn.get("nerve") or []
        nerve = nerve if isinstance(nerve, list) else [nerve]
        text = ov["roots"] if "roots" in ov else inn.get("root_levels", "")
        motor, prop, cn = levels_of(text)
        kind = ov.get("kind") or ("cranial" if cn else "spinal" if motor else "none")
        segmental = bool(re.search(r"segmental|each fascicle|one nerve per space|one segment|dorsal rami", text))
        if segmental and len(motor) >= 2 and ov.get("fill", True):          # "L5-S1 up to C2": a segmental record spans every level between its ends
            motor = ORDER[ORDER.index(motor[0]):ORDER.index(motor[-1]) + 1]
        src = ov.get("src", R)
        srcs = src if isinstance(src, list) else [src]          # Q521: a record may cite a paper and a recalled textbook
        src = srcs[0]
        st = struct(bases)
        if ov.get("one_of"):        # Q524: one mesh per page, the first base the page has (the Female page shows her own CT bladder; the Z-Anatomy one is hidden there)
            st = {pg: next(([i for i in ids if i in (b, b + "_l", b + "_r")] for b in bases if any(i in (b, b + "_l", b + "_r") for i in ids)), []) for pg, ids in st.items()}
        if not any(st.values()):
            problems.append(f"{key}: no page structure for {bases}")
        nerves_out = []
        for n in nerve:
            g = nreg.get(n)
            nerves_out.append({"id": n, "label": g["name"] if g else PLEX_LABEL.get(n, n.replace("_", " ")), "parent": g.get("parent_id") if g else None,
                               "registry_roots": g.get("root_contributions") if g else None, "in_registry": bool(g)})
        rec = {
            "name": name, "he": he or None, "region": region, "repo_record": rid if r else None, "structures": st, "nerve": nerves_out,
            "kind": kind, "cranial": cn, "segmental": segmental,
            "roots": {"adopted": motor, "adopted_text": text or None, "proprioceptive": prop,
                      "per_source": [{"src": s_, "levels": motor + [c for c in cn], "note": (f'repo record data/muscles ({rid}): "{inn.get("root_levels", "")}"' if r and "roots" not in ov else "entered for this page structure")} for s_ in srcs] +
                                    ([{"src": R, "levels": levels_of(inn["root_levels"])[0] if re.search(r"[CTLS]\d", inn["root_levels"]) else [], "note": f'repo record data/muscles ({rid}): "{inn["root_levels"]}" -- not adopted (Q521, see the note)'}]   # Q541: no levels read out of words ("cervical ... dorsal rami" gave C1-C8)
                                     if r and "roots" in ov and inn.get("root_levels") and levels_of(inn["root_levels"])[0] != motor else []) + MAIN.get(key, []),
                      "rule": ("No segmental level: " + ("autonomic smooth muscle" if kind == "autonomic" else "cranial nerve" if kind == "cranial" else "the source gives none") + ".") if not motor else
                              ("Segmental: each part takes its own level; the colour shows the middle of the range." if segmental else "Adopted = textbook range.")},
            "src": srcs, "recalled": X in srcs, **({"rule_based": True} if ov.get("rule") else {}),
            "nerve_structures_on_page": {pg: sorted(i for n in nerve + ov.get("page_nerves", []) for i in (n, n + "_l", n + "_r") if i in ids) for pg, ids in page.items()},
        }
        if ov.get("autonomic"):
            rec["autonomic"] = ov["autonomic"]
        if ov.get("note"):
            rec["note"] = ov["note"]
        elif inn.get("note"):
            rec["note"] = inn["note"]
        if not motor and kind == "spinal":
            rec["kind"] = "none"
        muscles[key] = rec
    # every page muscle accounted for?
    covered = {i for m in muscles.values() for v in m["structures"].values() for i in v}
    q322 = json.loads((REPO / "data/anatomy/innervation_q322.json").read_text(encoding="utf-8"))
    covered |= {i for m in q322["muscles"].values() for v in m["structures"].values() for i in v}
    for p in q322["muscles"].values():
        for part in p.get("parts", []):
            for pg in PAGES:
                covered |= {i for s in part.get("structures", []) for i in (s, s + "_l", s + "_r") if i in page[pg]}
    left = {pg: sorted(i for i, (nm, sy) in ids.items() if sy == "muscle" and i not in covered and re.sub(r"_[lr]$", "", i) not in NOT_MUSCLE)
            for pg, ids in page.items()}
    # dermatome table: every page skin region
    skin = sorted({re.sub(r"_[lr]$", "", i)[len("zan_skin_"):] for ids in page.values() for i, (nm, sy) in ids.items() if sy == "skin" and i.startswith("zan_skin_")})
    miss_d = [s for s in skin if s not in DERM]
    extra_d = [s for s in DERM if s not in skin]
    plex = {}
    for pk, P in PLEX.items():
        nodes = []
        for i, (nid, lab, tier, par, roots) in enumerate(P["nodes"]):
            nd = {"id": nid, "label": lab, "tier": tier, "parents": par, "roots": roots, "order": i, "in_registry": nid in nreg}
            if nid in PLEX_NOTE:
                nd["note"], nd["src"] = PLEX_NOTE[nid]
            nodes.append(nd)
        plex[pk] = {"label": P["label"], "he": P["he"], "nodes": nodes}
    out = {
        "schema": "nmsk.innervation.q450.v1", "round": "Q450", "generated": datetime.date(2026, 12, 11).isoformat(), "scope": ["base_m", "base_f"],
        "doc": {
            "what": "Q450 extension of the MUSCLE INNERVATION mode (data/anatomy/innervation_q322.json stays as it is): records for the face, neck, shoulder girdle, upper posterior trunk, intercostal muscles, diaphragm, abdominal wall, posterior and internal pelvis, the urinary bladder (autonomic), the sole and the remaining limb muscles; the plexus hierarchy in exit order; a region-level dermatome map of the Base skin regions.",
            "rules": ["Roots are the repository's textbook records as they stand (repo_textbook); a page structure without a record has a textbook entry labelled recalled / unverified (textbook_recalled).",
                      "kind: spinal (a segmental root range) | cranial (a cranial nerve, no spinal segment) | autonomic (smooth muscle; pre-ganglionic levels in autonomic{}) | none (the source gives no level: shown grey).",
                      "segmental = the muscle is supplied level by level (erector spinae, intercostals, abdominal wall): one record spans many roots; the colour shows the middle of the range by the Q322 rule.",
                      "Dermatomes: one dominant level per skin region (our convention, from Lee et al. 2008 and the ISNCSCI key points) plus every level the region touches. Region-level: the error bound is the region itself; dermatomes also overlap by about one level and vary between people (Lee et al. 2008)."],
        },
        "sources": SOURCES, "regions": [{"key": k, "label": l, "he": h, "owner": o} for k, l, h, o in REGIONS], "q322_region": Q322_REGION,
        "muscles": muscles, "not_muscle": NOT_MUSCLE, "root_order": ORDER, "root_colours": root_colours(), "cn_order": CN_ORDER, "cn_colours": CN_COL,
        "autonomic_colour": AUTONOMIC_COL, "plexus": plex, "plexus_sources": PLEX_SRC, "outside_plexus": [{"key": k, "label": l, "he": h} for k, l, h in OUTSIDE],
        "dermatomes": {"src": ["lee2008", "isncsci2019"], "regions": {k: {"dom": v[0], "spans": v[1]} for k, v in DERM.items() if k in skin},
                       "key_points": {lv: {"region": r, "where": w} for lv, (r, w) in KEY_POINTS.items()},
                       "convention": "Each skin region of this page is coloured by ONE dermatome: the level that covers most of it on the Lee et al. 2008 evidence-based map (face: the trigeminal divisions V1-V3; the concha: vagus). The card lists every level the region touches. This is our region-level reading of a published map, not a measurement on this body.",
                       "error_bound": "Region-level: a region that straddles a dermatome border is coloured by its dominant level only (error up to the region's own extent). Dermatomes overlap by about one level and vary between people; Lee et al. 2008 show the most consistent areas, not fixed borders. The map figure itself was not opened this round: the assignment is recalled from it.",
                       "missing_regions": miss_d},
        "coverage": {"records": len(muscles), "page_muscles_without_record": left, "not_muscle": sorted(NOT_MUSCLE), "problems": problems},
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("records", len(muscles), "problems", problems)
    print("left without record", left)
    print("skin regions", len(skin), "no dermatome", miss_d, "unused", extra_d)
    for k, m in muscles.items():
        if m["kind"] in ("none",) or (m["kind"] == "spinal" and not m["roots"]["adopted"]):
            print("  no level:", k, m["roots"]["adopted_text"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
