/* Q322: the MUSCLE INNERVATION mode (viewer/innervation/, synced into both templates by scripts/sync_innervation_q322.py).
   A provider of the shared workspace-modes controller (viewer/modes/modes.js): it registers as "inn" once the page's sidecar
   innervation_q322.json has loaded (public anatomy layer, built by scripts/anatomy/q322/build_sidecar_q322.py from
   data/anatomy/innervation_q322.json + this page's rule-based band placement); no sidecar = no mode on that page.
   - Colour by nerve trunk or by root level: the selection controller's MODE colours (setModeColours, Q329) -- drawn in place
     of the user's own colours, never part of the controller's snapshot, so the page-wide undo never records them; cleared on exit.
   - A nerve (clicked on the model), a trunk chip or a root chip MARKS its muscles through the same controller (markIds, the
     rest faded): no parallel selection state.
   - The panel follows the page's selection (the quick card still opens on every click; this mode never touches it).
   - IZ bands are RULE-BASED markers (ring = the muscle's section at the stated level, dot = its inside centre), drawn from the
     sidecar through the engine's after-draw hook; nothing is measured in the browser. */
var NMSKInnervation = (function(){
  "use strict";
  var URL = "innervation_q322.json", D = null, ctx = null, api = null, on = false, IX = null, hooked = false;
  /* Q450: st.layer = "myo" (muscles, by nerve / root / plexus) or "derm" (the skin by dermatome); both undoable (history provider "inn") */
  var st = {by:"nerve", lv:"nerve", layer:"myo", iz:"sel", pick:null, view:null, lastSel:undefined, saved:null, skinSaved:null, q:""};
  var ui = {}, GL = null, drawn = {bands:0, rings:0, dots:0}, mk = [], mkBox = null, SIX = null;
  var restoring = false, ptrHooked = false, lastPtr = null;                  // Q453: an Undo / Redo is putting the card back: the marks are the selection provider's, never re-made here
  var GREY = "#9aa3ab", KEEP = {bone:1, cartilage:1, muscle:1, insertion:1, nerve:1};
  function Q(){ return (D && D.q450) || null; }
  /* Q475: the third layer, st.layer = "cut" -- the skin by PERIPHERAL (named) cutaneous nerve, from the sidecar's q475 block
     (data/anatomy/innervation_q475.json): one dominant nerve per skin region (our region-level convention), "mixed" regions list every
     nerve, regions whose one mesh joins several territories (fingers, toes) are "not resolved" and painted neutral. */
  function C(){ return (Q() && D.q475 && D.q475.regions) ? D.q475 : null; }
  /* Q516: both skin layers PER VERTEX (sidecar q516, data/derived/Q516_skin_<page>.json): one byte per vertex (index into derm_levels /
     cut_nerves), base64, in the page's own rest-vertex order; d2 / c2 = the nearest other label within the border band (255 = none).
     Borders are rules between landmarks located on this body (ISNCSCI key points, joints, digit rays), not mesh seams. Drawn through the
     engine's setModeSplit({id:{vcol}}); a click reports the label AT the point (ray -> triangle -> nearest vertex). */
  function S(){ return (Q() && D.q516 && D.q516.meshes) ? D.q516 : null; }
  var LAB = {};
  function labs(id){
    var s = S(), m = s && s.meshes[id]; if (!m) return null;
    if (LAB[id]) return LAB[id];
    function dec(b){ var t = atob(b), a = new Uint8Array(t.length); for (var i = 0; i < t.length; i++) a[i] = t.charCodeAt(i); return a; }
    var sb = new Uint8Array(m.vc); (m.sb || []).forEach(function(q){ if (q[0] < m.vc) sb[q[0]] = q[1]; });       // Q520: seam borders (bit 0 derm, bit 1 cut)
    /* Q524: the border field (build_q516 border_fields): per vertex near a border, the labels across it (n1, n2) and the distance to it in
       steps of R / 254 (q1, q2; R = the mesh's own reach, dzr / czr; 255 = none), from records [u16 vertex][n1][q1][n2][q2] */
    function fld(b){ if (!b) return null; var r = dec(b), f = {n1:new Uint8Array(m.vc).fill(255), q1:new Uint8Array(m.vc).fill(255), n2:new Uint8Array(m.vc).fill(255), q2:new Uint8Array(m.vc).fill(255)};
      for (var i = 0; i + 5 < r.length; i += 6){ var v = r[i] | (r[i+1] << 8); if (v < m.vc){ f.n1[v] = r[i+2]; f.q1[v] = r[i+3]; f.n2[v] = r[i+4]; f.q2[v] = r[i+5]; } }
      return f; }
    return (LAB[id] = {vc:m.vc, d:dec(m.d), d2:dec(m.d2), c:dec(m.c), c2:dec(m.c2), t:m.t ? dec(m.t) : null, sb:sb, ill:m.ill || null, dz:fld(m.dz), cz:fld(m.cz)});
  }
  /* Q524: the label the drawn map shows at barycentric (b0, b1, b2) of triangle (i0, i1, i2): the strongest interpolated slot weight
     (own label 1, a neighbour 1 - distance / R), the same rule as the shader's */
  function fieldLabel(lab, z, tri, bc){
    var acc = {}, best = -1, bl = lab[tri[0]];
    for (var c = 0; c < 3; c++){ var v = tri[c];
      acc[lab[v]] = (acc[lab[v]] || 0) + bc[c];
      if (z && z.n1[v] !== 255) acc[z.n1[v]] = (acc[z.n1[v]] || 0) + bc[c] * (1 - z.q1[v] / 255);
      if (z && z.n2[v] !== 255) acc[z.n2[v]] = (acc[z.n2[v]] || 0) + bc[c] * (1 - z.q2[v] / 255); }
    Object.keys(acc).forEach(function(k){ if (acc[k] > best){ best = acc[k]; bl = +k; } });
    return bl;
  }
  /* Q520: border LINES between labels, drawn by the engine's shader (setModeSplit {vcol, w, l, pal}). Each label of a mesh gets one of 8
     slots so that labels meeting within a few rings never share one (greedy colouring of the label-conflict graph); w = the slot weights
     (one-hot, smoothed over the mesh K times, so the border is a smooth curve inside the triangles, not a vertex zig-zag), l = the label held
     in each slot near the vertex. The shader paints the dominant slot's label from the palette and a thin dark line where the two
     strongest slots are equal, a constant width on screen. Rule-based / our convention (display only; the labels are the data). */
  var SLOT = {};
  function slotAttrs(id, lab, vc, z){
    var key = st.layer + ":" + id; if (SLOT[key] !== undefined) return SLOT[key];
    SLOT[key] = null;
    var rec = IX.byId[id], g = null; try { g = rec ? api.geometry(rec.i) : null; } catch (e){ g = null; }
    if (!g || !g.idx || g.pos.length !== vc * 3) return null;
    var I = g.idx, li = {}, L = [], v, k, j;
    for (v = 0; v < vc; v++) if (li[lab[v]] === undefined){ li[lab[v]] = L.length; L.push(lab[v]); }
    if (L.length > 32) return null;
    var cnt = new Uint32Array(vc + 1);
    for (k = 0; k < I.length; k++) cnt[I[k] + 1] += 2;
    for (v = 0; v < vc; v++) cnt[v + 1] += cnt[v];
    var nb = new Uint32Array(cnt[vc]), fill = cnt.slice(0, vc);
    for (k = 0; k < I.length; k += 3){ var a = I[k], b = I[k+1], c = I[k+2]; nb[fill[a]++] = b; nb[fill[a]++] = c; nb[fill[b]++] = a; nb[fill[b]++] = c; nb[fill[c]++] = a; nb[fill[c]++] = b; }
    function pc(x){ x = x - ((x >>> 1) & 0x55555555); x = (x & 0x33333333) + ((x >>> 2) & 0x33333333); return (((x + (x >>> 4)) & 0x0F0F0F0F) * 0x01010101) >>> 24; }
    function colour(M){      // slots: labels met at one vertex (or its ring) never share one; null if 8 are not enough
      var conf = new Uint32Array(L.length), q, s4;
      for (var v1 = 0; v1 < vc; v1++){ var m1 = M[v1]; if (m1 & (m1 - 1)) for (q = 0; q < L.length; q++) if (m1 & (1 << q)) conf[q] |= m1; }
      var ord = L.map(function(x, i){ return i; }).sort(function(p, r){ return pc(conf[r]) - pc(conf[p]); }), sl = new Int8Array(L.length).fill(-1), okc = true;
      ord.forEach(function(i){ var used = 0; for (q = 0; q < L.length; q++) if (q !== i && (conf[i] & (1 << q)) && sl[q] >= 0) used |= 1 << sl[q];
        for (s4 = 0; s4 < 8; s4++) if (!(used & (1 << s4))){ sl[i] = s4; return; }
        okc = false; sl[i] = 0; });
      return okc ? sl : null;
    }
    /* Q524: with the build's border field the weights come straight from it (own label 255, a neighbour 255 - its distance step), so the
       line where the two strongest are equal is the rule's own border cut through the triangles; no smoothing over the mesh */
    if (z){
      var zl = [z.n1, z.n2];
      for (v = 0; v < vc; v++) for (k = 0; k < 2; k++){ var x = zl[k][v]; if (x !== 255 && li[x] === undefined){ li[x] = L.length; L.push(x); } }
      if (L.length <= 32){
        var S0 = new Uint32Array(vc), Mz = new Uint32Array(vc);
        for (v = 0; v < vc; v++){ S0[v] = 1 << li[lab[v]]; if (z.n1[v] !== 255) S0[v] |= 1 << li[z.n1[v]]; if (z.n2[v] !== 255) S0[v] |= 1 << li[z.n2[v]]; }
        for (v = 0; v < vc; v++){ Mz[v] = S0[v]; for (j = cnt[v]; j < cnt[v+1]; j++) Mz[v] |= S0[nb[j]]; }
        var sz = colour(Mz);
        if (sz){
          var wz = new Uint8Array(vc * 8), lz = new Uint8Array(vc * 8);
          for (v = 0; v < vc; v++){
            wz[v*8 + sz[li[lab[v]]]] = 255;
            if (z.n1[v] !== 255) wz[v*8 + sz[li[z.n1[v]]]] = 255 - z.q1[v];
            if (z.n2[v] !== 255) wz[v*8 + sz[li[z.n2[v]]]] = Math.max(wz[v*8 + sz[li[z.n2[v]]]], 255 - z.q2[v]);
            for (k = 0; k < L.length; k++) if (Mz[v] & (1 << k)) lz[v*8 + sz[k]] = L[k];
          }
          return (SLOT[key] = {w:wz, l:lz, depth:"field", slots:true});      // Q524: "field" = weights from the build (not a smoothing depth)
        }
      }
      L = []; li = {};      // too many labels for the slots: the Q520 way below
      for (v = 0; v < vc; v++) if (li[lab[v]] === undefined){ li[lab[v]] = L.length; L.push(lab[v]); }
    }
    for (var depth = 7; depth >= 1; depth--){
      var M = new Uint32Array(vc), M2;
      for (v = 0; v < vc; v++) M[v] = 1 << li[lab[v]];
      for (var it = 0; it < depth; it++){ M2 = M.slice(); for (v = 0; v < vc; v++) for (j = cnt[v]; j < cnt[v+1]; j++) M2[v] |= M[nb[j]]; M = M2; }
      var conf = new Uint32Array(L.length);
      for (v = 0; v < vc; v++){ var m = M[v]; if (m & (m - 1)) for (k = 0; k < L.length; k++) if (m & (1 << k)) conf[k] |= m; }
      var ord = L.map(function(x, i){ return i; }).sort(function(p, q){ return pc(conf[q]) - pc(conf[p]); }), slot = new Int8Array(L.length).fill(-1), okc = true;
      ord.forEach(function(i){ var used = 0; for (var q = 0; q < L.length; q++) if (q !== i && (conf[i] & (1 << q)) && slot[q] >= 0) used |= 1 << slot[q];
        for (var s4 = 0; s4 < 8; s4++) if (!(used & (1 << s4))){ slot[i] = s4; return; }
        okc = false; slot[i] = 0; });
      if (!okc && depth > 1) continue;
      var W = new Float32Array(vc * 8), Wn, lo = new Uint8Array(vc * 8), K = Math.max(0, depth - 1);
      for (v = 0; v < vc; v++){ W[v*8 + slot[li[lab[v]]]] = 1; var mm = M[v]; for (k = 0; k < L.length; k++) if (mm & (1 << k)) lo[v*8 + slot[k]] = L[k]; }
      for (it = 0; it < K; it++){
        Wn = new Float32Array(vc * 8);
        for (v = 0; v < vc; v++){ var n = cnt[v+1] - cnt[v], f = n ? 0.5 / n : 0;
          for (var s = 0; s < 8; s++){ var acc = 0; for (j = cnt[v]; j < cnt[v+1]; j++) acc += W[nb[j]*8 + s]; Wn[v*8 + s] = n ? 0.5 * W[v*8 + s] + f * acc : W[v*8 + s]; } }
        W = Wn;
      }
      var wb = new Uint8Array(vc * 8); for (k = 0; k < vc * 8; k++) wb[k] = Math.round(W[k] * 255);
      return (SLOT[key] = {w:wb, l:lo, depth:depth, slots:okc});
    }
    return null;
  }
  function dermKey(lv){ return lv === "S4" || lv === "S5" ? "S4-5" : lv; }
  /* Q480: st.by = "root" (myotome: roots only) | "plexus" (at the level st.lv: root / trunk / division / cord / nerve) | "nerve" (peripheral).
     A muscle with several values at the chosen level is drawn in all of them (the sidecar's q480 block + the engine's setModeSplit):
     fixed parts = solid areas, two nerves without parts = equal stripes, a common variant = thin stripes, roots / trunks / cords = bands. */
  var LV = [["root", "Root"], ["trunk", "Trunk"], ["division", "Division"], ["cord", "Cord"], ["nerve", "Nerve"]];
  function E(){ return (Q() && D.q480 && D.q480.muscles) ? D.q480 : null; }
  function skinView(){ return st.layer === "derm" || st.layer === "cut"; }
  function esc(s){ return String(s == null ? "" : s).replace(/[&<>"]/g, function(c){ return {"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;"}[c]; }); }
  function sel(){ try { return (api && api.selection && api.selection()) || window.NMSKSelectCtl || null; } catch (e){ return window.NMSKSelectCtl || null; } }
  function sideOf(id){ var m = /_([lr])$/.exec(id || ""); return m ? m[1] : null; }
  function base(id){ return String(id || "").replace(/_[lr]$/, ""); }
  function pretty(s){ s = String(s || "").replace(/_/g, " "); return s.charAt(0).toUpperCase() + s.slice(1); }
  function pctText(p){ return Array.isArray(p) ? p[0] + "–" + p[1] + " %" : p == null ? "site only" : p + " %"; }
  /* ---------- indexes over the sidecar and this page's structures ---------- */
  function index(){
    if (IX) return IX;
    var byId = {}, s2m = {}, nerveIds = {}, chainSet = {}, lab = {}, bm = {}, tk = {}, rc = {};
    (api.list() || []).forEach(function(r){ byId[r.id] = r; });
    Object.keys(D.muscles).forEach(function(k){
      var m = D.muscles[k];
      m.structures.forEach(function(id){ s2m[id] = k; });
      m.nerve_structures.forEach(function(id){ nerveIds[id] = 1; });
      m.nerve.forEach(function(n){ lab[n.id] = n.label; });
      m.chain.forEach(function(c){ (chainSet[c] = chainSet[c] || []).push(k); });
    });
    D.bands.forEach(function(b, i){ b.i = i; var key = b.m + "|" + b.s; (bm[key] = bm[key] || []).push(b); });
    D.trunks.forEach(function(t){ tk[t.key] = t; });
    D.roots.forEach(function(r){ rc[r.level] = r.colour; });
    /* Q450: every level's colour (the axis shows all 30), the cranial-nerve colours, the plexus nodes, the skin regions of this page */
    var q = Q(), cc = {}, node = {}, nodePlex = {}, skin = {}, skinIds = {};
    if (q){
      Object.keys(q.root_colours).forEach(function(l){ if (!rc[l]) rc[l] = q.root_colours[l]; });
      cc = q.cn_colours || {};
      (q.plexus || []).forEach(function(p){ p.nodes.forEach(function(n){ node[n.id] = n; nodePlex[n.id] = p.key; }); });
      (q.outside || []).forEach(function(o){ node["outside:" + o.key] = {id:"outside:" + o.key, label:o.label, he:o.he, colour:o.colour, muscles:o.muscles, tier:"outside", parents:[], roots:[]}; });
      var dr = (q.dermatomes || {}).regions || {};
      (api.list() || []).forEach(function(r){
        var m = /^zan_skin_(.+?)(_[lr])?$/.exec(r.id || "");
        var q5m = !m && D.q516 && D.q516.meshes ? D.q516.meshes[r.id] : null;
        var b5 = q5m ? (q5m.region || base(r.id)) : null;      // Q516: a skin mesh outside the zan_skin_ set (the female perineum / vulva); Q520: an illustrative nipple -> its skin region
        if (m && dr[m[1]]){ skin[r.id] = m[1]; (skinIds[m[1]] = skinIds[m[1]] || []).push(r.id); }
        else if (b5 && dr[b5]){ skin[r.id] = b5; (skinIds[b5] = skinIds[b5] || []).push(r.id); }
      });
    }
    /* Q475: each cutaneous nerve's structures on this page (base id, or its _l / _r meshes) -> the nerve; a click on one in the cut view picks it */
    var cutIds = {}, cutStr = {}, cq = C();
    if (cq) Object.keys(cq.nerves).forEach(function(k){
      var L = [];
      cq.nerves[k].structures.forEach(function(s){ [s, s + "_l", s + "_r"].forEach(function(id){ if (byId[id] && L.indexOf(id) < 0){ L.push(id); (cutIds[id] = cutIds[id] || []).push(k); } }); });
      cutStr[k] = L;
    });
    if (E()){
      Object.keys(D.q480.sources).forEach(function(k){ if (!D.sources[k]) D.sources[k] = D.q480.sources[k]; });
      Object.keys(D.q480.structures).forEach(function(id){ var g = D.q480.structures[id], e = D.q480.muscles[s2m[id]]; g.n = e ? e.parts.length : 1; });
    }
    IX = {byId:byId, s2m:s2m, nerveIds:nerveIds, chainSet:chainSet, lab:lab, bm:bm, tk:tk, rc:rc, cc:cc, node:node, nodePlex:nodePlex, skin:skin, skinIds:skinIds, cutIds:cutIds, cutStr:cutStr};
    return IX;
  }
  /* ---------- Q450 helpers: level colours, kinds, groups ---------- */
  function lvColour(lv){ var s5 = skinView() && S(); if (s5 && s5.derm_colours[lv]) return s5.derm_colours[lv]; if (s5 && (lv === "S4" || lv === "S5")) return s5.derm_colours["S4-5"] || IX.rc[lv]; return IX.rc[lv] || IX.cc[lv] || (lv === "autonomic" ? (Q() || {}).autonomic_colour : null) || GREY; }
  function groupOf(k){ var m = D.muscles[k]; return m.group || m.region; }
  function groupLabel(g){ var r = ((Q() || {}).regions || []).filter(function(x){ return x.key === g; })[0]; return r ? r.label : pretty(g); }
  function levelsOf(k){ var m = D.muscles[k]; return m.roots.adopted.concat(m.cranial || []).concat(m.kind === "autonomic" ? ["autonomic"] : []); }
  function hasLevel(k, lv){
    var m = D.muscles[k];
    if (lv === "autonomic") return m.kind === "autonomic";
    if (lv === "none") return !levelsOf(k).length;
    return m.roots.adopted.indexOf(lv) >= 0 || (m.cranial || []).indexOf(lv) >= 0;
  }
  function rootColourOf(k){
    var m = D.muscles[k];
    if (m.roots.adopted.length) return IX.rc[midRoot(m.roots.adopted)];
    if (m.cranial && m.cranial.length) return IX.cc[m.cranial[0]];
    if (m.kind === "autonomic") return (Q() || {}).autonomic_colour;
    return null;
  }
  function dermOf(base){ var q = Q(); return q && q.dermatomes.regions[base]; }
  /* ---------- Q475 helpers: the cutaneous-nerve layer ---------- */
  function cutOf(base){ var c = C(); return c ? c.regions[base] || null : null; }
  function cutN(k){ var c = C(); return c && c.nerves[k]; }
  function cutColour(base){ var r = cutOf(base), c = C(); return r && r.dom && cutN(r.dom) ? cutN(r.dom).colour : (c && c.not_resolved_colour) || "#cfd4d8"; }
  function cutRegions(k, domOnly){ return Object.keys(IX.skinIds).filter(function(b){ var r = cutOf(b); return r && (r.dom === k || (!domOnly && r.also.indexOf(k) >= 0)); }); }
  function cutUnresolved(){ return Object.keys(IX.skinIds).filter(function(b){ var r = cutOf(b); return !r || r.status === "not_resolved"; }); }
  function cutSrc(k){ var c = C(); return (c && c.sources[k]) || (D.sources || {})[k] || null; }
  function cutSrcLink(k){
    var s = cutSrc(k); if (!s) return esc(k);
    var href = s.doi ? "https://doi.org/" + s.doi : s.pmid ? "https://pubmed.ncbi.nlm.nih.gov/" + s.pmid + "/" : null;
    return (href ? '<a href="' + esc(href) + '" target="_blank" rel="noopener" title="' + esc(s.citation + (s.note ? " -- " + s.note : "")) + '">' + esc(s.label) + "</a>" : '<span title="' + esc(s.citation) + '">' + esc(s.label) + "</span>") +
      (s.recalled ? ' <span class="inn-badge q" title="Not re-checked in a source this round">recalled / unverified</span>' : "");
  }
  function cutSrcShort(k){ var n = cutN(k); return n ? n.src.map(function(s){ var x = cutSrc(s); return x ? x.label : s; }).join(" + ") : ""; }
  function cutTag(k){ var n = cutN(k); return n ? '<button type="button" class="inn-tag inn-cutt" data-cutk="' + esc(k) + '" title="Paint this nerve\'s territory"><i class="sw" style="background:' + esc(n.colour) + '"></i>' + esc(n.label) + "</button>" : ""; }
  function skinName(base){ var ids = IX.skinIds[base] || []; return ids.length && IX.byId[ids[0]] ? IX.byId[ids[0]].name : pretty(base); }
  function present(ids){ return ids.filter(function(id){ return !!IX.byId[id]; }); }
  function onSide(ids, s){ return s ? ids.filter(function(id){ return sideOf(id) === s; }) : ids; }
  function midRoot(lv){ return lv && lv.length ? lv[(lv.length - 1) >> 1] : null; }
  function srcLabel(k){ var s = D.sources[k]; return s ? s.label : k; }
  function srcLink(k){
    var s = D.sources[k]; if (!s) return esc(k);
    var href = s.doi ? "https://doi.org/" + s.doi : s.pmid ? "https://pubmed.ncbi.nlm.nih.gov/" + s.pmid + "/" : null;
    return href ? '<a href="' + esc(href) + '" target="_blank" rel="noopener">' + esc(s.label) + "</a>" : esc(s.label);
  }
  function trunkMuscles(key){ return Object.keys(D.muscles).filter(function(k){ return D.muscles[k].trunks.indexOf(key) >= 0; }); }
  function rootMuscles(lv){ return Object.keys(D.muscles).filter(function(k){ return hasLevel(k, lv); }); }
  function rootSkin(lv){ lv = S() ? dermKey(lv) : lv; return Object.keys(IX.skinIds).filter(function(b){ var d = dermOf(b); return d && d.spans.indexOf(lv) >= 0; }); }
  function nerveMuscles(id){
    var out = {}, b = base(id), pn = IX.node[b];
    Object.keys(D.muscles).forEach(function(k){ if (D.muscles[k].nerve_structures.indexOf(id) >= 0) out[k] = 1; });
    /* Q533: a plexus mesh clicked on the model (root, trunk, division, cord, lumbosacral trunk, tibial / common fibular n.) marks what its
       chip marks (the node's downstream records, along each muscle's own roots); the registry's single-parent chain put every median /
       radial muscle under C5 / the upper trunk and none under C6-T1 or the middle / lower trunk */
    if (pn && pn.tier !== "outside" && Array.isArray(pn.muscles)) pn.muscles.forEach(function(k){ if (D.muscles[k]) out[k] = 1; });
    else (IX.chainSet[b] || []).forEach(function(k){ out[k] = 1; });
    ((D.q573 || {})[b] || []).forEach(function(k){ if (D.muscles[k]) out[k] = 1; });     // Q573: a motor nerve mesh no record names (the trunk of CN XI / VII / X, a named muscular branch)
    return Object.keys(out);
  }
  /* ---------- Q480: what a muscle takes at the chosen level, part by part ---------- */
  function level(){ return st.by === "plexus" ? "px:" + st.lv : st.by; }
  function partsOf(k){ var e = E() && D.q480.muscles[k]; return e ? e.parts : [{id:"all", label:"Whole muscle", nerves:null}]; }
  function nerveVal(key){
    var s = D.q480.sub_nerves[key]; if (s) return {key:key, colour:s.colour, label:s.label};
    var t = IX.tk[key]; return t ? {key:key, colour:t.colour, label:t.label} : null;
  }
  function groupVal(g){ var x = D.q480.groups[g]; return {key:"grp:" + g, colour:x.colour, label:x.label, he:x.he, group:1}; }
  function nodeVal(id){ var n = IX.node[id]; return n ? {key:id, colour:n.colour, label:n.label} : null; }
  function uniq(L){ var seen = {}; return L.filter(function(v){ if (!v || seen[v.key]) return false; seen[v.key] = 1; return true; }); }
  function rootVals(k, p){
    var m = D.muscles[k], lv = p.roots || (m.roots.adopted.length ? m.roots.adopted : (m.cranial || []).length ? m.cranial : m.kind === "autonomic" ? ["autonomic"] : ["none"]);
    return lv.map(function(l){ return {key:l, colour:lvColour(l), label:l === "none" ? "no level in source" : l}; });
  }
  /* the ancestors of a nerve at one tier of the brachial plexus, only along the muscle's own roots */
  function above(id, tier, R){
    function walk(strict){
      var out = [], front = [id], seen = {};
      while (front.length){
        var next = [];
        front.forEach(function(x){
          var n = IX.node[x]; if (!n || seen[x]) return; seen[x] = 1;
          if (n.tier === tier){ out.push(x); return; }
          (n.parents || []).forEach(function(q){ var P = IX.node[q]; if (P && (!strict || !R.length || !P.roots.length || P.roots.some(function(r){ return R.indexOf(r) >= 0; }))) next.push(q); });
        });
        front = next;
      }
      return out;
    }
    var L = walk(true); return L.length ? L : walk(false);
  }
  function tierVals(k, p, tier){
    if (tier === "root") return rootVals(k, p);
    var m = D.muscles[k], R = p.roots || m.roots.adopted, out = [];
    (p.nerves ? p.nerves.map(function(n){ return n.node || m.exit; }) : [m.exit]).forEach(function(id){
      if (!id) return;
      if (id.charAt(0) === "@"){ out.push(groupVal(id.slice(1))); return; }
      var n = IX.node[id]; if (!n) return;
      if (tier === "nerve" || n.tier === "outside"){ out.push(nodeVal(id)); return; }
      var px = IX.nodePlex[id];
      if (px === "brachial"){ var A = above(id, tier, R); if (A.length) A.sort(function(a, b){ return order(a) - order(b); }).forEach(function(x){ out.push(nodeVal(x)); }); else out.push(groupVal("brachial")); return; }
      if (tier === "division" && px !== "cervical"){            // the lumbosacral divisions are named on the nerves
        for (var x = n; x; x = IX.node[(x.parents || [])[0]]){ var d = /\((anterior|posterior) divisions\)/.exec(x.label); if (d){ out.push(groupVal(d[1] === "anterior" ? "ls_ant" : "ls_post")); return; } if (x.tier === "root") break; }
      }
      out.push(groupVal(px));
    });
    return uniq(out);
  }
  function order(id){ var L = IX.pos || (IX.pos = (function(){ var o = {}; (Q().plexus || []).forEach(function(p){ p.nodes.forEach(function(n, i){ o[n.id] = i; }); }); return o; })()); return L[id] || 0; }
  /* one record per part: {part, vals, alt} -- alt = the thin stripes (a common variant, a proprioceptive supply), nerve levels only */
  function rowsOf(k){
    var lv = level(), m = D.muscles[k];
    return partsOf(k).map(function(p){
      var vals = lv === "root" ? rootVals(k, p) : lv === "nerve" ? (p.nerves ? p.nerves.map(function(n){ return nerveVal(n.key); }) : [nerveVal(m.trunks[0])]) : tierVals(k, p, st.lv);
      var x = p.variant || p.sensory, alt = null;
      if (x && lv === "nerve") alt = nerveVal(x.key);
      else if (x && p.variant && lv === "px:nerve" && x.node) alt = nodeVal(x.node);
      vals = vals.filter(Boolean);
      return {part:p, vals:vals.length ? vals : [{key:"none", colour:GREY, label:"no record"}], alt:alt && !vals.some(function(v){ return v.key === alt.key; }) ? alt : null};
    });
  }
  function nerveLevel(){ var l = level(); return l === "nerve" || l === "px:nerve"; }
  function rgb(h){ var n = parseInt(h.slice(1), 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; }
  function structRows(k, id){ var g = D.q480.structures[id], R = rowsOf(k); return g && g.part != null ? [R[g.part]] : R; }
  /* Q516: the level / nerve a pick paints (the rest of the skin turns light grey), or null */
  function focusKey(){ var p = st.pick; if (!p) return null; if (st.layer === "derm" && p.kind === "root") return dermKey(p.key); if (st.layer === "cut" && p.kind === "cut" && p.key !== "nr") return p.key; return null; }
  function skinSplit(){
    var s = S(); if (!s) return null;
    var derm = st.layer === "derm", names = derm ? s.derm_levels : s.cut_nerves, f = focusKey(), pal = [], map = {};
    names.forEach(function(n, i){ var hx = derm ? lvColour(n) : (cutN(n) ? cutN(n).colour : GREY); if (f && n !== f) hx = "#d5d9dc"; pal[i] = rgb(hx); });
    var P8 = new Uint8Array(256 * 4), bit = derm ? 1 : 2, t0 = Date.now(), nl = 0, dh = {};      // Q520: the palette the shader reads the labels from
    for (var i = 0; i < 256; i++){ var c0 = pal[i] || [154, 163, 171]; P8[i*4] = c0[0]; P8[i*4+1] = c0[1]; P8[i*4+2] = c0[2]; P8[i*4+3] = 255; }
    Object.keys(IX.skin).forEach(function(id){
      var L = labs(id); if (!L) return;
      var a = derm ? L.d : L.c, out = new Uint8Array(L.vc * 4), sa = slotAttrs(id, a, L.vc, derm ? L.dz : L.cz);
      if (sa){        // Q520: r = a border along a mesh seam, g = the areola / nipple tint (Female page), the colour from the palette
        for (var v = 0; v < L.vc; v++){ out[v*4] = L.sb[v] & bit ? 255 : 0; out[v*4+1] = L.t ? L.t[v] : 0; out[v*4+3] = 255; }
        map[id] = {vcol:out, w:sa.w, l:sa.l, pal:P8, show:!!L.ill}; nl++; dh[sa.depth] = (dh[sa.depth] || 0) + 1; if (sa.depth < 7) (dh.low = dh.low || []).push(id + ':' + sa.depth);
        return;
      }
      for (v = 0; v < L.vc; v++){ var c = pal[a[v]] || [154, 163, 171]; out[v*4] = c[0]; out[v*4+1] = c[1]; out[v*4+2] = c[2]; out[v*4+3] = 255; }
      map[id] = {vcol:out, show:!!L.ill};
    });
    st.skinFocus = st.layer + ":" + f;
    st.lines = {n:nl, of:Object.keys(map).length, ms:Date.now() - t0, depth:dh};      // Q520: meshes drawn with border lines, and the time it took
    return map;
  }
  /* Q516: the labels at the clicked point: the ray hits the clicked skin mesh (posed vertices if posed), the hit triangle's nearest vertex */
  function pointAt(id){
    if (!lastPtr || Date.now() - lastPtr.t > 2000 || !api.ray || !api.geometry) return null;
    var L = labs(id), rec = IX.byId[id]; if (!L || !rec) return null;
    var g = null; try { g = api.geometry(rec.i); } catch (e){ g = null; }
    if (!g || !g.pos || !g.idx || g.pos.length !== L.vc * 3) return null;
    var P = g.pos; try { var pl = window.__poseLive ? window.__poseLive(rec.i) : null; if (pl && pl.length === P.length) P = pl; } catch (e2){}
    var r = null; try { r = api.ray({clientX:lastPtr.x, clientY:lastPtr.y}); } catch (e3){ r = null; }
    if (!r) return null;
    var o = r.o, d = r.d, I = g.idx, best = Infinity, bv = -1, tri = null, bc = null;
    for (var k = 0; k < I.length; k += 3){
      var a = I[k]*3, b = I[k+1]*3, c = I[k+2]*3;
      var e1x = P[b]-P[a], e1y = P[b+1]-P[a+1], e1z = P[b+2]-P[a+2], e2x = P[c]-P[a], e2y = P[c+1]-P[a+1], e2z = P[c+2]-P[a+2];
      var px = d[1]*e2z - d[2]*e2y, py = d[2]*e2x - d[0]*e2z, pz = d[0]*e2y - d[1]*e2x, det = e1x*px + e1y*py + e1z*pz;
      if (Math.abs(det) < 1e-9) continue;
      var iv = 1 / det, tx = o[0]-P[a], ty = o[1]-P[a+1], tz = o[2]-P[a+2], u = (tx*px + ty*py + tz*pz) * iv; if (u < 0 || u > 1) continue;
      var qx = ty*e1z - tz*e1y, qy = tz*e1x - tx*e1z, qz = tx*e1y - ty*e1x, w = (d[0]*qx + d[1]*qy + d[2]*qz) * iv; if (w < 0 || u + w > 1) continue;
      var t = (e2x*qx + e2y*qy + e2z*qz) * iv; if (t <= 0 || t >= best) continue;
      best = t; var z = 1 - u - w; bv = z >= u && z >= w ? I[k] : u >= w ? I[k+1] : I[k+2]; tri = [I[k], I[k+1], I[k+2]]; bc = [z, u, w];
    }
    if (bv < 0) return null;
    // Q524: the label the map shows at the point (the border field cut through the triangle); the vertex's own label becomes the neighbour
    var fd = fieldLabel(L.d, L.dz, tri, bc), fc = fieldLabel(L.c, L.cz, tri, bc);
    return {v:bv, d:fd, d2:fd !== L.d[bv] ? L.d[bv] : L.d2[bv], c:fc, c2:fc !== L.c[bv] ? L.c[bv] : L.c2[bv], t:L.t ? L.t[bv] : 0, p:[P[bv*3], P[bv*3+1], P[bv*3+2]].map(function(x){ return Math.round(x * 10) / 10; })};
  }
  function splitMap(){
    if (skinView()) return skinSplit();
    if (!E() || st.layer !== "myo") return null;
    var map = {};
    Object.keys(D.muscles).forEach(function(k){
      present(D.muscles[k].structures).forEach(function(id){
        var g = D.q480.structures[id]; if (!g) return;
        var R = structRows(k, id);
        if (R.every(function(r){ return !r.alt && r.vals.length === 1 && r.vals[0].colour === R[0].vals[0].colour; })) return;
        var stripes = nerveLevel();
        map[id] = {g:g, k:Math.max(4, Math.min(22, Math.round((g.hi - g.lo) / 12))), rows:R.map(function(r){
          if (stripes) return {b:[rgb(r.vals[0].colour)], s:r.vals[1] ? rgb(r.vals[1].colour) : r.alt ? rgb(r.alt.colour) : null, d:r.vals[1] ? 0.5 : 0.28};
          return {b:r.vals.map(function(v){ return rgb(v.colour); }), s:null, d:0};
        })};
      });
    });
    return map;
  }
  /* every value in use at this level, with its muscles: the legend's chips */
  function levelValues(){
    var out = {}, L = [];
    Object.keys(D.muscles).forEach(function(k){
      if (!present(D.muscles[k].structures).length) return;
      uniq([].concat.apply([], rowsOf(k).map(function(r){ return r.vals; }))).forEach(function(v){ if (!out[v.key]){ out[v.key] = {v:v, ms:[]}; L.push(out[v.key]); } out[v.key].ms.push(k); });
    });
    return L;
  }
  function pickVal(key){
    if (st.pick && st.pick.kind === "lvl" && st.pick.key === key){ clearPick(); render(); legendSync(); return; }
    var x = levelValues().filter(function(q){ return q.v.key === key; })[0]; if (!x) return;
    markMuscles(x.ms, null, [], {kind:"lvl", key:key, label:x.v.label, muscles:x.ms});
    st.view = null; render(); legendSync();
  }
  function setLv(v){
    if (!LV.some(function(t){ return t[0] === v; }) || !E() || st.lv === v) return;
    st.lv = v;
    if (st.by === "plexus"){
      if (st.pick && st.pick.kind !== "muscle"){ clearPick(); }
      applyColours(); legend(); render(); if (api && api.redraw) api.redraw();
    }
  }
  /* ---------- colour (the controller's own per-structure colours) ---------- */
  function colourMap(){
    var map = {};
    if (st.layer === "derm"){            // Q450: each skin region in its dominant dermatome's colour
      Object.keys(IX.skin).forEach(function(id){ map[id] = lvColour(dermOf(IX.skin[id]).dom).toLowerCase(); });
      return map;
    }
    if (st.layer === "cut"){             // Q475: each skin region in its dominant cutaneous nerve's colour; not resolved = neutral
      Object.keys(IX.skin).forEach(function(id){ map[id] = cutColour(IX.skin[id]).toLowerCase(); });
      return map;
    }
    Object.keys(IX.byId).forEach(function(id){ if (IX.byId[id].cat === "muscle") map[id] = GREY; });
    Object.keys(D.muscles).forEach(function(k){
      var m = D.muscles[k], hex = st.by === "nerve" ? (IX.tk[m.trunks[0]] || {}).colour : st.by === "plexus" ? (IX.node[m.exit] || {}).colour : rootColourOf(k);
      if (hex) present(m.structures).forEach(function(id){
        var h2 = hex, e = E();
        if (e && (st.by === "plexus" && st.lv !== "nerve")) h2 = structRows(k, id)[0].vals[0].colour;                                   // Q480: the chosen plexus level
        else if (e && e.muscles[k] && ((e.structures[id] || {}).part != null || e.muscles[k].single)){ var V = structRows(k, id)[0].vals; h2 = V[(V.length - 1) >> 1].colour; }   // a part that is a mesh of its own
        map[id] = h2.toLowerCase();
      });
    });
    return map;
  }
  function applyColours(){ var c = sel(); if (c && c.setModeColours) c.setModeColours(colourMap()); if (api && api.setModeSplit) api.setModeSplit(splitMap()); }
  /* ---------- marking (the controller's marks, the rest faded) ---------- */
  function markMuscles(keys, side, extra, pick){
    var c = sel(); if (!c) return 0;
    var ids = [];
    /* Q541: an unpaired structure (diaphragm, perineal body, anal sphincter on the mid-line) belongs to both sides: a click on the right or the
       left nerve marks it too. onSide() alone dropped it, so the phrenic mesh marked nothing and the pudendal mesh 5 of its 13 muscles */
    keys.forEach(function(k){ ids = ids.concat(present(D.muscles[k].structures).filter(function(id){ return !side || !sideOf(id) || sideOf(id) === side; })); });
    ids = ids.concat(present(extra || []));
    var n = c.markIds(ids, true, true, true);
    if (n) c.setGroup("oth", "fade", true);
    st.pick = n ? pick : null;
    return n;
  }
  function clearPick(){ var c = sel(); if (c && st.pick && !restoring) c.markIds([], true, true, true); st.pick = null; }
  /* Q453: the card's one-tap clear -- marks, card and the page selection go; the colouring and the view stay */
  function clearAll(){
    var c = sel(); st.pick = null; st.view = null;
    try { if (c && c.state && c.state().marks.length) c.markIds([], true, true, true); } catch (e){}
    st.lastSel = null; try { ctx.select(null); } catch (e2){}
    render(); legendSync(); if (api && api.redraw) api.redraw();
  }
  function pickTrunk(key){
    if (st.pick && st.pick.kind === "trunk" && st.pick.key === key){ clearPick(); render(); return; }
    var ms = trunkMuscles(key), t = IX.tk[key], nerves = [];
    ms.forEach(function(k){
      var m = D.muscles[k];
      m.nerve_structures.forEach(function(id){
        var b = base(id), mine = m.trunks.length === 1 || t.nerves.indexOf(b) >= 0 || b.indexOf(key) >= 0;
        if (mine && nerves.indexOf(id) < 0) nerves.push(id);
      });
    });
    markMuscles(ms, null, nerves, {kind:"trunk", key:key, muscles:ms});
    st.view = null;   /* Q453: the card shows the latest pick, never an older one */ render();
  }
  function pickRoot(lv){
    if (st.pick && st.pick.kind === "root" && st.pick.key === lv){ clearPick(); render(); legendSync(); return; }
    if (st.layer === "derm"){                       // Q450: the skin regions this dermatome touches
      var sk = rootSkin(lv), ids = [];
      sk.forEach(function(b){ ids = ids.concat(IX.skinIds[b]); });
      var c = sel(), n = c ? c.markIds(ids, true, true, true) : 0;
      if (n) c.setGroup("oth", "fade", true);
      st.pick = n ? {kind:"root", key:lv, muscles:[], skin:sk} : null;
      st.view = null; render(); legendSync(); return;
    }
    var ms = rootMuscles(lv), xn = [];
    if (/^CN/.test(lv)) ms.forEach(function(k){ var m = D.muscles[k]; if (m.kind === "cranial") m.nerve_structures.forEach(function(id){ if (xn.indexOf(id) < 0) xn.push(id); }); });   // Q453: the cranial nerve's own meshes lit with its muscles
    markMuscles(ms, null, xn, {kind:"root", key:lv, muscles:ms});
    st.view = null;   /* Q453: the card shows the latest pick, never an older one */ render(); legendSync();
  }
  /* Q450: a plexus node (root, trunk, division, cord, branch) or an outside group marks every muscle downstream of it */
  function pickNode(id){
    if (st.pick && st.pick.kind === "node" && st.pick.key === id){ clearPick(); render(); legendSync(); return; }
    var n = IX.node[id]; if (!n) return;
    if (!n.muscles.length){ clearPick(); var c0 = sel(); try { if (c0 && c0.state().marks.length) c0.markIds([], true, true, true); } catch (e){}   // Q453: a cutaneous (sensory) nerve: nothing to mark, the card says why
      st.pick = {kind:"node", key:id, muscles:[], empty:true}; st.view = null; render(); legendSync(); return; }
    markMuscles(n.muscles, null, [], {kind:"node", key:id, muscles:n.muscles});
    st.view = null;   /* Q453: the card shows the latest pick, never an older one */ render(); legendSync();
  }
  /* Q450: one muscle (from the search list or a click on the model): marked, the rest faded, its card open */
  function pickMuscle(k, id){
    var m = D.muscles[k]; if (!m) return false;
    id = id || onSide(present(m.structures), "r")[0] || present(m.structures)[0];
    if (!id) return false;
    markMuscles([k], null, [], {kind:"muscle", key:k, muscles:[k]});
    st.view = {kind:"muscle", key:k, id:id, side:sideOf(id)};
    return true;
  }
  /* Q453: a click on the model marks the region UNDER THE POINTER, on that side only (it marked both sides before, so the other side lit
     up too); a search result has no side: both sides are marked and the card says so */
  function pickSkin(base, id, clicked){
    var ids = IX.skinIds[base] || []; if (!ids.length) return false;
    id = id || onSide(ids, "r")[0] || ids[0];
    var side = clicked ? sideOf(id) : null, mark = side ? [id] : ids;
    var c = sel(), n = c ? c.markIds(mark, true, true, true) : 0;
    if (n) c.setGroup("oth", "fade", true);
    st.pick = n ? {kind:"skin", key:base, muscles:[], skin:[base], side:side} : null;
    st.view = {kind:"skin", base:base, id:id, side:side, both:!side};
    return true;
  }
  /* Q475: a cutaneous nerve (legend chip, search, a card's tag, a click on its structure): its territory -- the regions it dominates and the
     ones it shares -- marked on both sides, the rest faded; its card opens. Again: off. "nr" = the regions left not resolved. */
  function pickCut(k){
    if (st.pick && st.pick.kind === "cut" && st.pick.key === k){ clearPick(); st.view = null; render(); legendSync(); return true; }
    if (k !== "nr" && !cutN(k)) return false;
    var sk = k === "nr" ? cutUnresolved() : cutRegions(k), ids = [];
    sk.forEach(function(b){ ids = ids.concat(IX.skinIds[b]); });
    var c = sel(), n = c ? c.markIds(ids, true, true, true) : 0;
    if (n) c.setGroup("oth", "fade", true); else if (c){ try { if (c.state().marks.length) c.markIds([], true, true, true); } catch (e){} }
    st.pick = {kind:"cut", key:k, muscles:[], skin:sk, dom:k === "nr" ? sk.length : cutRegions(k, true).length};
    st.view = {kind:"cutn", key:k};
    render(); legendSync(); if (api && api.redraw) api.redraw();
    return true;
  }
  /* Q475: "Show nerve" -- the nerve's own structures on this page (the side of the card's region, if it has one) marked, the skin faded so
     they show through; the card stays. A nerve with no structure on this page says so instead (button disabled). */
  function showNerve(k){
    var L = (IX.cutStr[k] || []).slice(), s = st.view && st.view.kind === "skin" ? st.view.side : null;
    if (s){ var one = L.filter(function(id){ var x = sideOf(id); return !x || x === s; }); if (one.length) L = one; }
    var c = sel(), n = c && L.length ? c.markIds(L, true, true, true) : 0;
    if (!n) return 0;
    c.setGroup("oth", "fade", true);
    st.pick = {kind:"cutnerve", key:k, muscles:[], skin:[], ids:L.length};
    if (st.view) st.view.shown = k;
    render(); legendSync(); if (api && api.redraw) api.redraw();
    return n;
  }
  function choose(kind, key){              // a search result: mark it, open its card, select it on the model (the quick card opens)
    if (kind === "c") return pickCut(key);  // Q475: a cutaneous nerve: its territory painted, its card open
    var ok = kind === "s" ? pickSkin(key) : pickMuscle(key);
    if (!ok) return false;
    st.lastSel = st.view.id;
    try { ctx.select(st.view.id); } catch (e){}
    render(); legendSync();
    if (api && api.redraw) api.redraw();
    return true;
  }
  function pickNerve(id){
    var ms = nerveMuscles(id);
    markMuscles(ms, sideOf(id), [id], {kind:"nerve", key:id, muscles:ms});
    st.view = {kind:"nerve", id:id, muscles:ms};
  }
  /* ---------- Q453: a click through the mode's fade ----------
     The mode fades everything it did not mark; the engine clicks THROUGH a faded structure, while bone keeps its fade floor (Q430) and so
     stays clickable -- a click on a faded muscle or skin region lying over a bone selected the bone ("strange reactions"). When the
     engine's pick is not one of this mode's structures, the frontmost VISIBLE structure under the pointer, faded ones included (the
     engine's pick with {all:true}), is taken if it is one of the mode's own: a skin region in the dermatome view, a muscle or a nerve in
     the muscle view. */
  /* Q533: a plexus mesh (a trunk, a division, the lumbosacral trunk ...) is a nerve of this mode even when the registry's single-parent chain
     gives it no muscle -- the middle trunk read as "nothing of this mode" */
  function isNerve(id){ var pn = IX.node[base(id)]; return !!(IX.nerveIds[id] || IX.chainSet[base(id)] || (D.q573 || {})[base(id)] || (pn && pn.tier !== "outside" && pn.muscles && pn.muscles.length)); }
  function mine(id){ return st.layer === "derm" ? !!IX.skin[id] : st.layer === "cut" ? !!(IX.skin[id] || IX.cutIds[id]) : !!(IX.s2m[id] || isNerve(id)); }
  function throughFade(id){
    if (!lastPtr || Date.now() - lastPtr.t > 2000 || !api.pick) return null;
    try {
      var h = api.pick({clientX:lastPtr.x, clientY:lastPtr.y}, {all:true}), r2 = h ? (api.list() || [])[h.i] : null;
      if (!r2 || r2.id === id || !mine(r2.id)) return null;
      try { ctx.select(r2.id); } catch (e1){}       // the quick card follows the engine's selection by itself (this mode never touches it)
      return r2.id;
    } catch (err){ return null; }
  }
  /* ---------- the page's selection drives the panel ---------- */
  function follow(){
    var id = null; try { id = ctx.selectedId(); } catch (e){ id = null; }
    var again = id && id === st.lastSel && skinView() && S() && IX.skin[id] && lastPtr && lastPtr.t !== st.ptT;     // Q516: another point on the same skin mesh
    if (id === st.lastSel && !again) return;
    st.lastSel = id; if (lastPtr) st.ptT = lastPtr.t;
    if (!id){ render(); return; }
    if (!IX.s2m[id] && !IX.skin[id] && !isNerve(id) && !IX.cutIds[id]){ var alt = throughFade(id); if (alt){ id = alt; st.lastSel = alt; } }
    /* Q450: a click on a muscle (or, in the dermatome view, a skin region) marks it as the search list does */
    if (st.layer === "cut" && IX.skin[id]){ pickSkin(IX.skin[id], id, true); st.view.shown = null; st.view.pt = pointAt(id); }        // Q475: a skin region: its nerve card (Q516: + the nerve at the point)
    else if (st.layer === "cut" && IX.cutIds[id]){                                                           // Q475: a cutaneous nerve on the model
      var ks = IX.cutIds[id];
      if (ks.length === 1){ pickCut(ks[0]); return; }
      clearPick(); st.view = {kind:"cutmulti", id:id, keys:ks};                                              // a trunk shared by several cutaneous nerves: pick one
    }
    else if (st.layer === "cut"){ clearPick(); st.view = {kind:"other", id:id}; }                            // Q475: anything else: nothing of this layer
    else if (IX.s2m[id]){ if (!(st.pick && st.pick.kind === "muscle" && st.pick.key === IX.s2m[id])) pickMuscle(IX.s2m[id], id); st.view = {kind:"muscle", key:IX.s2m[id], id:id, side:sideOf(id)}; }
    else if (IX.skin[id] && st.layer === "derm"){ pickSkin(IX.skin[id], id, true); st.view.pt = pointAt(id); }     // Q516: + the dermatome at the point
    else if (isNerve(id)) pickNerve(id);
    else { clearPick(); st.view = {kind:"other", id:id}; }   // Q453: nothing of this mode under the pointer: the old marks go (the card says so)
    render(); legendSync();
    if (api && api.redraw) api.redraw();
  }
  /* ---------- the panel ---------- */
  function lineText(lineId){
    var L = D.lines[lineId]; if (!L) return lineId;
    var px = [L.from, L.to].filter(function(k){ return D.landmarks[k] && D.landmarks[k].kind === "soft_tissue"; });
    return esc(L.label) + (px.length ? ' <span class="inn-badge q" title="' + esc(px.map(function(k){ return D.landmarks[k].label + ": " + D.landmarks[k].proxy; }).join(" | ")) + '">proxy</span>' : "");
  }
  function badgeText(m, iz, b){
    var L = D.lines[iz.line] || {}, src = (iz.src || []).map(srcLabel).join(", ");
    var t = "Innervation zone — rule-based. Level = " + pctText(iz.pct) + " of " + (L.label || iz.line) + " (" + src + (iz.cite ? ", " + iz.cite : "") +
            "), measured on this body's own bones.";
    if (b && b.proxy) t += " Proxy landmark: " + b.proxy.map(function(k){ return (D.landmarks[k] || {}).label + " (" + ((D.landmarks[k] || {}).proxy || "") + ")"; }).join("; ") + ".";
    if (b && b.proj) t += " Projected from a skin line (" + b.proj.method + ", bound " + b.proj.bound_mm + " mm): " + b.proj.rule;
    if (iz.note) t += " Note: " + iz.note + ".";
    return t;
  }
  function bandOf(key, i, s){ return (IX.bm[key + "|" + s] || []).filter(function(b){ return b.iz === i; })[0] || null; }
  function rootTags(lv, main){ var M = {}; (main || []).forEach(function(x){ M[x.lv] = 1; });
    return lv.map(function(r){ return '<span class="inn-tag lv' + (M[r] ? " main" : "") + '" style="background:' + esc(IX.rc[r] || "#888") + (M[r] ? ";box-shadow:0 0 0 2px #fff,0 0 0 3.5px #1f2937" : "") + '"' + (M[r] ? ' title="Main root in a source (see below)"' : "") + ">" + esc(r) + (M[r] ? " ★" : "") + "</span>"; }).join(""); }
  /* Q521: the main root(s) the sources name (ISNCSCI key muscle, EMG / root-stimulation studies), each with its source; sources may disagree */
  function mainHtml(R){
    var L = R.main || []; if (!L.length) return '<div class="inn-sub" data-inn="main">Main root: not marked by the sources used.</div>';
    var by = {}; L.forEach(function(x){ (by[x.lv] = by[x.lv] || []).push(x.src); });
    return '<div class="inn-sub" data-inn="main"><b>Main root</b> (by source): ' + Object.keys(by).map(function(l){ return esc(l) + " ★ — " + by[l].map(srcLink).join(", "); }).join(" · ") +
           (Object.keys(by).length > 1 ? " <i>(the sources differ)</i>" : "") + "</div>";
  }
  /* Q521: a nerve named per side (the recurrent laryngeal nn.) -- the card of one side shows that side's nerve only */
  function sideNerves(m, s){
    if (!s) return m.nerve;
    var L = m.nerve.filter(function(n){ var q = /_([lr])$/.exec(n.id); return !q || q[1] === s || !m.nerve.some(function(o){ return o.id === n.id.slice(0, -1) + s; }); });
    return L.length ? L : m.nerve;
  }
  function muscleHtml(v){
    var k = v.key, m = D.muscles[k], s = v.side, R = m.roots, h = [];
    var tcol = m.trunks.map(function(t){ var T = IX.tk[t]; return T ? '<span class="inn-tag"><i style="display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:5px;background:' + esc(T.colour) + '"></i>' + esc(T.label) + "</span>" : ""; }).join("");
    h.push('<h3 data-inn="muscle-name">' + esc(m.name) + (s ? ' <span class="inn-sub">(' + (s === "r" ? "right" : "left") + ")</span>" : "") + "</h3>");
    if (v.id && (IX.byId[v.id] || {}).name && IX.byId[v.id].name !== m.name) h.push('<div class="inn-sub">' + esc(IX.byId[v.id].name) + "</div>");
    if (Q()) h.push('<div class="inn-sub" data-inn="group">' + esc(groupLabel(groupOf(k))) + (m.he ? ' · <span dir="rtl">' + esc(m.he) + "</span>" : "") +
           (m.kind === "cranial" ? ' <span class="inn-badge q">cranial nerve</span>' : m.kind === "autonomic" ? ' <span class="inn-badge aut">autonomic · smooth muscle</span>' :
            !levelsOf(k).length ? ' <span class="inn-badge q">no level in source</span>' : m.segmental ? ' <span class="inn-badge q">segmental</span>' : "") + "</div>");
    h.push('<dl class="inn-kv"><dt>Nerve</dt><dd data-inn="nerve">' + esc(sideNerves(m, s).map(function(n){ return n.label; }).join(" + ")) + "</dd>");
    if (m.branch) h.push("<dt>Branch</dt><dd>" + esc(m.branch) + "</dd>");
    var pn = m.parts.filter(function(p){ return p.nerve; });
    if (pn.length) h.push('<dt>Part nerves</dt><dd data-inn="parts">' + pn.map(function(p){ return esc(pretty(p.id)) + ": " + esc(IX.lab[p.nerve] || pretty(p.nerve)); }).join("<br>") + "</dd>");
    h.push('<dt>Trunk</dt><dd class="inn-tags">' + tcol + "</dd>");
    if (!R.adopted.length){             // Q450: a cranial nerve, an autonomic (smooth) muscle, or no level in the source: said, never guessed
      var cn = (m.cranial || []).map(function(c){ return '<span class="inn-tag lv" style="background:' + esc(IX.cc[c] || GREY) + '">' + esc(c) + "</span>"; }).join("");
      h.push('<dt>Roots</dt><dd><span class="inn-tags" data-inn="roots">' + (cn || (m.kind === "autonomic" ? '<span class="inn-tag lv" style="background:' + esc(lvColour("autonomic")) + '">autonomic</span>' :
             '<span class="inn-tag" data-inn="nolevel">no segmental level in the source</span>')) + '</span><div class="inn-sub" data-inn="range">' + esc(R.rule || "") +
             (R.text ? " Record: " + esc(R.text) : "") + "</div>" +
             (R.proprioceptive && R.proprioceptive.length ? '<div class="inn-sub">Spinal ' + esc(R.proprioceptive.join(", ")) + ": proprioceptive fibres only (not motor).</div>" : "") + "</dd>");
      if (m.autonomic){ var A = m.autonomic; h.push('<dt>Autonomic</dt><dd data-inn="autonomic">' + (A.sympathetic ? "<div><b>Sympathetic:</b> " + esc(A.sympathetic) + "</div>" : "") +
             (A.parasympathetic ? "<div><b>Parasympathetic:</b> " + esc(A.parasympathetic) + "</div>" : "") + (A.somatic ? '<div class="inn-sub">' + esc(A.somatic) + "</div>" : "") + "</dd>"); }
      h.push("</dl>");
    } else
    h.push('<dt>Roots</dt><dd><span class="inn-tags" data-inn="roots">' + rootTags(R.adopted, R.main) + '</span><div class="inn-sub" data-inn="range">adopted ' + esc(R.text || R.adopted.join("-")) +
           " · range across sources " + esc(R.range || "") + (m.segmental ? " · segmental: each part by its own level" : "") + "</div>" + mainHtml(R) +
           (m.c1_via_xii ? '<div class="inn-sub" data-inn="c1xii">C1 fibres carried by the hypoglossal n. (CN XII): coloured by CN XII as a nerve, by the C1 root in the plexus view.</div>' : "") +
           ((m.cranial || []).length ? '<div class="inn-sub">With ' + esc(m.cranial.join(", ")) + ".</div>" : "") + "</dd></dl>");
    if (E()) h.push(drawnHtml(k));
    var path = pathHtml(m);
    if (path) h.push('<div class="inn-path" data-inn="path"><b>Plexus path</b> ' + path + "</div>");
    if (m.q450) h.push('<div class="inn-cite" data-inn="src">Nerve and roots: ' + (m.src || []).map(srcLink).join(", ") +
           (m.recalled ? ' <span class="inn-badge q" title="Entered from a textbook for a page structure with no repository record; the page was not re-checked this round">recalled / unverified</span>' : "") +
           (m.rule_based ? ' <span class="inn-badge" title="The level range is our rule (the segments its attachments span), not a sourced range">rule-based / our convention</span>' : "") + "</div>" +
           (m.note ? '<p class="inn-hint" style="font-size:12px">' + esc(m.note) + "</p>" : ""));
    if (R.per_source && R.per_source.length) h.push("<details><summary>Roots by source (" + R.per_source.length + ")</summary><ul class=\"inn-list\">" + R.per_source.map(function(p){
      return '<li title="' + esc(p.note) + '">' + srcLink(p.src) + ": " + esc(p.levels.join(", ") || "no level named") + (p.note ? ' <span class="inn-sub">— ' + esc(p.note) + "</span>" : "") + "</li>"; }).join("") + "</ul>" +
      (R.rule ? '<p class="inn-rule">' + esc(R.rule) + "</p>" : "") + "</details>");
    if (R.conflict && R.conflict.length) h.push('<ul class="inn-conf">' + R.conflict.map(function(c){ return "<li>" + esc(typeof c === "string" ? c : JSON.stringify(c)) + "</li>"; }).join("") + "</ul>");
    h.push("<h4>Innervation zones (" + m.iz.length + ")</h4>");
    if (!m.iz.length) h.push('<p class="inn-hint">' + esc(m.iz_decision || "No innervation-zone level in the sources used.") + "</p>");
    m.iz.forEach(function(iz, i){
      var b = s ? bandOf(k, i, s) : null, stt = b ? b.st : "";
      var badge = stt === "placed" && b.proj ? '<span class="inn-badge proj" title="' + esc(badgeText(m, iz, b)) + '">projected from a skin line</span>' :
                  stt === "placed" ? '<span class="inn-badge" title="' + esc(badgeText(m, iz, b)) + '">rule-based</span>' :
                  stt === "failed" ? '<span class="inn-badge fail" title="' + esc(b.reason || "") + '">not placed</span>' :
                  stt === "qualitative" ? '<span class="inn-badge q">site only</span>' : "";
      h.push('<div class="inn-band" data-inn-band="' + i + '"><div><span class="t">' + esc(pretty(iz.part)) + "</span> · " + esc(pctText(iz.pct)) + " " + badge + "</div>" +
             '<div class="inn-sub">' + lineText(iz.line) + "</div>" +
             (stt === "failed" ? '<div class="inn-sub">Not placed on this body: ' + esc(b.reason) + "</div>" : "") +
             (b && b.note ? '<div class="inn-sub">' + esc(b.note) + "</div>" : "") +
             (iz.note ? '<div class="inn-sub">' + esc(iz.note) + "</div>" : "") +
             '<div class="inn-cite">' + (iz.src || []).map(srcLink).join(", ") + (iz.cite ? " · " + esc(iz.cite) : "") + "</div></div>");
    });
    var same = m.iz_other.filter(function(o){ return o.agreement !== "not_comparable"; }), diff = m.iz_other.filter(function(o){ return o.agreement === "not_comparable"; });
    function oRow(o){ return "<li>" + srcLink(o.src) + ": " + esc(pctText(o.pct)) + (o.line ? " of " + esc((D.lines[o.line] || {}).label || o.line) : "") + " · " + esc(o.kind || "") +
      (o.part ? " (" + esc(pretty(o.part)) + ")" : "") + ' <span class="inn-ag ' + esc(o.agreement) + '">' + esc(pretty(o.agreement)) + "</span>" + (o.note ? '<br><span class="inn-sub">' + esc(o.note) + "</span>" : "") + "</li>"; }
    if (same.length) h.push('<h4>Other sources, same line</h4><ul class="inn-list" data-inn="agree">' + same.map(oRow).join("") + "</ul>");
    if (diff.length) h.push("<details><summary>Other sources, different lines (" + diff.length + ")</summary><ul class=\"inn-list\">" + diff.map(oRow).join("") + "</ul></details>");
    if (m.iz_decision && m.iz.length) h.push('<p class="inn-rule">' + esc(m.iz_decision) + "</p>");
    if (m.conflicts && m.conflicts.length) h.push('<h4>Conflicts</h4><ul class="inn-conf" data-inn="conflicts">' + m.conflicts.map(function(c){ return "<li>" + esc(c) + "</li>"; }).join("") + "</ul>");
    if (window.__poseAtRest === false) h.push('<p class="inn-hint">The IZ markers are drawn on the rest pose only.</p>');
    return h.join("");
  }
  function listHtml(title, keys, side){
    var h = ["<h3>" + title + "</h3>"];
    if (!keys.length){ h.push('<p class="inn-hint">None of the ' + Object.keys(D.muscles).length + " muscles in this mode is supplied by it.</p>"); return h.join(""); }
    h.push('<div class="inn-sub">' + keys.length + " muscle" + (keys.length === 1 ? "" : "s") + " selected, the rest faded. Pick one:</div>");
    h.push('<ul class="inn-list" data-inn="mlist">' + keys.map(function(k){
      var id = onSide(present(D.muscles[k].structures), side || "r")[0] || present(D.muscles[k].structures)[0];
      return id ? '<li><button type="button" data-sel="' + esc(id) + '">' + esc(D.muscles[k].name) + "</button></li>" : "";
    }).join("") + "</ul>");
    return h.join("");
  }
  /* ---------- Q450: the plexus path of a muscle (root -> trunk -> division -> cord -> branch), from the sidecar's plexus tree ---------- */
  function pathTiers(m, exit){
    var e = IX.node[exit || m.exit]; if (!e || e.tier === "outside") return null;
    var tiers = [], front = [e], seen = {}, R = m.roots.adopted;
    while (front.length){
      tiers.unshift(front);
      var next = [];
      front.forEach(function(n){ (n.parents || []).forEach(function(p){
        var P = IX.node[p]; if (!P || seen[p]) return;
        if (R.length && P.roots.length && !P.roots.some(function(r){ return R.indexOf(r) >= 0; })) return;   // only the parents its roots run through
        seen[p] = 1; next.push(P);
      }); });
      front = next;
    }
    return tiers;
  }
  function pathHtml(m){
    var L = [path1(m)], seen = {}; seen[m.exit] = 1;            // Q480: a second nerve has a path of its own
    if (E()) partsOf(Object.keys(D.muscles).filter(function(k){ return D.muscles[k] === m; })[0]).forEach(function(p){ (p.nerves || []).forEach(function(n){
      if (!n.node || n.node.charAt(0) === "@" || seen[n.node] || !IX.node[n.node] || (m.exit === "sciatic_n" && partsOf(IX.s2m[m.structures[0]]).length < 2)) return;
      seen[n.node] = 1; L.push('<div class="inn-path2"><span class="inn-sub">' + esc(n.label) + ":</span> " + path1({exit:n.node, roots:p.roots ? {adopted:p.roots} : m.roots}) + "</div>");
    }); });
    return L.join("");
  }
  /* Q480: the card's own legend -- each part, its colour(s) at the chosen level, and how it was drawn */
  function sw(R){
    var c = R.vals.map(function(v){ return v.colour; }), bg = c[0];
    if (c.length > 1) bg = nerveLevel() ? "repeating-linear-gradient(90deg," + c[0] + " 0 4px," + c[1] + " 4px 8px)" : "linear-gradient(90deg," + c.map(function(x, i){ return x + " " + (100 * i / c.length) + "% " + (100 * (i + 1) / c.length) + "%"; }).join(",") + ")";
    else if (R.alt) bg = "repeating-linear-gradient(90deg," + R.alt.colour + " 0 2px," + c[0] + " 2px 8px)";
    return '<i class="inn-sw" style="background:' + esc(bg) + '"></i>';
  }
  function variantText(x){ return x.pct != null ? "common variant, " + x.pct + " %" : "variant reported"; }
  function drawnHtml(k){
    var e = D.q480.muscles[k], R = rowsOf(k), nl = nerveLevel(), multi = R.length > 1 || R[0].vals.length > 1 || R[0].alt;
    if (!multi && !(e && e.rule)) return "";
    var h = ['<div class="inn-band" data-inn="drawn"><div class="t">Colours on the model · צבעים במודל <span class="inn-badge" title="' + esc(D.q480.convention) + '">rule-based / our convention</span></div>'];
    R.forEach(function(r){
      var p = r.part, x = p.variant || p.sensory;
      h.push('<div class="inn-dr">' + sw(r) + "<span><b>" + esc(p.label) + "</b>: " + (nl && p.nerves ? p.nerves.map(function(n){ return esc(n.label); }).join(" + ") : r.vals.map(function(v){ return esc(v.label); }).join(", ")) +
        (x && nl ? '<br><span class="inn-sub" data-inn="variant">' + (p.variant ? "<b>" + esc(variantText(x)) + "</b> · " : "") + esc(x.label) + ": " + esc(x.text) + " (" + (x.src || []).map(srcLink).join(", ") + ")</span>" : "") + "</span></div>");
    });
    if (e && e.rule && (R.length > 1 || nl)) h.push('<p class="inn-rule"><b>Rule.</b> ' + (R.length > 1 ? esc(D.q480.border) : "") + esc(e.rule) + " <b>Error.</b> " + esc(e.err) + " (" + (e.src || []).map(srcLink).join(", ") + ")</p>");
    if (!nl && R.some(function(r){ return r.vals.length > 1; })) h.push('<p class="inn-rule">' + (level() === "root" || st.lv === "root" ? esc(D.q480.band_rule) : "Several at this level: equal bands along the muscle in plexus order; the band positions are our convention, not measured territories.") + "</p>");
    return h.join("") + "</div>";
  }
  function path1(m){
    var t = pathTiers(m);
    if (!t){ var o = IX.node[m.exit]; return o ? '<span class="inn-tag"><i class="sw" style="background:' + esc(o.colour) + '"></i>' + esc(o.label) + "</span>" : ""; }
    return t.map(function(tier){ return tier.map(function(n){ return '<button type="button" class="inn-tag inn-pn" data-node="' + esc(n.id) + '" title="Select every muscle downstream of ' + esc(n.label) + '"><i class="sw" style="background:' + esc(n.colour) + '"></i>' + esc(n.label) + "</button>"; }).join(" / "); }).join(' <span class="inn-ar">&rarr;</span> ');
  }
  /* Q516: the card's first row after a click on the skin -- the label AT the point, and the neighbour if the point is in the border band */
  function dtag(lv){ return '<span class="inn-tag lv" style="background:' + esc(lvColour(lv)) + '">' + esc(lv) + "</span>"; }
  /* Q520: the Female page's nipple (its own mesh) and areola (a tint of the skin) in the skin layers keep their "illustrative" badge */
  function illHtml(v){
    var L = v && v.id ? labs(v.id) : null, pt = v && v.pt, sd = sideOf(v && v.id) || (pt && pt.p && pt.p[0] < 0 ? "l" : "r");
    var k = L && L.ill ? L.ill : pt && pt.t >= 128 ? "areola" : null; if (!k) return "";
    var id = k + "_" + sd, V = window.NMSKVariants, b = V && V.badge ? V.badge(id) : "";
    return '<dt>Shape</dt><dd data-inn="ill">' + (k === "nipple" ? "Nipple" : "Areola") + " " + (b || '<span class="inn-badge q">illustrative shape (sculpted reference, not measured)</span>') +
           '<div class="inn-sub">painted with the labels of the skin point here (rule-based / our convention)</div></dd>';
  }
  function ptDermHtml(v){
    var s = S(), pt = v && v.pt; if (!s || !pt) return illHtml(v);
    var a = s.derm_levels[pt.d], b = pt.d2 < 255 ? s.derm_levels[pt.d2] : null;
    return '<dt>At this point</dt><dd data-inn="pt-derm"><span class="inn-tags">' + dtag(a) + "</span>" +
           (b ? ' <span class="inn-sub">within ' + s.bands_mm.derm + ' mm of the border with</span> <span class="inn-tags" data-inn="pt-derm2">' + dtag(b) + "</span>" : "") +
           '<div class="inn-sub">painted per vertex between landmarks of this body (rule-based / our convention)</div></dd>' + illHtml(v);
  }
  function ptCutHtml(v){
    var s = S(), pt = v && v.pt; if (!s || !pt) return illHtml(v);
    var a = s.cut_nerves[pt.c], b = pt.c2 < 255 ? s.cut_nerves[pt.c2] : null;
    return '<dt>At this point</dt><dd data-inn="pt-cut"><span class="inn-tags">' + cutTag(a) + "</span>" +
           (b ? ' <span class="inn-sub">within ' + s.bands_mm.cut + ' mm of the border with</span> <span class="inn-tags" data-inn="pt-cut2">' + cutTag(b) + "</span>" : "") +
           '<div class="inn-sub">dermatome at the same point: ' + dtag(s.derm_levels[pt.d]) + "</div></dd>" + illHtml(v);
  }
  function keyPts(b){ var s = S(); if (!s) return null; return Object.keys(s.key_points).filter(function(l){ return IX.skin[s.key_points[l].mesh] === b; }); }
  function skinHtml(v){
    var d = dermOf(v.base), q = Q(), De = q.dermatomes, h = [];
    h.push('<h3 data-inn="skin-name">' + esc(skinName(v.base)) + (sideOf(v.id) ? ' <span class="inn-sub">(' + (sideOf(v.id) === "r" ? "right" : "left") + ")</span>" : "") + "</h3>");
    h.push('<dl class="inn-kv">' + ptDermHtml(v) + '<dt>' + (v.pt ? "This region" : "Dermatome") + '</dt><dd><span class="inn-tags" data-inn="derm">' + '<span class="inn-tag lv" style="background:' + esc(lvColour(d.dom)) + '">' + esc(d.dom) + "</span></span>" +
           '<div class="inn-sub">' + (S() ? "the level covering most of this region's area (the skin is painted per vertex)" : "the colour: the level covering most of this region (our reading of the map)") + '</div></dd>');
    h.push('<dt>Touches</dt><dd class="inn-tags" data-inn="spans">' + d.spans.map(function(l){ return '<span class="inn-tag lv" style="background:' + esc(lvColour(l)) + '">' + esc(l) + "</span>"; }).join("") + "</dd>");
    // Q524: the key points located on this region's skin, plus the ones the Q450 key-point table assigns to this region (T10: the umbilicus;
    // on this body the point is located at the midclavicular line, on the abdomen beside it)
    var kq = keyPts(v.base), kp = (kq || []).slice();
    Object.keys(De.key_points).forEach(function(l){ if (De.key_points[l].region === v.base && kp.indexOf(l) < 0) kp.push(l); });
    if (kp.length) h.push('<dt>Key point</dt><dd data-inn="keypoint">' + kp.map(function(l){ var k5 = S() && S().key_points[l]; return "<b>" + esc(l) + "</b>: " + esc(k5 ? k5.text : De.key_points[l].where) + (k5 && IX.skin[k5.mesh] !== v.base ? ' <span class="inn-sub">(on this body the point lies on the ' + esc(skinName(IX.skin[k5.mesh] || "")) + " skin)</span>" : ""); }).join("<br>") + ' <span class="inn-sub">(ISNCSCI 2019, located on this body)</span></dd>');
    h.push("</dl>");
    h.push('<p class="inn-rule" data-inn="conv"><b>Convention.</b> ' + esc(De.convention) + "</p>");
    h.push('<p class="inn-rule" data-inn="bound"><b>Error bound.</b> ' + esc(De.error_bound) + "</p>");
    h.push('<div class="inn-cite">' + De.src.map(srcLink).join(", ") + (S() ? ' <span class="inn-badge" title="Key sensory points: ISNCSCI 2019, read on PMC">key points verified</span>' : "") + ' <span class="inn-badge q" title="The Lee et al. 2008 map figure was not reachable: the band layout between the key points is recalled from it">band layout recalled / unverified</span></div>');
    return h.join("");
  }
  /* ---------- Q475: the cutaneous-nerve cards ---------- */
  var CONV_BADGE = '<span class="inn-badge" data-inn="cut-conv" title="The page\'s skin regions are coarse: which nerve a region is given is our region-level reading of the textbook territories, not a measurement">rule-based / our convention</span>';
  function showBtn(k){
    var n = (IX.cutStr[k] || []).length;
    return '<button type="button" class="inn-shown" data-shownerve="' + esc(k) + '"' + (n ? ' title="Select this nerve on the model (the skin fades so it shows)"' : ' disabled title="This nerve is not modelled as its own structure on this page"') + ">" +
      (n ? "Show nerve · הצג עצב" : "Not modelled on this page") + "</button>";
  }
  function nerveKv(k){
    var N = cutN(k);
    return "<dt>Origin</dt><dd data-inn=\"cut-origin\">" + esc(N.origin) + "</dd><dt>Roots</dt><dd data-inn=\"cut-roots\">" + esc(N.roots) + "</dd>";
  }
  function cutSkinHtml(v){
    var r = cutOf(v.base), d = dermOf(v.base), De = Q().dermatomes, Cq = C(), h = [];
    h.push('<h3 data-inn="skin-name">' + esc(skinName(v.base)) + (sideOf(v.id) ? ' <span class="inn-sub">(' + (sideOf(v.id) === "r" ? "right" : "left") + ")</span>" : "") + "</h3>");
    h.push('<dl class="inn-kv">' + ptCutHtml(v));
    if (!r || r.status === "not_resolved"){
      h.push('<dt>Nerve</dt><dd data-inn="cut-nerve"><span class="inn-tag" data-inn="cut-nr" style="background:' + esc(cutColour(v.base)) + '">not resolved</span> ' + CONV_BADGE +
             '<div class="inn-sub">' + esc(r ? r.note : "No entry.") + "</div></dd>");
      if (r && r.also.length) h.push('<dt>Candidates</dt><dd class="inn-tags" data-inn="cut-also">' + r.also.map(cutTag).join("") + "</dd>");
    } else {
      var N = cutN(r.dom);
      h.push('<dt>Nerve</dt><dd data-inn="cut-nerve"><span class="inn-tags">' + cutTag(r.dom) + "</span> " +
             (r.status === "mixed" ? '<span class="inn-badge q" data-inn="cut-mixed">mixed</span> ' : "") + CONV_BADGE +
             '<div class="inn-sub">' + (S() ? "the nerve covering most of this region's area (the skin is painted per vertex)" : "the colour: the nerve covering most of this region (our reading of the textbook territories)") + '</div>' +
             (N.he ? '<div class="inn-sub" dir="rtl">' + esc(N.he) + "</div>" : "") + "</dd>");
      h.push(nerveKv(r.dom));
      if (r.also.length) h.push('<dt>Shared with</dt><dd class="inn-tags" data-inn="cut-also">' + r.also.map(cutTag).join("") + "</dd>");
      if (N.territory) h.push('<dt>Territory</dt><dd class="inn-sub" data-inn="cut-territory">' + esc(N.territory) + " (repository record)</dd>");
      h.push('<dt></dt><dd data-inn="cut-show">' + showBtn(r.dom) + (v.shown ? ' <span class="inn-sub" data-inn="cut-shown">shown: ' + esc(cutN(v.shown).label) + "</span>" : "") + "</dd>");
    }
    /* peripheral vs segmental, side by side: the dermatome(s) the same region carries in the dermatome view */
    h.push('<dt>Dermatome</dt><dd data-inn="cut-derm"><span class="inn-tags"><span class="inn-tag lv" style="background:' + esc(lvColour(d.dom)) + '">' + esc(d.dom) + "</span></span>" +
           '<span class="inn-tags">' + d.spans.filter(function(l){ return l !== d.dom; }).map(function(l){ return '<span class="inn-tag lv" style="background:' + esc(lvColour(l)) + '">' + esc(l) + "</span>"; }).join("") + "</span>" +
           '<div class="inn-sub">segmental (root) map of the same region: dominant level, then the others it touches (Lee et al. 2008, map recalled)</div></dd>');
    h.push("</dl>");
    if (r && r.note && r.status !== "not_resolved") h.push('<p class="inn-hint" style="font-size:12px" data-inn="cut-note">' + esc(r.note) + "</p>");
    h.push('<p class="inn-rule" data-inn="conv"><b>Convention.</b> ' + esc(Cq.convention) + "</p>");
    h.push('<p class="inn-rule" data-inn="bound"><b>Error bound.</b> ' + esc(Cq.error_bound) + "</p>");
    var srcs = []; (r ? (r.dom ? [r.dom] : []).concat(r.also) : []).forEach(function(k){ (cutN(k) || {src:[]}).src.forEach(function(s){ if (srcs.indexOf(s) < 0) srcs.push(s); }); });
    h.push('<div class="inn-cite" data-inn="src">' + srcs.map(cutSrcLink).join(", ") + "</div>");
    return h.join("");
  }
  function cutNerveHtml(v){
    var h = [];
    if (v.key === "nr"){
      var U = cutUnresolved();
      h.push('<h3>Not resolved on this page</h3><div class="inn-sub">' + U.length + " skin regions whose single mesh joins several nerve territories; selected, the rest faded:</div>");
      h.push('<ul class="inn-list" data-inn="slist">' + U.map(function(b){ var id = onSide(IX.skinIds[b], "r")[0] || IX.skinIds[b][0];
        return '<li><button type="button" data-sel="' + esc(id) + '">' + esc(skinName(b)) + "</button></li>"; }).join("") + "</ul>");
      return h.join("");
    }
    var N = cutN(v.key), dom = cutRegions(v.key, true), sh = cutRegions(v.key).filter(function(b){ return dom.indexOf(b) < 0; });
    h.push('<h3 data-inn="cut-name"><i class="sw" style="display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px;background:' + esc(N.colour) + '"></i>' + esc(N.label) + "</h3>");
    if (N.he) h.push('<div class="inn-sub" dir="rtl">' + esc(N.he) + "</div>");
    h.push('<dl class="inn-kv">' + nerveKv(v.key) + (N.abbr.length ? "<dt>Abbrev.</dt><dd>" + esc(N.abbr.join(", ")) + "</dd>" : "") +
           (N.territory ? '<dt>Territory</dt><dd class="inn-sub">' + esc(N.territory) + " (repository record)</dd>" : "") + '<dt></dt><dd data-inn="cut-show">' + showBtn(v.key) + "</dd></dl>");
    function li(b){ var id = onSide(IX.skinIds[b], "r")[0] || IX.skinIds[b][0]; return '<li><button type="button" data-sel="' + esc(id) + '">' + esc(skinName(b)) + "</button></li>"; }
    h.push("<h4>Coloured by it (" + dom.length + ") " + CONV_BADGE + "</h4>" + (dom.length ? '<ul class="inn-list" data-inn="cut-dom">' + dom.map(li).join("") + "</ul>" :
           '<p class="inn-hint">No region of this page is mainly this nerve\'s; it shares the ones below.</p>'));
    if (sh.length) h.push("<h4>Shares (" + sh.length + ")</h4><ul class=\"inn-list\" data-inn=\"cut-shared\">" + sh.map(li).join("") + "</ul>");
    h.push('<div class="inn-cite" data-inn="src">' + N.src.map(cutSrcLink).join(", ") + "</div>");
    return h.join("");
  }
  function cutMultiHtml(v){
    return "<h3>" + esc((IX.byId[v.id] || {}).name || v.id) + '</h3><p class="inn-hint">This trunk carries ' + v.keys.length + " of the cutaneous nerves of this layer. Pick one to paint its territory:</p>" +
      '<div class="inn-tags" data-inn="cut-multi">' + v.keys.map(cutTag).join("") + "</div>";
  }
  /* ---------- Q450: search -- English, Hebrew, abbreviations (the page's own synonym table) and this mode's names ---------- */
  function norm(s){ return String(s || "").toLowerCase().replace(/[_\-().,·]/g, " ").replace(/\s+/g, " ").trim(); }
  function searchIndex(){
    if (SIX) return SIX;
    var al = {};
    try {
      var j = JSON.parse((document.getElementById("nmsk-q298") || {}).textContent || "{}");
      (j.alias || []).forEach(function(a){ (a.i || []).forEach(function(i){ var id = (j.ids || [])[i]; if (id) (al[id] = al[id] || []).push(a.q); }); });
      (j.groups || []).forEach(function(g){ (g.i || []).forEach(function(i){ var id = (j.ids || [])[i]; if (id) (al[id] = al[id] || []).push(g.name); }); });
    } catch (e){}
    var L = [];
    Object.keys(D.muscles).forEach(function(k){
      var m = D.muscles[k], ids = present(m.structures); if (!ids.length) return;
      var words = [m.name, m.he || "", k, groupLabel(groupOf(k))].concat(m.nerve.map(function(n){ return n.label; }));
      ids.forEach(function(id){ words = words.concat(al[id] || []); if (IX.byId[id]) words.push(IX.byId[id].name); });
      L.push({t:"m", key:k, name:m.name, he:m.he || "", hay:norm(words.join(" | ")) + " | " + words.join(" | ")});
    });
    Object.keys(IX.skinIds).forEach(function(b){
      var d = dermOf(b), words = [skinName(b), b, "skin", "dermatome", d.dom].concat(d.spans);
      IX.skinIds[b].forEach(function(id){ words = words.concat(al[id] || []); });
      var r = cutOf(b); if (r) (r.dom ? [r.dom] : []).concat(r.also).forEach(function(k){ words.push(cutN(k).label); });
      L.push({t:"s", key:b, name:skinName(b), he:"", hay:norm(words.join(" | ")) + " | " + words.join(" | ")});
    });
    var cq = C();                                  // Q475: the cutaneous nerves, by name, Hebrew name and abbreviation
    if (cq) Object.keys(cq.nerves).forEach(function(k){
      var n = cq.nerves[k], words = [n.label, n.he || "", k, "cutaneous", "nerve", n.origin].concat(n.abbr || []);
      L.push({t:"c", key:k, name:n.label, he:n.he || "", hay:norm(words.join(" | ")) + " | " + words.join(" | ")});
    });
    SIX = L; return L;
  }
  function search(q){
    var n = norm(q); if (!n) return [];
    var toks = n.split(" "), out = [];
    searchIndex().forEach(function(e){
      if (e.t === "s" && !skinView()) return;
      if (e.t === "c" && st.layer !== "cut") return;
      if (!toks.every(function(t){ return e.hay.indexOf(t) >= 0 || e.hay.indexOf(q.trim()) >= 0; })) return;
      var nm = norm(e.name), rank = nm.indexOf(n) === 0 ? 0 : nm.indexOf(n) > 0 ? 1 : 2;
      if (e.t === "c" && rank === 2 && cutN(e.key).abbr.some(function(a){ return norm(a) === n; })) rank = 0;   // Q475: an exact abbreviation (LFCN) first
      if (e.t === "c" && rank > 0 && st.layer === "cut") rank -= 0.5;                                               // nerves before regions in their own layer
      out.push({e:e, r:rank});
    });
    out.sort(function(a, b){ return a.r - b.r || a.e.name.localeCompare(b.e.name); });
    return out.map(function(x){ return x.e; });
  }
  function resultsHtml(list){
    if (!st.q) return "";
    if (!list.length) return '<p class="inn-hint" data-inn="nores">Nothing in this mode matches "' + esc(st.q) + '".</p>';
    return '<ul class="inn-res" data-inn="results">' + list.slice(0, 12).map(function(e){
      var info;
      if (e.t === "c"){ var cn = cutN(e.key); info = "cutaneous nerve · " + cn.roots + " · " + cn.origin; }
      else if (e.t === "s" && st.layer === "cut"){ var cr = cutOf(e.key); info = "skin · " + (cr && cr.dom ? cutN(cr.dom).label + (cr.status === "mixed" ? " (mixed)" : "") : "not resolved"); }
      else if (e.t === "s"){ var d = dermOf(e.key); info = "skin · dermatome " + d.dom + (d.spans.length > 1 ? " (" + d.spans.join(", ") + ")" : ""); }
      else { var m = D.muscles[e.key], lv = m.roots.adopted.length ? (m.roots.range || m.roots.adopted.join("-")) : (m.cranial || []).join(" + ") || (m.kind === "autonomic" ? "autonomic" : "no level");
             info = lv + " · " + m.nerve.map(function(n){ return n.label; }).join(" + "); }
      return '<li><button type="button" data-res="' + esc(e.t + ":" + e.key) + '">' + (e.t === "c" ? '<i class="sw" style="display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:5px;background:' + esc(cutN(e.key).colour) + '"></i>' : "") +
             "<b>" + esc(e.name) + "</b>" + (e.he ? ' <span dir="rtl">' + esc(e.he) + "</span>" : "") +
             '<small>' + esc(info) + "</small></button></li>";
    }).join("") + "</ul>" + (list.length > 12 ? '<p class="inn-sub">' + (list.length - 12) + " more: type more letters.</p>" : "");
  }
  function runSearch(){ if (!ui.res) return 0; var L = search(st.q); ui.res.innerHTML = resultsHtml(L); return L.length; }
  /* ---------- Q450: the roots axis (C1..S5 + the cranial nerves), with a bar per body region spanning its muscles' roots ---------- */
  var AXL = null;
  function axisLevels(){ if (!AXL) AXL = ((Q() || {}).root_order || []).filter(function(l){ return l !== "Co1"; }); return AXL; }
  function axisHtml(){
    var q = Q(), L = axisLevels(), derm = st.layer === "derm", h = [];
    var cols = "grid-template-columns:62px repeat(" + L.length + ",minmax(0,1fr))";
    var grp = {}; L.forEach(function(l){ var g = l.charAt(0); grp[g] = (grp[g] || 0) + 1; });
    h.push('<div class="inn-axis" data-inn="axis" style="' + cols + '">');
    h.push('<span class="inn-ax-lb"></span>');
    ["C", "T", "L", "S"].forEach(function(g){ if (grp[g]) h.push('<span class="inn-ax-g" style="grid-column:span ' + grp[g] + '">' + g + "</span>"); });
    h.push('<span class="inn-ax-lb">' + (derm ? "Dermatome" : "Root") + "</span>");
    L.forEach(function(l){
      var n = derm ? rootSkin(l).length : rootMuscles(l).length;
      h.push('<button type="button" class="inn-chip inn-axc" data-kind="root" data-key="' + l + '" data-lv="' + l + '" style="background:' + esc(lvColour(l)) + '" title="' + l + ": " + n +
             (derm ? " skin regions" : " muscles") + (n ? " (click to select them)" : derm ? (l === "C1" ? " -- C1 has no skin dermatome (usually no sensory root)" : " -- no skin region of this page is on this level in the map used") : " -- no muscle of this page has this root in the sources") + '"' + (n ? "" : " disabled") + ">" + esc(l.slice(1)) + "</button>");
    });
    function row(label, frac, title, cls){
      h.push('<span class="inn-ax-lb ' + (cls || "") + '" title="' + esc(title || label) + '">' + esc(label) + "</span>");
      L.forEach(function(l){ var f = frac(l); h.push('<span class="inn-ax-b" data-lv="' + l + '"' + (f > 0 ? ' style="background:' + esc(lvColour(l)) + ";opacity:" + (0.3 + 0.7 * Math.min(1, f)).toFixed(2) + '"' : "") + "></span>"); });
    }
    if (derm){
      var all = Object.keys(IX.skinIds);
      row("Skin regions", function(l){ var n = rootSkin(l).length; return n ? 0.25 + n / Math.max(1, all.length) * 3 : 0; }, "How many skin regions each level touches");
      if (st.view && st.view.kind === "skin"){ var d = dermOf(st.view.base); row("▶ " + skinName(st.view.base), function(l){ return l === d.dom ? 1 : d.spans.indexOf(l) >= 0 ? 0.45 : 0; }, "The selected region: dominant level full, the others it touches lighter", "sel"); }
    } else {
      var G = {};
      Object.keys(D.muscles).forEach(function(k){ if (present(D.muscles[k].structures).length) (G[groupOf(k)] = G[groupOf(k)] || []).push(k); });
      (q.regions || []).forEach(function(r){
        var ks = G[r.key]; if (!ks) return;
        row(r.label, function(l){ return ks.filter(function(k){ return D.muscles[k].roots.adopted.indexOf(l) >= 0; }).length / ks.length; },
            r.label + ": " + ks.length + " muscles; a cell is as strong as the share of them that level supplies");
      });
      if (st.view && st.view.kind === "muscle"){ var M = D.muscles[st.view.key]; row("▶ " + M.name, function(l){ return M.roots.adopted.indexOf(l) >= 0 ? 1 : (M.roots.proprioceptive || []).indexOf(l) >= 0 ? 0.35 : 0; }, "The selected muscle's roots", "sel"); }
    }
    h.push("</div>");
    /* the levels that are not spinal segments */
    var extra = derm ? ["CN V1", "CN V2", "CN V3", "CN X"].filter(function(c){ return rootSkin(c).length; })
                     : (q.cn_order || []).concat(rootMuscles("autonomic").length ? ["autonomic"] : []).concat(rootMuscles("none").length ? ["none"] : []);
    if (extra.length) h.push('<div class="inn-ax-x" data-inn="axis-x">' + extra.map(function(c){
      var n = derm ? rootSkin(c).length : rootMuscles(c).length;
      var why = n ? "Select the " + n + (derm ? " skin regions" : " muscles") : c + ": sensory only, no muscle of this page (see the skin / dermatome view) · עצב תחושתי, אין שריר";
      return '<button type="button" class="inn-chip" data-kind="root" data-key="' + esc(c) + '" data-lv="' + esc(c) + '" title="' + esc(why) + '"' + (n ? "" : " disabled") + '><i style="background:' +
             esc(c === "none" ? GREY : lvColour(c)) + '"></i><b>' + esc(c === "none" ? "no level in source" : c) + "</b><small>" + n + "</small></button>";
    }).join("") + "</div>");
    return h.join("");
  }
  function axisSync(){
    if (!ui.legend || st.layer === "cut") return;
    var lv = {};
    if (st.view && st.view.kind === "muscle") levelsOf(st.view.key).forEach(function(l){ lv[l] = 1; });
    if (st.view && st.view.kind === "skin") dermOf(st.view.base).spans.forEach(function(l){ lv[l] = 1; });
    Array.prototype.forEach.call(ui.legend.querySelectorAll(".inn-axc, .inn-ax-x .inn-chip"), function(b){ b.classList.toggle("of-sel", !!lv[b.getAttribute("data-lv")]); });
  }
  /* Q517: a plexus node's variation note (prefixed / postfixed plexus, origin percentages) with its sources */
  function nodeNoteHtml(id){
    var n = IX.node[id], S = (Q() || {}).plexus_sources || {}; if (!n || !n.note) return "";
    var src = (n.src || []).map(function(k){ var x = S[k]; if (!x) return esc(k); return x.pmid ? "PMID " + esc(x.pmid) + (x.doi ? " · doi:" + esc(x.doi) : "") : k === "textbook_recalled" ? "textbook, recalled / unverified" : esc(k); }).join("; ");
    return '<p class="inn-rule" data-inn="nodenote">' + esc(n.note) + (src ? ' <span class="inn-sub">(' + src + ")</span>" : "") + "</p>";
  }
  /* ---------- Q450: the plexus bar -- roots -> trunks -> divisions -> cords -> nerves in exit order, each node clickable ---------- */
  var TIERS = [["root", "Roots"], ["trunk", "Trunks"], ["division", "Divisions"], ["cord", "Cords"], ["branch", "Nerves (exit order)"], ["distal", "Further on"]];
  function plexusHtml(){
    var q = Q(), h = [];
    function chip(n){
      var c = n.muscles.length;
      return '<button type="button" class="inn-chip" data-kind="node" data-key="' + esc(n.id) + '" title="' + esc(n.label) + (n.roots && n.roots.length ? " (" + n.roots.join(", ") + ")" : "") + ": " +
             (c ? "select the " + c + " muscles downstream" : /variant/.test(n.label) ? "a variant: no page muscle is assigned to it" : "no muscle downstream on this page (sensory)") + (n.note ? " -- " + esc(n.note) : "") + '"' + (c ? "" : ' data-empty="1"') + '><i style="background:' + esc(n.colour) + '"></i><b>' + esc(n.label) + "</b><small>" + c + "</small></button>";
    }
    (q.plexus || []).forEach(function(p){
      var ex = p.nodes.filter(function(n){ return n.tier === "branch" || n.tier === "distal"; });
      h.push('<div class="inn-px" data-plexus="' + esc(p.key) + '"><div class="inn-px-h">' + esc(p.label) + ' <span dir="rtl" class="inn-sub">' + esc(p.he) + "</span></div>");
      h.push('<div class="inn-px-bar" data-inn="exitbar" title="Nerves in the order they leave the plexus, proximal to distal">' + ex.map(function(n){
        return '<button type="button" class="inn-px-seg" data-kind="node" data-key="' + esc(n.id) + '" style="background:' + esc(n.colour) + '" title="' + esc(n.label) + '" aria-label="' + esc(n.label) + '"></button>'; }).join("") + "</div>");
      TIERS.forEach(function(t){
        var ns = p.nodes.filter(function(n){ return n.tier === t[0]; }); if (!ns.length) return;
        h.push('<div class="inn-px-t' + (E() ? (t[0] === st.lv || (st.lv === "nerve" && (t[0] === "branch" || t[0] === "distal")) ? " cur" : " off") : "") + '" data-tier="' + t[0] + '"><span class="inn-px-tl">' + t[1] + '</span><div class="inn-px-c">' + ns.map(chip).join("") + "</div></div>");
      });
      h.push("</div>");
    });
    h.push('<div class="inn-px" data-plexus="outside"><div class="inn-px-h">Outside the plexuses</div><div class="inn-px-c">' +
           (q.outside || []).map(function(o){ return chip(IX.node["outside:" + o.key]); }).join("") + "</div></div>");
    return h.join("");
  }
  /* Q480: how to read a muscle in several colours, and the muscles with two nerves (each one tap away) */
  function keyHtml(){
    if (!E()) return "";
    if (!nerveLevel()) return '<div class="inn-key" data-inn="key"><span><i class="inn-sw" style="background:linear-gradient(90deg,#3366cc 0 50%,#2a9d8f 50% 100%)"></i>several ' + (st.by === "root" || st.lv === "root" ? "roots" : st.lv + "s") + " = equal bands (our convention)</span></div>";
    var L = Object.keys(D.q480.muscles).filter(function(k){ return !D.q480.muscles[k].single && D.muscles[k] && present(D.muscles[k].structures).length; });
    return '<div class="inn-key" data-inn="key"><span><i class="inn-sw" style="background:linear-gradient(90deg,#e8892b 50%,#8e5bc9 50%)"></i>fixed parts</span>' +
      '<span><i class="inn-sw" style="background:repeating-linear-gradient(90deg,#e36fa6 0 4px,#8e2f66 4px 8px)"></i>two nerves, no fixed part</span>' +
      '<span><i class="inn-sw" style="background:repeating-linear-gradient(90deg,#8e5bc9 0 2px,#e8892b 2px 8px)"></i>common variant / proprioceptive</span></div>' +
      '<details class="inn-two" data-inn="two"' + (st.two ? " open" : "") + "><summary>Muscles with two nerves (" + L.length + ") · שרירים עם שני עצבים</summary><ul>" + L.map(function(k){
        var R = rowsOf(k), V = R.map(function(r){ return r.part.variant; }).filter(Boolean)[0], S = R.map(function(r){ return r.part.sensory; }).filter(Boolean)[0];
        return '<li><button type="button" data-two="' + esc(k) + '">' + R.map(sw).join("") + "<b>" + esc(D.muscles[k].name) + "</b> <small>" +
          esc(R.length > 1 ? "fixed parts" + (V ? "; " + variantText(V) : "") : V ? variantText(V) : S ? "second supply proprioceptive" : "both nerves, no fixed part") + "</small></button></li>"; }).join("") + "</ul></details>";
  }
  function subChips(key){
    if (!E()) return "";
    return Object.keys(D.q480.sub_nerves).filter(function(s){ return D.q480.sub_nerves[s].trunk === key; }).map(function(s){ var x = D.q480.sub_nerves[s];
      return '<span class="inn-chip inn-subc" data-sub="' + esc(s) + '"><i style="background:' + esc(x.colour) + '"></i><b>' + esc(x.label) + "</b></span>"; }).join("");
  }
  function lvLegendHtml(){
    if (!E() || st.lv === "nerve" || st.lv === "root") return "";
    function rank(x){ return x.v.group ? 1 : /^outside:/.test(x.v.key) ? 2 : 0; }
    var L = levelValues().sort(function(a, b){ return rank(a) - rank(b) || order(a.v.key) - order(b.v.key); });
    return '<div class="inn-lvl" data-inn="lvl">' + L.map(function(x){ return '<button type="button" class="inn-chip" data-kind="lvl" data-key="' + esc(x.v.key) + '" title="' + esc(x.v.label + (x.v.he ? " · " + x.v.he : "") + ": select the " + x.ms.length + " muscles") + '"><i style="background:' + esc(x.v.colour) + '"></i><b>' + esc(x.v.label) + "</b><small>" + x.ms.length + "</small></button>"; }).join("") + "</div>";
  }
  function skinListHtml(title, bases){
    var h = ["<h3>" + title + "</h3>"];
    if (!bases.length){ h.push('<p class="inn-hint">No skin region of this page is on that level in the map used.</p>'); return h.join(""); }
    h.push('<div class="inn-sub">' + bases.length + " skin region" + (bases.length === 1 ? "" : "s") + " touched, selected; the rest faded. Pick one:</div>");
    h.push('<ul class="inn-list" data-inn="slist">' + bases.map(function(b){ var id = onSide(IX.skinIds[b], "r")[0] || IX.skinIds[b][0];
      return '<li><button type="button" data-sel="' + esc(id) + '">' + esc(skinName(b)) + ' <span class="inn-sub">(' + esc(dermOf(b).dom) + ")</span></button></li>"; }).join("") + "</ul>");
    return h.join("");
  }
  /* Q475: the legend of the cutaneous view -- one chip per nerve: colour, name, root origin, source; then the regions not resolved */
  function cutLegendHtml(){
    var cq = C(), keys = Object.keys(cq.nerves), U = cutUnresolved(), h = ['<div class="inn-cutl" data-inn="cut-legend">'];
    keys.forEach(function(k){
      var n = cq.nerves[k], dom = cutRegions(k, true).length, all = cutRegions(k).length;
      h.push('<button type="button" class="inn-chip inn-cutc" data-kind="cut" data-key="' + esc(k) + '" title="' + esc(n.label + " -- " + n.origin + " (" + n.roots + "). Colours " + dom + " region(s), shares " + (all - dom) + ". Source: " + cutSrcShort(k)) + '">' +
             '<i style="background:' + esc(n.colour) + '"></i><b>' + esc(n.label) + '</b><small class="inn-cut-o" data-inn="cut-origin">' + esc(n.roots) + " · " + esc(n.origin) + "</small>" +
             '<small class="inn-cut-s" data-inn="cut-src">' + esc(cutSrcShort(k)) + (n.recalled ? " · recalled / unverified" : "") + '</small><small class="inn-cut-n">' + dom + (all > dom ? "+" + (all - dom) : "") + "</small></button>");
    });
    if (U.length) h.push('<button type="button" class="inn-chip inn-cutc" data-kind="cut" data-key="nr" data-inn="cut-nr" style="border-style:dashed" title="Regions whose single mesh joins several nerve territories (fingers, toes, nail beds): not resolved, painted neutral">' +
           '<i style="background:' + esc(cq.not_resolved_colour) + '"></i><b>not resolved</b><small class="inn-cut-o">' + U.map(skinName).join(", ") + '</small><small class="inn-cut-n">' + U.length + "</small></button>");
    h.push("</div>");
    return h.join("");
  }
  function cutSync(){
    if (!ui.legend || st.layer !== "cut") return;
    var on = {}, v = st.view;
    if (v && v.kind === "skin"){ var r = cutOf(v.base); if (r){ if (r.dom) on[r.dom] = 1; r.also.forEach(function(k){ on[k] = 1; }); if (r.status === "not_resolved") on.nr = 1; } }
    Array.prototype.forEach.call(ui.legend.querySelectorAll(".inn-cutc"), function(b){ b.classList.toggle("of-sel", !!on[b.getAttribute("data-key")]); });
  }
  function legendSync(){ syncCtl(); axisSync(); cutSync(); }
  /* ---------- Q453: the card's header -- WHAT is selected and WHY these structures are marked, in one line, and a one-tap clear ---------- */
  var HE_SIDE = {r:"ימין", l:"שמאל"};
  function sideHe(s){ return s ? " (" + HE_SIDE[s] + ")" : ""; }
  function lvName(lv){ return /^CN /.test(lv) ? "עצב גולגולתי " + lv.slice(3) : lv === "autonomic" ? "אוטונומי (שריר חלק)" : lv === "none" ? "ללא רמה במקור" : lv; }
  function headHtml(kind, title, why){
    return '<div class="inn-head" dir="rtl" data-inn="head"><span class="inn-hk" data-inn="head-kind">' + esc(kind) + '</span> <b data-inn="head-t" dir="auto">' + esc(title) + "</b>" +
      (why ? '<div class="inn-sub" data-inn="head-why">' + esc(why) + "</div>" : "") +
      '<button type="button" class="inn-clear" data-inn="clear" title="נקה: הבחירה והכרטיס (התצוגה והצביעה נשארות)">נקה ✕</button></div>';
  }
  function nMarks(){ var c = sel(); try { return c && c.state ? c.state().marks.length : 0; } catch (e){ return 0; } }
  function headOf(v, p){
    var derm = st.layer === "derm";
    if (st.layer === "cut"){        // Q475
      if (v && v.kind === "skin"){
        var r = cutOf(v.base), nm = r && r.dom ? cutN(r.dom).label : "לא מוכרע (not resolved)";
        return headHtml("אזור עור · עצב עורי", skinName(v.base) + (v.both ? " (שני הצדדים)" : sideHe(sideOf(v.id))), "עצב עורי: " + nm + (r && r.status === "mixed" ? " (משותף עם " + r.also.length + " נוספים)" : "") +
          " · דרמטום: " + lvName(dermOf(v.base).dom) + (v.shown ? ". מוצג העצב במודל; העור מעומעם." : ". נבחר " + (v.both ? "האזור בשני הצדדים (נמצא בחיפוש)." : "רק האזור שנלחץ, באותו צד.")));
      }
      if (v && v.kind === "cutn" && v.key === "nr") return headHtml("לא מוכרע", "אזורים שלא הוכרעו", "נבחרו " + cutUnresolved().length + " אזורי עור שהרשת שלהם מאחדת כמה תחומי עצב (אצבעות, ציפורניים).");
      if (v && v.kind === "cutn") return headHtml("עצב עורי", cutN(v.key).label, "נבחר התחום שלו: " + cutRegions(v.key, true).length + " אזורים שהוא צובע ו-" + (cutRegions(v.key).length - cutRegions(v.key, true).length) +
        " שהוא חולק (שני הצדדים, ברמת אזור). מקור: " + cutN(v.key).roots + ".");
      if (v && v.kind === "cutmulti") return headHtml("גזע עצבי", (IX.byId[v.id] || {}).name || v.id, "גזע שנושא " + v.keys.length + " עצבים עוריים: בחרו אחד.");
      if (v && v.kind === "other") return headHtml("מבנה", (IX.byId[v.id] || {}).name || v.id, "בתצוגת העצבים העוריים רק אזורי עור ועצבים עוריים נבחרים. לא סומן דבר.");
      return "";
    }
    if (v && v.kind === "muscle" && D.muscles[v.key]){
      var m = D.muscles[v.key], lv = levelsOf(v.key);
      return headHtml("שריר", m.name + sideHe(v.side), "נבחר השריר (" + nMarks() + " מבנים, שני הצדדים); השאר מעומעם. שורשים: " + (lv.map(lvName).join(", ") || "אין רמה במקור") +
        " · עצב: " + m.nerve.map(function(n){ return n.label; }).join(" + ") + ".");
    }
    if (v && v.kind === "skin" && derm){
      var d = dermOf(v.base);
      return headHtml("אזור עור", skinName(v.base) + (v.both ? " (שני הצדדים)" : sideHe(sideOf(v.id))), "דרמטום דומיננטי: " + lvName(d.dom) + " · נוגע ב: " + d.spans.map(lvName).join(", ") +
        ". נבחר " + (v.both ? "האזור בשני הצדדים (נמצא בחיפוש)." : "רק האזור שנלחץ, באותו צד."));
    }
    if (v && v.kind === "nerve"){
      var cran = v.muscles.length && v.muscles.every(function(k){ return D.muscles[k].kind === "cranial"; });
      return headHtml(cran ? "עצב גולגולתי" : "עצב", ((IX.byId[v.id] || {}).name || pretty(base(v.id))) + sideHe(sideOf(v.id)),
        (v.muscles.length ? "נבחרו העצב ו-" + v.muscles.length + " השרירים שהוא מעצבב, באותו צד." : "אין לעצב זה שריר עם רשומת עצבוב בדף.") +
        " התחום התחושתי (העור) של עצב בודד אינו בנתוני המצב: ראו תצוגת העור לפי דרמטום.");
    }
    if (p && p.kind === "trunk") return headHtml("גזע עצבי", IX.tk[p.key].label, "נבחרו " + p.muscles.length + " השרירים שמקבלים עצבוב מגזע זה (שני הצדדים) ועצביהם.");
    if (p && p.kind === "root" && p.skin) return headHtml("דרמטום", lvName(p.key), "נבחרו " + p.skin.length + " אזורי עור שהרמה נוגעת בהם (שני הצדדים; ברמת אזור, ללא גבולות מדויקים).");
    if (p && p.kind === "root"){
      var cn = /^CN /.test(p.key);
      return headHtml(cn ? "עצב גולגולתי" : p.key === "autonomic" || p.key === "none" ? "קבוצה" : "שורש (מיוטום)", lvName(p.key),
        "נבחרו " + p.muscles.length + " השרירים " + (p.key === "none" ? "שהמקור לא נותן להם רמה" : p.key === "autonomic" ? "החלקים (אוטונומיים)" : "שהרמה הזו מעצבבת") + (cn ? ", ועצב הגולגולת עצמו." : " (שני הצדדים)."));
    }
    if (p && p.kind === "lvl") return headHtml("מקלעת", p.label, "נבחרו " + p.muscles.length + " השרירים שמקבלים את הצבע הזה ברמה שנבחרה (שני הצדדים).");
    if (p && p.kind === "node"){
      var nd = IX.node[p.key] || {};
      return headHtml(nd.tier === "outside" ? "מחוץ למקלעות" : "מקלעת · " + (nd.tier || ""), nd.label || p.key, p.empty ? (/variant/.test(nd.label || "") ? "וריאנט (לא בכל אדם): אין שריר בדף זה שמשויך אליו." :
        "עצב עורי (תחושתי): אין שריר במורדו בדף זה, ותחומו בעור אינו בנתוני המצב. מגבלת מקור מכוונת, לא תקלה.") :
        "נבחרו " + p.muscles.length + " השרירים במורד צומת זה (שני הצדדים).");
    }
    if (v && v.kind === "other" && IX.cutIds[v.id]) return headHtml("עצב עורי (תחושתי)", ((IX.byId[v.id] || {}).name || v.id) + sideHe(sideOf(v.id)),
      "עצב זה אינו מעצבב שריר, ולכן לא סומן דבר. את אזור העור שלו רואים בתצוגת העצבים העוריים.");
    if (v && v.kind === "other") return headHtml("מבנה", (IX.byId[v.id] || {}).name || v.id, "אינו אחד מ-" + Object.keys(D.muscles).length + " השרירים עם רשומת עצבוב" +
      (derm ? "; בתצוגת העור רק אזורי עור מקבלים דרמטום." : ".") + " לא סומן דבר.");
    return "";
  }
  function render(){
    if (!on || !ui.panel) return;
    if (skinView() && S() && st.skinFocus !== st.layer + ":" + focusKey()){ if (api && api.setModeSplit) api.setModeSplit(splitMap()); if (api && api.redraw) api.redraw(); }     // Q516: a pick paints its level / nerve, the rest grey
    var v = st.view, p = st.pick, h;
    if (st.layer === "cut"){        // Q475
      h = v && v.kind === "skin" ? cutSkinHtml(v) : v && v.kind === "cutn" ? cutNerveHtml(v) : v && v.kind === "cutmulti" ? cutMultiHtml(v) :
          (v && v.kind === "other" ? "<h3>" + esc((IX.byId[v.id] || {}).name || v.id) + '</h3><p class="inn-hint">Not a skin region or a cutaneous nerve of this layer.</p>' : "") +
          '<p class="inn-hint">Click a skin region for its cutaneous nerve, the nerve\'s origin and the overlapping dermatome; click a nerve in the legend (or search one: name or abbreviation, e.g. LFCN) to paint its territory.</p>';
      ui.panel.innerHTML = headOf(v, p) + h;
      syncCtl(); cutSync(); sheetLine();
      if (v || p) toPanel();
      return;
    }
    if (v && v.kind === "muscle" && D.muscles[v.key]) h = muscleHtml(v);
    else if (v && v.kind === "skin" && st.layer === "derm") h = skinHtml(v);
    else if (v && v.kind === "nerve") h = listHtml(esc((IX.byId[v.id] || {}).name || pretty(base(v.id))) + ' <span class="inn-sub">(nerve)</span>', v.muscles, sideOf(v.id));
    else if (p && p.kind === "trunk") h = listHtml(esc(IX.tk[p.key].label), p.muscles);
    else if (p && p.kind === "root" && p.skin) h = skinListHtml((/^CN/.test(p.key) ? "" : "Dermatome ") + esc(p.key), p.skin);
    else if (p && p.kind === "root") h = listHtml(p.key === "none" ? "No level in the source" : p.key === "autonomic" ? "Autonomic (smooth muscle)" : (/^CN/.test(p.key) ? "" : "Root ") + esc(p.key), p.muscles);
    else if (p && p.kind === "lvl") h = listHtml(esc(p.label), p.muscles);
    else if (p && p.kind === "node") h = listHtml(esc((IX.node[p.key] || {}).label || p.key) + ' <span class="inn-sub">(downstream)</span>', p.muscles) + nodeNoteHtml(p.key);
    else h = (v && v.kind === "other" ? "<h3>" + esc((IX.byId[v.id] || {}).name || v.id) + '</h3><p class="inn-hint">Not one of the ' + Object.keys(D.muscles).length + " muscles with an innervation record" +
             (D.q450 && D.q450.not_muscle[base(v.id)] ? " (" + esc(D.q450.not_muscle[base(v.id)]) + ")" : "") + ".</p>" : "") +
             (st.layer === "derm" ? '<p class="inn-hint">Click a skin region for its dermatome, or a level on the axis above to select the skin it supplies. Search finds a region by name.</p>' :
             '<p class="inn-hint">Search a muscle above, or click one on the model, for its nerve, roots, plexus path and innervation zones. Click a nerve on the model, or a chip above, to select the muscles it supplies.</p>');
    ui.panel.innerHTML = headOf(v, p) + h;
    var sig = (st.by === "root" || st.layer === "derm") ? st.layer + "|" + (v ? v.kind + ":" + (v.key || v.base || "") : "") : null;
    if (sig !== null && sig !== ui.axSig){ ui.axSig = sig; legend(); }
    syncCtl(); axisSync(); sheetLine();
    /* the panel follows the selection: if its top is out of the side column's view (phone: the column sits under the model), bring it in */
    if (v || p) toPanel();
  }
  function toPanel(){
    var sd = ui.side, s = ui.sheet && ui.sheet.state(); if (!sd || s === "peek" || s === "min") return;   // Q482: in the peek the answer is in the title row; the controls stay where they are
    var hd = s ? 48 : 0, top = ui.panel.getBoundingClientRect().top - sd.getBoundingClientRect().top + sd.scrollTop - hd, phone = ctx && ctx.isPhone && ctx.isPhone();
    if (top > sd.scrollTop + (phone ? 8 : sd.clientHeight - 48)) sd.scrollTop = top - 6;
  }
  /* Q482: what is selected and its one-line answer (roots and nerve, or why it is selected) in the phone sheet's title row */
  function sheetLine(){
    if (!ui.sheet) return;
    function q(s){ var e = ui.panel.querySelector("[data-inn=" + s + "]"); return e ? Array.prototype.map.call(e.children.length && s === "roots" ? e.children : [e], function(x){ return x.textContent.trim(); }).join(" ") : ""; }
    var t = q("head-t"), n = q("nerve"), r = q("roots");
    ui.sheet.title(t, t ? (n ? (r ? r + " · " : "") + n : q("head-why")) : "", t ? clearAll : null);
  }
  function syncCtl(){
    if (!ui.ctl) return;
    Array.prototype.forEach.call(ui.ctl.querySelectorAll("[data-by]"), function(b){ b.setAttribute("aria-pressed", String(b.getAttribute("data-by") === st.by)); });
    Array.prototype.forEach.call(ui.ctl.querySelectorAll("[data-iz]"), function(b){ b.setAttribute("aria-pressed", String(b.getAttribute("data-iz") === st.iz)); });
    Array.prototype.forEach.call(ui.ctl.querySelectorAll("[data-layer]"), function(b){ b.setAttribute("aria-pressed", String(b.getAttribute("data-layer") === st.layer)); });
    Array.prototype.forEach.call(ui.legend.querySelectorAll(".inn-chip, .inn-px-seg"), function(b){
      var k = b.getAttribute("data-key"), kind = b.getAttribute("data-kind");
      if (kind) b.setAttribute("aria-pressed", String(!!(st.pick && st.pick.kind === kind && st.pick.key === k)));
    });
    var derm = skinView();                      // Q450: the dermatome view colours by level only and has no IZ markers (Q475: nor the cutaneous one)
    if (ui.byRow) ui.byRow.hidden = derm;
    if (ui.lvRow){ ui.lvRow.hidden = derm || st.by !== "plexus"; Array.prototype.forEach.call(ui.lvRow.querySelectorAll("[data-plv]"), function(b){ b.setAttribute("aria-pressed", String(b.getAttribute("data-plv") === st.lv)); }); }
    if (ui.izRow) ui.izRow.hidden = derm;
  }
  function legend(){
    var h = [];
    if (st.layer === "derm" && Q()) h.push(axisHtml());
    else if (st.layer === "cut" && C()) h.push(cutLegendHtml());
    else if (st.by === "nerve"){
      D.trunks.forEach(function(t){ var n = trunkMuscles(t.key).length; if (!n) return;
        h.push('<button type="button" class="inn-chip" data-kind="trunk" data-key="' + esc(t.key) + '" title="Select the ' + n + " muscles of the " + esc(t.label) + '"><i style="background:' + esc(t.colour) + '"></i><b>' + esc(t.label) + "</b><small>" + n + "</small></button>" + subChips(t.key)); });
      h.push('<span class="inn-chip" style="border-style:dashed" title="Muscles without an innervation record in this mode"><i style="background:' + GREY + '"></i><b>no record</b></span>');
      h.push(keyHtml());
    } else if (st.by === "plexus" && Q()) h.push(keyHtml() + lvLegendHtml() + plexusHtml());
    else if (Q()) h.push(axisHtml() + keyHtml());
    else {
      D.roots.forEach(function(r){ var n = rootMuscles(r.level).length;
        h.push('<button type="button" class="inn-chip" data-kind="root" data-key="' + esc(r.level) + '" title="Select the ' + n + " muscles that " + esc(r.level) + ' supplies"><i style="background:' + esc(r.colour) + '"></i><b>' + esc(r.level) + "</b><small>" + n + "</small></button>"); });
    }
    ui.legend.innerHTML = h.join("");
    ui.legend.setAttribute("data-show", skinView() ? st.layer : st.by);
    ui.rule.textContent = S() && st.layer === "derm" ? "Dermatomes, per point of the skin (Q516): borders run between landmarks of this body (the 28 ISNCSCI key points, joints, digit rays; face: trigeminal V1-V3). Click the skin for the level at that point (and its neighbour near a border); click a level to paint it alone. Thin dark lines = the borders, cut through the triangles where the rule between the landmarks changes (Q524; display only). Rule-based / our convention." :
      S() && st.layer === "cut" ? "Cutaneous nerves, per point of the skin (Q516): textbook territories drawn between landmarks of this body; fingers, toes and nail beds resolved. Click the skin for the nerve at that point (and its neighbour near a border), its origin and the dermatome there; click a nerve to paint it alone. Thin dark lines = the borders, cut through the triangles where the rule between the landmarks changes (Q524; display only). Rule-based / our convention." :
      st.layer === "derm" ? "Dermatomes: each skin region in the colour of its dominant level (face: trigeminal V1-V3). Click a region for every level it touches, the key point and the error bound." :
      st.layer === "cut" ? "Cutaneous nerves (peripheral): each skin region in the colour of the named nerve covering most of it -- rule-based, our region-level convention; " +
        "a mixed region lists every nerve; fingers / toes are not resolved (grey). Click a region for its nerve, origin and the overlapping dermatome; click a nerve to paint its territory." :
      (D.colour_rules[st.by] || "") + " Innervation-zone (IZ) markers are rule-based (hover a marker for its rule and source).";
    ui.rule.title = D.rule;
    syncCtl(); axisSync(); cutSync();
  }
  function setBy(by){
    if (by !== "nerve" && by !== "root" && !(by === "plexus" && Q())) return;
    if (st.by !== by){
      st.by = by;
      /* Q453: a muscle stays marked with its card open; a chip's pick (trunk / root / plexus node) belongs to the colouring just left */
      if (!(st.pick && st.pick.kind === "muscle")){ clearPick(); if (!restoring && st.view && st.view.kind === "muscle") pickMuscle(st.view.key, st.view.id); }
      applyColours();
    }
    legend(); render();
  }
  /* Q450: the muscles (myotomes) or the skin (dermatomes). The skin layer is shown opaque in the dermatome view and the muscles hidden;
     both are put back as they were when the view or the mode is left. */
  function skinLayer(want){
    /* st.skinSaved = the layers as the mode set them on entry (its muscle view): taken once, so an Undo / Redo that already put the
       engine's layers back can never be captured as the "before" */
    try {
      if (!st.skinSaved) st.skinSaved = {skin:!!api.categoryOn("skin"), alpha:api.categoryAlpha ? api.categoryAlpha("skin") : null, muscle:!!api.categoryOn("muscle")};
      var s = st.skinSaved;
      if (want){ api.setCategoryOn("skin", true); if (api.setCategoryAlpha) api.setCategoryAlpha("skin", 1); api.setCategoryOn("muscle", false); }
      else {
        if (api.setCategoryAlpha && s.alpha != null) api.setCategoryAlpha("skin", s.alpha);
        api.setCategoryOn("skin", s.skin); api.setCategoryOn("muscle", s.muscle);
      }
    } catch (e){}
  }
  function setLayer(v){
    if ((v !== "myo" && v !== "derm" && v !== "cut") || (v === "derm" && !Q()) || (v === "cut" && !C())) return;
    if (st.layer === v){ legend(); render(); return; }
    clearPick(); st.view = null; st.layer = v; ui.axSig = null;
    skinLayer(v !== "myo");
    applyColours(); legend(); render(); runSearch();
    if (api && api.redraw) api.redraw();
  }
  function setIz(v){ st.iz = v; syncCtl(); if (api && api.redraw) api.redraw(); }
  /* ---------- the IZ markers (rule-based), WebGL after-draw pass ---------- */
  var VS = "attribute vec3 aP;uniform mat4 uM;uniform vec3 uEye;uniform float uPt;varying vec3 vW;" +
           "void main(){vW=aP;vec3 d=uEye-aP;float l=length(d);vec3 p=aP+(l>0.0?d/l*1.5:vec3(0.0));gl_Position=uM*vec4(p,1.0);gl_PointSize=uPt;}";
  var FS = "precision mediump float;uniform vec4 uC;uniform vec4 uClip;uniform vec4 uClip2;uniform float uRound;varying vec3 vW;" +
           "void main(){if(dot(vW,uClip.xyz)+uClip.w>0.0||dot(vW,uClip2.xyz)+uClip2.w>0.0)discard;" +
           "if(uRound>0.5){vec2 q=gl_PointCoord-0.5;if(dot(q,q)>0.25)discard;}gl_FragColor=uC;}";
  function glInit(gl){
    if (GL && GL.gl === gl) return GL;
    function sh(t, s){ var o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o); if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(o)); return o; }
    var p = gl.createProgram(); gl.attachShader(p, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(p, sh(gl.FRAGMENT_SHADER, FS));
    gl.bindAttribLocation(p, 0, "aP"); gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    var U = {}; ["uM", "uEye", "uPt", "uC", "uClip", "uClip2", "uRound"].forEach(function(n){ U[n] = gl.getUniformLocation(p, n); });
    GL = {gl:gl, p:p, U:U, buf:gl.createBuffer(), sig:"", rings:[], dots:[], lines:[], nv:0};
    return GL;
  }
  function wanted(){
    var out = [];
    if (!on || st.iz === "off" || window.__poseAtRest === false) return out;
    var vis = {}, recs = api.list() || [];
    function visible(k, s){
      var key = k + "|" + s; if (key in vis) return vis[key];
      var ok = false; onSide(present(D.muscles[k].structures), s).forEach(function(id){ var r = IX.byId[id]; if (r && api.visible(r.i)) ok = true; });
      return (vis[key] = ok);
    }
    var v = st.view;
    D.bands.forEach(function(b){
      if ((b.st !== "placed" && b.st !== "qualitative") || b.same_as != null) return;
      var mine = v && v.kind === "muscle" && v.key === b.m && (!v.side || v.side === b.s);
      if (st.iz === "sel" && !mine) return;
      if (visible(b.m, b.s)) out.push(b);
    });
    return out;
  }
  function fill(G, bands){
    var sig = bands.map(function(b){ return b.i; }).join(",");
    if (sig === G.sig) return;
    var arr = [], rings = [], dots = [], lines = [];
    function push(p){ arr.push(p[0], p[1], p[2]); return arr.length / 3 - 1; }
    bands.forEach(function(b){
      if (b.st === "qualitative"){
        var a = b.from_pt, c = b.to_pt, i0 = push(a); push(c); lines.push([i0, 2]);
        var t0 = arr.length / 3; [1 / 3, 2 / 3].forEach(function(f){ push([a[0] + (c[0] - a[0]) * f, a[1] + (c[1] - a[1]) * f, a[2] + (c[2] - a[2]) * f]); });
        dots.push([t0, 2, "tick"]); return;
      }
      (b.rings || []).forEach(function(r){ var s0 = arr.length / 3; r.forEach(push); rings.push([s0, r.length]); });
      dots.push([push(b.dot), 1, "dot"]);
    });
    var gl = G.gl; gl.bindBuffer(gl.ARRAY_BUFFER, G.buf); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(arr), gl.DYNAMIC_DRAW);
    G.sig = sig; G.rings = rings; G.dots = dots; G.lines = lines; G.nv = arr.length / 3;
  }
  function draw(g){
    drawn = {bands:0, rings:0, dots:0};
    if (!on){ tags([]); return; }
    var bands = wanted();
    if (!bands.length){ tags([]); return; }
    var gl = g.gl, G = glInit(gl), U = G.U, dpr = window.devicePixelRatio || 1;
    fill(G, bands);
    gl.useProgram(G.p);
    gl.bindBuffer(gl.ARRAY_BUFFER, G.buf); gl.enableVertexAttribArray(0); gl.disableVertexAttribArray(1); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
    gl.uniformMatrix4fv(U.uM, false, g.mvp); gl.uniform3f(U.uEye, g.eye[0], g.eye[1], g.eye[2]);
    var c1 = g.clip || [0, 0, 0, -1], c2 = g.clip2 || [0, 0, 0, -1];
    gl.uniform4f(U.uClip, c1[0], c1[1], c1[2], c1[3]); gl.uniform4f(U.uClip2, c2[0], c2[1], c2[2], c2[3]);
    gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false);
    function rings(pt, col){
      gl.uniform4f(U.uC, col[0], col[1], col[2], col[3]);
      G.rings.forEach(function(r){ gl.uniform1f(U.uRound, 0); gl.drawArrays(gl.LINE_LOOP, r[0], r[1]); gl.uniform1f(U.uPt, pt * dpr); gl.uniform1f(U.uRound, 1); gl.drawArrays(gl.POINTS, r[0], r[1]); });
      G.lines.forEach(function(l){ gl.uniform1f(U.uRound, 0); gl.drawArrays(gl.LINES, l[0], l[1]); });
    }
    gl.disable(gl.DEPTH_TEST); rings(2.5, [1, 0.88, 0.3, 0.35]);                 // the part of a ring behind the muscle, faint
    gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); rings(3.5, [1, 0.85, 0.2, 1]);   // the visible part
    gl.disable(gl.DEPTH_TEST); gl.uniform1f(U.uRound, 1);
    G.dots.forEach(function(d){                                                    // the dot (inside the muscle) is always on top
      gl.uniform1f(U.uPt, (d[2] === "dot" ? 12 : 8) * dpr); gl.uniform4f(U.uC, 0.08, 0.08, 0.1, 0.9); gl.drawArrays(gl.POINTS, d[0], d[1]);
      gl.uniform1f(U.uPt, (d[2] === "dot" ? 7 : 4.5) * dpr); gl.uniform4f(U.uC, 1, 0.92, 0.35, 1); gl.drawArrays(gl.POINTS, d[0], d[1]);
    });
    gl.depthMask(true);
    drawn = {bands:bands.length, rings:G.rings.length, dots:G.dots.length};
    tags(bands);
  }
  /* the on-model badge: "IZ · rule-based" beside each dot of the selected muscle, the citation in its tooltip */
  function tags(bands){
    if (!mkBox){ mkBox = document.createElement("div"); mkBox.className = "inn-mks"; document.body.appendChild(mkBox); }
    var list = st.iz === "all" && bands.length > 8 ? [] : bands.filter(function(b){ return b.st === "placed"; });
    while (mk.length < list.length){ var e = document.createElement("div"); e.className = "inn-mk"; mkBox.appendChild(e); mk.push(e); }
    var placed = [];
    mk.forEach(function(e, i){
      var b = list[i], p = b && api && api.toScreen ? api.toScreen(b.dot) : null;
      if (!b || !p){ e.hidden = true; e.style.display = "none"; return; }
      var m = D.muscles[b.m], iz = m.iz[b.iz], x = Math.round(p[0]), y = Math.round(p[1]);
      placed.forEach(function(q){ if (Math.abs(q[0] - x) < 130 && Math.abs(q[1] - y) < 19) y = q[1] + 19; });   // two dots close together: stack the badges
      placed.push([x, y]);
      e.hidden = false; e.style.display = ""; e.style.left = x + "px"; e.style.top = y + "px";
      e.textContent = "IZ " + pctText(iz.pct) + (b.proj ? " · projected from a skin line" : " · rule-based"); e.title = badgeText(m, iz, b);
    });
  }
  function axHover(lv){
    if (!ui.legend || ui.hov === lv) return;
    ui.hov = lv;
    Array.prototype.forEach.call(ui.legend.querySelectorAll("[data-lv]"), function(e){ e.classList.toggle("hov", !!lv && e.getAttribute("data-lv") === lv); });
  }
  /* Q450: what is measured, what is our convention -- on the card, not in a document */
  function infoHtml(){
    var q = Q(), c = q.coverage || {};
    return '<details class="inn-info" data-inn="info"><summary>What is measured, what is our convention · מה נמדד ומה מוסכמה</summary><ul>' +
      "<li><b>Nothing is measured on this body</b> for nerves, roots or dermatomes: they are textbook / published-map facts placed on this page's own structures.</li>" +
      "<li><b>Roots</b> = the repository's textbook records (Gray's Anatomy for Students, Moore). A structure with no record has a textbook entry marked <i>recalled / unverified</i>. A cranial-nerve muscle has no spinal root; a smooth (autonomic) muscle is coloured as autonomic; a record whose source gives no level is grey, never guessed.</li>" +
      (E() ? "<li><b>Root (myotome)</b> = every spinal root of the muscle as equal bands, the more cranial root at the upper (proximal) end. The bands say WHICH roots, not where in the muscle (our convention).</li>" +
        "<li><b>Two nerves</b> = both colours: fixed parts as areas, no fixed part as equal stripes, a common variant as thin stripes with its percentage only where a source states it. Where the border runs on the mesh is our rule, given on each card with its error.</li>" :
      "<li><b>Colour by root</b> = the middle level of the muscle's range (our convention); the axis bars show every level. A segmental muscle (erector spinae, intercostals, abdominal wall) spans many levels: one mesh, one record.</li>") +
      "<li><b>Plexus</b> = the textbook hierarchy (roots, trunks, divisions, cords, nerves in exit order, proximal to distal). Lumbar and sacral plexuses have no cords; the sacral plexus' one trunk is the lumbosacral trunk (L4-L5), and the anterior / posterior divisions are named on the nerves. Variation (prefixed / postfixed plexus, origin percentages) is in each node's note, not in the tree (Q517).</li>" +
      (S() ? "<li><b>Dermatomes</b> (Q516) = one level per skin VERTEX, from rules between landmarks located on this body: the 28 ISNCSCI key sensory points (Rupp et al. 2021; each carries its own level), the band layout between them after Lee et al. 2008 (recalled: the figure was not reachable), the trigeminal V1 / V2 / V3 and C2 / C3 on the head. Error bound per border on each card (8-30 mm); dermatomes overlap by about one level.</li>" +
        (C() ? "<li><b>Cutaneous nerves</b> (Q516) = one named nerve per skin vertex: textbook territories (recalled unless a source is cited) drawn between landmarks of this body -- digit rays from the metacarpals / metatarsals and phalanges, limb axes from the joints. Fingers, toes and nail beds are resolved per vertex; " + C().coverage.recalled_nerves.length + " nerves recalled / unverified, badged. A click names the label at the point and, within the border band, its neighbour.</li>" : "") :
      ("<li><b>Dermatomes</b> = one dominant level per skin region of this page (our reading of Lee et al. 2008, with the ISNCSCI key points); error bound: a whole region, plus about one level of overlap and individual variation. The map figure was not opened this round.</li>" +
      (C() ? "<li><b>Cutaneous nerves</b> (Q475) = one dominant peripheral nerve per skin region of this page: our region-level reading of the textbook territories (the repository's nerve records; " +
        C().coverage.recalled_nerves.length + " nerves recalled / unverified, badged), 'mixed' where nerves share a region, and " + C().coverage.not_resolved + " regions (fingers, toes, nail beds) not resolved because one mesh joins several territories. Error bound: a whole region.</li>" : ""))) +
      "<li>Records: " + (c.records || Object.keys(D.muscles).length) + " muscles / structures (" + (c.q450_records || 0) + " added in Q450).</li></ul></details>";
  }
  /* ---------- the provider ---------- */
  function build(c){
    ctx = c; api = c.api; index();
    var fill = c.el("div", {class:"inn-fill"}), stage = c.el("div", {class:"inn-stage"}), slot = c.el("div", {class:"mslot inn-slot"});
    var side = c.el("aside", {class:"inn-side mi", dir:"ltr", "aria-label":"Muscle innervation"});
    stage.appendChild(slot);
    var ctl = c.el("section", {class:"inn-card inn-ctl"});
    var q4 = !!Q();
    var q5 = !!C();
    ctl.innerHTML = (q4 ? '<div class="inn-search"><input type="search" class="inn-q" dir="auto" autocomplete="off" spellcheck="false" placeholder="Search a muscle, skin region' + (q5 ? " or cutaneous nerve" : "") + ' · חיפוש שריר / אזור עור' + (q5 ? " / עצב עורי" : "") + '" aria-label="Search a muscle, skin region or cutaneous nerve (English, Hebrew, abbreviation)"><div class="inn-resbox"></div></div>' +
      '<div class="inn-row"><span class="inn-lb">Show · תצוגה</span><div class="inn-seg" role="group"><button type="button" data-layer="myo" data-sh="Muscles" title="Muscles coloured by root (myotome), plexus level or peripheral nerve">Muscles · שרירים</button><button type="button" data-layer="derm" data-sh="Dermatomes" title="The skin coloured by dermatome (root, segmental)">Skin (dermatomes)</button>' +
      (q5 ? '<button type="button" data-layer="cut" data-sh="Skin nerves" title="The skin coloured by peripheral (named) cutaneous nerve · עור לפי עצב עורי היקפי">Skin (cutaneous nerves) · עצבים עוריים</button>' : "") + '</div></div>' : "") +
      '<div class="inn-row inn-byrow"><span class="inn-lb">Colour by</span><div class="inn-seg" role="group"><button type="button" data-by="root" data-sh="Root" title="Myotome: spinal roots only · מיוטום לפי שורש">Root (myotome)</button>' +
      (q4 ? '<button type="button" data-by="plexus" title="By plexus level: root, trunk, division, cord or nerve · לפי רמה במקלעת">Plexus</button>' : "") + '<button type="button" data-by="nerve" data-sh="Nerve" title="Peripheral innervation: the named nerve · עצבוב פריפרי">Nerve (peripheral)</button></div></div>' +
      (E() ? '<div class="inn-row inn-lvrow" hidden><span class="inn-lb">Plexus level · רמה</span><div class="inn-seg" role="group">' + LV.map(function(t){ return '<button type="button" data-plv="' + t[0] + '">' + t[1] + "</button>"; }).join("") + "</div></div>" : "") +
      '<div class="inn-legend"></div><div class="inn-row inn-izrow"><span class="inn-lb">Innervation zone (IZ) markers</span><div class="inn-seg" role="group"><button type="button" data-iz="sel">Selected</button><button type="button" data-iz="all">All</button><button type="button" data-iz="off">Off</button></div></div>' +
      '<p class="inn-rule"></p>' + (q4 ? infoHtml() : "");
    var panel = c.el("section", {class:"inn-card inn-panel", "aria-live":"polite"});
    side.appendChild(ctl); side.appendChild(panel); fill.appendChild(stage); fill.appendChild(side); c.main.appendChild(fill);
    ui = {fill:fill, slot:slot, side:side, ctl:ctl, panel:panel, legend:ctl.querySelector(".inn-legend"), rule:ctl.querySelector(".inn-rule"),
          q:ctl.querySelector(".inn-q"), res:ctl.querySelector(".inn-resbox"), byRow:ctl.querySelector(".inn-byrow"), lvRow:ctl.querySelector(".inn-lvrow"), izRow:ctl.querySelector(".inn-izrow")};
    /* Q482: the phone sheet: search, what is shown and what it is coloured by stay in the peek (inside the card, whose own listener serves them) */
    var row = function(s){ var b = ctl.querySelector(s); return b && b.closest(".inn-row"); };
    ui.sheet = c.sheet ? c.sheet(side, {title:"Muscle innervation", host:ctl, pins:[[ctl.querySelector(".inn-search")], row("[data-layer]"), ui.byRow]}) : null;
    if (ui.q){
      ui.q.value = st.q || "";
      ui.q.addEventListener("input", function(){ st.q = ui.q.value; runSearch(); });
      ui.q.addEventListener("keydown", function(e){
        if (e.key === "Enter"){ var L = search(st.q); if (L.length) choose(L[0].t, L[0].key); e.preventDefault(); }
        else if (e.key === "Escape"){ ui.q.value = st.q = ""; runSearch(); }
        e.stopPropagation();                  // typing here never reaches the page's own shortcut keys
      });
      ui.res.addEventListener("click", function(e){ var b = e.target.closest("button[data-res]"); if (!b) return; var v = b.getAttribute("data-res"), i = v.indexOf(":"); choose(v.slice(0, i), v.slice(i + 1)); });
    }
    /* Q430: the rest is faded through the selection controller, so its fade box (level + bone floor) sits on this card while it is */
    if (!ptrHooked){ ptrHooked = true; document.addEventListener("pointerup", function(e){ if (!on) return; if (api && e.target === api.canvas) lastPtr = {x:e.clientX, y:e.clientY, t:Date.now()}; setTimeout(function(){ if (on) follow(); }, 0); }, true); }   // Q453: the card follows a click at once
    var c0 = sel(), fb = null; try { fb = c0 && c0.fadeBox ? c0.fadeBox({fading:true, cls:"inn-fb"}) : null; } catch (eF){ fb = null; }
    if (fb) ctl.appendChild(fb);
    ctl.addEventListener("click", function(e){
      var b = e.target.closest("button"); if (!b) return;
      if (b.hasAttribute("data-by")) setBy(b.getAttribute("data-by"));
      else if (b.hasAttribute("data-plv")) setLv(b.getAttribute("data-plv"));
      else if (b.hasAttribute("data-two")){ st.two = true; choose("m", b.getAttribute("data-two")); }
      else if (b.getAttribute("data-kind") === "lvl") pickVal(b.getAttribute("data-key"));
      else if (b.hasAttribute("data-iz")) setIz(b.getAttribute("data-iz"));
      else if (b.getAttribute("data-kind") === "trunk") pickTrunk(b.getAttribute("data-key"));
      else if (b.getAttribute("data-kind") === "root") pickRoot(b.getAttribute("data-key"));
      else if (b.getAttribute("data-kind") === "node") pickNode(b.getAttribute("data-key"));
      else if (b.getAttribute("data-kind") === "cut") pickCut(b.getAttribute("data-key"));
      else if (b.hasAttribute("data-layer")) setLayer(b.getAttribute("data-layer"));
    });
    /* hover a level on the axis: its column lights up in every region bar (the click marks its structures) */
    ctl.addEventListener("mouseover", function(e){ var b = e.target.closest ? e.target.closest("[data-lv]") : null; axHover(b ? b.getAttribute("data-lv") : null); });
    ctl.addEventListener("mouseleave", function(){ axHover(null); });
    panel.addEventListener("click", function(e){
      if (e.target.closest("[data-inn=clear]")){ clearAll(); return; }
      var n = e.target.closest("button[data-node]"); if (n){ pickNode(n.getAttribute("data-node")); return; }
      var sn = e.target.closest("button[data-shownerve]"); if (sn){ showNerve(sn.getAttribute("data-shownerve")); return; }   // Q475
      var ck = e.target.closest("button[data-cutk]"); if (ck){ pickCut(ck.getAttribute("data-cutk")); return; }
      var b = e.target.closest("button[data-sel]"); if (b) ctx.select(b.getAttribute("data-sel"));
    });
  }
  function enter(c){
    on = true;
    c.modelDock([ui.slot], 62);              // below the quick card (z 64), which still opens on a click
    var C = sel();
    st.saved = C && C.snapshot ? C.snapshot() : null;
    try { var seen = {}; (api.list() || []).forEach(function(r){ if (r.cat && !seen[r.cat]){ seen[r.cat] = 1; var want = !!KEEP[r.cat]; if (!!api.categoryOn(r.cat) !== want) api.setCategoryOn(r.cat, want); } }); } catch (e){}
    if (C){ C.markIds([], true, true, true); }
    st.pick = null; st.view = null; st.lastSel = undefined; st.layer = "myo"; st.skinSaved = null; SIX = null;
    skinLayer(false);                         // Q450: remembers the entry layers (skin hidden, muscles shown) for the dermatome switch
    applyColours(); legend(); render(); follow(); runSearch();
    if (!hooked && api.webgl && api.webgl.onAfterDraw){ api.webgl.onAfterDraw(function(g){ try { draw(g); } catch (e){ on = false; console.error("innervation markers:", e); } }); hooked = true; }
    if (api.redraw) api.redraw();
  }
  function exit(){
    on = false; tags([]);
    if (st.layer !== "myo") skinLayer(false);  // Q450: the skin layer as it was (the mode's own category restore follows; Q475: from the cutaneous view too)
    st.layer = "myo"; st.skinSaved = null;
    var C = sel();
    if (C && C.setModeColours) C.setModeColours(null); if (api && api.setModeSplit) api.setModeSplit(null);   // Q329: the mode's colours go; the user's own were never touched
    if (C && st.saved) C.restore(st.saved);   // the user's marks back (the controller then restores the rest)
    st.saved = null; st.pick = null; st.view = null; ui = {};
    if (api && api.redraw) api.redraw();
  }
  function reset(){ if (st.layer !== "myo") setLayer("myo"); st.by = "nerve"; st.lv = "nerve"; st.two = false; st.iz = "sel"; clearPick(); st.view = null; st.q = ""; if (ui.q) ui.q.value = ""; applyColours(); legend(); render(); runSearch(); }
  /* Q450: the mode's own choices (colour by, muscles / skin) are page state: Undo / Redo restore them (NMSKHistory), a library item
     carries them (its state.json is the history snapshot; the library provider below only adds a line to notes.txt) */
  var hist = {
    get:function(){ return on ? {by:st.by, lv:st.lv, layer:st.layer, pk:st.pick ? JSON.parse(JSON.stringify(st.pick)) : null, vw:st.view ? JSON.parse(JSON.stringify(st.view)) : null} : null; },
    /* Q453: Undo / Redo also put back what is picked and the card (the marks themselves are the selection provider's, restored before this) */
    set:function(v){
      if (!on || !v) return;
      restoring = true;
      try {
        if (v.layer && v.layer !== st.layer) setLayer(v.layer); if (v.lv && v.lv !== st.lv) setLv(v.lv); if (v.by && v.by !== st.by) setBy(v.by);
        st.pick = v.pk ? JSON.parse(JSON.stringify(v.pk)) : null; st.view = v.vw ? JSON.parse(JSON.stringify(v.vw)) : null;
        try { st.lastSel = ctx.selectedId(); } catch (e){}
        render(); legendSync();
      } finally { restoring = false; }
    },
    reset:function(){ if (on){ setLayer("myo"); setLv("nerve"); setBy("nerve"); } }
  };
  var libP = {order:60, get:function(){ return hist.get(); }, set:function(){},
    summary:function(v){
      if (!v) return [];
      var p = st.pick, L = ["== עצבוב שרירים / Muscle innervation mode ==", "View: " + (v.layer === "derm" ? "skin by dermatome (region level; Lee et al. 2008 + ISNCSCI key points)" :
        v.layer === "cut" ? "skin by peripheral cutaneous nerve (region level, our convention; Q475)" : "muscles, coloured by " + (v.by === "root" ? "root (myotome)" : v.by === "plexus" ? "plexus level: " + (v.lv || "nerve") : "peripheral nerve"))];
      if (st.view && st.view.kind === "cutn" && st.view.key !== "nr") L.push("Cutaneous nerve: " + cutN(st.view.key).label + " (" + cutN(st.view.key).roots + "; " + cutN(st.view.key).origin + ")");
      if (st.view && st.view.kind === "skin" && v.layer === "cut"){ var cr = cutOf(st.view.base); L.push("Card: " + skinName(st.view.base) + " -- " + (cr && cr.dom ? cutN(cr.dom).label + (cr.also.length ? " (mixed: + " + cr.also.map(function(k){ return cutN(k).label; }).join(", ") + ")" : "") : "not resolved")); }
      if (p) L.push("Selected: " + p.kind + " " + p.key + " (" + (p.skin ? p.skin.length + " skin regions" : p.muscles.length + " muscles") + ")");
      if (st.view && st.view.kind === "muscle"){ var m = D.muscles[st.view.key]; L.push("Card: " + m.name + " -- roots " + (m.roots.adopted.join(", ") || (m.cranial || []).join(", ") || m.kind) + "; nerve " + m.nerve.map(function(n){ return n.label; }).join(" + ")); }
      if (st.view && st.view.kind === "skin"){ var d = dermOf(st.view.base); L.push("Card: " + skinName(st.view.base) + " -- dermatome " + d.dom + " (touches " + d.spans.join(", ") + ")"); }
      return L;
    }};
  var provider = {title:"Muscle innervation", short:"Innervation", build:build, enter:enter, exit:exit, refresh:function(){ if (on) follow(); }, reset:reset};
  function boot(){
    if (!window.NMSKModes || !window.fetch) { if (window.fetch) setTimeout(boot, 300); return; }
    fetch(URL).then(function(r){ if (!r.ok) throw new Error("no " + URL); return r.json(); }).then(function(j){
      if (!j || j.schema !== "nmsk.innervation.page.v1") return;
      D = j; NMSKModes.register("inn", provider);
      if (D.q450){
        try { if (window.NMSKHistory && NMSKHistory.register) NMSKHistory.register("inn", hist); } catch (eH){}
        try { if (window.NMSKLibrary && NMSKLibrary.register) NMSKLibrary.register("inn", libP); else (window.NMSKLibraryQ = window.NMSKLibraryQ || []).push(["inn", libP]); } catch (eL){}
      }
    }).catch(function(){});
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot); else setTimeout(boot, 0);
  window.__innState = function(){
    return {loaded:!!D, on:on, by:st.by, lines:st.lines || null, lv:st.lv, splits:api && api.modeSplitN ? api.modeSplitN() : 0, q516:S() ? Object.keys(S().meshes).length : 0, pt:(st.view && st.view.pt) || null, focus:focusKey(), layer:st.layer, iz:st.iz, pick:st.pick ? {kind:st.pick.kind, key:st.pick.key, n:st.pick.muscles.length, skin:st.pick.skin ? st.pick.skin.length : 0} : null,
            view:st.view ? {kind:st.view.kind, key:st.view.key || st.view.base || st.view.id, side:st.view.side || null} : null, drawn:drawn, q:st.q,
            axis:!!(ui.legend && ui.legend.querySelector("[data-inn=axis]")),
            cats:api ? {skin:!!api.categoryOn("skin"), muscle:!!api.categoryOn("muscle"), skinAlpha:api.categoryAlpha ? api.categoryAlpha("skin") : null} : null, plexus:ui.legend ? ui.legend.querySelectorAll(".inn-px").length : 0,
            tags:mk.filter(function(e){ return !e.hidden; }).length, counts:D ? D.counts : null,
            cut:C() ? {avail:true, legend:ui.legend ? ui.legend.querySelectorAll(".inn-cutc").length : 0, nerves:Object.keys(C().nerves).length,
                       regions:IX ? Object.keys(IX.skinIds).length : 0, shown:st.view && st.view.shown || null} : {avail:false}};
  };
  /* Q475 test hook: the cutaneous layer's data as this page reads it -- every skin region of the page with its nerve / status, and the colour map */
  function cutState(){
    if (!C() || !IX) return null;
    var out = {};
    Object.keys(IX.skinIds).forEach(function(b){ var r = cutOf(b); out[b] = r ? {dom:r.dom, also:r.also.slice(), status:r.status, colour:cutColour(b), ids:IX.skinIds[b].slice()} : null; });
    var strs = {}; Object.keys(IX.cutStr).forEach(function(k){ strs[k] = IX.cutStr[k].slice(); });
    return {regions:out, nerves:JSON.parse(JSON.stringify(C().nerves)), structures:strs, colours:st.layer === "cut" ? colourMap() : null};
  }
  /* Q480 test hook: what a muscle is drawn with now -- one row per part */
  function levelOf(k){ if (!IX || !E() || !D.muscles[k]) return null; return rowsOf(k).map(function(r){ return {part:r.part.id, vals:r.vals.map(function(v){ return [v.key, v.colour]; }), alt:r.alt ? [r.alt.key, r.alt.colour] : null}; }); }
  /* test / harness hooks: the screen point of a structure (its mesh centre, projected) and the page's own select (as the panel's list uses) */
  function screenOf(id){
    if (!api || !IX || !IX.byId[id]) return null;
    var r = IX.byId[id], g = null, p;
    try { g = api.geometry ? api.geometry(r.i) : null; } catch (e){ g = null; }
    if (g && g.pos && g.pos.length){ var n = g.pos.length / 3, s = [0, 0, 0]; for (var i = 0; i < g.pos.length; i += 3){ s[0] += g.pos[i]; s[1] += g.pos[i + 1]; s[2] += g.pos[i + 2]; } p = [s[0] / n, s[1] / n, s[2] / n]; }
    else p = [(r.bmin[0] + r.bmax[0]) / 2, (r.bmin[1] + r.bmax[1]) / 2, (r.bmin[2] + r.bmax[2]) / 2];
    return api.toScreen ? api.toScreen(p) : null;
  }
  /* Q453 test hook: the client point of a structure's part nearest the eye (the mean of its nearest share of vertices), placed where the
     picture SHOWS it -- the projection is taken in the engine's buffer and scaled to the canvas box, so it is right even when the buffer
     and the box disagree (the Q453 bug); a real click there lands on the structure's visible surface (a mesh centre can fall inside a limb) */
  function frontOf(id, frac){
    var T = window.__q334, cv = api && api.canvas;
    if (!api || !IX || !IX.byId[id] || !api.geometry || !T || !T.toScreen || !cv) return null;
    var g = null; try { g = api.geometry(IX.byId[id].i); } catch (e){ g = null; }
    if (!g || !g.pos || !g.pos.length) return null;
    var r = cv.getBoundingClientRect(), a = window.innerWidth * window.innerHeight, dpr = Math.min(a > 800000 ? 1.5 : 2, window.devicePixelRatio || 1);   // the engine's own calcDpr
    var kx = dpr / cv.width * r.width, ky = dpr / cv.height * r.height, P = [];
    for (var i = 0; i < g.pos.length; i += 3){ var q = T.toScreen([g.pos[i], g.pos[i + 1], g.pos[i + 2]]); if (q){ q.push(i); P.push(q); } }
    if (!P.length) return null;
    P.sort(function(u, v){ return u[2] - v[2]; });
    var n = Math.max(3, Math.min(P.length, Math.round(P.length * (frac || 0.03)))), x = 0, y = 0, m = [0, 0, 0];
    for (var j = 0; j < n; j++){ x += P[j][0]; y += P[j][1]; for (var k = 0; k < 3; k++) m[k] += g.pos[P[j][3] + k] / n; }
    return [r.left + x / n * kx, r.top + y / n * ky, P[0][2], m];      // [3] = the same point in the model frame (a test can aim the camera at it)
  }
  return {data:function(){ return D; }, pickTrunk:pickTrunk, pickRoot:pickRoot, setBy:setBy, setIz:setIz, screenOf:screenOf, frontOf:frontOf,
          setLayer:setLayer, pickNode:pickNode, pickCut:pickCut, showNerve:showNerve, cutState:cutState, setLv:setLv, levelOf:levelOf, search:function(q){ return search(q).map(function(e){ return e.t + ":" + e.key; }); }, choose:choose,
          select:function(id){ if (on && ctx) ctx.select(id); },
          labelAt:function(id, v){ var L = labs(id), s5 = S(); return L && s5 && v < L.vc ? {derm:s5.derm_levels[L.d[v]], cut:s5.cut_nerves[L.c[v]], derm2:L.d2[v] < 255 ? s5.derm_levels[L.d2[v]] : null, cut2:L.c2[v] < 255 ? s5.cut_nerves[L.c2[v]] : null} : null; },   // Q516: verifiers
          pointAt:function(id){ return pointAt(id); },
          centreOf:function(id){ var r = IX && IX.byId[id], g = null; try { g = r && api.geometry ? api.geometry(r.i) : null; } catch (e){ g = null; } if (!g || !g.pos) return null; var n = g.pos.length / 3, c = [0, 0, 0]; for (var i = 0; i < g.pos.length; i += 3){ c[0] += g.pos[i]; c[1] += g.pos[i+1]; c[2] += g.pos[i+2]; } return [c[0] / n, c[1] / n, c[2] / n]; }};
})();
