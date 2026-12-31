#!/usr/bin/env python3
"""Q475 data builder: writes data/anatomy/innervation_q475.json -- the skin of the Base pages by PERIPHERAL (named) CUTANEOUS NERVE.

Owner, 2026-12-21 (translated): "Add to the innervation page also a tab of cutaneous peripheral innervation."
The MUSCLE INNERVATION mode (viewer/innervation/innervation.js) had two layers: "myo" (muscles by nerve / root / plexus) and "derm"
(the skin by dermatome = root). This table feeds the third, "cut": each skin region of the page coloured by the named cutaneous nerve
that supplies most of it (the peripheral-nerve map, which differs from the segmental map: a peripheral-nerve lesion vs a root lesion).

Sources (no territory is invented; nothing is measured on this body):
  repo_textbook       the repository's own nerve records (data/nerves/*.json, `targets` + `root_contributions` + `parent_id`; they cite
                      Gray's Anatomy for Students 4th ed. and Moore's Clinically Oriented Anatomy 8th ed.). Read here, as is.
  textbook_recalled   a nerve with no repository record (e.g. the intercostobrachial nerve, the posterior cutaneous nerves of the arm and
                      forearm, the auricular branch of the vagus): Gray's for Students / Moore, recalled, page not re-checked this
                      round. The page badges these "recalled / unverified".
  wludyka2025, jackson2023, karl2022   PubMed records whose abstract states the territory or origin used (verified this round, PMIDs
                      below); cirocchi2024 verifies only that the intercostobrachial nerve is (almost) always present.
The region -> nerve choice is OUR convention: the page's skin regions are coarse (one mesh per region and side), so a region that two
or three nerves share is coloured by the one judged to cover most of it ("mixed: A / B" on its card), and a region whose mesh joins
several separate nerve territories (the fingers and toes) is NOT resolved: listed in `missing_regions`, painted neutral, said so.

    python3 scripts/anatomy/q475/build_q475.py          # reads data/nerves/*.json + data/anatomy/innervation_q450.json, writes the table
The regen never runs this script: scripts/anatomy/q322/build_sidecar_q322.py merges the committed table into each Base sidecar.
"""
from __future__ import annotations

import colorsys
import datetime
import glob
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
OUT = REPO / "data/anatomy/innervation_q475.json"
Q450 = REPO / "data/anatomy/innervation_q450.json"

SOURCES = {
    "repo_textbook": {"citation": "Repository nerve registry (data/nerves/*.json): Gray's Anatomy for Students 4th ed. (Drake, Vogl, Mitchell); "
                                  "Moore, Dalley, Agur, Clinically Oriented Anatomy 8th ed.", "label": "Textbook registry (this repository's nerve records)",
                      "doi": None, "pmid": None},
    "textbook_recalled": {"citation": "Gray's Anatomy for Students 4th ed. / Moore, Clinically Oriented Anatomy 8th ed. -- recalled for a nerve without a "
                                      "repository record; page not re-checked this round.", "label": "Textbook, recalled / unverified (page not re-checked)",
                          "doi": None, "pmid": None, "recalled": True},
    "wludyka2025": {"citation": "Wludyka K, Zielinska N, Tubbs RS, et al. Morphological variability of lateral femoral cutaneous nerve and its potential "
                                "clinical significance. Folia Morphol (Warsz) 2025;84(2):316-27.", "label": "Wludyka et al. 2025 (LFCN review)",
                    "doi": "10.5603/fm.98624", "pmid": "38757494",
                    "note": "Abstract read on PubMed this round: L2-L3 origin; anterolateral and lateral thigh skin."},
    "jackson2023": {"citation": "Jackson LJ, Serhal M, Omar IM, et al. Sural nerve: anatomy and pathology (review). Br J Radiol 2023;96(1141):20220336.",
                    "label": "Jackson et al. 2023 (sural nerve review)", "doi": "10.1259/bjr.20220336", "pmid": "36039944",
                    "note": "Abstract read on PubMed this round: cutaneous sensory nerve of the lateral ankle and foot to the base of the fifth metatarsal; "
                            "formed by contributions of the tibial and common fibular nerves."},
    "karl2022": {"citation": "Karl HW, Helm S, Trescot AM. Superior and middle cluneal nerve entrapment: a cause of low back and radicular pain. "
                             "Pain Physician 2022;25(4):E503-21.", "label": "Karl et al. 2022 (cluneal nerves review)", "doi": None, "pmid": "35793175",
                 "note": "Abstract read on PubMed this round: superior and middle cluneal nerves = cutaneous branches of the lateral branches of the "
                         "dorsal rami of T11-S4."},
    "cirocchi2024": {"citation": "Cirocchi R, Matteucci M, Randolph J, et al. Anatomical variants of the intercostobrachial nerve and its preservation "
                                 "during surgery, a systematic review and meta-analysis. World J Surg Oncol 2024;22(1):92.",
                     "label": "Cirocchi et al. 2024 (intercostobrachial nerve, meta-analysis)", "doi": "10.1186/s12957-024-03374-w", "pmid": "38605346",
                     "note": "Abstract read on PubMed this round: the nerve is present in 98.9 % of axillae. Its skin territory is NOT in the abstract "
                             "(that part stays recalled)."},
    # Q541
    "rab2001": {"citation": "Rab M, Ebmer J, Dellon AL. Anatomic variability of the ilioinguinal and genitofemoral nerve: implications for the treatment of "
                            "groin pain. Plast Reconstr Surg 2001;108(6):1618-23.", "label": "Rab et al. 2001 (groin and genital skin, 64 halves)",
                "doi": "10.1097/00006534-200111000-00029", "pmid": "11711938",
                "note": "Abstract read on PubMed: genitofemoral nerve sensory to scrotum / labium in 72 % (type A 43.7 %, C 20.3 %, D 7.8 %), "
                        "ilioinguinal alone 28.1 %."},
    "akita1999": {"citation": "Akita K, Niga S, Yamato Y, et al. Anatomic basis of chronic groin pain with special reference to sports hernia. "
                              "Surg Radiol Anat 1999;21(1):1-5.", "label": "Akita et al. 1999 (inguinal cutaneous branches, 54 halves)",
                  "doi": "10.1007/BF01635044", "pmid": "10370986",
                  "note": "Abstract read on PubMed: cutaneous branches of the genital branch in 35.2 %, of the ilioinguinal nerve in 90.7 %."},
}

