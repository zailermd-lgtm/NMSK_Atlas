# Q521 — muscle screen of the innervation mode (Base · Male, Base · Female): audit

Scope: 205 muscle records per page; peripheral nerve, root levels (main root where a source marks one), plexus path.
Sources verified this round from PubMed (tool results): ISNCSCI 2019 key muscles (PMID 34108832, doi 10.46292/sci2702-1);
Levin 1996 (PMID 8780083, doi 10.1212/wnl.46.4.1022); Phillips & Park 1991 (PMID 1766452, doi 10.1002/mus.880141213);
Tsao 2003 (PMID 12508296, doi 10.1002/mus.10291); Schirmer 2011 (PMID 21476796); Bogduk 1982 lumbar dorsal rami (PMID 7076562, PMC1167925).
Textbook values (Moore, Gray's) are marked "recalled / unverified". Rule-based choices carry the "rule-based / our convention" badge on the card.

## Screen vs data (browser, real clicks; Base · Male, after the fixes unless said)
- Colouring: 430 muscle meshes on Base · Male, none without colour. Grey before: spinalis, spinalis cervicis, interspinales, transversus thoracis
  (4 records "no level in source") → all coloured now; left grey: only 6 non-muscle meshes without a record (common tendinous ring,
  digital fibrous sheaths, iliopectineal arch) — correct.
- Plexus chips vs colour (before): Upper / Middle / Lower trunk, every division and cord chip marked muscles the colour did not show
  there (e.g. Upper trunk marked ECU, ED, EI (C7–C8) through the posterior cord; Lateral cord marked APB, FDP, FPL; Medial cord marked FCR,
  pronator teres). FIX: membership follows the colouring's own walk (ancestors along the muscle's roots) — build_sidecar_q322.py.
- Tibial n. / Common fibular n. chips did not mark the hamstrings and adductor magnus' hamstring part although the colour drew them
  there (Q480 parts). FIX: part nerves join the membership.
- Geniohyoid / thyrohyoid (C1 via CN XII) were under no root chip in plexus mode. FIX: C1 root marks them; card says "C1 fibres carried by CN XII".
- Thoracic ventral rami chip did not mark internal oblique / transversus abdominis / quadratus lumborum, drawn in its colour. FIX.
- Ilioinguinal chip marked internal oblique / transversus, colour drew only iliohypogastric → both drawn in the lowest seventh (bands).
- Nerve to levator ani chip marked levator ani, colour drew "sacral direct" → drawn as nerve to levator ani + pudendal.
- Scalenes anterior / medius, longus colli: the "to scalenes and prevertebrals" chip marked them, colour drew only the brachial-root
  branch → both nerves, equal stripes (rule-based badge).
- Left by design (stated convention): a parent nerve's chip (sciatic, tibial, radial, median, ansa roots) marks every muscle of its
  branches while the colour shows the most distal named nerve; thin "variant" stripes (APB/opponens ulnar, brachialis radial,
  pectineus obturator) are drawn but are not marked by the variant nerve's chip.
- Laryngeal intrinsic muscles: the record named the LEFT recurrent laryngeal n. for both sides → both listed; the card shows the clicked side's.
- Cards (final build on 962ccf96 + Q521): real mouse clicks only where the engine's pick reads the muscle (deep ones hidden behind a
  superficial one are skipped): Base · Male 54 clicks, Base · Female 59 clicks, both sides — every one opened the clicked muscle, right
  side, and the card's name / nerve / every adopted root / ★ main root / plexus path matched the data. 0 page errors.
- Chip vs colour after the fixes (both pages, every plexus level): trunk / division / cord 0 mismatches (before: 4 / 6 / 2 chips).
  Remaining at the nerve level are parent nodes only (sciatic, tibial, common fibular, radial, median, ansa roots: hierarchy, by design)
  and Lateral plantar n. → the mesh is the 1st lumbrical only (medial plantar), so that chip should not mark it — open.
- Equal bands: several roots/nerves are drawn as equal bands in the order of the plexus / root order, legend "several roots = equal
  bands (our convention)"; unchanged.
- Main root: shown with ★ and "Main root (by source)" on the card only where a source marks it; where they differ (TA: L4 ISNCSCI/Phillips vs L5 Tsao;
  ADM: T1 ISNCSCI vs C8 Levin) both are shown with "the sources differ".
- Male page has no meshes for bulbospongiosus, ischiocavernosus, deep/superficial transverse perineal, external urethral sphincter
  (data present, no mesh) — open.

## Verifiers (final build on 962ccf96 + Q521, both pages, 1400 and 390 wide)
- q453 clicks: Q453_CLICKS_OK — base_f 390 "pectoralis_major click opens Deltoid" fixed: the verifier aimed the second muscle before
  the first click; on a phone the card opens and the picture moves, so the stale point hit the deltoid. It now aims again (verifier fix).
- q480 levels: Q480_INNERV_OK.
- q450: 5 FAIL, none from Q521: skin card "Umbilicus" has no Key point row (4×, Q516/Q520 skin data — other agent); base_f bladder
  record lists zan_urinary_bladder, which is not a mesh of the female page (1/2 marked). Bladder record and skin code untouched here.

