"""Writes data/anatomy/attachments_q535.json (curated multi-attachment rows): Q535 (27 structures) + Q540 (forearm and hand).

    python3 scripts/anatomy/q535/gen_data_q535.py [out.json]      default: data/anatomy/attachments_q535.json
"""
import json, sys
from pathlib import Path
OUT = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parents[3] / "data" / "anatomy" / "attachments_q535.json")
M = "mannan14"
def R(r, lab, tg=None, pl=None, src=(), st="verified", part=None, var=False, note=None):
    d = {"r": r, "lab": lab, "tg": tg or {"k": "bone"}, "pl": pl or {"rule": "part" if part else "none"}, "src": list(src), "st": st}
    if part: d["part"] = part
    if var: d["var"] = 1
    if note: d["note"] = note
    return d
def B(*names): return {"k": "bone", "bone": list(names)}
def MS(kind, *names): return {"k": kind, "mesh": list(names)}
def MC(zone=None, frm=None, gap=12, excl=None, half=None):
    d = {"rule": "mesh_contact", "gap": gap}
    if half: d["half"] = half
    if zone: d["zone"] = zone
    if frm: d["from"] = frm
    if excl: d["excl"] = excl
    return d
def BC(zone=None, frm=None, gap=12, excl=None, half=None):
    d = MC(zone, frm, gap, excl, half); d["rule"] = "bone_contact"; return d

SRC = {
 "mannan14": {"t": "Noor MA. Mannan's Regional Dissection and Surface Anatomy, 14th ed. Jaypee Brothers, New Delhi (owner's copy; page in each row)", "doi": None, "pmid": None, "k": "textbook", "v": "read in this round (page cited per row)"},
 "laprade2007post": {"t": "LaPrade RF et al. 2007, J Bone Joint Surg Am 89(4):758-764 (posterior knee)", "doi": "10.2106/JBJS.F.00120", "pmid": "17403797", "k": "journal", "v": "abstract checked (PubMed) in Q535"},
 "benninger2013": {"t": "Benninger B, Delamarter T 2013, Folia Morphol (Warsz) 72(1):1-9", "doi": "10.5603/fm.2013.0001", "pmid": "23749704", "k": "journal", "v": "abstract checked (PubMed) in Q535"},
 "godin2017": {"t": "Godin JA et al. 2017, Am J Sports Med 45(11):2595-2603", "doi": "10.1177/0363546517707961", "pmid": "28609131", "k": "journal", "v": "abstract checked (PubMed) in Q535"},
 "vieira2007": {"t": "Vieira EL et al. 2007, Arthroscopy 23(3):269-274", "doi": "10.1016/j.arthro.2006.11.019", "pmid": "17349469", "k": "journal", "v": "abstract checked (PubMed) in Q535"},
 "fairclough2006": {"t": "Fairclough J et al. 2006, J Anat 208(3):309-316", "doi": "10.1111/j.1469-7580.2006.00531.x", "pmid": "16533314", "k": "journal", "v": "abstract checked (PubMed) in Q535"},
 "stecco2013gm": {"t": "Stecco A et al. 2013, J Bodyw Mov Ther 17(4):512-517", "doi": "10.1016/j.jbmt.2013.04.004", "pmid": "24139012", "k": "journal", "v": "abstract checked (PubMed) in Q535"},
 "anetai2025": {"t": "Anetai H et al. 2025, Sci Rep 15:21251 (gluteus maximus re-evaluated, 25 cadavers)", "doi": "10.1038/s41598-025-05361-x", "pmid": "40593049", "k": "journal", "v": "abstract checked (PubMed) in Q535"},
 "huang2013": {"t": "Huang BK et al. 2013, Radiographics 33(5):1437-1452", "doi": "10.1148/rg.335125171", "pmid": "24025934", "k": "journal", "v": "abstract checked (PubMed) in Q535"},
 "cho2018tfl": {"t": "Cho KH et al. 2018, Folia Morphol (Warsz) 77(4):703-710", "doi": "10.5603/FM.a2018.0015", "pmid": "29500891", "k": "journal", "v": "abstract checked (PubMed) in Q535"},
 "caetano2018": {"t": "Caetano EB et al. 2018, Rev Bras Ortop 53(1):75-81 (bicipital aponeurosis, 60 limbs)", "doi": "10.1016/j.rboe.2017.11.014", "pmid": "29367910", "k": "journal", "v": "abstract checked (PubMed) in Q535"},
 "mochizuki2004": {"t": "Mochizuki T et al. 2004, Clin Anat 17(1):50-54", "doi": "10.1002/ca.10142", "pmid": "14695588", "k": "journal", "v": "abstract checked (PubMed) in Q535"},
 "olewnik2019tp": {"t": "Olewnik L 2019, Clin Anat 32(4):557-565", "doi": "10.1002/ca.23350", "pmid": "30758860", "k": "journal", "v": "abstract checked (PubMed) in Q535"},
 "park2021tp": {"t": "Park JH et al. 2021, Diagnostics (Basel) 11(9):1619", "doi": "10.3390/diagnostics11091619", "pmid": "34573961", "k": "journal", "v": "abstract checked (PubMed) in Q535"},
 "sakamoto2025pl": {"t": "Sakamoto K et al. 2025, BMC Musculoskelet Disord 26:82", "doi": "10.1186/s12891-025-08319-2", "pmid": "39849446", "k": "journal", "v": "abstract checked (PubMed) in Q535"},
 "willard2012": {"t": "Willard FH et al. 2012, J Anat 221(6):507-536", "doi": "10.1111/j.1469-7580.2012.01511.x", "pmid": "22630613", "k": "journal", "v": "abstract checked (PubMed) in Q535"},
 "kurtys2020": {"t": "Kurtys K et al. 2020, Anat Sci Int 95(4):553-558 (plantaris insertion, case report)", "doi": "10.1007/s12565-020-00540-4", "pmid": "32248353", "k": "journal", "v": "abstract checked (PubMed) in Q535"},
 "terry_laprade1996pl": {"t": "Terry GC, LaPrade RF 1996, Am J Sports Med 24(6):732-739 (posterolateral knee)", "doi": "10.1177/036354659602400606", "pmid": "8947393", "k": "journal", "v": "abstract checked (PubMed) in Q535: lists the structures only, not the arms"},
}

S = {}
# ---------------- knee: semimembranosus
S["semimembranosus"] = {"note": "LaPrade 2007 counts eight distal attachments; its abstract names four (OPL expansion, direct arm, anterior arm, distal tibial expansion over popliteus). Mannan p. 240 gives the groove insertion and three expansions (OPL, popliteus fascia, tibial collateral ligament + fascia cruris). Benninger 2013: consistent trifurcation; the OPL is a tendon expansion of the unit. The one-to-one match of our eight rows to LaPrade's eight is not stated in the abstract.",
 "rows": [
  R("o", "Ischial tuberosity, upper lateral impression", B("hip_bone"), part="semimembranosus.origin_ischial_tuberosity", src=["miller2007", M + ":240"]),
  R("i", "Direct arm: groove on the posterior surface of the medial tibial condyle", B("tibia"), part="semimembranosus.insertion_tibial_complex", src=["laprade2007post", M + ":240", "beltran2003"]),
  R("i", "Anterior (reflected) arm: medial tibial condyle, deep to the tibial collateral ligament", B("tibia"), src=["laprade2007post", "beltran2003"], part="semimembranosus.insertion_anterior_arm", pl={"rule": "none"},
    note="no separate geometry: the muscle mesh ends as one tendon; the arm is listed, not drawn"),
  R("i", "Oblique popliteal ligament (lateral expansion across the posterior capsule)", MS("ligament", "oblique_popliteal_ligament"), MC("distal", gap=25), ["laprade2007post", "benninger2013", M + ":240"],
    part="semimembranosus.insertion_oblique_popliteal_ligament_arm", note="Benninger 2013 calls it an oblique popliteal tendon / expansion of semimembranosus rather than a ligament"),
  R("i", "Fascia over popliteus (distal tibial expansion)", MS("fascia", "popliteus"), MC("distal"), ["laprade2007post", M + ":240"], part="semimembranosus.insertion_distal_tibial_expansion_popliteus_fascia",
    note="the popliteus fascia has no mesh of its own: the point sits on the surface of the popliteus muscle it covers (rule-based)"),
  R("i", "Tibial collateral ligament and fascia cruris (medial expansion)", MS("ligament", "tibial_collateral_ligament"), MC("distal"), [M + ":240", "mochizuki2004"]),
  R("i", "Posteromedial joint capsule (capsular arm)", {"k": "capsule"}, None, ["beltran2003", "sims2004"], part="semimembranosus.insertion_capsular_arm", note="the knee capsule has no mesh on this page"),
  R("i", "Posterior horn of the medial meniscus (meniscal arm)", MS("meniscus", "medial_meniscus"), MC("distal", gap=15), ["demaeseneer2014sm", "beltran2003"], part="semimembranosus.insertion_meniscal_arm"),
 ]}
# ---------------- iliotibial tract
S["iliotibial_tract"] = {"note": "A thickening of the fascia lata, so 'origin' / 'insertion' are by convention. Distal attachments per Vieira 2007 (linea aspera, upper border of the lateral epicondyle, patella, Gerdy's tubercle, capsulo-osseous layer) and Godin 2017 (two Kaplan bundles 53.6 and 31.4 mm proximal to the lateral epicondyle; patella; Gerdy; capsulo-osseous layer to the lateral tibial tubercle).",
 "rows": [
  R("o", "Iliac crest, anterior part (iliac tubercle)", B("hip_bone"), part="iliotibial_tract.origin_q256", src=[M + ":204", "huang2013"]),
  R("o", "Gluteal aponeurosis (fascia over gluteus medius), merging with the tract at the hip", MS("fascia", "gluteus_medius"), MC("proximal", gap=15), ["huang2013", M + ":205"],
    note="receives: the gluteal aponeurosis has no mesh of its own; the point is where the tract meets the surface of gluteus medius (rule-based)"),
  R("i", "Lateral intermuscular septum and linea aspera", MS("fascia", "lateral_femoral_intermuscular_septum", "lateral_intermuscular_septum"), MC("distal", gap=10), ["vieira2007", "stecco2013gm"]),
  R("i", "Distal femur: deep (Kaplan) fibres, proximal and distal bundles above the lateral epicondyle", B("femur"), BC("distal", gap=15), ["godin2017", "fairclough2006", "vieira2007"],
    part="iliotibial_tract.distal_femoral_anchorage", note="one composite point for both bundles (the tract mesh does not separate them); Godin 2017: bundles 53.6 mm and 31.4 mm proximal to the lateral epicondyle"),
  R("i", "Patella and lateral patellar retinaculum (iliopatellar band)", MS("retinaculum", "lateral_patellar_retinaculum"), MC("distal", gap=15), ["vieira2007", "godin2017", M + ":204"]),
  R("i", "Gerdy's tubercle (anterolateral tibia)", B("tibia"), part="iliotibial_tract.insertion_q256", src=["godin2017", "vieira2007", M + ":204"]),
  R("i", "Capsulo-osseous layer: lateral tibial tubercle between the fibular head and Gerdy's tubercle", B("tibia"), None, ["godin2017", "vieira2007"], note="the layer has no mesh; listed, not drawn"),
 ]}
S["tensor_fasciae_latae"] = {"rows": [
  R("o", "Iliac crest, anterior outer lip (behind the ASIS)", B("hip_bone"), part="tensor_fasciae_latae.origin_iliac_crest_outer_lip", src=["alhayani2009"]),
  R("i", "Iliotibial tract, below and in front of the greater trochanter (continues to Gerdy's tubercle)", MS("fascia", "iliotibial_tract"), MC("distal"), [M + ":205", "alhayani2009", "cho2018tfl", "huang2013"],
    part="tensor_fasciae_latae.insertion_iliotibial_tract"),
 ]}
