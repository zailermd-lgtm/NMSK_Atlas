/* Q382: what the owner asked for after testing the live page --
     "the dimensions window (the zoom chip) should be visible on every size change for 10 seconds and then disappear; in Settings it
      can be changed to permanent, or the delay changed"  and
     "allow moving the different boxes on the screen by dragging -- drag and save the state -- and also in SETTINGS".
   Moving boxes already exists (Q305 / Q335, viewer/q305/move.js: the six-dot handle, the three-dots menu, a per-page store). This module
   adds to it from the outside, by selector, and does not restructure any panel:
     - the floating cards the planning mode builds into its shell (#mode-main .mc-right / .mc-left / .mc-pick / .mc-safe) and its bottom
       dock (#mode-pills) become movable boxes: dragged by their title row (the dock: by its empty edge, mouse only), never by a button;
     - the title row of the boxes that already have a handle (name card, labels, legend, pose, slices, attachments) drags too;
     - a Settings section in the circled-i drawer (and a "Settings" button in the View group): zoom chip mode (seconds / always),
       "Lock panels" (dragging off), "Reset layout", "Show zoom chip", "Zoom 1:1".
   Positions are saved by NMSKMove per box and per screen class (desktop offsets / phone slots) in localStorage, in try / catch;
   moving a box is not an undo step. Docked sheets on a phone (the planning cards are bottom sheets there) stay where the page puts them.
     NMSKLayout.state()  .open()  .reset() */
