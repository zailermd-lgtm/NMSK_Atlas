/* Learn (Q283): pick a muscle, one of its parts, a named muscle group or a motion (by text, or by clicking the model) and
   the page highlights it and fades everything else (the Q227/Q232 selection controller's own "highlight" / "fade" display
   states and fade-opacity setter, reused as-is), turns the camera to it (api.focus), rotates the figure a half or full turn
   either way (api.orbit, a plain camera azimuth step on each engine), and simulates its cited action by driving the Q241
   pose rig (api.pose().apply(), the rig's own joints and normal ranges of motion -- no second kinematics path).
   Everything shown is read from the page's nmsk-learn block, built by scripts/anatomy/q283/build_learn.py from the
   project's cited data: names, attachments, innervation and actions verbatim from data/muscles, the action -> joint
   derivation table data/anatomy/muscle_actions_q283.json (every row quotes its source) and the named groups table
   data/anatomy/muscle_groups_q283.json. A motion is animated only where a cited action maps onto a joint of the rig; any
   other case says why. One controller for both viewers; the engine is reached only through api (anatomyApi()). */
function NMSKLearn(api){
  "use strict";
  var $ = function(id){ return document.getElementById(id); };
  var STUB = {open:function(){}, openFor:function(){ return false; }, state:function(){ return {ready:false}; }};
  var D = null;
  try { var tb = $("nmsk-learn"); D = tb ? JSON.parse(tb.textContent) : null; } catch (err){ D = null; }
  var panel = $("ln-panel");
  if (!panel || !D || !D.m) return STUB;
  var M = D.m, recs = api.list(), btn = null;
  var SPINE = {lumbar:1, thoracic:1, cervical:1};

  /* ---------- Q284: moment arms computed from THIS page's meshes (scripts/anatomy/q284/build_moments.py), injected per page as a
     zlib-compressed nmsk-moments block; absent / empty on a page that was not built with it (then nothing is shown) ---------- */
  var MOM = null;
  (function loadMoments(){
    var el = $("nmsk-moments"); if (!el) return;
    var raw = null; try { raw = JSON.parse(el.textContent || "{}"); } catch (err){ return; }
    if (!raw || !raw.z || typeof DecompressionStream === "undefined") return;
    try {
      var bin = atob(raw.z), u8 = new Uint8Array(bin.length);
      for (var i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i);
      new Response(new Blob([u8]).stream().pipeThrough(new DecompressionStream("deflate"))).text()
        .then(function(t){ MOM = JSON.parse(t); reindex(); if (cur && cur.k === "m"){ renderMoments(cur); } })
        .catch(function(){ MOM = null; });
    } catch (err){ MOM = null; }
  })();

  function esc(s){ return String(s == null ? "" : s).replace(/[&<>"]/g, function(c){ return {"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;"}[c]; }); }
  function say(id, msg){ var e = $(id); if (e) e.textContent = msg || ""; }
  function cap(s){ s = String(s || ""); return s.charAt(0).toUpperCase() + s.slice(1); }
  function prettyBone(b){ return String(b || "").replace(/_(r|l)$/, "").replace(/_/g, " "); }

  /* ---------- page structure -> muscle / part ---------- */
  var CIX = {};
  Object.keys(M).forEach(function(b){ (M[b].cp || []).forEach(function(c){ (CIX[c.c] = CIX[c.c] || []).push([b, c.c]); }); });
  function hasPart(b, c){ return (M[b].cp || []).some(function(x){ return x.c === c; }); }
  function resolve(id){
    var s = String(id || "").replace(/^zan_/, "");
    if (M[s]) return {b:s, side:null, c:null};
    var mm = /^(.*?)_(r|l)(?:_(.+))?$/.exec(s); if (!mm) return null;
    var b = mm[1], side = mm[2], rest = mm[3] || null, b2 = b.replace(/_muscle$/, "");     // Z-Anatomy names: 'iliacus_muscle', 'tibialis_posterior_muscle'
    if (!M[b] && M[b2]) b = b2;
    if (M[b]){
      if (rest && hasPart(b, rest)) return {b:b, side:side, c:rest};
      if (rest && /tendon|fascia|bursa|branch|sheath|aponeur/.test(rest)) return null;
      return {b:b, side:side, c:null};
    }
    var hit = CIX[b] || CIX[b2];
    if (hit && hit.length === 1 && !rest) return {b:hit[0][0], side:side, c:hit[0][1]};
    /* Q293: '<muscle>_<part>_<side>' (e.g. the rule-based 'rectus_femoris_reflected_head_r') */
    if (!rest){ var mk = Object.keys(M).filter(function(k){ return b.indexOf(k + "_") === 0 && hasPart(k, b.slice(k.length + 1)); })[0]; if (mk) return {b:mk, side:side, c:b.slice(mk.length + 1)}; }
    return null;
  }
  var IDX = [], BYB = {};
  recs.forEach(function(r){
    if (r.cat && r.cat !== "muscle") return;
    var x = resolve(r.id); if (!x) return;
    IDX[r.i] = x; (BYB[x.b] = BYB[x.b] || []).push(r);
  });
  /* Q284: a page structure the name rule above cannot place (e.g. Z-Anatomy 'clavicular_part_of_deltoid_muscle_r') but that the moment-arm
     build resolved with the same rule plus a containment fallback (scripts/anatomy/q284/build_moments.py resolve()) joins its muscle here */
  function reindex(){
    if (!MOM || !MOM.s) return;
    recs.forEach(function(r){
      if (IDX[r.i] || (r.cat && r.cat !== "muscle")) return;
      var s = MOM.s[r.id]; if (!s || !s.b || !M[s.b]) return;
      var x = {b:s.b, side:(s.side === "r" || s.side === "l") ? s.side : null, c:(s.c && hasPart(s.b, s.c)) ? s.c : null};
      IDX[r.i] = x; (BYB[x.b] = BYB[x.b] || []).push(r);
    });
  }
  function recsFor(b, side, c){
    var all = (BYB[b] || []).filter(function(r){ var x = IDX[r.i]; return !side || !x.side || x.side === side; });
    if (!c) return all;
    var part = all.filter(function(r){ return IDX[r.i].c === c; });
    return part.length ? part : all;
  }
  function sidesOf(b){ var s = {}; (BYB[b] || []).forEach(function(r){ s[IDX[r.i].side || "m"] = 1; }); return Object.keys(s).sort(function(a, z){ return a === "r" ? -1 : z === "r" ? 1 : 0; }); }

  /* ---------- motion labels ---------- */
  var JN = {hip:"Hip", knee:"Knee", ankle:"Ankle", subtalar:"Foot (subtalar)", shoulder:"Shoulder", elbow:"Elbow", forearm:"Forearm", wrist:"Wrist",
            thumb_cmc:"Thumb CMC", thumb_mcp:"Thumb MCP", thumb_ip:"Thumb IP", t1_mtp:"Great toe MTP", t1_ip:"Great toe IP",
            lumbar:"Lumbar spine", thoracic:"Thoracic spine", cervical:"Head and neck"};
  var DN = {flex:["flexion", "extension"], abd:["abduction", "adduction"], rot:["internal rotation", "external rotation"], sup:["supination", "pronation"],
            dev:["radial deviation", "ulnar deviation"], dp:["dorsiflexion", "plantarflexion"], inv:["inversion", "eversion"]};
  function jointName(js){
    var j0 = js[0], m = /^([ft])(\d)_(mcp|pip|dip|mtp)$/.exec(j0);
    if (!m || JN[j0]) return JN[j0] || j0;
    var digits = js.map(function(j){ return +j.charAt(1); }), dtxt = digits.length > 1 && digits[digits.length - 1] - digits[0] === digits.length - 1 ? digits[0] + "-" + digits[digits.length - 1] : digits.join(", ");
    return (m[1] === "f" ? "Finger " : "Toe ") + m[3].toUpperCase() + " (digit" + (digits.length > 1 ? "s " : " ") + dtxt + ")";
  }
  function mvLabel(mv){
    var js = Array.isArray(mv[0]) ? mv[0] : [mv[0]], k = mv[1], pos = mv[2] > 0, w;
    if (SPINE[js[0]] && k === "lat") w = pos ? "lateral flexion to its own side" : "lateral flexion to the other side";
    else if (SPINE[js[0]] && k === "rot") w = pos ? "rotation to its own side" : "rotation to the other side";
    else if (js[0] === "thumb_cmc" && k === "abd") w = pos ? "palmar abduction" : "adduction";
    else w = (DN[k] || [k + " +", k + " -"])[pos ? 0 : 1];
    return jointName(js) + " " + w;
  }
  function mvKey(mv){ return (Array.isArray(mv[0]) ? mv[0].join(",") : mv[0]) + "|" + mv[1] + "|" + mv[2]; }
  function rowLabel(row){ return cap(row.mv.map(mvLabel).join(" + ").toLowerCase()); }
  /* motions (for "hip flexion"-style searches): every distinct mapped motion and the muscles whose cited actions include it */
  var MOT = {};
  Object.keys(M).forEach(function(b){
    (M[b].mv || []).forEach(function(row){ row.mv.forEach(function(mv){ var k = mvKey(mv); (MOT[k] = MOT[k] || {mv:mv, label:mvLabel(mv), b:{}}).b[b] = 1; }); });
  });

  /* ---------- state ---------- */
  var cur = null, lastSid = null, poll = 0, anim = null, rot = null;
  function opac(){ return (+$("ln-op").value || 0) / 100; }

  /* ---------- search ---------- */
  function renderSearch(){
    var q = $("ln-q").value.trim().toLowerCase(), box = $("ln-res"), out = [];
    box.innerHTML = "";
    if (!q) return;
    Object.keys(BYB).forEach(function(b){
      var m = M[b], hay = (m.n + " " + m.ta + " " + b.replace(/_/g, " ")).toLowerCase();
      if (hay.indexOf(q) >= 0) sidesOf(b).forEach(function(s){ out.push({k:"m", b:b, side:s === "m" ? null : s, c:null, t:m.n + (s !== "m" ? " (" + s + ")" : ""), kind:"muscle"}); });
      (m.cp || []).forEach(function(c){
        if (c.n.toLowerCase().indexOf(q) >= 0 && hay.indexOf(q) < 0) sidesOf(b).forEach(function(s){ out.push({k:"m", b:b, side:s === "m" ? null : s, c:c.c, t:c.n + " -- part of " + m.n + (s !== "m" ? " (" + s + ")" : ""), kind:"part"}); });
      });
    });
    (D.groups || []).forEach(function(g){
      if ((g.name + " " + (g.ta || "") + " " + g.id.replace(/_/g, " ")).toLowerCase().indexOf(q) >= 0 && g.members.some(function(b){ return BYB[b]; }))
        out.push({k:"g", g:g, t:g.name, kind:"group"});
    });
    Object.keys(MOT).forEach(function(k){
      var mo = MOT[k], present = Object.keys(mo.b).filter(function(b){ return BYB[b]; });
      if (present.length && mo.label.toLowerCase().indexOf(q) >= 0) out.push({k:"f", key:k, t:mo.label + " -- muscles with this cited action", kind:"motion"});
    });
    if (!out.length){ box.innerHTML = '<p class="ln-hint">Nothing on this page matches.</p>'; return; }
    out.slice(0, 30).forEach(function(it){
      var b = document.createElement("button"); b.type = "button";
      b.innerHTML = esc(it.t) + '<span class="ln-kind">' + esc(it.kind) + "</span>";
      b.onclick = function(){ choose(it); };
      box.appendChild(b);
    });
  }

  /* ---------- highlight + camera ---------- */
  /* Q463 (walk-through F4): Learn no longer marks its structures in the user's selection (that replaced what the user had selected and
     faded, and raised the Q441 "N selected" question). Where the engine offers api.learnTint, Learn paints its own TEMPORARY highlight --
     its structures in the Learn colour, the rest dimmed to the "Others" level -- display only, never saved or undone, cleared when Learn
     closes; the user's selection, fade and hide are untouched before, during and after. An engine without it (the own engine) keeps the
     old behaviour. */
  var LCOL = [0.18, 0.80, 0.44], lnIdx = null;          /* one array (the engine's draw runs compare by reference); green: not the selection's light blue, not Play's orange */
  function lnPaint(){ if (api.learnTint) try { api.learnTint(lnIdx && lnIdx.length ? lnIdx : null, LCOL, opac()); } catch (err){} }
  function lnClear(){ lnIdx = null; if (api.learnTint) try { api.learnTint(null); } catch (err){} }
  function highlight(list, quiet){
    var sel = api.selection ? api.selection() : null;
    if (!list.length){ lnClear(); say("ln-msg", "Not modelled on this page."); return 0; }
    if (api.learnTint){ lnIdx = []; list.forEach(function(r){ if (lnIdx.indexOf(r.i) < 0) lnIdx.push(r.i); }); lnPaint(); }
    else if (sel && sel.markIds && sel.setGroup){
      var ids = []; list.forEach(function(r){ if (ids.indexOf(r.id) < 0) ids.push(r.id); });
      sel.markIds(ids, true, true, true);
      sel.setGroup("sel", "hl", true); sel.setGroup("oth", "fade", true);
      if (sel.setFade) sel.setFade(opac(), true);
    } else if (!quiet) say("ln-msg", "This page has no selection controller: nothing can be highlighted.");
    var lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9];
    list.forEach(function(r){ for (var k = 0; k < 3; k++){ lo[k] = Math.min(lo[k], r.bmin[k]); hi[k] = Math.max(hi[k], r.bmax[k]); } });
    var mid = [0, 1, 2].map(function(k){ return (lo[k] + hi[k]) / 2; }), ext = Math.hypot(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]);
    if (api.focus) api.focus(mid, Math.max(160, ext * 1.6));
    return list.length;
  }

  /* ---------- choosing ---------- */
  function choose(it){
    stopAnim();
    $("ln-res").innerHTML = "";
    cur = it;
    $("ln-card").hidden = false;
    var list;
    if (it.k === "m"){ $("ln-q").value = M[it.b].n; list = recsFor(it.b, it.side, it.c); }
    else if (it.k === "g"){ $("ln-q").value = it.g.name; list = []; it.g.members.forEach(function(b){ list = list.concat(recsFor(b, null, null)); }); }
    else { var mo = MOT[it.key]; $("ln-q").value = mo.label; list = []; Object.keys(mo.b).forEach(function(b){ list = list.concat(recsFor(b, null, null)); }); }
    var n = highlight(list);
    say("ln-msg", n ? n + " structure" + (n === 1 ? "" : "s") + " highlighted, everything else at " + Math.round(opac() * 100) + " %" + (api.learnTint ? " (Learn's own view: your selection is unchanged)." : ".") : "Not modelled on this page.");
    render();
  }
  function choosePart(c){ choose({k:"m", b:cur.b, side:cur.side, c:c}); }

  /* ---------- the card ---------- */
  function render(){
    var it = cur, title = $("ln-title"), parts = $("ln-parts"), info = $("ln-info");
    parts.innerHTML = ""; $("ln-acts").innerHTML = ""; say("ln-act-msg", "");
    $("ln-ma-wrap").hidden = true; $("ln-ma").innerHTML = ""; $("ln-sec-l").hidden = true;
    if (it.k === "m"){
      var m = M[it.b], part = it.c ? (m.cp || []).filter(function(x){ return x.c === it.c; })[0] : null;
      title.innerHTML = esc(part ? part.n : m.n) + (it.side ? " <small>(" + esc(it.side) + ")</small>" : "") + (part ? " <small>part of " + esc(m.n) + "</small>" : m.ta ? " <small>" + esc(m.ta) + "</small>" : "");
      if ((m.cp || []).length){
        var all = document.createElement("button"); all.type = "button"; all.textContent = "Whole muscle"; all.setAttribute("aria-pressed", String(!it.c)); all.onclick = function(){ choosePart(null); }; parts.appendChild(all);
        m.cp.forEach(function(c){ var b = document.createElement("button"); b.type = "button"; b.textContent = c.n; b.setAttribute("aria-pressed", String(it.c === c.c)); b.onclick = function(){ choosePart(c.c); }; parts.appendChild(b); });
      }
      renderActsMuscle(m, it); info.innerHTML = infoMuscle(m, part, it.b);
      renderMoments(it);
    } else if (it.k === "g"){
      title.innerHTML = esc(it.g.name) + (it.g.ta ? " <small>" + esc(it.g.ta) + "</small>" : "");
      it.g.members.forEach(function(b){
        if (!BYB[b]) return;
        var x = document.createElement("button"); x.type = "button"; x.textContent = M[b].n; x.onclick = function(){ var s = sidesOf(b)[0]; choose({k:"m", b:b, side:s === "m" ? null : s, c:null}); }; parts.appendChild(x);
      });
      renderActsSet(it.g.members); info.innerHTML = infoGroup(it.g);
    } else {
      var mo = MOT[it.key];
      title.textContent = mo.label;
      Object.keys(mo.b).forEach(function(b){ if (!BYB[b]) return; var x = document.createElement("button"); x.type = "button"; x.textContent = M[b].n; x.onclick = function(){ var s = sidesOf(b)[0]; choose({k:"m", b:b, side:s === "m" ? null : s, c:null}); }; parts.appendChild(x); });
      renderActsList([{label:mo.label, mv:[mo.mv], quotes:Object.keys(mo.b).map(function(b){ return M[b].n; })}], "r");
      info.innerHTML = '<p>Every muscle on this page whose cited action (data/muscles, quoted in data/anatomy/muscle_actions_q283.json) includes <b>' + esc(mo.label.toLowerCase()) + "</b>. Pick one above for its own card.</p>";
    }
  }
  function partName(m, c){ var p = (m.cp || []).filter(function(x){ return x.c === c; })[0]; return p ? p.n : c; }
  function renderActsMuscle(m, it){
    var rows = (m.mv || []).filter(function(r){ return !it.c || !r.c || r.c === it.c; }), side = it.side || "r", box = $("ln-acts");
    if (!rows.length){
      box.innerHTML = '<p class="ln-hint">No motion to simulate: ' + esc((D.none_reasons || {})[m.nr] || "no cited action maps onto a joint of the pose rig") + ".</p>";
    } else {
      var items = rows.map(function(r){
        var cite = r.src && r.src.indexOf("cite:") === 0 ? (D.cites || {})[r.src.slice(5)] : null;
        return {label:rowLabel(r) + (r.c ? " -- " + partName(m, r.c) : ""), mv:r.mv, back:!!r.back, quote:r.q, note:r.note, cite:cite};
      });
      /* Q293: the whole muscle's "All together" includes its parts' rows too (biceps long head -> shoulder; a two-joint muscle moves both
         joints at once); a dof its rows pull in opposite directions is still dropped by merge() (e.g. anterior vs posterior deltoid) */
      var whole = rows.filter(function(r){ return !it.c || !r.c || r.c === it.c; });
      if (whole.length > 1) items.unshift({label:"All together" + (it.c ? " (" + partName(m, it.c) + ")" : ""), mv:merge(whole), all:true});
      renderActsList(items, side);
    }
    (m.na || []).forEach(function(x){
      if (it.c && x.c && x.c !== it.c) return;
      var p = document.createElement("p"); p.className = "ln-na";
      p.textContent = "Not animated" + (x.c ? " for " + partName(m, x.c) : "") + ": " + x.what + ". " + x.why;
      box.appendChild(p);
    });
  }
  function merge(rows){
    var seen = {}, out = [];
    rows.forEach(function(r){ r.mv.forEach(function(mv){
      var k = (Array.isArray(mv[0]) ? mv[0].join(",") : mv[0]) + "|" + mv[1];
      if (seen[k] === undefined){ seen[k] = mv[2]; out.push(mv); } else if (seen[k] !== mv[2]) out = out.filter(function(x){ return (Array.isArray(x[0]) ? x[0].join(",") : x[0]) + "|" + x[1] !== k; });
    }); });
    return out;
  }
  function renderActsSet(members){
    var agg = {}, order = [];
    members.forEach(function(b){ if (!BYB[b]) return; (M[b].mv || []).forEach(function(r){ r.mv.forEach(function(mv){ var k = mvKey(mv); if (!agg[k]){ agg[k] = {mv:mv, b:[]}; order.push(k); } if (agg[k].b.indexOf(M[b].n) < 0) agg[k].b.push(M[b].n); }); }); });
    if (!order.length){ $("ln-acts").innerHTML = '<p class="ln-hint">None of these muscles has a cited action that maps onto a joint of the pose rig.</p>'; return; }
    order.sort(function(a, z){ return agg[z].b.length - agg[a].b.length; });
    renderActsList(order.map(function(k){ return {label:mvLabel(agg[k].mv) + " -- " + agg[k].b.length + " muscle" + (agg[k].b.length === 1 ? "" : "s"), mv:[agg[k].mv], quotes:agg[k].b}; }), "r");
  }
  function renderActsList(items, side){
    var box = $("ln-acts");
    items.forEach(function(it, i){
      var w = document.createElement("div"); w.className = "ln-act";
      var b = document.createElement("button"); b.type = "button"; b.textContent = "▶ " + it.label; b.dataset.i = i;
      b.onclick = function(){ if (anim && anim.btn === b){ stopAnim(); return; } simulate(it.mv, side, it.back, b); };
      w.appendChild(b);
      if (it.quote){ var q = document.createElement("q"); q.textContent = it.quote + (it.cite ? " -- " + it.cite.citation + (it.cite.doi ? ", doi:" + it.cite.doi : "") : ""); w.appendChild(q); }
      if (it.quotes){ var qs = document.createElement("span"); qs.className = "ln-why"; qs.textContent = it.quotes.join(", "); w.appendChild(qs); }
      if (it.note){ var n = document.createElement("span"); n.className = "ln-why"; n.textContent = it.note; w.appendChild(n); }
      box.appendChild(w);
    });
    if (cur.k !== "m"){ var p = document.createElement("p"); p.className = "ln-hint"; p.textContent = "Shown on the right side."; box.appendChild(p); }
  }
  function infoMuscle(m, part, b){
    var h = "<dl>";
    if (m.ta) h += "<dt>Latin</dt><dd>" + esc(m.ta) + "</dd>";
    if (m.o && (m.o[0] || m.o[1])) h += "<dt>Origin</dt><dd>" + esc([prettyBone(m.o[0]), m.o[1]].filter(Boolean).join(": ")) + "</dd>";
    /* Q293: every head / origin (data/anatomy/muscle_heads_q293.json); whether THIS page draws it as a structure of its own */
    if ((m.hd || []).length){
      var own = {}, flat = function(t){ return String(t || "").replace(/[_-]/g, ""); };
      (BYB[b] || []).forEach(function(r){ var x = IDX[r.i]; if (x && x.c) own[x.c] = r;
        m.hd.forEach(function(hh){ if (!own[hh.c] && flat(r.id).replace(flat(b), "").indexOf(flat(hh.c)) >= 0) own[hh.c] = r; }); });
      h += "<dt>Heads (" + m.hd.length + ")</dt><dd><ul class=\"ln-heads\">" + m.hd.map(function(x){
        var r = own[x.c], rule = r && /rule-based/i.test(r.name || "");
        return "<li data-head=\"" + esc(x.c) + "\"><b>" + esc(x.n) + "</b>: " + esc(x.o) + ' <span class="ln-flag">' +
               (r ? (rule ? "own mesh on this page, RULE-BASED (badged on its card)" : "own mesh on this page") : "part of the muscle's mesh on this page") + "</span></li>";
      }).join("") + "</ul>" + (m.hv ? '<span class="ln-flag">' + esc(m.hv) + "</span>" : "") + "</dd>";
    }
    if (m["in"] && (m["in"][0] || m["in"][1])) h += "<dt>Insertion</dt><dd>" + esc([prettyBone(m["in"][0]), m["in"][1]].filter(Boolean).join(": ")) + "</dd>";
    if ((m.nv || []).length || m.rt) h += "<dt>Nerve</dt><dd>" + esc((m.nv || []).join(", ")) + (m.rt ? " (" + esc(m.rt) + ")" : "") + "</dd>";
    if (part){ h += "<dt>This part</dt><dd>" + esc(part.f || "") + (part.i ? "<br><i>Nerve:</i> " + esc(part.i) : "") + "</dd>"; }
    h += "</dl>";
    if ((m.a || []).length) h += "<b>Actions</b><ul>" + m.a.map(function(a){ return "<li>" + esc(a) + "</li>"; }).join("") + "</ul>";
    var cites = {}; (m.mv || []).forEach(function(r){ if (r.src && r.src.indexOf("cite:") === 0) cites[r.src.slice(5)] = 1; });
    h += '<p class="ln-src">Source: ' + esc(NMSKHuman.text(m.s || "this atlas's muscle records")) + Object.keys(cites).map(function(k){ var c = (D.cites || {})[k]; return c ? "; " + esc(c.citation) + (c.doi ? ", doi:" + esc(c.doi) : "") : ""; }).join("") + "</p>";
    return h;
  }
  /* ---------- Q284: the computed moment arms of the structures on the card ---------- */
  var MAW = {flex:["flex", "ext"], abd:["abd", "add"], rot:["int rot", "ext rot"], sup:["sup", "pron"], dev:["rad dev", "uln dev"], dp:["dorsi", "plantar"], inv:["inv", "ev"]};
  var MAW_SPINE = {flex:["flex", "ext"], lat:["lat flex R", "lat flex L"], rot:["rot R", "rot L"]};
  function jointLabel(jid){
    var m = /^(.*)_(r|l)$/.exec(jid), base = m ? m[1] : jid, side = m ? (m[2] === "r" ? " (right)" : " (left)") : "";
    return jointName([base]) + side;
  }
  function momentsFor(it){
    if (!MOM || !MOM.s || !it || it.k !== "m") return [];
    var out = [], seen = {};
    recsFor(it.b, it.side, it.c).forEach(function(r){ var s = MOM.s[r.id]; if (s && !seen[r.id]){ seen[r.id] = 1; out.push({rec:r, s:s}); } });
    return out;
  }
  function fmt(v){ var a = Math.abs(v); return a >= 9.95 ? a.toFixed(0) : a.toFixed(1); }
  function cell(v, k, spine){
    var w = (spine ? MAW_SPINE : MAW)[k] || [k + "+", k + "-"];
    if (Math.abs(v) < 0.5) return '<td title="' + v + ' mm">0</td>';
    return '<td class="' + (v > 0 ? "ln-v-pos" : "ln-v-neg") + '" title="' + (v > 0 ? "+" : "") + v + ' mm">' + fmt(v) + " " + esc(w[v > 0 ? 0 : 1]) + "</td>";
  }
  function renderMoments(it){
    var box = $("ln-ma"), wrap = $("ln-ma-wrap"), list = momentsFor(it);
    box.innerHTML = "";
    if (!list.length){ wrap.hidden = true; $("ln-sec-l").hidden = true; return; }
    wrap.hidden = false;
    var anyJ = false;
    var h = '<span class="ln-badge">Computed from this body\'s geometry (moment arm, mm) -- not a textbook statement. ' + esc((MOM.method && MOM.method.text) || "") + "</span>";
    list.forEach(function(x){
      var s = x.s, js = Object.keys(s.j || {});
      if (list.length > 1 || (s.c && !it.c)) h += "<h4>" + esc(x.rec.name || x.rec.id) + "</h4>";
      js.forEach(function(jid){
        anyJ = true;
        var e = s.j[jid], dofs = e[0], angs = e[2], r = e[3], spine = !!SPINE[jid];
        var head = spine ? "per degree of regional motion" : (e[1] ? jointName([jid.replace(/_(r|l)$/, "")]) + " " + ((DN[e[1]] || [e[1]])[0]) + " " + angs.map(function(a){ return a + "°"; }).join(" / ") : "");
        h += "<table><tr><th>" + esc(jointLabel(jid)) + "</th>" + angs.map(function(a){ return "<th>" + (spine ? "" : esc(a + "°")) + "</th>"; }).join("") + "</tr>";
        dofs.forEach(function(k){ h += "<tr><td>" + esc(k) + "</td>" + (r[k] || []).map(function(v){ return cell(v, k, spine); }).join("") + "</tr>"; });
        h += "</table>";
        if (head && !spine) h += '<div class="ln-flag">columns: ' + esc(head) + "; the joint's other motions at 0" + (s.w && s.w[jid] ? "; wrap radius " + s.w[jid] + " mm (where this muscle sits over the joint at rest)" : "") + "</div>";
        if (s.lo && s.lo[jid] != null) h += '<div class="ln-flag">the path stops touching the hip wrap at ' + s.lo[jid] + "° of flexion</div>";
      });
      Object.keys(s.x || {}).forEach(function(jid){ h += '<div class="ln-flag">' + esc(jointLabel(jid)) + ": " + esc(s.x[jid]) + "</div>"; });
      (s.cv || []).forEach(function(c){
        h += '<div class="ln-chk-l">Cited action <b>' + esc(c[4]) + "</b> (" + esc(jointLabel(c[0])) + " " + esc(c[1]) + "): computed sign <b>" + esc(c[3]) + "</b></div>";
      });
      (s.lv || []).forEach(function(l){
        var ref = (MOM.lit || {})[l[0]] || {};
        h += '<div class="ln-chk-l">Literature (' + esc(jointLabel(l[1])) + " " + esc(l[2]) + "): <b>" + esc(l[3]) + "</b> -- " + esc(l[4]) +
             "<q>" + esc(ref.quote || "") + "</q>" + '<span class="ln-flag">' + esc(ref.cite || "") + (ref.doi ? ' <a href="https://doi.org/' + esc(ref.doi) + '" target="_blank" rel="noopener">doi:' + esc(ref.doi) + "</a>" : "") + (ref.note ? " -- " + esc(ref.note) : "") + "</span></div>";
      });
      (s.f || []).forEach(function(f){ h += '<div class="ln-flag">Note: ' + esc(f) + "</div>"; });
    });
    if (!anyJ) h += '<p class="ln-hint">This structure\'s path on this body crosses no joint of the pose rig, so no moment arm is computed.</p>';
    box.innerHTML = h;
    $("ln-sec-l").hidden = !anyJ;
  }
  /* secondary components for a primary motion of joint jid / dof k0: r_k / r_k0 of the card's structures, interpolated at the primary angle */
  function secondaryFor(jid, k0, sign){
    var list = momentsFor(cur), rows = [];
    list.forEach(function(x){ var e = x.s.j && x.s.j[jid]; if (e && e[1] === k0) rows.push(e); });
    if (!rows.length) return null;
    var angs = rows[0][2], dofs = rows[0][0];
    function sumAt(k, a){
      var tot = 0;
      rows.forEach(function(e){
        var v = e[3][k] || [], A = e[2];
        if (a <= A[0]) tot += v[0]; else if (a >= A[A.length - 1]) tot += v[v.length - 1];
        else for (var i = 0; i < A.length - 1; i++) if (a >= A[i] && a <= A[i + 1]){ var t = (a - A[i]) / (A[i + 1] - A[i]); tot += v[i] + t * (v[i + 1] - v[i]); break; }
      });
      return tot;
    }
    var p0 = sumAt(k0, 0);
    if (!(p0 * sign > 0)) return {bad:true};          // computed primary sign disagrees with the cited motion: no secondary added
    return {dofs:dofs.filter(function(k){ return k !== k0; }), ratio:function(k, a){ var p = sumAt(k0, a); return Math.abs(p) < 0.5 ? 0 : sumAt(k, a) / p; }};
  }

  function infoGroup(g){
    var h = "<p><b>Members</b>: " + g.members.map(function(b){ return esc(M[b] ? M[b].n : b) + (BYB[b] ? "" : " <i>(not modelled on this page)</i>"); }).join(", ") + "</p>";
    return h + '<p class="ln-src">Source: ' + esc(D.groups_source || "") + "</p>";
  }

  /* ---------- simulate: drive the Q241 pose rig ---------- */
  var STEP = 350, MIN_EXC = 30;      // MIN_EXC: below this many degrees (or 35 % of the range) of room in the cited direction the joint gets a start position (Q293)
  function ease(t){ return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2; }
  /* Q462: while an action plays, the page-wide undo records nothing (every frame is a pose change); the pose is put back at the end, so
     the history reads the same before and after (NMSKHistory.hold, optional: an older history simply records as before) */
  function histHold(on){ try { var H = window.NMSKHistory; if (H && H.hold) H.hold(on); } catch (err){} }
  function stopAnim(){
    if (!anim) return;
    var a = anim; anim = null; cancelAnimationFrame(a.raf);
    if (a.btn) a.btn.classList.remove("ln-on");
    try { if (a.wasRest && a.pc.reset) a.pc.reset(); else a.pc.apply(a.p0); } catch (err){}
    histHold(false);
    if (a.opt && a.opt.onEnd) try { a.opt.onEnd("stop"); } catch (err){}
  }
  /* opt (Q462, all optional): speed() -> factor, paused() -> bool, repeat() -> bool (loop the cycle until stopped), onFrame(phase, tracks, t),
     onEnd("done" | "stop") */
  function simulate(mvs, side, back, button, opt){
    stopAnim();
    opt = opt || {};
    var pc = api.pose ? api.pose() : null;
    if (!pc || !pc.ready || !pc.ready()){ say("ln-act-msg", "The pose rig of this page is not ready (or the page has none)."); return false; }
    var rig = pc.rig(), p0 = pc.pose(), tracks = [], missing = [];
    mvs.forEach(function(mv){
      (Array.isArray(mv[0]) ? mv[0] : [mv[0]]).forEach(function(jn){
        var spine = !!SPINE[jn], sign = mv[2], id, d, x, v0, holder;
        if (spine && mv[3] && side === "l") sign = -sign;
        if (spine){
          var rg = rig.regions.filter(function(r){ return r.id === jn; })[0]; if (!rg){ missing.push(jn); return; }
          x = rg.dof.map(function(q){ return q.k; }).indexOf(mv[1]); if (x < 0){ missing.push(jn); return; }
          d = rg.dof[x]; v0 = p0.r[jn][x]; holder = ["r", jn, x];
        } else {
          id = jn + "_" + (side || "r");
          var jj = rig.joints.filter(function(j){ return j.id === id; })[0]; if (!jj || jj.driven){ missing.push(id); return; }
          x = jj.dof.map(function(q){ return q.k; }).indexOf(mv[1]); if (x < 0){ missing.push(id); return; }
          d = jj.dof[x]; v0 = p0.j[id][x]; holder = ["j", id, x];
        }
        /* Q293: a joint already at (or near) the end of its range in the direction of the action -- e.g. knee extension from the
           extended knee of the model pose -- is first SET (not animated) to a start position on the other side, so the action itself
           is one monotonic movement in the cited direction. Before Q293 that pre-position was animated (600 ms) while the other joints
           waited: rectus femoris therefore visibly FLEXED the knee first, then extended it (owner report Q293). */
        var lim = sign > 0 ? d.hi : d.lo, opp = sign > 0 ? d.lo : d.hi, from = v0, to, span = d.hi - d.lo, pre = false;
        if (back){ from = v0 + 0.6 * (opp - v0); to = v0; pre = true; }
        else if (Math.abs(lim - v0) < Math.min(MIN_EXC, 0.35 * span)){ from = lim - sign * Math.min(0.45 * span, 60); to = lim; pre = true; }
        else to = v0 + 0.7 * (lim - v0);
        tracks.push({h:holder, v0:v0, from:from, to:to, sg:sign, pre:pre, lab:(spine ? jn : id), k:mv[1]});
      });
    });
    if (!tracks.length){ say("ln-act-msg", "This page's pose rig has no " + missing.join(", ") + " joint: nothing to animate here."); return false; }
    /* Q284: optional secondary components -- every other dof of the same joint follows the primary one at the rate r_k / r_k0 of this
       body's computed moment arms (interpolated at the current primary angle), within the rig's range of motion */
    var extra = [], secNote = [];
    if ($("ln-sec") && $("ln-sec").checked && cur && cur.k === "m"){
      tracks.forEach(function(tr){
        if (tr.h[0] !== "j") return;
        var jid = tr.h[1], jj = rig.joints.filter(function(j){ return j.id === jid; })[0]; if (!jj) return;
        var k0 = jj.dof[tr.h[2]].k, sf = secondaryFor(jid, k0, tr.sg);
        if (!sf) return;
        if (sf.bad){ secNote.push(jointLabel(jid) + ": the computed " + k0 + " moment arm has the opposite sign to the cited motion, no secondary component added"); return; }
        var lo = Math.floor(Math.min(tr.from, tr.to, tr.v0)), hi = Math.ceil(Math.max(tr.from, tr.to, tr.v0));
        sf.dofs.forEach(function(k){
          var xk = jj.dof.map(function(q){ return q.k; }).indexOf(k); if (xk < 0) return;
          var I = [], acc = 0;
          for (var a = lo; a <= hi; a++){ I.push(acc); acc += sf.ratio(k, a + 0.5); }
          var integ = function(p){ var f = Math.max(0, Math.min(I.length - 1.000001, p - lo)), i0 = Math.floor(f); return I[i0] + (f - i0) * ((I[i0 + 1] !== undefined ? I[i0 + 1] : I[i0]) - I[i0]); };
          var d2 = jj.dof[xk], base = p0.j[jid][xk], off = integ(tr.v0);
          extra.push({h:["j", jid, xk], prim:tr, f:function(p){ return Math.max(d2.lo, Math.min(d2.hi, base + integ(p) - off)); }});
          secNote.push(jointLabel(jid) + " " + k + " x" + sf.ratio(k, 0).toFixed(2) + " per degree of " + k0 + " at 0°");
        });
      });
    }
    /* phases: A = hold the start position (set at once, no movement), B = the action: EVERY joint of the muscle moves at the same time
       from its start to its target (a two-joint muscle is never played as a sequence), H = hold, C = release back to the model pose;
       (a pre-positioned joint is released to the model pose, not back to its start position) */
    var preT = tracks.filter(function(t){ return t.pre; });
    var A = preT.length ? 700 : 0, B = 1500, H = 500, C = 1200, T = A + B + H + C, wasRest = pc.isRest ? pc.isRest() : false;
    var vt = 0, last = performance.now();      // virtual clock: a slow frame (software rendering, a weak phone) advances it by at most STEP, so every phase is shown
    anim = {pc:pc, p0:p0, btn:button || null, raf:0, tracks:tracks, opt:opt, wasRest:wasRest, T:T, cycles:0};
    histHold(true);
    if (button) button.classList.add("ln-on");
    anim.extra = extra;
    say("ln-act-msg", (preT.length ? "Start position (set, not part of the action): " + preT.map(function(t){ return jointLabel(t.lab) + " " + t.k + " " + Math.round(t.from) + "°"; }).join(", ") + ". " : "") +
        "Simulating within the rig's normal range of motion (kinematic preview, soft tissue follows by skinning)" + (missing.length ? "; not on this page's rig: " + missing.join(", ") : "") +
        (secNote.length ? ". With the computed secondary components (this body's moment arms): " + secNote.join("; ") : "") + ".");
    function at(tr, t){
      if (t < A) return tr.from;
      t -= A; if (t < B) return tr.from + (tr.to - tr.from) * ease(t / B);
      t -= B; if (t < H) return tr.to;
      t -= H; return tr.to + (tr.v0 - tr.to) * ease(Math.min(1, t / C));      // release (passive return to the model pose)
    }
    function frame(now){
      if (!anim || anim.tracks !== tracks) return;
      var dt = Math.min(STEP, Math.max(0, now - last)); last = now;
      if (!(opt.paused && opt.paused())) vt += dt * Math.max(0.1, Math.min(4, (opt.speed && +opt.speed()) || 1));
      var t = vt, d = JSON.parse(JSON.stringify(p0));
      anim.phase = t < A ? "start" : t < A + B ? "action" : t < A + B + H ? "hold" : "release";
      tracks.forEach(function(tr){ d[tr.h[0]][tr.h[1]][tr.h[2]] = at(tr, Math.min(t, T)); });
      extra.forEach(function(e){ d[e.h[0]][e.h[1]][e.h[2]] = e.f(at(e.prim, Math.min(t, T))); });
      pc.apply(d);
      if (opt.onFrame) try { opt.onFrame(anim.phase, tracks, Math.min(t, T)); } catch (err){}
      if (t >= T && opt.repeat && opt.repeat()){ vt = 0; anim.cycles++; anim.raf = requestAnimationFrame(frame); return; }
      if (t >= T){ var a = anim; anim = null; if (a.btn) a.btn.classList.remove("ln-on"); if (wasRest && pc.reset) pc.reset(); else pc.apply(p0); histHold(false);
        if (opt.onEnd) try { opt.onEnd("done"); } catch (err){} return; }
      anim.raf = requestAnimationFrame(frame);
    }
    anim.raf = requestAnimationFrame(frame);
    return true;
  }

  /* ---------- Q462: Play -- a muscle's activity from the button beside its name ----------
     Owner (2026-12-15, translated): "if a muscle is selected, there must be an option to show its activity by pressing a play button next
     to it". The same cited rows as above (data/anatomy/muscle_actions_q283.json, one row = one quoted action mapped onto the pose rig) and
     the same simulate() -- no second kinematics path. While it plays: the muscle is painted in a contraction colour (display only, through
     the engine's playTint; the mesh itself follows the joints by skinning, there is no measured contraction shape so nothing bulges or
     shortens beyond that -- owner decision 2026-11-14), a Hebrew caption names the action, the joint, the range moved and the source.
     Stop puts the pose back exactly (the selection, the fade and the camera are never touched), and the page-wide undo records nothing.
     A muscle with no animated action shows the button greyed with the data's own reason. Hosts: the name card (button on the name row,
     strip under it, via NMSKQuickCard.addon), the selection box when exactly one muscle is marked, and window.learnCtl.play*() for tests. */
  var JN_HE = {hip:"מפרק הירך", knee:"הברך", ankle:"הקרסול", subtalar:"המפרק התת-טלרי", shoulder:"הכתף", elbow:"המרפק", forearm:"האמה", wrist:"שורש כף היד",
    thumb_cmc:"מפרק CMC של האגודל", thumb_mcp:"מפרק MCP של האגודל", thumb_ip:"מפרק IP של האגודל", t1_mtp:"מפרק MTP של הבוהן", t1_ip:"מפרק IP של הבוהן",
    lumbar:"עמוד השדרה המותני", thoracic:"עמוד השדרה החזי", cervical:"הראש והצוואר"};
  var DN_HE = {flex:["כפיפה", "יישור"], abd:["הרחקה", "קירוב"], rot:["סיבוב פנימה", "סיבוב החוצה"], sup:["סופינציה", "פרונציה"],
    dev:["סטייה רדיאלית", "סטייה אולנרית"], dp:["כפיפה גבית", "כפיפה פלנטרית"], inv:["אינברסיה", "אוורסיה"]};
  var NR_HE = {scapula:"השכמה והבריח מונעים בבובה על ידי הכתף (קצב שכמה-זרוע קבוע) ואינם זזים לבדם",
    segmental:"פעולה סגמנטלית: הבובה מזיזה אזורים שלמים של עמוד השדרה, לא חוליה בודדת",
    unrigged:"אין בבובה מפרק לתנועה הזו (פנים, עין, לשון, לסת, גרון, לוע, צלעות, רצפת האגן והחיץ אינם מונעים)",
    nodof:"התנועה שמצוטטת עבורו (הרחקה/קירוב של אצבעות, אופוזיציה, סיבוב הברך) אינה דרגת חופש של הבובה",
    noaction:"הפעולות המצוטטות שלו אינן תנועות של מפרק"};
  function heJoint(js){
    var j0 = js[0], m = /^([ft])(\d)_(mcp|pip|dip|mtp)$/.exec(j0);
    if (!m) return JN_HE[j0] || jointName(js);
    var dg = js.map(function(j){ return +j.charAt(1); });
    return "מפרקי " + m[3].toUpperCase() + " של " + (m[1] === "f" ? "האצבע" : "הבוהן") + (dg.length > 1 ? "ות " + dg[0] + "-" + dg[dg.length - 1] : " " + dg[0]);
  }
  function heMv(mv){
    var js = Array.isArray(mv[0]) ? mv[0] : [mv[0]], k = mv[1], pos = mv[2] > 0, w;
    if (SPINE[js[0]] && k === "lat") w = pos ? "כפיפה צידית לצד שלו" : "כפיפה צידית לצד הנגדי";
    else if (SPINE[js[0]] && k === "rot") w = pos ? "סיבוב לצד שלו" : "סיבוב לצד הנגדי";
    else if (js[0] === "thumb_cmc" && k === "abd") w = pos ? "הרחקה פלמרית" : "קירוב";
    else w = (DN_HE[k] || [k + " +", k + " -"])[pos ? 0 : 1];
    return w + " של " + heJoint(js);
  }
  /* ONE array per colour (the engine's draw runs compare by reference). Bright orange-yellow: it reads against the red-brown muscle colour
     and through the translucent skin, and is not the light-blue selection colour; brightest while the muscle works (action, hold) */
  var TINT = {action:[1.0, 0.62, 0.0], hold:[1.0, 0.82, 0.12], start:[0.96, 0.74, 0.42], release:[0.96, 0.74, 0.42]};
  var PL = {on:false, paused:false, speed:1, repeat:true, id:null, x:null, ri:0, hosts:[], last:null, note:"", tok:0};
  function playInfo(id){
    var x = resolve(id); if (!x && MOM && MOM.s && MOM.s[id] && M[MOM.s[id].b]) x = {b:MOM.s[id].b, side:MOM.s[id].side || null, c:MOM.s[id].c || null};
    if (!x || !M[x.b]) return null;
    var m = M[x.b], rows = (m.mv || []).filter(function(r){ return !x.c || !r.c || r.c === x.c; });
    var items = rows.map(function(r){
      var cite = r.src && r.src.indexOf("cite:") === 0 ? (D.cites || {})[r.src.slice(5)] : null;
      return {he:r.mv.map(heMv).join(" + "), en:rowLabel(r), part:r.c ? partName(m, r.c) : null, mv:r.mv, back:!!r.back, quote:r.q, note:r.note || null,
        src:cite ? cite.citation + (cite.doi ? ", doi:" + cite.doi : "") : (m.s || "data/muscles"), cited:!!cite};
    });
    if (items.length > 1) items.push({he:"הכל יחד", en:"All together", mv:merge(rows), all:true, quote:null, src:m.s || "data/muscles"});
    var why = items.length ? null : (m.nr ? (NR_HE[m.nr] || "") : "אף פעולה מצוטטת שלו אינה ממופה למפרק של הבובה");
    return {b:x.b, side:x.side, c:x.c, name:m.n + (x.c ? " · " + partName(m, x.c) : ""), items:items, why:why,
      whyEn:items.length ? null : ((D.none_reasons || {})[m.nr] || "no cited action maps onto a joint of the pose rig"),
      na:(m.na || []).filter(function(n){ return !x.c || !n.c || n.c === x.c; }).map(function(n){ return n.what + ": " + n.why; })};
  }
  /* other muscles of THIS page whose cited rows have the same motion (agonists in the table) or the opposite motion of the same joint
     (our convention: "opposite direction of the same degree of freedom" -- the cited antagonist GROUPS are the name card's ADD menu, Q368) */
  function peers(mv1, self){
    var k = mvKey(mv1), ko = mvKey([mv1[0], mv1[1], -mv1[2]].concat(mv1.length > 3 ? [mv1[3]] : [])), ag = [], an = [];
    if (MOT[k]) Object.keys(MOT[k].b).forEach(function(b){ if (b !== self && BYB[b]) ag.push(M[b].n); });
    if (MOT[ko]) Object.keys(MOT[ko].b).forEach(function(b){ if (b !== self && BYB[b]) an.push(M[b].n); });
    return {ag:ag, an:an};
  }
  function tintIdx(){ return PL.x ? recsFor(PL.x.b, PL.x.side, PL.x.c).map(function(r){ return r.i; }) : []; }
  function paint(phase){ if (api.playTint) try { api.playTint(phase ? tintIdx() : null, phase ? TINT[phase] || TINT.action : null); } catch (err){} }
  function fmtDeg(v){ return Math.round(v) + "°"; }
  function caption(info, it, tracks){
    var rng = (tracks || []).map(function(t){
      var rg = null; try { var rig = api.pose().rig(); rg = t.h[0] === "r" ? rig.regions.filter(function(r){ return r.id === t.h[1]; })[0] : rig.joints.filter(function(j){ return j.id === t.h[1]; })[0]; } catch (err){}
      var d = rg ? rg.dof[t.h[2]] : null;
      var mm = /^(.*)_(r|l)$/.exec(t.lab), base = mm ? mm[1] : t.lab;
      return heJoint([base]) + (mm ? (mm[2] === "r" ? " (ימין)" : " (שמאל)") : "") + ": " + fmtDeg(t.from) + " → " + fmtDeg(t.to) + (d ? " (טווח הבובה " + fmtDeg(d.lo) + " עד " + fmtDeg(d.hi) + ")" : "");
    });
    return {head:it.he + (it.part ? " — " + it.part : ""), range:rng.join(" · "), quote:it.quote, src:it.src, note:it.note};
  }
  function playStart(id, ri, free){
    var info = playInfo(id); if (!info) return {ok:false, why:"no cited muscle data for this structure"};
    if (anim) stopAnim();                      /* the run before ends first (pose back), its own onEnd sees its own token */
    var tok = ++PL.tok;
    PL.free = !!free;                          /* started from the API (no button of its own): no host watch */
    PL.id = id; PL.x = {b:info.b, side:info.side, c:info.c}; PL.info = info;
    if (!info.items.length){ PL.note = info.why; PL.on = false; drawHosts(); return {ok:false, why:info.why}; }
    PL.ri = Math.max(0, Math.min(info.items.length - 1, ri == null ? PL.ri || 0 : ri));
    var it = info.items[PL.ri]; PL.paused = false; PL.on = true; PL.note = "";
    var started = simulate(it.mv, info.side || "r", it.back, null, {
      speed:function(){ return PL.speed; }, paused:function(){ return PL.paused; }, repeat:function(){ return PL.repeat; },
      q462:true,
      onFrame:function(phase, tracks){
        if (tok !== PL.tok) return;
        PL.phase = phase; PL.cycles = anim ? anim.cycles : 0;
        if (phase !== PL.lastPhase){ PL.lastPhase = phase; paint(phase); }
        if (!PL.cap){ PL.cap = caption(info, it, tracks); drawHosts(); }
        else hostsPhase();
        /* the card closed (hidden, not removed) or the box closed while it plays: stop, the pose comes back. Its Play button is the
           witness -- it stays on the name row while the card is minimised, so a minimised card keeps playing */
        var now = performance.now();
        if (!PL.free && (!PL.chk || now - PL.chk > 400)){ PL.chk = now;
          var mine = PL.hosts.filter(function(h){ return h.id === PL.id; });
          if (mine.length && !mine.some(function(h){ var w = h.btn || h.el; return w.isConnected && w.getClientRects().length > 0; })) setTimeout(playStop, 0); }
      },
      onEnd:function(){ if (tok !== PL.tok) return; PL.on = false; PL.paused = false; PL.lastPhase = null; PL.phase = null; paint(null); drawHosts(); }});
    if (!started){ PL.on = false; paint(null); PL.note = ($("ln-act-msg") || {}).textContent || "הבובה של העמוד אינה מוכנה"; drawHosts(); return {ok:false, why:PL.note}; }
    PL.cap = null; PL.lastPhase = null;
    drawHosts();
    return {ok:true};
  }
  function playStop(){ if (anim && anim.opt && anim.opt.q462) stopAnim(); PL.tok++; PL.on = false; PL.paused = false; PL.phase = null; paint(null); drawHosts(); }
  /* Q476: the user taking hold of the pose in Pose (open, a ring, a joint, a control of its panel -- viewer/pose/pose.js take()) stops an
     action that is playing, so the rig has one owner: the starting pose comes back first, then the user's change applies on top of it.
     Before, a looping Play kept overwriting every turn and slider at the next frame ("in POSE mode the application got stuck"). */
  window.addEventListener("nmsk-pose-take", function(e){
    if (!anim) return;
    var pc = anim.pc, keep = e.detail && e.detail.keep ? pc.pose() : null;      /* a grab of the body keeps it where it is on the screen */
    if (anim.opt && anim.opt.q462) playStop(); else stopAnim();
    if (keep) try { pc.apply(keep); } catch (err){}
    if (e.cancelable) e.preventDefault();
  });
  /* ---- the UI: a ▶ button beside a muscle's name + the strip (controls, action chips, caption, source) ---- */
  function el(tag, cls, txt){ var e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; }
  function playButton(id){
    var info = playInfo(id); if (!info) return null;
    var b = el("button", "lnp-go"); b.type = "button"; b.setAttribute("data-lnp", "go"); b.setAttribute("data-id", id); b.setAttribute("dir", "rtl");
    var off = !info.items.length;
    if (off){ b.setAttribute("aria-disabled", "true"); b.classList.add("lnp-off"); }
    function look(){ var on = PL.on && PL.id === id; b.textContent = on ? "⏹ עצור" : "▶ פעולה"; b.setAttribute("aria-pressed", String(on));
      b.title = off ? "אין פעולה מונפשת: " + info.why + " (" + info.whyEn + ")" : on ? "עצור: התנוחה חוזרת בדיוק למה שהייתה" : "הצג את פעולת השריר (" + info.items[0].he + ") — מהנתונים המצוטטים";
      b.setAttribute("aria-label", b.title); }
    look(); b._look = look;
    b.addEventListener("click", function(e){ e.stopPropagation();
      if (off){ PL.id = id; PL.info = info; PL.x = {b:info.b, side:info.side, c:info.c}; PL.note = info.why; PL.on = false; PL.open = true; drawHosts(); return; }
      PL.open = true;
      if (PL.on && PL.id === id) playStop(); else playStart(id, PL.id === id ? PL.ri : 0); });
    return b;
  }
  function stripFor(host, id){
    var info = playInfo(id); host.innerHTML = ""; host.setAttribute("dir", "rtl"); host.className = "lnp";
    if (!info || PL.id !== id || !PL.open){ host.hidden = true; return; }
    host.hidden = false;
    var top = el("div", "lnp-top");
    top.appendChild(el("b", "lnp-t", "פעולת השריר: " + info.name));
    var x = el("button", "lnp-x", "×"); x.type = "button"; x.title = "סגור את רצועת הפעולה (עוצר ומחזיר את התנוחה)"; x.setAttribute("aria-label", x.title);
    x.addEventListener("click", function(e){ e.stopPropagation(); playStop(); PL.open = false; drawHosts(); });
    top.appendChild(x); host.appendChild(top);
    if (!info.items.length){
      var w = el("p", "lnp-why", "אין פעולה להנפשה: " + info.why + "."); w.setAttribute("data-lnp", "why"); host.appendChild(w);
      host.appendChild(el("p", "lnp-src", "מקור הנתונים: " + info.whyEn + " (data/anatomy/muscle_actions_q283.json)"));
      info.na.forEach(function(n){ host.appendChild(el("p", "lnp-src", "לא מונפש: " + n)); });
      return;
    }
    var ctl = el("div", "lnp-row");
    function B(k, t, title, f){ var b = el("button", "lnp-b", t); b.type = "button"; b.setAttribute("data-lnp", k); b.title = title; b.setAttribute("aria-label", title);
      b.addEventListener("click", function(e){ e.stopPropagation(); f(b); }); ctl.appendChild(b); return b; }
    B("play", PL.on ? (PL.paused ? "▶ המשך" : "⏸ השהה") : "▶ הפעל", PL.on ? (PL.paused ? "Resume / המשך" : "Pause / השהה") : "Play / הפעל",
      function(){ if (!PL.on) playStart(id, PL.ri); else { PL.paused = !PL.paused; drawHosts(); } });
    var st = B("stop", "⏹ עצור", "Stop / עצור — התנוחה חוזרת בדיוק למה שהייתה", function(){ playStop(); }); st.disabled = !PL.on;
    var sp = el("span", "lnp-sp"); sp.appendChild(el("span", "lnp-l", "מהירות"));
    [0.5, 1, 2].forEach(function(v){ var b = el("button", "lnp-b lnp-spd", v === 0.5 ? "½×" : v + "×"); b.type = "button"; b.setAttribute("data-sp", String(v)); b.setAttribute("aria-pressed", String(PL.speed === v));
      b.title = "מהירות " + v + "×"; b.addEventListener("click", function(e){ e.stopPropagation(); PL.speed = v; drawHosts(); }); sp.appendChild(b); });
    ctl.appendChild(sp);
    var rp = el("label", "lnp-rep"), cb = el("input"); cb.type = "checkbox"; cb.checked = PL.repeat; cb.setAttribute("data-lnp", "rep");
    cb.addEventListener("change", function(){ PL.repeat = cb.checked; }); rp.appendChild(cb); rp.appendChild(document.createTextNode(" חזרה")); ctl.appendChild(rp);
    host.appendChild(ctl);
    var it = info.items[PL.ri] || info.items[0], cp = PL.on && PL.cap ? PL.cap : caption(info, it, null);
    var cap = el("p", "lnp-cap"); cap.setAttribute("aria-live", "polite"); cap.setAttribute("data-lnp", "cap");
    cap.appendChild(el("b", null, cp.head));
    var ph = el("span", "lnp-ph"); ph.setAttribute("data-lnp", "phase"); cap.appendChild(ph);
    if (cp.range) cap.appendChild(el("span", "lnp-rng", "טווח: " + cp.range));
    host.appendChild(cap);
    /* the source on one line (the quote and the first reference; the full reference list in its tooltip and under "פרטים") */
    var src = el("p", "lnp-src"); src.setAttribute("data-lnp", "src"); src.setAttribute("dir", "auto");
    var first = String(cp.src || "").split(/;\s*/)[0];
    src.textContent = "מקור: " + (cp.quote ? "“" + cp.quote + "” — " : "") + first + (String(cp.src || "").indexOf(";") >= 0 ? " ועוד" : "");
    src.title = (cp.quote ? "“" + cp.quote + "” — " : "") + cp.src + (it.cited ? "" : " (data/muscles; mapped onto the pose rig in data/anatomy/muscle_actions_q283.json)");
    host.appendChild(src);
    /* the action chips after the caption: on a phone the caption (what moves, how far, from which source) is what shows without scrolling */
    if (info.items.length > 1){
      var ch = el("div", "lnp-acts"); ch.setAttribute("role", "group"); ch.setAttribute("aria-label", "בחר פעולה");
      info.items.forEach(function(it, i){ var b = el("button", "lnp-a", it.he + (it.part ? " (" + it.part + ")" : "")); b.type = "button"; b.setAttribute("data-ri", String(i));
        b.setAttribute("aria-pressed", String(i === PL.ri)); b.title = it.en + (it.quote ? " — “" + it.quote + "”" : "");
        b.addEventListener("click", function(e){ e.stopPropagation(); PL.ri = i; playStart(id, i); }); ch.appendChild(b); });
      host.appendChild(ch);
    }
    var dd = el("details", "lnp-peers"); dd.setAttribute("data-lnp", "more"); dd.appendChild(el("summary", null, "פרטים: מקורות, שרירים נוספים, מה מוצג"));
    dd.appendChild(el("p", "lnp-src", "מקורות מלאים: " + cp.src + (it.cited ? "" : " — הפעולה מצוטטת מ-data/muscles וממופה למפרקי הבובה ב-muscle_actions_q283.json.")));
    if (cp.note) dd.appendChild(el("p", "lnp-src", "הערה: " + cp.note));
    info.na.forEach(function(n){ dd.appendChild(el("p", "lnp-src", "לא מונפש: " + n)); });
    if (!it.all && it.mv.length === 1){
      var pr = peers(it.mv[0], info.b);
      if (pr.ag.length) dd.appendChild(el("p", null, "אותה תנועה (שורות מצוטטות בטבלת הפעולות): " + pr.ag.join(", ")));
      if (pr.an.length) dd.appendChild(el("p", null, "התנועה ההפוכה באותו מפרק: " + pr.an.join(", ")));
      if (pr.ag.length || pr.an.length) dd.appendChild(el("p", "lnp-badge", "כלל שלנו (our convention): \"אותה / הפוכה\" = אותה דרגת חופש של אותו מפרק בטבלת muscle_actions_q283.json. קבוצות האנטגוניסטים המצוטטות מספר: בכרטיס השם › ADD › Antagonist group."));
    }
    dd.appendChild(el("p", "lnp-src", "הנפשה קינמטית בטווח התנועה של הבובה; השריר נצבע בצבע כיווץ בזמן הפעולה ועוקב אחרי המפרקים (אין צורת כיווץ נמדדת, לכן אין התקצרות/התנפחות נוספת). עצירה (או Esc) מחזירה את התנוחה; הבחירה, ההעמעום והמצלמה לא משתנים."));
    if (PL.more) dd.open = true;
    dd.addEventListener("toggle", function(){ PL.more = dd.open; });
    host.appendChild(dd);
    hostsPhase();
  }
  var PH_HE = {start:"תנוחת התחלה", action:"מתכווץ — הפעולה", hold:"מחזיק", release:"משתחרר — חזרה"};
  function hostsPhase(){ PL.hosts.forEach(function(h){ var e = h.el && h.el.querySelector("[data-lnp=phase]"); if (e) e.textContent = PL.on ? " · " + (PL.paused ? "מושהה" : PH_HE[PL.phase] || "") : ""; }); }
  function drawHosts(){
    var had = PL.hosts.some(function(h){ return h.id === PL.id; });
    PL.hosts = PL.hosts.filter(function(h){ return h.el && h.el.isConnected; });
    PL.hosts.forEach(function(h){ if (h.btn && h.btn._look) h.btn._look(); stripFor(h.el, h.id); });
    if (had && PL.on && PL.id && !PL.hosts.some(function(h){ return h.id === PL.id; })) playStop();     // its card closed / moved to another structure: stop, put the pose back
  }
  function host(elm, id, btn){ PL.hosts = PL.hosts.filter(function(h){ return h.el !== elm && h.el && h.el.isConnected; }); PL.hosts.push({el:elm, id:id, btn:btn || null}); stripFor(elm, id); }
  /* the name card: ▶ on the name row, the strip under the buttons (an add-on of the card, redrawn on every structure it shows) */
  if (window.NMSKQuickCard && NMSKQuickCard.addon) NMSKQuickCard.addon({key:"play", order:1, render:function(id, h){
    var card = document.querySelector(".qc"), nm = card && card.querySelector(".qc-head .qc-t"), old = card && card.querySelector(".qc-head .lnp-go");
    if (old) old.remove();
    var b = playButton(id); if (!b){ setTimeout(drawHosts, 0); return; }
    if (nm && nm.parentNode) nm.parentNode.insertBefore(b, nm.nextSibling);      /* on the name row, beside the name: outside .qc-acts, which the short card folds */
    var s = el("div", "lnp"); s.setAttribute("data-lnp-host", "card"); h.appendChild(s);
    if (PL.id !== id){ PL.open = false; }
    setTimeout(function(){ host(s, id, b); }, 0);
  }});
  /* Esc stops a playing action first (the pose comes back); the same Esc does nothing else */
  window.addEventListener("keydown", function(e){ if (e.key === "Escape" && PL.on){ playStop(); e.stopImmediatePropagation(); e.preventDefault(); } }, true);      /* window, capture: before the page's own Esc handlers */
  /* the selection box: exactly one marked structure that is a muscle -> the same ▶ and strip at the top of the box */
  var ssLast = null;
  setInterval(function(){
    var pan = $("ss-panel"), C = window.NMSKSelectCtl; if (!pan || !C) return;
    var body = $("ssp-body") || pan, box = $("lnp-ss");
    var mk = null; try { var s = C.state(); mk = s.marks.length === 1 && !s.inverted ? s.marks[0] : null; } catch (err){}
    var ok = mk && !pan.hidden && playInfo(mk);
    if (!ok){ if (box){ box.remove(); ssLast = null; setTimeout(drawHosts, 0); } return; }
    if (box && ssLast === mk) return;
    if (box) box.remove();
    box = el("div", "lnp-ssw"); box.id = "lnp-ss"; box.setAttribute("dir", "rtl");
    var row = el("div", "lnp-ssr"), b = playButton(mk); row.appendChild(el("span", "lnp-ssn", playInfo(mk).name)); row.appendChild(b); box.appendChild(row);
    var s = el("div", "lnp"); s.setAttribute("data-lnp-host", "ss"); box.appendChild(s);
    body.insertBefore(box, body.firstChild); ssLast = mk; host(s, mk, b);
  }, 500);

  /* ---------- rotate: camera azimuth steps ---------- */
  function rotate(deg, dir){
    if (rot){ cancelAnimationFrame(rot.raf); rot = null; return false; }
    if (!api.orbit){ say("ln-msg", "This page cannot rotate the camera."); return false; }
    if (api.stopMotion) try { api.stopMotion(); } catch (err){}
    var total = dir * deg * Math.PI / 180, dur = deg >= 360 ? 6000 : 3000, done = 0, vt = 0, last = performance.now();
    rot = {raf:0};
    function frame(now){
      if (!rot) return;
      vt += Math.min(STEP, Math.max(0, now - last)); last = now;
      var t = Math.min(1, vt / dur), want = total * ease(t);
      api.orbit(want - done); done = want;
      if (t < 1) rot.raf = requestAnimationFrame(frame); else rot = null;
    }
    rot.raf = requestAnimationFrame(frame);
    return true;
  }

  /* ---------- follow clicks on the model ---------- */
  function follow(){
    if (panel.hidden || !$("ln-follow").checked || !api.selectedId) return;
    var sid = null; try { sid = api.selectedId(); } catch (err){}
    if (sid === lastSid) return; lastSid = sid;
    if (!sid) return;
    var x = resolve(sid);
    if (x && BYB[x.b]) choose({k:"m", b:x.b, side:x.side, c:x.c});
  }

  /* ---------- wiring ---------- */
  function open(on){
    panel.hidden = !on;
    if (btn) btn.setAttribute("aria-pressed", String(on));
    panel.classList.toggle("ln-phone", !!(api.canvas && window.innerWidth <= 760));
    clearInterval(poll); poll = 0;
    if (on){
      var sid = null; try { sid = api.selectedId ? api.selectedId() : null; } catch (err){}
      lastSid = sid;
      if (sid && !cur){ var x = resolve(sid); if (x && BYB[x.b]) choose({k:"m", b:x.b, side:x.side, c:x.c}); }
      else if (cur && !lnIdx && api.learnTint) choose(cur);          /* Q463: opened again -- its own highlight comes back (it was cleared on close) */
      poll = setInterval(follow, 350);
    }
    else { stopAnim(); if (rot){ cancelAnimationFrame(rot.raf); rot = null; } lnClear(); }
  }
  function mountToolbar(){
    var tb = api.toolbar; if (!tb) return;
    btn = document.createElement("button"); btn.type = "button"; btn.id = "t-learn"; btn.className = api.toolClass || "tool";
    btn.textContent = "Learn"; btn.setAttribute("aria-pressed", "false");
    btn.title = "Learn a muscle, a part of one, a muscle group or a motion: highlight it, rotate the figure, simulate its cited action";
    btn.addEventListener("click", function(){ open(panel.hidden); if (!panel.hidden) $("ln-q").focus(); });
    var ref = $("t-quick") || $("t-cut") || null;
    if (ref && ref.parentNode === tb) tb.insertBefore(btn, ref.nextSibling); else tb.appendChild(btn);
  }
  mountToolbar();
  /* Q312: learn is contextual — show only when a structure is selected (the engine's info card: "#info" on the Z-Anatomy engine, "#i-id" on
     the own engine; one shared block again, Q462 -- the two templates had drifted apart on this line) */
  if (btn){ btn.hidden = true; setInterval(function(){ var iid = document.getElementById("i-id"), inf = document.getElementById("info"); var show = iid ? iid.textContent.length > 0 : !!(inf && !inf.classList.contains("hidden")); if (btn.hidden === show) btn.hidden = !show; if (!show && !panel.hidden) open(false); }, 400); }
  $("ln-close").addEventListener("click", function(){ open(false); });
  $("ln-q").addEventListener("input", renderSearch);
  $("ln-op").addEventListener("input", function(){
    say("ln-op-v", this.value + "%");
    if (api.learnTint){ if (lnIdx) lnPaint(); return; }
    var sel = api.selection ? api.selection() : null; if (sel && sel.setFade && cur) sel.setFade(opac(), true);
  });
  $("ln-showall").addEventListener("click", function(){ stopAnim();
    if (api.learnTint){ lnClear(); say("ln-msg", "Learn's highlight cleared: everything is drawn as you had it (your selection is unchanged)."); return; }
    var sel = api.selection ? api.selection() : null; if (sel && sel.clear) sel.clear(); say("ln-msg", "Everything shown normally again."); });
  Array.prototype.forEach.call($("ln-rot").querySelectorAll("[data-turn]"), function(b){ b.addEventListener("click", function(){ rotate(+b.dataset.turn, +b.dataset.dir); }); });

  return {
    open:open,
    openFor:function(id){ var x = resolve(id); open(true); if (x && BYB[x.b]){ choose({k:"m", b:x.b, side:x.side, c:x.c}); return true; } say("ln-msg", "No cited muscle data for this structure."); return false; },
    pickMuscle:function(b, side, c){ if (!BYB[b]) return false; choose({k:"m", b:b, side:side || null, c:c || null}); return true; },
    pickGroup:function(gid){ var g = (D.groups || []).filter(function(x){ return x.id === gid; })[0]; if (!g) return false; choose({k:"g", g:g}); return true; },
    simulateRow:function(i){ var b = $("ln-acts").querySelectorAll(".ln-act button")[i]; if (!b) return false; b.click(); return !!anim; },
    /* Q462 */
    playInfo:function(id){ var i = playInfo(id); return i ? {b:i.b, side:i.side, c:i.c, name:i.name, why:i.why, whyEn:i.whyEn, items:i.items.map(function(x){ return {he:x.he, en:x.en, part:x.part || null, quote:x.quote, src:x.src, all:!!x.all}; })} : null; },
    play:function(id, ri){ PL.open = true; return playStart(id, ri, true); }, playStop:playStop, playButton:playButton,
    playSet:function(k, v){ if (k === "speed") PL.speed = +v || 1; else if (k === "paused") PL.paused = !!v; else if (k === "repeat") PL.repeat = !!v; drawHosts(); return true; },
    playState:function(){ return {on:PL.on, id:PL.id, ri:PL.ri, paused:PL.paused, speed:PL.speed, repeat:PL.repeat, phase:PL.phase || null, cycles:PL.cycles || 0, open:!!PL.open, note:PL.note || null,
      cap:PL.cap ? {head:PL.cap.head, range:PL.cap.range, src:PL.cap.src, quote:PL.cap.quote} : null, tracks:anim && PL.on ? anim.tracks.map(function(t){ return {h:t.h, from:t.from, to:t.to}; }) : null,
      tint:PL.on ? tintIdx().length : 0, hosts:PL.hosts.map(function(h){ return h.el.getAttribute("data-lnp-host"); })}; },
    rotate:rotate, resolve:resolve, recsFor:function(b, side, c){ return recsFor(b, side, c).map(function(r){ return r.id; }); },
    moments:function(){ return {loaded:!!MOM, key:MOM ? MOM.key : null, card:momentsFor(cur).map(function(x){ return {id:x.rec.id, j:x.s.j, lv:x.s.lv, cv:x.s.cv, x:x.s.x}; })}; },
    setSecondary:function(on){ var c = $("ln-sec"); if (c) c.checked = !!on; return !!(c && c.checked); },
    animState:function(){ return anim ? {phase:anim.phase || "start", extra:(anim.extra || []).map(function(e){ return e.h; }), tracks:anim.tracks.map(function(t){ return t.h; }),
      plan:anim.tracks.map(function(t){ return {h:t.h, v0:t.v0, from:t.from, to:t.to, sign:t.sg, pre:t.pre}; })} : null; },
    learnView:function(){ return {idx:lnIdx ? lnIdx.length : 0, engine:api.learnState ? api.learnState() : null}; },
    state:function(){ return {ready:true, open:!panel.hidden, cur:cur ? {k:cur.k, b:cur.b || null, side:cur.side || null, c:cur.c || null, g:cur.g ? cur.g.id : null, key:cur.key || null} : null,
      animating:!!anim, rotating:!!rot, muscles:Object.keys(BYB).length, acts:Array.prototype.map.call($("ln-acts").querySelectorAll(".ln-act button"), function(b){ return {label:b.textContent, disabled:b.disabled}; })}; }
  };
}
