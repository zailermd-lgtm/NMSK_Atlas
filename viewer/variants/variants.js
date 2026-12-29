/* Q508, owner (2026-12-29, translated): "Psoas minor: show it, with a small mark showing that it is a variant that is not always present.
   The same for palmaris longus, and any other relevant one: as long as it is present in more than 10 % [of people] - show it with the mark.
   If present in fewer, hide it, with an option to 'switch on' all the variants at once [all, or by region], and if a variant is selected
   [by tap, by search, or by switching on the variants of that region] allow showing the different variants and choosing one of them.
   The breast must have a nipple and areola."

   THE ONE TABLE of anatomical variants is the data block nmsk-variants (data/anatomy/variants_q508.json, synced by
   scripts/sync_variants_q508.py): group -> {name, region, present_pct, source, doi, ids:[mesh ids], text_forms:[forms we have no geometry for]}.
   present_pct is the share of people who HAVE the structure (literature; "recalled / unverified" where no source was checked).
     present_pct >  threshold (10 %) -> drawn at load, with a "variant" badge (list row, name card, label; hover / tap says the prevalence + source)
     present_pct <= threshold        -> hidden at load (the engine's own hidden-at-load flag), switched on from the Variants panel
   "illustrative" ids (the female nipple / areola, sculpted HRA reference shapes) are drawn at load with their own badge.

   The engine adaptor calls:  NMSKVariants.hdAtLoad(id, hd) while it builds the scene;  .attach(E) once the scene exists, where
     E = {toolbar, has(id), isHidden(id), setHidden(ids, hide), refresh(), commit(), select(id)}.
   Showing / hiding goes through the engine's own one-by-one hide, so Undo / Redo and the model reset already cover it; the state
   relative to the load default travels with saved sets and the share link (selection.js: pack field vr, link field "v:"). */
