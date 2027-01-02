# NMSK Atlas — owner-facing change log (the document to read INSTEAD of the conversation)

**Purpose (owner request 2026-12-24):** one file that holds every change, fix, instruction, definition and
specification of the system, so a new session or the owner reads THIS (plus `PROJECT_STATE.md`, the short
resume point) and not the whole conversation.

**Update rule:** once a day, from all conversations of that day (a scheduled task does it; or the first session
of the next day). Add a `## YYYY-MM-DD` section under *Daily log*, newest first. Each section has the same
headings: **Owner asked** · **Decisions / rules / definitions** · **Changed (round, what, version)** · **Found,
not fixed**. Then run `python3 scripts/daily_log.py` (refreshes `docs/CHANGELOG_COMMITS.md`, the mechanical
list of every commit by day) and commit both files. Keep entries short; detail of a closed round goes to
`docs/PROJECT_HISTORY.md`, the live resume point stays `PROJECT_STATE.md` (≤ 200 lines).

Related files: `PROJECT_STATE.md` (now) · `docs/PROJECT_HISTORY.md` (closed rounds Q1–Q320, dated) ·
`docs/CHANGELOG_COMMITS.md` (every commit by day, generated) · `docs/MODEL_GUIDANCE.md` + `docs/model_usage/`
(which model for which work, and the log of what ran) · `docs/OPEN_ITEMS_FOR_OWNER.md` · `docs/MUSCLE_GAPS.md`.

---

## 1. Standing rules (owner instructions that never expire)
1. **Real sources only.** Never present fabricated or sculpted geometry as real. Anything we fit or choose is badged
   **"rule-based / our convention"** with its value and error. Literature numbers not verified are **"recalled / unverified"**.
2. **Reply to the owner in Hebrew**, plain Hebrew only (once a reply was unreadable, once it came out in Russian).
3. **Scope (2026-11-13):** only **Base · Male** and **Base · Female** move. Imaging-based and Combined models are
   FROZEN "without changing anything" until the owner says otherwise (published versions: Combined M v88 / F v101,
   Imaging M v166 / F v156). Never republish them; `regen_template_only.py` builds only `base_m base_f`.
4. **Never delete anything in `build/`** without the owner's explicit approval, per deletion.
5. Develop and push only on branch `claude/3d-human-anatomy-atlas-e0kbxe`. **No pull requests** unless asked.
6. **Privacy:** public templates and `viewer/*` must never contain: ultrasound, hounsfield, t1_se, imaging_tissues,
   tissue table, nmskultrasound, acoustic, mrayl, b-mode. Private logic lives in `clinical/*.js` and private data
   (tests q226 / q228 / q294 enforce it). The owner's e-mail and name are never sent to outside services.
7. **Licensing:** the anatomy model layer may be CC BY-SA compatible (Q141, 2026-09-23); everything built on top
   (registration to imaging, ultrasound guidance, needling, clinical planning) is the owner's private licence in
   separate files. The atlas is published as an educational NON-COMMERCIAL project (2026-10-26, Q285): non-commercial
   sources are acceptable on rights grounds — but a licence never makes illustrative geometry real.
8. **Token efficiency** (`CLAUDE.md`): read only what the task needs, delegate verbose work to agents, surgical edits,
   terse replies. **Models:** follow `docs/MODEL_GUIDANCE.md`; never Opus 5; at most two agents at once, at most one
   Fable-high; log every stretch with `scripts/model_log.py append`. No model identifiers in repo artifacts except
   `docs/MODEL_GUIDANCE.md` and `docs/model_usage/*`.
9. **Number every question to the owner** (1, 2, 3 …) so he can answer by number (2026-12-25).
10. **Owner decisions on record:** origin = proximal attachment, insertion = distal (2026-11-22) · contraction bulging
   NOT now (no measured shapes → would be sculpted) · the four "give-up" muscles per Base page stay as they are ·
   an abbreviation ".2" means a second piece of the same structure, never another structure (2026-11-14) ·
   muscle length limit of 12 % dropped for muscles in the pose checks (2026-12-23; vessels/nerves keep 12 %).
11. **Every reply ends with a minimal progress table** (2026-12-31): interface by module and by desktop / tablet / phone, and the models themselves.

## 2. System specification (what exists)
- **Product:** 3D atlas of the musculoskeletal, neural and vascular systems for planning injections (PRP, botulinum
  toxin), plus general atlas, ultrasound / cross-section reference and CT/MR comparison. Single-file HTML viewers
  (`viewer/*.template.html`, `viewer/<module>/*.js`) + private clinical modules (`clinical/*.js`) + data (`data/`).
- **Live pages (as of 2026-12-25):** Base · Male **v137** (`https://claude.ai/artifact/HdYCRuvGP8ESbggoRWCNBF`),
  Base · Female **v134** (`.../TiXsQe3eS5ehzN64Aozyth`), Hub `LyQVpCZcYWXQT5Ek8M984T`. Build dirs `build/q309/viewer_zan_atlas`
  (M) and `build/q309/viewer_base_female` (F); F `index.html` ≈ 16.6 MB (limit 32 MB).