# key: (label, Hebrew, abbreviations, repo registry id or None, roots if no registry value, origin (parent trunk / plexus), page structures, sources)
# `structures` are base ids (the page adds _l / _r); "Show nerve" selects the first one present on the page.
N = [
    # --- head and face: trigeminal (cranial) ---
    ("supraorbital", "Supraorbital nerve (V1)", "עצב על-ארובתי", ["SON"], "trigeminal_n_v1_supraorbital_branch", "CN V1",
     "Frontal nerve <- ophthalmic division (V1) of the trigeminal nerve", ["trigeminal_n_v1_supraorbital_branch", "trigeminal_n_v1_frontal_branch"], ["repo_textbook"]),
    ("supratrochlear", "Supratrochlear nerve (V1)", "עצב על-גלגלתי", ["STN"], "trigeminal_n_v1_supratrochlear_branch", "CN V1",
     "Frontal nerve <- ophthalmic division (V1)", ["trigeminal_n_v1_supratrochlear_branch"], ["repo_textbook"]),
    ("lacrimal", "Lacrimal nerve (V1)", "עצב הדמעות", [], "trigeminal_n_v1_lacrimal_branch", "CN V1",
     "Ophthalmic division (V1)", ["trigeminal_n_v1_lacrimal_branch"], ["repo_textbook"]),
    ("infratrochlear", "Infratrochlear nerve (V1)", "עצב תת-גלגלתי", [], "trigeminal_n_v1_infratrochlear_branch", "CN V1",
     "Nasociliary nerve <- ophthalmic division (V1)", ["trigeminal_n_v1_infratrochlear_branch"], ["repo_textbook"]),
    ("external_nasal", "External nasal branch of the anterior ethmoidal nerve (V1)", "ענף האף החיצוני", [], "trigeminal_n_v1_anterior_ethmoidal_branch", "CN V1",
     "Anterior ethmoidal <- nasociliary nerve <- V1", ["trigeminal_n_v1_anterior_ethmoidal_branch"], ["repo_textbook"]),
    ("infraorbital", "Infraorbital nerve (V2)", "עצב תת-ארובתי", ["ION"], "trigeminal_n_v2_infraorbital_branch", "CN V2",
     "Maxillary division (V2) of the trigeminal nerve", ["trigeminal_n_v2_infraorbital_branch", "zan_maxillary_nerve"], ["repo_textbook"]),
    ("zygomatic_v2", "Zygomatic nerve (V2): zygomaticofacial and zygomaticotemporal branches", "עצב הלחי (V2)", [], "trigeminal_n_v2_zygomatic_branch", "CN V2",
     "Maxillary division (V2)", ["trigeminal_n_v2_zygomatic_branch"], ["repo_textbook"]),
    ("auriculotemporal", "Auriculotemporal nerve (V3)", "עצב אוזן-רקה", ["ATN"], "trigeminal_n_v3_auriculotemporal_branch", "CN V3",
     "Mandibular division (V3), posterior trunk", ["trigeminal_n_v3_auriculotemporal_branch", "zan_posterior_division_of_mandibular_nerve"], ["repo_textbook"]),
    ("buccal_v3", "Buccal nerve (V3)", "עצב הלחי (V3)", [], "trigeminal_n_v3_buccal_branch", "CN V3",
     "Mandibular division (V3), anterior trunk", ["trigeminal_n_v3_buccal_branch", "zan_anterior_division_of_mandibular_nerve"], ["repo_textbook"]),
    ("mental", "Mental nerve (V3)", "עצב הסנטר", [], "trigeminal_n_v3_mental_branch", "CN V3",
     "Inferior alveolar nerve <- mandibular division (V3)", ["trigeminal_n_v3_mental_branch", "trigeminal_n_v3_inferior_alveolar_branch"], ["repo_textbook"]),
    ("vagus_auricular", "Auricular branch of the vagus nerve (Arnold's nerve)", "ענף האוזן של עצב התועה", ["ABVN"], None, "CN X",
     "Vagus nerve (CN X), superior ganglion", ["zan_vagus_nerve_x"], ["textbook_recalled"]),
    # --- cervical plexus (ventral rami) and the dorsal rami of the head and neck ---
    ("great_auricular", "Great auricular nerve", "עצב האוזן הגדול", ["GAN"], "great_auricular_n", None,
     "Cervical plexus (C2-C3 ventral rami)", ["great_auricular_n"], ["repo_textbook"]),
    ("lesser_occipital", "Lesser occipital nerve", "עצב העורף הקטן", ["LON"], "lesser_occipital_n", None,
     "Cervical plexus (C2 ventral ramus)", ["lesser_occipital_n"], ["repo_textbook"]),
    ("transverse_cervical", "Transverse cervical nerve (transverse cutaneous nerve of the neck)", "עצב הצוואר הרוחבי", ["TCN"], "transverse_cervical_n", None,
     "Cervical plexus (C2-C3 ventral rami)", ["transverse_cervical_n"], ["repo_textbook"]),
    ("supraclavicular", "Supraclavicular nerves", "עצבים על-בריחיים", ["SCN"], "supraclavicular_n", None,
     "Cervical plexus (C3-C4 ventral rami)", ["supraclavicular_n"], ["repo_textbook"]),
    ("greater_occipital", "Greater occipital nerve", "עצב העורף הגדול", ["GON"], "greater_occipital_n", None,
     "Dorsal ramus of C2 (medial branch)", ["greater_occipital_n"], ["repo_textbook"]),
    ("third_occipital", "Third occipital nerve", "עצב העורף השלישי", ["TON"], "third_occipital_n", None,
     "Dorsal ramus of C3 (superficial medial branch)", ["third_occipital_n"], ["repo_textbook"]),
    ("dorsal_rami", "Posterior cutaneous branches of the dorsal rami (C4-L3)", "ענפים עוריים אחוריים של הרמוסים הגביים", [], "dorsal_ramus_lateral_branches", None,
     "Dorsal rami of the spinal nerves (medial branches above about T6, lateral branches below)", ["thoracic_medial_branch_t4", "thoracic_medial_branch_t2",
     "lumbar_medial_branch_l1", "zan_posterior_root_of_spinal_nerve"], ["repo_textbook"]),
    # --- trunk: intercostal / thoracoabdominal / subcostal / lumbar plexus ---
    ("intercostal_cut", "Intercostal nerves T2-T6: anterior cutaneous branches", "עצבים בין-צלעיים T2-T6 (ענפים עוריים קדמיים)", ["ICN"], "intercostal_n_t4_lateral_cutaneous", "T2-T6",
     "Ventral rami T2-T6 (intercostal nerves)", ["zan_intercostal_nerves"], ["repo_textbook"]),
    ("thoracoabdominal_cut", "Thoracoabdominal nerves T7-T11: anterior cutaneous branches", "עצבים חזה-בטניים T7-T11 (ענפים עוריים קדמיים)", [], "thoracoabdominal_n_t10_anterior_cutaneous", "T7-T11",
     "Ventral rami T7-T11 (the lower intercostal nerves continued into the abdominal wall)", ["zan_intercostal_nerves"], ["repo_textbook"]),
    ("subcostal_cut", "Subcostal nerve T12: anterior and lateral cutaneous branches", "עצב תת-צלעי T12 (ענפים עוריים)", [], "subcostal_n_lateral_cutaneous", "T12",
     "Ventral ramus T12", ["subcostal_n_lateral_cutaneous", "subcostal_n_anterior_cutaneous", "subcostal_n"], ["repo_textbook"]),
    ("intercostobrachial", "Intercostobrachial nerve", "עצב בין-צלעי-זרועי", ["ICBN"], None, "T2",
     "Lateral cutaneous branch of the 2nd intercostal nerve", [], ["textbook_recalled", "cirocchi2024"]),
    ("iliohypogastric", "Iliohypogastric nerve", "עצב כסל-תת-בטני", ["IHN"], "iliohypogastric_n", None,
     "Lumbar plexus (T12-L1)", ["iliohypogastric_n"], ["repo_textbook"]),
    ("ilioinguinal", "Ilioinguinal nerve", "עצב כסל-מפשעתי", ["IIN"], "ilioinguinal_n", None,
     "Lumbar plexus (L1)", ["ilioinguinal_n", "zan_ilio_inguinal_nerve"], ["repo_textbook"]),
    ("genitofemoral_femoral", "Genitofemoral nerve, femoral branch", "עצב מין-ירכי, ענף ירכי", ["GFN"], "genitofemoral_n", None,
     "Lumbar plexus (L1-L2), genitofemoral nerve", ["zan_femoral_branch_of_genitofemoral_nerve", "genitofemoral_n"], ["repo_textbook"]),
    # --- shoulder, arm, forearm, hand ---
    ("sup_lat_brachial", "Superior lateral cutaneous nerve of the arm (axillary nerve)", "עצב עורי צידי עליון של הזרוע", ["SLCNA"], None, "C5-C6",
     "Axillary nerve <- posterior cord <- brachial plexus", ["zan_superior_lateral_brachial_cutaneous_nerve", "axillary_n"], ["textbook_recalled"]),
    ("inf_lat_brachial", "Inferior lateral cutaneous nerve of the arm (radial nerve)", "עצב עורי צידי תחתון של הזרוע", ["ILCNA"], None, "C5-C6",
     "Radial nerve <- posterior cord", ["zan_inferior_lateral_brachial_cutaneous_nerve", "radial_n"], ["textbook_recalled"]),
    ("post_brachial", "Posterior cutaneous nerve of the arm (radial nerve)", "עצב עורי אחורי של הזרוע", ["PCNA"], None, "C5-C8",
     "Radial nerve <- posterior cord (in the axilla)", ["radial_n"], ["textbook_recalled"]),
    ("med_brachial", "Medial cutaneous nerve of the arm", "עצב עורי מדיאלי של הזרוע", ["MBCN"], "medial_cutaneous_n_arm", None,
     "Medial cord <- brachial plexus", ["zan_medial_brachial_cutaneous_nerve"], ["repo_textbook"]),
    ("lat_antebrachial", "Lateral cutaneous nerve of the forearm (musculocutaneous nerve)", "עצב עורי צידי של האמה", ["LABCN", "LACN"], None, "C5-C6",
     "Musculocutaneous nerve (terminal branch) <- lateral cord", ["zan_lateral_antebrachial_cutaneous_nerve", "musculocutaneous_n"], ["textbook_recalled"]),
    ("med_antebrachial", "Medial cutaneous nerve of the forearm", "עצב עורי מדיאלי של האמה", ["MABCN", "MACN"], "medial_cutaneous_n_forearm", None,
     "Medial cord <- brachial plexus", ["zan_medial_antebrachial_cutaneous_nerve", "zan_anterior_branch_of_medial_antebrachial_cutaneous_nerve",
     "zan_posterior_branch_of_medial_antebrachial_cutaneous_nerve"], ["repo_textbook"]),
    ("post_antebrachial", "Posterior cutaneous nerve of the forearm (radial nerve)", "עצב עורי אחורי של האמה", ["PABCN", "PACN"],
     "posterior_cutaneous_n_forearm", None,     # Q529: own mesh (split from the Z posterior femoral cutaneous object) + registry node
     "Radial nerve <- posterior cord (in the arm)", ["posterior_cutaneous_n_forearm", "radial_n"], ["textbook_recalled"]),
    ("superficial_radial", "Superficial branch of the radial nerve", "ענף שטחי של העצב הרדיאלי", ["SBRN", "SRN"], "radial_n_superficial_branch", None,
     "Radial nerve <- posterior cord", ["radial_n_superficial_branch", "zan_dorsal_digital_branches_of_radial_nerve"], ["repo_textbook"]),
    ("dorsal_ulnar", "Dorsal (cutaneous) branch of the ulnar nerve", "ענף גבי של העצב האולנרי", ["DBUN", "DCBUN"], "ulnar_n_dorsal_cutaneous_branch", None,
     "Ulnar nerve <- medial cord", ["zan_dorsal_branch_of_ulnar_nerve", "zan_dorsal_digital_branches_of_ulnar_nerve"], ["repo_textbook"]),
    ("palmar_median", "Palmar cutaneous branch of the median nerve", "ענף עורי כפי של העצב המדיאני", ["PCBMN"], None, "C6-C7",
     "Median nerve (arises above the wrist, passes superficial to the flexor retinaculum)", ["zan_palmar_branch_of_median_nerve"], ["textbook_recalled"]),
    ("palmar_ulnar", "Palmar cutaneous branch of the ulnar nerve", "ענף עורי כפי של העצב האולנרי", [], None, "C8-T1",
     "Ulnar nerve <- medial cord", ["ulnar_n"], ["textbook_recalled"]),
    ("median_digital", "Palmar digital nerves of the median nerve", "עצבי האצבעות הכפיים של המדיאני", [], "median_n_palmar_digital_nn", None,
     "Median nerve", ["zan_proper_palmar_digital_branches_of_median_nerve", "zan_common_palmar_digital_branches_of_median_nerve"], ["repo_textbook"]),
    ("ulnar_superficial", "Superficial branch of the ulnar nerve (palmar digital nerves)", "ענף שטחי של העצב האולנרי", [], "ulnar_n_superficial_branch", None,
     "Ulnar nerve", ["ulnar_n_superficial_branch", "zan_proper_palmar_digital_branches_of_ulnar_nerve"], ["repo_textbook"]),
    # --- buttock, perineum, lower limb ---
    ("cluneal_superior", "Superior cluneal nerves", "עצבי העכוז העליונים", [], "cluneal_nn_superior", None,
     "Lateral branches of the dorsal rami (lumbar)", [], ["repo_textbook", "karl2022"]),
    ("cluneal_middle", "Middle cluneal nerves", "עצבי העכוז האמצעיים", [], "cluneal_nn_middle", None,
     "Lateral branches of the dorsal rami (sacral)", [], ["repo_textbook", "karl2022"]),
    ("perforating_cutaneous", "Perforating cutaneous nerve", "העצב העורי המנקב", ["PCN"], "perforating_cutaneous_n", None,
     "Sacral plexus (S2-S3)", ["perforating_cutaneous_n"], ["repo_textbook"]),
    ("pudendal", "Pudendal nerve (inferior anal / rectal and perineal nerves)", "עצב הערווה (פודנדלי)", [], "pudendal_n", None,
     "Sacral plexus (S2-S4)", ["pudendal_n", "dorsal_n_penis"], ["repo_textbook"]),
    ("lfcn", "Lateral femoral cutaneous nerve", "עצב עורי צידי של הירך", ["LFCN", "LCNT"], "lateral_femoral_cutaneous_n", None,
     "Lumbar plexus (L2-L3 posterior divisions)", ["lateral_femoral_cutaneous_n", "lacn_anterior_branch", "lacn_posterior_branch"], ["repo_textbook", "wludyka2025"]),
    ("femoral_ant_cut", "Anterior cutaneous branches of the femoral nerve", "ענפים עוריים קדמיים של העצב הפמורלי", ["ACBFN"], "femoral_n_anterior_cutaneous_branches", None,
     "Femoral nerve <- lumbar plexus", ["femoral_n_anterior_cutaneous_branches", "femoral_n"], ["repo_textbook"]),
    ("obturator_cut", "Cutaneous branch of the obturator nerve", "ענף עורי של העצב האובטורטורי", [], "obturator_n_cutaneous_branch", None,
     "Obturator nerve, anterior division <- lumbar plexus", ["obturator_n"], ["repo_textbook"]),
    ("pfcn", "Posterior femoral cutaneous nerve (posterior cutaneous nerve of the thigh)", "עצב עורי אחורי של הירך", ["PFCN", "PCNT"], "posterior_femoral_cutaneous_n", None,
     "Sacral plexus (S1-S3)", ["posterior_femoral_cutaneous_n"], ["repo_textbook"]),
    ("saphenous", "Saphenous nerve", "העצב הספנוסי", ["SN"], "saphenous_n", None,
     "Femoral nerve <- lumbar plexus", ["saphenous_n", "saphenous_n_medial_crural_branches"], ["repo_textbook"]),
    ("infrapatellar", "Infrapatellar branch of the saphenous nerve", "ענף תת-פיקתי של העצב הספנוסי", ["IPBSN"], "saphenous_n_infrapatellar_branch", None,
     "Saphenous nerve <- femoral nerve", ["saphenous_n_infrapatellar_branch"], ["repo_textbook"]),
    ("lat_sural_cut", "Lateral sural cutaneous nerve (common fibular nerve)", "עצב עורי צידי של השוק", ["LSCN"], "common_fibular_n_lateral_sural_cutaneous_n", None,
     "Common fibular nerve <- sciatic nerve", ["common_fibular_n"], ["repo_textbook"]),
    ("sural", "Sural nerve (with the medial sural cutaneous nerve)", "העצב הסורלי", [], "sural_n", None,
     "Medial sural cutaneous nerve (tibial) + sural communicating branch (common fibular)", ["sural_n", "tibial_n_medial_sural_cutaneous_n",
     "zan_sural_communicating_branch_of_common_fibular_nerve"], ["repo_textbook", "jackson2023"]),
    ("superficial_fibular", "Superficial fibular (peroneal) nerve: medial and intermediate dorsal cutaneous nerves", "העצב הפיבולרי השטחי", ["SFN", "SPN"],
     "superficial_fibular_n_medial_dorsal_cutaneous_n", None, "Common fibular nerve <- sciatic nerve",
     ["superficial_fibular_n", "superficial_fibular_n_medial_dorsal_cutaneous_n", "superficial_fibular_n_intermediate_dorsal_cutaneous_n",
      "zan_dorsal_digital_branches_of_superficial_fibular_nerve"], ["repo_textbook"]),
    ("deep_fibular", "Deep fibular (peroneal) nerve, medial terminal (cutaneous) branch", "העצב הפיבולרי העמוק", ["DFN", "DPN"], "deep_fibular_n_medial_terminal_branch", None,
     "Common fibular nerve <- sciatic nerve", ["deep_fibular_n", "zan_dorsal_digital_branches_of_deep_fibular_nerve"], ["repo_textbook"]),
    ("medial_calcaneal", "Medial calcaneal branches of the tibial nerve", "ענפי העקב המדיאליים", ["MCN"], "tibial_n_medial_calcaneal_branches", None,
     "Tibial nerve <- sciatic nerve", ["tibial_n_medial_calcaneal_branches"], ["repo_textbook"]),
    ("medial_plantar", "Medial plantar nerve (cutaneous and digital branches)", "העצב הכפי-רגלי המדיאלי", ["MPN"], "medial_plantar_n_digital_branches", None,
     "Tibial nerve", ["medial_plantar_n", "zan_proper_plantar_digital_branches_of_medial_plantar_nerve"], ["repo_textbook"]),
    ("lateral_plantar", "Lateral plantar nerve (superficial branch)", "העצב הכפי-רגלי הצידי", ["LPN"], "lateral_plantar_n_superficial_branch", None,
     "Tibial nerve", ["lateral_plantar_n", "zan_proper_plantar_digital_branches_of_lateral_plantar_nerve"], ["repo_textbook"]),
    # Q516: the lateral cutaneous branches drawn apart from the anterior ones (per-vertex map; appended so no earlier colour moves)
    ("intercostal_lat_cut", "Intercostal nerves T2-T6: lateral cutaneous branches", "עצבים בין-צלעיים T2-T6 (ענפים עוריים צדדיים)", [], "intercostal_n_t4_lateral_cutaneous", "T2-T6",
     "Ventral rami T2-T6 (intercostal nerves), lateral cutaneous branches at the mid-axillary line", ["zan_intercostal_nerves"], ["repo_textbook"]),
    ("thoracoabdominal_lat_cut", "Thoracoabdominal nerves T7-T11: lateral cutaneous branches", "עצבים חזה-בטניים T7-T11 (ענפים עוריים צדדיים)", [], None, "T7-T11",
     "Ventral rami T7-T11, lateral cutaneous branches at the mid-axillary line", ["zan_intercostal_nerves"], ["textbook_recalled"]),
    # --- Q541: last in the list, so no earlier nerve changes its colour ---
    ("genitofemoral_genital", "Genitofemoral nerve, genital branch", "עצב מין-ירכי, ענף מיני", ["GFN"], "genitofemoral_n", None,
     "Lumbar plexus (L1-L2), genitofemoral nerve; through the inguinal canal", ["genitofemoral_n"], ["repo_textbook", "rab2001", "akita1999"]),
]