var NMSKLayout = (function(){
  "use strict";
  var tries = 0, timer = 0, ready = false, sec = null;
  function q(sel){ return function(){ return document.querySelector(sel); }; }
  function ph(){ return !!(window.NMSKMove && NMSKMove.phone()); }
  var SPEC = [
    {key:"m-plan", label:"the planning panel",    el:q("#mode-main .mc-right"), nogrip:true, head:true, band:46, skip:ph},
    {key:"m-dist", label:"the distance card",     el:q("#mode-main .mc-left"),  nogrip:true, head:".mc-title", skip:ph},
    {key:"m-pick", label:"the structure picker",  el:q("#mode-main .mc-pick"),  nogrip:true, head:".mc-title", skip:ph},
    {key:"m-safe", label:"the safety card",       el:q("#mode-main .mc-safe"),  nogrip:true, head:".mc-title", skip:ph},
    {key:"m-dock", label:"the bottom dock",       el:q("#mode-pills"),          nogrip:true, head:function(e){ return e; }, mouseOnly:true}
  ];
  /* boxes that have their own handle already: their title row drags as well */
  var HEADS = {qcard:".qc-head", labels:".lb-head", legend:".lg-head", pose:".pz-head", slices:".xsp-head", attach:".pp-h", cut:".cp-head"};

  function mount(){
    var M = window.NMSKMove;
    if (!M || !M.state || !M.state().on) return false;
    SPEC.forEach(function(s){ M.add(s); });
    Object.keys(HEADS).forEach(function(k){ var b = M.box(k); if (b && !b.head) b.head = HEADS[k]; });
    var I = window.NMSKInfo;
    /* the circled i and the control bar are hidden while a mode is on, so the settings live in their own small panel; the i's section
       and the View group only open it, and the mode bar gets a gear (Hebrew label: that bar is Hebrew) */
    if (I && I.add){
      var st = document.createElement("div"); st.className = "q382-set";
      st.innerHTML = '<p>Every setting of the page, by topic, and a search for a setting by name.</p><div class="q382-row"><button type="button" id="q382-open">Settings tree</button><button type="button" id="q393-open-find">Search settings</button></div>';
      st.querySelector("#q382-open").addEventListener("click", function(){ api.open(); });
      st.querySelector("#q393-open-find").addEventListener("click", function(){ api.find(); });
      I.add({key:"settings", title:"Settings", order:44, el:st});
    }
    gear();
    var G = window.NMSKGroups;
    if (G && G.addTo){
      G.addTo("view", {label:"Settings", id:"q382-settings", title:"All the settings, by topic (a tree)",
        run:function(){ api.open(); }, label2:"All the settings, by topic: open a topic, tap a setting to go to it."});
      G.addTo("view", {label:"Search settings", id:"q393-settings-find", title:"Find a setting by name (not a structure: that is Search)",
        run:function(){ api.find(); }});
    }
    setInterval(gear, 1500);
    fitStart();                                  /* the mode bar is built by the modes module, maybe later or again */
    ready = true; return true;
  }
  function gear(){
    var end = document.getElementById("mb-end"), old = document.getElementById("q382-gear");
    /* on a phone the mode bar has no room (the gear measurably cut the header name short): Settings are reached from the anatomy view there */
    if (window.innerWidth <= 560){ if (old && old.parentNode) old.parentNode.removeChild(old); return; }
    if (!end || old) return;
    var g = document.createElement("button"); g.type = "button"; g.id = "q382-gear"; g.className = "mb-x q382-gear";
    g.title = "הגדרות: פריסה וזום (Settings)"; g.setAttribute("aria-label", "הגדרות");
    g.innerHTML = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M4.9 19.1L7 17M17 7l2.1-2.1"/></svg>';
    g.addEventListener("click", function(e){ e.stopPropagation(); if (pan && !pan.hidden) api.close(); else api.open(); });
    end.insertBefore(g, end.firstChild);
  }
  var pan = null;
  function panel(){
    if (pan) return pan;
    pan = document.createElement("div"); pan.id = "q382-panel"; pan.className = "q382-panel"; pan.hidden = true;
    pan.setAttribute("role", "dialog"); pan.setAttribute("aria-label", "Settings");
    var h = document.createElement("div"); h.className = "q382-ph";
    h.innerHTML = '<b>Settings</b><button type="button" id="q382-x" aria-label="Close" title="Close">&times;</button>';
    h.querySelector("button").addEventListener("click", function(){ api.close(); });
    pan.appendChild(h); pan.appendChild(finder());
    var lz = document.createElement("details"); lz.className = "q393-lz"; lz.id = "q393-lz";
    lz.open = true; lz.innerHTML = '<summary>Layout, zoom chip and text size</summary>'; lz.appendChild(section());
    pan.appendChild(lz);
    document.body.appendChild(pan);
    window.addEventListener("keydown", function(e){ if (e.key === "Escape" && !pan.hidden){ api.close(); e.stopPropagation(); } }, true);
    return pan;
  }
  function section(){
    if (sec) return sec;
    sec = document.createElement("div"); sec.className = "q382-set"; sec.id = "q382-set";
    sec.innerHTML =
      '<h4>Zoom chip (the &ldquo;2.4&times; | 1:1&rdquo; label)</h4>' +
      '<label><input type="radio" name="q382-chip" value="timed" id="q382-timed"> Show it after each zoom for <input type="number" id="q382-secs" min="1" max="600" step="1" aria-label="seconds"> seconds</label>' +
      '<label><input type="radio" name="q382-chip" value="always" id="q382-always"> Always visible while zoomed</label>' +
      '<p>Hovering or touching the chip keeps it. Double-tap empty space (touch) or use <b>Zoom 1:1</b> below to return to 1:1 while it is hidden.</p>' +
      '<h4>Text size</h4>' +
      '<label>All boxes <select id="q386-g" aria-label="Text size of all boxes"></select></label>' +
      '<div class="q386-rows" id="q386-rows" role="group" aria-label="Text size of one box"></div>' +
      '<p>Each box can also have its own: the A&minus; / A+ buttons at its lower-right corner while the pointer is over it, or its three-dots menu. Text never goes under 10 px.</p>' +
      '<h4>Boxes</h4>' +
      '<label><input type="checkbox" id="q382-lock"> Lock panels (no dragging or resizing)</label>' +
      '<label><input type="checkbox" id="q393-fit"> Keep the figure in the free part of the screen (open panels push it aside)</label>' +
      '<div class="q382-row"><button type="button" id="q382-reset">Reset layout</button><button type="button" id="q382-show">Show zoom chip</button><button type="button" id="q382-one">Zoom 1:1</button></div>' +
      '<p>Boxes move by their handle or by their title row, and change size by the grip at their lower-right corner (double-click it: back to the box&rsquo;s own size). Positions and sizes are kept in this browser, separately for a desktop-width and a phone-width window.</p>';
    function $(id){ return sec.querySelector("#" + id); }
    function paint(){
      var P = window.NMSKPinch ? NMSKPinch.prefs() : {always:false, secs:10};
      $("q382-always").checked = !!P.always; $("q382-timed").checked = !P.always; $("q382-secs").value = P.secs;
      $("q382-lock").checked = !!(window.NMSKMove && NMSKMove.locked());
      $("q393-fit").checked = fitOn();
      fonts();
    }
    /* Q386: the all-boxes text size and one row per box that is on the screen now (a row's value "" = the all-boxes size) */
    function opts(sel, withDefault, cur){
      var R = window.NMSKResize, h = withDefault ? '<option value="">Default</option>' : "";
      (R ? R.steps() : [100]).forEach(function(p){ h += '<option value="' + p + '"' + (cur === p ? " selected" : "") + ">" + p + " %</option>"; });
      return h;
    }
    function fonts(){
      var R = window.NMSKResize, g = $("q386-g"), rows = $("q386-rows"); if (!R || !g || !rows) return;
      if (document.activeElement !== g) g.innerHTML = opts(g, false, R.global());
      var bs = R.boxes().filter(function(b){ return b.present; }), sig = bs.map(function(b){ return b.key + ":" + (b.own ? b.pct : ""); }).join(",") + "|" + R.global();
      if (rows.getAttribute("data-sig") === sig) return;
      if (rows.contains(document.activeElement) && rows.getAttribute("data-sig") != null) return;
      rows.setAttribute("data-sig", sig);
      rows.innerHTML = "";
      bs.forEach(function(b){
        var l = document.createElement("label"), s = document.createElement("select");
        l.appendChild(document.createTextNode(b.label)); s.setAttribute("data-k", b.key); s.setAttribute("aria-label", "Text size of " + b.label);
        s.innerHTML = opts(s, true, b.own ? b.pct : -1); l.appendChild(s); rows.appendChild(l);
      });
    }
    sec.addEventListener("change", function(e){
      var P = window.NMSKPinch, t = e.target;
      if (t.id === "q382-lock"){ if (window.NMSKMove) NMSKMove.lock(t.checked); }
      else if (t.id === "q393-fit"){ fitSet(t.checked); }
      else if (t.id === "q386-g"){ if (window.NMSKResize) NMSKResize.setGlobal(+t.value); }
      else if (t.getAttribute && t.getAttribute("data-k")){ if (window.NMSKResize) NMSKResize.setBox(t.getAttribute("data-k"), t.value === "" ? null : +t.value); }
      else if (P){
        if (t.name === "q382-chip") P.setPrefs({always:$("q382-always").checked});
        if (t.id === "q382-secs"){ var v = Math.round(+t.value); if (v > 0) P.setPrefs({secs:v, always:false}); }
      }
      paint();
    });
    sec.addEventListener("click", function(e){
      var t = e.target && e.target.closest ? e.target.closest("button") : null; if (!t) return;
      if (t.id === "q382-reset") api.reset();
      else if (t.id === "q382-show" && window.NMSKPinch) NMSKPinch.reveal();
      else if (t.id === "q382-one" && window.NMSKPinch) NMSKPinch.resetAll();
    });
    sec.addEventListener("pointerenter", paint); sec.addEventListener("focusin", paint);
    sec.paint = paint; paint();
    return sec;
  }
  /* ---- Q393, owner: "SETTINGS needs an option to open a SETTINGS TREE, and an option to open a SETTINGS search [different from the
     structure search]". One registry of the settings that EXIST on the page -- each row names a real control by its id (or a class the
     add-ons put on theirs) and where it lives; a row whose control is not on this page is simply not listed. The tree groups them by
     topic; the search filters the same rows by name, topic and synonyms (English, and the Hebrew words the mode bar already uses).
     A leaf goes to the real control: it opens the panel or group that holds it, scrolls it into view and marks it for a moment. */
  var SELF = "self";
  var TOPICS = [
    ["display", "Display", "תצוגה"], ["labels", "Labels", "תוויות"], ["layout", "Layout and windows", "פריסה וחלונות"],
    ["text", "Text size", "גודל טקסט"], ["pose", "Pose", "תנוחה"], ["imaging", "Imaging / scan", "הדמיה"],
    ["needle", "Needle / planning", "מחט / תכנון"], ["cover", "Cover", "כיסוי"], ["colour", "Selection colour", "צבע הבחירה"],
    ["safety", "Safety", "בטיחות"]];
  var REG0 = [
    {t:"display", l:"Zoom chip: shown for some seconds, or always", s:"#q382-timed", h:SELF, k:"zoom chip delay seconds timer scale magnification", he:"זום"},
    {t:"display", l:"Show the zoom chip now", s:"#q382-show", h:SELF, k:"zoom chip reveal", he:"זום"},
    {t:"display", l:"Zoom 1:1", s:"#q382-one", h:SELF, k:"zoom reset actual size one to one", he:"זום"},
    {t:"display", l:"Colour by source", s:"#src-colour", h:"systems", k:"source colours provenance facet"},
    {t:"display", l:"Model only / split / compare", s:"#t-lay3", h:"view", k:"layout panes split compare model only"},
    {t:"display", l:"Spin the model", s:"#btn-spin", h:"view", k:"rotate turntable auto rotate"},
    {t:"labels", l:"Labels on / off (Off, Selected, Visible, All)", s:"#lab-show", h:"labels", k:"names callouts show hide", he:"תוויות שמות"},
    {t:"labels", l:"Full name or abbreviation", s:"#lab-text", h:"labels", k:"abbreviation short code name", he:"קיצור"},
    {t:"labels", l:"Callouts: auto, outside, inline", s:"#lab-callout", h:"labels", k:"leader lines callout"},
    {t:"labels", l:"Maximum number of labels", s:"#lab-dens", h:"labels", k:"density count how many max"},
    {t:"labels", l:"Label font size", s:"#lab-font", h:"labels", k:"text size font bigger smaller", he:"גודל"},
    {t:"labels", l:"Label colour", s:"#lab-colour", h:"labels", k:"colour color neutral"},
    {t:"labels", l:"Vessel and nerve labels", s:"#lab-groups", h:"labels", k:"arteries veins nerves vessels hide", he:"עצבים כלי דם"},
    {t:"labels", l:"Artery / vein level", s:"#lab-lva", h:"labels", k:"artery vein level calibre diameter"},
    {t:"labels", l:"Nerve level", s:"#lab-lvn", h:"labels", k:"nerve level branches calibre", he:"עצבים"},
    {t:"labels", l:"R / L marks on names", s:"#lab-side", h:"labels", k:"right left side"},
    {t:"labels", l:"Hide labels of hidden-behind structures", s:"#lab-occl", h:"labels", k:"occluded behind hidden"},
    {t:"labels", l:"Abbreviation list", s:"#lab-legend-btn", h:"labels", k:"legend abbreviations list", he:"קיצורים"},
    {t:"layout", l:"Lock panels (no dragging or resizing)", s:"#q382-lock", h:SELF, k:"lock drag move freeze boxes windows panels"},
    {t:"layout", l:"Keep the figure in the free part of the screen", s:"#q393-fit", h:SELF, k:"figure room centre center free space push aside"},
    {t:"layout", l:"Reset layout (positions and sizes)", s:"#q382-reset", h:SELF, k:"reset restore positions sizes boxes windows"},
    {t:"text", l:"Text size of all boxes", s:"#q386-g", h:SELF, k:"text font size bigger smaller all boxes", he:"גודל טקסט"},
    {t:"text", l:"Text size of one box", s:"#q386-rows", h:SELF, k:"text font size one box per box"},
    {t:"pose", l:"Pose panel (joints and their ranges)", s:"#pose-panel", h:"pose", k:"joints range of motion rom pose posture", he:"תנוחה"},
    {t:"pose", l:"Rings on the model", s:"#pz-rings-btn", h:"pose", k:"rotation rings joints drag"},
    {t:"pose", l:"This joint only", s:"#pz-solo", h:"pose", k:"one joint solo sliders"},
    {t:"imaging", l:"How the model is drawn (radiographic styles)", s:"#rs-box", h:"imaging", k:"render style x-ray ct mri film grey radiograph", he:"הדמיה"},
    {t:"imaging", l:"Bone reading", s:"#br-box", h:"imaging", k:"bone density reading"},
    {t:"imaging", l:"See-through (older x-ray preset)", s:"#t-xray", h:"imaging", k:"transparent see through xray"},
    {t:"imaging", dyn:".q301-scan", h:"imaging", k:"scan image simulation probe", he:"הדמיה סריקה"},
    {t:"needle", l:"Needle panel (plan a path)", s:"#needle-panel", h:"needle", k:"needle injection path entry target plan", he:"מחט הזרקה"},
    {t:"needle", l:"Workspaces (planning, scan, compare)", s:"#t-mode", h:"page", k:"mode workspace planning injection", he:"מצב תכנון"},
    {t:"cover", l:"Underwear display cover", s:"#cv-box", h:"systems", k:"cover underwear garment modesty", he:"כיסוי"},
    {t:"colour", l:"Colour of the selected", s:"#ss-col", h:"sel", k:"colour color selected marked tint", he:"צבע"},     /* Q409: in the selection box */
    {t:"colour", l:"Highlight the selected", s:"#ss-panel [data-a=hl]", h:"sel", k:"highlight selected"},
    {t:"colour", l:"Fade the others (Invert, then Fade)", s:"#ssp-inv", h:"sel", k:"fade others ghost invert"},
    {t:"safety", l:"Risk halos and safer pathways (needle)", s:"#ncl-risk", h:"needle", k:"risk halo safety margin vessels nerves safer", he:"בטיחות סיכון"}];
  function REG(){
    var out = [];
    REG0.forEach(function(r){
      if (!r.dyn){ out.push(r); return; }
      Array.prototype.forEach.call(document.querySelectorAll(r.dyn), function(b, i){
        var txt = (b.textContent || "").replace(/\s+/g, " ").trim(); if (!txt) return;
        if (!b.id) b.id = "q393-dyn-" + i;
        out.push({t:r.t, l:"Open " + txt, s:"#" + b.id, h:r.h, k:r.k + " " + txt.toLowerCase(), he:r.he, press:true});
      });
    });
    return out;
  }
  function resolve(r){ try { return document.querySelector(r.s); } catch (e){ return null; } }
  function shownEl(e){ if (!e || e.hidden) return false; var s = getComputedStyle(e); return s.display !== "none" && s.visibility !== "hidden" && e.getClientRects().length > 0; }
  function host(r){
    var G = window.NMSKGroups;
    if (r.h === SELF){ var lz = document.getElementById("q393-lz"); if (lz) lz.open = true; return; }
    api.close();
    if (r.h === "sel"){ var SC = window.NMSKSelectCtl; if (SC && SC.openPanel) SC.openPanel(); if (r.s === "#ss-col"){ var cb = document.querySelector("#ss-panel [data-a=colour]"), ch = document.getElementById("ssp-col"); if (cb && ch && ch.hidden) cb.click(); } return; }
    if (r.h === "labels"){ var lc = window.__labCtl, lp = document.getElementById("lab-panel"); if (lp && lp.hidden){ if (lc && lc.openPanel) lc.openPanel(true); else { var tb = document.getElementById("t-labels"); if (tb) tb.click(); } } return; }
    if (r.h === "pose"){ var pp = document.getElementById("pose-panel"), bp = document.getElementById("btn-pose"); if (pp && !shownEl(pp) && bp) bp.click(); return; }
    if (r.h === "needle"){ var np = document.getElementById("needle-panel"), bn = document.getElementById("t-needle"); if (np && np.hidden && bn) bn.click(); return; }
    if (G && G.open && G.isOpen() !== r.h) G.open(r.h);
  }
  function go(r){
    var e = resolve(r); if (!e) return false;
    if (r.press){ api.close(); e.click(); return true; }
    host(r);
    setTimeout(function(){
      var x = resolve(r); if (!x) return;
      for (var d = x.parentNode; d && d !== document.body; d = d.parentNode) if (d.tagName === "DETAILS" && !d.open) d.open = true;
      try { x.scrollIntoView({block:"nearest", inline:"nearest"}); } catch (e1){}
      x.classList.add("q393-flash"); setTimeout(function(){ x.classList.remove("q393-flash"); }, 1800);
      var f = /^(INPUT|SELECT|BUTTON|TEXTAREA)$/.test(x.tagName) ? x : x.querySelector("input,select,button");
      if (f){ try { f.focus({preventScroll:true}); } catch (e2){} }
    }, 160);
    return true;
  }
  var fnd = null;
  function finder(){
    if (fnd) return fnd;
    fnd = document.createElement("div"); fnd.className = "q393-find"; fnd.id = "q393-find";
    fnd.innerHTML = '<input type="search" id="q393-sq" placeholder="Search settings (not structures)" autocomplete="off" aria-label="Search the settings by name">' +
      '<div class="q393-tb"><button type="button" id="q393-all">Open all</button><button type="button" id="q393-none-b">Close all</button><span id="q393-n" class="q393-n"></span></div>' +
      '<div class="q393-tree" id="q393-tree" role="tree" aria-label="Settings by topic"></div><p class="q393-empty" id="q393-empty" hidden>No setting with that name. The structure search is under Search.</p>';
    fnd.querySelector("#q393-sq").addEventListener("input", function(){ filter(this.value); });
    fnd.querySelector("#q393-sq").addEventListener("keydown", function(e){
      if (e.key === "Enter"){ var b = fnd.querySelector(".q393-leaf:not([hidden])"); if (b){ e.preventDefault(); b.click(); } }
    });
    fnd.querySelector("#q393-all").addEventListener("click", function(){ fnd.querySelectorAll(".q393-t").forEach(function(d){ d.open = true; }); });
    fnd.querySelector("#q393-none-b").addEventListener("click", function(){ fnd.querySelectorAll(".q393-t").forEach(function(d){ d.open = false; }); });
    fnd.addEventListener("click", function(e){
      var b = e.target.closest ? e.target.closest(".q393-leaf") : null; if (!b) return;
      var R = REG(), r = R[+b.getAttribute("data-i")]; if (r) go(r);
    });
    return fnd;
  }
  function norm(s){ return String(s || "").toLowerCase().replace(/[\u0591-\u05C7]/g, "").replace(/[^a-z0-9\u05d0-\u05ea]+/g, " ").trim(); }
  var treeSig = "";
  function buildTree(){
    var tree = fnd && fnd.querySelector("#q393-tree"); if (!tree) return [];
    var R = REG(), live = R.map(function(r, i){ return resolve(r) ? i : -1; }).filter(function(i){ return i >= 0; });
    var sig = live.map(function(i){ return R[i].s + R[i].l; }).join("|");
    if (sig === treeSig) return R;
    var open = {}; tree.querySelectorAll(".q393-t").forEach(function(d){ open[d.getAttribute("data-t")] = d.open; });
    treeSig = sig; tree.innerHTML = "";
    TOPICS.forEach(function(T){
      var mine = live.filter(function(i){ return R[i].t === T[0]; }); if (!mine.length) return;
      var d = document.createElement("details"); d.className = "q393-t"; d.setAttribute("data-t", T[0]); d.setAttribute("role", "treeitem"); d.open = !!open[T[0]];
      var s = document.createElement("summary"); s.innerHTML = "<b></b> <span class=\"q393-he\" dir=\"rtl\"></span> <span class=\"q393-c\"></span>";
      s.querySelector("b").textContent = T[1]; s.querySelector(".q393-he").textContent = T[2]; s.querySelector(".q393-c").textContent = mine.length;
      d.appendChild(s);
      var ul = document.createElement("ul"); ul.setAttribute("role", "group");
      mine.forEach(function(i){
        var li = document.createElement("li"), b = document.createElement("button"); b.type = "button"; b.className = "q393-leaf"; b.setAttribute("data-i", i);
        b.setAttribute("data-key", norm([R[i].l, T[1], T[2], R[i].k, R[i].he].join(" "))); b.textContent = R[i].l; b.title = "Go to: " + R[i].l;
        li.appendChild(b); ul.appendChild(li);
      });
      d.appendChild(ul); tree.appendChild(d);
    });
    return R;
  }
  function filter(q){
    if (!fnd) return 0;
    buildTree();
    var words = norm(q).split(" ").filter(Boolean), n = 0;
    fnd.querySelectorAll(".q393-t").forEach(function(d){
      var k = 0;
      d.querySelectorAll(".q393-leaf").forEach(function(b){
        var key = b.getAttribute("data-key"), hit = words.every(function(w){ return key.indexOf(w) >= 0; });
        b.parentNode.hidden = !hit; if (hit) k++;
      });
      d.hidden = k === 0; if (words.length) d.open = k > 0;
      n += k;
    });
    var em = fnd.querySelector("#q393-empty"); if (em) em.hidden = n > 0;
    var c = fnd.querySelector("#q393-n"); if (c) c.textContent = words.length ? n + " found" : n + " settings";
    return n;
  }

  /* ---- Q393, owner: "also when menus and the like are open, the main part of the screen must always be the figure". The panels that open
     beside the model (the group sheet, labels, legend, pose, settings, cut, measure) are measured; the 3-D canvas is then laid over the
     part of the screen they leave free, so the figure is drawn centred in that part instead of behind a panel. Desktop: panels count by
     the side they sit on (left / right); phone: the bottom sheet's height. With nothing open the canvas is the whole screen, as before.
     Only in the Model-only / Split layouts without an image pane, and outside the workspace modes (those dock the canvas themselves). Can be switched off in Settings. */
  var FIT_KEY = "nmsk.q393.fit", fitPref = null, lastRoom = null, fitT = 0, applied = false;
  var ROOM = ["#q301-sheet", "#lab-panel", "#lab-legend", "#pose-panel", "#q382-panel", "#needle-panel", "#cut-panel", "#ms-bar", "#rail", "#q301-info", "#xsp-panel", "#ref-root", "#ss-panel", "#info"];   /* Q412: + the structure box (#info) */   /* Q406: + info, slices, reference image; Q409: the selection box */
  function fitOn(){ if (fitPref == null){ try { fitPref = localStorage.getItem(FIT_KEY) !== "0"; } catch (e){ fitPref = true; } } return fitPref; }
  function fitSet(on){ fitPref = !!on; try { localStorage.setItem(FIT_KEY, on ? "1" : "0"); } catch (e){} fitNow(); }
  function fitSoon(){ clearTimeout(fitT); fitT = setTimeout(fitNow, 60); }
  function room(except){
    var vw = window.innerWidth, vh = window.innerHeight, phone = sheetMode(), L = 0, R = 0, T = topInset(), B = 0, who = [];
    /* Q410: a box the figure-window guard sent to a margin (data-q410-room) takes its side's room like a docked box, whatever its height */
    var list = ROOM.map(function(s){ return document.querySelector(s); });
    Array.prototype.forEach.call(document.querySelectorAll("[data-q410-room]"), function(e){ if (list.indexOf(e) < 0) list.push(e); });
    list.forEach(function(e){
      if (!e || e === except || !shownEl(e) || e.classList.contains("q406-fold")) return;
      var sel = "#" + (e.id || e.className), r = heldRect(e); if (r.width < 40 || r.height < 30 || r.right < 0 || r.left > vw || r.bottom < 0 || r.top > vh) return;
      if (phone){
        if (r.width < vw * 0.6 && !e.getAttribute("data-q410-room")) return;   /* a small box at a side does not take the figure's height (unless the guard put it in the band) */
        /* Q421: any sheet open makes the canvas end at the band's line, whatever the sheet's own height -- the figure has ONE place with
           a sheet open (it no longer takes a different size and height for each sheet, 497..629 px measured on a 390x844 phone) */
        if ((r.top + r.bottom) / 2 > vh * 0.5){ B = Math.max(B, vh - Math.min(r.top, sheetLine(T)) + 4); who.push(sel + ":b"); }
        return;
      }
      var gr = e.getAttribute("data-q410-room");
      if (gr === "b"){ B = Math.max(B, vh - r.top + 4); who.push(sel + ":b"); return; }   /* Q410: a strip along the bottom edge, docked there */
      if (!gr && r.height < vh * 0.18) return;                   /* a short bar along an edge does not take the figure's room */
      var c = (r.left + r.right) / 2;
      if (!gr && r.left < vw * 0.3 && r.right > vw * 0.7) return; /* a panel across the middle: nothing to push aside */
      if (gr ? gr === "l" : c < vw / 2){ L = Math.max(L, r.right + 6); who.push(sel + ":l"); } else { R = Math.max(R, vw - r.left + 6); who.push(sel + ":r"); }
    });
    if (L + R > vw * 0.6){ var k = vw * 0.6 / (L + R); L *= k; R *= k; }      /* only past an explicit request (Q406): the dock budget folds boxes at 40 % */
    else if (L + R > vw * 0.4 && L + R <= vw * 0.4 + 12){ var k3 = vw * 0.4 / (L + R); L *= k3; R *= k3; }   /* Q410: the boxes' 6 px gaps never take the figure window under 60 % */
    /* Q410: the top inset (the control bar) is exact; a bottom sheet leaves the figure at least a fifth of the height (the "More room"
       handle is the only way past 40 %, and it is an explicit tap) */
    B = Math.max(0, Math.min(B, vh - T - vh * 0.2, phone ? vh - sheetLine(T) + 4 : vh));
    return {l:Math.round(L), r:Math.round(R), t:Math.round(T), b:Math.round(B), who:who, vw:vw, vh:vh};
  }
  /* Q421: a minimized window keeps the room (and the side budget, Q406) it held at its side, so minimizing never moves the figure */
  function heldRect(e){
    var W = window.NMSKWin, h = W && W.held ? W.held(e) : null;
    return h ? {left:h.l, top:h.t, right:h.l + h.w, bottom:h.t + h.h, width:h.w, height:h.h} : e.getBoundingClientRect();
  }
  /* Q410: a narrow screen held upright (a phone, or a tablet in portrait) shows its boxes as bottom sheets under the figure */
  function sheetMode(){ var vw = window.innerWidth, vh = window.innerHeight; return vw <= 560 || (vw <= 900 && vh > vw * 1.1); }
  /* Q482: a phone held sideways (layout.css has the same condition) */
  function lowPhone(){ return window.innerWidth <= 900 && window.innerHeight <= 500 && window.innerWidth > window.innerHeight; }
  /* Q410: the bottom of the bars that stay at the top of the screen (the control bar, the measure bar): the figure window starts below */
  var msHold = 0;
  function topInset(){
    var vh = window.innerHeight, T = 0, ms = 0;
    ["#q301-bar", "#ms-bar"].forEach(function(s){
      var e = document.querySelector(s); if (!shownEl(e)) return;
      var r = e.getBoundingClientRect(); if (!(r.width > 40 && r.top < vh * 0.25 && r.bottom < vh * 0.45)) return;
      if (s === "#ms-bar") ms = r.bottom + 4; else T = Math.max(T, r.bottom + 4);
    });
    /* Q412: while the measure bar stays open its deepest extent is kept: results coming and going (Clear) do not make the figure glide */
    msHold = ms ? Math.max(msHold, ms) : 0;
    return Math.round(Math.max(T, msHold));
  }
  var PROPS = ["left", "top", "width", "height", "right", "bottom"];
  function fitNow(){
    var cv = document.getElementById("view"), b = document.body; if (!cv || !b) return null;
    if (kb.on || kbLikely()) return lastRoom;   /* Q461: the keyboard is up (or the window shrank under a focused field): the figure holds still (no dock, no guard, no glide) */
    if (kb.pin && !kbField()) kbUnpin();        /* Q461: the field went (its box closed without a focus event): the canvas is free again */
    try { dock(); } catch (e406){}
    /* the Model-only layout, or Split; never in a workspace mode. Q410: with an image pane docked (CT / MRI or the scan, side by side or
       stacked) the canvas is the part the pane leaves, below the control bar; a pane shown full screen (its own "tabs" layout) is left alone */
    var pane = imgPane(), vw = window.innerWidth, vh = window.innerHeight;
    var can = fitOn() && cv.tagName === "CANVAS" && !b.classList.contains("mode-on") && pane !== "full" &&
      (pane || b.classList.contains("lay-model") || b.classList.contains("lay-split"));
    var rm = can ? room() : null, any = !!(rm && (rm.l || rm.r || rm.t || rm.b || pane));
    lastRoom = rm;
    b.classList.toggle("q482-sheet", !!(rm && (rm.who.some(function(w){ return !/^#qc\b/.test(w); }) || pane) && (vw <= 560 || lowPhone())));      /* Q482: a phone with a sheet open: the "hidden" strip and the first-visit card step aside (layout.css); the name card is no sheet */
    try {                                       /* Q490: with the measure bar open the "hidden" strip stands UNDER it (it lay on the bar's buttons) */
      var msb = document.getElementById("ms-bar"), saTop = "";
      if (b.classList.contains("q482-sheet") && msb && !msb.hidden && msb.getClientRects().length){
        var mr = msb.getBoundingClientRect(); if (mr.left < vw * 0.6 && mr.top < 110 && mr.bottom > 58) saTop = Math.round(mr.bottom + 6) + "px";
      }
      if (saTop !== b.__q490sa){ b.__q490sa = saTop; if (saTop) b.style.setProperty("--q490-sa-top", saTop); else b.style.removeProperty("--q490-sa-top"); }
    } catch (e490){}
    /* Q453: a workspace mode docks the canvas itself (viewer/modes): our fit is dropped WITHOUT the glide back to the full screen. The glide
       ended after the dock, wrote the full-screen box over it and re-sized the engine's buffer to it; the dock then put its box back, so the
       picture was drawn stretched and every click picked the pixel of another place (owner: "I click one area and another is marked") */
    if (b.classList.contains("mode-on")){
      if (tw){ cancelAnimationFrame(tw); tw = 0; cv.style.removeProperty("transform"); cv.style.removeProperty("transform-origin"); }
      if (applied || paneFit){ applied = false; paneFit = false; cv.removeAttribute("data-q393"); }
      lastRect = null;
      try { guard(); } catch (e453){}
      return rm;
    }
    if (!any){
      lastRect = null;
      if (paneFit){ paneFit = false; PROPS.forEach(function(p){ cv.style.removeProperty(p); }); cv.removeAttribute("data-q393"); applied = false; engineResize(); }
      if (applied){
        applied = false; cv.removeAttribute("data-q393");
        tween(cv, [0, 0, window.innerWidth, window.innerHeight], function(){ if (!applied){ PROPS.forEach(function(p){ cv.style.removeProperty(p); }); engineResize(); } });
      }
      try { guard(); } catch (e410){}
      return rm;
    }
    var to = [rm.l, rm.t, rm.vw - rm.l - rm.r, rm.vh - rm.t - rm.b];
    if (pane){
      var P = heldRect(pane);                  /* Q421: a minimized pane keeps its place: the canvas does not grow under it */
      if (P.top > vh * 0.25) to[3] = Math.min(to[3], P.top - to[1]); else to[2] = Math.min(to[2], P.left - to[0]);
    }
    lastRect = {l:to[0], t:to[1], r:to[0] + to[2], b:to[1] + to[3]};
    var sig = to.concat([rm.vw, rm.vh, pane ? 1 : 0]).map(Math.round).join(",");
    if (applied && cv.getAttribute("data-q393") === sig){ try { guard(); } catch (e410b){} return rm; }
    applied = true; cv.setAttribute("data-q393", sig);
    if (pane){
      /* the image tools size the canvas with !important rules: ours are set the same way, at once (the pane itself just appeared) */
      paneFit = true; if (tw){ cancelAnimationFrame(tw); tw = 0; cv.style.removeProperty("transform"); }
      ["left", "top", "width", "height"].forEach(function(p, i){ cv.style.setProperty(p, Math.round(to[i]) + "px", "important"); });
      cv.style.setProperty("right", "auto", "important"); cv.style.setProperty("bottom", "auto", "important"); engineResize();
    } else {
      if (paneFit){ paneFit = false; PROPS.forEach(function(p){ cv.style.removeProperty(p); }); }
      tween(cv, to);      /* Q406: gradually, not in one jump */
    }
    try { guard(); } catch (e410c){}
    return rm;
  }
  var lastRect = null, paneFit = false;
  /* ---- Q410, owner (2026-12-03): "it is enough that I open ONE menu and it covers more than half of the screen ... define an area in which
     the figure is seen, and it will certainly not be covered by menus. If needed the screen will scroll, the window will scroll, but the
     figure can always be seen." The FIGURE WINDOW is that area:
       - wide screens (desktop, tablet held sideways, phone held sideways): the part of the canvas below the control bar, narrowed to the
         middle of the free canvas but never under 60 % of the screen's width (the margins at its sides take the small boxes);
       - narrow upright screens (phone, tablet in portrait): the band from under the control bar down to 60 % of the height (the boxes are
         bottom sheets under it); the "More room" handle lowers that line only while its box is open, on an explicit tap.
     It is published as CSS custom properties on <html> (--q410-fw-l/-t/-r/-b and --q410-band, the height left under it) and enforced by
     guard(): after every open / close / resize, any visible box, menu, popup, toast or pane that reaches into the window is moved into
     the margin (wide: to the side its middle is on; where the side margin is too narrow the box becomes a docked box and the canvas moves
     aside -- data-q410-room; narrow: into the band under the window) and capped to it, its content scrolling inside. Boxes the user dragged
     are clamped by NMSKMove through keepOut(). Workspace modes (mode-on) lay themselves out and are not touched. */
  var ALLOW = /^(view|q301-bar|q406-tabs|q406-grow|qi-corner|q339-orient|img-root|us-root|img-tab3d|us-tab3d|boot|lab-layer|mode-switch|us-hdl|abbr-pop|pose-banner|nmsk-keys)$/;   /* Q477: pose-banner, the one-line "the pose is changed: Reset / Open" strip -- it appears with the first turn of a joint, and on a phone the guard docked it in the bottom band, so the canvas shrank from 844 to 502 px DURING the drag: the ring moved away under the finger, the chip row jumped to mid-figure and the turn was let go there (q384 touch checks) */   /* Q412: abbr-pop, the one-line tooltip of a label's abbreviation (it follows the label, goes by itself) */      /* mode-switch: the workspace chooser shown before the page starts; us-hdl: the
     probe's rotate / tilt pad, a handle drawn beside the probe tip on the model (like the pose rings), not a menu */
  var GUARD = ["#q301-sheet", ".qc", "#q8-float", "#qc-palmenu", "#qc-addmenu", "#qc-relmenu", "#nm-menu", "#ss-panel", "#hist-msg", "#nmsk-clinical-toast", "#q303-note"];
  var fwNow = null;
  function figureWindow(){
    var vw = window.innerWidth, vh = window.innerHeight, b = document.body;
    if (b.classList.contains("mode-on") || imgPane() === "full") return null;
    var c = freeRect(), T = Math.max(c.t, topInset()), fw;
    if (sheetMode()){
      var g = growLine();
      /* the free canvas below the bar, never ending above the guaranteed line (60 % of the height, or a grown sheet's top) */
      fw = {l:0, t:T, r:vw, b:Math.round(Math.max(sheetLine(T), fitOn() ? Math.min(c.b, vh) : 0))};
    } else {
      var w = c.r - c.l, gx = Math.max(0, (w - vw * 0.6) / 2);
      fw = {l:Math.round(c.l + gx), t:T, r:Math.round(c.r - gx), b:Math.round(c.b - 4)};
    }
    return fw;
  }
  /* the free canvas as it is about to be (worked out now from the boxes on the screen, not the last fit: a box that just opened counts) */
  function freeRect(){
    var vw = window.innerWidth, vh = window.innerHeight;
    if (!fitOn()) return {l:0, t:topInset(), r:vw, b:vh};
    var rm = room(), c = {l:rm.l, t:rm.t, r:vw - rm.r, b:vh - rm.b}, pane = imgPane();
    if (pane && pane !== "full"){ var P = heldRect(pane); if (P.top > vh * 0.25) c.b = Math.min(c.b, P.top); else c.r = Math.min(c.r, P.left); }
    return c;
  }
  /* narrow upright screens: the line the bottom band starts at -- 60 % of the height, or a grown sheet's top (the figure keeping >= 20 %) */
  /* Q482: a phone: 60 % UNDER the bar, as placeLine: the canvas runs down to the sheet instead of ending 60 px above it */
  function sheetLine(T){ var g = growLine(), vh = window.innerHeight; return Math.round(g != null ? Math.max(g, (T || 0) + vh * 0.2) : vh * 0.6 + (window.innerWidth <= 560 ? Math.max(0, (T || 0) - 4) : 0)); }
  /* where the guard puts a box it moves into the band: on a phone 60 % of the height UNDER the bar is left free (Q406's phone rule) */
  function placeLine(T){ var vh = window.innerHeight, L = sheetLine(T); return window.innerWidth <= 560 && growLine() == null ? Math.round(Math.max(L, (T || 0) - 4 + vh * 0.6)) : L; }
  /* the top of a grown bottom sheet ("More room"), or null */
  function growLine(){
    var g = document.querySelector("[data-q406-g]"); if (!g || !openEl(g) || g.classList.contains("q406-fold")) return null;
    return Math.round(g.getBoundingClientRect().top - 4);
  }
  function publish(fw){
    var s = document.documentElement.style, vh = window.innerHeight;
    if (!fw){ ["l", "t", "r", "b"].forEach(function(k){ s.removeProperty("--q410-fw-" + k); }); s.removeProperty("--q410-band"); s.removeProperty("--q410-line"); return; }
    s.setProperty("--q410-fw-l", fw.l + "px"); s.setProperty("--q410-fw-t", fw.t + "px"); s.setProperty("--q410-fw-r", fw.r + "px"); s.setProperty("--q410-fw-b", fw.b + "px");
    /* Q413: narrow upright screens: the band's top and height (layout.css holds the band boxes there with a stylesheet !important, which
       a box's own code writing style.top / style.maxHeight cannot undo -- the info drawer did, and ran off the screen) */
    var line = sheetMode() ? placeLine(fw.t) : vh - 12;
    if (sheetMode()) s.setProperty("--q410-line", (line + 4) + "px"); else s.removeProperty("--q410-line");
    s.setProperty("--q410-band", Math.max(120, vh - line - 12) + "px");
  }
  function hits(r, fw, m){ m = m || 4; return Math.min(r.right, fw.r) - Math.max(r.left, fw.l) > m && Math.min(r.bottom, fw.b) - Math.max(r.top, fw.t) > m; }
  function opaque(e, s){
    var bg = s.backgroundColor || "", m = bg.match(/rgba?\(([^)]+)\)/), a = 0;
    if (m){ var p = m[1].split(","); a = p.length > 3 ? +p[3] : 1; } else if (/^color\(/.test(bg)) a = 1;
    return a >= 0.3 || (s.backdropFilter && s.backdropFilter !== "none");
  }
  /* what the guard looks at: the known boxes, plus any other fixed box laid straight on the page (a dialog, toast or popup added later) */
  function guarded(){
    var out = [], seen = [];
    function add(e){ if (e && seen.indexOf(e) < 0){ seen.push(e); out.push(e); } }
    FOLD.forEach(function(f){ add(document.querySelector(f[0])); });
    GUARD.forEach(function(s){ add(document.querySelector(s)); });
    Array.prototype.forEach.call(document.body.children, function(e){
      if (seen.indexOf(e) >= 0 || ALLOW.test(e.id || "") || (e.id === "nmsk-tour" && (sheetMode() || lowPhone())) || e.tagName === "CANVAS" || e.tagName === "SCRIPT" || e.tagName === "STYLE") return;
      if (e.querySelector && (e.querySelector("#sa-all") || e.querySelector("canvas") || e.classList.contains("q3-ch"))) return;   /* the thin "what is hidden" bar; panes that draw */
      var s = getComputedStyle(e); if (s.position !== "fixed" && s.position !== "absolute") return;
      if (!opaque(e, s)) return;
      add(e);
    });
    return out;
  }
  var SETP = ["left", "right", "top", "bottom", "max-height", "max-width", "overflow-y", "overflow-x"];
  function unset(e){
    if (!e.hasAttribute("data-q410")) return;
    SETP.forEach(function(p){ if (e.style.getPropertyPriority(p) === "important") e.style.removeProperty(p); });
    e.removeAttribute("data-q410"); e.removeAttribute("data-q410-room"); e.__q410p = [];
  }
  function setI(e, p, v){ e.style.setProperty(p, v, "important"); e.setAttribute("data-q410", "1"); if (!e.__q410p) e.__q410p = []; if (e.__q410p.indexOf(p) < 0) e.__q410p.push(p); }
  function visibleBox(e){
    if (!e || e.hidden || !e.isConnected) return false;
    var s = getComputedStyle(e); if (s.display === "none" || s.visibility === "hidden" || +s.opacity < 0.05) return false;
    var r = e.getBoundingClientRect(), vw = window.innerWidth, vh = window.innerHeight;
    return r.width >= 24 && r.height >= 20 && r.right > 0 && r.bottom > 0 && r.left < vw && r.top < vh;
  }
  function userSized(e){
    if (e.classList && e.classList.contains("q386-s")) return true;      /* Q414: Q386 marks a box shown at its user size */
    var R = window.NMSKResize, M = window.NMSKMove; if (!R || !R.size || !M || !M.keys || !M.box) return false;
    try { return M.keys().some(function(k){ var b = M.box(k); if (!b || !R.size(k)) return false; var x = typeof b.el === "function" ? b.el() : document.getElementById(b.el); return x === e; }); } catch (err){ return false; }
  }
  function dragged(e){ return !!(e.style.translate && e.style.translate !== "none" && e.style.translate !== "0px"); }
  var guarding = false, fitAfter = false, inRefit = false, lastGuard = {moved:[], room:[], over:[]}, mo = null, ro = null, moT = 0;
  function guard(){
    if (guarding || kb.on) return lastGuard; guarding = true;
    try {
      var fw = figureWindow(); fwNow = fw; publish(fw);
      /* what a box must stay out of: the window; on a narrow upright screen only down to the guaranteed line (a sheet already under it stays) */
      var hw = fw && sheetMode() ? {l:fw.l, t:fw.t, r:fw.r, b:Math.min(fw.b, sheetLine(fw.t))} : fw;
      var moved = [], roomed = [], over = [], fresh = false;
      var list = guarded(), vw = window.innerWidth, vh = window.innerHeight, sheet = sheetMode();
      list.forEach(function(e){
        if (!visibleBox(e)){
          /* closed (not merely folded to a tab or parked off the screen): our settings go with it */
          if (e && e.hasAttribute && e.hasAttribute("data-q410") && (!e.isConnected || e.hidden || getComputedStyle(e).display === "none")) unset(e);
          return;
        }
        if (!fw){ unset(e); return; }
        /* docked by us: stays docked until it closes or the window changes -- unless its own code has placed it again (a style.top / left
           written by the box's own code replaces ours), then it is worked out again */
        if (e.getAttribute("data-q410-room")){
          var rs = e.getBoundingClientRect(), mine = (e.__q410p || []).every(function(p){ return e.style.getPropertyPriority(p) === "important"; });
          if (mine && !hits(rs, hw) && rs.bottom <= vh + 1 && rs.left >= -1 && rs.right <= vw + 1){ roomed.push("#" + (e.id || e.className)); return; }
          e.removeAttribute("data-q410-room");
        }
        if (dragged(e)) return;                                       /* NMSKMove clamps a dragged box itself (keepOut) */
        /* wide screens: a box the user sized with its grip (Q386) is an explicit request -- the guard leaves it alone. (Q412: Q406's
           docked boxes are guarded again -- a box across the middle of a sideways phone, the structure box, were left in the window) */
        /* Q414 (owner's call, option C): on wide screens the name card is left where its own code puts it -- never narrowed, moved or
           docked: narrowing broke its Q386 grip resize, docking made the figure jump. It sits in its corner beside the figure. */
        if (!sheet && (userSized(e) || e.classList.contains("qc"))){ unset(e); return; }
        if (e.hasAttribute("data-q406-g")){ unset(e); return; }      /* grown on purpose ("More room"): the window gives way while it is open */
        /* measure where the page itself puts the box: our own settings off for the measurement (same task, nothing is painted between) */
        var had = e.hasAttribute("data-q410"), keep = {};
        if (had){ SETP.forEach(function(p){ if (e.style.getPropertyPriority(p) === "important"){ keep[p] = e.style.getPropertyValue(p); e.style.removeProperty(p); } }); }
        e.__q410p = [];
        var r = e.getBoundingClientRect();
        if (!hits(r, hw)){
          if (had){ e.removeAttribute("data-q410"); e.removeAttribute("data-q410-room"); }
          /* narrow upright screens: a box already under the line but over the canvas (a small box in a bottom corner) makes the canvas end
             above it, so the figure is not drawn under it */
          if (sheet && hits(r, fw) && r.top >= hw.b - 2){ e.setAttribute("data-q410", "1"); e.setAttribute("data-q410-room", "b"); e.__q410p = []; fitAfter = true; }
          return;
        }
        var cs = getComputedStyle(e), id = "#" + (e.id || e.className);
        if (sheet){
          /* into the band under the window, capped to it, scrolling inside */
          /* Q412: at the top of the band, always the same place (a box whose height changes -- the name card with another name, or More
             opened -- keeps its top-left corner; it scrolls inside if it is taller than the band) */
          var line = placeLine(fw.t), band = Math.max(120, vh - line - 12), top = line + 4;
          setI(e, "max-height", band + "px"); setI(e, "overflow-y", "auto");
          if (r.width > vw - 8){ setI(e, "max-width", (vw - 16) + "px"); }
          var t0 = parseFloat(cs.top); if (!isFinite(t0)) t0 = r.top;
          setI(e, "top", Math.round(t0 + (top - r.top)) + "px"); setI(e, "bottom", "auto");
          /* its height can change once it no longer hangs from both edges: measured again, it ends 8 px above the bottom */
          var r3 = e.getBoundingClientRect();
          if (r3.bottom > vh - 8) setI(e, "top", Math.round(t0 + (top - r.top) + Math.max(line + 4 - r3.top, vh - 8 - r3.bottom)) + "px");
          /* and inside the screen's width (a place worked out for another window size can leave it past the edge) */
          var r4 = e.getBoundingClientRect();
          if (r4.left < 8 || r4.right > vw - 8){ var lx = parseFloat(cs.left); if (!isFinite(lx)) lx = r4.left;
            setI(e, "left", Math.round(lx + (Math.max(8, Math.min(vw - 8 - r4.width, r4.left)) - r4.left)) + "px"); setI(e, "right", "auto"); }
          e.setAttribute("data-q410-room", "b"); fresh = true; moved.push(id);
        } else {
          /* to the side its middle is on; if that margin is too narrow, it becomes a docked box (the canvas moves aside, data-q410-room) */
          /* (Q412) a strip along the bottom edge (the expansion strip) is not docked any more: it goes to a margin like any short box, so
             selecting a structure never moves or rescales the figure */
          var mL = fw.l - 12, mR = vw - fw.r - 12, w = r.width, l0 = parseFloat(cs.left); if (!isFinite(l0)) l0 = r.left;
          var left = (r.left + r.right) / 2 < (fw.l + fw.r) / 2, x;
          if (w > (left ? mL : mR) && w <= (left ? mR : mL)) left = !left;        /* it fits the other margin only: it goes there */
          else if (w <= mL && w <= mR){
            /* it fits either margin: the one where it lies over fewer of the boxes already there (a strip must not cover a panel's corner) */
            var cov = function(x0){ var a = 0; list.forEach(function(o){ if (o === e || !visibleBox(o)) return; var q = o.getBoundingClientRect();
              var ww = Math.min(x0 + w, q.right) - Math.max(x0, q.left), hh = Math.min(r.bottom, q.bottom) - Math.max(r.top, q.top); if (ww > 0 && hh > 0) a += ww * hh; }); return a; };
            var cl = cov(Math.max(8, fw.l - 4 - w)), cr = cov(Math.min(vw - 8 - w, fw.r + 4));
            if (cl !== cr) left = cl < cr;
          }
          var marg = left ? mL : mR;
          if (w <= marg) x = left ? Math.max(8, fw.l - 4 - w) : Math.min(vw - 8 - w, fw.r + 4);
          else if (r.height < vh * 0.18){
            /* a notice or a short menu too wide for either margin: narrowed to the wider margin, its text wraps */
            left = mL >= mR; marg = Math.max(120, left ? mL : mR);
            setI(e, "max-width", Math.round(marg) + "px"); x = left ? 8 : vw - 8 - Math.min(w, marg);
          } else {
            /* no margin at all (the free canvas is at its 60 % floor's edge or a narrow window): a docked box -- the canvas moves aside */
            x = left ? 8 : vw - 8 - Math.min(w, vw * 0.4 - 14);
            if (w > vw * 0.4 - 14) setI(e, "max-width", Math.round(vw * 0.4 - 14) + "px");
            e.setAttribute("data-q410-room", left ? "l" : "r"); roomed.push(id); fresh = true;
          }
          /* Q414: only where it has to move: a box already at its place (the name card narrowed in its own corner) keeps its own left, so
             nothing jumps when the guard lets go of it (a grip resize, Q386, holds the corner from the box's own place) */
          if (Math.abs(x - r.left) > 0.5){ setI(e, "left", Math.round(l0 + (x - r.left)) + "px"); setI(e, "right", "auto"); }
          /* in its margin it does not lie over another box there if a free height exists (bottom first, then upwards) */
          if (!e.getAttribute("data-q410-room") && r.height < vh * 0.5){
            var rr6 = e.getBoundingClientRect(), others = list.filter(function(o){ return o !== e && visibleBox(o) && !o.contains(e) && !e.contains(o); }).map(function(o){ return o.getBoundingClientRect(); });
            var over6 = function(y){ return others.some(function(q){ return Math.min(rr6.right, q.right) - Math.max(rr6.left, q.left) > 2 && Math.min(y + rr6.height, q.bottom) - Math.max(y, q.top) > 2; }); };
            if (over6(rr6.top)){
              var t6 = parseFloat(cs.top), placed6 = false; if (!isFinite(t6)) t6 = r.top;
              for (var y6 = vh - 8 - rr6.height; y6 >= fw.t; y6 -= 16){ if (!over6(y6)){ setI(e, "top", Math.round(t6 + (y6 - rr6.top)) + "px"); setI(e, "bottom", "auto"); placed6 = true; break; } }
              /* Q412: no free height (a panel fills the margin): it lies over that panel's lower part but never over its lower-right corner,
                 where the panel's resize grip is (Q386) */
              if (!placed6) others.forEach(function(q){
                if (Math.min(rr6.right, q.right) - Math.max(rr6.left, q.left) > 2 && rr6.right > q.right - 44 && rr6.bottom > q.bottom - 44 && rr6.top < q.bottom){
                  var y7 = Math.max(fw.t, q.bottom - 48 - rr6.height); setI(e, "top", Math.round(t6 + (y7 - rr6.top)) + "px"); setI(e, "bottom", "auto"); }
              });
            }
          }
          /* a box that cannot shrink to its margin (content of a fixed width) is still kept on the screen */
          var r5 = e.getBoundingClientRect();
          if (r5.right > vw - 4 || r5.left < 4) setI(e, "left", Math.round(l0 + (x - r.left) + (r5.right > vw - 4 ? vw - 8 - r5.right : 8 - r5.left)) + "px");
          var top2 = Math.max(r.top, 8), mh = vh - 8 - top2;
          if (r.bottom > vh - 4){ setI(e, "max-height", Math.max(120, mh) + "px"); setI(e, "overflow-y", "auto"); }
          moved.push(id);
        }
        var r2 = e.getBoundingClientRect(); if (hits(r2, hw, 6) && !e.getAttribute("data-q410-room")) over.push(id);
      });
      try { if (fw) underBar(list, fw); stripAside(list, fw); topRow(); } catch (e542){}
      lastGuard = {fw:fw, moved:moved, room:roomed, over:over, sheet:sheet};
      /* a guarded box that its own code re-places later (a resize, a new open) is checked again at once, not at the next poll */
      if (window.MutationObserver){
        if (!mo) mo = new MutationObserver(function(){ if (!guarding && !moT) moT = requestAnimationFrame(function(){ moT = 0; guard(); }); });
        /* Q412: a box that grows from inside (More opened in the name card) changes no attribute of its own: its size is watched too */
        if (!ro && window.ResizeObserver) ro = new ResizeObserver(function(){ if (!guarding && !moT) moT = requestAnimationFrame(function(){ moT = 0; guard(); }); });
        list.forEach(function(e){ if (e && !e.__q410mo){ e.__q410mo = true; mo.observe(e, {attributes:true, attributeFilter:["style", "class", "hidden"]}); if (ro) ro.observe(e); } });
        mo.takeRecords();                                   /* our own changes of this pass are not a new event */
      }
      if (fresh) fitAfter = true;      /* a box newly docked by us: the canvas makes room for it (just below, once this pass is over) */
    } finally { guarding = false; }
    if (fitAfter){ fitAfter = false; if (!inRefit){ inRefit = true; try { fitNow(); } catch (eF){} inRefit = false; } else fitSoon(); }
    return lastGuard;
  }
  function cross(a, b, m){ m = m || 2; return Math.min(a.right, b.right) - Math.max(a.left, b.left) > m && Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) > m; }
  /* Q542: a side box never lies on (or under) the control bar. The boxes start at a fixed top, the bar has two rows or, with something
     marked, three: on a 1180 px tablet the selection box's handle was under it and the Muscles & nerves window covered Settings */
  function underBar(list, fw){
    if (sheetMode() || lowPhone()) return;
    var bar = document.querySelector("#q301-bar"), vh = window.innerHeight; if (!shownEl(bar)) return;
    var b = bar.getBoundingClientRect(); if (b.top > 60 || b.height > vh * 0.3) return;
    list.forEach(function(e){
      if (!visibleBox(e) || dragged(e) || userSized(e) || e.id === "nm-menu") return;
      var r = e.getBoundingClientRect(); if (r.height < vh * 0.3 || !cross(r, b)) return;
      var t = parseFloat(getComputedStyle(e).top); if (!isFinite(t)) t = r.top;
      setI(e, "top", Math.round(t + b.bottom + 6 - r.top) + "px"); setI(e, "bottom", "auto"); setI(e, "max-height", Math.round(vh - b.bottom - 14) + "px");
    });
  }
  /* Q542: on a touch tablet the strip of related structures (shown once the name card is closed) lay ON the panel opened after it: over the pose
     sliders, the choices of Muscles & nerves, the selection box. It steps aside while such a box is there; the name card carries the same buttons */
  function stripAside(list, fw){
    ["q8-float", "nmsk-hint"].forEach(function(k){      /* the hint lay on the Muscles & nerves window the same way */
      var s = document.getElementById(k); if (!s) return;
      s.classList.remove("q542-aside"); if (!coarse() || window.innerWidth <= 560 || lowPhone() || !visibleBox(s)) return;
      var r = s.getBoundingClientRect();
      if (!fw || list.concat([document.getElementById("nm-mxa")]).some(function(e){ return e && e !== s && !/^(nmsk-tour|nmsk-hint|q8-float)$/.test(e.id) && !e.contains(s) && visibleBox(e) && cross(r, e.getBoundingClientRect()); })) s.classList.add("q542-aside");
    });
  }
  /* Q542: the top-right row (Variants) lies under the two-row control bar on every window about 561-1150 px wide: it could be neither seen nor
     pressed there. It stands beside the "i" button then, in the corner of the free canvas, and follows it */
  function topRow(){
    var t = document.getElementById("topright"), bar = document.getElementById("q301-bar"), cv = document.getElementById("view"), vw = window.innerWidth; if (!t || !bar || !cv) return;
    ["top", "right"].forEach(function(p){ if (t.style.getPropertyPriority(p) === "important") t.style.removeProperty(p); });
    if (vw <= 560 || lowPhone() || !shownEl(bar) || !shownEl(t)) return;
    /* offsetLeft / offsetTop: its own place, without the offset of a drag */
    var b = bar.getBoundingClientRect(), o = {left:t.offsetLeft, top:t.offsetTop, right:t.offsetLeft + t.offsetWidth, bottom:t.offsetTop + t.offsetHeight};
    if (!cross(o, b)) return;
    var c = cv.getBoundingClientRect(), i = document.getElementById("qi-corner"), w = shownEl(i) ? i.offsetWidth + 14 : 8;
    t.style.setProperty("top", Math.round(Math.max(c.top, b.bottom) + 8) + "px", "important");
    t.style.setProperty("right", Math.round(vw - Math.min(vw, c.right) + w) + "px", "important");
  }
  /* for NMSKMove: where a box the user dragged may go -- the offset is changed only as much as keeps it out of the figure window */
  function keepOut(e, r, dx, dy){
    var fw = fwNow || figureWindow(); if (!fw || !r) return [dx, dy];
    var vw = window.innerWidth, vh = window.innerHeight;
    var q = {left:r.left + dx, right:r.right + dx, top:r.top + dy, bottom:r.bottom + dy};
    if (sheetMode()){
      /* Q416: down into the band under the guaranteed line (not under the canvas: with the band empty the canvas reaches the screen's
         bottom, and the box was pushed past it), and never past the screen's bottom */
      var L4 = placeLine(fw.t) + 4, hw = {l:fw.l, t:fw.t, r:fw.r, b:Math.min(fw.b, sheetLine(fw.t))};
      if (!hits(q, hw)) return [dx, dy];
      return [dx, dy + (Math.max(L4, Math.min(q.top, vh - 8 - r.height)) - q.top)];
    }
    if (!hits(q, fw)) return [dx, dy];
    var w = r.width, toL = q.right - (fw.l - 4), toR = (fw.r + 4) - q.left;   /* how far it must travel to clear the window either way */
    var canL = fw.l - 4 - w >= 8, canR = fw.r + 4 + w <= vw - 8;
    if (canL && (!canR || toL <= toR)) return [dx - toL, dy];
    if (canR) return [dx + toR, dy];
    return [(q.left + q.right) / 2 < vw / 2 ? 8 - r.left : vw - 8 - r.right, dy];   /* too wide for a margin: against the nearer edge */
  }
  /* Q410: the docked image pane, if any: null, the pane element (side by side / stacked), or "full" (it covers the screen: its tabs layout) */
  function imgPane(){
    var b = document.body; if (!b.classList.contains("nmsk-img") && !b.classList.contains("nmsk-us")) return null;
    var e = null; ["#img-root", "#us-root"].forEach(function(s){ var x = document.querySelector(s); if (!e && openEl(x)) e = x; });
    if (!e) return null;
    var r = e.getBoundingClientRect(), vw = window.innerWidth, vh = window.innerHeight;
    if (r.width > vw * 0.9 && r.height > vh * 0.9) return "full";
    return e;
  }
  /* the engine is told directly: a window "resize" event would also make every box re-place and re-size itself (Q386 / Q305) */
  function engineResize(){
    var M = window.NMSKModes;
    if (M && M.resized){ M.resized(); return; }
    try { window.dispatchEvent(new Event("resize")); } catch (e){}
  }
  function fitStart(){
    setInterval(fitNow, 400);
    /* Q410: a new window size or orientation re-flows everything: our placements are dropped and worked out again */
    var reflow = function(){ if (kbLikely()) return; guarded().forEach(function(e){ if (e && e.hasAttribute && e.hasAttribute("data-q410")) unset(e); }); fitSoon(); };
    window.addEventListener("resize", function(){ if (!paneFit || !applied) reflow(); else setTimeout(reflow, 80); });
    window.addEventListener("orientationchange", reflow);
    document.addEventListener("click", function(){ setTimeout(fitNow, 80); setTimeout(fitNow, 400); }, true);
  }
  /* ---- Q393, owner: "the imaging simulations too need less explanatory text, and their options under clear headings, collapsed and
     opening by topic as needed". Two generic helpers the add-on panels call on their own nodes (this public file names none of them):
       accordion(root, {key, wrap:[{title, nodes:[...], id}], sel})  the titled sections of a panel open one at a time; the open one is
         remembered per panel (localStorage, in try / catch); `wrap` first gathers loose rows under a new title; nothing is removed;
       terse(root, sel, max)  a long note becomes an info box (Q483, viewer/infobox/): its row says how the note begins, with the limits it
         states as short badges that are never folded away, and the whole text is one tap away. */
  function accStore(k, v){ try { if (v === undefined) return localStorage.getItem("nmsk.q393.acc." + k); localStorage.setItem("nmsk.q393.acc." + k, v); } catch (e){ return null; } return null; }
  function accordion(root, opt){
    if (!root) return null; opt = opt || {};
    (opt.wrap || []).forEach(function(w){
      var ns = (w.nodes || []).filter(function(n){ return n && n.parentNode; }); if (!ns.length) return;
      var d = document.createElement("details"); d.className = "q393-acc"; if (w.id) d.id = w.id;
      var s = document.createElement("summary"); s.textContent = w.title; d.appendChild(s);
      ns[0].parentNode.insertBefore(d, ns[0]);
      ns.forEach(function(n){ d.appendChild(n); });
    });
    var list = Array.prototype.filter.call(root.querySelectorAll(opt.sel || "details"), function(d){
      var p = d.parentNode; while (p && p !== root){ if (p.tagName === "DETAILS") return false; p = p.parentNode; } return true;   /* top level only */
    });
    function name(d){ return d.id || (d.querySelector("summary") ? d.querySelector("summary").textContent.trim() : ""); }
    list.forEach(function(d){
      d.classList.add("q393-acc"); d.open = false;
      d.addEventListener("toggle", function(){
        if (!d.open) { if (accStore(opt.key || "x") === name(d)) accStore(opt.key || "x", ""); return; }
        list.forEach(function(o){ if (o !== d && o.open) o.open = false; });
        accStore(opt.key || "x", name(d));
      });
    });
    var keep = accStore(opt.key || "x");
    list.forEach(function(d){ if (keep && name(d) === keep) d.open = true; });
    root.classList.add("q393-acc-root");
    return list;
  }
  function terse(root, sel, max){
    if (!root || !window.NMSKInfoBox) return 0; max = max || 110; var n = 0;
    Array.prototype.forEach.call(root.querySelectorAll(sel), function(p){
      if (p.id || p.closest(".ibx") || (p.textContent || "").replace(/\s+/g, " ").trim().length <= max) return;      /* a live message (it has an id) is never folded */
      NMSKInfoBox.wrap(p, {key:"note", desk:0}); n++;
    });
    return n;
  }
  /* ---- Q406, owner (2026-11-30): "the large part of the screen must always stay with the figure, including when menus open, unless I
     asked to open a scroll / large panel, and even then do it gradually and at the side". A budget on what the side boxes take:
       - desktop: the boxes docked at the left and right edges together take at most 40 % of the width (the figure keeps >= 60 %). When a
         box opens past that budget, the boxes opened BEFORE it fold to a small tab at their edge (nothing is closed, nothing is lost); a
         tap on the tab (or on the box's own button) brings it back, and the others fold instead. A box brought back that way is the
         owner's explicit request and stays even past the budget. While an image pane is docked at the right (the split screen) that
         pane holds the budget, so the other boxes open folded unless asked for.
       - folding hides a box with visibility (its own open / closed state is untouched: closing it from its button still closes it).
     The canvas moves into the free part gradually (about a third of a second, eased), not in one jump. */
  var FOLD = [["#pose-panel", "Pose", "qg-pose btn-pose"], ["#lab-panel", "Labels", "qg-labels t-labels"], ["#lab-legend", "Abbreviations", "lab-legend-btn"],
    ["#q382-panel", "Settings", "q382-settings q382-gear qg-settings"], ["#needle-panel", "Needle", "t-needle"], ["#cut-panel", "Cut", "t-cut"],
    ["#q301-info", "Info", ""], ["#xsp-panel", "Slices", "t-slices"], ["#ref-root", "Reference image", ""], ["#info", "Structure", ""], ["#ss-panel", "Selection", ""], [".qc", "Name card", "", "sheet"],
    ["#nm-att", "מוצא ואחיזה", "", "sheet"], ["#nm-lib", "ספריית זיכרון", "", "sheet"], ["#ln-panel", "Learn", "t-learn"]];   /* Q463: Learn takes its turn too -- opened over the selection box, one of the two folds to its tab, never one under the other */   /* Q461: on a phone the attachments and library windows opened ON the name card (both bottom sheets, the card's buttons out of reach): one at a time, like the others */   /* Q410: the name card takes its turn with the other boxes on narrow screens (phone, upright tablet, sideways phone) */
  var SPLIT = ["#img-root", "#us-root"], BUDGET = 0.4;
  var qcLast = "", opened = {}, folded = {}, asked = {}, byHand = {}, hadSplit = false, pressed = {}, tabs = null, dockSig = "", sheetAt = 0;
  function openEl(e){ if (!e || e.hidden) return false; var s = getComputedStyle(e); return s.display !== "none" && e.getClientRects().length > 0; }
  function sideOf(r, vw, vh){
    if (r.width < 40 || r.height < vh * 0.18 || r.right < 0 || r.left > vw || r.bottom < 0 || r.top > vh) return null;
    if (r.left < vw * 0.3 && r.right > vw * 0.7) return null;
    return (r.left + r.right) / 2 < vw / 2 ? {s:"l", w:r.right + 6} : {s:"r", w:vw - r.left + 6};
  }
  function used(list, vw, vh){
    var L = 0, R = 0;
    list.forEach(function(e){ var x = sideOf(heldRect(e), vw, vh); if (!x) return; if (x.s === "l") L = Math.max(L, x.w); else R = Math.max(R, x.w); });
    return L + R;
  }
  function dock(){
    var vw = window.innerWidth, vh = window.innerHeight, now = Date.now();
    if (document.body.classList.contains("mode-on")){ unfoldAll(); growHandle(); return; }
    var phone = sheetMode();
    var live = [], split = SPLIT.map(function(s){ return document.querySelector(s); }).filter(openEl);
    /* an image pane docking now (the split screen) takes the budget: what was asked for before it gives way; boxes the split screen
       opens by itself (its automatic cut) open folded */
    if (split.length && !hadSplit){ asked = {}; byHand = {}; }
    hadSplit = split.length > 0;
    /* Q410: the name card showing a new structure is a new request (it was opened again by a tap on the model) */
    var qcNow = ""; try { qcNow = window.NMSKQuick && NMSKQuick.current ? String(NMSKQuick.current() || "") : ""; } catch (eq){}
    if (qcNow && qcNow !== qcLast && opened[".qc"]){ delete opened[".qc"]; if (folded[".qc"]){ var qce = document.querySelector(".qc"); if (qce) qce.classList.remove("q406-fold"); delete folded[".qc"]; } }
    qcLast = qcNow;
    FOLD.forEach(function(f){
      var e = document.querySelector(f[0]);
      /* Q542: More... takes the structure box INTO the name card. Counted as a box of its own it was the newest one, so on a phone and an
         upright tablet it folded the card that holds it: More... made the card, its details and Fade out vanish into a tab */
      if (f[0] === "#info" && e && e.closest(".qc")) e = null;
      if (f[3] === "sheet" && !phone && !(vw <= 900 && vh <= 500)){     /* the card folds on narrow screens only (upright, or a phone held sideways) */ if (folded[f[0]] && e) e.classList.remove("q406-fold"); delete opened[f[0]]; delete folded[f[0]]; return; }
      if (!openEl(e)){ if (folded[f[0]] && e) e.classList.remove("q406-fold"); delete opened[f[0]]; delete folded[f[0]]; delete asked[f[0]]; delete byHand[f[0]]; return; }
      if (!opened[f[0]]){ opened[f[0]] = (pressed[f[0]] && now - pressed[f[0]] < 5000) ? pressed[f[0]] : now; asked = {}; }   /* opened when its button was pressed */      /* a box opening now is the newest request: a box asked for before gives way */
      live.push({f:f, e:e});
    });
    /* Q542: the attachments panel marks the structure it opens on, and the selection box that comes up by itself for that mark folded the
       panel the user had just asked for (upright tablet, phone). While that panel is open the selection box counts as the older of the two,
       unless the user asks for it (its tab, the marked chip) */
    if (opened["#nm-att"] && opened["#ss-panel"] > opened["#nm-att"] && !asked["#ss-panel"]) opened["#ss-panel"] = opened["#nm-att"] - 1;
    /* Q553: the same for the Search sheet where both are bottom sheets. "Select all 14" in the sheet brought the selection box up ON it: the search
       box and the next search's "Select all" were under it, and a tap meant for them took a structure out of the selection. It waits as its tab. */
    if (phone && sheetAt && opened["#ss-panel"] >= sheetAt && !asked["#ss-panel"] && window.NMSKGroups && NMSKGroups.isOpen && NMSKGroups.isOpen() === "mark") opened["#ss-panel"] = sheetAt - 1;
    /* Q410: a box its own code rebuilt or re-styled while folded (the name card re-renders) is folded again */
    live.forEach(function(x){ if (folded[x.f[0]] && !x.e.classList.contains("q406-fold")) x.e.classList.add("q406-fold"); });
    /* who stays: the boxes asked for, then (no split pane) the newest one; the others are candidates, oldest first */
    var shownNow = live.filter(function(x){ return !folded[x.f[0]]; });
    var newest = null; live.forEach(function(x){ if (!newest || opened[x.f[0]] > opened[newest.f[0]]) newest = x; });
    /* Q409: the selection box gives way to a group sheet opened after it (the sheet is the newer request; on a phone both are bottom sheets) */
    var shE = document.querySelector("#q301-sheet"); if (openEl(shE)){ if (!sheetAt) sheetAt = now; } else sheetAt = 0;
    /* Q553: so does the name card where both are bottom sheets: Search pressed with a card open came up under it, the box out of reach */
    var keep = function(x){ if ((x.f[0] === "#ss-panel" || (phone && x.f[0] === ".qc")) && sheetAt && sheetAt > opened[x.f[0]] && !asked[x.f[0]]) return false;
      return asked[x.f[0]] || (x === newest && (!split.length || byHand[x.f[0]])); };
    /* a folded box comes back by itself when there is room for it again */
    /* Q441: "room" counts the open group sheet, as the folding below does (others()), and on a phone only a box that would be kept comes
       back. Before, a box folded FOR the sheet (the selection box once Search opens over a selection) was unfolded here and folded again
       a few lines below on every pass (2.5 times a second: 25-27 class flips in 5 s measured), each flip waking the figure-window guard. */
    var sheetEls = ["#q301-sheet"].map(function(s){ return document.querySelector(s); }).filter(shownEl);
    live.filter(function(x){ return folded[x.f[0]]; }).sort(function(a, b){ return opened[b.f[0]] - opened[a.f[0]]; }).forEach(function(x){
      var k = keep(x); if (phone && !k) return;
      var trial = split.concat(shownNow.map(function(y){ return y.e; })).concat(k ? [] : sheetEls).concat([x.e]), a = x.e.getBoundingClientRect();
      /* ... and only where it would not lie under another box (geometry is the same folded or not: folding only hides it) */
      var clear = !shownNow.some(function(y){ var c = y.e.getBoundingClientRect(), w = Math.min(a.right, c.right) - Math.max(a.left, c.left), h = Math.min(a.bottom, c.bottom) - Math.max(a.top, c.top);
        return w > 0 && h > 0 && w * h > 0.3 * Math.min(a.width * a.height, c.width * c.height); });
      if (phone ? !shownNow.length : (clear && used(trial, vw, vh) <= vw * BUDGET + 2)){ x.e.classList.remove("q406-fold"); delete folded[x.f[0]]; shownNow.push(x); }
    });
    var cand = shownNow.filter(function(x){ return !keep(x); }).sort(function(a, b){ return opened[a.f[0]] - opened[b.f[0]]; });
    var others = function(){ return split.concat(shownNow.map(function(y){ return y.e; })).concat(["#q301-sheet"].map(function(s){ return document.querySelector(s); }).filter(shownEl)); };
    /* phone: one box at a time at the bottom (two sheets there lie on each other); the newest, or the one asked for, stays */
    if (phone){
      cand.forEach(function(x){ x.e.classList.add("q406-fold"); folded[x.f[0]] = true; });
      shownNow = shownNow.filter(function(y){ return cand.indexOf(y) < 0; }); cand = [];
    }
    while (cand.length && used(others(), vw, vh) > vw * BUDGET + 2){
      var x = cand.shift(); x.e.classList.add("q406-fold"); folded[x.f[0]] = true;
      shownNow = shownNow.filter(function(y){ return y !== x; });
    }
    /* a box lying for the most part under another is out of reach anyway: the one underneath (what the screen shows on top decides; a box
       brought back from its tab is never the one folded for another) folds to its tab instead of hiding behind the other */
    for (var i = 0; i < shownNow.length; i++) for (var j = i + 1; j < shownNow.length; j++){
      var x = shownNow[i], y = shownNow[j]; if (folded[x.f[0]] || folded[y.f[0]]) continue;
      var a = x.e.getBoundingClientRect(), c = y.e.getBoundingClientRect();
      var w = Math.min(a.right, c.right) - Math.max(a.left, c.left), h = Math.min(a.bottom, c.bottom) - Math.max(a.top, c.top);
      if (!(w > 0 && h > 0 && w * h > 0.3 * Math.min(a.width * a.height, c.width * c.height))) continue;
      var px = Math.max(a.left, c.left) + w / 2, py = Math.max(a.top, c.top) + h / 2, t = document.elementFromPoint(px, py), under;
      if (asked[x.f[0]] !== asked[y.f[0]]) under = asked[x.f[0]] ? y : x;
      else if (opened[x.f[0]] !== opened[y.f[0]]) under = opened[x.f[0]] < opened[y.f[0]] ? x : y;      /* the older one gives way */
      else if (t && x.e.contains(t)) under = y; else under = x;
      under.e.classList.add("q406-fold"); folded[under.f[0]] = true;
    }
    shownNow = shownNow.filter(function(y){ return !folded[y.f[0]]; });
    paintTabs(live.filter(function(x){ return folded[x.f[0]]; }), vw);
    growHandle();
  }
  /* Q406, phone: the bottom sheet is compact (the figure keeps >= 60 % of the height); a "More room" handle on its top edge grows it in two
     steps (58 % and 76 % of the height, animated), a third tap brings it back. Only shown when the sheet has more to show. */
  var GROW = ["#q301-sheet", "#pose-panel", "#lab-panel", "#lab-legend", "#q382-panel", "#q301-info", "#cut-panel", "#xsp-panel", "#ref-root", "#ss-panel"];
  var grower = null, growFor = null, growAnim = 0;
  function growHandle(){
    var vw = window.innerWidth, vh = window.innerHeight, top = null;
    GROW.forEach(function(sel){
      var e = document.querySelector(sel); if (!e) return;
      if (!openEl(e)){ if (e.hasAttribute("data-q406-g")){ e.removeAttribute("data-q406-g"); e.style.removeProperty("--q406-mh"); } return; }
      if (!sheetMode() || document.body.classList.contains("mode-on") || e.classList.contains("q406-fold")) return;
      var r = e.getBoundingClientRect(); if (r.width < vw * 0.6 || (r.top + r.bottom) / 2 < vh * 0.5) return;
      if (!top || r.top < top.r.top) top = {e:e, r:r};
    });
    var g = top ? +(top.e.getAttribute("data-q406-g") || 0) : 0;
    if (!top || (!g && top.e.scrollHeight <= top.e.clientHeight + 4 && !(top.e.querySelector(".qg-sbody") && top.e.querySelector(".qg-sbody").scrollHeight > top.e.querySelector(".qg-sbody").clientHeight + 4))){
      if (grower) grower.hidden = true; growFor = null; return;
    }
    if (!grower){
      grower = document.createElement("button"); grower.type = "button"; grower.id = "q406-grow"; grower.className = "q406-grow";
      grower.addEventListener("click", function(ev){
        ev.stopPropagation(); if (!growFor) return;
        var e = growFor, n = (+(e.getAttribute("data-q406-g") || 0) + 1) % 3, vh2 = window.innerHeight;
        var from = e.getBoundingClientRect().height, to;
        if (n){ to = Math.round(vh2 * (n === 1 ? 0.58 : 0.76) - 60); }
        else { e.removeAttribute("data-q406-g"); to = e.getBoundingClientRect().height; e.setAttribute("data-q406-g", "2"); }
        e.style.setProperty("--q406-mh", Math.round(from) + "px"); e.setAttribute("data-q406-g", String(n || 2));
        /* gradual: eased over about 0.4 s and never in fewer than 7 steps (a slow frame rate still shows the steps) */
        var t0 = 0, k0 = 0; cancelAnimationFrame(growAnim);
        (function step(ts){
          if (!t0) t0 = ts || 1; k0++;
          var k = Math.min(1, ((ts || t0) - t0) / 400, k0 / 7), q = 1 - Math.pow(1 - k, 3);
          e.style.setProperty("--q406-mh", Math.round(from + (to - from) * q) + "px");
          growHandle(); fitNow();
          if (k < 1) growAnim = requestAnimationFrame(step);
          else if (!n){ e.removeAttribute("data-q406-g"); e.style.removeProperty("--q406-mh"); growHandle(); fitNow(); }
        })(0);
      });
      document.body.appendChild(grower);
    }
    growFor = top.e;
    grower.textContent = g < 2 ? "\u25B4 More room" : "\u25BE Less room";
    grower.title = g < 2 ? "Make this box taller (the figure gives up room, gradually)" : "Back to the compact size";
    grower.style.left = Math.round(top.r.left + 10) + "px"; grower.style.top = Math.floor(top.r.top) - 2 + "px";     /* above the sheet's top-left corner, off the figure's middle */
    grower.hidden = false;
  }
  function unfoldAll(){
    Object.keys(folded).forEach(function(s){ var e = document.querySelector(s); if (e) e.classList.remove("q406-fold"); });
    folded = {}; paintTabs([], window.innerWidth);
  }
  function unfold(sel){
    var e = document.querySelector(sel); if (!e) return;
    asked = {}; asked[sel] = true; opened[sel] = Date.now() + 1;
    e.classList.remove("q406-fold"); delete folded[sel];
    dock(); fitSoon();
  }
  function paintTabs(list, vw){
    var sig = list.map(function(x){ return x.f[0]; }).join(",");
    if (!tabs){
      if (!list.length) return;
      tabs = document.createElement("div"); tabs.id = "q406-tabs"; tabs.className = "q406-tabs"; tabs.setAttribute("role", "toolbar"); tabs.setAttribute("aria-label", "Folded boxes");
      tabs.addEventListener("click", function(ev){ var b = ev.target.closest ? ev.target.closest("button[data-s]") : null; if (b){ ev.stopPropagation(); unfold(b.getAttribute("data-s")); } });
      document.body.appendChild(tabs);
    }
    /* the tabs sit inside the canvas's own rectangle, at its right edge (beside an image pane when one is docked) */
    var cv = document.getElementById("view"), cr = cv ? cv.getBoundingClientRect() : {right:vw};
    tabs.style.right = Math.max(6, Math.round(vw - Math.min(vw, cr.right) + 6)) + "px";
    tabs.hidden = !list.length;
    if (sig === dockSig) return;
    dockSig = sig; tabs.innerHTML = "";
    list.forEach(function(x){
      var b = document.createElement("button"); b.type = "button"; b.className = "q406-tab"; b.setAttribute("data-s", x.f[0]);
      b.textContent = "◂ " + x.f[1]; b.title = "Show " + x.f[1] + " again (folded so the figure keeps the screen)";
      tabs.appendChild(b);
    });
  }
  /* a box's own button while the box is folded: it comes back (its own handler would have closed a box the owner cannot see) */
  document.addEventListener("click", function(ev){
    var t = ev.target && ev.target.closest ? ev.target.closest("button,[role=button]") : null; if (!t || !t.id) return;
    FOLD.forEach(function(f){
      if (!f[2] || (" " + f[2] + " ").indexOf(" " + t.id + " ") < 0) return;
      var fe = document.querySelector(f[0]); pressed[f[0]] = Date.now();
      /* only a real press: a tool pressing the button in code (e.g. the split screen turning its cut off) must do what it asked */
      if (folded[f[0]] && openEl(fe) && ev.isTrusted){ ev.stopPropagation(); ev.preventDefault(); unfold(f[0]); return; }
      if (folded[f[0]]){ if (fe) fe.classList.remove("q406-fold"); delete folded[f[0]]; }      /* closed while folded: the button opens it as usual */
      else if (ev.isTrusted) setTimeout(function(){ var e = document.querySelector(f[0]); if (openEl(e)){ byHand[f[0]] = true; opened[f[0]] = Date.now(); asked = {}; } }, 250);
    });
  }, true);
  var tw = 0, slowFrames = false;
  function rectNow(cv){ var r = cv.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }
  function setRect(cv, a){
    cv.style.setProperty("left", a[0] + "px"); cv.style.setProperty("top", a[1] + "px");
    cv.style.setProperty("width", a[2] + "px"); cv.style.setProperty("height", a[3] + "px");
    cv.style.setProperty("right", "auto"); cv.style.setProperty("bottom", "auto");
  }
  /* the canvas glides to its new place: during the move only a CSS transform changes (the picture already drawn is moved and scaled the
     way the new canvas will show it: same centre, size by the height ratio); the canvas itself is resized ONCE, at the end -- resizing a
     WebGL canvas on every frame reallocates its buffer each time (slow software renderers went black under that) */
  function tween(cv, to, done){
    if (tw) cancelAnimationFrame(tw);
    var from = [cv.offsetLeft, cv.offsetTop, cv.offsetWidth, cv.offsetHeight], t0 = 0, D = 320, n = 0, STEPS = 7;
    /* Q410: a glide that starts while another is under way starts from where the picture IS (the visual rectangle), not from the
       canvas's unchanged box -- it never jumps back (the top inset makes such restarts more frequent) */
    var vr = cv.getBoundingClientRect(), v0 = [vr.left, vr.top, vr.width, vr.height];
    try { if (window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches) D = 0; } catch (e){}
    var ax = from[0] + from[2] / 2, ay = from[1] + from[3] / 2, vx = v0[0] + v0[2] / 2, vy = v0[1] + v0[3] / 2, tx = to[0] + to[2] / 2, ty = to[1] + to[3] / 2;
    /* a device whose frames came slower than ~8 a second last time cannot show a glide: it gets the new place at once (as before Q406) */
    if (slowFrames && !window.__q406GlideAlways){ setRect(cv, to); engineResize(); if (done) done(); return; }
    var last = 0;
    cv.style.setProperty("transform-origin", "50% 50%");
    function step(ts){
      if (!t0) t0 = ts;
      if (last && ts - last > 120) slowFrames = true;
      last = ts;
      /* the slower of time and frame count: on a slow frame rate it still passes through STEPS positions instead of jumping */
      n++; var k = D ? Math.min(1, (ts - t0) / D, n / STEPS) : 1, q = 1 - Math.pow(1 - k, 3);
      if (k < 1){
        var cx = vx + (tx - vx) * q, cy = vy + (ty - vy) * q, hh = v0[3] + (to[3] - v0[3]) * q;
        cv.style.setProperty("transform", "translate(" + (cx - ax).toFixed(1) + "px," + (cy - ay).toFixed(1) + "px) scale(" + (from[3] > 0 ? hh / from[3] : 1).toFixed(4) + ")");
        tw = requestAnimationFrame(step);
      } else {
        tw = 0; setRect(cv, to); cv.style.removeProperty("transform"); cv.style.removeProperty("transform-origin"); engineResize();
        if (done) done();
      }
    }
    tw = requestAnimationFrame(step);
  }
  /* ---- Q461, owner (2026-12-15): "the moment the keyboard opens most of the screen is hidden, which makes search hard". A phone keyboard
     either shrinks only the VISUAL viewport (Chrome Android since 108, iOS Safari: the page under it stays, the keyboard covers its lower
     part) or the whole window (older browsers, a frame its host resizes). Both are read from window.visualViewport against the window's
     height before any text field had the focus. While a text field of a box has the focus and the keyboard is up (>= 80 px):
       - the box holding the field is lifted into the part of the screen the keyboard leaves (its top under the visible top, its height the
         visible height less 12 px, scrolling inside, above every other box), so the field, the result list and the close button are reachable;
       - the figure is NOT re-laid out: the figure fit, the dock and the figure-window guard hold still (their placements stay as they were),
         and on a touch screen the canvas is pinned to its own rectangle from the moment the field takes the focus, so a window that shrinks
         under the keyboard does not resize the 3-D buffer either;
       - when the keyboard goes (or the field loses the focus, or its box closes) the box gets back exactly the inline styles it had, and the
         normal layout pass runs once.
     The pass is driven by visualViewport resize / scroll, focusin / focusout and a light check every 300 ms while the keyboard is up. It
     writes only when a number changed, so it cannot start a layout loop (Q441). */
  var KBP = ["top", "bottom", "left", "right", "max-height", "height", "max-width", "width", "overflow-y", "z-index", "translate", "transform"];
  var kb = {on:false, h:0, box:null, saved:null, base:{}, pin:null, sig:"", t:0};
  function editable(e){
    if (!e || e === document.body || e === document.documentElement) return false;
    if (e.isContentEditable) return true;
    if (e.tagName === "TEXTAREA") return !e.readOnly && !e.disabled;
    if (e.tagName !== "INPUT" || e.readOnly || e.disabled) return false;
    return !/^(checkbox|radio|range|button|submit|reset|color|file|image|hidden)$/i.test(e.type || "text");
  }
  function coarse(){ try { return !!(window.matchMedia && matchMedia("(pointer:coarse)").matches); } catch (e){ return false; } }
  function kbField(){ var a = document.activeElement; return editable(a) && a.getClientRects().length ? a : null; }
  /* the window's height without a keyboard, per width (an orientation change is another width) */
  function kbBase(){ var w = window.innerWidth, h = window.innerHeight; if (!kbField() || !kb.base[w]) kb.base[w] = h; return kb.base[w]; }
  function kbVisible(){
    var vv = window.visualViewport, ih = window.innerHeight;
    if (!vv || !(vv.height > 0) || (vv.scale || 1) > 1.05) return {t:0, h:ih};   /* pinch-zoomed: that is not a keyboard */
    return {t:Math.max(0, vv.offsetTop || 0), h:Math.min(ih, vv.height)};
  }
  /* how much shorter the visible part is than the screen was (the browser may also pan it down to the field: that is not less keyboard) */
  function kbHeight(){ var v = kbVisible(); return Math.max(0, Math.round(kbBase() - v.h)); }
  /* a window that shrank while a text field has the focus is the keyboard, not a new screen size */
  function kbLikely(){ return kb.on || (!!kbField() && window.innerHeight < (kb.base[window.innerWidth] || window.innerHeight) - 80); }
  function kbBoxOf(f){
    for (var e = f.parentElement; e && e !== document.body; e = e.parentElement){
      var p = getComputedStyle(e).position; if (p === "fixed") return e;
    }
    return null;
  }
  function saveStyle(e, props){ var o = {}; props.forEach(function(p){ o[p] = [e.style.getPropertyValue(p), e.style.getPropertyPriority(p)]; }); return o; }
  function putStyle(e, o){ Object.keys(o).forEach(function(p){ if (o[p][0]) e.style.setProperty(p, o[p][0], o[p][1]); else e.style.removeProperty(p); }); }
  /* touch screens: from the focus on, the canvas keeps its rectangle in inline pixels (a window shrinking under the keyboard would
     otherwise shrink the canvas and the engine would re-allocate and re-centre the picture) */
  var PINP = ["left", "top", "width", "height", "right", "bottom"];
  function kbPin(){
    var cv = document.getElementById("view"); if (!cv || kb.pin || !coarse()) return;
    var r = cv.getBoundingClientRect(); if (r.width < 10 || r.height < 10 || tw) return;
    var pr = cv.style.getPropertyPriority("height") || "";
    var vals = {left:cv.offsetLeft + "px", top:cv.offsetTop + "px", width:cv.offsetWidth + "px", height:cv.offsetHeight + "px", right:"auto", bottom:"auto"};
    kb.pin = {saved:saveStyle(cv, PINP), vals:vals, pr:pr};
    PINP.forEach(function(p){ cv.style.setProperty(p, vals[p], pr); });
  }
  function kbUnpin(){
    var cv = document.getElementById("view"), P = kb.pin; kb.pin = null; if (!cv || !P) return;
    /* only if nobody placed the canvas since (the figure fit may have glided it before the keyboard came up): then ours are given back */
    var mine = PINP.every(function(p){ return cv.style.getPropertyValue(p) === P.vals[p]; });
    if (mine) putStyle(cv, P.saved);
  }
  function kbLift(box, v){
    var vw = window.innerWidth, top = Math.round(v.t + 6), mh = Math.max(140, Math.round(v.h - 12));
    var sig = [top, mh, vw].join(",");
    if (kb.box === box && kb.sig === sig){ kbAssert(); return; }
    if (kb.box !== box){
      kbDrop(); kb.box = box; kb.saved = saveStyle(box, KBP); box.setAttribute("data-q461-kb", "1");
      /* the box's own code may place it again meanwhile (the Search sheet re-places itself on a window resize, and a plain style.top =
         drops the priority): our values are put back before the next paint, only those that differ (so this cannot loop) */
      try { kb.mo = new MutationObserver(kbAssert); kb.mo.observe(box, {attributes:true, attributeFilter:["style"]}); } catch (e){}
    }
    kb.sig = sig;
    var r = box.getBoundingClientRect(), wide = r.width > vw * 0.6 || sheetMode();
    var S = {top:top + "px", bottom:"auto", "max-height":mh + "px", height:"auto", "overflow-y":"auto", "z-index":"2147482100", translate:"none", transform:"none"};
    if (wide){ S.left = "4px"; S.right = "auto"; S.width = (vw - 8) + "px"; S["max-width"] = (vw - 8) + "px"; }
    else { S.left = Math.round(Math.max(4, Math.min(r.left, vw - r.width - 4))) + "px"; S.right = "auto"; S["max-width"] = (vw - 8) + "px"; }
    kb.S = S; kbAssert();
    /* the field itself in view inside its box (its box scrolls; the page does not) */
    var f = kbField(); if (f && box.contains(f)){ try { f.scrollIntoView({block:"nearest", inline:"nearest"}); } catch (e){} }
    window.scrollTo(window.scrollX, window.scrollY);
  }
  function kbAssert(){
    var b = kb.box, S = kb.S; if (!b || !S) return;
    Object.keys(S).forEach(function(p){ if (b.style.getPropertyValue(p) !== S[p] || b.style.getPropertyPriority(p) !== "important") b.style.setProperty(p, S[p], "important"); });
  }
  function kbDrop(){
    if (kb.mo){ kb.mo.disconnect(); kb.mo = null; }
    var b = kb.box; kb.box = null; kb.sig = ""; kb.S = null;
    if (b){ if (kb.saved) putStyle(b, kb.saved); b.removeAttribute("data-q461-kb"); }
    kb.saved = null;
  }
  function kbVars(v, on){
    var s = document.documentElement.style, h = document.documentElement;
    if (on){ s.setProperty("--q461-vvt", Math.round(v.t) + "px"); s.setProperty("--q461-vvh", Math.round(v.h) + "px"); s.setProperty("--q461-kb", kb.h + "px"); h.classList.add("q461-kb"); }
    else { ["--q461-vvt", "--q461-vvh", "--q461-kb"].forEach(function(p){ s.removeProperty(p); }); h.classList.remove("q461-kb"); }
  }
  function kbPass(){
    var f = kbField(), v = kbVisible(), h = kbHeight(), box = f ? kbBoxOf(f) : null;
    if (box && (box.hidden || getComputedStyle(box).display === "none")) box = null;
    var on = !!(f && box && h >= 80 && !document.body.classList.contains("mode-on"));
    kb.h = on ? h : 0;
    if (on){
      if (!kb.on){ kb.on = true; clearInterval(kb.t); kb.t = setInterval(kbPass, 300); }   /* a glide under way ends where it was going */
      if (!kb.pin && !tw) kbPin();
      kbVars(v, true); kbLift(box, v);
    } else if (kb.on){
      kb.on = false; clearInterval(kb.t); kb.t = 0; kbDrop(); kbVars(v, false);
      if (!f) kbUnpin();
      fitSoon();
    } else if (!f && kb.pin){ kbUnpin(); fitSoon(); }
  }
  function kbStart(){
    var vv = window.visualViewport;
    if (vv && vv.addEventListener){ vv.addEventListener("resize", kbPass); vv.addEventListener("scroll", kbPass); }
    window.addEventListener("resize", function(){ kbBase(); kbPass(); });
    document.addEventListener("focusin", function(ev){ if (editable(ev.target)){ kbBase(); kbPin(); setTimeout(kbPass, 0); } }, true);
    document.addEventListener("focusout", function(){ setTimeout(kbPass, 0); setTimeout(kbPass, 350); }, true);
    kbBase();
  }
  kbStart();
  function boot(){
    if (ready) return;
    if (mount()){ clearInterval(timer); timer = 0; return; }
    if (++tries > 400){ clearInterval(timer); timer = 0; }
  }
  var api = {
    start:function(){ if (ready || timer) return api; boot(); if (!ready) timer = setInterval(boot, 250); return api; },
    open:function(){ var p = panel(); p.hidden = false; byHand["#q382-panel"] = true; opened["#q382-panel"] = Date.now(); asked = {}; if (folded["#q382-panel"]){ p.classList.remove("q406-fold"); delete folded["#q382-panel"]; } if (window.NMSKInfo && NMSKInfo.close) NMSKInfo.close(); var s = section(); if (s.paint) s.paint(); filter(""); fitSoon(); },
    /* Q393: the settings search -- the same panel, the cursor in its own search field (never the structure search) */
    find:function(q){ api.open(); var f = document.getElementById("q393-sq"); if (f){ if (q != null){ f.value = q; filter(q); } try { f.focus(); } catch (e){} } },
    registry:function(){ return REG().map(function(r){ return {topic:r.t, label:r.l, on:!!resolve(r)}; }); },
    go:function(i){ var R = REG(); return R[i] ? go(R[i]) : false; },
    fit:function(){ return fitNow(); },
    /* Q410: the figure window (null in a workspace mode or under a full-screen pane), the guard's last pass, and the drag clamp */
    figureWindow:function(){ return figureWindow(); }, guard:function(){ return guard(); }, keepOut:keepOut, sheetMode:function(){ return sheetMode(); },
    dock:function(){ dock(); return {folded:Object.keys(folded), opened:opened, asked:Object.keys(asked)}; }, unfold:function(s){ unfold(s); },
    ask:function(el){ FOLD.forEach(function(f){ if (document.querySelector(f[0]) === el){ asked = {}; asked[f[0]] = true; opened[f[0]] = Date.now(); } }); },
    accordion:accordion, terse:terse,
    /* Q461: the on-screen keyboard as the page sees it */
    kb:function(){ return {on:kb.on, h:kb.h, box:kb.box ? "#" + (kb.box.id || String(kb.box.className).split(" ")[0]) : null, pinned:!!kb.pin}; },
    close:function(){ if (pan) pan.hidden = true; fitSoon(); },
    reset:function(){
      var a = window.NMSKMove ? NMSKMove.restore() : false, b = window.NMSKResize ? NMSKResize.reset() : false;
      if (sec && sec.paint) sec.paint();
      return !!(a || b);
    },
    ready:function(){ return ready; },
    state:function(){ return {ready:ready, fit:fitOn(), room:lastRoom, locked:!!(window.NMSKMove && NMSKMove.locked()), chip:window.NMSKPinch ? NMSKPinch.prefs() : null, boxes:SPEC.map(function(s){ return s.key; })}; }
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", function(){ api.start(); }); else api.start();
  return api;
})();
if (typeof module !== "undefined" && module.exports) module.exports = NMSKLayout;
