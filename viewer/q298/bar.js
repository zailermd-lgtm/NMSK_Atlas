/* Q298: the one row of controls under the search box. Progressive disclosure, phone first: nothing is shown until it has
   something to do. It carries, in this order, only when relevant:
     the result count and "Mark all N"                 (a search is running and matched something)
     a group chip per matching group, "Mark the group" (the query named a textbook group: "hamstrings", "rotator cuff")
     the three expansions of the selected structure    (a structure is selected)
     "Add by tapping the model"                        (always; it drives the engine's existing Mark-mode button)
     a note row                                        (the query named something the project cites but ships no mesh for)
   It is created in JS and inserted after the engine's own search box, so neither engine's layout had to be rebuilt. */
function NMSKQ298Bar(E, D, H){
  "use strict";
  var esc = H.esc, say = H.say;
  var root = document.createElement("div");
  root.className = "q8-bar";
  root.id = "q8-bar";
  root.innerHTML =
    '<div class="q8-row" id="q8-res" hidden>' +
      '<span class="q8-n" id="q8-count"></span>' +
      '<button type="button" class="q8-b" id="q8-all">Select all</button>' +
      '<button type="button" class="q8-b" id="q8-range" aria-pressed="false" title="Select a run of rows: tap the first, then the last (Shift-click on a desktop does the same)">Range</button>' +
      '<button type="button" class="q8-b" id="q8-onmodel" aria-pressed="false" title="While on, a tap or click on the model adds that structure to the selected set (Shift / Ctrl-click and a long press already do this at any time)">On model</button>' +
    '</div>' +
    '<div class="q8-row" id="q8-groups" hidden></div>' +
    '<div class="q8-row" id="q8-exp" hidden>' +
      '<span class="q8-n" id="q8-selname"></span>' +
      '<button type="button" class="q8-b" id="q8-adj">Adjacent</button>' +
      '<button type="button" class="q8-b" id="q8-rel">Related</button>' +
      '<button type="button" class="q8-b" id="q8-grp">Functional group</button>' +
      '<span class="q8-cont" id="q8-cont" hidden dir="rtl"></span>' +       /* Q460: a nerve's proximal / distal continuation (rows from the name card) */
    '</div>' +
    '<div class="q8-menu" id="q8-menu" hidden></div>' +
    '<div class="q8-q306" id="q8-q306" hidden></div>' +      /* Q306: the approximate-match line and the concept rows */
    '<p class="q8-note" id="q8-notes" hidden></p>' +
    '<p class="q8-status" id="q8-status" aria-live="polite"></p>';
  var box = E.box();
  if (box && box.parentNode) box.parentNode.insertBefore(root, box.nextSibling);
  else document.body.appendChild(root);
  /* On a phone both engines CLOSE the panel that holds the search box as soon as you pick a structure (the Z engine's
     closeSheet(), the own engine's own panel), so the three expansions would sit inside a hidden panel exactly when you
     want them. The expansion row, its menu and its status line therefore move to a floating strip at the bottom of the
     screen whenever the bar's own container is not on screen, and move back when it is. */
  var floatBox = document.createElement("div");
  floatBox.className = "q8-float";
  floatBox.id = "q8-float";
  floatBox.hidden = true;
  document.body.appendChild(floatBox);

  var $ = function(id){ return document.getElementById(id); };
  var MULTI = null, EXP = null, lastRes = null, shown = [];

  function wire(m, x){
    MULTI = m; EXP = x;
    $("q8-all").addEventListener("click", function(){ MULTI.markAllResults(lastRes); });
    $("q8-range").addEventListener("click", function(){ MULTI.toggleRange(); });
    $("q8-onmodel").addEventListener("click", function(){ MULTI.toggleOnModel(); });
    $("q8-adj").addEventListener("click", function(){ EXP.run("adj"); });
    $("q8-rel").addEventListener("click", function(){ EXP.run("rel"); });
    $("q8-grp").addEventListener("click", function(){ EXP.run("grp"); });
    setInterval(function(){ selRow(); }, 700);          // the card can be opened from the model, not only from the list
  }

  function update(res, shownIds){
    lastRes = res; shown = shownIds || [];
    var n = res ? res.ids.length : 0, q = res ? res.q : "";
    var rb = $("q8-res");
    rb.hidden = !(q && n);
    if (!rb.hidden){
      $("q8-count").textContent = n === 1 ? "1 match" : n + " matches";
      $("q8-all").textContent = "Select all " + n;
      $("q8-all").disabled = !E.sel();
    }
    var gb = $("q8-groups");
    var gs = res ? res.groups : [];
    gb.hidden = !gs.length;
    if (gs.length){
      gb.innerHTML = gs.map(function(g, i){
        return '<button type="button" class="q8-g" data-g="' + i + '" title="' + esc(g.why + (g.src ? " — " + g.src : "")) +
               '">' + esc(g.name) + ' <span class="q8-n">' + g.ids.length + '</span>' +
               (g.inferred ? ' <span class="q8-inf">inferred</span>' : "") + "</button>";
      }).join("");
      Array.prototype.forEach.call(gb.querySelectorAll("[data-g]"), function(b){
        b.addEventListener("click", function(){
          var g = gs[+b.getAttribute("data-g")];
          MULTI.markIds(g.ids, "the group " + g.name, g.src, g.inferred, g.why);
        });
      });
    }
    var nb = $("q8-notes");
    var ns = res ? res.notes : [];
    nb.hidden = !ns.length;
    if (ns.length){
      nb.innerHTML = ns.map(function(x){
        return "<b>" + esc(x.name) + "</b> — no mesh on this page. " + esc(x.why) +
               " This project's name for it: <i>" + esc(x.canon) + "</i>." +
               (x.offer && x.offer.length
                 ? " It offers " + x.offer.length + " structure" + (x.offer.length === 1 ? "" : "s")
                   + " this page does carry."
                 : "");
      }).join("<br>");
    }
    /* Q306 says the two things the matcher cannot: that a result set is only an approximate match, and
       that a query was a CONCEPT rather than a structure. Guarded, so a page built without the Q306
       module or its block behaves exactly as it did before. */
    if (window.NMSKQ306){
      NMSKQ306.render(res, $("q8-q306"), {data:function(){ return D; },
                                           markIds:function(ids, what, src, inf, why){
        if (MULTI) MULTI.markIds(ids, what, src, inf, why); }});
    }
    selRow();
  }

  /* "off screen" means display:none somewhere up the tree OR scrolled/laid out outside the viewport: on a phone the
     panel that holds the search box is sometimes hidden and sometimes just pushed off, and either way the expansion
     row has to come to the user. */
  function hidden(){
    if (!root.offsetParent && !root.getClientRects().length) return true;
    var r = root.getBoundingClientRect();
    if (!r.width || !r.height) return true;
    var w = window.innerWidth || 0, h = window.innerHeight || 0;
    return r.bottom <= 8 || r.top >= h - 8 || r.right <= 8 || r.left >= w - 8;
  }
  /* Q335, owner: "the assignment to functional groups / adjacent / related can open either next to the organ's name or at
     the very bottom of the screen ... no more room than the buttons on it, and certainly not a whole row." Where it opens
     is asked of a neutral hook, window.NMSKQ8Host(): an element (the name card's own slot), "bottom" (the strip at the
     bottom of the screen) or nothing (the old rule: under the search box when that is on screen, else the strip). */
  function host(){
    var h = null;
    try { h = typeof window.NMSKQ8Host === "function" ? window.NMSKQ8Host() : null; } catch (err){ h = null; }
    return h;
  }
  function reparent(){
    var dock = hidden() ? floatBox : root, h = host();
    if (h === "bottom") dock = floatBox;
    /* Q553: on a phone and a tablet the Search sheet is one scrolling column, and what stood between the box and the rows filled it: "tibial" had
       the card of medial tibial stress syndrome above its 47 structures, and after a pick the picked structure's Adjacent / Related lines stood
       above the next search's rows. No row was on the screen. While a query has rows, both stand after them, in `late`; a concept named in full,
       or a query without a real match, keeps the concept rows on top. */
    var rowsEl = $("list"), home = !!(root.closest && root.closest("#q301-sheet,#q301-park")), answers = null;
    if (home && rowsEl && rowsEl.parentNode === root.parentNode && window.innerWidth <= 900 && lastRes && lastRes.q && lastRes.ids && lastRes.ids.length){
      answers = $("q8-late");
      if (!answers){ answers = document.createElement("div"); answers.id = "q8-late"; answers.className = "q8-bar"; }
      if (answers.previousSibling !== rowsEl) rowsEl.parentNode.insertBefore(answers, rowsEl.nextSibling);
    }
    var eb = $("q8-exp"), mn = $("q8-menu"), st = $("q8-status"), to = (h && h.appendChild) ? h : (dock === root && answers) || dock;
    if (eb && mn && st && eb.parentNode !== to){ to.appendChild(eb); to.appendChild(mn); to.appendChild(st); }
    /* Q306's lines go with them, and for the same reason: on a phone both engines close the panel that
       holds the search box, so a concept card left in `root` would sit inside a hidden panel exactly when
       the user wants it -- which is the trap Q298 recorded for its own expansion row, and which Q306's
       first browser run fell into (the card's button was never visible and the press timed out).
       Q553: not where the box lives in the Search sheet. There the concept rows stay with the box: they answer what was typed in it, Search
       brings them back, and a pick, which closes the sheet on a narrow screen, must not lay them over the model as a strip. */
    var q6 = $("q8-q306"), dock6 = !home ? dock : answers && window.NMSKQ306 && NMSKQ306.second && NMSKQ306.second(lastRes) ? answers : root;
    if (q6 && !q6.hidden && q6.parentNode !== dock6) dock6.insertBefore(q6, eb && eb.parentNode === dock6 ? eb : null);
    floatBox.hidden = dock !== floatBox || ((!eb || eb.hidden || eb.parentNode !== floatBox) && (!q6 || q6.hidden || q6.parentNode !== floatBox));
    /* Q306 reserves the strip's height in the scrolling panel, and the height is only knowable once the
       strip holds what it is going to hold -- so it is measured here, after the move, not in render(). */
    if (window.NMSKQ306 && NMSKQ306.band) NMSKQ306.band();
  }
  var lastSel = null;
  function selRow(){
    var eb = $("q8-exp"), id = E.selected();
    /* Q335, owner: "after another structure is selected the box still shows the previous structure's explanation" -- a
       new selection clears the line and the open menu, which were about the old one */
    if (id !== lastSel){ lastSel = id; closeMenu(); var st0 = $("q8-status"); if (st0) st0.textContent = ""; }
    if (!id || !EXP){ eb.hidden = true; reparent(); closeMenu(); return; }
    var c = EXP.counts(id);
    eb.hidden = false;
    $("q8-selname").textContent = EXP.nameOf(id);
    if (window.NMSKVariants && NMSKVariants.decorate) NMSKVariants.decorate($("q8-selname"), id);      /* Q508: the variant badge + Variants... */
    [["q8-adj", c.adj, "Adjacent"], ["q8-rel", c.rel, "Related"], ["q8-grp", c.grp, "Functional group"]]
      .forEach(function(t){
        var b = $(t[0]);
        b.textContent = t[2] + (t[1] ? " · " + t[1] : "");
        b.disabled = !t[1] || !E.sel();
      });
    contRow(id);
    reparent();
  }
  /* Q460, owner: "When clicking a nerve, there should be an option in ADJACENT to mark the distal and/or proximal continuation". The rows, their
     counts, their reasons when greyed and the marking itself are the name card's (NMSKQuick.cont: the page's nerve registry, our stated rule);
     this row only draws them beside Adjacent, so the two places can never disagree. */
  var contSig = "", contItems = [];
  function contRow(id){
    var host = $("q8-cont"); if (!host) return;
    var Qk = window.NMSKQuick, L = null;
    try { L = Qk && Qk.cont && id ? Qk.cont(id) : null; } catch (err){ L = null; }
    L = (L || []).filter(function(x){ return !x.head && /^cont-(up|dn|both|nodata|none|load)$/.test(x.key || ""); });
    var sig = id + "|" + L.map(function(x){ return x.key + (x.off ? "0" : "1") + (x.badge || ""); }).join(",");
    if (sig === contSig) return;
    contSig = sig; contItems = L; host.innerHTML = "";
    host.hidden = !L.length;
    L.forEach(function(x, i){
      var b = document.createElement("button"); b.type = "button"; b.className = "q8-b q8-cb"; b.setAttribute("data-cont", x.key);
      var lab = x.key === "cont-up" ? "\u2191 \u05e4\u05e8\u05d5\u05e7\u05e1\u05d9\u05de\u05dc\u05d9" : x.key === "cont-dn" ? "\u2193 \u05d3\u05d9\u05e1\u05d8\u05dc\u05d9" : x.key === "cont-both" ? "\u2195 \u05e9\u05e0\u05d9\u05d4\u05dd" : "\u05d4\u05de\u05e9\u05da \u05d4\u05e2\u05e6\u05d1";
      b.textContent = lab + (x.badge && !x.off ? " \u00b7 " + x.badge : "");
      b.title = (x.off ? x.why : x.title) || "";
      if (x.off){ b.setAttribute("aria-disabled", "true"); b.classList.add("q8-off"); }
      b.addEventListener("click", function(ev){ ev.stopPropagation(); var it = contItems[i]; if (!it) return; if (it.off){ say(it.why || ""); return; } try { it.run(id); } catch (err){} contSig = ""; contRow(id); });
      host.appendChild(b);
    });
  }

  function menu(html, bind){
    var m = $("q8-menu");
    m.innerHTML = html; m.hidden = false;
    reparent();
    if (bind) bind(m);
  }
  function closeMenu(){ var m = $("q8-menu"); if (m){ m.hidden = true; m.innerHTML = ""; } }

  function pressed(id, v){ var b = $(id); if (b) b.setAttribute("aria-pressed", String(!!v)); }

  return {wire:wire, update:update, menu:menu, closeMenu:closeMenu, pressed:pressed, refresh:selRow,
          shown:function(){ return shown.slice(); }, root:root};
}