# region -> (dominant nerve or None, other nerves sharing it, note). Dominant = the nerve judged to cover most of the region (our convention).
R = {
    # head
    "frontal_region": ("supraorbital", ["supratrochlear"], "Supratrochlear medially, supraorbital over the rest of the forehead."),
    "parietal_region": ("supraorbital", ["greater_occipital", "auriculotemporal"], "The supraorbital nerve reaches the vertex; behind it the greater occipital."),
    "temporal_region": ("auriculotemporal", ["zygomatic_v2"], "Zygomaticotemporal (V2) over the anterior temple."),
    "occipital_region": ("greater_occipital", ["lesser_occipital", "third_occipital"], ""),
    "eyebrow": ("supraorbital", ["supratrochlear"], ""),
    "orbital_region": ("lacrimal", ["supraorbital", "infratrochlear", "infraorbital"], "Upper lid V1 (lacrimal laterally, supraorbital / supratrochlear, infratrochlear medially); lower lid infraorbital (V2)."),
    "infra_orbital_region": ("infraorbital", [], ""),
    "nasal_region": ("external_nasal", ["infratrochlear", "infraorbital"], "Dorsum and tip V1 (external nasal, infratrochlear); the side of the nose infraorbital (V2)."),
    "zygomatic_region": ("zygomatic_v2", ["infraorbital"], ""),
    "buccal_region": ("buccal_v3", ["infraorbital"], ""),
    "parotideomasseteric_region": ("great_auricular", ["auriculotemporal", "buccal_v3"], "Over the parotid and the angle of the mandible: the great auricular nerve (C2-C3), not the trigeminal."),
    "oral_region": ("infraorbital", ["mental"], "Upper lip infraorbital (V2), lower lip mental (V3)."),
    "philtrum": ("infraorbital", [], ""),
    "tubercle_of_upper_lip": ("infraorbital", [], ""),
    "angle_of_mouth": ("mental", ["infraorbital"], ""),
    "labial_commissure": ("mental", ["infraorbital"], ""),
    "nasolabial_sulcus": ("infraorbital", [], ""),
    "mental_region": ("mental", [], ""),
    "mentolabial_sulcus": ("mental", [], ""),
    # ear (recalled split: auriculotemporal in front, great auricular below and behind, lesser occipital above behind, vagus in the concha)
    "tragus": ("auriculotemporal", [], ""),
    "anterior_notch_of_auricle": ("auriculotemporal", [], ""),
    "concha_of_auricle": ("vagus_auricular", ["great_auricular"], ""),
    "cavity_of_concha": ("vagus_auricular", ["great_auricular"], ""),
    "cymba_conchae": ("vagus_auricular", ["great_auricular"], ""),
    "eminentia_conchae": ("great_auricular", ["vagus_auricular"], "The cranial (back) surface of the concha."),
    "helix": ("great_auricular", ["auriculotemporal", "lesser_occipital"], ""),
    "antihelix": ("great_auricular", ["auriculotemporal"], ""),
    "crura_of_antihelix": ("great_auricular", ["auriculotemporal"], ""),
    "scapha": ("great_auricular", ["auriculotemporal"], ""),
    "fossa_antihelica": ("great_auricular", ["auriculotemporal"], ""),
    "triangular_fossa": ("auriculotemporal", ["great_auricular"], ""),
    "eminentia_fossae_triangularis": ("great_auricular", ["auriculotemporal"], ""),
    "eminentia_scaphae": ("great_auricular", ["lesser_occipital"], ""),
    "apex_of_auricle": ("lesser_occipital", ["great_auricular"], ""),
    "auricular_tubercle": ("great_auricular", ["lesser_occipital"], ""),
    "antitragus": ("great_auricular", [], ""),
    "intertragic_incisure": ("great_auricular", ["auriculotemporal", "vagus_auricular"], ""),
    "lobule_of_auricle": ("great_auricular", [], ""),
    "auricular_region": ("great_auricular", ["auriculotemporal", "lesser_occipital", "vagus_auricular"], ""),
    "posterior_auricular_groove": ("great_auricular", ["lesser_occipital", "vagus_auricular"], ""),
    "mastoid_region": ("lesser_occipital", ["great_auricular"], ""),
    # neck
    "submental_triangle": ("transverse_cervical", [], ""),
    "submandibular_triangle": ("transverse_cervical", ["great_auricular"], ""),
    "carotid_triangle": ("transverse_cervical", [], ""),
    "muscular_triangle": ("transverse_cervical", ["supraclavicular"], ""),
    "sternocleidomastoid_region": ("transverse_cervical", ["great_auricular", "supraclavicular"], ""),
    "lateral_region_of_neck": ("supraclavicular", ["lesser_occipital", "great_auricular"], "The posterior triangle: supraclavicular nerves below, lesser occipital / great auricular above."),
    "lesser_supraclavicular_fossa": ("supraclavicular", [], ""),
    "greater_supraclavicular_fossa": ("supraclavicular", [], ""),
    "posterior_region_of_neck": ("dorsal_rami", ["third_occipital", "greater_occipital"], "Dorsal rami C3-C5 (third occipital at the top)."),
    # thorax, abdomen
    "infraclavicular_fossa": ("supraclavicular", ["intercostal_cut"], ""),
    "deltopectoral_triangle": ("supraclavicular", ["intercostal_cut"], ""),
    "pectoral_region": ("intercostal_cut", ["supraclavicular"], "Supraclavicular nerves down to about the 2nd rib, intercostal nerves (anterior / lateral cutaneous) below."),
    "mammary_region": ("intercostal_cut", [], "Anterior and lateral cutaneous branches of about T3-T5."),
    "inframammary_region": ("intercostal_cut", ["thoracoabdominal_cut"], ""),
    "presternal_region": ("intercostal_cut", ["supraclavicular"], "Anterior cutaneous branches T2-T6."),
    "epigastric_region": ("thoracoabdominal_cut", [], "Anterior cutaneous branches T7-T9."),
    "hypochondriac_region": ("thoracoabdominal_cut", [], "Anterior and lateral cutaneous branches T7-T9."),
    "umbilical_region": ("thoracoabdominal_cut", [], "T10 at the umbilicus."),
    "umbilicus": ("thoracoabdominal_cut", [], "T10."),
    "lateral_region_of_abdomen": ("thoracoabdominal_cut", ["subcostal_cut"], "Lateral cutaneous branches T10-T12."),
    "hypogastric_region": ("iliohypogastric", ["subcostal_cut"], "Suprapubic skin: iliohypogastric (anterior cutaneous branch), subcostal above."),
    "inguinal_region": ("ilioinguinal", ["iliohypogastric", "genitofemoral_femoral"], ""),
    "lateral_region_of_thorax": ("intercostal_lat_cut", ["thoracoabdominal_lat_cut", "intercostobrachial"], "Lateral cutaneous branches of the intercostal nerves."),
    # back
    "scapular_region": ("dorsal_rami", ["intercostal_cut", "supraclavicular"], "Medial part dorsal rami; lateral part lateral cutaneous branches of the intercostal nerves; supraclavicular over the acromion."),
    "interscapular_region": ("dorsal_rami", [], ""),
    "infrascapular_region": ("dorsal_rami", ["intercostal_cut"], ""),
    "triangle_of_auscultation": ("dorsal_rami", [], ""),
    "vertebral_region": ("dorsal_rami", [], ""),
    "lumbar_region": ("dorsal_rami", ["cluneal_superior", "subcostal_cut", "iliohypogastric"], ""),
    "sacral_region": ("cluneal_middle", ["dorsal_rami"], ""),
    "gluteal_region": ("cluneal_superior", ["cluneal_middle", "pfcn", "iliohypogastric", "subcostal_cut"], "Superior cluneal (upper), middle cluneal (medial), inferior cluneal branches of the PFCN (lower), lateral cutaneous branches of the iliohypogastric / subcostal (upper lateral)."),
    "gluteal_fold": ("pfcn", ["perforating_cutaneous"], "Inferior cluneal branches of the posterior femoral cutaneous nerve."),
    "anal_region": ("pudendal", ["perforating_cutaneous"], "Inferior anal (rectal) nerves."),
    "urogenital_region": ("pudendal", ["ilioinguinal", "genitofemoral_genital", "pfcn"], "Penis / clitoris and the posterior part pudendal; mons and root ilioinguinal; anterolateral scrotum / labium majus the genital branch of the genitofemoral (contested: sensory there in 72 % of 64 halves in Rab 2001, 35 % of 54 in Akita 1999); lateral: perineal branch of the PFCN."),
    # upper limb
    "deltoid_region": ("sup_lat_brachial", ["supraclavicular"], ""),
    "anterior_region_of_arm": ("med_brachial", ["inf_lat_brachial", "sup_lat_brachial", "intercostobrachial"], "Medial half medial cutaneous nerve of the arm (+ intercostobrachial); lateral half the lateral cutaneous nerves."),
    "posterior_region_of_arm": ("post_brachial", ["inf_lat_brachial", "intercostobrachial"], ""),
    "lateral_bicipital_groove": ("inf_lat_brachial", [], ""),
    "medial_bicipital_groove": ("med_brachial", ["intercostobrachial"], ""),
    "anterior_region_of_elbow": ("lat_antebrachial", ["med_antebrachial"], "Lateral half LABCN, medial half MABCN."),
    "cubital_fossa": ("lat_antebrachial", ["med_antebrachial"], ""),
    "posterior_region_of_elbow": ("post_antebrachial", ["med_antebrachial"], ""),
    "anterior_region_of_forearm": ("lat_antebrachial", ["med_antebrachial"], "Radial half LABCN, ulnar half MABCN."),
    "posterior_region_of_forearm": ("post_antebrachial", ["lat_antebrachial", "med_antebrachial"], ""),
    "lateral_border_of_forearm": ("lat_antebrachial", [], ""),
    "medial_border_of_forearm": ("med_antebrachial", [], ""),
    "radial_foveola": ("superficial_radial", ["lat_antebrachial"], "The anatomical snuffbox."),
    "anterior_region_of_wrist": ("palmar_median", ["lat_antebrachial", "med_antebrachial", "palmar_ulnar"], ""),
    "posterior_region_of_wrist": ("superficial_radial", ["dorsal_ulnar", "post_antebrachial"], ""),
    "dorsum_of_hand": ("superficial_radial", ["dorsal_ulnar"], "Radial side superficial radial, ulnar side dorsal branch of the ulnar nerve: about half each (the border varies)."),
    "palm": ("palmar_median", ["palmar_ulnar"], "Central / radial palm palmar cutaneous branch of the median; hypothenar the ulnar."),
    # lower limb
    "anterior_region_of_thigh": ("femoral_ant_cut", ["lfcn", "obturator_cut", "genitofemoral_femoral"], "Anterior cutaneous branches of the femoral nerve in the middle; LFCN laterally; obturator medially (distal third)."),
    "femoral_triangle": ("genitofemoral_femoral", ["ilioinguinal", "femoral_ant_cut"], ""),
    "hip_region": ("lfcn", ["subcostal_cut", "iliohypogastric"], ""),
    "posterior_region_of_thigh": ("pfcn", ["lfcn", "obturator_cut"], ""),
    "anterior_region_of_knee": ("infrapatellar", ["femoral_ant_cut", "lfcn"], "The patellar plexus: infrapatellar branch below and medially, femoral anterior cutaneous branches and LFCN above."),
    "posterior_region_of_knee": ("pfcn", ["lat_sural_cut", "sural"], ""),
    "popliteal_fossa": ("pfcn", [], ""),
    "anterior_region_of_leg": ("superficial_fibular", ["saphenous", "lat_sural_cut"], "Lower anterolateral leg superficial fibular; medial (tibial) side saphenous; upper lateral lateral sural cutaneous."),
    "posterior_region_of_leg": ("sural", ["saphenous", "pfcn", "lat_sural_cut"], ""),
    "anterior_region_of_ankle": ("superficial_fibular", ["saphenous"], ""),
    "medial_malleolus": ("saphenous", [], ""),
    "lateral_malleolus": ("sural", [], ""),
    "medial_retromalleolar_region": ("saphenous", ["medial_calcaneal"], ""),
    "lateral_retromalleolar_region": ("sural", [], ""),
    "dorsum_of_foot": ("superficial_fibular", ["deep_fibular", "sural", "saphenous"], "Deep fibular only in the first web space; sural on the lateral border; saphenous on the medial border."),
    "medial_border_of_foot": ("saphenous", ["superficial_fibular", "medial_plantar"], ""),
    "lateral_border_of_foot": ("sural", ["lateral_plantar"], ""),
    "heel_region": ("medial_calcaneal", ["sural"], ""),
    "sole": ("medial_plantar", ["lateral_plantar", "medial_calcaneal"], "Medial sole medial plantar, lateral sole lateral plantar, heel medial calcaneal."),
    "hallucial_eminence": ("medial_plantar", [], ""),
    "metatarsal_region": ("medial_plantar", ["lateral_plantar", "superficial_fibular"], "This page's mesh wraps the forefoot (plantar and dorsal parts): plantar medial / lateral plantar, dorsal superficial fibular."),
    "medial_part_of_longitudinal_arch_of_foot": ("medial_plantar", ["saphenous"], ""),
    "lateral_part_of_longitudinal_arch_of_foot": ("lateral_plantar", ["sural"], ""),
    "proximal_transverse_arch_of_foot": ("medial_plantar", ["lateral_plantar"], ""),
    "distal_transverse_arch_of_foot": ("medial_plantar", ["lateral_plantar"], ""),
}
# one mesh joins several separate digital territories: NOT resolved (candidates only)
NR = {
    "palmar_surfaces_of_digits_of_hand": (["median_digital", "ulnar_superficial"], "One mesh for all five fingers: median palmar digital nerves (thumb to the radial half of the ring finger) and ulnar (the ulnar one and a half fingers) cannot be told apart on it."),
    "dorsal_surfaces_of_digits_of_hand": (["superficial_radial", "dorsal_ulnar", "median_digital"], "One mesh for all five fingers: superficial radial, dorsal ulnar, and the median's digital nerves over the distal dorsal phalanges."),
    "nail_plate": (["median_digital", "ulnar_superficial"], "Nail beds of all fingers in one mesh (mostly palmar digital nerves)."),
    "perionyx": (["median_digital", "ulnar_superficial"], "Nail folds of all fingers in one mesh."),
    "dorsal_surfaces_of_digits_of_foot": (["superficial_fibular", "deep_fibular", "sural"], "One mesh for all five toes: superficial fibular, deep fibular (first web), sural (fifth toe)."),
    "plantar_surfaces_of_digits_of_foot": (["medial_plantar", "lateral_plantar"], "One mesh for all five toes: medial plantar (medial 3.5 toes) and lateral plantar (lateral 1.5)."),
    "nail_plate_foot": (["medial_plantar", "lateral_plantar", "superficial_fibular"], "Nail beds of all toes in one mesh."),
    "perionyx_foot": (["medial_plantar", "lateral_plantar", "superficial_fibular"], "Nail folds of all toes in one mesh."),
}

