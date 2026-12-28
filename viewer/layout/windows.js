/* Q421, owner (2026-12-04, translated from Hebrew): "Allow every window: moving, shrinking (minimize), and in addition closing either
   keeping the current changes or closing WITHOUT saving the changes made now."
   Added from the outside, on top of the box machinery that already exists -- nothing here re-places a box:
     - MOVE: NMSKMove (viewer/q305/move.js) already gives most windows a six-dot handle, the three-dots menu and title-row drag. The
       windows it did not list (the selection box, the settings panel, the learn panel) are added to it here, by id, the handle in their
       title row; that is all "move" needs.
     - MINIMIZE: a "–" button in every window's title row (in its top corner beside the handle where it has no title row). Minimized, a
       window shows its title row only -- the body is hidden with a class (display:none), nothing is removed or rebuilt, its own open /
       closed state and its contents are untouched; the same button ("▢") or a tap on the title brings the body back. Remembered per
       window in this browser (localStorage, in try / catch), and applied again when the window opens next. A window that already has a
       minimize of its own (the needle panel, the reference panel) keeps it: no second button. The Q386 size of a window is not changed
       (the title row only overrides the height while minimized; the size comes back with the body).
     - CLOSE, KEEP OR DISCARD: what a window changes in the page state is read through the page's own Undo history (NMSKHistory: the
       providers pose, labels, cut, slices, measure, selection, ...). The state of the window's providers is captured when the window
       opens (before the first press inside it at the latest). Pressing the window's close (its own ×, or "Close" in its three-dots menu)
       while that state differs from the captured one asks, in Hebrew: "Close and keep the changes" / "Close and discard the changes made
       since it opened" / "Cancel". Discard puts the captured values back through NMSKHistory.restore and records ONE Undo step (Undo
       brings the changes back), then closes the window as before; keep closes it as before. No change since opening: it simply closes.
       Windows that hold no state of their own (settings, the information drawer, the legend, ...) have the plain close only.
   Positions, sizes and the figure window (Q410) are NMSKMove's, NMSKResize's and NMSKLayout's; a minimized window stays where it was put
   (in a margin or in the band under the figure window) and keeps its side's room, so minimizing never moves the figure.
     NMSKWin.state()  .minimize(key, on)  .close(key, "keep" | "discard")  .changed(key)  .wins() */
