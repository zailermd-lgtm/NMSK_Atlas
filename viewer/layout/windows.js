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
  }
  function boot(){
    if (ready) return;
    if (!M() || !H()){ if (++tries > 400 && timer){ clearInterval(timer); timer = 0; } return; }
    clearInterval(timer); timer = 0;
    mins = rd(); ready = true; tick(); setInterval(tick, 300);
  }
  var api = {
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