CONVENTION = ("Each skin region of this page is coloured by ONE peripheral (named) cutaneous nerve: the one judged to cover most of the region "
              "(textbook territories: the repository's nerve records, Gray's Anatomy for Students / Moore; a few nerves recalled, badged). A region "
              "two or more nerves share is marked 'mixed' and its card lists every nerve; a region whose single mesh joins several separate "
              "territories (fingers, toes, nail beds) is NOT resolved and painted neutral. This is our region-level reading of the textbook maps, "
              "not a measurement on this body.")
ERROR_BOUND = ("Region-level: a 'mixed' region is coloured by one nerve only (error up to the region's whole extent). Cutaneous territories overlap "
               "at their borders and vary between people (e.g. the dorsum of the hand, radial vs ulnar); the territories were not re-read from a "
               "figure this round: the textbook ones are recalled except where a repository record or a PubMed abstract states them.")


def public(t):
    """the record's wording, with the one term the public pages may not carry put in its synonym (external acoustic = auditory meatus)"""
    return t.replace("acoustic meatus", "auditory meatus")


def registry():
    out = {}
    for f in sorted(glob.glob(str(REPO / "data/nerves/*.json"))):
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        if isinstance(d, list):
            for e in d:
                out[e["id"]] = e
    return out


def colours(keys):
    """One colour per nerve, in list order (head -> trunk -> arm -> leg): golden-angle hue steps with alternating lightness so two nerves next to
    each other in the list -- usually neighbours on the body -- never look alike. A display convention, nothing measured."""
    out = {}
    for i, k in enumerate(keys):
        h = (i * 137.508) % 360
        light = (0.40, 0.55, 0.47)[i % 3]
        r, g, b = colorsys.hls_to_rgb(h / 360, light, 0.62)
        out[k] = "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))
    return out


