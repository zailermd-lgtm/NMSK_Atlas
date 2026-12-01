# Q407 — scan simulation: thin tissues at their thickness, fibre direction, comfortable to use (Base · Male / Base · Female)

Owner, 2026-11-30: "make sure the scan is comfortable to use and simulates the body properly without thickening fascia and other
tissues, and keep the fibre direction". Single sources changed: `clinical/ultrasound_tool.js`, `clinical/data/ultrasound_tissues.json`
(both inlined into the Base pages at regen; no viewer/* or template change). Verifiers `scripts/anatomy/q407/`, node test
`tests/test_q407.py`. Audit pictures and numbers: scratchpad `q407/shots/{before,after}/{M,F}/` (`audit.json`, one PNG per view at
raster scale and ×3 as magnified on screen).

## 1. Audit: thickness drawn and shown, against the sources

20 views per page (long / short axis over forearm flexors, biceps, rectus femoris, vastus lateralis + fascia lata, gastrocnemius,
tibialis anterior + crural fascia, Achilles, supraspinatus, thyroid, carotid, femoral vessels, liver, rectus abdominis, tibia, carpal
tunnel), linear probe, the page's own 480-px frame. Measured on the frame's own rasters (scratchpad `q407/tools/audit407.py`, now
`scripts/anatomy/q407/scan_q407.py`): per sheet mesh crossed square to the beam the thickness drawn in the label raster, the FWHM of
its echo peak, a grey-level width; skin and fat from the top. Median over the views where the sheet is crossed (Base · Male before):

| tissue | modelled t (table) | drawn | echo FWHM | grey width | sourced physical thickness |
|---|---|---|---|---|---|
| fascia lata | 1.0 mm → **0.8** (ITB 1.0 → **1.1**) | 0.95 | 0.32 | 0.60 | thigh deep fascia 557 ± 176 µm anterior, 1112 ± 238 µm lateral histologically; 1.64 ± 0.85 mm posterior on ultrasound (Pirri 2021, PMID 33219512) |
| crural fascia | 0.9 | 0.95 | 0.28 | 0.74 | 924 µm mean, three ~278 µm layers (Stecco 2009, PMID 19242635, already cited) |
| antebrachial, brachial, deltoid, cervical, abdominal fasciae, retinacula | 0.9 (deep-fascia default) | 0.67–1.04 | 0.23–0.53 | 0.59–1.9 | default as crural fascia (rule) |
| skin (rim the kernel draws) | 1.8 | 1.71–1.90 on the limbs | — | — | full thickness forearm 1.68–1.73, leg 1.83–1.90 mm (Wang 2025, PMID 40606357) |
| epimysium / septum between two muscles | interface, no thickness | — | 0.21–0.44 | — | thinner than a pixel; drawn as the two faces of a collagen layer (Q383 rule) |
| fat | mesh | 0.3–15 | — | — | the page's own fat meshes |

Female page: the same within ±0.2 mm (fascia lata drawn 0.95, crural 0.96, skin 1.77).

**Finding.** Nothing was drawn thicker than its source: the drawn thickness is the table's (within one pixel, obliquity included) and
every echo peak is at most drawn thickness + one pixel + the axial pulse. What reads "thick" on screen comes from four things:

1. **The beam floor** (a real widening beyond the stated physics): the array beam was floored at a fixed-focus element's
   2.5 λ + 0.2 mm, 0.52–0.68 mm near the skin at 8–12 MHz, where the table's own array formula gives 0.31–0.46 mm, so every
   oblique fascia, septum and bead chain was smeared ~1.6× wider sideways. **Fixed**: floor = 1.2 λ × rx F-number.
2. **Display widths of synthetic septa**: perimysium, fat septa and perineurium were drawn with a display width (0.30 / 0.22 /
   0.15 mm) before the beam's own blur. **Fixed**: `line_phys_mm` 0 (no measured thickness: thinner than any sample) → drawn at
   1.5 beam samples with the echo energy kept, so their width on screen is the point spread, not width + spread.
3. **Collagen attenuation** (fascia and tendon share the `tendon_ligament` row): 4.7 dB/cm/MHz (recalled, unverified) is the
   ALONG-fibre value; across the fibres, the way a scan meets a tendon or a fascia, Miles 1996 (PMID 8642128) measured
   11.3 dB/cm at 7 MHz, i.e. 1.6 dB/cm/MHz. With 4.7 a 0.9 mm fascia cost 8.5 dB two-way at 10 MHz and a one-pixel step of its
   drawn thickness ~1.8 dB, which showed as vertical stripes under every fascia (column-to-column grey std in rectus femoris
   3.4 -> 1.4 of 255), and a tilted Achilles tendon blew the auto-gain out into a white band. **Fixed**: alpha 1.6.
4. **Stacking near the skin** where the page's fat mesh is thin (forearm long axis: 0.3–0.44 mm of fat): skin rim, fat and
   antebrachial fascia read as one 1.6–2.5 mm bright band. That is the geometry of the mesh, not the kernel; not changed.

Also: a sheet drawn as the tendon class got the tendon's fibrillar texture and tendon anisotropy against an axis lying IN the sheet
(**fixed**: sheets have no fibre axis; their angle dependence is their specular faces). A sheet thinner than a raster pixel is still
drawn one pixel wide but now gets its share t / px of backscatter and attenuation (node test; on the pages' frames every pixel is
≤ 0.37 mm, below every sheet, so this does not change the pictures). Fascia lata 1.0 → 0.8 mm and ITB 1.1 mm from Pirri 2021.

## 2. Fibre direction and anisotropy

The repo already has per-muscle fibre data: `ultrasound_tissues.json` "architecture" (pennation per muscle from Ward 2009 /
Holzbaur 2005 etc., bundles, documented septa; Q289/Q294), turned into a local fibre direction per point by `fibreAt` (the muscle's
own principal axes + pennation, per bundle). The muscle texture already followed it (long axis: lines along the fibres; short axis:
dots). **Changed**: probe-angle anisotropy is now taken against that LOCAL fibre (pennate fibres at 15° are no longer treated as
square to the beam when the mesh axis is); a muscle without an architecture row keeps the rule "mesh long axis" (badge text unchanged:
"fibres: generic line of action (mesh long axis)"). Tendons have no fibre data here: their axis is the tendon mesh's long axis (rule).

Tendon anisotropy re-fitted to Crass 1988 (PMID 3282264: isoechoic with muscle at 2–7° off perpendicular, hypoechoic beyond; muscle
unchanged with angle): θ 8° → 2.4°, floor 0.05 → 0.02 (rule fit, badged in the table). Muscle anisotropy stays mild (rule; Crass found
none in beef muscle — noted).

## 3. Comfortable to use

* **Standard exams** (`EXAMS`, 11 views: forearm flexors, carpal tunnel, biceps, supraspinatus, rectus femoris, femoral vessels,
  gastrocnemius, Achilles, neck, abdominal wall, liver): a new group "בדיקות נפוצות" in the scan menu (and an "Exam" row in the
  classic panel). One tap seats the probe from the page's own meshes, sets frequency / depth / focus (typical starting values, not a
  cited protocol), shows ONE large image instead of the nine-frame matrix, and is one step of the page history (Undo). "החלף ציר"
  turns the same exam to the other axis (90°). The Achilles exam rocks the probe in its plane until the beam is square to the tendon
  (heel-toe), since a tendon is only bright square to the beam.
* No layout / docking change (Q406's files untouched).

## 4. Verifiers

`verify_thickness_q407.py` (`Q407_THICK_OK`), `verify_fibres_q407.py` (`Q407_FIBRE_OK`), `verify_usability_q407.py`
(`Q407_USE_OK`), `tests/test_q407.py`. Standing guard changed: `verify_menu_q383.py` now expects the seventh menu group "exam";
`tests/test_q294.py` pins fascia lata 0.8 / ITB 1.1.

Verdicts (test copies of `regen/q404` pages + Q407 clinical files, 2026-11-30 / 12-01): Q407_THICK_OK M/F (before: FAIL 8, the
beam floor), Q407_FIBRE_OK M (striations within 1.2° of the local fibre in gastrocnemius / rectus femoris / biceps; tendon +4 dB
square, −13 dB at 6–9° off; before: the tilted tendon got BRIGHTER), Q407_FIBRE F 1 FAIL (forearm FDS long-axis line persistence
0.18 against ≥ 0.18; 0.20 before), Q407_USE_OK M desktop / F desktop / F phone, Q383_MENU_OK, Q405_STYLES_OK, Q395_CTMRI_OK,
Q344 clinical M/F + ui M OK, Q367 OK, Q347 OK; Q383_IMAGE 1 FAIL M/F (carpal tunnel septa 9.8 / 9.7 dB above muscle, threshold
10; caused by the sourced collagen attenuation: with 4.7 it reads 12.6); q393 needle-point flake (also on the before page),
q393 F phone Pose sheet (also on the before page).

## 5. Still open

1. Q383 carpal-tunnel septum contrast 9.7–9.8 dB vs the rule's 10 dB after the attenuation fix (decide: keep the source, or relax
   that rule threshold).
2. F forearm FDS long-axis striation persistence 0.18 (borderline; 0.20 before).
3. Thin-fat stacking near the skin (forearm): mesh geometry, not the kernel.
4. Fat lobules (3-D Worley) read as a polygon net, sharper since septa are no longer widened; no measured lobule data.
5. One thickness per fascia mesh (no regional variation, e.g. anterior vs lateral thigh); superficial fascia (membranous layer of
   the subcutis) is not a mesh of the page.
6. Tendons have no fibre data: anisotropy is against the mesh long axis; curved tendons are judged on one axis.
7. Muscle anisotropy is a rule (Crass 1988 saw none in beef muscle); specular interface echoes are one sample, so their
   brightness depends on the sample step (pre-existing convention).
8. Kidney not modelled on Base pages (Q362 held), so no renal view.
