/* Q300: one guard against "something is hidden and I cannot find the way back".
   Owner: "i selected an organ, isolate its environment, and then had difficulty to redo it to see everything."
   The benchmark's answer (BioDigital Human: "The Reset button is hidden by default but appears when one of the
   Explore Tools -- Hide, Isolate, or Fade -- has been used") is the model here, widened to EVERY path on our pages
   that can make a structure vanish. The page registers one descriptor per such path; this module then
     - draws a persistent chip per ACTIVE path at the 3-D view's bottom-left corner, each with its own  x  that
       exits only that path ("isolated: Femur  x", "solo: muscle  x", "hidden: 23  x", "cut  x", "side: right  x");
     - shows ONE "Show everything" button, and only while at least one path is active -- zero chrome otherwise;
     - binds Escape (desktop) to the same "show everything", BEFORE the engines' own Escape-deselects, so the key
       that gets you unstuck is always the first thing Escape does; a second Escape then deselects as before;
     - makes every exit, single or all, exactly ONE undo step (commit before, commit after).
   A descriptor is {key, label(), active(), clear(), drive()} -- label() is only read while active() is true, and the
   optional drive() puts that one path into its active state, which is how verify_q300.py walks every path on the page
   and proves each one has a way out (one place per path, not a second list that could fall behind this one).
     NMSKShowAll.start({sources:[...], anchor, history, busy, phone, peek(key, on), frame(id)})
     .refresh()  .active()  .chips()  .clearAll()  .clearOne(key)  .drive(key)  .state()  .present(key)  .pop(spec, anchor)  .popClose()  .popState()
   Q452: a descriptor may also give items() -> [{id, name}], restore(id), frame (a function, or true for the engine's), note(), present()
   and group (the bar group holding its controls); a press on its chip lists them (see pop below). */
