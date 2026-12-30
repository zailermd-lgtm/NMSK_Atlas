# Q515 conflicts: full-text status (2026-12-30)

None of the three open conflicts could be settled. No legal full text of the deciding papers could be reached from this session. Nothing below adds a number that was not already in the database.

## (a) Gluteus medius facet areas: Robertson 2008 vs Philippon 2014. STILL OPEN
- Robertson WJ et al. 2008, Arthroscopy, doi:10.1016/j.arthro.2007.11.015 (PMID 18237695). No OA copy listed by Unpaywall, OpenAlex or Europe PMC; no PMC. The DOI resolves to an Elsevier/Arthroscopy page. Full text not read.
- Philippon 2014 (PMC4555602, already verified) stays as it is. Its Discussion swaps Robertson's facet names, and Robertson's own wording is still known only from the abstract.
- Missing: Robertson's Methods and Results. We need how "lateral" and "superoposterior" facets were defined, and how area was computed (outline vs best-fit circle). Needs library or ILL access. Until then keep both sets separate. Do not pair facets by name.

## (b) Rotator cuff footprint definitions: Curtis 2006 / Mochizuki 2008 / Lumsdaine 2015. STILL OPEN
- Curtis AS 2006, Arthroscopy, doi:10.1016/j.arthro.2006.04.001. No OA.
- Mochizuki T 2008, JBJS Am, doi:10.2106/JBJS.G.00427. No OA. The Europe PMC "Free" link is the old ejbjs.org abstract page.
- Lumsdaine W 2015, Clin Anat, doi:10.1002/ca.22548. No OA.
- Missing: each paper's Methods, to tell whether Curtis's outline includes capsule-adjacent area and how Mochizuki and Lumsdaine name the axes ("length" vs "width"). The abstract-only notes in the DB stay as they are. The Nimura 2012 inference stays flagged as an inference.

## (c) Peroneus longus slip to medial cuneiform: Edama 2020 20.2% vs Patil 2007 86.6%. STILL OPEN
- Edama M 2020, Surg Radiol Anat, doi:10.1007/s00276-020-02528-1 (PMID 32651612). No OA. Springer answers with a bot "Client Challenge".
- Patil V 2007, Foot Ankle Int, doi:10.3113/FAI.2007.1179 (PMID 18021587). No OA.
- Missing: what each paper counted as a "slip", and whether Edama's 20.2% is a separate band while Patil counts any fibres reaching the cuneiform. Both records stay abstract_only.

## Edama 2016 Achilles twist (4 unverified records). STILL OPEN
- doi:10.1111/joa.12514, PMC5055086. The paper is free to read (Wiley bronze OA, plus PMC), but we could not get it:
  - The Wiley PDF and Europe PMC render answer with a Cloudflare challenge (403).
  - The PMC page answers with a reCAPTCHA page.
  - The PMC and Europe PMC XML is withheld by the publisher.
  - PubMed MCP `get_full_text_article` returned empty full_text.
  - A headless-browser attempt was blocked by this session's permission policy, and was not pursued.
- The cohort question is still open: the abstract says 132 legs from 74 cadavers, but the type counts sum to 130. The "34 cadavers (57%)" sentence is also unchecked. A person with a normal browser can open https://pmc.ncbi.nlm.nih.gov/articles/PMC5055086/ and settle it in minutes.

## Kamineni 2015 brachialis text/figure conflict. CONFIRMED, cannot be resolved from the paper
- doi:10.1155/2015/786508, PMC4657092. Full text read through PubMed MCP.
- Results: "the shapes of 30 were described as proximally narrow and distally wide, 15 were described as proximally wide and distally narrow, and 5 footprints were irregularly shaped and classified as miscellaneous".
- Figure 2 legend: "(a) Proximal wide and distal narrow shape (n = 30). (b) Proximal narrow and distal wide shape (n = 15). (c) Miscellaneous (n = 5)."
- The Discussion repeats the three shape names without counts. `q513_attachment_point_br_kamineni_3` stays **unverified**. Only the counts 30/15/5 of 50 are certain; which shape label goes with 30 is not.


## Q519 update (owner-supplied PDFs)

# Q519: conflicts vs the owner-supplied PDFs

## Settled
**Edama 2016 (pmid:27330029): the 4 unverified records → verified.**
- Cohort. Methods: "This investigation examined 132 legs from 74 Japanese cadavers". Results: "The final analysis was thus undertaken using 130 legs from 73 cadavers (85 male legs, 45 female legs)." Two legs were excluded because their fascicles could not be separated. So n=130 (twist_1/2/3) is correct.
- overlap_edama2016_4 keeps n=132; that is the examined cohort, so it is not wrong. It stays verified.
- twist_edama2016_5: "In addition, 34 individual cadavers (57%) showed the same type bilaterally." The sentence is verbatim. The paper is internally inconsistent: its right-leg counts (57) plus left-leg counts (57) make 114, not 130, so the paired denominator cannot be rebuilt. n stays null.

## Cannot be settled with these PDFs
- **(c) Peroneus longus slip, Edama 2020 20.2 % vs Patil 2007 86.6 %.** Neither paper was supplied. The Edama PDF is the 2016 Achilles paper. Both records stay abstract_only.
- **(a) Robertson vs Philippon (gluteus medius)** and **(b) Curtis / Mochizuki / Lumsdaine (rotator cuff)**: not touched by this batch.
- **Kamineni 2015 brachialis**: not touched; stays unverified.

## New internal inconsistencies found (for the record notes, not new conflicts)
- **Prosenz 2018.**
  - n is 34 sides, not 40.
  - MG median is 11.87° in the text but 6.5 in Table 1.
  - The ImageJ range minimum is −193.8 in the text but −193.7 in Table 1.
  - Sol is given as mean −3.35 (SD 13.7) in the text but as median −4.8 in the table.
  - AT length is 6.9 ± 2.6 in the text but 6.7 ± 2.5 in the table.
- **Łazarz 2024.**
  - Type II pooled n is 600 (4 studies), not 690.
  - Male type II is 51.2 in the table but 51.1 in the text.
  - Table 1 lists Prosenz with 34 limbs, which corroborates the Prosenz fix.
- **Lee 2017.** The abstract says the footprints were "measured in thirteen", but Methods say 10 macroscopic plus 3 histological. n is 10.
- **Boyle 2022.** The interdigitation distance is 38.3 mm (Results) vs 38.2 mm (Discussion). Its n is the 87 coalescing double tendons, not 106.
- **Lecompte 2025.**
  - The text says 22/30 (Edama) and 21/30 (Pekala) subjects "met our criteria", yet Fig. 7 places all 30 subjects in each classification.
  - Edama-type counts are I 4 / II 19 / III 7. Pekala-type counts are I 19 / II 7 / III 4.
  - In vivo, Type III is much more common than in the cadaver pooled estimate (Łazarz 8.6 %).
- **White 2024.** The 39.1 % accessory tendon figure is 43/110 limbs, not 43/65.
- **Olewnik preprint.** The third-layer insertion width (10.80 mm) is labelled "intermediate part of VL" in the text but "deep part" in the table.
- **DePhillipo (accepted manuscript).** pdftotext detaches the "± SD" glyphs from their lines. Three quotes were therefore confirmed on the page images (PDF pp. 12 and 15).
