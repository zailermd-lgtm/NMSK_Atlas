#!/usr/bin/env python3
"""Q516: the skin of the Base pages labelled PER VERTEX by dermatome and by peripheral cutaneous nerve.

Owner, 2026-12-30 (translated): "The dermatomes, plexus and cutaneous sensory distribution are not correct. Improve and make
them precise." Q450 / Q475 gave each skin REGION mesh one colour, so every border followed a mesh seam. This builder labels
every skin vertex from landmarks located on THIS body's bones and skin; the region meshes are used only to say which body part a
vertex belongs to (head / neck / trunk / upper limb / lower limb), never for a border.

Sources (see SOURCES; nothing here is measured on a patient):
  isncsci2019  Rupp et al. 2021 (ISNCSCI, revised 2019; PMID 34108832, doi 10.46292/sci2702-1): the 28 key sensory points.
               The location text of every key point was read on PMC (PMC8152171) this round; each key point is located on this
               body (bones / skin) and must carry its own level (checked here and by the verifier).
  lee2008      Lee, McPhee, Stringer 2008 (PMID 18470936, doi 10.1002/ca.20636): evidence-based dermatome map. Abstract read on
               PubMed; the map figure itself is not reachable here, so the BAND LAYOUT between the key points (C5-T1 arm order,
               the L1-S2 leg spiral, the S3-S5 saddle, the trigeminal face) is recalled from it: badged "recalled / unverified".
  textbook     cutaneous nerve territories (Gray's Anatomy for Students / Moore, as in Q475): recalled / unverified unless a Q475
               PubMed source covers the nerve.
Every border is a RULE between landmarks ("rule-based / our convention"); its error bound in mm is in BORDERS below.

    python3 scripts/anatomy/q516/build_q516.py [--src /abs/build/q309]   # writes data/derived/Q516_skin_<page>.json for both pages
The regen never runs this script: scripts/anatomy/q322/build_sidecar_q322.py merges the committed files into each sidecar.
"""
from __future__ import annotations

import base64
import copy
import datetime
import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q340"))
from conform_palm_q340 import read_page, dec, stem_of  # noqa: E402
# Q524: the public sidecar's banned terms (scripts/anatomy/q322/build_sidecar_q322.py BAN), kept out of the base64 border field too
BAN = re.compile(r"ultrasound|hounsfield|t1_se|imaging_tissues|tissue table|nmskultrasound|acoustic|mrayl|b-mode|inject|botul|toxin|needle|"
                 r"bont|\bdose|motor.point|sonograph", re.I)

PAGES = {"base_m": "viewer_zan_atlas", "base_f": "viewer_base_female"}
OUT = REPO / "data/derived/Q516_skin_{page}.json"
FORCE = False   # never paint a key point by hand: the rules must give it its level

DERM = [f"C{i}" for i in range(2, 9)] + [f"T{i}" for i in range(1, 13)] + [f"L{i}" for i in range(1, 6)] + ["S1", "S2", "S3", "S4-5"] + \
       ["CN V1", "CN V2", "CN V3", "CN X"]
DI = {k: i for i, k in enumerate(DERM)}
TRUNK_LV = ["C4", "T1"] + [f"T{i}" for i in range(2, 13)] + ["L1", "L2", "L3"]

# cutaneous nerve keys (the Q475 keys; intercostal / thoracoabdominal now split into anterior and lateral cutaneous branches)
CUT = ["supraorbital", "supratrochlear", "lacrimal", "infratrochlear", "external_nasal", "infraorbital", "zygomatic_v2",
       "auriculotemporal", "buccal_v3", "mental", "vagus_auricular", "great_auricular", "lesser_occipital", "transverse_cervical",
       "supraclavicular", "greater_occipital", "third_occipital", "dorsal_rami", "intercostal_cut", "intercostal_lat_cut",
       "thoracoabdominal_cut", "thoracoabdominal_lat_cut", "subcostal_cut", "intercostobrachial", "iliohypogastric", "ilioinguinal",
       "genitofemoral_femoral", "sup_lat_brachial", "inf_lat_brachial", "post_brachial", "med_brachial", "lat_antebrachial",
       "med_antebrachial", "post_antebrachial", "superficial_radial", "dorsal_ulnar", "palmar_median", "palmar_ulnar",
       "median_digital", "ulnar_superficial", "cluneal_superior", "cluneal_middle", "perforating_cutaneous", "pudendal", "lfcn",
       "femoral_ant_cut", "obturator_cut", "pfcn", "saphenous", "infrapatellar", "lat_sural_cut", "sural", "superficial_fibular",
       "deep_fibular", "medial_calcaneal", "medial_plantar", "lateral_plantar",
       "genitofemoral_genital"]       # Q541: appended, so no earlier index moves
CI = {k: i for i, k in enumerate(CUT)}
# the sensory trigeminal divisions and the two new lateral-branch keys get colours of their own in the skin layers (a display convention:
# the Q450 motor colours of V1-V3 are three near-identical golds, unreadable side by side on the face)
DERM_COLOURS = {"CN V1": "#7b4f1d", "CN V2": "#e8b923", "CN V3": "#a7a83a", "CN X": "#2f6f73", "S4-5": "#7a1f3d"}
CUT_COLOURS = {"intercostal_lat_cut": "#5f8fb4", "thoracoabdominal_lat_cut": "#b48a5f", "genitofemoral_genital": "#ef8a2b"}

# ISNCSCI key sensory points (text verbatim from Rupp et al. 2021, read on PMC this round) -- located on this body in key_points()
KEY_TEXT = {
    "C2": "At least 1 cm lateral to the occipital protuberance (alternatively 3 cm behind the ear)",
    "C3": "Supraclavicular fossa (posterior to the clavicle) and at the midclavicular line",
    "C4": "Over the acromioclavicular joint",
    "C5": "Lateral (radial) side of the antecubital fossa (just proximal to elbow crease)",
    "C6": "Thumb, dorsal surface, proximal phalanx", "C7": "Middle finger, dorsal surface, proximal phalanx",
    "C8": "Little finger, dorsal surface, proximal phalanx",
    "T1": "Medial (ulnar) side of the antecubital fossa, just proximal to the medial epicondyle of the humerus",
    "T2": "Apex of the axilla", "T3": "Midclavicular line and the third intercostal space",
    "T4": "Fourth intercostal space (nipple line) at the midclavicular line",
    "T5": "Midclavicular line and the fifth intercostal space (midway between T4 and T6)",
    "T6": "Midclavicular line and the sixth intercostal space (level of xiphisternum)",
    "T7": "Midclavicular line and the seventh intercostal space (midway between T6 and T8)",
    "T8": "Midclavicular line and the eighth intercostal space (midway between T6 and T10)",
    "T9": "Midclavicular line and the ninth intercostal space (midway between T8 and T10)",
    "T10": "Midclavicular line and the tenth intercostal space (umbilicus)",
    "T11": "Midclavicular line and the eleventh intercostal space (midway between T10 and T12)",
    "T12": "Midclavicular line and the mid-point of the inguinal ligament",
    "L1": "Midway distance between the key sensory points for T12 and L2",
    "L2": "On the anterior-medial thigh at the midpoint of a line connecting the midpoint of the inguinal ligament (T12) and the medial femoral condyle",
    "L3": "Medial femoral condyle above the knee", "L4": "Medial malleolus",
    "L5": "Dorsum of the foot at the third metatarsal phalangeal joint", "S1": "Lateral heel (calcaneus)",
    "S2": "Mid-point of the popliteal fossa", "S3": "Ischial tuberosity or infragluteal fold",
    "S4-5": "Perianal area less than 1 cm lateral to the mucocutaneous junction (taken as one level)",
}

SOURCES = {
    "isncsci2019": {"citation": "Rupp R, Biering-Sorensen F, Burns SP, et al. International Standards for Neurological Classification of Spinal Cord Injury: "
                                "revised 2019. Top Spinal Cord Inj Rehabil 2021;27(2):1-22.", "label": "ISNCSCI 2019 key sensory points",
                    "doi": "10.46292/sci2702-1", "pmid": "34108832", "pmcid": "PMC8152171",
                    "note": "Key sensory point locations read on PMC this round (verified); each is located on this body and carries its own level. Q552: the S2 field behind the knee follows the worksheet's own chart."},
    "lee2008": {"citation": "Lee MWL, McPhee RW, Stringer MD. An evidence-based approach to human dermatomes. Clin Anat 2008;21(5):363-73.",
                "label": "Lee et al. 2008 (evidence-based dermatome map)", "doi": "10.1002/ca.20636", "pmid": "18470936",
                "note": "Abstract read on PubMed (verified citation); the map figure was not reachable: the band layout between the key points is "
                        "recalled from it -- recalled / unverified.", "recalled": True},
    "zhang2020": {"citation": "Zhang J, He Y, Wang S, et al. The erector spinae plane block causes only cutaneous sensory loss on ipsilateral posterior thorax: a prospective observational volunteer study. BMC Anesthesiol 2020;20(1):88.",
                  "label": "Zhang et al. 2020 (dorsal rami, 12 volunteers)", "doi": "10.1186/s12871-020-01002-0", "pmid": "32312233", "pmcid": "PMC7169010", "note": "Full text read on PMC (Q541)."},
    "rab2001": {"citation": "Rab M, Ebmer J, Dellon AL. Anatomic variability of the ilioinguinal and genitofemoral nerve: implications for the treatment of groin pain. Plast Reconstr Surg 2001;108(6):1618-23.",
                "label": "Rab et al. 2001 (groin and genital skin, 64 halves)", "doi": "10.1097/00006534-200111000-00029", "pmid": "11711938", "note": "Abstract read on PubMed (Q541)."},
    "akita1999": {"citation": "Akita K, Niga S, Yamato Y, et al. Anatomic basis of chronic groin pain with special reference to sports hernia. Surg Radiol Anat 1999;21(1):1-5.",
                  "label": "Akita et al. 1999 (inguinal cutaneous branches)", "doi": "10.1007/BF01635044", "pmid": "10370986", "note": "Abstract read on PubMed (Q541)."},
    "huang1997": {"citation": "Huang JC, Deletis V, Vodusek DB, Abbott R. Preservation of pudendal afferents in sacral rhizotomies. Neurosurgery 1997;41(2):411-5.",
                  "label": "Huang et al. 1997 (pudendal afferents by root)", "doi": "10.1097/00006123-199708000-00015", "pmid": "9257309", "note": "Abstract read on PubMed (Q541)."},
    "deletis1992": {"citation": "Deletis V, Vodusek DB, Abbott R, et al. Intraoperative monitoring of the dorsal sacral roots: minimizing the risk of iatrogenic micturition disorders. Neurosurgery 1992;30(1):72-5.",
                    "label": "Deletis et al. 1992 (dorsal penile / clitoral nerve)", "doi": "10.1227/00006123-199201000-00013", "pmid": "1738459", "note": "Abstract read on PubMed (Q541)."},
    "jaspars1997": {"citation": "Jaspars JJ, Posma AN, van Immerseel AA, Gittenberger-de Groot AC. The cutaneous innervation of the female breast and nipple-areola complex: implications for surgery. Br J Plast Surg 1997;50(4):249-59.",
                    "label": "Jaspars et al. 1997 (breast skin)", "doi": "10.1016/s0007-1226(97)91155-3", "pmid": "9215081", "note": "Abstract read on PubMed (Q541)."},
    "schlenz2000": {"citation": "Schlenz I, Kuzbari R, Gruber H, Holle J. The sensitivity of the nipple-areola complex: an anatomic study. Plast Reconstr Surg 2000;105(3):905-9.",
                    "label": "Schlenz et al. 2000 (nipple)", "doi": "10.1097/00006534-200003000-00012", "pmid": "10724249", "note": "Abstract read on PubMed (Q541)."},
    "gray1918": {"citation": "Gray H, Lewis WH (ed). Anatomy of the Human Body, 20th ed. Philadelphia: Lea & Febiger; 1918. Section IX, The Lumbosacral Plexus, figs. 825, 830, 831.",
                 "label": "Gray 1918 (cutaneous nerves of the lower limb, text and map)", "doi": "10.5962/bhl.title.20311",
                 "note": "Full text and figures read (Q552). Popliteal fossa and upper back of the leg = posterior femoral cutaneous; posterior branch of the lateral femoral cutaneous = trochanter to mid-thigh; infrapatellar = skin in front of the patella; iliohypogastric anterior branch = hypogastric region."},
    "feigl2020": {"citation": "Feigl GC, Schmid M, Zahn PK, Avila Gonzalez CA, Litz RJ. The posterior femoral cutaneous nerve contributes significantly to sensory innervation of the lower leg: an anatomical investigation. Br J Anaesth 2020;124(3):308-13.",
                  "label": "Feigl et al. 2020 (posterior femoral cutaneous n., 83 limbs)", "doi": "10.1016/j.bja.2019.10.026", "pmid": "31973825",
                  "note": "Abstract read on PubMed (Q552): the nerve ended at the popliteal level in 9.7 %, on the proximal lower leg in 45.7 %, on the distal lower leg in 44.6 %."},
    "gurney2025": {"citation": "Gurney Z, Wei KSK, Boote L, et al. Optimizing peripheral nerve block placement in hip surgery: a cadaveric study mapping the posterior cutaneous innervation. Clin Anat 2025;38(8):836-51.", "label": "Gurney et al. 2025 (posterolateral hip)", "doi": "10.1002/ca.24262", "pmid": "39952782", "note": "Abstract read on PubMed (Q541)."},
}

