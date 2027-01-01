/* Q545: says on the card where the white (tendon) part of a muscle comes from. Data: the page's #nmsk-tendons block,
   m = {id: mask} (Q531 source painting + Q545 rules), p = {name without side: [kind, value, citation]} for the Q545 ones
   (kind "rule" = rule-based from a published extent, "whole" = the whole structure is tendon / ligament in the source). */
var NMSKTendonNote = (function(){
  var T = null;
  function tab(){
    if (T) return T;
    T = {m:{}, p:{}};
    try { var j = JSON.parse(document.getElementById("nmsk-tendons").textContent); T = {m:j.m || {}, p:j.p || {}}; } catch (e) {}
    return T;
  }
  function esc(s){ return String(s).replace(/[&<>"]/g, function(c){ return ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"})[c]; }); }
  function cardHtml(id){
    var t = tab(); if (!Object.prototype.hasOwnProperty.call(t.m, id)) return "";
    var p = t.p[id.replace(/_[lr]$/, "")];
    if (!p) return '<div class="td-card"><span class="td-badge" data-td="source">white part: Z-Anatomy</span><span class="td-src">tendon as painted in the Z-Anatomy source, carried to this body by alignment</span></div>';
    return '<div class="td-card"><span class="td-badge" data-td="' + esc(p[0]) + '">white part: ' + (p[0] === "rule" ? "rule-based" : "source") + '</span><span class="td-src">' +
      esc(p[1]) + ' \u2014 ' + esc(p[2]) + '</span></div>';
  }
  return {cardHtml:cardHtml};
})();