var NMSKWin = (function(){
  "use strict";
  var MKEY = "nmsk.q421.min", tries = 0, timer = 0, ready = false, mins = {}, snaps = {}, ask = null, bypass = false, roomW = {};
  function q(s){ try { return document.querySelector(s); } catch (e){ return null; } }
  /* windows the box registry did not list: added to NMSKMove with the handle in their title row */
  var ADD = [
    {key:"selection", el:"ss-panel", label:"the selection box", first:true, head:".ssp-head", into:function(){ return q("#ss-panel .ssp-head"); }},
    {key:"settings", el:"q382-panel", label:"the settings", first:true, light:true, head:".q382-ph", into:function(){ return q("#q382-panel .q382-ph"); }},
    {key:"learn", el:"ln-panel", label:"the learn panel", first:true, light:true, head:".ln-head", into:function(){ return q("#ln-panel .ln-head"); }}
  ];
  /* the title row each window keeps while minimized (a window without one keeps its handle row and its name) */
  var HEAD = {pose:".pz-head", labels:".lb-head", legend:".lg-head", slices:".xsp-head", attach:".pp-h", cut:".cp-head", qcard:".qc-head",
    measure:".ms-row", info:".qi-head", selection:".ssp-head", settings:".q382-ph", learn:".ln-head", "x-needle-panel":".ncl-head",
    "x-us-root":".us-head", img:".img-head", "m-plan":".mc-title", "m-dist":".mc-title", "m-pick":".mc-title", "m-safe":".mc-title", att451:".at-head"};
  /* bars, rows and grid columns are not windows: no minimize, no close of ours */
  var NOT = {control:1, hidden:1, pills:1, rail:1, "m-dock":1, expand:1, card:1};
  /* the docked image pane is a pane, not a box (its place is the layout's, Q305), so NMSKMove has no entry for it: minimize and close only */
  var PANES = [{key:"img", el:"img-root", label:"the imaging pane"}];
  /* which part of the page state a window changes: the NMSKHistory providers it owns (a window not listed holds no state of its own) */
  var OWNS = {pose:/^pose$/, labels:/^labels$/, cut:/^(cut|peel)$/, slices:/^slices$/, measure:/^measure$/, selection:/^(selection|q309)$/,
    learn:/^(engine|pose)$/, "x-needle-panel":/^(inj|needle)/, "x-us-root":/^(us_|inj_skin)/, img:/^(renderstyle|boneread|fat)$/, att451:/^att451$/};
  /* windows with no close button of their own: the button that opened them closes them (Q406's FOLD list names the same buttons) */
  var CLOSER = {cut:"t-cut", legend:"lab-legend-btn"};
  var CLOSE_RX = /^(close|סגור)/i, X_RX = /^[×✕✖]$/, MIN_RX = /^(minimi[sz]e|shrink)/i;

  function M(){ return window.NMSKMove && NMSKMove.state && NMSKMove.state().on ? window.NMSKMove : null; }
  function H(){ return window.NMSKHistory && NMSKHistory.active && NMSKHistory.active() ? window.NMSKHistory : null; }
  function rd(){ try { var t = localStorage.getItem(MKEY); if (t){ var j = JSON.parse(t); if (j && typeof j === "object") return j; } } catch (e){} return {}; }
  function wr(){ try { localStorage.setItem(MKEY, JSON.stringify(mins)); } catch (e){} }
  function elOf(w){
    if (w.pane){ return document.getElementById(w.el); }
    var b = w.b; if (!b) return null;
    try { return typeof b.el === "function" ? b.el() : document.getElementById(b.el); } catch (e){ return null; }
  }
  function shown(e){
    if (!e || e.hidden || !e.isConnected) return false;
    var s = getComputedStyle(e); if (s.display === "none" || s.visibility === "hidden") return false;
    var r = e.getBoundingClientRect(); return r.width > 8 && r.height > 8 && r.right > 0 && r.bottom > 0 && r.left < innerWidth && r.top < innerHeight;
  }
  /* every window: NMSKMove's boxes (minus bars) and the panes */
  function wins(){
    var out = [], Mv = M();
    if (Mv) Mv.keys().forEach(function(k){ if (!NOT[k]) out.push({key:k, b:Mv.box(k)}); });
    PANES.forEach(function(p){ out.push({key:p.key, el:p.el, pane:true, label:p.label}); });
    return out;
  }
  function label(w){ return String((w.b && w.b.label) || w.label || w.key).replace(/^the /, ""); }
  function btns(e){ return e ? [].slice.call(e.getElementsByTagName("button")) : []; }
  function txt(x){ return (x.getAttribute("aria-label") || x.title || "") ; }
  /* the window's own close: a button labelled Close (or a lone ×) that belongs to the window itself, not to a sub-panel or a menu inside it */
  function ownClose(e){
    var c = btns(e).filter(function(x){ return !x.classList.contains("nm-wb") && (CLOSE_RX.test(txt(x)) || X_RX.test((x.textContent || "").trim())) && x.offsetParent !== null; });
    return c[0] || null;
  }
  /* a window's own compact mode: a button with aria-expanded whose id ends in "-min" or whose label says minimize / shrink (pose, needle, reference) */
  function ownMin(e){ return btns(e).filter(function(x){ return !x.classList.contains("nm-wb") && x.hasAttribute("aria-expanded") && (/-min$/.test(x.id || "") || MIN_RX.test(txt(x))); })[0] || null; }
  function headOf(w, e){
    var s = HEAD[w.key], h = s ? e.querySelector(s) : null;
    if (!h && w.b && w.b._grip && w.b._grip.classList.contains("nm-inline") && e.contains(w.b._grip)) h = w.b._grip.parentNode;
    return h && h !== e && e.contains(h) ? h : null;
  }
  function owns(w){ return OWNS[w.key] || null; }
  function sub(o, rx){ var r = {}; Object.keys(o || {}).forEach(function(k){ if (rx.test(k)) r[k] = o[k]; }); return r; }
  function canon(v){
    if (Array.isArray(v)) return "[" + v.map(canon).join(",") + "]";
    if (v && typeof v === "object") return "{" + Object.keys(v).sort().map(function(k){ return JSON.stringify(k) + ":" + canon(v[k]); }).join(",") + "}";
    return JSON.stringify(v === undefined ? null : v);
  }
  function capture(w){
    var rx = owns(w), h = H(); if (!rx || !h || snaps[w.key]) return;
    try { h.commit(); snaps[w.key] = sub(h.snapshot(), rx); } catch (e){}
  }
  function changed(w){
    var rx = owns(w), h = H(), s = snaps[w.key]; if (!rx || !h || !s) return [];
    var now = sub(h.snapshot(), rx);
    return Object.keys(s).filter(function(k){ return canon(s[k]) !== canon(now[k]); });
  }

  /* ---- minimize ---- */
  var CHROME = "nm-grip nm-dots nm-wb nm-wt";
  function chrome(n){ return n.classList && CHROME.split(" ").some(function(c){ return n.classList.contains(c); }); }
  function hideRest(keep, e){
    for (var n = keep; n && n !== e && n.parentNode; n = n.parentNode){
      [].slice.call(n.parentNode.children).forEach(function(s){ if (s !== n && !chrome(s) && !s.classList.contains("nm-mx")) s.classList.add("nm-mx"); });
    }
  }
  function setMin(w, on, quiet){
    var e = elOf(w); if (!e) return false;
    var own = ownMin(e);
    if (own){                                         /* the window's own compact mode */
      var is = own.getAttribute("aria-expanded") === "false";
      if (!is){ var rq = e.getBoundingClientRect(); roomW[w.key] = {l:rq.left, t:rq.top, w:rq.width, h:rq.height}; }
      if (is !== !!on) own.click();
    } else if (on){
      if (!e.classList.contains("nm-min")){ var r0 = e.getBoundingClientRect(); roomW[w.key] = {l:r0.left, t:r0.top, w:r0.width, h:r0.height}; }
      e.classList.add("nm-min");
      /* a docked pane hangs from both edges: it lets go of the bottom one */
      try { var cs = getComputedStyle(e); if (w.pane || (cs.top !== "auto" && cs.bottom !== "auto" && /fixed|absolute/.test(cs.position))){
        var rp = e.getBoundingClientRect(); e.classList.add((rp.top + rp.bottom) / 2 > innerHeight / 2 && rp.top > innerHeight * 0.25 ? "nm-min-pb" : "nm-min-p"); } } catch (err0){}   /* stacked under the figure: it keeps its bottom edge */
      var h = headOf(w, e);
      if (h) hideRest(h, e);
      else {
        e.classList.add("nm-min-c");
        var t = e.querySelector(":scope > .nm-wt");
        if (!t){ t = document.createElement("div"); t.className = "nm-wt"; e.insertBefore(t, e.firstChild); }
        t.textContent = label(w);
        [].slice.call(e.children).forEach(function(s){ if (!chrome(s)) s.classList.add("nm-mx"); });
      }
    } else {
      e.classList.remove("nm-min"); e.classList.remove("nm-min-c"); e.classList.remove("nm-min-p"); e.classList.remove("nm-min-pb");
      [].slice.call(e.querySelectorAll(".nm-mx")).forEach(function(s){ s.classList.remove("nm-mx"); });
    }
    if (on) mins[w.key] = 1; else delete mins[w.key];
    if (!quiet) wr();
    paint(w, e);
    if (!quiet){ try { if (window.NMSKLayout && NMSKLayout.guard) setTimeout(function(){ NMSKLayout.guard(); }, 30); } catch (err){} }
    return true;
  }
  function isMin(w, e){ e = e || elOf(w); if (!e) return false; var own = ownMin(e); return own ? own.getAttribute("aria-expanded") === "false" : e.classList.contains("nm-min"); }

  /* ---- the buttons: "–" (minimize / restore) and, where the window has no close of its own but says how to close, "×" ---- */
  function mkBtn(cls, glyph){ var x = document.createElement("button"); x.type = "button"; x.className = "nm-wb " + cls; x.textContent = glyph; return x; }
  function seatX(w, e){
    var h = headOf(w, e), cl = ownClose(e);
    if (!cl && CLOSER[w.key] && !e.querySelector(".nm-wx")){
      /* no close of its own: ours, beside the minimize (asks keep / discard like the others when the window changed something) */
      var xb = mkBtn("nm-wx", "\u00D7"); xb.setAttribute("data-k", w.key);
      xb.setAttribute("aria-label", "סגור (Close) " + label(w)); xb.title = "סגור (Close " + label(w) + ")";
      xb.addEventListener("pointerdown", function(ev){ ev.stopPropagation(); });
      xb.addEventListener("click", function(ev){ ev.preventDefault(); ev.stopPropagation(); if (owns(w) && changed(w).length) showAsk(w, null); else doClose(w, "plain", null); });
      xb.style.marginLeft = "2px";
      if (h){ xb.classList.add("nm-inline"); h.appendChild(xb); }
      else { xb.classList.add("nm-corner"); var g0 = w.b && w.b._grip, at0 = g0 ? (g0.getAttribute("data-nm-at") || "tl") : "tl";
        xb.style.top = "3px"; if (at0.charAt(1) === "l") xb.style.right = "3px"; else xb.style.left = "3px";
        try { if (getComputedStyle(e).position === "static") e.style.position = "relative"; } catch (err1){} e.appendChild(xb); }
    }
  }
  function seat(w, e){
    seatX(w, e);
    if (ownMin(e)) return;                            /* its own minimize stays the only one */
    var mb = e.querySelector(".nm-wmin");
    if (mb && e.contains(mb)) return;
    mb = mkBtn("nm-wmin", "–");
    mb.setAttribute("data-k", w.key);
    mb.addEventListener("pointerdown", function(ev){ ev.stopPropagation(); });
    mb.addEventListener("click", function(ev){ ev.preventDefault(); ev.stopPropagation(); setMin(w, !isMin(w)); });
    var h = headOf(w, e), cl = ownClose(e);
    if (h){
      mb.classList.add("nm-inline");
      if (cl && cl.parentNode === h) h.insertBefore(mb, cl); else h.appendChild(mb);
    } else {
      /* in the corner, beside the handle and the three dots */
      var g = w.b && w.b._grip, d = w.b && w.b._dots;
      mb.classList.add("nm-corner");
      var at = g ? (g.getAttribute("data-nm-at") || "tl") : "tr", off = 5 + (g ? g.offsetWidth || 26 : 0) + 5 + (d ? d.offsetWidth || 18 : 0);
      mb.style.top = at.charAt(0) === "t" ? "3px" : ""; mb.style.bottom = at.charAt(0) === "b" ? "3px" : "";
      if (at.charAt(1) === "l") mb.style.left = (g ? off : 3) + "px"; else mb.style.right = (g ? off : 3) + "px";
      try { if (getComputedStyle(e).position === "static") e.style.position = "relative"; } catch (err){}
      e.appendChild(mb);
    }
    paint(w, e);
  }
  function paint(w, e){
    var mb = e && e.querySelector(".nm-wmin"); if (!mb) return;
    var on = e.classList.contains("nm-min"), n = label(w);
    mb.textContent = on ? "▢" : "–";
    mb.setAttribute("aria-pressed", on ? "true" : "false");
    mb.setAttribute("aria-label", (on ? "שחזר (Restore) " : "מזער (Minimize) ") + n);
    mb.title = on ? "שחזר את החלון (Restore " + n + ")" : "מזער: רק שורת הכותרת נשארת (Minimize " + n + ": only its title row stays)";
  }

  /* ---- close: keep or discard ---- */
  function nativeClose(w, e, btn){
    bypass = true;
    try {
      if (btn) btn.click();
      else { var c = ownClose(e), o = CLOSER[w.key] && document.getElementById(CLOSER[w.key]);
        if (c) c.click(); else if (o) o.click(); else if (w.key === "info" && window.NMSKInfo) NMSKInfo.close(); }
    } finally { bypass = false; }
    delete snaps[w.key];
  }
  function discard(w){
    var h = H(), s = snaps[w.key], ch = changed(w); if (!h || !s || !ch.length) return 0;
    var o = {}; ch.forEach(function(k){ o[k] = JSON.parse(JSON.stringify(s[k])); });
    try { h.restore(o); h.commit(); } catch (e){}
    return ch.length;
  }
  function doClose(w, how, btn){
    var e = elOf(w); if (!e) return false;
    hideAsk();
    var n = 0, h = H(), rx = owns(w), pre = null;
    if (how === "discard") n = discard(w);
    else if (h){ try { h.commit(); if (rx) pre = sub(h.snapshot(), rx); } catch (err){} }
    nativeClose(w, e, btn);
    /* keep: a window whose own close clears what it made (the measure bar drops its measurements) gets it back -- "keep" means kept */
    if (how === "keep" && h && pre){
      try {
        var now = sub(h.snapshot(), rx), o = {};
        Object.keys(pre).forEach(function(k){ if (canon(pre[k]) !== canon(now[k])) o[k] = pre[k]; });
        if (Object.keys(o).length){ h.restore(o); h.commit(); n = -Object.keys(o).length; }
      } catch (err2){}
    }
    lastClose = {key:w.key, how:how || "plain", restored:n, t:Date.now()};
    return true;
  }
  var lastClose = null;
  function hideAsk(){ if (ask){ if (ask.parentNode) ask.parentNode.removeChild(ask); ask = null; } }
  function showAsk(w, btn){
    hideAsk();
    var ch = changed(w), n = label(w);
    ask = document.createElement("div"); ask.id = "nm-wq"; ask.className = "nm-wq"; ask.setAttribute("role", "dialog"); ask.setAttribute("dir", "rtl");
    ask.setAttribute("aria-label", "סגירת " + n);
    ask.innerHTML = '<p class="nm-wq-t"></p><button type="button" data-a="keep"></button><button type="button" data-a="discard"></button><button type="button" data-a="cancel"></button>';
    ask.querySelector("p").textContent = "יש שינויים מאז שהחלון נפתח (" + n + "). לסגור:";
    var bk = ask.querySelector("[data-a=keep]"), bd = ask.querySelector("[data-a=discard]"), bc = ask.querySelector("[data-a=cancel]");
    bk.textContent = "סגור ושמור את השינויים"; bk.title = "Close and keep the changes";
    bd.textContent = "סגור ובטל את השינויים מאז הפתיחה"; bd.title = "Close and put back what was there when the window opened (" + ch.join(", ") + "); Undo brings the changes back";
    bc.textContent = "ביטול"; bc.title = "Do not close";
    ask.addEventListener("pointerdown", function(ev){ ev.stopPropagation(); });
    ask.addEventListener("click", function(ev){
      var t = ev.target.closest ? ev.target.closest("button[data-a]") : null; if (!t) return;
      ev.preventDefault(); ev.stopPropagation();
      var a = t.getAttribute("data-a");
      if (a === "cancel"){ hideAsk(); return; }
      doClose(w, a, btn && btn.isConnected && !btn.classList.contains("nm-wb") ? btn : null);
    });
    document.body.appendChild(ask);
    /* under the close button, inside the screen (the figure-window guard keeps it in the margin like any box) */
    var r = (btn && btn.getClientRects().length ? btn : elOf(w)).getBoundingClientRect(), aw = ask.offsetWidth, ah = ask.offsetHeight;
    var x = Math.max(8, Math.min(innerWidth - 8 - aw, r.right - aw)), y = r.bottom + 6;
    if (y + ah > innerHeight - 8) y = Math.max(8, r.top - 6 - ah);
    ask.style.left = Math.round(x) + "px"; ask.style.top = Math.round(y) + "px";
    try { bk.focus({preventScroll:true}); } catch (err){}
  }
  function winOfClose(t){
    var hit = null;
    wins().forEach(function(w){ var e = elOf(w); if (!hit && e && e.contains(t) && ownClose(e) === t) hit = w; });
    return hit;
  }
  /* the window's own × (or its menu's Close, which presses the same button): asked first when there is something to keep or discard */
  document.addEventListener("click", function(ev){
    if (bypass || !ready) return;
    var t = ev.target && ev.target.closest ? ev.target.closest("button") : null; if (!t || t.classList.contains("nm-wb")) return;
    var w = winOfClose(t); if (!w || !owns(w) || !changed(w).length) return;
    ev.preventDefault(); ev.stopImmediatePropagation();
    showAsk(w, t);
  }, true);
  /* the state is captured before the first press inside a window at the latest */
  document.addEventListener("pointerdown", function(ev){
    if (!ready) return;
    if (ask && !ask.contains(ev.target)) hideAsk();
    wins().forEach(function(w){ var e = elOf(w); if (e && e.contains(ev.target) && shown(e)) capture(w); });
  }, true);
  window.addEventListener("keydown", function(ev){ if (ev.key === "Escape" && ask){ hideAsk(); ev.stopImmediatePropagation(); } }, true);
  /* a tap on a minimized window's title row brings its body back */
  document.addEventListener("click", function(ev){
    if (!ready) return;
    var t = ev.target; if (!t || !t.closest || t.closest("button,a,input,select,textarea,label,summary")) return;
    var e = t.closest(".nm-min"); if (!e) return;
    wins().forEach(function(w){ if (elOf(w) === e) setMin(w, false); });
  });

  /* ---- Q496, owner (2026-12-28, translated): "in any case, the option to collapse EVERY window to a minimum, down to a button, and to decide
     the window's transparency." Every window (the list below, any [data-nmsk-move] window a module adds, and any other box of NMSKMove) gets one
     small "window" button in its title row. Its menu: collapse to a button (the window is only not drawn: size, place, scroll and contents stay;
     the button waits in one small column, #nm-dock) and the window's opacity, 100 % down to 70 % (the floor is our convention: text and the
     honesty notes stay readable over the model). Both are remembered per window; Restore layout puts them back. Esc closes the window used
     last, one per press (a changed window still asks keep / discard). The Q421 title-row minimize stays as it was. ---- */
  var CKEY = "nmsk.q496.col", OKEY = "nmsk.q496.op", OMIN = 0.7;
  /* key, where, icon, short name, title row */
  var DOCK = [
    ["selection", "#ss-panel", "\u2611", "Selected", ".ssp-head"], ["sheet", "#q301-sheet", "\u2315", "Menu", ".qg-shead"],
    ["labels", "#lab-panel", "Aa", "Labels", ".lb-head"], ["legend", "#lab-legend", "AB", "Abbreviations", ".lg-head"],
    ["pose", "#pose-panel", "\u2933", "Pose", ".pz-head"], ["settings", "#q382-panel", "\u2699", "Settings", ".q382-ph"],
    ["cut", "#cut-panel", "\u2702", "Cut", ".cp-head"], ["measure", "#ms-bar", "\u2194", "Measure", ".ms-row"],
    ["info", "#q301-info", "\u2139", "Info", ".qi-head"], ["slices", "#xsp-panel", "\u2261", "Slices", ".xsp-head"],
    ["reference", "#ref-root", "\u25A3", "Reference", ".ref-head"], ["card", "#info", "\u2139", "Structure", null],
    ["qcard", ".qc", "\u2139", "Name card", ".qc-head"], ["muscles", "#nm-mxa", "\u2315", "Muscles & nerves", ".mx-head"],
    ["att451", "#nm-att", "\u2693", "\u05DE\u05D5\u05E6\u05D0 \u05D5\u05D0\u05D7\u05D9\u05D6\u05D4", ".at-head"], ["library", "#nm-lib", "\u2605", "\u05E1\u05E4\u05E8\u05D9\u05D4", ".lib-head"],
    ["learn", "#ln-panel", "\u270E", "Learn", ".ln-head"], ["img", "#img-root", "\u25D0", "Imaging", ".img-head"],
    ["x-us-root", "#us-root", "\u25D2", "Scan", ".us-head"], ["x-needle-panel", "#needle-panel", "\u2197", "Needle", ".ncl-head"],
    ["parts", "#pm-panel", "\u2691", "Markers", null], ["attach", "#pm-att", "\u2693", "Attachments", ".pp-h"], ["expand", "#q8-float", "\u2922", "Expand", null],
    /* the workspace modes' sheets on a phone */
    ["mode-inn", ".inn-side", "\u2630", "Nerves", ".mq-head", true], ["mode-side", ".mm-side", "\u2630", "Controls", ".mq-head", true],
    ["mode-pick", ".mc-pick", "\u2630", "Muscles", ".mq-head, .mc-title", true], ["mode-foot", ".mm-foot", "\u2630", "Compare", ".mq-head", true]
  ];
  /* the buttons that open (and close) a window: pressed while it is collapsed, they bring it back instead of closing it unseen */
  var OPENERS = {"t-labels":"labels", "qg-labels":"labels", "qg-pose":"pose", "btn-pose":"pose", "q382-settings":"settings", "q382-gear":"settings",
    "qg-settings":"settings", "t-needle":"x-needle-panel", "t-cut":"cut", "t-measure":"measure", "t-learn":"learn", "t-slices":"slices", "lab-legend-btn":"legend"};
  var cols = {}, ops = {}, held = {}, wasOpen = {}, stack = [], dockEl = null, dockSig = "", opEl = null, opFor = null, lastPress = 0;
  function rdj(k){ try { var j = JSON.parse(localStorage.getItem(k) || "null"); if (j && typeof j === "object") return j; } catch (e){} return {}; }
  function wrj(k, v){ try { localStorage.setItem(k, JSON.stringify(v)); } catch (e){} }
  function entries(){
    var out = [], used = [];
    function add(key, e, icon, name, head, mode){ if (!e || used.indexOf(e) >= 0) return; used.push(e); out.push({key:key, el:e, icon:icon, name:name, head:head, mode:!!mode}); }
    DOCK.forEach(function(d){ add(d[0], q(d[1]), d[2], d[3], d[4], d[5]); });
    /* a module's own floating window takes part by its markup, any other box of NMSKMove by being one */
    [].slice.call(document.querySelectorAll("[data-nmsk-move][id]")).forEach(function(e){ add("x-" + e.id, e, "\u25A2", (e.getAttribute("data-nmsk-move") || e.id).replace(/^the /, ""), null); });
    wins().forEach(function(w){ add(w.key, elOf(w), "\u25A2", label(w), HEAD[w.key] || null); });
    return out;
  }
  function entry(k){ return entries().filter(function(x){ return x.key === k; })[0] || null; }
  function winFor(x){ return wins().filter(function(w){ return elOf(w) === x.el; })[0] || {key:x.key, b:{el:function(){ return x.el; }, label:x.name}}; }
  /* is the window open, whether or not we are holding it collapsed */
  function isOpen(x){
    var e = x.el; if (!e.isConnected || e.hidden) return false;
    if (!e.classList.contains("nm-col")) return shown(e);
    var sc = held[x.key]; e.classList.remove("nm-col"); var on = shown(e); e.classList.add("nm-col"); if (sc) sc.hid = true; return on;
  }
  function nameOf(x){
    var t = (x.key === "sheet" || x.mode) ? x.el.querySelector(x.mode ? ".mq-t" : ".qg-shead b, .qg-shead h2, .qg-shead") : null;
    var s = t ? String(t.textContent || "").replace(/[\u00D7\u2013]/g, "").trim() : "";
    s = s || x.name; return s.split(/\s+/).slice(0, 3).join(" ");
  }
  function scrolls(e){ return [e].concat([].slice.call(e.getElementsByTagName("*"))).filter(function(n){ return n.scrollTop || n.scrollLeft; }).map(function(n){ return [n, n.scrollTop, n.scrollLeft]; }); }
  function unscroll(sc){ (sc || []).forEach(function(a){ a[0].scrollTop = a[1]; a[0].scrollLeft = a[2]; }); }
  function relayout(){ try { if (window.NMSKLayout && NMSKLayout.guard) setTimeout(function(){ NMSKLayout.guard(); }, 30); } catch (e){} }
  function collapse(k){
    var x = entry(k); if (!x || x.el.classList.contains("nm-col") || !shown(x.el)) return false;
    closeOp();
    var h = {sc:scrolls(x.el), st:null};
    if (x.mode && window.NMSKModes && NMSKModes.sheet){ var s = NMSKModes.sheet(); if (s){ h.st = s.st; NMSKModes.sheet("min"); } }
    held[k] = h; x.el.classList.add("nm-col"); cols[k] = 1; wrj(CKEY, cols); wasOpen[k] = true;
    paintDock(); relayout();
    var c = dockEl && dockEl.querySelector('[data-k="' + k + '"]'); if (c){ try { c.focus({preventScroll:true}); } catch (e){} }
    return true;
  }
  function expand(k, keep){
    var x = entry(k), h = held[k];
    if (!keep){ delete cols[k]; wrj(CKEY, cols); }
    if (x){
      x.el.classList.remove("nm-col");
      if (h && h.st && window.NMSKModes) NMSKModes.sheet(h.st);
      if (h){ unscroll(h.sc); requestAnimationFrame(function(){ unscroll(h.sc); }); [60, 250, 600].forEach(function(ms){ setTimeout(function(){ unscroll(h.sc); }, ms); }); }
      if (!keep) raise(k);
    }
    delete held[k];
    paintDock(); relayout();
    return !!x;
  }
  function raise(k){ var i = stack.indexOf(k); if (i >= 0) stack.splice(i, 1); stack.push(k); }

  /* ---- the column of collapsed windows: under the top bar, at a side, moved past whatever stands there ---- */
  function paintDock(){
    var list = entries().filter(function(x){ return x.el.classList.contains("nm-col"); });
    if (!dockEl){
      if (!list.length) return;
      dockEl = document.createElement("div"); dockEl.id = "nm-dock"; dockEl.className = "nm-dock"; dockEl.setAttribute("role", "toolbar"); dockEl.setAttribute("aria-label", "חלונות מכווצים (Collapsed windows)");
      dockEl.addEventListener("pointerdown", function(e){ e.stopPropagation(); });
      dockEl.addEventListener("click", function(e){ var b = e.target.closest ? e.target.closest("button[data-k]") : null; if (b){ e.stopPropagation(); expand(b.getAttribute("data-k")); } });
      document.body.appendChild(dockEl);
    }
    var sig = list.map(function(x){ return x.key + ":" + nameOf(x); }).join("|");
    if (sig !== dockSig){
      dockSig = sig; dockEl.textContent = "";
      list.forEach(function(x){
        var b = document.createElement("button"); b.type = "button"; b.className = "nm-chip"; b.setAttribute("data-k", x.key);
        var i = document.createElement("span"); i.setAttribute("aria-hidden", "true"); i.textContent = x.icon; var n = document.createElement("bdi"); n.textContent = nameOf(x);
        b.appendChild(i); b.appendChild(n); b.title = "פתח שוב (Open again): " + nameOf(x); b.setAttribute("aria-label", b.title);
        dockEl.appendChild(b);
      });
    }
    dockEl.hidden = !list.length;
    if (list.length) seatDock();
  }
  function seatDock(){
    var vw = innerWidth, vh = innerHeight, top = 8, left = 8;
    ["#q301-bar", "#topright", "#mode-shell .mw-top", "#mb-bar", "#sa-bar"].forEach(function(s){ var e = q(s); if (e && shown(e)){ var r = e.getBoundingClientRect(); if (r.top < 70 && r.height < 120 && r.left < vw * 0.4) top = Math.max(top, r.bottom + 8); } });
    var open = entries().filter(function(x){ return !x.el.classList.contains("nm-col") && shown(x.el); }).map(function(x){ return x.el.getBoundingClientRect(); });
    for (var pass = 0; pass < 3; pass++){
      dockEl.style.left = left + "px"; dockEl.style.top = Math.round(top) + "px"; dockEl.style.maxHeight = Math.max(48, Math.round(vh - top - 8)) + "px";
      var d = dockEl.getBoundingClientRect(), hit = open.filter(function(r){ return r.left < d.right && r.right > d.left && r.top < d.bottom && r.bottom > d.top; })[0];
      if (!hit) break;
      if (hit.width < vw * 0.5 && hit.right + d.width < vw * 0.6) left = Math.round(hit.right + 8);
      else if (hit.bottom + d.height < vh) top = hit.bottom + 8;
      else { dockEl.style.maxHeight = Math.max(48, Math.round(hit.top - top - 6)) + "px"; break; }
    }
  }

  /* ---- the window's button and its menu ---- */
  function setOp(k, v){
    v = Math.max(OMIN, Math.min(1, v));
    if (v >= 0.999) delete ops[k]; else ops[k] = Math.round(v * 100) / 100;
    wrj(OKEY, ops); var x = entry(k); if (x) paintOp(x);
  }
  function paintOp(x){
    var v = ops[x.key], e = x.el;
    if (v){ v = Math.max(OMIN, Math.min(1, +v || 1)); if (e.style.opacity !== String(v)) e.style.setProperty("opacity", String(v), "important"); e.classList.add("nm-tr"); }
    else if (e.classList.contains("nm-tr")){ e.style.removeProperty("opacity"); e.classList.remove("nm-tr"); }
  }
  function closeOp(){ if (!opEl) return false; if (opEl.parentNode) opEl.parentNode.removeChild(opEl); if (opFor) opFor.setAttribute("aria-expanded", "false"); opEl = null; opFor = null; return true; }
  function openOp(k, btn){
    closeOp();
    var m = document.createElement("div"); m.id = "nm-wop"; m.className = "nm-wop"; m.setAttribute("role", "dialog"); m.setAttribute("dir", "rtl"); m.setAttribute("aria-label", "אפשרויות החלון (Window options)");
    var c = document.createElement("button"); c.type = "button"; c.className = "nm-wop-col"; c.textContent = "⤓ כווץ לכפתור · Collapse to a button";
    var lb = document.createElement("label"), t = document.createElement("span"), r = document.createElement("input");
    r.type = "range"; r.min = String(OMIN * 100); r.max = "100"; r.step = "5"; r.value = String(Math.round((ops[k] || 1) * 100)); r.setAttribute("aria-label", "אטימות החלון (Window opacity)"); r.dir = "ltr";
    function say(){ t.textContent = "אטימות · Opacity " + r.value + "% (70% מינימום, מוסכמה שלנו · floor, our convention)"; }
    say(); lb.appendChild(t); lb.appendChild(r);
    r.addEventListener("input", function(){ say(); setOp(k, +r.value / 100); });
    c.addEventListener("click", function(e){ e.stopPropagation(); closeOp(); collapse(k); });
    m.appendChild(c); m.appendChild(lb);
    m.addEventListener("pointerdown", function(e){ e.stopPropagation(); });
    m.addEventListener("click", function(e){ e.stopPropagation(); });
    document.body.appendChild(m); opEl = m; opFor = btn; btn.setAttribute("aria-expanded", "true");
    var b = btn.getBoundingClientRect(), w = m.offsetWidth, h = m.offsetHeight, y = b.bottom + 4;
    if (y + h > innerHeight - 8) y = Math.max(8, b.top - 4 - h);
    m.style.left = Math.round(Math.max(8, Math.min(innerWidth - 8 - w, b.left + b.width / 2 - w / 2))) + "px"; m.style.top = Math.round(y) + "px";
  }
  function seatMenu(x){
    var e = x.el, b = e.querySelector(".nm-wc"), h = x.head ? e.querySelector(x.head) : null;
    if (!h){ var g = e.querySelector(".nm-grip.nm-inline"); if (g && g.parentNode !== e) h = g.parentNode; }
    if (b && e.contains(b) && (!h || b.parentNode === h)) return;
    if (b) b.parentNode.removeChild(b);
    b = mkBtn("nm-wc", "\u25F1"); b.setAttribute("data-k", x.key); b.setAttribute("aria-haspopup", "dialog"); b.setAttribute("aria-expanded", "false");
    b.title = "החלון: כיווץ לכפתור, שקיפות (Window: collapse to a button, transparency)"; b.setAttribute("aria-label", b.title);
    b.addEventListener("pointerdown", function(ev){ ev.stopPropagation(); });
    b.addEventListener("click", function(ev){ ev.preventDefault(); ev.stopPropagation(); if (opFor === b) closeOp(); else openOp(b.getAttribute("data-k"), b); });
    if (h){
      b.classList.add("nm-inline");
      var cl = ownClose(e), mb = h.querySelector(".nm-wmin"), at = mb || (cl && cl.parentNode === h ? cl : null);
      /* a title row that scrolls sideways (the measure bar): the button stands at its start, where it is seen */
      var dt = h.querySelector(".nm-dots, .nm-grip");
      if (h.scrollWidth > h.clientWidth + 4 && /auto|scroll/.test(getComputedStyle(h).overflowX)) h.insertBefore(b, dt && dt.parentNode === h ? dt.nextSibling : h.firstChild);
      else if (at && at.parentNode === h) h.insertBefore(b, at); else h.appendChild(b);
    } else {
      b.classList.add("nm-corner"); b.style.bottom = "3px"; b.style.right = "3px";
      /* Q499: the scan controls' column (desktop): its info boxes open at the bottom and, at their widest, covered the button;
         its top corner is the 3-D thumbnail's empty margin */
      if (x.key === "mode-side"){ b.style.top = "3px"; b.style.bottom = "auto"; }
      try { if (getComputedStyle(e).position === "static") e.style.position = "relative"; } catch (err){}
      e.appendChild(b);
    }
  }
  function tickDock(){
    entries().forEach(function(x){
      var on = isOpen(x), k = x.key, col = x.el.classList.contains("nm-col");
      if (!on){
        if (col){ x.el.classList.remove("nm-col"); delete held[k]; }
        wasOpen[k] = false; var i = stack.indexOf(k); if (i >= 0) stack.splice(i, 1);
        return;
      }
      if (!col){
        seatMenu(x); paintOp(x);
        if (!wasOpen[k]){
          raise(k);
          /* a window the user has just asked for opens; one that comes back by itself (a reload, a rebuild) keeps its button */
          if (cols[k]){ if (Date.now() - lastPress < 1500){ delete cols[k]; wrj(CKEY, cols); } else { held[k] = {sc:[], st:null}; x.el.classList.add("nm-col"); } }
        }
      }
      wasOpen[k] = true;
    });
    paintDock();
  }
  function typing(t){ if (!t) return false; if (t.isContentEditable || t.tagName === "TEXTAREA" || t.tagName === "SELECT") return true; return t.tagName === "INPUT" && !/^(range|checkbox|radio|button|submit|reset|color|file)$/i.test(t.type || "text"); }
  /* Esc: the window used last closes (its own close, with the keep / discard question where there is something to keep) */
  function esc(ev){
    if (!ready || !ev || ev.key !== "Escape" || ev.altKey || ev.ctrlKey || ev.metaKey) return false;
    function take(){ ev.preventDefault(); ev.stopImmediatePropagation(); return true; }
    if (closeOp()) return take();
    if (ask){ hideAsk(); return take(); }
    var md = document.getElementById("modal");
    if (typing(ev.target) || (window.NMSKMove && NMSKMove.menuOpen && NMSKMove.menuOpen()) || (md && shown(md))) return false;
    /* Q499: an open menu or list inside a window (the card's Relations menu, Q343) takes its own Esc first: back one sheet, then closes */
    var mt = ev.target && ev.target.closest ? ev.target.closest('[role="menu"],[role="listbox"]') : null;
    if (mt && shown(mt)) return false;
    tickDock();
    for (var i = stack.length - 1; i >= 0; i--){
      var x = entry(stack[i]); if (!x || x.mode || x.el.classList.contains("nm-col") || !shown(x.el)) continue;
      if (x.key === "selection") return false;   /* Q499: the selection box's own Esc (Q409) clears the selection and the box goes with it; closing only the box left the marks */
      var w = winFor(x);
      if (!ownClose(x.el) && !CLOSER[w.key] && w.key !== "info") continue;
      if (owns(w) && changed(w).length) showAsk(w, null); else doClose(w, "plain", null);
      stack.splice(i, 1); wasOpen[x.key] = false;
      return take();
    }
    return false;
  }
  window.addEventListener("keydown", function(ev){ if (!ev.defaultPrevented) esc(ev); }, true);
  document.addEventListener("pointerdown", function(ev){
    var t = ev.target;
    if (opEl && !opEl.contains(t) && !(opFor && opFor.contains(t))) closeOp();
    if (!ready || (dockEl && dockEl.contains(t))) return;
    lastPress = Date.now();
    entries().forEach(function(x){ if (x.el.contains(t)) raise(x.key); });
  }, true);
  window.addEventListener("click", function(ev){
    if (!ready) return;
    var b = ev.target && ev.target.closest ? ev.target.closest("button[id]") : null; if (!b) return;
    lastPress = Date.now();
    var k = OPENERS[b.id] || (/^qg-/.test(b.id) ? "sheet" : null); if (!k) return;
    var x = entry(k); if (!x || !x.el.classList.contains("nm-col")) return;
    var toggles = k !== "sheet" || b.getAttribute("aria-expanded") === "true";
    expand(k);
    if (toggles){ ev.preventDefault(); ev.stopImmediatePropagation(); }
  }, true);
  window.addEventListener("resize", function(){ closeOp(); if (dockEl && !dockEl.hidden) seatDock(); });
  function resetDock(){
    closeOp(); Object.keys(held).forEach(function(k){ expand(k); }); cols = {}; ops = {}; wrj(CKEY, cols); wrj(OKEY, ops);
    entries().forEach(paintOp); paintDock();
  }

  /* ---- the slow pass: new windows get their buttons, opened windows their captured state, minimized windows stay minimized ---- */
  function tick(){
    var Mv = M(); if (!Mv) return;
    ADD.forEach(function(a){ if (!Mv.box(a.key) && document.getElementById(a.el)) Mv.add(a); });
    wins().forEach(function(w){
      var e = elOf(w), on = shown(e);
      if (!on){ delete snaps[w.key]; return; }
      capture(w);
      if (!isMin(w, e)){ var rr = e.getBoundingClientRect(); roomW[w.key] = {l:rr.left, t:rr.top, w:rr.width, h:rr.height}; }   /* the room it holds, kept while minimized */
      if (!w.pane && !(w.b && (w.b._grip || w.b.nogrip || w.b.head))) return;     /* no handle yet: it gets its buttons with it */
      seat(w, e);
      if (mins[w.key] && !isMin(w, e)) setMin(w, true, true);
      else if (mins[w.key] && !ownMin(e)){ var h = headOf(w, e); if (h) hideRest(h, e); }   /* rebuilt content stays hidden */
    });
    tickDock();
  }
  function boot(){
    if (ready) return;
    if (!M() || !H()){ if (++tries > 400 && timer){ clearInterval(timer); timer = 0; } return; }
    clearInterval(timer); timer = 0;
    mins = rd(); cols = rdj(CKEY); ops = rdj(OKEY); ready = true; tick(); setInterval(tick, 300);
  }
  var api = {
    collapse:function(k){ return collapse(k); }, expand:function(k){ return expand(k); }, opacity:function(k, v){ if (v != null) setOp(k, v); return ops[k] || 1; },
    esc:esc, reset:resetDock,
    dock:function(){ return entries().map(function(x){ return {key:x.key, open:isOpen(x), collapsed:x.el.classList.contains("nm-col"), button:!!x.el.querySelector(".nm-wc"), opacity:ops[x.key] || 1}; }); },
    start:function(){ if (ready || timer) return api; boot(); if (!ready) timer = setInterval(boot, 250); return api; },
    ready:function(){ return ready; },
    wins:function(){ return wins().map(function(w){ return w.key; }); },
    minimize:function(k, on){ var w = wins().filter(function(x){ return x.key === k; })[0]; return w ? setMin(w, on !== false) : false; },
    changed:function(k){ var w = wins().filter(function(x){ return x.key === k; })[0]; return w ? changed(w) : []; },
    close:function(k, how){ var w = wins().filter(function(x){ return x.key === k; })[0]; return w ? doClose(w, how) : false; },
    /* the room a minimized window held at its side (the figure keeps its place) */
    held:function(e){ var r = null; wins().forEach(function(w){ if (!r && roomW[w.key] && elOf(w) === e && isMin(w, e)) r = roomW[w.key]; }); return r; },
    asking:function(){ return ask ? ask.getAttribute("aria-label") : null; },
    last:function(){ return lastClose; },
    state:function(){
      return {ready:ready, mins:Object.keys(mins), wins:wins().map(function(w){
        var e = elOf(w), on = shown(e);
        return {key:w.key, present:on, min:on ? isMin(w, e) : !!mins[w.key], minBtn:!!(e && (e.querySelector(".nm-wmin") || ownMin(e))), ownMin:!!(e && ownMin(e)),
                close:!!(e && (ownClose(e) || e.querySelector(".nm-wx"))), stateful:!!owns(w), captured:!!snaps[w.key], changed:changed(w), grip:!!(w.b && w.b._grip && w.b._grip.isConnected), head:!!(w.b && (w.b.head || w.b.band)), pane:!!w.pane};
      })};
    }
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", function(){ api.start(); }); else api.start();
  return api;
})();
if (typeof module !== "undefined" && module.exports) module.exports = NMSKWin;
