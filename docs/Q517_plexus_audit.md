# Q517 — plexus audit (Base · Male, Base · Female)

Owner, 2026-12-30: "The dermatomes, plexus and cutaneous sensory nerve distribution are not correct. Improve and make them precise."
This round owns the **plexus** (hierarchy data, muscle → nerve → root, the plexus bar, the 3-D plexus meshes). Dermatomes and
cutaneous maps belong to the parallel round (DERM table, scripts/anatomy/q475) and were not touched.

Sources: PubMed records retrieved this round (PMID / DOI from the tool result). Textbook facts not verified on PubMed are marked
**recalled / unverified** (Gray's Anatomy for Students 4th ed.; Moore, Clinically Oriented Anatomy 8th ed.). Segmental variation is
put in a node note (`PLEX_NOTE`), never into the tree.

| key | citation |
|---|---|
| benes2021a | Benes M et al. Meta-analysis of brachial-plexus variability I: roots, trunks, divisions, cords. Ann Anat 2021;238:151751. PMID 33940116, doi:10.1016/j.aanat.2021.151751 |
| benes2021b | Benes M et al. … II: supraclavicular branches. Ann Anat 2021;238:151788. PMID 34186202, doi:10.1016/j.aanat.2021.151788 |
| benes2022 | Benes M et al. … III: infraclavicular branches. Ann Anat 2022;244:151976. PMID 35787441, doi:10.1016/j.aanat.2022.151976 |
| yazar2009 | Yazar F et al. The long thoracic nerve … middle scalene. Clin Anat 2009;22:476-80. PMID 19306316, doi:10.1002/ca.20794 |
| katritsis1980 | Katritsis E et al. Accessory obturator nerve (1000 specimens). Anat Anz 1980;148:440-5. PMID 7235265 |
| loukas2016 | Loukas M et al. Nerve supply to the levator ani. Clin Anat 2016;29:516-23. PMID 26579995, doi:10.1002/ca.22668 |
| mahan2017 | Mahan MA et al. Anatomy of psoas muscle innervation. Clin Anat 2017;30:479-86. PMID 28321940, doi:10.1002/ca.22879 |

## 1. Hierarchy: nodes and edges

Verdict: OK = matches the source; FIX = changed in `scripts/anatomy/q450/build_q450.py` (PLEX) → `data/anatomy/innervation_q450.json`.

| plexus | node / edge | before | source | verdict / fix |
|---|---|---|---|---|
| brachial | roots C5–T1 → trunks (upper C5–C6, middle C7, lower C8–T1) | as source | benes2021a: regular in 84 %; prefixed 11 %, postfixed 1 % | OK; prefixed/postfixed → note on C5 / T1 |
| brachial | divisions → cords: lateral = ant. div. upper + middle (C5–C7); medial = ant. div. lower (C8–T1); posterior = all post. div. (C5–T1) | as source | benes2021a: 96 % regular | OK; note on each cord |
| brachial | dorsal scapular n. ← C5 root | C5 | benes2021b: C5 in 85 % | OK + note (C4 variant) |
| brachial | long thoracic n. ← C5, C6, C7 roots | C5–C7 | benes2021b 78 %; yazar2009 (C5–C6 through/behind scalenus medius, C7 in front) | OK + note |
| brachial | suprascapular n., nerve to subclavius ← upper trunk | upper trunk | benes2021b 90 % / 98 % | OK + note |
| brachial | lateral pectoral, musculocutaneous ← lateral cord | lateral cord | benes2022 77 % / 99 % | OK + note |
| brachial | upper subscapular, thoracodorsal, lower subscapular, axillary, radial ← posterior cord | posterior cord | benes2022 91 / 90 / 76 / 80 / 99 % | OK + notes |
| brachial | medial pectoral, MBCN, MABCN, ulnar ← medial cord; median ← lateral + medial cords | as source | benes2022 91 / 91 / 88 / 98 / 90 % | OK + notes (ulnar: C7 lateral root = textbook variant, recalled) |
| brachial | root values of branches (thoracodorsal C6–C8, subscapular C5–C6, axillary C5–C6, radial C5–T1, median C5–T1, ulnar C8–T1, PIN C7–C8, AIN C8–T1) | as listed | recalled / unverified | OK |
| brachial | **muscular twigs of C5–C8 to scalenes / longus colli** | absent: scalenus anterior / medius / posterior and longus colli hung on the *cervical-plexus* node (C1–C4) only; posterior scalene (C6–C8) had no brachial path at all | recalled / unverified (textbook) | **FIX**: new node `brachial_roots_to_scalenes_and_longus_colli` (C5–C8); the four muscles carry it (posterior scalene: it only) |
| brachial | exit order | DSN, LTN, SSN, subclavius, cords' branches; median before ulnar | proximal → distal (median is formed last, from both cords) | FIX: root twigs first; median after ulnar; rest unchanged |
| cervical | ansa cervicalis | one node C1–C3 | textbook: superior root C1 (with CN XII) + inferior root C2–C3 → loop | **FIX**: superior root (C1), inferior root (C2–C3), loop as `distal` (meshes exist for all three) |
| cervical | phrenic n. C3–C5 | parents C3, C4 only, no note | textbook (recalled) | label + note (C5 from the brachial root; accessory phrenic) — edge across plexuses not drawn (the bar is per plexus) |
| cervical | lesser occipital C2, great auricular C2–C3, transverse cervical C2–C3, supraclavicular C3–C4 | as listed | recalled | OK |
| lumbar | iliohypogastric T12–L1, ilioinguinal L1, genitofemoral L1–L2 (undivided rami) | as listed | recalled | OK |
| lumbar | LFCN L2–L3 post. div.; femoral L2–L4 post. div.; obturator L2–L4 ant. div. | as listed | recalled | OK; **order FIX**: femoral before obturator (lateral border, then medial border at the brim) |
| lumbar | **accessory obturator n.** | absent | katritsis1980: 13.2 % of 1000 sides; L3–L4 anterior divisions in 63.6 % | **FIX**: variant node (L3–L4, "(anterior divisions) – variant, ~13 %"); no muscle assigned; card says "variant" instead of "sensory" |
| lumbar | psoas major roots | L1–L3 (repo) | mahan2017: twigs L1–L4, L2–L3 most robust, L1 least constant | note only (on L1 root); value not changed |
| sacral | **lumbosacral trunk (L4–L5)** | absent: L4 / L5 joined the sacral branches directly | textbook (recalled); mesh `lumbosacral_trunk_*` exists | **FIX**: tier `trunk`, parents L4 + L5; superior / inferior gluteal, n. to QF, n. to OI, sciatic now run through it |
| sacral | superior gluteal L4–S1 (post.), inferior gluteal L5–S2 (post.), n. to piriformis S1–S2, n. to QF L4–S1 (ant.), n. to OI L5–S2 (ant.), PFCN S1–S3, pudendal S2–S4 (ant.), sciatic L4–S3 | as listed | recalled | OK |
| sacral | tibial L4–S3 (ant.) / common fibular L4–S2 (post.) | as listed | recalled | OK; **FIX**: deep / superficial fibular added as distal (registry L4–S1; meshes exist) |
| sacral | medial plantar | L4–L5 — but its own muscles (AbH, FDB, FHB) adopt S1–S3: the node did not match its muscles | registry L4–S3; textbooks differ (L4–L5 for the nerve, S2–S3 for the muscles) | **FIX** to L4–S3 (registry), note |
| sacral | lateral plantar | S1–S2 (muscles S1–S3) | registry S1–S3 | **FIX** to S1–S3 |
| sacral | **nerve to levator ani / coccygeus** | absent (levator ani, coccygeus hung on bare S3 / S4 roots) | loukas2016: S4–S5 50 %, S5 19 %, S4 16 %, S3–S4 11 %, S3–S5 4 % | **FIX**: node (S3–S5) + S5 root; levator ani and coccygeus carry it |
| sacral | perforating cutaneous n. S2–S3; coccygeal plexus S4–Co1 | absent (meshes `perforating_cutaneous_n_*`, `coccygeal_plexus_*` exist) | recalled | **FIX**: added (sensory: 0 muscles, card says so) + Co1 root |

## 2. Muscle → nerve → root values

All 145 Q450 records and the 60 Q322 records were read against the textbook ranges; none was changed except the nerve lists above.
Within-textbook disagreements kept and listed (recalled / unverified): EDB / EHB S1–S2 (Gray's for Students) vs L5–S1 (Moore);
FDL / FHL L5–S1(S2) vs S2–S3 (Moore); intrinsic foot S1–S3 vs S2–S3; plantaris L4–S1 (record) vs S1–S2 (registry branch);
pectoralis minor C8–T1 while its nerve list includes the lateral pectoral n. (C5–C7); quadratus lumborum T12–L3 vs T12–L4;
coccygeus S4–S5 / levator ani S2–S4 (loukas2016 adds S5 for the direct nerve). Psoas major L1–L3 vs L1–L4 (mahan2017) → note.

## 3. UI (plexus bar)

- New nodes appear in their tier rows; the sacral plexus now has a **Trunks** row (lumbosacral trunk). Help text and the Q480
  sacral group label say so ("no cords; its one trunk is the lumbosacral trunk").
- A node's note and its sources (PMID / DOI, or "textbook, recalled / unverified") show in the chip tooltip and under the node's
  muscle list (`nodeNoteHtml`). Empty variant node → "variant" text, not "sensory".
- Downstream marking (sidecar `merge_q450`): lumbosacral trunk 38 muscles; root twigs → scalenes 4; nerve to levator ani 2
  (levator ani, coccygeus); S5 → coccygeus; ansa superior root → the 3 infrahyoids on the ansa. Browser checks: see report.

## 4. 3-D plexus meshes (measured on build/q309, frame mm, +y up, +z anterior; R / L; scripts in q517/)

| structure | check | Base·M R / L | Base·F R / L | expected (source) | verdict |
|---|---|---|---|---|---|
| brachial roots | nearest root vertex to the C5…T1 foramina (posterolateral disc corner) | C5 4.0, C6 7.0, C7 5.7–5.9, C8 4.6 mm | C5 3.9, C6 5.2, C7 6.3, C8 4.2 mm | start at the foramen (textbook) | OK (≤ 7 mm, disc-corner proxy) |
| brachial roots | centre between scalenus anterior and medius (Q388 verifier) | 4/21 and 5/21 levels | 4/22 and 6/22 levels | interscalene groove (recalled) | **wrong for the lower roots** (unchanged since Q388) |
| trunks | centreline in the SA–SM groove (≤ 8 mm from both, inside neither) | 0 of 25–30 stations each; median 21–38 mm from SA, 15–23 mm from SM | 0 of 27–30; 24–36 / 15–20 mm | trunks form at / just lateral to the groove (recalled) | **trunks wholly lateral to the scalenes** — consistent with the roots' failure: the gap between the two scalenes is 4–8 mm (Q388) |
| trunks | height above the clavicle at the same x (median) | upper +19.7, middle +15.8, lower +13.5 mm; lower trunk +4.5 mm above the 1st rib | upper −1.9, middle −10.5, lower −11.1 mm (below the clavicle top) | above the clavicle in the posterior triangle; lower trunk on the 1st rib (recalled) | M OK; **F: the trunks sit 2–11 mm below the clavicle's top** (Q250 deformation raised the F clavicle: top 593 vs M 564 mm) |
| divisions | relation to the clavicle | all six posterior of its centre by 8–17 mm, within ±5 mm in height | 9–15 mm posterior | behind the clavicle (recalled) | OK |
| cords | relation to the axillary artery, distal half of each cord (angle: 0 lateral, 90 posterior, ±180 medial) | lateral cord 1.7 / 2.9 mm from the artery centre, 67–69° (inside the artery's radius, posterolateral); medial cord never reaches the 2nd part (x 94–102 vs 2nd part 117–131 mm), at the 1st part −137 / −153° (anteromedial), 4–5 mm; posterior cord 95–100°, 17–18 mm | lateral 4.6–4.8 mm at 93–118° (posterior, not lateral); medial at the 1st part only, R −146°, **L −19° (lateral of the artery)**; posterior 95–98°, 14–15 mm | lateral / medial / posterior to the 2nd part behind pectoralis minor (textbook, recalled) | **posterior cord OK; lateral cord overlaps the artery / lies behind it; medial cord stops 15–30 mm short of the 2nd part (F L on the wrong side)** |
| lumbar plexus | roots / branches in or behind psoas | T12 root and iliohypogastric 20–23 mm behind psoas; L3 root only on M R (1.5 mm); **no L1, L2, L4 root meshes**; femoral 2 stations in psoas, leaves its lateral border (13 mm lateral of centre, half-width 12.7) | T12 root 20–22 mm; no L3 root; femoral leaves 23 mm lateral of centre (half-width 13.5): runs lateral to psoas | plexus formed within psoas, femoral at its lateral border (recalled) | M femoral OK; **F femoral lateral of psoas; plexus roots largely missing on both** |
| femoral n. | under the inguinal ligament vs femoral artery | 15.0 mm lateral, 4.7 mm deeper | 17.8 mm lateral | lateral to the artery (recalled) | OK |
| obturator n. | passage | 5 of 621 vertices inside the hip bone; Q392 verifier: 24–25 stations > 1.5 mm inside pectineus / adductor longus / OI / hip bone | same, 5 vertices in bone | through the obturator canal, then between the adductors (recalled) | **wrong compartment** (unchanged since Q392: no position number found) |
| sciatic n. | vs piriformis | below it on 49 / 52 of the footprint stations, 0.8–1.2 mm gap; 3 stations inside piriformis (y 22–30) | below, 2.8–2.9 mm gap; 3 stations inside (y 14–21) | below piriformis, Beaton–Anson type a 74 % (Q388: Wan-Ae-Loh 2020) | OK (3-station overlap at the foramen = contact, not a variant course) |
| superior / inferior gluteal, pudendal | vs piriformis | SGN above (1.3–1.5 mm), IGN below (0.0 mm), pudendal below (0.3 mm) | SGN above (0.1), IGN below (6.3), pudendal below (1.5–1.6) | SGN above, IGN / pudendal below (recalled) | OK |
| **posterior femoral cutaneous n.** | mesh components | its largest component (464 / 474 of ~1100 faces) lies in the **posterior forearm** (centre x ±251, y 93, among extensor digitorum / EDM / APL, 8.5 mm from the PIN) | same (x ±233, y 174) | a thigh / gluteal nerve | **wrong: a forearm nerve is part of the PFCN structure** (likely the posterior cutaneous n. of the forearm, absent as its own structure) |
| Q388 list | MCN, LFCN | fixed by Q392 (verifier OK) | fixed | — | OK |
| Q388 list | median inside biceps | 10.3 / 20.7 mm | 0 / 5 mm | outside the muscle | M still FAIL (Q392 contact correction left 10–21 mm) |
| Q388 list | Base·F axillary n. | — | 36 / 35 mm below the acromion (Cetik index 0.136 / 0.133 inside our ±0.03) | CONV since Q392 | unchanged |

Verifier baseline (`verify_nerve_course_q388.py`, build/q309): 13 FAIL lines per page set — roots in the groove (4 sides),
obturator (4), median in biceps (M, 2), sciatic at the lesser trochanter (3; 25.9–26.9 vs ≤ 25 mm).

### What was fixed in 3-D, and what needs mesh surgery

Nothing in 3-D was patched this round. The existing tooling (Q388 Viterbi re-route, Q392 contact yield) needs a published
position number per station, and moves one tube keeping its vertex count; none of the errors above fits that safely:

1. **PFCN forearm component** — needs the component split off into its own structure (proposal: "Posterior cutaneous n. of
   the forearm (radial n.)", the 464/474-face component, both sides) and the PFCN card / click / Q475 territory updated. A split
   changes the structure list and the pose-rig records: mesh surgery, owner's call.
2. **Cords at the axillary artery** — the medial cord must be extended 15–30 mm to the 2nd part and moved medial; the lateral
   cord moved ~5–8 mm lateral off the artery wall. Proposal: re-route the three cord tubes on the Q388 free-space chain with the
   ideal course "lateral / medial / posterior of the artery at 5 ± 2 mm (our convention) behind pectoralis minor"; extending a
   tube needs new rings (vertex count changes) → rig weights re-done (Q392 `rig_weights_q392.py`).
3. **Roots / trunks lateral of the scalene groove** — move the trunks and lower roots medially into the SA–SM gap (gap 4–8 mm on
   these meshes): either the scalenes yield (Q392 biceps method) or the plexus moves 15–30 mm; no published distance → CONV.
4. **F trunks below the clavicle top** — follows from the Q250 bone deformation of the F shoulder (clavicle raised 29 mm vs M);
   fix belongs to the F shoulder, not the nerves.
5. **Lumbar roots L1, L2, L4 missing; F femoral lateral of psoas; obturator through muscle / bone** — need new root tubes
   (rule-based, from the vertebral foramina to the femoral / obturator origins) and an obturator re-route once a canal position
   number is found.

## 5. Checks run (regen output q517/b2, final data)

- `regen_template_only.py base_m base_f` → REGEN_TEMPLATE_ONLY_OK 2 pages (b2 = final; b0 = HEAD "before").
- pytest q284 / q226* / q228* / q294* / q289: 95 passed, 16 skipped (baseline); + test_q322_innervation, test_q256: pass.
  test_q329_mode_undo: 2 FAIL — the same 2 fail on an untouched HEAD copy (pre-existing, `window.addEventListener` stub).
- Q450 browser verifier: all plexus checks OK; 1 FAIL "base_f 1400 bladder marked 1/2 meshes" — pre-existing (same line in
  the Q480 round's log, scratchpad/q480/logs/q450_F.txt). Q453 clicks: 1 FAIL "base_f 390 click on pectoralis major opened the
  deltoid" (model hit-test on the phone, not plexus data). Q480 levels: Q480_INNERV_OK.
- Screenshots (deviceScaleFactor 1, 1400×900): q517/shots/before_* (HEAD) and after2_* (this round): brachial and lumbar /
  sacral bars, the model with the posterior cord, sacral root L5, lumbosacral trunk (38 muscles, 76 meshes) and the root
  twigs to the scalenes (4 muscles, 8 meshes) marked. Marks equal the sidecar's downstream lists exactly.
