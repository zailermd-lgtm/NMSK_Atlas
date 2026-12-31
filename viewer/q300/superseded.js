/* Q464, owner (2026-12-15, translated): "If structures were actually corrected, then you have nothing to hide: replace them with the correct
   ones and delete the incorrect ones." THE ONE LIST of shapes a page REMOVES at load because a corrected version of the SAME structure is on
   that page, and of the shapes it still keeps out of view on purpose (with the reason shown on the 'hidden' chip). Nothing else decides this.

   superseded: id -> {by:[replacing ids], round, why}. Applied by the engine adaptor while it builds the scene (the geometry blobs are shared and
     stay byte-identical; the pose rig keeps its page order): a superseded shape is never drawn, picked, searched, listed, counted as hidden,
     brought back by 'Show everything', or kept in a saved set. It is removed ONLY when (1) the page itself flags it hidden at load (manifest hd)
     and (2) EVERY replacing id is present on that page -- so the same id on a page without the correction (e.g. the Z bladder on Base · Male)
     is untouched. A structure with no corrected counterpart is never in this list.
   deleted: id -> {kind, why} (Q506). Shapes that are not current and have no replacement (sculpted / misplaced): removed the same way.
   withheld: id -> {kind, why}. Kept on the page, hidden at load, listed under the chip with this reason and a Show button:
     kind "variant"   -- an anatomical variant present in 10 % of people or fewer (Q508 rule, the table in viewer/variants).
   deleted kinds: "sculpted" (a reference shape sculpted from scratch, not donor data, with no measured counterpart on the page),
     "misplaced" (a shape whose placement failed this page's checks).
   Evidence for every entry: data/derived/Q292_page_report.json (hidden_default, added), data/derived/Q292_base_f_report.json (female_set),
   scripts/anatomy/q292/page_q292.py (why each was hidden), and the geometric check in scripts/anatomy/q464/superseded_check_q464.py.

     NMSKSuperseded.plan(meshes) -> {id: entry} the superseded shapes of THIS page     .withheld(id) -> {kind, why} | null
     .list() -> a copy of the table (for the verifier) */
var NMSKSuperseded = (function(){
  "use strict";
  var SUP = {
    "zan_urinary_bladder":     {by:["urinary_bladder"], round:"Q292", why:"the Z-Anatomy (male-derived) bladder; her own bladder from her CT replaces it"},
    "zan_sigmoid_colon":       {by:["rectum", "sigmoid_colon"], round:"Q292 (label Q362)", why:"the Z-Anatomy 'Rectum and anal canal' (male-derived); her own rectum and pelvic sigmoid colon from her CT replace it"},
    "uterus":                  {by:["uterus_cryo_vhf"], round:"Q292", why:"the HRA reference uterus; her own uterus from her colour cryosections replaces it"},
    "external_anal_sphincter": {by:["external_anal_sphincter_ct_vhf"], round:"Q292", why:"the Z-Anatomy external anal sphincter (it lay ~30 mm above her anal canal); her pelvic-floor sphincter (rule-based on her own pelvis) replaces it"},
    "breast_fat_l":            {by:["breast_ct_l"], round:"Q292", why:"the HRA breast fat pad (sculpted from scratch); her own breast from her CT replaces it"},
    "breast_fat_r":            {by:["breast_ct_r"], round:"Q292", why:"the HRA breast fat pad (sculpted from scratch); her own breast from her CT replaces it"},
    "mammary_gland_l":         {by:["breast_fgt_ct_l"], round:"Q292", why:"the HRA mammary gland lobes (sculpted from scratch); her own fibroglandular tissue from her CT replaces it"},
    "mammary_gland_r":         {by:["breast_fgt_ct_r"], round:"Q292", why:"the HRA mammary gland lobes (sculpted from scratch); her own fibroglandular tissue from her CT replaces it"}
  };
  /* Q539: Z-Anatomy's own arch (ids levator_ani_*, shown until Q539 as the levator ani muscle) replaces the Q248 band built from the bones, which
     lay 8.5 mm (median) from it. Base * Male only; Base * Female never had the band. The Q248 generator and its data stay. */
  ["l", "r"].forEach(function(s){
    SUP["tendinous_arch_levator_ani_" + s] = {by:["levator_ani_" + s], round:"Q539", why:"a band built by rule from the bones; the Z-Anatomy tendinous arch of levator ani replaces it"};
  });
  /* Q506, owner (2026-12-29, translated): structures hidden at load because they are not current can simply be deleted. Removed exactly like
     a superseded shape (no replacement needed), only where the page itself flags them hidden at load. */
  var DEL = {
    "suspensory_ligament_ovary_r": {kind:"misplaced", why:"the right suspensory ligament of the ovary failed its placement check (70% of its volume inside psoas major); no corrected shape exists"}
  };
  ["l", "r"].forEach(function(s){
    /* Q508, owner (2026-12-29): "The breast must have a nipple and areola" -- areola_ / nipple_ are back on the page (drawn at load with
       the badge "illustrative shape (sculpted reference, not measured)", viewer/variants); the ducts and suspensory ligaments stay deleted */
    ["lactiferous_ducts_", "breast_suspensory_ligaments_"].forEach(function(p){
      DEL[p + s] = {kind:"sculpted", why:"HRA reference shape sculpted from scratch, with no measured counterpart on the page (her CT does not separate it)"};
    });
  });
  /* still on the page and hidden at load: none since Q508. Psoas minor (present in about 60 % of people) is drawn at load with a "variant"
     badge; any variant present in 10 % of people or fewer is hidden at load by the variants table (viewer/variants, nmsk-variants) and is
     reported here as kind "variant" */
  var WH = {};
  function plan(meshes){
    var have = {}, out = {};
    (meshes || []).forEach(function(m){ if (m && m.id) have[m.id] = 1; });
    (meshes || []).forEach(function(m){
      var d = m && m.id && m.hd && Object.prototype.hasOwnProperty.call(DEL, m.id) ? DEL[m.id] : null;
      if (d) out[m.id] = {by:[], round:"Q506", why:d.why, kind:d.kind};
      var e = m && m.id && Object.prototype.hasOwnProperty.call(SUP, m.id) ? SUP[m.id] : null;
      if (!e || !m.hd) return;
      if (e.by.every(function(b){ return have[b] === 1; })) out[m.id] = {by:e.by.slice(), round:e.round, why:e.why};
    });
    return out;
  }
  function withheld(id){
    if (Object.prototype.hasOwnProperty.call(WH, id)) return {kind:WH[id].kind, why:WH[id].why};
    if (window.NMSKVariants && NMSKVariants.hiddenVariant && NMSKVariants.hiddenVariant(id)) return {kind:"variant", why:NMSKVariants.tip(id)};      // Q508
    return null;
  }
  return {plan:plan, withheld:withheld, list:function(){ return JSON.parse(JSON.stringify({superseded:SUP, deleted:DEL, withheld:WH})); }};
})();