# every border we draw: rule-based / our convention, with the error bound we claim for it (mm on this body)
BORDERS = {
    "derm_trunk": {"rule": "Thoracic levels between ISNCSCI key heights at the midclavicular line (3rd-6th intercostal spaces located on this body's ribs, umbilicus, inguinal ligament) and the spinous-process heights behind, blended around the trunk so the bands slope down anteriorly as the ribs do.", "error_mm": 25},
    "derm_neck": {"rule": "C2 occipital scalp (behind the coronal plane through the tragus) and the angle of the jaw; C3 neck down to just above the clavicle; C4 cape over the clavicle, acromioclavicular joint and down to the 2nd rib.", "error_mm": 20},
    "derm_face": {"rule": "Trigeminal divisions: V1 above the palpebral fissure and on the nasal dorsum / tip, V2 between it and a line from the mouth corner to the tragus, V3 below; the scalp V1 / C2 border is the coronal plane through the tragus.", "error_mm": 10},
    "derm_arm": {"rule": "Arm coordinates (shoulder-elbow-wrist axis, angle from the radial line): C5 lateral arm to the lateral antecubital fossa, C6 radial forearm, thumb and index, C7 dorsal forearm mid-line and the middle finger, C8 ulnar hand and forearm, T1 medial elbow / forearm, T2 medial arm and axilla.", "error_mm": 25},
    "derm_hand": {"rule": "Digit rays from this body's metacarpals and phalanges: C6 rays 1-2, C7 ray 3, C8 rays 4-5 (borders at the ray mid-lines between).", "error_mm": 8},
    "derm_leg": {"rule": "Leg coordinates (hip-knee-ankle axis, angle from anterior): oblique L1 / L2 / L3 bands down the anterior thigh to the medial knee (through the ISNCSCI L1-L3 points), L4 medial leg, L5 anterolateral leg and dorsum, S1 lateral foot, heel and lower calf, S2 posterior thigh and popliteal fossa: from the lateral line of the limb across the back of the knee, ending 45 % of the way to the ankle, its edges read off the ISNCSCI chart (+-10 degrees).", "error_mm": 30},
    "derm_saddle": {"rule": "Concentric zones around the anus: S4-5 perianal, S3 out past the ischial tuberosity and infragluteal fold, S2 over the sacrum and medial buttock.", "error_mm": 15},
    "derm_genital": {"rule": "Mons, root of the penis and anterolateral scrotum / labium majus L1; penis / clitoris and the rest of the scrotum / labia S2; the perineum behind (behind the testes; posterior quarter of the vulva) S3; S4-5 from 30 mm in front of the anus. Both S2 and S3 carry genital afferents (dorsal nerve of the penis / clitoris to both, Deletis 1992; pudendal afferents S1 4 %, S2 60.5 %, S3 35.5 %, Huang 1997); no published skin border between them was found, so S2 stands for 'S2 more than S3': contested.", "error_mm": 25},
    "cut_hand": {"rule": "Palm: median radial 3 1/2 digits, ulnar 1 1/2 (border on the ring-finger axis); dorsum: superficial radial / dorsal ulnar split on the middle-finger axis (2 1/2 / 2 1/2 digits, the most common pattern in 150 hands, Sulaiman et al. 2015, doi 10.1007/s00276-014-1416-1; textbooks: radial 3 1/2 / ulnar 1 1/2); dorsal skin beyond the PIP joint (thumb: beyond the IP joint) of the median digits = median palmar digital nerves; palmar cutaneous branches over the proximal 55 % of the palm, from the wrist line on (front of the wrist: forearm nerves); palmar / dorsal sides by the atlas's own surface names.", "error_mm": 8},
    "cut_foot": {"rule": "Sole: medial calcaneal over the heel, medial plantar medial 3 1/2 toes, lateral plantar lateral 1 1/2 (ray 4 axis); dorsum: superficial fibular, deep fibular in the 1st web, sural on the lateral border and 5th toe, saphenous on the medial border back of the 1st metatarsal head; nail beds by the plantar digital nerves; dorsal / plantar side from the offset to the nearest foot bone and the atlas's own surface names (not the skin normal, which cancels on the double-sided foot skin).", "error_mm": 10},
    "cut_limb": {"rule": "Limb coordinates as for the dermatomes; textbook territories (Gray's / Moore, recalled). Back of the knee: the posterior femoral cutaneous field covers the popliteal fossa from the lateral line of the limb to 35 degrees behind the medial line, narrows below the joint line and ends 37 % of the way to the ankle; its edges are read off Gray 1918 fig. 831 (+-10 degrees). Neighbouring nerves share its medial and lateral margins.", "error_mm": 30},
    "cut_trunk": {"rule": "Ventral rami by the dermatome level, so the bands slope with the ribs (T2-T6 intercostal, T7-T11 thoracoabdominal, T12 subcostal). Anterior | lateral cutaneous branches: from 15 mm lateral to the midclavicular line at the 2nd rib through the medial edge of the areola (midclavicular line on the male page), then this body's lateral edge of rectus abdominis to the pubic tubercle; over the breast both branches overlap (Jaspars 1997, Schlenz 2000). Suprapubic iliohypogastric field = at the mid-line the lower 55 % of the T12 band above the inguinal ligament's line, closing as a quarter ellipse at the vertical line through the ligament's mid-point (skin of the hypogastric region, Gray 1918); lateral to it the T12 band is subcostal.", "error_mm": 30},
    "cut_dorsal_rami": {"rule": "Lateral limit = a curve: 0.6 of the way from the medial scapular border to the acromion at T2-T4, a fifth of the way from the scapular line to the posterior axillary line at the inferior angle, 0.9 of the scapular line at T12, down to the iliac crest. In 10 of 12 volunteers the numb skin after a dorsal-ramus block reached the scapular line, in none it passed the posterior axillary line (Zhang 2020); the reach of T2 toward the acromion is textbook, recalled.", "error_mm": 35},
    "cut_buttock": {"rule": "Superior cluneal below the iliac crest line of this body's hip bone; middle cluneal over the sacrum and medial buttock; inferior cluneal below an arch; perforating cutaneous at the inferomedial fold; lateral branches of the subcostal (to the greater trochanter) and iliohypogastric nn. as fields that narrow downward from the crest. Gray's / Moore, recalled; the posterolateral hip is reached by both (Gurney 2025).", "error_mm": 35},
    "cut_genital": {"rule": "Ilioinguinal: mons and root of the penis / anterior labium; genital branch of the genitofemoral: anterolateral scrotum / labium majus; pudendal: penis / clitoris, the rest and the perineum. Contested: the genital branch is sensory here in 72 % of 64 halves (Rab 2001: dominant 43.7 %, with the ilioinguinal 28.1 %; ilioinguinal alone 28.1 %) but in 35 % in Akita 1999.", "error_mm": 25},
    "cut_head": {"rule": "Trigeminal branches inside the divisions (supratrochlear medial forehead, lacrimal lateral upper lid, infratrochlear medial canthus, external nasal lower dorsum, zygomatic over the cheek bone and anterior temple, buccal lateral cheek); cervical plexus and dorsal rami behind and below.", "error_mm": 12},
}

HEAD = {"frontal_region", "parietal_region", "temporal_region", "occipital_region", "eyebrow", "orbital_region", "infra_orbital_region",
        "nasal_region", "zygomatic_region", "buccal_region", "parotideomasseteric_region", "oral_region", "philtrum", "tubercle_of_upper_lip",
        "angle_of_mouth", "labial_commissure", "nasolabial_sulcus", "mental_region", "mentolabial_sulcus", "mastoid_region"}
EAR = {"tragus", "anterior_notch_of_auricle", "concha_of_auricle", "cavity_of_concha", "cymba_conchae", "eminentia_conchae", "helix",
       "antihelix", "crura_of_antihelix", "scapha", "fossa_antihelica", "triangular_fossa", "eminentia_fossae_triangularis",
       "eminentia_scaphae", "apex_of_auricle", "auricular_tubercle", "antitragus", "intertragic_incisure", "lobule_of_auricle",
       "auricular_region", "posterior_auricular_groove"}
CONCHA = {"concha_of_auricle", "cavity_of_concha", "cymba_conchae"}
NECK = {"submental_triangle", "submandibular_triangle", "carotid_triangle", "muscular_triangle", "sternocleidomastoid_region",
        "lateral_region_of_neck", "lesser_supraclavicular_fossa", "greater_supraclavicular_fossa", "posterior_region_of_neck"}
UPPER = {"deltoid_region", "anterior_region_of_arm", "posterior_region_of_arm", "lateral_bicipital_groove", "medial_bicipital_groove",
         "anterior_region_of_elbow", "cubital_fossa", "posterior_region_of_elbow", "anterior_region_of_forearm", "posterior_region_of_forearm",
         "lateral_border_of_forearm", "medial_border_of_forearm", "radial_foveola", "anterior_region_of_wrist", "posterior_region_of_wrist",
         "dorsum_of_hand", "palm", "palmar_surfaces_of_digits_of_hand", "dorsal_surfaces_of_digits_of_hand", "nail_plate", "perionyx"}
LOWER = {"anterior_region_of_thigh", "femoral_triangle", "hip_region", "posterior_region_of_thigh", "anterior_region_of_knee",
         "posterior_region_of_knee", "popliteal_fossa", "anterior_region_of_leg", "posterior_region_of_leg", "anterior_region_of_ankle",
         "medial_malleolus", "lateral_malleolus", "medial_retromalleolar_region", "lateral_retromalleolar_region", "dorsum_of_foot",
         "dorsal_surfaces_of_digits_of_foot", "medial_border_of_foot", "lateral_border_of_foot", "heel_region", "sole", "hallucial_eminence",
         "metatarsal_region", "medial_part_of_longitudinal_arch_of_foot", "lateral_part_of_longitudinal_arch_of_foot",
         "proximal_transverse_arch_of_foot", "distal_transverse_arch_of_foot", "plantar_surfaces_of_digits_of_foot", "nail_plate_foot", "perionyx_foot"}
# Q533: foot skin surfaces whose atlas name fixes the side (see foot_coords)
FOOT_PLANTAR = {"sole", "medial_part_of_longitudinal_arch_of_foot", "lateral_part_of_longitudinal_arch_of_foot", "proximal_transverse_arch_of_foot",
                "distal_transverse_arch_of_foot", "plantar_surfaces_of_digits_of_foot"}
FOOT_DORSAL = {"dorsum_of_foot", "dorsal_surfaces_of_digits_of_foot", "nail_plate_foot", "perionyx_foot"}
HAND_PALMAR = {"palm", "palmar_surfaces_of_digits_of_hand"}
HAND_DORSAL = {"dorsum_of_hand", "dorsal_surfaces_of_digits_of_hand", "nail_plate", "perionyx", "posterior_region_of_wrist", "radial_foveola"}
GENITAL = ["urogenital_region", "skin_vulva_cvh", "skin_perineum_rule_q358"]
PELVIC = {"gluteal_region", "gluteal_fold", "sacral_region", "anal_region", "urogenital_region", "skin_vulva_cvh", "skin_perineum_rule_q358"}
ORD = ["first", "second", "third", "fourth", "fifth"]
RIBS = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth", "eleventh", "twelfth"]


def unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-9)


def lerp(a, b, t):
    return a + (b - a) * t