var NMSKVariants = (function(){
  "use strict";
  var D = null;
  try { var el0 = document.getElementById("nmsk-variants"); if (el0) D = JSON.parse(el0.textContent); } catch (err){ D = null; }
  var G = (D && D.groups) || {}, TXT = (D && D.text_only) || [], ILL = (D && D.illustrative) || {}, THR = D && typeof D.threshold_pct === "number" ? D.threshold_pct : 10;
  var REG = (D && D.regions) || {}, RK = ["head_neck", "upper_limb", "trunk", "pelvis", "lower_limb"];
  var BY = {};
  Object.keys(G).forEach(function(k){ (G[k].ids || []).forEach(function(id){ BY[id] = k; }); });
  var E = null, panel = null, btn = null, focusG = null, pending = null;

  function esc(s){ return String(s == null ? "" : s).replace(/[&<>"]/g, function(c){ return {"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;"}[c]; }); }
  function shownAtLoad(k){ var g = G[k]; return !!g && typeof g.present_pct === "number" && g.present_pct > THR; }
  function hdAtLoad(id, hd){
    if (Object.prototype.hasOwnProperty.call(ILL, id)) return false;
    var k = BY[id]; if (!k) return hd;
    return !shownAtLoad(k);
  }
  function pctText(p){ return typeof p === "number" ? "about " + (p >= 10 ? Math.round(p) : p) + " %" : "recalled / unverified"; }
  function tip(id){
    var k = BY[id];
    if (k){ var g = G[k]; return "variant \u2014 present in " + pctText(g.present_pct) + " of people (" + g.source + (g.doi ? "; doi " + g.doi : "") + ")" + (g.note ? ". " + g.note : ""); }
    if (Object.prototype.hasOwnProperty.call(ILL, id)) return ILL[id].badge + " \u2014 " + ILL[id].he + (ILL[id].offset_mm ? "; moved " + Math.round(Math.hypot.apply(null, ILL[id].offset_mm)) + " mm, unchanged in shape, onto her breast surface (rule-based / our convention)" : "");
    return "";
  }
  function badge(id){
    var k = BY[id];
    if (k) return '<span class="vr-badge" data-vr="' + esc(k) + '" title="' + esc(tip(id)) + '" tabindex="0">variant \u00b7 ' + esc(pctText(G[k].present_pct).replace("about ", "~")) + '</span>';
    if (Object.prototype.hasOwnProperty.call(ILL, id)) return '<span class="vr-badge vr-ill" title="' + esc(tip(id)) + '" tabindex="0">illustrative shape (sculpted reference, not measured)</span>';
    return "";
  }
  function labelSuffix(id){ return BY[id] ? " (variant)" : Object.prototype.hasOwnProperty.call(ILL, id) ? " (illustrative)" : ""; }
  function groupOf(id){ return BY[id] || null; }
  function offset(id){ var e = Object.prototype.hasOwnProperty.call(ILL, id) ? ILL[id] : null; return e && Array.isArray(e.offset_mm) && e.offset_mm.length === 3 ? e.offset_mm.slice() : null; }

  /* ---- state against the load default ---- */
  function ids(){ return Object.keys(BY).filter(function(id){ return E && E.has(id); }); }
  function defHidden(id){ return !shownAtLoad(BY[id]); }
  function encode(){
    if (!E) return "";
    return ids().filter(function(id){ return E.isHidden(id) !== defHidden(id); }).map(function(id){ return (E.isHidden(id) ? "-" : "+") + id; }).join(",");
  }
  function decode(s, noCommit){
    if (typeof s !== "string") return false;
    if (!E){ pending = s; return false; }                                         /* a link opened at load: applied once the scene is attached */
    var want = {}; ids().forEach(function(id){ want[id] = defHidden(id); });
    if (s && s !== "=") s.split(",").forEach(function(t){ var id = t.slice(1); if (Object.prototype.hasOwnProperty.call(want, id)) want[id] = t.charAt(0) === "-"; });
    var hide = [], show = [];
    Object.keys(want).forEach(function(id){ if (E.isHidden(id) !== want[id]) (want[id] ? hide : show).push(id); });
    if (hide.length) E.setHidden(hide, true); if (show.length) E.setHidden(show, false);
    if (hide.length || show.length){ E.refresh(); if (!noCommit) E.commit(); }
    paint(); return true;
  }
  /* ---- forms of one group: which of its meshes are drawn ---- */
  function formsOf(k){
    var g = G[k], mine = (g.ids || []).filter(function(id){ return E && E.has(id); }), f = [];
    if (mine.length === 2){
      f.push({key:"both", label:"present on both sides", show:mine});
      mine.forEach(function(id){ var r = /_r$/.test(id); f.push({key:r ? "r" : "l", label:(r ? "right" : "left") + " side only", show:[id]}); });
    } else if (mine.length === 1) f.push({key:"one", label:"present", show:mine});
    f.push({key:"none", label:"absent (not drawn)", show:[]});
    return {ids:mine, forms:f};
  }
  function formNow(k){
    var o = formsOf(k), vis = o.ids.filter(function(id){ return !E.isHidden(id); });
    for (var i = 0; i < o.forms.length; i++){ var s = o.forms[i].show; if (s.length === vis.length && s.every(function(id){ return vis.indexOf(id) >= 0; })) return o.forms[i].key; }
    return "";
  }
  function choose(k, key){
    var o = formsOf(k), f = o.forms.filter(function(x){ return x.key === key; })[0]; if (!f) return;
    var hide = o.ids.filter(function(id){ return f.show.indexOf(id) < 0 && !E.isHidden(id); }), show = f.show.filter(function(id){ return E.isHidden(id); });
    if (hide.length) E.setHidden(hide, true); if (show.length) E.setHidden(show, false);
    E.refresh(); E.commit(); paint();
  }
  function setRegion(r, on){
    var t = ids().filter(function(id){ return r === "*" || G[BY[id]].region === r; }).filter(function(id){ return E.isHidden(id) === on; });
    if (t.length){ E.setHidden(t, !on); E.refresh(); E.commit(); }
    paint();
  }
  function regionState(r){
    var t = ids().filter(function(id){ return r === "*" || G[BY[id]].region === r; }); if (!t.length) return null;
    var v = t.filter(function(id){ return !E.isHidden(id); }).length;
    return v === t.length ? "on" : v ? "mixed" : "off";
  }
  /* ---- the switcher: "Variants of <structure>" ---- */
  function switcherHtml(k){
    var g = G[k]; if (!g || !E) return "";
    var o = formsOf(k), now = formNow(k), h = '<div class="vr-sw" data-vr-group="' + esc(k) + '"><div class="vr-sw-h">\u05d5\u05e8\u05d9\u05d0\u05e0\u05d8\u05d9\u05dd / Variants of ' + esc(g.name) + '</div>';
    h += '<div class="vr-src">present in ' + esc(pctText(g.present_pct)) + ' of people' + (g.range ? ' (' + esc(g.range) + ')' : '') + ' \u2014 ' + esc(g.source) + (g.doi ? ' \u00b7 doi ' + esc(g.doi) : '') + '</div>';
    o.forms.forEach(function(f){
      h += '<button type="button" class="vr-form' + (f.key === now ? ' on' : '') + '" data-vr-form="' + esc(f.key) + '" aria-pressed="' + (f.key === now) + '">' + esc(f.label) + '</button>';
    });
    (g.text_forms || []).forEach(function(t){
      h += '<div class="vr-txt">' + esc(t.name) + ' \u2014 ' + esc(pctText(t.pct)) + ' (' + esc(t.source) + (t.doi ? ', doi ' + esc(t.doi) : '') + ') <i>\u2014 no 3-D shape on this page</i></div>';
    });
    return h + '</div>';
  }
  function bindSwitcher(root){
    if (!root) return;
    Array.prototype.forEach.call(root.querySelectorAll(".vr-sw"), function(sw){
      var k = sw.getAttribute("data-vr-group");
      Array.prototype.forEach.call(sw.querySelectorAll(".vr-form"), function(b){ b.onclick = function(ev){ ev.stopPropagation(); choose(k, b.getAttribute("data-vr-form")); }; });
    });
  }
  function cardHtml(id){
    var b = badge(id); if (!b) return "";
    var k = BY[id];
    return '<div class="vr-card">' + b + (k ? switcherHtml(k) : '<div class="vr-src">' + esc(tip(id)) + '</div>') + '</div>';
  }
  function bindCard(root){ bindSwitcher(root); }
  /* the badge and a "Variants..." button (opens the switcher) right after a name element: the phone's quick card, the selected-name row */
  function decorate(host, id){
    if (!host || !host.parentNode) return;
    var old = host.parentNode.querySelector(":scope > .qc-vr"); if (old) old.parentNode.removeChild(old);
    var b = badge(id); if (!b) return;
    var w = document.createElement("span"); w.className = "qc-vr"; w.innerHTML = b;
    if (BY[id]){ var o = document.createElement("button"); o.type = "button"; o.className = "vr-open"; o.textContent = "\u05d5\u05e8\u05d9\u05d0\u05e0\u05d8\u05d9\u05dd / Variants\u2026";
      o.title = "Variants of " + G[BY[id]].name + ": choose the form drawn"; o.onclick = function(ev){ ev.stopPropagation(); openPanel(true, BY[id]); }; w.appendChild(o); }
    host.parentNode.insertBefore(w, host.nextSibling);
  }
  function decorateQuick(card, id){ if (card) decorate(card.querySelector(".qc-name"), id); }
  /* ---- the Variants panel: all / per region, each group with its forms, plus the text-only variants ---- */
  function paint(){
    if (btn){ var a = regionState("*"); btn.classList.toggle("on", !!panel && !panel.hidden); btn.setAttribute("aria-pressed", String(!!panel && !panel.hidden)); btn.title = "Anatomical variants (" + ids().length + " shapes): show all / by region, choose a form" + (a ? " \u2014 now " + a : ""); }
    if (!panel || panel.hidden || !E) return;
    var h = '<div class="vr-p-h"><b>\u05d5\u05e8\u05d9\u05d0\u05e0\u05d8\u05d9\u05dd / Variants</b><button type="button" class="vr-x" aria-label="Close">&times;</button></div>';
    h += '<p class="vr-src">Structures absent or different in part of the population. Rule: present in more than ' + THR + ' % of people \u2192 drawn at load with a badge; ' + THR + ' % or fewer \u2192 hidden at load.</p>';
    var a = regionState("*");
    h += '<label class="vr-row vr-all"><input type="checkbox" data-vr-reg="*"' + (a === "on" ? " checked" : "") + '> <span>\u05d4\u05e6\u05d2 \u05d0\u05ea \u05db\u05dc \u05d4\u05d5\u05e8\u05d9\u05d0\u05e0\u05d8\u05d9\u05dd / Show all variants</span></label>';
    RK.forEach(function(r){
      var gs = Object.keys(G).filter(function(k){ return G[k].region === r && formsOf(k).ids.length; }), ts = TXT.filter(function(t){ return t.region === r; });
      if (!gs.length && !ts.length) return;
      var st = regionState(r);
      h += '<div class="vr-reg" data-vr-region="' + r + '"><label class="vr-row"><input type="checkbox" data-vr-reg="' + r + '"' + (st === "on" ? " checked" : "") + (st ? "" : " disabled") + '> <span>' + esc(REG[r] || r) + '</span> <small>' + gs.length + ' with a shape, ' + ts.length + ' text only</small></label>';
      gs.forEach(function(k){ h += '<div class="vr-g' + (k === focusG ? ' vr-focus' : '') + '">' + switcherHtml(k) + '</div>'; });
      ts.forEach(function(t){ h += '<div class="vr-txt">' + esc(t.name) + ' \u2014 present in ' + esc(pctText(t.present_pct)) + ' of people (' + esc(t.source) + (t.doi ? ', doi ' + esc(t.doi) : '') + ') <i>\u2014 no 3-D shape on this page</i></div>'; });
      h += '</div>';
    });
    panel.innerHTML = h;
    Array.prototype.forEach.call(panel.querySelectorAll("input[data-vr-reg]"), function(cb){
      var r = cb.getAttribute("data-vr-reg"); if (regionState(r) === "mixed") cb.indeterminate = true;
      cb.onchange = function(){ setRegion(r, cb.checked); };
    });
    panel.querySelector(".vr-x").onclick = function(){ openPanel(false); };
    bindSwitcher(panel);
    if (focusG){ var f = panel.querySelector(".vr-focus"); if (f && f.scrollIntoView) try { f.scrollIntoView({block:"nearest"}); } catch (err){} }
  }
  function openPanel(on, k){
    if (!panel) return;
    focusG = k || null;
    panel.hidden = !on; paint();
  }
  function attach(e){
    E = e; if (!E) return;
    var tb = E.toolbar;
    panel = document.createElement("div"); panel.id = "vr-panel"; panel.hidden = true; panel.setAttribute("role", "dialog"); panel.setAttribute("aria-label", "Variants");
    document.body.appendChild(panel);
    if (tb){
      btn = document.createElement("button"); btn.type = "button"; btn.id = "t-variants"; btn.className = E.toolClass || "pill"; btn.textContent = "Variants";
      btn.onclick = function(){ openPanel(panel.hidden); };
      tb.appendChild(btn);      /* in the top-right group (#topright), which stays on screen at every size */
    }
    paint();
    if (pending != null){ var pv = pending; pending = null; decode(pv, true); }
  }
  return {hdAtLoad:hdAtLoad, offset:offset, badge:badge, tip:tip, labelSuffix:labelSuffix, groupOf:groupOf, cardHtml:cardHtml, bindCard:bindCard, decorateQuick:decorateQuick, decorate:decorate,
          attach:attach, encode:encode, decode:decode, openPanel:openPanel, choose:choose, setRegion:setRegion, regionState:regionState, formNow:formNow,
          paint:paint, isVariant:function(id){ return !!BY[id]; }, hiddenVariant:function(id){ return !!BY[id] && !shownAtLoad(BY[id]); },
          table:function(){ return JSON.parse(JSON.stringify(D || {})); }, threshold:THR};
})();