- **Modes / modules on the Base pages:** Pose (rig, joints, ROM) · Muscle innervation (peripheral nerve per part,
  myotome by root, plexus level Root/Trunk/Division/Cord/Nerve, dermatomes, cutaneous nerves tab) · Insertions
  (origins/insertions, ligaments) · Ultrasound simulation (probe, cine, labels, search) · CT/MRI simulation
  (fill/outline) · Cut mode · Injection planning · name card on every click · search/selection/fade/hide UX ·
  phone layout (390×844) and desktop (1400×800).
- **Pipeline:** edit templates/sources → `python3 scripts/regen_template_only.py base_m base_f --allow-disk --src build/q309
  --out <scratch>/regen/<tag> --ref build/q309 --expect-changed ...` (≈1 min, ends `REGEN_TEMPLATE_ONLY_OK 2 pages`) →
  guard verifiers (`scripts/anatomy/qNNN/verify_*.py`, one browser at a time) → publish with the claude-artifacts MCP
  (`publish_files`: `index.html` + changed siblings; keep `downloads` capability) → update PROJECT_STATE → this log.
- **Agents:** work in a detached worktree, cannot commit; I merge their patch, commit by filename, regen, run guards,
  publish. Container restarts kill background runs → verdicts go to summary files.
- **Known standing failures (not caused by recent work):** test_q301 engine_patcher, test_q283, q298/q303/q306 build-page
  tests, test_q255 (1), q292 part B, q450 F bladder, q453 F 390 pectoralis, q451 @390, q420 (cine drift, tour box),
  test_q254 cine bounce, q289 opener stale, q476 F phone (software-GL frame gap), q384 part_touch race (flaky),
  rig-size test limit.

## 3. Daily log (newest first)

## 2027-01-02

- **Live: Base · Male v168, Base · Female v169** (third update of the day for the male page).
- **Arm raised (Q562).** Latissimus dorsi, teres major, the pectoral muscles and the fasciae at the armpit no longer stretch into flat sheets.
  Torn area of the left latissimus at 150 degrees: F 4481 to 33 cm2, M 3922 to 100 cm2. This is a display rule of ours, marked so in the help text.
  Rectus abdominis no longer shows through the layer over it in a side bend. Skin and fat at the armpit still stretch.
- **Attachments of shoulder, arm, elbow and trunk (Q571).** 80 structures, 647 rows, about 570 drawn per page (was about 125), a third of them
  on soft tissue. 528 rows verified (101 of them from an abstract only), 111 recalled and marked so, 8 where the sources disagree.
- **Attachments of neck and head (Q577).** 85 structures, 361 rows, about 310 drawn per page; 315 verified, 30 recalled and marked so, 16 where the
  sources disagree. Not drawn: lateral thyrohyoid ligament (both pages), posterior cricoarytenoid (M). Two larynx meshes carry a name that is our reading of their position.
- **Hip, belly and forearm in deep flexion (Q578).** Torn area of the left gluteus maximus at hip flexion 132: F 1107 to 0 cm2, M 1276 to 10 cm2;
  fascia lata F 1420 to about 73, M 749 to about 91 cm2; the abdominal wall at lumbar flexion 60 no longer tears. A display rule of ours, marked so in the help text. Cost: the buttock tendons are drawn 14-43 %
  longer than at rest, adductors enter the bone slightly in some poses, and adductor magnus still tears (F about 237 cm2, before almost 0; M about 232, before 737).
- **Brachial plexus between the scalenes (Q544; male live, female waits).** The roots no longer run inside scalenus anterior / medius (male 45-116 and 39-52 vertices before, 0 now);
  the male right L3 root reaches from its foramen to the femoral nerve; the L1 join lies inside the psoas. The course is our fit, marked on every moved nerve. On the left the two
  scalenes nearly touch, so C5-C7 are thin and stepped there.
- **Knee in deep flexion (Q569; male live, female waits).** Tissue outside the skin over 24 poses: M 4541 to 144, F 3529 to 147 vertices. The skin of the fold had sunk into the
  calf; it is raised again. A thin strip of gastrocnemius still shows at about 120 degrees, and from about 130 degrees the skins of thigh and calf overlap.
- **Open:** rough muscles on F, calf muscles through the skin in deep knee flexion, hamstrings and gracilis in full hip flexion, skin and fat in extreme poses, nerve roots.

## 2027-01-01

