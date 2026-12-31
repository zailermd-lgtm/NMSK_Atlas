/* Marked structures, "show only marked", saved selection sets (Q227). One controller for both viewers. The engine is reached only through the adaptor E:
   modelId() items() -> [{id,name}] (one per structure, in list order)   refresh() re-apply visibility   selected() select(id)   reveal(ids) (switch the layers /
   source classes / hide flags of these structures on)   listIds() (ids the search box shows)   pickId(ev) (cap-aware)   clearHover()   resetEngine() (the
   engine's own isolation / hide / fade / solo / box)   canvas   toolbar + toolClass   isPhone()   [frame(ids)].
   Q232 adds [eligible()] (ids shown by the layers / hidden flags / source facet / side filter, ignoring the selection itself), [categories()] +
   [idsOfCategory(key)] (cheap "mark a whole layer"), and look(id) = the display state of the group (marked = "selected", rest = "others") a structure belongs to:
   "" (as the layers say) | "fade" (opacity fadeAlpha(cls), which keeps a per-class floor -- Q300) | "hide" | "ghost" | "xray" | "hl" (solid colour hlHex(); selected group only). rule(id) is the
   Q227 view of it ("" | "hide" | "ghost") and stays valid. tinted(id) = the amber mark tint.
   The engine asks rule(id): "" = as the layers say, "hide" = not drawn, "ghost" = drawn as a faint ghost and not pickable; isMarked(id) tints a marked
   structure. A selection composes with everything else because it only ADDS a veto: the layer toggles, the source facet, X-ray, the cut plane + slab and the
   parts markers all still apply to what it leaves.
   Persistence: localStorage (try/catch; keyed per model because structure ids differ between models) with an in-memory fallback, plus export / import as text
   and a link (#nmsksel=...). */