var NMSKShowAll = (function(){
  "use strict";
  var S = [], bar = null, allBtn = null, anchor = null, hist = null, busy = null, on = false, sig = "", tmr = 0;
  function okActive(s){ try { return !!s.active(); } catch (err){ return false; } }
  function okLabel(s){ try { return String(s.label() == null ? s.key : s.label()); } catch (err){ return s.key; } }
  function live(){ return S.filter(okActive); }
  function anyActive(){ return S.some(okActive); }
  function step(fn){                                     // one undo step: settle what came before, act, settle again
    if (hist && hist.commit) hist.commit();
    try { fn(); } catch (err){ if (window.console) console.error("showall", err); }
    if (hist && hist.commit) hist.commit();
    render();
  }
  function clearOne(key){
    var s = null;
    S.forEach(function(q){ if (q.key === key) s = q; });
    if (!s || !okActive(s)) return false;
    step(function(){ s.clear(); });
    return true;
  }
  function clearAll(){
    if (!anyActive()) return false;
    step(function(){ live().forEach(function(s){ try { s.clear(); } catch (err){} }); });
    var left = live();
    say(left.length ? "Still hidden: " + left.map(okLabel).join(", ") + "." : "Everything is shown again (Undo brings it back).");
    return true;
  }
  function say(m){
    var e = document.getElementById("hist-msg");           // the Q294 history's own one-line notice: one place for these, never two
    if (!e || !m) return;
    e.textContent = m; e.hidden = false;
    clearTimeout(say.t); say.t = setTimeout(function(){ e.hidden = true; }, 2600);
  }
  var XSVG = '<svg viewBox="0 0 24 24" width="12" height="12" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round"/></svg>';
  function render(){
    if (!on || !bar) return;
    var L = live(), s = L.map(function(x){ return x.key + "\u0001" + okLabel(x); }).join("\u0002");
    if (popSpec && popSpec.key.indexOf("sa:") === 0 && !L.some(function(x){ return "sa:" + x.key === popSpec.key; })) popClose();   /* its chip went: so does its list */
    else if (popSpec && popSpec.key.indexOf("sa:") === 0) popFill();
    if (s === sig) return;                                 // nothing visible changed: no DOM churn (this runs on a timer)
    sig = s;
    bar.innerHTML = "";
    bar.hidden = !L.length;
    if (!L.length){ if (allBtn) allBtn.hidden = true; return; }
    L.forEach(function(x){
      var c = document.createElement("span");
      c.className = "sa-chip"; c.setAttribute("data-sa", x.key); try { if (x.load && x.load()) c.setAttribute("data-load", ""); } catch (eL){}      /* Q482: only what the page itself hides at load */
      /* Q452: the chip itself is a button -- a press SHOWS what it stands for (the list below); its x still cancels it */
      var t = document.createElement("button"); t.type = "button"; t.className = "sa-t"; t.textContent = okLabel(x); t.setAttribute("dir", "auto");
      var nt = ""; try { nt = x.note ? String(x.note() || "") : ""; } catch (eN){ nt = ""; }      /* Q463: the one-line reason in the tooltip too (long-press on a phone) */
      t.title = "Show what this is: " + okLabel(x) + " (the x undoes it)" + (nt ? " — " + nt : ""); t.setAttribute("aria-haspopup", "dialog");
      t.setAttribute("aria-expanded", String(!!(popSpec && popSpec.key === "sa:" + x.key)));
      t.addEventListener("click", function(e){ e.stopPropagation(); present(x.key); });
      c.appendChild(t);
      var b = document.createElement("button");
      b.type = "button"; b.className = "sa-x"; b.innerHTML = XSVG;
      b.title = "Undo this one: " + okLabel(x); b.setAttribute("aria-label", b.title);
      b.addEventListener("click", function(e){ e.stopPropagation(); clearOne(x.key); });
      c.appendChild(b); bar.appendChild(c);
    });
    if (allBtn){
      allBtn.hidden = false;
      allBtn.title = "Show everything again: " + L.map(okLabel).join(", ") + " (one Undo step; Esc)";
      bar.appendChild(allBtn);
    }
  }
  /* Q452, owner (2026-12-11, translated): "if it says HIDDEN STRUCTURES or anything else, it must be cancelled by clicking the X, and be
     SHOWN when I click the button itself". One rule for every status chip: its x cancels what it stands for (as before); a press on the
     chip itself opens a small list of what it stands for -- each entry shown / framed / brought back on its own, the whole list at once --
     and, where the engine can, the hidden structures are drawn as a faint ghost in the model while the list is open (closing the list
     takes the ghost away; the ghost is never saved, undone or counted). pop(spec, anchor) is the one shared helper: these chips use it,
     and so do the selection's "Clear N" button and its chips (Q385 / Q409).
       spec {key, title, note, items() -> [{id, name}], restore(id), frame(id), peek(on), open:{label, run}, clear:{label, run}}
     Every change made from the list is one Undo step (commit before, commit after), as the x is. */
  var pop = null, popSpec = null, popAnchor = null, popSig = "", eng = {keys:[]};
  var GROUP = {q309sys:"systems", q309peel:"systems", q391mus:"systems", fat:"systems", peel:"systems", layers:"systems", preset:"systems",
               solo:"systems", imaging:"imaging", cut:"cut", slices:"cut"};      /* the bar group whose sheet holds the controls of that path */
  function hstep(fn){
    var h = hist || window.NMSKHistory || null;
    if (h && h.commit) h.commit();
    try { fn(); } catch (err){ if (window.console) console.error("showall pop", err); }
    if (h && h.commit) h.commit();
  }
  function popEl(){
    if (pop) return pop;
    pop = document.createElement("div");
    pop.id = "sa-pop"; pop.className = "sa-pop"; pop.hidden = true;
    pop.setAttribute("role", "dialog"); pop.setAttribute("aria-label", "What this chip stands for");
    pop.addEventListener("pointerdown", function(e){ e.stopPropagation(); });
    pop.addEventListener("click", function(e){ e.stopPropagation(); });
    (document.body || document.documentElement).appendChild(pop);
    /* a press anywhere else closes it (the chip that opened it toggles it itself) */
    document.addEventListener("pointerdown", function(e){
      if (!popSpec || pop.hidden) return;
      if (e.target && pop.contains(e.target)) return;
      var a = popAnchorEl(); if (a && e.target && a.contains && a.contains(e.target)) return;
      popClose();
    }, true);
    window.addEventListener("resize", function(){ if (popSpec) popPlace(); });
    return pop;
  }
  function popAnchorEl(){ try { return typeof popAnchor === "function" ? popAnchor() : popAnchor; } catch (e){ return null; } }
  function items(){ var L = []; try { L = (popSpec && popSpec.items && popSpec.items()) || []; } catch (e){ L = []; } return L; }
  function popFill(force){
    if (!popSpec || !pop) return;
    var S0 = popSpec, L = items(), title = typeof S0.title === "function" ? S0.title() : S0.title;
    var sg = title + "\u0001" + L.map(function(x){ return x.id + "\u0002" + x.name; }).join("\u0001");
    if (!force && sg === popSig) return;
    popSig = sg;
    pop.innerHTML = "";
    var hd = document.createElement("div"); hd.className = "sa-p-head";
    var h = document.createElement("b"); h.className = "sa-p-title"; h.textContent = title || ""; hd.appendChild(h);
    var x = document.createElement("button"); x.type = "button"; x.className = "sa-p-close"; x.innerHTML = XSVG;
    x.title = "סגור את הרשימה / Close this list"; x.setAttribute("aria-label", x.title);
    x.addEventListener("click", function(){ popClose(); }); hd.appendChild(x); pop.appendChild(hd);
    var note = typeof S0.note === "function" ? S0.note() : S0.note;
    if (note){ var p = document.createElement("p"); p.className = "sa-p-note"; p.textContent = note; pop.appendChild(p); }
    if (L.length){
      var ul = document.createElement("ul"); ul.className = "sa-p-list";
      var MAXN = 200;
      L.slice(0, MAXN).forEach(function(it){
        var li = document.createElement("li"); li.setAttribute("data-id", String(it.id));
        var n = document.createElement(S0.frame ? "button" : "span"); n.className = "sa-p-name"; n.textContent = it.name || String(it.id);
        if (S0.frame){ n.type = "button"; n.title = "הראה במודל / Turn the view to it"; n.addEventListener("click", function(){ S0.frame(it.id); }); }
        li.appendChild(n);
        if (S0.frame){
          var f = document.createElement("button"); f.type = "button"; f.className = "sa-p-b sa-p-frame"; f.textContent = "מקד / Frame";
          f.title = "Turn the view to " + (it.name || it.id); f.addEventListener("click", function(){ S0.frame(it.id); }); li.appendChild(f);
        }
        if (S0.restore){
          var r = document.createElement("button"); r.type = "button"; r.className = "sa-p-b sa-p-show"; r.textContent = S0.restoreLabel || "הצג / Show";
          r.title = (S0.restoreTitle || "Bring it back") + ": " + (it.name || it.id) + " (one Undo step)";
          r.addEventListener("click", function(){ hstep(function(){ S0.restore(it.id); }); render(); popFill(); if (popSpec === S0 && !items().length) popClose(); });
          li.appendChild(r);
        }
        ul.appendChild(li);
      });
      pop.appendChild(ul);
      if (L.length > MAXN){ var m = document.createElement("p"); m.className = "sa-p-note"; m.textContent = "+" + (L.length - MAXN) + " more"; pop.appendChild(m); }
    }
    var ft = document.createElement("div"); ft.className = "sa-p-foot";
    if (S0.open){ var o = document.createElement("button"); o.type = "button"; o.className = "sa-p-b sa-p-open"; o.textContent = S0.open.label;
      o.addEventListener("click", function(){ popClose(); S0.open.run(); }); ft.appendChild(o); }
    if (S0.clear){ var c = document.createElement("button"); c.type = "button"; c.className = "sa-p-b sa-p-all"; c.textContent = S0.clear.label;
      c.addEventListener("click", function(){ popClose(); S0.clear.run(); }); ft.appendChild(c); }
    if (ft.firstChild) pop.appendChild(ft);
    popPlace();
  }
  function popPlace(){
    if (!pop || pop.hidden) return;
    var a = popAnchorEl(), vw = window.innerWidth, vh = window.innerHeight;
    var r = a && a.isConnected ? a.getBoundingClientRect() : {left:8, top:vh - 60, bottom:vh - 30};
    var narrow = vw <= 560, w = narrow ? vw - 8 : Math.min(340, vw - 16);
    pop.style.width = w + "px";
    pop.style.maxHeight = Math.round(Math.max(140, Math.min(vh * 0.46, 380))) + "px";
    var h = pop.offsetHeight || 160, left = narrow ? 4 : Math.max(8, Math.min(vw - w - 8, r.left));
    var top = r.top - h - 6; if (top < 8) top = Math.min(vh - h - 8, r.bottom + 6);
    pop.style.left = Math.round(left) + "px"; pop.style.top = Math.round(Math.max(4, top)) + "px";
  }
  function popClose(){
    var S0 = popSpec; popSpec = null; popSig = "";
    if (pop) pop.hidden = true;
    var a = popAnchor; popAnchor = null;
    try { var ae = typeof a === "function" ? a() : a; if (ae && ae.setAttribute) ae.setAttribute("aria-expanded", "false"); } catch (e){}
    if (S0 && S0.peek){ try { S0.peek(false); } catch (e){} }
    return !!S0;
  }
  function popOpen(spec, anchorEl){
    if (!spec || !spec.key) return false;
    if (popSpec && popSpec.key === spec.key){ popClose(); return false; }      /* the same chip again: a toggle */
    popClose();
    popEl(); popSpec = spec; popAnchor = anchorEl || null; pop.hidden = false;
    try { var ae = popAnchorEl(); if (ae && ae.setAttribute) ae.setAttribute("aria-expanded", "true"); } catch (e){}
    if (spec.peek){ try { spec.peek(true); } catch (e){} }
    popFill(true);
    return true;
  }
  function chipSpec(s){
    var key = s.key, g = s.group || GROUP[key], G = window.NMSKGroups;
    var hasG = !!(g && G && G.open && G.groups && G.groups().some(function(q){ return q.key === g; }));
    var fr = typeof s.frame === "function" ? s.frame : (s.frame === true && eng.frame ? eng.frame : null);
    return {key:"sa:" + key, title:function(){ return okLabel(s); },
      note:function(){ try { return s.note ? s.note() : null; } catch (e){ return null; } },
      items:s.items ? function(){ return s.items() || []; } : null,
      restore:s.restore ? function(id){ s.restore(id); } : null, frame:fr,
      peek:eng.peek && eng.keys.indexOf(key) >= 0 ? function(on){ eng.peek(key, on); } : null,
      open:s.present ? {label:s.presentLabel || "פתח / Open its controls", run:s.present} :
           hasG ? {label:"פתח את הבקרות / Open its controls", run:function(){ G.open(g); }} : null,
      clear:{label:"בטל / Undo it (x)", run:function(){ clearOne(key); }}};
  }
  function present(key){
    var s = null; S.forEach(function(q){ if (q.key === key) s = q; });
    if (!s || !okActive(s)) return false;
    return popOpen(chipSpec(s), function(){ return bar && bar.querySelector('.sa-chip[data-sa="' + key + '"] .sa-t'); });
  }
  /* Q452: an open list takes the FIRST Escape. Registered when this script loads -- before the panels' and the selection's own Escape
     handlers (a capture listener on window runs in the order it was added) -- so it is never a panel behind it that the key closes. */
  try { window.addEventListener("keydown", function(e){
    if (e.key !== "Escape" || !popSpec || e.altKey || e.ctrlKey || e.metaKey || typing(e.target)) return;
    popClose(); e.preventDefault(); e.stopImmediatePropagation();
  }, true); } catch (err0){}
  function typing(t){ var g = t && t.tagName; return g === "INPUT" || g === "TEXTAREA" || g === "SELECT" || (t && t.isContentEditable); }
  function blocked(t){
    if (typing(t)) return true;
    if (busy){ try { if (busy()) return true; } catch (err){} }
    var m = document.querySelector(".modal.open, [role=dialog][open]");
    return !!m;
  }
  function onKey(e){
    if (window.NMSKWin && NMSKWin.esc && NMSKWin.esc(e)) return;   /* Q496: an open window takes Escape before "show everything" */
    if (!on || e.key !== "Escape" || e.altKey || e.ctrlKey || e.metaKey) return;
    if (blocked(e.target)) return;
    if (!anyActive()) return;                              // nothing is hidden: leave Escape to the page's own deselect
    clearAll();
    e.preventDefault(); e.stopImmediatePropagation();      // a SECOND Escape then reaches the deselect, as before
  }
  var api = {
    start:function(opt){
      opt = opt || {};
      if (on) return api;
      S = (opt.sources || []).filter(function(s){ return s && s.key && typeof s.active === "function" && typeof s.clear === "function"; });
      hist = opt.history || window.NMSKHistory || null; busy = opt.busy || null; anchor = opt.anchor || null;
      eng = {peek:typeof opt.peek === "function" ? opt.peek : null, keys:(opt.peekKeys || []).slice(), frame:typeof opt.frame === "function" ? opt.frame : null};   /* Q452 */
      bar = document.createElement("div");
      bar.id = "sa-bar"; bar.className = "sa-bar"; bar.hidden = true;
      bar.setAttribute("role", "group"); bar.setAttribute("aria-label", "What is hidden now, and how to get it back");
      bar.setAttribute("aria-live", "polite");
      allBtn = document.createElement("button");
      allBtn.type = "button"; allBtn.id = "sa-all"; allBtn.className = "sa-all"; allBtn.hidden = true;
      allBtn.textContent = "Show everything";
      allBtn.addEventListener("click", function(e){ e.stopPropagation(); clearAll(); });
      document.body.appendChild(bar);
      window.addEventListener("keydown", onKey, true);
      var place = function(){
        if (!anchor || !anchor.getBoundingClientRect) return;
        var r = anchor.getBoundingClientRect(), h = bar.offsetHeight || 34;
        if (!(r.width > 40 && r.height > 40)) return;
        bar.style.left = Math.max(4, r.left + 8) + "px";
        bar.style.top = Math.max(4, Math.min(window.innerHeight - h - 4, r.bottom - h - 8)) + "px";
        bar.style.maxWidth = Math.max(120, r.width - 150) + "px";   // never runs under the Q294 undo / redo / reset group at the other corner
        /* Q335, owner's phone: "hidden: N", "Show everything", the zoom chip and the page title piled up on each other at
           the bottom. On a narrow screen the bar is ONE row ("Show all"), and it ends before a zoom chip on that row (or
           sits just above one at its left); the title steps aside in the stylesheet while the bar is shown. */
        var narrow = window.innerWidth <= 560 || (window.innerHeight <= 500 && window.innerWidth <= 900);   /* Q482: or a phone held sideways */
        if (allBtn){ var lab = narrow ? "Show all" : "Show everything"; if (allBtn.textContent !== lab) allBtn.textContent = lab; }
        bar.classList.toggle("sa-row", narrow);
        if (narrow){
          var top = parseFloat(bar.style.top) || 0, maxW = r.width - 16;
          [].slice.call(document.querySelectorAll(".pz-chip")).forEach(function(z){
            if (z.hidden || !z.getClientRects().length || getComputedStyle(z).visibility === "hidden") return;
            var q = z.getBoundingClientRect();
            if (q.bottom < top - 2 || q.top > top + h + 2) return;          // not on this row
            if (q.left > r.left + 140) maxW = Math.min(maxW, q.left - r.left - 16);
            else top = Math.max(4, q.top - h - 6);
          });
          bar.style.top = top + "px"; bar.style.maxWidth = Math.max(120, maxW) + "px";
        }
      };
      window.addEventListener("resize", place);
      setInterval(place, 700); setTimeout(place, 0);
      if (hist && hist.onChange) hist.onChange(function(){ render(); });
      tmr = setInterval(render, 450);                      // the engines change these flags without an event of their own
      on = true; render();
      return api;
    },
    /* Q301: a path owned by a MODULE rather than by the engine's glue (the render style, the depth peel, the fat)
       cannot be in a list built before it started, so it registers itself here, with the same descriptor. */
    add:function(s){
      if (!s || !s.key || typeof s.active !== "function" || typeof s.clear !== "function") return false;
      S = S.filter(function(q){ return q.key !== s.key; });
      S.push(s); sig = ""; render();
      return true;
    },
    refresh:render,
    active:anyActive,
    chips:function(){ return live().map(function(x){ return {key:x.key, label:okLabel(x)}; }); },
    clearAll:clearAll, clearOne:clearOne,
    drive:function(key){                                   // verification only: put one path into its active state
      var s = null;
      S.forEach(function(q){ if (q.key === key) s = q; });
      if (!s || typeof s.drive !== "function") return false;
      step(function(){ s.drive(); });
      return okActive(s);
    },
    keys:function(){ return S.map(function(s){ return s.key; }); },
    /* Q452: a press on a chip shows what it stands for; pop() is the same list for any other chip on the page */
    present:present, pop:popOpen, popClose:popClose,
    popState:function(){ var L = popSpec ? items() : [];
      return {open:!!(popSpec && pop && !pop.hidden), key:popSpec ? popSpec.key : null, n:L.length, ids:L.slice(0, 50).map(function(x){ return x.id; }),
              frame:!!(popSpec && popSpec.frame), restore:!!(popSpec && popSpec.restore), open2:!!(popSpec && popSpec.open), peek:!!(popSpec && popSpec.peek)}; },
    state:function(){ return {on:on, n:S.length, chips:api.chips()}; }
  };
  return api;
})();