def main() -> int:
    reg = registry()
    derm = json.loads(Q450.read_text(encoding="utf-8"))["dermatomes"]["regions"]
    col = colours([n[0] for n in N])
    nerves = {}
    for key, label, he, ab, rid, roots, origin, structs, src in N:
        rec = reg.get(rid) if rid else None
        if rid and rec is None:
            raise SystemExit(f"{key}: registry id {rid} not found")
        rr = roots or (rec or {}).get("root_contributions")
        if not rr:
            raise SystemExit(f"{key}: no roots")
        nerves[key] = {"label": label, "he": he, "abbr": ab, "colour": col[key], "roots": rr, "origin": origin, "registry_id": rid,
                       "territory": public("; ".join(t for t in (rec or {}).get("targets", []) if " " in t)) or None,
                       "structures": structs, "src": src, "recalled": "textbook_recalled" in src}
    regions, missing = {}, []
    for base in derm:
        if base in NR:
            cand, why = NR[base]
            regions[base] = {"dom": None, "also": cand, "status": "not_resolved", "note": why}
            missing.append({"region": base, "why": why, "candidates": cand})
            continue
        if base not in R:
            raise SystemExit(f"skin region {base} has no entry (no silent gaps)")
        dom, also, note = R[base]
        for k in [dom] + also:
            if k not in nerves:
                raise SystemExit(f"{base}: unknown nerve {k}")
        regions[base] = {"dom": dom, "also": also, "status": "mixed" if also else "single"}
        if note:
            regions[base]["note"] = note
    extra = sorted(set(R) | set(NR))
    stray = [b for b in extra if b not in derm]
    if stray:
        raise SystemExit(f"entries for regions the page does not have: {stray}")
    used = {k for v in regions.values() for k in ([v["dom"]] if v["dom"] else []) + v["also"]}
    unused = [k for k in nerves if k not in used]
    if unused:
        raise SystemExit(f"nerves with no region: {unused}")
    out = {
        "schema": "nmsk.innervation.q475.v1", "round": "Q475", "generated": datetime.date.today().isoformat(),
        "doc": "The skin of the Base pages by peripheral (named) cutaneous nerve; the third layer ('cut') of the Muscle innervation mode. "
               "Built by scripts/anatomy/q475/build_q475.py; merged into each Base sidecar (innervation_q322.json, key q475) by build_sidecar_q322.py.",
        "sources": SOURCES, "nerves": nerves, "regions": regions, "not_resolved_colour": "#cfd4d8",
        "convention": CONVENTION, "error_bound": ERROR_BOUND, "missing_regions": missing,
        "coverage": {"regions": len(regions), "single": sum(1 for v in regions.values() if v["status"] == "single"),
                     "mixed": sum(1 for v in regions.values() if v["status"] == "mixed"), "not_resolved": len(missing), "nerves": len(nerves),
                     "recalled_nerves": sorted(k for k, v in nerves.items() if v["recalled"])},
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(REPO)}: {len(nerves)} nerves, {len(regions)} regions ({out['coverage']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