function NMSKSelect(E){
  "use strict";
  var $ = function(id){ return document.getElementById(id); };
  var MODEL = String(E.modelId()), KEY = "nmsk.sel.v1:" + MODEL, LP_MS = 520, MARKLIMIT = 400;
  var marks = [], set = {}, ss = "show", os = "show", ghostPref = false, markMode = false, storageOK = true, suppress = false;
  var scope = "sel";                                                            // Q409: what the selection box's actions apply to: "sel" the marked, "oth" all the others (never changes the marks)
  var fade = 0.30, hl = "#59ccf5", tintOn = true, inv = null;                   // Q232: fade opacity 0..1, highlight colour, tint of marked structures, inv = {id:1} ids left out by Invert (null = not inverted)
  /* Q441, owner (2026-12-10): "By DEFAULT, selecting an organ gives it a light-blue colour ... the marking/colour button must always be painted in
     the CURRENT selected colour". hl is now THE selection colour: the tint of the marked (it was a fixed amber), the solid Highlight, the
     single-click tint (Q390) and the colour button's own fill all use it. Default #59ccf5 = the light blue Q390 already gave a click (our
     convention: it reads on skin, muscle and bone). It travels like the other selection values (undo snapshot, saved sets, link, preferences).
     orig = this selection is shown in the tissues' ORIGINAL colours (the answer "original colours, the rest transparent" to the question asked
     when a second structure is selected); askQ = that question is waiting in the selection box. Both belong to the current selection. */
  var HL0 = "#59ccf5", HL_RE = /^#[0-9a-f]{6}$/i, orig = false, askQ = false, askedSel = false, lastN = 0, quietAsk = false, RECENT_MAX = 8;
  /* Q300: a floor on the fade, per tissue class. Until now ONE flat number faded every class, so in the fade view the
     skeleton went to 0.15 exactly like the skin and the owner could not see it ("the skeleton should appear better than
     now that it can not be seen almost at all"). Every product in the Q300 benchmark keeps bone as the layer you orient
     by, so bone and cartilage stop fading well before the rest does. The floor only ever RAISES a class's opacity, so a
     fade is still a fade: soft tissue goes where the user set it. */
  var FADE_FLOOR = {bone:0.55, cartilage:0.40};
  /* Q430, owner (2026-12-08): "It should be possible to control the level of the FADE." The fade level was one slider in the old
     side panel (not drawn since Q409) and three taps under More; the floor above was fixed. Now ONE fade box (fadeBox(), mounted in the
     selection box and in the workspace modes that fade the rest) sets both: the fade level, and how far bone may fade. boneFloor is the
     user's bone floor; cartilage keeps Q300's ratio to it (0.40 / 0.55), so the defaults are exactly Q300's and 0 lets everything fade
     alike. Both travel with the page-wide undo (snapshot), saved views, the remembered selection and the browser preferences. */
  /* Q464, owner (2026-12-15, translated): "the rest at 70 % transparency or so, or however much is chosen ... everything else REALLY stays at
     the chosen transparency." So: (1) the number the user sets is the TRANSPARENCY of the others (shown as such everywhere; fade stays the
     opacity inside, = 1 - transparency, so saved sets / links / undo keep their meaning); default 70 % (opacity 0.30); (2) no floor the user did
     not set: the bone floor is OFF by default and is an explicit control, "minimum visibility for bone" (Q300's reason in its note); a floor
     stored by an older page (it always wrote Q300's 55 %) is not read back -- only one set on this page (marked q464) is. */
  var FADE0 = 0.30, FLOOR0 = 0, FLOOR_RATIO = FADE_FLOOR.cartilage / FADE_FLOOR.bone, boneFloor = FLOOR0;
  var FADE_TAPS = [30, 50, 70, 90], FLOOR_TAPS = [0, 30, 55], fboxes = [], fbP = null, fbDrag = false;     /* FADE_TAPS: transparency % */
  function tp(){ return Math.round((1 - fade) * 100); }                         /* the transparency of the faded, % (what the user reads and sets) */
  function floorOf(cls){ return cls === "bone" ? boneFloor : cls === "cartilage" ? Math.round(boneFloor * FLOOR_RATIO * 1000) / 1000 : 0; }
  function clamp01(v){ v = +v; return v === v ? Math.max(0, Math.min(1, v)) : null; }
  /* Q460, owner (2026-12-13, translated): "if I marked several structures it should be easy to highlight them against a FADE of all the
     others ... and to mark WHOLE SYSTEMS for emphasis, taking them out of the FADE -- if I mark muscles and ligaments I will often want ALL
     the bones complete and the other tissues faded". keep = the systems EXEMPT from the others' state (fade, hide, ghost, x-ray): a structure
     of a kept system that is not marked is drawn as the layers say. The systems are the page's own (NMSKSysMap, Q309: the same table as the
     system on / off buttons); the vessels split into arteries / veins by the page's own calibre table (#nmsk-calibre, Q240: kind a / v),
     a vessel it does not classify stays under "all vessels" only. keep travels like the fade level: undo snapshot, saved sets, library,
     preferences. */
  var keep = {}, KEEP_ALL = ["skeletal", "muscular", "fascial", "nervous", "arteries", "veins", "vascular", "lymphatic", "visceral", "integument", "adipose"];
  var KEEP_HE = {skeletal:"שלד ומפרקים", muscular:"שרירים, גידים ורצועות", fascial:"פאסציות וכיסים", nervous:"עצבים", arteries:"עורקים", veins:"ורידים", vascular:"כל כלי הדם",
    lymphatic:"לימפה", visceral:"איברים", integument:"עור", adipose:"שומן"};
  var KEEP_PRE = [["bones", "עצמות שלמות", ["skeletal"]], ["mlb", "שרירים + רצועות + עצמות", ["muscular", "skeletal"]], ["na", "עצבים + עורקים", ["nervous", "arteries"]],
    ["ves", "כל כלי הדם", ["vascular"]]];
  var KC = {}, KCAL = null, keepSub = {}, keepN = 0;
  function calKind(id){
    if (KCAL === null){ KCAL = {}; try { var ce = document.getElementById("nmsk-calibre"), cj = ce ? JSON.parse(ce.textContent || "{}") : null; if (cj && cj.c) KCAL = cj.c; } catch (eC){ KCAL = {}; } }
    var c = KCAL[id]; return c && c[0] ? c[0] : "";
  }
  function sysMap(){ var M = typeof window !== "undefined" ? window.NMSKSysMap : null; return M && M.ready && M.ready() ? M : null; }
  function subOf(id){                                      /* the keep class of a structure: its system, the vessels split a / v / other */
    var k = KC[id]; if (k !== undefined) return k;
    var M = sysMap(); if (!M) return "";
    var s = M.of(id) || "";
    if (s === "vascular"){ var c = calKind(id); s = c === "a" ? "vascular:a" : c === "v" ? "vascular:v" : "vascular:o"; }
    KC[id] = s; return s;
  }
  function keepSubs(k){ return k === "vascular" ? ["vascular:a", "vascular:v", "vascular:o"] : k === "arteries" ? ["vascular:a"] : k === "veins" ? ["vascular:v"] : [k]; }
  function keepList(){ return KEEP_ALL.filter(function(k){ return keep[k] === 1; }); }
  function keepSet(list){
    keep = {}; keepSub = {};
    (list || []).forEach(function(k){ if (KEEP_ALL.indexOf(k) >= 0){ keep[k] = 1; keepSubs(k).forEach(function(s){ keepSub[s] = 1; }); } });
    keepN = keepList().length;
  }
  function keptId(id){ return keepN > 0 && keepSub[subOf(id)] === 1; }
  /* Q464, owner (2026-12-15, translated): "an option to emphasise specific systems such as bones or nerves, where everything else except what is
     marked within that system REALLY stays at the chosen transparency." foc = the systems EMPHASISED: a marked structure of such a system is drawn
     fully (the selection colour / its highlight); everything else -- every other system, the unmarked part of that system, and what is marked in
     other systems -- is drawn at the others' state, at least faded to the chosen transparency. Different from keep (Q460: a system EXEMPT from
     the fade, drawn whole); a system kept whole stays whole here too. Same keys and vessel split as keep; travels the same way (undo snapshot,
     saved sets, link pack, library). */
  var foc = {}, focSub = {}, focN = 0;
  var FOC_PRE = [["bones", "רק עצמות מסומנות", ["skeletal"]], ["nerves", "רק עצבים מסומנים", ["nervous"]], ["muscles", "רק שרירים מסומנים", ["muscular"]],
    ["arteries", "רק עורקים מסומנים", ["arteries"]]];
  function focList(){ return KEEP_ALL.filter(function(k){ return foc[k] === 1; }); }
  function focSet(list){
    foc = {}; focSub = {};
    (list || []).forEach(function(k){ if (KEEP_ALL.indexOf(k) >= 0){ foc[k] = 1; keepSubs(k).forEach(function(x){ focSub[x] = 1; }); } });
    focN = focList().length;
  }
  /* the chips this page can offer: a system the page carries, arteries / veins only where the calibre table separates them */
  function keepOffer(){
    var M = sysMap(); if (!M) return [];
    var out = [], have = {};
    M.systems().forEach(function(s){ have[s.key] = s; });
    KEEP_ALL.forEach(function(k){
      if (k === "arteries" || k === "veins"){
        if (!have.vascular) return;
        var want = k === "arteries" ? "a" : "v", n = M.ids("vascular").filter(function(i){ return calKind(i) === want; }).length;
        if (n) out.push({key:k, he:KEEP_HE[k], label:k === "arteries" ? "Arteries" : "Veins", n:n});
        return;
      }
      var s = have[k]; if (s && s.n) out.push({key:k, he:KEEP_HE[k] || s.he || s.label, label:k === "vascular" ? "All vessels" : s.label, n:s.n});
    });
    return out;
  }
  var undoStack = [], UNDO_MAX = 20;                                           // Q262: a short-depth undo over pack()-shaped snapshots (ids, mode, ghost, ss/os, fade, hl, inv) -- a convenience, not a full command stack
  var STATES = {show:1, fade:1, hide:1, ghost:1, xray:1, hl:1};
  var data = {v:1, model:MODEL, sets:{}, last:null, remember:true};
  var names = {}, order = [];
  E.items().forEach(function(it){ if (!(it.id in names)){ names[it.id] = it.name || it.id; order.push(it.id); } });
  var sec = $("sel-sec"), fadeEl = $("sel-fade"), fadeVEl = $("sel-fade-v"), hlEl = $("sel-hl"), tintEl = $("sel-tint"), invNoteEl = $("sel-invnote"), chipsEl = $("sel-chips"), cntEl = $("sel-count"), statusEl = $("sel-status"), nameEl = $("sel-name"), setsEl = $("sel-sets"),
      ioEl = $("sel-io"), storeEl = $("sel-store"), remEl = $("sel-remember"), undoEl = $("sel-undo");
  var tbMark = null, tbOnly = null, tbInv = null;
  /* Q319, owner: "it also opens the option of changing the colour of the selected -- all of them, or only from now on."
     ucol is the user's own colour per structure ({id:"#rrggbb"}); ucolNext is the colour a structure receives AT THE MOMENT it is
     marked ("from now on", null = none). It lives here, beside the marks, because the page-wide undo already snapshots this controller:
     Undo puts the colours back with everything else. The engines read it through userHex(id) inside their own colour function, so it
     composes with the highlight (which wins), the amber tint (which a user colour replaces) and the radiographic styles (which are
     applied after, and win). */
  var ucol = {}, ucolNext = null, UCOL_RE = /^#[0-9a-f]{6}$/i;
  /* Q329: a workspace mode's own colours (the innervation mode's nerve / root colours) are DISPLAY state of that mode, not the
     user's: they live in mcol, beside ucol and never inside it. snapshot() / restore() / pack() do not carry mcol, so the
     page-wide undo can never record them and an Undo can never bring them back after the mode is left. While mcol is set it
     REPLACES ucol for drawing (what the mode always did); setModeColours(null) puts the user's own colours back as they were. */
  var mcol = null;
  /* Q495: COMPARE -- two sides of the selection, each in its own colour (our convention: blue = the previous selection, orange = the new
     one). Display state of the selection like the marks: it travels with the page-wide undo and ends as soon as the marks are no longer
     exactly the two sides; the user's own colours (ucol) are never touched. */
  var CMP_COL = ["#2f7de1", "#f08a1d"], cmp = null;
  function cmpSide(id){ return !cmp ? -1 : cmp.b.indexOf(id) >= 0 ? 1 : cmp.a.indexOf(id) >= 0 ? 0 : -1; }
  function colOf(id){ if (mcol) return mcol[id]; var k = cmpSide(id); return k >= 0 ? CMP_COL[k] : ucol[id]; }

  function esc(s){ return String(s == null ? "" : s).replace(/[&<>"]/g, function(c){ return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]; }); }
  function has(id){ return Object.prototype.hasOwnProperty.call(names, id); }
  function name(id){ return has(id) ? names[id] : id; }
  function say(m){ if (statusEl) statusEl.textContent = m || ""; }
  /* ---- storage: always mirrored in memory; the browser store is a convenience that may be blocked (private window, artifact origin) ---- */
  function storeRead(){
    try { var r = localStorage.getItem(KEY); storageOK = true; return r ? JSON.parse(r) : null; }
    catch (err){ storageOK = false; return null; }
  }
  function storeWrite(){
    try { localStorage.setItem(KEY, JSON.stringify(data)); storageOK = true; }
    catch (err){ storageOK = false; }
    storeNote();
  }
  function storeNote(){
    if (!storeEl) return;
    storeEl.textContent = storageOK ? "Saved selections stay in this browser for this model (" + Object.keys(data.sets).length + " saved)."
      : "This browser blocks storage here: selections are kept only until you close the page. Use Export (copy the text) or Copy link to keep one.";
  }
  function modeOf(){
    if (!marks.length) return "all";
    if (ss === "show" && (os === "hide" || os === "ghost")) return "only";
    if ((ss === "hide" || ss === "ghost") && os === "show") return "hide";
    return "all";
  }
  function ghostOf(){ return ghostPref || ss === "ghost" || os === "ghost"; }
  function baseIds(){ return inv ? order.filter(function(id){ return inv[id] === 1; }) : marks.slice(); }
  /* the stored / exported / linked form: when inverted only the ids that were LEFT OUT are kept ("inverse of these"), so the set is small and is re-evaluated
     against whatever is eligible when it is loaded; the older fields (mode, ghost) stay for Q227 readers */
  function pack(){
    var p = {ids:baseIds(), mode:modeOf(), ghost:ghostOf(), ss:ss, os:os, fade:Math.round(fade * 100) / 100, hl:hl, flo:Math.round(boneFloor * 100) / 100, q464:1};
    if (focN) p.foc = focList();                                                // Q464
    if (inv) p.inv = true;
    if (orig) p.orig = true;                                                    // Q441
    if (keepN) p.keep = keepList();                                             // Q460
    if (cmp) p.cmp = {a:cmp.a.slice(), b:cmp.b.slice()};                        // Q506: Compare travels with saved sets and the link
    if (window.NMSKVariants && NMSKVariants.encode) p.vr = NMSKVariants.encode() || "=";   // Q508: which variants are drawn ("=" = the page's load default)
    return p;
  }
  function persistLast(){
    data.remember = !remEl || !!remEl.checked;
    data.last = data.remember ? pack() : null;
    data.tint = tintOn; data.fade = Math.round(fade * 100) / 100; data.flo = Math.round(boneFloor * 100) / 100;     // Q430: the fade level and the bone floor are preferences, kept with or without a selection
    data.hl = hl;                                                                                                    // Q441: and the selection colour
    data.keep = keepList();                                                                                          // Q460: and the systems kept whole
    data.q464 = 1;                                                                                                   // Q464: the floor / fade stored from here on are the user's
    if (typeof data.q474t === "number") data.q474t = Math.round(data.q474t);                                        // Q474: the one-tap highlight's own level
    storeWrite();
  }
  /* ---- the selection itself: two groups, "selected" (marked) and "others", each with its own display state ---- */
  function stateOf(id){
    if (!marks.length) return "";
    if (focN){                                                                   /* Q464: a system emphasised -- see focBox() */
      var inF = focSub[subOf(id)] === 1, mk = set[id] === 1;
      if (mk && inF) return ss === "hl" ? "hl" : "";                             /* its marked structures: fully emphasised */
      if (keepN && keptId(id)) return "";                                        /* a system kept whole stays whole */
      var fo = (os === "hide" || os === "ghost" || os === "xray") ? os : "fade";  /* everything else: the others' state, at least faded */
      return fo === "fade" && fade <= 0.005 ? "hide" : fo;
    }
    var s = set[id] === 1 ? ss : os;
    if (s !== "show" && keepN && set[id] !== 1 && keptId(id)) return "";     // Q460: a system kept whole is out of the others' fade / hide
    if (s === "fade" && fade <= 0.005) s = "hide";            // 0 % opacity = not drawn at all (no pick, no cap)
    return s === "show" ? "" : s;
  }
  function rule(id){ var s = stateOf(id); return s === "hide" ? "hide" : s === "ghost" ? "ghost" : ""; }
  function ghosting(){ return marks.length > 0 && (ss === "ghost" || os === "ghost"); }
  function translucent(){ return marks.length > 0 && (focN > 0 || [ss, os].some(function(s){ return s === "fade" || s === "ghost" || s === "xray"; })); }
  function activeState(){ return marks.length > 0 || ss !== "show" || os !== "show" || ghostPref; }
  function tinted(id){ return tintOn && !orig && !inv && ss === "show" && set[id] === 1 && !colOf(id) && !(q4 && q4.plain[id] === 1); }          // no amber tint while inverted: the marked set is the whole rest of the body
  function hlHex(){ return parseInt(hl.slice(1), 16); }
  function fixStates(){
    if (!STATES[ss]) ss = "show";
    if (!STATES[os] || os === "hl") os = "show";
    if (!marks.length){ ss = os = "show"; ghostPref = false; inv = null; orig = false; }
  }
  function syncButtons(){
    var l = document.querySelectorAll(".ss-mk[data-id]");
    for (var i = 0; i < l.length; i++) l[i].setAttribute("aria-pressed", String(set[l[i].getAttribute("data-id")] === 1));
  }
  function renderChips(){
    if (chipsEl){
      var h = "", n, i;
      if (inv){                                              // inverted: show what was LEFT OUT (the marked set is everything else eligible)
        var ex = baseIds(); n = Math.min(ex.length, MARKLIMIT);
        h += '<span class="ss-chip ss-all"><span class="t">Inverted: all other ' + marks.length + '</span></span>';
        for (i = 0; i < n; i++) h += '<span class="ss-chip ss-exc"><span class="t" title="Left out: ' + esc(name(ex[i])) + '">not ' + esc(name(ex[i])) +
          '</span><button type="button" data-exc="' + esc(ex[i]) + '" aria-label="Select ' + esc(name(ex[i])) + ' too" title="Select this one too">+</button></span>';
        if (ex.length > n) h += '<span class="ss-chip"><span class="t">+' + (ex.length - n) + ' more left out</span></span>';
      } else {
        n = Math.min(marks.length, MARKLIMIT);
        for (i = 0; i < n; i++) h += '<span class="ss-chip"><span class="t" title="' + esc(name(marks[i])) + '">' + esc(name(marks[i])) +
          '</span><button type="button" data-id="' + esc(marks[i]) + '" aria-label="Deselect ' + esc(name(marks[i])) + '" title="Deselect">&times;</button></span>';
        if (marks.length > n) h += '<span class="ss-chip"><span class="t">+' + (marks.length - n) + ' more</span></span>';
      }
      chipsEl.innerHTML = h;
    }
    if (cntEl) cntEl.textContent = String(marks.length);
    if (sec && sec.classList){ sec.classList.toggle("has-marks", marks.length > 0); sec.classList.toggle("is-inverted", !!inv); }
  }
  var PRESETS = {isolate:["show", "hide"], fadeoth:["show", "fade"], fadesel:["fade", "show"], hidesel:["hide", "show"], hlsel:["hl", "show"]};
  /* ---- Q495, owner (2026-12-28, translated): "on the phone, on a tap or on marking via search there MUST be fade, hide, mark and make the
     unselected transparent. Then, if I mark another organ or another system - the same idea: it can be added to, compared with, etc. the
     previous selection." a = the previous selection, b = the new pick. Each choice is one undo step. ---- */
  var pend = null, pairEls = [];
  function uniqIds(l){ var s = {}, o = []; (l || []).forEach(function(i){ if (has(i) && !s[i]){ s[i] = 1; o.push(i); } }); return o; }
  function sameSet(x, y){ return x.length === y.length && x.every(function(i){ return y.indexOf(i) >= 0; }); }
  function cmpCheck(){
    if (cmp && !sameSet(uniqIds(cmp.a.concat(cmp.b)), marks)) cmp = null;
    if (pend && !marks.length) pend = null;
  }
  /* phone: a choice made on the name card (which already carries the actions) must not make the selection sheet come up over it */
  function quiet(f){
    var was = panelShown(), r = f();
    if (!was && E.isPhone && E.isPhone()){ panClosed = true; panAsked = false; ui(); }
    return r;
  }
  function pairDo(how, a, b){
    a = uniqIds(a); b = uniqIds(b); if (!b.length) return false;
    var both = uniqIds(a.concat(b));
    var r = quiet(function(){ return step(function(){
      beginChange();
      var list = how === "replace" ? b : how === "start" ? b : both, keepLook = how === "add" || how === "replace";
      var na = null, nb = null;
      if (how === "compare"){ nb = b; na = a.filter(function(i){ return b.indexOf(i) < 0; }); if (!na.length) return false; }
      else if (how === "toA" || how === "toB"){
        if (!cmp) return false;
        na = how === "toA" ? uniqIds(cmp.a.concat(b)) : cmp.a.filter(function(i){ return b.indexOf(i) < 0; });
        nb = how === "toB" ? uniqIds(cmp.b.concat(b)) : cmp.b.filter(function(i){ return b.indexOf(i) < 0; });
        list = uniqIds(na.concat(nb)); keepLook = true;
      }
      var was = marks.length;
      marks = []; set = {}; list.forEach(function(i){ set[i] = 1; marks.push(i); });
      inv = null; orig = false; askQ = false; askedSel = true; lastN = marks.length; q4 = null;
      if (!keepLook || !was){ ss = os = "show"; ghostPref = false; focSet([]); }
      if (ss === "hide") ss = "show";
      cmp = null;
      if (na){ cmp = {a:na, b:nb}; ss = "show"; os = "fade"; ghostPref = false; focSet([]); keepSet([]); if (fade > 0.3 || fade <= 0.005) fade = 0.15; }
      pend = null;
      if (E.reveal) E.reveal(list);
      say(how === "compare" ? "Comparing: blue = the previous selection, orange = the new one; everything else " + tp() + " % transparent. Undo goes back."
        : (how === "add" || how === "toA" || how === "toB") ? "Added: " + marks.length + " selected." : "Selection replaced: " + marks.length + " selected.");
      changed(); return true;
    }); });
    pairPaintAll();
    return r;
  }
  /* a whole group / system was just picked (it replaced, or was added to, what was selected): offer the three choices */
  function pairOffer(a, b, label){
    a = uniqIds(a); b = uniqIds(b);
    pend = a.length && b.length && !sameSet(a, b) && !b.every(function(i){ return a.indexOf(i) >= 0; }) ? {a:a, b:b, label:label || ""} : null;
    if (pend && !inMode()){ panClosed = false; panAsked = true; }
    ui(); pairPaintAll(); return !!pend;
  }
  function sideName(l, label){ return label || (l.length === 1 ? name(l[0]) : l.length + " structures"); }
  function pairBtn(host, key, txt, title, f, pressed){
    var e = document.createElement("button"); e.type = "button"; e.className = "sp-b"; e.setAttribute("data-pair", key); e.textContent = txt; e.title = title;
    if (pressed !== undefined) e.setAttribute("aria-pressed", String(pressed));
    e.addEventListener("click", function(ev){ ev.stopPropagation(); ev.preventDefault(); f(); });
    host.appendChild(e); return e;
  }
  function factsOf(ids){
    var out = {sys:[], nerve:[], act:[]}, S = sysMap(), G = window.NMSKGroups342, D = null, L = window.learnCtl;
    try { D = G && G.data ? G.data() : null; if (!D && G && G.load){ var p = G.load(); if (p && p.then) p.then(function(){ pairPaintAll(true); }); } } catch (e0){}
    function add(l, v){ if (v && l.indexOf(v) < 0) l.push(v); }
    ids.forEach(function(id){
      if (S){ var k = S.of(id); (S.systems() || []).forEach(function(s){ if (s.key === k) add(out.sys, s.label); }); }
      if (D) Object.keys(D.m).forEach(function(mk){
        var m = D.m[mk];
        if (!["r", "l", "mid"].some(function(x){ return m[x] && m[x].indexOf(id) >= 0; }) || !(m.nv || []).length) return;
        add(out.nerve, m.nv.map(function(n){ return String(n).replace(/_n$/, " n.").replace(/_/g, " "); }).join(", ") + (m.rt ? " (" + m.rt + ")" : "") +
          ((m.src || []).length ? " · sources: " + m.src.join(", ") : ""));
      });
      var i = null; try { i = L && L.playInfo ? L.playInfo(id) : null; } catch (e1){}
      if (i && i.items && i.items.length){ var en = i.items.filter(function(x){ return x.en !== "All together"; }).map(function(x){ return x.en; });
        add(out.act, en.filter(function(v, n){ return en.indexOf(v) === n; }).join("; ") + " · cited (data/muscles)"); }
    });
    return out;
  }
  function cmpTable(){
    var d = document.createElement("div"); d.className = "sp-cmp"; d.setAttribute("data-pair-cmp", "");
    [cmp.a, cmp.b].forEach(function(l, k){
      var c = document.createElement("div"); c.className = "sp-col"; c.setAttribute("data-side", k ? "b" : "a"); c.style.borderTopColor = CMP_COL[k];
      var h = '<p class="sp-h"><span class="sp-sw" style="background:' + CMP_COL[k] + '"></span>' + (k ? "New" : "Previous") + " · " + l.length + "</p><p class=\"sp-n\" dir=\"auto\">" +
        l.slice(0, 4).map(function(i){ return esc(name(i)); }).join("<br>") + (l.length > 4 ? "<br>+ " + (l.length - 4) + " more" : "") + "</p>";
      var f = factsOf(l.slice(0, 4));
      [["System", f.sys], ["Nerve", f.nerve], ["Action", f.act]].forEach(function(q){
        h += '<p class="sp-f"><b>' + q[0] + "</b> " + (q[1].length ? esc(q[1].join(" | ")) : "–") + "</p>"; });
      c.innerHTML = h; d.appendChild(c);
    });
    return d;
  }
  /* one element per host (the name card, the selection box). o() = the host's own offer {a, b, label} or null; a group offer wins */
  function pairPaint(el, force){
    var o = pend || (el.__offer ? el.__offer() : null);
    if (o && marks.length === 0 && !o.a.length) o = null;
    var c = cmp && el.__cmp !== false;
    var third = c && o && !pend && o.b.some(function(i){ return cmpSide(i) < 0; });
    var sig = [c ? cmp.a.join(",") + "/" + cmp.b.join(",") : "", o ? o.a.join(",") + ">" + o.b.join(",") : "", third].join("#");
    if (!force && sig === el.__sig) return;
    el.__sig = sig; el.textContent = "";
    var offer = o && (!c || third) && !o.b.every(function(i){ return o.a.indexOf(i) >= 0; }) ? o : null;
    if (pend) offer = pend;
    el.hidden = !offer && !c;
    if (offer){
      var t = document.createElement("p"); t.className = "sp-t"; t.setAttribute("dir", "auto");
      t.textContent = third ? "Add " + sideName(offer.b) + " to:" : "Previous: " + sideName(offer.a) + " · new: " + sideName(offer.b, offer.label);
      el.appendChild(t);
      var row = document.createElement("div"); row.className = "sp-row"; el.appendChild(row);
      if (third){
        pairBtn(row, "toA", "+ Blue", "Add to the blue side", function(){ pairDo("toA", offer.a, offer.b); });
        pairBtn(row, "toB", "+ Orange", "Add to the orange side", function(){ pairDo("toB", offer.a, offer.b); });
        pairBtn(row, "start", "Start over", "Only the new one is selected", function(){ pairDo("start", offer.a, offer.b); });
      } else {
        var all = uniqIds(offer.a.concat(offer.b));
        pairBtn(row, "add", "+ Add", "Both selections together", function(){ pairDo("add", offer.a, offer.b); }, sameSet(all, marks));
        pairBtn(row, "replace", "Replace", "Only the new one is selected", function(){ pairDo("replace", offer.a, offer.b); }, sameSet(offer.b, marks));
        pairBtn(row, "compare", "⇄ Compare", "Previous in blue, new in orange, everything else transparent", function(){ pairDo("compare", offer.a, offer.b); });
      }
      pairBtn(row, "x", "×", "Close this offer (nothing changes)", function(){ pend = null; if (el.__dismiss) el.__dismiss(); pairPaintAll(true); }).setAttribute("aria-label", "Close this offer");
    }
    if (c) el.appendChild(cmpTable());
  }
  function pairPaintAll(force){ pairEls.forEach(function(e){ try { pairPaint(e, force); } catch (err){} }); }
  function pairBox(opt){
    var d = document.createElement("div"); d.className = "sp"; d.hidden = true;
    d.__offer = opt && opt.offer; d.__dismiss = opt && opt.dismiss; pairEls.push(d); pairPaint(d);
    return d;
  }

  function ui(){
    var n = marks.length, md = modeOf();
    function pr(id, v){ var e = $(id); if (e) e.setAttribute("aria-pressed", String(v)); }
    pr("sel-only", md === "only"); pr("sel-hide", md === "hide"); pr("sel-ghost", ghostOf()); pr("sel-markmode", markMode); pr("sel-invert", !!inv);
    ["sel-only", "sel-hide", "sel-clear", "sel-ghost"].forEach(function(id){ var e = $(id); if (e) e.disabled = !n; });
    var gb = document.querySelectorAll(".ss-st[data-g]");
    for (var i = 0; i < gb.length; i++){ var g = gb[i].getAttribute("data-g"), st = gb[i].getAttribute("data-s");
      gb[i].setAttribute("aria-pressed", String((g === "sel" ? ss : os) === st)); gb[i].disabled = !n; }
    Object.keys(PRESETS).forEach(function(k){ var e = $("sel-p-" + k); if (!e) return; e.disabled = !n; e.setAttribute("aria-pressed", String(n > 0 && ss === PRESETS[k][0] && os === PRESETS[k][1])); });
    if (fadeEl){ fadeEl.value = String(Math.round(fade * 100)); } if (fadeVEl) fadeVEl.textContent = Math.round(fade * 100) + " %";
    if (hlEl && hlEl.value !== hl) hlEl.value = hl;
    if (tintEl) tintEl.checked = tintOn;
    if (invNoteEl) invNoteEl.hidden = !inv;
    barClear(n);
    if (tbMark){ tbMark.setAttribute("aria-pressed", String(markMode)); tbMark.textContent = n ? "Select · " + n : "Select"; }
    if (tbOnly){ tbOnly.setAttribute("aria-pressed", String(md === "only")); tbOnly.hidden = !n; tbOnly.textContent = md === "only" ? "Show all" : "Only selected";
      tbOnly.title = md === "only" ? "Show everything again (the selection stays)" : "Show only the selected structures"; }
    if (tbInv){ tbInv.setAttribute("aria-pressed", String(!!inv)); tbInv.hidden = !n; }
    var H = histOn();
    if (undoEl) undoEl.disabled = H ? !H.canUndo() : !undoStack.length;
    var rEl = $("sel-redo"); if (rEl) rEl.disabled = H ? !H.canRedo() : true;
    /* Q294: the at-a-glance summary -- how each group is drawn right now, in words */
    var ls = $("ss-look-sel"), lo = $("ss-look-oth"), all = $("ss-q-all");
    if (ls){ ls.textContent = n ? LOOKW[ss] : "\u2013"; ls.setAttribute("data-s", n ? ss : ""); }
    if (lo){ lo.textContent = n ? LOOKW[os] : "shown"; lo.setAttribute("data-s", n ? os : "show"); }
    if (all){ all.disabled = !n; all.setAttribute("aria-pressed", String(ss === "show" && os === "show")); }
    var ft = document.querySelectorAll("#ss-fadetaps [data-fa]");
    for (var fi = 0; fi < ft.length; fi++) ft[fi].setAttribute("aria-pressed", String(Math.round(fade * 100) === +ft[fi].getAttribute("data-fa")));
    syncFadeBoxes(); syncKeeps();
    scene();
    if (document.body && document.body.classList) document.body.classList.toggle("ss-marking", markMode);
    paintPanel();
    pairPaintAll();
  }
  var LOOKW = {show:"shown", fade:"faded", hide:"hidden", ghost:"ghosted", xray:"x-ray", hl:"highlighted"};
  function histOn(){ return (typeof window !== "undefined" && window.NMSKHistory && window.NMSKHistory.active && window.NMSKHistory.active()) ? window.NMSKHistory : null; }
  /* Q294: what the scene draws now (engine adaptor E.stats() -> {shown, hidden, faded}, optional) */
  function scene(){
    var e = $("ss-scene"); if (!e || !E.stats) return;
    var t = null; try { t = E.stats(); } catch (err){ t = null; }
    e.textContent = t ? "On screen: " + t.shown + " shown \u00b7 " + t.hidden + " hidden" + (t.faded ? " \u00b7 " + t.faded + " faded" : "") : "";
  }
  function showAll(){
    if (!marks.length){ say("Select at least one structure first."); return; }
    if (ss === "show" && os === "show" && !focN) return;
    beginChange(); ss = os = "show"; ghostPref = false; focSet([]); say("Everything drawn normally (the selection stays)."); changed();
  }
  /* Q294: the full state for the page-wide undo / redo (NMSKHistory) */
  function snapshot(){ return {cmp:cmp ? {a:cmp.a.slice(), b:cmp.b.slice()} : null, marks:marks.slice(), inv:inv ? baseIds() : null, ss:ss, os:os, fade:Math.round(fade * 1000) / 1000, flo:Math.round(boneFloor * 1000) / 1000, hl:hl, tint:tintOn, ghost:ghostPref, markMode:markMode, ucol:JSON.parse(JSON.stringify(ucol)), ucolNext:ucolNext, orig:orig, ask:askQ, keep:keepList(), foc:focList(), q464:1, q474:q4 ? {base:q4.base.slice(), plain:Object.keys(q4.plain), prev:q4.prev, env:q4.env.slice()} : null}; }
  function restore(o){
    if (!o) return;
    marks = []; set = {};
    (o.marks || []).forEach(function(id){ if (has(id) && set[id] !== 1){ set[id] = 1; marks.push(id); } });
    inv = null; if (o.inv && marks.length){ inv = {}; o.inv.forEach(function(id){ inv[id] = 1; }); }
    ss = STATES[o.ss] ? o.ss : "show"; os = STATES[o.os] && o.os !== "hl" ? o.os : "show";
    ucol = {}; if (o.ucol) Object.keys(o.ucol).forEach(function(k){ if (has(k) && UCOL_RE.test(o.ucol[k])) ucol[k] = o.ucol[k]; });
    ucolNext = UCOL_RE.test(o.ucolNext || "") ? o.ucolNext : null;
    if (typeof o.fade === "number") fade = o.fade; if (o.q464 && typeof o.flo === "number" && clamp01(o.flo) !== null) boneFloor = clamp01(o.flo); else if (!o.q464) boneFloor = 0;     /* Q464: an older snapshot's floor was Q300's default, not the user's */ if (typeof o.hl === "string") hl = o.hl; tintOn = o.tint !== false; ghostPref = !!o.ghost; markMode = !!o.markMode;
    if (Array.isArray(o.keep)) keepSet(o.keep);                                 /* Q460: like the fade level, an older snapshot without it leaves it */
    focSet(Array.isArray(o.foc) ? o.foc : []);                                  /* Q464 */
    cmp = o.cmp && o.cmp.a && o.cmp.b ? {a:o.cmp.a.filter(has), b:o.cmp.b.filter(has)} : null; pend = null;   /* Q495 */
    q4 = null; if (o.q474 && Array.isArray(o.q474.base)){ q4 = {base:o.q474.base.filter(has), plain:{}, prev:typeof o.q474.prev === "number" ? o.q474.prev : FADE0, env:Array.isArray(o.q474.env) ? o.q474.env.slice() : []}; (o.q474.plain || []).forEach(function(id){ q4.plain[id] = 1; }); }     /* Q474 */
    orig = !!o.orig && marks.length > 0; askQ = !!o.ask && marks.length > 1; askedSel = marks.length > 1;     /* Q441: an Undo / Redo never asks again; it puts the question back as it was */
    if (modeOf() === "only" && E.reveal) E.reveal(marks);
    quietAsk = true; try { changed(); } finally { quietAsk = false; }
  }
  function changed(){
    cmpCheck();
    multiCheck(); fixStates(); renderChips(); syncButtons(); ui(); persistLast(); E.refresh();
  }
  /* ---- Q441: the question asked ONCE per selection, when a second structure is selected (marks going from 0 / 1 to 2 or more): keep the
     selection colour, or show the selected in their ORIGINAL colours with the rest strongly transparent (the Q430 fade: os = "fade" at the
     user's fade level, bone keeping its floor). data.multi = "ask" (default) | "keep" | "orig" ("don't ask again": that answer is applied
     at once, in the same undo step as the marking); data.mlast = the last answer (offered first). Not inside a workspace mode (it owns its
     own look), not while inverted (the marked set is then the whole rest of the body), not for a loaded / restored selection. ---- */
  function inMode(){ return typeof document !== "undefined" && document.body && document.body.classList && document.body.classList.contains("mode-on"); }
  function multiPref(){ return data.multi === "keep" || data.multi === "orig" ? data.multi : "ask"; }
  function applyMulti(m){
    if (m === "orig"){ orig = true; ss = "show"; if (os === "show") os = "fade"; }
    else { orig = false; if (os === "fade" && lastAuto) os = "show"; }
    lastAuto = m === "orig";
  }
  var lastAuto = false;
  function multiCheck(){
    var n = marks.length;
    if (!n){ orig = false; askQ = false; askedSel = false; lastAuto = false; }
    else if (n >= 2 && lastN < 2 && !inv && !quietAsk && !askedSel && !inMode()){
      askedSel = true;
      var m = multiPref();
      if (m === "ask") askQ = true; else applyMulti(m);
    }
    if (n < 2 || inv) askQ = false;
    lastN = n;
  }
  function answerMulti(m, never){
    if (m !== "keep" && m !== "orig") return false;
    return step(function(){
      beginChange();
      applyMulti(m); askQ = false; data.mlast = m; if (never) data.multi = m;
      say(m === "orig" ? "The selected are shown in their own colours; the rest at " + tp() + " % transparency." : "The selected keep the selection colour " + hl + ".");
      changed(); return true;
    });
  }
  function setMultiPref(m){ data.multi = m === "keep" || m === "orig" ? m : "ask"; persistLast(); ui(); return data.multi; }
  /* Q262: a short-depth undo. Each state-changing action pushes a snapshot of the state it is ABOUT to replace (the same
     ids/mode/ghost/ss/os/fade/hl/inv shape pack() already produces); Undo pops the last one and re-applies it via applyPack,
     the same path Load/Import already use. Deliberately lightweight (a bounded stack, not a full command pattern): good enough
     to back out of the last few marks/presets/resets, not a multi-branch history. */
  function beginChange(){
    try { undoStack.push(JSON.stringify(pack())); } catch (err){}
    if (undoStack.length > UNDO_MAX) undoStack.shift();
    if (undoEl) undoEl.disabled = false;
  }
  function undo(){
    if (!undoStack.length){ say("Nothing to undo."); return false; }
    var raw = undoStack.pop(), p;
    try { p = JSON.parse(raw); } catch (err){ ui(); return false; }
    applyPack(p);
    say("Undid the last change.");
    changed();
    return true;
  }
  function mark(id, on){
    if (!has(id)) return false;
    var is = set[id] === 1;
    if (on === undefined) on = !is;
    if (on && !is){ set[id] = 1; marks.push(id); if (inv) delete inv[id]; if (ucolNext) ucol[id] = ucolNext; }
    else if (!on && is){ delete set[id]; marks.splice(marks.indexOf(id), 1); if (inv) inv[id] = 1; }
    else return false;
    if (!marks.length){ ss = os = "show"; ghostPref = false; inv = null; }
    return true;
  }
  function toggle(id, fromList){
    if (!has(id)) return false;
    beginChange();
    var was = set[id] === 1;
    mark(id);
    if (!was && fromList && E.reveal) E.reveal([id]);
    say(name(id) + (was ? " deselected." : " selected.") + " " + marks.length + " selected.");
    changed();
    return true;
  }
  function setMode(m){
    if (m !== "all" && !marks.length){ say("Select at least one structure first."); ss = os = "show"; changed(); return; }
    beginChange();
    var cur = modeOf();
    if (cur === m || m === "all"){ ss = os = "show"; ghostPref = false; }
    else if (m === "only"){ ss = "show"; os = ghostPref ? "ghost" : "hide"; }
    else if (m === "hide"){ ss = ghostPref ? "ghost" : "hide"; os = "show"; }
    if (modeOf() === "only" && E.reveal) E.reveal(marks);       // an explicit choice beats a switched-off layer
    var md = modeOf();
    say(md === "only" ? "Showing only the " + marks.length + " selected." : md === "hide" ? "Selected structures hidden." : "Showing everything again.");
    changed();
  }
  function setGhost(v){
    if (!marks.length){ say("Select at least one structure first."); changed(); return; }
    beginChange();
    ghostPref = v === undefined ? !ghostOf() : !!v;
    if (ghostPref){ if (ss === "hide") ss = "ghost"; if (os === "hide") os = "ghost"; }
    else { if (ss === "ghost") ss = "hide"; if (os === "ghost") os = "hide"; }
    say(ghostPref ? "The rest is drawn as faint ghosts." : "Ghosting off.");
    changed();
  }
  var WORD = {show:"shown normally", fade:"faded", hide:"hidden", ghost:"drawn as ghosts", xray:"drawn as X-ray", hl:"highlighted"};
  /* group = "sel" (the marked structures) or "oth" (everything else); clicking the active state again goes back to "show" */
  function setGroup(g, st, noToggle){
    if (!marks.length){ say("Select at least one structure first."); changed(); return; }
    if (!STATES[st] || (g === "oth" && st === "hl")) return;
    beginChange();
    var cur = g === "sel" ? ss : os;
    if (cur === st && !noToggle && st !== "show") st = "show";
    if (g === "sel") ss = st; else os = st;
    if (ss !== "ghost" && os !== "ghost") ghostPref = false;
    if (g === "oth" && st === "hide" && E.reveal && ss === "show") E.reveal(marks);
    say((g === "sel" ? "Selected (" + marks.length + ")" : "Others") + ": " + WORD[st] + (st === "fade" ? " at " + tp() + " % transparency" : "") + ".");
    changed();
  }
  function preset(k){
    var p = PRESETS[k]; if (!p) return;
    if (!marks.length){ say("Select at least one structure first."); changed(); return; }
    beginChange();
    if (ss === p[0] && os === p[1]){ ss = os = "show"; ghostPref = false; say("Back to showing everything normally."); }
    else {
      ss = p[0]; os = p[1]; ghostPref = false;
      if (k === "isolate" && E.reveal) E.reveal(marks);
      say({isolate:"Isolated: only the " + marks.length + " selected are shown.", fadeoth:"Others at " + tp() + " % transparency.", fadesel:"Selected at transparency " + tp() + " %.",
        hidesel:"Selected hidden.", hlsel:"Selected highlighted."}[k]);
    }
    changed();
  }
  function setFade(v, quiet){
    v = Math.max(0, Math.min(1, +v)); if (!(v === v)) return;
    fade = v; if (q4On()) data.q474t = tp();                                   /* Q474: the level set while the highlight is on is that action's level */
    if (!quiet) say("שקיפות האחרים " + tp() + " % (opacity " + Math.round(v * 100) + " %)" + (v <= 0.005 ? " -- faded structures are not drawn." : "."));
    changed();
  }
  /* Q430: how far bone (and, at Q300's ratio, cartilage) may fade. 0 = no floor: everything fades to the fade level. */
  function setFloor(v, quiet){
    v = clamp01(v); if (v === null) return;
    boneFloor = Math.round(v * 1000) / 1000;
    if (!quiet) say(boneFloor > 0 ? "מינימום נראות לעצם: " + Math.round(boneFloor * 100) + " % opacity (cartilage " + Math.round(floorOf("cartilage") * 100) + " %) -- bone is drawn above the chosen transparency." : "Minimum visibility for bone: off -- bone and cartilage fade exactly like everything else.");
    changed();
  }
  function setHl(c){ if (/^#[0-9a-f]{6}$/i.test(c)){ hl = c.toLowerCase(); changed(); } }
  /* Q460: keep whole. setKeep(key, on) one system; keepPreset(name) the one-tap sets (a second tap on the same set clears it). One undo step each. */
  function keepSay(){ var L = keepList(); say(L.length ? "Kept whole (out of the fade): " + L.map(function(k){ return KEEP_HE[k] || k; }).join(", ") + "." : "No system is kept whole: the others all follow the fade."); }
  function setKeep(k, v){
    if (KEEP_ALL.indexOf(k) < 0) return false;
    var on0 = keep[k] === 1; if (v === undefined) v = !on0; v = !!v;
    if (v === on0) return false;
    return step(function(){ beginChange(); var L = keepList().filter(function(x){ return x !== k; }); if (v) L.push(k); keepSet(L); keepSay(); changed(); return true; });
  }
  function keepPreset(name){
    var P = null; KEEP_PRE.forEach(function(p){ if (p[0] === name) P = p; });
    var want = name === "none" ? [] : P ? P[2].slice() : null; if (!want) return false;
    var cur = keepList();
    if (want.length && cur.length === want.length && want.every(function(k){ return keep[k] === 1; })) want = [];
    return step(function(){ beginChange(); keepSet(want); keepSay(); changed(); return true; });
  }
  /* the row of chips (one per system the page carries) and the one-tap presets; mounted in the selection box and inside the modes' fade boxes */
  var kboxes = [];
  function keepBox(opt){
    opt = opt || {};
    var d = document.createElement(opt.fold ? "details" : "div");
    d.className = "sskp" + (opt.cls ? " " + opt.cls : ""); d.setAttribute("dir", "rtl"); d.setAttribute("role", "group");
    d.setAttribute("aria-label", "Keep whole systems out of the fade");
    var head = '<span class="sskp-l">השאר שלם (לא מועם)</span> <span class="sskp-v" data-kp="v"></span>';
    d.innerHTML = (opt.fold ? "<summary>" + head + "</summary>" : '<div class="sskp-h">' + head + "</div>") +
      '<div class="sskp-row sskp-pre" data-kp="pre">' + KEEP_PRE.map(function(p){ return '<button type="button" class="sskp-p" data-kpre="' + p[0] + '" aria-pressed="false" title="Keep whole: ' + esc(p[2].join(" + ")) + ' (tap again to clear)">' + esc(p[1]) + "</button>"; }).join("") +
      '<button type="button" class="sskp-p" data-kpre="none" title="No system kept whole">ללא</button></div>' +
      '<div class="sskp-row" data-kp="chips"></div>' +
      '<p class="sskp-n nmsk-tip">מערכת שמופעלת כאן נשארת באטימות מלאה כשהשאר מועם או מוסתר (המבנים שבחרת נשארים מודגשים בצבע שלהם). המערכות הן מערכות העמוד עצמו (כפתורי המערכות), ' +
      'העורקים והוורידים מופרדים לפי טבלת הקוטר של העמוד; כלי דם שהטבלה אינה מסווגת נכלל רק ב"כל כלי הדם". (Our convention: a kept system is exempt from the others’ fade / hide / ghost / x-ray.)</p>';
    d.addEventListener("click", function(ev){
      var b = ev.target && ev.target.closest ? ev.target.closest("button") : null; if (!b || !d.contains(b)) return;
      var k = b.getAttribute("data-keep"), pr = b.getAttribute("data-kpre"); if (k == null && pr == null) return;
      ev.stopPropagation(); ev.preventDefault();
      if (k != null) setKeep(k); else keepPreset(pr);
    });
    d._kp = {sig:""};
    kboxes.push(d); syncKeep(d);
    return d;
  }
  function syncKeep(d){
    var chips = d.querySelector('[data-kp="chips"]'), off = keepOffer(), sig = off.map(function(o){ return o.key + o.n; }).join(",");
    if (chips && sig !== d._kp.sig){
      d._kp.sig = sig;
      chips.innerHTML = off.map(function(o){ return '<button type="button" class="sskp-c" data-keep="' + o.key + '" aria-pressed="false" title="' + esc(o.label + ": " + o.n + " structures on this page") + '">' + esc(o.he) + ' <span class="sskp-cn">' + o.n + "</span></button>"; }).join("");
    }
    d.hidden = !off.length;
    var bs = d.querySelectorAll("[data-keep]");
    for (var i = 0; i < bs.length; i++) bs[i].setAttribute("aria-pressed", String(keep[bs[i].getAttribute("data-keep")] === 1));
    var ps = d.querySelectorAll("[data-kpre]"), cur = keepList();
    for (var j = 0; j < ps.length; j++){
      var nm = ps[j].getAttribute("data-kpre"), P = null; KEEP_PRE.forEach(function(p){ if (p[0] === nm) P = p; });
      ps[j].setAttribute("aria-pressed", String(nm === "none" ? !cur.length : !!P && P[2].length === cur.length && P[2].every(function(k){ return keep[k] === 1; })));
    }
    var v = d.querySelector('[data-kp="v"]'); if (v) v.textContent = cur.length ? cur.map(function(k){ return KEEP_HE[k] || k; }).join(" + ") : "";
  }
  function syncKeeps(){ kboxes.forEach(function(d){ try { syncKeep(d); } catch (e){} }); fcboxes.forEach(function(d){ try { syncFoc(d); } catch (e){} }); }
  /* Q464: emphasise systems -- setFocus(key, on) one system, focusPreset(name) the one-tap sets (a second tap on the same set clears it); one undo step each */
  function focSay(){ var L = focList(); say(L.length ? "מודגש: רק המסומנים מתוך " + L.map(function(k){ return KEEP_HE[k] || k; }).join(", ") + "; כל השאר בשקיפות " + tp() + " %." : "No system emphasised."); }
  function setFocus(k, v){
    if (KEEP_ALL.indexOf(k) < 0) return false;
    var on0 = foc[k] === 1; if (v === undefined) v = !on0; v = !!v;
    if (v === on0) return false;
    return step(function(){ beginChange(); var L = focList().filter(function(x){ return x !== k; }); if (v) L.push(k); focSet(L); focSay(); changed(); return true; });
  }
  function focusPreset(name){
    var P = null; FOC_PRE.forEach(function(p){ if (p[0] === name) P = p; });
    var want = name === "none" ? [] : P ? P[2].slice() : null; if (!want) return false;
    var cur = focList();
    if (want.length && cur.length === want.length && want.every(function(k){ return foc[k] === 1; })) want = [];
    return step(function(){ beginChange(); focSet(want); focSay(); changed(); return true; });
  }
  var fcboxes = [];
  function focBox(opt){
    opt = opt || {};
    var d = document.createElement("details");          /* folded: one line under the strip until it is opened (Q409's "far fewer buttons") */
    d.className = "sskp ssfc" + (opt.cls ? " " + opt.cls : ""); d.setAttribute("dir", "rtl"); d.setAttribute("role", "group");
    d.setAttribute("aria-label", "Emphasise the marked structures of a system");
    d.innerHTML = '<summary><span class="sskp-l">הדגש מערכת</span> <span class="sskp-v" data-fc="v"></span></summary>' +
      '<div class="sskp-row sskp-pre" data-fc="pre">' + FOC_PRE.map(function(p){ return '<button type="button" class="sskp-p" data-fpre="' + p[0] + '" aria-pressed="false" title="Emphasise only the marked ' + esc(p[2].join(" + ")) + '; everything else at the chosen transparency (tap again to clear)">' + esc(p[1]) + "</button>"; }).join("") +
      '<button type="button" class="sskp-p" data-fpre="none" title="No system emphasised">ללא</button></div>' +
      '<div class="sskp-row" data-fc="chips"></div>' +
      '<p class="sskp-n nmsk-tip">הדגש מערכת: רק מה שסימנת מתוך המערכת הזו מוצג במלואו; כל השאר -- שאר המערכות וגם החלקים הלא-מסומנים שלה -- בדיוק בשקיפות שנבחרה. ' +
      '"השאר שלם" שונה: הוא מוציא מערכת שלמה מהעמעום. (Our convention: emphasis = marked AND in the system; the rest at the others’ state, at least faded.)</p>';
    d.addEventListener("click", function(ev){
      var b = ev.target && ev.target.closest ? ev.target.closest("button") : null; if (!b || !d.contains(b)) return;
      var k = b.getAttribute("data-foc"), pr = b.getAttribute("data-fpre"); if (k == null && pr == null) return;
      ev.stopPropagation(); ev.preventDefault();
      if (!marks.length){ say("Select at least one structure first."); return; }
      if (k != null) setFocus(k); else focusPreset(pr);
    });
    d._fc = {sig:""};
    fcboxes.push(d); syncFoc(d);
    return d;
  }
  function syncFoc(d){
    var chips = d.querySelector('[data-fc="chips"]'), off = keepOffer(), sig = off.map(function(o){ return o.key + o.n; }).join(",");
    if (chips && sig !== d._fc.sig){
      d._fc.sig = sig;
      chips.innerHTML = off.map(function(o){ return '<button type="button" class="sskp-c" data-foc="' + o.key + '" aria-pressed="false" title="' + esc("Emphasise the marked " + o.label.toLowerCase() + " only (" + o.n + " on this page)") + '">' + esc(o.he) + "</button>"; }).join("");
    }
    d.hidden = !off.length;
    var bs = d.querySelectorAll("[data-foc]");
    for (var i = 0; i < bs.length; i++){ bs[i].setAttribute("aria-pressed", String(foc[bs[i].getAttribute("data-foc")] === 1)); bs[i].disabled = !marks.length; }
    var ps = d.querySelectorAll("[data-fpre]"), cur = focList();
    for (var j = 0; j < ps.length; j++){
      var nm = ps[j].getAttribute("data-fpre"), P = null; FOC_PRE.forEach(function(p){ if (p[0] === nm) P = p; });
      ps[j].setAttribute("aria-pressed", String(nm === "none" ? !cur.length : !!P && P[2].length === cur.length && P[2].every(function(k){ return foc[k] === 1; })));
      ps[j].disabled = !marks.length;
    }
    var v = d.querySelector('[data-fc="v"]'); if (v) v.textContent = cur.length ? cur.map(function(k){ return KEEP_HE[k] || k; }).join(" + ") : "";
  }
  /* Q441: the selection colour from the picker: one undo step, remembered among the recent colours, and a colour chosen brings the colour
     back to a selection shown in its original colours */
  function recentList(){ return (Array.isArray(data.recent) ? data.recent : []).filter(function(c){ return HL_RE.test(c); }).slice(0, RECENT_MAX); }
  function setSelColour(c){
    c = String(c || "").toLowerCase(); if (!HL_RE.test(c)) return false;
    return step(function(){
      beginChange();
      hl = c; if (orig){ orig = false; if (os === "fade" && lastAuto) os = "show"; lastAuto = false; }
      data.recent = [c].concat(recentList().filter(function(x){ return x !== c; })).slice(0, RECENT_MAX);
      say("Selection colour " + c + ".");
      changed(); return true;
    });
  }
  function setTint(v){ tintOn = !!v; changed(); }
  /* Q319: the colour of the selected. scope "all" = every structure marked NOW (the rest keep theirs); scope "next" = the colour that
     structures marked AFTER this point receive, those already marked are left alone. hex = null puts back the structure's own colour. */
  function pickHex(){ var s = cmp && E.selected ? E.selected() : null, k = s ? cmpSide(s) : -1; if (k >= 0) return parseInt(CMP_COL[k].slice(1), 16);     /* Q495: the picked one keeps its side's colour */
    return ucolNext ? parseInt(ucolNext.slice(1), 16) : hlHex(); }      // Q390: the tint a single click gives the picked structure (the "From now on" colour, else -- Q441 -- the selection colour)
  function userHex(id){ var c = colOf(id); return c ? parseInt(c.slice(1), 16) : null; }
  function setModeColours(map){
    var m = null;
    if (map){ m = {}; Object.keys(map).forEach(function(k){ var h = String(map[k] || "").toLowerCase(); if (has(k) && UCOL_RE.test(h)) m[k] = h; }); }
    mcol = m; changed();
    return m ? Object.keys(m).length : 0;
  }
  function setUserColour(hex, scope, ids){
    if (hex != null){ hex = String(hex).toLowerCase(); if (!UCOL_RE.test(hex)) return false; }
    if (scope === "ids"){            /* Q368: the name card's swatch colours the structure(s) it shows, marked or not */
      var L = (ids || []).filter(has); if (!L.length) return false;
      L.forEach(function(id){ if (hex) ucol[id] = hex; else delete ucol[id]; });
      say((L.length === 1 ? name(L[0]) : L.length + " structures") + (hex ? " coloured " + hex + "." : " back to " + (L.length === 1 ? "its" : "their") + " own colour."));
    } else if (scope === "next"){
      ucolNext = hex;
      say(hex ? "Structures you select from now on will be coloured " + hex + "." : "Structures you select from now on keep their own colour.");
    } else {
      if (!marks.length){ say("Select at least one structure first."); changed(); return false; }
      marks.forEach(function(id){ if (hex) ucol[id] = hex; else delete ucol[id]; });
      say(marks.length + (marks.length === 1 ? " selected structure" : " selected structures") + (hex ? " coloured " + hex + "." : " back to their own colour."));
    }
    changed();
    return true;
  }
  function colourState(){       // ids = the per-structure colours DRAWN now (a mode's while it colours, else the user's); user = the user's own
    return {next:ucolNext, own:Object.keys(ucol).length, ids:JSON.parse(JSON.stringify(mcol || ucol)), user:JSON.parse(JSON.stringify(ucol)), mode:mcol ? Object.keys(mcol).length : 0};
  }
  var PALETTE = [["Red", "#d64545"], ["Orange", "#e8892b"], ["Yellow", "#e8c32b"], ["Green", "#4ca65a"], ["Teal", "#2ba3a3"],
                 ["Blue", "#3f7fd6"], ["Purple", "#8e5bc9"], ["Pink", "#e36fa6"], ["Grey", "#9aa3ab"], ["White", "#f2f2f2"]];
  /* the control: built here, mounted by the Search group of the top row. Two modes, a small palette, a free colour, and a reset. */
  function colourBox(){
    var mode = "all", box = document.createElement("div");
    box.className = "ss-col"; box.id = "ss-col";
    function b(txt, cls, title){ var e = document.createElement("button"); e.type = "button"; e.className = cls + " q301-b"; e.textContent = txt; if (title) e.title = title; return e; }
    var h = document.createElement("p"); h.className = "ss-col-h"; h.textContent = "צבע קבוע לכל מבנה (Own colour per structure)"; h.setAttribute("dir", "auto"); box.appendChild(h);
    var mrow = document.createElement("div"); mrow.className = "ss-col-mode"; mrow.setAttribute("role", "group"); mrow.setAttribute("aria-label", "Which structures get the colour");
    var bAll = b("All selected", "ss-col-m", "Recolour every structure that is selected now"), bNext = b("From now on", "ss-col-m", "Structures selected after this point get the colour; the ones already selected keep theirs");
    bAll.id = "ss-col-all"; bNext.id = "ss-col-next"; bAll.setAttribute("data-m", "all"); bNext.setAttribute("data-m", "next");
    mrow.appendChild(bAll); mrow.appendChild(bNext); box.appendChild(mrow);
    var sw = document.createElement("div"); sw.className = "ss-col-sw";
    PALETTE.forEach(function(p){
      var e = b("", "ss-col-s", p[0]); e.setAttribute("data-hex", p[1]); e.setAttribute("aria-label", p[0]); e.style.background = p[1];
      sw.appendChild(e);
    });
    var cu = document.createElement("input"); cu.type = "color"; cu.id = "ss-col-custom"; cu.value = "#d64545"; cu.className = "ss-col-c"; cu.setAttribute("aria-label", "Any other colour");
    sw.appendChild(cu);
    var own = b("Own colour", "ss-col-own", "Put the structure's own colour back"); own.id = "ss-col-own"; sw.appendChild(own);
    box.appendChild(sw);
    var note = document.createElement("p"); note.className = "ss-col-note"; note.setAttribute("aria-live", "polite"); box.appendChild(note);
    /* Q409: with the selection box's scope on "All others", "All selected" colours the others (the marks themselves are untouched) */
    function oth(){ return mode === "all" && scope === "oth"; }
    function apply(hex){ step(function(){ if (oth()){ var L = othersIds(); if (L.length) setUserColour(hex, "ids", L); else say("Nothing else is shown."); } else setUserColour(hex, mode); }); }
    function paint(){
      bAll.setAttribute("aria-pressed", String(mode === "all")); bNext.setAttribute("aria-pressed", String(mode === "next"));
      bAll.textContent = scope === "oth" ? "All others" : "All selected";
      var n = marks.length;
      note.textContent = (mode === "all" ? (oth() ? "Applies to the " + othersIds().length + " others shown now." : n ? "Applies to the " + n + " selected now." : "Nothing is selected yet: select a structure first.")
                                         : "Applies to what you select next; the ones already selected keep theirs.") +
        (ucolNext ? " From now on: " + ucolNext + "." : "");
    }
    mrow.addEventListener("click", function(ev){ var t = ev.target.closest ? ev.target.closest("[data-m]") : null; if (t){ mode = t.getAttribute("data-m"); paint(); } });
    sw.addEventListener("click", function(ev){
      var t = ev.target.closest ? ev.target.closest("button") : null; if (!t) return;
      if (t === own) apply(null); else if (t.getAttribute("data-hex")) apply(t.getAttribute("data-hex"));
      paint();
    });
    cu.addEventListener("change", function(){ apply(cu.value); paint(); });
    setInterval(paint, 600);
    paint();
    return box;
  }
  /* Invert: the marked set becomes everything else that is eligible (layers, hidden flags, source facet, side filter); Invert again swaps back */
  function eligibleIds(){
    var ids = E.eligible ? E.eligible() : order;
    return ids.filter(has);
  }
  function invert(){
    if (inv){                                              // back: the left-out ids are the marked set again
      beginChange();
      var b = baseIds(); marks = []; set = {}; inv = null;
      b.forEach(function(id){ set[id] = 1; marks.push(id); });
      if (!marks.length){ ss = os = "show"; ghostPref = false; }
      say("Inverted back: " + marks.length + " selected."); changed(); return true;
    }
    var left = {}, elig = eligibleIds();
    marks.forEach(function(id){ left[id] = 1; });
    var nm = elig.filter(function(id){ return left[id] !== 1; });
    if (!nm.length){ say(marks.length ? "Everything that is shown is already selected: nothing to invert to." : "Nothing is shown, so there is nothing to select."); return false; }
    beginChange();
    marks = nm; set = {}; nm.forEach(function(id){ set[id] = 1; }); inv = left;
    say("Inverted: the other " + nm.length + " shown structures are selected now; " + Object.keys(left).length + " are left out."); changed(); return true;
  }
  function markVisible(){
    beginChange();
    var ids = eligibleIds(), n = 0;
    ids.forEach(function(id){ if (set[id] !== 1 && mark(id, true)) n++; });
    say(n ? n + " visible structures selected." : "Every visible structure is already selected."); changed();
  }
  function markCategory(key, on){
    beginChange();
    var ids = ((E.idsOfCategory && key) ? E.idsOfCategory(key) : []).filter(has), n = 0;
    ids.forEach(function(id){ if (mark(id, on)) n++; });
    if (on && n && E.reveal && modeOf() === "only") E.reveal(ids);
    say(n ? n + " structures " + (on ? "marked." : "unmarked.") : "Nothing to " + (on ? "mark" : "unmark") + " in that layer."); changed();
  }
  /* Q256: mark an arbitrary explicit list of ids at once (e.g. a plexus component's downstream nerves) -- same mechanism as
     markCategory, just not tied to a predefined layer category. replace = clear the existing marks first (the normal case for a
     fresh group pick); quiet = skip the status line (the caller reports its own, more specific message). Returns how many marked. */
  function markIds(ids, on, replace, quiet){
    beginChange();
    if (replace){ marks = []; set = {}; ss = os = "show"; ghostPref = false; inv = null; orig = false; askQ = false; askedSel = false; lastN = 0; }
    var list = (ids || []).filter(has), n = 0;
    list.forEach(function(id){ if (mark(id, on === undefined ? true : on)) n++; });
    if (n && E.reveal && modeOf() === "only") E.reveal(list);
    if (!quiet) say(n ? n + " structures " + (on === false ? "unmarked." : "marked.") : "None of those structures are on this page.");
    changed();
    return n;
  }
  /* Q385: once anything is marked, "Clear marks" is one press away in the control bar's second row (beside undo); it is
     the same action as the Clear button of the Search sheet and leaves the bar again when nothing is marked. */
  var barBtn = null, barWait = 0, barX = null, barT = null;
  function barClear(n){
    if (!barBtn){
      var host = document.getElementById("q301-hist");
      if (!host){ if (n && !barWait) barWait = setTimeout(function(){ barWait = 0; barClear(marks.length); }, 900); return; }
      /* Q452, owner: a chip's x cancels it, a press on the chip itself SHOWS what it stands for -- so the x clears the marks (as the whole
         button did) and the count below it opens the list of the marked structures (the same list helper as the "hidden" chips) */
      barBtn = document.createElement("span"); barBtn.id = "sel-clear-bar"; barBtn.className = "qg-h ss-clearbar"; barBtn.setAttribute("role", "group");
      var cbX = document.createElement("button"), cbT = document.createElement("button");
      cbX.type = "button"; cbX.className = "ss-cb-x"; cbX.title = "Deselect every selected structure (Undo brings the selection back)"; cbX.textContent = "\u00d7";
      cbT.type = "button"; cbT.className = "ss-cb-t"; cbT.title = "Show the selected structures";
      if (cbT.setAttribute){ cbT.setAttribute("aria-haspopup", "dialog"); cbT.setAttribute("aria-expanded", "false"); }
      cbX.addEventListener("click", function(e){ e.stopPropagation(); if (window.NMSKShowAll && NMSKShowAll.popClose) NMSKShowAll.popClose(); clearMarks(); });
      cbT.addEventListener("click", function(e){ e.stopPropagation(); showMarks(function(){ return barT; }); });
      barBtn.appendChild(cbX); barBtn.appendChild(cbT); barX = cbX; barT = cbT;
    }
    /* a phone's bar (<= 560 px) is one row that scrolls sideways: there the button goes first and stays at the left edge */
    var bar = document.getElementById("q301-bar"), hist = document.getElementById("q301-hist"), first = !!bar && window.innerWidth <= 560;
    if (first && barBtn.parentNode !== bar){ barBtn.classList.add("ss-cb-first"); bar.insertBefore(barBtn, bar.firstChild); }
    else if (!first && hist && barBtn.parentNode !== hist){ barBtn.classList.remove("ss-cb-first"); hist.appendChild(barBtn); }
    barBtn.hidden = !n;
    if (barT) barT.textContent = n + " selected";
    if (barX) barX.setAttribute("aria-label", "Clear all " + n + " selection");
    barBtn.setAttribute("aria-label", n + " selected: the x clears them, the count shows them");
  }
  /* Q452: the list of what is marked (or, inverted, of what is left out), through Q300's one list helper; each row turns the view to it
     or unmarks it alone; the selection box and Clear all at the foot */
  function showMarks(anchor){
    var SA = window.NMSKShowAll;
    if (!SA || !SA.pop){ openPanel(); return false; }
    return SA.pop({key:"sel:marks", title:function(){ return marks.length + " selected"; },
      note:function(){ return inv ? "Inverted: everything else that is shown is selected; the list is what is left out." : "The selected structures. Press a name to turn the view to it."; },
      items:function(){ return (inv ? baseIds() : marks).map(function(id){ return {id:id, name:name(id)}; }); },
      frame:E.frame ? function(id){ E.frame([id]); } : null,
      restore:function(id){ mark(id, !!inv); say(name(id) + (inv ? " selected too." : " deselected.")); changed(); },
      restoreLabel:inv ? "בחר / Select" : "בטל בחירה / Deselect", restoreTitle:inv ? "Select this one too" : "Deselect it",
      open:{label:"פתח את תיבת הבחירה / Open the selection box", run:function(){ openPanel(); }},
      clear:{label:"נקה הכל / Clear all (x)", run:function(){ clearMarks(); }}}, anchor);
  }
  function clearMarks(){ beginChange(); marks = []; set = {}; ss = os = "show"; ghostPref = false; inv = null; say("Selection cleared."); changed(); }
  function resetAll(){
    beginChange();
    marks = []; set = {}; ss = os = "show"; ghostPref = false; markMode = false; inv = null; ucol = {}; ucolNext = null;
    if (E.select) E.select(null);
    if (E.clearHover) E.clearHover();
    if (E.resetEngine) E.resetEngine();
    say("Selection reset: everything is shown again (layers, X-ray and the cut plane are unchanged).");
    changed();
  }
  /* Q506: a stored comparison -> the two sides, only when both still have a structure of this model */
  function cmpOf(c){
    if (!c || !Array.isArray(c.a) || !Array.isArray(c.b)) return null;
    var a = c.a.filter(has), b = c.b.filter(has);
    return a.length && b.length ? {a:a, b:b} : null;
  }
  function stOK(s, isOth){ return typeof s === "string" && STATES[s] === 1 && !(isOth && s === "hl"); }
  function applyPack(p){
    p = p || {};
    var src = p.ids || [], ids = src.filter(has), dropped = src.length - ids.length;
    marks = []; set = {}; inv = null;
    if (p.inv){
      var left = {}; ids.forEach(function(id){ left[id] = 1; });
      eligibleIds().forEach(function(id){ if (left[id] !== 1){ set[id] = 1; marks.push(id); } });
      if (marks.length) inv = left;
    } else ids.forEach(function(id){ if (set[id] !== 1){ set[id] = 1; marks.push(id); } });
    cmp = cmpOf(p.cmp);                                                          // Q506
    if (stOK(p.ss, false) || stOK(p.os, true)){ ss = stOK(p.ss, false) ? p.ss : "show"; os = stOK(p.os, true) ? p.os : "show"; ghostPref = false; }
    else {                                                  // a Q227 pack: mode + ghost
      var gh = !!p.ghost;
      ss = p.mode === "hide" ? (gh ? "ghost" : "hide") : "show";
      os = p.mode === "only" ? (gh ? "ghost" : "hide") : "show";
      ghostPref = false;
    }
    if (typeof p.fade === "number" && p.fade >= 0 && p.fade <= 1) fade = p.fade;
    if (p.q464 && typeof p.flo === "number" && p.flo >= 0 && p.flo <= 1) boneFloor = p.flo;     // Q464: only a floor saved by this page is the user's
    if (typeof p.hl === "string" && /^#[0-9a-f]{6}$/i.test(p.hl)) hl = p.hl.toLowerCase();
    if (Array.isArray(p.keep)) keepSet(p.keep);                                 // Q460
    focSet(Array.isArray(p.foc) ? p.foc : []);                                  // Q464
    orig = !!p.orig && marks.length > 0; askQ = false; askedSel = true; lastN = marks.length;     /* Q441: a loaded selection is not asked about */
    fixStates();
    if (modeOf() === "only" && E.reveal) E.reveal(marks);
    if (typeof p.vr === "string" && window.NMSKVariants && NMSKVariants.decode) NMSKVariants.decode(p.vr, true);      // Q508: older packs (no vr) leave the variants as they are
    return dropped;
  }
  /* ---- saved sets ---- */
  function listSets(){
    if (!setsEl) return;
    var h = "", ks = Object.keys(data.sets).sort();
    ks.forEach(function(k){ h += '<option value="' + esc(k) + '">' + esc(k) + " (" + data.sets[k].ids.length + (data.sets[k].inv ? ", inverse" : "") + ")</option>"; });
    if (!ks.length) h = '<option value="">(none saved yet)</option>';
    setsEl.innerHTML = h;
    storeNote();
  }
  function save(nm){
    nm = String(nm == null ? (nameEl && nameEl.value) : nm).trim().slice(0, 40);
    if (!marks.length){ say("Nothing is selected, so there is nothing to save."); return false; }
    if (!nm) nm = "Selection " + (Object.keys(data.sets).length + 1);
    var existed = Object.prototype.hasOwnProperty.call(data.sets, nm);
    data.sets[nm] = pack();
    persistLast(); listSets();
    if (setsEl) setsEl.value = nm;
    say((existed ? "Updated '" : "Saved '") + nm + "' (" + (inv ? "inverse of " + baseIds().length + " left out; " : "") + marks.length + " structures)" + (storageOK ? "." : ", for this session only: storage is blocked here, use Export to keep it."));
    return true;
  }
  function load(nm){
    nm = nm == null ? (setsEl && setsEl.value) : nm;
    if (!nm || !Object.prototype.hasOwnProperty.call(data.sets, nm)){ say("Choose a saved selection first."); return false; }
    beginChange();
    var dropped = applyPack(data.sets[nm]);
    say("Loaded '" + nm + "': " + marks.length + " selected" + (dropped ? " (" + dropped + " not in this model were skipped)" : "") + ".");
    changed();
    return true;
  }
  function del(nm){
    nm = nm == null ? (setsEl && setsEl.value) : nm;
    if (!nm || !Object.prototype.hasOwnProperty.call(data.sets, nm)){ say("Choose a saved selection first."); return false; }
    delete data.sets[nm]; persistLast(); listSets(); say("Deleted '" + nm + "'.");
    return true;
  }
  /* ---- export / import / link ---- */
  function exportText(){
    var o = {nmsk_selection:1, model:MODEL, sets:data.sets, current:pack()};
    var t = JSON.stringify(o, null, 1);
    if (ioEl) ioEl.value = t;
    return t;
  }
  function hashOf(p){      // #nmsksel=model~mode~ghost~ids[~selState.othState.fade%.inverse.highlight[.boneFloor%]] (the 5th field is new in Q232; the bone floor, Q430, only when it is not the default)
    var q = [p.ss || "show", p.os || "show", Math.round((p.fade == null ? 0.15 : p.fade) * 100), p.inv ? 1 : 0, String(p.hl || HL0).replace("#", "")];
    if ((typeof p.flo === "number" && Math.round(p.flo * 100) !== Math.round(FLOOR0 * 100)) || p.orig) q.push(Math.round((typeof p.flo === "number" ? p.flo : FLOOR0) * 100));
    if (p.orig) q.push("o");                                                    // Q441: shown in the original colours
    var f = [encodeURIComponent(MODEL), p.mode, p.ghost ? 1 : 0, p.ids.map(encodeURIComponent).join(","), q.join(".")];
    if (p.cmp) f.push("c:" + p.cmp.b.map(encodeURIComponent).join(","));         // Q506: the orange side; the blue side is the rest of the ids
    if (typeof p.vr === "string" && p.vr !== "=") f.push("v:" + encodeURIComponent(p.vr));      // Q508: variants switched away from the load default
    return "#nmsksel=" + f.join("~");
  }
  function parseHash(h){
    var m = /nmsksel=([^&]*)/.exec(h || ""); if (!m) return null;
    var f = m[1].split("~"); if (f.length < 4) return null;
    var ids = f[3] ? f[3].split(",").map(function(s){ try { return decodeURIComponent(s); } catch (err){ return s; } }) : [];
    var model; try { model = decodeURIComponent(f[0]); } catch (err){ model = f[0]; }
    var cb = f[5] && f[5].indexOf("c:") === 0 ? f[5].slice(2).split(",").map(function(s){ try { return decodeURIComponent(s); } catch (err){ return s; } }) : null;      // Q506
    var pk = {ids:ids, mode:f[1], ghost:f[2] === "1"};
    if (f[4]){
      var q = f[4].split(".");
      if (q.length >= 4){ pk.ss = q[0]; pk.os = q[1]; pk.fade = Math.max(0, Math.min(100, parseFloat(q[2]))) / 100; pk.inv = q[3] === "1"; if (q[4]) pk.hl = "#" + q[4]; if (q[5] && isFinite(parseFloat(q[5]))) pk.flo = Math.max(0, Math.min(100, parseFloat(q[5]))) / 100; if (q[6] === "o") pk.orig = true; }
    }
    if (cb) pk.cmp = {a:ids.filter(function(i){ return cb.indexOf(i) < 0; }), b:cb};
    pk.vr = "=";                                                                 // Q508: a link carries the variants' state (none = the load default)
    f.slice(5).forEach(function(x){ if (x.indexOf("v:") === 0){ try { pk.vr = decodeURIComponent(x.slice(2)); } catch (err){ pk.vr = x.slice(2); } } });
    return {model:model, pack:pk};
  }
  function importText(t){
    t = String(t == null ? (ioEl && ioEl.value) : t).trim();
    if (!t){ say("Paste exported text (or a link) into the box first."); return false; }
    var added = 0, dropped = 0, o = null;
    if (t.indexOf("nmsksel=") >= 0){
      var ph = parseHash(t);
      if (!ph){ say("That link is not a selection link."); return false; }
      if (ph.model !== MODEL) say("This link is for another model (" + ph.model + "); only the ids that exist here are used.");
      dropped = applyPack(ph.pack); changed();
      say("Imported " + marks.length + " selected from the link" + (dropped ? " (" + dropped + " unknown here)" : "") + ".");
      return true;
    }
    try { o = JSON.parse(t); } catch (err){ say("That text is not valid JSON."); return false; }
    if (Array.isArray(o)) o = {sets:{"Imported":{ids:o, mode:"all", ghost:false}}};
    if (!o || typeof o !== "object" || (!o.sets && !o.current)){ say("That text is not an exported selection."); return false; }
    Object.keys(o.sets || {}).forEach(function(k){
      var s = o.sets[k]; if (!s || !Array.isArray(s.ids)) return;
      var ids = s.ids.filter(function(x){ return typeof x === "string" && has(x); }), nm = String(k).slice(0, 40);
      dropped += s.ids.length - ids.length;
      if (!ids.length) return;
      var one = {ids:ids, mode:s.mode === "only" || s.mode === "hide" ? s.mode : "all", ghost:!!s.ghost};
      if (stOK(s.ss, false)) one.ss = s.ss; if (stOK(s.os, true)) one.os = s.os;
      if (typeof s.fade === "number" && s.fade >= 0 && s.fade <= 1) one.fade = s.fade;
      if (s.q464 && typeof s.flo === "number" && s.flo >= 0 && s.flo <= 1){ one.flo = s.flo; one.q464 = 1; }
      if (typeof s.hl === "string" && /^#[0-9a-f]{6}$/i.test(s.hl)) one.hl = s.hl.toLowerCase();
      if (s.inv) one.inv = true;
      if (Array.isArray(s.keep)) one.keep = s.keep.filter(function(k){ return KEEP_ALL.indexOf(k) >= 0; });     // Q460
      if (Array.isArray(s.foc)) one.foc = s.foc.filter(function(k){ return KEEP_ALL.indexOf(k) >= 0; });        // Q464
      var c = cmpOf(s.cmp); if (c) one.cmp = c;                                   // Q506
      data.sets[nm] = one; added++;
    });
    persistLast(); listSets();
    say("Imported " + added + " saved selection" + (added === 1 ? "" : "s") + (dropped ? "; " + dropped + " ids are not in this model and were skipped" : "") +
        (o.model && o.model !== MODEL ? " (exported from " + o.model + ")" : "") + ".");
    return added > 0;
  }
  function copyLink(){
    if (!marks.length){ say("Nothing is selected."); return ""; }
    var base = ""; try { base = String(location.href).split("#")[0]; } catch (err){}
    var url = base + hashOf(pack());
    if (ioEl){ ioEl.value = url; }
    var done = function(){ say("Link copied (" + marks.length + " selected)."); }, fail = function(){ say("Copy the link from the box below."); var d = $("sel-share"); if (d) d.open = true; };
    try { if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(url).then(done, fail); else fail(); } catch (err){ fail(); }
    return url;
  }
  /* ---- clicks in 3D ---- */
  function consumeClick(e){
    if (suppress){ suppress = false; return true; }
    var multi = markMode || (e && (e.shiftKey || e.ctrlKey || e.metaKey));
    if (!multi) return false;
    var id = E.pickId ? E.pickId(e) : null;
    if (id) toggle(id, false);
    else say("Nothing under the pointer.");
    return true;
  }
  var lp = null;
  function lpCancel(){ if (lp){ clearTimeout(lp.t); lp = null; } }
  function lpDown(e){
    suppress = false;
    if (e.pointerType === "mouse"){ lpCancel(); return; }
    if (lp){ lpCancel(); return; }                          // a second finger: pinch / pan, not a long press
    var x = e.clientX, y = e.clientY;
    lp = {x:x, y:y, t:setTimeout(function(){
      lp = null;
      var id = E.pickId ? E.pickId({clientX:x, clientY:y}) : null;
      if (id){ suppress = true; toggle(id, false); try { if (navigator.vibrate) navigator.vibrate(18); } catch (err){} }
    }, LP_MS)};
  }
  function lpMove(e){ if (lp && Math.hypot(e.clientX - lp.x, e.clientY - lp.y) > 9) lpCancel(); }
  /* ---- wiring ---- */
  function bind(id, f){ var e = $(id); if (e) e.addEventListener("click", f); }
  bind("sel-markcur", function(){ var s = E.selected && E.selected(); if (s && has(s)){ if (set[s] !== 1) toggle(s, true); else say(name(s) + " is already selected."); } else say("Select a structure first (click it or pick it from the list)."); });
  bind("sel-markall", function(){
    var ids = (E.listIds ? E.listIds() : []).filter(has), n = 0;
    ids.forEach(function(id){ if (set[id] !== 1){ mark(id, true); n++; } });
    if (n && E.reveal) E.reveal(ids);
    say(n ? n + " structures from the list selected." : "No new structures in the list."); changed();
  });
  bind("sel-clear", clearMarks);
  bind("sel-only", function(){ setMode("only"); });
  bind("sel-hide", function(){ setMode("hide"); });
  bind("sel-ghost", function(){ setGhost(); });
  bind("sel-invert", invert);
  bind("sel-markvis", markVisible);
  bind("sel-markcat", function(){ markCategory(catEl && catEl.value, true); });
  bind("sel-unmarkcat", function(){ markCategory(catEl && catEl.value, false); });
  Array.prototype.forEach.call(document.querySelectorAll(".ss-st[data-g]"), function(b){ b.addEventListener("click", function(){ setGroup(b.getAttribute("data-g"), b.getAttribute("data-s")); }); });
  Object.keys(PRESETS).forEach(function(k){ bind("sel-p-" + k, function(){ preset(k); }); });
  if (fadeEl) fadeEl.addEventListener("input", function(){ setFade(parseFloat(fadeEl.value) / 100, true); });
  if (hlEl) hlEl.addEventListener("input", function(){ setHl(hlEl.value); });
  if (tintEl) tintEl.addEventListener("change", function(){ setTint(tintEl.checked); });
  bind("sel-markmode", function(){ markMode = !markMode; say(markMode ? "Click or tap structures on the model to select / deselect them." : "Select by clicking is off."); ui(); });
  bind("sel-reset", resetAll);
  bind("sel-undo", function(){ var H = histOn(); if (H) H.undo(); else undo(); });
  bind("sel-redo", function(){ var H = histOn(); if (H) H.redo(); });
  bind("ss-q-all", showAll);
  bind("sel-openbox", function(){ openPanel(); });
  Array.prototype.forEach.call(document.querySelectorAll("#ss-fadetaps [data-fa]"), function(b){ b.addEventListener("click", function(){ setFade(+b.getAttribute("data-fa") / 100); }); });
  bind("sel-save", function(){ save(); });
  bind("sel-load", function(){ load(); });
  bind("sel-del", function(){ del(); });
  bind("sel-export", function(){ exportText(); say("Copy this text to keep or move your saved selections."); var d = $("sel-share"); if (d) d.open = true; });
  bind("sel-import", function(){ importText(); });
  bind("sel-link", copyLink);
  if (remEl) remEl.addEventListener("change", function(){ persistLast(); say(remEl.checked ? "The last selection is remembered." : "The last selection is no longer remembered."); });
  if (chipsEl) chipsEl.addEventListener("click", function(e){
    /* Q452: a press on a chip's name SHOWS it (the view turns to that structure); on "+N more" / "Inverted" it lists them all */
    var tt = e.target && e.target.closest ? e.target.closest(".ss-chip .t") : null;
    if (tt){
      var cb = tt.parentNode.querySelector("button[data-id], button[data-exc]"), cid = cb ? (cb.getAttribute("data-id") || cb.getAttribute("data-exc")) : null;
      if (cid && E.frame){ E.frame([cid]); say(name(cid) + ": the view turns to it."); }
      else showMarks(tt);
      return;
    }
    var b = e.target && e.target.closest ? e.target.closest("button[data-id]") : null;
    if (b){ var id = b.getAttribute("data-id"); step(function(){ mark(id, false); say(name(id) + " deselected."); changed(); }); return; }     /* Q409: one undo step each */
    var x = e.target && e.target.closest ? e.target.closest("button[data-exc]") : null;
    if (x){ var xi = x.getAttribute("data-exc"); step(function(){ mark(xi, true); say(name(xi) + " selected too."); changed(); }); }
  });
  if (nameEl) nameEl.addEventListener("keydown", function(e){ if (e.key === "Enter"){ e.preventDefault(); save(); } });
  if (E.canvas){
    E.canvas.addEventListener("pointerdown", lpDown, true);
    E.canvas.addEventListener("pointermove", lpMove, true);
    E.canvas.addEventListener("pointerup", lpCancel, true);
    E.canvas.addEventListener("pointercancel", lpCancel, true);
  }
  function tb(id, label, title, f){
    if (!E.toolbar) return null;
    var b = document.createElement("button");
    b.type = "button"; b.id = id; b.className = (E.toolClass || "") + " ss-tb"; b.textContent = label; b.title = title; b.setAttribute("aria-pressed", "false");
    b.addEventListener("click", f); E.toolbar.appendChild(b); return b;
  }
  tbMark = tb("t-mark", "Select", "While on, a click or tap on the model selects / deselects the structure under it (Shift/Ctrl-click or a long press does the same at any time)", function(){ markMode = !markMode; say(markMode ? "Click or tap structures on the model to select / deselect them." : "Select by clicking is off."); ui(); });
  tbOnly = tb("t-only", "Only selected", "Show only the selected structures", function(){ setMode("only"); });
  tbInv = tb("t-invert", "Invert", "Swap: select everything else that is shown and deselect the selected ones (key I); press again to swap back", invert);
  if (tbInv) tbInv.hidden = true;
  var catEl = $("sel-cat");
  function fillCats(){
    if (!catEl || !E.categories) return;
    var h = ""; E.categories().forEach(function(c){ h += '<option value="' + esc(c.key) + '">' + esc(c.label) + (c.count != null ? " (" + c.count + ")" : "") + "</option>"; });
    catEl.innerHTML = h;
  }
  /* keys: I = invert, F = fade the others (Shift+F: fade the selected), H = hide the selected (Shift+H: hide the others = isolate). Only while something is
     marked (the Z page's own i / f / h keys, which act on the one open structure, keep working otherwise) and never while typing */
  function onKey(e){
    if (e.ctrlKey || e.metaKey || e.altKey || e.repeat || !marks.length) return;
    var t = e.target, tag = t && t.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || (t && t.isContentEditable)) return;
    var k = String(e.key || "").toLowerCase(), used = true;
    if (k === "i") setScope(scope === "oth" ? "sel" : "oth");          /* Q409: I flips the scope of the actions, like the box's Invert (the marks stay) */
    else if (k === "f") setGroup(e.shiftKey ? "sel" : "oth", "fade");
    else if (k === "h") setGroup(e.shiftKey ? "oth" : "sel", "hide");
    else used = false;
    if (used){ e.preventDefault(); e.stopImmediatePropagation(); }
  }
  window.addEventListener("keydown", onKey, true);
  /* Ctrl/Cmd+Z: undo, independent of onKey's "only while something is marked" guard above (undoing a Clear/Reset has 0 marks
     right up until it runs), and never while typing in a field */
  function onUndoKey(e){
    if (!(e.ctrlKey || e.metaKey) || e.altKey || e.shiftKey || e.repeat || String(e.key || "").toLowerCase() !== "z") return;
    if (histOn()) return;                                  // Q294: the page-wide history owns Ctrl/Cmd+Z
    var t = e.target, tag = t && t.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || (t && t.isContentEditable)) return;
    e.preventDefault(); e.stopImmediatePropagation(); undo();
  }
  window.addEventListener("keydown", onUndoKey, true);
  /* Q460, owner (2026-12-13, translated): "When I click on a structure, DELETE should make it disappear, and clicking again lets me choose another
     tissue. INSERT brings it back." Delete hides the structure the card shows plus the marked ones (not while inverted: then the marked set is
     the whole rest of the body) through the engine's own one-by-one hide -- the same hide as the card's Hide and key h, so the "hidden: N"
     chip lists them and its x brings them back -- then clears the selection, so the next click picks the frontmost structure still drawn.
     Insert brings back the last Delete (last first; a batch whose structures were all brought back some other way is skipped); Shift+Insert
     brings back everything hidden one by one. Each is ONE undo step. Never while typing (input, text area, select, contenteditable); the Mac's
     Backspace does the same as Delete, but only when nothing has the focus (the page, the figure), so it never steals a menu's "back".
     Needs the engine adaptor's hideIds / unhideIds / isHidden / hiddenIds; an engine without them is left alone. */
  var delStack = [], DEL_MAX = 40;
  function note(m){
    say(m);
    var e = document.getElementById("hist-msg"); if (!e || !m) return;
    e.textContent = m; e.hidden = false; clearTimeout(note.t); note.t = setTimeout(function(){ e.hidden = true; }, 2600);
  }
  function typingEl(t){ var g = t && t.tagName; return g === "INPUT" || g === "TEXTAREA" || g === "SELECT" || !!(t && t.isContentEditable); }
  function delTargets(){
    var ids = !inv ? marks.slice() : [], s = E.selected ? E.selected() : null;
    if (s && has(s) && ids.indexOf(s) < 0) ids.push(s);
    return ids.filter(function(id){ return !(E.isHidden && E.isHidden(id)); });
  }
  function delHide(){
    if (!E.hideIds) return false;
    var ids = delTargets();
    if (!ids.length){ note("Nothing is selected to hide: click a structure first (Delete hides it, Insert brings it back)."); return false; }
    return step(function(){
      var n = E.hideIds(ids);
      delStack.push(ids.slice()); if (delStack.length > DEL_MAX) delStack.shift();
      if (marks.length){ beginChange(); marks = []; set = {}; ss = os = "show"; ghostPref = false; inv = null; orig = false; askQ = false; }
      if (E.select) E.select(null);
      if (E.clearHover) E.clearHover();
      note((ids.length === 1 ? name(ids[0]) + " hidden" : ids.length + " structures hidden") + " (Delete). Click to pick another; Insert brings " + (ids.length === 1 ? "it" : "them") + " back.");
      changed();
      return n >= 0;
    });
  }
  function insBack(all){
    if (!E.unhideIds) return false;
    var ids = [];
    if (all){ ids = E.hiddenIds ? E.hiddenIds() : []; }
    else {
      while (delStack.length){ var b = delStack.pop().filter(function(id){ return !E.isHidden || E.isHidden(id); }); if (b.length){ ids = b; break; } }
    }
    if (!ids.length){
      var h = E.hiddenIds ? E.hiddenIds().length : 0;
      note(all ? "Nothing is hidden one by one." : h ? "Nothing hidden by Delete is left to bring back; Shift+Insert brings back all " + h + " hidden one by one." : "Nothing hidden by Delete is left to bring back.");
      return false;
    }
    if (all) delStack = [];
    return step(function(){
      E.unhideIds(ids);
      note((ids.length === 1 ? name(ids[0]) + " is back" : ids.length + " structures are back") + (all ? " (Shift+Insert: everything hidden one by one)." : " (Insert)."));
      changed(); return true;
    });
  }
  function onDelKey(e){
    var k = e.key;
    if (k !== "Delete" && k !== "Backspace" && k !== "Insert") return;
    if (e.ctrlKey || e.metaKey || e.altKey || e.repeat || !E.hideIds) return;
    var t = e.target;
    if (typingEl(t)) return;
    if (t && t.closest && t.closest("[role=menu], [role=listbox], .q8-menu")) return;
    if (k === "Backspace" && t && t !== document.body && t !== document.documentElement && t !== E.canvas) return;
    try { if (document.querySelector(".modal.open")) return; } catch (err){}
    var used = k === "Insert" ? insBack(!!e.shiftKey) : (k === "Backspace" && e.shiftKey) ? false : delHide();
    if (used !== undefined){ e.preventDefault(); e.stopImmediatePropagation(); }
  }
  window.addEventListener("keydown", onDelKey, true);
  function layout(){ var r = document.documentElement; if (r && r.classList) r.classList.toggle("ss-phone", !!(E.isPhone && E.isPhone())); }
  window.addEventListener("resize", layout);
  /* ---- Q409, owner (2026-12-01): "Too many buttons open every time I click. What should open is the selected structure or the selected
     structures. I want an invert button, and according to it I can perform the actions ... in the selection area I can cancel a selection.
     Much fewer buttons, and it opens scrollable." ONE box, docked at the side (a bottom sheet on a phone), that appears while something is
     marked and shows the selection itself: a chip per structure with its x, ONE scope switch (Invert: the actions apply to the selected or to
     all the others -- the marks themselves never change), ONE row of actions, the rare ones under More, and Clear selection. "Only marked",
     "Fade others", "Hide marked" ... are scope x action here and nowhere else. Every action is one undo step. The older controls of the side
     panel (#sel-sec) keep their ids and listeners (tests, links, saved sets), they are no longer drawn there. ---- */
  var pan = null, panAsked = false, panClosed = false, panN = 0, panBtns = {}, colHost = null, colBox = null, fbMore = null, fbAnchor = null, emph = null, kpP = null, fcP = null;
  /* ---- Q430: the fade box -- the fade level (live value, slider, one-tap levels) and the bone floor (Q300's reason in its note). Every
     instance shows the same two numbers; each tap is one undo step, a slider drag is one step (the page-wide history commits on its
     "change"). opt {fading:true} = shown only while a group is faded (the workspace modes' cards), labels:{...} = the mode's language. ---- */
  var FB_EN = {title:"שקיפות האחרים", sl:"Transparency of the faded (the others), %", floor:"מינימום נראות לעצם", fsl:"Minimum opacity of faded bone, % (0 = off)", cart:"cartilage",
    off:"כבוי: גם העצם בשקיפות שנבחרה", nd:"not drawn", def:"default", num:"Transparency of the faded (the others), % (type a number)",
    afade:"עמעם אחרים", ahide:"הסתר אחרים", afadeT:"Fade all the others (tap again: shown normally)", ahideT:"Hide all the others (tap again: shown normally) -- one Undo step, listed in the chips at the bottom left",
    note:"כבוי כברירת מחדל: כל מה שמועם מצויר בדיוק בשקיפות שנבחרה. מופעל: עצם (וסחוס, 40/55 מהערך) לא יורד מתחת לאטימות הזו, כדי שהשלד שמתמצאים לפיו יישאר נראה (Q300). 100 % שקיפות = המועמים אינם מצוירים."};
  function fbBtn(attr, v, isDef, L, title){
    return '<button type="button" class="ssfb-t" ' + attr + '="' + v + '" aria-pressed="false" title="' + esc(title + (isDef ? " (" + L.def + ")" : "")) + '">' + v + " %</button>";
  }
  function fadeBox(opt){
    opt = opt || {};
    if (typeof document === "undefined" || !document.createElement) return null;
    var L = {}; Object.keys(FB_EN).forEach(function(k){ L[k] = (opt.labels && opt.labels[k]) || FB_EN[k]; });
    var d = document.createElement("div");
    d.className = "ssfb" + (opt.cls ? " " + opt.cls : ""); d.setAttribute("role", "group"); d.setAttribute("aria-label", L.title);
    /* Q460: HIDE beside FADE wherever the fade is offered (opt.acts false: the selection box, whose emphasis strip carries them), and a number box beside the slider (the same state) */
    var acts = opt.acts === false ? "" : '<div class="ssfb-r ssfb-acts" dir="rtl"><button type="button" class="ssfb-a" data-fbact="fade" aria-pressed="false" title="' + esc(L.afadeT) + '">' + esc(L.afade) + "</button>" +
      '<button type="button" class="ssfb-a" data-fbact="hide" aria-pressed="false" title="' + esc(L.ahideT) + '">' + esc(L.ahide) + "</button></div>";
    d.innerHTML = '<div class="ssfb-r"><span class="ssfb-l">' + esc(L.title) + '</span><output class="ssfb-v" data-fb="v"></output></div>' + acts +
      '<div class="ssfb-r ssfb-sr"><input type="range" class="ssfb-s" data-fb="fade" min="0" max="100" step="1" aria-label="' + esc(L.sl) + '">' +
      '<input type="number" class="ssfb-num" data-fb="fadeN" min="0" max="100" step="1" inputmode="numeric" aria-label="' + esc(L.num) + '" title="' + esc(L.num) + '"></div>' +
      '<div class="ssfb-r ssfb-taps">' + FADE_TAPS.map(function(v){ return fbBtn("data-fa", v, v === Math.round((1 - FADE0) * 100), L, L.sl + ": " + v); }).join("") + "</div>" +
      '<details class="ssfb-fl"><summary class="ssfb-r"><span class="ssfb-l">' + esc(L.floor) + '</span><output class="ssfb-v" data-fb="fv"></output></summary>' +
      '<input type="range" class="ssfb-s" data-fb="floor" min="0" max="100" step="1" aria-label="' + esc(L.fsl) + '">' +
      '<div class="ssfb-r ssfb-taps">' + FLOOR_TAPS.map(function(v){ return fbBtn("data-fl", v, v === Math.round(FLOOR0 * 100), L, L.fsl + ": " + v); }).join("") + "</div>" +
      '<p class="ssfb-n">' + esc(L.note) + "</p></details>";
    d._fb = {L:L, fading:!!opt.fading};
    if (opt.keep !== false){ try { d.appendChild(keepBox({fold:true, cls:"ssfb-kp"})); } catch (eK){} }     /* Q460: keep whole, folded, in the modes' boxes */
    d.addEventListener("input", function(ev){
      var t = ev.target, k = t && t.getAttribute ? t.getAttribute("data-fb") : null;
      if (k === "fadeN"){ var nv = parseFloat(t.value); if (nv === nv && nv >= 0 && nv <= 100){ if (!fbDrag){ fbDrag = true; beginChange(); } setFade(1 - nv / 100, true); } return; }      /* Q464: the boxes read and set the TRANSPARENCY */
      if (k !== "fade" && k !== "floor") return;
      if (!fbDrag){ fbDrag = true; beginChange(); }
      if (k === "fade") setFade(1 - parseFloat(t.value) / 100, true); else setFloor(parseFloat(t.value) / 100, true);
    });
    d.addEventListener("change", function(ev){
      var t = ev.target, k = t && t.getAttribute ? t.getAttribute("data-fb") : null;
      if (k === "fadeN"){ fbDrag = false; var cv = Math.max(0, Math.min(100, parseFloat(t.value))); if (cv === cv) setFade(1 - cv / 100); return; }
      if (k !== "fade" && k !== "floor") return;
      fbDrag = false;
      if (k === "fade") setFade(1 - parseFloat(t.value) / 100); else setFloor(parseFloat(t.value) / 100);
    });
    d.addEventListener("click", function(ev){
      var b = ev.target && ev.target.closest ? ev.target.closest("button") : null; if (!b || !d.contains(b)) return;
      var ac = b.getAttribute("data-fbact");
      if (ac){ ev.stopPropagation(); if (!marks.length){ say("Select at least one structure first."); return; } step(function(){ setGroup("oth", ac); }); return; }
      var fa = b.getAttribute("data-fa"), fl = b.getAttribute("data-fl"); if (fa == null && fl == null) return;
      ev.stopPropagation();
      step(function(){ beginChange(); if (fa != null) setFade(1 - (+fa) / 100); else setFloor(+fl / 100); });
    });
    if (fboxes.length > 12) fboxes = fboxes.filter(function(b){ return b === fbP || b.isConnected !== false; });
    fboxes.push(d); syncBox(d);
    return d;
  }
  function fading(){ return marks.length > 0 && (ss === "fade" || os === "fade" || focN > 0); }
  function syncBox(b){
    var L = b._fb.L, fp = tp(), lp = Math.round(boneFloor * 100), cp = Math.round(floorOf("cartilage") * 100);      /* Q464: fp = the transparency shown */
    var q = function(s){ return b.querySelector(s); }, sf = q('[data-fb="fade"]'), sl = q('[data-fb="floor"]'), v = q('[data-fb="v"]'), fv = q('[data-fb="fv"]');
    if (sf && +sf.value !== fp) sf.value = String(fp);
    var sn = q('[data-fb="fadeN"]'); if (sn && document.activeElement !== sn && +sn.value !== fp) sn.value = String(fp);
    var ab = b.querySelectorAll("[data-fbact]");
    for (var ai = 0; ai < ab.length; ai++){ ab[ai].setAttribute("aria-pressed", String(marks.length > 0 && os === ab[ai].getAttribute("data-fbact"))); ab[ai].disabled = !marks.length; }
    if (sl && +sl.value !== lp) sl.value = String(lp);
    if (v) v.textContent = fp + " %" + (fp === 100 ? " (" + L.nd + ")" : "");
    if (fv) fv.textContent = lp ? lp + " % \u00b7 " + L.cart + " " + cp + " %" : L.off;
    var t = b.querySelectorAll(".ssfb-t");
    for (var i = 0; i < t.length; i++){
      var a = t[i].getAttribute("data-fa"), l = t[i].getAttribute("data-fl");
      t[i].setAttribute("aria-pressed", String(a != null ? +a === fp : +l === lp));
    }
    if (b._fb.fading){ var hid = !(fading() || (marks.length > 0 && os === "hide")); if (b.hidden !== hid) b.hidden = hid; }     /* Q460: Hide others keeps the box up, so it can be turned back */
  }
  function syncFadeBoxes(){ fboxes.forEach(function(b){ try { syncBox(b); } catch (e){} }); }
  function step(f){
    var H = histOn(); if (H && H.commit){ try { H.commit(); } catch (e1){} }
    var r = f();
    if (H && H.commit){ try { H.commit(); } catch (e2){} }
    return r;
  }
  function othersIds(){ return eligibleIds().filter(function(id){ return set[id] !== 1; }); }
  function grp(){ return scope === "oth" ? "oth" : "sel"; }
  function setScope(v){ scope = v === "oth" ? "oth" : "sel"; say(scope === "oth" ? "Actions now apply to all the others (the selection stays as it is)." : "Actions now apply to the selected."); ui(); return scope; }
  function labCtl(){ return (typeof window !== "undefined" && window.__labCtl && window.__labCtl.setMode) ? window.__labCtl : null; }
  function onlyState(){ return scope === "oth" ? ["hide", "show"] : ["show", "hide"]; }
  function act(k){
    if (k === "colour"){ if (colHost){ colHost.hidden = !colHost.hidden; if (panBtns.colour) panBtns.colour.setAttribute("aria-expanded", String(!colHost.hidden)); if (!colHost.hidden) paintPicker(true); } return true; }
    if (k === "markmode"){ markMode = !markMode; say(markMode ? "Click or tap structures on the model to select / deselect them." : "Select by clicking is off."); ui(); return true; }
    if (k === "zoom"){
      var zi = scope === "oth" ? othersIds() : marks.slice();
      if (!zi.length){ say("Nothing to zoom to."); return false; }
      if (E.frame) E.frame(zi); return true;
    }
    if (k === "label"){
      var L = labCtl(); if (!L || scope === "oth") return false;
      var on0 = false; try { on0 = L.settings().mode === "sel"; } catch (e0){}
      L.setMode(on0 ? "off" : "sel"); say(on0 ? "Labels off." : "Labels on the selected."); ui(); return true;
    }
    if (!marks.length){ say("Select at least one structure first."); return false; }
    return step(function(){
      if (k === "markvis"){ markVisible(); return true; }
      if (k === "showall"){ showAll(); return true; }
      if (k === "clear"){ clearMarks(); return true; }
      if (k === "only"){
        var p = onlyState();
        beginChange();
        if (ss === p[0] && os === p[1]){ ss = os = "show"; say("Showing everything again (the selection stays)."); }
        else { ss = p[0]; os = p[1]; if (scope === "sel" && E.reveal) E.reveal(marks); say(scope === "oth" ? "Showing only the others: the " + marks.length + " selected are hidden." : "Showing only the " + marks.length + " selected."); }
        ghostPref = false; changed(); return true;
      }
      if (k === "hl" && scope === "oth") return false;
      if (STATES[k]){ setGroup(grp(), k); return true; }
      if (k === "e-hl"){ setGroup("sel", "hl"); return true; }                 /* Q460: the emphasis strip */
      if (k === "oth-fade"){ setGroup("oth", "fade"); return true; }                                             /* Q495 */
      if (k === "e-fade" || k === "e-hide"){ setGroup("oth", k.slice(2)); return true; }
      if (k === "e-reset"){ showAll(); return true; }
      return false;
    });
  }
  /* ---- Q474, owner (2026-12-21, translated): "Yesterday I tried to show a patient the MCL of the knee and could not. It must be easy: go up
     in Search, mark the tissue, click 'Highlight, the other tissues half-transparent' -- and that's it. When needed let me emphasise the bony
     structure of the whole knee, and if I want the sartorius (from the list of adjacent structures)."
     ONE tap -- the "הדגש" button of a Search row, or the first button of the selection box (one structure selected) -- does it all: that structure alone is selected
     (the side of the row: a paired structure is never highlighted on both sides silently) and drawn in the selection colour, ALL the others
     are faded to this action's level (default 50 % transparency = the box's 'שקיפות האחרים'; a level set while it is on is remembered for
     it), a system emphasis is cleared, the view turns to it (the box's Zoom to), the Search sheet closes and the selection box opens with:
       + the knee skeleton of the same side (femur, patella, tibia, fibula, knee articular cartilage, whichever the page has) -- rule-based /
         our convention: offered when the page's own measured adjacency puts the structure on 2 of femur / tibia / patella, or it is one;
       + each structure of its measured adjacency (NMSKQ298.adjacent: the page's own geometry, not an anatomical claim);
       ↺ הצג הכל: everything back to normal, the fade level the user had before.
     The added ones are drawn opaque in their own colours (only the highlighted structure carries the selection colour), the fade is never
     reset by adding, a second tap or the chip's x removes one, and every tap is one undo step. ---- */
  var q4 = null, Q4_T0 = 50, q4El = null, q4Sig = "";
  var KNEE_Q474 = ["femur", "patella", "tibia", "fibula", "knee_articular_cartilage"], Q4_FILL = /^(fat_|soft_unlabelled|zan_skin_|skin_)/;
  function q4On(){ return !!(q4 && q4.base.length && marks.length && set[q4.base[0]] === 1 && os === "fade" && !inv); }
  function q4Level(){ var t = +data.q474t; return data.q474t != null && t >= 0 && t <= 100 ? t : Q4_T0; }
  function q4Adj(id){ var Q = typeof window !== "undefined" ? window.NMSKQ298 : null; try { return Q && Q.adjacent ? Q.adjacent(id) : null; } catch (e){ return null; } }
  function q4Knee(){
    if (!q4) return [];
    var m = /_(l|r)$/.exec(q4.base[0] || ""); if (!m) return [];
    var s = m[1], K = KNEE_Q474.map(function(b){ return b + "_" + s; }).filter(has), core = ["femur_" + s, "tibia_" + s, "patella_" + s];
    var hit = q4.base.some(function(id){
      if (K.indexOf(id) >= 0) return true;
      var a = q4Adj(id) || []; return core.filter(function(c){ return a.indexOf(c) >= 0; }).length >= 2; });
    return hit ? K : [];
  }
  function q4Near(){                                      /* the measured adjacency of the highlighted, minus itself; skin / fat / unlabelled fill apart */
    if (!q4) return null;
    var seen = {}, out = [], fill = 0, any = false;
    q4.base.forEach(function(b){ seen[b] = 1; });
    q4.base.forEach(function(b){ var a = q4Adj(b); if (!a) return; any = true;
      a.forEach(function(id){ if (seen[id] || !has(id)) return; seen[id] = 1; if (Q4_FILL.test(id)) fill++; else out.push(id); }); });
    return any ? {ids:out, fill:fill} : null;
  }
  /* optional, one tap (off by default): the skin and the fat / unlabelled fill -- the envelope every deep structure sits under -- hidden
     instead of faded (the engine's one-by-one hide, listed in the "hidden" chip; ↺ הצג הכל and Undo bring them back). Our convention.
     The choice is remembered (browser preferences) for the next highlight. */
  function q4EnvIds(){ if (!E.idsOfCategory) return []; return E.idsOfCategory("skin").concat(E.idsOfCategory("fat")).filter(function(id){ return set[id] !== 1; }); }
  function q4EnvSet(on){
    if (!q4 || !E.hideIds || !E.unhideIds) return 0;
    if (on){ var ids = q4EnvIds().filter(function(id){ return !(E.isHidden && E.isHidden(id)); }); q4.env = q4.env.concat(ids); return E.hideIds(ids); }
    var n = q4.env.length ? E.unhideIds(q4.env) : 0; q4.env = []; return n;
  }
  function highlight(ids, after){
    ids = (Array.isArray(ids) ? ids : [ids]).filter(has);
    if (!ids.length){ say("None of those structures are on this page."); return false; }
    var r = step(function(){
      beginChange();
      var prev = q4On() ? q4.prev : fade;
      marks = []; set = {}; ids.forEach(function(id){ if (set[id] !== 1){ set[id] = 1; marks.push(id); } });
      inv = null; ghostPref = false; orig = false; askQ = false; askedSel = true; lastN = marks.length;
      ss = "show"; os = "fade"; focSet([]);
      fade = Math.round((1 - q4Level() / 100) * 1000) / 1000;
      var env0 = q4 ? q4.env : [];
      q4 = {base:marks.slice(), plain:{}, prev:prev, env:env0};
      if (data.q474env && !q4.env.length) q4EnvSet(true);                       /* the owner's last choice for the envelope is remembered */
      panClosed = false; panAsked = true;
      if (E.reveal) E.reveal(marks);
      say(marks.map(name).join(", ") + " highlighted; everything else at " + tp() + " % transparency. ↺ הצג הכל brings everything back.");
      changed();
      return true;
    });
    if (typeof after === "function"){ try { after(); } catch (e0){} }
    openPanel();
    if (E.frame){ try { E.frame(ids); } catch (e1){} }
    return r;
  }
  function q4Add(ids, on){
    if (!q4On()) return 0;
    ids = ids.filter(has);
    return step(function(){
      beginChange();
      var n = 0;
      ids.forEach(function(id){
        if (q4.base.indexOf(id) >= 0) return;
        if (on){ if (mark(id, true)) n++; q4.plain[id] = 1; }
        else { if (mark(id, false)) n++; delete q4.plain[id]; }
      });
      if (on && E.reveal) E.reveal(ids);
      say(n ? (on ? "Added " : "Removed ") + (ids.length === 1 ? name(ids[0]) : n + " structures") + "; the others stay at " + tp() + " % transparency." : "Nothing changed.");
      changed();
      return n;
    });
  }
  function q4Off(){
    return step(function(){
      beginChange();
      var prev = q4 ? q4.prev : fade;
      marks = []; set = {}; ss = os = "show"; ghostPref = false; inv = null; orig = false; askQ = false; focSet([]);
      fade = prev; q4EnvSet(false); q4 = null;
      say("Everything is drawn normally again (Undo brings the highlight back).");
      changed();
      return true;
    });
  }
  function q4Btn(label, attr, val, title, cls){
    return '<button type="button" class="ssp-b' + (cls ? " " + cls : "") + '" data-q4="' + attr + '"' + (val ? ' data-q4id="' + esc(val) + '"' : "") + (title ? ' title="' + esc(title) + '"' : "") + ">" + label + "</button>";
  }
  function q4Paint(){
    if (!q4El) return;
    var n = marks.length, on = q4On();
    if (!n || (n > 1 && !on)){ q4El.hidden = true; q4Sig = ""; return; }      /* several marked without it: the strip's own 'עמעם אחרים' does it (Q409's button budget) */
    var knee = on ? q4Knee() : [], near = on ? q4Near() : null;
    var sig = [on, marks.join(","), tp(), knee.join(","), near ? near.ids.join(",") + "|" + near.fill : "-", on ? Object.keys(q4.plain).join(",") + "|" + q4.env.length : ""].join("#");
    q4El.hidden = false;
    if (sig === q4Sig) return;
    q4Sig = sig;
    var h = "";
    if (!on){
      h = '<div class="q4-row">' + q4Btn("הדגש · השאר חצי שקופים", "go", "", "Highlight the selected; every other structure at the one-tap level (" + q4Level() + " % transparency); the view turns to it", "q4-go") + "</div>";
    } else {
      var kOn = knee.length && knee.every(function(id){ return set[id] === 1; });
      h += '<p class="q4-t">מודגש: <b dir="auto">' + esc(q4.base.map(name).join(", ")) + "</b> · השאר ב-" + tp() + " % שקיפות</p>";
      h += '<div class="q4-row">' + (knee.length ? q4Btn((kOn ? "✓ " : "+ ") + "שלד הברך", "knee", "", "The knee skeleton of the same side, opaque in its own colours: " + knee.map(name).join(", ") + ". Rule-based / our convention (offered because the page's measured adjacency puts this structure on the knee bones). Tap again to remove.", "q4-knee") : "") +
        q4Btn((q4.env.length ? "✓ " : "") + "בלי עור ושומן", "env", "", "Hide the skin and the fat / unlabelled fill (the envelope over every deep structure) instead of fading them; tap again to fade them like the rest. Our convention.", "q4-env") +
        q4Btn("↺ הצג הכל", "off", "", "Everything drawn normally again, the selection cleared, your fade level back (Undo brings the highlight back)", "q4-off") + "</div>";
      if (knee.length) h += '<p class="q4-n">שלד הברך = femur, patella, tibia, fibula + cartilage of the same side · rule-based / our convention</p>';
      if (near && near.ids.length){
        h += '<p class="q4-n">סמוכים (נמדד על המודל הזה' + (window.NMSKQ298 && NMSKQ298.adjThreshold && NMSKQ298.adjThreshold() ? ", עד " + (+NMSKQ298.adjThreshold()).toFixed(1) + " מ\"מ" : "") + ") · tap to add / remove:</p><div class=\"q4-adj\">";
        near.ids.forEach(function(id){ var m = set[id] === 1; h += q4Btn((m ? "✓ " : "+ ") + esc(name(id)), "adj", id, (m ? "Remove " : "Add ") + name(id) + " (measured adjacency on this page's own geometry, not an anatomical claim)", m ? "q4-in" : ""); });
        h += "</div>";
        if (near.fill) h += '<p class="q4-n">(' + near.fill + " skin / fat / unlabelled fill pieces of the adjacency not listed)</p>";
      } else if (!near) h += '<p class="q4-n">The adjacency table is still loading…</p>';
    }
    q4El.innerHTML = h;
    var pb = q4El.querySelectorAll("[data-q4]");
    for (var i = 0; i < pb.length; i++){ var k = pb[i].getAttribute("data-q4"), id = pb[i].getAttribute("data-q4id");
      if (k === "knee") pb[i].setAttribute("aria-pressed", String(!!(knee.length && knee.every(function(x){ return set[x] === 1; }))));
      else if (k === "adj") pb[i].setAttribute("aria-pressed", String(set[id] === 1));
      else if (k === "env") pb[i].setAttribute("aria-pressed", String(q4.env.length > 0)); }
  }
  function q4Box(){
    var d = document.createElement("div"); d.className = "ssp-q4"; d.id = "ssp-q474"; d.setAttribute("dir", "rtl"); d.hidden = true;
    d.addEventListener("click", function(ev){
      var b = ev.target && ev.target.closest ? ev.target.closest("[data-q4]") : null; if (!b || !d.contains(b)) return;
      ev.stopPropagation();
      var k = b.getAttribute("data-q4"), id = b.getAttribute("data-q4id");
      if (k === "go") highlight(marks.slice());
      else if (k === "off") q4Off();
      else if (k === "env"){ step(function(){ beginChange(); var on = !q4.env.length, n = q4EnvSet(on); data.q474env = on; say(on ? n + " skin / fat pieces hidden (↺ הצג הכל or Undo brings them back)." : "Skin and fat drawn again, faded like the rest."); changed(); return n; }); }
      else if (k === "knee"){ var K = q4Knee(); q4Add(K, !K.every(function(x){ return set[x] === 1; })); }
      else if (k === "adj" && id) q4Add([id], set[id] !== 1);
    });
    q4El = d;
    return d;
  }
  /* the one-tap button of a Search row (after = what the page does after it, e.g. close its sheet) */
  function hlButton(id, after){
    var b = document.createElement("button");
    b.type = "button"; b.className = "ss-q4b"; b.textContent = "הדגש"; b.setAttribute("data-id", id);
    b.setAttribute("aria-label", "הדגש " + name(id) + " · השאר חצי שקופים (Highlight, the others half-transparent)");
    b.title = "הדגש את " + name(id) + ", כל השאר חצי שקופים (" + q4Level() + " %), והמבט עובר אליו · Highlight it, the others half-transparent";
    b.addEventListener("click", function(e){ e.stopPropagation(); highlight([id], after); });
    return b;
  }
  function panelShown(){ return !!(pan && !pan.hidden && !(pan.classList && pan.classList.contains("q406-fold"))); }
  function openPanel(){
    panAsked = true; panClosed = false;
    /* the Search sheet's "Selection" entry takes you TO the box: the sheet closes, so the figure keeps its room */
    if (typeof window !== "undefined" && window.NMSKGroups && NMSKGroups.isOpen && NMSKGroups.isOpen()){ try { NMSKGroups.close(); } catch (e0){} }
    ui();
    if (pan && typeof window !== "undefined" && window.NMSKLayout && NMSKLayout.unfold){ try { NMSKLayout.unfold("#ss-panel"); } catch (e){} }
    return panelShown();
  }
  function closePanel(){ panClosed = true; panAsked = false; ui(); return true; }
  /* ---- Q441: the selection colour picker (opened by the colour button, which is painted in that colour): the colours already on the
     screen (the tissue-class colours the engine draws now, plus the colours given to structures), the recent colours (the last 8, kept
     in the preferences), the Q319 palette, any colour (the native colour input), and the answer to the multi-selection question. ---- */
  function screenCols(){
    var out = [], seen = {};
    function add(lbl, h){ h = String(h || "").toLowerCase(); if (!HL_RE.test(h) || seen[h]) return; seen[h] = 1; out.push([lbl, h]); }
    try { if (E.screenCols) (E.screenCols() || []).forEach(function(c){ add(c[0], c[1]); }); } catch (e){}
    Object.keys(ucol).forEach(function(k){ add(name(k), ucol[k]); });
    return out.slice(0, 16);
  }
  function lum(h){ var v = parseInt(String(h).slice(1), 16); return (0.299 * ((v >> 16) & 255) + 0.587 * ((v >> 8) & 255) + 0.114 * (v & 255)) / 255; }
  var pick = null, pickSig = "";
  function swatches(list){
    return list.map(function(c){ return '<button type="button" class="ssk-s" data-c="' + c[1] + '" style="background:' + c[1] + '" title="' + esc(c[0] + " " + c[1]) + '" aria-label="' + esc(c[0] + " " + c[1]) + '" aria-pressed="false"></button>'; }).join("");
  }
  var MULTI_HE = {ask:"לשאול", keep:"להשאיר את הצבע", orig:"צבעים מקוריים"};
  function pickerBox(){
    var d = document.createElement("div"); d.className = "ssk"; d.id = "ssk"; d.setAttribute("dir", "rtl"); d.setAttribute("role", "group"); d.setAttribute("aria-label", "Selection colour");
    d.innerHTML = '<div class="ssk-h"><span class="ssk-cur" aria-hidden="true"></span><b>צבע הבחירה</b><code class="ssk-hex" dir="ltr"></code>' +
      '<button type="button" class="ssk-def" data-c="' + HL0 + '" title="Back to the default light blue ' + HL0 + '">תכלת (ברירת מחדל)</button></div>' +
      '<p class="ssk-l">על המסך</p><div class="ssk-row" data-r="screen"></div>' +
      '<p class="ssk-l ssk-rl">אחרונים</p><div class="ssk-row" data-r="recent"></div>' +
      '<p class="ssk-l">לוח צבעים</p><div class="ssk-row" data-r="pal">' + swatches(PALETTE) + "</div>" +
      '<label class="ssk-cu">צבע אחר <input type="color" id="ssk-custom" aria-label="Any colour for the selection"></label>' +
      '<p class="ssk-l">כשנבחר יותר ממבנה אחד</p><div class="ssk-row ssk-multi" role="group" aria-label="When more than one structure is selected">' +
      ["ask", "keep", "orig"].map(function(k){ return '<button type="button" class="ssk-m" data-m="' + k + '" aria-pressed="false">' + MULTI_HE[k] + "</button>"; }).join("") + "</div>";
    d.addEventListener("click", function(ev){
      var b = ev.target && ev.target.closest ? ev.target.closest("button") : null; if (!b || !d.contains(b)) return;
      ev.stopPropagation();
      if (b.getAttribute("data-c")) setSelColour(b.getAttribute("data-c"));
      else if (b.getAttribute("data-m")) setMultiPref(b.getAttribute("data-m"));
      paintPicker(true);
    });
    var cu = d.querySelector("#ssk-custom");
    cu.addEventListener("change", function(){ setSelColour(cu.value); paintPicker(true); });
    pick = d; paintPicker(true);
    return d;
  }
  function paintPicker(force){
    if (!pick) return;
    var q = function(s){ return pick.querySelector(s); }, sc = screenCols(), rc = recentList().map(function(c){ return ["Recent", c]; });
    var sig = JSON.stringify([sc, rc]);
    if (force || sig !== pickSig){
      pickSig = sig;
      q('[data-r="screen"]').innerHTML = swatches(sc.length ? sc : PALETTE);
      q('[data-r="recent"]').innerHTML = swatches(rc);
      q('[data-r="recent"]').hidden = q(".ssk-rl").hidden = !rc.length;
    }
    q(".ssk-cur").style.background = hl; q(".ssk-hex").textContent = hl;
    var cu = q("#ssk-custom"); if (cu && cu.value !== hl && document.activeElement !== cu) cu.value = hl;
    var ss = pick.querySelectorAll(".ssk-s,.ssk-def");
    for (var i = 0; i < ss.length; i++) ss[i].setAttribute("aria-pressed", String(ss[i].getAttribute("data-c") === hl));
    var mp = multiPref(), ms = pick.querySelectorAll(".ssk-m");
    for (var j = 0; j < ms.length; j++) ms[j].setAttribute("aria-pressed", String(ms[j].getAttribute("data-m") === mp));
  }
  /* the question itself, inline in the selection box (never a dialog over the figure) */
  var askEl = null;
  function askBox(){
    var d = document.createElement("div"); d.className = "ssp-ask"; d.id = "ssp-ask"; d.hidden = true; d.setAttribute("dir", "rtl"); d.setAttribute("role", "group");
    d.setAttribute("aria-label", "More than one structure is selected: how to show them");
    d.innerHTML = '<p class="ssp-ask-q">נבחר יותר ממבנה אחד. איך להציג אותם?</p><div class="ssp-row">' +
      '<button type="button" class="ssp-b ssp-ask-b" data-ask="keep"><span class="ssk-cur" aria-hidden="true"></span> להמשיך בצבע הזה</button>' +
      '<button type="button" class="ssp-b ssp-ask-b" data-ask="orig">הצבעים המקוריים, והשאר שקוף</button></div>' +
      '<label class="ssp-ask-n"><input type="checkbox" id="ssp-ask-never"> לא לשאול שוב (אפשר לשנות בכפתור הצבע)</label>';
    d.addEventListener("click", function(ev){
      var b = ev.target && ev.target.closest ? ev.target.closest("button[data-ask]") : null; if (!b) return;
      ev.stopPropagation();
      var nv = d.querySelector("#ssp-ask-never");
      answerMulti(b.getAttribute("data-ask"), !!(nv && nv.checked));
    });
    askEl = d; return d;
  }
  function paintAsk(n){
    if (!askEl) return;
    var show = askQ && n > 1; if (askEl.hidden === show) askEl.hidden = !show;
    if (!show) return;
    var c = askEl.querySelector(".ssk-cur"); if (c) c.style.background = hl;
    var q = askEl.querySelector(".ssp-ask-q"); if (q) q.textContent = "נבחרו " + n + " מבנים. איך להציג אותם?";
    var bs = askEl.querySelectorAll("[data-ask]");
    for (var i = 0; i < bs.length; i++){ var last = bs[i].getAttribute("data-ask") === data.mlast; bs[i].classList.toggle("ssp-ask-last", last); bs[i].title = (bs[i].getAttribute("data-ask") === "orig" ? "The selected in their own colours; everything else faded to " + Math.round(fade * 100) + " %" : "Keep the selection colour " + hl) + (last ? " (your last answer)" : ""); }
  }
  function buildPanel(){
    if (pan || typeof document === "undefined" || !document.body || typeof document.querySelector !== "function") return null;
    var d = document.createElement("section");
    if (!d || typeof d.querySelector !== "function" || typeof d.insertBefore !== "function") return null;
    d.id = "ss-panel"; d.className = "ssp"; d.hidden = true; d.setAttribute("role", "region"); d.setAttribute("aria-label", "Selection");
    function B(key, label, title, cls){ var b = document.createElement("button"); b.type = "button"; b.className = "ssp-b" + (cls ? " " + cls : ""); b.textContent = label; b.setAttribute("data-a", key); if (title) b.title = title; panBtns[key] = b; return b; }
    function row(cls, kids, lab){ var r = document.createElement("div"); r.className = cls; if (lab){ r.setAttribute("role", "group"); r.setAttribute("aria-label", lab); } kids.forEach(function(k){ if (k) r.appendChild(k); }); return r; }
    var head = document.createElement("div"); head.className = "ssp-head";
    var t = document.createElement("span"); t.className = "ssp-t"; t.innerHTML = 'Selected <span class="ssp-n" id="ssp-n">0</span>';
    var x = document.createElement("button"); x.type = "button"; x.className = "ssp-x"; x.id = "ssp-x"; x.textContent = "×"; x.setAttribute("aria-label", "Close this box (the selection stays)"); x.title = "Close this box; the selection stays (Search › Selection opens it again)";
    head.appendChild(t); head.appendChild(x);
    var body = document.createElement("div"); body.className = "ssp-body"; body.id = "ssp-body";
    var empty = document.createElement("p"); empty.className = "ssp-hint"; empty.id = "ssp-empty";
    empty.textContent = "Nothing is selected. Press Select on a structure's card, Shift/Ctrl-click it, or long-press it.";
    body.appendChild(empty);
    try { body.appendChild(q4Box()); } catch (eQ4){ q4El = null; }     /* Q474: the one-tap highlight and its add-ons, on top */
    if (chipsEl) body.appendChild(chipsEl);                       /* the same chips (and their x / + buttons) the side panel had */
    try { body.appendChild(askBox()); } catch (eA){ askEl = null; }     /* Q441: the multi-selection question, inline */
    var inv0 = B("invert", "Invert", "Invert (key I): the actions below apply to all the OTHER structures instead of the selected. The selection itself does not change; press again to go back.", "ssp-inv");
    inv0.id = "ssp-inv"; inv0.setAttribute("aria-pressed", "false");
    var on = document.createElement("span"); on.className = "ssp-on"; on.id = "ssp-on";
    body.appendChild(row("ssp-row ssp-scope", [inv0, on], "What the actions apply to"));
    body.appendChild(row("ssp-row ssp-acts ssp-main", [B("only", "Show only"), B("hide", "Hide"), B("fade", "Fade"), B("oth-fade", "Fade others", "Make everything that is not selected transparent"), B("colour", "Colour", "Colour them (a palette, or any colour)")], "Actions"));
    body.appendChild(pairBox());                                                                                   /* Q495 */
    panBtns.colour.setAttribute("aria-expanded", "false");
    colHost = document.createElement("div"); colHost.className = "ssp-col"; colHost.id = "ssp-col"; colHost.hidden = true;
    try { colHost.appendChild(pickerBox()); } catch (eK){ pick = null; }     /* Q441: the selection colour first */
    try { colBox = colourBox(); colHost.appendChild(colBox); } catch (e){ colBox = null; }
    body.appendChild(colHost);
    var more = document.createElement("details"); more.className = "ssp-more"; more.id = "ssp-more";
    var sm = document.createElement("summary"); sm.textContent = "More"; more.appendChild(sm);
    more.appendChild(row("ssp-row ssp-acts", [B("hl", "Highlight", "Solid highlight colour (the selected only)"), B("ghost", "Ghost", "Very faint, behind everything, picked last"),
      B("xray", "X-ray", "Translucent X-ray look (bone stays solid)"), B("label", "Label", "Names on the selected (Labels: Selected)"),E.frame ? B("zoom", "Zoom to", "Turn the view to them") : null], "More actions"));
    /* Q430: the fade box sits here under More, and moves up under the actions while a group is faded (paintPanel) */
    try { fbP = fadeBox({cls:"ssp-fb", acts:false, keep:false}); } catch (eF){ fbP = null; }
    if (fbP){ fbP.id = "ssp-fade"; more.appendChild(fbP); }
    fbMore = more;
    /* Q460: the emphasis strip -- always there while something is marked: highlight the selected, fade / hide the others, back to normal;
       then the fade level (the same Q430 box) and the systems kept whole. Explicit about whom each acts on, so the scope switch is not needed. */
    emph = row("ssp-row ssp-acts ssp-emph", [B("e-hl", "הדגש נבחרים", "Highlight the selected in the selection colour (tap again: normal)"),
      B("e-fade", "עמעם אחרים", "Fade all the others to the level below (tap again: normal)"), B("e-hide", "הסתר אחרים", "Hide all the others (tap again: normal); listed in the chips at the bottom left"),
      B("e-reset", "איפוס", "Everything drawn normally again; the selection stays")], "Emphasis");
    emph.id = "ssp-emph"; emph.setAttribute("dir", "rtl");
    var kh = document.createElement("p"); kh.className = "ssp-keyhint"; kh.id = "ssp-keyhint"; kh.setAttribute("dir", "rtl");
    kh.textContent = "Del = \u05d4\u05e1\u05ea\u05e8 \u00b7 Ins = \u05d4\u05d7\u05d6\u05e8"; kh.title = "Delete hides what is selected (the next click picks another structure); Insert brings back what Delete hid, last first; Shift+Insert brings back everything hidden one by one";
    try { kpP = keepBox({cls:"ssp-kp"}); kpP.id = "ssp-keep"; } catch (eKp){ kpP = null; }
    try { fcP = focBox({cls:"ssp-fc"}); fcP.id = "ssp-focus"; } catch (eFc){ fcP = null; }      /* Q464: emphasise a system */
    more.appendChild(fbAnchor = row("ssp-row ssp-acts", [B("markmode", "Select by tapping", "While on, a tap on the model adds / removes the structure under it"), B("markvis", "Select all shown", "Select every structure that is shown now"),
      B("showall", "Show everything", "Draw everything normally again; the selection stays")], "Selecting"));
    ["sel-saved", "sel-share"].forEach(function(i){ var e = $(i); if (e) more.appendChild(e); });     /* saved selections, export / import / link: moved, ids and listeners kept */
    body.insertBefore(emph, colHost); if (fcP) body.insertBefore(fcP, colHost); if (kpP) body.insertBefore(kpP, colHost); body.insertBefore(kh, colHost);
    body.appendChild(more);
    var cl = B("clear", "Clear selection", "Deselect everything (Esc does the same; Undo brings it back)", "ssp-clear"); cl.id = "ssp-clear";
    body.appendChild(row("ssp-row ssp-foot", [cl]));
    if (statusEl) body.appendChild(statusEl);
    d.appendChild(head); d.appendChild(body);
    d.addEventListener("click", function(ev){
      var b = ev.target && ev.target.closest ? ev.target.closest("button") : null; if (!b || !d.contains(b)) return;
      if (b === x){ ev.stopPropagation(); closePanel(); return; }
      var k = b.getAttribute("data-a"); if (!k) return;
      ev.stopPropagation();
      if (k === "invert"){ setScope(scope === "oth" ? "sel" : "oth"); return; }
      act(k);
    });
    document.body.appendChild(d);
    pan = d;
    return d;
  }
  function paintPanel(){
    if (!pan) return;
    var n = marks.length, s = typeof document !== "undefined" && document.body ? document.body.classList : null;
    if (n && !panN) panClosed = false;                     /* a new selection opens the box again */
    if (!n && panN) panAsked = false;                      /* cleared: the box goes with it */
    panN = n;
    var show = !(s && s.contains("mode-on")) && (n ? !panClosed : panAsked);
    if (pan.hidden === show) pan.hidden = !show;
    if (!show) return;
    var o = scope === "oth", on = $("ssp-on"), cnt = $("ssp-n"), em = $("ssp-empty");
    if (cnt) cnt.textContent = String(n);
    if (em) em.hidden = n > 0;
    if (on) on.innerHTML = n ? "Actions apply to: <b>" + (o ? "all the others" : n === 1 ? "the selected one" : "the " + n + " selected") + "</b>" : "";
    pan.classList.toggle("ssp-oth", o);
    function pr(k, v, dis, ttl){ var b = panBtns[k]; if (!b) return; b.setAttribute("aria-pressed", String(!!v)); b.disabled = !!dis; if (ttl !== undefined) b.title = ttl; }
    var g = o ? os : ss, p = onlyState();
    pr("invert", o, !n);
    pr("only", n && ss === p[0] && os === p[1], !n, o ? "Show only the others: hide the selected" : "Show only the selected: hide all the others");
    pr("hide", n && g === "hide", !n, o ? "Hide all the others" : "Hide the selected");
    pr("fade", n && g === "fade", !n, (o ? "Fade all the others" : "Fade the selected") + " (" + tp() + " % transparent)");
    pr("ghost", n && g === "ghost", !n); pr("xray", n && g === "xray", !n);
    pr("hl", n && !o && ss === "hl", !n || o, o ? "Highlight applies to the selected only" : "Solid highlight colour on the selected");
    var L = labCtl(), lm = ""; try { lm = L ? L.settings().mode : ""; } catch (e){}
    pr("label", lm === "sel", !n || o || !L, o ? "Labels apply to the selected only" : "Names on the selected (Labels: Selected)");
    pr("zoom", false, !n);
    pr("markmode", markMode, false); pr("markvis", false, false); pr("showall", false, !n || (ss === "show" && os === "show"));
    /* Q430 kept the fade level under More until something was faded; Q460: it sits under the emphasis strip whenever something is marked */
    pr("e-hl", n && ss === "hl", !n); pr("e-fade", n && os === "fade", !n, "Fade all the others to " + tp() + " % transparency (tap again: normal)");
    pr("e-hide", n && os === "hide", !n); pr("oth-fade", n && os === "fade", !n); pr("e-reset", false, !n || (ss === "show" && os === "show" && !focN));
    if (emph) emph.hidden = !n;
    /* Q409's "much fewer buttons": until an emphasis is on, the strip is Fade others + Hide others; then Highlight / Reset, the fade level
       (Q430's box, under More otherwise) and the systems kept whole come up under it */
    var emOn = n > 0 && (ss !== "show" || os !== "show" || focN > 0), othOn = n > 0 && (os !== "show" || focN > 0);
    if (panBtns["e-hl"]) panBtns["e-hl"].hidden = !emOn; if (panBtns["e-reset"]) panBtns["e-reset"].hidden = !emOn;
    if (fbP && fbMore && emph){
      if (fading() || othOn){ if (fbP.parentNode !== emph.parentNode || fbP.previousSibling !== emph) emph.parentNode.insertBefore(fbP, emph.nextSibling); }
      else if (fbP.parentNode !== fbMore) fbMore.insertBefore(fbP, fbAnchor);
      fbP.hidden = false;
    }
    if (kpP){ if (!othOn && !focN) kpP.hidden = true; if (fbP && fbP.parentNode === emph.parentNode && kpP.previousSibling !== fbP) emph.parentNode.insertBefore(kpP, fbP.nextSibling); }
    if (fcP){ if (!othOn) fcP.hidden = true; else if (focN && !fcP.open) fcP.open = true; var fa0 = kpP && kpP.parentNode === emph.parentNode ? kpP : fbP && fbP.parentNode === emph.parentNode ? fbP : emph;      /* Q464: under the strip (after the fade level and keep whole when they are up) */
      if (fcP.previousSibling !== fa0) emph.parentNode.insertBefore(fcP, fa0.nextSibling); }
    pr("colour", colHost && !colHost.hidden, !n && !ucolNext);
    if (panBtns.colour){
      var cb = panBtns.colour; cb.setAttribute("aria-expanded", String(!!(colHost && !colHost.hidden)));
      /* Q441: the colour button is always painted in the current selection colour */
      cb.style.background = hl; cb.style.borderColor = hl; cb.style.color = lum(hl) > 0.55 ? "#10202a" : "#ffffff"; cb.setAttribute("data-hex", hl);
      cb.title = "Selection colour " + hl + (orig ? " (now shown in the original colours)" : "") + ": tap to change it";
    }
    pan.style.setProperty("--ss-hl", hl);
    paintAsk(n);
    q4Paint();
    if (colHost && !colHost.hidden) paintPicker(false);
    pr("clear", false, !n);
  }
  /* a button that opens / focuses the box (the Search sheet's one "Selection" entry) */
  function panelButton(){
    var b = document.createElement("button"); b.type = "button"; b.id = "ssp-open"; b.className = "q301-b ssp-open"; b.textContent = "Selection";
    b.title = "The selected structures: show only, hide, fade, colour, and Invert to act on all the others";
    b.addEventListener("click", function(ev){ if (ev && ev.stopPropagation) ev.stopPropagation(); openPanel(); });
    return b;
  }
  /* Escape cancels the selection while its box is on screen (the name card, a menu or a dialog take an Escape first) */
  function onEsc(e){
    if (e.key !== "Escape" || e.altKey || e.ctrlKey || e.metaKey || !marks.length || !panelShown()) return;
    var t = e.target, tag = t && t.tagName;
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || (t && t.isContentEditable)) return;
    try { if (document.querySelector(".modal.open, [role=dialog][open]")) return; } catch (err){}
    step(clearMarks);
    e.preventDefault(); e.stopImmediatePropagation();
  }
  try { buildPanel(); } catch (eP){ pan = null; }
  if (typeof window !== "undefined" && window.addEventListener) window.addEventListener("keydown", onEsc, true);
  /* ---- start: stored sets, then (in this order of priority) a link in the address, the remembered last selection ---- */
  var stored = storeRead();
  if (stored && stored.v === 1){
    data.sets = stored.sets && typeof stored.sets === "object" ? stored.sets : {};
    data.last = stored.last || null; data.remember = stored.remember !== false;
    Object.keys(data.sets).forEach(function(k){ var s = data.sets[k]; if (!s || !Array.isArray(s.ids)) delete data.sets[k]; });
  }
  if (remEl) remEl.checked = data.remember;
  if (stored && stored.tint === false) tintOn = false;
  if (stored && typeof stored.fade === "number" && stored.fade >= 0 && stored.fade <= 1 && (stored.q464 || Math.abs(stored.fade - 0.15) > 0.001)) fade = stored.fade;      // Q430: the preferences (Q464: the old default 15 % opacity, always written, is not a choice)
  if (stored && stored.q464 && typeof stored.flo === "number" && stored.flo >= 0 && stored.flo <= 1) boneFloor = stored.flo;               // Q464: an older page always wrote Q300's floor
  if (stored && typeof stored.hl === "string" && HL_RE.test(stored.hl)) hl = stored.hl.toLowerCase();             // Q441: the selection colour, the recent colours, the answer to the question
  if (stored && Array.isArray(stored.recent)) data.recent = stored.recent.filter(function(c){ return typeof c === "string" && HL_RE.test(c); }).slice(0, RECENT_MAX);
  if (stored && (stored.multi === "keep" || stored.multi === "orig")) data.multi = stored.multi;
  if (stored && (stored.mlast === "keep" || stored.mlast === "orig")) data.mlast = stored.mlast;
  if (stored && Array.isArray(stored.keep)) keepSet(stored.keep);                                                  // Q460: the systems kept whole
  if (stored && stored.q474env === true) data.q474env = true;
  if (stored && typeof stored.q474t === "number" && stored.q474t >= 0 && stored.q474t <= 100) data.q474t = stored.q474t;   // Q474
  layout(); fillCats(); listSets(); renderChips(); ui();
  if (E.stats && typeof setInterval !== "undefined") setInterval(function(){ if (sec && sec.offsetParent !== null) scene(); }, 1500);   // Q294: layers / card hide change the scene too
  var restored = "";
  try {
    var ph = parseHash(location.hash);
    if (ph && (ph.model === MODEL)){ applyPack(ph.pack); restored = "Opened the selection from the link: " + marks.length + " selected."; }
    else if (data.remember && data.last && data.last.ids && (data.last.ids.length || data.last.inv)){ applyPack(data.last); restored = "Restored your last selection: " + marks.length + " selected" + (modeOf() === "all" ? "." : modeOf() === "only" ? ", showing only those." : ", hidden."); }
  } catch (err){}
  if (restored){ say(restored); changed(); } else storeNote();
  var api = {
    rule:rule, look:stateOf, isMarked:function(id){ return set[id] === 1; }, tinted:tinted, ghosting:ghosting, translucent:translucent, active:activeState,
    fadeAlpha:function(cls){ return Math.max(fade, cls ? floorOf(cls) : 0); },   // Q300: cls = the tissue class, so bone keeps a floor (Q430: the user's)
    fadeFloor:function(){ return {bone:floorOf("bone"), cartilage:floorOf("cartilage")}; }, fadeFloorDefault:function(){ return JSON.parse(JSON.stringify(FADE_FLOOR)); },
    setFloor:setFloor, fadeBox:fadeBox, fading:fading, hlHex:hlHex, markButton:function(id){
      var b = document.createElement("button");
      b.type = "button"; b.className = "ss-mk"; b.textContent = "✓"; b.setAttribute("data-id", id);
      b.setAttribute("aria-pressed", String(set[id] === 1)); b.setAttribute("aria-label", "Select " + name(id)); b.title = "Select / deselect for the selection";
      b.addEventListener("click", function(e){ e.stopPropagation(); toggle(id, true); b.setAttribute("aria-pressed", String(set[id] === 1)); });
      return b;
    },
    consumeClick:consumeClick, layout:layout, toggle:toggle, mark:function(id, on){ var r = mark(id, on); changed(); return r; },
    setMode:setMode, setGhost:setGhost, setGroup:setGroup, preset:preset, setFade:setFade, setHl:setHl, setTint:setTint, invert:invert, markVisible:markVisible,
    userHex:userHex, pickHex:pickHex, setUserColour:setUserColour, palette:function(){ return PALETTE.map(function(p){ return p.slice(); }); }, setModeColours:setModeColours, colourState:colourState, colourBox:colourBox,
    snapshot:snapshot, restore:restore, showAll:showAll, scene:scene,
    scope:function(){ return scope; }, setScope:setScope, act:act, openPanel:openPanel, closePanel:closePanel, panelShown:panelShown, panelButton:panelButton, othersIds:othersIds,   /* Q409 */
    markCategory:markCategory, markIds:markIds, onKey:onKey, clear:clearMarks, reset:resetAll, undo:undo, canUndo:function(){ return undoStack.length > 0; }, save:save, load:load, del:del, exportText:exportText, importText:importText,
    link:function(){ return hashOf(pack()); }, copyLink:copyLink, restored:restored,
    state:function(){ return {marks:marks.slice(), mode:modeOf(), ghost:ghostOf(), sel:ss, oth:os, fade:fade, floor:boneFloor, hl:hl, inverted:!!inv, left:baseIds(), tint:tintOn, markMode:markMode, storageOK:storageOK, sets:Object.keys(data.sets).sort(), model:MODEL, remember:data.remember, scope:scope,
      orig:orig, asking:askQ, multi:multiPref(), mlast:data.mlast || null, recent:recentList(), keep:keepList(), foc:focList(), deleted:delStack.length}; },
    setSelColour:setSelColour, answerMulti:answerMulti, setMultiPref:setMultiPref, selColourDefault:function(){ return HL0; }, screenColours:function(){ return screenCols(); },     /* Q441 */
    setKeep:setKeep, keepPreset:keepPreset, keepOffer:keepOffer, keepBox:keepBox, kept:function(id){ return keptId(id); }, keepOf:function(id){ return subOf(id); },     /* Q460 */
    deleteSelected:delHide, insertBack:insBack,
    setFocus:setFocus, focusPreset:focusPreset, focBox:focBox, focus:focList, transparency:function(){ return 1 - fade; }, setTransparency:function(t, quiet){ return setFade(1 - (+t), quiet); },   /* Q464 */
    fadeLevel:function(){ return fade; },
    highlight:highlight, hlButton:hlButton, highlightAdd:function(ids, on){ return q4Add(ids, on !== false); }, highlightOff:q4Off,     /* Q474 */
    highlightState:function(){ return {on:q4On(), base:q4 ? q4.base.slice() : [], added:q4 ? Object.keys(q4.plain).filter(function(i){ return set[i] === 1; }) : [], level:q4Level(), prev:q4 ? q4.prev : null, env:q4 ? q4.env.length : 0, knee:q4On() ? q4Knee() : [], near:q4On() ? q4Near() : null}; }
  };
  pairBox.repaint = function(){ pairPaintAll(); }; api.quiet = quiet; api.pairDo = pairDo; api.pairOffer = pairOffer; api.pairBox = pairBox;                        /* Q495 */
  api.compare = function(){ return cmp ? {a:cmp.a.slice(), b:cmp.b.slice(), colours:CMP_COL.slice()} : null; };
  api.pairPending = function(){ return pend ? {a:pend.a.slice(), b:pend.b.slice(), label:pend.label} : null; };
  try { window.NMSKSelectCtl = api; } catch (e2){}          // Q319: the Search group of the top row mounts the colour control from it
  return api;
}
