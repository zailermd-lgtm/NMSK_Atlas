"""Writes data/anatomy/attachments_q535.json (curated multi-attachment rows): Q535 (27 structures) + Q540 (forearm and hand) + Q558 (leg, ankle, foot) + Q566 (hip, thigh, pelvic floor, knee ligaments) + Q571 (shoulder, arm, elbow, trunk, back) + Q577 (neck, head).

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
# ======================================================================================================================
# Q558: leg, ankle and foot.  Mannan's printed pages 244-299 read in this round; the papers' PubMed abstracts opened in this round.
# ======================================================================================================================
def J6(t, doi, pmid, v="abstract only, opened on PubMed in Q558"):
    return {"t": t, "doi": doi, "pmid": pmid, "k": "journal", "v": v}
SRC.update({
 "lee2023ta": J6("Lee HJ, Choi YJ 2023, Surg Radiol Anat 45(10):1197-1204 (tibialis anterior insertion, 70 limbs)", "10.1007/s00276-023-03192-x", "37421479"),
 "zielinska2021ehl": J6("Zielinska N et al. 2021, Ann Anat 238:151762 (extensor hallucis longus)", "10.1016/j.aanat.2021.151762", "33992748"),
 "zdilla2018": J6("Zdilla MJ et al. 2018, J Foot Ankle Surg 57(6):1218-1220 (extensor hallucis longus slips)", "10.1053/j.jfas.2018.03.031", "30146339"),
 "bauer2023pt": J6("Bauer SA et al. 2023, Ann Anat 250:152164 (peroneus tertius, bifurcated tendon)", "10.1016/j.aanat.2023.152164", "37804928"),
 "olewnik2019ft": J6("Olewnik L 2019, Clin Anat 32(8):1082-1093 (fibularis tertius, 106 limbs)", "10.1002/ca.23449", "31408221"),
 "olewnik2020fb": J6("Olewnik L et al. 2020, Foot Ankle Surg 26(3):308-313 (fibularis brevis, 102 limbs)", "10.1016/j.fas.2019.04.002", "31031151"),
 "marcus2026": J6("Marcus RE et al. 2026, Clin Orthop Relat Res 484(7):1331-1338 (fifth metatarsal base, peroneus brevis footprint)", "10.1097/CORR.0000000000003827", "41591313"),
 "vandijk2020": J6("van Dijk PA et al. 2020, Injury 51(12):2887-2892 (footprints on the fifth metatarsal base, 21 cadaveric feet)", "10.1016/j.injury.2020.09.020", "32998823"),
 "laprade2003": J6("LaPrade RF et al. 2003, Am J Sports Med 31(6):854-60 (fibular collateral ligament, popliteus tendon, popliteofibular ligament)", "10.1177/03635465030310062101", "14623649"),
 "staubli1990": J6("Stäubli HU, Birrer S 1990, Arthroscopy 6(3):209-20 (popliteus tendon and its fascicles)", "10.1016/0749-8063(90)90077-q", "2206184"),
 "ullrich2002": J6("Ullrich K et al. 2002, Knee Surg Sports Traumatol Arthrosc 10(2):86-90 (popliteus muscle)", "10.1007/s00167-001-0268-5", "11914765"),
 "tria1989": J6("Tria AJ et al. 1989, J Bone Joint Surg Am 71(5):714-6 (popliteus tendon, 40 knees)", None, "2732260"),
 "masferrer2020": J6("Masferrer-Pino A et al. 2020, Arthroscopy 36(7):1917-1925 (menisco-tibio-popliteus-fibular complex, 10 knees)", "10.1016/j.arthro.2020.03.010", "32200063"),
 "wanaeloh2022": J6("Wan-Ae-Loh P et al. 2022, Folia Morphol (Warsz) 81(3):766-776 (flexor hallucis longus slips, 166 legs)", "10.5603/FM.a2021.0068", "34308543"),
 "beger2019": J6("Beger O et al. 2019, J Am Podiatr Med Assoc 109(4):282-290 (flexor hallucis longus slips, 13 feet)", "10.7547/17-063", "29131660"),
 "beger2018": J6("Beger O et al. 2018, Acta Orthop Traumatol Turc 52(2):134-142 (flexor digitorum accessorius and the long flexor tendons, 20 feet)", "10.1016/j.aott.2018.01.001", "29366540", "full text read (PMC6136317) in Q558"),
 "hur2011": J6("Hur MS et al. 2011, Clin Anat 24(6):768-73 (quadratus plantae, 50 feet)", "10.1002/ca.21170", "21812033"),
 "pretterklieber2018": J6("Pretterklieber B 2018, Ann Anat 216:9-22 (quadratus plantae, 100 feet)", "10.1016/j.aanat.2017.10.006", "29166622"),
 "athavale2012": J6("Athavale SA et al. 2012, Surg Radiol Anat 34(4):367-72 (flexor digitorum accessorius, 47 cadavers)", "10.1007/s00276-011-0909-4", "22139394"),
 "sooriakumaran2005": J6("Sooriakumaran P, Sivananthan S 2005, Croat Med J 46(1):30-5 (quadratus plantae)", None, "15726673"),
 "nayak2021": J6("Nayak SB, Vasudeva SK 2022, Morphologie 106(354):214-216 (quadratus plantae accessory slip, case report)", "10.1016/j.morpho.2021.06.004", "34247922"),
 "mizuno2024": J6("Mizuno D et al. 2024, Clin Anat 37(8):925-929 (plantar aponeurosis and abductor hallucis, 100 feet)", "10.1002/ca.24164", "38581285"),
 "owens2001": J6("Owens S, Thordarson DB 2001, Foot Ankle Int 22(3):186-91 (adductor hallucis insertion, 42 feet)", "10.1177/107110070102200303", "11310858"),
 "oukouchi1992": J6("Oukouchi H et al. 1992, Okajimas Folia Anat Jpn 69(2-3):77-83 (lumbricals and interossei of the foot, 25 feet)", "10.2535/ofaj1936.69.2-3_77", "1436952"),
 "akita1999": J6("Akita K et al. 1999, Clin Anat 12(1):12-5 (first dorsal interosseous of the foot)", "10.1002/(SICI)1098-2353(1999)12:1<12::AID-CA2>3.0.CO;2-K", "9890724"),
 "chakravarthi2025": J6("Chakravarthi KK, Shetty P 2025, Ann Afr Med 24(2):456-460 (foot lumbricals, 150 limbs)", "10.4103/aam.aam_303_24", "40019125"),
 "stecco2013pf": J6("Stecco C et al. 2013, J Anat 223(6):665-76 (plantar fascia and the Achilles paratenon, 12 feet)", "10.1111/joa.12111", "24028383"),
 "deland1995": J6("Deland JT et al. 1995, Foot Ankle Int 16(8):480-6 (plantar plate, 30 lesser joints)", "10.1177/107110079501600804", "8520660"),
 "ballal2014": J6("Ballal MS et al. 2014, Bone Joint J 96-B(10):1344-8 (Achilles tendon footprint, 12 specimens)", "10.1302/0301-620X.96B10.33771", "25274919"),
 "siwek2025": J6("Siwek K et al. 2025, Folia Morphol (Warsz) 84(2):426-432 (leg interosseous membrane, 222 fetuses)", "10.5603/fm.102519", "39573976"),
 "morley2019": J6("Morley J et al. 2019, Eur J Transl Myol 29(3):8340 (interosseous membrane of the leg)", "10.4081/ejtm.2019.8340", "31579480"),
 "williams2015": J6("Williams BT et al. 2015, Am J Sports Med 43(1):88-97 (ankle syndesmosis, 16 ankles)", "10.1177/0363546514554911", "25361858"),
 "hermans2010": J6("Hermans JJ et al. 2010, J Anat 217(6):633-45 (distal tibiofibular syndesmosis, review)", "10.1111/j.1469-7580.2010.01302.x", "21108526"),
 "campbell2014": J6("Campbell KJ et al. 2014, J Bone Joint Surg Am 96(8):e62 (deltoid ligament, 14 ankles)", "10.2106/JBJS.M.00870", "24740670"),
 "milner1998": J6("Milner CE, Soames RW 1998, Foot Ankle Int 19(5):289-92 (deltoid ligament bands)", "10.1177/107110079801900504", "9622418"),
 "clanton2014": J6("Clanton TO et al. 2014, J Bone Joint Surg Am 96(12):e98 (lateral ankle ligaments)", "10.2106/JBJS.M.00798", "24951749"),
 "burks1994": J6("Burks RT, Morgan J 1994, Am J Sports Med 22(1):72-7 (lateral ankle ligaments)", "10.1177/036354659402200113", "8129114"),
 "inchai2023": J6("Inchai C et al. 2023, Orthop Surg 15(10):2683-2688 (anterior talofibular ligament, 54 ankles)", "10.1111/os.13872", "37620949"),
 "taniguchi2003": J6("Taniguchi A et al. 2003, J Bone Joint Surg Am 85(11):2174-8 (spring ligament)", "10.2106/00004623-200311000-00018", "14630849"),
 "edama2021lpl": J6("Edama M et al. 2021, J Foot Ankle Res 14(1):3 (long plantar ligament)", "10.1186/s13047-020-00443-7", "33413502", "full text read (PMC7792160) in Q558"),
 "mason2020": J6("Mason L et al. 2020, Foot Ankle Int 41(1):109-114 (lateral Lisfranc ligament and the long plantar ligament)", "10.1177/1071100719873971", "31502882"),
 "athavale2011": J6("Athavale SA et al. 2011, J Bone Joint Surg Am 93(6):564-71 (superior peroneal tunnel)", "10.2106/JBJS.J.00662", "21411707"),
 "dangintawat2019": J6("Dangintawat P et al. 2019, Folia Morphol (Warsz) (superior peroneal retinaculum, 109 legs)", "10.5603/FM.a2019.0120", "31724148"),
 "vosoughi2021": J6("Vosoughi AR et al. 2021, J Foot Ankle Surg 60(1):85-88 (superior peroneal retinaculum, 10 cadavers)", "10.1053/j.jfas.2020.09.005", "33129678"),
 "tuan2026": J6("Tuan HNA et al. 2026, Surg Radiol Anat 48(1) (flexor retinaculum of the ankle)", "10.1007/s00276-026-03923-w", "42295338"),
 "dalmau2018": J6("Dalmau-Pastor M et al. 2018, Knee Surg Sports Traumatol Arthrosc 26(7):2171-2176 (inferior extensor retinaculum, 21 ankles)", "10.1007/s00167-017-4647-y", "28710509"),
 "bothe2026": J6("Bothe I et al. 2026, Ann Anat 266:152848 (sustentacular band of tibialis posterior, 20 limbs)", "10.1016/j.aanat.2026.152848", "42031303"),
 "bloome2003": J6("Bloome DM et al. 2003, Foot Ankle Int 24(10):780-3 (tibialis posterior insertion, 11 feet)", "10.1177/107110070302401008", "14587993"),
})
TOE = {1: "great toe", 2: "second toe", 3: "third toe", 4: "fourth toe", 5: "little toe"}
def TAR(n, tn=None): return BG(n, "tarsals", tn or {"cuneiform_medial": "Medial cuneiform", "cuneiform_intermediate": "Intermediate cuneiform", "cuneiform_lateral": "Lateral cuneiform"}.get(n, n.capitalize()))
def MT(n): return BG(ORD[n] + "_metatarsal_bone", "metatarsals", ORD[n].capitalize() + " metatarsal")
def PHF(p, n): return BG(f"{p}_phalanx_of_{ORD[n]}_finger_of_foot", "phalanges_foot", f"{p.capitalize()} phalanx, {TOE[n]}")
def FB(**k): return opt(BC(gap=4), **k)          # foot: bone contact, 4 mm
def FS(**k): return opt(MC(gap=5), **k)          # foot and leg: soft-tissue contact, 5 mm
BSE = {"z": [0, 0.35]}                           # the base (heel-side third) of a metatarsal or phalanx
HEEL, TOEEND, MEDH, LATH = {"z": [0, 0.35]}, {"z": [0.6, 1]}, {"x": [0, 0.5]}, {"x": [0.5, 1]}
def al(d, *pids): return {**d, "also": list(pids)}
CF = MS("fascia", "crural_fascia"); PLA = MS("aponeurosis", "plantar_aponeurosis")
IOM = MS("membrane", "interosseous_membrane_of_leg", "interosseous_membrane_leg")
ASEP = MS("fascia", "anterior_intermuscular_septum_of_leg", "anterior_intermuscular_septum_leg"); PSEP = MS("fascia", "posterior_intermuscular_septum_of_leg")
DTF = MS("fascia", "transverse_intermuscular_septum_of_leg", "posterior_intermuscular_septum_leg")
FRA = MS("retinaculum", "flexor_retinaculum_of_ankle", "flexor_retinaculum_ankle")
LPL = MS("ligament", "long_plantar_ligament"); TEDL = MS("tendon", "extensor_digitorum_longus"); TFDL = MS("tendon", "flexor_digitorum_longus")
DTML = MS("ligament", "deep_transverse_metatarsal_ligament"); PPL = MS("ligament", "plantar_metatarsophalangeal_ligaments")
PLSH = MS("fascia", "plantar_tendon_sheath_of_fibularis_longus_muscle")
def TT(n): return {"by": "x", "n": {5: 1, 4: 2, 3: 4, 2: 5}[n], "of": 5}   # the extensor digitorum longus tendon of toe n (piece 3 is the belly)
NMID = "attached along most of its length: the point marks the middle of it"
NSEP = "the intermuscular septa of the sole have no mesh on this page: listed, not drawn"
NEXP = "the dorsal digital expansion has no mesh of its own: the point is where the muscle meets the extensor digitorum longus tendon of that toe (rule-based)"
NLUM = "only the first lumbrical has a mesh on this page: listed, not drawn"

# ---------------- leg, front and side
S["tibialis_anterior"] = {"note": "Mannan pp. 255 and 273. Lee 2023 (70 limbs): two bands, medial cuneiform and first metatarsal base, equal in 57.1 %, more plantar than medial.",
 "rows": [
  R("o", "Upper two-thirds of the lateral surface of the tibial shaft", B("tibia"), FB(tb={"x": [0.5, 1], "y": [0.45, 0.85]}), m(255), part=q323("tibialis_anterior", "o")),
  R("o", "Lateral condyle of the tibia", B("tibia"), opt(BC("proximal", gap=6), tb={"x": [0.5, 1], "y": [0.88, 1]}), m(255)),
  R("o", "Interosseous membrane, anterior surface", IOM, MC("proximal", gap=5), m(255) + ["siwek2025"]),
  R("o", "Deep surface of the fascia cruris", CF, MC("proximal", gap=5), m(255)),
  R("o", "Intermuscular septum shared with extensor digitorum longus", {"k": "fascia"}, None, m(255), note="this septum has no mesh on this page: listed, not drawn"),
  R("i", "Medial cuneiform, medial and plantar surface", TAR("cuneiform_medial"), FB(), m(255, 273) + ["lee2023ta"], part="tibialis_anterior.insertion_medial_cuneiform_band"),
  al(R("i", "Base of the first metatarsal, medial and plantar surface", MT(1), FB(tb=BSE), m(255, 273) + ["lee2023ta"], part="tibialis_anterior.insertion_first_metatarsal_base_band"), q323("tibialis_anterior", "i")),
 ]}
S["extensor_hallucis_longus"] = {"note": "Mannan p. 256. Zdilla 2018 found accessory slips in most feet; Zielinska 2021 calls them the commonest variation.",
 "rows": [
  R("o", "Middle half of the medial (anterior) surface of the fibula", B("fibula"), src=m(256) + ["zielinska2021ehl"], part="extensor_hallucis_longus.origin_fibula_interosseous_membrane"),
  R("o", "Interosseous membrane, same extent", IOM, FS(), m(256) + ["zielinska2021ehl", "siwek2025"]),
  al(R("i", "Base of the distal phalanx of the great toe, dorsal surface", PHF("distal", 1), FB(tb=BSE), m(256) + ["zielinska2021ehl"], part="extensor_hallucis_longus.insertion_distal_phalanx"), q323("extensor_hallucis_longus", "i")),
  R("i", "Accessory slips of the tendon", {"k": "tendon"}, None, ["zdilla2018", "zielinska2021ehl"], part="extensor_hallucis_longus.accessory_tendinous_slips", var=True, note="the slips have no mesh: listed, not drawn"),
 ]}
S["fibularis_brevis"] = {"note": "Mannan p. 259. Olewnik 2020 (102 limbs): one attachment, to the tuberosity of the fifth metatarsal base, in 70.6 %; the rest have accessory bands.",
 "rows": [
  R("o", "Lower two-thirds of the lateral surface of the fibula", B("fibula"), FB(tb={"y": [0.1, 0.67]}), m(259), part=q323("fibularis_brevis", "o")),
  R("o", "Anterior crural intermuscular septum", ASEP, FS(), m(259)),
  R("o", "Posterior crural intermuscular septum", PSEP, FS(), m(259)),
  al(R("i", "Tubercle on the lateral side of the base of the fifth metatarsal", MT(5), FB(tb=BSE), m(259) + ["marcus2026", "vandijk2020", "olewnik2020fb"], part="fibularis_brevis.insertion_fifth_metatarsal_tuberosity"), q323("fibularis_brevis", "i")),
 ]}
S["fibularis_tertius"] = {"note": "Mannan pp. 256-257 and 273; the muscle may be absent (present in 85.8 % of 106 limbs, Olewnik 2019).",
 "rows": [
  R("o", "Lower third of the medial (anterior) surface of the fibula", B("fibula"), src=m(256) + ["olewnik2019ft"], st="contested", part=q323("fibularis_tertius", "o"), note="Mannan: lower third; Olewnik 2019: distal half in 67 %, distal third in 22 %, from the extensor digitorum longus tendon in 11 %"),
  R("o", "Interosseous membrane, lower anterior part", IOM, FS(), m(256) + ["siwek2025"]),
  R("o", "Anterior crural intermuscular septum", ASEP, FS(), m(257)),
  al(R("i", "Base of the fifth metatarsal, medial part of the dorsal surface", MT(5), FB(tb=BSE), m(257, 273) + ["bauer2023pt", "olewnik2019ft"], st="contested", part="fibularis_tertius.insertion_fifth_metatarsal", note="Mannan: the base; Olewnik 2019: most often (45 %) one attachment to the shaft"), q323("fibularis_tertius", "i")),
  R("i", "Variant: second slip along the shaft of the fifth metatarsal", MT(5), None, ["bauer2023pt"], part="fibularis_tertius.insertion_bifurcated_variant", var=True, note="the second slip has no mesh: listed, not drawn"),
 ]}
S["flexor_hallucis_longus"] = {"note": "Mannan pp. 265-266 and 287.",
 "rows": [
  R("o", "Lower two-thirds of the posterior surface of the fibula, except the last inch", B("fibula"), src=m(265), part=q323("flexor_hallucis_longus", "o")),
  R("o", "Interosseous membrane, lower part of the posterior surface", IOM, FS(), m(266) + ["siwek2025"]),
  R("o", "Posterior crural intermuscular septum", PSEP, FS(), m(266)),
  R("o", "Fascia covering tibialis posterior", MS("fascia", "tibialis_posterior_muscle"), FS(tb={"y": [0.4, 0.65]}), m(266), note="this fascia has no mesh of its own: point on the surface of tibialis posterior it covers (rule-based)"),
  R("i", "Base of the distal phalanx of the great toe, plantar surface", PHF("distal", 1), FB(tb=BSE), m(266, 287), part=q323("flexor_hallucis_longus", "i")),
  R("i", "Slip to the tendon of flexor digitorum longus, in the sole", TFDL, FS(sb={"z": [0.35, 0.6]}), m(287) + ["wanaeloh2022", "beger2019", "hur2011"], note="the slip has no mesh: the point is where the two tendons cross in the sole (rule-based). Wan-ae-loh 2022: slip to flexor digitorum longus only in 82.93 % of 166 legs"),
 ]}
S["popliteus"] = {"note": "Mannan p. 252.",
 "rows": [
  al(R("o", "Front of the popliteal groove, lateral condyle of the femur", B("femur"), BC("proximal", gap=5), m(252) + ["laprade2003"], part="popliteus.origin_femoral_popliteal_sulcus"), q323("popliteus", "o")),
  R("o", "Arcuate popliteal ligament", MS("ligament", "arcuate_popliteal_ligament"), FS(), m(252)),
  R("o", "Outer margin of the lateral meniscus (popliteomeniscal fascicles)", MS("meniscus", "lateral_meniscus"), MC("proximal"), m(252) + ["staubli1990", "ullrich2002", "masferrer2020", "tria1989"], st="contested", part="popliteus.attachment_lateral_meniscus_fascicles",
    note="Mannan, Staubli 1990, Ullrich 2002: attached; Tria 1989: no major attachment in 82.5 % of 40 knees"),
  R("o", "Head of the fibula, through the popliteofibular ligament", MS("ligament", "popliteofibular_ligament"), FS(), ["laprade2003", "ullrich2002", "masferrer2020"], part="popliteus.attachment_fibular_head_popliteofibular_ligament"),
  R("i", "Posterior tibia, medial three-fourths of the triangular area above the soleal line", B("tibia"), FB(tb={"y": [0.6, 1]}), m(252), part=q323("popliteus", "i")),
  R("i", "Fascia covering the muscle (from semimembranosus)", {"k": "fascia"}, None, m(252), note="the popliteus fascia has no mesh: listed, not drawn"),
 ]}
# ---------------- leg structures of Q535: foot ends and missing soft origins added
S["plantaris"]["rows"][0]["src"] = m(264) + ["kurtys2020"]
S["plantaris"]["rows"][1:1] = [R("o", "Oblique popliteal ligament", MS("ligament", "oblique_popliteal_ligament"), MC("proximal"), m(264))]
S["plantaris"]["rows"][3]["src"] = m(264) + ["kurtys2020"]
S["fibularis_longus"]["rows"][5:] = [
  R("i", "Lateral side of the base of the first metatarsal", MT(1), FB(tb=BSE), m(259, 292) + ["sakamoto2025pl"], part=q323("fibularis_longus", "i")),
  R("i", "Medial cuneiform, lateral side (type II)", TAR("cuneiform_medial"), FB(), m(259, 292) + ["sakamoto2025pl"], part="fibularis_longus.insertion_medial_cuneiform")]
FDIST = {"y": [0, 0.15]}   # the part of a long extensor / flexor mesh in the foot
S["extensor_digitorum_longus"]["note"] = "Mannan pp. 256 and 274: on each of toes 2-5 the expansion ends as one central slip to the middle phalanx and two collateral slips to the distal phalanx."
S["extensor_digitorum_longus"]["rows"][4:] = [
  R("o", "Intermuscular septum shared with tibialis anterior", {"k": "fascia"}, None, m(256), note="this septum has no mesh on this page: listed, not drawn")] + [
  R("i", f"Central slip: base of the middle phalanx, {TOE[n]}", PHF("middle", n), FB(sb=FDIST, tb=BSE), m(256, 274), part=q323("extensor_digitorum_longus", "i") if n == 2 else None) for n in (2, 3, 4, 5)] + [
  R("i", f"Collateral slips: base of the distal phalanx, {TOE[n]}", PHF("distal", n), FB(sb=FDIST, tb=BSE), m(256, 274)) for n in (2, 3, 4, 5)]
S["flexor_digitorum_longus"] = {"note": "Mannan pp. 265 and 287.", "rows": [
  R("o", "Posterior surface of the tibia, medial to tibialis posterior, below the soleal line", B("tibia"), part=q323("flexor_digitorum_longus", "o"), src=m(265)),
  R("o", "Fascia covering tibialis posterior", MS("fascia", "tibialis_posterior_muscle"), MC("proximal", gap=5), m(265), note="this fascia has no mesh of its own: point on the surface of tibialis posterior it covers (rule-based)")] + [
  R("i", f"Base of the distal phalanx, {TOE[n]}, plantar surface", PHF("distal", n), FB(sb=FDIST, tb=BSE), m(265, 287), part=q323("flexor_digitorum_longus", "i") if n == 2 else None) for n in (2, 3, 4, 5)]}
TPN = "zan_tibialis_posterior_muscle"
def TPI(sm=None):   # the foot ends of tibialis posterior; the tendon's own record repeats them from the muscle's mesh
    k = {"sm": [TPN]} if sm else {}
    rows = [
      R("i", "Navicular tuberosity (main tendon)", TAR("navicular"), {**BC("distal", gap=10), **k}, m(266, 292) + ["olewnik2019tp", "park2021tp"], part=TP + "insertion_navicular_tuberosity"),
      R("i", "Medial cuneiform (main tendon)", TAR("cuneiform_medial"), {**BC("distal", gap=10), **k}, m(266, 292) + ["olewnik2019tp", "park2021tp"], part=TP + "insertion_medial_cuneiform"),
      R("i", "Intermediate cuneiform (accessory band)", TAR("cuneiform_intermediate"), FB(**k), m(266, 292) + ["olewnik2019tp"], part=TP + "insertion_intermediate_cuneiform", var=True),
      R("i", "Lateral cuneiform (accessory band)", TAR("cuneiform_lateral"), FB(**k), m(266, 292) + ["olewnik2019tp"], part=TP + "insertion_lateral_cuneiform", var=True),
      R("i", "Cuboid (slip)", TAR("cuboid"), FB(**k), m(266, 292), part=TP + "insertion_cuboid")] + [
      R("i", f"Base of the {ORD[n]} metatarsal (accessory band)", MT(n), FB(tb=BSE, **k), m(266, 292) + ["olewnik2019tp"], part=TP + f"insertion_metatarsal_{n}_base", var=True) for n in (2, 3, 4)] + [
      R("i", "Base of the fifth metatarsal (accessory band)", MT(5), FB(tb=BSE, **k), m(266, 292) + ["olewnik2019tp", "bloome2003"], part=TP + "insertion_metatarsal_5_base", var=True, note="Bloome 2003: in 7 of 11 feet"),
      R("i", "Sustentaculum tali (posterior band)", TAR("calcaneus"), FB(**k), m(266, 292) + ["bothe2026"], part=TP + "insertion_sustentaculum_tali_ramus_sustentacularis"),
      R("i", "Slip to the plantar calcaneonavicular (spring) ligament", MS("ligament", "plantar_calcaneonavicular_ligament"), FS(**k), ["bloome2003"], part=TP + "slip_spring_ligament", var=True, note="Bloome 2003: in 4 of 11 feet"),
      R("i", "Slip to flexor hallucis brevis", MS("tendon", "flexor_hallucis_brevis"), FS(**k), ["bloome2003"] + m(289), part=TP + "slip_flexor_hallucis_brevis", var=True, note="Bloome 2003: in 9 of 11 feet; Mannan gives it as an origin of flexor hallucis brevis"),
      R("i", "Slip to the tendon of fibularis longus", MS("tendon", "fibularis_longus"), FS(**k), ["bloome2003"], part=TP + "slip_fibularis_longus", var=True, note="Bloome 2003: in 4 of 11 feet"),
      R("i", "Slip to abductor hallucis", MS("tendon", "abductor_hallucis"), FS(**k), ["bloome2003"], part=TP + "slip_abductor_hallucis", var=True, note="Bloome 2003: in 5 of 11 feet")]
    if sm:
        for r in rows:
            r.pop("part", None)
    return rows
S["tibialis_posterior"] = {"note": "Mannan pp. 266 and 292: mainly the navicular tuberosity, with slips to the sustentaculum tali, the three cuneiforms, the cuboid and the bases of metatarsals 2-5. Olewnik 2019 (80 limbs) types I-IV and Park 2021 (118 feet): the number of bands varies; the main tendon always reaches the navicular and medial cuneiform.",
 "rows": [
  R("o", "Upper two-thirds of the posterior surface of the tibia, lateral part, below the soleal line", B("tibia"), part=q323("tibialis_posterior", "o"), src=m(266)),
  R("o", "Interosseous membrane of the leg, posterior surface except the lowest part", IOM, MC("proximal", gap=10), m(266) + ["siwek2025"]),
  R("o", "Posterior surface of the fibula, in front of the medial crest", B("fibula"), BC("proximal", gap=5), m(266)),
  R("o", "Deep transverse fascia of the leg", DTF, MC("proximal", gap=5), m(266)),
  R("o", "Intermuscular septa on both sides", {"k": "fascia"}, None, m(266), note="these septa have no mesh on this page: listed, not drawn"),
 ] + TPI()}
NACH = "the point is where the calcaneal tendon's own mesh meets the bone"
for k_, lab_, fac_ in (("gastrocnemius", "Calcaneus, middle of the posterior surface (through the calcaneal tendon)", "Ballal 2014: the medial head's fibres to the whole inferior facet, the lateral head's to the lateral part of the middle facet"),
                       ("soleus", "Calcaneus, middle of the posterior surface (through the calcaneal tendon)", "Ballal 2014: the soleus fibres to the medial part of the middle facet")):
    S[k_]["rows"][-1] = R("i", lab_, TAR("calcaneus"), FB(sm=["calcaneal_tendon"]), m(263, 264) + ["ballal2014"], part=q323(k_, "i"), note=NACH + ". " + fac_)

# ---------------- foot muscles
S["extensor_digitorum_brevis"] = {"note": "Mannan p. 273. The medial slip, to the great toe, is extensor hallucis brevis (its own record).",
 "rows": [
  R("o", "Calcaneus, front part of the upper and lateral surfaces", TAR("calcaneus"), FB(sb=HEEL), m(273), part=q323("extensor_digitorum_brevis", "o")),
  R("o", "Stem of the inferior extensor retinaculum", MS("retinaculum", "peroneal_retinaculum", "superior_fibular_retinaculum"), FS(sb=HEEL), m(273)),
  R("o", "Interosseous talocalcaneal ligament", MS("ligament", "talocalcaneal_interosseous_ligament"), FS(sb=HEEL), m(273))] + [
  R("i", f"Lateral side of the extensor digitorum longus tendon of the {TOE[n]} (dorsal digital expansion)", TEDL, FS(comp={"by": "x", "n": 5 - n, "of": 3}, sb=TOEEND, tcomp=TT(n)), m(273), part=q323("extensor_digitorum_brevis", "i") if n == 2 else None) for n in (2, 3, 4)]}
S["extensor_hallucis_brevis"] = {"note": "Mannan p. 273: the medial slip of extensor digitorum brevis, with the same origin.",
 "rows": [
  R("o", "Calcaneus, front part of the upper surface", TAR("calcaneus"), FB(sb=HEEL), m(273), part=q323("extensor_hallucis_brevis", "o")),
  R("o", "Stem of the inferior extensor retinaculum", MS("retinaculum", "peroneal_retinaculum", "superior_fibular_retinaculum"), FS(sb=HEEL), m(273)),
  R("o", "Interosseous talocalcaneal ligament", MS("ligament", "talocalcaneal_interosseous_ligament"), FS(sb=HEEL), m(273)),
  R("i", "Base of the proximal phalanx of the great toe, dorsal surface", PHF("proximal", 1), FB(tb=BSE), m(273), part=q323("extensor_hallucis_brevis", "i")),
 ]}
S["abductor_hallucis"] = {"note": "Mannan p. 281.",
 "rows": [
  R("o", "Medial tubercle of the calcaneus", TAR("calcaneus"), FB(sb=HEEL, tb=MEDH), m(281), part=q323("abductor_hallucis", "o")),
  R("o", "Flexor retinaculum of the ankle", FRA, FS(sb=HEEL), m(270, 281)),
  R("o", "Plantar aponeurosis", PLA, FS(sb={"z": [0, 0.5]}), m(281) + ["mizuno2024"], st="contested", note="Mannan: an origin; Mizuno 2024 (100 feet): from the central band in 28 % only"),
  R("o", "Medial intermuscular septum of the sole", {"k": "fascia"}, None, m(281), note=NSEP),
  R("i", "Base of the proximal phalanx of the great toe, medial side", PHF("proximal", 1), FB(tb=BSE), m(281), part=q323("abductor_hallucis", "i")),
 ]}
S["abductor_digiti_minimi_foot"] = {"note": "Mannan p. 283.",
 "rows": [
  R("o", "Lateral tubercle of the calcaneus", TAR("calcaneus"), FB(sb=HEEL, tb={**HEEL, **LATH}), m(283), part=q323("abductor_digiti_minimi_foot", "o")),
  R("o", "Medial tubercle of the calcaneus and the bone between the tubercles", TAR("calcaneus"), FB(sb=HEEL, tb={**HEEL, **MEDH}), m(283)),
  R("o", "Plantar aponeurosis", PLA, FS(sb={"z": [0, 0.5]}), m(283)),
  R("o", "Lateral intermuscular septum of the sole", {"k": "fascia"}, None, m(283), note=NSEP),
  R("i", "Base of the proximal phalanx of the little toe, lateral side", PHF("proximal", 5), FB(tb=BSE), m(283), part=q323("abductor_digiti_minimi_foot", "i")),
 ]}
S["flexor_digitorum_brevis"] = {"note": "Mannan p. 283: four tendons, each splitting into two slips to the sides of the middle phalanx.",
 "rows": [
  R("o", "Medial tubercle of the calcaneus", TAR("calcaneus"), FB(sb=HEEL, tb={**HEEL, **MEDH}), m(283), part=q323("flexor_digitorum_brevis", "o")),
  R("o", "Plantar aponeurosis, central part", PLA, FS(sb={"z": [0, 0.5]}), m(283)),
  R("o", "Medial and lateral intermuscular septa of the sole", {"k": "fascia"}, None, m(283), note=NSEP)] + [
  R("i", f"Middle phalanx of the {TOE[n]}, both sides (two slips)", PHF("middle", n), FB(sb=TOEEND), m(283), part=q323("flexor_digitorum_brevis", "i") if n == 2 else None) for n in (2, 3, 4, 5)]}
S["quadratus_plantae"] = {"note": "Mannan p. 286. Pretterklieber 2018 (100 feet): one head in 34 %, two in 57 %, three in 9 %.",
 "rows": [
  R("o", "Medial head: medial surface of the calcaneus", TAR("calcaneus"), FB(sb={**HEEL, **MEDH}, tb=MEDH), m(286) + ["pretterklieber2018", "athavale2012"], part=q323("quadratus_plantae", "o")),
  R("o", "Lateral head: plantar surface of the calcaneus, in front of the lateral tubercle", TAR("calcaneus"), FB(sb={**HEEL, **LATH}, tb=LATH), m(286) + ["pretterklieber2018"], note="Pretterklieber 2018: the lateral head was absent in 31 of 100 feet"),
  R("o", "Long plantar ligament", LPL, FS(), m(286) + ["pretterklieber2018"]),
  R("o", "Plantar calcaneocuboid (short plantar) ligament", MS("ligament", "plantar_calcaneocuboid_ligament"), FS(), ["pretterklieber2018"], note="medial head, in 80 % of feet"),
  R("o", "Variant: slip from the fascia of abductor digiti minimi", MS("fascia", "abductor_digiti_minimi_foot"), None, ["nayak2021"], part="quadratus_plantae.accessory_slip_from_adm_fascia", var=True, note="a single case; the slip has no mesh: listed, not drawn"),
  al(R("i", "Tendon of flexor digitorum longus, deep surface and lateral margin", TFDL, FS(sb=TOEEND), m(286) + ["sooriakumaran2005", "athavale2012", "beger2018"], part="quadratus_plantae.origin_calcaneus_insertion_fdl_tendon"), q323("quadratus_plantae", "i")),
  R("i", "Slips of flexor hallucis longus to the lesser toes", {"k": "tendon"}, None, ["hur2011", "beger2018"], st="contested", note="Hur 2011: in 96 % of 50 feet, Beger 2018: in all 20 feet; Mannan p. 286 gives the flexor digitorum longus tendon only. The slips have no mesh: listed, not drawn"),
 ]}
S["lumbricals_foot"] = {"item": {"g": "mus", "n": "Lumbricals of the foot", "rg": "lower_limb", "mesh": ["lumbrical_muscles_of_foot"]},
 "note": "Mannan p. 287. The page has a mesh for the first lumbrical only. Chakravarthi 2025 (150 limbs): the fourth was absent in 6 %. Oukouchi 1992 (25 feet): mainly into the dorsal aponeurosis, now and then the phalanx base.",
 "rows": [
  R("o", "First: medial side of the flexor digitorum longus tendon to the second toe", TFDL, FS(tb=FDIST), m(287))] + [
  R("o", f"{ORD[n].capitalize()}: adjacent sides of the flexor digitorum longus tendons to the {TOE[n]} and {TOE[n + 1]}", {"k": "tendon"}, None, m(287), note=NLUM) for n in (2, 3, 4)] + [
  R("i", "First: dorsal digital expansion of the second toe, medial side", TEDL, FS(sb=TOEEND, tcomp=TT(2)), m(287) + ["oukouchi1992"], note=NEXP),
  R("i", "First: base of the proximal phalanx of the second toe, medial side (partly)", PHF("proximal", 2), FB(tb=BSE), m(287) + ["oukouchi1992"])] + [
  R("i", f"{ORD[n].capitalize()}: dorsal digital expansion of the {TOE[n + 1]}, medial side", {"k": "aponeurosis"}, None, m(287) + ["oukouchi1992"], note=NLUM) for n in (2, 3, 4)]}
SES = BG("sesamoid_bones_of_foot", "phalanges_foot", "Sesamoid bones, great toe")
FHL_ = {"by": "x", "n": 1, "of": 2}; FHM_ = {"by": "x", "n": 2, "of": 2}
S["flexor_hallucis_brevis"] = {"note": "Mannan pp. 288-289. On this page the muscle's mesh starts beside the medial cuneiform, 9-14 mm short of the cuboid and lateral cuneiform, so those two origins are listed and not drawn.",
 "rows": [
  R("o", "Cuboid, plantar surface behind the peroneal groove", TAR("cuboid"), FB(sb=HEEL), m(288), part=q323("flexor_hallucis_brevis", "o")),
  R("o", "Lateral cuneiform, plantar surface", TAR("cuneiform_lateral"), FB(sb=HEEL), m(288)),
  R("o", "Tendon of tibialis posterior", MS("tendon", "tibialis_posterior_muscle"), FS(sb=HEEL), m(289) + ["bloome2003"]),
  R("i", "Medial part: base of the proximal phalanx of the great toe, medial side", PHF("proximal", 1), FB(comp=FHM_, tb=BSE), m(289), part=q323("flexor_hallucis_brevis", "i")),
  R("i", "Medial part: medial sesamoid, in its tendon", SES, FB(comp=FHM_, tb=MEDH), m(289)),
  R("i", "Lateral part: base of the proximal phalanx of the great toe, lateral side", PHF("proximal", 1), FB(comp=FHL_, tb=BSE), m(289)),
  R("i", "Lateral part: lateral sesamoid, in its tendon", SES, FB(comp=FHL_, tb=LATH), m(289) + ["owens2001"]),
 ]}
TRH, OBH = {"by": "z", "n": 1, "of": 2}, {"by": "z", "n": 2, "of": 2}
S["adductor_hallucis"] = {"note": "Mannan p. 290.",
 "rows": [
  R("o", f"Oblique head: base of the {ORD[n]} metatarsal", MT(n), FB(comp=OBH, tb=BSE), m(290), part=q323("adductor_hallucis", "o") if n == 3 else None) for n in (2, 3, 4)] + [
  R("o", "Oblique head: sheath of the fibularis longus tendon", PLSH, FS(comp=OBH), m(290)),
  R("o", "Transverse head: plantar metatarsophalangeal ligaments of toes 3-5", PPL, FS(comp=TRH, tb=LATH), m(290), note="one point for the three ligaments"),
  R("o", "Transverse head: deep transverse metatarsal ligaments", DTML, FS(comp=TRH), m(290)),
  R("i", "Base of the proximal phalanx of the great toe, lateral side", PHF("proximal", 1), FB(tb=BSE), m(290) + ["owens2001"], st="contested", part=q323("adductor_hallucis", "i"), note="Mannan: into the phalanx; Owens 2001 (42 feet): no separate adductor slip to the phalanx, only the insertion shared with the lateral part of flexor hallucis brevis"),
  R("i", "Lateral sesamoid, with the lateral part of flexor hallucis brevis", SES, FB(tb=LATH), ["owens2001"]),
 ]}
S["flexor_digiti_minimi_brevis_foot"] = {"note": "Mannan p. 289.",
 "rows": [
  R("o", "Base of the fifth metatarsal, plantar surface", MT(5), FB(tb=BSE), m(289), part=q323("flexor_digiti_minimi_brevis_foot", "o")),
  R("o", "Sheath of the fibularis longus tendon", PLSH, FS(sb=HEEL), m(289)),
  R("i", "Base of the proximal phalanx of the little toe, lateral side", PHF("proximal", 5), FB(tb=BSE), m(289), part=q323("flexor_digiti_minimi_brevis_foot", "i")),
  R("i", "Deep fibres (opponens digiti minimi, sometimes): lateral border of the distal half of the fifth metatarsal", MT(5), FB(sm=["opponens_digiti_minimi_foot"], tb={"z": [0.5, 1]}), m(289), var=True, note="point from the page's own opponens digiti minimi mesh"),
 ]}
def DI(n): return {"by": "x", "n": 5 - n, "of": 4}
def PI(n): return {"by": "x", "n": 4 - n, "of": 3}
DIT = {1: (2, "medial"), 2: (2, "lateral"), 3: (3, "lateral"), 4: (4, "lateral")}
S["dorsal_interossei_foot"] = {"note": "Mannan p. 278: each arises by two heads from the adjacent sides of two metatarsals. Oukouchi 1992 (25 feet): mainly into the phalanx bases, often with small slips to the dorsal aponeurosis.",
 "rows": [
  R("o", f"{ORD[n].capitalize()}: side of the {ORD[k]} metatarsal shaft", MT(k), FB(comp=DI(n)), m(278) + (["akita1999"] if n == 1 else []), part=q323("dorsal_interossei_foot", "o") if (n, k) == (1, 2) else None) for n in (1, 2, 3, 4) for k in (n, n + 1)] + [
  R("i", f"{ORD[n].capitalize()}: base of the proximal phalanx of the {TOE[DIT[n][0]]}, {DIT[n][1]} side", PHF("proximal", DIT[n][0]), FB(comp=DI(n), tb=BSE), m(278) + ["oukouchi1992"], part=q323("dorsal_interossei_foot", "i") if n == 1 else None) for n in (1, 2, 3, 4)] + [
  R("i", f"{ORD[n].capitalize()}: dorsal digital expansion of the {TOE[DIT[n][0]]} (partly)", TEDL, FS(comp=DI(n), sb=TOEEND, tcomp=TT(DIT[n][0])), m(278) + ["oukouchi1992"], note=NEXP) for n in (1, 2, 3, 4)]}
S["plantar_interossei"] = {"note": "Mannan p. 291. Oukouchi 1992 (25 feet): mainly into the phalanx bases, often with small slips to the dorsal aponeurosis.",
 "rows": [
  R("o", f"{ORD[n].capitalize()}: base and medial side of the shaft of the {ORD[n + 2]} metatarsal", MT(n + 2), FB(comp=PI(n)), m(291), part=q323("plantar_interossei", "o") if n == 1 else None) for n in (1, 2, 3)] + [
  R("i", f"{ORD[n].capitalize()}: base of the proximal phalanx of the {TOE[n + 2]}, medial side", PHF("proximal", n + 2), FB(comp=PI(n), tb=BSE), m(291) + ["oukouchi1992"], part=q323("plantar_interossei", "i") if n == 1 else None) for n in (1, 2, 3)] + [
  R("i", f"{ORD[n].capitalize()}: dorsal digital expansion of the {TOE[n + 2]} (partly)", TEDL, FS(comp=PI(n), sb=TOEEND, tcomp=TT(n + 2)), m(291) + ["oukouchi1992"], note=NEXP) for n in (1, 2, 3)]}

# ---------------- tendons
S["achilles_tendon"] = {"note": "Mannan pp. 263-264. Ballal 2014: the inferior facet of the calcaneus takes the medial gastrocnemius fibres, the middle facet the soleus (medial part) and the lateral gastrocnemius fibres (lateral part); the tendon mesh does not separate them.",
 "rows": [
  R("o", "Aponeurosis of gastrocnemius (both heads)", MS("aponeurosis", "gastrocnemius"), MC("proximal", gap=5), m(263, 264)),
  R("o", "Soleus, also joining the front of the tendon almost to the heel", MS("tendon", "soleus"), FS(), m(263, 264)),
  al(R("i", "Calcaneus, middle of the posterior surface", TAR("calcaneus"), BC("distal", gap=4), m(264) + ["ballal2014"], part="gastrocnemius.insertion_q323"), "soleus.insertion_q323"),
  R("i", "Continuous with the plantar aponeurosis round the heel", PLA, MC("distal", gap=5), ["ballal2014", "stecco2013pf"], st="contested", note="Ballal 2014: continuous in 3 of 12; Stecco 2013: linked through the paratenon and the heel's periosteum, not the tendon itself"),
 ]}
S["tibialis_posterior_tendon"] = {"note": "The same ends as the tibialis posterior muscle, whose mesh carries the tendon.", "rows": TPI(True)}
S["fibularis_tendon_complex"] = {"note": "The foot ends of fibularis brevis and longus, measured from the muscles' own meshes.",
 "rows": [
  R("i", "Fibularis brevis: tubercle on the lateral side of the base of the fifth metatarsal", MT(5), FB(sm=["fibularis_brevis"], tb=BSE), m(259) + ["marcus2026", "vandijk2020", "olewnik2020fb"], part="fibularis_brevis.insertion_q323"),
  al(R("i", "Fibularis longus: lateral side of the base of the first metatarsal", MT(1), FB(sm=["fibularis_longus"], tb=BSE), m(259, 292) + ["sakamoto2025pl"], part="fibularis_longus.insertion_first_metatarsal_base"), "fibularis_longus.insertion_q323"),
  R("i", "Fibularis longus: medial cuneiform, lateral side (type II)", TAR("cuneiform_medial"), FB(sm=["fibularis_longus"]), m(259, 292) + ["sakamoto2025pl"]),
 ]}
# ---------------- ligaments
def LG(*f, **k): return opt(BC(gap=4, frm=["=" + x for x in f]), **k)
S["deltoid_ligament"] = {"note": "Campbell 2014 (14 ankles) and Milner 1998: tibionavicular, tibiospring and deep posterior tibiotalar bands constant; tibiocalcaneal, superficial posterior tibiotalar and deep anterior tibiotalar bands variable. 'Origin' is the malleolar side, by convention.",
 "rows": [
  R("o", "Tibionavicular band: medial malleolus, 16 mm from the centre of the intercollicular groove", B("tibia"), LG("tibionavicular_ligament"), ["campbell2014", "milner1998"]),
  R("o", "Tibiocalcaneal band (variable): medial malleolus", B("tibia"), LG("tibiocalcaneal_ligament"), ["campbell2014", "milner1998"], var=True),
  R("o", "Deep posterior tibiotalar band: medial malleolus, 8 mm from the centre of the intercollicular groove", B("tibia"), LG("posterior_tibiotalar_ligament"), ["campbell2014", "milner1998"], part="deltoid_ligament.origin_q256"),
  R("i", "Tibionavicular band: navicular, 10 mm from its tuberosity", TAR("navicular"), LG("tibionavicular_ligament"), ["campbell2014", "milner1998"]),
  R("i", "Tibiospring band: plantar calcaneonavicular (spring) ligament", MS("ligament", "plantar_calcaneonavicular_ligament"), None, ["campbell2014", "milner1998"] + m(292), note="the band has no mesh: listed, not drawn"),
  R("i", "Tibiocalcaneal band (variable): sustentaculum tali", TAR("calcaneus"), LG("tibiocalcaneal_ligament"), ["gray_students4"], st="recalled-unverified", var=True),
  R("i", "Deep posterior tibiotalar band: medial side of the talus, 18 mm from its posteromedial tubercle", TAR("talus"), LG("posterior_tibiotalar_ligament"), ["campbell2014", "milner1998"], part="deltoid_ligament.insertion_q256"),
  R("i", "Superficial posterior and deep anterior tibiotalar bands (variable): talus", TAR("talus"), None, ["campbell2014", "milner1998"], var=True, note="these bands have no mesh: listed, not drawn"),
 ]}
S["lateral_ligament_complex_ankle"] = {"note": "Clanton 2014 and Burks 1994 measured the footprints. Inchai 2023: the anterior talofibular ligament has two bands in 57 % of 54 ankles. 'Origin' is the fibular side, by convention.",
 "rows": [
  R("o", "Anterior talofibular ligament: front border of the lateral malleolus, 14 mm from its tip", B("fibula"), LG("anterior_talofibular_ligament"), ["clanton2014", "burks1994", "inchai2023"]),
  R("o", "Calcaneofibular ligament: lateral malleolus, 5 mm from its tip", B("fibula"), LG("calcaneofibular_ligament"), ["clanton2014", "burks1994"], part="lateral_ligament_complex_ankle.origin_q256"),
  R("o", "Posterior talofibular ligament: digital fossa of the lateral malleolus", B("fibula"), LG("posterior_talofibular_ligament"), ["clanton2014", "burks1994"]),
  R("i", "Anterior talofibular ligament: talus, along the front of the lateral articular facet", TAR("talus"), LG("anterior_talofibular_ligament"), ["clanton2014", "burks1994", "inchai2023"]),
  R("i", "Calcaneofibular ligament: lateral surface of the calcaneus, 16 mm from the peroneal tubercle", TAR("calcaneus"), LG("calcaneofibular_ligament"), ["clanton2014", "burks1994"], part="lateral_ligament_complex_ankle.insertion_q256"),
  R("i", "Posterior talofibular ligament: talus, 13 mm from its posterolateral tubercle", TAR("talus"), LG("posterior_talofibular_ligament"), ["clanton2014", "burks1994"]),
 ]}
S["tibiofibular_syndesmosis"] = {"note": "Hermans 2010: four ligaments (anterior, posterior, transverse, interosseous); Williams 2015 (16 ankles) measured three of them. 'Origin' is the tibial side, by convention.",
 "rows": [
  R("o", "Anterior tibiofibular ligament: tibia, 9 mm above and medial to the anterolateral corner of the plafond", B("tibia"), LG("anterior_tibiofibular_ligament"), ["williams2015", "hermans2010"]),
  R("o", "Posterior tibiofibular ligament: posterolateral tubercle of the tibia, 8 mm from the corner of the plafond", B("tibia"), LG("posterior_tibiofibular_ligament"), ["williams2015", "hermans2010"]),
  R("o", "Transverse tibiofibular ligament: posterior margin of the lower end of the tibia", B("tibia"), LG("transverse_tibiofibular_ligament"), ["gray_students4"], st="recalled-unverified", part="tibiofibular_syndesmosis.origin_q256", note="Hermans 2010 (abstract) names the ligament, not its attachments"),
  R("i", "Anterior tibiofibular ligament: fibula, 31 mm above and in front of the tip of the malleolus", B("fibula"), LG("anterior_tibiofibular_ligament"), ["williams2015", "hermans2010"], part="tibiofibular_syndesmosis.insertion_q256"),
  R("i", "Posterior tibiofibular ligament: medial border of the peroneal groove of the fibula, 26 mm above the tip", B("fibula"), LG("posterior_tibiofibular_ligament"), ["williams2015", "hermans2010"]),
  R("i", "Transverse tibiofibular ligament: back of the lateral malleolus", B("fibula"), LG("transverse_tibiofibular_ligament"), ["gray_students4"], st="recalled-unverified"),
  R("i", "Interosseous tibiofibular ligament: between the two bones, continuing the interosseous membrane", {"k": "ligament"}, None, ["williams2015", "hermans2010"], note="Williams 2015: it ends 9 mm above the plafond. No mesh on this page: listed, not drawn"),
 ]}
def SMB(n, **k): return FB(sm=[n], **k)
S["plantar_ligament_complex"] = {"note": "Mannan p. 292. The record holds the spring ligament and the calcaneonavicular part of the bifurcate ligament; the long and short plantar ligaments are measured from their own meshes. 'Origin' is the heel side, by convention. Mason 2020: the long plantar ligament blends with a ligament joining the bases of metatarsals 2-5.",
 "rows": [
  R("o", "Spring (plantar calcaneonavicular) ligament: front margin of the sustentaculum tali", TAR("calcaneus"), LG("plantar_calcaneonavicular_ligament"), m(292) + ["taniguchi2003"]),
  R("o", "Long plantar ligament: plantar surface of the calcaneus, in front of the tubercles", TAR("calcaneus"), SMB("long_plantar_ligament"), m(292) + ["edama2021lpl"], part="plantar_ligament_complex.origin_q256"),
  R("o", "Short plantar (plantar calcaneocuboid) ligament: anterior tubercle of the calcaneus", TAR("calcaneus"), SMB("plantar_calcaneocuboid_ligament"), ["edama2021lpl"]),
  R("o", "Bifurcate ligament, calcaneonavicular part: front of the upper surface of the calcaneus", TAR("calcaneus"), LG("calcaneonavicular_ligament"), ["gray_students4"], st="recalled-unverified"),
  R("i", "Spring ligament: plantar surface of the navicular", TAR("navicular"), LG("plantar_calcaneonavicular_ligament"), m(292) + ["taniguchi2003"]),
  R("i", "Spring ligament: medial margin blends with the deltoid ligament", MS("ligament", "tibiocalcaneal_ligament"), opt(MC(gap=5), **{"from": ["=plantar_calcaneonavicular_ligament"]}), m(292)),
  R("i", "Long plantar ligament: ridge of the cuboid behind the peroneal groove (deep fibres)", TAR("cuboid"), SMB("long_plantar_ligament"), m(292) + ["edama2021lpl"])] + [
  R("i", f"Long plantar ligament: base of the {ORD[n]} metatarsal (superficial fibres)", MT(n), SMB("long_plantar_ligament", tb=BSE), m(292) + ["edama2021lpl", "mason2020"], part="plantar_ligament_complex.insertion_q256" if n == 2 else None) for n in (2, 3, 4)] + [
  R("i", "Short plantar ligament: plantar surface of the cuboid, behind the ridge", TAR("cuboid"), SMB("plantar_calcaneocuboid_ligament"), ["edama2021lpl"]),
  R("i", "Bifurcate ligament, calcaneonavicular part: lateral side of the navicular", TAR("navicular"), LG("calcaneonavicular_ligament"), ["gray_students4"], st="recalled-unverified"),
 ]}
# ---------------- fasciae, retinacula, membrane
S["plantar_aponeurosis"] = {"note": "Mannan pp. 280-281. 'Origin' is the heel side, by convention. Stecco 2013: continues on both sides into the fasciae of abductor hallucis and abductor digiti minimi.",
 "rows": [
  R("o", "Central part: medial tubercle of the calcaneus", TAR("calcaneus"), FB(tb={**HEEL, **MEDH}), m(280) + ["mizuno2024"], part="plantar_aponeurosis.origin_q256"),
  R("o", "Lateral part: lateral tubercle of the calcaneus", TAR("calcaneus"), FB(tb={**HEEL, **LATH}), m(281)),
  R("o", "Medial part: flexor retinaculum of the ankle (continuous behind)", FRA, FS(), m(270, 281)),
  R("i", "Lateral part: base of the fifth metatarsal", MT(5), FB(tb=BSE), m(281) + ["vandijk2020"]),
  R("i", "Deep layer of the five processes: plantar plates of the metatarsophalangeal joints", PPL, FS(), ["deland1995"]),
  R("i", "Deep layer of the five processes: deep transverse metatarsal ligaments", DTML, FS(), m(281)),
  R("i", "Deep layer of the five processes: fibrous flexor sheaths of the toes", {"k": "fascia"}, None, m(281), note="the sheaths have no mesh on this page: listed, not drawn"),
  R("i", "Proximal phalanges of toes 2-5, through the plantar plates", {"k": "bone", "bone": [f"proximal_phalanx_of_{ORD[n]}_finger_of_foot" for n in (2, 3, 4, 5)], "grp": "phalanges_foot", "tn": "Proximal phalanges, toes 2-5"}, FB(), ["deland1995"], part="plantar_aponeurosis.insertion_q256", note="Deland 1995 studied the lesser toes"),
  R("i", "Superficial layer: skin at the roots of the toes", {"k": "fascia"}, None, m(281), note="a skin attachment: listed, not drawn"),
  R("i", "Medial and lateral intermuscular septa of the sole", {"k": "fascia"}, None, m(281), note=NSEP),
  R("i", "Deep fascia of the back of the foot, round the lateral border", CF, FS(sb={"z": [0.35, 1], "x": [0.7, 1]}, tb={"x": [0.7, 1]}), m(272, 281)),
 ]}
def CFX(z=None, gap=5): return MC(z, frm=["=crural_fascia"], gap=gap)
S["crural_fascia"] = {"note": "Mannan pp. 254-255 and 262. A fascia has no true origin or insertion: 'origin' is the upper side, by convention.",
 "rows": [
  R("o", "Popliteal fascia (continuous behind the knee)", MS("fascia", "popliteal_fascia"), CFX("proximal"), m(244, 254)),
  R("o", "Patella and patellar ligament, and the bony points round the knee", B("patella"), opt(BC("proximal", frm=["=crural_fascia"], gap=4)), m(254)),
  R("i", "Front (shin) and medial border of the tibia", B("tibia"), opt(BC(frm=["=crural_fascia"], gap=4), tr=[0.4, 0.6]), m(254, 262), part="crural_fascia.origin_q256", note=NMID),
  R("i", "Anterior border of the fibula, through the anterior crural septum", ASEP, opt(CFX(), tb={"y": [0.35, 0.65]}), m(254, 255), note=NMID),
  R("i", "Posterior border of the fibula, through the posterior crural septum", PSEP, opt(CFX(), tb={"y": [0.35, 0.65]}), m(254, 255), part="crural_fascia.insertion_q256", note=NMID),
  R("i", "Flexor retinaculum of the ankle (its thickened lower medial part)", FRA, CFX("distal"), m(262, 270)),
  R("i", "Superior peroneal retinaculum (its thickened lower lateral part)", {"k": "retinaculum"}, None, m(262), note="no mesh of this retinaculum on this page: listed, not drawn"),
  R("i", "Superior extensor retinaculum", MS("retinaculum", "superior_extensor_retinaculum_of_ankle"), CFX(), m(255)),
  R("i", "Inferior extensor retinaculum and the deep fascia of the foot", MS("retinaculum", "inferior_extensor_retinaculum_of_ankle"), CFX(), m(255, 272)),
 ]}
S["popliteal_fascia"] = {"note": "Mannan pp. 204, 244 and 254: the thickened roof of the popliteal fossa. 'Origin' is the upper side, by convention.",
 "rows": [
  R("o", "Fascia lata (continuous above)", MS("fascia", "fascia_lata"), MC("proximal", gap=5), m(204, 244), part="popliteal_fascia.origin_q256"),
  R("i", "Crural fascia (continuous below)", CF, MC("distal", gap=5), m(204, 244, 254), part="popliteal_fascia.insertion_q256"),
 ]}
S["interosseous_membrane_leg"] = {"add_mesh": {"l": ["interosseous_membrane_of_leg"]},
 "note": "Morley 2019 describes two layers. Siwek 2025 (222 fetuses): it gives attachment to tibialis anterior, extensor digitorum longus, fibularis tertius, tibialis posterior and flexor hallucis longus. Tibia given as 'origin', fibula as 'insertion', by convention.",
 "rows": [
  R("o", "Interosseous (lateral) border of the tibia", B("tibia"), opt(BC(gap=4), tr=[0.4, 0.6]), ["gray_students4"], st="recalled-unverified", part="interosseous_membrane_leg.origin_q256", note=NMID),
  R("i", "Interosseous border of the fibula", B("fibula"), opt(BC(gap=4), tr=[0.4, 0.6]), ["gray_students4"], st="recalled-unverified", part="interosseous_membrane_leg.insertion_q256", note=NMID),
  R("i", "Interosseous tibiofibular ligament (its lower expansion)", {"k": "ligament"}, None, ["williams2015"], note="no mesh on this page: listed, not drawn"),
 ]}
S["flexor_retinaculum_ankle"] = {"add_mesh": {"l": ["flexor_retinaculum_of_ankle"]},
 "note": "Mannan pp. 262, 270 and 281. Tuan 2026 measured the malleolus-calcaneus axis (66.3 mm). 'Origin' is the malleolar side, by convention.",
 "rows": [
  R("o", "Posterior margin of the medial malleolus", B("tibia"), BC(gap=4), m(270) + ["tuan2026"], part="flexor_retinaculum_ankle.origin_q256"),
  R("o", "Crural fascia (continuous above)", CF, MC("proximal", gap=5), m(262, 270)),
  R("o", "Deep transverse fascia of the leg (continuous above)", DTF, MC("proximal", gap=5), m(270)),
  R("i", "Medial margin of the medial tubercle of the calcaneus", TAR("calcaneus"), BC(gap=4), m(270) + ["tuan2026"], part="flexor_retinaculum_ankle.insertion_q256"),
  R("i", "Plantar aponeurosis (continuous below)", PLA, FS(), m(270, 281)),
  R("i", "Abductor hallucis (arises from it)", MS("tendon", "abductor_hallucis"), FS(), m(270, 281)),
  R("i", "Septa to the bony ridges between the tendon grooves", B("tibia"), None, m(270), note="the septa have no mesh: listed, not drawn"),
 ]}
S["peroneal_retinaculum"] = {"add_mesh": {"l": ["superior_fibular_retinaculum"]},
 "note": "Superior peroneal (fibular) retinaculum. Dangintawat 2019 (109 legs): a double band in 56.88 %, to the posterior intermuscular septum and the calcaneus. On this page the mesh of this name lies over the back of the foot, in the shape of the inferior extensor retinaculum, so only its calcaneal end is drawn from it.",
 "rows": [
  R("o", "Fibrocartilaginous ridge of the lateral malleolus", B("fibula"), src=["dangintawat2019"], part="peroneal_retinaculum.origin_q256"),
  R("o", "Crural fascia (it is a thickening of it)", {"k": "fascia"}, None, m(262), note="the mesh of this name does not lie behind the malleolus on this page: listed, not drawn"),
  R("i", "Lateral surface of the calcaneus", TAR("calcaneus"), BC(gap=4), ["dangintawat2019", "vosoughi2021"], part="peroneal_retinaculum.insertion_q256"),
  R("i", "Posterior intermuscular septum and the fascia of the deep posterior compartment", PSEP, FS(), ["dangintawat2019", "athavale2011", "vosoughi2021"]),
  R("i", "Sheath of the calcaneal tendon", MS("tendon", "calcaneal_tendon"), FS(), ["vosoughi2021"]),
 ]}
S["extensor_retinaculum_ankle_superior"] = {"item": {"g": "fas", "n": "Superior extensor retinaculum (ankle)", "rg": "ankle_foot", "mesh": ["superior_extensor_retinaculum_of_ankle"]},
 "note": "Mannan p. 255. Fibula given as 'origin', tibia as 'insertion', by convention.",
 "rows": [
  R("o", "Anterior border of the fibula, just above the ankle", B("fibula"), BC(gap=4), m(255)),
  R("o", "Crural fascia (it is a thickening of it)", CF, FS(), m(255)),
  R("i", "Anterior border of the tibia, just above the ankle", B("tibia"), BC(gap=4), m(255)),
 ]}
S["extensor_retinaculum_ankle_inferior"] = {"item": {"g": "fas", "n": "Inferior extensor retinaculum (ankle)", "rg": "ankle_foot", "mesh": ["inferior_extensor_retinaculum_of_ankle"]},
 "note": "CONTESTED shape: Mannan p. 272 describes a Y; Dalmau-Pastor 2018 found an X, with an extra oblique superolateral band, in 17 of 21 ankles (81 %). The mesh of this name holds only the upper band across the ankle; the lower sheet is named superior fibular retinaculum on this page.",
 "rows": [
  R("o", "Stem: front part of the upper surface of the calcaneus", TAR("calcaneus"), BC(gap=4), m(272)),
  R("i", "Upper band: anterior margin of the medial malleolus", B("tibia"), FB(sb=MEDH, tb={"y": [0, 0.1], "x": [0, 0.5]}), m(272)),
  R("i", "Lower band: medial side of the foot, blending with the deep fascia and the plantar aponeurosis", {"k": "fascia"}, None, m(272), note="this band is not in the mesh of this name: listed, not drawn"),
  R("i", "Oblique superolateral band", {"k": "fascia"}, None, ["dalmau2018"], st="contested", var=True, note="in 81 % of 21 ankles (Dalmau-Pastor 2018); not described by Mannan. No mesh: listed, not drawn"),
 ]}
# ======================================================================================================================
# Q566: ankle retinacula by what their meshes are; hip, thigh, pelvic floor, knee ligaments.  Mannan's pages read and the papers' PubMed
# abstracts opened in this round.  New structures are appended after the Q558 ones (the verifier slices by order).
# ======================================================================================================================
def J7(t, doi, pmid, v="abstract only, opened on PubMed in Q566"):
    return {"t": t, "doi": doi, "pmid": pmid, "k": "journal", "v": v}
SRC.update({
 "zeng2022": J7("Zeng Z et al. 2022, BMC Musculoskelet Disord 23 (inferior extensor retinaculum, 23 ankles)", "10.1186/s12891-021-04932-z", "34983476", "full text read in Q566"),
 "abuhijleh2007": J7("Abu-Hijleh MF, Harris PF 2007, Clin Anat 20 (deep fascia on the dorsum of the ankle and foot, 14 limbs)", "10.1002/ca.20298", "16944522"),
 "schilders2017": J7("Schilders E et al. 2017, Knee Surg Sports Traumatol Arthrosc 25(12):3969-3977 (pyramidalis - anterior pubic ligament - adductor longus complex, 7 cadavers)", "10.1007/s00167-017-4688-2", "28866812"),
 "nortonold2013": J7("Norton-Old KJ et al. 2013, Clin Anat 26(4):522-30 (proximal adductor longus, 20 limbs)", "10.1002/ca.22116", "23553712"),
 "davis2012": J7("Davis JA et al. 2012, Br J Sports Med 46(12):871-6 (proximal tendons of adductor longus, adductor brevis and gracilis, 10 cadavers)", "10.1136/bjsports-2011-090044", "22006933"),
 "perrone2021": J7("Perrone GS et al. 2021, Arthrosc Sports Med Rehabil 3(1):e227-e232 (adductor longus footprint, 10 sides)", "10.1016/j.asmr.2020.09.015", "33615269"),
 "obey2016": J7("Obey MR et al. 2016, Orthop J Sports Med 4(1) (adductor magnus origin, 11 hemipelves)", "10.1177/2325967115625055", "26798764"),
 "broski2016": J7("Broski SM et al. 2016, Skeletal Radiol 45(2):213-9 (ischial tendon of adductor magnus, 76 sides)", "10.1007/s00256-015-2291-5", "26554947"),
 "tubbs2007vam": J7("Tubbs RS et al. 2007, Surg Radiol Anat 29(7):569-73 (vastoadductor membrane, 16 cadavers)", "10.1007/s00276-007-0230-4", "17618402"),
 "kim2021pect": J7("Kim H et al. 2021, Anat Sci Int 96(3):481-484 (pectineus, case report)", "10.1007/s12565-020-00593-5", "33400248"),
 "gudena2015": J7("Gudena R et al. 2015, Hip Int 25(5):424-7 (obturator externus, 18 hips)", "10.5301/hipint.5000249", "25952918"),
 "tsutsumi2025": J7("Tsutsumi M et al. 2025, JB JS Open Access 10(1) (muscles on the hip joint capsule, 8 hips)", "10.2106/JBJS.OA.24.00153", "40094078"),
 "tsutsumi2020": J7("Tsutsumi M et al. 2020, J Anat 236(5):946-953 (iliofemoral ligament and the hip capsule, 14 hips)", "10.1111/joa.13140", "31867743"),
 "tsutsumi2019": J7("Tsutsumi M et al. 2019, J Bone Joint Surg Am 101(17):1554-1562 (capsular attachment on the acetabulum, 15 hips)", "10.2106/JBJS.19.00034", "31483398"),
 "aung2001": J7("Aung HH et al. 2001, Anat Rec 263(1):41-52 (obturator internus, gemelli and quadratus femoris, 101 pelvic halves)", "10.1002/ar.1075", "11331970"),
 "windisch2007": J7("Windisch G et al. 2007, Surg Radiol Anat 29(1):37-45 (piriformis, 112 specimens)", "10.1007/s00276-006-0169-x", "17216293"),
 "solomon2010": J7("Solomon LB et al. 2010, J Bone Joint Surg Br 92(9):1317-24 (piriformis and the obturators, 20 hips)", "10.1302/0301-620X.92B9.23893", "20798456"),
 "pine2011": J7("Pine J et al. 2011, Clin Anat 24(1):70-6 (piriformis and obturator internus tendons, 29 femora)", "10.1002/ca.21053", "21154643"),
 "flack2014": J7("Flack NA et al. 2014, Clin Anat 27(2):241-53 (hip abductors, 12 cadavers)", "10.1002/ca.22248", "23625344"),
 "tatu2001": J7("Tatu L et al. 2001, Surg Radiol Anat 23(6):371-4 (femoral part of iliopsoas)", "10.1007/s00276-001-0371-9", "11963618"),
 "polster2008": J7("Polster JM et al. 2008, Skeletal Radiol 37(1):55-8 (iliopsoas tendon complex)", "10.1007/s00256-007-0393-4", "17938916"),
 "philippon2014": J7("Philippon MJ et al. 2014, Am J Sports Med 42(4):807-11 (iliopsoas tendon, 53 hemipelves)", "10.1177/0363546513518414", "24451113"),
 "tubbs2006rf": J7("Tubbs RS et al. 2006, Folia Morphol (Warsz) 65(4):377-80 (third head of rectus femoris, 96 sides)", None, "17171618"),
 "gursoy2024": J7("Gursoy S et al. 2024, Am J Sports Med 52(7):1753-1764 (indirect head of rectus femoris)", "10.1177/03635465241251824", "38761016"),
 "grob2016": J7("Grob K et al. 2016, Clin Anat 29(2):256-63 (tensor of the vastus intermedius, 26 limbs)", "10.1002/ca.22680", "26732825"),
 "waligora2009": J7("Waligora AC et al. 2009, Clin Orthop Relat Res 467(12):3297-306 (quadriceps tendon, 20 limbs)", "10.1007/s11999-009-1052-y", "19690926"),
 "olewnik2023qt": J7("Olewnik L et al. 2023, Knee 40:292-304 (quadriceps tendon layers, 60 limbs)", "10.1016/j.knee.2022.11.005", "36549105"),
 "strauss2021": J7("Strauss MJ et al. 2021, Orthop J Sports Med 9(9) (quadriceps tendon, 18 knees)", "10.1177/23259671211037305", "34541017"),
 "sato2012": J7("Sato K et al. 2012, J Orthop Sci 17(5):614-8 (proximal hamstring origins, 28 hips)", "10.1007/s00776-012-0243-7", "22669443"),
 "feucht2015": J7("Feucht MJ et al. 2015, Knee Surg Sports Traumatol Arthrosc 23(9):2576-82 (proximal hamstring origin, 12 limbs)", "10.1007/s00167-014-3124-0", "24929658"),
 "perezbellmunt2015": J7("Perez-Bellmunt A et al. 2015, Man Ther 20(3):445-50 (retinaculum over the hamstring origin, 48 limbs)", "10.1016/j.math.2014.11.005", "25515332"),
 "kearney2004": J7("Kearney R et al. 2004, Obstet Gynecol 104(1):168-73 (levator ani origin-insertion pairs, review)", "10.1097/01.AOG.0000128906.61529.6b", "15229017"),
 "muro2023": J7("Muro S, Akita K 2023, Anat Sci Int 98(3):407-425 (pelvic floor and perineal muscles, review)", "10.1007/s12565-023-00717-7", "36961619", "full text read (PMC10256674) in Q566"),
 "baramee2020": J7("Baramee P et al. 2020, Anat Sci Int 95(1):47-53 (three slings of the female pelvic floor, 28 pelvic halves)", "10.1007/s12565-019-00492-4", "31165417"),
 "muro2024lac": J7("Muro S et al. 2024, Int Urogynecol J 35(12):2313-2322 (muscles between vagina and anal canal, 10 cadavers)", "10.1007/s00192-024-05851-y", "38995424"),
 "tansatit2013": J7("Tansatit T et al. 2013, Eur J Obstet Gynecol Reprod Biol 166(2):221-5 (pelvic organ support)", "10.1016/j.ejogrb.2012.10.038", "23218679"),
 "acland2008": J7("Acland RD 2008, Clin Anat 21(1):55-61 (inguinal ligament and its lateral attachments, 15 cadavers)", "10.1002/ca.20579", "18092366"),
 "hatem2024": J7("Hatem M et al. 2024, Acta Radiol 65(9):1080-1086 (ischiofemoral ligament, 72 hips)", "10.1177/02841851241263584", "39043148"),
 "telleria2011": J7("Telleria JJ et al. 2011, Arthroscopy 27(5):628-36 (hip capsular ligaments, 16 hips)", "10.1016/j.arthro.2011.01.007", "21663720"),
 "loukas2006stl": J7("Loukas M et al. 2006, Surg Radiol Anat 28(2):163-9 (sacrotuberous ligament, 100 sides)", "10.1007/s00276-006-0082-3", "16463079"),
 "aldabe2019": J7("Aldabe D et al. 2019, Clin Anat 32(3):396-407 (sacrotuberous ligament, systematic review)", "10.1002/ca.23328", "30592090"),
 "hanson1994": J7("Hanson P, Sonesson B 1994, Arch Phys Med Rehabil 75(11):1245-6 (iliolumbar ligament)", "10.1016/0003-9993(94)90013-2", "7979937"),
 "dabrowski2023": J7("Dabrowski K, Ciszek B 2023, Surg Radiol Anat 45(2):169-173 (iliolumbar ligament, 60 ligaments)", "10.1007/s00276-022-03070-y", "36592184"),
 "poolgoudzwaard2001": J7("Pool-Goudzwaard AL et al. 2001, J Anat 199(4):457-63 (sacroiliac part of the iliolumbar ligament, 17 cadavers)", "10.1046/j.1469-7580.2001.19940457.x", "11693306"),
 "siebold2015": J7("Siebold R et al. 2015, Knee Surg Sports Traumatol Arthrosc 23(11):3136-42 (tibial insertion of the anterior cruciate ligament, 20 knees)", "10.1007/s00167-014-3058-6", "24841941"),
 "tashiro2018": J7("Tashiro Y et al. 2018, Knee Surg Sports Traumatol Arthrosc 26(2):485-490 (tibial insertion of the anterior cruciate ligament, 50 knees)", "10.1007/s00167-017-4607-6", "28647841"),
 "sasaki2012": J7("Sasaki N et al. 2012, Arthroscopy 28(8):1135-46 (femoral insertion of the anterior cruciate ligament, 20 knees)", "10.1016/j.arthro.2011.12.021", "22440794"),
 "edwards2007": J7("Edwards A et al. 2007, Arthroscopy 23(3):284-90 (bundles of the posterior cruciate ligament, 39 knees)", "10.1016/j.arthro.2006.11.005", "17349472"),
 "lopes2008": J7("Lopes OV et al. 2008, J Bone Joint Surg Am 90(2):249-55 (femoral footprint of the posterior cruciate ligament, 20 knees)", "10.2106/JBJS.G.00448", "18245582"),
 "laprade2007med": J7("LaPrade RF et al. 2007, J Bone Joint Surg Am 89(9):2000-10 (medial part of the knee, 8 knees)", "10.2106/JBJS.F.01176", "17768198"),
 "maynard1996": J7("Maynard MJ et al. 1996, Am J Sports Med 24(3):311-6 (popliteofibular ligament, 20 knees)", "10.1177/036354659602400311", "8734881"),
 "olewnik2022pfl": J7("Olewnik L et al. 2022, Clin Anat 35(3):375-382 (popliteofibular ligament, 137 limbs)", "10.1002/ca.23842", "35119143"),
 "nelson2000": J7("Nelson EW, LaPrade RF 2000, Am J Sports Med 28(1):74-6 (anterior intermeniscal ligament, 50 knees)", "10.1177/03635465000280012401", "10653547"),
 "marcheix2009": J7("Marcheix PS et al. 2009, Surg Radiol Anat 31(5):331-4 (anterior intermeniscal ligament, 10 knees)", "10.1007/s00276-008-0447-x", "19234659"),
})
G4 = ["gray_students4"]; REC = "recalled-unverified"
def X(d, *frm): return {**d, "from": ["=" + f for f in frm]}        # these meshes of the record only
def SM(d, *ms): return {**d, "sm": list(ms)}                          # source meshes by name (tendon records)
FL = MS("fascia", "fascia_lata"); HIPC = {"k": "capsule", "mesh": ["ischiofemoral_ligament"]}
ILFC = {"k": "capsule", "mesh": ["descending_part_of_iliofemoral_ligament", "transverse_part_of_iliofemoral_ligament"]}
LSEP = MS("fascia", "lateral_femoral_intermuscular_septum", "lateral_intermuscular_septum"); MSEP = MS("fascia", "medial_femoral_intermuscular_septum", "medial_intermuscular_septum")
NCAP = "the hip capsule has no mesh of its own: the point is on the ligament that thickens it there (rule-based)"
NWEB = "muscle and target touch over a broad strip: the point marks the middle of it"
ND = ": listed, not drawn"
RETR, RETL, BAND = "peroneal_retinaculum", "superior_fibular_retinaculum", "inferior_extensor_retinaculum_of_ankle"

# ---------------- (A) ankle retinacula: the mesh labelled superior fibular retinaculum by the source is the inferior extensor retinaculum
S["peroneal_retinaculum"] = {"item": {"g": "fas", "n": "Superior fibular (peroneal) retinaculum", "rg": "ankle_foot", "mesh": []},
 "note": "No mesh of this retinaculum exists on this page, so nothing is drawn. The mesh the source labels 'Superior fibular retinaculum' never reaches the fibula (closest 6.5 mm) and is shown as the inferior extensor retinaculum. Dangintawat 2019 (109 legs): a double band in 56.88 %, to the posterior intermuscular septum and the calcaneus.",
 "rows": [
  R("o", "Fibrocartilaginous ridge of the lateral malleolus", B("fibula"), None, ["dangintawat2019"], note="no mesh of this retinaculum" + ND),
  R("o", "Crural fascia (it is a thickening of it)", {"k": "fascia"}, None, m(262), note="no mesh of this retinaculum" + ND),
  R("i", "Lateral surface of the calcaneus", TAR("calcaneus"), None, ["dangintawat2019", "vosoughi2021"], note="no mesh of this retinaculum" + ND),
  R("i", "Posterior intermuscular septum and the fascia of the deep posterior compartment", {"k": "fascia"}, None, ["dangintawat2019", "athavale2011", "vosoughi2021"], note="no mesh of this retinaculum" + ND),
  R("i", "Sheath of the calcaneal tendon", {"k": "tendon"}, None, ["vosoughi2021"], note="no mesh of this retinaculum" + ND),
 ]}
S["extensor_retinaculum_ankle_inferior"] = {"item": {"g": "fas", "n": "Inferior extensor retinaculum (ankle)", "rg": "ankle_foot", "mesh": [RETR, RETL, BAND]},
 "note": "CONTESTED shape: Mannan p. 272 describes a Y; Dalmau-Pastor 2018 found an X, with an extra oblique superolateral band, in 17 of 21 ankles (81 %); Abu-Hijleh 2007 a cross in 9 of 14 limbs and only a thickened node in 5. Two meshes: the Y-shaped sheet (the source labels it superior fibular retinaculum) and a band between the malleoli, whose identity the evidence does not decide.",
 "rows": [
  R("o", "Stem: calcaneus (front part of its upper surface; this mesh reaches its lateral surface)", TAR("calcaneus"), X(BC(gap=4), RETR, RETL), m(272) + ["zeng2022"], note="Zeng 2022 (23 ankles): the outer layer crosses the fibularis tendon sheath to the lateral calcaneus"),
  R("o", "Oblique superolateral band, to the lateral malleolus", B("fibula"), X(BC(gap=4), BAND), ["dalmau2018", "zeng2022"], st="contested", var=True, note="in 17 of 21 ankles (Dalmau-Pastor 2018) and 12 of 23 (Zeng 2022); not described by Mannan. The band drawn here may be this limb, or deep fascia between the two extensor retinacula"),
  R("i", "Upper limb: medial malleolus", B("tibia"), X(opt(BC(gap=4), tb={"y": [0, 0.15], "x": [0, 0.5]}), RETR, RETL), m(272)),
  R("i", "Lower limb: medial border of the foot, at the navicular and medial cuneiform", TAR("navicular"), X(BC(gap=4), RETR, RETL), m(272) + ["abuhijleh2007"], note="Mannan: to the medial side of the foot; Abu-Hijleh 2007: the deep fascia is attached along both borders of the foot"),
  R("i", "Lower limb: plantar aponeurosis (continuous with it)", PLA, X(MC(gap=5), RETR, RETL), m(272)),
  R("i", "Common tendon sheath of the fibularis muscles (crossed by the stem)", MS("fascia", "common_tendon_sheath_of_fibularis_muscles"), X(MC(gap=5), RETR, RETL), ["zeng2022"], note="the part over the tendons lies where the inferior fibular retinaculum is described as continuous with this one"),
  R("i", "Crural fascia (it is a thickening of it)", CF, X(MC(gap=5), RETR, RETL), m(255) + ["abuhijleh2007"]),
 ]}

# ---------------- (B) adductors
S["adductor_longus"] = {"note": "Mannan p. 213. Norton-Old 2013 (20 limbs): tendinous in front and muscular behind at the pubis, with secondary communications to neighbouring tissue.",
 "rows": [
  al(R("o", "Front of the body of the pubis, below the crest", B("hip_bone"), src=m(213) + ["perrone2021", "nortonold2013"], part=q323("adductor_longus", "o")), "adductor_longus.origin_pubic_footprint"),
  R("o", "Anterior pubic ligament (joining pyramidalis)", {"k": "ligament"}, None, ["schilders2017"], note="the anterior pubic ligament has no mesh on this page" + ND),
  R("o", "Conjoined tendons of adductor brevis and gracilis", MS("tendon", "gracilis", "adductor_brevis"), MC("proximal", gap=5), ["mathieu2024"], part="adductor_longus.conjoint_tendons_with_brevis_and_gracilis", note=NWEB),
  R("o", "Inguinal ligament (secondary communication)", MS("ligament", "inguinal_ligament"), MC("proximal", gap=5), ["nortonold2013"], note="found in most of 20 limbs, with others to the opposite rectus sheath and the capsule of the symphysis"),
  R("i", "Middle third of the linea aspera", B("femur"), opt(BC(gap=4), tr=[0.33, 0.62]), m(213), part=q323("adductor_longus", "i")),
  R("i", "Vastus medialis (its fibres arise from this tendon)", MS("tendon", "vastus_medialis"), MC("distal", gap=5), m(215), note=NWEB),
 ]}
S["adductor_brevis"] = {"note": "Mannan p. 242. Davis 2012 (10 cadavers): its proximal tendon and that of gracilis were fused in every specimen.",
 "rows": [
  R("o", "Front of the body and inferior ramus of the pubis", B("hip_bone"), src=m(242) + ["davis2012"], part=q323("adductor_brevis", "o")),
  R("o", "Inferior pubic (arcuate) ligament", MS("ligament", "arcuate_pubic_ligament"), MC("proximal", gap=5), ["mathieu2024"], part="adductor_brevis.origin_inferior_pubic_ligament"),
  R("o", "Common proximal tendon with gracilis", MS("tendon", "gracilis"), MC("proximal", gap=5), ["davis2012"]),
  R("i", "Line from the lesser trochanter to the linea aspera, and its upper part", B("femur"), opt(BC(gap=4), tr=[0.5, 0.76]), m(242), part=q323("adductor_brevis", "i")),
 ]}
AMD = [
  R("i", "Adductor tubercle of the femur (tendon of the ischial part)", B("femur"), opt(BC("distal", gap=5), tr=[0.03, 0.13], tb={"x": [0, 0.4]}), m(223), part=q323("adductor_magnus", "i")),
  R("i", "Medial collateral (tibial) ligament, its continuation to the tibia", MS("ligament", "tibial_collateral_ligament"), MC("distal", gap=5), m(242)),
  R("i", "Medial intermuscular septum and vastoadductor membrane", MSEP, opt(MC("distal", gap=5), zf=0.5), ["tubbs2007vam"], note="Tubbs 2007: the membrane comes from the medial septum and joins vastus medialis to adductor magnus in every limb; it has no mesh, the point is on the septum"),
  R("i", "Vastus medialis (its fibres arise from this tendon)", MS("tendon", "vastus_medialis"), MC("distal", gap=5), m(215), note=NWEB),
]
S["adductor_magnus"] = {"note": "Mannan pp. 222-223. The ischial tendon was present in all 11 hemipelves of Obey 2016, just medial to the common hamstring tendon.",
 "rows": [
  R("o", "Inferior ramus of the pubis and ramus of the ischium", B("hip_bone"), opt(BC("proximal", gap=4), tb={"y": [0, 0.2], "z": [0.5, 0.8]}), m(222), part=q323("adductor_magnus", "o")),
  R("o", "Ischial tuberosity, lower lateral part (ischial part)", B("hip_bone"), opt(BC("proximal", gap=4), tb={"y": [0, 0.12], "z": [0.2, 0.47]}), m(222) + ["obey2016", "broski2016"]),
  R("i", "Medial margin of the gluteal tuberosity", B("femur"), opt(BC(gap=4), tr=[0.66, 0.8]), m(223)),
  R("i", "Linea aspera", B("femur"), opt(BC(gap=4), tr=[0.33, 0.66]), m(223), note=NMID),
  R("i", "Upper part of the medial supracondylar ridge", B("femur"), opt(BC(gap=4), tr=[0.2, 0.33], tb={"x": [0, 0.6]}), m(223)),
 ] + [dict(r) for r in AMD]}
S["adductor_magnus_distal_tendon"] = {"note": "The tendon of the ischial part; measured from the lower end of the adductor magnus mesh.",
 "rows": [dict(r, pl=SM(r["pl"], "adductor_magnus")) for r in AMD]}
S["pectineus"] = {"note": "Mannan p. 213.",
 "rows": [
  R("o", "Pecten pubis and the superior ramus in front of it", B("hip_bone"), src=m(213), part=q323("pectineus", "o")),
  R("o", "Fascia covering it (pectineal fascia, the pubic part of the fascia lata)", FL, MC("proximal", gap=5), m(205, 213)),
  R("i", "Upper half of the line from the lesser trochanter to the linea aspera", B("femur"), src=m(213), part=q323("pectineus", "i")),
  R("i", "Variant: superficial layer into the tendon of adductor longus", MS("tendon", "adductor_longus"), MC("distal", gap=5), ["kim2021pect"], var=True, note="one cadaver, both sides"),
 ]}

# ---------------- short rotators and abductors
S["obturator_externus"] = {"note": "Mannan p. 237.",
 "rows": [
  R("o", "Body and rami of the pubis around the obturator foramen", B("hip_bone"), opt(BC(gap=4), tb={"z": [0.6, 1]}), m(237) + ["gudena2015"], part=q323("obturator_externus", "o")),
  R("o", "Body and ramus of the ischium around the obturator foramen", B("hip_bone"), opt(BC(gap=4), tb={"z": [0.3, 0.55], "y": [0, 0.22]}), m(237) + ["gudena2015"]),
  R("o", "Outer surface of the obturator membrane, medial two-thirds", MS("membrane", "obturator_membrane"), opt(MC(gap=5), tb={"x": [0, 0.67]}), m(237)),
  al(R("i", "Trochanteric fossa of the femur", B("femur"), src=m(237) + ["gudena2015", "assi2024"], part=q323("obturator_externus", "i")), "obturator_externus.insertion_proximal_femur_perpendicular"),
  R("i", "Hip joint capsule, lower back part (through its perimysium)", HIPC, MC(gap=5), ["tsutsumi2025"], note=NCAP),
 ]}
OIT = ["assi2024"]
S["obturator_internus"] = {"note": "Mannan p. 236. Assi 2024 (18 hips): both gemelli insert on its tendon, together the 'triceps' tendon of the hip.",
 "rows": [
  R("o", "Pelvic surface of the pubis: body and rami", B("hip_bone"), opt(BC(gap=4), tb={"z": [0.6, 1]}), m(236), part=q323("obturator_internus", "o")),
  R("o", "Pelvic surface of the ischium and ilium, behind and above the foramen", B("hip_bone"), opt(BC(gap=4), tb={"z": [0.25, 0.5], "y": [0.18, 0.45]}), m(236)),
  R("o", "Pelvic surface of the obturator membrane", MS("membrane", "obturator_membrane"), MC(gap=5), m(236)),
  R("o", "Obturator fascia covering it", {"k": "fascia"}, None, m(236), note="the obturator fascia has no mesh on this page" + ND),
  R("i", "Medial surface of the greater trochanter", B("femur"), src=m(236) + ["assi2024"], part=q323("obturator_internus", "i")),
  R("i", "Tendons of the two gemelli (they join it)", MS("tendon", "gemellus_superior", "gemellus_inferior"), opt(MC(gap=5), half="lateral"), OIT + m(236), part="obturator_internus.tendon_with_gemelli_hip_triceps", note=NWEB),
  R("i", "Hip joint capsule, back (through its perimysium)", HIPC, MC(gap=5), ["tsutsumi2025"], note=NCAP),
 ]}
S["gemellus_superior"] = {"note": "Mannan p. 236.",
 "rows": [
  R("o", "Ischial spine and upper margin of the lesser sciatic notch", B("hip_bone"), src=m(236), part=q323("gemellus_superior", "o")),
  R("i", "Tendon of obturator internus", MS("tendon", "obturator_internus"), opt(MC(gap=5), half="lateral"), OIT + m(236), part="gemellus_superior.insertion_onto_obturator_internus_tendon"),
  R("i", "Medial surface of the greater trochanter, with that tendon", B("femur"), src=m(236), part=q323("gemellus_superior", "i")),
  R("i", "Hip joint capsule, back", HIPC, MC(gap=5), ["tsutsumi2025"], note=NCAP),
 ]}
S["gemellus_inferior"] = {"note": "Mannan p. 236.",
 "rows": [
  R("o", "Lower margin of the lesser sciatic notch, by the ischial tuberosity", B("hip_bone"), src=m(236) + ["aung2001"], part=q323("gemellus_inferior", "o")),
  R("o", "Medial (pelvic) surface of the ischial tuberosity, below obturator internus", B("hip_bone"), None, ["aung2001"], note="in most of 101 pelvic halves; the mesh has only the outer origin" + ND),
  R("i", "Tendon of obturator internus", MS("tendon", "obturator_internus"), opt(MC(gap=5), half="lateral"), OIT + m(236), part="gemellus_inferior.insertion_onto_obturator_internus_tendon"),
  R("i", "Medial surface of the greater trochanter, with that tendon", B("femur"), src=m(236), part=q323("gemellus_inferior", "i")),
  R("i", "Hip joint capsule, back", HIPC, MC(gap=5), ["tsutsumi2025"], note=NCAP),
 ]}
PIR = "piriformis"
S["piriformis"] = {"note": "Mannan p. 235. CONTESTED: how often its tendon joins that of obturator internus. Windisch 2007 (112): free in 53.6 %, joined to superior gemellus and obturator internus in 29.5 %, also to gluteus medius in 13.4 %, to gluteus medius alone in 3.6 %. Solomon 2010 (20 hips) describes one joined tendon.",
 "rows": [
  R("o", "Pelvic surface of the sacrum (segments 2 to 4)", B("sacrum"), src=m(235), part=q323("piriformis", "o")),
  R("o", "Upper margin of the greater sciatic notch", B("hip_bone"), X(opt(BC(gap=4), tb={"y": [0.38, 0.62], "z": [0, 0.4]}), PIR), m(235)),
  R("o", "Capsule of the sacroiliac joint", {"k": "capsule", "mesh": ["anterior_sacro_iliac_ligament"]}, X(MC(gap=5), PIR), m(235)),
  R("o", "Sacrotuberous ligament, pelvic surface", MS("ligament", "sacrotuberous_ligament"), X(MC(gap=5), PIR), m(235)),
  R("i", "Upper border of the greater trochanter", B("femur"), src=m(235) + ["windisch2007", "pine2011"], part=q323("piriformis", "i")),
  R("i", "Joined tendon of obturator internus and superior gemellus", MS("tendon", "obturator_internus", "gemellus_superior"), X(opt(MC(gap=5), half="lateral"), PIR), ["windisch2007", "solomon2010"], st="contested", var=True, note="in 29.5 % alone and 13.4 % with gluteus medius (Windisch 2007); described as the rule by Solomon 2010"),
  R("i", "Tendon of gluteus medius", MS("tendon", "gluteus_medius"), X(MC("distal", gap=5), PIR), ["windisch2007", "solomon2010"], var=True, note="in 17 % of 112 specimens (Windisch 2007)"),
 ]}
S["quadratus_femoris"] = {"note": "Mannan p. 236.",
 "rows": [
  R("o", "Body of the ischium, along the lateral margin of the tuberosity", B("hip_bone"), src=m(236), part=q323("quadratus_femoris", "o")),
  R("i", "Quadrate tubercle on the intertrochanteric crest, and just below it", B("femur"), src=m(236), part=q323("quadratus_femoris", "i")),
 ]}
S["gluteus_minimus"] = {"note": "Mannan p. 235; Beck 2000 (16 hips).",
 "rows": [
  al(R("o", "Outer ilium between the anterior and inferior gluteal lines", B("hip_bone"), opt(BC(gap=4), tb={"x": [0.5, 1], "y": [0.5, 1]}), m(235) + ["beck2000", "flack2014"], part=q323("gluteus_minimus", "o"), note="a broad footprint: the point marks the middle of it"), "gluteus_minimus.origin_external_ilium_and_sciatic_notch"),
  R("o", "Margin of the greater sciatic notch", B("hip_bone"), opt(BC(gap=4), tb={"x": [0.3, 0.65], "y": [0.38, 0.62], "z": [0, 0.42]}), ["beck2000"]),
  R("i", "Anterior surface (facet) of the greater trochanter", B("femur"), src=m(235) + ["pfirrmann2001", "beck2000"], part="gluteus_minimus.insertion_anterior_facet"),
  R("i", "Hip joint capsule, front and top", ILFC, MC(gap=5), ["beck2000", "flack2014", "tsutsumi2020"], part="gluteus_minimus.insertion_hip_capsule", note=NCAP),
 ]}
S["gluteal_tendon_complex"] = {"note": "The record has no mesh of its own: points are measured from the gluteus medius and minimus meshes.",
 "rows": [
  al(R("i", "Gluteus medius: lateral facet of the greater trochanter", B("femur"), src=m(235) + ["robertson2008", "pfirrmann2001"], part="gluteus_medius.insertion_greater_trochanter_complex"), "gluteus_medius.insertion_lateral_facet"),
  R("i", "Gluteus medius: superoposterior facet", B("femur"), SM(opt(BC("distal", gap=4), tb={"x": [0.6, 1], "y": [0.9, 1], "z": [0, 0.38]}), "gluteus_medius"), ["robertson2008", "pfirrmann2001"], part="gluteus_medius.insertion_superoposterior_facet"),
  R("i", "Gluteus minimus: anterior facet", B("femur"), src=m(235) + ["pfirrmann2001", "beck2000"], part="gluteus_minimus.insertion_anterior_facet"),
  R("i", "Gluteus minimus: hip joint capsule", ILFC, SM(MC(gap=5), "gluteus_minimus"), ["beck2000", "flack2014", "tsutsumi2020"], note=NCAP),
 ]}

# ---------------- iliopsoas and quadriceps
S["iliopsoas_tendon"] = {"note": "Mannan pp. 212-213. The record has no mesh of its own: points are measured from the psoas major and iliacus meshes. Philippon 2014 (53 hips): one tendon in 28.3 %, two in 64.2 %, three in 7.5 %.",
 "rows": [
  R("o", "Psoas major: bodies, discs and transverse processes of the lumbar vertebrae, and body of T12", BG("vertebra_l3", "lumbar_vertebrae", "T12-L5"), SM(BC(gap=4), "psoas_major"), m(213), note="arises at every level from T12 to L5: the point is at L3, the middle"),
  R("o", "Psoas major: tendinous arches over the lumbar vessels", {"k": "fascia"}, None, m(213), note="the arches have no mesh on this page" + ND),
  R("o", "Iliacus: upper two-thirds of the iliac fossa and inner lip of the iliac crest", B("hip_bone"), SM(opt(BC(gap=4), tb={"y": [0.6, 1], "z": [0.2, 0.7]}), "iliacus_muscle"), m(212)),
  R("o", "Iliacus: ala of the sacrum", B("sacrum"), SM(BC(gap=4), "iliacus_muscle"), m(212)),
  R("o", "Iliacus: ventral sacroiliac ligament", MS("ligament", "anterior_sacro_iliac_ligament"), SM(MC(gap=5), "iliacus_muscle"), m(212)),
  R("o", "Iliacus: iliolumbar ligament", MS("ligament", "iliolumbar_ligament"), SM(MC(gap=5), "iliacus_muscle"), m(212)),
  R("o", "Lateral bundle: anterior inferior iliac spine and the notch above it", B("hip_bone"), SM(opt(BC(gap=4), tb={"x": [0.68, 0.84], "y": [0.44, 0.6], "z": [0.6, 0.9]}), "iliacus_muscle"), ["tatu2001"], note="the ilio-infratrochanteric bundle, deep to the tendon"),
  R("i", "Lesser trochanter (tendon of psoas major, joined by iliacus)", B("femur"), SM(BC("distal", gap=4), "psoas_major"), m(213) + ["tatu2001", "polster2008", "philippon2014"]),
  R("i", "Iliacus: shaft of the femur below and in front of the lesser trochanter", B("femur"), SM(opt(BC("distal", gap=4), tr=[0.72, 0.79]), "iliacus_muscle"), m(213) + ["tatu2001", "polster2008"]),
  R("i", "Hip joint capsule, front (deep aponeurosis)", ILFC, SM(MC(gap=5), "iliacus_muscle"), ["tsutsumi2020", "tsutsumi2025"], note=NCAP),
 ]}
def PB(x0, x1, *sm, z=(0, 1)): return {**opt(BC("distal", gap=4), tb={"y": [0.45, 1], "x": [x0, x1], "z": list(z)}), **({"sm": list(sm)} if sm else {})}     # upper half of the patella (the parts rule snaps to the apex)
PTL = "the mesh continues over the patella to the tibia; the patellar ligament has no mesh of its own"
S["rectus_femoris"] = {"note": "Mannan pp. 214-215.",
 "rows": [
  al(R("o", "Straight head: upper part of the anterior inferior iliac spine", B("hip_bone"), src=m(214) + ["ryan2014", "hasselman1995"], part="rectus_femoris.origin_aiis_acetabulum_complex"), "rectus_femoris.direct_head"),
  R("o", "Reflected head: groove above the acetabulum", B("hip_bone"), SM(BC(gap=4), "rectus_femoris_reflected_head"), m(214) + ["ryan2014", "gursoy2024"], part="rectus_femoris.indirect_head", note="measured from the mesh of the reflected head"),
  R("o", "Hip joint capsule", ILFC, SM(MC(gap=5), "rectus_femoris_reflected_head"), m(214), note=NCAP),
  R("o", "Third head: iliofemoral ligament and the tendon of gluteus minimus at the greater trochanter", {"k": "ligament"}, None, ["tubbs2006rf"], var=True, note="in 83 % of 96 sides; no mesh" + ND),
  R("i", "Base of the patella, through the quadriceps tendon", B("patella"), PB(0.2, 0.8, z=(0.4, 1)), m(214, 215) + ["waligora2009"], part=q323("rectus_femoris", "i")),
  R("i", "Tuberosity of the tibia, through the patellar ligament", B("tibia"), BC("distal", gap=4), m(215), note=PTL),
 ]}
S["vastus_intermedius"] = {"note": "Mannan p. 215.",
 "rows": [
  R("o", "Upper two-thirds of the anterior and lateral surfaces of the femoral shaft", B("femur"), src=m(215), part=q323("vastus_intermedius", "o")),
  R("o", "Lower part of the lateral intermuscular septum", LSEP, MC(gap=5), m(215)),
  R("o", "Tensor of the vastus intermedius (between it and vastus lateralis)", {"k": "aponeurosis"}, None, ["grob2016"], var=True, note="a separate belly in all 26 limbs of Grob 2016, of its own type in 11; no mesh" + ND),
  R("i", "Deep part of the base of the patella, through the quadriceps tendon", B("patella"), PB(0.2, 0.8, z=(0, 0.4)), m(215) + ["waligora2009", "strauss2021"], part=q323("vastus_intermedius", "i")),
 ]}
S["quadriceps_tendon"] = {"note": "CONTESTED layers: the three-layer tendon of the textbooks was found in 3 of 20 limbs (Waligora 2009) and in all 18 knees of Strauss 2021; Olewnik 2023 (60 limbs) describes four. The record has no mesh of its own: points come from the four muscles.",
 "rows": [
  R("i", "Superficial layer, rectus femoris: base of the patella", B("patella"), PB(0.2, 0.8, "rectus_femoris", z=(0.4, 1)), m(215) + ["strauss2021", "olewnik2023qt"], part=q323("rectus_femoris", "i")),
  R("i", "Middle layer, vastus medialis: medial border of the patella", B("patella"), PB(0, 0.4, "vastus_medialis"), m(215) + ["strauss2021", "olewnik2023qt"], part=q323("vastus_medialis", "i")),
  R("i", "Middle layer, vastus lateralis: lateral border of the patella", B("patella"), PB(0.6, 1, "vastus_lateralis"), m(214, 215) + ["strauss2021", "olewnik2023qt"], part=q323("vastus_lateralis", "i")),
  R("i", "Deep layer, vastus intermedius: base of the patella", B("patella"), PB(0.2, 0.8, "vastus_intermedius", z=(0, 0.4)), m(215) + ["strauss2021", "olewnik2023qt"], part=q323("vastus_intermedius", "i")),
  R("i", "Tensor of the vastus intermedius: medial side of the patella", B("patella"), None, ["grob2016"], var=True, note="no mesh" + ND),
  R("i", "Tuberosity of the tibia, through the patellar ligament", B("tibia"), SM(BC("distal", gap=4), "rectus_femoris"), m(215), note=PTL),
  R("i", "Medial patellar retinaculum", MS("retinaculum", "medial_patellar_retinaculum"), SM(MC("distal", gap=5), "vastus_medialis"), G4, st=REC),
  R("i", "Lateral patellar retinaculum", MS("retinaculum", "lateral_patellar_retinaculum"), SM(MC("distal", gap=5), "vastus_lateralis"), G4, st=REC),
 ]}

# ---------------- tendon records of the thigh
S["pes_anserinus"] = {"note": "Mannan pp. 212, 240 and 242. The record has no mesh of its own: points come from the three muscles.",
 "rows": [
  R("i", "Sartorius: upper medial surface of the tibia, in front", B("tibia"), SM(BC("distal", gap=5), "sartorius"), m(212), part=q323("sartorius", "i")),
  al(R("i", "Gracilis: upper medial surface of the tibia, behind sartorius", B("tibia"), src=m(242) + ["zielinska2023pes"], part=q323("gracilis", "i")), "gracilis.insertion_tibia_pes_anserinus"),
  R("i", "Semitendinosus: upper medial surface of the tibia, behind and below the other two", B("tibia"), src=m(240), part=q323("semitendinosus", "i")),
  R("i", "Crural fascia", CF, SM(MC("distal", gap=5), "sartorius", "gracilis", "semitendinosus"), ["mochizuki2004"]),
 ]}
S["proximal_hamstring_tendon"] = {"note": "Mannan pp. 239-240. Miller 2007 and Feucht 2015 describe a common origin of semitendinosus and the long head of biceps with semimembranosus lateral to it; Sato 2012 (28 hips) found the two almost independent.",
 "rows": [
  R("o", "Semitendinosus: ischial tuberosity, lower medial impression", B("hip_bone"), src=m(240) + ["miller2007", "feucht2015"], part=q323("semitendinosus", "o")),
  R("o", "Long head of biceps femoris: ischial tuberosity, common tendon with semitendinosus", B("hip_bone"), src=m(239) + ["miller2007", "feucht2015", "sato2012"], st="contested", part=q323("biceps_femoris", "o"), note="common tendon: Mannan, Miller 2007, Feucht 2015; almost independent origins: Sato 2012"),
  R("o", "Semimembranosus: ischial tuberosity, upper lateral impression", B("hip_bone"), src=m(240) + ["miller2007", "feucht2015"], part="semimembranosus.origin_ischial_tuberosity"),
  R("o", "Long head of biceps femoris: sacrotuberous ligament", MS("ligament", "sacrotuberous_ligament"), SM(MC("proximal", gap=5), "biceps_femoris"), m(239) + ["sato2012"]),
  R("o", "Connective-tissue sleeve over the origin, with fibres from gluteus maximus", {"k": "retinaculum"}, None, ["perezbellmunt2015"], note="in all 48 limbs of that study; no mesh" + ND),
 ]}
def smt(r):
    r = json.loads(json.dumps(r)); pid = r.pop("part", None)
    if r["pl"]["rule"] in ("mesh_contact", "bone_contact"): r["pl"]["sm"] = ["semimembranosus"]
    if pid in ("semimembranosus.insertion_tibial_complex", "semimembranosus.insertion_anterior_arm"): r["part"] = pid
    if pid == "semimembranosus.insertion_tibial_complex": r["also"] = ["semimembranosus.insertion_direct_arm"]
    return r
S["semimembranosus_distal_tendon"] = {"note": "The same distal attachments as the muscle (see semimembranosus), measured from its mesh.",
 "rows": [smt(r) for r in S["semimembranosus"]["rows"] if r["r"] == "i"]}

# ---------------- pelvic floor
ILC, PAN, PCO = "iliococcygeus_muscle", "pubo_analis_muscle", "pubococcygeus_muscle"
S["levator_ani"] = {"note": "Muro 2023 (review of dissections, read in full): the muscle forms slings in front of and behind the anal canal, joins the wall of the rectum directly, and its rear bundles reach the anococcygeal raphe, sacrum and coccyx. The names of its parts differ between authors (Kearney 2004: 16 terms for 5 parts).",
 "rows": [
  R("o", "Back of the body of the pubis (pubovisceral part and puborectalis)", B("hip_bone"), X(opt(BC(gap=4), tb={"z": [0.5, 1]}), PAN, PCO), ["muro2023", "baramee2020", "kearney2004"], part=q323("levator_ani", "o")),
  R("o", "Obturator fascia, at the tendinous arch of levator ani", MS("fascia", "levator_ani"), X(MC(gap=5), ILC), ["muro2023"], note="Muro 2023: attached to the obturator fascia; the name of the thickened line is textbook use (recalled). The mesh labelled levator ani on this page is that arch"),
  R("o", "Ischial spine (iliococcygeus)", B("hip_bone"), X(opt(BC(gap=4), tb={"z": [0.15, 0.4], "y": [0.25, 0.4]}), ILC), G4 + ["tansatit2013"], st=REC, note="Tansatit 2013: the front half of iliococcygeus leaves the arch before it reaches the spine"),
  R("i", "Wall of the rectum and anal canal", MS("fascia", "rectum"), X(MC(gap=5), PAN, PCO), ["muro2023"], note="direct attachment to the smooth muscle of the wall; drawn only where the page has a rectum mesh"),
  R("i", "External anal sphincter", MS("tendon", "external_anal_sphincter"), X(MC(gap=5), PAN), ["baramee2020", "muro2024lac"] + m(349)),
  R("i", "Opposite muscle, as slings in front of and behind the anal canal", {"k": "tendon"}, None, ["muro2023", "baramee2020"], note="crosses the midline to the muscle of the other side, no attachment to a fixed point" + ND),
  R("i", "Anococcygeal ligament (raphe)", MS("ligament", "anococcygeal_ligament", "anococcygeal_ligament_cvh"), X(MC(gap=5), ILC, PCO), ["muro2023"]),
  R("i", "Coccyx", B("coccyx"), X(BC(gap=4), ILC, PCO), ["muro2023"], part=q323("levator_ani", "i")),
  R("i", "Lowest part of the sacrum", B("sacrum"), X(BC(gap=4), ILC, PCO), ["muro2023"]),
  R("i", "Perineal body", MS("fascia", "perineal_body"), X(MC(gap=5), PAN, PCO), G4 + ["kearney2004", "muro2023"], st="contested", note="the usual textbook attachment (recalled); Muro 2023 questions a tendinous node there and describes muscle crossing the midline instead"),
 ]}
S["coccygeus"] = {"note": "It lies on the pelvic surface of the sacrospinous ligament; no page or abstract read in this round states its bony ends, so they stay recalled.",
 "rows": [
  R("o", "Ischial spine", B("hip_bone"), src=G4, st=REC, part=q323("coccygeus", "o")),
  R("o", "Sacrospinous ligament, pelvic surface", MS("ligament", "sacrospinous_ligament"), MC(gap=4), G4, st=REC, note=NWEB),
  R("i", "Lateral margin of the coccyx", B("coccyx"), src=G4, st=REC, part=q323("coccygeus", "i")),
  R("i", "Lowest segment of the sacrum", B("sacrum"), BC(gap=4), G4, st=REC),
 ]}
EAS = ("external_anal_sphincter_ct_vhf", "external_anal_sphincter")
S["external_anal_sphincter"] = {"note": "Mannan p. 349: three parts. The subcutaneous and deep parts have no attachment to bone; the superficial part runs from the coccyx to the perineal body. A midline structure: one marker per attachment.",
 "rows": [
  R("o", "Superficial part: tip of the coccyx", B("coccyx"), SM(BC(gap=4), *EAS), m(349) + ["muro2023"], part=q323("external_anal_sphincter", "o")),
  R("o", "Superficial part: anococcygeal ligament (body)", MS("ligament", "anococcygeal_ligament", "anococcygeal_ligament_cvh"), SM(MC(gap=5), *EAS), m(349) + ["muro2023"]),
  R("i", "Superficial and deep parts: perineal body", MS("fascia", "perineal_body"), SM(MC(gap=5), *EAS), m(349) + ["muro2023"], st="contested", part=q323("external_anal_sphincter", "i"), note="Mannan: attached to the perineal body; Muro 2023: muscle bundles run on across it, without a tendinous node"),
  R("i", "Deep part: puborectalis part of levator ani", MS("tendon", "pubo_analis_muscle_r"), SM(MC(gap=5), *EAS), m(349) + ["baramee2020"], note="both sides; the point is on the right"),
  R("i", "Bulbospongiosus (attached to its lateral surface)", MS("tendon", "bulbospongiosus_cvh"), SM(MC(gap=5), *EAS), ["baramee2020"], note="described in women"),
  R("i", "Superficial transverse perineal muscle", MS("tendon", "superficial_transverse_perineal_cvh"), SM(MC(gap=5), *EAS), ["muro2024lac", "baramee2020"], note="described in women"),
  R("i", "Skin around the anus (subcutaneous part)", {"k": "fascia"}, None, m(349), note="surrounds the lower end of the canal, no fixed point" + ND),
 ]}

# ---------------- fasciae and ligaments of hip and pelvis
S["fascia_lata"] = {"note": "Mannan pp. 204-205: a stocking, so 'origin' is its upper and 'insertion' its lower and deep attachments, by convention.",
 "rows": [
  R("o", "Inguinal ligament", MS("ligament", "inguinal_ligament"), MC("proximal", gap=5), m(204, 205), note=NWEB),
  R("o", "Outer lip of the iliac crest", B("hip_bone"), opt(BC(gap=4), tb={"y": [0.7, 1], "x": [0.55, 1]}), m(204), part="fascia_lata.origin_q256", note=NWEB),
  R("o", "Body of the pubis and pectineal line", B("hip_bone"), opt(BC(gap=5), tb={"x": [0, 0.35], "y": [0.12, 0.32], "z": [0.75, 1]}), m(204, 205)),
  R("o", "Inferior pubic ramus, ischial ramus and tuberosity", B("hip_bone"), opt(BC(gap=5), tb={"y": [0, 0.15], "z": [0.2, 0.75]}), m(204)),
  R("o", "Lower border of the sacrotuberous ligament", MS("ligament", "sacrotuberous_ligament"), MC(gap=5), m(204)),
  R("o", "Back of the sacrum", B("sacrum"), BC(gap=4), m(204)),
  R("o", "Back of the coccyx", B("coccyx"), BC(gap=4), m(204)),
  R("o", "Capsule of the hip joint (layer deep to tensor fasciae latae)", {"k": "capsule"}, None, m(205), note="this deep layer is not in the mesh" + ND),
  R("i", "Linea aspera, through the lateral intermuscular septum", LSEP, MC(gap=5), m(205)),
  R("i", "Linea aspera, through the medial intermuscular septum", MSEP, MC(gap=5), m(205)),
  R("i", "Condyles of the femur", B("femur"), opt(BC("distal", gap=5), tr=[0, 0.1], tb={"x": [0, 0.3]}), m(204)),
  R("i", "Margins of the patella", B("patella"), BC("distal", gap=4), m(204)),
  R("i", "Condyles and tuberosity of the tibia", B("tibia"), BC("distal", gap=5), m(204)),
  R("i", "Gerdy's tubercle of the tibia, through the iliotibial tract", B("tibia"), SM(opt(BC("distal", gap=4), tb={"x": [0.5, 1]}), "iliotibial_tract"), m(204) + ["godin2017"], part="fascia_lata.insertion_q256", note="measured from the mesh of the iliotibial tract, its thickened lateral part"),
  R("i", "Head of the fibula", B("fibula"), BC("distal", gap=5), m(204)),
  R("i", "Fascia of the leg, directly and through the popliteal fascia", MS("fascia", "crural_fascia", "popliteal_fascia"), MC("distal", gap=4), m(204)),
 ]}
ING = "inguinal_ligament"
S["inguinal_ligament"] = {"note": "Mannan pp. 321-324: the folded lower border of the external oblique aponeurosis.",
 "rows": [
  R("o", "Anterior superior iliac spine", B("hip_bone"), X(opt(BC(gap=4), tb={"x": [0.7, 1], "y": [0.5, 0.8]}), ING), m(321), part="inguinal_ligament.origin_q256"),
  R("o", "Aponeurosis of external oblique (it is its lower border)", MS("aponeurosis", "external_oblique"), X(MC(gap=5), ING), m(321), note=NWEB),
  R("i", "Pubic tubercle", B("hip_bone"), X(opt(BC("distal", gap=4), tb={"x": [0, 0.3], "y": [0.12, 0.32]}), ING), m(321), part="inguinal_ligament.insertion_q256"),
  R("i", "Medial inch of the pectineal line (lacunar ligament)", B("hip_bone"), None, m(322, 323), note="the lacunar ligament has no mesh of its own" + ND),
  R("i", "Linea alba (reflected part)", MS("aponeurosis", "linea_alba"), X(MC("distal", gap=5), ING), m(324)),
  R("i", "Fascia lata, along its lower border", FL, X(MC(gap=5), ING), m(204, 322), note=NWEB),
  R("i", "Internal oblique and transversus abdominis (arise from its lateral part)", MS("tendon", "internal_oblique", "transversus_abdominis"), X(MC(gap=5), ING), m(322) + ["acland2008"], st="contested", note="Mannan: both muscles arise from the ligament; Acland 2008 (15 cadavers): from a thickened strip of the iliopsoas fascia beside it, not from the ligament"),
 ]}
DI, TI, PF_, ISF = "descending_part_of_iliofemoral_ligament", "transverse_part_of_iliofemoral_ligament", "pubofemoral_ligament", "ischiofemoral_ligament"
S["hip_ligament_complex"] = {"note": "Four meshes: the two parts of the iliofemoral ligament, the pubofemoral and the ischiofemoral ligament. Acetabular side given as 'origin', by convention.",
 "rows": [
  R("o", "Iliofemoral ligament: lower edge of the anterior inferior iliac spine and the acetabular margin", B("hip_bone"), X(BC(gap=4), DI, TI), G4 + ["tsutsumi2019"], st=REC, part="hip_ligament_complex.origin_q256", note="Tsutsumi 2019 (15 hips) describes the capsule here, widest at the lower edge of the spine; the ligament itself is recalled"),
  R("o", "Pubofemoral ligament: pubic part of the acetabular margin", B("hip_bone"), X(BC(gap=4), PF_), ["telleria2011"], note="Telleria 2011: its medial border is at the anteroinferior acetabulum"),
  R("o", "Ischiofemoral ligament: ischium at the acetabular rim", B("hip_bone"), X(BC(gap=4), ISF), ["hatem2024", "telleria2011"]),
  R("o", "Reflected head of rectus femoris (arises partly from the capsule)", MS("tendon", "rectus_femoris_reflected_head"), X(MC(gap=5), DI, TI), m(214)),
  R("i", "Iliofemoral ligament, descending part: lower end of the intertrochanteric line", B("femur"), X(BC("distal", gap=4), DI), G4, st=REC, part="hip_ligament_complex.insertion_q256"),
  R("i", "Iliofemoral ligament, transverse part: upper end of the intertrochanteric line", B("femur"), X(BC("distal", gap=4), TI), G4, st=REC),
  R("i", "Pubofemoral ligament: lower front of the femoral neck", B("femur"), X(BC(gap=4), PF_), G4, st=REC),
  R("i", "Pubofemoral ligament: descending part of the iliofemoral ligament (blends)", MS("ligament", DI), X(MC(gap=5), PF_), G4, st=REC),
  R("i", "Ischiofemoral ligament: junction of the femoral neck and greater trochanter", B("femur"), X(BC(gap=4), ISF), ["hatem2024"]),
  R("i", "Ischiofemoral ligament: iliofemoral ligament (its main end, over the top of the neck)", MS("ligament", TI, DI), X(MC(gap=5), ISF), ["hatem2024"], note="in all 72 hips of Hatem 2024"),
  R("i", "Gluteus minimus tendon (joins the capsule)", MS("tendon", "gluteus_minimus"), X(MC(gap=5), DI, TI), ["tsutsumi2020", "beck2000"]),
  R("i", "Deep aponeurosis of iliopsoas (joins the capsule)", MS("tendon", "iliacus_muscle", "psoas_major"), X(MC(gap=5), DI, TI), ["tsutsumi2020"]),
 ]}
S["sacrotuberous_ligament"] = {"note": "Mannan p. 237. Aldabe 2019 (67 papers): the main attachments are consistent; how far it joins biceps femoris, gluteus maximus, piriformis and the sacrospinous ligament is unclear.",
 "rows": [
  R("o", "Posterior superior and posterior inferior iliac spines", B("hip_bone"), opt(BC("proximal", gap=5), tb={"z": [0, 0.25], "y": [0.45, 0.85]}), m(237)),
  R("o", "Lower lateral sacrum, and its transverse tubercles 3 to 5", B("sacrum"), src=m(237), part="sacrotuberous_ligament.origin_q256"),
  R("o", "Upper lateral margin of the coccyx", B("coccyx"), BC(gap=5), m(237)),
  R("i", "Medial margin of the ischial tuberosity", B("hip_bone"), src=m(237), part="sacrotuberous_ligament.insertion_q256"),
  R("i", "Falciform process: ramus of the ischium and obturator fascia", {"k": "fascia"}, None, m(237) + ["loukas2006stl"], var=True, note="present in 87 % of 100 sides (Loukas 2006); not in the mesh" + ND),
  R("i", "Long head of biceps femoris", MS("tendon", "biceps_femoris"), MC("distal", gap=5), m(239) + ["sato2012", "aldabe2019"]),
  R("i", "Gluteus maximus (arises from its back)", MS("tendon", "gluteus_maximus"), MC(gap=5), m(226, 237)),
  R("i", "Piriformis (some fibres arise from its front)", MS("tendon", "piriformis"), MC(gap=5), m(235)),
  R("i", "Sacrospinous ligament, where the two cross", MS("ligament", "sacrospinous_ligament"), MC(gap=5), ["aldabe2019"], st="contested", note="reported, but the extent is unclear (Aldabe 2019)"),
 ]}
S["sacrospinous_ligament"] = {"note": "Mannan p. 237.",
 "rows": [
  R("o", "Lateral margin of the lower sacrum, in front of the sacrotuberous ligament", B("sacrum"), src=m(237), part="sacrospinous_ligament.origin_q256"),
  R("o", "Lateral margin of the coccyx", B("coccyx"), BC(gap=5), m(237)),
  R("i", "Ischial spine", B("hip_bone"), BC(gap=4), m(237), part="sacrospinous_ligament.insertion_q256"),
  R("i", "Coccygeus (covers its pelvic surface)", MS("tendon", "coccygeus"), MC(gap=4), G4, st=REC, note=NWEB),
  R("i", "Sacrotuberous ligament, where the two cross", MS("ligament", "sacrotuberous_ligament"), MC(gap=5), ["aldabe2019"], st="contested", note="reported, but the extent is unclear (Aldabe 2019)"),
 ]}
S["iliolumbar_ligament"] = {"note": "Hanson 1994 and Dabrowski 2023 (60 ligaments) found no attachment to L4. One or two bands: single in 44 of 60 (Dabrowski 2023).",
 "rows": [
  R("o", "Transverse process of L5", BG("vertebra_l5", "lumbar_vertebrae", "L5"), BC(gap=4), ["hanson1994", "dabrowski2023"], part="iliolumbar_ligament.origin_q256"),
  R("o", "Transverse process of L4", BG("vertebra_l4", "lumbar_vertebrae", "L4"), BC(gap=4), G4 + ["hanson1994", "dabrowski2023"], st="contested", note="given in older descriptions (recalled) and by this mesh; not found by Hanson 1994 or Dabrowski 2023"),
  R("o", "Sacrum and interosseous sacroiliac ligament (sacroiliac part)", MS("ligament", "interosseous_sacro_iliac_ligament"), MC(gap=5), ["poolgoudzwaard2001"]),
  R("i", "Upper part of the iliac tuberosity", B("hip_bone"), src=["hanson1994"], part="iliolumbar_ligament.insertion_q256"),
  R("i", "Medial part of the iliac crest", B("hip_bone"), opt(BC(gap=4), tb={"y": [0.93, 1]}), ["poolgoudzwaard2001", "hanson1994"], st="contested", note="Pool-Goudzwaard 2001 (17 cadavers): on the medial part of the crest; Hanson 1994: clearly below the crest"),
  R("i", "Quadratus lumborum (arises from it)", MS("tendon", "quadratus_lumborum"), MC(gap=5), m(337, 338)),
  R("i", "Iliacus (arises partly from it)", MS("tendon", "iliacus_muscle"), MC(gap=5), m(212)),
 ]}

# ---------------- knee ligaments
S["anterior_cruciate_ligament"] = {"note": "CONTESTED tibial footprint: Siebold 2015 (20 knees) a C-shape round the anterior root of the lateral meniscus with no posterolateral fibres; Tashiro 2018 (50 knees) an ellipse or triangle with two bundles.",
 "rows": [
  R("o", "Lateral femoral condyle, medial surface at the back, behind the intercondylar ridge", B("femur"), src=["sasaki2012"], part="anterior_cruciate_ligament.origin_q256"),
  R("i", "Anterior intercondylar area of the tibia, along the medial spine", B("tibia"), src=m(554) + ["siebold2015", "tashiro2018"], part="anterior_cruciate_ligament.insertion_q256"),
  R("i", "Posterolateral bundle: back of the tibial footprint", B("tibia"), None, ["tashiro2018", "siebold2015"], st="contested", note="seen in 42 of 50 knees by Tashiro 2018, not found by Siebold 2015; the mesh is one band" + ND),
  R("i", "Anterior root of the lateral meniscus (overlaps it)", MS("meniscus", "lateral_meniscus"), MC("distal", gap=3), ["tashiro2018", "siebold2015"], note="overlap in 26 of 42 knees (Tashiro 2018)"),
 ]}
S["posterior_cruciate_ligament"] = {"note": "Two bundles, anterolateral and posteromedial (Edwards 2007, 39 knees); the mesh is one band, so each end is one point for both.",
 "rows": [
  R("o", "Anterolateral bundle: medial femoral condyle, lateral surface, 7 mm from the cartilage", B("femur"), src=["edwards2007", "lopes2008"], part="posterior_cruciate_ligament.origin_q256", note="one point for both bundles"),
  R("o", "Posteromedial bundle: same surface, further back, 10 mm from the cartilage", B("femur"), None, ["edwards2007", "lopes2008"], note="not separated in the mesh" + ND),
  R("i", "Posterior intercondylar fossa of the tibia, behind the root of the medial meniscus", B("tibia"), src=m(554) + ["edwards2007"], part="posterior_cruciate_ligament.insertion_q256", note="one point for both bundles"),
  R("i", "Posteromedial bundle: back of the tibia, to 7 mm below the joint line", B("tibia"), None, ["edwards2007"], note="not separated in the mesh" + ND),
 ]}
S["tibial_collateral_ligament"] = {"note": "LaPrade 2007 (8 knees): one femoral and two tibial attachments of the superficial part, and a deep part with meniscofemoral and meniscotibial fibres.",
 "rows": [
  R("o", "Femur, just above and behind the medial epicondyle", B("femur"), src=["laprade2007med"], part="tibial_collateral_ligament.origin_q256", note="3.2 mm proximal and 4.8 mm posterior to the epicondyle"),
  R("o", "Tendon of adductor magnus (the ligament continues it)", MS("tendon", "adductor_magnus"), MC("proximal", gap=5), m(242)),
  R("i", "Proximal tibial attachment, just below the joint line", B("tibia"), opt(BC(gap=4), tb={"y": [0.92, 1]}), ["laprade2007med"]),
  R("i", "Distal tibial attachment, medial surface 6 cm below the joint line", B("tibia"), opt(BC("distal", gap=4), tb={"y": [0.8, 0.9]}), ["laprade2007med"], part="tibial_collateral_ligament.insertion_q256", note="61.2 mm in LaPrade 2007; the mesh ends higher, the point is at its lower end"),
  R("i", "Medial meniscus (deep part)", MS("meniscus", "medial_meniscus"), MC(gap=3), ["laprade2007med"]),
  R("i", "Semimembranosus (its expansion joins the ligament)", MS("tendon", "semimembranosus"), MC("distal", gap=3), m(240)),
 ]}
S["fibular_collateral_ligament"] = {"note": "LaPrade 2003 (10 knees).",
 "rows": [
  R("o", "Femur, just above and behind the lateral epicondyle", B("femur"), src=["laprade2003"], part="fibular_collateral_ligament.origin_q256", note="1.4 mm proximal and 3.1 mm posterior to the epicondyle"),
  R("i", "Head of the fibula, lateral side", B("fibula"), src=["laprade2003"], part="fibular_collateral_ligament.insertion_q256", note="8.2 mm behind the front of the head"),
  R("i", "Tendon of biceps femoris (splits round it)", MS("tendon", "biceps_femoris"), MC("distal", gap=3), m(240) + ["terry1996"]),
 ]}
S["popliteofibular_ligament"] = {"note": "Present in all 20 knees of Maynard 1996 and all 10 of LaPrade 2003, in 88.3 % of 137 limbs of Olewnik 2022.",
 "rows": [
  R("o", "Tendon of popliteus, at its junction with the muscle", MS("tendon", "popliteus"), MC("proximal", gap=3), ["laprade2003", "maynard1996", "olewnik2022pfl"], part="popliteofibular_ligament.origin_q256"),
  R("i", "Tip of the fibular styloid process, posterior division", B("fibula"), src=["laprade2003", "olewnik2022pfl"], part="popliteofibular_ligament.insertion_q256"),
  R("i", "Front slope of the styloid process, anterior division", B("fibula"), None, ["laprade2003", "olewnik2022pfl"], st="contested", note="two divisions in every knee of LaPrade 2003; a single band to the apex in 72.3 % in Olewnik 2022. One band in the mesh" + ND),
 ]}
S["transverse_ligament_of_knee"] = {"note": "Anterior intermeniscal ligament: present in 47 of 50 knees (Nelson 2000) and 9 of 10 (Marcheix 2009).",
 "rows": [
  R("o", "Anterior horn of the medial meniscus", MS("meniscus", "medial_meniscus"), MC(gap=3), ["nelson2000"], part="transverse_ligament_of_knee.origin_q256", note="the main attachment of that horn in 12 of 50 knees"),
  R("i", "Anterior horn of the lateral meniscus", MS("meniscus", "lateral_meniscus"), MC(gap=3), G4, st=REC, part="transverse_ligament_of_knee.insertion_q256"),
 ]}

# ---------------- Q535 thigh muscles: documented attachments that were missing
S["tensor_fasciae_latae"]["rows"].insert(1, R("o", "Fascia lata enclosing the muscle", FL, MC("proximal", gap=5), m(205) + ["flack2014"], st="contested", note="Flack 2014 (12 cadavers): enclosed in the fascia lata with no attachment to bone; Al-Hayani 2009 gives the iliac crest (the row above)"))
S["gluteus_medius"]["rows"].insert(2, R("o", "Lower back edge of the iliac crest", B("hip_bone"), opt(BC(gap=4), tb={"x": [0.3, 0.75], "y": [0.72, 1], "z": [0, 0.3]}), ["flack2014"]))
S["gracilis"]["rows"].insert(1, R("o", "Common proximal tendon with adductor brevis", MS("tendon", "adductor_brevis"), MC("proximal", gap=5), ["davis2012"], note="fused in all 10 cadavers of Davis 2012"))
S["vastus_lateralis"]["rows"].append(R("i", "Lateral patellar retinaculum", MS("retinaculum", "lateral_patellar_retinaculum"), MC("distal", gap=5), G4, st=REC))
S["vastus_medialis"]["rows"].append(R("i", "Medial patellar retinaculum", MS("retinaculum", "medial_patellar_retinaculum"), MC("distal", gap=5), G4, st=REC))
S["vastus_lateralis"]["rows"][3]["pl"], S["vastus_medialis"]["rows"][3]["pl"] = PB(0.6, 1), PB(0, 0.4)      # the parts rule puts both at the apex of the patella
N566 = len(S)
Q566_KEYS = list(S)[97:N566] + ["peroneal_retinaculum", "extensor_retinaculum_ankle_inferior", "tensor_fasciae_latae", "gluteus_medius", "gracilis", "vastus_lateralis", "vastus_medialis"]
Q540_KEYS = list(S)[27:64]
Q558_KEYS = list(S)[64:97]   # plus the seven Q535 leg structures rewritten above
# ======================================================================================================================
# Q571: shoulder, arm, elbow, chest wall, abdominal wall, diaphragm, back.  Mannan's printed pages named in the rows and the papers' PubMed
# abstracts opened in this round.  Segmental structures (one slip per vertebra or rib) have one row per slip where a source counts the slips,
# and otherwise one row per region with the drawn vertebra named in the label.
# ======================================================================================================================
def J8(t, doi, pmid, v="abstract only, opened on PubMed in Q571"):
    return {"t": t, "doi": doi, "pmid": pmid, "k": "journal", "v": v}
FT8 = "full text opened on PubMed Central in Q571: abstract and the passages on the attachments read"
SRC.update({
 "arai2014chl": J8("Arai R et al. 2014, J Shoulder Elbow Surg 23(10):1575-81 (coracohumeral ligament, 19 shoulders)", '10.1016/j.jse.2014.02.009', "24766789"),
 "arai2008": J8("Arai R et al. 2008, Arthroscopy 24(9):997-1004 (top of the subscapularis insertion)", '10.1016/j.arthro.2008.04.076', "18760206"),
 "arai2010": J8("Arai R et al. 2010, J Shoulder Elbow Surg 19(1):58-64 (superior glenohumeral ligament, 20 shoulders)", '10.1016/j.jse.2009.04.001', "19535271"),
 "clark1992": J8("Clark JM, Harryman DT 1992, J Bone Joint Surg Am 74(5):713-25 (rotator cuff tendons, ligaments and capsule, 32 cuffs)", None, "1624486"),
 "nimura2012": J8("Nimura A et al. 2012, J Shoulder Elbow Surg 21(7):867-72 (capsule on the greater tuberosity)", '10.1016/j.jse.2011.04.034', "21816631"),
 "momma2018": J8("Momma D et al. 2018, J Exp Orthop 5(1):16 (attachment of the whole shoulder capsule)", '10.1186/s40634-018-0134-8', "29881921", FT8),
 "mochizuki2008": J8("Mochizuki T et al. 2008, J Bone Joint Surg Am 90(5):962-9 (supraspinatus and infraspinatus insertions)", '10.2106/JBJS.G.00427', "18451386"),
 "moccia2016": J8("Moccia D et al. 2016, J Anat 228(1):176-83 (infraspinatus fascia, 81 shoulders)", '10.1111/joa.12386', "26403802"),
 "umatani2026": J8("Umatani N et al. 2026, J Orthop Sci 31(4):783-788 (pectoralis minor on the coracoid)", '10.1016/j.jos.2026.01.008', "41720692"),
 "lee2018pmi": J8("Lee KW et al. 2018, Surg Radiol Anat 40(12):1357-1361 (pectoralis minor, unusual attachments)", '10.1007/s00276-018-2107-0', "30306210"),
 "szewczyk2021": J8("Szewczyk B et al. 2021, Surg Radiol Anat 43(5):679-688 (coracobrachialis, 101 limbs)", '10.1007/s00276-021-02700-1', "33564931"),
 "hawthorne2023": J8("Hawthorne BC et al. 2023, Orthop J Sports Med 11(1):23259671221119542 (deltoid and trapezius at the acromioclavicular joint, 12 shoulders)", '10.1177/23259671221119542', "36743723"),
 "gleason2006": J8("Gleason PD et al. 2006, Am J Sports Med 34(1):72-7 (transverse humeral ligament)", '10.1177/0363546505278698', "16170042"),
 "kask2010": J8("Kask K et al. 2010, J Shoulder Elbow Surg 19(6):908-16 (superior glenohumeral ligament, 27 shoulders)", '10.1016/j.jse.2010.01.019', "20434927"),
 "chahla2019": J8("Chahla J et al. 2019, Arthroscopy 35(6):1917-1926.e2 (glenohumeral ligaments, review of 15 studies)", '10.1016/j.arthro.2018.11.062', "30979625"),
 "alraddadi2017": J8("Alraddadi A et al. 2017, Surg Radiol Anat 39(12):1323-1330 (coracoacromial ligament)", '10.1007/s00276-017-1900-5', "28735412"),
 "fealy2005": J8("Fealy S et al. 2005, J Shoulder Elbow Surg 14(5):542-8 (coracoacromial ligament, 56 shoulders)", '10.1016/j.jse.2005.02.006', "16194749"),
 "salzmann2008": J8("Salzmann GM et al. 2008, Am J Sports Med 36(12):2392-7 (coracoclavicular ligaments)", '10.1177/0363546508322887', "18755935"),
 "takenaga2019": J8("Takenaga T et al. 2019, Knee Surg Sports Traumatol Arthrosc 27(12):3813-3820 (coracoclavicular ligaments)", '10.1007/s00167-019-05539-7', "31115607"),
 "xue2013": J8("Xue C et al. 2013, Anat Sci Int 88(4):189-94 (coracoclavicular ligaments)", '10.1007/s12565-013-0179-9', "23674218"),
 "lee2014sc": J8("Lee JT et al. 2014, J Bone Joint Surg Am 96(19):e166 (sternoclavicular joint, 11 joints)", '10.2106/JBJS.M.01451', "25274794"),
 "stecco2008": J8("Stecco C et al. 2008, Cells Tissues Organs 188(3):320-9 (expansions of the shoulder muscles to the brachial fascia, 30 shoulders)", '10.1159/000121433', "18349526"),
 "tubbs2009": J8("Tubbs RS et al. 2009, J Neurosurg 111(2):336-9 (lateral intermuscular septum of the arm)", '10.3171/2009.3.JNS09140', "19374501"),
 "camp2018": J8("Camp CL et al. 2018, Orthop J Sports Med 6(3):2325967118762751 (medial ulnar collateral ligament complex, 10 elbows)", "10.1177/2325967118762751", "29637082", FT8),
 "nasu2019": J8("Nasu H et al. 2019, JSES Open Access 3(1):5-11 (long head of triceps, 64 shoulders)", "10.1016/j.jses.2019.01.001", "30976729", FT8),
 "camp2019": J8("Camp CL et al. 2019, J Shoulder Elbow Surg 28(4):665-670 (lateral collateral ligament complex, 10 elbows)", '10.1016/j.jse.2018.09.019', "30527739"),
 "cohen1997": J8("Cohen MS, Hastings H 1997, J Bone Joint Surg Am 79(2):225-33 (lateral stabilisers of the elbow, 40 cadavers)", None, "9052544"),
 "leonello2007": J8("Leonello DT et al. 2007, J Bone Joint Surg Am 89(6):1293-7 (brachialis)", '10.2106/JBJS.F.00343', "17545433"),
 "ilayperuma2019": J8("Ilayperuma I et al. 2019, Surg Radiol Anat 41(4):393-400 (brachialis)", '10.1007/s00276-019-02182-2', "30820647"),
 "vangsness1994": J8("Vangsness CT et al. 1994, J Bone Joint Surg Br 76(6):951-4 (long head of biceps and the labrum, 105 shoulders)", None, "7983126"),
 "arai2014slap": J8("Arai R et al. 2014, Knee Surg Sports Traumatol Arthrosc 22(2):435-41 (superior labrum and long head of biceps)", '10.1007/s00167-013-2385-3', "23328991"),
 "handling2010": J8("Handling MA et al. 2010, J Shoulder Elbow Surg 19(1):69-72 (long head of triceps, 20 shoulders)", '10.1016/j.jse.2009.06.008', "19748801"),
 "bogduk1998": J8("Bogduk N et al. 1998, Clin Biomech (Bristol) 13(6):377-385 (latissimus dorsi, 5 cadavers)", '10.1016/s0268-0033(98)00102-8', "11415812"),
 "goldberg2009": J8("Goldberg BA et al. 2009, Am J Orthop (Belle Mead NJ) 38(3):E64-7 (latissimus dorsi, 12 cadavers)", None, "19377654"),
 "ernstbrunner2021": J8("Ernstbrunner L et al. 2021, BMC Musculoskelet Disord 22(1):359 (distal slip of teres major)", '10.1186/s12891-021-04227-3', "33863316"),
 "urquhart2005": J8("Urquhart DM et al. 2005, Clin Biomech (Bristol) 20(3):233-41 (transversus abdominis)", '10.1016/j.clinbiomech.2004.11.007', "15698694"),
 "barker2007": J8("Barker PJ et al. 2007, Eur Spine J 16(12):2232-7 (middle layer of the thoracolumbar fascia, 18 cadavers)", '10.1007/s00586-007-0502-z', "17924150"),
 "saker2016": J8("Saker E et al. 2016, Cureus 8(12):e925 (lumbocostal ligament)", '10.7759/cureus.925', "28090418"),
 "loukas2008va": J8("Loukas M et al. 2008, Surg Radiol Anat 30(2):125-9 (vertebral aponeurosis)", '10.1007/s00276-007-0291-4', "18087664"),
 "phillips2008": J8("Phillips S et al. 2008, Proc Inst Mech Eng H 222(2):151-9 (quadratus lumborum)", '10.1243/09544119JEIM266', "18441751"),
 "johnson2002": J8("Johnson GM, Zhang M 2002, Eur Spine J 11(4):382-8 (supraspinous and interspinous ligaments)", '10.1007/s00586-001-0378-2', "12194001"),
 "mercer2003": J8("Mercer SR, Bogduk N 2003, Clin Anat 16(6):484-93 (ligamentum nuchae, 10 cadavers)", '10.1002/ca.10121', "14566894"),
 "olszewski1996": J8("Olszewski AD et al. 1996, Spine (Phila Pa 1976) 21(20):2307-12 (lumbar ligamentum flavum, 30 ligaments)", '10.1097/00007632-199610150-00001', "8915063"),
 "chau2014": J8("Chau AM et al. 2014, Spine J 14(10):2467-71 (ligamentum flavum)", '10.1016/j.spinee.2014.03.041', "24704501"),
 "iwanaga2026": J8("Iwanaga J et al. 2026, Spine (Phila Pa 1976) 51(10):E254-E263 (cervical ligamentum flavum, 12 necks)", '10.1097/BRS.0000000000005629', "41549675"),
 "axer2001": J8("Axer H et al. 2001, J Surg Res 96(1):127-34 (linea alba)", '10.1006/jsre.2000.6070', "11181006"),
 "cirocchi2021": J8("Cirocchi R et al. 2021, Surg Radiol Anat 43(4):595-605 (pyramidalis, review)", '10.1007/s00276-020-02622-4', "33236206"),
 "khadanovich2025": J8("Khadanovich A et al. 2025, Eur Spine J 34(8):3532-3539 (diaphragmatic crura, 10 cadavers)", '10.1007/s00586-025-08716-0', "39920319"),
 "kawahara1996": J8("Kawahara N et al. 1996, Spine (Phila Pa 1976) 21(12):1401-7 (crura and vessels of the spine, 21 cadavers)", '10.1097/00007632-199606150-00001', "8792515"),
 "yang2012": J8("Yang HJ et al. 2012, Clin Anat 25(3):359-65 (superior transverse scapular ligament)", '10.1002/ca.21248', "21853468"),
 "macintosh1986": J8("Macintosh JE et al. 1986, Clin Biomech (Bristol) 1(4):196-204 (lumbar multifidus)", '10.1016/0268-0033(86)90146-4', "23915550"),
 "bertram2003": J8("Bertram C et al. 2003, Orthopade 32(10):848-51 (posterior longitudinal ligament, 22 spines)", '10.1007/s00132-003-0529-8', "14579015"),
 "dam2017": J8("Dam M et al. 2017, Anesth Analg 125(1):303-312 (quadratus lumborum block and the arcuate ligaments)", '10.1213/ANE.0000000000001922', "28277325"),
 "pieroh2021": J8("Pieroh P et al. 2021, Ann Anat 236:151698 (pubic ligaments)", '10.1016/j.aanat.2021.151698', "33582299"),
 "jin2011": J8("Jin ZW et al. 2011, Surg Radiol Anat 33(1):11-8 (anterior longitudinal ligament in the fetus)", '10.1007/s00276-010-0725-2', "20852859"),
})
HUF = "humero_ulnar_head_of_flexor_digitorum_superficialis"
SPB = {"x": [0, 0.3], "z": [0, 0.4]}        # a vertebra's box: spinous process
TPB = {"x": [0.55, 1]}                       # transverse process
LMB = {"x": [0, 0.5], "z": [0.15, 0.55]}     # lamina
MPB = {"x": [0.3, 0.65], "z": [0.2, 0.55]}   # mammillary / articular process
BDB = {"x": [0, 0.75], "z": [0.6, 1]}        # body
ORB = {n: ORD[n] if n in ORD else w for n, w in zip(range(1, 13), "first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth".split())}
def VB(v): return BG({"c1": "atlas_c1", "c2": "axis_c2"}.get(v, "vertebra_" + v), {"c": "cervical", "t": "thoracic", "l": "lumbar"}[v[0]] + "_vertebrae", v.upper())
def RB(n): return BG(ORB[n] + "_rib", "ribs", f"Rib {n}")
def VR(r, lab, v, box, src, st="verified", pl=None, **k): return R(r, lab, VB(v), {**(pl or BC(gap=4)), "tb": box}, src, st=st, **k)
def SP(r, v, src, st="verified", pl=None, lab=None, **k): return VR(r, lab or f"Spinous process of {v.upper()}", v, SPB, src, st, pl, **k)
def TP(r, v, src, st="verified", pl=None, lab=None, **k): return VR(r, lab or f"Transverse process of {v.upper()}", v, TPB, src, st, pl, **k)
def RR(r, lab, n, src, st="verified", pl=None, **k): return R(r, lab, RB(n), pl or BC(gap=4), src, st=st, **k)
def CC(r, lab, n, src, st="verified", pl=None, side=None, **k):      # costal cartilage of rib n: 3 to 7 are the five pieces of one mesh
    mesh = "costal_cartilage" if 3 <= n <= 7 else f"costal_cartilage_of_{ORB[n]}_rib"
    pl = dict(pl or BC(gap=4))
    if 3 <= n <= 7: pl["tcomp"] = {"by": "y", "n": n - 2, "of": 5}
    return R(r, lab, BG(mesh + (f"_{side}" if side else ""), "ribs", f"Costal cartilage {n}"), pl, src, st=st, **k)
def M5(zone=None, frm=None): return MC(zone, frm, gap=5)
def B4(zone=None, frm=None, **k): return opt(BC(zone, frm, gap=4), **k)
PLT = ("posterior_layer_tlf", "posterior_layer_of_thoracolumbar_fascia")
MLT = ("middle_layer_tlf", "middle_layer_of_thoracolumbar_fascia")
ALT = ("anterior_layer_tlf", "anterior_layer_of_thoracolumbar_fascia")
MSEP, LSEP, BRF, ABF = (MS("fascia", x) for x in ("medial_intermuscular_septum_of_arm", "lateral_intermuscular_septum_of_arm", "brachial_fascia", "antebrachial_fascia"))
CAPS = "the shoulder joint capsule has no mesh on this page" + ND
GTB, LTB = {"y": [0.85, 1], "x": [0.36, 1]}, {"y": [0.85, 1], "x": [0, 0.27], "z": [0.5, 1]}   # humerus: greater / lesser tubercle
PDEL, ADEL, CDEL = "scapular_spinal_part_of_deltoid_muscle", "acromial_part_of_deltoid_muscle", "clavicular_part_of_deltoid_muscle"
EIC, IIC, NIC = "external_intercostal_muscles", "internal_intercostal_muscles", "innermost_intercostal_muscles"

# ---------------- rotator cuff and the other scapulohumeral muscles
S["supraspinatus"] = {"note": "Mannan p. 193. Clark 1992 (32 cuffs): the cuff tendons interdigitate and share one insertion. Mochizuki 2008: the footprint on the greater tubercle is smaller than described, and a front slip reached the lesser tubercle in part of the shoulders.",
 "rows": [
  R("o", "Medial two-thirds of the supraspinous fossa", B("scapula"), src=m(193), part=q323("supraspinatus", "o")),
  R("o", "Supraspinous fascia covering it", {"k": "fascia"}, None, m(193), note="the fascia has no mesh on this page" + ND),
  R("i", "Greater tubercle, uppermost impression", B("humerus"), src=m(193) + ["mochizuki2008"], part="supraspinatus.insertion_greater_tuberosity_footprint"),
  R("i", "Lesser tubercle, top (front slip of the tendon)", B("humerus"), None, ["mochizuki2008"], part="supraspinatus.insertion_lesser_tuberosity_slip", var=True, note="in 21 % of the shoulders; not in this mesh" + ND),
  R("i", "Infraspinatus tendon (the two interdigitate)", MS("tendon", "infraspinatus"), opt(M5(), sb={"x": [0.65, 1]}), ["clark1992"]),
  R("i", "Coracohumeral ligament (wraps its front edge)", MS("ligament", "coracohumeral_ligament"), M5(), ["clark1992", "arai2014chl"]),
  R("i", "Shoulder joint capsule", {"k": "capsule"}, None, ["clark1992", "nimura2012"], note=CAPS),
 ]}
S["infraspinatus"] = {"note": "Mannan p. 193. CONTESTED footprint: Mannan gives the middle impression of the greater tubercle; Mochizuki 2008 found it reaching the front of the highest impression.",
 "rows": [
  R("o", "Medial two-thirds of the infraspinous fossa", B("scapula"), src=m(193) + ["moccia2016"], part=q323("infraspinatus", "o")),
  R("o", "Infraspinous fascia covering it", {"k": "fascia"}, None, m(193) + ["moccia2016"], note="the fascia has no mesh on this page" + ND),
  R("i", "Greater tubercle, middle impression", B("humerus"), src=m(193), part="infraspinatus.insertion_greater_tuberosity_footprint"),
  R("i", "Greater tubercle, front of the highest impression", B("humerus"), None, ["mochizuki2008"] + m(193), st="contested", note="Mochizuki 2008; Mannan gives this impression to supraspinatus alone. One tendon end in the mesh" + ND),
  R("i", "Supraspinatus tendon (the two interdigitate)", MS("tendon", "supraspinatus"), opt(M5(), sb={"x": [0.65, 1]}), ["clark1992"]),
  R("i", "Teres minor tendon", MS("tendon", "teres_minor"), opt(M5(), sb={"x": [0.65, 1]}), G4, st=REC),
  R("i", "Shoulder joint capsule", {"k": "capsule"}, None, ["clark1992", "nimura2012"], note=CAPS),
 ]}
S["teres_minor"] = {"note": "Mannan p. 111.",
 "rows": [
  R("o", "Upper two-thirds of the lateral border of the scapula, dorsal surface", B("scapula"), src=m(111), part=q323("teres_minor", "o")),
  R("o", "Septum shared with infraspinatus", MS("fascia", "infraspinatus"), opt(M5(), sb={"x": [0, 0.6]}), m(111), note="no mesh for the septum: the point is where the two muscles meet"),
  R("o", "Septum shared with teres major", MS("fascia", "teres_major"), M5(), m(111), note="no mesh for the septum"),
  R("i", "Greater tubercle, lowest impression", B("humerus"), src=m(111), part=q323("teres_minor", "i")),
  R("i", "Neck and shaft of the humerus just below the tubercle", B("humerus"), B4(tb={"y": [0.7, 0.88]}), m(111)),
  R("i", "Shoulder joint capsule", {"k": "capsule"}, None, G4, st=REC, note=CAPS),
 ]}
S["subscapularis"] = {"note": "Mannan p. 121: into the lesser tubercle and the capsular ligament of the shoulder. Arai 2008 / 2010: the top of the tendon sends a thin slip to the fovea of the humeral head.",
 "rows": [
  R("o", "Medial two-thirds of the subscapular fossa", B("scapula"), B4(), m(121), part=q323("subscapularis", "o"), note=NWEB),
  R("o", "Septum shared with teres minor and the long head of triceps", MS("fascia", "long_head_of_triceps_brachii", "teres_minor"), M5(), m(121), note="no mesh for the septum: the point is where the muscles meet"),
  R("o", "Septa within the muscle, from ridges of the fossa", {"k": "fascia"}, None, m(121), note="not separate in the mesh" + ND),
  R("i", "Lesser tubercle of the humerus", B("humerus"), src=m(121) + ["arai2008"], part="subscapularis.insertion_lesser_tuberosity_footprint"),
  R("i", "Slip of the top of the tendon to the fovea of the humeral head", B("humerus"), None, ["arai2008", "arai2010"], note="not in the mesh" + ND),
  R("i", "Superior glenohumeral ligament (joins the top of the tendon)", MS("ligament", "glenohumeral_ligament_complex"), opt(M5(), tcomp={"by": "y", "n": 1, "of": 3}), ["arai2010"]),
  R("i", "Coracohumeral ligament (wraps the upper part)", MS("ligament", "coracohumeral_ligament"), M5(), ["arai2014chl"]),
  R("i", "Shoulder joint capsule", {"k": "capsule"}, None, m(121) + ["clark1992"], note=CAPS),
 ]}
S["teres_major"] = {"note": "Mannan p. 111. Ernstbrunner 2021: a separate distal slip of the muscle in 75 %.",
 "rows": [
  R("o", "Dorsal surface of the inferior angle of the scapula", B("scapula"), src=m(111), part=q323("teres_major", "o")),
  R("o", "Septa shared with teres minor and infraspinatus", MS("fascia", "teres_minor", "infraspinatus"), M5(), m(111), note="no mesh for the septa"),
  R("i", "Medial lip of the intertubercular sulcus", B("humerus"), src=m(111), part=q323("teres_major", "i")),
  R("i", "Latissimus dorsi tendon (fascial connections)", MS("tendon", "latissimus_dorsi"), opt(M5(), sb={"x": [0.5, 1]}), ["goldberg2009"], note="fascial connections in all 12; tendons completely joined in 1 of 12"),
  R("i", "Distal slip on the humerus, below the main tendon", B("humerus"), None, ["ernstbrunner2021"], part="teres_major.distal_muscle_slip", var=True, note="not in the mesh" + ND),
 ]}
S["coracobrachialis"] = {"note": "Mannan p. 130. Szewczyk 2021 (101 limbs): one belly in 49.5 %, two heads in 42.6 %, three in 7.9 %; extra heads arise from the coracoid or the short head of biceps.",
 "rows": [
  R("o", "Tip of the coracoid process, with the short head of biceps", B("scapula"), src=m(130) + ["szewczyk2021"], part=q323("coracobrachialis", "o")),
  R("o", "Upper 10 cm of the tendon of the short head of biceps", MS("tendon", "biceps_brachii"), M5("proximal"), m(130) + ["szewczyk2021"]),
  R("o", "Medial intermuscular septum", MSEP, M5(), ["szewczyk2021"] + m(126)),
  R("i", "Middle of the medial border of the humerus", B("humerus"), src=m(130), part=q323("coracobrachialis", "i")),
 ]}
S["brachialis"] = {"note": "CONTESTED which head goes where: Leonello 2007: superficial head to the ulnar tuberosity, deep head to the coronoid process; Ilayperuma 2019 words it the other way round. The mesh is one piece.",
 "rows": [
  R("o", "Lower two-thirds of the anteromedial and anterolateral surfaces of the humerus", B("humerus"), src=m(130) + ["leonello2007"], part=q323("brachialis", "o")),
  R("o", "Lateral intermuscular septum", LSEP, M5(), m(126, 130)),
  R("o", "Medial intermuscular septum", MSEP, M5(), m(126, 130)),
  R("i", "Ulnar tuberosity", B("ulna"), B4("distal", tb={"y": [0.76, 0.88]}), m(130) + ["leonello2007", "ilayperuma2019"], part="brachialis.insertion_proximal_ulna_complex", note="superficial head (Leonello 2007) or deep head (Ilayperuma 2019)"),
  R("i", "Front of the coronoid process", B("ulna"), B4("distal", tb={"y": [0.885, 0.95]}), m(130) + ["leonello2007", "ilayperuma2019"], part="brachialis.insertion_coronoid_process", note="deep head (Leonello 2007) or superficial head (Ilayperuma 2019)"),
  R("i", "Front of the elbow joint capsule", {"k": "capsule"}, None, G4, st=REC, note="the elbow capsule has no mesh on this page" + ND),
 ]}
S["brachialis"]["rows"][3]["also"] = ["brachialis.insertion_ulnar_tuberosity"]

# ---------------- shoulder: tendon records
SSP, ISP, TMI, SSC = "supraspinatus", "infraspinatus", "teres_minor", "subscapularis"
S["rotator_cuff_tendon_complex"] = {"note": "Clark 1992 (32 cuffs): the tendons splay out and interdigitate into one continuous insertion, and fuse with the capsule. Measured from the four muscle meshes.",
 "rows": [
  R("o", "Supraspinatus and infraspinatus: interdigitating", MS("tendon", ISP), opt(SM(M5(), SSP), sb={"x": [0.65, 1]}), ["clark1992", "mochizuki2008"]),
  R("o", "Supraspinatus and subscapularis: fibres of both sheathe the biceps tendon", MS("tendon", "biceps_brachii"), opt(SM(M5(), SSP), sb={"x": [0.65, 1]}), ["clark1992"]),
  R("o", "Coracohumeral ligament: wraps supraspinatus", MS("ligament", "coracohumeral_ligament"), SM(M5(), SSP), ["clark1992"]),
  R("o", "Coracohumeral ligament: wraps the top of subscapularis", MS("ligament", "coracohumeral_ligament"), SM(M5(), SSC), ["arai2014chl"]),
  R("i", "Supraspinatus: greater tubercle, uppermost impression", B("humerus"), src=m(193) + ["mochizuki2008"], part="supraspinatus.insertion_greater_tuberosity_footprint"),
  R("i", "Infraspinatus: greater tubercle, middle impression", B("humerus"), src=m(193) + ["mochizuki2008"], part="infraspinatus.insertion_greater_tuberosity_footprint", note="Mochizuki 2008: also the front of the highest impression (contested, see infraspinatus)"),
  R("i", "Teres minor: greater tubercle, lowest impression", B("humerus"), src=m(111), part=q323("teres_minor", "i")),
  R("i", "Subscapularis: lesser tubercle", B("humerus"), src=m(121), part="subscapularis.insertion_lesser_tuberosity_footprint"),
  R("i", "Shoulder joint capsule, under all four", {"k": "capsule"}, None, ["clark1992", "nimura2012", "momma2018"], note=CAPS),
 ]}
S["rotator_cuff_tendon_complex"]["rows"][4]["also"] = ["supraspinatus.insertion_lesser_tuberosity_slip"]
PMS, PMC, PMA = "sternocostal_head_of_pectoralis_major_muscle", "clavicular_head_of_pectoralis_major_muscle", "abdominal_part_of_pectoralis_major_muscle"
S["pectoralis_major_tendon"] = {"note": "Mannan pp. 105-106: bilaminar. Fung 2009: a front and a back layer. Three layers (clavicular, sternal, abdominal) are often described (recalled): CONTESTED.",
 "rows": [
  R("o", "Front layer: clavicular head and upper sternocostal fibres", MS("tendon", PMC), None, m(105) + ["fung2009"], part="pectoralis_major.insertion_anterior_tendon_layer", note="the layers are not separate in the mesh" + ND),
  R("o", "Back layer: lower sternocostal and abdominal fibres, folded so that the lowest insert highest", MS("tendon", PMS), None, m(105) + ["fung2009"], part="pectoralis_major.insertion_posterior_tendon_layer", note="the layers are not separate in the mesh" + ND),
  R("i", "Lateral lip of the intertubercular sulcus", B("humerus"), SM(B4(), PMC, PMS), m(105) + ["fung2009"], part="pectoralis_major.insertion_humerus_complex"),
  R("i", "Shoulder joint capsule (expansion roofing the groove)", {"k": "capsule"}, None, m(106), note=CAPS),
  R("i", "Deep fascia of the arm (expansion)", BRF, SM(M5(), PMC, PMS, PMA), m(106, 126) + ["stecco2008"]),
  R("i", "Medial intermuscular septum (from the costal part)", MSEP, SM(M5(), PMS, PMA), ["stecco2008"]),
 ]}
BIC = "biceps_brachii"
S["biceps_brachii_tendon_complex"] = {"note": "Measured from the muscle's mesh, which carries its tendons.",
 "rows": [
  R("o", "Long head: supraglenoid tubercle", B("scapula"), SM(B4("proximal", tb={"z": [0.5, 0.78], "y": [0.8, 0.92]}), BIC), m(130) + ["vangsness1994"]),
  R("o", "Long head: superior glenoid labrum", MS("ligament", "glenoid_labrum"), SM(M5("proximal"), BIC), ["vangsness1994"], note="about half of the tendon, mostly from the back of the labrum (105 shoulders)"),
  R("o", "Short head: tip of the coracoid process", B("scapula"), SM(B4("proximal", tb={"z": [0.85, 1]}), BIC), m(130)),
  R("i", "Radial tuberosity, both tendons together", B("radius"), src=m(130) + ["athwal2007", "eames2007"], part="biceps_brachii.insertion_radial_tuberosity_complex"),
  R("i", "Long head tendon: upper part of the tuberosity", B("radius"), None, ["athwal2007", "eames2007"], part="biceps_brachii.insertion_long_head_tendon_radial_tuberosity", note="the two tendons are one in the mesh" + ND),
  R("i", "Short head tendon: lower part of the tuberosity", B("radius"), None, ["athwal2007", "eames2007"], part="biceps_brachii.insertion_short_head_tendon_radial_tuberosity", note="the two tendons are one in the mesh" + ND),
  R("i", "Bicipital aponeurosis (lacertus fibrosus) to the deep fascia over pronator teres", MS("aponeurosis", "antebrachial_fascia"), SM(M5("distal"), BIC), m(130, 138) + ["caetano2018"], note="the aponeurosis has no mesh of its own: the point is where the biceps meets the fascia"),
 ]}
TLO, TLA, TME = "long_head_of_triceps_brachii", "lateral_head_of_triceps_brachii", "medial_head_of_triceps_brachii"
S["triceps_brachii_tendon"] = {"note": "Mannan p. 135; Keener 2010.",
 "rows": [
  R("o", "Long and lateral heads: superficial layer of the tendon", MS("tendon", TLO, TLA), None, m(135), note="the tendon is part of the muscle meshes" + ND),
  R("o", "Medial head: deep layer of the tendon", MS("tendon", TME), None, m(135) + ["keener2010"], note="the tendon is part of the muscle meshes" + ND),
  R("i", "Olecranon, back of the upper surface", B("ulna"), src=m(135) + ["keener2010"], part="triceps_brachii.insertion_tendon_proper_olecranon"),
  R("i", "Antebrachial fascia over anconeus (lateral expansion)", ABF, SM(M5("distal"), TLA, TME, TLO), m(135) + ["keener2010"]),
  R("i", "Back of the elbow joint capsule", {"k": "capsule"}, None, G4, st=REC, note="the elbow capsule has no mesh on this page" + ND),
 ]}

# ---------------- elbow
EDB = {"y": [0, 0.15]}
S["common_flexor_tendon"] = {"note": "Mannan pp. 140-144. Measured from the five muscle meshes that share it.",
 "rows": [
  R("o", "Pronator teres, humeral head: upper front of the medial epicondyle", B("humerus"), src=m(140), part=q323("pronator_teres", "o")),
  R("o", "Flexor carpi radialis: medial epicondyle", B("humerus"), src=m(143), part=q323("flexor_carpi_radialis", "o")),
  R("o", "Palmaris longus: medial epicondyle", B("humerus"), src=m(143), part=q323("palmaris_longus", "o")),
  R("o", "Flexor carpi ulnaris, humeral head: medial epicondyle", B("humerus"), src=m(143), part=q323("flexor_carpi_ulnaris", "o")),
  R("o", "Flexor digitorum superficialis, humero-ulnar head: medial epicondyle", B("humerus"), SM(B4("proximal"), HUF), m(144), part=q323("flexor_digitorum_superficialis", "o")),
  R("o", "Ulnar collateral ligament, front part (flexor digitorum superficialis)", UCL, SM(M5("proximal"), HUF), m(144)),
 ]}
S["common_extensor_tendon"] = {"note": "Mannan pp. 154-155. Measured from the four muscle meshes that share it.",
 "rows": [
  R("o", "Extensor carpi radialis brevis: lateral epicondyle", B("humerus"), src=m(154) + ["zoner2010", "kacena2025"], part=q323("extensor_carpi_radialis_brevis", "o")),
  R("o", "Extensor digitorum: lateral epicondyle", B("humerus"), SM(B4("proximal"), "extensor_digitorum"), m(154) + ["zoner2010", "kacena2025"], part=q323("extensor_digitorum", "o")),
  R("o", "Extensor digiti minimi: lateral epicondyle", B("humerus"), src=m(155) + ["zoner2010"], part=q323("extensor_digiti_minimi", "o")),
  R("o", "Extensor carpi ulnaris, humeral head: lateral epicondyle", B("humerus"), src=m(155) + ["zoner2010"], part=q323("extensor_carpi_ulnaris", "o")),
  R("o", "Radial collateral ligament of the elbow (extensor carpi radialis brevis)", RCL, SM(M5("proximal"), "extensor_carpi_radialis_brevis"), m(154)),
 ]}
S["common_extensor_tendon"]["rows"][0]["also"] = ["extensor_carpi_radialis_brevis.origin_lateral_epicondyle"]
S["common_extensor_tendon"]["rows"][1]["also"] = ["extensor_digitorum.origin_lateral_epicondyle_footprint"]
S["ulnar_collateral_ligament_elbow"] = {"item": {"g": "lig", "n": "Ulnar (medial) collateral ligament of the elbow", "rg": "elbow", "mesh": ["ulnar_collateral_ligament"]},
 "note": "Camp 2018 (10 elbows): front bundle, back bundle and transverse ligament. The mesh is one sheet.",
 "rows": [
  R("o", "Medial epicondyle of the humerus", B("humerus"), B4(), ["camp2018"]),
  R("i", "Front bundle: sublime tubercle and the ridge below it", B("ulna"), B4(tb={"y": [0.8, 0.895]}), ["camp2018"], note="footprint 29.7 mm long, centred 7.6 mm below the tip of the tubercle"),
  R("i", "Back bundle: medial side of the olecranon", B("ulna"), B4(tb={"y": [0.9, 1], "z": [0, 0.4]}), G4 + ["camp2018"], st=REC, note="the bundle is in Camp 2018; its site on the bone is recalled"),
  R("i", "Transverse ligament (joins the front bundle)", {"k": "ligament"}, None, ["camp2018"], note="not separate in the mesh" + ND),
  R("i", "Flexor digitorum superficialis, humero-ulnar head (arises from it)", MS("tendon", HUF), M5(), m(144)),
 ]}
S["radial_collateral_ligament_elbow"] = {"item": {"g": "lig", "n": "Radial (lateral) collateral ligament of the elbow", "rg": "elbow", "mesh": ["radial_collateral_ligament"]},
 "note": "Camp 2019 (10 elbows) and Cohen 1997 (40 cadavers): radial, lateral ulnar and annular ligaments; the lateral and annular ligaments share a broad insertion on the ulna.",
 "rows": [
  R("o", "Lateral epicondyle of the humerus", B("humerus"), B4(), ["camp2019"], note="the ulnar band starts 10.7 mm below the epicondyle"),
  R("i", "Annular ligament of the radius", MS("ligament", "annular_ligament"), M5(), ["cohen1997"]),
  R("i", "Lateral ulnar band: supinator crest of the ulna", B("ulna"), B4(), ["camp2019", "cohen1997"], note="the mesh is the radial band only"),
  R("i", "Supinator (arises from it)", MS("tendon", "supinator"), M5(), m(157)),
  R("i", "Extensor carpi radialis brevis (arises from it)", MS("tendon", "extensor_carpi_radialis_brevis"), M5(), m(154)),
 ]}

# ---------------- fasciae and septa of the shoulder and arm
S["lateral_intermuscular_septum_arm"] = {"item": {"g": "fas", "n": "Lateral intermuscular septum of the arm", "rg": "arm", "mesh": ["lateral_intermuscular_septum_of_arm"]},
 "note": "Mannan p. 126; Tubbs 2009.",
 "rows": [
  R("o", "Lateral supracondylar ridge, up to the deltoid insertion", B("humerus"), B4(), m(126)),
  R("o", "Lateral epicondyle of the humerus", B("humerus"), B4("distal", tb={"y": [0, 0.16]}), m(126) + ["tubbs2009"]),
  R("o", "Deltoid tendon (continuous with it)", MS("tendon", PDEL, ADEL), M5("proximal"), ["tubbs2009", "stecco2008"] + m(126)),
  R("i", "Brachial fascia", BRF, M5(), m(126)),
  R("i", "Capsule of the elbow joint", {"k": "capsule"}, None, ["tubbs2009"], note="the elbow capsule has no mesh on this page" + ND),
  R("i", "Annular ligament of the radius (continuous with it)", MS("ligament", "annular_ligament"), M5("distal"), ["tubbs2009"]),
  R("i", "Brachialis (arises from it)", MS("tendon", "brachialis"), M5(), m(126, 130)),
  R("i", "Brachioradialis (arises from it)", MS("tendon", "brachioradialis"), M5(), m(126)),
  R("i", "Extensor carpi radialis longus (arises from it)", MS("tendon", "extensor_carpi_radialis_longus"), M5(), m(126)),
  R("i", "Extensor carpi radialis brevis (arises partly from it)", MS("tendon", "extensor_carpi_radialis_brevis"), M5(), ["tubbs2009"]),
  R("i", "Triceps, lateral head (arises from it)", MS("tendon", TLA), M5(), m(126, 135)),
  R("i", "Triceps, medial head (arises from it)", MS("tendon", TME), M5(), m(126)),
 ]}
S["medial_intermuscular_septum_arm"] = {"item": {"g": "fas", "n": "Medial intermuscular septum of the arm", "rg": "arm", "mesh": ["medial_intermuscular_septum_of_arm"]},
 "note": "Mannan p. 126.",
 "rows": [
  R("o", "Medial supracondylar ridge, up to the coracobrachialis insertion", B("humerus"), B4(), m(126)),
  R("o", "Medial epicondyle of the humerus", B("humerus"), B4("distal", tb={"y": [0, 0.13]}), m(126)),
  R("o", "Coracobrachialis, at its insertion", MS("tendon", "coracobrachialis"), M5("proximal"), m(126) + ["szewczyk2021"]),
  R("i", "Brachial fascia", BRF, M5(), m(126)),
  R("i", "Pectoralis major, expansion of the costal part", MS("tendon", PMS, PMA), M5(), ["stecco2008"]),
  R("i", "Brachialis (arises from it)", MS("tendon", "brachialis"), M5(), m(126, 130)),
  R("i", "Triceps, medial head (arises from it)", MS("tendon", TME), M5(), m(126, 135)),
  R("i", "Pronator teres (arises from it)", MS("tendon", "pronator_teres"), M5("distal"), m(126)),
 ]}
S["brachial_fascia"] = {"note": "Mannan p. 126; Stecco 2008 (30 shoulders): expansions of pectoralis major in front and medially, latissimus dorsi behind, deltoid behind and laterally.",
 "rows": [
  R("o", "Deltoid fascia", MS("fascia", "deltoid_fascia"), M5("proximal"), m(126)),
  R("o", "Axillary fascia", {"k": "fascia"}, None, m(126), note="no mesh on this page" + ND),
  R("o", "Pectoralis major (expansion)", MS("tendon", PMC, PMS, PMA), M5(), m(126) + ["stecco2008"]),
  R("o", "Latissimus dorsi (expansion)", MS("tendon", "latissimus_dorsi"), M5(), m(126) + ["stecco2008"]),
  R("o", "Deltoid (expansion)", MS("tendon", PDEL, ADEL), M5(), m(126) + ["stecco2008"]),
  R("i", "Medial and lateral epicondyles of the humerus", B("humerus"), B4("distal", tb=EDB), G4, st=REC, part="brachial_fascia.origin_q256"),
  R("i", "Lateral intermuscular septum", LSEP, M5(), m(126)),
  R("i", "Medial intermuscular septum", MSEP, M5(), m(126)),
  R("i", "Antebrachial fascia", ABF, M5("distal"), m(126)),
 ]}
S["brachial_fascia"]["rows"][0]["also"] = ["brachial_fascia.insertion_q256"]
S["deltoid_fascia"] = {"note": "Mannan pp. 103 and 126 for its continuity with the pectoral and brachial fasciae; the bony line is recalled.",
 "rows": [
  R("o", "Spine and acromion of the scapula", B("scapula"), B4(), G4, st=REC, part="deltoid_fascia.origin_q256"),
  R("o", "Lateral third of the clavicle", B("clavicle"), B4(), G4, st=REC, part="deltoid_fascia.insertion_q256"),
  R("o", "Trapezius, facing it across the spine and acromion", MS("tendon", "trapezius"), M5(), ["hawthorne2023"], note="the deltotrapezial layer"),
  R("i", "Pectoral fascia", MS("fascia", "pectoral_fascia"), M5(), m(103)),
  R("i", "Brachial fascia", BRF, M5("distal"), m(126)),
  R("i", "Infraspinous fascia", MS("fascia", "infraspinatus"), M5(), ["moccia2016"], note="no mesh of its own: the point is on infraspinatus, which it covers"),
 ]}
S["pectoral_fascia"] = {"note": "Mannan p. 103.",
 "rows": [
  R("o", "Clavicle, front surface", B("clavicle"), B4(), m(103), part="pectoral_fascia.insertion_q256"),
  R("o", "Front of the sternum", B("sternum"), B4(), m(103), part="pectoral_fascia.origin_q256"),
  R("i", "Deltoid fascia", MS("fascia", "deltoid_fascia"), M5(), m(103)),
  R("i", "Fascia of the abdominal wall", MS("fascia", "investing_abdominal_fascia"), M5("distal"), m(103)),
  R("i", "Axillary fascia", {"k": "fascia"}, None, m(103), note="no mesh on this page" + ND),
 ]}
S["clavipectoral_fascia"] = {"item": {"g": "fas", "n": "Clavipectoral fascia", "rg": "shoulder", "mesh": ["clavipectoral_fascia"]},
 "note": "Mannan p. 103: it splits round subclavius and round pectoralis minor.",
 "rows": [
  R("o", "Margins of the subclavian groove of the clavicle", B("clavicle"), B4("proximal"), m(103)),
  R("o", "1st costal cartilage", BG("costal_cartilage_of_first_rib", "ribs", "Costal cartilage 1"), B4(), m(103)),
  R("o", "Fascia of the first two intercostal spaces", MS("fascia", EIC), M5("proximal"), m(103), note="no mesh for the fascia: the point is on the external intercostal muscles"),
  R("i", "Coracoid process, blending with the coracoclavicular ligament", B("scapula"), B4(), m(103)),
  R("i", "Subclavius (enclosed by it)", MS("fascia", "subclavius"), M5(), m(103)),
  R("i", "Pectoralis minor (enclosed by it)", MS("fascia", "pectoralis_minor"), M5(), m(103)),
  R("i", "Axillary fascia", {"k": "fascia"}, None, G4, st=REC, note="no mesh on this page" + ND),
 ]}

# ---------------- ligaments of the shoulder
def GH(n, pl): return opt(pl, comp={"by": "y", "n": n, "of": 3})
LAB = MS("ligament", "glenoid_labrum")
S["glenohumeral_ligament_complex"] = {"note": "Three bands in the mesh: superior, middle, inferior. Chahla 2019 (review, 983 shoulders) for the usual sites; the literature is discordant.",
 "rows": [
  R("o", "Superior: front of the supraglenoid tubercle", B("scapula"), GH(1, B4()), ["chahla2019", "kask2010"]),
  R("o", "Superior: glenoid labrum (direct fibres)", LAB, GH(1, M5()), ["kask2010"]),
  R("o", "Middle: superior labrum", LAB, GH(2, M5()), ["chahla2019"]),
  R("o", "Inferior: glenoid rim, 2 to 4 o'clock", B("scapula"), GH(3, B4()), ["chahla2019"], part="glenohumeral_ligament_complex.origin_q256"),
  R("i", "Superior: lesser tubercle, beside the subscapularis insertion", B("humerus"), GH(1, B4()), ["chahla2019", "kask2010"]),
  R("i", "Superior: subscapularis tendon", MS("tendon", SSC), GH(1, M5()), ["arai2010"]),
  R("i", "Superior: coracohumeral ligament (no clear boundary)", MS("ligament", "coracohumeral_ligament"), GH(1, M5()), ["arai2010"]),
  R("i", "Superior: transverse humeral ligament (its upper part)", MS("ligament", "transverse_humeral_ligament"), GH(1, M5()), ["kask2010"]),
  R("i", "Middle: lesser tubercle", B("humerus"), GH(2, B4()), ["chahla2019"]),
  R("i", "Inferior: humerus near the surgical neck", B("humerus"), GH(3, B4()), ["chahla2019"], part="glenohumeral_ligament_complex.insertion_q256"),
 ]}
S["coracohumeral_ligament"] = {"note": "Arai 2014 (19 shoulders): from the horizontal limb and base of the coracoid, wrapping subscapularis and supraspinatus.",
 "rows": [
  R("o", "Horizontal limb and base of the coracoid process", B("scapula"), B4(), ["arai2014chl"], part="coracohumeral_ligament.origin_q256"),
  R("i", "Greater tubercle", B("humerus"), B4(tb=GTB), G4, st=REC, part="coracohumeral_ligament.insertion_q256"),
  R("i", "Lesser tubercle", B("humerus"), B4(tb={"y": [0.85, 1], "x": [0, 0.28]}), G4, st=REC),
  R("i", "Subscapularis tendon (wrapped by it)", MS("tendon", SSC), M5(), ["arai2014chl"]),
  R("i", "Supraspinatus tendon (wrapped by it)", MS("tendon", SSP), M5(), ["clark1992", "arai2014chl"]),
  R("i", "Transverse humeral ligament", MS("ligament", "transverse_humeral_ligament"), M5(), ["gleason2006"], note="its fibres run along the groove under that ligament"),
 ]}
S["coracoacromial_ligament"] = {"note": "One band in 16 %, two in 38 %, three or more in 46 % (Alraddadi 2017); two bands most often (Fealy 2005, 56 shoulders).",
 "rows": [
  R("o", "Coracoid process, lateral border", B("scapula"), opt(B4(), tb={"z": [0.72, 1], "y": [0.75, 0.905]}), G4 + ["alraddadi2017"], st=REC, part="coracoacromial_ligament.origin_q256", note="Alraddadi 2017: at the medial end of the coracoid in 75 %, at its back in 25 %"),
  R("i", "Acromion, front edge and medial side", B("scapula"), opt(B4(), tb={"y": [0.905, 1], "x": [0.78, 1]}), ["alraddadi2017", "fealy2005"], part="coracoacromial_ligament.insertion_q256", note="medial side in 60 %, front edge only in 40 % (Alraddadi 2017)"),
 ]}
S["acromioclavicular_ligament"] = {"note": "Hawthorne 2023 (12 shoulders): cutting deltoid and trapezius from round the capsule loosened the clavicle in rotation.",
 "rows": [
  R("o", "Lateral end of the clavicle", B("clavicle"), src=G4, st=REC, part="acromioclavicular_ligament.origin_q256"),
  R("i", "Acromion", B("scapula"), src=G4, st=REC, part="acromioclavicular_ligament.insertion_q256"),
  R("i", "Capsule of the acromioclavicular joint (it thickens it)", MS("capsule", "articular_capsule_of_acromioclavicular_joint"), M5(), G4, st=REC),
  R("i", "Deltoid (surrounds the capsule)", MS("tendon", CDEL, ADEL), M5(), ["hawthorne2023"]),
  R("i", "Trapezius (surrounds the capsule)", MS("tendon", "trapezius"), M5(), ["hawthorne2023"]),
 ]}
CON, TRZ = "conoid_ligament", "trapezoid_ligament"
S["coracoclavicular_ligament"] = {"note": "Two ligaments, two meshes. Takenaga 2019: conoid 40 mm and trapezoid 19 mm from the lateral end of the clavicle; Xue 2013: 36 and 22 mm.",
 "rows": [
  R("o", "Conoid: conoid tubercle of the clavicle", B("clavicle"), X(B4(), CON), ["takenaga2019", "xue2013"], part="coracoclavicular_ligament.origin_q256"),
  R("o", "Trapezoid: trapezoid line of the clavicle", B("clavicle"), X(B4(), TRZ), ["takenaga2019", "xue2013"]),
  R("i", "Conoid: medial border of the coracoid, near its base", B("scapula"), X(B4(), CON), ["salzmann2008", "xue2013"], part="coracoclavicular_ligament.insertion_q256"),
  R("i", "Trapezoid: upper surface of the coracoid, lateral to the conoid", B("scapula"), X(B4(), TRZ), ["salzmann2008", "xue2013"]),
  R("i", "Clavipectoral fascia (blends at the coracoid)", MS("fascia", "clavipectoral_fascia"), X(M5(), CON, TRZ), m(103)),
 ]}
S["superior_transverse_scapular_ligament"] = {"note": "No mesh of its own on this page, so nothing is drawn. Yang 2012 (103 shoulders): 11.2 mm long, a bony bridge instead in 4; omohyoid lay beside or partly on it in most.",
 "rows": [
  R("o", "Base of the coracoid process", B("scapula"), None, G4, st=REC, part="superior_transverse_scapular_ligament.origin_q256", note="the ligament has no mesh" + ND),
  R("i", "Medial margin of the suprascapular notch", B("scapula"), None, G4, st=REC, part="superior_transverse_scapular_ligament.insertion_q256", note="the ligament has no mesh" + ND),
  R("i", "Inferior belly of omohyoid (partly on the ligament)", MS("tendon", "omohyoid"), None, ["yang2012"], var=True, note="the ligament has no mesh" + ND),
 ]}
S["transverse_humeral_ligament"] = {"note": "CONTESTED: Gleason 2006 found no separate ligament, only fibres of subscapularis crossing the groove, with supraspinatus and the coracohumeral ligament; Kask 2010: its upper part is the superior glenohumeral ligament.",
 "rows": [
  R("o", "Greater tubercle, edge of the groove", B("humerus"), B4(tb={"y": [0.85, 1], "x": [0.39, 1]}), G4 + ["gleason2006"], st="contested", part="transverse_humeral_ligament.origin_q256", note="a ligament in textbooks (recalled); tendon fibres in Gleason 2006"),
  R("i", "Lesser tubercle, edge of the groove", B("humerus"), B4(tb={"y": [0.85, 1], "x": [0, 0.35]}), G4 + ["gleason2006"], st="contested", part="transverse_humeral_ligament.insertion_q256", note="a ligament in textbooks (recalled); tendon fibres in Gleason 2006"),
  R("i", "Subscapularis tendon (its superficial fibres cross the groove)", MS("tendon", SSC), M5(), ["gleason2006"]),
  R("i", "Supraspinatus tendon", MS("tendon", SSP), M5(), ["gleason2006"]),
  R("i", "Coracohumeral ligament", MS("ligament", "coracohumeral_ligament"), M5(), ["gleason2006"]),
 ]}
def SCL(n, pl): return opt(pl, comp={"by": "z", "n": n, "of": 2})
S["sternoclavicular_ligament"] = {"note": "Two bands in the mesh, front and back. The costoclavicular ligament, the largest of the joint (Lee 2014, 11 joints), has no mesh.",
 "rows": [
  R("o", "Front band: manubrium, beside the clavicular notch", B("sternum"), SCL(1, B4()), G4, st=REC, part="sternoclavicular_ligament.origin_q256"),
  R("o", "Back band: back of the manubrium", B("sternum"), SCL(2, B4()), G4, st=REC),
  R("i", "Front band: front of the medial end of the clavicle", B("clavicle"), SCL(1, B4()), G4, st=REC, part="sternoclavicular_ligament.insertion_q256"),
  R("i", "Back band: back of the medial end of the clavicle", B("clavicle"), SCL(2, B4()), ["lee2014sc"]),
  R("i", "Capsule of the sternoclavicular joint (they thicken it)", MS("capsule", "articular_capsule_of_sternoclavicular_joint"), M5(), G4, st=REC),
 ]}
S["interclavicular_ligament"] = {"note": "Recalled; the two clavicles are given as 'origin' and the sternum as 'insertion', by convention.",
 "rows": [
  R("o", "Medial end of the right clavicle", BG("clavicle_r", "clavicle", "Right clavicle"), B4(), G4, st=REC, part="interclavicular_ligament.origin_q256"),
  R("o", "Medial end of the left clavicle", BG("clavicle_l", "clavicle", "Left clavicle"), B4(), G4, st=REC, part="interclavicular_ligament.insertion_q256"),
  R("i", "Jugular notch of the sternum", B("sternum"), B4(), G4, st=REC),
  R("i", "Capsules of the sternoclavicular joints", MS("capsule", "articular_capsule_of_sternoclavicular_joint_r", "articular_capsule_of_sternoclavicular_joint_l"), M5(), G4, st=REC),
 ]}

# ---------------- chest wall
S["pectoralis_minor"] = {"note": "Mannan p. 106. Umatani 2026 (22 shoulders): medial surface of the coracoid in 11, upper or medial-to-upper surface in 11. Lee 2018: unusual insertions in about 23 %.",
 "rows": [
  RR("o", "3rd rib, outer surface near its cartilage", 3, m(106)),
  RR("o", "4th rib, outer surface near its cartilage", 4, m(106)),
  RR("o", "5th rib, outer surface near its cartilage", 5, m(106)),
  RR("o", "2nd rib", 2, ["lee2018pmi"], pl={"rule": "none"}, var=True, note="extra slip; not in this mesh" + ND),
  R("o", "Fascia over the external intercostal muscles", MS("fascia", EIC), M5("distal"), m(106), note="no mesh for the fascia: the point is on the muscles"),
  R("i", "Coracoid process, medial border and upper surface", B("scapula"), src=m(106) + ["umatani2026"], part="pectoralis_minor.insertion_coracoid_medial_surface"),
  R("i", "Coracoid process, upper surface towards the shoulder joint", B("scapula"), None, ["umatani2026"], part="pectoralis_minor.insertion_coracoid_superior_surface", var=True, note="11 of 22 shoulders; one tendon end in the mesh" + ND),
  R("i", "Shoulder joint capsule (tendon crossing the coracoid)", {"k": "capsule"}, None, ["lee2018pmi"], var=True, note=CAPS),
 ]}
for _r in S["pectoralis_minor"]["rows"][:3]: _r["also"] = [q323("pectoralis_minor", "o")]
S["subclavius"] = {"note": "Mannan pp. 103 and 106.",
 "rows": [
  CC("o", "1st costal cartilage", 1, m(106)),
  RR("o", "1st rib, beside the cartilage", 1, m(106), part=q323("subclavius", "o")),
  R("i", "Subclavian groove, under surface of the clavicle", B("clavicle"), src=m(106), part=q323("subclavius", "i")),
  R("i", "Clavipectoral fascia (encloses it)", MS("fascia", "clavipectoral_fascia"), M5(), m(103)),
 ]}
def IC(n, k): return opt(B4(), comp={"by": "y", "n": n if k == 11 else n - 1, "of": k})
def ICM(key, name, mesh, of, spaces, src, st, ends, note):
    lo, li = ends
    return {"item": {"g": "mus", "n": name, "rg": "trunk", "mesh": [mesh]}, "note": note, "rows":
            [RR("o", f"Space {n}: {lo} of rib {n}", n, src, st, IC(n, of)) for n in spaces] + [RR("i", f"Space {n}: {li} of rib {n + 1}", n + 1, src, st, IC(n, of)) for n in spaces]}
S["external_intercostals"] = ICM("external_intercostals", "External intercostal muscles", EIC, 11, (1, 3, 5, 7, 9, 11), m(399), "verified", ("lower border", "upper border, outer lip,"), "Eleven on each side, one per space; every second space is drawn. Mannan p. 399.")
S["external_intercostals"]["rows"] += [
  R("i", "External intercostal membrane, in front of the rib-cartilage junction", MS("membrane", "external_intercostal_membrane"), M5(), m(399)),
  R("i", "Superior costotransverse ligament, behind", {"k": "ligament"}, None, m(399), note="this ligament has no mesh on this page" + ND)]
S["internal_intercostals"] = ICM("internal_intercostals", "Internal intercostal muscles", IIC, 10, (2, 4, 6, 8, 11), m(399), "verified", ("costal groove", "upper border, inner lip,"), "One per space; the mesh has spaces 2 to 11, of which five are drawn. Mannan p. 399.")
S["internal_intercostals"]["rows"] += [
  CC("o", "Space 3: costal cartilage of rib 3", 3, m(399), pl=IC(3, 10)),
  R("i", "Internal intercostal membrane, behind the angle of the rib", MS("membrane", "internal_intercostal_membrane"), M5(), m(399))]
S["internal_intercostals"]["rows"].sort(key=lambda r: "oi".index(r["r"]))
S["innermost_intercostals"] = ICM("innermost_intercostals", "Innermost intercostal muscles", NIC, 9, (2, 4, 6, 8, 10), G4, REC, ("costal groove", "upper border, inner side,"), "Part of transversus thoracis in Mannan p. 406; the edges are recalled. The mesh has spaces 2 to 10.")
S["transversus_thoracis"] = {"note": "Sternocostalis in Mannan p. 406.",
 "rows": [
  R("o", "Back of the lower three pieces of the body of the sternum", B("sternum"), B4(tb={"y": [0, 0.5]}), m(406), part=q323("transversus_thoracis", "o")),
  R("o", "Back of the xiphoid process", BG("xiphoid_process", "sternum", "Xiphoid process"), B4(), m(406)),
  *[CC("o", f"Costal cartilage {n}, back, near the sternum", n, m(406), pl=opt(B4(), tb={"x": [0, 0.5]})) for n in (5, 6, 7)],
  *[CC("i", f"Costal cartilage {n}, back, near the rib", n, m(406), pl=opt(B4(), tb={"x": [0.4, 1]})) for n in (2, 3, 4, 5, 6)],
 ]}
S["transversus_thoracis"]["rows"][5]["also"] = [q323("transversus_thoracis", "i")]

# ---------------- diaphragm
def SD(s, k="sx"): return {k: s}
def CR(s, n, src, st="verified", **k):
    return VR("o", f"{'Right' if s == 'r' else 'Left'} crus: body of {n.upper()}", n, BDB, src, st, opt(B4(), sx=s), **k)
DIA = [R("o", "Back of the xiphoid process", BG("xiphoid_process", "sternum", "Xiphoid process"), B4(), m(431))]
for _s, _w in (("r", "Right"), ("l", "Left")):
    DIA += [CC("o", f"{_w}: costal cartilage {n}", n, m(431), side=_s) for n in (7, 8, 9, 10)]
    DIA += [R("o", f"{_w}: tip of rib {n} (its cartilage has no mesh)", BG(f"{ORB[n]}_rib_{_s}", "ribs", f"Rib {n}"), B4(), m(431)) for n in (11, 12)]
DIA[1]["also"] = ["diaphragm.origin_q323"]
DIA += [
  CR("r", "l1", ["kawahara1996"], note="Kawahara 1996 (21 cadavers): from L1-L2 in 1, L2 in 2, L2-L3 in 14, L3-L4 in 4; Khadanovich 2025: L2 to L4", var=True),
  CR("r", "l2", ["khadanovich2025", "kawahara1996"], part="diaphragm.origin_right_crus"),
  CR("r", "l3", m(431) + ["khadanovich2025", "kawahara1996"]),
  CR("r", "l4", ["khadanovich2025"], st="contested", note="Khadanovich 2025 (10 cadavers): L2 to L4; Mannan p. 431 gives L3 alone; L3-L4 in 4 of 21 in Kawahara 1996"),
  R("o", "Right crus: disc between L2 and L3", MS("ligament", "intervertebral_disc_l2_l3"), opt(M5(), sx="r"), ["khadanovich2025"]),
  CR("l", "l1", m(431) + ["khadanovich2025"], part="diaphragm.origin_left_crus"),
  CR("l", "l2", m(431) + ["khadanovich2025", "kawahara1996"]),
  CR("l", "l3", ["khadanovich2025", "kawahara1996"], st="contested", note="L1 to L3 in Khadanovich 2025 and L2-L3 in 11 of 21 in Kawahara 1996; Mannan p. 431 stops at L2"),
]
for _s, _w in (("r", "Right"), ("l", "Left")):
    DIA += [
      R("o", f"{_w} medial arcuate ligament (over psoas major)", MS("ligament", "psoas_major_" + _s), M5(), m(431) + ["dam2017"], note="the ligament has no mesh: the point is on psoas major, which it bridges"),
      R("o", f"{_w} lateral arcuate ligament (over quadratus lumborum, from L1 to rib 12)", MS("ligament", "quadratus_lumborum_" + _s), M5(), m(431, 337) + ["dam2017"], note="the ligament has no mesh: the point is on quadratus lumborum, which it bridges"),
      R("o", f"{_w}: interdigitates with transversus abdominis", MS("tendon", "transversus_abdominis_" + _s), M5(), m(330))]
DIA += [R("i", "Central tendon", {"k": "tendon"}, None, G4, st=REC, part="diaphragm.insertion_q323", note="the tendon is not separate in the mesh" + ND)]
S["diaphragm"] = {"note": "Mannan p. 431. CONTESTED height of the crura: right L3, left L1-L2 (Mannan); right L2-L4, left L1-L3 (Khadanovich 2025, 10 cadavers); most often L2-L3 on both sides (Kawahara 1996, 21 cadavers).", "rows": DIA}
S["central_tendon_diaphragm"] = {"note": "No mesh of its own on this page, so nothing is drawn.",
 "rows": [
  R("o", "Muscle fibres of the diaphragm, from all sides", MS("tendon", "diaphragm"), None, G4, st=REC, note="the central tendon is not separate in the mesh" + ND),
  R("i", "Fibrous pericardium (fused with its upper surface)", {"k": "membrane"}, None, G4, st=REC, note="the central tendon is not separate in the mesh" + ND),
 ]}

# ---------------- abdominal wall
ILC = {"y": [0.5, 1], "x": [0.35, 1]}         # iliac crest on the hip bone's box
PBC = {"x": [0, 0.33], "y": [0.1, 0.34]}      # pubic crest and pecten
def PUB(**k): return B4("distal", tb=PBC, **k)
S["internal_oblique"] = {"note": "Mannan p. 330. CONTESTED inguinal origin: lateral two-thirds of the ligament (Mannan); the iliopsoas fascia rather than the ligament (Acland 2008, 15 cadavers).",
 "rows": [
  R("o", "Inguinal ligament, lateral two-thirds", MS("ligament", "inguinal_ligament"), M5("distal"), m(330) + ["acland2008"], st="contested", note="Mannan p. 330 against Acland 2008 (see the note of the structure)"),
  R("o", "Iliac crest, intermediate line", B("hip_bone"), B4(tb=ILC), m(330), part=q323("internal_oblique", "o")),
  R("o", "Thoracolumbar fascia", MS("fascia", *PLT), M5(), m(330)),
  *[RR("i", f"Rib {n}, lower border", n, m(330)) for n in (10, 11, 12)],
  CC("i", "Costal cartilage 7 (aponeurosis)", 7, m(330)), CC("i", "Costal cartilage 8 (aponeurosis)", 8, m(330)), CC("i", "Costal cartilage 9 (aponeurosis)", 9, m(330)),
  R("i", "Xiphoid process (aponeurosis)", BG("xiphoid_process", "sternum", "Xiphoid process"), B4(), m(330)),
  R("i", "Linea alba", MS("aponeurosis", "linea_alba"), M5(), m(330, 312)),
  R("i", "Rectus sheath, both walls", MS("aponeurosis", "rectus_abdominis"), M5(), m(307), note="the sheath has no mesh: the point is on rectus abdominis, which it encloses"),
  R("i", "Pubic crest and pecten, through the conjoint tendon", B("hip_bone"), PUB(), m(330, 332)),
 ]}
S["internal_oblique"]["rows"][3]["also"] = [q323("internal_oblique", "i")]
S["transversus_abdominis"] = {"note": "Mannan pp. 330-331. Urquhart 2005: 5.2 cm of its height reaches the lumbar spine through the thoracolumbar fascia; Barker 2007 (18 cadavers): through the middle layer, to the tips of the lumbar transverse processes.",
 "rows": [
  R("o", "Inguinal ligament, lateral third", MS("ligament", "inguinal_ligament"), M5("distal"), m(330) + ["acland2008"], st="contested", note="Acland 2008 (15 cadavers): from the iliopsoas fascia, not the ligament"),
  R("o", "Iliac crest, front two-thirds of the inner lip", B("hip_bone"), B4(tb=ILC), m(330)),
  R("o", "Thoracolumbar fascia, middle layer, to the lumbar transverse processes", MS("fascia", *MLT), M5(), m(330) + ["barker2007", "urquhart2005"]),
  *[CC("o", f"Costal cartilage {n}, inner surface", n, m(330)) for n in (7, 8, 9, 10)],
  *[RR("o", f"Tip of rib {n} (its cartilage has no mesh)", n, m(330)) for n in (11, 12)],
  R("o", "Diaphragm (the slips interdigitate)", MS("tendon", "diaphragm"), M5(), m(330)),
  R("i", "Linea alba", MS("aponeurosis", "linea_alba"), M5(), m(331, 312)),
  R("i", "Xiphoid process (aponeurosis)", BG("xiphoid_process", "sternum", "Xiphoid process"), B4(), G4, st=REC),
  R("i", "Rectus sheath", MS("aponeurosis", "rectus_abdominis"), M5(), m(307), note="the sheath has no mesh: the point is on rectus abdominis, which it encloses"),
  R("i", "Pubic crest and pecten, through the conjoint tendon", B("hip_bone"), PUB(), m(331, 332)),
 ]}
S["transversus_abdominis"]["rows"][3]["also"] = [q323("transversus_abdominis", "o")]
S["transversus_abdominis"]["rows"][-1]["also"] = [q323("transversus_abdominis", "i")]
S["conjoint_tendon"] = {"note": "Mannan p. 332: the fused lower aponeuroses of internal oblique and transversus abdominis. Measured from those two muscle meshes.",
 "rows": [
  R("o", "Internal oblique, lowest fibres", MS("tendon", "internal_oblique"), SM(M5("distal"), "transversus_abdominis"), m(332)),
  R("o", "Transversus abdominis, lowest fibres", MS("tendon", "transversus_abdominis"), SM(M5("distal"), "internal_oblique"), m(332)),
  R("i", "Pubic crest and pecten pubis", B("hip_bone"), SM(PUB(), "internal_oblique", "transversus_abdominis"), m(332)),
  R("i", "Front wall of the rectus sheath", MS("aponeurosis", "rectus_abdominis"), SM(M5("distal"), "internal_oblique", "transversus_abdominis"), m(332), note="the sheath has no mesh: the point is on rectus abdominis"),
  R("i", "Linea alba", MS("aponeurosis", "linea_alba"), SM(M5("distal"), "internal_oblique", "transversus_abdominis"), m(332, 312)),
 ]}
S["pyramidalis"] = {"note": "Mannan p. 311. Present in about 90 % of people, on both sides in 82 % (Cirocchi 2021, 1548 sides).",
 "rows": [
  R("o", "Front of the pubic crest", B("hip_bone"), B4("distal", tb=PBC), m(311), part=q323("pyramidalis", "o")),
  R("o", "Anterior pubic ligament", {"k": "ligament"}, None, m(311) + ["pieroh2021", "schilders2017"], note="this ligament has no mesh on this page" + ND),
  R("i", "Linea alba, midway between umbilicus and symphysis", MS("aponeurosis", "linea_alba"), M5("proximal"), m(311), part=q323("pyramidalis", "i")),
 ]}
S["conjoint_tendon"]["rows"][2]["also"] = [q323("internal_oblique", "o")]      # the record's only row: the same words, placed on the iliac crest
def TWO(*n): return [f"{x}_{s}" for x in n for s in "rl"]
def NOTE2(t): return t + "; the point is where the right one comes closest"
S["linea_alba"] = {"note": "Mannan p. 312. Axer 2001: a meshwork of oblique and transverse fibres continuous with the rectus sheaths, without single lines of crossing.",
 "rows": [
  R("o", "Xiphoid process", BG("xiphoid_process", "sternum", "Xiphoid process"), B4(), m(312), part="linea_alba.origin_q256"),
  R("i", "Pubic symphysis", MS("ligament", "pubic_symphysis_disc"), M5(), m(312), part="linea_alba.insertion_q256"),
  *[R("i", f"{t} (aponeurosis), {w}", MS("aponeurosis", f"{x}_{s}"), M5(), m(312) + ["axer2001"]) for x, t in (("external_oblique", "External oblique"), ("internal_oblique", "Internal oblique"), ("transversus_abdominis", "Transversus abdominis")) for s, w in (("r", "right"), ("l", "left"))],
  *[R("i", f"Pyramidalis, {w}", MS("tendon", f"pyramidalis_{s}"), M5(), m(311, 312)) for s, w in (("r", "right"), ("l", "left"))],
  R("i", "Transversalis fascia", MS("fascia", "transversalis_fascia_r"), M5(), m(324)),
 ]}
S["transversalis_fascia"] = {"note": "Mannan p. 324. One mesh covers both sides; the points are on the right.",
 "rows": [
  R("o", "Fascia under the diaphragm", MS("fascia", "diaphragmatic_fascia"), M5("proximal"), m(324)),
  R("o", "Anterior layer of the thoracolumbar fascia", MS("fascia", *ALT), M5(), m(324)),
  R("o", "Inner lip of the iliac crest, front two-thirds", B("hip_bone"), B4(tb=ILC), m(324)),
  R("i", "Inguinal ligament, lateral half", MS("ligament", "inguinal_ligament"), M5("distal"), m(324)),
  R("i", "Pecten pubis and conjoint tendon", B("hip_bone"), PUB(), m(324)),
  R("i", "Fascia of the other side, along the linea alba", MS("aponeurosis", "linea_alba"), M5(), m(324)),
  R("i", "Transversus abdominis (lines it)", MS("fascia", "transversus_abdominis"), M5(), m(324)),
 ]}
for _r in S["transversalis_fascia"]["rows"]: _r["pl"]["sx"] = "r"
S["quadratus_lumborum"] = {"note": "Mannan p. 338. Barker 2007 (18 cadavers): lateral border of the transverse processes, upper and lower corners. Phillips 2008 (6 cadavers): about half of the fascicles reach rib 12; number and size vary.",
 "rows": [
  R("o", "Iliolumbar ligament", MS("ligament", "iliolumbar_ligament"), M5(), m(338)),
  R("o", "Inner lip of the iliac crest, back third", B("hip_bone"), src=m(338), part=q323("quadratus_lumborum", "o")),
  RR("i", "Rib 12, medial half of the lower front surface", 12, m(338) + ["phillips2008"], part=q323("quadratus_lumborum", "i"), pl=B4()),
  *[TP("i", f"l{n}", m(338) + ["barker2007"], lab=f"Transverse process of L{n}, tip") for n in (1, 2, 3, 4)],
  R("i", "Anterior layer of the thoracolumbar fascia (covers its front)", MS("fascia", *ALT), M5(), m(337)),
  R("i", "Middle layer of the thoracolumbar fascia (covers its back)", MS("fascia", *MLT), M5(), m(337)),
 ]}
S["quadratus_lumborum"]["rows"][3]["also"] = ["quadratus_lumborum.attachment_transverse_process_lateral_border"]

# ---------------- thoracolumbar fascia
SIP = MS("ligament", "posterior_sacro_iliac_ligament")
BCR = {"x": [0.2, 0.7], "y": [0.6, 1], "z": [0, 0.35]}        # back of the iliac crest
S["posterior_layer_tlf"] = {"add_mesh": {"l": ["posterior_layer_of_thoracolumbar_fascia"]}, "note": "Mannan pp. 336-337; Willard 2012. Loukas 2008 (40 cadavers): its thoracic part (vertebral aponeurosis) runs from the thoracic spines to the rib angles.",
 "rows": [
  SP("o", "t11", ["loukas2008va"] + m(337), lab="Thoracic spinous processes (T11)"),
  SP("o", "l1", m(337)), SP("o", "l5", m(337)),
  R("o", "Median sacral crest", B("sacrum"), B4(), m(337)),
  R("o", "Supraspinous ligament", MS("ligament", "supraspinous_ligament"), M5(), m(337) + ["johnson2002"]),
  R("o", "Outer lip of the iliac crest, back quarter", B("hip_bone"), B4(tb=BCR), m(337)),
  R("i", "Middle layer, at the lateral border of erector spinae", MS("fascia", *MLT), M5(), m(337)),
  R("i", "Latissimus dorsi (arises from it)", MS("aponeurosis", "latissimus_dorsi"), M5(), m(121) + ["willard2012"]),
  R("i", "Serratus posterior inferior (arises from it)", MS("aponeurosis", "serratus_posterior_inferior"), M5("proximal"), m(337) + ["willard2012"]),
  R("i", "Internal oblique", MS("tendon", "internal_oblique"), M5(), m(330)),
 ]}
S["middle_layer_tlf"] = {"add_mesh": {"l": ["middle_layer_of_thoracolumbar_fascia"]}, "note": "Mannan p. 337. Barker 2007 (18 cadavers): thickest at the transverse processes. Saker 2016: the lumbocostal ligament, from L1 (L1 and L2 in 75 %) to rib 12, blends with it on every side.",
 "rows": [
  TP("o", "l3", m(337) + ["barker2007"], lab="Tips of the lumbar transverse processes (L3)"),
  R("o", "Intertransverse ligaments", MS("ligament", "intertransverse_ligament"), M5(), m(337)),
  RR("o", "Rib 12, lower border, and the lumbocostal ligament", 12, m(337) + ["saker2016"]),
  R("o", "Iliac crest", B("hip_bone"), B4(tb=BCR), m(337)),
  R("i", "Anterior layer", MS("fascia", *ALT), M5(), m(337)),
  R("i", "Posterior layer", MS("fascia", *PLT), M5(), m(337)),
  R("i", "Transversus abdominis (acts on the lumbar spine through it)", MS("tendon", "transversus_abdominis"), M5(), ["barker2007"]),
  R("i", "Quadratus lumborum (covers its back)", MS("fascia", "quadratus_lumborum"), M5(), m(337)),
 ]}
S["anterior_layer_tlf"] = {"add_mesh": {"l": ["anterior_layer_of_thoracolumbar_fascia"]}, "note": "Mannan p. 337: thin; its thickened upper edge is the lateral arcuate ligament.",
 "rows": [
  TP("o", "l1", m(337), lab="Front of the lumbar transverse processes (L1)", part="anterior_layer_tlf.origin_q256"),
  TP("o", "l4", m(337), lab="Front of the lumbar transverse processes (L4)"),
  R("o", "Iliolumbar ligament", MS("ligament", "iliolumbar_ligament"), M5("distal"), m(337)),
  R("o", "Inner lip of the iliac crest", B("hip_bone"), B4(tb={"x": [0.2, 0.7], "y": [0.6, 1]}), m(337)),
  RR("i", "Rib 12, lower border (lateral arcuate ligament)", 12, m(337), part="anterior_layer_tlf.insertion_q256", pl=B4()),
  R("i", "Middle layer, at the lateral border of quadratus lumborum", MS("fascia", *MLT), M5(), m(337)),
  R("i", "Transversalis fascia", MS("fascia", "transversalis_fascia"), M5(), m(337, 324)),
  R("i", "Diaphragm (arises from the lateral arcuate ligament)", MS("tendon", "diaphragm"), M5("proximal"), m(431, 337)),
 ]}

# ---------------- back: superficial muscles
SSL, NUC, ISL = MS("ligament", "supraspinous_ligament"), MS("ligament", "nuchal_ligament"), MS("ligament", "interspinous_ligament")
MBS = {"x": [0, 0.3]}        # medial border of the scapula
S["rhomboid_major"] = {"note": "Mannan pp. 192-193. Johnson 2002: its tendon helps to form the upper thoracic supraspinous ligament.",
 "rows": [
  *[SP("o", f"t{n}", m(192)) for n in (2, 3, 4, 5)],
  R("o", "Supraspinous ligament", SSL, M5(), m(192) + ["johnson2002"]),
  R("i", "Medial border of the scapula, below the spine", B("scapula"), src=m(192), part=q323("rhomboid_major", "i")),
 ]}
S["rhomboid_major"]["rows"][0]["also"] = [q323("rhomboid_major", "o")]
S["rhomboid_minor"] = {"note": "Mannan pp. 192-193. Mercer 2003 (10 cadavers): it interweaves with trapezius and splenius capitis in the dorsal raphe of the nuchal ligament.",
 "rows": [
  R("o", "Nuchal ligament, lower part", NUC, M5(), m(193) + ["mercer2003"]),
  SP("o", "c7", m(193)), SP("o", "t1", m(193)),
  R("i", "Medial border of the scapula, at the root of the spine", B("scapula"), src=m(193), part=q323("rhomboid_minor", "i")),
 ]}
S["rhomboid_minor"]["rows"][1]["also"] = [q323("rhomboid_minor", "o")]
S["levator_scapulae"] = {"note": "Mannan p. 86.",
 "rows": [
  *[TP("o", f"c{n}", m(86), lab=f"Transverse process of C{n}" + (", posterior tubercle" if n > 2 else "")) for n in (1, 2, 3, 4)],
  R("i", "Medial border of the scapula, from the superior angle to the spine", B("scapula"), src=m(86), part=q323("levator_scapulae", "i")),
 ]}
S["levator_scapulae"]["rows"][0]["also"] = [q323("levator_scapulae", "o")]
S["serratus_posterior_superior"] = {"note": "Mannan p. 407.",
 "rows": [
  R("o", "Nuchal ligament, lower part", NUC, M5(), m(407)),
  *[SP("o", v, m(407)) for v in ("c7", "t1", "t2", "t3")],
  R("o", "Supraspinous ligament", SSL, M5(), m(407)),
  *[RR("i", f"Rib {n}, upper border, lateral to its angle", n, m(407)) for n in (2, 3, 4, 5)],
 ]}
S["serratus_posterior_superior"]["rows"][1]["also"] = [q323("serratus_posterior_superior", "o")]
S["serratus_posterior_superior"]["rows"][6]["also"] = [q323("serratus_posterior_superior", "i")]
S["serratus_posterior_inferior"] = {"note": "Mannan pp. 407-408. Willard 2012: its aponeurosis lies between the two laminae of the posterior layer of the thoracolumbar fascia.",
 "rows": [
  R("o", "Posterior layer of the thoracolumbar fascia", MS("fascia", *PLT), M5(), m(407) + ["willard2012"]),
  *[SP("o", v, m(407)) for v in ("t11", "t12", "l1", "l2")],
  R("o", "Supraspinous ligament", SSL, M5(), m(407)),
  *[RR("i", f"Rib {n}, lower border, lateral to its angle", n, m(408)) for n in (9, 10, 11, 12)],
 ]}
S["serratus_posterior_inferior"]["rows"][1]["also"] = [q323("serratus_posterior_inferior", "o")]
S["serratus_posterior_inferior"]["rows"][6]["also"] = [q323("serratus_posterior_inferior", "i")]
S["levatores_costarum"] = {"note": "Mannan p. 407: twelve on each side, each from a transverse process to the rib below, between tubercle and angle. Three of the twelve are drawn.",
 "rows": [TP("o", v, m(407)) for v in ("c7", "t5", "t11")] + [RR("i", f"Rib {n}, from {v}", n, m(407)) for n, v in ((1, "C7"), (6, "T5"), (12, "T11"))]}
S["levatores_costarum"]["rows"][0]["also"] = [q323("levatores_costarum", "o")]
S["levatores_costarum"]["rows"][3]["also"] = [q323("levatores_costarum", "i")]

# ---------------- back: erector spinae
def RA(r, n, src, lab=None, st="verified", pl=None, **k): return RR(r, lab or f"Angle of rib {n}", n, src, st, pl, **k)
S["iliocostalis"] = {"note": "Mannan pp. 337-338: lumborum, thoracis and cervicis. The cervical part is a mesh of its own. Six of the twelve rib slips are drawn.",
 "rows": [
  R("o", "Iliac crest, dorsal segment", B("hip_bone"), B4(tb=BCR), m(337), part=q323("iliocostalis", "o")),
  R("o", "Lateral sacral crest", B("sacrum"), B4(), m(337)),
  R("o", "Dorsal sacroiliac ligament", SIP, M5("distal"), m(337)),
  RA("o", 8, m(338), "Thoracic part: angle of rib 8 (from ribs 7 to 12)"),
  RA("o", 4, m(338), "Cervical part: angle of rib 4 (from ribs 3 to 6)", pl=SM(B4(), "iliocostalis_colli_muscle")),
  *[RA("i", n, m(337), f"Lumbar part: angle of rib {n} (ribs 7 to 12)") for n in (7, 9, 11)],
  *[RA("i", n, m(338), f"Thoracic part: angle of rib {n} (ribs 1 to 6)") for n in (2, 4, 6)],
  *[TP("i", f"c{n}", m(338), lab=f"Cervical part: transverse process of C{n}, posterior tubercle", pl=SM(B4(), "iliocostalis_colli_muscle")) for n in (4, 5, 6)],
 ]}
S["iliocostalis"]["rows"][5]["also"] = [q323("iliocostalis", "i")]
LCO, LCA = "longissimus_colli_muscle", "longissimus_capitis_muscle"
S["longissimus"] = {"note": "Mannan p. 338: thoracis, cervicis and capitis. The neck parts are meshes of their own. Of the segmental slips, the named ones are drawn.",
 "rows": [
  R("o", "Sacrum, common tendon of erector spinae", B("sacrum"), B4(), m(337, 338)),
  SP("o", "l3", m(338), lab="Lumbar spinous processes (L3)"),
  TP("o", "l3", m(338), lab="Lumbar transverse and accessory processes (L3)"),
  R("o", "Supraspinous ligament", SSL, M5(), m(337) + ["johnson2002"]),
  R("o", "Dorsal sacroiliac ligament", SIP, M5("distal"), m(337)),
  TP("o", "t3", m(338), lab="Cervical part: transverse processes of T1 to T5 (T3)", pl=SM(B4(), LCO)),
  TP("o", "t2", m(338), lab="Head part: transverse processes of T1 to T5 (T2)", pl=SM(B4(), LCA)),
  VR("o", "Head part: articular processes of C4 to C7 (C6)", "c6", {"x": [0.3, 1]}, m(338), pl=SM(B4(), LCA)),
  *[TP("i", f"t{n}", m(338), lab=f"Thoracic part: transverse process of T{n} (T1 to T12)") for n in (4, 8, 11)],
  *[RR("i", f"Thoracic part: rib {n}, between angle and tubercle (ribs 3 to 12)", n, m(338)) for n in (3, 6, 10)],
  *[TP("i", f"c{n}", m(338), lab=f"Cervical part: transverse process of C{n} (C2 to C6)", pl=SM(B4(), LCO)) for n in (2, 4)],
  R("i", "Head part: mastoid process", B("temporal"), SM(B4("proximal"), LCA), m(338, 93)),
 ]}
S["longissimus"]["rows"][0]["also"] = [q323("longissimus", "o")]
S["longissimus"]["rows"][8]["also"] = [q323("longissimus", "i")]
SPC = "spinalis_colli_muscle"
S["spinalis"] = {"note": "Mannan p. 338: thoracis and cervicis; spinalis capitis blends with semispinalis capitis. The cervical part is a mesh of its own.",
 "rows": [
  *[SP("o", v, m(338), lab=f"Thoracic part: spinous process of {v.upper()}") for v in ("t11", "t12", "l1", "l2")],
  SP("o", "c7", m(338), lab="Cervical part: spinous process of C7", pl=SM(B4(), SPC)),
  SP("o", "t1", m(338), lab="Cervical part: spinous process of T1", pl=SM(B4(), SPC)),
  R("o", "Cervical part: nuchal ligament, lowest part", NUC, SM(M5(), SPC), m(338)),
  *[SP("i", f"t{n}", m(338), lab=f"Thoracic part: spinous process of T{n} (T1 to T6)") for n in (2, 4, 6)],
  SP("i", "c2", m(338), lab="Cervical part: spinous process of the axis", pl=SM(B4("proximal"), SPC)),
 ]}
S["spinalis"]["rows"][0]["also"] = [q323("spinalis", "o")]
S["spinalis"]["rows"][7]["also"] = [q323("spinalis", "i")]
S["semispinalis_thoracis"] = {"note": "Recalled. Each slip spans about five segments.",
 "rows": [
  *[TP("o", f"t{n}", G4, REC, lab=f"Transverse process of T{n} (T6 to T10)") for n in (6, 8, 10)],
  *[SP("i", v, G4, REC, lab=f"Spinous process of {v.upper()} (C6 to T4)") for v in ("t1", "t2", "t4")],
 ]}
S["semispinalis_thoracis"]["rows"][0]["also"] = [q323("semispinalis_thoracis", "o")]
S["semispinalis_thoracis"]["rows"][3]["also"] = [q323("semispinalis_thoracis", "i")]
S["semispinalis_cervicis"] = {"note": "Recalled.",
 "rows": [
  *[TP("o", f"t{n}", G4, REC, lab=f"Transverse process of T{n} (T1 to T6)") for n in (1, 3, 5)],
  *[SP("i", f"c{n}", G4, REC, lab=f"Spinous process of C{n} (C2 to C5)") for n in (3, 4, 5)],
 ]}
S["semispinalis_cervicis"]["rows"][0]["also"] = [q323("semispinalis_cervicis", "o")]
S["semispinalis_cervicis"]["rows"][3]["also"] = [q323("semispinalis_cervicis", "i")]
S["splenius_cervicis"] = {"note": "Recalled, except the supraspinous ligament (Johnson 2002).",
 "rows": [
  *[SP("o", f"t{n}", G4, REC) for n in (3, 4, 5, 6)],
  R("o", "Supraspinous ligament", SSL, M5(), ["johnson2002"]),
  *[TP("i", f"c{n}", G4, REC, lab=f"Transverse process of C{n}, posterior tubercle") for n in (1, 2, 3)],
 ]}
S["splenius_cervicis"]["rows"][0]["also"] = [q323("splenius_cervicis", "o")]
S["splenius_cervicis"]["rows"][5]["also"] = [q323("splenius_cervicis", "i")]

# ---------------- back: deep muscles
S["multifidus"] = {"note": "Macintosh 1986: five lumbar bands, each from one lumbar spinous process and supplied by one nerve. Textbooks name the lower end the origin; it is kept so here (recalled).",
 "rows": [
  R("o", "Back of the sacrum", B("sacrum"), B4(), G4, st=REC, part=q323("multifidus", "o")),
  R("o", "Posterior superior iliac spine", B("hip_bone"), B4(), G4, st=REC),
  *[VR("o", f"Mammillary process of L{n}", f"l{n}", MPB, G4, REC) for n in (2, 4, 5)],
  TP("o", "t9", G4, REC, lab="Thoracic transverse processes (T9)"),
  VR("o", "Cervical articular processes of C4 to C7 (C5)", "c5", {"x": [0.3, 1]}, G4, REC),
  *[SP("i", f"l{n}", ["macintosh1986"], lab=f"Spinous process of L{n} (one of the five lumbar bands)") for n in (1, 2, 3, 4, 5)],
  SP("i", "t5", G4, REC, lab="Thoracic spinous processes (T5)"),
  SP("i", "c2", G4, REC, lab="Spinous process of the axis (highest slip)"),
  R("i", "Supraspinous ligament, lumbar part", SSL, M5("distal"), ["johnson2002"]),
 ]}
S["multifidus"]["rows"][7]["also"] = [q323("multifidus", "i")]
S["rotatores"] = {"note": "Recalled. One pair per segment, best developed in the thorax; one segment is drawn per region.",
 "rows": [
  TP("o", "t8", G4, REC, lab="Transverse process, thoracic (T8)"),
  VR("o", "Mammillary process, lumbar (L3)", "l3", MPB, G4, REC),
  VR("i", "Lamina and root of the spinous process one or two levels above, thoracic (T6)", "t6", LMB, G4, REC),
  VR("i", "Lamina and root of the spinous process one or two levels above, lumbar (L1)", "l1", LMB, G4, REC),
 ]}
S["rotatores"]["rows"][0]["also"] = [q323("rotatores", "o")]
S["rotatores"]["rows"][2]["also"] = [q323("rotatores", "i")]
S["interspinales"] = {"note": "Recalled. Paired, between neighbouring spinous processes; mostly cervical and lumbar. Two segments are drawn.",
 "rows": [
  SP("o", "c5", G4, REC, lab="Spinous process below, upper edge (C5)"), SP("o", "l4", G4, REC, lab="Spinous process below, upper edge (L4)"),
  SP("i", "c4", G4, REC, lab="Spinous process above, lower edge (C4)"), SP("i", "l3", G4, REC, lab="Spinous process above, lower edge (L3)"),
 ]}
S["interspinales"]["rows"][0]["also"] = [q323("interspinales", "o")]
S["interspinales"]["rows"][2]["also"] = [q323("interspinales", "i")]
DIT, VIT = "dorsal_parts_of_lateral_intertransversarii_lumborum_muscles", "ventral_parts_of_lateral_intertransversarii_lumborum_muscles"
S["intertransversarii_lumborum"] = {"item": {"g": "mus", "n": "Intertransversarii lumborum (lateral)", "rg": "trunk", "mesh": [DIT, VIT]}, "note": "Recalled. Dorsal and ventral slips between neighbouring lumbar vertebrae; one segment of each is drawn.",
 "rows": [
  VR("o", "Dorsal slips: accessory process above (L2)", "l2", {"x": [0.3, 1]}, G4, REC, X(B4(), DIT)),
  TP("o", "l2", G4, REC, lab="Ventral slips: transverse process above (L2)", pl=X(B4(), VIT)),
  TP("i", "l3", G4, REC, lab="Dorsal slips: transverse process below (L3)", pl=X(B4(), DIT)),
  TP("i", "l3", G4, REC, lab="Ventral slips: transverse process below (L3)", pl=X(B4(), VIT)),
 ]}

# ---------------- ligaments of the spine (one midline mesh each)
S["supraspinous_ligament"] = {"note": "Johnson 2002 (4 cadavers): largely formed by the tendons and fascia that reach the midline. C7 to the sacrum in textbooks; this mesh ends at L4.",
 "rows": [
  SP("o", "c7", G4, REC, part="supraspinous_ligament.origin_q256"),
  *[SP("i", v, G4, REC, lab=f"Tip of the spinous process of {v.upper()}") for v in ("t3", "t8", "l3")],
  R("i", "Median sacral crest", B("sacrum"), B4(), G4, st=REC, part="supraspinous_ligament.insertion_q256"),
  R("i", "Nuchal ligament (continues it upwards)", NUC, M5("proximal"), G4, st=REC),
  R("i", "Trapezius, upper thoracic", MS("tendon", *TWO("trapezius")), M5("proximal"), ["johnson2002"]),
  R("i", "Rhomboid major, upper thoracic", MS("tendon", *TWO("rhomboid_major")), M5("proximal"), ["johnson2002"]),
  R("i", "Splenius cervicis, upper thoracic", MS("tendon", *TWO("splenius_colli_muscle")), M5("proximal"), ["johnson2002"]),
  R("i", "Posterior layer of the thoracolumbar fascia, lower thoracic and lumbar", MS("fascia", "posterior_layer_tlf_r", "posterior_layer_of_thoracolumbar_fascia_l"), M5(), ["johnson2002"] + m(337)),
  R("i", "Longissimus, lumbar", MS("tendon", *TWO("longissimus")), M5("distal"), ["johnson2002"]),
  R("i", "Multifidus, lumbar", MS("tendon", *TWO("multifidus")), M5("distal"), ["johnson2002"]),
 ]}
S["interspinous_ligament"] = {"note": "One sheet per segment; the drawn vertebrae are examples. Johnson 2002: the posterior layer of the thoracolumbar fascia contributes to it.",
 "rows": [
  SP("o", "t7", G4, REC, lab="Spinous process above, lower edge (T7)", part="interspinous_ligament.origin_q256"),
  SP("o", "l3", G4, REC, lab="Spinous process above, lower edge (L3)"),
  SP("i", "t8", G4, REC, lab="Spinous process below, upper edge (T8)", part="interspinous_ligament.insertion_q256"),
  SP("i", "l4", G4, REC, lab="Spinous process below, upper edge (L4)"),
  R("i", "Nuchal ligament", NUC, M5("proximal"), ["mercer2003"]),
  R("i", "Ligamenta flava, in front", MS("ligament", "ligamenta_flava"), M5(), ["iwanaga2026"]),
  R("i", "Supraspinous ligament, behind", SSL, M5(), G4, st=REC),
  R("i", "Posterior layer of the thoracolumbar fascia", MS("fascia", "posterior_layer_tlf_r", "posterior_layer_of_thoracolumbar_fascia_l"), M5(), ["johnson2002"]),
 ]}
S["nuchal_ligament"] = {"note": "CONTESTED: textbooks attach it to every cervical spine; Mercer 2003 (10 cadavers) found a dorsal raphe fixed to the occiput and C7, and a thin midline septum in front of it.",
 "rows": [
  R("o", "External occipital protuberance", B("occipital"), B4(), ["mercer2003"], part="nuchal_ligament.origin_q256"),
  SP("i", "c7", ["mercer2003"]),
  SP("i", "c4", G4 + ["mercer2003"], "contested", lab="Spinous processes of C2 to C6 (C4)", part="nuchal_ligament.insertion_q256", note="recalled textbook statement; Mercer 2003 found only a fascial septum here"),
  R("i", "Interspinous ligaments", ISL, M5(), ["mercer2003"]),
  R("i", "Trapezius (interwoven)", MS("tendon", *TWO("trapezius")), M5(), m(92) + ["mercer2003"]),
  R("i", "Splenius capitis (interwoven)", MS("tendon", *TWO("splenius_capitis")), M5(), ["mercer2003"]),
  R("i", "Rhomboid minor (interwoven)", MS("tendon", *TWO("rhomboid_minor")), M5("distal"), m(193) + ["mercer2003"]),
  R("i", "Serratus posterior superior (arises from it)", MS("tendon", *TWO("serratus_posterior_superior")), M5("distal"), m(407)),
 ]}
def SVR(r, lab, v, s, box, src=G4, st=REC, **k): return VR(r, lab, v, box, src, st, opt(B4(), sx=s), **k)
S["intertransverse_ligament"] = {"note": "Between neighbouring transverse processes on both sides; the drawn vertebrae are examples. Mannan p. 337: the middle layer of the thoracolumbar fascia is attached to the lumbar ones.",
 "rows": [
  *[SVR("o", f"{w}: transverse process above ({v.upper()})", v, s, TPB) for s, w in (("r", "Right"), ("l", "Left")) for v in ("t7", "l2")],
  *[SVR("i", f"{w}: transverse process below ({v.upper()})", v, s, TPB) for s, w in (("r", "Right"), ("l", "Left")) for v in ("t8", "l3")],
  R("i", "Middle layer of the thoracolumbar fascia", MS("fascia", "middle_layer_tlf_r", "middle_layer_of_thoracolumbar_fascia_l"), M5("distal"), m(337)),
 ]}
S["intertransverse_ligament"]["rows"][0]["also"] = ["intertransverse_ligament.origin_q256"]
S["intertransverse_ligament"]["rows"][4]["also"] = ["intertransverse_ligament.insertion_q256"]
S["anterior_longitudinal_ligament"] = {"note": "Recalled, except its fusion with the vertebral bodies (Jin 2011, lumbar spine of 15 fetuses). Vertebrae and discs drawn are examples.",
 "rows": [
  VR("o", "Anterior tubercle of the atlas", "c1", {"z": [0.5, 1]}, G4, REC),
  R("o", "Basilar part of the occipital bone", B("occipital"), B4(), G4, st=REC, part="anterior_longitudinal_ligament.origin_q256"),
  VR("i", "Front of the cervical bodies (C4)", "c4", BDB, G4, REC), VR("i", "Front of the thoracic bodies (T6)", "t6", BDB, G4, REC),
  VR("i", "Front of the lumbar bodies (L3)", "l3", BDB, ["jin2011"]),
  R("i", "Front of the discs, loosely (T6/T7)", MS("ligament", "intervertebral_disc_t6_t7"), M5(), G4, st=REC),
  R("i", "Front of the discs, loosely (L4/L5)", MS("ligament", "intervertebral_disc_l4_l5"), M5(), G4, st=REC),
  R("i", "Front of the upper sacrum", B("sacrum"), B4(), G4, st=REC, part="anterior_longitudinal_ligament.insertion_q256"),
  R("i", "Crura of the diaphragm (blend with it)", MS("tendon", "diaphragm"), M5(), G4, st=REC),
 ]}
def BB(v): return opt(B4(), tb={"x": [0, 0.5], "z": [0.45, 0.85]})
S["posterior_longitudinal_ligament"] = {"note": "Bertram 2003 (22 thoracic and lumbar spines): a superficial layer from T1 to L3, thin below; a deep layer fixed to the annulus, the rims and the back wall of the bodies.",
 "rows": [
  VR("o", "Back of the body of the axis (as the tectorial membrane above)", "c2", {"x": [0, 0.5], "z": [0.4, 1]}, G4, REC, part="posterior_longitudinal_ligament.origin_q256"),
  R("i", "Annulus of the discs, back (T6/T7)", MS("ligament", "intervertebral_disc_t6_t7"), M5(), ["bertram2003"]),
  R("i", "Annulus of the discs, back (L3/L4)", MS("ligament", "intervertebral_disc_l3_l4"), M5(), ["bertram2003"]),
  VR("i", "Rims and back wall of the thoracic bodies (T6)", "t6", {"x": [0, 0.5], "z": [0.45, 0.85]}, ["bertram2003"]),
  VR("i", "Rims and back wall of the lumbar bodies (L3)", "l3", {"x": [0, 0.5], "z": [0.45, 0.85]}, ["bertram2003"]),
  R("i", "Sacral canal, front wall", B("sacrum"), B4(), ["bertram2003"], part="posterior_longitudinal_ligament.insertion_q256", note="as a thin rudiment"),
 ]}
S["ligamenta_flava"] = {"item": {"g": "lig", "n": "Ligamenta flava", "rg": "spine", "mesh": ["ligamenta_flava"]},
 "note": "Iwanaga 2026 (12 necks): C2 to C7, none between occiput and atlas. Olszewski 1996 (30 lumbar ligaments) and Chau 2014: a superficial and a deep layer on the lamina below. The drawn vertebrae are examples.",
 "rows": [
  VR("o", "Lamina above, front of its lower half (C5)", "c5", LMB, ["iwanaga2026"], note="the laminae are in Iwanaga 2026; 'front of the lower half' is recalled"),
  VR("o", "Lamina above, front of its lower half (T9)", "t9", LMB, G4, REC),
  VR("o", "Lamina above, front of its lower half (L3)", "l3", LMB, G4 + ["chau2014"], REC),
  VR("i", "Lamina below, upper edge (C6)", "c6", LMB, ["iwanaga2026"]),
  VR("i", "Lamina below, upper edge (T10)", "t10", LMB, G4, REC),
  VR("i", "Lamina below, upper edge and both surfaces (L4)", "l4", LMB, ["olszewski1996", "chau2014"]),
  R("i", "Interspinous ligament, behind", ISL, M5(), ["iwanaga2026"]),
 ]}

# ---------------- Q535 structures of this region: documented attachments that were missing
for _k in list(S)[N566:]:       # a listed row keeps its own reason, not the one of the parts record
    for _r in S[_k]["rows"]:
        if _r["pl"]["rule"] == "part" and (_r.get("note") or "").endswith(ND[1:]): _r["pl"] = {"rule": "none"}
def NEW(k, *at): S[k]["rows"][at[0]:at[0]] = list(at[1:])
S["trapezius"]["rows"][1] = R("o", "Nuchal ligament", NUC, M5(), m(92) + ["mercer2003"])
S["trapezius"]["rows"][6] = R("i", "Lower fibres: tubercle at the medial end of the spine of the scapula", B("scapula"), B4(tb={"x": [0, 0.35], "y": [0.66, 0.86], "z": [0, 0.35]}), m(92))
S["trapezius"]["rows"][2:3] = [SP("o", v, m(92), lab=f"Spinous process of {v.upper()} (C7 to T12)") for v in ("c7", "t4", "t9", "t12")]
S["trapezius"]["rows"] += [
  R("i", "Deltoid, facing it across the clavicle, acromion and spine of the scapula", MS("tendon", CDEL, ADEL, PDEL), M5(), ["hawthorne2023"] + m(92, 110), note="the shared deltotrapezial layer over the acromioclavicular joint"),
  R("i", "Capsule of the acromioclavicular joint", MS("capsule", "articular_capsule_of_acromioclavicular_joint"), M5(), ["hawthorne2023"])]
S["deltoid"]["rows"] += [
  R("i", "Infraspinous fascia (from the posterior part)", MS("fascia", "infraspinatus"), X(M5(), PDEL), ["moccia2016"], note="the fascia has no mesh: the point is on infraspinatus, which it covers"),
  R("i", "Brachial fascia, back (from the posterior part)", BRF, X(M5("distal"), PDEL), ["stecco2008"])]
NEW("deltoid", 3, R("o", "Trapezius, facing it across the clavicle, acromion and spine of the scapula", MS("tendon", "trapezius"), M5(), ["hawthorne2023"] + m(92, 110), note="the shared deltotrapezial layer"))
NEW("biceps_brachii", 2, R("o", "Long head: superior glenoid labrum", LAB, M5("proximal"), ["vangsness1994", "arai2014slap"], note="about half of the tendon, mostly from the back of the labrum (105 shoulders)"),
    R("o", "Short head: shared tendon with coracobrachialis", MS("tendon", "coracobrachialis"), M5("proximal"), m(130) + ["szewczyk2021"]))
NEW("triceps_brachii", 1, R("o", "Long head: glenoid labrum", LAB, X(M5("proximal"), TLO), ["nasu2019"]),
    R("o", "Long head: lower shoulder joint capsule", {"k": "capsule"}, None, ["nasu2019", "handling2010"], note=CAPS))
NEW("triceps_brachii", 7, R("o", "Medial head: lateral intermuscular septum, lower part", LSEP, X(M5(), TME), m(126)))
S["latissimus_dorsi"]["rows"][1]["tg"] = MS("fascia", *PLT)      # the right side's mesh has another name
S["latissimus_dorsi"]["rows"][3:4] = [RR("o", f"Rib {n}, outer surface", n, m(121) + ["bogduk1998"]) for n in (10, 11, 12)]
NEW("latissimus_dorsi", 1, *[SP("o", v, m(121) + ["bogduk1998"], lab=f"Spinous process of {v.upper()} (T7 to T12)") for v in ("t7", "t12")])
NEW("latissimus_dorsi", 4, R("o", "Lumbar spinous processes (L1)", VB("l1"), opt(B4(), tb=SPB), ["bogduk1998"], note="Bogduk 1998 (5 cadavers): direct slips to L1 and L2; the lumbar and sacral spines below through the fascia"))
S["latissimus_dorsi"]["rows"] += [
  R("i", "Teres major (fascial connections)", MS("tendon", "teres_major"), opt(M5(), tb={"x": [0.5, 1]}), ["goldberg2009"], note="in all 12 cadavers; tendons completely joined in 1"),
  R("i", "Brachial fascia (expansion)", BRF, M5(), m(126) + ["stecco2008"])]
S["pectoralis_major"]["rows"][1]["tg"] = BG("sternum", "sternum", "Sternum")      # the parts record files it under the clavicle
S["pectoralis_major"]["rows"][5]["pl"] = X(B4(), PMC, PMS)      # the parts rule gave no point on the female page
S["pectoralis_major"]["rows"] += [R("i", "Medial intermuscular septum (from the costal part)", MSEP, X(M5(), PMS, PMA), ["stecco2008"])]
S["serratus_anterior"]["rows"][9:] = [
  R("i", "Superior angle of the scapula, costal surface (1st digitation)", B("scapula"), B4(tb={"x": [0, 0.35], "y": [0.86, 1]}), m(121)),
  R("i", "Medial border of the scapula, costal surface (2nd to 4th digitations)", B("scapula"), B4(tb={"x": [0, 0.3], "y": [0.25, 0.8]}), m(121), part="serratus_anterior.insertion_q323"),
  R("i", "Inferior angle of the scapula, costal surface (lower digitations)", B("scapula"), B4(tb={"y": [0, 0.15]}), m(121))]
NEW("serratus_anterior", 9, R("o", "Fascia over the intercostal muscles", MS("fascia", EIC), M5(), m(121), note="no mesh for the fascia: the point is on the external intercostals"),
    R("o", "External oblique: the lower slips interdigitate", MS("tendon", "external_oblique"), M5("distal"), m(121, 329)))
for _r in S["serratus_anterior"]["rows"]:
    if _r["st"] == REC: _r["src"], _r["st"] = m(121) + _r["src"], "verified"
S["rectus_abdominis"]["rows"][3] = CC("i", "Costal cartilage of rib 6", 6, m(310))
S["rectus_abdominis"]["rows"][4] = CC("i", "Costal cartilage of rib 7", 7, m(310))
S["rectus_abdominis"]["rows"] += [
  R("i", "Linea alba (medial border)", MS("aponeurosis", "linea_alba"), M5(), m(312), note="the two sheaths meet here; the muscle lies beside it"),
  R("i", "Front wall of its sheath (tendinous intersections)", {"k": "aponeurosis"}, None, m(311), note="the sheath has no mesh on this page" + ND)]
S["external_oblique"]["rows"][12] = R("i", "Xiphoid process (aponeurosis)", BG("xiphoid_process", "sternum", "Xiphoid process"), B4(), m(329))
NEW("external_oblique", 8, R("o", "Serratus anterior: the upper slips interdigitate", MS("tendon", "serratus_anterior"), M5("proximal"), m(329)),
    R("o", "Latissimus dorsi: the lower slips interdigitate", MS("tendon", "latissimus_dorsi"), M5(), m(329)))
Q571_KEYS = list(S)[N566:] + ["trapezius", "deltoid", "biceps_brachii", "triceps_brachii", "latissimus_dorsi", "pectoralis_major", "serratus_anterior", "rectus_abdominis", "external_oblique"]
# ======================================================================================================================
# Q577: neck and head.  Mannan's printed pages (chapter 2, pp. 9-95; it does not describe the prevertebral muscles, most small facial muscles,
# the inner laryngeal muscles or the ligaments of the jaw joint), PubMed abstracts and StatPearls chapters (full text) opened in this round.
# Everything resting only on Gray's for Students is "recalled".  Structures without any mesh on the page have no row here; a target without a
# mesh is a listed row that says so.
# ======================================================================================================================
N571 = len(S)
def J9(t, doi, pmid, v="abstract only, opened on PubMed in Q577"):
    return {"t": t, "doi": doi, "pmid": pmid, "k": "journal", "v": v}
def SPL(t, pmid): return {"t": t, "doi": None, "pmid": pmid, "k": "textbook", "v": "full text read in Q577 (NCBI literature archive)"}
SRC.update({
 "antonopoulou2013": J9("Antonopoulou M et al. 2013, J Craniomaxillofac Surg 41(6):e91-7 (superior head of the lateral pterygoid, 36 joints)", "10.1016/j.jcms.2012.11.021", "23265808"),
 "heylings1995": J9("Heylings DJ et al. 1995, J Orofac Pain 9(1):9-16 (temporomandibular disc and the lateral pterygoid)", None, "7581210"),
 "carpentier1988": J9("Carpentier P et al. 1988, J Oral Maxillofac Surg 46(6):477-82 (insertions of the lateral pterygoid)", "10.1016/0278-2391(88)90417-x", "3164053"),
 "christo2005": J9("Christo JE et al. 2005, Aust Dent J 50(3):152-60 (lateral pterygoid and the disc)", "10.1111/j.1834-7819.2005.tb00354.x", "16238212"),
 "schmolke1994": J9("Schmolke C 1994, J Anat 184 ( Pt 2)(Pt 2):335-45 (capsule, disc and jaw muscles)", None, "8014124"),
 "fukino2025": J9("Fukino K et al. 2025, Int J Oral Maxillofac Surg 54(10):970-974 (joint capsule and lateral ligament, 9 joints)", "10.1016/j.ijom.2025.04.1142", "40382260"),
 "loughner1997": J9("Loughner BA et al. 1997, J Oral Maxillofac Surg 55(4):363-9; discussion 369-70 (medial capsule and sphenomandibular ligament)", "10.1016/s0278-2391(97)90126-9", "9120699"),
 "mezey2022": J9("Mezey SE et al. 2022, Ann Anat 240:151879 (coronoid part of the masseter)", "10.1016/j.aanat.2021.151879", "34863910"),
 "hur2026": J9("Hur S et al. 2026, Folia Morphol (Warsz) 85:e01726004 (innermost layer of the masseter)", "10.5603/fm.109820", "41685828"),
 "benninger2012": J9("Benninger B, Lee BI 2012, J Oral Maxillofac Surg 70(3):557-61 (temporalis tendon and the retromolar triangle, 30 cadavers)", "10.1016/j.joms.2011.02.047", "21549487"),
 "bae2014": J9("Bae JH et al. 2014, Dermatol Surg 40(12):1334-9 (origin of the risorius)", "10.1097/DSS.0000000000000223", "25393348"),
 "krag2021": J9("Krag AE et al. 2021, Plast Reconstr Surg 147(2):268e-278e (depressor anguli oris)", "10.1097/PRS.0000000000007593", "33565832"),
 "hur2014": J9("Hur MS et al. 2014, J Craniofac Surg 25(2):614-6 (deep medial fibres of the depressor anguli oris)", "10.1097/SCS.0000000000000452", "24448530"),
 "hur2010": J9("Hur MS et al. 2010, Surg Radiol Anat 32(8):753-6 (levator labii superioris alaeque nasi and nasalis)", "10.1007/s00276-010-0679-4", "20512646"),
 "hur2011na": J9("Hur MS et al. 2011, Clin Anat 24(2):162-7 (alar part of the nasalis)", "10.1002/ca.21115", "21254248"),
 "kitamura2026": J9("Kitamura K et al. 2026, Surg Radiol Anat 48(1):39 (parts of the nasalis)", "10.1007/s00276-025-03807-5", "41530581"),
 "park2003": J9("Park JI et al. 2003, Arch Facial Plast Surg 5(5):412-5 (corrugator supercilii)", "10.1001/archfaci.5.5.412", "12975140"),
 "janis2007": J9("Janis JE et al. 2007, Plast Reconstr Surg 120(6):1647-1653 (corrugator supercilii)", "10.1097/01.prs.0000282725.61640.e1", "18040200"),
 "angrigiani2024": J9("Angrigiani C et al. 2024, Aesthet Surg J 44(6):565-571 (frontalis and the galea)", "10.1093/asj/sjad320", "37768166"),
 "kakizaki2004": J9("Kakizaki H et al. 2004, Ophthalmologica 218(6):419-23 (capsulopalpebral fascia, 12 eyelids)", "10.1159/000080947", "15564762"),
 "kakizaki2010": J9("Kakizaki H et al. 2010, Am J Ophthalmol 150(5):741-743.e1 (Horner's muscle)", "10.1016/j.ajo.2010.05.038", "20719297"),
 "choi2014zm": J9("Choi DY et al. 2014, Dermatol Surg 40(8):858-63 (zygomaticus minor)", "10.1111/dsu.0000000000000063", "25006853"),
 "pessa1998": J9("Pessa JE et al. 1998, Clin Anat 11(5):310-3 (bifid zygomaticus major, 50 half-faces)", "10.1002/(SICI)1098-2353(1998)11:5<310::AID-CA3>3.0.CO;2-T", "9725574"),
 "sarilita2021": J9("Sarilita E et al. 2021, Morphologie 105(348):24-28 (origin of the zygomaticus major)", "10.1016/j.morpho.2020.06.009", "32807628"),
 "kishibe2026": J9("Kishibe M et al. 2026, Anat Sci Int (modiolus, 9 half-faces)", "10.1007/s12565-026-00930-0", "41945314"),
 "iwanaga2024": J9("Iwanaga J et al. 2024, Ann Anat 255:152297 (buccinator, 15 heads)", "10.1016/j.aanat.2024.152297", "38936747"),
 "shimada1989": J9("Shimada K, Gasser RF 1989, Anat Rec 224(1):117-22 (pterygomandibular raphe)", "10.1002/ar.1092240115", "2729614"),
 "ferreira1997": J9("Ferreira LM et al. 1997, Rev Assoc Med Bras (1992) 43(3):185-8 (levator labii superioris, 20 cases)", "10.1590/s0104-42301997000300003", "9497543"),
 "sinno2015": J9("Sinno S et al. 2015, Plast Reconstr Surg 135(5):838e-848e (depressor septi nasi, systematic review)", "10.1097/PRS.0000000000001169", "25919266"),
 "ebrahimi2012": J9("Ebrahimi A et al. 2012, Arch Facial Plast Surg 14(1):31-3 (depressor septi nasi, 82 muscles)", "10.1001/archfacial.2011.1216", "22250266"),
 "kikuta2020": J9("Kikuta S et al. 2020, Plast Reconstr Surg 145(3):524e-529e (depressor septi nasi, 20 sides)", "10.1097/PRS.0000000000006558", "32097304"),
 "barbosa2013": J9("Barbosa MV et al. 2013, J Plast Surg Hand Surg 47(2):102-5 (depressor septi nasi, 20 cadavers)", "10.3109/2000656X.2012.741526", "23402537"),
 "sakamoto2012": J9("Sakamoto Y 2012, Ann Anat 194(4):381-8 (scalene and prevertebral muscles, 26 cadavers)", "10.1016/j.aanat.2011.11.004", "22209543"),
 "ma2019": J9("Ma SC et al. 2019, World Neurosurg 128:e859-e864 (rectus capitis lateralis)", "10.1016/j.wneu.2019.05.018", "31082563"),
 "pontell2013": J9("Pontell ME et al. 2013, Clin Anat 26(4):450-4 (obliquus capitis inferior and the dura, 14 specimens)", "10.1002/ca.22134", "22836789"),
 "zheng2020": J9("Zheng N et al. 2020, Surg Radiol Anat 42(2):143-153 (myodural bridge)", "10.1007/s00276-019-02340-6", "31563971"),
 "sillevis2020": J9("Sillevis R, Hogg R 2020, PeerJ 8:e9716 (rectus capitis posterior major and the posterior atlanto-occipital membrane)", "10.7717/peerj.9716", "32864219"),
 "zhang2002": J9("Zhang M, Lee AS 2002, Otolaryngol Head Neck Surg 127(5):452-4 (investing layer of the cervical fascia, 6 cadavers)", "10.1067/mhn.2002.129823", "12447241"),
 "rai2008": J9("Rai R et al. 2008, Clinics (Sao Paulo) 63(4):521-4 (omohyoid, 35 cadavers)", "10.1590/s1807-59322008000400018", "18719765"),
 "sakamoto2017": J9("Sakamoto Y 2017, Surg Radiol Anat 39(5):497-506 (hyoglossus and genioglossus, 42 cadavers)", "10.1007/s00276-016-1777-8", "27830322"),
 "sakamoto2014": J9("Sakamoto Y 2014, Clin Anat 27(4):603-9 (middle pharyngeal constrictor, 41 cadavers)", "10.1002/ca.22344", "24343865"),
 "tsumori2007": J9("Tsumori N et al. 2007, Dysphagia 22(2):122-9 (superior pharyngeal constrictor)", "10.1007/s00455-006-9063-2", "17318687"),
 "fukino2021": J9("Fukino K et al. 2021, Eur Arch Otorhinolaryngol 278(3):749-754 (palatopharyngeus and the cricopharyngeal part)", "10.1007/s00405-020-06437-2", "33083866"),
 "sakamoto2015pp": J9("Sakamoto Y 2015, Surg Radiol Anat 37(6):649-55 (palatopharyngeus and the longitudinal pharyngeal muscles)", "10.1007/s00276-015-1444-5", "25669143"),
 "choi2014lp": J9("Choi DY et al. 2014, Dysphagia 29(6):722-30 (longitudinal pharyngeal muscles)", "10.1007/s00455-014-9568-z", "25142243"),
 "sumida2012": J9("Sumida K et al. 2012, Clin Anat 25(3):314-23 (palatopharyngeus, 50 cadavers)", "10.1002/ca.21233", "21800375"),
 "bryant1996": J9("Bryant NJ et al. 1996, Arch Otolaryngol Head Neck Surg 122(12):1331-6 (posterior cricoarytenoid)", "10.1001/archotol.1996.01890240039009", "8956745"),
 "mossallam1987": J9("Mossallam I et al. 1987, Acta Otolaryngol 103(5-6):649-56 (muscles on the base of the arytenoid)", None, "3618196"),
 "reidenbach1998": J9("Reidenbach MM 1998, Clin Anat 11(4):223-35 (aryepiglottic folds)", "10.1002/(SICI)1098-2353(1998)11:4<223::AID-CA1>3.0.CO;2-S", "9652536"),
 "reidenbach1996": J9("Reidenbach MM 1996, Clin Anat 9(6):363-70 (conus elasticus)", "10.1002/(SICI)1098-2353(1996)9:6<363::AID-CA1>3.0.CO;2-C", "8915614"),
 "kanehira2022": J9("Kanehira C et al. 2022, Anat Sci Int 97(4):369-379 (tendinous annulus, 30 cadavers)", "10.1007/s12565-022-00649-8", "35157253"),
 "naito2019": J9("Naito T et al. 2019, Invest Ophthalmol Vis Sci 60(14):4564-4573 (origin of the superior rectus)", "10.1167/iovs.19-28094", "31675425"),
 "sevel1986": J9("Sevel D 1986, Trans Am Ophthalmol Soc 84:488-526 (origins and insertions of the eye muscles)", None, "3590478"),
 "kim2024": J9("Kim EJ et al. 2024, Strabismus 32(2):85-90 (scleral insertions of the recti)", "10.1080/09273972.2024.2346548", "38708857"),
 "marcet2013": J9("Marcet MM et al. 2013, Ophthalmology 120(9):1924-9 (levator aponeurosis)", "10.1016/j.ophtha.2013.02.012", "23601804"),
 "wojciechowski2020": J9("Wojciechowski T et al. 2020, Anat Sci Int 95(1):31-37 (stapedius)", "10.1007/s12565-019-00490-6", "31111392"),
 "shiozaki2007": J9("Shiozaki H et al. 2007, Cranio 25(3):160-5 (sphenomandibular ligament, 40 sides)", "10.1179/crn.2007.025", "17696031"),
 "garg2001": J9("Garg A, Townsend G 2001, Aust Endod J 27(1):22-4 (sphenomandibular ligament)", "10.1111/j.1747-4477.2001.tb00446.x", "11481875"),
 "shimada1988": J9("Shimada K, Gasser RF 1988, Anat Rec 222(2):207-10 (mandibulo-stylohyoid ligament, 99 cases)", "10.1002/ar.1092220214", "3213970"),
 "hwang1999": J9("Hwang K, Kim DJ 1999, J Craniofac Surg 10(4):342-5 (deep temporal fascia at the zygomatic arch)", "10.1097/00001665-199907000-00012", "10686884"),
 "kartum2026": J9("Kartum TA et al. 2026, Acta Neurochir (Wien) 168(1) (laminae of the temporal fascia)", "10.1007/s00701-026-06947-8", "42268422"),
 "yi2026": J9("Yi KH et al. 2026, Plast Reconstr Surg Glob Open 14(6):e7887 (temporoparietalis, 60 sides)", "10.1097/GOX.0000000000007887", "42325484"),
 "davidovic2021": J9("Davidovic K et al. 2021, Plast Reconstr Surg 148(5):979-988 (platysma)", "10.1097/PRS.0000000000008414", "34529598"),
 "minelli2023": J9("Minelli L et al. 2023, Aesthet Surg J 43(10):1091-1105 (platysma and the mandibular ligament)", "10.1093/asj/sjad148", "37186556"),
 "punjabi2024": J9("Punjabi N et al. 2024, Otolaryngol Head Neck Surg 171(5):1572-1579 (genial tubercles)", "10.1002/ohn.870", "39031714"),
 "fischer1991": J9("Fischer M, Tillmann B 1991, Anat Embryol (Berl) 183(3):251-7 (muscles on the thyroid cartilage)", "10.1007/BF00192213", "2042750"),
 "bhojwani2017": J9("Bhojwani V et al. 2017, Clin Anat 30(8):1064-1071 (medial pterygoid, 39 half-heads)", "10.1002/ca.22947", "28639342"),
 "keidan2021": J9("Keidan L et al. 2021, J Anat 239(3):589-601 (splenius)", "10.1111/joa.13448", "33876427"),
 "iwanaga2026pl": J9("Iwanaga J et al. 2026, Int J Oral Maxillofac Surg (muscles between nose and upper lip, 38 sides)", "10.1016/j.ijom.2026.08.023", "42648972"),
 "sp_prevert": SPL("McDavid LJ, Khan YS, Anatomy, Head and Neck, Prevertebral Muscles. StatPearls, NBK560569 (revised 2023)", "32809404"),
 "sp_suboccip": SPL("George T, Tadi P, Anatomy, Head and Neck, Suboccipital Muscles. StatPearls, NBK567762 (revised 2023)", "33620839"),
 "sp_scalene": SPL("Bordoni B et al., Anatomy, Head and Neck, Scalenus Muscle. StatPearls, NBK519058 (revised 2025)", "30085600"),
 "sp_sternohyoid": SPL("Nguyen JD, Duong H, Anatomy, Head and Neck, Sternohyoid Muscle. StatPearls, NBK547693 (revised 2023)", "31613473"),
 "sp_masseter": SPL("Corcoran NM, Goldman EM, Anatomy, Head and Neck, Masseter Muscle. StatPearls, NBK539869 (revised 2023)", "30969691"),
 "sp_latpter": SPL("Rathee M, Jain P, Anatomy, Head and Neck, Lateral Pterygoid Muscle. StatPearls, NBK549799 (revised 2024)", "31747206"),
 "sp_medpter": SPL("Jain P, Rathee M, Anatomy, Head and Neck, Medial Pterygoid Muscle. StatPearls, NBK546588 (revised 2023)", "31536196"),
 "sp_buccinator": SPL("Rathee M, Jain P, Anatomy, Head and Neck: Buccinator Muscle. StatPearls, NBK546678 (revised 2024)", "31536284"),
 "sp_risorius": SPL("Germann AM, Al Khalili Y, Anatomy, Head and Neck, Risorius Muscle. StatPearls, NBK540999 (revised 2023)", "31082043"),
 "sp_procerus": SPL("Brown TM et al., Anatomy, Head and Neck, Procerus Muscle. StatPearls, NBK534763 (revised 2023)", "30521184"),
 "sp_corrugator": SPL("Yu M, Wang SM, Anatomy, Head and Neck, Eye Corrugator Muscle. StatPearls, NBK542280 (revised 2023)", "31194420"),
 "sp_oris": SPL("Jain P, Rathee M, Anatomy, Head and Neck, Orbicularis Oris Muscle. StatPearls, NBK545169 (revised 2023)", "31424753"),
 "sp_oculi": SPL("Tong J et al., Anatomy, Head and Neck: Orbicularis Oculi Muscle. StatPearls, NBK441907 (revised 2024)", "28722936"),
 "sp_lao": SPL("Dao DPD et al., Anatomy, Head and Neck: Levator Anguli Oris Muscle. StatPearls, NBK547688 (revised 2024)", "31613468"),
 "sp_lls": SPL("Bloom J et al., Anatomy, Head and Neck: Levator Labii Superioris Muscle. StatPearls, NBK541031 (revised 2024)", "31082075"),
 "sp_frontalis": SPL("Pessino K et al., Anatomy, Head and Neck; Frontalis Muscle. StatPearls, NBK557752 (revised 2023)", "32491684"),
 "sp_lps": SPL("Knight B et al., Anatomy, Head and Neck: Levator Palpebrae Superioris Muscle. StatPearls, NBK536921 (revised 2024)", "30725606"),
 "sp_ir": SPL("Shumway CL et al., Anatomy, Head and Neck: Eye Inferior Rectus Muscle. StatPearls, NBK518978 (revised 2023)", "30085520"),
 "sp_lr": SPL("Fernández Cabrera A, Suárez-Quintanilla J, Anatomy, Head and Neck: Eye Lateral Rectus Muscle. StatPearls, NBK539721 (revised 2023)", "30969543"),
 "sp_mr": SPL("Shumway CL et al., Anatomy, Head and Neck: Eye Medial Rectus Muscles. StatPearls, NBK519026 (revised 2023)", "30085568"),
 "sp_so": SPL("Abdelhady A et al., Anatomy, Head and Neck: Eye Superior Oblique Muscle. StatPearls, NBK537152 (revised 2023)", "30725837"),
 "sp_sr": SPL("Shumway CL et al., Anatomy, Head and Neck: Eye Superior Rectus Muscle. StatPearls, NBK526067 (revised 2023)", "30252323"),
 "sp_io": SPL("Gupta N et al., Anatomy, Head and Neck: Inferior Oblique Muscle. StatPearls, NBK545253 (revised 2024)", "31424837"),
 "sp_larynxmus": SPL("Hoerter JE et al., Anatomy, Head and Neck: Laryngeal Muscles. StatPearls, NBK545265 (revised 2024)", "31424849"),
 "sp_arytenoid": SPL("Andaloro C et al., Anatomy, Head and Neck: Larynx Arytenoid Cartilage. StatPearls, NBK513252 (revised 2023)", "30020624"),
 "sp_cricoid": SPL("Mathews S, Jain S, Anatomy, Head and Neck, Cricoid Cartilage. StatPearls, NBK539821 (revised 2023)", "30969643"),
 "sp_larynx": SPL("Suárez-Quintanilla J et al., Anatomy, Head and Neck: Larynx. StatPearls, NBK538202 (revised 2023)", "30855790"),
 "sp_cricoaryt": SPL("Benner A et al., Anatomy, Head and Neck: Cervical, Respiratory, Larynx, and Cricoarytenoid. StatPearls, NBK538307 (revised 2023)", "30855891"),
 "sp_thyrohyoidmem": SPL("Jacobsen B et al., Anatomy, Head and Neck, Thyrohyoid Membrane. StatPearls, NBK532995 (revised 2023)", "30422588"),
 "sp_genioglossus": SPL("McCausland T, Bordoni B, Anatomy, Head and Neck: Genioglossus Muscle. StatPearls, NBK545141 (revised 2023)", "31424725"),
 "sp_hyoglossus": SPL("El Omda S, Winters R, Anatomy, Head and Neck: Hyoglossus Muscle. StatPearls, NBK574565 (revised 2026)", "34662079"),
 "sp_stylophar": SPL("Jain P, Rathee M, Anatomy, Head and Neck, Stylopharyngeus Muscles. StatPearls, NBK547719 (revised 2023)", "31613499"),
 "sp_pharynx": SPL("Albahout KS, Lopez RA, Anatomy, Head and Neck, Pharynx. StatPearls, NBK544271 (revised 2023)", "31334991"),
 "sp_mylohyoid": SPL("Toth J, Lappin SL, Anatomy, Head and Neck, Mylohyoid Muscle. StatPearls, NBK545293 (revised 2023)", "31424877"),
 "sp_digastric": SPL("Tranchito EN, Bordoni B, Anatomy, Head and Neck, Digastric Muscle. StatPearls, NBK544352 (revised 2024)", "31335072"),
 "sp_stylohyoid": SPL("Rathee M, Jain P, Anatomy, Head and Neck, Stylohyoid Muscle. StatPearls, NBK547653 (revised 2023)", "31613433"),
 "sp_suprahyoid": SPL("Khan YS et al., Anatomy, Head and Neck: Suprahyoid Muscle. StatPearls, NBK546710 (revised 2025)", "31536316"),
 "sp_platysma": SPL("Hoerter JE, Patel BC, Anatomy, Head and Neck, Platysma. StatPearls, NBK545294 (revised 2023)", "31424878"),
 "sp_tmj": SPL("Bordoni B, Brizuela M, Anatomy, Head and Neck, Temporomandibular Joint. StatPearls, NBK538486 (revised 2025)", "30860721"),
 "sp_scm": SPL("Bordoni B et al., Anatomy, Head and Neck: Sternocleidomastoid Muscle. StatPearls, NBK532881 (revised 2026)", "30422476"),
})
def LX(n): return BG(n + "_cartilage", "hyoid", n.capitalize() + " cartilage")       # the parts data files the larynx under the hyoid
def SK(*r): return MS("skin", *["skin_" + x for x in r])
def MU(*n): return MS("tendon", *n)                                                    # another muscle
def OQ(k): return f"{k}.origin_q323"
def IQ(k): return f"{k}.insertion_q323"
def NO(r, lab, kind, src, note, st="verified", **k): return R(r, lab, {"k": kind}, {"rule": "none"}, src, st=st, note=note + ND, **k)
TMP, MAND, MAX, ZYG, SPH, FRO, OCC, HYO = (B(x) for x in ("temporal", "mandible", "maxilla", "zygomatic", "sphenoid", "frontal", "occipital", "hyoid"))
ICF = MS("fascia", "superficial_investing_cervical_fascia"); GAL = MS("aponeurosis", "epicranial_aponeurosis"); TF = MS("fascia", "superficial_layer_of_temporal_fascia")
MASF = MS("fascia", "masseteric_fascia"); RING = MS("ligament", "common_tendinous_ring"); SCL = MS("sclera", "sclera"); OOR = MU("orbicularis_oris")
TMC = MS("capsule", "articular_capsule_of_temporomandibular_joint"); TMD = MS("meniscus", "articular_disc_of_temporomandibular_joint"); TMLN = "lateral_temporomandibular_ligament"
DURA = MS("membrane", "spinal_dura")
NMODI = "the modiolus has no mesh: the point is where the muscle meets orbicularis oris"
NRAPH = "the pharyngeal raphe has no mesh on this page"
NDUR = "myodural bridge, through the membranes between the arches"
def ATP(r, v, src, st="verified", lab=None, **k): return VR(r, lab or f"Anterior tubercle of the transverse process of {v.upper()}", v, {"x": [0.5, 1], "z": [0.5, 1]}, src, st, **k)
def PTP(r, v, src, st="verified", lab=None, **k): return VR(r, lab or f"Posterior tubercle of the transverse process of {v.upper()}", v, TPB, src, st, **k)
def BODY(r, v, src, st="verified", lab=None, **k): return VR(r, lab or f"Front of the body of {v.upper()}", v, BDB, src, st, **k)
def MOD(src, **k): return R("i", "Modiolus at the angle of the mouth, with orbicularis oris", OOR, k.pop("pl", M5()), src, note=NMODI, **k)
# ---------------- neck
k = "sternocleidomastoid"
S[k] = {"note": "Mannan pp. 46, 76-77. Zhang 2002 (6 cadavers) found no investing layer between this muscle and trapezius, against the usual description.",
 "rows": [
  R("o", "Sternal head: upper lateral part of the front of the manubrium", B("sternum"), B4(), m(76) + ["sp_scm"], part=OQ(k)),
  R("o", "Clavicular head: upper surface of the medial third of the clavicle", B("clavicle"), B4("distal"), m(77) + ["sp_scm"]),
  R("i", "Mastoid process, lateral surface", TMP, B4("proximal"), m(77) + ["sp_scm"], part=IQ(k)),
  R("i", "Lateral half of the superior nuchal line", OCC, B4("proximal"), m(77) + ["sp_scm"]),
  R("i", "Investing layer of the cervical fascia, which splits around it", ICF, M5(), m(46) + ["zhang2002"], note="that the layer encloses the muscle is not disputed; its stretch to trapezius is"),
 ]}
k = "scalenus_anterior"
S[k] = {"note": "Mannan p. 86. Sakamoto 2012 (26 cadavers): this muscle and the middle scalene arise from both the anterior and the posterior tubercles.",
 "rows": [
  *[ATP("o", v, m(86) + ["sp_scalene", "sakamoto2012"], **({"part": OQ(k), "pl": B4()} if v == "c4" else {})) for v in ("c3", "c4", "c5", "c6")],
  R("i", "Scalene tubercle and upper surface of rib 1", RB(1), B4("distal"), m(86) + ["sp_scalene"], part=IQ(k)),
  R("o", "Scalenus minimus: anterior tubercle of C7", VB("c7"), None, ["sp_scalene"], var=True, note="a variant muscle without a mesh" + ND),
  NO("i", "Scalenus minimus: suprapleural membrane (Sibson's fascia) and rib 1", "fascia", ["sp_scalene"], "a variant muscle; neither it nor the membrane has a mesh", var=True),
 ]}
k = "scalenus_medius"
S[k] = {"note": "Mannan p. 87: posterior tubercles of all cervical vertebrae; StatPearls: of the lower six. Sakamoto 2012: of both tubercles.",
 "rows": [
  *[PTP("o", v, m(87) + ["sp_scalene", "sakamoto2012"], **({"part": OQ(k), "pl": B4()} if v == "c4" else {})) for v in ("c2", "c3", "c4", "c5", "c6", "c7")],
  R("o", "Transverse process of C1", VB("c1"), opt(B4(), tb=TPB), m(87) + ["sp_scalene"], st="contested", note="in Mannan, not in StatPearls"),
  R("i", "Rib 1, between the scalene tubercle and the groove for the subclavian artery, and behind it", RB(1), B4("distal"), m(87) + ["sp_scalene"], part=IQ(k)),
  R("i", "Rib 2 (extension)", RB(2), B4("distal"), ["sp_scalene"], var=True),
 ]}
k = "scalenus_posterior"
S[k] = {"note": "Mannan p. 87: C4 to C6; StatPearls: the last three or four cervical vertebrae.",
 "rows": [
  PTP("o", "c4", m(87) + ["sp_scalene"]), PTP("o", "c5", m(87) + ["sp_scalene"], part=OQ(k), pl=B4()), PTP("o", "c6", m(87) + ["sp_scalene"]),
  PTP("o", "c7", m(87) + ["sp_scalene"], "contested", note="in StatPearls (last three or four vertebrae), not in Mannan"),
  R("i", "Rib 2, upper lateral surface", RB(2), B4("distal"), m(87) + ["sp_scalene"], part=IQ(k)),
  R("i", "Rib 3 (extension)", RB(3), B4("distal"), ["sp_scalene"], var=True),
 ]}
k = "longus_colli"
S[k] = {"note": "Upper oblique, lower oblique and vertical parts. The oblique parts are read in StatPearls; the vertical part is recalled.",
 "rows": [
  *[ATP("o", v, ["sp_prevert"], lab=f"Upper oblique part: anterior tubercle and transverse process of {v.upper()}") for v in ("c3", "c4", "c5")],
  *[BODY("o", v, ["sp_prevert"], lab=f"Lower oblique part: front of the body of {v.upper()}", **({"part": OQ(k)} if v == "t2" else {})) for v in ("t1", "t2", "t3")],
  *[BODY("o", v, G4, REC, lab=f"Vertical part: front of the body of {v.upper()}") for v in ("c5", "c6", "c7")],
  R("i", "Upper oblique part: anterior tubercle of the atlas", VB("c1"), opt(B4("proximal"), tb={"x": [0, 0.4], "z": [0.6, 1]}), ["sp_prevert"], part=IQ(k)),
  *[ATP("i", v, ["sp_prevert"], lab=f"Lower oblique part: anterior tubercle and transverse process of {v.upper()}") for v in ("c5", "c6")],
  *[BODY("i", v, G4, REC, lab=f"Vertical part: front of the body of {v.upper()}") for v in ("c2", "c3", "c4")],
 ]}
k = "longus_capitis"
S[k] = {"rows": [
  *[ATP("o", v, ["sp_prevert"], **({"part": OQ(k), "pl": B4()} if v == "c4" else {})) for v in ("c3", "c4", "c5", "c6")],
  R("i", "Basilar part of the occipital bone", OCC, B4("proximal"), ["sp_prevert"], part=IQ(k)),
 ]}
k = "rectus_capitis_anterior"
S[k] = {"note": "Recalled: Mannan does not describe it, the StatPearls chapter read names it without its ends, and no abstract found gives them.",
 "rows": [
  R("o", "Atlas: lateral mass and root of the transverse process", VB("c1"), B4(), G4, st=REC, part=OQ(k)),
  R("i", "Basilar part of the occipital bone, in front of the condyle", OCC, B4(), G4, st=REC, part=IQ(k)),
 ]}
k = "rectus_capitis_lateralis"
S[k] = {"rows": [
  R("o", "Transverse process of the atlas", VB("c1"), opt(B4(), tb=TPB), ["sp_prevert", "ma2019"], part=OQ(k)),
  R("i", "Jugular process of the occipital bone", OCC, B4("proximal"), ["sp_prevert", "ma2019"], part=IQ(k)),
 ]}
k = "rectus_capitis_posterior_major"
S[k] = {"rows": [
  R("o", "Spinous process of the axis", VB("c2"), opt(B4(), tb=SPB), m(93) + ["sp_suboccip"], part=OQ(k)),
  R("i", "Lateral part of the inferior nuchal line and the bone below it", OCC, B4("proximal"), m(93) + ["sp_suboccip"], part=IQ(k)),
  R("i", "Spinal dura", DURA, M5(), ["zheng2020", "sp_suboccip"], note=NDUR),
  NO("i", "Posterior atlanto-occipital membrane", "membrane", ["sillevis2020"], "the membrane has no mesh on this page"),
 ]}
k = "rectus_capitis_posterior_minor"
S[k] = {"rows": [
  R("o", "Posterior tubercle of the atlas", VB("c1"), opt(B4(), tb=SPB), m(93) + ["sp_suboccip"], part=OQ(k)),
  R("i", "Medial part of the inferior nuchal line and the bone below it", OCC, B4("proximal"), m(93) + ["sp_suboccip"], part=IQ(k)),
  R("i", "Spinal dura", DURA, M5(), ["zheng2020", "sp_suboccip"], note=NDUR),
 ]}
k = "obliquus_capitis_inferior"
S[k] = {"rows": [
  R("o", "Spinous process and lamina of the axis", VB("c2"), opt(B4("distal"), tb={"x": [0, 0.6], "z": [0, 0.5]}), m(94) + ["sp_suboccip"], part=OQ(k)),
  R("i", "Transverse process of the atlas, back and below", VB("c1"), opt(B4("proximal"), tb=TPB), m(94) + ["sp_suboccip"], part=IQ(k)),
  R("i", "Spinal dura", DURA, M5(), ["pontell2013", "zheng2020"], note=NDUR + "; in all 14 specimens of Pontell 2013"),
 ]}
k = "obliquus_capitis_superior"
S[k] = {"rows": [
  R("o", "Upper surface of the transverse process of the atlas", VB("c1"), opt(B4("distal"), tb=TPB), m(94) + ["sp_suboccip"], part=OQ(k)),
  R("i", "Occipital bone between the superior and inferior nuchal lines, lateral to semispinalis capitis", OCC, B4("proximal"), m(94) + ["sp_suboccip"], part=IQ(k)),
 ]}
k = "splenius_capitis"
S[k] = {"note": "Mannan p. 86.",
 "rows": [
  R("o", "Lower half of the nuchal ligament", NUC, M5(), m(86), part=OQ(k)),
  *[SP("o", v, m(86)) for v in ("c7", "t1", "t2", "t3", "t4")],
  R("i", "Mastoid process", TMP, B4("proximal"), m(86) + ["keidan2021"], part=IQ(k)),
  R("i", "Occipital bone below the lateral third of the superior nuchal line", OCC, B4("proximal"), m(86) + ["keidan2021"]),
 ]}
k = "digastric"
S[k] = {"note": "Two bellies joined by the intermediate tendon; Mannan p. 74.",
 "rows": [
  R("o", "Posterior belly: mastoid notch of the temporal bone", TMP, B4("proximal"), m(74) + ["sp_digastric"], part=OQ(k)),
  R("i", "Anterior belly: digastric fossa of the mandible", MAND, B4(), m(74) + ["sp_digastric"], part=IQ(k)),
  R("i", "Intermediate tendon", MU("digastric_intermediate_tendon"), M5(), m(74) + ["sp_digastric"]),
  R("i", "Hyoid: body and greater horn, through the fibrous loop around the tendon", HYO, B4(), m(74) + ["sp_digastric"], note="the loop has no mesh: the point is where the muscle passes closest to the hyoid"),
 ]}
k = "digastric_intermediate_tendon"
S[k] = {"note": "Mannan pp. 74-75.",
 "rows": [
  R("o", "Posterior belly of digastric", MU("digastric"), opt(M5(), tb={"z": [0, 0.62]}), m(74) + ["sp_digastric"]),
  R("i", "Anterior belly of digastric", MU("digastric"), opt(M5(), tb={"z": [0.62, 1]}), m(74) + ["sp_digastric"]),
  R("i", "Hyoid: body and greater horn, through a fibrous loop", HYO, B4(), m(74) + ["sp_digastric"], note="the loop has no mesh: the point is where the tendon passes closest to the hyoid"),
  R("i", "Stylohyoid, which the tendon perforates near its insertion", MU("stylohyoid"), M5(), m(75) + ["sp_stylohyoid"]),
 ]}
k = "stylohyoid"
S[k] = {"drop_mesh": ["stylohyoid_ligament"],       # the ligament has its own record (below): a click on it opens that one
 "rows": [
  R("o", "Back of the styloid process, near its base", TMP, B4("proximal"), m(75) + ["sp_stylohyoid"], part=OQ(k)),
  R("i", "Hyoid: junction of the body and the greater horn", HYO, B4("distal"), m(75) + ["sp_stylohyoid"], part=IQ(k)),
  R("i", "Intermediate tendon of digastric, which perforates it", MU("digastric_intermediate_tendon"), X(M5(), "stylohyoid"), m(75) + ["sp_stylohyoid"]),
 ]}
S["stylohyoid_ligament"] = {"item": {"g": "lig", "n": "Stylohyoid ligament", "rg": "neck", "mesh": ["stylohyoid_ligament"]},
 "note": "Shimada 1988 (99 cases): a band runs from the angle of the mandible to this ligament. The two ends are recalled.",
 "rows": [
  R("o", "Tip of the styloid process", TMP, B4("proximal"), G4, st=REC),
  R("i", "Lesser horn of the hyoid", HYO, B4("distal"), G4, st=REC),
  R("i", "Middle pharyngeal constrictor, which arises from its lower part", MU("middle_pharyngeal_constrictor"), M5(), m(79) + ["sakamoto2014", "sp_pharynx"]),
  R("i", "Stylomandibular ligament (mandibulo-stylohyoid band)", MS("ligament", "stylomandibular_ligament"), M5(), ["shimada1988"]),
 ]}
k = "mylohyoid"
S[k] = {"rows": [
  R("o", "Whole length of the mylohyoid line of the mandible", MAND, B4(), m(75) + ["sp_mylohyoid"], part=OQ(k)),
  R("i", "Front of the body of the hyoid (posterior fibres)", HYO, B4("distal"), m(75) + ["sp_mylohyoid"], part=IQ(k)),
  NO("i", "Median raphe from the chin to the hyoid (middle and anterior fibres)", "aponeurosis", m(75) + ["sp_mylohyoid"], "the raphe has no mesh on this page"),
 ]}
k = "geniohyoid"
S[k] = {"rows": [
  R("o", "Inferior genial tubercle (mental spine) of the mandible", MAND, B4(), m(75) + ["punjabi2024"], part=OQ(k)),
  R("i", "Front of the body of the hyoid", HYO, B4(), m(75) + ["sp_suprahyoid"], part=IQ(k)),
 ]}
NOMS = "the fascial sling has no mesh: the point is where the muscle passes closest to the bone"
k = "omohyoid"
S[k] = {"note": "Mannan pp. 75-76. Rai 2008 (35 cadavers): an origin from the clavicle in 3; the tendon adheres to the internal jugular vein through the pretracheal layer.",
 "rows": [
  R("o", "Lower belly: upper border of the scapula near the suprascapular notch", B("scapula"), B4("distal"), m(75), part=OQ(k)),
  NO("o", "Lower belly: superior transverse scapular ligament", "ligament", m(75), "the ligament has no mesh on this page"),
  R("o", "Clavicle", B("clavicle"), None, ["rai2008"], var=True, note="a variant origin (3 of 35 cadavers)" + ND),
  R("i", "Upper belly: lower border of the body of the hyoid, lateral to sternohyoid", HYO, B4("proximal"), m(75), part=IQ(k)),
  R("i", "Intermediate tendon: clavicle, through a sling of deep cervical fascia", B("clavicle"), B4(), m(76), note=NOMS),
  R("i", "Intermediate tendon: rib 1, through the same sling", RB(1), B4(), m(76), note=NOMS),
 ]}
k = "omohyoid_intermediate_tendon"
S[k] = {"note": "Mannan p. 76. The tendon has no mesh of its own: the points are measured from the omohyoid mesh.",
 "rows": [
  R("i", "Clavicle, through a sling of deep cervical fascia", B("clavicle"), SM(B4(), "omohyoid"), m(76), note=NOMS),
  R("i", "Rib 1, through the same sling", RB(1), SM(B4(), "omohyoid"), m(76), note=NOMS),
 ]}
k = "sternohyoid"
S[k] = {"rows": [
  R("o", "Back of the manubrium", B("sternum"), B4("distal"), m(50) + ["sp_sternohyoid"], part=OQ(k)),
  R("o", "Back of the medial end of the clavicle", B("clavicle"), B4("distal"), m(50) + ["sp_sternohyoid"]),
  R("o", "Posterior sternoclavicular ligament", MS("ligament", "sternoclavicular_ligament"), M5("distal"), m(50) + ["sp_sternohyoid"]),
  R("i", "Lower border of the body of the hyoid", HYO, B4("proximal"), m(50) + ["sp_sternohyoid"], part=IQ(k)),
 ]}
k = "sternothyroid"
S[k] = {"note": "Mannan p. 50: oblique line of the thyroid cartilage. Fischer 1991: the two tubercles and a tendinous arch between them, not the oblique line.",
 "rows": [
  R("o", "Back of the manubrium, below sternohyoid", B("sternum"), B4("distal"), m(50), part=OQ(k)),
  CC("o", "Cartilage of rib 1", 1, m(50)),
  R("i", "Thyroid cartilage: oblique line, or the two tubercles and the arch between them", LX("thyroid"), B4("proximal"), m(50) + ["fischer1991"], st="contested", part=IQ(k)),
 ]}
k = "thyrohyoid"
S[k] = {"rows": [
  R("o", "Oblique line of the thyroid cartilage", LX("thyroid"), B4("distal"), m(76) + ["fischer1991"], part=OQ(k)),
  R("i", "Hyoid: lower border of the greater horn and the body", HYO, B4("proximal"), m(76), part=IQ(k)),
 ]}
k = "platysma"
S[k] = {"note": "Mannan p. 44; StatPearls. Davidovic 2021: fused with its fellow above the hyoid in 64 %, attached to the mandible without fusion in 16 %.",
 "rows": [
  R("o", "Fascia over the upper part of pectoralis major", MS("fascia", "pectoral_fascia"), M5("distal"), m(44) + ["sp_platysma"], part=OQ(k)),
  R("o", "Fascia over deltoid", MS("fascia", "deltoid_fascia"), M5("distal"), m(44) + ["sp_platysma"]),
  R("o", "Skin below the clavicle", SK("infraclavicular_fossa"), M5("distal"), m(44)),
  R("o", "Clavicle", B("clavicle"), B4("distal"), ["sp_platysma"]),
  R("i", "Lower border of the mandible", MAND, B4("proximal"), m(44) + ["sp_platysma", "minelli2023"], part=IQ(k)),
  R("i", "Skin of the cheek and the angle of the mouth", SK("buccal_region"), M5("proximal"), m(44) + ["sp_platysma"]),
  R("i", "Depressor anguli oris", MU("depressor_anguli_oris"), M5("proximal"), ["sp_platysma"]),
  R("i", "Risorius, which the posterior fibres join", MU("risorius"), M5("proximal"), m(44)),
  R("i", "Orbicularis oris", OOR, M5("proximal"), ["sp_platysma"]),
  NO("i", "Platysma of the other side, below the chin", "tendon", m(44) + ["davidovic2021", "sp_platysma"], "the fibres cross in the midline"),
 ]}
S["superficial_investing_cervical_fascia"] = {"item": {"g": "fas", "n": "Investing layer of the cervical fascia", "rg": "neck", "mesh": ["superficial_investing_cervical_fascia"]},
 "note": "Mannan pp. 46-47. Zhang 2002 (6 cadavers): no fascial layer between sternocleidomastoid and trapezius.",
 "rows": [
  R("o", "Nuchal ligament", NUC, M5(), m(47)), SP("o", "c7", m(47)),
  R("i", "External occipital protuberance and superior nuchal line", OCC, B4(), m(46)), R("i", "Mastoid process", TMP, B4(), m(46)),
  R("i", "Base of the mandible", MAND, B4(), m(46)),
  R("i", "Body of the hyoid", HYO, B4(), m(47)),
  R("i", "Masseteric and parotid fascia, and so the zygomatic arch", MASF, M5(), m(47), note="the parotid fascia has no mesh of its own"),
  R("i", "Stylomandibular ligament, its thickened deep part", MS("ligament", "stylomandibular_ligament"), M5(), m(47)),
  R("i", "Manubrium", B("sternum"), B4(), m(46)), R("i", "Clavicle", B("clavicle"), B4(), m(46)),
  R("i", "Acromion and spine of the scapula", B("scapula"), B4(), m(46)),
  R("i", "Trapezius, which it encloses", MU("trapezius"), M5(), m(46) + ["zhang2002"]),
  R("i", "Sternocleidomastoid, which it encloses", MU("sternocleidomastoid"), M5(), m(46) + ["zhang2002"]),
 ]}
# ---------------- pharynx, palate, tongue
k = "superior_pharyngeal_constrictor"
S[k] = {"note": "Mannan pp. 78-79. The pterygomandibular raphe is contested: absent in 36 % (Shimada 1989), in none of 15 heads (Iwanaga 2024), where the fibres continue into buccinator.",
 "rows": [
  R("o", "Pterygoid hamulus and the lower back edge of the medial pterygoid plate", SPH, B4("proximal"), m(78) + ["sp_pharynx"], part=OQ(k)),
  NO("o", "Pterygomandibular raphe", "ligament", m(78) + ["shimada1989", "iwanaga2024"], "the raphe has no mesh on this page", st="contested"),
  R("o", "Buccinator: continuous fibres", MU("bucinator"), M5(), ["iwanaga2024", "tsumori2007"]),
  R("o", "Back end of the mylohyoid line of the mandible", MAND, B4(), m(78) + ["tsumori2007"]),
  R("o", "Side of the root of the tongue", MS("viscera", "tongue"), M5(), m(78) + ["tsumori2007"]),
  R("i", "Pharyngeal tubercle of the occipital bone", OCC, B4("proximal"), m(79) + ["sp_pharynx"], part=IQ(k)),
  NO("i", "Pharyngeal raphe", "ligament", m(79) + ["sp_pharynx"], NRAPH),
 ]}
k = "middle_pharyngeal_constrictor"
S[k] = {"note": "Mannan p. 79; Sakamoto 2014 (41 cadavers).",
 "rows": [
  R("o", "Upper border of the greater horn and the lesser horn of the hyoid", HYO, B4("distal"), m(79) + ["sakamoto2014", "sp_pharynx"], part=OQ(k)),
  R("o", "Lower part of the stylohyoid ligament", MS("ligament", "stylohyoid_ligament"), M5(), m(79) + ["sakamoto2014", "sp_pharynx"]),
  NO("i", "Pharyngeal raphe", "ligament", m(79) + ["sakamoto2014", "sp_pharynx"], NRAPH, part=IQ(k)),
  R("i", "Hyoglossus (some fibres)", MU("hyoglossus"), M5(), ["sakamoto2014"], var=True),
 ]}
k = "inferior_pharyngeal_constrictor"
S[k] = {"note": "Mannan p. 79; the book prints 'carotid' for the cricoid cartilage.",
 "rows": [
  R("o", "Oblique line of the thyroid cartilage", LX("thyroid"), opt(B4(), tb={"y": [0.1, 0.75], "z": [0.15, 0.7]}), m(79) + ["fischer1991"], part=OQ(k)),
  R("o", "Inferior horn of the thyroid cartilage", LX("thyroid"), opt(B4(), tb={"y": [0, 0.25], "z": [0, 0.35]}), m(79)),
  R("o", "Side of the cricoid cartilage (cricopharyngeal part)", LX("cricoid"), B4("distal"), m(79) + ["sp_pharynx"]),
  NO("i", "Pharyngeal raphe", "ligament", m(79) + ["sp_pharynx"], NRAPH, part=IQ(k)),
 ]}
k = "stylopharyngeus"
S[k] = {"rows": [
  R("o", "Medial side of the base of the styloid process", TMP, B4("proximal"), ["sp_stylophar"], part=OQ(k)),
  R("i", "Back edge of the lamina of the thyroid cartilage", LX("thyroid"), B4("distal"), ["sp_stylophar", "choi2014lp"], part=IQ(k)),
  R("i", "Palatopharyngeus, with which it blends", MU("palatopharyngeus"), M5("distal"), ["sp_stylophar"]),
  R("i", "Pharyngeal wall", MS("viscera", "laryngopharynx"), M5("distal"), ["choi2014lp"]),
  R("i", "Epiglottis, through the lateral glosso-epiglottic fold", MS("viscera", "epiglottis"), M5("distal"), ["sp_stylophar", "choi2014lp"]),
 ]}
k = "palatopharyngeus"
S[k] = {"rows": [
  R("o", "Soft palate and the palatine aponeurosis", MS("viscera", "soft_palate"), M5("proximal"), ["sakamoto2015pp", "sp_pharynx"], note="the aponeurosis has no mesh: the point is on the soft palate"),
  R("o", "Back edge of the hard palate (palatine bone)", B("palatine"), B4("proximal"), ["sp_pharynx"], part=OQ(k)),
  R("i", "Back edge of the thyroid cartilage", LX("thyroid"), B4("distal"), ["sumida2012", "sp_pharynx"], part=IQ(k)),
  R("i", "Wall of the lower pharynx", MS("viscera", "laryngopharynx"), M5("distal"), ["sumida2012", "choi2014lp"]),
  R("i", "Cricopharyngeal part of the inferior constrictor", MU("inferior_pharyngeal_constrictor"), M5("distal"), ["fukino2021"]),
 ]}
k = "genioglossus"
S[k] = {"rows": [
  R("o", "Superior genial tubercle (mental spine) of the mandible", MAND, B4(), ["punjabi2024", "sakamoto2017", "sp_genioglossus"], part=OQ(k)),
  R("i", "Tongue, from tip to root", MS("viscera", "tongue"), M5(), ["sakamoto2017", "sp_genioglossus"]),
  R("i", "Body of the hyoid (lowest fibres)", HYO, B4("distal"), ["sakamoto2017", "sp_genioglossus"], part=IQ(k)),
  R("i", "Epiglottis (lowest fibres)", MS("viscera", "epiglottis"), M5(), ["sakamoto2017"]),
 ]}
k = "hyoglossus"
S[k] = {"rows": [
  R("o", "Whole greater horn of the hyoid", HYO, opt(B4("distal"), tb={"z": [0, 0.6]}), m(76) + ["sakamoto2017"], part=OQ(k)),
  R("o", "Lateral part of the body of the hyoid", HYO, opt(B4("distal"), tb={"z": [0.6, 1]}), m(76) + ["sakamoto2017"]),
  R("i", "Side of the back of the tongue", MS("viscera", "tongue"), M5("proximal"), m(76) + ["sp_hyoglossus"], part=IQ(k)),
 ]}
# ---------------- larynx
k = "cricothyroid"
S[k] = {"note": "Mannan p. 50; StatPearls: two heads.",
 "rows": [
  R("o", "Front and side of the arch of the cricoid cartilage", LX("cricoid"), opt(B4(), tb={"z": [0.35, 1]}), m(50) + ["sp_arytenoid"], part=OQ(k)),
  R("i", "Straight part: lower rim of the lamina of the thyroid cartilage", LX("thyroid"), opt(B4(), tb={"y": [0, 0.5], "z": [0.4, 1]}), m(50) + ["sp_arytenoid"], part=IQ(k)),
  R("i", "Oblique part: inferior horn of the thyroid cartilage", LX("thyroid"), opt(B4(), tb={"y": [0, 0.3], "z": [0, 0.35]}), ["sp_arytenoid"]),
 ]}
k = "transverse_arytenoid"
S[k] = {"note": "One muscle across the midline: origin and insertion are the same place on the two sides.",
 "rows": [
  R("o", "Back of the right arytenoid cartilage and its muscular process", BG("arytenoid_cartilage_r", "hyoid", "Arytenoid cartilage"), B4(), ["sp_larynxmus", "mossallam1987"], part=OQ(k)),
  R("i", "Back of the left arytenoid cartilage and its muscular process", BG("arytenoid_cartilage_l", "hyoid", "Arytenoid cartilage"), B4(), ["sp_larynxmus", "mossallam1987"], part=IQ(k)),
 ]}
def LM(key, name, mesh, note, rows): S[key] = {"item": {"g": "mus", "n": name, "rg": "head", "mesh": [mesh]}, **({"note": note} if note else {}), "rows": rows}
LM("posterior_cricoarytenoid", "Posterior cricoarytenoid", "posterior_crico_arytenoid_muscle", "On this page the mesh lies about 5 mm behind the cricoid lamina: no point is drawn across that gap.", [
  R("o", "Back of the lamina of the cricoid cartilage", LX("cricoid"), B4(), ["sp_larynxmus", "sp_cricoid"]),
  R("i", "Muscular process of the arytenoid cartilage (two bellies)", LX("arytenoid"), B4(), ["sp_larynxmus", "bryant1996"])])
LM("lateral_cricoarytenoid", "Lateral cricoarytenoid", "lateral_crico_arytenoid_muscle", None, [
  R("o", "Upper border of the side of the cricoid arch", LX("cricoid"), B4("distal"), ["sp_larynxmus", "sp_cricoid"]),
  R("i", "Muscular process of the arytenoid cartilage, in front", LX("arytenoid"), B4(), ["sp_larynxmus", "mossallam1987"])])
LM("thyroarytenoid", "Thyroarytenoid, external part", "external_part_of_thyro_arytenoid_muscle", "The vocal part (vocalis) and the vocal ligament have no mesh.", [
  R("o", "Inner surface of the thyroid cartilage at its angle", LX("thyroid"), opt(B4(), tb={"z": [0.55, 1]}), ["sp_larynxmus", "sp_larynx"]),
  R("o", "Median cricothyroid ligament", MS("ligament", "median_cricothyroid_ligament"), M5(), ["sp_larynx"]),
  R("i", "Front and side of the arytenoid cartilage", LX("arytenoid"), B4(), ["sp_larynxmus", "mossallam1987"])])
LM("thyroepiglotticus", "Thyroepiglottic part of thyroarytenoid", "thyro_epiglottic_part_of_thyro_arytenoid_muscle", "Reidenbach 1998: no muscle fibre inserts on the epiglottis itself.", [
  R("o", "Inner surface of the thyroid cartilage", LX("thyroid"), B4(), ["sp_larynxmus"]),
  R("i", "Edge of the epiglottis", MS("viscera", "epiglottis"), M5(), ["sp_larynxmus", "reidenbach1998"], st="contested")])
LM("aryepiglotticus", "Aryepiglottic part of oblique arytenoid", "ary_epiglottic_part_of_oblique_arytenoid_muscle", "Reidenbach 1998: the aryepiglottic fold reaches the epiglottis, its muscle fibres do not.", [
  R("o", "Apex of the arytenoid cartilage", LX("arytenoid"), B4(), ["sp_larynxmus"]),
  R("i", "Side of the epiglottis, in the aryepiglottic fold", MS("viscera", "epiglottis"), M5(), ["sp_larynxmus", "reidenbach1998"], st="contested")])
def LL(key, name, mesh, note, rows, g="lig", rg="neck"): S[key] = {"item": {"g": g, "n": name, "rg": rg, "mesh": [mesh]}, **({"note": note} if note else {}), "rows": rows}
LL("median_cricothyroid_ligament", "Median cricothyroid ligament", "median_cricothyroid_ligament", None, [
  R("o", "Upper border of the cricoid arch, front", LX("cricoid"), B4(), ["sp_larynx", "sp_cricoaryt"]),
  R("i", "Middle of the lower part of the thyroid cartilage", LX("thyroid"), B4(), ["sp_larynx", "sp_cricoaryt"])])
LL("median_thyrohyoid_ligament", "Median thyrohyoid ligament", "median_thyrohyoid_ligament", None, [
  R("o", "Upper border of the thyroid cartilage, in the midline", LX("thyroid"), opt(B4(), tb={"y": [0.4, 1], "z": [0.5, 1]}), ["sp_thyrohyoidmem", "sp_larynx"]),
  R("i", "Back of the body of the hyoid", HYO, B4(), ["sp_thyrohyoidmem", "sp_larynx"])])
LL("lateral_thyrohyoid_ligament", "Lateral thyrohyoid ligament", "lateral_thyrohyoid_ligament", "On this page the mesh lies above the greater horn, 5 mm or more from both of its ends: no point is drawn.", [
  R("o", "Superior horn of the thyroid cartilage", LX("thyroid"), B4(), G4, st=REC),
  R("i", "Tip of the greater horn of the hyoid", HYO, B4(), G4, st=REC)])
LL("thyrohyoid_membrane", "Thyrohyoid membrane (mesh named quadrangular membrane)", "quadrangular_membrane", "The source atlas names this mesh 'Quadrangular membrane', but it spans from the thyroid cartilage to the hyoid and lies 4 mm or more from the epiglottis and away from the arytenoid: it has the place of the thyrohyoid membrane. This is our reading of its position, not a published label.", [
  R("o", "Upper border of the thyroid cartilage", LX("thyroid"), B4("distal"), ["sp_thyrohyoidmem"]),
  R("i", "Hyoid: body and greater horn", HYO, B4("proximal"), ["sp_thyrohyoidmem"]),
  R("i", "Median thyrohyoid ligament, its thickened middle", MS("ligament", "median_thyrohyoid_ligament"), M5(), ["sp_thyrohyoidmem"])])
LL("conus_elasticus", "Conus elasticus (mesh named cricopharyngeal ligament)", "cricopharyngeal_ligament", "The source atlas names this mesh 'Cricopharyngeal ligament', but it runs from the cricoid arch to the thyroid angle and the vocal process of the arytenoid: it has the place of the conus elasticus. This is our reading of its position, not a published label. Attachments after Reidenbach 1996.", [
  R("o", "Upper rim of the cricoid arch", LX("cricoid"), B4("distal"), ["reidenbach1996", "sp_cricoaryt"]),
  R("i", "Vocal process of the arytenoid cartilage", LX("arytenoid"), B4("proximal"), ["reidenbach1996"]),
  R("i", "Inner surface of the thyroid cartilage at its angle", LX("thyroid"), B4("proximal"), G4, st=REC),
  R("i", "Median cricothyroid ligament, its thickened front", MS("ligament", "median_cricothyroid_ligament"), M5(), ["sp_cricoaryt"])])
# ---------------- jaw
k = "temporalis"
S[k] = {"note": "Mannan p. 12: the temporal fossa except its zygomatic part.",
 "rows": [
  R("o", "Temporal fossa: parietal bone below the inferior temporal line", B("parietal"), B4(), m(12), part=OQ(k)),
  R("o", "Temporal fossa: frontal bone", FRO, B4(), m(12)),
  R("o", "Temporal fossa: squamous part of the temporal bone", TMP, opt(B4(), tb={"y": [0.5, 1]}), m(12)),
  R("o", "Temporal fossa: greater wing of the sphenoid", SPH, B4(), m(12)),
  R("o", "Deep surface of the temporal fascia", TF, M5("proximal"), m(12), note="the page has only the superficial layer of the fascia"),
  R("i", "Coronoid process: tip, borders and medial surface", MAND, B4("distal"), m(12), part=IQ(k)),
  R("i", "Front border of the ramus down to the retromolar triangle", MAND, opt(B4("distal"), tb={"y": [0.35, 0.65]}), m(12) + ["benninger2012"]),
 ]}
k = "temporalis_tendon"
S[k] = {"note": "No mesh of its own: the points are measured from the lower part of the temporalis mesh.",
 "rows": [
  R("i", "Coronoid process: tip, borders and medial surface", MAND, SM(B4("distal"), "temporalis_muscle"), m(12), part="temporalis.insertion_q323"),
  R("i", "Front border of the ramus down to the retromolar triangle", MAND, opt(SM(B4("distal"), "temporalis_muscle"), tb={"y": [0.35, 0.65]}), m(12) + ["benninger2012"]),
 ]}
k = "masseter"
S[k] = {"note": "Mannan p. 36: three layers. Mezey 2022 and Hur 2026 describe a further deep part to the coronoid process.",
 "rows": [
  R("o", "Superficial layer: lower border of the front two thirds of the zygomatic arch", ZYG, B4("proximal"), m(36) + ["sp_masseter"], part=OQ(k)),
  R("o", "Superficial layer: zygomatic process of the maxilla", MAX, B4(), m(36) + ["sp_masseter"]),
  R("o", "Middle and deep layers: deep surface and back third of the arch (temporal bone)", TMP, B4("proximal"), m(36) + ["mezey2022", "sp_masseter"]),
  R("i", "Superficial layer: angle and lower lateral surface of the ramus", MAND, opt(B4("distal"), tb={"y": [0, 0.35], "x": [0.5, 1], "z": [0, 0.4]}), m(36) + ["sp_masseter"], part=IQ(k)),
  R("i", "Middle layer: middle of the lateral surface of the ramus", MAND, opt(B4(), tb={"y": [0.35, 0.65], "x": [0.6, 1], "z": [0, 0.4]}), m(36)),
  R("i", "Deep layer: upper ramus and coronoid process", MAND, opt(B4(), tb={"y": [0.65, 1]}), m(36) + ["mezey2022", "hur2026"]),
 ]}
k = "lateral_pterygoid"
S[k] = {"note": "Mannan p. 37. The share that reaches the disc is contested: condyle with disc and capsule in 55.5 %, condyle only 27.8 %, disc and capsule only 16.7 % (Antonopoulou 2013, 36 joints); a small part (Schmolke 1994); none directly (Heylings 1995, Christo 2005).",
 "rows": [
  R("o", "Upper head: infratemporal surface and crest of the greater wing", SPH, opt(B4(), sb={"y": [0.75, 1], "z": [0.35, 1]}), m(37) + ["sp_latpter"]),
  R("o", "Lower head: lateral surface of the lateral pterygoid plate", SPH, opt(B4(), sb={"y": [0, 0.6]}), m(37) + ["sp_latpter"], part=OQ(k)),
  R("o", "Lower head: pyramidal process of the palatine bone", B("palatine"), B4(), ["sp_latpter"]),
  R("o", "Lower head: tuberosity of the maxilla", MAX, B4(), ["sp_latpter"]),
  R("i", "Pterygoid fovea on the neck of the mandible", MAND, B4(), m(37) + ["sp_latpter", "antonopoulou2013"], part=IQ(k)),
  R("i", "Front of the disc of the jaw joint", TMD, M5(), m(37) + ["antonopoulou2013", "schmolke1994", "heylings1995", "christo2005", "carpentier1988"], st="contested"),
  R("i", "Front of the capsule of the jaw joint", TMC, M5(), m(37) + ["antonopoulou2013", "heylings1995", "sp_tmj"]),
 ]}
k = "medial_pterygoid"
S[k] = {"note": "Mannan p. 37. Bhojwani 2017 (39 half-heads): the deep head also from the lateral surface of the medial plate in 28.",
 "rows": [
  R("o", "Deep head: medial surface of the lateral pterygoid plate and the pterygoid fossa", SPH, B4("proximal"), m(37) + ["bhojwani2017", "sp_medpter"], part=OQ(k)),
  R("o", "Deep head: pyramidal process of the palatine bone", B("palatine"), B4(), m(37) + ["sp_medpter"]),
  R("o", "Superficial head: tuberosity of the maxilla", MAX, B4(), m(37) + ["sp_medpter"]),
  R("i", "Medial surface of the angle and ramus of the mandible", MAND, B4("distal"), m(37) + ["sp_medpter"], part=IQ(k)),
 ]}
LL("temporomandibular_joint_capsule", "Articular capsule of the temporomandibular joint", "articular_capsule_of_temporomandibular_joint", "Schmolke 1994: fibres straight from the temporal bone to the mandible only on the lateral side; elsewhere the two layers of the disc go to one bone each.", [
  R("o", "Temporal bone around the mandibular fossa and articular tubercle", TMP, B4(), ["schmolke1994"]),
  R("i", "Neck of the mandible", MAND, B4("distal"), ["schmolke1994"]),
  R("i", "Edge of the articular disc", TMD, M5(), ["schmolke1994", "sp_tmj"]),
  R("i", "Lateral pterygoid, front", MU("lateral_pterygoid"), M5(), m(37) + ["antonopoulou2013", "sp_tmj"])], rg="head")
LL("temporomandibular_joint_disc", "Articular disc of the temporomandibular joint", "articular_disc_of_temporomandibular_joint", None, [
  R("o", "Temporal bone (upper layer)", TMP, B4(), ["schmolke1994"]),
  R("i", "Condyle of the mandible, medial and lateral poles (lower layer)", MAND, B4(), ["schmolke1994", "sp_tmj"]),
  R("i", "Capsule of the joint", TMC, M5(), ["schmolke1994", "sp_tmj"]),
  R("i", "Masseter and its fascia, lateral side", MU("masseter"), M5(), ["schmolke1994"]),
  R("i", "Upper head of lateral pterygoid", MU("lateral_pterygoid"), M5(), ["antonopoulou2013", "schmolke1994", "heylings1995", "christo2005"], st="contested")], rg="head")
LL("lateral_temporomandibular_ligament", "Lateral temporomandibular ligament", TMLN, "Contested as a separate ligament: none in 9 joints, where the masseteric fascia ran into the lateral capsule (Fukino 2025); part of it goes to the temporalis fascia (Schmolke 1994).", [
  R("o", "Zygomatic process of the temporal bone and the articular tubercle", TMP, B4("proximal"), G4 + ["fukino2025"], st="contested"),
  R("i", "Side and back of the neck of the mandible", MAND, B4("distal"), G4 + ["fukino2025"], st="contested"),
  R("i", "Lateral side of the joint capsule", TMC, M5(), ["fukino2025"]),
  R("i", "Masseteric fascia", MASF, M5(), ["fukino2025"]),
  R("i", "Temporal fascia (part of the ligament)", TF, M5("proximal"), ["schmolke1994"])], rg="head")
LL("sphenomandibular_ligament", "Sphenomandibular ligament", "sphenomandibular_ligament", "Shiozaki 2007 (40 sides): lingula; also the rear of the ramus in 12 and the posterior border in 23. The link to the medial capsule is contested (Loughner 1997: separate; StatPearls: inserts into it on the way).", [
  R("o", "Spine of the sphenoid", SPH, B4("proximal"), ["garg2001", "sp_tmj"]),
  R("i", "Lingula of the mandible", MAND, B4("distal"), ["shiozaki2007", "sp_tmj"]),
  R("i", "Medial side of the joint capsule", TMC, M5(), ["sp_tmj", "loughner1997"], st="contested")], rg="head")
LL("stylomandibular_ligament", "Stylomandibular ligament", "stylomandibular_ligament", "Mannan p. 47: a thickened part of the investing cervical fascia. Shimada 1988 (99 cases): the band from the angle runs to the stylohyoid ligament.", [
  R("o", "Styloid process", TMP, B4("proximal"), m(47) + ["sp_tmj"]),
  R("o", "Stylohyoid ligament", MS("ligament", "stylohyoid_ligament"), M5(), ["shimada1988"]),
  R("i", "Angle and back edge of the mandible", MAND, B4(), m(47) + ["sp_tmj"])], rg="head")
LL("masseteric_fascia", "Masseteric fascia", "masseteric_fascia", "Its continuity with the joint capsule is read (Fukino 2025); the bony borders are recalled.", [
  R("o", "Zygomatic arch (zygomatic bone)", ZYG, B4("proximal"), G4, st=REC), R("o", "Zygomatic arch (temporal bone)", TMP, B4("proximal"), G4, st=REC),
  R("i", "Lower border and angle of the mandible", MAND, B4("distal"), G4, st=REC),
  R("i", "Lateral side of the jaw joint capsule", TMC, M5(), ["fukino2025"]),
  R("i", "Investing layer of the cervical fascia", ICF, M5(), m(47)),
  R("i", "Risorius arises from it", MU("risorius"), M5(), ["sp_risorius", "bae2014"])], g="fas", rg="head")
LL("temporal_fascia", "Temporal fascia, superficial layer", "superficial_layer_of_temporal_fascia", "Mannan p. 12. At the arch: upper margin in 56 %, upper lateral surface in 44 % (Hwang 1999); layers to both surfaces (Kartum 2026). The deep layer has no mesh.", [
  R("o", "Superior temporal line: parietal bone", B("parietal"), B4("proximal"), m(12)), R("o", "Superior temporal line: frontal bone", FRO, B4(), m(12)),
  R("i", "Upper border of the zygomatic arch: zygomatic bone", ZYG, B4("distal"), m(12) + ["hwang1999", "kartum2026"]),
  R("i", "Upper border of the zygomatic arch: temporal bone", TMP, B4("distal"), m(12) + ["hwang1999", "kartum2026"]),
  R("i", "Temporalis, which arises from its deep surface", MU("temporalis_muscle"), M5("proximal"), m(12))], g="fas", rg="head")
LL("epicranial_aponeurosis", "Epicranial aponeurosis (galea)", "epicranial_aponeurosis", "Mannan pp. 9-11.", [
  R("o", "External occipital protuberance and superior nuchal line", OCC, opt(B4("distal"), tb={"x": [0, 0.45], "y": [0.38, 0.6]}), m(9)),
  R("o", "Occipitalis", MU("occipitalis_muscle"), M5(), m(11)), R("i", "Frontalis", MU("frontalis"), M5(), m(11) + ["angrigiani2024"]),
  R("i", "Zygomatic arch, over the temporal fascia", ZYG, B4(), m(9, 10)),
  R("i", "Temporoparietalis", MU("temporoparietalis_muscle"), M5(), ["yi2026"])], g="fas", rg="head")
# ---------------- face
k = "frontalis"
S[k] = {"note": "No attachment to bone (Mannan p. 11).",
 "rows": [
  R("o", "Front of the epicranial aponeurosis", GAL, M5(), m(11) + ["angrigiani2024", "sp_frontalis"], part=OQ(k)),
  R("i", "Skin of the eyebrow", SK("eyebrow"), M5("distal"), m(11) + ["sp_frontalis"], part=IQ(k)),
  R("i", "Skin of the root of the nose", SK("nasal_region"), M5("distal"), m(11)),
  R("i", "Orbicularis oculi", MU("orbicularis_oculi"), M5("distal"), m(11) + ["angrigiani2024"]),
  R("i", "Corrugator supercilii", MU("corrugator_supercilii"), M5("distal"), m(11)), R("i", "Procerus", MU("procerus"), M5("distal"), m(11)),
 ]}
LM("occipitalis", "Occipitalis", "occipitalis_muscle", "Mannan p. 11.", [
  R("o", "Lateral two thirds of the superior nuchal line", OCC, B4("distal"), m(11)), R("o", "Mastoid part of the temporal bone", TMP, B4("distal"), m(11)),
  R("i", "Back of the epicranial aponeurosis", GAL, M5(), m(11))])
LM("temporoparietalis", "Temporoparietalis", "temporoparietalis_muscle", "Not constant: in 61.7 % of 60 sides (Yi 2026); rarely developed (Mannan p. 11).", [
  R("o", "Temporal fascia above the ear", TF, M5("distal"), G4, st=REC),
  R("i", "Epicranial aponeurosis", GAL, M5("proximal"), ["yi2026"]),
  NO("i", "Superficial musculo-aponeurotic layer of the face (SMAS)", "aponeurosis", ["yi2026"], "the SMAS has no mesh on this page")])
k = "procerus"
S[k] = {"rows": [
  R("o", "Fascia over the lower part of the nasal bones", BG("nasal_r", "nasal", "Nasal bone"), B4("distal"), ["sp_procerus"], part=OQ(k), note="one mesh for both sides: the point is on the right bone"),
  R("o", "Upper lateral cartilage of the nose", BG("lateral_process_of_nasal_septal_cartilage_r", "nasal", "Upper lateral cartilage"), B4("distal"), ["sp_procerus"]),
  R("i", "Skin between the eyebrows", MS("skin", "skin_frontal_region_r", "skin_nasal_region_r"), M5("proximal"), ["sp_procerus"], part=IQ(k)),
  R("i", "Frontalis", MU("frontalis_r", "frontalis_l"), M5("proximal"), m(11)),
 ]}
LM("corrugator_supercilii", "Corrugator supercilii", "corrugator_supercilii", None, [
  R("o", "Medial end of the supra-orbital ridge of the frontal bone", FRO, B4("distal"), ["sp_corrugator", "park2003", "janis2007"]),
  R("i", "Skin of the eyebrow", SK("eyebrow", "orbital_region"), M5(), ["sp_corrugator"]),
  R("i", "Frontalis", MU("frontalis"), M5(), m(11)), R("i", "Orbicularis oculi", MU("orbicularis_oculi"), M5(), m(33))])
k = "orbicularis_oculi"
S[k] = {"note": "Mannan p. 33: orbital, palpebral and lacrimal parts.",
 "rows": [
  NO("o", "Medial palpebral ligament (orbital and palpebral parts)", "ligament", m(33) + ["sp_oculi"], "the ligament has no mesh on this page"),
  R("o", "Orbital part: nasal part of the frontal bone", FRO, opt(B4(), tb={"x": [0, 0.3]}), m(33), part=OQ(k)),
  R("o", "Orbital part: frontal process of the maxilla", MAX, opt(B4(), tb={"y": [0.6, 1]}), m(33)),
  R("o", "Lacrimal part: crest of the lacrimal bone", B("lacrimal"), B4(), m(33) + ["kakizaki2010"]),
  R("o", "Lacrimal part: fascia of the lacrimal sac", MS("fascia", "lacrimal_sac"), M5(), m(33), note="no mesh for the fascia: the point is on the sac"),
  R("i", "Skin of the eyebrow", SK("eyebrow"), M5("proximal"), m(33) + ["sp_oculi"], part=IQ(k)),
  R("i", "Frontalis", MU("frontalis"), M5("proximal"), m(33)), R("i", "Corrugator supercilii", MU("corrugator_supercilii"), M5("proximal"), m(33)),
  R("i", "Upper tarsus", MS("ligament", "superior_tarsus"), M5(), m(33) + ["sp_oculi"]), R("i", "Lower tarsus", MS("ligament", "inferior_tarsus"), M5(), m(33) + ["sp_oculi"]),
  NO("i", "Lateral palpebral raphe", "ligament", ["sp_oculi"], "the raphe has no mesh on this page"),
 ]}
k = "nasalis"
S[k] = {"note": "Transverse and alar parts (Hur 2010, 2011); Kitamura 2026 adds a third part from the greater alar cartilage.",
 "rows": [
  R("o", "Maxilla, above the canine and incisor teeth", MAX, B4("distal"), ["hur2010", "hur2011na"], part=OQ(k)),
  R("o", "Major alar cartilage (third part)", BG("major_alar_cartilage", "nasal", "Major alar cartilage"), B4(), ["kitamura2026"]),
  R("i", "Transverse part: aponeurosis over the bridge, on the upper lateral cartilage", BG("lateral_process_of_nasal_septal_cartilage", "nasal", "Upper lateral cartilage"), B4(), G4, st=REC, part=IQ(k), note="the aponeurosis has no mesh: the point is on the cartilage under it"),
  R("i", "Alar part: skin at the alar crease", SK("nasal_region"), M5("distal"), ["hur2011na"]),
 ]}
k = "depressor_septi_nasi"
S[k] = {"note": "The lower end is contested: maxilla in 44 %, orbicularis oris in 39 %, floating in 17 % (Ebrahimi 2012, 82 muscles); never directly the maxilla (Kikuta 2020, 20 sides); part of one layer with its neighbours (Iwanaga 2026).",
 "rows": [
  R("o", "Maxilla above the incisors", MAX, B4("distal"), ["ebrahimi2012", "kikuta2020", "sinno2015"], st="contested", part=OQ(k)),
  R("o", "Orbicularis oris", OOR, M5(), ["ebrahimi2012", "kikuta2020", "barbosa2013", "sinno2015"], st="contested"),
  R("i", "Nasal septum", BG("nasal_septal_cartilage", "nasal", "Nasal septal cartilage"), B4(), ["kikuta2020", "ebrahimi2012", "iwanaga2026pl"], st="contested", part=IQ(k), note="Iwanaga 2026 saw no direct insertion into the septal cartilage for orbicularis oris, which is continuous with it"),
  R("i", "Medial crus of the major alar cartilage", BG("major_alar_cartilage", "nasal", "Major alar cartilage"), B4(), ["kikuta2020", "ebrahimi2012", "sinno2015"]),
 ]}
LM("levator_labii_superioris_alaeque_nasi", "Levator labii superioris alaeque nasi", "levator_nasolabialis", None, [
  R("o", "Frontal process of the maxilla", MAX, B4("proximal"), ["hur2010"]),
  R("i", "Ala of the nose: major alar cartilage", BG("major_alar_cartilage", "nasal", "Major alar cartilage"), B4("distal"), G4, st=REC),
  R("i", "Skin of the nasolabial fold and upper lip", SK("nasolabial_sulcus", "oral_region"), M5("distal"), G4, st=REC),
  R("i", "Levator labii superioris, with which it blends", MU("levator_labii_superioris"), M5("distal"), G4, st=REC)])
k = "levator_labii_superioris"
S[k] = {"rows": [
  R("o", "Lower margin of the orbit: maxilla", MAX, B4("proximal"), ["ferreira1997", "sp_lls"], part=OQ(k)),
  R("o", "Lower margin of the orbit: zygomatic bone", ZYG, B4("proximal"), ["sp_lls"], note="StatPearls: the origin reaches towards the zygomatic bone"),
  R("i", "Muscle of the upper lip (orbicularis oris)", OOR, M5("distal"), ["sp_lls"]),
  R("i", "Skin of the upper lip", SK("oral_region"), M5("distal"), G4, st=REC, part=IQ(k)),
  R("i", "Alar part of nasalis at the alar crease", MU("nasalis"), M5("distal"), ["sp_lls"]),
 ]}
k = "levator_anguli_oris"
S[k] = {"rows": [
  R("o", "Canine fossa of the maxilla, below the infra-orbital foramen", MAX, B4("proximal"), ["sp_lao"], part=OQ(k)),
  MOD(["sp_lao", "kishibe2026"], part=IQ(k), pl=M5("distal")),
 ]}
k = "zygomaticus_major"
S[k] = {"note": "Two bundles in 34 % of 50 half-faces, one above and one below the corner of the mouth (Pessa 1998).",
 "rows": [
  R("o", "Zygomatic bone, lateral surface at the temporal process", ZYG, B4("proximal"), ["sarilita2021", "pessa1998"], part=OQ(k)),
  MOD(["pessa1998", "kishibe2026", "sp_lao"], part=IQ(k), pl=M5("distal")),
 ]}
k = "zygomaticus_minor"
S[k] = {"note": "Choi 2014: to the upper lip only in 63 %, lip and ala of the nose in 27.8 %, absent in 9.2 %.",
 "rows": [
  R("o", "Zygomatic bone, in front of zygomaticus major", ZYG, B4("proximal"), G4, st=REC, part=OQ(k)),
  R("i", "Upper lip: orbicularis oris", OOR, M5("distal"), ["sp_lao", "choi2014zm"], part=IQ(k)),
  R("i", "Upper lip: skin", SK("oral_region"), M5("distal"), G4, st=REC),
  R("i", "Ala of the nose", BG("major_alar_cartilage", "nasal", "Major alar cartilage"), B4("distal"), ["choi2014zm"], var=True, note="27.8 %; the source names the ala, the point is on its cartilage"),
 ]}
k = "risorius"
S[k] = {"note": "Mannan p. 34. Bae 2014: from the fascia over the SMAS in 58.7 %, the masseter tendon in 6.5 %, both in 34.8 %.",
 "rows": [
  R("o", "Parotid fascia", MS("fascia", "parotid_gland"), M5(), m(34) + ["sp_risorius"], note="the fascia has no mesh: measured to the gland it covers"),
  R("o", "Fascia over masseter", MASF, M5(), ["sp_risorius", "bae2014"], part=OQ(k)),
  R("o", "Masseter (its tendon)", MU("masseter"), M5(), ["bae2014"]),
  R("o", "Platysma", MU("platysma"), M5(), ["sp_risorius"] + m(44)),
  MOD(["sp_lao"], part=IQ(k)),
  R("i", "Skin at the angle of the mouth", SK("angle_of_mouth", "buccal_region"), M5(), m(34) + ["sp_risorius"]),
 ]}
k = "buccinator"
S[k] = {"note": "Mannan p. 34. Iwanaga 2024 (15 heads): from the retromolar area, the tuberosity of the maxilla and the pterygoid hamulus, continuous with the superior constrictor, no raphe between them.",
 "rows": [
  R("o", "Mandible, outer surface opposite the three molars", MAND, B4(), m(34) + ["iwanaga2024", "sp_buccinator"], part=OQ(k)),
  R("o", "Maxilla, outer surface opposite the three molars", MAX, B4(), m(34) + ["iwanaga2024", "sp_buccinator"]),
  R("o", "Pterygoid hamulus", SPH, B4(), ["iwanaga2024"]),
  NO("o", "Pterygomandibular raphe", "ligament", m(34) + ["sp_buccinator", "iwanaga2024", "shimada1989"], "the raphe has no mesh on this page", st="contested"),
  R("o", "Superior pharyngeal constrictor: continuous fibres", MU("superior_pharyngeal_constrictor"), M5(), ["iwanaga2024", "tsumori2007"]),
  MOD(m(34) + ["sp_buccinator", "kishibe2026"], part=IQ(k)),
 ]}
k = "orbicularis_oris"
S[k] = {"note": "Mannan pp. 33-34: a superficial layer from the muscles that reach the lips, a middle one from buccinator, a deep one from bone.",
 "rows": [
  R("o", "Deep layer: incisive fossa of the maxilla", MAX, opt(B4("proximal"), tb={"x": [0.05, 0.5]}), m(34), part=OQ(k)),
  R("o", "Anterior nasal spine", MAX, opt(B4("proximal"), tb={"x": [0, 0.08], "z": [0.6, 1]}), m(34) + ["sp_oris"]),
  R("o", "Deep layer: incisive fossa of the mandible", MAND, B4("distal"), m(34)),
  R("o", "Middle layer: buccinator", MU("bucinator"), M5(), m(34) + ["sp_buccinator"]),
  R("o", "Superficial layer: levator anguli oris", MU("levator_anguli_oris"), M5(), m(33) + ["kishibe2026"]),
  R("o", "Superficial layer: depressor anguli oris", MU("depressor_anguli_oris"), M5(), m(33) + ["kishibe2026"]),
  NO("o", "Modiolus", "tendon", ["sp_oris", "kishibe2026"], "the modiolus has no mesh on this page"),
  R("i", "Skin of the lips", SK("oral_region"), M5(), m(34) + ["sp_oris"], part=IQ(k)),
  R("i", "Skin of the philtrum", SK("philtrum"), M5("proximal"), m(34) + ["iwanaga2026pl"]),
 ]}
k = "depressor_anguli_oris"
S[k] = {"note": "Krag 2021: an origin 39 mm wide. Hur 2014: deep medial fibres in 45 %.",
 "rows": [
  R("o", "Oblique line of the mandible", MAND, B4("distal"), ["krag2021", "hur2014"], part=OQ(k)),
  R("o", "Platysma: continuous fibres", MU("platysma"), M5("distal"), ["sp_platysma"]),
  MOD(["krag2021", "kishibe2026", "sp_lao"], part=IQ(k), pl=M5("proximal")),
 ]}
k = "depressor_labii_inferioris"
S[k] = {"note": "Recalled: neither Mannan nor an abstract found gives its ends.",
 "rows": [
  R("o", "Oblique line of the mandible, between the symphysis and the mental foramen", MAND, B4("distal"), G4, st=REC, part=OQ(k)),
  R("i", "Skin of the lower lip", SK("oral_region"), M5("proximal"), G4, st=REC, part=IQ(k)),
  R("i", "Orbicularis oris", OOR, M5("proximal"), G4, st=REC),
 ]}
k = "mentalis"
S[k] = {"note": "Recalled: neither Mannan nor an abstract found gives its ends.",
 "rows": [
  R("o", "Incisive fossa of the mandible", MAND, B4("proximal"), G4, st=REC, part=OQ(k)),
  R("i", "Skin of the chin", SK("mental_region"), M5(), G4, st=REC, part=IQ(k)),
 ]}
# ---------------- orbit, ear
FRONT = {"z": [0.8, 1]}; BACK = {"z": [0, 0.2]}
def RING_(k, src, st="verified", note=None): return R("o", "Common tendinous ring", RING, opt(M5(), sb=BACK), src, st=st, part=OQ(k), note=note)
def SCLR(k, lab, src, sb=FRONT): return R("i", lab, SCL, opt(M5(), sb=sb), src, part=IQ(k))
k = "superior_rectus"
S[k] = {"note": "Naito 2019: its origin is independent of the other three recti; Kanehira 2022 (30 cadavers): the ring holds all four.",
 "rows": [
  RING_(k, m(19) + ["sp_sr", "kanehira2022", "naito2019"], "contested"),
  R("o", "Dural sheath of the optic nerve", MS("membrane", "optic_n"), opt(M5(), sb=BACK), ["sevel1986"], note="the sheath has no mesh: the point is on the nerve"),
  SCLR(k, "Sclera, 7.7 mm behind the limbus (6.8 mm in Kim 2024)", m(19) + ["kim2024"])]}
k = "medial_rectus"
S[k] = {"rows": [
  RING_(k, m(19) + ["sp_mr", "kanehira2022"]),
  R("o", "Dural sheath of the optic nerve", MS("membrane", "optic_n"), opt(M5(), sb=BACK), ["sevel1986"], note="the sheath has no mesh: the point is on the nerve"),
  SCLR(k, "Sclera, 6.9 mm behind the limbus (5.3 mm in Kim 2024)", m(19) + ["kim2024"])]}
k = "lateral_rectus"
S[k] = {"rows": [RING_(k, m(19) + ["sp_lr", "kanehira2022"]), SCLR(k, "Sclera, 6.9 mm behind the limbus (6.4 mm in Kim 2024)", m(19) + ["kim2024", "sp_lr"])]}
k = "inferior_rectus"
S[k] = {"rows": [
  RING_(k, m(19) + ["sp_ir", "kanehira2022"]),
  SCLR(k, "Sclera, 6 mm behind the limbus (5.7 mm in Kim 2024)", m(19) + ["kim2024", "sp_ir"]),
  R("i", "Lower tarsus, through the capsulopalpebral fascia", MS("ligament", "inferior_tarsus"), opt(M5(), sb=FRONT), G4 + ["kakizaki2004"], st=REC, note="read: the fascia ends on the tarsus (Kakizaki 2004); recalled: it comes from this muscle"),
 ]}
k = "superior_oblique"
S[k] = {"rows": [
  R("o", "Body of the sphenoid, above and medial to the optic canal", SPH, opt(B4(), sb=BACK), m(19) + ["sp_so"], part=OQ(k)),
  R("i", "Trochlea: the tendon turns in this pulley", MS("ligament", "trochlea_of_superior_oblique_muscle"), M5(), m(19) + ["sp_so"], note="a pulley, not an insertion"),
  SCLR(k, "Sclera behind the equator, upper lateral quadrant", m(19) + ["sp_so"], {"x": [0.6, 1]}),
 ]}
k = "inferior_oblique"
S[k] = {"rows": [
  R("o", "Floor of the orbit in front, lateral to the nasolacrimal groove", MAX, opt(B4(), sb={"x": [0, 0.35]}), m(19) + ["sp_io"], part=OQ(k)),
  SCLR(k, "Sclera behind the equator, lower lateral quadrant", m(19) + ["sp_io"], {"x": [0.65, 1], "z": [0, 0.5]}),
 ]}
k = "levator_palpebrae_superioris"
S[k] = {"rows": [
  R("o", "Lesser wing of the sphenoid, above the optic canal", SPH, opt(B4(), sb=BACK), m(19) + ["sp_lps", "kanehira2022"], part=OQ(k)),
  R("i", "Front and upper border of the upper tarsus", MS("ligament", "superior_tarsus"), opt(M5(), sb=FRONT), m(19) + ["marcet2013", "sp_lps"], part=IQ(k)),
  R("i", "Skin of the upper eyelid", SK("orbital_region"), opt(M5(), sb=FRONT), ["sp_lps"]),
  NO("i", "Medial and lateral canthal (palpebral) ligaments", "ligament", ["sp_lps"], "the ligaments have no mesh on this page"),
 ]}
k = "stapedius"
S[k] = {"rows": [
  R("o", "Pyramidal eminence of the temporal bone", TMP, B4(), ["wojciechowski2020"], part=OQ(k)),
  R("i", "Neck of the stapes", B("stapes"), B4(), ["wojciechowski2020"], part=IQ(k)),
 ]}
BROAD = {("epicranial_aponeurosis", "Temporoparie"), ("masseteric_fascia", "Investing la"), ("platysma", "Clavicle"), ("platysma", "Fascia over "), ("sternocleidomastoid", "Investing la"), ("superficial_investing_cervical_fascia", "Base of the "), ("superficial_investing_cervical_fascia", "Clavicle"), ("superficial_investing_cervical_fascia", "External occ"), ("superficial_investing_cervical_fascia", "Masseteric a"), ("superficial_investing_cervical_fascia", "Nuchal ligam"), ("superficial_investing_cervical_fascia", "Sternocleido"), ("superficial_investing_cervical_fascia", "Trapezius, w"), ("temporal_fascia", "Temporalis, "), ("temporal_fascia", "Upper border"), ("temporalis", "Deep surface"), ("temporalis", "Temporal fos"), ("temporoparietalis", "Epicranial a")}
for _k in list(S)[N571:]:       # broad contacts say so
    for _r in S[_k]["rows"]:
        if (_k, _r["lab"][:12]) in BROAD and not _r.get("note"): _r["note"] = NWEB
Q577_KEYS = list(S)[N571:]
json.dump({"schema": "nmsk.attachments_multi.v1", "round": "Q535 + Q540 + Q558 + Q566 + Q571 + Q577",
           "doc": "Owner 2026-12-31: every origin and insertion separately, fascial attachments included. Curated rows per structure: label, target (bone or a soft-tissue mesh), placement rule, sources, status. Read by scripts/anatomy/q535/multi_q535.py from scripts/anatomy/q451/build_sidecar_q451.py.",
           "status": {"verified": "checked against the cited source in this project (book page read, or abstract read)", "recalled-unverified": "textbook statement not checked against a page here", "contested": "sources disagree; both sides cited in the row / note"},
           "rules": {"part": "the existing parts-data placement (end_snap_bone etc.)",
                     "mesh_contact": "point = vertex of the TARGET mesh nearest the centre of the patch where this structure's own mesh comes within (closest gap + 4 mm) of it; source vertices limited to the proximal / distal 35 % by height when a zone is given, and to the medial / lateral half by x when a half is given; error = max(80th-percentile distance of the patch from the point, closest gap) + 1 mm; not placed when the closest gap exceeds the row's limit",
                     "bone_contact": "the same rule against the named bone's mesh",
                     "none": "listed, not drawn",
                     "options (Q540)": "zf = height fraction of the source zone; comp = one connected piece of the mesh (one interosseous, one lumbrical, one head); tz = the proximal or distal third of the target bone; tr = a published stretch of the bone's length, as a fraction from its distal end",
                     "options (Q558)": "sb / tb = a box of the source / target mesh as fractions of its bounding box (x from medial to lateral, y from the sole up, z from heel to toes; a metatarsal or phalanx base is z 0-0.35); tcomp = one connected piece of the target mesh; sm = the source meshes by name",
                     "options (Q571)": "sx = r or l: only the vertices of source and target on that side of the midline (one mesh for both sides: a crus on a vertebral body)"},
           "sources": SRC, "structures": S}, open(OUT, "w"), indent=1, ensure_ascii=False)
print("rows", sum(len(v["rows"]) for v in S.values()), "structures", len(S))