S["gluteus_maximus"] = {"note": "CONTESTED extent of the fascial insertion: Mannan p. 226 and Stecco 2013 give the iliotibial tract as the major insertion; Anetai 2025 (25 cadavers) found the superior three-fourths mostly inserted into the gluteal tuberosity with partial adhesion to the tract, the inferior part into a complex with the lateral femoral intermuscular septum.",
 "rows": [
  R("o", "Ilium behind the posterior gluteal line and dorsal iliac crest", B("hip_bone"), part="gluteus_maximus.origin_q323", src=[M + ":226"]),
  R("o", "Posterior lower sacrum and side of the coccyx", B("sacrum", "coccyx"), BC("proximal", gap=15), [M + ":226"]),
  R("o", "Sacrotuberous ligament (dorsal surface)", MS("ligament", "sacrotuberous_ligament"), MC(None, gap=12), [M + ":226"]),
  R("o", "Aponeurosis of erector spinae", {"k": "aponeurosis"}, None, [M + ":226"], note="no mesh for the aponeurosis; listed, not drawn"),
  R("o", "Fascia covering gluteus medius (gluteal aponeurosis)", MS("fascia", "gluteus_medius"), MC("proximal", gap=12), [M + ":226"], note="no mesh for the gluteal aponeurosis: point on the surface of gluteus medius it covers (rule-based)"),
  R("i", "Iliotibial tract (upper greater part and lower superficial fibres)", MS("fascia", "iliotibial_tract"), MC("distal", gap=15), [M + ":226", "stecco2013gm", "anetai2025"], st="contested",
    part="gluteus_maximus.insertion_fascia_lata_iliotibial_tract", note="Anetai 2025: partial adhesion only; the main tendon goes to the gluteal tuberosity"),
  R("i", "Gluteal tuberosity of the femur (lower deep fibres)", B("femur"), part="gluteus_maximus.insertion_femur", src=[M + ":226", "stecco2013gm", "anetai2025"], note="how much of the muscle ends here is contested (row above)"),
  R("i", "Lateral intermuscular septum of the thigh", MS("fascia", "lateral_femoral_intermuscular_septum", "lateral_intermuscular_septum"), MC("distal", gap=15), ["stecco2013gm", "anetai2025"],
    part="gluteus_maximus.insertion_lateral_intermuscular_septum"),
 ]}
S["gluteus_medius"] = {"note": "No source found for an insertion of gluteus medius INTO the iliotibial tract. The fascial link is its origin from the gluteal aponeurosis covering it (Mannan p. 235), which merges with the iliotibial tract at the hip (Huang 2013).",
 "rows": [
  R("o", "Outer ilium between the iliac crest / posterior gluteal line and the anterior gluteal line", B("hip_bone"), part="gluteus_medius.origin_q323", src=[M + ":235"], pl={"rule": "bone_contact", "zone": "proximal", "gap": 12}),
  R("o", "Gluteal aponeurosis covering it (continuous with the fascia lata / iliotibial tract)", MS("fascia", "fascia_lata", "iliotibial_tract"), MC("proximal", gap=15), [M + ":235", "huang2013"]),
  R("i", "Greater trochanter: lateral facet and superoposterior facet", B("femur"), part="gluteus_medius.insertion_greater_trochanter_complex", src=[M + ":235", "robertson2008", "pfirrmann2001"]),
 ]}
S["biceps_femoris"] = {"note": "Mannan pp. 239-240 for heads and main insertions. The arm-level rows (Terry & LaPrade 1996, biceps femoris complex) are kept as detail under the numbered rows; the muscle mesh is one piece, so arms are not drawn separately.",
 "rows": [
  R("o", "Long head: ischial tuberosity (common tendon with semitendinosus)", B("hip_bone"), part="biceps_femoris.origin_q323", src=[M + ":239"]),
  R("o", "Long head: lower part of the sacrotuberous ligament", MS("ligament", "sacrotuberous_ligament"), MC("proximal", gap=12), [M + ":239"]),
  R("o", "Short head: lateral lip of the linea aspera and upper lateral supracondylar line", B("femur"), BC(None, gap=10), [M + ":240"]),
  R("o", "Short head: lateral intermuscular septum", MS("fascia", "lateral_femoral_intermuscular_septum", "lateral_intermuscular_septum"), MC(None, gap=10), [M + ":240"]),
  R("i", "Head of the fibula (main tendon, embracing the fibular collateral ligament)", B("fibula"), part="biceps_femoris.insertion_q323", src=[M + ":240", "terry1996"]),
  R("i", "Fibular collateral ligament", MS("ligament", "fibular_collateral_ligament"), MC("distal", gap=12), [M + ":240", "terry1996"]),
  R("i", "Lateral condyle of the tibia", B("tibia"), BC("distal", gap=12, excl="biceps_femoris.insertion_q323"), [M + ":240"]),
  R("i", "Short head: confluens with the capsulo-osseous layer of the iliotibial tract", MS("fascia", "iliotibial_tract"), None, ["terry1996"], part="biceps_femoris.insertion_sh_confluens", note="the capsulo-osseous layer has no mesh; listed, not drawn"),
 ]}
S["sartorius"] = {"rows": [
  R("o", "Anterior superior iliac spine and upper half of the notch below it", B("hip_bone"), part="sartorius.origin_q323", src=[M + ":212"]),
  R("i", "Upper medial surface of the tibia, in front of gracilis and semitendinosus (pes anserinus)", B("tibia"), BC("distal", gap=12), [M + ":212"], part="sartorius.insertion_q323"),
  R("i", "Crural fascia (superficial fibrous bundle on sartorius fused with the fascia cruris)", MS("fascia", "crural_fascia"), MC("distal", gap=12), ["mochizuki2004", "zielinska2023pes"], part="sartorius.insertion_pes_anserinus_superficial_layer"),
 ]}
S["gracilis"] = {"rows": [
  R("o", "Body and inferior ramus of the pubis, and ischial ramus", B("hip_bone"), part="gracilis.origin_q323", src=[M + ":242"]),
  R("i", "Upper medial surface of the tibia, behind sartorius, above semitendinosus (pes anserinus)", B("tibia"), part="gracilis.insertion_q323", src=[M + ":242", "zielinska2023pes"]),
  R("i", "Crural fascia (aponeurotic membrane of the distal tendon)", MS("fascia", "crural_fascia"), MC("distal", gap=12), ["mochizuki2004"], part="gracilis.distal_tendon_aponeurotic_membrane"),
 ]}
S["semitendinosus"] = {"rows": [
  R("o", "Ischial tuberosity, lower medial impression (common tendon with the long head of biceps femoris)", B("hip_bone"), part="semitendinosus.origin_q323", src=[M + ":240"]),
  R("i", "Upper medial surface of the tibia, behind and below sartorius and gracilis (pes anserinus)", B("tibia"), part="semitendinosus.insertion_q323", src=[M + ":240"]),
  R("i", "Crural fascia (aponeurotic membrane of the distal tendon)", MS("fascia", "crural_fascia"), MC("distal", gap=12), ["mochizuki2004"]),
 ]}
S["plantaris"] = {"rows": [
  R("o", "Popliteal surface of the femur, lateral supracondylar line", B("femur"), BC("proximal", gap=12), ["kurtys2020"], part="plantaris.origin_q323"),
  R("o", "Knee joint capsule (posterior)", {"k": "capsule"}, None, ["kurtys2020"], note="the knee capsule has no mesh on this page"),
  R("i", "Calcaneal tuberosity, medial to the calcaneal (Achilles) tendon", B("calcaneus"), part="plantaris.insertion_q323", src=["kurtys2020"]),
  R("i", "Variant: merging with the calcaneal (Achilles) tendon", MS("tendon", "calcaneal_tendon"), MC("distal", gap=12), ["kurtys2020"], var=True),
 ]}
TP = "tibialis_posterior."
S["tibialis_posterior"] = {"note": "Mannan p. 292: all tarsal bones except the talus and the metatarsals except the first; navicular (larger medial part) and slips. Olewnik 2019 (80 limbs) types I-IV and Park 2021 (118 feet): number of bands varies; the main tendon always reaches the navicular and medial cuneiform. The muscle mesh ends above the ankle, so foot attachments are listed, not drawn.",
 "rows": [
  R("o", "Posterior tibia, interosseous membrane and posterior fibula", B("tibia"), part="tibialis_posterior.origin_q323", src=["gray_students4"], st="recalled-unverified"),
  R("o", "Interosseous membrane of the leg", MS("membrane", "interosseous_membrane_of_leg", "interosseous_membrane_leg"), MC("proximal", gap=10), ["gray_students4"], st="recalled-unverified"),
  R("i", "Navicular tuberosity (main tendon)", B("navicular"), BC("distal", gap=10), [M + ":292", "olewnik2019tp", "park2021tp"], part=TP + "insertion_navicular_tuberosity"),
  R("i", "Medial cuneiform (main tendon)", B("cuneiform_medial"), BC("distal", gap=10), ["olewnik2019tp", "park2021tp"], part=TP + "insertion_medial_cuneiform"),
  R("i", "Intermediate cuneiform (accessory band)", B("cuneiform_intermediate"), None, [M + ":292", "olewnik2019tp"], part=TP + "insertion_intermediate_cuneiform", var=True),
  R("i", "Lateral cuneiform (accessory band)", B("cuneiform_lateral"), None, [M + ":292", "olewnik2019tp"], part=TP + "insertion_lateral_cuneiform", var=True),
  R("i", "Cuboid (slip)", B("cuboid"), None, [M + ":292"], part=TP + "insertion_cuboid"),
  R("i", "Bases of metatarsals 2-4 (accessory bands)", B("second_metatarsal_bone"), None, [M + ":292", "olewnik2019tp"], part=TP + "insertion_metatarsal_2_base", var=True),
  R("i", "Base of metatarsal 5 (accessory band)", B("fifth_metatarsal_bone"), None, ["olewnik2019tp", "bloome2003"], part=TP + "insertion_metatarsal_5_base", var=True),
  R("i", "Sustentaculum tali (posterior band)", B("calcaneus"), None, ["bothe2026"], part=TP + "insertion_sustentaculum_tali_ramus_sustentacularis"),
 ]}
S["fibularis_longus"] = {"note": "Sakamoto 2025 (100 feet): type I first metatarsal base only, type II medial cuneiform and first metatarsal. Accessory slips (Edama 2020) are kept as detail.",
 "rows": [
  R("o", "Head and upper two-thirds of the lateral surface of the fibula", B("fibula"), part="fibularis_longus.origin_q323", src=[M + ":259"]),
  R("o", "Deep surface of the fascia cruris", MS("fascia", "crural_fascia"), MC("proximal", gap=10), [M + ":259"]),
  R("o", "Anterior crural intermuscular septum", MS("fascia", "anterior_intermuscular_septum_of_leg", "anterior_intermuscular_septum_leg"), MC("proximal", gap=10), [M + ":259"]),
  R("o", "Posterior crural intermuscular septum", MS("fascia", "posterior_intermuscular_septum_of_leg"), MC("proximal", gap=10), [M + ":259"]),
  R("o", "Lateral condyle of the tibia (occasional)", B("tibia"), None, [M + ":259"], var=True),
  R("i", "Lateral side of the base of the first metatarsal", B("first_metatarsal_bone"), part="fibularis_longus.insertion_q323", src=[M + ":259", "sakamoto2025pl"]),
  R("i", "Medial cuneiform (lateral side; type II)", B("cuneiform_medial"), None, [M + ":259", "sakamoto2025pl"], part="fibularis_longus.insertion_medial_cuneiform"),
 ]}
S["extensor_digitorum_longus"] = {"rows": [
  R("o", "Upper three-fourths of the anterior (medial) surface of the fibula and lateral tibial condyle", B("fibula", "tibia"), part="extensor_digitorum_longus.origin_q323", src=[M + ":256"]),
  R("o", "Interosseous membrane (upper anterior part)", MS("membrane", "interosseous_membrane_of_leg", "interosseous_membrane_leg"), MC("proximal", gap=10), [M + ":256"]),
  R("o", "Deep surface of the fascia cruris", MS("fascia", "crural_fascia"), MC("proximal", gap=10), [M + ":256"]),
  R("o", "Anterior crural intermuscular septum", MS("fascia", "anterior_intermuscular_septum_of_leg", "anterior_intermuscular_septum_leg"), MC("proximal", gap=10), [M + ":256"]),
 ] + [R("i", "Dorsal digital expansion of toe %d (middle and distal phalanges)" % n, B({2: "second", 3: "third", 4: "fourth", 5: "fifth"}[n] + "_finger_of_foot"), None, [M + ":256"],
        part="extensor_digitorum_longus.insertion_q323" if n == 2 else None, note="the muscle mesh ends at the ankle: the toe tendons are listed, not drawn") for n in (2, 3, 4, 5)]}
