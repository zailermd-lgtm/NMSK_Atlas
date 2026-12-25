/* Q272 clinical WORKSPACE MODES -- the shared controller (viewer/modes/modes.js, synced into both templates).
   Generic by design: this public template never names a private clinical tool. A mode is a key ("inj" / "us" / "cmp" / "inn") whose
   PROVIDER an optional add-on registers at attach time (NMSKModes.register(key, {title, short, build, enter, exit})); the add-on
   keeps its own logic and only re-skins it here. Entering a mode: snapshot the anatomy screen (camera, selection, marks, categories,
   parts markers, phone sheets), add body.mode-on + body.mode-<key> (CSS hides the chrome, nothing is destroyed), show the mode bar and
   let the provider build its cards into #mode-main / #mode-pills; the 3-D element and the tools' own panels are DOCKED onto a slot's
   rectangle (fixed positioning, re-placed on resize). Exiting: provider.exit(), undock everything, remove the classes, restore the
   snapshot. The switcher ("מה עושים היום?") shows on the first load of a session (sessionStorage), from the "מצב" toolbar button and
   from a #mode=<key> hash (or a ?mode=<key> query, Q273). */
var NMSKModes = (function(){
  var host = null, api = null, recsCache = null, providers = {}, cur = null, curP = null, ctx = null, snap = null, queued = null, carry = null;
  var docks = [], tick = 0, pollReady = 0, KEY = "nmsk.mode.v1", MODES = ["inj", "us", "cmp", "inn"];
  function $(id){ return document.getElementById(id); }
  function el(tag, attrs, kids){
    var e = document.createElement(tag);
    if (attrs) Object.keys(attrs).forEach(function(k){
      if (k === "text") e.textContent = attrs[k]; else if (k === "html") e.innerHTML = attrs[k];
      else if (k.slice(0, 2) === "on") e.addEventListener(k.slice(2), attrs[k]); else if (attrs[k] != null) e.setAttribute(k, attrs[k]);
    });
    (kids || []).forEach(function(c){ if (c) e.appendChild(typeof c === "string" ? document.createTextNode(c) : c); });
    return e;
  }
  function getApi(){ if (!api && host && host.api) { try { api = host.api(); } catch (err){ api = null; } } return api; }
  function recs(){ if (!recsCache){ var a = getApi(); recsCache = a && a.list ? a.list() : []; } return recsCache; }
  function remember(choice){ try { sessionStorage.setItem(KEY, JSON.stringify({choice:choice, at:Date.now()})); } catch (err){} }
  function remembered(){ try { var j = JSON.parse(sessionStorage.getItem(KEY) || "null"); return j && j.choice ? j.choice : null; } catch (err){ return null; } }
  function fireResize(){ try { window.dispatchEvent(new Event("resize")); } catch (err){} if (host && host.resized) { try { host.resized(); } catch (err2){} } }
  /* ---------- docking: a fixed-positioned element follows a slot's rectangle ---------- */
  function placeDock(d){
    var slot = d.slots.filter(function(s){ var r = s.getBoundingClientRect(); return r.width > 2 && r.height > 2; })[0], st = d.el.style;
    if (!slot || d.hidden){ st.visibility = "hidden"; st.width = "2px"; st.height = "2px"; st.left = "0px"; st.top = "0px"; var was = d.at; d.at = "hidden"; return was !== "hidden"; }
    /* Q453: where the element really is before this pass -- another script (the Q410 figure fit's glide, ending after the mode docked the
       canvas) can have re-sized it under us; then the engine's buffer took THAT size, and putting the box back must tell the engine again */
    var was0 = d.model && (!d.scale || d.scale === 1) ? d.el.getBoundingClientRect() : null;
    var r = slot.getBoundingClientRect(), imp = {position:"fixed", left:r.left + "px", top:r.top + "px", width:r.width + "px", height:r.height + "px", right:"auto", bottom:"auto",
      margin:"0", "min-width":"0", "min-height":"0", "max-width":"none", "max-height":"none", "z-index":String(d.z), overflow:"hidden", "border-radius":getComputedStyle(slot).borderRadius};
    Object.keys(imp).forEach(function(k){ st.setProperty(k, imp[k], "important"); });   // beats the engines' and the tools' own !important layout rules
    st.visibility = "";
    if (d.scale && d.scale !== 1){ st.transform = "scale(" + d.scale + ")"; st.transformOrigin = "50% 50%"; st.clipPath = d.scale > 1 ? "inset(" + ((1 - 1 / d.scale) / 2 * 100).toFixed(3) + "%)" : "none"; }
    else { st.transform = ""; st.clipPath = ""; }
    var at = [r.left, r.top, r.width, r.height, d.scale || 1].join(","), moved = d.at !== at; d.at = at;
    if (was0 && (Math.abs(was0.left - r.left) > 1 || Math.abs(was0.top - r.top) > 1 || Math.abs(was0.width - r.width) > 1 || Math.abs(was0.height - r.height) > 1)) moved = true;
    return moved;                            // Q381: did the element's rectangle change
  }
  /* Q381: a docked model follows its slot, so when the slot's rectangle changes (the window or its pane resized, a page zoom, a card that
     opens) the engine must take the canvas's NEW size. It did not: the engine's own "resize" listener runs before this one and read the
     rectangle of the step before, so the picture stayed stretched over the new box and every overlay placed from the engine's projection
     (the plan's tip / entry pins, labels, part markers) stood off its structure -- measured on Base·Male: window 1400 -> 1000 px wide left a
     1400-px picture on a 1000-px box and the tip's pin 200 px from the muscle. The host is told whenever a model dock's rectangle changed. */
  function placeAll(){
    var ch = false;
    docks.forEach(function(d){ if (placeDock(d) && d.model) ch = true; });
    if (ch && host && host.resized){ try { host.resized(); } catch (err){} }
  }
  function dock(e, slots, z, opt){
    if (!e) return null;
    slots = Array.isArray(slots) ? slots : [slots];
    var d = docks.filter(function(x){ return x.el === e; })[0];
    if (!d){ d = {el:e, style:e.getAttribute("style"), cls:e.className, slots:slots, z:z || 70, hidden:false, scale:1, model:!!(opt && opt.model)}; docks.push(d); }
    else { d.slots = slots; d.z = z || d.z; }
    placeDock(d); if (d.model) fireResize();
    return d;
  }
  function undock(e){
    var i = docks.map(function(x){ return x.el; }).indexOf(e); if (i < 0) return;
    var d = docks.splice(i, 1)[0];
    if (d.style == null) d.el.removeAttribute("style"); else d.el.setAttribute("style", d.style);
    if (d.model) fireResize();
  }
  function undockAll(){ docks.slice().forEach(function(d){ undock(d.el); }); }
  /* ---------- the anatomy screen snapshot (public APIs only) ---------- */
  function takeSnapshot(){
    var s = {host:null, selection:null, cats:[], parts:null, lay:null}, a = getApi();
    try { s.host = host.snapshot(); } catch (err){}
    try { if (window.__panelLayoutState) s.lay = window.__panelLayoutState().state; } catch (err0){}   // the Q267 one-tap layout (Model-only / Split / Compare)
    try { var sel = a && a.selection ? a.selection() : null; if (sel && sel.state) s.selection = sel.state(); } catch (err2){}
    try { var seen = {}; recs().forEach(function(r){ if (r.cat && !seen[r.cat]){ seen[r.cat] = 1; s.cats.push([r.cat, !!a.categoryOn(r.cat)]); } }); } catch (err3){}
    try { var p = a && a.parts ? a.parts() : null; if (p && p.state) s.parts = p.state().mode; } catch (err4){}
    return s;
  }
  function restoreSnapshot(s){
    if (!s) return;
    var a = getApi();
    try { s.cats.forEach(function(c){ if (!!a.categoryOn(c[0]) !== c[1]) a.setCategoryOn(c[0], c[1]); }); } catch (err){}
    try {
      var sel = a && a.selection ? a.selection() : null, st = s.selection;
      if (sel && st){
        sel.clear();
        if (st.marks && st.marks.length){ sel.markIds(st.marks, true, true, true); if (st.sel && st.sel !== "show") sel.setGroup("sel", st.sel, true); if (st.oth && st.oth !== "show") sel.setGroup("oth", st.oth, true); }
      }
    } catch (err2){}
    try { var p = a && a.parts ? a.parts() : null; if (p && p.setMode && s.parts != null && p.state().mode !== s.parts){ p.setMode(s.parts); if (p.dirty) p.dirty(); } } catch (err3){}
    try { if (s.host) host.restore(s.host); } catch (err4){}
    /* the Q267 layout toggle: its own 500 ms poller reacts to the tools a mode opened / closed with a lag (and a tool closed by the mode
       can leave it on Split); put it back exactly through its own public button, never its internals */
    try {
      var b3 = $("t-lay3"), n = 0;
      while (s.lay && window.__panelLayoutState && b3 && window.__panelLayoutState().state !== s.lay && n++ < 3) b3.click();
      if (s.lay) setTimeout(function(){ var m = 0; while (window.__panelLayoutState && b3 && window.__panelLayoutState().state !== s.lay && m++ < 3) b3.click(); }, 1200);
    } catch (err5){}
  }
  /* ---------- the switcher ---------- */
  function switcher(){ return $("mode-switch"); }
  function syncTiles(){
    var sw = switcher(); if (!sw) return;
    Array.prototype.forEach.call(sw.querySelectorAll(".mw-tile"), function(t){
      var k = t.getAttribute("data-mode"), avail = k === "anat" || !!providers[k];
      if (avail) t.removeAttribute("disabled"); else t.setAttribute("disabled", "disabled");
      t.setAttribute("aria-pressed", String((cur || "anat") === k));
    });
    var title = document.title || "";
    Array.prototype.forEach.call(sw.querySelectorAll(".mw-models a"), function(a){ a.classList.toggle("cur", title.indexOf(a.getAttribute("data-page")) >= 0); });
  }
  function showSwitcher(){ var sw = switcher(); if (!sw) return; syncTiles(); sw.hidden = false; var f = sw.querySelector(".mw-tile:not([disabled])"); try { if (f) f.focus(); } catch (err){} }
  function hideSwitcher(){ var sw = switcher(); if (sw) sw.hidden = true; }
  function choose(k){
    if (k === "anat"){ if (cur) exit(); remember("anat"); hideSwitcher(); return; }
    hideSwitcher(); enter(k);
  }
  /* ---------- Q482: the phone sheet ----------
     Owner (2026-12-24, translated): "On a phone the modules hide most of the screen, the most common taps are hidden, they need a long
     drag." On a phone (phone(): the narrow layout's own 760 px switch, or a phone held sideways) the mode's control column becomes ONE
     sheet with four sizes: PEEK (how every mode opens: 30-35 % of the height -- less where the pinned controls need less -- the model in all
     the rest), HALF, FULL, and MIN (its 48 px title row). A tap on the title row goes peek > half > full > peek, a drag of it snaps to the
     nearest size, "–" is min. Held sideways the sheet is a column at the right, 33 / 40 / 45 % of the width. The sizes are this page's own
     UI convention. ctx.sheet(root, {title, pins, host, adopt, last, fit}): root = the scrolling column; pins = rows of the mode's own
     commonest controls, moved to its top (the same elements, their handlers with them; a comment marks each one's place, and leaving the
     phone layout puts them back, so the desktop's own DOM is never changed); adopt = cards that move into the sheet; last() = the control
     the peek ends under when nothing is moved; fit = the peek is only as tall as its pins. */
  var SH = null, PMQ = "(max-width:760px),(max-width:900px) and (max-height:500px) and (orientation:landscape),(pointer:coarse) and (max-width:960px) and (max-height:500px) and (orientation:landscape)";
  var HEAD = 48, BAR = 56, NEXT = {min:"peek", peek:"half", half:"full", full:"peek"}, SIZE_HE = {min:"ממוזער", peek:"קומפקטי", half:"חצי מסך", full:"מלא"};
  function phone(){ try { return window.matchMedia(PMQ).matches; } catch (err){ return window.innerWidth <= 760; } }
  function sideways(){ return window.innerHeight <= 500 && window.innerWidth > window.innerHeight; }
  function rootVar(k, v){ var s = document.documentElement.style; if (v == null) s.removeProperty(k); else s.setProperty(k, v); }
  function typingIn(e){ var a = document.activeElement; return !!(a && e.contains(a) && (a.tagName === "TEXTAREA" || (a.tagName === "INPUT" && !/^(checkbox|radio|range|button|color|file)$/.test(a.type)))); }
  function shMove(e, parent, before){ var c = document.createComment("ms"); e.parentNode.insertBefore(c, e); SH.marks.push([e, c]); parent.insertBefore(e, before || null); }
  function shMount(){
    var o = SH.opt, r = SH.root, box = null;
    SH.head = el("div", {class:"mq-head"}, [
      SH.btn = el("button", {type:"button", class:"mq-title", onclick:function(){ if (SH && !SH.dragged) shSet(NEXT[SH.st]); }}, [el("span", {class:"mq-grab", "aria-hidden":"true"}), SH.tEl = el("b", {class:"mq-t", dir:"auto"}), SH.sEl = el("small", {class:"mq-s", dir:"auto"})]),
      SH.cEl = el("button", {type:"button", class:"mq-b mq-clr", text:"נקה", title:"נקה את הבחירה", onclick:function(){ if (SH && SH.clr) SH.clr(); }}),
      SH.mEl = el("button", {type:"button", class:"mq-b mq-min", text:"–", title:"מזער לשורת הכותרת", "aria-label":"מזער", onclick:function(){ shSet("min"); }}),
      el("button", {type:"button", class:"mq-b mq-x", text:"×", title:"יציאה למצב אנטומיה", "aria-label":"סגור: יציאה למצב אנטומיה", onclick:function(){ exit(); }})]);
    r.insertBefore(SH.head, r.firstChild); r.classList.add("mq-sheet");
    if (o.pins && o.pins.length){
      var host = o.host || r; box = SH.box = el("div", {class:"mq-pins"});
      host.insertBefore(box, host === r ? SH.head.nextSibling : host.firstChild);
      o.pins.forEach(function(p){ if (!Array.isArray(p)){ if (p) shMove(p, box); return; } var row = el("div", {class:"mq-row"}); box.appendChild(row); p.forEach(function(e){ if (e) shMove(e, row); }); });
    }
    (o.adopt || []).forEach(function(e){ if (e) shMove(e, r, box && box.parentNode === r ? box.nextSibling : SH.head.nextSibling); });
    shDrag(SH.head);
    SH.on = true; $("mode-shell").classList.add("mq-on"); shTitle();
  }
  function shUnmount(){
    SH.marks.reverse().forEach(function(m){ if (m[1].parentNode){ m[1].parentNode.insertBefore(m[0], m[1]); m[1].parentNode.removeChild(m[1]); } }); SH.marks = [];
    [SH.head, SH.box].forEach(function(e){ if (e && e.parentNode) e.parentNode.removeChild(e); }); SH.box = SH.head = null;
    SH.root.classList.remove("mq-sheet"); SH.root.removeAttribute("data-mq"); SH.on = false;
    $("mode-shell").classList.remove("mq-on", "mq-side", "mq-kb"); ["--mq-h", "--mq-w", "--mq-ph", "--mq-sb", "--mq-sr", "--mq-kb", "--mq-vv"].forEach(function(k){ rootVar(k, null); });
  }
  function shTitle(){
    if (!SH || !SH.on) return;
    if (SH.tEl.textContent !== SH.t) SH.tEl.textContent = SH.t; if (SH.sEl.textContent !== SH.s) SH.sEl.textContent = SH.s; SH.sEl.hidden = !SH.s; SH.cEl.hidden = !SH.clr;
    SH.btn.setAttribute("aria-label", SH.t + (SH.s ? ", " + SH.s : "") + ". גודל החלונית: " + SIZE_HE[SH.st] + ". הקשה: " + SIZE_HE[NEXT[SH.st]]); SH.btn.setAttribute("aria-expanded", String(SH.st !== "min"));
  }
  /* the sizes for this screen; the sheet's own size and the room the model leaves for it are two values: FULL lies over the model (which keeps
     its HALF place), so a tall sheet never squeezes the picture to a strip */
  function shSizes(){
    var vw = window.innerWidth, vh = window.innerHeight;
    if (sideways()) return {side:true, min:HEAD, peek:Math.round(vw * 0.33), half:Math.round(vw * 0.40), full:Math.round(vw * 0.45)};
    if (SH.st !== "min" && !typingIn(SH.root)){
      var l = SH.opt.last ? SH.opt.last() : SH.box;
      if (l && l.getClientRects().length) SH.need = Math.round(l.getBoundingClientRect().bottom - SH.root.getBoundingClientRect().top + SH.root.scrollTop + 8);
    }
    return {side:false, min:HEAD, peek:Math.round(Math.min(vh * 0.35, Math.max(SH.need || 0, SH.opt.fit ? 0 : vh * 0.30))), half:Math.round(vh * 0.55), full:vh - BAR - 16};
  }
  function shFit(){
    if (!SH) return false;
    var ph = phone(); if (ph && !SH.on) shMount(); else if (!ph && SH.on) shUnmount();
    if (!SH.on) return false;
    var z = SH.z = shSizes(), st = SH.st, mainS = st === "full" ? z.half : z[st], sig;
    $("mode-shell").classList.toggle("mq-side", z.side); SH.root.setAttribute("data-mq", st);
    if (!SH.drag){ rootVar("--mq-h", (z.side ? 0 : z[st]) + "px"); rootVar("--mq-w", (z.side ? (st === "min" ? z.peek : z[st]) : 0) + "px"); }
    rootVar("--mq-ph", (z.side ? 0 : Math.max(z.peek, Math.round(window.innerHeight * 0.35))) + "px"); rootVar("--mq-sb", (z.side ? 0 : mainS) + "px"); rootVar("--mq-sr", (z.side && st !== "min" ? mainS : 0) + "px");
    sig = [z.side, mainS, st].join(); if (sig === SH.sig) return false; SH.sig = sig; return true;
  }
  function shSet(st){
    if (!SH || !NEXT[st]) return false;
    SH.st = st; if (SH.on && (st === "peek" || st === "min")) SH.root.scrollTop = 0;
    shFit(); shTitle(); placeAll(); fireResize();
    if (SH && SH.opt.onState) SH.opt.onState(st);
    return true;
  }
  function shDrag(h){
    var d = null;
    h.addEventListener("pointerdown", function(e){ if (!e.target.closest(".mq-title")) return; SH.dragged = false; d = {x:e.clientX, y:e.clientY, id:e.pointerId, z:SH.z, s:SH.st === "min" ? HEAD : SH.z[SH.st]}; });
    h.addEventListener("pointermove", function(e){
      if (!d || !SH || e.pointerId !== d.id) return;
      var m = d.z.side ? d.x - e.clientX : d.y - e.clientY; if (!SH.drag && Math.abs(m) < 8) return;
      if (!SH.drag){ SH.drag = SH.dragged = true; try { h.setPointerCapture(e.pointerId); } catch (err){} }
      d.now = Math.max(HEAD, Math.min(d.z.full, d.s + m)); d.m = m; rootVar(d.z.side ? "--mq-w" : "--mq-h", Math.round(d.now) + "px");
    });
    function up(e){
      if (!d) return; var k = d; d = null; if (!SH || !SH.drag) return; SH.drag = false;
      var L = ["min", "peek", "half", "full"], i0 = L.indexOf(SH.st), i = 0;
      L.forEach(function(s, n){ if (Math.abs(k.z[s] - k.now) < Math.abs(k.z[L[i]] - k.now)) i = n; });
      if (i === i0 && Math.abs(k.m) > 30) i = Math.max(0, Math.min(3, i0 + (k.m > 0 ? 1 : -1)));      /* a short pull already goes one size on */
      shSet(L[i]); setTimeout(function(){ if (SH) SH.dragged = false; }, 60);                            /* the click that ends the drag is not a tap on the title */
    }
    h.addEventListener("pointerup", up); h.addEventListener("pointercancel", up);
  }
  /* the on-screen keyboard shrinks the visual viewport only (Q461): a sheet or picker with a text field rides on top of it; the model holds still */
  function shKb(){
    if (!SH || !SH.on) return;
    var v = window.visualViewport, k = v && v.scale < 1.05 ? Math.round(window.innerHeight - v.offsetTop - v.height) : 0, on = k > 80;
    $("mode-shell").classList.toggle("mq-kb", on); rootVar("--mq-kb", on ? k + "px" : null); rootVar("--mq-vv", on ? Math.round(v.height) + "px" : null);
  }
  function sheet(root, opt){
    shDrop();
    SH = {root:root, opt:opt || {}, st:"peek", on:false, marks:[], t:(opt && opt.title) || "", s:"", clr:null};
    shFit();
    return {title:function(t, s, clr){ if (!SH) return; SH.t = t || SH.opt.title || ""; SH.s = s || ""; SH.clr = clr || null; shTitle(); }, set:shSet, on:function(){ return !!(SH && SH.on); }, state:function(){ return SH && SH.on ? SH.st : null; }};
  }
  function shDrop(){ if (SH && SH.on) shUnmount(); SH = null; }
  /* ---------- enter / exit ---------- */
  function hist(f){ try { var H = window.NMSKHistory; if (H && typeof H[f] === "function") H[f](); } catch (err){ if (window.console) console.error("mode history:", err); } }
  function makeCtx(key, p){
    var shell = $("mode-shell");
    return {
      key:key, host:host, api:getApi(), recs:recs, el:el, shell:shell, bar:{chips:$("mb-chips"), end:$("mb-end")}, main:$("mode-main"), pills:$("mode-pills"),
      dock:dock, undock:undock, relayout:placeAll, fireResize:fireResize, sheet:sheet,
      modelDock:function(slots, z){ return dock(host.model, slots, z || 70, {model:true}); },
      setDockHidden:function(e, hidden){ var d = docks.filter(function(x){ return x.el === e; })[0]; if (d){ d.hidden = !!hidden; placeDock(d); } },
      setDockScale:function(e, s){ var d = docks.filter(function(x){ return x.el === e; })[0]; if (d){ d.scale = s || 1; placeDock(d); } },
      isPhone:function(){ return host.isPhone ? host.isPhone() : window.innerWidth <= 760; },
      selectedId:function(){ try { return host.selectedId(); } catch (err){ return null; } },
      select:function(id){ try { host.select(id); } catch (err){} },
      recName:function(id){ var r = recs().filter(function(x){ return x.id === id; })[0]; return r ? r.name : (id || ""); },
      side:function(r){ var s = r && r.side; return s === "r" ? "ימין" : s === "l" ? "שמאל" : (s === "right" ? "ימין" : s === "left" ? "שמאל" : ""); },
      exit:function(){ exit(); }
    };
  }
  /* Q355: panels opened in Anatomy that no mode shows (the part-slices panel, the attachments panel and its rings) closed through their own
     close buttons when a mode opens; the ones that were open are reopened through their own public controls on exit */
  function parkPanels(){
    var out = {slices:false, att:false}, sp = $("xsp-panel"), ap = $("pm-att"), b;
    try { if (sp && !sp.hidden){ out.slices = true; b = $("xsp-close"); if (b) b.click(); else sp.hidden = true; } } catch (err){}
    try { if (ap && !ap.hidden){ out.att = true; b = ap.querySelector(".pp-x"); if (b) b.click(); } } catch (err2){}
    return out;
  }
  function unparkPanels(k){
    if (!k) return;
    try { if (k.att){ var a = getApi(), p = a && a.parts ? a.parts() : null; if (p && p.attach) p.attach(true); } } catch (err){}
    try { if (k.slices){ var t = $("t-slices"); if (t && ($("xsp-panel") || {}).hidden) t.click(); } } catch (err2){}
  }
  function enter(key){
    if (!host) return false;
    var p = providers[key];
    if (!p){ queued = key; remember(key); return false; }
    if (!host.ready()){ queued = key; remember(key); waitReady(); return false; }
    if (cur === key) return true;
    if (cur) exit(true);
    queued = null;
    hist("beginScope");                    // Q329: the page-wide undo remembers the screen before the mode (see viewer/q294/history.js)
    var parked = parkPanels(); if (carry){ parked.slices = parked.slices || carry.slices; parked.att = parked.att || carry.att; carry = null; }             // Q355: the Anatomy tools' own panels (Slices, Attachments) close for the mode and come back on exit
    snap = takeSnapshot(); snap.parked = parked;
    cur = key; curP = p; ctx = makeCtx(key, p);
    document.body.classList.add("mode-on", "mode-" + key);
    var shell = $("mode-shell"); shell.hidden = false;
    $("mb-pill").querySelector(".mb-long").textContent = p.title || key; $("mb-pill").querySelector(".mb-short").textContent = p.short || p.title || key;
    ctx.bar.chips.innerHTML = ""; ctx.main.innerHTML = ""; ctx.pills.innerHTML = ""; ctx.pills.hidden = true;
    Array.prototype.slice.call(ctx.bar.end.children).forEach(function(c){ if (c.id !== "mb-exit" && c.id !== "mb-exit-x" && !(c.classList && c.classList.contains("hist-b"))) c.remove(); });   // Q294: the undo / redo / reset buttons stay
    try { p.build(ctx); } catch (err){ console.error("mode " + key + " failed to build:", err); }
    try { p.enter(ctx); } catch (err2){ console.error("mode " + key + " failed to enter:", err2); }
    placeAll(); fireResize();
    clearInterval(tick); tick = setInterval(function(){ if (SH && !SH.drag) shFit(); placeAll(); if (curP && curP.refresh){ try { curP.refresh(ctx); } catch (err3){} } }, 300);
    remember(key); syncTiles();
    return true;
  }
  function exit(silent){
    if (!cur) return;
    clearInterval(tick); tick = 0;
    try { curP.exit(ctx); } catch (err){ console.error("mode exit:", err); }
    undockAll(); shDrop();
    document.body.classList.remove("mode-on", "mode-" + cur, "mode-more");
    var shell = $("mode-shell"); shell.hidden = true; $("mode-main").innerHTML = ""; $("mb-chips").innerHTML = ""; $("mode-pills").innerHTML = "";
    cur = null; curP = null; ctx = null;
    var pk = snap && snap.parked; restoreSnapshot(snap); snap = null; if (silent) carry = pk; else unparkPanels(pk);   // silent = a straight switch to another mode: nothing to put back yet
    hist("endScope");                      // Q329: what the mode set and the exit put back leaves the undo history with it
    fireResize();
    if (!silent) remember("anat");
    syncTiles();
  }
  function waitReady(){
    if (pollReady) return;
    var t0 = Date.now();
    pollReady = setInterval(function(){
      if (host.ready()){ clearInterval(pollReady); pollReady = 0; if (queued && providers[queued]) enter(queued); }
      else if (Date.now() - t0 > 120000){ clearInterval(pollReady); pollReady = 0; }
    }, 250);
  }
  /* ---------- wiring ---------- */
  function init(h){
    host = h;
    var sw = switcher(), shell = $("mode-shell");
    if (sw){
      sw.addEventListener("click", function(e){ var t = e.target.closest(".mw-tile"); if (t && !t.hasAttribute("disabled")) choose(t.getAttribute("data-mode")); });
      $("mw-close").addEventListener("click", function(){ remember(cur || "anat"); hideSwitcher(); });
      sw.addEventListener("keydown", function(e){ if (e.key === "Escape"){ remember(cur || "anat"); hideSwitcher(); } });
    }
    if (shell){
      $("mb-exit").addEventListener("click", function(){ exit(); });
      $("mb-exit-x").addEventListener("click", function(){ exit(); });
    }
    var tb = host.toolbar;
    if (tb){
      var b = el("button", {type:"button", id:"t-mode", class:host.toolClass, title:"מצב עבודה: אנטומיה / תכנון הזרקה / US אבחנתי / השוואת דימות / עצבוב שרירים", text:"מצב", onclick:function(){ showSwitcher(); }});
      var hub = $("t-hub"); if (hub && hub.parentNode === tb) tb.insertBefore(b, hub.nextSibling); else tb.insertBefore(b, tb.firstChild);
    }
    window.addEventListener("resize", function(){ shFit(); placeAll(); });
    if (window.visualViewport) ["resize", "scroll"].forEach(function(n){ visualViewport.addEventListener(n, shKb); });
    /* Q482: a picker card on a phone sits where the sheet is; its title row makes it taller / compact again */
    if (shell) shell.addEventListener("click", function(e){ var p = e.target.closest(".mc-pick .mc-title, .mc-safe .mc-title"); if (p && SH && SH.on && !e.target.closest("button")) p.parentNode.classList.toggle("mq-tall"); });
    var m = /[#&]mode=(inj|us|cmp|inn|anat)\b/.exec(location.hash || "") || /[?&]mode=(inj|us|cmp|inn|anat)\b/.exec(location.search || ""), choice = m ? m[1] : remembered();   /* Q273: ?mode= as well as #mode= */
    if (!choice){ var t0 = Date.now(), w = setInterval(function(){ if (host.ready() || Date.now() - t0 > 90000){ clearInterval(w); if (!cur) showSwitcher(); } }, 200); }
    else if (choice !== "anat"){ queued = choice; waitReady(); }
    syncTiles();
  }
  function register(key, p){
    if (MODES.indexOf(key) < 0) return false;
    providers[key] = p; syncTiles();
    if (queued === key){ if (host && host.ready()) enter(key); else waitReady(); }
    return true;
  }
  /* Q294: Reset (the page-wide history) restores the current mode's own controls through its provider's optional reset() */
  function resetCurrent(){ if (curP && typeof curP.reset === "function"){ try { curP.reset(); } catch (err){} return true; } return false; }
  return {phone:phone, sheet:function(st){ if (st) shSet(st); return SH && SH.on ? {st:SH.st, side:!!SH.z.side, sizes:SH.z, need:SH.need, title:SH.t, sub:SH.s} : null; },   /* Q482 */
          init:init, register:register, enter:enter, exit:function(){ exit(); }, show:showSwitcher, hide:hideSwitcher, current:function(){ return cur; }, resetCurrent:resetCurrent,
          state:function(){ var sid = null; try { sid = host ? host.selectedId() : null; } catch (err){} return {cur:cur, registered:Object.keys(providers), switcherOpen:!!(switcher() && !switcher().hidden), queued:queued, docks:docks.length, selected:sid}; },
          el:el,
          resized:function(){ if (host && host.resized){ try { host.resized(); } catch (err){} } }};   /* Q393: the engine takes its canvas's new size, without a window "resize" event */
})();

window.NMSKModes = NMSKModes;   /* the optional add-ons (separate files) register their providers through the window object */
