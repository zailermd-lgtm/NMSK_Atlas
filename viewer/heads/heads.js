/* Q488: the named heads of the multi-headed muscles, one by one (Base pages; data block nmsk-q488, scripts/anatomy/q488).
   Owner: "split the muscles that have several heads; in the search, let me reach them by the common or by a partial name."
   A head here is a run of triangles of the muscle's own mesh: the model's source has each head as an object of its own and the
   page build had joined them, so nothing is cut by us. The muscle stays one structure for everything else on the page (pose,
   innervation, attachments, hide, fade); a chosen head is drawn in the selection colour, and "Only this head" leaves the others out.
   - search: a muscle's name lists the muscle and, under it, its heads; a head name or any part of it lists the heads. A muscle whose
     heads are meshes of their own (triceps, deltoid...) gets one "whole muscle" button per side.
   - card: Whole muscle | each head, in the place of the Parts chooser.
   Head ids are "<muscle id>#<head>". Inert without the block or without an engine that calls start(). */
var NMSKHeads = (function(){
  "use strict";
  var E = null, L = null, H = {}, by = {}, sel = {}, only = {}, inPick = false, view = null;
  var DROP = /\((heads|parts)\)$/, HEB = /[\u05d0-\u05ea]/;
  // words that name no muscle by themselves: they never count as a muscle's name, and "lateral head" is not "head of the lateral pterygoid"
  var GEN = /^(heads?|parts?|bell(y|ies)|caput|pars|venter|muscul(us|i)|muscles?|\u05e8\u05d0\u05e9|\u05d7\u05dc\u05e7|\u05d1\u05d8\u05df|\u05d4?\u05e9\u05e8\u05d9\u05e8)$/, QUAL = [];
  function fold(s){ return window.NMSKSearchCore ? NMSKSearchCore.fold(s) : String(s || "").toLowerCase(); }
  function load(){
    if (L) return L;
    L = [];
    try { var e = document.getElementById("nmsk-q488"), j = e ? JSON.parse(e.textContent || "{}") : {}; L = j.m || []; } catch (err){ L = []; }
    L.forEach(function(m){
      m.w = words([m.n, m.la].concat(m.he, m.ab)).filter(function(w){ return !GEN.test(w); });
      m.all = {r:[], l:[]};
      m.h.forEach(function(h){
        h.own = words([h.s, h.la, h.he]).filter(function(w){ return !GEN.test(w); }); QUAL = QUAL.concat(h.own);
        h.w = m.w.concat(words([h.n, h.la, h.he].concat(h.ab, h.alt)));
        h.id = {};
        ["r", "l"].forEach(function(s){
          if (h.b){ h.id[s] = h.b + "_" + s; m.all[s].push(h.id[s]); return; }
          var p = m.ids[s], id = p + "#" + h.k;
          h.id[s] = id; H[id] = {id:id, p:p, m:m, h:h, s:s, run:h[s]}; (by[p] = by[p] || []).push(H[id]);
        });
      });
    });
    return L;
  }
  function words(a){ var o = []; a.forEach(function(x){ fold(x).split(" ").forEach(function(w){ if (w && o.indexOf(w) < 0) o.push(w); if (HEB.test(w) && w.charAt(0) === "\u05d4" && w.length > 2) o.push(w.slice(1)); }); }); return o; }

  /* ---------------- search ---------------- */
  function items(){      // the heads as list items of the shared matcher
    load();
    return Object.keys(H).map(function(i){ var x = H[i]; return {id:i, name:x.h.n, latin:x.h.la + " " + x.m.la.replace(/^Musculus/i, "musculi"), cat:"muscle", part:x.m.n, group:"muscle", note:"", sub:1}; });
  }
  function extend(D){      // the search table: "(heads)" rows that answered with the whole muscle (or all its heads) become one row per head
    load();
    if (!L.length || !D || !D.ids || D.q488) return D;
    D.q488 = 1;
    var names = {}; L.forEach(function(m){ names[fold(m.n)] = 1; });
    D.alias = (D.alias || []).filter(function(a){ return !(DROP.test(a.c || "") && names[fold(String(a.c).replace(DROP, "").replace(/ heads\s*$/i, ""))]); });
    D.ids = D.ids.slice(); D.sub = (D.sub || []).slice();
    function slot(id){ var n = D.ids.indexOf(id); if (n < 0){ n = D.ids.length; D.ids.push(id); D.sub[n] = 1; } return n; }
    L.forEach(function(m){ m.h.forEach(function(h){
      var i = [slot(h.id.r), slot(h.id.l)];
      function add(d, k){ var q = fold(d); if (q && q !== fold(h.n)) D.alias.push({q:q, d:d, k:k, c:h.n, i:i, s:"", r:"Q488"}); }
      h.ab.forEach(function(x){ add(x, "abbr"); }); h.alt.forEach(function(x){ add(x, "syn"); });
      add(h.la + " " + m.la.replace(/^Musculus/i, "musculi"), "syn");
      m.he.forEach(function(x){ add(h.he + " \u05e9\u05dc " + x, "he"); });
    }); });
    return D;
  }
  function fits(w, tk){ return tk.every(function(t){ return w.some(function(x){ return x.indexOf(t) === 0; }); }); }
  function fitsMus(m, tk){ return tk.some(function(t){ return !GEN.test(t); }) && fits(m.w, tk); }
  function fitsHead(h, tk){
    var k = tk.filter(function(t){ return !GEN.test(t); });
    if (!k.length || !fits(h.w, tk)) return false;
    return !k.every(function(t){ return fits(QUAL, [t]); }) || fits(h.own, k);      // only "long", "lateral"...: these must be the head's own words
  }
  /* the matcher's answer, completed: every word of the query may start any word of the head's or the muscle's names (so "biceps
     short", "lateral gastroc" and a Hebrew word from the middle of a name work), and a muscle's heads stand right under it */
  function search(R){
    load();
    if (!L.length || !R || !R.q) return R;
    var tk = R.q.split(" ").filter(function(t){ return t && !/^(of|the|muscul(us|i)|muscles?|\u05e9\u05dc|\u05d4?\u05e9\u05e8\u05d9\u05e8)$/.test(t); }), heb = HEB.test(R.q), hit = {}, tree = {}, had = {}, none;
    if (R.approx && !R.note_first && L.some(function(m){ return fitsMus(m, tk) || m.h.some(function(h){ return fitsHead(h, tk); }); })){ R.ids = []; R.score = {}; R.why = {}; R.approx = 0; R.approx_of = ""; }
    none = !R.ids.length;
    R.ids.forEach(function(i){ had[i] = 1; });
    L.forEach(function(m){
      var mus = R.q.length >= 3 && fitsMus(m, tk);
      if (mus && !m.ids) ["r", "l"].forEach(function(s){
        R.groups.push({id:"q488_" + m.m + "_" + s, name:m.n + " \u00b7 whole muscle, " + (s === "r" ? "right" : "left"), src:"", inferred:0,
                       why:"All " + m.all[s].length + " heads / parts together", ids:m.all[s].slice()}); });
      if (m.ids) ["l", "r"].forEach(function(s){ var p = m.ids[s]; if ((R.score[p] || 0) >= 4 || mus) tree[p] = 1; if (mus && (heb || none) && !had[p]){ hit[p] = 1; } });
      if (tk.length > 1 || (heb && R.q.length >= 3)) m.h.forEach(function(h){ if (fitsHead(h, tk)) ["l", "r"].forEach(function(s){ hit[h.id[s]] = 1; }); });
    });
    var out = [], seen = {};
    function put(i, sc){ if (seen[i]) return; seen[i] = 1; out.push(i); if (R.score[i] === undefined) R.score[i] = sc; }
    function tput(i, sc){ put(i, sc); if (tree[i]) (by[i] || []).forEach(function(x){ put(x.id, 2.6); }); }
    var extra = Object.keys(hit).filter(function(i){ return !had[i]; }), low = R.ids.filter(function(i){ return R.score[i] <= 2.6; });
    R.ids.forEach(function(i){ if (low.indexOf(i) < 0) tput(i); });
    extra.sort(function(a, b){ return (a.indexOf("#") < 0 ? 0 : 1) - (b.indexOf("#") < 0 ? 0 : 1); }).forEach(function(i){ tput(i, 2.6); });
    low.forEach(function(i){ tput(i); });
    R.ids = out;
    return R;
  }
  function rows(q8, list){      // the engine's list items plus the heads the search returned, as list-item stand-ins
    if (!q8 || !E) return list;
    q8.forEach(function(i){ var x = H[i], o = x && E.obj(x.p);
      if (o && !o.gone) list.push({id:i, name:x.h.n, layer:o.layer, side:o.side, head:1, atlas:null}); });
    return list;
  }
  function tick(id){
    var b = document.createElement("button"); b.type = "button"; b.className = "ss-mk"; b.textContent = "\u2713"; b.setAttribute("data-id", id);
    var x = H[id]; b.setAttribute("aria-label", "Select " + x.h.n); b.title = "Select / deselect for the selection"; b.setAttribute("aria-pressed", String(on(id)));
    b.addEventListener("click", function(e){ e.stopPropagation(); toggle(id); b.setAttribute("aria-pressed", String(on(id))); });
    return b;
  }

  /* ---------------- the chosen heads ---------------- */
  function live(p){ return !!(E && (E.marked(p) || E.selected() === p)); }
  function of(p){ var a = sel[p]; if (!a) return null; if (!live(p)){ delete sel[p]; delete only[p]; return null; } return a; }
  function on(id){ var x = H[id], a = x && of(x.p); return !!(a && a.indexOf(x.h.k) >= 0); }
  function hist(){ try { var h = window.NMSKHistory; if (h && h.active && h.active()) h.commit(); } catch (err){} }
  function lit(){      // the open result list follows: the head's row is lit, not its muscle's
    Array.prototype.forEach.call(document.querySelectorAll("#list .hd-row .ss-mk"), function(b){
      var i = b.getAttribute("data-id"), c = on(i); b.setAttribute("aria-pressed", String(c));
      if (b.nextSibling && b.nextSibling.classList) b.nextSibling.classList.toggle("sel", c && E.selected() === H[i].p);
    });
    var s = E.selected(), m = s && by[s] && document.querySelector('#list .ss-lrow:not(.hd-row) .ss-mk[data-id="' + s + '"]');
    if (m && m.nextSibling && m.nextSibling.classList) m.nextSibling.classList.toggle("sel", !of(s));
  }
  function done(){ if (E){ E.redraw(); lit(); } if (view && view.sync) view.sync(); }
  function set(p, ks, o){ if (ks && ks.length) sel[p] = ks.slice(); else delete sel[p]; if (o && sel[p]) only[p] = 1; else delete only[p]; done(); }
  function toggle(id){
    var x = H[id], a = of(x.p), c = E.ctl(); if (!x || !c) return;
    if (!E.marked(x.p)){ c.markIds([x.p], true, false, true); a = null; }
    a = a ? a.slice() : []; var n = a.indexOf(x.h.k); if (n >= 0) a.splice(n, 1); else a.push(x.h.k);
    if (!a.length) c.markIds([x.p], false, false, true);
    set(x.p, a); hist();
  }
  function pick(id){      // a press on a head's row: the muscle's card opens as for any row, the head alone is tinted
    var x = H[id]; if (!x || !E) return;
    if (E.marked(x.p)) E.ctl().markIds([x.p], false, false, true);
    inPick = true; try { E.select(x.p, true); } finally { inPick = false; }
    set(x.p, [x.h.k]); hist();
  }
  function onSelect(id){ if (!inPick && id && sel[id]) set(id, null); }      // the muscle itself was pressed: the whole muscle again
  function take(ids){      // a batch from the search: real ids go on to the marking; a head marks its muscle and is remembered
    load();
    var real = [], add = {};
    (ids || []).forEach(function(i){ if (!H[i]) real.push(i); });
    (ids || []).forEach(function(i){ var x = H[i]; if (x && real.indexOf(x.p) < 0) (add[x.p] = add[x.p] || []).push(x.h.k); });
    real.forEach(function(i){ if (sel[i]) set(i, null); });
    Object.keys(add).forEach(function(p){ var a = of(p) || []; if (!a.length && E && E.marked(p)) return;      // already wholly selected: stays whole
      sel[p] = a.concat(add[p].filter(function(k){ return a.indexOf(k) < 0; })); real.push(p); });
    if (Object.keys(add).length) setTimeout(done, 0);
    return real;
  }
  /* what the engine draws: null = nothing special; else [[first triangle, count, chosen]...] of this structure */
  function draw(o){
    var a = sel[o.id]; if (!a || !(a = of(o.id))) return null;
    var out = [];
    (by[o.id] || []).forEach(function(x){ var c = a.indexOf(x.h.k) >= 0; if (c || !only[o.id]) out.push([x.run[0], x.run[1], c]); });
    return out.reduce(function(s, r){ return s + r[1]; }, 0) * 3 <= o.iCount ? out : null;
  }

  /* ---------------- the name card ---------------- */
  function info(id){ load(); return by[id] || null; }
  function render(id, host, card){
    var X = by[id], m = X[0].m, bs = [];
    function el(t, c, x){ var e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; }
    var hd = el("div", "g3-ph"); hd.appendChild(document.createTextNode("Parts of ")); hd.appendChild(el("b", null, m.n));
    var row = el("div", "g3-prow"), note = el("p", "g3-pnote"); row.setAttribute("role", "group"); row.setAttribute("aria-label", "Parts of " + m.n); note.setAttribute("aria-live", "polite");
    function chip(label, k){
      var b = el("button", "g3-pc", label); b.type = "button"; b.setAttribute("data-part", k || "whole"); bs.push([b, k]);
      b.addEventListener("click", function(e){ e.stopPropagation(); var c = E.ctl(); if (!c) return;
        c.markIds(c.state().marks.filter(function(i){ return i !== id; }).concat([id]), true, true, true);
        card.setScope([id], label); set(id, k ? [k] : null); hist(); });
      row.appendChild(b);
    }
    chip("Whole muscle", null); X.forEach(function(x){ chip(x.h.s, x.h.k); });
    function sync(){
      if (!row.isConnected && row.parentNode !== host){ if (view && view.row === row) view = null; return; }
      var a = of(id) || [];
      bs.forEach(function(p){ p[0].setAttribute("aria-pressed", String(p[1] ? a.indexOf(p[1]) >= 0 : !a.length)); });
      note.textContent = "";
      if (!a.length){ if (m.flag) note.textContent = m.flag; return; }
      X.forEach(function(x){ if (a.indexOf(x.h.k) < 0) return;
        note.appendChild(document.createTextNode(x.h.n + " \u00b7 "));
        var h = el("span", null, x.h.he); h.dir = "rtl"; note.appendChild(h);
        note.appendChild(document.createTextNode(" \u00b7 " + x.h.la + (x.h.o ? ". " + (/^insertion/.test(x.h.o) ? "I" + x.h.o.slice(1) : "Origin: " + x.h.o) + " (" + x.h.ref + ")" : "") + ". ")); });
      if (m.flag) note.appendChild(document.createTextNode(m.flag + " "));
      note.appendChild(document.createTextNode("Hide, Fade and Show only act on the whole muscle. "));
      var b = el("button", "g3-pc hd-only", "Only this head"); b.type = "button"; b.setAttribute("aria-pressed", String(!!only[id]));
      b.title = "Leave the other heads out of the 3-D view (a cut face still shows the whole muscle)";
      b.addEventListener("click", function(e){ e.stopPropagation(); set(id, of(id), !only[id]); hist(); });
      note.appendChild(b);
    }
    view = {row:row, sync:sync};
    host.appendChild(hd); host.appendChild(row); host.appendChild(note); sync();
  }

  function getState(){ var o = {}; Object.keys(sel).sort().forEach(function(p){ var a = of(p); if (a) o[p] = {h:a.slice(), o:only[p] ? 1 : 0}; }); return o; }
  function setState(v){ sel = {}; only = {}; Object.keys(v || {}).forEach(function(p){ if (by[p] && v[p].h){ sel[p] = v[p].h.slice(); if (v[p].o) only[p] = 1; } }); setTimeout(done, 0); }
  function start(cfg){      // {obj(id), select(id, focus), selected(), marked(id), ctl(), redraw()}
    load(); if (!L.length) return; E = cfg;
    if (window.NMSKHistory && NMSKHistory.register) NMSKHistory.register("heads488", {get:getState, set:setState, reset:function(){ setState({}); }});
  }
  return {start:start, items:items, extend:extend, search:search, rows:rows, tick:tick, pick:pick, take:take, onSelect:onSelect, draw:draw,
          info:info, render:render, on:on, state:function(){ load(); return {on:!!E, muscles:L.length, heads:Object.keys(H).length, sel:getState()}; }};
})();