S["flexor_digitorum_longus"] = {"rows": [
  R("o", "Posterior surface of the tibia, medial part below the soleal line", B("tibia"), part="flexor_digitorum_longus.origin_q323", src=["gray_students4"], st="recalled-unverified"),
 ] + [R("i", "Base of the distal phalanx of toe %d" % n, B("distal_phalanx_of_" + {2: "second", 3: "third", 4: "fourth", 5: "fifth"}[n] + "_finger_of_foot"), None, ["gray_students4"], st="recalled-unverified",
        part="flexor_digitorum_longus.insertion_q323" if n == 2 else None, note="the muscle mesh ends at the ankle: the toe tendons are listed, not drawn") for n in (2, 3, 4, 5)]}
# ---------------- upper limb
S["pectoralis_major"] = {"note": "Mannan pp. 105-106: five origins; bilaminar tendon to the lateral lip of the intertubercular sulcus with three expansions (roof of the groove to the shoulder capsule, floor of the groove, deep fascia of the arm). Fung 2009 anterior / posterior laminae kept as detail.",
 "rows": [
  R("o", "Medial half of the clavicle, anterior surface (clavicular head)", B("clavicle"), BC(None, frm=["clavicular_head"], gap=10), [M + ":105"]),
  R("o", "Anterior surface of the manubrium and body of the sternum", B("sternum"), BC(None, frm=["sternocostal_head"], gap=12), [M + ":105"], part="pectoralis_major.origin_q323"),
  R("o", "Costal cartilages 2-6", B("costal_cartilage"), BC(None, frm=["sternocostal_head"], gap=12, excl="row:1"), [M + ":105"]),
  R("o", "Aponeurosis of the external oblique (abdominal part)", MS("aponeurosis", "external_oblique"), MC(None, frm=["abdominal_part"], gap=12), [M + ":105"],
    note="the aponeurosis is part of the external oblique mesh: point where the abdominal part meets it (rule-based)"),
  R("o", "Anterior intercostal membrane", {"k": "membrane"}, None, [M + ":105"], note="no mesh; listed, not drawn"),
  R("i", "Lateral lip of the intertubercular sulcus (bilaminar tendon)", B("humerus"), part="pectoralis_major.insertion_humerus_complex", src=[M + ":105", "fung2009"]),
  R("i", "Expansion roofing the intertubercular groove, blending with the shoulder joint capsule", {"k": "capsule"}, None, [M + ":106"], note="the shoulder capsule has no mesh on this page"),
  R("i", "Expansion lining the floor of the intertubercular groove", B("humerus"), None, [M + ":106"], note="not separable from the main insertion on this mesh"),
  R("i", "Expansion to the deep fascia of the arm", MS("fascia", "brachial_fascia"), MC("distal", gap=12), [M + ":106"]),
 ]}
S["latissimus_dorsi"] = {"note": "Mannan pp. 121-122. Willard 2012: the superficial lamina of the posterior layer of the thoracolumbar fascia is dominated by the latissimus dorsi aponeurosis. Tendon relation types with teres major (Kwon 2025) kept as detail.",
 "rows": [
  R("o", "Spines of the lower six thoracic vertebrae and their supraspinous ligament", MS("ligament", "supraspinous_ligament"), MC(None, gap=15), [M + ":121"]),
  R("o", "Posterior layer of the thoracolumbar fascia", MS("fascia", "posterior_layer_of_thoracolumbar_fascia"), MC(None, gap=15), [M + ":121", "willard2012"], part="latissimus_dorsi.origin_q323"),
  R("o", "Posterior part of the outer lip of the iliac crest", B("hip_bone"), BC(None, gap=15), [M + ":121"]),
  R("o", "Outer surfaces of the lower 3 or 4 ribs", B("tenth_rib", "eleventh_rib", "twelfth_rib"), BC(None, gap=12), [M + ":121"]),
  R("o", "Dorsal aspect of the inferior angle of the scapula", B("scapula"), BC(None, gap=10), [M + ":121"], var=True, note="Mannan lists it; not present in every body"),
  R("i", "Floor of the intertubercular sulcus (flat tendon)", B("humerus"), part="latissimus_dorsi.insertion_q323", src=[M + ":122"]),
  R("i", "Accessory tendinous slips (triceps tendon, brachial fascia, coracoid ...)", {"k": "fascia"}, None, ["kwon2025ld"], part="latissimus_dorsi.tendinous_slips_accessory", var=True),
 ]}
S["deltoid"] = {"rows": [
  R("o", "Lateral third of the clavicle, anterior border and upper surface", B("clavicle"), part="deltoid.origin_lateral_third_clavicle", src=[M + ":110"]),
  R("o", "Lateral margin and upper surface of the acromion", B("scapula"), part="deltoid.origin_acromion", src=[M + ":110"]),
  R("o", "Lower lip of the crest of the spine of the scapula", B("scapula"), part="deltoid.origin_scapular_spine", src=[M + ":110"]),
  R("i", "Deltoid tuberosity of the humerus (anterior, middle and posterior tendons together)", B("humerus"), part="deltoid.insertion_deltoid_tuberosity_complex", src=[M + ":110", "rispoli2009", "sakoma2011"]),
  R("i", "Fascial continuity with the lateral intermuscular septum (posterior part)", MS("fascia", "lateral_intermuscular_septum_of_arm"), MC("distal", gap=12), ["rispoli2009"], part="deltoid.insertion_lateral_intermuscular_septum_continuity"),
  R("i", "Fascial continuity with brachialis and the deep brachial fascia (anterior part)", MS("fascia", "brachial_fascia"), MC("distal", gap=12), ["rispoli2009"], part="deltoid.insertion_brachialis_deep_brachial_fascia_continuity"),
 ]}
S["biceps_brachii"] = {"note": "Mannan p. 130: long head from the supraglenoid tubercle, short head from the tip of the coracoid; insertion on the rough posterior part of the radial tuberosity and, through the bicipital aponeurosis, into the deep fascia over pronator teres. Caetano 2018 (60 limbs): the aponeurosis was formed by both heads in 55, by the short head alone in 3, absent in 2.",
 "rows": [
  R("o", "Long head: supraglenoid tubercle of the scapula (intracapsular)", B("scapula"), part="biceps_brachii.origin_q323", src=[M + ":130", "vangsness1994"]),
  R("o", "Short head: tip of the coracoid process (with coracobrachialis)", B("scapula"), BC("proximal", gap=12, excl="biceps_brachii.origin_q323"), [M + ":130"], part="biceps_brachii.origin_coracoid_apex_short_head"),
  R("i", "Radial tuberosity, rough posterior part (long-head tendon proximal, short-head distal)", B("radius"), part="biceps_brachii.insertion_radial_tuberosity_complex", src=[M + ":130", "athwal2007", "eames2007"]),
  R("i", "Bicipital aponeurosis to the deep (antebrachial) fascia over pronator teres", MS("aponeurosis", "antebrachial_fascia"), MC("distal", gap=12), [M + ":130", M + ":138", "caetano2018"], part="biceps_brachii.insertion_lacertus_fibrosus",
    note="the aponeurosis itself has no mesh: the point is where the biceps meets the antebrachial fascia mesh (rule-based)"),
 ]}
S["triceps_brachii"] = {"rows": [
  R("o", "Long head: infraglenoid tubercle of the scapula", B("scapula"), BC("proximal", frm=["long_head"], gap=12), [M + ":135"], part="triceps_brachii.origin_infraglenoid_tubercle"),
  R("o", "Lateral head: posterior humerus above the spiral groove and lateral border", B("humerus"), BC("proximal", frm=["lateral_head"], gap=10), [M + ":135"]),
  R("o", "Lateral head: lateral intermuscular septum", MS("fascia", "lateral_intermuscular_septum_of_arm"), MC(None, frm=["lateral_head"], gap=10), [M + ":135"]),
  R("o", "Medial head: posterior humerus below the spiral groove and medial border", B("humerus"), BC(None, frm=["medial_head"], gap=10), [M + ":135"]),
  R("o", "Medial head: back of the medial intermuscular septum", MS("fascia", "medial_intermuscular_septum_of_arm"), MC(None, frm=["medial_head"], gap=10), [M + ":135"]),
  R("i", "Olecranon, posterior part of the upper surface", B("ulna"), part="triceps_brachii.insertion_tendon_proper_olecranon", src=[M + ":135", "keener2010"]),
  R("i", "Tricipital aponeurosis over anconeus to the antebrachial fascia", MS("fascia", "antebrachial_fascia"), MC("distal", gap=12), [M + ":135", "keener2010"], part="triceps_brachii.insertion_lateral_expansion_anconeus_fascia"),
  R("i", "Medial triceps tendon", B("ulna"), None, ["keener2010"], part="triceps_brachii.insertion_medial_tendon", note="not separable on this mesh; listed, not drawn"),
 ]}
# ---------------- trunk
S["trapezius"] = {"rows": [
  R("o", "External occipital protuberance and medial third of the superior nuchal line", B("occipital"), part="trapezius.origin_q323", src=[M + ":92"]),
  R("o", "Ligamentum nuchae", {"k": "ligament"}, None, [M + ":92"], note="no mesh for the ligamentum nuchae"),
  R("o", "Spines of C7 and the thoracic vertebrae", B("vertebra_c7", "vertebra_t1", "vertebra_t2", "vertebra_t3", "vertebra_t4", "vertebra_t5", "vertebra_t6", "vertebra_t7", "vertebra_t8", "vertebra_t9", "vertebra_t10", "vertebra_t11", "vertebra_t12"), BC(None, gap=15), [M + ":92"]),
  R("o", "Supraspinous ligament", MS("ligament", "supraspinous_ligament"), MC(None, gap=15), [M + ":92"]),
  R("i", "Upper fibres: posterior border of the lateral third of the clavicle", B("clavicle"), BC(None, gap=10), [M + ":92", "sugiura2025"], part="trapezius.aponeurosis_clavicular_insertion"),
  R("i", "Middle fibres: medial margin of the acromion and upper lip of the spine of the scapula", B("scapula"), BC(None, gap=10), [M + ":92", "sugiura2025"], part="trapezius.aponeurosis_acromial_insertion"),
  R("i", "Lower fibres: tubercle at the medial end of the spine of the scapula", B("scapula"), None, [M + ":92"], note="one contact point on the scapula is drawn (row above); this tubercle is listed"),
 ]}
