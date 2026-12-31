"""Writes data/anatomy/attachments_q535.json (curated multi-attachment rows). Generator kept in the scratchpad; the JSON is the committed source."""
import json, sys
OUT = sys.argv[1]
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
json.dump({"schema": "nmsk.attachments_multi.v1", "round": "Q535",
           "doc": "Owner 2026-12-31: every origin and insertion separately, fascial attachments included. Curated rows per structure: label, target (bone or a soft-tissue mesh), placement rule, sources, status. Read by scripts/anatomy/q535/multi_q535.py from scripts/anatomy/q451/build_sidecar_q451.py.",
           "status": {"verified": "checked against the cited source in this project (book page read, or abstract read)", "recalled-unverified": "textbook statement not checked against a page here", "contested": "sources disagree; both sides cited in the row / note"},
           "rules": {"part": "the existing parts-data placement (end_snap_bone etc.)",
                     "mesh_contact": "point = vertex of the TARGET mesh nearest the centre of the patch where this structure's own mesh comes within (closest gap + 4 mm) of it; source vertices limited to the proximal / distal 35 % by height when a zone is given, and to the medial / lateral half by x when a half is given; error = max(80th-percentile distance of the patch from the point, closest gap) + 1 mm; not placed when the closest gap exceeds the row's limit",
                     "bone_contact": "the same rule against the named bone's mesh",
                     "none": "listed, not drawn"},
           "sources": SRC, "structures": S}, open(OUT, "w"), indent=1, ensure_ascii=False)
print("rows", sum(len(v["rows"]) for v in S.values()), "structures", len(S))