def smooth01(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


# ------------------------------------------------------------------------------------------------ page I/O
def load_page(src: Path, key: str):
    d = src / PAGES[key]
    man, blob, _ = read_page(d, stem_of(d))
    out = {}
    for m in man["meshes"]:
        if m.get("sys") not in ("skin", "bone") and m["id"] not in ILL + EXTRA:
            continue
        V, F = dec(m, blob)
        out[m["id"]] = dict(sys=m["sys"], V=V, F=F.astype(np.int64), vc=int(m["vc"]))
    return out


# Q520: the restored (sculpted, illustrative) nipple / areola of the Female page: drawn in the skin layers too. Their runtime offset onto
# her breast surface (Q508, data/anatomy/variants_q508.json -> illustrative.<id>.offset_mm) is applied here the same way.
ILL = ("nipple_l", "nipple_r", "areola_l", "areola_r")
EXTRA = ("rectus_abdominis_r", "rectus_abdominis_l", "zan_testis_r", "zan_testis_l")      # Q541: landmarks of the trunk / genital borders
ILL_OFF = {k: v.get("offset_mm") for k, v in json.loads((REPO / "data/anatomy/variants_q508.json").read_text(encoding="utf-8")).get("illustrative", {}).items()}
BREAST_R = 35.0     # mm: the reach of the breast warp of the trunk bands (Gaussian radius around the nipple; rule-based / our convention)
NIP_MARGIN = 8.0    # mm: the nipple is put at least this far inside the T4 band (about the areola's radius minus a few mm)


def ill_V(P, k):
    V = P[k]["V"].astype(float).copy()
    o = ILL_OFF.get(k)
    if o:
        V += np.asarray(o, float)
    return V


def region_of(mid):
    b = re.sub(r"_[lr]$", "", mid)
    return b[len("zan_skin_"):] if b.startswith("zan_skin_") else b


def vnormals(V, F):
    N = np.zeros_like(V)
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    for k in range(3):
        np.add.at(N, F[:, k], fn)
    return unit(N)


# ------------------------------------------------------------------------------------------------ landmarks
class LM:
    """Landmarks on this body (right side; left-side bones are mirrored and averaged in, so the map is symmetric by construction)."""

    def __init__(self, P):
        self.P = P

        def mir(n):
            a = P[n + "_r"]["V"]
            b = P[n + "_l"]["V"].copy(); b[:, 0] *= -1
            return a, b
        self.mir = mir

        def both(fn, n):           # the landmark from each side, averaged (left mirrored)
            a, b = mir(n)
            return (fn(a) + fn(b)) / 2
        self.both = both
        S = lambda n: P[n]["V"]
        # --- trunk
        cl = np.vstack(mir("clavicle"))
        self.x_mcl = (cl[:, 0].min() + cl[:, 0].max()) / 2
        self.clav_y = lambda X: np.interp(X, *self._clav_line(cl))
        rib = {}
        for i, nm in enumerate(RIBS[:7]):
            R = np.vstack(mir(f"zan_{nm}_rib")); zc = R[:, 2].mean()
            s = R[(np.abs(R[:, 0] - self.x_mcl) < 6) & (R[:, 2] > zc)]
            rib[i + 1] = float(s[:, 1].mean()) if len(s) > 20 else None
        self.rib = rib
        sp = {}
        for v in ["c3", "c4", "c5", "c6", "c7"] + [f"t{i}" for i in range(1, 13)] + [f"l{i}" for i in range(1, 6)]:
            B = S("zan_vertebra_" + v); m = B[np.abs(B[:, 0]) < 6]
            sp[v.upper()] = float(m[m[:, 2].argmin()][1])
        B = S("zan_axis_c2"); m = B[np.abs(B[:, 0]) < 6]; sp["C2"] = float(m[m[:, 2].argmin()][1])
        self.sp = sp
        xi = S("zan_xiphoid_process"); self.xiph = float(xi[:, 1].max())
        hb = np.vstack(mir("hip_bone"))
        a, b = mir("hip_bone")
        def asis(h):
            return h[h[:, 2].argmax()]
        self.asis = (asis(a) + asis(b)) / 2
        def ptub(h):
            q = h[h[:, 0] < 35]; return q[q[:, 2].argmax()]
        self.ptub = (ptub(a) + ptub(b)) / 2
        def isch(h):
            q = h[h[:, 1] < h[:, 1].min() + 15]; return q.mean(0)
        self.isch = (isch(a) + isch(b)) / 2
        self.crest_y = float(np.mean([a[:, 1].max(), b[:, 1].max()]))
        # --- head
        oc = S("occipital"); m = oc[np.abs(oc[:, 0]) < 6]; self.occ_prot = m[m[:, 2].argmin()]
        md = S("mandible"); m = md[np.abs(md[:, 0]) < 6]; self.menton = m[m[:, 1].argmin()]
        mr = md[md[:, 0] > 20]; ml = md[md[:, 0] < -20].copy(); ml[:, 0] *= -1
        go = lambda q: q[(q[:, 1] + q[:, 2]).argmin()]
        self.gonion = (go(mr) + go(ml)) / 2
        # --- upper limb
        def hum_head(h): return h[h[:, 1] > h[:, 1].max() - 45].mean(0)
        def epi(h, lat):
            q = h[h[:, 1] < h[:, 1].min() + 45]; return q[q[:, 0].argmax()] if lat else q[q[:, 0].argmin()]
        self.sh = both(hum_head, "humerus")
        self.lat_epi = both(lambda h: epi(h, True), "humerus")
        self.med_epi = both(lambda h: epi(h, False), "humerus")
        self.elb = (self.lat_epi + self.med_epi) / 2
        lo = lambda h: h[h[:, 1].argmin()]
        self.rad_sty = both(lo, "radius"); self.uln_sty = both(lo, "ulna")
        self.wri = (self.rad_sty + self.uln_sty) / 2
        self.mc = {}; self.mc_head = {}
        for k, o in enumerate(ORD, 1):
            self.mc[k] = both(lambda h: h.mean(0), f"zan_{o}_metacarpal_bone")
            self.mc_head[k] = both(lambda h, w=self.wri: h[np.linalg.norm(h - w, axis=1).argmax()], f"zan_{o}_metacarpal_bone")
        def acj(h): return h[h[:, 0].argmax()]
        self.acj = both(acj, "clavicle")
        # --- lower limb
        def fhead(h):
            q = h[h[:, 1] > h[:, 1].max() - 40]; q = q[q[:, 0] < np.median(q[:, 0])]; return q.mean(0)
        def cond(h, med):
            q = h[h[:, 1] < h[:, 1].min() + 35]; return q[q[:, 0].argmin()] if med else q[q[:, 0].argmax()]
        self.hip = both(fhead, "femur")
        self.med_cond = both(lambda h: cond(h, True), "femur"); self.lat_cond = both(lambda h: cond(h, False), "femur")
        self.knee = (self.med_cond + self.lat_cond) / 2
        def mmal(h):
            q = h[h[:, 1] < h[:, 1].min() + 25]; return q[q[:, 0].argmin()]
        self.med_mal = both(mmal, "tibia"); self.lat_mal = both(lo, "fibula")
        self.ank = (self.med_mal + self.lat_mal) / 2
        self.heel = both(lambda h: h[(h[:, 2] + 0.5 * h[:, 1]).argmin()], "calcaneus")
        self.calc_lat = both(lambda h: h[h[:, 0].argmax()], "calcaneus")
        self.mt = {}; self.mt_head = {}
        for k, o in enumerate(ORD, 1):
            self.mt[k] = both(lambda h: h.mean(0), f"zan_{o}_metatarsal_bone")
            self.mt_head[k] = both(lambda h: h[h[:, 2].argmax()], f"zan_{o}_metatarsal_bone")

    @staticmethod
    def _clav_line(cl):
        xs = np.linspace(cl[:, 0].min(), cl[:, 0].max(), 12)
        ys = [cl[np.abs(cl[:, 0] - x) < 8][:, 1].max() if np.any(np.abs(cl[:, 0] - x) < 8) else np.nan for x in xs]
        ys = np.array(ys); ok = ~np.isnan(ys)
        return xs[ok], ys[ok]


# ------------------------------------------------------------------------------------------------ the labelling
class Body:
    def __init__(self, key, P):
        self.key = key
        self.P = P
        self.L = LM(P)
        L = self.L
        skin = {k: v for k, v in P.items() if v["sys"] == "skin"}
        self.skin = skin
        self.ids = sorted(skin)
        self.off = {}
        n = 0
        for k in self.ids:
            self.off[k] = n; n += len(skin[k]["V"])
        self.n = n
        self.V = np.vstack([skin[k]["V"] for k in self.ids])
        self.N = np.vstack([vnormals(skin[k]["V"], skin[k]["F"]) for k in self.ids])
        self.reg = np.empty(n, dtype=object)
        for k in self.ids:
            self.reg[self.off[k]:self.off[k] + len(skin[k]["V"])] = region_of(k)
        self.X = np.abs(self.V[:, 0])
        # Q520: the nipple (Female page): the skin vertex in front of the moved nipple, mirrored to the right side and averaged
        self.nip = None
        if all(k in P for k in ILL):
            c = [ill_V(P, "nipple_r").mean(0), ill_V(P, "nipple_l").mean(0) * np.array([-1, 1, 1.0])]
            self.nip = np.mean(c, 0)
        self.side = np.where(self.V[:, 0] >= 0, 1.0, -1.0)
        self.Vm = self.V.copy(); self.Vm[:, 0] = self.X          # mirrored to the right side
        self.Nm = self.N.copy(); self.Nm[:, 0] *= self.side
        # skin landmarks (mirrored centroids)
        def sc(r):
            a = [self.Vm[self.reg == r]]
            return np.vstack(a).mean(0)
        self.tragus = sc("tragus"); self.orbit = sc("orbital_region"); self.mouth = sc("angle_of_mouth")
        an = self.Vm[self.reg == "anal_region"]; self.anus = an.mean(0); self.anus[0] = 0.0
        self.umb_y = float(self.Vm[self.reg == "umbilicus"][:, 1].mean())
        nose = self.Vm[self.reg == "nasal_region"]; self.nose_tip = nose[nose[:, 2].argmax()]
        self.subnasale_y = float(self.Vm[self.reg == "philtrum"][:, 1].max())
        tr = self.Vm[np.isin(self.reg, list(set(self.reg) - HEAD - EAR - NECK - UPPER - LOWER))]
        self.trunkV = tr
        # apex of the axilla: the highest point of the seam where the arm's skin meets the chest wall's
        th_i = np.where(np.isin(self.reg, ["lateral_region_of_thorax"]))[0]
        arm_i = np.where(np.isin(self.reg, ["anterior_region_of_arm", "posterior_region_of_arm", "medial_bicipital_groove", "deltoid_region"]))[0]
        d, _ = cKDTree(self.Vm[arm_i]).query(self.Vm[th_i], distance_upper_bound=2.5)
        seam = th_i[np.isfinite(d) & (self.Vm[th_i, 1] < self.L.sh[1] - 25) & (self.Vm[th_i, 0] < self.L.sh[0] + 5) & (np.abs(self.Vm[th_i, 2] - self.L.sh[2]) < 35)]
        self.axilla_i = int(seam[np.argmax(self.Vm[seam, 1])])
        self.axilla = self.Vm[self.axilla_i].copy()
        # bones for nearest-bone queries in the hand / foot
        hb, hl = [], []
        for k, o in enumerate(ORD, 1):
            for kind in ("metacarpal_bone",):
                for s in ("_r", "_l"):
                    v = P[f"zan_{o}_{kind}{s}"]["V"].copy(); v[:, 0] = np.abs(v[:, 0]); hb.append(v); hl += [(k, 0)] * len(v)
            for j, ph in enumerate(("proximal", "middle", "distal"), 1):
                nm = f"zan_{ph}_phalanx_of_{o}_finger_of_hand"
                if nm + "_r" not in P:
                    continue
                for s in ("_r", "_l"):
                    v = P[nm + s]["V"].copy(); v[:, 0] = np.abs(v[:, 0]); hb.append(v); hl += [(k, j if not (k == 1 and j == 2) else 3)] * len(v)
        for c in ("capitate", "hamate", "lunate", "pisiform", "scaphoid", "trapezium", "trapezoid", "triquetrum"):
            for s in ("_r", "_l"):
                v = P[f"zan_{c}_bone{s}"]["V"].copy(); v[:, 0] = np.abs(v[:, 0]); hb.append(v); hl += [(0, -1)] * len(v)
        self.hand_tree = cKDTree(np.vstack(hb)); self.hand_lab = np.array(hl)
        fb, fl = [], []
        for k, o in enumerate(ORD, 1):
            for s in ("_r", "_l"):
                v = P[f"zan_{o}_metatarsal_bone{s}"]["V"].copy(); v[:, 0] = np.abs(v[:, 0]); fb.append(v); fl += [(k, 0)] * len(v)
            for j, ph in enumerate(("proximal", "middle", "distal"), 1):
                nm = f"zan_{ph}_phalanx_of_{o}_finger_of_foot"
                if nm + "_r" not in P:
                    continue
                for s in ("_r", "_l"):
                    v = P[nm + s]["V"].copy(); v[:, 0] = np.abs(v[:, 0]); fb.append(v); fl += [(k, j)] * len(v)
        for c in ("calcaneus", "talus", "navicular", "cuboid", "cuneiform_medial", "cuneiform_intermediate", "cuneiform_lateral"):
            for s in ("_r", "_l"):
                v = P[f"{c}{s}"]["V"].copy(); v[:, 0] = np.abs(v[:, 0]); fb.append(v); fl += [(0, -1)] * len(v)
        self.foot_tree = cKDTree(np.vstack(fb)); self.foot_lab = np.array(fl)
        self.derm = np.full(n, -1, np.int16)
        self.cut = np.full(n, -1, np.int16)

    # ---------------------------------------------------------------- trunk frame
    def trunk_angle(self, idx):
        """phi: 0 = posterior mid-line, pi/2 = lateral, pi = anterior mid-line (elliptic section of the trunk at that height)."""
        T = self.trunkV
        y = self.Vm[idx, 1]
        bins = np.linspace(T[:, 1].min(), T[:, 1].max(), 40)
        zf, zb, hw = [], [], []
        for a, b in zip(bins[:-1], bins[1:]):
            s = T[(T[:, 1] >= a) & (T[:, 1] < b)]
            mid = s[s[:, 0] < 30] if len(s) else s
            zf.append(mid[:, 2].max() if len(mid) else np.nan); zb.append(mid[:, 2].min() if len(mid) else np.nan)
            hw.append(np.percentile(s[:, 0], 95) if len(s) else np.nan)
        c = (bins[:-1] + bins[1:]) / 2
        def fill(a):
            a = np.array(a, float); ok = ~np.isnan(a); return np.interp(c, c[ok], a[ok])
        zf, zb, hw = fill(zf), fill(zb), fill(hw)
        zc = np.interp(y, c, (zf + zb) / 2); hd = np.interp(y, c, (zf - zb) / 2); w = np.interp(y, c, hw)
        return np.arctan2(self.X[idx] / np.maximum(w, 1), -(self.Vm[idx, 2] - zc) / np.maximum(hd, 1)), zc

    def cut_curves(self):
        """Q541: the borders between the cutaneous nerves of the trunk as smooth curves through this body's landmarks (rule-based / our
        convention): dors(y) = lateral limit of the dorsal rami, ant(y) = anterior | lateral cutaneous branches, crest(X) = iliac crest."""
        L = self.L
        if getattr(L, "curves", None) is not None:
            return L.curves
        def curve(pts):
            pts = sorted(pts); a = np.array(pts, float)
            f = PchipInterpolator(a[:, 0], a[:, 1])
            return lambda v: f(np.clip(v, a[0, 0], a[-1, 0]))
        sc = np.vstack(L.mir("scapula")); ia = sc[sc[:, 1].argmin()]; xm = sc[:, 0].min()
        sp = L.sp
        xt = xm + 0.6 * (L.acj[0] - xm)                                   # over the scapular spine, 0.6 of the way to the acromion
        xi = ia[0] + (self.axilla[0] - ia[0]) / 5                         # inferior angle: a fifth of the way to the posterior axillary line
        dors = curve([(sp["C5"], 40), (sp["C7"], 0.75 * xm + 15), (sp["T2"], xt), (sp["T4"], xt), (ia[1], xi), (sp["T12"], 0.9 * ia[0]), (sp["L4"], 0.85 * ia[0])])
        K = self.K
        rc = np.vstack([self.P["rectus_abdominis_r"]["V"], self.P["rectus_abdominis_l"]["V"] * np.array([-1, 1, 1.0])])
        edge = lambda y: float(np.percentile(rc[np.abs(rc[:, 1] - y) < 12][:, 0], 99))
        xn = self.nip[0] - 16 if self.nip is not None else L.x_mcl       # medial edge of the areola (radius 16 mm): the anterior branches end there (Schlenz 2000)
        yn = self.nip[1] if self.nip is not None else K["T4"]
        ant = curve([(L.ptub[1], edge(L.ptub[1] + 10)), (K["T12"], edge(K["T12"])), ((K["T12"] + K["T10"]) / 2, edge((K["T12"] + K["T10"]) / 2)), (K["T10"], edge(K["T10"])),
                     (K["T9"], edge(K["T9"])), (K["T8"], edge(K["T8"])), (K["T7"], edge(K["T7"])), (yn, xn), (L.rib[2], L.x_mcl + 15)])
        hb = np.vstack(L.mir("hip_bone")); psis = hb[(hb[:, 2] + 0.0 * hb[:, 1]).argmin()]
        up = hb[(hb[:, 1] > psis[1] - 15)]
        xs = np.arange(psis[0] + 6, up[:, 0].max() - 4, 8.0)
        cr = [(x, float(up[np.abs(up[:, 0] - x) < 5][:, 1].max())) for x in xs if (np.abs(up[:, 0] - x) < 5).any()]
        crest = curve([(0.0, sp["L5"]), (psis[0] - 4, psis[1])] + cr)
        L.curves = dict(dors=dors, ant=ant, crest=crest, psis=psis)
        return L.curves

    def butt_w(self):
        """half-width of the buttock region (mm), kept from the body's own run"""
        if getattr(self.L, "butt", None) is None:
            self.L.butt = float(self.Vm[self.reg == "gluteal_region"][:, 0].max())
        return self.L.butt

    def hip_tongues(self, idx, phi):
        """Q541: lateral cutaneous branches crossing the iliac crest: subcostal in front (to the greater trochanter), iliohypogastric behind
        it (posterolateral gluteal skin); each a field that narrows downward (parabola in trunk angle and height)."""
        L = self.L; y = self.Vm[idx, 1]; top = L.crest_y + 5
        if getattr(L, "phi_asis", None) is None:           # kept from the body's own run
            i = int(np.linalg.norm(self.Vm - L.asis, axis=1).argmin()); L.phi_asis = float(self.trunk_angle(np.array([i]))[0][0] / np.pi)
        def tongue(a, b, bot):
            c, w = (a + b) / 2, (b - a) / 2
            return (y > bot) & (y < L.crest_y + 50) & (((phi / np.pi - c) / w) ** 2 < np.clip((y - bot) / (top - bot), 0, 1))
        return tongue(0.47, L.phi_asis - 0.03, L.hip[1] - 5), tongue(0.30, 0.47, L.hip[1] + 0.35 * (L.crest_y - L.hip[1]))

    def trunk_profiles(self):
        """level borders on the trunk: (anterior height at the midclavicular line, posterior height at the spinous processes)."""
        L = self.L
        r = L.rib
        ics = {k: (r[k] + r[k + 1]) / 2 for k in range(2, 6) if r.get(k) and r.get(k + 1)}
        sp6 = r[6] - (r[5] - r[6]) / 2              # 6th intercostal space: below the 6th rib by half a rib spacing
        T12 = (L.asis[1] + L.ptub[1]) / 2           # mid-point of the inguinal ligament (ASIS - pubic tubercle)
        K = {"T2": ics[2], "T3": ics[3], "T4": ics[4], "T5": ics[5], "T6": sp6, "T10": self.umb_y, "T12": T12}
        K["T8"] = (K["T6"] + K["T10"]) / 2; K["T7"] = (K["T6"] + K["T8"]) / 2; K["T9"] = (K["T8"] + K["T10"]) / 2
        K["T11"] = (K["T10"] + K["T12"]) / 2
        # L1-L3 lie on the thigh in front: their anterior "heights" continue the thigh bands (see leg()); on the trunk only L1 is reached
        thigh_len = L.hip[1] - L.knee[1]
        K["L1"] = T12 - 0.22 * thigh_len; K["L2"] = T12 - 0.5 * thigh_len; K["L3"] = T12 - 0.85 * thigh_len
        sp = L.sp
        Kp = {"T%d" % i: sp["T%d" % i] for i in range(1, 13)}
        Kp.update({"L1": sp["L1"], "L2": sp["L2"], "L3": sp["L3"]})
        bord = []           # (lower level, anterior height of its upper border, posterior height)
        bord.append(("T1", r[2], (sp["C7"] + sp["T1"]) / 2))        # C4 | T1 (anterior: the 2nd rib, T1 has no anterior width)
        bord.append(("T2", r[2], (sp["T1"] + sp["T2"]) / 2))
        for i in range(3, 13):
            a, b = "T%d" % (i - 1), "T%d" % i
            bord.append((b, (K[a] + K[b]) / 2, (Kp[a] + Kp[b]) / 2))
        bord.append(("L1", T12 - 18, (Kp["T12"] + Kp["L1"]) / 2))   # T12 | L1: just below the inguinal ligament line (see the slope below)
        bord.append(("L2", (K["L1"] + K["L2"]) / 2, (Kp["L1"] + Kp["L2"]) / 2))
        bord.append(("L3", (K["L2"] + K["L3"]) / 2, (Kp["L2"] + Kp["L3"]) / 2))
        self.K = K; self.Kp = Kp
        return bord

    def trunk_level(self, idx):
        L = self.L
        phi, zc = self.trunk_angle(idx)
        beta = smooth01((phi / np.pi - 0.12) / 0.62)                # 0 at the paravertebral line, 1 at the midclavicular line and in front
        y = self.Vm[idx, 1].copy()
        X = self.X[idx]
        beta = np.where((self.Vm[idx, 2] > zc) & (X <= L.x_mcl + 15), 1.0, beta)
        # the T11 | T12 and T12 | L1 borders follow the inguinal ligament's slope in front (ASIS -> pubic tubercle)
        slope = (L.asis[1] - L.ptub[1]) / max(1.0, L.asis[0] - L.ptub[0])
        ing_mid_x = (L.asis[0] + L.ptub[0]) / 2
        out = np.full(len(idx), DI["C4"], np.int16)
        prof = self.trunk_profiles()
        if self.nip is not None:
            # Q520: on the female breast the bands are bent so that the nipple lies in T4 (T4 = the nipple; T3-T5 over the breast): heights
            # near the nipple are read shifted by the least amount that puts the nipple NIP_MARGIN inside the T4 band, fading out with
            # distance from the nipple (Gaussian, BREAST_R) and only on the front of the chest; the ISNCSCI T4-T6 key points keep their
            # levels (checked). Rule-based / our convention.
            n = self.nip
            dn = np.hypot(X - n[0], y - n[1])
            w = np.exp(-(dn / BREAST_R) ** 2) * (self.Vm[idx, 2] > zc)
            K = self.K; b34 = (K["T3"] + K["T4"]) / 2; b45 = (K["T4"] + K["T5"]) / 2
            self.nip_shift = float(np.clip(n[1], b45 + NIP_MARGIN, b34 - NIP_MARGIN) - n[1])     # 0 when the nipple already lies in T4
            y = y + w * self.nip_shift
        for lv, ya, yp in prof:
            ya_v = np.full(len(idx), ya, float)
            if lv in ("T12", "L1", "L2", "L3"):
                w = 1.0 if lv != "T12" else 0.6
                ya_v = ya + w * slope * (np.clip(X, L.ptub[0] - 10, L.asis[0] + 40) - ing_mid_x)
            h = lerp(yp, ya_v, beta)
            out[y < h] = DI[lv]
        # the axilla: T2 (ISNCSCI T2 = apex of the axilla) -- a 50 mm zone around the apex on the chest wall, above 45 mm below it
        ax = np.linalg.norm(self.Vm[idx] - self.axilla, axis=1)
        out[(ax < 50) & (self.Vm[idx, 1] > self.axilla[1] - 45) & (out != DI["C4"])] = DI["T2"]
        return out, phi, zc, beta

    # ---------------------------------------------------------------- limb frames
    @staticmethod
    def poly_t(p, pts):
        """position along a polyline of landmarks: t in [0, len-1] and the closest axis point"""
        best_d = np.full(len(p), np.inf); best_t = np.zeros(len(p)); best_c = np.zeros_like(p); best_seg = np.zeros(len(p), int)
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            ab = b - a; L2 = float(ab @ ab)
            u = np.clip(((p - a) @ ab) / L2, 0 if i > 0 else -0.6, 1 if i < len(pts) - 2 else 1.8)
            c = a + u[:, None] * ab
            d = np.linalg.norm(p - c, axis=1)
            m = d < best_d
            best_d[m] = d[m]; best_t[m] = i + u[m]; best_c[m] = c[m]; best_seg[m] = i
        return best_t, best_c, best_seg

    def arm_coords(self, idx):
        L = self.L
        p = self.Vm[idx]
        t, c, seg = self.poly_t(p, [L.sh, L.elb, L.wri, L.mc_head[3]])
        r = p - c
        ax = np.where(seg[:, None] == 0, unit(L.elb - L.sh), unit(L.wri - L.elb))
        lat = np.where(seg[:, None] == 0, L.lat_epi - L.med_epi, L.rad_sty - L.uln_sty)
        lat = unit(lat - (lat * ax).sum(1, keepdims=True) * ax)
        ant = unit(np.cross(ax, lat))
        ant = ant * np.sign((ant[:, 2:3]) + 1e-9)                     # anatomical position: the palm / cubital fossa face +z
        r = r - (r * ax).sum(1, keepdims=True) * ax
        cl = (unit(r) * lat).sum(1); ca = (unit(r) * ant).sum(1)
        phi = np.arccos(np.clip(cl, -1, 1)) / np.pi                   # 0 = radial (lateral) line, 1 = ulnar (medial) line
        return t, phi, np.sign(ca + 1e-9)

    def leg_coords(self, idx):
        L = self.L
        p = self.Vm[idx]
        t, c, seg = self.poly_t(p, [L.hip, L.knee, L.ank])
        ax = np.where(seg[:, None] == 0, unit(L.knee - L.hip), unit(L.ank - L.knee))
        r = p - c; r = r - (r * ax).sum(1, keepdims=True) * ax
        A = np.array([0, 0, 1.0]); A = unit(A - (ax @ A)[:, None] * ax)
        M = np.array([-1.0, 0, 0]); M = unit(M - (ax @ M)[:, None] * ax)
        th = np.degrees(np.arctan2((unit(r) * M).sum(1), (unit(r) * A).sum(1)))   # 0 anterior, +90 medial, +-180 posterior, -90 lateral
        return t, th

    def hand_coords(self, idx):
        """ray coordinate r (1 thumb .. 5 little, fractional across a ray), phalanx j (0 = metacarpal / palm, 1 prox, 2 mid, 3 distal),
        palmar (+1) / dorsal (-1), and the longitudinal palm fraction (0 wrist .. 1 metacarpal heads)."""
        L = self.L
        p = self.Vm[idx]
        d, k = self.hand_tree.query(p)
        ray, ph = self.hand_lab[k, 0], self.hand_lab[k, 1]
        uln = unit(L.mc_head[5] - L.mc_head[2])                        # radial -> ulnar across the knuckles
        fwd = unit(L.mc_head[3] - L.wri)
        palm_n = unit(np.cross(uln, fwd)); palm_n = palm_n * np.sign(palm_n[2] + 1e-9)    # anatomical position: the palm faces +z
        heads = np.array([L.mc_head[i] for i in range(2, 6)])
        hproj = (heads - L.mc_head[2]) @ uln
        pproj = (p - L.mc_head[2]) @ uln
        r = np.interp(pproj, hproj, [2, 3, 4, 5], left=np.nan, right=np.nan)
        r = np.where(np.isnan(r), np.where(pproj < hproj[0], 2 + (pproj - hproj[0]) / max(1, hproj[1] - hproj[0]),
                                           5 + (pproj - hproj[3]) / max(1, hproj[3] - hproj[2])), r)
        # on a digit (ray >= 1, phalanx), the ray of its bone, offset across the finger
        dig = (ray >= 1) & (ph >= 1)
        bonept = self.hand_tree.data[k]
        across = ((p - bonept) @ uln) / 8.0 * 0.5                      # across the digit, from its own bone (half-width ~8 mm)
        r = np.where(dig, ray + np.clip(across, -0.49, 0.49), r)
        th = (ray == 1)
        r = np.where(th & (ph >= 0), np.minimum(r, 1.45), r)           # thumb metacarpal / phalanges: ray 1
        r = np.where((ray == 1), 1.0 + 0 * r, r)
        # palmar vs dorsal: the offset from the nearest bone, against the palm normal (thumb: its pad faces the fingers)
        bonept = self.hand_tree.data[k]
        off = p - bonept
        nrm = np.where(th[:, None], unit(0.5 * palm_n + 0.85 * uln), palm_n)
        side = np.sign((off * nrm).sum(1) + 0.3 * (self.Nm[idx] * nrm).sum(1) + 1e-9)
        # Q533: the atlas's own palmar / dorsal surface names win on the hand (curled digits turn the palm frame: nail plates were read
        # as palmar on a third of their vertices, palmar digit skin as dorsal on an eighth)
        rg = self.reg[idx]
        side = np.where(np.isin(rg, list(HAND_PALMAR)), 1.0, np.where(np.isin(rg, list(HAND_DORSAL)), -1.0, side))
        lon = np.clip(((p - L.wri) @ fwd) / max(1, (L.mc_head[3] - L.wri) @ fwd), -0.3, 1.5)
        return r, ph, side, lon, ray

    def foot_coords(self, idx):
        L = self.L
        p = self.Vm[idx]
        d, k = self.foot_tree.query(p)
        ray, ph = self.foot_lab[k, 0], self.foot_lab[k, 1]
        fwd = unit(L.mt_head[2] - L.heel); fwd = unit(fwd - np.array([0, fwd[1], 0]) * 0.0)
        lat = unit(L.mt_head[5] - L.mt_head[1])
        up = unit(np.cross(fwd, lat)); up = up * np.sign(up[1] + 1e-9)
        heads = np.array([L.mt_head[i] for i in range(1, 6)])
        hproj = (heads - L.mt_head[1]) @ lat
        pproj = (p - L.mt_head[1]) @ lat
        r = np.interp(pproj, hproj, [1, 2, 3, 4, 5])
        r = np.where(pproj < hproj[0], 1 + (pproj - hproj[0]) / max(1, hproj[1] - hproj[0]), r)
        r = np.where(pproj > hproj[4], 5 + (pproj - hproj[4]) / max(1, hproj[4] - hproj[3]), r)
        dig = (ray >= 1) & (ph >= 1)
        across = ((p - self.foot_tree.data[k]) @ lat) / 8.0 * 0.5
        r = np.where(dig, ray + np.clip(across, -0.49, 0.49), r)
        f = ((p - L.heel) @ fwd) / max(1, (L.mt_head[2] - L.heel) @ fwd)
        n_up = (self.Nm[idx] * up).sum(1)
        bonept = self.foot_tree.data[k]
        o_up = ((p - bonept) * up).sum(1)
        # Q533: dorsal / plantar / border from the offset to the nearest foot bone, not from the vertex normal: the foot skin meshes are
        # double-sided (the summed face normals cancel, mean |N.up| ~ 0), so the normal test put half the sole on the dorsum and half the
        # dorsum on the sole. A vertex is "border" where its offset points more sideways (x 1.2) than up / down. The atlas's own surface
        # names override where they are unambiguous (sole / arches / plantar digits = plantar; dorsum / dorsal digits / nails = dorsal).
        o_lat = ((p - bonept) * lat).sum(1)
        side = np.where(dig, np.sign(o_up + 1e-9), np.where(np.abs(o_lat) > 1.2 * np.abs(o_up), 0, np.sign(o_up + 1e-9)))   # +1 dorsal, -1 plantar, 0 border
        rg = self.reg[idx]
        side = np.where(np.isin(rg, list(FOOT_PLANTAR)), -1, side)
        side = np.where(np.isin(rg, list(FOOT_DORSAL)) & ~((rg == "dorsum_of_foot") & (side == 0)), 1, side)
        side = np.where(np.isin(rg, ["medial_border_of_foot", "lateral_border_of_foot"]), 0, side)
        side = side.astype(int)
        return r, ph, side, f, ray

    # ---------------------------------------------------------------- per body part
    def axial(self):
        L = self.L
        idx = np.where(np.isin(self.reg, list(HEAD | EAR | NECK)) | ~np.isin(self.reg, list(UPPER | LOWER)))[0]
        p = self.Vm[idx]; X, y, z = p[:, 0], p[:, 1], p[:, 2]
        reg = self.reg[idx]
        D = np.full(len(idx), -1, np.int16); C = np.full(len(idx), -1, np.int16)
        # trunk levels first (everything not head / ear / neck is a trunk or pelvic vertex here)
        lv, phi, zc, beta = self.trunk_level(idx)
        D[:] = lv
        tr, orb, mo = self.tragus, self.orbit, self.mouth
        isH = np.isin(reg, list(HEAD | EAR | NECK))
        # ---- jaw line in side view (menton -> gonion) and the great-auricular line (1/4 forward on the jaw -> below the tragus)
        go, me = L.gonion, L.menton
        y_jaw = np.interp(z, [go[2], me[2]], [go[1], me[1]])
        A = go + 0.25 * (me - go); B = tr + np.array([0, -14.0, -4.0])
        cross_ga = (B[2] - A[2]) * (y - A[1]) - (B[1] - A[1]) * (z - A[2])      # > 0: in front of / above the line A -> B
        above_jaw = y > y_jaw - 4
        behind_ear = z < tr[2] - 6
        scalp_back = behind_ear & (y > tr[1] - 30)
        # posterior neck border C2 | C3: the C2 spinous height, rising toward the ear
        c23_post = L.sp["C2"] + np.clip((X - 20) * 0.4, 0, 30)
        face = isH & above_jaw & ~behind_ear & (cross_ga < 0)
        jaw_angle = isH & above_jaw & ~behind_ear & (cross_ga >= 0) & (y < tr[1] + 5)
        # --- trigeminal divisions
        v2v3 = mo[1] + (tr[1] + 6 - mo[1]) * np.clip((np.hypot(X - mo[0], z - mo[2])) / np.hypot(tr[0] - mo[0], tr[2] - mo[2]), 0, 1)
        v2v3 = np.where(X < mo[0], mo[1], v2v3)
        temple = z < orb[2] - 22
        v1v2 = np.where(temple, orb[1] - 1 + 0.75 * (orb[2] - 22 - z), orb[1] - 1)
        nose = (X < 20) & (y < orb[1] + 4) & (y > self.subnasale_y) & (z > orb[2] + 8)
        div = np.where(y > v1v2, DI["CN V1"], np.where(y > v2v3, DI["CN V2"], DI["CN V3"]))
        div = np.where(nose, np.where(X < 8.5, DI["CN V1"], DI["CN V2"]), div)
        # posterior temple in front of the ear (auriculotemporal) belongs to V3 up to the V1 line
        post_temple = temple & (z < tr[2] + 0.45 * (orb[2] - tr[2])) & (y <= v1v2) & (y > tr[1] - 8)
        div = np.where(post_temple, DI["CN V3"], div)
        D = np.where(face, div, D)
        D = np.where(jaw_angle, DI["C2"], D)
        # scalp: V1 in front of the coronal plane through the tragus, C2 behind (above the C2 | C3 border)
        scalp = isH & (y > orb[1] + 12) & ~np.isin(reg, list(EAR))
        D = np.where(scalp & ~behind_ear, DI["CN V1"], D)
        D = np.where(isH & behind_ear & (y > c23_post), DI["C2"], D)
        # ---- ear: concha = CN X (auricular branch of the vagus), tragus / anterior-superior lateral surface = V3, the rest C2
        ear = np.isin(reg, list(EAR))
        conch = np.isin(reg, list(CONCHA))
        ear_v3 = ear & ~conch & ((reg == "tragus") | (reg == "anterior_notch_of_auricle") | ((z > tr[2] - 4) & (y > tr[1] + 2)))
        D = np.where(ear, DI["C2"], D); D = np.where(ear_v3, DI["CN V3"], D); D = np.where(conch, DI["CN X"], D)
        # ---- neck: below the jaw / behind and below C2: C3, down to the cape (C4) over the clavicle and shoulder
        neck_z = getattr(self, "neck_z", None)      # Q524: kept from the body's own run (a probe point set has no neck region of its own)
        if neck_z is None:
            neck_z = self.neck_z = np.mean([self.Vm[self.reg == "posterior_region_of_neck"][:, 2].mean(), self.Vm[self.reg == "muscular_triangle"][:, 2].mean()])
        R = np.hypot(X, z - neck_z)
        mcl_pt = np.array([L.x_mcl, L.clav_y(L.x_mcl) + 14, 0]); acj = L.acj
        Rm = np.hypot(mcl_pt[0], 0.0 + 0 * (mcl_pt[2] - neck_z)); Ra = np.hypot(acj[0], acj[2] - neck_z)
        R34 = 0.45 * Rm + 0.55 * Ra
        clav = L.clav_y(np.clip(X, 0, L.acj[0]))
        c34_h = np.where(z > neck_z, clav + 6, L.sp["C5"] + np.clip((X - 30) * 0.25, 0, 25))
        neck_band = (~face) & (~jaw_angle) & (~ear) & (y > np.minimum(c34_h, 10000)) & ~((isH & behind_ear & (y > c23_post)))
        neck_band &= ~(scalp & ~behind_ear) & (y < np.maximum(y_jaw, c23_post) + 2)
        isC3 = neck_band & (R < R34)
        D = np.where(isC3, DI["C3"], D)
        capeC4 = (~face) & (~jaw_angle) & (~ear) & (D != DI["C2"]) & (D != DI["C3"]) & ((y >= c34_h) | (R >= R34)) & (y > L.rib[2] - 200)
        # the C4 cape: above the trunk's C4 | T1 / T2 border (D already C4 there from trunk_level) -> keep; neck vertices outside R34 -> C4
        D = np.where(capeC4 & np.isin(D, [DI["C4"]]) , DI["C4"], D)
        D = np.where(neck_band & (R >= R34), DI["C4"], D)
        # ---- pelvis: the saddle (S4-5 perianal, S3 past the ischial tuberosity / infragluteal fold, S2 over the sacrum)
        an = self.anus
        dyp = y - an[1]
        it = L.isch
        ax3 = max(it[0] + 22, 55.0); ax2 = ax3 + 45
        top3 = 105.0; top2 = max(L.sp["L5"] - an[1], top3 + 60)
        e = lambda ax, top: np.sqrt((X / ax) ** 2 + (np.clip(dyp, 0, None) / top) ** 2 + (np.clip(-dyp, 0, None) / (0.8 * ax)) ** 2)
        hipc_z = float(np.vstack(L.mir("hip_bone"))[:, 2].mean())
        post = z < np.where(y < L.crest_y, hipc_z, zc + 10)
        e45 = np.sqrt((X / 24.0) ** 2 + (dyp / 30.0) ** 2)
        pel = ~isH & (y < L.sp["L3"]) & (post | np.isin(reg, list(PELVIC)))
        # Q541: the genital skin by itself (it was one S3 / S4-5 field with everything in front of it, penis included, L1): mons, root and
        # the anterolateral scrotum / labium majus L1 (ilioinguinal n., genital branch), penis / clitoris and scrotum / labia S2, the
        # perineum behind them S3, perianal S4-5. S2 = the larger share of the pudendal afferents (Huang 1997); the line itself is ours.
        gen = np.isin(reg, GENITAL)
        ga = getattr(self, "gen_lm", None)
        if ga is None:
            v = self.Vm[self.reg == "skin_vulva_cvh"]
            if len(v):                                     # vulva: S3 = its posterior quarter
                z0, z1 = v[:, 2].min(), v[:, 2].max(); ga = (z0 + 0.25 * (z1 - z0), 1e9, z0 + 0.5 * (z1 - z0))
            else:                                          # scrotum: S3 = behind the testes; the penis is in front of them
                t = np.vstack([self.P["zan_testis_r"]["V"], self.P["zan_testis_l"]["V"]]); ga = (t[:, 2].min() - 12, t[:, 2].max() + 5, t[:, 2].min())
            self.gen_lm = ga
        zs3, zpen, zal = ga
        yroot = L.ptub[1] - 33
        gen_root = gen & (y > yroot) & (z > zs3 + 20)
        gen_gf = gen & ~gen_root & (z > zal) & (z < zpen) & (y > yroot - 45) & (X > 10 + 0.12 * (yroot - y))     # anterolateral scrotum / labium majus
        front_gen = gen_root | gen_gf
        S2z = pel & (e(ax2, top2) < 1) & ~gen
        S3z = pel & (e(ax3, top3) < 1) & ~gen
        D = np.where(S2z, DI["S2"], D); D = np.where(S3z, DI["S3"], D)
        D = np.where(pel & (e45 < 1) & ~gen, DI["S4-5"], D)
        D = np.where(gen, np.where(front_gen, DI["L1"], np.where(z > zs3, DI["S2"], np.where(z > an[2] + 30, DI["S3"], DI["S4-5"]))), D)
        # posterior lumbar / sacral skin left between L3 and the S2 zone stays L3 (L4 / L5 have no constant trunk area on the map used)
        # ================= cutaneous nerves (axial)
        Cn = np.full(len(idx), CI["dorsal_rami"], np.int16)
        lvn = np.array([DERM[i] for i in D])
        # Q541: smooth curves through landmarks (cut_curves) in place of the vertical lines at midclavicular + 20 mm and 65 mm
        cv = self.cut_curves()
        crest = cv["crest"](X)
        ant_zone = (X < cv["ant"](y)) & (z > zc)
        dors = (z < zc) & (X < cv["dors"](y)) & (y > crest)
        def setc(m, k):
            Cn[m] = CI[k]
        for lo, hi, a, b in [(2, 6, "intercostal_cut", "intercostal_lat_cut"), (7, 11, "thoracoabdominal_cut", "thoracoabdominal_lat_cut")]:
            m = np.isin(lvn, ["T%d" % i for i in range(lo, hi + 1)])
            setc(m & ant_zone, a); setc(m & ~ant_zone, b)
        setc(lvn == "T1", "intercostal_lat_cut")
        setc(np.isin(lvn, ["T12"]), "subcostal_cut")
        # T2 lateral cutaneous branch = intercostobrachial (axilla, lateral chest wall at the axilla)
        # Q533: only at the axilla (lateral, within 90 mm of its apex); the T2 band further forward (deltopectoral triangle, pectoral
        # region) is not intercostobrachial skin -> lateral cutaneous branches (Gray's, recalled / unverified)
        axd = np.linalg.norm(self.Vm[idx] - self.axilla, axis=1)
        setc((lvn == "T2") & ~ant_zone & (phi > 0.3 * np.pi) & ((phi > 0.65 * np.pi) | (axd > 70)), "intercostal_lat_cut")
        setc((lvn == "T2") & ~ant_zone & (phi > 0.3 * np.pi) & (phi <= 0.65 * np.pi) & (axd <= 70), "intercostobrachial")
        setc(lvn == "C4", "supraclavicular")
        # lumbar / below the crest, anterior: iliohypogastric above the ligament line, ilioinguinal below and medially
        low = np.isin(lvn, ["L1", "L2", "L3"]) & (z > zc)
        lig = L.asis - L.ptub                                                      # the inguinal ligament
        s_lig = ((X - L.ptub[0]) * lig[0] + (y - L.ptub[1]) * lig[1]) / (lig[0] ** 2 + lig[1] ** 2)
        setc(low & (s_lig < 0.45), "ilioinguinal"); setc(low & (s_lig >= 0.45), "iliohypogastric")
        # suprapubic field of the iliohypogastric n.: at the mid-line the lower 55 % of the T12 band above the inguinal ligament's line.
        # Q552: it is the skin of the hypogastric region (Gray 1918), so the field is a quarter ellipse that closes at the vertical line
        # through the mid-point of the inguinal ligament. It ran on to the ASIS as a parallel band; there the T11 | T12 border comes
        # down to the ligament, so the subcostal strip above it thinned to 5-11 mm, less than the skin mesh's edge (13-23 mm), and broke.
        y_lig = L.ptub[1] + (X - L.ptub[0]) * lig[1] / lig[0]
        x_mid = (L.asis[0] + L.ptub[0]) / 2
        y_t12 = (self.K["T11"] + self.K["T12"]) / 2 + 0.6 * lig[1] / lig[0] * (np.clip(X, L.ptub[0] - 10, L.asis[0] + 40) - (L.asis[0] + L.ptub[0]) / 2)      # = trunk_level's T11 | T12
        y_l1 = self.K["T12"] - 18 + lig[1] / lig[0] * (np.clip(X, L.ptub[0] - 10, L.asis[0] + 40) - x_mid)                       # = trunk_level's T12 | L1
        supra = (lvn == "T12") & (z > zc) & (X < x_mid) & (y < y_l1 + (y_lig + 0.55 * (y_t12 - y_lig) - y_l1) * np.sqrt(np.clip(1 - (X / x_mid) ** 2, 0, 1)))
        setc(supra, "iliohypogastric")
        # posterior
        setc(np.isin(lvn, ["L1", "L2", "L3"]) & (z <= zc) & (y > crest), "iliohypogastric")       # flank above the crest, lateral to the dorsal rami
        setc(dors & ~isH & ~np.isin(lvn, ["C2", "C3"]), "dorsal_rami")
        but = ~isH & post & (y <= crest) & ~gen
        setc(but, "cluneal_superior")
        yc, ry = (L.sp["L5"] + 15 + an[1] + 40) / 2, (L.sp["L5"] + 15 - an[1] - 40) / 2       # sacrum and medial buttock
        setc(but & ((X / (cv["psis"][0] + 22)) ** 2.4 + (np.abs(y - yc) / ry) ** 2.4 < 1), "cluneal_middle")
        arch = it[1] + 25 + 50 * np.clip(1 - ((X - 0.55 * self.butt_w()) / (0.5 * self.butt_w())) ** 2, 0, 1)
        setc(but & (y < arch), "pfcn")
        setc(but & (((X - 34) / 30) ** 2 + ((y - an[1] - 32) / 42) ** 2 < 1), "perforating_cutaneous")
        ton_s, ton_i = self.hip_tongues(idx, phi)
        # Q533: subcostal lateral cutaneous branch in FRONT (anterior gluteal skin to the greater trochanter), iliohypogastric lateral
        # cutaneous branch BEHIND it (posterolateral gluteal skin) -- Gray's, recalled / unverified; the two were swapped (phi = pi is anterior)
        ab = (y < L.crest_y + 5) | (np.isin(lvn, ["T12", "L1", "L2", "L3"]))           # above the crest only inside their own levels
        setc(~isH & ton_i & ~dors & ab, "iliohypogastric"); setc(~isH & ton_s & ab, "subcostal_cut")
        setc(pel & (e45 < 1.25) & ~gen, "pudendal")
        setc(gen, "pudendal")
        setc(gen_root, "ilioinguinal"); setc(gen_gf, "genitofemoral_genital")
        # neck: transverse cervical in front, supraclavicular low, great auricular / lesser occipital up the side, dorsal rami behind
        nk = isC3 | (neck_band & (R >= R34))
        setc(nk & (z > neck_z + 10), "transverse_cervical")
        setc(nk & (z <= neck_z + 10) & (z > neck_z - 25), "great_auricular")
        setc(nk & (z <= neck_z + 10) & (z > neck_z - 25) & (y < (y_jaw + c34_h) / 2), "supraclavicular")
        setc(nk & (z <= neck_z - 25), "dorsal_rami")
        setc(nk & (z <= neck_z - 25) & (X < 30) & (y > L.sp["C3"]), "third_occipital")
        setc(nk & (y < c34_h + 18) & (z > neck_z - 25), "supraclavicular")
        setc(nk & (z > neck_z - 25) & (z <= neck_z + 10) & (y > L.sp["C3"] + 10) & (X > 35), "lesser_occipital")
        setc((D == DI["C4"]) & (y > L.rib[2] - 10) & ~dors, "supraclavicular")
        # head
        setc(jaw_angle, "great_auricular")
        fc = face
        dv = np.array([DERM[i] if i >= 0 else "" for i in D])
        setc(fc & (dv == "CN V1"), "supraorbital")
        setc(fc & (dv == "CN V1") & (X < 24) & (y < orb[1] + 60), "supratrochlear")
        setc(fc & (dv == "CN V1") & (X > orb[0] + 10) & (y < orb[1] + 12) & (z > orb[2] - 26), "lacrimal")
        setc(fc & (dv == "CN V1") & (X < orb[0] - 10) & (X > 6) & (y < orb[1] + 8), "infratrochlear")
        setc(fc & nose & (dv == "CN V1") & (y < (orb[1] + self.subnasale_y) / 2 + 4), "external_nasal")
        setc(fc & (dv == "CN V2"), "infraorbital")
        setc(fc & (dv == "CN V2") & ((X > orb[0] + 18) | temple), "zygomatic_v2")
        setc(fc & (dv == "CN V3"), "buccal_v3")
        setc(fc & (dv == "CN V3") & ((y < mo[1] + 2) & (X < mo[0] + 22)), "mental")
        setc(fc & (dv == "CN V3") & ((z < tr[2] + 0.5 * (orb[2] - tr[2])) & (y > mo[1] + 8)), "auriculotemporal")
        setc(fc & (dv == "CN V3") & (y < y_jaw + 14) & (X < mo[0] + 30), "mental")
        setc(scalp & ~behind_ear, "supraorbital")
        setc(scalp & ~behind_ear & (X < 24) & (y < orb[1] + 60), "supratrochlear")
        setc(scalp & ~behind_ear & (z < tr[2] + 25) & (y < tr[1] + 70), "auriculotemporal")
        occ = isH & behind_ear & (y > c23_post) & ~ear
        setc(occ, "greater_occipital")
        setc(occ & (X > 42) & (y < tr[1] + 65), "lesser_occipital")
        setc(occ & (X < 26) & (y < L.occ_prot[1] - 5), "third_occipital")
        setc(ear, "great_auricular")
        setc(ear_v3, "auriculotemporal")
        setc(ear & ~conch & (y > tr[1] + 14) & (z < tr[2] - 10), "lesser_occipital")
        setc(conch, "vagus_auricular")
        self.derm[idx] = D; self.cut[idx] = Cn
        self.ax_idx = idx

    def upper(self):
        L = self.L
        idx = np.where(np.isin(self.reg, list(UPPER)))[0]
        t, phi, s = self.arm_coords(idx)
        r, ph, side, lon, ray = self.hand_coords(idx)
        hand = (t >= 1.92) | ((ray >= 1) & (t > 1.75))
        D = np.full(len(idx), DI["C5"], np.int16); C = np.full(len(idx), CI["sup_lat_brachial"], np.int16)
        arm = t < 1.0
        # --- arm: C4 cap over the top, C5 lateral half (to the lateral antecubital fossa), medial half T2 above, T1 near the elbow
        cap = arm & (t < 0.08) & ((phi < 0.55) | (self.Vm[idx, 1] > L.sh[1] - 15))
        med = arm & (phi >= 0.56 + 0.06 * (s < 0))
        D[med] = DI["T2"]
        D[med & (t > 0.68 - 0.12 * (phi - 0.56))] = DI["T1"]
        D[cap] = DI["C4"]
        # --- forearm
        fa = (t >= 1.0) & ~hand
        u = t - 1.0
        D[fa & (phi < 0.45)] = DI["C6"]
        D[fa & (phi >= 0.45) & (s > 0)] = np.where(u[fa & (phi >= 0.45) & (s > 0)] < 0.45, DI["T1"], DI["C8"])
        pm = fa & (phi >= 0.45) & (s <= 0)
        D[pm] = np.where(phi[pm] < 0.70, np.where(u[pm] > 0.22, DI["C7"], DI["C6"]), np.where(u[pm] < 0.45, DI["T1"], DI["C8"]))
        D[fa & (s > 0) & (phi >= 0.45) & (phi < 0.52)] = DI["C6"]
        # --- hand: rays 1-2 C6, ray 3 C7, rays 4-5 C8
        D[hand] = np.where(r[hand] < 2.5, DI["C6"], np.where(r[hand] < 3.5, DI["C7"], DI["C8"]))
        # ================= cutaneous
        C[arm & (t < 0.5) & (phi < 0.5)] = CI["sup_lat_brachial"]
        C[arm & (t >= 0.5) & (phi < 0.42)] = CI["inf_lat_brachial"]
        C[arm & (s < 0) & (phi >= 0.42) & (phi < 0.8) & (t >= 0.12)] = CI["post_brachial"]
        C[arm & (s >= 0) & (phi >= 0.5)] = CI["med_brachial"]
        C[arm & (s < 0) & (phi >= 0.8)] = CI["med_brachial"]
        C[arm & (phi >= 0.5) & (t < 0.38) & ~((s < 0) & (phi < 0.8))] = CI["intercostobrachial"]
        C[cap] = CI["supraclavicular"]
        C[arm & (t > 0.88) & (s > 0) & (phi < 0.5)] = CI["lat_antebrachial"]
        C[arm & (t > 0.88) & (s > 0) & (phi >= 0.5)] = CI["med_antebrachial"]
        C[fa & (s > 0) & (phi < 0.5)] = CI["lat_antebrachial"]
        C[fa & (s > 0) & (phi >= 0.5)] = CI["med_antebrachial"]
        C[fa & (s <= 0) & (phi < 0.25)] = CI["lat_antebrachial"]
        C[fa & (s <= 0) & (phi >= 0.25) & (phi < 0.72)] = CI["post_antebrachial"]
        C[fa & (s <= 0) & (phi >= 0.72)] = CI["med_antebrachial"]
        C[fa & (u > 0.8) & (s <= 0) & (phi < 0.45)] = CI["superficial_radial"]
        C[fa & (u > 0.85) & (s <= 0) & (phi >= 0.72)] = CI["dorsal_ulnar"]
        C[fa & (u > 0.86) & (s > 0) & (phi > 0.3) & (phi < 0.7)] = CI["palmar_median"]
        # hand
        h = hand
        pal = h & (side > 0); dor = h & (side <= 0)
        proximal_palm = (ph <= 0) & (lon < 0.55)
        C[pal & (r < 4.0)] = CI["median_digital"]
        C[pal & (r >= 4.0)] = CI["ulnar_superficial"]
        C[pal & proximal_palm & (r < 4.0)] = CI["palmar_median"]
        C[pal & proximal_palm & (r >= 4.0)] = CI["palmar_ulnar"]
        C[pal & (ray == 1) & (ph <= 0)] = CI["palmar_median"]         # thenar
        # Q533: the palmar cutaneous branches start at the wrist crease (they supply the proximal palm); front-of-wrist skin proximal to
        # the wrist line stays with the forearm nerves (lateral / medial cutaneous nerves of the forearm)
        wr = h & (side > 0) & (ph <= 0) & (lon < -0.05) & (ray != 1)
        C[wr] = np.where(phi[wr] < 0.5, CI["lat_antebrachial"], CI["med_antebrachial"])
        # dorsum split on the MIDDLE-finger axis: radial 2 1/2 / ulnar 2 1/2 digits = the most common pattern in 150 dissected hands
        # (Sulaiman et al. 2015, doi 10.1007/s00276-014-1416-1, abstract read on PubMed in Q533); textbooks draw radial 3 1/2 / ulnar 1 1/2
        C[dor & (r < 3.0)] = CI["superficial_radial"]
        C[dor & (r >= 3.0)] = CI["dorsal_ulnar"]
        tip_med = dor & (((ray >= 2) & (ray <= 4) & (ph >= 2) & (r < 4.0)) | ((ray == 1) & (ph >= 3)))
        C[tip_med] = CI["median_digital"]
        C[dor & (ray >= 4) & (ph >= 3) & (r >= 4.0)] = CI["ulnar_superficial"]       # dorsal tips of the ulnar 1 1/2 digits: ulnar palmar digital nerves
        self.derm[idx] = D; self.cut[idx] = C
        self.up_idx = idx
        self.up = dict(t=t, phi=phi, s=s, r=r, ph=ph, side=side, lon=lon, ray=ray, hand=hand)

    # Q552: the edges of the posterior femoral cutaneous (PFCN) field, (t, angle) with t = 0 hip, 1 knee, 2 ankle and the angle from the
    # front (90 medial, 180 back, 270 lateral). Read off the territory map of the back of the limb in Gray 1918, fig. 831 (each border's
    # place between the drawn outlines, as an angle: asin of the offset over the half-width). The upper half of the thigh (lateral 230,
    # medial 125) is Q533's rule: the map's upper thigh is wider for the lateral femoral cutaneous nerve than the book's own text.
    PFCN_LAT = [(0.5, 230), (0.71, 235), (0.75, 245), (0.80, 270), (1.0, 270), (1.03, 235), (1.075, 200), (1.125, 187), (1.225, 178), (1.325, 170), (1.375, 166)]
    PFCN_MED = [(0.5, 125), (1.0, 125), (1.075, 136), (1.125, 147), (1.175, 154), (1.225, 159), (1.325, 163), (1.375, 166)]
    PFCN_END = 1.375

    # Q552: the edges of the S2 field on the lower thigh, the back of the knee and the upper calf, read off the ISNCSCI chart (Rupp 2021,
    # the worksheet's back view of the leg) the same way: S2 reaches the lateral line of the limb down to the knee and ends 45 % of the way
    # to the ankle. The medial edge on the thigh (118) and everything above t = 0.4 are Q516's.
    S2_LAT = [(0.4, 218), (0.53, 270), (1.08, 270), (1.12, 250), (1.18, 224), (1.26, 210), (1.45, 194)]
    S2_MED = [(0.4, 118), (1.08, 118), (1.26, 136), (1.45, 137)]
    S2_END = 1.45

    @staticmethod
    def edges(t, lat, med):
        """(lateral, medial) angle of a field's edge at t"""
        return tuple(PchipInterpolator(*np.array(p, float).T)(np.clip(t, p[0][0], p[-1][0])) for p in (lat, med))

    def pfcn_edges(self, t):
        return self.edges(t, self.PFCN_LAT, self.PFCN_MED)

    def lower(self):
        L = self.L
        idx = np.where(np.isin(self.reg, list(LOWER)))[0]
        t, th = self.leg_coords(idx)
        r, ph, side, f, ray = self.foot_coords(idx)
        foot = (t >= 1.97) & (self.Vm[idx, 1] < L.ank[1] + 8) | (ray >= 1)
        foot |= np.isin(self.reg[idx], ["dorsum_of_foot", "sole", "dorsal_surfaces_of_digits_of_foot", "plantar_surfaces_of_digits_of_foot",
                                        "nail_plate_foot", "perionyx_foot", "metatarsal_region", "hallucial_eminence", "heel_region",
                                        "medial_border_of_foot", "lateral_border_of_foot", "medial_part_of_longitudinal_arch_of_foot",
                                        "lateral_part_of_longitudinal_arch_of_foot", "proximal_transverse_arch_of_foot", "distal_transverse_arch_of_foot"])
        D = np.full(len(idx), DI["L3"], np.int16); C = np.full(len(idx), CI["femoral_ant_cut"], np.int16)
        thigh = (t < 1.0) & ~foot
        med = np.sin(np.radians(th))
        b = t - 0.14 * med                                     # oblique bands: higher laterally, lower medially
        b12, b23 = self.thigh_borders(idx, t, th)
        D[thigh] = np.where(b[thigh] < b12, DI["L1"], np.where(b[thigh] < b23, DI["L2"], DI["L3"]))
        D[thigh & (t < 0.0)] = DI["L1"]
        th360 = np.where(th < 0, th + 360, th)
        s2_lat, s2_med = self.edges(t, self.S2_LAT, self.S2_MED)
        s2 = (th360 > s2_med) & (th360 < s2_lat)
        post_s = thigh & s2
        D[post_s] = DI["S2"]
        D[post_s & (th > 100) & (t < 0.28)] = DI["S3"]
        D[thigh & (th > 100) & (th <= 118) & (t < 0.25)] = DI["S3"]
        # knee / leg
        leg = (t >= 1.0) & ~foot
        u = t - 1.0
        D[leg] = DI["L5"]
        D[leg & (th >= 12) & (th <= 150)] = DI["L4"]
        D[leg & (u < 0.07) & (th > -40) & (th < 150)] = DI["L3"]
        D[leg & (t < self.S2_END) & s2] = DI["S2"]
        # S1 below it: opens from the S2 field's lower edge to its own width (150 .. 242 deg) over the next fifth of the leg
        D[leg & (t >= self.S2_END) & (th360 > np.interp(u, [0.45, 0.65], [137, 150])) & (th360 < np.interp(u, [0.45, 0.65], [194, 242]))] = DI["S1"]
        D[leg & (u > 0.8) & ((th > 140) | (th < -125))] = DI["S1"]
        # foot
        fo = foot
        dor = fo & (side > 0); pla = fo & (side < 0); bor = fo & (side == 0)
        # Q533: the side bands of the foot are its medial / lateral edges (and the heel's sides); border-facing skin on the dorsum's slopes
        # between them is dorsal skin (superficial fibular, L5), not sural / saphenous
        latside = bor & ((r > 4.3) | ((r > 3.0) & (f < 0.45))); medside = bor & ((r < 1.5) | ((r <= 3.0) & (f < 0.45)))
        dor = dor | (bor & ~latside & ~medside)
        D[fo] = DI["L5"]
        D[dor & (r < 1.15) & (ray <= 1) & (f < 0.95)] = DI["L4"]
        D[medside & (f < 0.95)] = DI["L4"]
        D[dor & (r >= 4.5)] = DI["S1"]
        D[latside] = DI["S1"]
        D[fo & (f < 0.30) & (self.Vm[idx, 0] > L.ank[0] - 2)] = DI["S1"]
        D[pla] = np.where(r[pla] > 3.6, DI["S1"], np.where((r[pla] < 1.6) & (f[pla] < 0.85), DI["L4"], DI["L5"]))
        D[pla & (f < 0.30)] = DI["S1"]
        D[fo & (f < 0.32) & (self.Vm[idx, 0] <= L.ank[0] - 2) & (self.Vm[idx, 1] > L.heel[1] + 18) & ~pla] = DI["L4"]
        # ================= cutaneous
        # Q533 / Q552: LFCN = lateral thigh; its posterior branch reaches back only to the middle of the thigh, from there its edge comes
        # forward to the lateral line above the knee. The back of the thigh and the popliteal fossa = PFCN, which ends in a tongue on the
        # upper calf (Gray 1918, text and fig. 831; Feigl 2020). Was a step at mid-thigh and a constant -110 deg to the knee joint line.
        e_lat, e_med = self.pfcn_edges(t)
        back = (th360 > 125) & (th360 < e_lat)
        C[thigh & (th < -40) & ~back] = CI["lfcn"]
        C[thigh & (th >= -40) & (th <= 50)] = CI["femoral_ant_cut"]
        C[thigh & (th > 50) & (th <= 125) & (t >= 0.3) & (t < 0.85)] = CI["obturator_cut"]
        C[thigh & (th > 50) & (th <= 125) & (t >= 0.85)] = CI["femoral_ant_cut"]
        # Q541: rounded fields hanging from the groin (were rectangles in t and angle)
        gfe = (np.where(t > 0, t / 0.19, t / 0.24)) ** 2 + ((th - 5) / 42) ** 2 < 1
        iie = (np.clip(t, 0, None) / 0.30) ** 2 + ((th - 85) / 45) ** 2 < 1
        C[thigh & (t < 0.3) & (th > 50) & (th <= 125)] = CI["femoral_ant_cut"]
        C[thigh & (t >= 0.0) & (t < 0.3) & (th > 85) & ~iie] = CI["obturator_cut"]
        C[thigh & iie] = CI["ilioinguinal"]
        C[thigh & (t < 0) & (th > -45) & (th < 5)] = CI["lfcn"]                   # under the ASIS, where the LFCN emerges
        C[thigh & gfe] = CI["genitofemoral_femoral"]
        C[thigh & back] = CI["pfcn"]
        C[thigh & (t > 0.9) & (th > -45) & (th < 70)] = CI["infrapatellar"]
        C[thigh & (t > 0.9) & (th >= 70) & (th < 125)] = CI["femoral_ant_cut"]     # medial knee: medial cutaneous n. of the thigh (femoral)
        C[thigh & (t > 0.9) & (th <= -45) & ~back] = CI["lfcn"]
        # Q533: the hip above the greater trochanter: lateral cutaneous branches of the subcostal (front) and iliohypogastric (back) nn.
        # Q541: two tapering fields shared with the buttock (was a split of the hip region at -90 deg; the skin up to the crest was all LFCN)
        hipc = thigh & (self.Vm[idx, 1] > L.hip[1] - 5) & (th < -25) & (th > -150)
        phi, _ = self.trunk_angle(idx)
        ton_s, ton_i = self.hip_tongues(idx, phi)
        C[hipc & (th < -105) & np.isin(self.reg[idx], ["hip_region"])] = CI["cluneal_superior"]
        C[hipc & ton_i] = CI["iliohypogastric"]; C[hipc & ton_s] = CI["subcostal_cut"]
        sap_e = np.where(t <= self.PFCN_END, e_med, np.interp(t, [self.PFCN_END, 1.55], [166, 155]))      # the saphenous field meets the tongue, then the sural field at 155 deg
        C[leg & (th >= 40) & (th <= sap_e)] = CI["saphenous"]
        C[leg & (th < 40) & (th >= -110) & (u >= 0.38)] = CI["superficial_fibular"]
        C[leg & (th < 40) & (th >= 0) & (u < 0.38)] = CI["saphenous"]
        C[leg & (th < 0) & (th >= -110) & (u < 0.38)] = CI["lat_sural_cut"]
        C[leg & (u < 0.12) & (th > -45) & (th < 60)] = CI["infrapatellar"]
        pl = leg & ((th > sap_e) | (th < -158) | ((th < -110) & (u >= 0.5)))
        C[pl] = CI["sural"]
        # lateral sural cutaneous: up to the tongue (Gray 1918 fig. 831), below its tip the edge goes back to 202 deg at mid-leg; the sural field starts at the tip
        ls_e = np.where(t <= self.PFCN_END, e_lat, np.interp(t, [self.PFCN_END, 1.5], [166, 202]))
        C[leg & (th360 >= ls_e) & (th360 < 250) & (u < 0.5)] = CI["lat_sural_cut"]
        C[leg & (t < self.PFCN_END) & (th360 > e_med) & (th360 < e_lat)] = CI["pfcn"]
        # foot
        C[fo] = CI["superficial_fibular"]
        C[dor & (r >= 1.3) & (r <= 1.85) & (f > 0.84)] = CI["deep_fibular"]
        C[dor & (r >= 5.0)] = CI["sural"]          # Q533: lateral of the 5th ray axis (was 4.75)
        C[latside] = CI["sural"]
        C[(medside | (dor & (r < 0.95))) & (f < 0.92)] = CI["saphenous"]
        behind = fo & (self.Vm[idx, 1] > L.ank[1] - 10) & (self.Vm[idx, 2] < L.ank[2] + 12)      # around and behind the malleoli
        C[behind & (self.Vm[idx, 0] <= L.ank[0])] = CI["saphenous"]
        C[behind & (self.Vm[idx, 0] > L.ank[0])] = CI["sural"]
        C[pla] = np.where(r[pla] < 4.0, CI["medial_plantar"], CI["lateral_plantar"])        # Q533: border on the 4th-ray axis (medial 3 1/2 toes), was 3.5
        C[(pla | (fo & (f < 0.0))) & (f < 0.28)] = CI["medial_calcaneal"]
        C[fo & (f < 0.22) & (self.Vm[idx, 0] > L.ank[0] + 4) & ~pla & ~dor] = CI["sural"]
        nail = fo & (ray >= 1) & (ph == 3) & (side > 0)
        C[nail & (r < 4.0)] = CI["medial_plantar"]; C[nail & (r >= 4.0)] = CI["lateral_plantar"]
        # Q533: the atlas's named medial / lateral ankle surfaces cannot carry the other side's nerves (the ankle-centre x threshold put
        # medial calcaneal / saphenous behind the lateral malleolus and sural behind the medial one); front of the ankle: no plantar nerve
        rg = self.reg[idx]
        latR = np.isin(rg, ["lateral_malleolus", "lateral_retromalleolar_region", "lateral_border_of_foot"])
        C[latR & np.isin(C, [CI["saphenous"], CI["medial_calcaneal"], CI["medial_plantar"]])] = CI["sural"]
        medR = np.isin(rg, ["medial_malleolus", "medial_retromalleolar_region", "medial_border_of_foot"])
        C[medR & (C == CI["sural"])] = np.where(f[medR & (C == CI["sural"])] < 0.22, CI["medial_calcaneal"], CI["saphenous"])
        C[medR & (C == CI["lateral_plantar"])] = CI["medial_plantar"]
        C[np.isin(rg, ["anterior_region_of_ankle", "dorsum_of_foot", "metatarsal_region"]) & np.isin(C, [CI["medial_plantar"], CI["lateral_plantar"], CI["medial_calcaneal"]])] = CI["superficial_fibular"]
        self.derm[idx] = D; self.cut[idx] = C
        self.lo_idx = idx
        self.lo = dict(t=t, th=th, r=r, ph=ph, side=side, f=f, ray=ray, foot=foot)

    def thigh_borders(self, idx, t, th):
        """L1 | L2 and L2 | L3 in band coordinate b = t - 0.14 sin(theta): midway between the ISNCSCI L1, L2, L3 points located here"""
        if getattr(self, "b1223", None) is not None:       # Q524: kept from the body's own run (probe points carry no key points)
            return self.b1223
        kp = self.thigh_kp()
        pos = {v: i for i, v in enumerate(idx)}
        b = {lv: t[pos[i]] - 0.14 * np.sin(np.radians(th[pos[i]])) for lv, i in kp.items() if lv != "T12"}
        self.thigh_b = b
        self.b1223 = ((b["L1"] + b["L2"]) / 2, (b["L2"] + b["L3"]) / 2)
        return self.b1223

    def thigh_kp(self):
        L = self.L; V = self.Vm
        def near(p, regs):
            m = np.where(np.isin(self.reg, regs))[0]
            return int(m[cKDTree(V[m]).query(p)[1]])
        ing = (L.asis + L.ptub) / 2
        m = np.where((np.abs(V[:, 0] - ing[0]) < 6) & (V[:, 2] > ing[2]) & ~np.isin(self.reg, list(UPPER | NECK | HEAD | EAR | LOWER)))[0]
        t12 = int(m[np.argmin(np.abs(V[m, 1] - (ing[1] + 8)))])
        l3 = near(L.med_cond + np.array([-8, 20.0, 0]), list(LOWER))
        l2 = near((V[t12] + V[l3]) / 2 + np.array([-10, 0, 25.0]), list(LOWER))
        l1 = near((V[t12] + V[l2]) / 2 + np.array([-5, 0, 25.0]), list(LOWER))
        return {"T12": t12, "L1": l1, "L2": l2, "L3": l3}

    # ---------------------------------------------------------------- key points on this body
    def key_points(self):
        L = self.L
        V = self.Vm
        tree = cKDTree(V)
        def near(p, regs=None, prefer=None):
            if regs is not None:
                m = np.where(np.isin(self.reg, regs))[0]
                k = m[cKDTree(V[m]).query(p)[1]]
            else:
                k = tree.query(p)[1]
            return int(k)
        kp = {}
        op = L.occ_prot.copy(); kp["C2"] = near(op + np.array([18, 0, -10.0]))
        mcl = np.array([L.x_mcl, L.clav_y(L.x_mcl) + 16, 0.0])
        m = np.where((np.abs(V[:, 0] - mcl[0]) < 6) & (V[:, 1] > mcl[1] - 6) & (V[:, 1] < mcl[1] + 14) & (V[:, 2] > 0) & ~np.isin(self.reg, list(UPPER)))[0]
        kp["C3"] = int(m[np.argmin(np.abs(V[m, 1] - mcl[1]))]) if len(m) else near(mcl)
        kp["C4"] = near(L.acj + np.array([0, 30.0, 0]))
        lat_af = L.elb + 0.35 * (L.lat_epi - L.elb) + np.array([0, 15.0, 0]) + np.array([0, 0, 25.0])
        kp["C5"] = near(lat_af, list(UPPER))
        kp["T1"] = near(L.med_epi + np.array([10, 18.0, 15]), list(UPPER))
        up = self.up; ui = self.up_idx
        def digit(ray, phal, dorsal=True):
            m = (up["ray"] == ray) & (up["ph"] == phal) & ((up["side"] <= 0) if dorsal else (up["side"] > 0)) & up["hand"]
            c = ui[m]
            # the vertex nearest the middle of the phalanx, on the dorsal mid-line of the digit
            if not len(c):
                return None
            rc = np.abs(up["r"][m] - ray)
            cc = c[rc < np.percentile(rc, 30) + 1e-6]
            ctr = V[cc].mean(0)
            return int(cc[np.argmin(np.linalg.norm(V[cc] - ctr, axis=1))])
        kp["C6"] = digit(1, 1); kp["C7"] = digit(3, 1); kp["C8"] = digit(5, 1)
        kp["T2"] = self.axilla_i                                      # T2: apex of the axilla (seam of arm and chest wall, highest point)
        def mclpt(yv):
            m = np.where((np.abs(V[:, 0] - L.x_mcl) < 5) & (V[:, 2] > 20) & ~np.isin(self.reg, list(UPPER | NECK | HEAD | EAR)))[0]
            return int(m[np.argmin(np.abs(V[m, 1] - yv))])
        for lv in ["T3", "T4", "T5", "T6", "T7", "T8", "T9", "T10", "T11"]:
            kp[lv] = mclpt(self.K[lv])
        kp.update(self.thigh_kp())
        kp["L4"] = near(L.med_mal + np.array([-10, 0, 0.0]), list(LOWER))
        kp["L5"] = near(L.mt_head[3] + np.array([0, 15.0, 0]), list(LOWER))
        kp["S1"] = near(L.calc_lat + np.array([12, 0, 0.0]), list(LOWER))
        pf = L.knee + np.array([0, 5.0, -80.0])
        kp["S2"] = near(pf, list(LOWER))
        it = L.isch
        m = np.where((np.abs(V[:, 0] - it[0]) < 8) & (V[:, 2] < it[2] + 10) & (V[:, 1] > it[1] - 45) & (V[:, 1] < it[1] + 15)
                     & np.isin(self.reg, ["gluteal_fold", "gluteal_region", "posterior_region_of_thigh"]))[0]
        kp["S3"] = int(m[np.argmin(np.linalg.norm(V[m] - it, axis=1))]) if len(m) else near(it)
        kp["S4-5"] = near(self.anus + np.array([10.0, 0, 0]), ["anal_region"])
        return {k: v for k, v in kp.items() if v is not None}


# ------------------------------------------------------------------------------------------------ graph, smoothing, islands, overlap
def graph(B: Body):
    rows, cols = [], []
    areas = np.zeros(B.n)
    for k in B.ids:
        F = B.skin[k]["F"] + B.off[k]
        for a, b in ((0, 1), (1, 2), (2, 0)):
            rows.append(F[:, a]); cols.append(F[:, b])
        ar = 0.5 * np.linalg.norm(np.cross(B.V[F[:, 1]] - B.V[F[:, 0]], B.V[F[:, 2]] - B.V[F[:, 0]]), axis=1)
        for j in range(3):
            np.add.at(areas, F[:, j], ar / 3)
    tree = cKDTree(B.V)
    pr = tree.query_pairs(1.5, output_type="ndarray")
    rows.append(pr[:, 0]); cols.append(pr[:, 1])
    r = np.concatenate(rows); c = np.concatenate(cols)
    import scipy.sparse as sp
    A = sp.coo_matrix((np.ones(len(r)), (r, c)), shape=(B.n, B.n)).tocsr()
    A = ((A + A.T) > 0).astype(np.int8).tocsr()
    return A, areas, tree


def smooth(lab, tree, V, radius, keep=None, iters=1, share=0.5):
    lab = lab.copy()
    for _ in range(iters):
        nb = tree.query_ball_point(V, radius)
        new = lab.copy()
        for i, L in enumerate(nb):
            if len(L) < 3:
                continue
            c = Counter(lab[L].tolist()).most_common(1)[0]
            if c[0] != lab[i] and c[1] > share * len(L):
                new[i] = c[0]
        if keep is not None:
            new[keep] = lab[keep]
        lab = new
    return lab


def islands(lab, A, areas, min_area, keep, protect_labels=()):
    import scipy.sparse.csgraph as cg
    lab = lab.copy()
    changed = 0
    for _ in range(4):
        r, c = A.nonzero()
        same = lab[r] == lab[c]
        import scipy.sparse as sp
        S = sp.coo_matrix((np.ones(same.sum()), (r[same], c[same])), shape=A.shape).tocsr()
        n, comp = cg.connected_components(S, directed=False)
        ca = np.bincount(comp, weights=areas, minlength=n)
        kept = set(comp[keep].tolist())
        small = [k for k in range(n) if ca[k] < min_area and k not in kept]
        if not small:
            break
        sm = np.isin(comp, small)
        # neighbour majority for each small component
        diff = (comp[r] != comp[c]) & sm[r]
        votes = {}
        for a, b in zip(comp[r[diff]], lab[c[diff]]):
            votes.setdefault(a, Counter())[b] += 1
        for k in small:
            if k in votes:
                lab[comp == k] = votes[k].most_common(1)[0][0]; changed += 1
    return lab, changed


def second(lab, V, band):
    """for each vertex: the nearest OTHER label within `band` mm (overlap neighbour), else -1; and the distance to it"""
    out = np.full(len(lab), -1, np.int16); dist = np.full(len(lab), np.inf)
    for L in np.unique(lab):
        m = lab == L
        t = cKDTree(V[m])
        d, _ = t.query(V, distance_upper_bound=band)
        d[m] = np.inf
        better = d < dist
        out[better] = L; dist[better] = d[better]
    return out, dist


def mirror_v(B, i):
    """the left-side twin of a right-side key point: the nearest vertex to the mirrored point in the twin region mesh"""
    q = B.V[i] * np.array([-1, 1, 1.0])
    m = np.where((B.reg == B.reg[i]) & (B.side != B.side[i]))[0]
    if not len(m):
        m = np.arange(B.n)
    return int(m[cKDTree(B.V[m]).query(q)[1]])


# ------------------------------------------------------------------------------------------------ Q524: straight borders
# The labels stay per vertex (the data; clicks, cards and verifiers read them). For the DRAWN border, every mesh edge whose two ends carry
# different labels is cut where the labelling RULE itself changes along the edge (the rule is evaluated at points on the edge: binary search,
# 1/128 of the edge); the cut points of each triangle are joined into border segments, and each vertex near a border stores its distance to
# the nearest segment towards each neighbouring label (up to 2). The viewer turns that into slot weights (own label 1, neighbour 1 - e / R),
# so the shader's line, where the two strongest weights are equal, runs straight through the triangles along the rule's own line instead
# of zig-zagging along the vertices. Edges whose end labels were changed by the smoothing / island clean-up are cut at their mid-point.
# Rule-based / our convention (display only).
SMOOTH_SHARE = 0.8
R_FIELD = 36.0        # mm: the field's reach (> the largest distance from a border-triangle vertex to its border, 34.5 mm on the Female page)
N_BISECT = 7
NORMAL_MM = 15.0      # the nearest-segment search adds this many mm per unit of normal difference (keeps fingers / thighs / the inner arm
                      # from taking a border on the facing surface)


def probe(B, pts, nrm, reg):
    """the rule's (dermatome, nerve) labels at arbitrary points on the skin (positions, normals, region of the mesh they lie on)"""
    Q = copy.copy(B)
    Q.V = pts; Q.N = nrm; Q.reg = reg; Q.n = len(pts)
    Q.X = np.abs(pts[:, 0]); Q.side = np.where(pts[:, 0] >= 0, 1.0, -1.0)
    Q.Vm = pts.copy(); Q.Vm[:, 0] = Q.X
    Q.Nm = nrm.copy(); Q.Nm[:, 0] *= Q.side
    Q.derm = np.full(Q.n, -1, np.int16); Q.cut = np.full(Q.n, -1, np.int16)
    with np.errstate(all="ignore"):
        Q.axial(); Q.upper(); Q.lower()
    return Q.derm, Q.cut


def mesh_edges(B):
    E = []
    for k in B.ids:
        F = B.skin[k]["F"] + B.off[k]
        e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
        E.append(np.unique(np.sort(e, 1), axis=0))
    return np.vstack(E)


def border_fields(B, raw, fin):
    """raw / fin: [derm, cut] per-vertex labels before / after the clean-up. Returns per layer: {vertex: (n1, q1, n2, q2)} arrays and stats."""
    E = mesh_edges(B)
    jobs = []                       # per layer: edges, t
    for li in range(2):
        f, r = fin[li], raw[li]
        e = E[f[E[:, 0]] != f[E[:, 1]]]
        good = lambda a, b: (r[a] == f[a]) & (r[b] != f[a])          # the rule leaves a's label somewhere between a and b
        sw = ~good(e[:, 0], e[:, 1]) & good(e[:, 1], e[:, 0])
        e[sw] = e[sw][:, ::-1]
        ok = good(e[:, 0], e[:, 1])
        jobs.append(dict(e=e, ok=ok, lo=np.zeros(len(e)), hi=np.ones(len(e))))
    for _ in range(N_BISECT):
        pts, nrm, reg, sl = [], [], [], []
        o = 0
        for j in jobs:
            e = j["e"][j["ok"]]; mid = (j["lo"][j["ok"]] + j["hi"][j["ok"]]) / 2
            a, b = e[:, 0], e[:, 1]
            pts.append(B.V[a] + (B.V[b] - B.V[a]) * mid[:, None]); nrm.append(unit(B.N[a] * (1 - mid[:, None]) + B.N[b] * mid[:, None]))
            reg.append(B.reg[a]); sl.append(slice(o, o + len(e))); o += len(e)
        lab = probe(B, np.vstack(pts), np.vstack(nrm), np.concatenate(reg))
        for li, j in enumerate(jobs):
            same = lab[li][sl[li]] == fin[li][j["e"][j["ok"], 0]]
            mid = (j["lo"][j["ok"]] + j["hi"][j["ok"]]) / 2
            j["lo"][j["ok"]] = np.where(same, mid, j["lo"][j["ok"]]); j["hi"][j["ok"]] = np.where(same, j["hi"][j["ok"]], mid)
    out, stats = [], []
    Fall = np.vstack([B.skin[k]["F"] + B.off[k] for k in B.ids])
    tn = unit(np.cross(B.V[Fall[:, 1]] - B.V[Fall[:, 0]], B.V[Fall[:, 2]] - B.V[Fall[:, 0]]))
    for li, j in enumerate(jobs):
        f = fin[li]; e = j["e"]
        t = np.where(j["ok"], (j["lo"] + j["hi"]) / 2, 0.5)
        P = B.V[e[:, 0]] + (B.V[e[:, 1]] - B.V[e[:, 0]]) * t[:, None]
        key = np.minimum(e[:, 0], e[:, 1]).astype(np.int64) * B.n + np.maximum(e[:, 0], e[:, 1])
        order = np.argsort(key); key = key[order]
        def cross_id(a, b):
            k = np.minimum(a, b).astype(np.int64) * B.n + np.maximum(a, b)
            i = np.clip(np.searchsorted(key, k), 0, len(key) - 1)
            return np.where(key[i] == k, order[i], -1)
        fl = f[Fall]
        nd = (fl[:, 0] != fl[:, 1]).astype(int) + (fl[:, 1] != fl[:, 2]) + (fl[:, 2] != fl[:, 0])
        bt = np.where(nd > 0)[0]
        segs = []                   # (p0, p1, la, lb, normal)
        cid = np.stack([cross_id(Fall[bt, 0], Fall[bt, 1]), cross_id(Fall[bt, 1], Fall[bt, 2]), cross_id(Fall[bt, 2], Fall[bt, 0])], 1)
        pa = np.stack([fl[bt, 0], fl[bt, 1], fl[bt, 2]], 1); pb = np.stack([fl[bt, 1], fl[bt, 2], fl[bt, 0]], 1)
        two = nd[bt] == 2
        for (i0, i1) in ((0, 1), (1, 2), (0, 2)):
            m = two & (cid[:, i0] >= 0) & (cid[:, i1] >= 0)
            segs.append((P[cid[m, i0]], P[cid[m, i1]], pa[m, i0], pb[m, i0], tn[bt[m]]))
        three = np.where(nd[bt] == 3)[0]
        if len(three):
            C = P[cid[three]].mean(1)
            for i0 in range(3):
                segs.append((P[cid[three, i0]], C, pa[three, i0], pb[three, i0], tn[bt[three]]))
        p0 = np.vstack([s_[0] for s_ in segs]); p1 = np.vstack([s_[1] for s_ in segs])
        la = np.concatenate([s_[2] for s_ in segs]); lb = np.concatenate([s_[3] for s_ in segs]); sn = np.vstack([s_[4] for s_ in segs])
        ln = np.linalg.norm(p1 - p0, axis=1); ns = np.maximum(1, np.ceil(ln / 0.5)).astype(int) + 1
        rep = np.repeat(np.arange(len(p0)), ns); u = np.concatenate([np.linspace(0, 1, k) for k in ns])
        S = p0[rep] + (p1[rep] - p0[rep]) * u[:, None]; Sn = sn[rep]; Sa = np.minimum(la, lb)[rep]; Sb = np.maximum(la, lb)[rep]
        # every vertex within R_FIELD of a border of its own label: the distance to it, per neighbouring label (the nearest two). All of
        # them, not only the vertices of the border triangles: the weights must fall off evenly (1 / R per mm) on both sides of a border,
        # or the shader's "two strongest equal" test also fires inside a band where a neighbour's weight drops to 0 within one triangle.
        e1 = np.full(B.n, np.inf); n1 = np.full(B.n, 255, np.int16); e2 = np.full(B.n, np.inf); n2 = np.full(B.n, 255, np.int16)
        skey = Sa.astype(np.int64) * 1024 + Sb
        for kk in np.unique(skey):
            sm = skey == kk; X_, Y_ = int(kk // 1024), int(kk % 1024)
            Ss = S[sm]; lo_, hi_ = Ss.min(0) - R_FIELD, Ss.max(0) + R_FIELD
            v = np.where(((f == X_) | (f == Y_)) & (B.V >= lo_).all(1) & (B.V <= hi_).all(1))[0]
            if not len(v):
                continue
            tr6 = cKDTree(np.hstack([Ss, NORMAL_MM * Sn[sm]]))
            _, k = tr6.query(np.hstack([B.V[v], NORMAL_MM * B.N[v]]))
            d = np.linalg.norm(B.V[v] - Ss[k], axis=1)
            keep_ = d < R_FIELD; v = v[keep_]; d = d[keep_]
            other = np.where(f[v] == X_, Y_, X_)
            b1 = d < e1[v]; b2 = ~b1 & (d < e2[v])
            e2[v] = np.where(b1, e1[v], np.where(b2, d, e2[v])); n2[v] = np.where(b1, n1[v], np.where(b2, other, n2[v]))
            e1[v] = np.where(b1, d, e1[v]); n1[v] = np.where(b1, other, n1[v])
        # the vertices of the border triangles (their field must reach across the triangle)
        bv = np.unique(Fall[bt])
        # per mesh its own reach R: 15 % past the farthest border-triangle vertex of that mesh (4..36 mm), so a fine mesh stores a thin band
        # only; q = distance / R in 1/254 steps (the viewer's weight 1 - q / 255 does not need R)
        Rv = np.full(B.n, R_FIELD); Rm = {}
        isb = np.zeros(B.n, bool); isb[bv] = True
        for k in B.ids:
            o = B.off[k]; nn = len(B.skin[k]["V"]); m = isb[o:o + nn] & np.isfinite(e1[o:o + nn])
            Rm[k] = round(float(np.clip(1.15 * e1[o:o + nn][m].max(), 4.0, R_FIELD)) if m.any() else 4.0, 1)
            Rv[o:o + nn] = Rm[k]
        q = lambda e: np.where(e < Rv, np.clip(np.round(e / Rv * 254), 0, 254), 255).astype(np.uint8)
        q1, q2 = q(e1), q(e2)
        n1 = np.where(q1 == 255, 255, n1); n2 = np.where(q2 == 255, 255, n2)
        out.append((n1, q1, n2, q2, Rm))
        stats.append(dict(edges=int(len(e)), probed=int(j["ok"].sum()), segments=int(len(p0)), field_vertices=int(np.isfinite(e1).sum()),
                          two_neighbours=int(np.isfinite(e2).sum()), border_tri_vertices_beyond_R=int((~np.isfinite(e1[bv])).sum())))
    return out, stats


def enc_field(n1, q1, n2, q2, Rm, o, n):
    """sparse: [u16 vertex][u8 n1][u8 q1][u8 n2][u8 q2] per vertex of this mesh that stores a neighbour"""
    s = slice(o, o + n)
    v = np.nonzero(n1[s] != 255)[0]
    if not len(v):
        return None
    assert n <= 65535
    rec = np.zeros(len(v), dtype=[("v", "<u2"), ("n1", "u1"), ("q1", "u1"), ("n2", "u1"), ("q2", "u1")])
    rec["v"] = v; rec["n1"] = n1[s][v]; rec["q1"] = q1[s][v]; rec["n2"] = np.where(n2[s][v] < 0, 255, n2[s][v]); rec["q2"] = q2[s][v]
    # the public sidecar refuses its banned terms anywhere, base64 included: a record whose text spells one has its distance step(s)
    # moved by one (<= R / 254 mm, below the display's precision) until none is left
    for _ in range(200):
        b = base64.b64encode(rec.tobytes()).decode("ascii")
        hit = BAN.search(b)
        if not hit:
            return b
        for r_ in range(hit.start() * 3 // 4 // 6, min(len(rec), (hit.end() * 3 // 4) // 6 + 1)):
            for f_ in ("q1", "q2"):
                if rec[f_][r_] != 255:
                    rec[f_][r_] = rec[f_][r_] + 1 if rec[f_][r_] < 254 else 253
    raise SystemExit("enc_field: could not avoid a banned term")


def enc(a):
    a = np.asarray(a)
    a = np.where(a < 0, 255, a).astype(np.uint8)
    return base64.b64encode(a.tobytes()).decode("ascii")


# ------------------------------------------------------------------------------------------------ main
def build(key, src):
    P = load_page(src, key)
    B = Body(key, P)
    B.axial(); B.upper(); B.lower()
    assert (B.derm >= 0).all() and (B.cut >= 0).all(), "unlabelled vertices"
    kp = B.key_points()
    A, areas, tree = graph(B)
    raw = {lv: DERM[B.derm[i]] for lv, i in kp.items()}
    rawl = {lv: DERM[B.derm[mirror_v(B, i)]] for lv, i in kp.items()}
    print(key, "RAW wrong R", {k: v for k, v in raw.items() if v != k}, "L", {k: v for k, v in rawl.items() if v != k}, "missing", sorted(set(KEY_TEXT) - set(kp)))
    keep = np.array(sorted(kp.values()))
    raw_lab = [B.derm.copy(), B.cut.copy()]
    for name in ("derm", "cut"):
        lab = getattr(B, name).astype(np.int16)
        # key point neighbourhoods keep their own level (a 6 mm disc), the rest is smoothed and cleaned of islands
        if name == "derm" and FORCE:
            for lv, i in kp.items():
                near = tree.query_ball_point(B.V[i], 6.0)
                lab[near] = DI[lv] if lv in DI else lab[i]
        # Q524: a vertex is flipped only when 80 % of the vertices within 5 mm agree (was 50 %): that still removes single-vertex noise, but
        # no longer moves a straight rule border by a vertex where the mesh is denser on one side (which made the bands wave)
        lab = smooth(lab, tree, B.V, 5.0, keep=keep, share=SMOOTH_SHARE)
        lab, ch = islands(lab, A, areas, 150.0, keep)
        setattr(B, name, lab)
    import time as _t
    t0 = _t.time()
    fields, fstats = border_fields(B, raw_lab, [B.derm, B.cut])
    print(key, "Q524 border fields", round(_t.time() - t0, 1), "s", fstats)
    d2, dd = second(B.derm, B.V, 20.0)
    c2, cd = second(B.cut, B.V, 12.0)
    # Q520: a border that runs exactly along a seam between two skin meshes (no triangle crosses it, so the viewer's in-triangle border
    # line cannot see it): sb = bit 0 dermatome / bit 1 cutaneous nerve differs at a coincident vertex (<= 1.5 mm) of another skin mesh
    mid = np.concatenate([np.full(len(B.skin[k]["V"]), i) for i, k in enumerate(B.ids)])
    pr = tree.query_pairs(1.5, output_type="ndarray")
    pr = pr[mid[pr[:, 0]] != mid[pr[:, 1]]]
    sb = np.zeros(B.n, np.uint8)
    for bit, lab in ((1, B.derm), (2, B.cut)):
        q = pr[lab[pr[:, 0]] != lab[pr[:, 1]]]
        sb[q[:, 0]] |= bit; sb[q[:, 1]] |= bit
    meshes = {}
    for k in B.ids:
        o = B.off[k]; n = len(B.skin[k]["V"]); s = slice(o, o + n)
        meshes[k] = {"vc": n, "d": enc(B.derm[s]), "d2": enc(d2[s]), "c": enc(B.cut[s]), "c2": enc(c2[s])}
        for nm, fd in (("dz", fields[0]), ("cz", fields[1])):        # Q524: the border field (see border_fields)
            z = enc_field(*fd, o, n)
            if z:
                meshes[k][nm] = z; meshes[k][nm + "r"] = fd[4][k]
        if sb[s].any():
            meshes[k]["sb"] = [[int(v), int(sb[o + v])] for v in np.nonzero(sb[s])[0]]
    # Q520: the Female page's nipple (its own illustrative mesh, drawn in the skin layers) carries the labels of the skin point in front of
    # it; the areola (its mesh lies under her skin, up to 7 mm) is shown as a tint of the skin: a disc around that skin point, radius = the
    # areola mesh's own size (geometric mean of its two half-extents). t = 0..255 per vertex, linear in the distance to the disc's edge
    # (128 = on the edge, 32 per mm), so the viewer draws the edge as a smooth circle; 255 on the nipple. Display only, the labels stay
    # those of the point. Rule-based / our convention.
    ill_info = {}
    if B.nip is not None:
        tint = np.zeros(B.n, np.uint8)
        for sd in "lr":
            Vn = ill_V(P, "nipple_" + sd); cn = Vn.mean(0)
            j = int(tree.query(cn)[1])
            Va = ill_V(P, "areola_" + sd); Xa = Va - Va.mean(0)
            ext = (lambda pr: (pr.max(0) - pr.min(0)) / 2)(Xa @ np.linalg.svd(Xa, full_matrices=False)[2].T)
            r_ar = float(np.sqrt(ext[0] * ext[1]))
            dist = np.linalg.norm(B.V - B.V[j], axis=1)
            near_a = np.where((dist < r_ar + 8) & (np.sign(B.V[:, 0]) == np.sign(B.V[j, 0])) & (B.N[:, 2] > -0.2))[0]
            tv = np.clip(128 + (r_ar - dist[near_a]) * 32, 0, 255).astype(np.uint8)
            tint[near_a] = np.maximum(tint[near_a], tv)
            inside = tv >= 128
            k = "nipple_" + sd; n = len(Vn)
            full = lambda a: np.full(n, a, np.int16)
            meshes_ill = {"vc": n, "d": enc(full(B.derm[j])), "d2": enc(full(d2[j])), "c": enc(full(B.cut[j])), "c2": enc(full(c2[j])),
                          "t": base64.b64encode(np.full(n, 255, np.uint8).tobytes()).decode("ascii"), "ill": "nipple", "region": "mammary_region"}
            ill_info[k] = meshes_ill
            print(key, k, "skin point", np.round(B.V[j], 1).tolist(), "derm", DERM[B.derm[j]], "cut", CUT[B.cut[j]],
                  "areola radius (mm)", round(r_ar, 1), "skin vertices inside", int(inside.sum()), "nipple shift of the bands (mm)", round(getattr(B, "nip_shift", 0.0), 1))
        for k in B.ids:
            o = B.off[k]; n = len(B.skin[k]["V"]); tt = tint[o:o + n]
            if tt.any():
                meshes[k]["t"] = base64.b64encode(tt.tobytes()).decode("ascii")
        meshes.update(ill_info)
    # region summaries (area-weighted shares) -> the cards' region tables
    regs = {}
    for k in B.ids:
        b = region_of(k); o = B.off[k]; n = len(B.skin[k]["V"])
        regs.setdefault(b, []).append(np.arange(o, o + n))
    summ_d, summ_c = {}, {}
    for b, L in regs.items():
        ii = np.concatenate(L); w = areas[ii]
        for lab, names, out in ((B.derm, DERM, summ_d), (B.cut, CUT, summ_c)):
            cnt = np.bincount(lab[ii], weights=w, minlength=len(names)); tot = cnt.sum()
            order = np.argsort(-cnt)
            sh = [(names[j], round(float(cnt[j] / tot), 3)) for j in order if cnt[j] / tot >= 0.01]
            out[b] = sh
    kpo = {lv: {"mesh": B.ids[np.searchsorted([B.off[k] for k in B.ids], i, side="right") - 1],
                "v": int(i - B.off[B.ids[np.searchsorted([B.off[k] for k in B.ids], i, side="right") - 1]]),
                "p": [round(float(x), 1) for x in B.V[i]], "label": DERM[B.derm[i]], "text": KEY_TEXT[lv]} for lv, i in kp.items()}
    # left side key points: the mirror vertex of each (nearest skin vertex to the mirrored point)
    kpl = {}
    for lv, i in kp.items():
        q = B.V[i] * np.array([-1, 1, 1.0]); j = mirror_v(B, i)
        kpl[lv] = {"p": [round(float(x), 1) for x in B.V[j]], "label": DERM[B.derm[j]], "dist_mm": round(float(np.linalg.norm(B.V[j] - q)), 1)}
    L = B.L
    lms = {"x_midclavicular": L.x_mcl, "rib_heights_at_mcl": L.rib, "spinous_tip_heights": L.sp, "xiphisternum_y": L.xiph,
           "umbilicus_y": B.umb_y, "asis": L.asis.tolist(), "pubic_tubercle": L.ptub.tolist(), "ischial_tuberosity": L.isch.tolist(),
           "acromioclavicular_joint": L.acj.tolist(), "lateral_epicondyle": L.lat_epi.tolist(), "medial_epicondyle": L.med_epi.tolist(),
           "medial_femoral_condyle": L.med_cond.tolist(), "medial_malleolus": L.med_mal.tolist(), "lateral_malleolus": L.lat_mal.tolist(),
           "mtp3": L.mt_head[3].tolist(), "calcaneus_lateral": L.calc_lat.tolist(), "anus_skin": B.anus.tolist(), "tragus_skin": B.tragus.tolist(),
           "anterior_key_heights": B.K, "posterior_key_heights": B.Kp}
    def rnd(o):
        if isinstance(o, dict):
            return {k: rnd(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [rnd(v) for v in o]
        if isinstance(o, (float, np.floating)):
            return round(float(o), 1)
        return o
    out = {"schema": "nmsk.skin_labels.q516.v1", "round": "Q516", "page": key, "generated": datetime.date.today().isoformat(),
           "doc": "Per-vertex skin labels of this page: d = dermatome index into derm_levels, c = cutaneous nerve index into cut_nerves, "
                  "d2 / c2 = the nearest other label within the border band (derm 20 mm, cut 12 mm), 255 = none; one byte per vertex, base64, "
                  "in the page's own vertex order (vc checked by the viewer). Q520: t = display tint per vertex (>= 128 inside the areola disc, linear 32 per mm across its edge; 255 on the nipple; "
                  "Female page only); sb = [[vertex, flags]] seam borders (bit 0 dermatome, bit 1 nerve: the label differs at a coincident vertex of another skin mesh); "
                  "ill = an illustrative non-skin mesh drawn in the skin layers with the labels of the skin point in front of it "
                  "(region = the skin region its card names). Q524: dz / cz = the drawn border's field (dermatome / nerve), records "
                  "[u16 vertex][n1][q1][n2][q2] for each vertex near a border: the labels across it and the distance to the rule's border "
                  "line in steps of R / 254 (dzr / czr = R in mm, the mesh's own reach; 255 = none); the viewer's slot weights are own 1, neighbour "
                  "1 - q / 255. Built by scripts/anatomy/q516/build_q516.py.",
           "derm_levels": DERM, "cut_nerves": CUT, "derm_colours": DERM_COLOURS, "cut_colours": CUT_COLOURS, "bands_mm": {"derm": 20, "cut": 12}, "borders": BORDERS, "sources": SOURCES,
           "key_points": kpo, "key_points_left": kpl, "landmarks": rnd(lms), "regions_derm": summ_d, "regions_cut": summ_c,
           "meshes": meshes, "counts": {"vertices": int(B.n), "meshes": len(B.ids)}}
    return out, B


def main():
    a = sys.argv[1:]
    src = Path(a[a.index("--src") + 1]) if "--src" in a else REPO / "build/q309"
    for key in PAGES:
        out, B = build(key, src)
        p = Path(str(OUT).format(page=key))
        p.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        bad = {k: v["label"] for k, v in out["key_points"].items() if v["label"] != k}
        badl = {k: v["label"] for k, v in out["key_points_left"].items() if v["label"] != k}
        print(f"{key}: {p.name} {p.stat().st_size // 1024} KB, {B.n} vertices, key points {len(out['key_points'])}, wrong R {bad} L {badl}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