S["serratus_anterior"] = {"note": "Digitations from ribs 1-8 (often 9). One point per rib = where this body's serratus mesh lies on that rib (rule-based); the mesh is one piece, so the points mark contact, not the exact digitation footprint.",
 "rows": [R("o", "Digitation from rib %d" % n, B({1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth", 6: "sixth", 7: "seventh", 8: "eighth", 9: "ninth"}[n] + "_rib"), BC(None, gap=8),
            ["gray_students4"], st="recalled-unverified", var=(n == 9), part="serratus_anterior.origin_q323" if n == 1 else None) for n in range(1, 10)]
  + [R("i", "Costal surface of the medial border of the scapula (superior angle to inferior angle)", B("scapula"), part="serratus_anterior.insertion_q323", src=["gray_students4"], st="recalled-unverified")]}
S["rectus_abdominis"] = {"rows": [
  R("o", "Lateral head: lateral half of the upper border of the pubic crest", B("hip_bone"), part="rectus_abdominis.origin_q323", src=[M + ":310"]),
  R("o", "Medial head: anterior pubic ligament, interlacing with the opposite side", MS("ligament", "superior_pubic_ligament", "arcuate_pubic_ligament"), MC("distal", gap=15), [M + ":310"],
    note="no anterior pubic ligament mesh: nearest pubic ligament mesh used (rule-based)"),
  R("i", "Costal cartilage of rib 5", B("costal_cartilage_of_fifth_rib", "costal_cartilage"), BC("proximal", gap=12), [M + ":311"], part="rectus_abdominis.insertion_q323"),
  R("i", "Costal cartilage of rib 6", B("costal_cartilage_of_sixth_rib"), None, [M + ":311"], note="no separate cartilage mesh for this rib; listed"),
  R("i", "Costal cartilage of rib 7", B("costal_cartilage_of_seventh_rib"), None, [M + ":311"], note="no separate cartilage mesh for this rib; listed"),
  R("i", "Anterior surface and margin of the xiphoid process", B("xiphoid_process"), BC("proximal", gap=15), [M + ":311"]),
 ]}
S["external_oblique"] = {"note": "Mannan p. 329: eight slips from the lower eight ribs, interdigitating with serratus anterior and latissimus dorsi; lower fibres to the iliac crest; the aponeurosis to xiphoid, linea alba, ASIS, pubic tubercle and pecten. The inguinal ligament is the lower border of this aponeurosis (recalled, not in the read page).",
 "rows": [R("o", "Slip from rib %d" % n, B({5: "fifth", 6: "sixth", 7: "seventh", 8: "eighth", 9: "ninth", 10: "tenth", 11: "eleventh", 12: "twelfth"}[n] + "_rib"), BC(None, gap=8), [M + ":329"],
            part="external_oblique.origin_q323" if n == 5 else None) for n in range(5, 13)]
  + [R("i", "Anterior two-thirds of the outer lip of the iliac crest (lower fibres)", B("hip_bone"), BC("distal", gap=12), [M + ":329"], part="external_oblique.insertion_q323"),
     R("i", "Linea alba (aponeurosis)", MS("aponeurosis", "linea_alba"), MC(None, gap=15), [M + ":329"]),
     R("i", "Inguinal ligament (lower border of the aponeurosis, ASIS to pubic tubercle)", MS("ligament", "inguinal_ligament"), MC("distal", gap=15), ["gray_students4"], st="recalled-unverified"),
     R("i", "Pubic tubercle and pecten pubis (aponeurosis)", B("hip_bone"), None, [M + ":329"], note="not separable from the iliac-crest contact on this mesh; listed"),
     R("i", "Xiphoid process (aponeurosis)", B("xiphoid_process"), None, [M + ":329"]),
  ]}
# ---------------- calf and vasti (Mannan pp. 214-215, 263)
S["gastrocnemius"] = {"note": "Mannan p. 263. One mesh carries both heads: each head's point is the femoral contact of the medial or lateral half of the mesh's upper part (rule-based).",
 "rows": [
  R("o", "Medial head: popliteal surface of the femur above the medial condyle, behind the adductor tubercle", B("femur"), BC("proximal", gap=12, half="medial"), [M + ":263"], part="gastrocnemius.origin_q323"),
  R("o", "Medial head: capsular ligament of the knee", {"k": "capsule"}, None, [M + ":263"], note="the knee capsule has no mesh on this page"),
  R("o", "Lateral head: lateral surface of the lateral condyle and lower lateral supracondylar line", B("femur"), BC("proximal", gap=12, half="lateral"), [M + ":263"]),
  R("o", "Lateral head: capsular ligament of the knee", {"k": "capsule"}, None, [M + ":263"], note="the knee capsule has no mesh on this page"),
  R("i", "Aponeurosis uniting with the soleus tendon to form the calcaneal tendon", MS("tendon", "calcaneal_tendon"), MC("distal", gap=20), [M + ":263"]),
  R("i", "Calcaneus, middle of the posterior surface (through the calcaneal tendon)", B("calcaneus"), None, [M + ":263"], part="gastrocnemius.insertion_q323",
    note="reached through the calcaneal tendon (its own record: Achilles tendon); the muscle mesh ends at mid-calf"),
 ]}
S["soleus"] = {"rows": [
  R("o", "Back of the head and upper quarter of the posterior shaft of the fibula", B("fibula"), BC("proximal", gap=12), [M + ":263"]),
  R("o", "Soleal line and middle third of the medial border of the tibia", B("tibia"), part="soleus.origin_q323", src=[M + ":263"]),
  R("o", "Deep transverse fascia of the leg", MS("fascia", "transverse_intermuscular_septum_of_leg", "posterior_intermuscular_septum_leg"), MC(None, gap=10), [M + ":263"]),
  R("i", "Calcaneal tendon (with the gastrocnemius aponeurosis)", MS("tendon", "calcaneal_tendon"), MC("distal", gap=20), [M + ":263"]),
  R("i", "Calcaneus, middle of the posterior surface (through the calcaneal tendon)", B("calcaneus"), None, [M + ":263"], part="soleus.insertion_q323",
    note="reached through the calcaneal tendon (its own record: Achilles tendon)"),
 ]}
S["vastus_lateralis"] = {"rows": [
  R("o", "Intertrochanteric line (upper part), greater trochanter, gluteal tuberosity, lateral lip of the linea aspera", B("femur"), part="vastus_lateralis.origin_q323", src=[M + ":214"]),
  R("o", "Tendon of gluteus maximus", MS("tendon", "gluteus_maximus"), MC("proximal", gap=12), [M + ":214"], note="the tendon is part of the gluteus maximus mesh: point where the two meshes meet (rule-based)"),
  R("o", "Lateral intermuscular septum", MS("fascia", "lateral_femoral_intermuscular_septum", "lateral_intermuscular_septum"), MC(None, gap=10), [M + ":214"]),
  R("i", "Lateral border of the patella, blending with the quadriceps tendon", B("patella"), part="vastus_lateralis.insertion_q323", src=[M + ":214"]),
 ]}
S["vastus_medialis"] = {"rows": [
  R("o", "Lower intertrochanteric line, spiral line, medial lip of the linea aspera, upper medial supracondylar line", B("femur"), part="vastus_medialis.origin_q323", src=[M + ":215"]),
  R("o", "Tendons of adductor longus and adductor magnus", MS("tendon", "adductor_magnus", "adductor_longus"), MC(None, gap=10), [M + ":215"], note="the tendons are part of the adductor meshes: point where the meshes meet (rule-based)"),
  R("o", "Medial intermuscular septum", MS("fascia", "medial_femoral_intermuscular_septum", "medial_intermuscular_septum"), MC(None, gap=10), [M + ":215"]),
  R("i", "Medial border of the patella, blending with the quadriceps tendon", B("patella"), part="vastus_medialis.insertion_q323", src=[M + ":215"]),
 ]}

# ======================================================================================================================
# Q540: forearm and hand.  Mannan's printed pages 140-187 read in this round; the papers' PubMed abstracts opened in this round.
# ======================================================================================================================
def J(t, doi, pmid, extra=""):
    return {"t": t, "doi": doi, "pmid": pmid, "k": "journal", "v": "abstract only, opened on PubMed in Q540" + extra}
SRC.update({
 "caetano2017pt": J("Caetano EB et al. 2017, Rev Bras Ortop 52(2):169-175 (pronator teres, 100 limbs)", "10.1016/j.rboe.2017.02.003", "28409134"),
 "olewnik2018pt": J("Olewnik L et al. 2018, Anat Sci Int 93(2):299-306 (pronator teres, 50 limbs)", "10.1007/s12565-017-0413-y", "28849397"),
 "nebot1991": J("Nebot-Cegarra J et al. 1991-1992, Arch Anat Histol Embryol 74:35-45 (pronator teres, 60 limbs)", None, "1366347"),
 "bishop1994": J("Bishop AT et al. 1994, J Bone Joint Surg Am 76(7):1009-1014 (flexor carpi radialis tendon)", "10.2106/00004623-199407000-00008", "8027107"),
 "zhou2023fcr": J("Zhou M et al. 2023, Anat Sci Int 98(1):99-106 (flexor carpi radialis insertions, 68 cadavers)", "10.1007/s12565-022-00675-6", "35798911"),
 "yamamoto2021": J("Yamamoto R et al. 2021, Anat Sci Int 96(3):422-426 (flexor carpi ulnaris at the wrist, 113 forearms)", "10.1007/s12565-021-00607-w", "33548049"),
 "adamczyk2008": J("Adamczyk C et al. 2008, J Anat 212(5):645-653 (entheses of the pisiform)", "10.1111/j.1469-7580.2008.00887.x", "18399959"),
 "caughell1988": J("Caughell KA et al. 1988, J Hand Surg Am 13(4):485-493 (palmar aponeurosis and palmaris longus, 33 fetal hands)", "10.1016/s0363-5023(88)80083-2", "3418050"),
 "henkel2001": J("Henkel-Kopleck A, Schmidt HM 2001, Handchir Mikrochir Plast Chir 33(5):294-298", "10.1055/s-2001-17769", "11600943"),
 "nimura2024": J("Nimura A et al. 2024, JSES Int 8(3):654-660 (elbow capsule and aponeuroses, review)", "10.1016/j.jseint.2024.01.006", "38707559"),
 "torun2022": J("Torun BI, Balaban M 2022, Surg Radiol Anat 44(9):1297-1303 (Gantzer's muscle, 473 limbs)", "10.1007/s00276-022-03006-6", "35974186"),
 "alqattan1996": J("al-Qattan MM 1996, J Hand Surg Br 21(2):269-270 (Gantzer's muscle, 25 limbs)", "10.1016/s0266-7681(96)80114-8", "8732417"),
 "sakamoto2015pq": J("Sakamoto K et al. 2015, Anat Sci Int 90(2):82-88 (pronator quadratus, 46 forearms)", "10.1007/s12565-014-0234-1", "24728963"),
 "zoner2010": J("Zoner CS et al. 2010, AJR Am J Roentgenol 195(3):629-636 (lateral epicondyle footprints)", "10.2214/AJR.09.3173", "20729438"),
 "kacena2025": J("Kacena-Merrell C et al. 2026, J Hand Surg Am 51(4):426.e1-426.e7 (online 2025)", "10.1016/j.jhsa.2025.05.016", "40622317"),
 "fukai2022": J("Fukai A et al. 2022, J Bone Joint Surg Am 104(15):1370-1379 (lateral elbow capsule and aponeuroses, 24 elbows)", "10.2106/JBJS.21.01406", "35594488"),
 "hackl2016": J("Hackl M et al. 2016, Arch Orthop Trauma Surg 136(7):1031-1037 (lateral collateral ligament complex, 81 limbs)", "10.1007/s00402-016-2479-8", "27245451"),
 "bozkurt2005": J("Bozkurt M et al. 2005, Am J Sports Med 33(1):114-118 (annular ligament, 30 cadavers)", "10.1177/0363546504266070", "15611007"),
 "barnes2018": J("Barnes JW et al. 2018, J Shoulder Elbow Surg 27(1):e16-e19 (annular ligament, 19 elbows)", "10.1016/j.jse.2017.07.031", "28993111"),
 "noda2009": J("Noda K et al. 2009, J Hand Surg Am 34(3):415-422 (interosseous membrane, 30 forearms)", "10.1016/j.jhsa.2008.10.025", "19211201"),
 "salman1985": J("Salman SS, Ullah M 1985, Acta Anat (Basel) 122(3):185-186 (extensor retinaculum, 52 limbs)", "10.1159/000145999", "4013652"),
 "hirai2001": J("Hirai Y et al. 2001, J Hand Surg Am 26(6):1009-1015 (extensor tendons, 548 limbs)", "10.1016/s0363-5023(01)70045-7", "11721244"),
 "abdelhamid2013": J("Abdel-Hamid GA et al. 2013, Folia Morphol (Warsz) 72(3):249-257 (hand extensors, 95 limbs)", "10.5603/fm.2013.0040", "24068687"),
 "deshmukh2023": J("Deshmukh V et al. 2023, Bioinformation 19(11):1111-1115 (abductor pollicis longus, 48 forearms)", "10.6026/973206300191111", "38046520"),
 "lamas2026": J("Lamas C et al. 2026, Osteoarthritis Cartilage 34(8):1221-1230 (abductor pollicis longus slips, 20 hands)", "10.1016/j.joca.2026.04.007", "42000117"),
 "sugiura2017": J("Sugiura S et al. 2017, Surg Radiol Anat 39(11):1223-1226 (extensor pollicis brevis, 45 hands)", "10.1007/s00276-017-1867-2", "28484860"),
 "ravi2019": J("Ravi PK et al. 2019, J Clin Orthop Trauma 10(2):278-281 (extensor pollicis brevis, 77 limbs)", "10.1016/j.jcot.2018.02.008", "30828193"),
 "loss2020": J("Loss J, Li ZM 2020, Clin Anat 33(8):1176-1180 (thenar origins on the flexor retinaculum, 10 hands)", "10.1002/ca.23558", "31894884"),
 "dunlap2017": J("Dunlap SS et al. 2017, PLoS One 12(11):e0187402 (deep head of flexor pollicis brevis, 80 hands)", "10.1371/journal.pone.0187402", "29121048"),
 "stamenkovic2014": J("Stamenkovic A et al. 2014, Muscle Nerve 49(3):405-412 (adductor pollicis heads, 10 hands)", "10.1002/mus.23933", "23836250"),
 "claassen2013": J("Claassen H et al. 2013, Surg Radiol Anat 35(10):893-899 (hypothenar variations, review)", "10.1007/s00276-013-1113-5", "23558800"),
 "eladou2002": J("Eladoumikdachi F et al. 2002, Plast Reconstr Surg 110(5):1211-1224 (interossei, 14 cadavers)", "10.1097/01.PRS.0000024442.72140.56", "12360058"),
 "eladou2002l": J("Eladoumikdachi F et al. 2002, Plast Reconstr Surg 110(5):1225-1231 (lumbricals, 56 muscles)", "10.1097/00006534-200210000-00002", "12360059"),
 "igiri2011": J("Igiri AO et al. 2011, Clin Anat 24(4):423-428 (lumbricals, 64 limbs)", "10.1002/ca.21092", "21322059"),
 "parminder2013": J("Parminder K 2013, J Clin Diagn Res 7(8):1558-1560 (lumbricals, 50 hands)", "10.7860/JCDR/2013/6323.3214", "24086838"),
})
ORD = {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth"}
DIG = {1: "thumb", 2: "index", 3: "middle finger", 4: "ring finger", 5: "little finger"}
def BG(name, grp, tn): return {"k": "bone", "bone": [name], "grp": grp, "tn": tn}
def META(n): return BG(ORD[n] + "_metacarpal_bone", "metacarpal_1" if n == 1 else "metacarpals", ORD[n].capitalize() + " metacarpal")
def PHAL(p, n): return BG(f"{p}_phalanx_of_{ORD[n]}_finger_of_hand", "phalanges_hand", f"{p.capitalize()} phalanx, {DIG[n]}")
def CARP(n): return BG(n + "_bone", "carpals", n.capitalize())
def opt(d, **k): return {**d, **k}
def FT(zf=0.2): return opt(MC("proximal", gap=5), zf=zf)          # a fascial origin: the upper fifth of the muscle against the fascia mesh
def BASE(frm=None, gap=5): return opt(BC("distal", frm=frm, gap=gap), tz="proximal")   # the base of a metacarpal / phalanx
def CP(d, by, n, of): return opt(d, comp={"by": by, "n": n, "of": of})
ABF = MS("fascia", "antebrachial_fascia")
IOM = MS("membrane", "interosseous_membrane_forearm", "interosseous_membrane_of_forearm")
FR = MS("retinaculum", "flexor_retinaculum", "flexor_retinaculum_of_wrist")
ER = MS("retinaculum", "extensor_retinaculum", "extensor_retinaculum_of_wrist")
PA = MS("aponeurosis", "palmar_aponeurosis")
RCL = MS("ligament", "radial_collateral_ligament")
UCL = MS("ligament", "ulnar_collateral_ligament")
EXP = MS("aponeurosis", "extensor_digitorum")
SEPT = "the forearm septa have no mesh on this page: listed, not drawn"
EXPN = "the dorsal digital expansion has no mesh of its own: the point sits on the extensor digitorum tendon that forms it (rule-based)"
def m(*pp): return [f"{M}:{p}" for p in pp]
def q323(k, r): return f"{k}.{'origin' if r == 'o' else 'insertion'}_q323"
def sept(src, txt="Intermuscular septa between it and the neighbouring muscles"): return R("o", txt, {"k": "fascia"}, None, src, note=SEPT)

# ---------------- forearm, front
S["pronator_teres"] = {"note": "Mannan p. 140: humeral (superficial) head with four origins, ulnar (deep) head from the coronoid process. The ulnar head is not constant: present in 86 of 100 limbs (Caetano 2017), 43 of 50 (Olewnik 2018), 47 of 60 (Nebot-Cegarra 1991).",
 "rows": [
  R("o", "Humeral head: upper front of the medial epicondyle (and the common flexor tendon)", B("humerus"), src=m(140) + ["olewnik2018pt"], part=q323("pronator_teres", "o")),
  R("o", "Humeral head: antebrachial fascia", ABF, FT(), m(140)),
  sept(m(140), "Humeral head: intermuscular septum between it and the neighbouring muscles"),
  R("o", "Humeral head: medial intermuscular septum", MS("fascia", "medial_intermuscular_septum_of_arm"), MC("proximal", gap=6), ["olewnik2018pt"], note="in 72 % of 50 limbs, with the medial epicondyle; read as the septum of the arm, which ends on that epicondyle"),
  R("o", "Ulnar head: medial margin of the coronoid process, below flexor digitorum superficialis", B("ulna"), BC("proximal", gap=6), m(140) + ["caetano2017pt", "olewnik2018pt", "nebot1991"], note="absent in 14 % to 22 % of limbs in the three series cited"),
  R("i", "Rough impression on the middle of the lateral surface of the radius", B("radius"), src=m(140), part=q323("pronator_teres", "i")),
 ]}
S["flexor_carpi_radialis"] = {"note": "Mannan p. 143: base of the 2nd and partly the 3rd metacarpal. Bishop 1994 (25 wrists): in most a small slip to the trapezial crest; of the rest 80 % to the 2nd and 20 % to the 3rd metacarpal base. Zhou 2023 also found insertions on the scaphoid.",
 "rows": [
  R("o", "Medial epicondyle, by the common flexor tendon", B("humerus"), src=m(143), part=q323("flexor_carpi_radialis", "o")),
  R("o", "Antebrachial fascia", ABF, FT(), m(143)),
  sept(m(143)),
  R("i", "Base of the 2nd metacarpal, palmar surface (main part)", META(2), BASE(), m(143) + ["bishop1994", "zhou2023fcr"], part=q323("flexor_carpi_radialis", "i")),
  R("i", "Base of the 3rd metacarpal, palmar surface (smaller part)", META(3), BASE(), m(143) + ["bishop1994", "zhou2023fcr"]),
  R("i", "Crest (tuberosity) of the trapezium, small slip", CARP("trapezium"), BC("distal", gap=5), ["bishop1994", "zhou2023fcr"]),
 ]}
S["palmaris_longus"] = {"note": "Mannan p. 143: absent in 10 percent of subjects; into the apex of the palmar aponeurosis and also the flexor retinaculum. CONTESTED: Caughell 1988 (33 fetal hands) regards the tendon and the aponeurosis as separate structures, associated only by proximity.",
 "rows": [
  R("o", "Medial epicondyle, by the common flexor tendon", B("humerus"), src=m(143), part=q323("palmaris_longus", "o")),
  R("o", "Antebrachial fascia", ABF, FT(), m(143)),
  sept(m(143)),
  R("i", "Apex of the palmar aponeurosis", PA, opt(MC("distal", gap=8), tr=[0.85, 1.0]), m(143, 163) + ["henkel2001", "caughell1988"], st="contested", part=q323("palmaris_longus", "i"),
    note="Mannan and Henkel-Kopleck 2001: attached to the aponeurosis; Caughell 1988: two separate structures in contact"),
  R("i", "Flexor retinaculum, palmar surface", FR, MC("distal", gap=8), m(143, 176)),
 ]}
S["flexor_carpi_ulnaris"] = {"note": "Mannan pp. 143-144: two heads; mainly into the pisiform, from where the tendon continues as the pisohamate and pisometacarpal ligaments; partly into the flexor retinaculum. Those two ligaments have no mesh on this page.",
 "rows": [
  R("o", "Humeral head: medial epicondyle, by the common flexor tendon", B("humerus"), src=m(143), part=q323("flexor_carpi_ulnaris", "o")),
  R("o", "Ulnar head: medial margin of the olecranon", B("ulna"), opt(BC("proximal", gap=6), zf=0.15), m(144)),
  R("o", "Ulnar head: upper two-thirds of the posterior border of the ulna, by a common aponeurosis", B("ulna"), opt(BC(gap=6), tr=[0.33, 0.85]), m(144),
    note="point = contact of the muscle with the ulna between 33 % and 85 % of the bone's length (the shaft part of the upper two-thirds)"),
  sept(m(144), "Ulnar head: intermuscular septum"),
  R("i", "Pisiform", CARP("pisiform"), BC("distal", gap=5), m(144) + ["adamczyk2008", "yamamoto2021"], part=q323("flexor_carpi_ulnaris", "i")),
  R("i", "Hook of the hamate, through the pisohamate ligament", CARP("hamate"), BC("distal", gap=5), m(144) + ["adamczyk2008"], note="reached through a ligament, not by the tendon itself"),
  R("i", "Base of the 5th metacarpal, through the pisometacarpal ligament", META(5), BASE(), m(144) + ["adamczyk2008"], note="reached through a ligament, not by the tendon itself"),
  R("i", "Flexor retinaculum (aponeurotic expansion)", FR, MC("distal", gap=5), m(144) + ["yamamoto2021"]),
 ]}
HU, RH = ["humero_ulnar_head"], ["=flexor_digitorum_superficialis"]
S["flexor_digitorum_superficialis"] = {"note": "Two meshes on this page: the humero-ulnar head with the four tendons, and the radial head. Mannan p. 144. Nimura 2024: the septum between flexor digitorum superficialis and pronator teres is part of the tendinous complex at the anterior bundle of the ulnar collateral ligament.",
 "rows": [
  R("o", "Humero-ulnar head: medial epicondyle, by the common flexor tendon", B("humerus"), BC("proximal", HU, gap=6), m(144), part=q323("flexor_digitorum_superficialis", "o")),
  R("o", "Humero-ulnar head: anterior part of the ulnar collateral ligament of the elbow", UCL, MC("proximal", HU, gap=6), m(144) + ["nimura2024"]),
  R("o", "Humero-ulnar head: medial margin of the coronoid process, above pronator teres", B("ulna"), BC("proximal", HU, gap=6), m(144)),
  sept(m(144), "Humero-ulnar head: intermuscular septum"),
  R("o", "Radial head: anterior oblique line of the radius", B("radius"), BC("proximal", RH, gap=6), m(144)),
 ] + [R("i", f"Middle phalanx of the {DIG[n]}, both sides of the shaft", PHAL("middle", n), BC("distal", HU, gap=3), m(144), part=q323("flexor_digitorum_superficialis", "i") if n == 2 else None) for n in (2, 3, 4, 5)]}
S["flexor_digitorum_profundus"] = {"note": "Mannan p. 146.",
 "rows": [
  R("o", "Upper three-fourths of the anterior and medial surfaces of the ulnar shaft", B("ulna"), src=m(146), part=q323("flexor_digitorum_profundus", "o")),
  R("o", "Medial surface of the olecranon (lower part) and of the coronoid process", B("ulna"), opt(BC("proximal", gap=6, excl=q323("flexor_digitorum_profundus", "o")), zf=0.08), m(146)),
  R("o", "Posterior border of the ulna, upper three-fourths, by a common aponeurosis", {"k": "aponeurosis"}, None, m(146), note="the common aponeurosis has no mesh on this page: listed, not drawn"),
  R("o", "Interosseous membrane: medial half of the anterior surface, upper three-fourths", IOM, MC(gap=5), m(146)),
 ] + [R("i", f"Base of the distal phalanx of the {DIG[n]}, palmar surface", PHAL("distal", n), BASE(gap=3), m(146), part=q323("flexor_digitorum_profundus", "i") if n == 2 else None) for n in (2, 3, 4, 5)]}
S["flexor_pollicis_longus"] = {"note": "Mannan p. 145. The accessory head (Gantzer's muscle) is CONTESTED: coronoid process in all of 96 limbs (Torun 2022, of 473 examined), medial epicondyle in 85 % and both in the rest of 13 limbs (al-Qattan 1996, of 25); Mannan lists the coronoid as a regular origin and the epicondyle as rare.",
 "rows": [
  R("o", "Upper three-fourths of the anterior surface of the radius", B("radius"), src=m(145), part=q323("flexor_pollicis_longus", "o")),
  R("o", "Interosseous membrane", IOM, MC(gap=5), m(145)),
  R("o", "Medial margin of the coronoid process, below pronator teres (accessory head)", B("ulna"), None, m(145) + ["torun2022", "alqattan1996"], st="contested", var=True, note="the mesh has no accessory head: listed, not drawn"),
  R("o", "Medial epicondyle of the humerus (accessory head)", B("humerus"), None, m(145) + ["alqattan1996", "torun2022"], st="contested", var=True, note="the mesh has no accessory head: listed, not drawn"),
  R("i", "Base of the distal phalanx of the thumb, palmar surface", PHAL("distal", 1), BASE(gap=3), m(145), part=q323("flexor_pollicis_longus", "i")),
 ]}
S["pronator_quadratus"] = {"note": "Mannan p. 146; superficial and deep heads (Sakamoto 2015, 46 forearms). The mesh is one piece.",
 "rows": [
  R("o", "Oblique ridge and anterior surface of the lower fourth of the ulna", B("ulna"), src=m(146), part=q323("pronator_quadratus", "o")),
  R("o", "Aponeurosis covering the medial third of the muscle", {"k": "aponeurosis"}, None, m(146), note="no mesh of this aponeurosis: listed, not drawn"),
  R("o", "Base of the ulnar styloid process (most distal fascicle)", B("ulna"), None, ["sakamoto2015pq"], note="not separable on this mesh: listed, not drawn"),
  R("i", "Superficial fibres: lower fourth of the anterior surface and anterior border of the radius", B("radius"), src=m(146), part=q323("pronator_quadratus", "i")),
  R("i", "Deep fibres: triangular area above the ulnar notch of the radius", B("radius"), None, m(146), note="not separable on this mesh: listed, not drawn"),
 ]}
S["brachioradialis"] = {"note": "Mannan p. 140 words the bony origin as the upper two-thirds of the lateral boundary of the cubital fossa; the supracondylar ridge itself is the page's earlier textbook row, not checked against a page here.",
 "rows": [
  R("o", "Lateral supracondylar ridge of the humerus, upper two-thirds", B("humerus"), src=["gray_students4"], st="recalled-unverified", part=q323("brachioradialis", "o")),
  R("o", "Lateral intermuscular septum of the arm, front", MS("fascia", "lateral_intermuscular_septum_of_arm"), MC("proximal", gap=6), m(140)),
  R("i", "Lateral side of the lower end of the radius, at the base of the styloid process", B("radius"), src=m(140), part=q323("brachioradialis", "i")),
 ]}
# ---------------- forearm, back
S["extensor_carpi_radialis_longus"] = {"note": "Mannan p. 154.",
 "rows": [
  R("o", "Lateral supracondylar ridge of the humerus, lower third", B("humerus"), src=m(154), part=q323("extensor_carpi_radialis_longus", "o")),
  R("o", "Lateral intermuscular septum of the arm", MS("fascia", "lateral_intermuscular_septum_of_arm"), MC("proximal", gap=6), m(154)),
  R("o", "Lateral epicondyle, in common with the other extensors", B("humerus"), None, m(154), note="the muscle meets the humerus in one patch on this page, drawn at the ridge: listed, not drawn"),
  R("i", "Base of the 2nd metacarpal, dorsal surface", META(2), BASE(), m(154, 184), part=q323("extensor_carpi_radialis_longus", "i")),
 ]}
S["extensor_carpi_radialis_brevis"] = {"note": "Mannan p. 154. Zoner 2010: common origin with extensor digitorum and extensor digiti minimi on the superior part of the lateral epicondyle. Kacena-Merrell 2025: footprint 8.3 x 7.6 mm, 0 mm from the joint capsule.",
 "rows": [
  R("o", "Lateral epicondyle, by the common extensor tendon", B("humerus"), src=m(154) + ["zoner2010", "kacena2025"], part=q323("extensor_carpi_radialis_brevis", "o")),
  R("o", "Radial collateral ligament of the elbow", RCL, MC("proximal", gap=6), m(154)),
  R("o", "Antebrachial fascia", ABF, FT(), m(154)),
  sept(m(154)),
  R("i", "Base of the 3rd metacarpal, dorsal surface (main part)", META(3), BASE(), m(154, 184), part=q323("extensor_carpi_radialis_brevis", "i")),
  R("i", "Base of the 2nd metacarpal, dorsal surface (smaller part)", META(2), BASE(), m(154, 184)),
 ]}
S["extensor_digitorum"] = {"note": "Mannan pp. 154 and 184: each tendon forms the dorsal digital expansion on the proximal phalanx; near the proximal interphalangeal joint it splits into an intermediate slip (middle phalanx base) and two collateral slips that reunite on the distal phalanx base. Abdel-Hamid 2013 (95 limbs): in most, no independent slip to the little finger.",
 "rows": [
  R("o", "Lateral epicondyle, by the common extensor tendon", B("humerus"), BC("proximal", gap=6), m(154) + ["zoner2010", "kacena2025"], part=q323("extensor_digitorum", "o")),
  R("o", "Antebrachial fascia", ABF, FT(), m(154)),
  sept(m(154)),
 ] + [R("i", f"Central slip: base of the middle phalanx, {DIG[n]}", PHAL("middle", n), BASE(gap=3), m(184), part=q323("extensor_digitorum", "i") if n == 2 else None) for n in (2, 3, 4, 5)]
   + [R("i", f"Lateral bands (terminal tendon): base of the distal phalanx, {DIG[n]}", PHAL("distal", n), BASE(gap=3), m(184)) for n in (2, 3, 4, 5)]}
S["extensor_digiti_minimi"] = {"note": "Mannan p. 155. Hirai 2001 (548 limbs): the tendon most often has two slips.",
 "rows": [
  R("o", "Lateral epicondyle, by the common extensor tendon", B("humerus"), src=m(155) + ["zoner2010"], part=q323("extensor_digiti_minimi", "o")),
  sept(m(155)),
  R("i", "Dorsal digital expansion of the little finger, on the proximal phalanx", PHAL("proximal", 5), BC("distal", gap=3), m(155, 184) + ["hirai2001"], part=q323("extensor_digiti_minimi", "i"), note="the expansion has no mesh of its own: the point is on the phalanx under it"),
  R("i", "Joins the extensor digitorum tendon to the little finger", MS("tendon", "extensor_digitorum"), opt(MC("distal", gap=3), zf=0.15), m(155)),
 ]}
S["extensor_carpi_ulnaris"] = {"note": "Mannan p. 155. Zoner 2010: posteroinferior part of the lateral epicondyle.",
 "rows": [
  R("o", "Humeral head: lateral epicondyle, by the common extensor tendon", B("humerus"), src=m(155) + ["zoner2010"], part=q323("extensor_carpi_ulnaris", "o")),
  R("o", "Ulnar head: posterior border of the ulna, by an aponeurosis shared with flexor carpi ulnaris and flexor digitorum profundus", B("ulna"), BC("proximal", gap=6), m(155)),
  R("o", "Antebrachial fascia", ABF, FT(), m(155)),
  R("i", "Tubercle on the medial side of the base of the 5th metacarpal", META(5), BASE(), m(155, 184), part=q323("extensor_carpi_ulnaris", "i")),
 ]}
S["anconeus"] = {"note": "Mannan p. 155. Hackl 2016 (81 limbs): its fibres coalesce with the lateral collateral ligament complex.",
 "rows": [
  R("o", "Lateral epicondyle, posterior surface", B("humerus"), src=m(155), part=q323("anconeus", "o")),
  R("o", "Lateral collateral ligament complex (fibres coalesce)", RCL, MC("proximal", gap=5), ["hackl2016"]),
  R("i", "Lateral surface of the olecranon", B("ulna"), opt(BC("proximal", gap=5), zf=0.3), m(155)),
  R("i", "Upper fourth of the posterior surface of the ulnar shaft", B("ulna"), src=m(155), part=q323("anconeus", "i")),
 ]}
S["supinator"] = {"note": "Mannan pp. 155-157: superficial and deep parts, five origins. Bozkurt 2005: its fibres are intimately fused with the annular ligament; Hackl 2016: they coalesce with the lateral collateral ligament complex; Fukai 2022: its aponeurosis and the capsule form one thick membrane.",
 "rows": [
  R("o", "Supinator crest of the ulna and the depression in front of it", B("ulna"), BC("proximal", gap=5), m(157)),
  R("o", "Annular ligament of the radius", MS("ligament", "annular_ligament"), MC("proximal", gap=5), m(157) + ["bozkurt2005"]),
  R("o", "Radial collateral ligament of the elbow", RCL, MC("proximal", gap=5), m(157) + ["hackl2016", "fukai2022"]),
  R("o", "Lateral epicondyle of the humerus", B("humerus"), src=m(157) + ["fukai2022"], part=q323("supinator", "o")),
  R("o", "Tendinous covering of the muscle", {"k": "aponeurosis"}, None, m(157), note="no mesh of its own: listed, not drawn"),
  R("i", "Front, lateral side and back of the upper third of the radius, down to pronator teres", B("radius"), src=m(157), part=q323("supinator", "i")),
 ]}
S["abductor_pollicis_longus"] = {"note": "Mannan p. 157. The tendon is often multiple: accessory slips in 18 of 20 hands (Lamas 2026); in 45 of 48 forearms it reached the 1st metacarpal, in 3 the trapezium (Deshmukh 2023).",
 "rows": [
  R("o", "Upper part of the posterior surface of the radius", B("radius"), opt(BC(gap=6), tr=[0.55, 0.85]), m(157), part=q323("abductor_pollicis_longus", "o")),
  R("o", "Posterior surface of the ulna, uppermost part of the lateral area", B("ulna"), BC("proximal", gap=5), m(157)),
  R("o", "Interosseous membrane, posterior surface", IOM, MC("proximal", gap=5), m(157)),
  R("i", "Base of the 1st metacarpal, radial side", META(1), BASE(gap=5), m(157, 183) + ["deshmukh2023"], part=q323("abductor_pollicis_longus", "i")),
  R("i", "Trapezium (accessory slip)", CARP("trapezium"), None, ["deshmukh2023"], var=True, part="abductor_pollicis_longus.tendon_slips", note="variant (3 of 48 forearms); the mesh has one tendon: listed, not drawn"),
 ]}
S["extensor_pollicis_brevis"] = {"note": "Mannan pp. 157 and 183. Sugiura 2017: in 23 of 45 hands the tendon extended beyond the metacarpophalangeal joint; Ravi 2019 (77 limbs) and Abdel-Hamid 2013 also report distal phalanx insertions.",
 "rows": [
  R("o", "Lower part of the posterior surface of the radius", B("radius"), src=m(157) + ["ravi2019"], part=q323("extensor_pollicis_brevis", "o")),
  R("o", "Interosseous membrane, posterior surface", IOM, MC("proximal", gap=5), m(157) + ["ravi2019"]),
  R("i", "Base of the proximal phalanx of the thumb, dorsal surface", PHAL("proximal", 1), BASE(gap=5), m(183) + ["sugiura2017", "ravi2019"], st="contested", part=q323("extensor_pollicis_brevis", "i"),
    note="Mannan and Sugiura 2017: the base; Ravi 2019: the distal part of the dorsal surface in 44 of 77 limbs"),
  R("i", "Distal phalanx of the thumb (extended tendon)", PHAL("distal", 1), None, ["sugiura2017", "ravi2019", "abdelhamid2013"], var=True, note="variant; not on this mesh: listed, not drawn"),
 ]}
S["extensor_pollicis_longus"] = {"note": "Mannan pp. 157-158.",
 "rows": [
  R("o", "Middle third of the posterior surface of the ulna, lateral area", B("ulna"), src=m(157), part=q323("extensor_pollicis_longus", "o")),
  R("o", "Interosseous membrane, posterior surface", IOM, MC("proximal", gap=5), m(157)),
  R("i", "Base of the distal phalanx of the thumb, dorsal surface", PHAL("distal", 1), BASE(gap=3), m(158, 184), part=q323("extensor_pollicis_longus", "i")),
 ]}
S["extensor_indicis"] = {"note": "Mannan p. 158.",
 "rows": [
  R("o", "Lower third of the posterior surface of the ulna, below extensor pollicis longus", B("ulna"), src=m(158), part=q323("extensor_indicis", "o")),
  R("o", "Interosseous membrane, posterior surface", IOM, MC("proximal", gap=5), m(158)),
  R("i", "Dorsal digital expansion of the index, with the extensor digitorum tendon", MS("aponeurosis", "extensor_digitorum"), opt(MC("distal", gap=3), zf=0.2), m(158, 184), part=q323("extensor_indicis", "i"), note=EXPN),
 ]}
# ---------------- thenar
S["abductor_pollicis_brevis"] = {"note": "Mannan p. 173. Loss 2020 (10 hands): origin on the proximal-radial quadrant of the transverse carpal ligament, 18 % of its area.",
 "rows": [
  R("o", "Flexor retinaculum, proximal-radial part", FR, MC(gap=5), m(173) + ["loss2020"], part="abductor_pollicis_brevis.origin_flexor_retinaculum"),
  R("o", "Tubercle of the scaphoid", CARP("scaphoid"), BC("proximal", gap=5), m(173), part=q323("abductor_pollicis_brevis", "o")),
  R("o", "Tubercle (crest) of the trapezium", CARP("trapezium"), BC("proximal", gap=5), m(173)),
  R("o", "Tendon of abductor pollicis longus", MS("tendon", "abductor_pollicis_longus"), MC("proximal", gap=5), m(173)),
  R("i", "Base of the proximal phalanx of the thumb, radial side", PHAL("proximal", 1), BASE(gap=5), m(173), part=q323("abductor_pollicis_brevis", "i")),
  R("i", "Tendon of extensor pollicis longus and the dorsal expansion of the thumb", MS("tendon", "extensor_pollicis_longus"), MC("distal", gap=5), m(173)),
 ]}
S["flexor_pollicis_brevis"] = {"note": "Mannan p. 173. CONTESTED: Loss 2020 found the superficial head arising outside the transverse carpal ligament, from the distal aponeurosis. Dunlap 2017 (80 hands): the deep head of Cruveilhier was always present, classically inserting on the ulnar sesamoid, variably in the series; Mannan gives one common radial insertion.",
 "rows": [
  R("o", "Superficial head: flexor retinaculum", FR, MC(gap=5), m(173) + ["loss2020"], st="contested", note="Mannan: from the retinaculum; Loss 2020: from the aponeurosis distal to the transverse carpal ligament"),
  R("o", "Superficial head: tubercle (crest) of the trapezium", CARP("trapezium"), BC("proximal", gap=3), m(173), part=q323("flexor_pollicis_brevis", "o")),
  R("o", "Deep head: trapezoid", CARP("trapezoid"), BC("proximal", gap=5), m(173) + ["dunlap2017"]),
  R("o", "Deep head: capitate", CARP("capitate"), BC("proximal", gap=5), m(173)),
  R("o", "Deep head: palmar ligaments of the distal carpal row (radiate carpal ligament)", MS("ligament", "radiate_carpal_ligament"), MC("proximal", gap=5), m(173) + ["dunlap2017"]),
  R("i", "Base of the proximal phalanx of the thumb, radial side, with the radial sesamoid", PHAL("proximal", 1), BASE(gap=5), m(173) + ["dunlap2017"], part=q323("flexor_pollicis_brevis", "i")),
  R("i", "Deep head: ulnar sesamoid", {"k": "bone", "grp": "phalanges_hand", "tn": "Ulnar sesamoid"}, None, ["dunlap2017"] + m(173), st="contested", note="Dunlap 2017: ulnar in the classical description, variable in the series; Mannan: radial side with the superficial head. The sesamoids have no mesh: listed, not drawn"),
 ]}
S["opponens_pollicis"] = {"note": "Mannan p. 174. Loss 2020: most of the origin lies around the ridge of the trapezium, 17 % of the transverse carpal ligament's area is covered.",
 "rows": [
  R("o", "Flexor retinaculum", FR, MC(gap=5), m(174) + ["loss2020"]),
  R("o", "Tubercle (crest) of the trapezium", CARP("trapezium"), BC("proximal", gap=3), m(174) + ["loss2020"], part=q323("opponens_pollicis", "o")),
  R("i", "Lateral border and lateral half of the palmar surface of the 1st metacarpal", META(1), BC(gap=3), m(174), part=q323("opponens_pollicis", "i")),
 ]}
OB, TR = dict(by="y", n=1, of=2), dict(by="y", n=2, of=2)
S["adductor_pollicis"] = {"note": "Mannan p. 174. Stamenkovic 2014 (10 hands): the oblique head has the more variable attachments. The two heads are separate pieces of the mesh.",
 "rows": [
  R("o", "Oblique head: capitate", CARP("capitate"), CP(BC(gap=3), **OB), m(174)),
  R("o", "Oblique head: trapezoid", CARP("trapezoid"), CP(BC(gap=3), **OB), m(174)),
  R("o", "Oblique head: base of the 2nd metacarpal", META(2), opt(CP(BC(gap=3), **OB), tz="proximal"), m(174)),
  R("o", "Oblique head: base of the 3rd metacarpal", META(3), opt(CP(BC(gap=3), **OB), tz="proximal"), m(174), part=q323("adductor_pollicis", "o")),
  R("o", "Oblique head: palmar ligaments of the carpus (radiate carpal ligament)", MS("ligament", "radiate_carpal_ligament"), CP(MC(gap=3), **OB), m(174)),
  R("o", "Oblique head: sheath of the flexor carpi radialis tendon", MS("tendon", "tendon_sheath_of_flexor_carpi_radialis"), CP(MC(gap=3), **OB), m(174)),
  R("o", "Transverse head: palmar surface of the 3rd metacarpal shaft, distal two-thirds", META(3), CP(BC(gap=3), **TR), m(174)),
  R("i", "Oblique head: base of the proximal phalanx of the thumb, ulnar side", PHAL("proximal", 1), opt(CP(BC(gap=3), **OB), tz="proximal"), m(174), part=q323("adductor_pollicis", "i")),
  R("i", "Transverse head: base of the proximal phalanx of the thumb, ulnar side", PHAL("proximal", 1), opt(CP(BC(gap=3), **TR), tz="proximal"), m(174)),
  R("i", "Dorsal expansion of the thumb (adductor aponeurosis)", {"k": "aponeurosis"}, None, ["gray_students4"], st="recalled-unverified", note="no mesh of this aponeurosis: listed, not drawn"),
 ]}
# ---------------- hypothenar
S["abductor_digiti_minimi_hand"] = {"note": "Mannan p. 175. Claassen 2013: the most variable hypothenar muscle, one to three bellies, additional heads from the flexor retinaculum, palmaris longus tendon or forearm fascia.",
 "rows": [
  R("o", "Pisiform, anterior surface", CARP("pisiform"), BC("proximal", gap=5), m(175), part=q323("abductor_digiti_minimi_hand", "o")),
  R("o", "Tendon of flexor carpi ulnaris", MS("tendon", "flexor_carpi_ulnaris"), MC("proximal", gap=5), m(175)),
  R("o", "Pisohamate ligament", {"k": "ligament"}, None, m(175), note="this ligament has no mesh on this page: listed, not drawn"),
  R("i", "Base of the proximal phalanx of the little finger, ulnar side", PHAL("proximal", 5), BASE(gap=5), m(175), part=q323("abductor_digiti_minimi_hand", "i")),
  R("i", "Dorsal digital expansion of the little finger, ulnar border", MS("aponeurosis", "extensor_digiti_minimi", "extensor_digitorum"), MC("distal", gap=5), m(175), note="the expansion has no mesh of its own: the point sits on the extensor tendon of the little finger that forms it (rule-based)"),
 ]}
S["flexor_digiti_minimi_brevis_hand"] = {"note": "Mannan p. 175. Claassen 2013: accessory heads from the flexor retinaculum, antebrachial fascia or long flexors.",
 "rows": [
  R("o", "Hook of the hamate, convex surface", CARP("hamate"), BC("proximal", gap=3), m(175), part=q323("flexor_digiti_minimi_brevis_hand", "o")),
  R("o", "Flexor retinaculum", FR, MC("proximal", gap=5), m(175)),
  R("i", "Base of the proximal phalanx of the little finger, ulnar side", PHAL("proximal", 5), BASE(gap=5), m(175), part=q323("flexor_digiti_minimi_brevis_hand", "i")),
 ]}
S["opponens_digiti_minimi"] = {"note": "Mannan p. 175.",
 "rows": [
  R("o", "Hook of the hamate, convex surface", CARP("hamate"), BC("proximal", gap=3), m(175), part=q323("opponens_digiti_minimi", "o")),
  R("o", "Flexor retinaculum", FR, MC("proximal", gap=5), m(175)),
  R("i", "Medial border and medial half of the palmar surface of the 5th metacarpal shaft", META(5), BC(gap=3), m(175), part=q323("opponens_digiti_minimi", "i")),
 ]}
S["palmaris_brevis"] = {"item": {"g": "mus", "n": "Palmaris brevis", "rg": "upper_limb", "mesh": ["palmaris_brevis"]},
 "note": "Mannan p. 162. This muscle has no mesh on this page: its attachments are listed, none is drawn.",
 "rows": [
  R("o", "Flexor retinaculum, front", {"k": "retinaculum"}, None, m(162), note="the muscle has no mesh on this page: listed, not drawn"),
  R("o", "Palmar aponeurosis, medial margin of the central part", {"k": "aponeurosis"}, None, m(162, 163), note="the muscle has no mesh on this page: listed, not drawn"),
  R("i", "Skin at the proximal part of the medial border of the hand", {"k": "fascia"}, None, m(162), note="a skin insertion; the muscle has no mesh on this page: listed, not drawn"),
 ]}
# ---------------- lumbricals, interossei
LO = {1: "tendon to the index, radial side", 2: "tendon to the middle finger, radial side", 3: "tendons to the middle and ring fingers, adjacent sides", 4: "tendons to the ring and little fingers, adjacent sides"}
S["lumbricals_hand"] = {"item": {"g": "mus", "n": "Lumbrical muscles of the hand", "rg": "upper_limb", "mesh": ["lumbrical_muscles_of_hand"]},
 "note": "Mannan p. 169. Each lumbrical is a separate piece of the mesh. Igiri 2011 (64 limbs): this standard pattern in 50 %. Eladoumikdachi 2002 (56 muscles): three destinations, bone, volar plate and extensor apparatus. Parminder 2013 (50 hands): the insertion of the 3rd varied in 32 %, of the 4th in 24 %.",
 "rows": [R("o", f"Lumbrical {n}: flexor digitorum profundus, {LO[n]}", MS("tendon", "flexor_digitorum_profundus"), CP(MC("proximal", gap=3), "x", n, 4), m(169) + ["igiri2011", "eladou2002l"]) for n in (1, 2, 3, 4)]
   + [R("i", f"Lumbrical {n}: dorsal digital expansion of the {DIG[n + 1]}, radial side", EXP, CP(MC("distal", gap=5), "x", n, 4), m(169) + ["igiri2011", "eladou2002l"], note=EXPN) for n in (1, 2, 3, 4)]
   + [R("i", f"Lumbrical {n}: base of the proximal phalanx of the {DIG[n + 1]}, radial side (smaller part)", PHAL("proximal", n + 1), CP(BASE(gap=3), "x", n, 4), m(169) + ["eladou2002l"]) for n in (1, 2, 3, 4)]
   + [R("i", "Volar plate of the metacarpophalangeal joints", {"k": "ligament"}, None, ["eladou2002l"], note="the volar plates have no separate mesh on this page: listed, not drawn")]}
DI = {1: (1, 2, 2, "radial"), 2: (2, 3, 3, "radial"), 3: (3, 4, 3, "ulnar"), 4: (4, 5, 4, "ulnar")}
S["dorsal_interossei_hand"] = {"note": "Mannan p. 186: two heads each, mainly into the proximal phalanx base, partly into the dorsal digital expansion. Eladoumikdachi 2002 (14 cadavers): also into the volar plate; 75 % had more than one head. Each muscle is a separate piece of the mesh.",
 "rows": [R("o", f"Dorsal interosseous {n}: {h} head, side of the {ORD[x]} metacarpal shaft", META(x), CP(BC(gap=3), "x", n, 4), m(186) + ["eladou2002"], part=q323("dorsal_interossei_hand", "o") if (n, h) == (1, "medial") else None)
          for n in (1, 2, 3, 4) for h, x in (("lateral", DI[n][0]), ("medial", DI[n][1]))]
   + [R("i", f"Dorsal interosseous {n}: base of the proximal phalanx of the {DIG[DI[n][2]]}, {DI[n][3]} side", PHAL("proximal", DI[n][2]), CP(BASE(gap=3), "x", n, 4), m(186) + ["eladou2002"], part=q323("dorsal_interossei_hand", "i") if n == 1 else None) for n in (1, 2, 3, 4)]
   + [R("i", f"Dorsal interosseous {n}: dorsal digital expansion of the {DIG[DI[n][2]]}, {DI[n][3]} side", EXP, CP(MC("distal", gap=3), "x", n, 4), m(186) + ["eladou2002"], part="dorsal_interossei_hand.insertion_extensor_apparatus" if n == 1 else None, note=EXPN) for n in (1, 2, 3, 4)]
   + [R("i", "Volar plate of the metacarpophalangeal joints", {"k": "ligament"}, None, ["eladou2002"], part="dorsal_interossei_hand.insertion_volar_plate", note="the volar plates have no separate mesh on this page: listed, not drawn")]}
NOPI = "this page's mesh holds only the palmar interosseous of the little finger: listed, not drawn"
S["palmar_interossei"] = {"note": "Mannan p. 178 counts four, the first to the thumb; the page's earlier textbook row counts three (2nd, 4th and 5th metacarpals). Dunlap 2017: the thumb muscle has been confused with the deep head of flexor pollicis brevis. Eladoumikdachi 2002: palmar interossei can insert on bone and volar plate too, and 38 % had more than one head. The mesh holds one muscle only, that of the little finger.",
 "rows": [
  R("o", "Palmar interosseous 1: base of the 1st metacarpal, ulnar side", META(1), None, m(178) + ["gray_students4", "dunlap2017"], st="contested", note="counted by Mannan, not by the page's earlier textbook row; " + NOPI),
  R("o", "Palmar interosseous 2: shaft of the 2nd metacarpal, ulnar side", META(2), None, m(178), note=NOPI),
  R("o", "Palmar interosseous 3: shaft of the 4th metacarpal, radial side", META(4), None, m(178), note=NOPI),
  R("o", "Palmar interosseous 4: shaft of the 5th metacarpal, radial side", META(5), CP(BC(gap=3), "x", 1, 1), m(178), part=q323("palmar_interossei", "o")),
  R("i", "Palmar interosseous 1: base of the proximal phalanx of the thumb, ulnar side", PHAL("proximal", 1), None, m(178) + ["gray_students4", "dunlap2017"], st="contested", note="counted by Mannan, not by the page's earlier textbook row; " + NOPI),
  R("i", "Palmar interosseous 2: base of the proximal phalanx of the index, ulnar side", PHAL("proximal", 2), None, m(178) + ["eladou2002"], note=NOPI),
  R("i", "Palmar interosseous 3: base of the proximal phalanx of the ring finger, radial side", PHAL("proximal", 4), None, m(178) + ["eladou2002"], note=NOPI),
  R("i", "Palmar interosseous 4: base of the proximal phalanx of the little finger, radial side", PHAL("proximal", 5), CP(BASE(gap=3), "x", 1, 1), m(178) + ["eladou2002"], part=q323("palmar_interossei", "i")),
  R("i", "Palmar interosseous 4: dorsal digital expansion of the little finger, radial side", EXP, CP(MC("distal", gap=5), "x", 1, 1), m(178) + ["eladou2002"], part="palmar_interossei.insertion_extensor_apparatus", note=EXPN),
  R("i", "Volar plate of the metacarpophalangeal joints", {"k": "ligament"}, None, ["eladou2002"], part="palmar_interossei.insertion_volar_plate", note="the volar plates have no separate mesh on this page: listed, not drawn"),
 ]}
# ---------------- fasciae, retinacula, membrane, annular ligament
S["antebrachial_fascia"] = {"note": "Mannan pp. 138 and 143. A fascia has no true origin or insertion: 'origin' is the proximal side, by convention.",
 "rows": [
  R("o", "Olecranon and posterior border of the ulna", B("ulna"), BC("proximal", gap=6), m(143), part="antebrachial_fascia.origin_q256"),
  R("o", "Continuous with the brachial fascia", MS("fascia", "brachial_fascia"), MC("proximal", gap=6), m(143)),
  R("o", "Bicipital aponeurosis", MS("aponeurosis", "biceps_brachii"), MC("proximal", gap=6), m(138), note="the aponeurosis has no mesh of its own: the point is where the fascia meets the biceps mesh (rule-based)"),
  R("i", "Radius, through the interosseous membrane", B("radius"), src=["stecco2015"], st="recalled-unverified", part="antebrachial_fascia.insertion_q256"),
  R("i", "Flexor retinaculum (its thickened lower part)", FR, MC("distal", gap=6), m(143, 176)),
  R("i", "Extensor retinaculum (its thickened lower part)", ER, MC("distal", gap=6), m(143, 187)),
 ]}
S["palmar_aponeurosis"] = {"note": "Mannan pp. 163-164. Central part: apex on the flexor retinaculum, base dividing into four slips opposite the metacarpal heads. 'Origin' is the proximal side, by convention.",
 "rows": [
  R("o", "Apex: flexor retinaculum", FR, MC("proximal", gap=6), m(163, 176)),
  R("o", "Tendon of palmaris longus", MS("tendon", "palmaris_longus_muscle"), opt(MC("proximal", gap=8), zf=0.15), m(143, 163) + ["caughell1988"], st="contested", note="Mannan: the tendon inserts into the apex; Caughell 1988: two separate structures in contact"),
  R("i", "Deep layer of the four slips: fibrous flexor sheaths", MS("fascia", "cruciform_part_of_fibrous_sheath_of_digit_of_hand"), MC(gap=5), m(163)),
  R("i", "Deep layer of the four slips: deep transverse metacarpal ligaments", MS("ligament", "deep_transverse_metacarpal_ligament"), MC(gap=8), m(163)),
  R("i", "Superficial layer of the four slips: skin at the roots of the fingers", {"k": "fascia"}, None, m(163), note="a skin attachment: listed, not drawn"),
  R("i", "Lateral and medial palmar septa, towards the 1st and 5th metacarpals", {"k": "fascia"}, None, m(164), note="the septa have no mesh on this page: listed, not drawn"),
 ]}
S["flexor_retinaculum"] = {"note": "Mannan p. 176. Radial side given as 'origin', ulnar side as 'insertion', by convention (as for the extensor retinaculum). Laterally it splits into a superficial and a deep layer around the flexor carpi radialis tendon.",
 "rows": [
  R("o", "Superficial layer: tubercle of the scaphoid", CARP("scaphoid"), BC(gap=5), m(176)),
  R("o", "Superficial layer: tubercle of the trapezium", CARP("trapezium"), BC(gap=5), m(176)),
  R("o", "Deep layer: medial lip of the groove on the trapezium", CARP("trapezium"), None, m(176), note="the mesh does not separate the two layers: listed, not drawn"),
  R("o", "Antebrachial fascia (continuous proximally)", ABF, MC("proximal", gap=6), m(176)),
  R("i", "Pisiform", CARP("pisiform"), BC(gap=5), m(176)),
  R("i", "Hook of the hamate", CARP("hamate"), BC(gap=3), m(176)),
  R("i", "Palmar aponeurosis (continuous distally)", PA, MC("distal", gap=6), m(176)),
 ]}
S["extensor_retinaculum"] = {"note": "Mannan p. 187; Salman 1985: in all 52 limbs from the distal anterior border of the radius to the ulnar styloid process, pisiform and triquetrum.",
 "rows": [
  R("o", "Anterior border of the distal end of the radius", B("radius"), src=m(187) + ["salman1985"], part="extensor_retinaculum.origin_q256"),
  R("o", "Antebrachial fascia (continuous proximally)", ABF, MC("proximal", gap=6), m(187)),
  R("i", "Styloid process of the ulna", B("ulna"), opt(BC(gap=5), tr=[0.0, 0.08]), m(187) + ["salman1985"]),
  R("i", "Triquetrum", CARP("triquetrum"), BC(gap=5), m(187) + ["salman1985"], part="extensor_retinaculum.insertion_q256"),
  R("i", "Pisiform", CARP("pisiform"), BC(gap=5), m(187) + ["salman1985"]),
  R("i", "Five septa to the ridges on the back of the radius and to the head of the ulna", B("radius"), None, m(187), note="the septa that form the six extensor compartments have no mesh: listed, not drawn"),
 ]}
NB = [("Central band", (0.53, 0.64), (0.29, 0.44)), ("Accessory band", (0.34, 0.40), (0.20, 0.26)), ("Distal oblique bundle", (0.07, 0.13), (0.12, 0.18)),
      ("Dorsal oblique accessory cord", (0.59, 0.65), (0.61, 0.67)), ("Proximal oblique cord", (0.76, 0.82), (0.77, 0.83))]
NT = {"Central band": ("53-64 %", "29-44 %"), "Accessory band": ("37 %", "23 %"), "Distal oblique bundle": ("10 %", "15 %"), "Dorsal oblique accessory cord": ("62 %", "64 %"), "Proximal oblique cord": ("79 %", "80 %")}
S["interosseous_membrane_forearm"] = {"add_mesh": {"l": ["interosseous_membrane_of_forearm"]},
 "note": "Noda 2009 (30 forearms): five ligaments; positions as a percentage of bone length, from the tip of the radial styloid and from the ulnar head. Radius given as 'origin', ulna as 'insertion', by convention; Noda gives the ulna as the origin of the two oblique cords and the distal bundle. The mesh is one sheet: each point is where it meets the bone in the published stretch (a single published centre is taken with 3 % either side).",
 "rows": [R("o", f"{n}: interosseous border of the radius at {NT[n][0]} of its length", B("radius"), opt(BC(gap=4), tr=list(a)), ["noda2009"], part="interosseous_membrane_forearm.origin_q256" if n == "Central band" else None) for n, a, b in NB]
   + [R("i", f"{n}: interosseous border of the ulna at {NT[n][1]} of its length", B("ulna"), opt(BC(gap=4), tr=list(b)), ["noda2009"], part="interosseous_membrane_forearm.insertion_q256" if n == "Central band" else None) for n, a, b in NB]}
S["annular_ligament"] = {"note": "Both ends are on the ulna. Bozkurt 2005 (30 cadavers) defines a superior oblique band (proximal) and an inferior oblique band to the supinator crest in every specimen; Barnes 2018 (19 elbows) found the inferior band in 13 and its insertion on the anterior proximal ulna, not on the crest.",
 "rows": [
  R("o", "Anterior margin of the radial notch of the ulna", B("ulna"), None, ["gray_students4"], st="recalled-unverified", part="annular_ligament.origin_q256", note="both ends lie on the ulna and cannot be told apart on this mesh: listed, not drawn"),
  R("i", "Posterior margin of the radial notch of the ulna", B("ulna"), None, ["gray_students4"], st="recalled-unverified", part="annular_ligament.insertion_q256", note="both ends lie on the ulna and cannot be told apart on this mesh: listed, not drawn"),
  R("i", "Superior oblique band: proximal attachment to the ulna", B("ulna"), None, ["bozkurt2005", "barnes2018"], note="the band has no mesh of its own: listed, not drawn"),
  R("i", "Inferior oblique band: supinator crest, or the anterior proximal ulna", B("ulna"), None, ["bozkurt2005", "barnes2018"], st="contested", note="Bozkurt 2005: on the supinator crest; Barnes 2018: on the anterior proximal ulna. No mesh of its own: listed, not drawn"),
  R("i", "Supinator (fused fibres)", MS("tendon", "supinator"), MC(gap=3), ["bozkurt2005"]),
 ]}
Q540_KEYS = list(S)[27:]
json.dump({"schema": "nmsk.attachments_multi.v1", "round": "Q535 + Q540",
           "doc": "Owner 2026-12-31: every origin and insertion separately, fascial attachments included. Curated rows per structure: label, target (bone or a soft-tissue mesh), placement rule, sources, status. Read by scripts/anatomy/q535/multi_q535.py from scripts/anatomy/q451/build_sidecar_q451.py.",
           "status": {"verified": "checked against the cited source in this project (book page read, or abstract read)", "recalled-unverified": "textbook statement not checked against a page here", "contested": "sources disagree; both sides cited in the row / note"},
           "rules": {"part": "the existing parts-data placement (end_snap_bone etc.)",
                     "mesh_contact": "point = vertex of the TARGET mesh nearest the centre of the patch where this structure's own mesh comes within (closest gap + 4 mm) of it; source vertices limited to the proximal / distal 35 % by height when a zone is given, and to the medial / lateral half by x when a half is given; error = max(80th-percentile distance of the patch from the point, closest gap) + 1 mm; not placed when the closest gap exceeds the row's limit",
                     "bone_contact": "the same rule against the named bone's mesh",
                     "none": "listed, not drawn",
                     "options (Q540)": "zf = height fraction of the source zone; comp = one connected piece of the mesh (one interosseous, one lumbrical, one head); tz = the proximal or distal third of the target bone; tr = a published stretch of the bone's length, as a fraction from its distal end"},
           "sources": SRC, "structures": S}, open(OUT, "w"), indent=1, ensure_ascii=False)
print("rows", sum(len(v["rows"]) for v in S.values()), "structures", len(S))