- **Live: Base · Male v159, Base · Female v157** (third update of the day).
- **Innervation (Q541).** A click on a left or right nerve no longer drops mid-line muscles (pudendal marks all 13 on F, 5 on M). T12 no longer marks the psoas. Pectoralis minor and ECRB show what the sources disagree on. Skin: curved trunk fields that follow body landmarks (rule-based, 30-35 mm), genital branch added, S2 and S3 separate, dorsal rami reach the scapular region.
- **Card and tablet (Q542).** "Fade out" is readable and reachable at every size; panels and buttons clear of the top bar on tablet.
- **Search and tests (Q549).** Hand-muscle searches no longer return foot muscles; skull, vertebral column and coracoclavicular ligament are found; 2615 tests pass, none fail.
- **Skin and cards (Q552).** The posterior femoral cutaneous field covers the whole back of the knee; the popliteal fossa is S2 (ISNCSCI chart), which replaces part of the earlier Lee 2008 layout: the S1 strip on the back of the thigh is gone and L5 takes the upper outer calf. The subcostal (T12) strip is unbroken. Volumes and lengths on the cards are measured on the mesh at every build.
- **White tendons (Q545).** 42 (M) / 43 (F) more muscles have a white, opaque tendon or aponeurosis: the abdominal aponeuroses, rotator cuff, hip rotators, eye muscles and others. The extent comes from published measurements and is shown on the card with value and source. 86 / 89 muscles have no published extent and were left red, not guessed.
- **Forearm and hand attachments (Q540).** 37 structures now show every origin and insertion the sources give, including on fascia,
  retinacula and other tendons: 229 rows per page, 163 drawn, 66 listed with the reason they are not drawn. 214 rows verified
  (Mannan's textbook, or a journal abstract on PubMed), 5 recalled and marked so, 10 where the sources disagree and both are shown.
- **Attachment tags do not overlap (Q540).** Each tag has a line to its point and keeps its place while the model turns.
- **The attachments panel stays open on tablet and phone (Q540)** after a pick or a tap on the model; the other window waits in its tab.
- **Search on phone and tablet (Q553).** Result rows are in sight while typing, the last row can be reached, scrolling no longer arms a range,
  a pick closes the sheet so the card does not cover it, and Redo is on the screen beside Undo. Concept-card buttons are readable.
- **Surfaces of the female model repaired from the source mesh (Q556, Q553, Q560):** torn white patches under the right breast (swapped area
  2,852 -> 297 mm2), spikes on the eye muscles (52 -> 0), and 73 collapsed meshes (nuclei of the thoracic discs and L5/S1, left
  sternoclavicular ligament, jaw discs, subacromial bursae, labrum, lymph nodes, the urethral raphe). Every moved mesh says so on its card.
- **Found, in work:** the vertebrae of the female model are spaced wrongly (Q564, below), and muscles tear at the armpit
  when the arm is raised sideways to 150 degrees (Q562).
- **Leg, ankle and foot attachments (Q558; Base·M v162, Base·F v160).** 40 structures, 278 rows per page, 223 drawn. Two wrong old
  points are gone (fibularis brevis was drawn on the tibia).
- **Vertebra spacing of the female model (Q564; Base·F v162).** The woman the skeleton comes from has six lumbar
  vertebrae and the model five. Spaces now follow her own CT + 0.76 mm: T5/6 0.2 -> 3.8 mm, L1/2 19.7 -> 7.9 mm. Ribs, soft tissue, nerves, needle
  points and spine joints moved with them. Open: rib heads off their joints and L5/S1 (Q568).
- **Knee in deep bending (Q543; Base·M v163, Base·F v163).** Semimembranosus, sartorius and popliteus stay under the skin from 90 to 140
  degrees, and the right vastus lateralis of the male no longer cuts the bone. Open: gastrocnemius and biceps femoris still show through (Q569).
- **Hip, thigh, pelvic floor and knee ligaments: attachments (Q566; both models v164).** 112 -> 241 rows; drawn: male 80 -> 188,
  female 79 -> 191. **Ankle retinacula renamed by what the meshes are:** the one called superior fibular never reaches the fibula and is the inferior
  extensor retinaculum; the superior fibular retinaculum has no mesh. The source labels are kept on the cards.
- **Rib heads and L5/S1 of the female model (Q568; Base·F v166).** The rib labels of her CT stop short of the real heads, so
  the heads stood 4-14 mm from the spine; ribs 2-10 now sit about 1 mm from their vertebrae, as in her images. L5 moved 10 mm forward onto S1, as in
  her CT: overlap 445 -> 3 mm3. The chest wall is 6-9 mm narrower per side at ribs 2-6; rib direction was not checked against her CT.
- **Motor nerves that marked no muscle (Q573; Base·M v165, Base·F v167).** In the muscle innervation view a click on the accessory, facial, vagus or
  trigeminal trunk, the intercostal nerves, the S1-S4 and C1-C4 roots and some named muscular branches said "not one of the muscles"; 25
  such meshes now mark their muscles. A skin nerve now says that it supplies no muscle.
- **Open:** attachments of shoulder, arm and trunk (Q571, in work), then neck and head.

## 2026-12-31

**Plexus nerves in 3-D (Q527), live Base·M v151 / Base·F v148:** the brachial plexus trunks now start in the gap between the scalenes (were 17-31 mm off), the lateral cord runs beside the axillary artery instead of behind it, the medial cord reaches the end of its second part, the obturator nerve no longer passes through the hip bone, and the male median nerve no longer runs inside biceps. Done by moving existing vertices; marked rule-based. The owner approved replacing the base geometry files (originals kept in build/q309_pre_q527). Still open: L1/L2/L4 root meshes, and a forearm piece labelled posterior femoral cutaneous nerve.

**New nerves (Q529), live Base·M v152 / Base·F v150:** lumbar plexus roots L1, L2 and L4 (and L3 where it was missing) now exist on both pages, running from the intervertebral foramen into psoas to their branch (route rule-based, ±10 mm). The forearm piece wrongly labelled posterior femoral cutaneous nerve is now its own structure, the posterior cutaneous nerve of the forearm (radial, C5–C8). Base geometry in build/q309 replaced again with a backup (build/q309_pre_q529).

**Tissue names corrected (Q532), live Base·M v153 / Base·F v151:** an audit of every forearm and leg muscle found no swapped muscle, but six meshes carried another structure's name. The radial head of flexor digitorum superficialis was shown as the whole muscle; the right medial and lateral thigh septa carried the arm septum's name; the right transverse crural septum and the superior fibular retinaculum carried merged names. Names now follow each mesh's Z-Anatomy source label and its left mirror (data/anatomy/relabels_q532.json). Still open: the levator ani band that is really its tendinous arch (needs the innervation rows moved), and two merged septum meshes that should be split.

**Tendons white, new systems, innervation fixes, several attachments (Q531, Q533, Q535), live Base·M v154 / Base·F v152:**
- Tendons are white and opaque. The ITB, the palmar, plantar and epicranial aponeuroses and the linea alba are now an opaque "Tendons & aponeuroses" layer, where they used to sit in the faint fascia layer. 208 muscles per page show their tendon part in white, taken from Z-Anatomy's own tendon painting. The systems are now "Skeleton and joints" and "Muscles, tendons and ligaments".
- Innervation: clicking a plexus nerve on the model (trunk, division, root, lumbosacral trunk, tibial, common fibular) marked the wrong muscles on 19 nerves; it now marks the same muscles as the nerve's chip. Coccygeus is now S3–S5 and the foot lumbrical is the medial plantar nerve's. On the sensory skin map, sole, arch, dorsum, popliteal fossa, ankle, chest, palm and gluteal areas carried nerves that never supply them; skin areas with more than 1 % wrong dropped from 18 to 1 (M) and 17 to 1 (F).
- Origins and insertions: 27 structures (168 attachment rows) now show each origin and insertion separately, numbered (e.g. semimembranosus insertion 3/7), including attachments to fascia, ligaments and tendons (ITB, gluteus maximus and TFL into the ITB, bicipital aponeurosis into the forearm fascia). Each row carries its source and a status: verified, not verified, or contested. The gluteus maximus insertion into the ITB is marked contested.

**Levator ani and two thigh/leg septa corrected (Q539), live Base·M v156 / Base·F v154:** the pelvic band shown as the levator ani muscle is its tendinous arch and is now named so; the muscle's facts sit on iliococcygeus, pubococcygeus and pubo-analis, with roots S3–S5 and the pudendal share marked contested (four cadaver studies, abstracts read). Base·M's rule-based copy of the arch is hidden. The right lateral thigh septum and the right posterior leg septum lost a piece that duplicated another mesh.

## 2026-12-30

**Owner asked:** (12-29 late) start both fixes (stiff tendons, knee/elbow axes); a phone UI for ultrasound and injection planning "already tomorrow".

**Decisions / rules / definitions:** tendon stretch cap 3 % = our convention (no source; Herbert 2002 shows passive tendon stretch). Knee axis re-fit held back: it broke two cited muscle rules; elbow only. Phone split view is one tap, not the default (open question). Entry step 5 mm = our convention.

**Changed:** Q511 phone UI live as Base·M v145 / Base·F v142 (r37). Q510 elbow axis + Q509 stiff tendons + Q512 fixes live 04:55 UTC as Base·M v146 / Base·F v143 (build q512c). r38 guards had found new FAILs vs r36 (brachialis inside humerus, F biceps out of skin at elbow 140, adductor magnus hip-90 lengthening shortened by Q509 centre-line smoothing, F ECU in bone); Q512 fixed them with rule-based elbow bone/skin clearance and a unit-length-preserving carry. Remaining: F biceps insertion drift on radius 11.2 mm vs 9.35 (re-solved elbow glide; keeping the footprint out of it kinks the biceps).

**Literature DB (Q513):** owner asked for papers on attachment points, fibre twist and crossings, a database for the atlas, a tracking list, and verification before use. `data/literature/`: 283 papers tracked, 259 records, 92 verified by an independent second reader against the source, 162 abstract-only (shown as 'recalled / unverified'), 0 mismatches left. Only verified records may be used.

**Literature full-text pass (Q515):** owner said yes to reading full texts. Legal open-access copies only (Unpaywall, OpenAlex, Europe PMC, publisher). 4 more records verified (knot of Henry: Wan-Ae-Loh 2021, Ali 2017; min/max added from Table 2, Ali n = 6); now 96 verified / 158 abstract-only / 5 unverified. Only 3 of 88 papers downloadable; 17 free copies blocked by bot checks (list: data/literature/OA_BLOCKED_q515.md). Kamineni brachialis: text and figure legend contradict each other, stays unverified. Gluteus medius, cuff and peroneus longus conflicts still open (CONFLICTS_q515.md).

**Dermatomes, plexus, cutaneous nerves (Q516/Q517):** owner: "the dermatomes, plexus and cutaneous sensory distribution are not correct". Both skin maps were region-level (one colour per mesh region, borders on mesh seams). Now per vertex, borders between landmarks of each body (ISNCSCI 2019 key points verified, PMID 34108832; band layout and textbook nerve territories recalled; rule-based, error 8-30 mm); click reports the label at the point. Plexus tree audited and fixed (lumbosacral trunk, ansa roots, scalene root twigs, plantar roots, exit order; docs/Q517_plexus_audit.md). Cutaneous legend rows no longer overlap. Live Base·M v147 / Base·F v144. 3-D plexus course errors measured, not fixed yet.

**Literature from owner PDFs (Q519):** 11 full texts supplied by the owner, all already tracked. 16 abstract-only records verified, 4 had a wrong n (corrected to the full text), 41 new verified records (footprint 16, twist 12, attachment 10, overlap 3). Edama 2016 cohort settled. Now 157 verified / 142 abstract-only / 1 unverified of 300. Olewnik is an SSRN preprint and DePhillipo an accepted manuscript (noted on the records). Still-needed list: data/literature/STILL_NEEDED_q519.md.

**Border lines and breast (Q520):** owner asked for border lines between dermatomes and a breast on the female innervation model. Thin dark lines at every dermatome and cutaneous-nerve border; female nipples and areolae now show in both skin layers (they were in the hidden viscera layer), coloured by the skin in front (T4, 4th intercostal lateral branch), badge "illustrative shape" kept. Live Base·M v148 / Base·F v145. Still wavy: some trunk bands.

**Muscle screen (Q521):** owner: the marking on the muscle screen (myotomes etc.) is wrong. Audit of 205 muscles (docs/Q521_muscle_innervation_audit.md). Plexus chips now mark exactly what the colouring shows (trunk/division/cord chips marked muscles through other routes; hamstrings and adductor magnus missing from tibial/fibular chips); geniohyoid/thyrohyoid under C1; dual nerve supply drawn as stripes (ilioinguinal for internal oblique/transversus, levator ani, scalenes); erector spinae, intertransversarii lumborum (cervical by a parse error), plantaris, EDB/EHB, pectoralis major part roots corrected; grey back muscles coloured; laryngeal card by side; main root ★ only where a source names one. q453 pectoralis->deltoid failure was the verifier (aim before the second click). Live Base·M v149 / Base·F v146.

**Knee axis (Q514) and straight skin borders (Q524), live Base·M v150 / Base·F v147:** the knee now rotates the tibia internally (0-22 deg) and rolls the medial condyle back in deep flexion, from in-vivo studies; the cruciate and collateral ligaments stay within 4 % of their length (were up to +82 %). Four rounds to keep the hamstrings flexors, the popliteus unfolded and the soft tissue inside the skin. Still open: semimembranosus out of the skin at 120-140 deg, F popliteus kink 40-42 deg at 140. Skin-map borders cut straight through triangles (trunk waviness 2.0 -> 0.7 mm M, 1.3 -> 0.4 mm F).

**Found, not fixed:** (knee PCL/FCL: fixed by Q514 later the same day); excluded RF/vasti and fan-shaped muscles still stretch at the tendon; split view landscape hides the sheet; injection card last row needs a small scroll.

## 2026-12-29
**Owner asked (evening 12-29):** anchor the ligaments; a muscle stretches, tendons and ligaments almost do not (unless torn);
variants present in > 10 % shown with a small mark, rarer ones hidden with a switch (all / by region) and a choice between forms;
the breast must have nipple and areola; start the tendon and joint-axis fixes; a phone UI for the scan tool and injection planning "tomorrow".
**Done, pages updated 21:50 UTC (Base·M v144, Base·F v141):**
- Q507: 30 ligaments per page (cruciates, collaterals, hip capsule ligaments, elbow collaterals, annular) and the iliotibial tract
  keep their bony ends on the bone; slack ligaments bow. Pinning showed the simple knee/elbow hinges stretch ligaments far past
  what is real (ACL +33 %, PCL +82 % at knee 140; elbow RCL +65 %, but nearly isometric in the literature) and that tendons,
  not bellies, take the stretch: both are being fixed (Q509, Q510).
- Q508: variants with prevalence from PubMed (psoas minor ~60 %, palmaris longus 80 %, plantaris 93 %, pyramidalis 89 %,
  fibularis tertius 93 %, accessory parotid 32 %) are shown with a "variant ~N %" badge; Variants panel (all / by region) and
  a switcher of forms. Female nipple and areola are back, marked "illustrative shape (sculpted reference, not measured)".

**Owner asked (later 12-29):** the tendon is anchored to the bone and the bone cannot change shape with the posture; fix
what can be fixed now, parallel agents are fine; the structures hidden at load because they are not current can simply be deleted.
**Done, pages updated 18:01 UTC (Base·M v143, Base·F v140):**
- Q503: bones were checked rigid in every listed pose (0.000 mm). Muscle footprints that slid on their bone (up to 28 mm)
  are now pinned to it, 66 structures in M and 62 in F (rule-based / our convention, 5 mm fade). The popliteus attaches by its
  tendon tip only (LaPrade 2003); the flap where it leaves the femur is gone (3-5 deg at 120 deg).
- Q504: pectineus, adductor longus and brevis shorten and adductor magnus lengthens when the hip bends; sartorius and gracilis
  pass further behind the knee and shorten more. Sources: Nemeth & Ohlsen 1985; Chen & Franklin 2025 (no measured moment arms
  for pectineus / adductor longus). Adductor longus becoming an extensor in deep flexion stays recalled / unverified.
- Q505: muscle bellies thicken when they shorten and thin when they lengthen, keeping their volume (rule-based / our
  convention; Raiteri 2016 for active muscle, relaxed muscle recalled / unverified).
- Q506: Female: 9 non-current hidden shapes deleted (ovary suspensory ligament R; ducts, areola, nipple, breast ligaments L+R).
  Psoas minor (a variant) stays hidden. Desktop search chips sit under the list; Compare is kept in sets and the share link;
  windows scale on big screens.
**Found, not fixed:** knee/hip ligaments and the iliotibial tract still slide on bone (up to 47 mm); biceps radial end slides
~10 mm at elbow 140 (anchoring it kinked the muscle); F adductor longus shortens 1.8 % at hip 90 (our 2 % threshold); 1-12
belly vertices cross the skin at extreme poses; saphenous nerve ~6 mm off sartorius at the knee.

**Owner asked:** muscles must lengthen and shorten with the posture, their length is not constant; add sources for what
the popliteus does.
**Done, pages updated 06:36 UTC (Base·M v142, Base·F v139):**
- The popliteus is no longer held near its rest length. It now follows its own path: slightly shorter at 45 deg, then
  longer, about +5 % at 120 deg and +8-9 % at 140 deg, the shape measured in living knees (Kozanek 2009). It stays inside
  the skin and sits less inside bone than before.
- Sources (PubMed): Nyland 2005 (unlocks the knee and turns the shin inward as bending starts), Buford 2001 (internal
  rotator), Jadhav 2014 (stabilizes the back-outer corner of the knee), Kozanek 2009 (length in living knees). "Weak knee
  flexion" stays recalled / unverified: none of them measures it.
- Every muscle crossing the knee, hip or elbow was measured (M and F): none of our rules holds a length fixed any more.
**Still open:** pectineus and adductor longus change length the wrong way at the hip (from the skinning, not a rule);
a small flap where the popliteus tendon leaves the femur at 120 deg; muscle bellies stretch but do not get thicker or thinner.

## 2026-12-28
**Owner asked:** keep fixing the open items; on the phone, a tap or a Search pick must offer Fade, Hide, Mark and "make the others
transparent", and a second structure or system can be added to or compared with the first; every window can shrink to a button and
its transparency can be chosen; in POSE the soft tissue must follow the biomechanics (pes anserinus behind the knee in flexion);
rectus femoris = hip flexion + knee extension.
**Done, pages updated 18:26 UTC (Base·M v140, Base·F v137):**
- Q495: a tap or a Search pick opens the name card with Hide / Fade / Mark / Fade others / Show only. A second pick offers
  Add / Replace / Compare; Compare colours the earlier choice blue and the new one orange, the rest see-through, with a facts table.
- Q496: every window has one title button: collapse to a small button under the top bar, and a transparency slider 100-70 %
  (the 70 % floor is our convention). Esc closes the window used last.
- Q497: knee flexion in POSE now carries the pes anserinus (sartorius, gracilis, semitendinosus) behind the knee axis, as a
  display rule (rule-based / our convention, numbers and residual error in the pose window). Rectus femoris already said and
  played hip flexion + knee extension; nothing changed there.
- Q498 / Q499: open defects (scan frame, needle buttons, phone Undo notice, Search list height, scaling on big screens) and the
  integration fixes found by the full check (360 px phones, Esc inside menus, the scan explanation sheet).
**Owner: "Fix popliteus next". Done, pages updated 23:18 UTC (Base·M v141, Base·F v138):**
- Q500: in knee flexion the popliteus no longer swings round the front of the knee into the bone; its tendon part stays 8 mm
  behind the knee axis (rule-based / our convention). Residual: it lengthens a little again above ~105 deg.
- Q501: the knee moment arms now change with the angle (they were the size of a fixed wrap circle): rectus femoris (Male)
  44.5 / 37.3 / 30.2 mm at 0 / 45 / 90 deg; sartorius has a knee value; gracilis side fixed. Magnitudes from the literature stay
  recalled / unverified.
**Still open:** patella lever not modelled; popliteus above ~105 deg; window contents not zoomed on big screens; Compare not saved in sets / share link; desktop Search chips push the list.

## 2026-12-26 / 12-27
**Owner asked:** check FREEZE; one scan picture on the phone; every explanation as a folding box with a width handle (12-25); split
multi-headed muscles and find them by common or partial name (12-25); keep correcting the information and tightening the display (12-26);
a one-hour sprint on the interface, computer and phone, learning from similar apps (12-27).
**Changed:** **Live: Base M v139, Base F v136** (12-27 evening; v138 / v135 at noon without the sprint). Info boxes (fold, width handle, remembered, "Restore layout"); phone scan pane
shows one picture with a grid button; freeze bar on the phone no longer jumps (Q483, Q484). 33 named heads per side in 16 muscles, taken
from the source's own objects (nothing cut or sculpted), with search by common / partial / Latin / Hebrew name and a head card (Q488).
Phone hint no longer covers the proximal/distal buttons; "More room" chip clear of the sheet; scan overlay 1 px drift; stale cine frame;
scan status line shows timing again; cut info-box titles (Q489).
**Interface sprint (12-27, Q490–Q494), Base M and Base F:** Undo after Reset no longer moves the cut; phone: Undo pinned in the top bar,
"hidden / Show all" strip under the measure bar, the four selection actions are the first row of the sheet, 44 px targets; the cut box
handle sits in its heading (Q490). Scan tool: the endless recursion is gone; on the phone the "simulated" line stands above the swap
button and thumbnail; full-screen transport bar 44 px; busy line before a slow picture (Q491). Desktop: first-visit tour card no longer
covers the selection box, Search list or cut box; `?` opens the key list (15 rows, English + Hebrew), `/` opens Search (Q492). Rectus
femoris reflected head has its own fibre axis (rule-based, labelled); a press on the phone thumbnail places the probe; CT / MRI picture
on the phone is larger (165 -> 198 px at 390x844, desktop 232 -> 317 px); injection window buttons 44–48 px (Q493). A name that jumped
56 px onto the "simulated" line in a step CINE (Female, phone; caused by Q491) is fixed (Q494).
**Found, not fixed:** q294 check still red (full-screen split: a paused probe dragged by hand leaves the framed half); Esc does not close
the Labels window; the Undo / Redo message lies on an open phone sheet for 2 s; desktop Search list height and 1920x1080 scaling;
muscles that need real geometry for heads (SCM, soleus, adductor magnus, brachialis, vasti, FDP …); Hebrew head names are our
translation; real phones still untested. Scheduled tasks (daily log, 3-day review) cannot be re-created from this session.

## 2026-12-25
**Owner asked (12-24 evening):** on a phone the modules cover most of the screen, the commonest taps are hidden and need a long drag.
**Changed:** **Q482 live: Base M v137, Base F v134.** Every module sheet opens compact (peek 30–35 % of the height, body visible
55–64 %+), tap the title row or drag to go peek / half / full, "–" folds it to a bar; common controls pinned in the peek row;
tapping the body selects while peek; first-visit card small and out of the way; "Hidden / Show all" chip off the tiles; landscape
phone: sheet at the side (≤45 % width). Desktop unchanged. Defaults are our UI convention. Check: `scripts/anatomy/q482/verify_phone_sheets_q482.py`.
**Found, not fixed:** ultrasound and comparison open on the image, not the body (choice for the owner); scan pane shows nine small
pictures at 360 px; q479 phone freeze (long) step-back flaky; headless Chromium only, no real phone yet.

## 2026-12-24
**Owner asked:** yes to a round on the muscle gap in the imaging; create this log, update it once a day; yes to
trying the University of Denver leg-muscle STL models ("if that is what is there") — owner to download them by hand
(site blocks automated download) and upload to Dropbox/Drive; then a check round, Base·Male legs only, nothing added without approval.
**Decisions:** log structure above; daily update by scheduled task. Any Denver muscles would be another person's, badged "rule-based / our convention".
**Changed:** this file + `docs/CHANGELOG_COMMITS.md` + `scripts/daily_log.py`. **Q481 agent started** (diagnose the
unlabelled soft-tissue filler in CT/MR/US: thin meshes vs unmodelled muscles vs fat/fascia; real-source route first,
rule-based fill only badged; zero-tolerance check + negative control).
**Q481 finished, live: Base M v136, Base F v133.** Finding: the unlabelled soft-tissue filler (M 5011 / F 4332 cm³) is mostly
another person's tissue (Visible Human) carried onto Base by its bones; 75–97 % lies between muscles and skin, not in a missing
muscle. No large limb muscle is missing; subscapularis (0.14×) and brachialis (0.37×) are small against the VH segmentation.
Real-source naming rejected (VH label right only 44.5 % M / 47.6 % F). Now: within 4 mm of a muscle a tap/read-out shows
"≈ muscle" + "rule-based / our convention, d mm"; between muscles and skin it says so; else "no mesh". Image labels unchanged.
Also: tap pop-up no longer cut off on phone; filler text no longer names a body region. Check: `scripts/anatomy/q481/verify_gap_q481.py`.
**Found, not fixed:** raw "no mesh" % unchanged (named, not closed). Owner decisions: draw the skin-side filler as subcutaneous
fat (changes CT/MR values)? Real fix needs imaging of Base itself or soft-tissue registration; Denver leg STL needs manual download.

## 2026-12-23
**Owner asked:** (1) ultrasound: edit probe position/orientation while cine runs and follow; search by abbreviations;
side priority; text outside/hidden; steadier labels; **"severe fault: muscles not labelled"**; freeze cine + step with
arrows (Q479). (2) innervation: muscles with two nerves in colours, myotome strictly by root, plexus level
split by cord/trunk/etc. (Q480). (3) answered "yes": drop the 12 % length limit for muscles (q384 part B).
**Decisions:** muscle length limit dropped (vessels/nerves keep 12 %). Defaults chosen and flagged for the owner:
text stays on the image unless changed; labels move ≤12 px per image; arrow while playing freezes; "no mesh" mark
from 4 % of the image; Nerve (peripheral) is the default innervation view; hamstrings keep the sciatic colour.
**Changed:** **Q479 + Q480 live: Base M v135, Base F v132.** Q479: probe follows during cine, abbreviations in search,
probe side first, text on/outside/hidden, cine labels steady, phone label-limit bug fixed (muscles never lose their
name), imaging gaps with no muscle mesh marked "no mesh" (tap names nearest muscle + distance), freeze + ❙◀ ▶❙ + ←/→.
Q480: two-nerve muscles drawn per part in nerve colours (19), variants as thin stripes with literature %, myotome by
root bands, plexus level selector. Q478 (earlier that day, v134/v131): pose-dependent glide offsets in the rig.
**Found, not fixed:** REAL MODEL GAP — muscles thinner than imaging: unlabelled filler M forearm 4.4 %, shoulder 14.9 %,
foot 12.2 %; F thigh 6.5 % (→ Q481). FPB heads told apart by depth only (check). FDP / adductor magnus / subscapularis
split borders are our rule. q479 step-cine "old seat" 1/16 flaky. q476 F phone fails (also before). Deep elbow flexion
artefacts (M cephalic v. through skin ≤3.8 mm at 120°, branches part ≤5–8 mm, M cubital nodes −18 %).

## 2026-12-22
**Owner asked:** "פתור את הפתוחים" (Q477 open items); "קדימה" (Q478 rig re-weight: biceps kink etc.).
**Changed:** Q477 open items; Q478 pose rig correctives (biceps kink 156→27°, sciatic length +15→+11 %, femoral
−12→−10 %), rig data committed (`data/anatomy/pose_rig_base_{m,f}.json`). Live M v133 (Q477) then v134 (Q478) / F v130 then v131.
**Found, not fixed:** deep elbow flexion artefacts (see 12-23).

## 2026-12-21
**Owner asked:** show the MCL of the knee to a patient: highlight it, other tissues half transparent (Q474); a tab for
cutaneous peripheral innervation (Q475); "the app froze in Pose" after clicking innervation then Pose (Q476).
**Changed:** Q474 highlight flow; Q475 'Cutaneous nerves' tab (55 nerves, 125 skin regions: 30 single / 87 mixed / 8
unresolved; every choice our convention; 9 nerves "recalled/unverified"; Hebrew names unreviewed); Q476 pose freeze fix
(empty chip-row box ate touches; Play looped over edits → `nmsk-pose-take` stops Play). Live M v131–v132 / F v128–v129.
**Found, not fixed:** Q474: "no skin and fat" as default?, camera rotation, phone scroll.

## 2026-12-18
**Owner asked:** in MRI/CT modes allow fill or "empty" (outline) like Cut (Q471); "I can't find the ITB in MRI — check
that ALL tissues exist in every module" (Q472); ultrasound overlay colours displaced + duplicated lines (Q473).
**Changed:** Q471 fill/empty; Q472 tissue completeness audit (ITB etc.); Q473 overlay registration fix.
**Found, not fixed:** ACL/transverse ligament under cartilage mesh, ossicles, abducens, piriformis nerve F; "empty" =
outline-only interpretation to confirm; ITB thickness 2.2/1.8 vs 1.1 mm.

## 2026-12-16 / 12-17
**Owner asked:** in innervation mode: myotomes, dermatomes, peripheral innervation, bones with muscle attachment
points by origin/insertion, option to add ligaments; "easy, simple access" (Q470).
**Changed:** Q470 access (tiles), attachments on bones.

## 2026-12-13 … 12-15
**Owner asked:** Delete/Insert keys, hide beside fade (Q460); phone + keyboard + intuitive UI + Play button
(Q461/Q462); replace the hiding of fixed structures by real fixes, fade other structures to 70 % when selecting,
highlight specific systems (bones, nerves), check ultrasound abbreviations while scanning (Q464/Q465); interface
improvements (Q463).
**Changed:** Q460–Q465.

## Before 2026-12-13
Details: `docs/PROJECT_HISTORY.md` (Q1–Q320, to 2026-11-14), `PROJECT_STATE.md` section 7, and
`docs/CHANGELOG_COMMITS.md` (every commit by day, from 2026-08-12). Key dated owner decisions are in section 1.
Rounds Q321–Q346 (name card, innervation mode, insertions view, injection clip, hand rig, phone toolbar), Q353–Q380
(cards, chest borders, perineal skin, eye colours, head nerves, plan-first injection mode), Q430–Q452 (US mode,
search/selection colour, fade level, muscle-only injection, memory library, muscle innervation request),
Q453 (dermatome click accuracy, missing items). Dates per round: see the commit list.