## Table (Base · Male record; Base · Female uses the same records — mesh counts differ only where shown)
| muscle | group | nerve (trunk) | roots (adopted) | main root (source) | plexus exit | source | verdict / fix |
|---|---|---|---|---|---|---|---|
| External oblique | abdomen | Subcostal n. abdominal wall muscular branch + T10 abdominal wall muscu (intercostal) | T7–T12 |  | outside:thoracic | Textbook registry (this repository's nerve / muscle records) | OK |
| Internal oblique | abdomen | Subcostal n. abdominal wall muscular branch + T10 abdominal wall muscu (intercostal, ilio) | T7–L1 |  | ilioinguinal_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Psoas major | abdomen | Ventral ramus L1 + Ventral ramus L2 + Ventral ramus L3 (lumbar) | L1–L3 | L2 (Rupp et al. 2019) | lumbar_root_L1 | Textbook registry (this repository's nerve / muscle records) | KEPT L1–L3; Mahan 2017 (PMID 28321940): twigs L1–L4, L2–L3 most robust (Q517 note). ISNCSCI L2 key = main. |
| Psoas minor | abdomen | Ventral ramus L1 (lumbar) | L1 |  | lumbar_root_L1 | Textbook, recalled / unverified (page not re-checked) · recalled / unverified | OK |
| Pyramidalis | abdomen | Subcostal nerve (T12) (intercostal) | T12 |  | outside:thoracic | Textbook registry (this repository's nerve / muscle records) | OK |
| Quadratus lumborum | abdomen | Subcostal n. abdominal wall muscular branch + Ventral ramus T12 + Vent (intercostal, lumbar) | T12–L3 |  | lumbar_root_L1 | Textbook registry (this repository's nerve / muscle records) | OK |
| Rectus abdominis | abdomen | T7 branch to rectus abdominis + T8 branch to rectus abdominis + T9 bra (intercostal) | T7–T12 |  | outside:thoracic | Textbook registry (this repository's nerve / muscle records) | OK |
| Transversus abdominis | abdomen | Subcostal n. abdominal wall muscular branch + T10 abdominal wall muscu (intercostal, ilio) | T7–L1 |  | ilioinguinal_n | Textbook registry (this repository's nerve / muscle records) | FIXED: L1 was in the roots but no L1 nerve; + iliohypogastric/ilioinguinal, two parts as internal oblique (Q480 'low' split). |
| Urinary bladder (detrusor, smooth muscle [M 1 / F 2 meshes] | bladder | Inferior hypogastric (pelvic) plexus + Inferior hypogastric (pelvic) p (autonomic) | autonomic |  | outside:autonomic | Textbook, recalled / unverified (page not re-checked) · recalled / unverified | OK |
| Diaphragm | diaphragm | Phrenic nerve (phrenic) | C3–C5 |  | phrenic_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Buccinator | face | Buccal branch (facial) | CN VII |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Corrugator supercilii | face | Temporal branch (facial) | CN VII |  | outside:cranial | Textbook, recalled / unverified (page not re-checked) · recalled / unverified | OK |
| Depressor anguli oris | face | Marginal mandibular branch (facial) | CN VII |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Depressor labii inferioris | face | Marginal mandibular branch (facial) | CN VII |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Depressor septi nasi | face | Buccal branch (facial) | CN VII |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Frontalis (occipitofrontalis, frontal be | face | Temporal branch (facial) | CN VII |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Genioglossus | face | Hypoglossal nerve (hypoglossal) | CN XII |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Hyoglossus | face | Hypoglossal nerve (hypoglossal) | CN XII |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Inferior oblique | face | Inferior division (eye) | CN III |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Inferior rectus | face | Inferior division (eye) | CN III |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Lateral pterygoid | face | Lateral pterygoid branch (trigeminal) | CN V3 |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Lateral rectus | face | Abducens nerve (eye) | CN VI |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Levator anguli oris | face | Buccal branch (facial) | CN VII |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Levator labii superioris | face | Zygomatic branch (facial) | CN VII |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | KEPT facial n. (branch varies by text). |
| Levator labii superioris alaeque nasi (l | face | Zygomatic branch + Buccal branch (facial) | CN VII |  | outside:cranial | Textbook, recalled / unverified (page not re-checked) · recalled / unverified | OK |
| Levator palpebrae superioris | face | Superior division (eye) | CN III |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Masseter | face | Masseteric branch (trigeminal) | CN V3 |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Medial pterygoid | face | Medial pterygoid branch (trigeminal) | CN V3 |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Medial rectus | face | Inferior division (eye) | CN III |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Mentalis | face | Marginal mandibular branch (facial) | CN VII |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Nasalis | face | Zygomatic branch (facial) | CN VII |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | KEPT facial n.; branch (zygomatic vs buccal) varies by text — colour unaffected. |
| Occipitalis (occipitofrontalis, occipita | face | Posterior auricular branch (facial) | CN VII |  | outside:cranial | Textbook, recalled / unverified (page not re-checked) · recalled / unverified | OK |
| Orbicularis oculi | face | Zygomatic branch (facial) | CN VII |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Orbicularis oris | face | Buccal branch (facial) | CN VII |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Procerus | face | Temporal branch (facial) | CN VII |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Risorius | face | Buccal branch (facial) | CN VII |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Stapedius | face | Facial nerve, extracranial trunk (facial) | CN VII |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Superior oblique | face | Trochlear nerve (eye) | CN IV |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Superior rectus | face | Superior division (eye) | CN III |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Superior / inferior tarsal muscle (smoot | face | Superior cervical ganglion + Superior cervical ganglion (autonomic) | autonomic |  | outside:autonomic | Textbook, recalled / unverified (page not re-checked) · recalled / unverified | OK |
| Temporalis | face | Deep temporal branches (trigeminal) | CN V3 |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Temporoparietalis | face | Temporal branch (facial) | CN VII |  | outside:cranial | Textbook, recalled / unverified (page not re-checked) · recalled / unverified | OK |
| Zygomaticus major | face | Zygomatic branch (facial) | CN VII |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Zygomaticus minor | face | Zygomatic branch (facial) | CN VII |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| External intercostal muscles | intercostal | T1 intercostal muscular branch + T2 intercostal muscular branch + T3 i (intercostal) | T1–T11 |  | outside:thoracic | Textbook registry (this repository's nerve / muscle records) | OK |
| Innermost intercostal muscles | intercostal | T1 intercostal muscular branch + T2 intercostal muscular branch + T3 i (intercostal) | T1–T11 |  | outside:thoracic | Textbook registry (this repository's nerve / muscle records) | OK |
| Internal intercostal muscles | intercostal | T1 intercostal muscular branch + T2 intercostal muscular branch + T3 i (intercostal) | T1–T11 |  | outside:thoracic | Textbook registry (this repository's nerve / muscle records) | OK |
| Transversus thoracis | intercostal | T2 intercostal muscular branch + T3 intercostal muscular branch + T4 i (intercostal) | T2–T6 |  | outside:thoracic | Textbook, recalled / unverified (page not re-checked) · recalled / unverified | FIXED grey (no level: 'adjacent intercostal nerves') → intercostal nn. T2–T6 (Moore, recalled), segmental bands. |
| Bulbospongiosus [M 0 / F 1 meshes] | internal_pelvis | Pudendal nerve (pudendal) | S2–S4 |  | pudendal_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Coccygeus (ischiococcygeus) | internal_pelvis | Ventral ramus S3 + Ventral ramus S4 + Nerve to levator ani and coccyge (sacral_direct) | S4–S5 |  | nerve_to_levator_ani | Textbook registry (this repository's nerve / muscle records) | KEPT S4–S5 (nerve list S3–S4 roots). |
| Deep transverse perineal [M 0 / F 1 meshes] | internal_pelvis | Pudendal nerve (pudendal) | S2–S4 |  | pudendal_n | Textbook registry (this repository's nerve / muscle records) | OK |
| External anal sphincter [M 1 / F 2 meshes] | internal_pelvis | Pudendal nerve (pudendal) | S2–S4 |  | pudendal_n | Textbook registry (this repository's nerve / muscle records) | OK |
| External urethral sphincter (with compre [M 0 / F 4 meshes] | internal_pelvis | Pudendal nerve (pudendal) | S2–S4 |  | pudendal_n | Textbook, recalled / unverified (page not re-checked) · recalled / unverified | OK |
| Ischiocavernosus [M 0 / F 2 meshes] | internal_pelvis | Pudendal nerve (pudendal) | S2–S4 |  | pudendal_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Levator ani (iliococcygeus, pubococcygeu | internal_pelvis | Ventral ramus S3 + Ventral ramus S4 + Pudendal nerve + Nerve to levato (sacral_direct, pudendal) | S2–S4 |  | nerve_to_levator_ani | Textbook registry (this repository's nerve / muscle records) | OK |
| Superficial transverse perineal [M 0 / F 1 meshes] | internal_pelvis | Pudendal nerve (pudendal) | S2–S4 |  | pudendal_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Adductor brevis | lower_limb | Obturator n., anterior division (obturator) | L2–L4 |  | obturator_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Adductor longus | lower_limb | Obturator n., anterior division (obturator) | L2–L4 | L3 (Phillips et al. 1991) | obturator_n | Textbook registry (this repository's nerve / muscle records) | main root L3 added (Phillips 1991). |
| Adductor magnus | lower_limb | Obturator nerve + Obturator n. branch to adductor magnus (adductor par (obturator, sciatic) | L2–L4 |  | sciatic_n | Textbook registry (this repository's nerve / muscle records) | FIXED plexus: hamstring part now under the Tibial n. chip. Parts obturator (L2–L4) / tibial (L4). |
| Adductor minimus (upper part of adductor | lower_limb | Obturator n., posterior division (obturator) | L2–L4 |  | obturator_n | Textbook, recalled / unverified (page not re-checked) · recalled / unverified | OK |
| Biceps femoris | lower_limb | Sciatic nerve + Sciatic n. (tibial division) branch to biceps femoris, (sciatic) | L5–S2 | S1 (Tsao et al. 2003) | sciatic_n | Textbook registry (this repository's nerve / muscle records) | FIXED plexus: long head tibial / short head common fibular chips now mark it. Main root S1 (Tsao 2003, EMG: S1 only). |
| Extensor digitorum brevis | lower_limb | Deep fibular (peroneal) nerve (fibular) | L5–S1 |  | deep_fibular_n | Textbook, recalled / unverified (page not re-checked) · recalled / unverified | FIXED S1–S2 → L5–S1: S2 is outside its own nerve (deep fibular, L4–S1); Moore L5–S1 (recalled). |
| Extensor digitorum longus | lower_limb | Deep fibular (peroneal) nerve (fibular) | L5–S1 |  | deep_fibular_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Extensor hallucis brevis | lower_limb | Deep fibular (peroneal) nerve (fibular) | L5–S1 |  | deep_fibular_n | Textbook, recalled / unverified (page not re-checked) · recalled / unverified | FIXED as EDB. |
| Extensor hallucis longus | lower_limb | Deep fibular (peroneal) nerve (fibular) | L5–S1 | L5 (Rupp et al. 2019) | deep_fibular_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Fibularis (peroneus) brevis | lower_limb | Superficial fibular (peroneal) nerve (fibular) | L5–S1 |  | superficial_fibular_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Fibularis (peroneus) longus | lower_limb | Superficial fibular (peroneal) nerve (fibular) | L5–S1 | L5 (Phillips et al. 1991) | superficial_fibular_n | Textbook registry (this repository's nerve / muscle records) | main root L5 added (Phillips 1991). |
| Fibularis tertius | lower_limb | Deep fibular (peroneal) nerve (fibular) | L5–S1 |  | deep_fibular_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Flexor digitorum longus | lower_limb | Tibial nerve (tibial) | L5–S1 |  | tibial_n | Textbook registry (this repository's nerve / muscle records) | KEPT L5–S1; Moore S2–S3 (recalled) disagrees; EMG practice uses L5–S1. |
| Flexor hallucis longus | lower_limb | Tibial nerve (tibial) | L5–S2 |  | tibial_n | Textbook registry (this repository's nerve / muscle records) | KEPT L5–S2; Moore S2–S3 (recalled) disagrees. |
| Gastrocnemius | lower_limb | Tibial nerve (tibial) | S1–S2 | S1 (Rupp et al. 2019); S1 (Tsao et al. 2003); S1 (Phillips et al. 1991) | tibial_n | Textbook registry (this repository's nerve / muscle records) | main root S1 (ISNCSCI, Tsao, Phillips). |
| Gracilis | lower_limb | Obturator n., anterior division (obturator) | L2–L3 |  | obturator_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Iliacus | lower_limb | Femoral n. branch to iliacus (femoral) | L2–L4 | L2 (Rupp et al. 2019) | femoral_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Pectineus | lower_limb | Femoral n. branch to pectineus (femoral) | L2–L3 |  | femoral_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Plantaris | lower_limb | Tibial nerve (tibial) | S1–S2 |  | tibial_n | Textbook, recalled / unverified (page not re-checked) · recalled / unverified | FIXED roots L4–S1 → S1–S2 (Moore / Gray's, recalled; registry branch S1–S2). Clinical L4–L5 noted. |
| Popliteus | lower_limb | Tibial nerve (tibial) | L4–S1 |  | tibial_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Rectus femoris | lower_limb | Femoral nerve (femoral) | L2–L4 | L3 (Rupp et al. 2019) | femoral_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Sartorius | lower_limb | Femoral nerve (femoral) | L2–L3 |  | femoral_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Semimembranosus | lower_limb | Sciatic nerve (sciatic) | L5–S2 |  | sciatic_n | Textbook registry (this repository's nerve / muscle records) | FIXED as semitendinosus. |
| Semitendinosus | lower_limb | Sciatic nerve (sciatic) | L5–S2 |  | sciatic_n | Textbook registry (this repository's nerve / muscle records) | FIXED plexus: coloured tibial (Q480) but the Tibial n. chip did not mark it (chain stopped at sciatic) → part nerves join node membership. |
| Soleus | lower_limb | Tibial nerve (tibial) | S1–S2 | S1 (Rupp et al. 2019) | tibial_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Tibialis anterior | lower_limb | Deep fibular (peroneal) nerve (fibular) | L4–L5 | L4 (Rupp et al. 2019); L5 (Tsao et al. 2003); L4 (Phillips et al. 1991) | deep_fibular_n | Textbook registry (this repository's nerve / muscle records) | main root: L4 (ISNCSCI, Phillips 1991) vs L5 (Tsao 2003) — both shown, card says sources differ. |
| Tibialis posterior | lower_limb | Tibial nerve (tibial) | L4–L5 |  | tibial_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Vastus intermedius | lower_limb | Femoral nerve (femoral) | L2–L4 | L3 (Rupp et al. 2019) | femoral_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Vastus lateralis | lower_limb | Femoral nerve (femoral) | L2–L4 | L3 (Rupp et al. 2019); L3 (Phillips et al. 1991) | femoral_n | Textbook registry (this repository's nerve / muscle records) | main root L3 added (Phillips 1991, ISNCSCI L3). |
| Vastus medialis | lower_limb | Femoral nerve (femoral) | L2–L4 | L3 (Rupp et al. 2019); L3 (Phillips et al. 1991) | femoral_n | Textbook registry (this repository's nerve / muscle records) | main root L3 added (Phillips 1991, ISNCSCI L3). |
| Cricothyroid | neck | Superior laryngeal nerve (vagus) | CN X |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Digastric | neck | Digastric branch + Mylohyoid nerve (facial, trigeminal) | CN VII, CN V3 |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Geniohyoid | neck | Hypoglossal nerve (hypoglossal) | C1 |  | cervical_plexus_root_C1 | Textbook registry (this repository's nerve / muscle records) | FIXED plexus: C1 via CN XII was 'outside: cranial' and not under the C1 root chip → exit C1 root; nerve colour stays CN XII; card says so. |
| Iliocostalis cervicis (colli) | neck | Dorsal rami of the spinal nerves (dorsal_rami) | C4–T6 |  | outside:dorsal | Textbook, recalled / unverified (page not re-checked) · recalled / unverified · rule-based | FIXED C4–L1 → C4–T6 (attachment span), rule-based badge. |
| Inferior pharyngeal constrictor | neck | Pharyngeal plexus branch to constrictors (vagus) | CN X |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Lateral crico-arytenoid | neck | Recurrent laryngeal nerve, left + Recurrent laryngeal nerve, right (vagus) | CN X |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | FIXED side: left recurrent laryngeal n. on both sides → both listed, card shows the clicked side's. |
| Longissimus capitis / cervicis | neck | Dorsal rami of the spinal nerves (dorsal_rami) | C2–T5 |  | outside:dorsal | Textbook, recalled / unverified (page not re-checked) · recalled / unverified · rule-based | FIXED C1–L5 (whole muscle) → C2–T5: note promised the upper levels, data took all; rule-based (attachment span), badged. |
| Longus capitis | neck | Cervical plexus muscular branches (scalenes, longus colli) (cervical) | C1–C3 |  | cervical_plexus_to_scalenes_and_prevertebrals | Textbook registry (this repository's nerve / muscle records) | OK |
| Longus colli | neck | Cervical plexus muscular branches (scalenes, longus colli) + Muscular  (cervical) | C2–C6 |  | brachial_roots_to_scalenes_and_longus_colli | Textbook registry (this repository's nerve / muscle records) | OK |
| Middle pharyngeal constrictor | neck | Pharyngeal plexus branch to constrictors (vagus) | CN X |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Mylohyoid | neck | Mylohyoid nerve (trigeminal) | CN V3 |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Oblique arytenoid (ary-epiglottic part) | neck | Recurrent laryngeal nerve, left + Recurrent laryngeal nerve, right (vagus) | CN X |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | FIXED side. |
| Obliquus capitis inferior | neck | Suboccipital nerve (C1 dorsal ramus) (dorsal_rami) | C1 |  | outside:dorsal | Textbook registry (this repository's nerve / muscle records) | OK |
| Obliquus capitis superior | neck | Suboccipital nerve (C1 dorsal ramus) (dorsal_rami) | C1 |  | outside:dorsal | Textbook registry (this repository's nerve / muscle records) | OK |
| Omohyoid | neck | Ansa cervicalis (loop) (cervical) | C1–C3 |  | ansa_cervicalis_loop | Textbook registry (this repository's nerve / muscle records) | OK |
| Palatopharyngeus | neck | Pharyngeal plexus branch to constrictors (vagus) | CN X |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Platysma | neck | Cervical branch (facial) | CN VII |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Posterior crico-arytenoid | neck | Recurrent laryngeal nerve, left + Recurrent laryngeal nerve, right (vagus) | CN X |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | FIXED side (as lateral crico-arytenoid). |
| Rectus capitis anterior | neck | Cervical plexus muscular branches (scalenes, longus colli) (cervical) | C1–C2 |  | cervical_plexus_to_scalenes_and_prevertebrals | Textbook registry (this repository's nerve / muscle records) | OK |
| Rectus capitis lateralis | neck | Cervical plexus muscular branches (scalenes, longus colli) (cervical) | C1–C2 |  | cervical_plexus_to_scalenes_and_prevertebrals | Textbook registry (this repository's nerve / muscle records) | OK |
| Rectus capitis posterior major | neck | Suboccipital nerve (C1 dorsal ramus) (dorsal_rami) | C1 |  | outside:dorsal | Textbook registry (this repository's nerve / muscle records) | OK |
| Rectus capitis posterior minor | neck | Suboccipital nerve (C1 dorsal ramus) (dorsal_rami) | C1 |  | outside:dorsal | Textbook registry (this repository's nerve / muscle records) | OK |
| Anterior scalene | neck | Cervical plexus muscular branches (scalenes, longus colli) + Muscular  (cervical) | C4–C6 |  | brachial_roots_to_scalenes_and_longus_colli | Textbook registry (this repository's nerve / muscle records) | OK |
| Middle scalene | neck | Cervical plexus muscular branches (scalenes, longus colli) + Muscular  (cervical) | C3–C8 |  | brachial_roots_to_scalenes_and_longus_colli | Textbook registry (this repository's nerve / muscle records) | OK |
| Posterior scalene | neck | Muscular branches from the roots (scalenes, longus colli; C5-C8) (cervical) | C6–C8 |  | brachial_roots_to_scalenes_and_longus_colli | Textbook registry (this repository's nerve / muscle records) | OK |
| Semispinalis cervicis (colli) | neck | Medial branches of the dorsal rami (dorsal_rami) | C1–C8 |  | outside:dorsal | Textbook registry (this repository's nerve / muscle records) | KEPT C1–C8 (C1 doubtful; minor). |
| Spinalis cervicis (colli) | neck | Dorsal rami of the spinal nerves (dorsal_rami) | C2–T2 |  | outside:dorsal | Textbook, recalled / unverified (page not re-checked) · recalled / unverified · rule-based | FIXED grey (no level) → C2–T2 (attachment span), rule-based badge. |
| Splenius capitis | neck | Lateral branches of the dorsal rami (dorsal_rami) | C3–C4 |  | outside:dorsal | Textbook registry (this repository's nerve / muscle records) | OK |
| Splenius cervicis (colli) | neck | Lateral branches of the dorsal rami (dorsal_rami) | C5–C7 |  | outside:dorsal | Textbook registry (this repository's nerve / muscle records) | OK |
| Sternocleidomastoid | neck | Accessory n. branch to sternocleidomastoid + Cervical plexus root, ven (accessory, cervical) | CN XI |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Sternohyoid | neck | Ansa cervicalis (loop) (cervical) | C1–C3 |  | ansa_cervicalis_loop | Textbook registry (this repository's nerve / muscle records) | OK |
| Sternothyroid | neck | Ansa cervicalis (loop) (cervical) | C1–C3 |  | ansa_cervicalis_loop | Textbook registry (this repository's nerve / muscle records) | OK |
| Stylohyoid | neck | Facial nerve, extracranial trunk (facial) | CN VII |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Stylopharyngeus | neck | Glossopharyngeal nerve (glossopharyngeal) | CN IX |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Superior pharyngeal constrictor | neck | Vagus n., pharyngeal plexus contribution (vagus) | CN X |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Thyro-arytenoid (external and thyro-epig | neck | Recurrent laryngeal nerve, left + Recurrent laryngeal nerve, right (vagus) | CN X |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | FIXED side. |
| Thyrohyoid | neck | Hypoglossal nerve (hypoglossal) | C1 |  | cervical_plexus_root_C1 | Textbook registry (this repository's nerve / muscle records) | FIXED as geniohyoid. |
| Transverse arytenoid | neck | Recurrent laryngeal nerve, left + Recurrent laryngeal nerve, right (vagus) | CN X |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | FIXED: unpaired, both recurrent laryngeal nn. (record had the right only). |
| Inferior gemellus | posterior_pelvis | Nerve to quadratus femoris (and inferior gemellus) (to_qf) | L4–S1 |  | nerve_to_quadratus_femoris | Textbook registry (this repository's nerve / muscle records) | OK |
| Superior gemellus | posterior_pelvis | Nerve to obturator internus (and superior gemellus) (to_oi) | L5–S2 |  | nerve_to_obturator_internus | Textbook registry (this repository's nerve / muscle records) | OK |
| Gluteus maximus | posterior_pelvis | Inferior gluteal nerve (inf_gluteal) | L5–S2 | S1 (Phillips et al. 1991) | inferior_gluteal_n | Textbook registry (this repository's nerve / muscle records) | main root S1 added (Phillips 1991). |
| Gluteus medius | posterior_pelvis | Superior gluteal nerve (sup_gluteal) | L4–S1 |  | superior_gluteal_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Gluteus minimus | posterior_pelvis | Superior gluteal nerve (sup_gluteal) | L4–S1 |  | superior_gluteal_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Obturator externus | posterior_pelvis | Obturator n., posterior division (obturator) | L3–L4 |  | obturator_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Obturator internus | posterior_pelvis | Nerve to obturator internus (and superior gemellus) (to_oi) | L5–S2 |  | nerve_to_obturator_internus | Textbook registry (this repository's nerve / muscle records) | OK |
| Piriformis | posterior_pelvis | Nerve to piriformis (piriformis) | S1–S2 |  | nerve_to_piriformis | Textbook registry (this repository's nerve / muscle records) | OK |
| Quadratus femoris | posterior_pelvis | Nerve to quadratus femoris (and inferior gemellus) (to_qf) | L4–S1 |  | nerve_to_quadratus_femoris | Textbook registry (this repository's nerve / muscle records) | OK |
| Tensor fasciae latae | posterior_pelvis | Superior gluteal nerve (sup_gluteal) | L4–S1 |  | superior_gluteal_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Coracobrachialis | shoulder | Musculocutaneous nerve (musculocutaneous) | C5–C7 |  | musculocutaneous_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Deltoid | shoulder | Axillary nerve (axillary) | C5–C6 | C5 (Levin et al. 1996) | axillary_n | Textbook registry (this repository's nerve / muscle records) | main root C5 added (Levin 1996). |
| Infraspinatus | shoulder | Suprascapular nerve (suprascapular) | C5–C6 | C5 (Levin et al. 1996) | suprascapular_n | Textbook registry (this repository's nerve / muscle records) | main root C5 added (Levin 1996). |
| Latissimus dorsi | shoulder | Thoracodorsal nerve (thoracodorsal) | C6–C8 |  | thoracodorsal_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Pectoralis major | shoulder | Lateral pectoral nerve + Medial pectoral nerve (pectoral) | C5–T1 |  | medial_pectoral_n | Textbook registry (this repository's nerve / muscle records) | FIXED part roots: sternocostal C7–C8 → C7–T1 (Moore, recalled); abdominal T1 → C8–T1 (its nerve, medial pectoral C8–T1). Parts = separate meshes. |
| Pectoralis minor | shoulder | Medial pectoral nerve + Lateral pectoral nerve (pectoral) | C8–T1 |  | medial_pectoral_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Serratus anterior | shoulder | Long thoracic nerve (long_thoracic) | C5–C7 |  | long_thoracic_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Subclavius | shoulder | Nerve to subclavius (subclavius) | C5–C6 |  | nerve_to_subclavius | Textbook registry (this repository's nerve / muscle records) | OK |
| Subscapularis | shoulder | Upper subscapular nerve + Lower subscapular nerve (subscapular) | C5–C6 |  | lower_subscapular_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Supraspinatus | shoulder | Suprascapular nerve (suprascapular) | C5–C6 | C5 (Levin et al. 1996) | suprascapular_n | Textbook registry (this repository's nerve / muscle records) | main root C5 added (Levin 1996). |
| Teres major | shoulder | Lower subscapular nerve (subscapular) | C5–C7 |  | lower_subscapular_n | Textbook registry (this repository's nerve / muscle records) | KEPT C5–C7; registry lower subscapular C5–C6. |
| Teres minor | shoulder | Axillary nerve (axillary) | C5–C6 |  | axillary_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Abductor digiti minimi (foot) | sole | Lateral plantar nerve (tibial) | S1–S3 |  | lateral_plantar_n | Textbook registry (this repository's nerve / muscle records) | KEPT S1–S3; Moore S2–S3 (recalled); clinical main S1–S2. |
| Abductor hallucis | sole | Medial plantar nerve (tibial) | S1–S3 |  | medial_plantar_n | Textbook registry (this repository's nerve / muscle records) | KEPT S1–S3; Moore S2–S3 (recalled); clinical main S1–S2. |
| Adductor hallucis | sole | Lateral plantar n., deep branch (tibial) | S1–S3 |  | lateral_plantar_n | Textbook registry (this repository's nerve / muscle records) | KEPT S1–S3; Moore S2–S3 (recalled); clinical main S1–S2. |
| Dorsal interossei (foot) | sole | Lateral plantar n., deep branch + Lateral plantar n., superficial bran (tibial) | S1–S3 |  | lateral_plantar_n | Textbook registry (this repository's nerve / muscle records) | KEPT S1–S3; Moore S2–S3 (recalled); clinical main S1–S2. |
| Flexor digiti minimi brevis (foot) | sole | Lateral plantar nerve (tibial) | S1–S3 |  | lateral_plantar_n | Textbook registry (this repository's nerve / muscle records) | KEPT S1–S3; Moore S2–S3 (recalled); clinical main S1–S2. |
| Flexor digitorum brevis | sole | Medial plantar nerve (tibial) | S1–S3 |  | medial_plantar_n | Textbook registry (this repository's nerve / muscle records) | KEPT S1–S3; Moore S2–S3 (recalled); clinical main S1–S2. |
| Flexor hallucis brevis | sole | Medial plantar nerve (tibial) | S1–S3 |  | medial_plantar_n | Textbook registry (this repository's nerve / muscle records) | KEPT S1–S3; Moore S2–S3 (recalled); clinical main S1–S2. |
| Lumbricals (foot) | sole | Medial plantar n. muscular branches + Lateral plantar n., deep branch (tibial) | S1–S3 |  | lateral_plantar_n | Textbook registry (this repository's nerve / muscle records) | KEPT S1–S3; Moore S2–S3 (recalled); clinical main S1–S2. |
| Opponens digiti minimi (foot) | sole | Lateral plantar nerve (tibial) | S1–S3 |  | lateral_plantar_n | Textbook, recalled / unverified (page not re-checked) · recalled / unverified | KEPT S1–S3; Moore S2–S3 (recalled); clinical main S1–S2. |
| Plantar interossei | sole | Lateral plantar n., deep branch + Lateral plantar n., superficial bran (tibial) | S1–S3 |  | lateral_plantar_n | Textbook registry (this repository's nerve / muscle records) | KEPT S1–S3; Moore S2–S3 (recalled); clinical main S1–S2. |
| Quadratus plantae | sole | Lateral plantar nerve (tibial) | S1–S3 |  | lateral_plantar_n | Textbook registry (this repository's nerve / muscle records) | KEPT S1–S3; Moore S2–S3 (recalled); clinical main S1–S2. |
| Iliocostalis (erector spinae) | upper_back | Dorsal rami of the spinal nerves (dorsal_rami) | T1–L4 |  | outside:dorsal | Bogduk et al. 1982, Textbook, recalled / unverified (page not re-checked) · recalled / unverified | FIXED C4–L1 → T1–L4: mesh is thoracis+lumborum; lumbar part L1–L4 lateral branches (Bogduk 1982, PMID 7076562). |
| Interspinales | upper_back | Medial branches of the dorsal rami (dorsal_rami) | C2–L5 |  | outside:dorsal | Textbook, recalled / unverified (page not re-checked) · recalled / unverified | FIXED grey → C2–T1 + T11–L5 (cervical / lumbar pairs; recalled), no fill across mid-thorax. |
| Lateral intertransversarii lumborum (dor | upper_back | Ventral ramus L1 + Ventral ramus L2 + Ventral ramus L3 + Ventral ramus (lumbar) | L1–L4 |  | lumbar_root_L1 | Textbook, recalled / unverified (page not re-checked) · recalled / unverified | FIXED nerve dorsal rami C1–C8 (a word-parse of 'cervical' in the repo text) → lumbar ventral rami L1–L4 (lateral set; recalled). |
| Levator scapulae | upper_back | Dorsal scapular nerve + Cervical plexus root, ventral ramus C3 + Cervi (dorsal_scapular, cervical) | C3–C5 |  | dorsal_scapular_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Levatores costarum | upper_back | Lateral branches of the dorsal rami (dorsal_rami) | C8–T11 |  | outside:dorsal | Textbook registry (this repository's nerve / muscle records) | OK |
| Longissimus (erector spinae) | upper_back | Dorsal rami of the spinal nerves (dorsal_rami) | T1–L5 |  | outside:dorsal | Bogduk et al. 1982, Textbook, recalled / unverified (page not re-checked) · recalled / unverified | FIXED C1–L5 → T1–L5 (capitis/cervicis are their own mesh); lumbar L1–L5 intermediate branches (Bogduk 1982). |
| Multifidus | upper_back | Dorsal rami of the spinal nerves (dorsal_rami) | C2–S1 |  | outside:dorsal | Textbook registry (this repository's nerve / muscle records) | KEPT C2–S1 (medial branches; Bogduk 1982 lumbar). |
| Rhomboid major | upper_back | Dorsal scapular nerve (dorsal_scapular) | C4–C5 |  | dorsal_scapular_n | Textbook registry (this repository's nerve / muscle records) | KEPT C4–C5; registry dorsal scapular C5 only. |
| Rhomboid minor | upper_back | Dorsal scapular nerve (dorsal_scapular) | C4–C5 |  | dorsal_scapular_n | Textbook registry (this repository's nerve / muscle records) | KEPT C4–C5; registry dorsal scapular C5 only. |
| Rotatores | upper_back | Medial branches of the dorsal rami (dorsal_rami) | T1–T12 |  | outside:dorsal | Textbook registry (this repository's nerve / muscle records) | OK |
| Semispinalis thoracis | upper_back | Medial branches of the dorsal rami (dorsal_rami) | T1–T12 |  | outside:dorsal | Textbook registry (this repository's nerve / muscle records) | OK |
| Serratus posterior inferior | upper_back | T9 intercostal muscular branch + T10 intercostal muscular branch + T11 (intercostal) | T9–T12 |  | outside:thoracic | Textbook registry (this repository's nerve / muscle records) | OK |
| Serratus posterior superior | upper_back | T2 intercostal muscular branch + T3 intercostal muscular branch + T4 i (intercostal) | T2–T5 |  | outside:thoracic | Textbook registry (this repository's nerve / muscle records) | OK |
| Spinalis (erector spinae) | upper_back | Dorsal rami of the spinal nerves (dorsal_rami) | T1–T12 |  | outside:dorsal | Textbook, recalled / unverified (page not re-checked) · recalled / unverified · rule-based | FIXED grey (no level) → T1–T12 thoracic dorsal rami (recalled), rule-based badge. |
| Trapezius | upper_back | Accessory n. branch to trapezius + Cervical plexus root, ventral ramus (accessory, cervical) | CN XI |  | outside:cranial | Textbook registry (this repository's nerve / muscle records) | OK |
| Abductor digiti minimi (hand) | upper_limb | Deep branch of ulnar nerve (ulnar) | C8–T1 | T1 (ISNCSCI 2019 key muscles); C8 (Levin et al. 1996) | ulnar_n | Textbook registry (this repository's nerve / muscle records) | main root T1 (ISNCSCI key muscle) + C8 (Levin 1996) added — sources differ, both shown. |
| Abductor pollicis brevis | upper_limb | Recurrent (thenar) branch of median nerve (median) | C8–T1 | C8 (Levin et al. 1996) | median_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Abductor pollicis longus | upper_limb | Posterior interosseous nerve (deep branch of radial n.) (radial) | C7–C8 |  | posterior_interosseous_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Adductor pollicis | upper_limb | Deep branch of ulnar nerve (ulnar) | C8–T1 |  | ulnar_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Anconeus | upper_limb | Radial nerve (radial) | C7–C8 | C7 (Levin et al. 1996) | radial_n | Textbook registry (this repository's nerve / muscle records) | main root C7 added (Levin 1996). |
| Biceps brachii | upper_limb | Musculocutaneous nerve (musculocutaneous) | C5–C6 | C5 (Rupp et al. 2019); C5 (Levin et al. 1996) | musculocutaneous_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Brachialis | upper_limb | Musculocutaneous nerve (musculocutaneous) | C5–C6 | C5 (Rupp et al. 2019) | musculocutaneous_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Brachioradialis | upper_limb | Radial nerve (radial) | C5–C6 | C5 (Levin et al. 1996) | radial_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Dorsal interossei (hand) | upper_limb | Deep branch of ulnar nerve (ulnar) | C8–T1 | C8 (Levin et al. 1996) | ulnar_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Extensor carpi radialis brevis | upper_limb | Posterior interosseous nerve (deep branch of radial n.) (radial) | C7–C8 | C6 (Rupp et al. 2019) | posterior_interosseous_n | Textbook registry (this repository's nerve / muscle records) | KEPT C7–C8; ISNCSCI C6 key (wrist extensors) outside it — conflict listed on the card. |
| Extensor carpi radialis longus | upper_limb | Radial nerve (radial) | C6–C7 | C6 (Rupp et al. 2019) | radial_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Extensor carpi ulnaris | upper_limb | Posterior interosseous nerve (deep branch of radial n.) (radial) | C7–C8 |  | posterior_interosseous_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Extensor digiti minimi | upper_limb | Posterior interosseous nerve (deep branch of radial n.) (radial) | C7–C8 |  | posterior_interosseous_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Extensor digitorum | upper_limb | Posterior interosseous nerve (deep branch of radial n.) (radial) | C7–C8 |  | posterior_interosseous_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Extensor indicis | upper_limb | Posterior interosseous nerve (deep branch of radial n.) (radial) | C7–C8 | C8 (Levin et al. 1996) | posterior_interosseous_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Extensor pollicis brevis | upper_limb | Posterior interosseous nerve (deep branch of radial n.) (radial) | C7–C8 |  | posterior_interosseous_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Extensor pollicis longus | upper_limb | Posterior interosseous nerve (deep branch of radial n.) (radial) | C7–C8 |  | posterior_interosseous_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Flexor carpi radialis | upper_limb | Median nerve (lateral root + medial root union) (median) | C6–C7 | C7 (Levin et al. 1996) | median_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Flexor carpi ulnaris | upper_limb | Ulnar nerve (ulnar) | C7–T1 |  | ulnar_n | Textbook registry (this repository's nerve / muscle records) | KEPT C7–T1; registry ulnar n. C8–T1 (C7 via a lateral root, common variant). |
| Flexor digiti minimi brevis (hand) | upper_limb | Deep branch of ulnar nerve (ulnar) | C8–T1 |  | ulnar_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Flexor digitorum profundus | upper_limb | Anterior interosseous nerve + Ulnar nerve (median, ulnar) | C8–T1 | C8 (Rupp et al. 2019) | anterior_interosseous_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Flexor digitorum superficialis | upper_limb | Median nerve (lateral root + medial root union) (median) | C7–T1 |  | median_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Flexor pollicis brevis | upper_limb | Recurrent (thenar) branch of median nerve + Deep branch of ulnar nerve (median, ulnar) | C8–T1 |  | median_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Flexor pollicis longus | upper_limb | Anterior interosseous nerve (median) | C8–T1 | C8 (Levin et al. 1996) | anterior_interosseous_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Lumbricals (hand) | upper_limb | Common + proper palmar digital nerves (median n.) + Ulnar n. branches  (median, ulnar) | C8–T1 |  | median_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Opponens digiti minimi (hand) | upper_limb | Deep branch of ulnar nerve (ulnar) | C8–T1 |  | ulnar_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Opponens pollicis | upper_limb | Recurrent (thenar) branch of median nerve (median) | C8–T1 |  | median_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Palmar interossei | upper_limb | Deep branch of ulnar nerve (ulnar) | C8–T1 |  | ulnar_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Palmaris longus | upper_limb | Median nerve (lateral root + medial root union) (median) | C7–C8 |  | median_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Pronator quadratus | upper_limb | Anterior interosseous nerve (median) | C8–T1 |  | anterior_interosseous_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Pronator teres | upper_limb | Median nerve (lateral root + medial root union) (median) | C6–C7 | C6 (Levin et al. 1996); C7 (Levin et al. 1996) | median_n | Textbook registry (this repository's nerve / muscle records) | OK |
| Supinator | upper_limb | Posterior interosseous nerve (deep branch of radial n.) (radial) | C6–C7 |  | posterior_interosseous_n | Textbook registry (this repository's nerve / muscle records) | KEPT C6–C7; registry PIN C7–C8. |
| Triceps brachii | upper_limb | Radial nerve (radial) | C6–C8 | C7 (Rupp et al. 2019); C7 (Levin et al. 1996) | radial_n | Textbook registry (this repository's nerve / muscle records) | OK |
