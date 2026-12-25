/* Q483, owner (2026-12-25, translated): "all explanation text, expansions and the like must be a collapsible window, for example with a small
   arrow button at the side, plus the option to change the width of the window that opens."
   One mechanism for the whole page. A box = a heading row (the text's title, its short honesty badges, an arrow at the side) and the text itself,
   the module's OWN element moved under the row: its id, its handlers and later changes of its text go on working.
     - default (our convention): folded on a phone, open on a desktop screen (a rule marked desk:0 -- the long notes that were already folded
       under "More" since Q393 -- starts folded there too).
     - open, the text has a handle on its free edge (the side away from the screen's edge) that sets its WIDTH: 160 px to 70 % of the screen
       (or the panel's own width where that is more; never past the screen's edge); arrow keys on the handle do the same by 16 px, a double click / double tap goes back to the panel's
       width. Wider than its panel, the text stands out over the model (top layer) and keeps its place in the panel, so it never lies on the
       panel's controls. On an upright phone the text has the whole width and there is no handle.
     - the folded state (desktop and phone apart) and the width of each box are kept in this browser; without storage, for this visit.
   Which texts: RULES below (selector -> title, badge); a private add-on adds its own with add(). Names, values, controls, warnings and live status
   lines are not in the rules: they stay in sight. A text of a rule under MIN characters is left as it is (it is no longer than a row).
     - an explanation that was already a <details> of its module (rule det:1) keeps it: the summary becomes the row, folded until it is opened.
       A long overlay with <h3> headings (rule h3:1) becomes one box per heading.
     - honesty words of the text (simulated, rule-based, our convention, recalled / unverified, not clinical guidance ...) stay on the row as
       short badges, folded or not: HONEST below reads them from the text itself, so a badge never says what the text does not.
     NMSKInfoBox.add([{sel, key, one, t, badge, desk, ph, min, det, h3}])  .wrap(node | nodes, rule)  .scan(root)  .set(key, open)  .width(key, px)  .reset()  .state() */
var NMSKInfoBox = (function(){
  "use strict";
  var KEY = "nmsk.infobox.v1", MIN = 60, WMIN = 160, WMAX = 0.7, STEP = 16, ST = null, RULES = [], n = 0, pops = [], tick = 0, started = false, sel = "";
  var PHMQ = "(max-width:760px),(max-width:960px) and (max-height:500px)";
  var ARROW = '<svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M5.5 2.5 11 8l-5.5 5.5" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  function st(){ if (!ST){ ST = {}; try { var o = JSON.parse(localStorage.getItem(KEY) || "null"); if (o && typeof o === "object") ST = o; } catch (err){} } return ST; }
  function save(){ try { localStorage.setItem(KEY, JSON.stringify(ST || {})); } catch (err){} }
  function rec(k){ var s = st(); return s[k] && typeof s[k] === "object" ? s[k] : (s[k] = {}); }
  function phone(){ try { return window.matchMedia(PHMQ).matches; } catch (err){ return window.innerWidth <= 760; } }
  function upright(){ return phone() && window.innerHeight >= window.innerWidth; }
  function slot(){ return phone() ? "p" : "d"; }
  function mk(tag, cls){ var e = document.createElement(tag); e.className = cls; return e; }
  function isOpen(x){ var v = (st()[x.k] || {})[slot()]; return v == null ? (x.d ? x.d.open : phone() ? x.r.ph === 1 : x.r.desk !== 0) : !!v; }
  function of(e){ return e && e.__ibx; }
  function boxes(){ return Array.prototype.map.call(document.querySelectorAll(".ibx"), of).filter(Boolean); }
  /* ---------- fold / unfold ---------- */
  function paint(x, open){
    x.open = open; x.box.setAttribute("data-open", open ? "1" : "0"); x.a.setAttribute("aria-expanded", String(open)); if (x.d){ if (x.d.open !== open) x.d.open = open; } else x.p.hidden = !open;
    x.a.title = open ? "קפל את ההסבר (Fold)" : "פתח את ההסבר (Unfold)";
    tall(x); if (open) size(x); else unpop(x);
  }
  function toggle(x, open){ rec(x.k)[slot()] = open ? 1 : 0; save(); paint(x, open); }
  /* ---------- the width ---------- */
  function frame(x){                                                          /* the panel the box stands in: the outermost fixed / absolute ancestor of a normal size */
    var e = x.box.parentElement, f = null;
    while (e && e !== document.body){ var p = getComputedStyle(e).position; if (p === "fixed" || p === "absolute" || e.classList.contains("inn-side") || e.classList.contains("mm-side")){ var r = e.getBoundingClientRect(); if (r.width < window.innerWidth * 0.85) f = e; } e = e.parentElement; }
    return f || x.box.parentElement;
  }
  function zoomOf(e, prop){                                                   /* screen px per css px of e (its panel may be drawn smaller, by zoom or by a transform): measured, not computed */
    var o = e.style.getPropertyValue(prop), i = e.style.getPropertyPriority(prop), r; e.style.setProperty(prop, "200px", "important"); r = e.getBoundingClientRect();
    if (o) e.style.setProperty(prop, o, i); else e.style.removeProperty(prop); return (prop === "width" ? r.width : r.height) / 200 || 1;
  }
  function room(x){                                                           /* which side is free, and how wide the text can go */
    var b = x.box.getBoundingClientRect(), f = frame(x).getBoundingClientRect(), vw = document.documentElement.clientWidth || window.innerWidth, left = (f.left + f.right) / 2 > vw / 2;
    return {side:left ? "l" : "r", in:b.width, max:Math.round(Math.min(Math.max(vw * WMAX, b.width), left ? Math.max(b.right - 8, b.width) : Math.max(vw - 8 - b.left, b.width))), l:b.left, r:b.right};
  }
  function tall(x){ if (!x.box.getClientRects().length) return; var z = phone() ? zoomOf(x.a, "min-height") : 1; if (z < 0.99) x.a.style.setProperty("min-height", Math.ceil(40 / z) + "px", "important"); else x.a.style.removeProperty("min-height"); }      /* a panel drawn smaller: the row is still 40 px to a finger */
  function size(x){
    if (!x.open || !x.box.isConnected || !x.box.getClientRects().length) return;
    var R = x.R = room(x), h = !upright() && R.max > WMIN + 40, w = (st()[x.k] || {}).w;
    x.box.setAttribute("data-side", R.side); x.box.setAttribute("data-w", h ? "1" : "0");
    if (!h || !w){ unpop(x); x.p.style.width = ""; aria(x, Math.round(R.in), R.max); return; }
    w = Math.max(WMIN, Math.min(R.max, w)); x.z = zoomOf(x.p, "width");
    if (w > R.in + 1 && x.p.showPopover) pop(x, w); else { unpop(x); x.p.style.width = Math.round(Math.min(w, R.in) / x.z) + "px"; }
    aria(x, Math.round(w), R.max);
  }
  function aria(x, w, max){ x.w = w; var a = {valuenow:w, valuemin:WMIN, valuemax:Math.max(WMIN, max)}; Object.keys(a).forEach(function(k){ x.h.setAttribute("aria-" + k, String(a[k])); }); }
  function setW(x, w){ if (w == null) delete rec(x.k).w; else rec(x.k).w = Math.round(Math.max(WMIN, Math.min((x.R || room(x)).max, w))); size(x); }
  /* the colour the text stands on in its panel, for the time it stands out of it */
  function ground(e){ for (; e && e.nodeType === 1; e = e.parentElement){ var c = getComputedStyle(e).backgroundColor, m = /rgba?\(([\d.]+)[, ]+([\d.]+)[, ]+([\d.]+)(?:[,/ ]+([\d.]+))?/.exec(c); if (m && (m[4] == null || +m[4] > 0.5)) return "rgb(" + m[1] + "," + m[2] + "," + m[3] + ")"; } return "#fff"; }
  function pop(x, w){
    if (!x.pop){
      x.p.style.background = ground(x.box); x.p.style.color = getComputedStyle(x.box).color; x.p.setAttribute("popover", "manual");
      try { x.p.showPopover(); } catch (err){ x.p.removeAttribute("popover"); x.p.style.width = ""; return; }
      x.z = zoomOf(x.p, "width"); x.pop = true; pops.push(x); x.box.setAttribute("data-pop", "1");
      if (!tick) tick = setInterval(follow, 100);
    }
    x.p.style.width = Math.round(w / x.z) + "px"; x.s.style.height = x.p.offsetHeight + "px"; place(x);
  }
  function unpop(x){
    if (!x.pop) return;
    x.pop = false; pops = pops.filter(function(y){ return y !== x; }); if (!pops.length){ clearInterval(tick); tick = 0; }
    try { if (x.p.isConnected) x.p.hidePopover(); } catch (err){}
    x.p.removeAttribute("popover"); ["left", "top", "background", "color", "clip-path", "visibility", "width"].forEach(function(k){ x.p.style.removeProperty(k); }); x.box.removeAttribute("data-pop"); x.s.style.height = "";
  }
  function place(x){
    var s = x.s.getBoundingClientRect(), p = x.p.getBoundingClientRect(), z = x.z, top = 0, bot = window.innerHeight, e = x.box.parentElement;
    for (; e && e !== document.body; e = e.parentElement){ var o = getComputedStyle(e).overflowY; if (o === "auto" || o === "scroll" || o === "hidden"){ var r = e.getBoundingClientRect(); top = Math.max(top, r.top); bot = Math.min(bot, r.bottom); } }
    x.p.style.left = Math.round((x.R.side === "l" ? s.right - p.width : s.left) / z) + "px"; x.p.style.top = Math.round(s.top / z) + "px";
    var ct = Math.max(0, top - s.top), cb = Math.max(0, s.top + p.height - bot), off = !s.width || ct + cb >= p.height - 4;
    x.p.style.visibility = off ? "hidden" : ""; x.p.style.clipPath = !off && ct + cb > 0 ? "inset(" + (ct / z) + "px -30px " + (cb / z) + "px -30px)" : "";
  }
  function follow(){ pops.slice().forEach(function(x){ if (!x.box.isConnected){ unpop(x); return; } if (!x.box.getClientRects().length) return; var h = x.p.offsetHeight + "px"; if (x.s.style.height !== h) x.s.style.height = h; place(x); }); }
  function wire(x){
    var h = x.h, d = null, tap = 0;
    h.addEventListener("pointerdown", function(e){
      if (e.button > 0) return; e.stopPropagation(); e.preventDefault(); x.R = room(x);
      d = {x:e.clientX, w:x.p.getBoundingClientRect().width, id:e.pointerId, m:0}; try { h.setPointerCapture(e.pointerId); h.focus({preventScroll:true}); } catch (err){} h.classList.add("on"); document.documentElement.classList.add("ibx-drag");
    });
    h.addEventListener("pointermove", function(e){ if (!d || e.pointerId !== d.id) return; e.stopPropagation(); var m = x.R.side === "l" ? d.x - e.clientX : e.clientX - d.x; if (!d.m && Math.abs(m) < 3) return; d.m = 1; setW(x, d.w + m); });
    function up(e){ if (!d) return; e.stopPropagation(); var moved = d.m; d = null; h.classList.remove("on"); document.documentElement.classList.remove("ibx-drag"); if (moved){ save(); tap = 0; return; } if (e.type === "pointerup"){ var t = Date.now(); if (t - tap < 400){ tap = 0; setW(x, null); save(); } else tap = t; } }
    h.addEventListener("pointerup", up); h.addEventListener("pointercancel", up); h.addEventListener("click", function(e){ e.stopPropagation(); });
    h.addEventListener("keydown", function(e){
      var k = e.key, s = k === "ArrowLeft" ? -1 : k === "ArrowRight" ? 1 : 0; if (!s && k !== "Home" && k !== "Enter") return;
      e.preventDefault(); e.stopPropagation(); x.R = room(x); if (s) setW(x, x.p.getBoundingClientRect().width + (x.R.side === "l" ? -s : s) * STEP); else setW(x, null); save();
    });
  }
  /* ---------- the box ---------- */
  var HONEST = [
    [/(^|[^t]\s|[^\s])simulat(ed|ion)|סימולצי/i, "simulated", "סימולציה"],
    [/recalled|unverified|לא אומת|לא מאומת/i, "recalled / unverified", "לא מאומת"],
    [/rule-based|by a stated rule|מבוסס-כלל/i, "rule-based", "מבוסס-כלל"],
    [/kinematic approximation/i, "approximation", "קירוב"],
    [/our (own )?convention|(margin|heuristic) of ours|(ה)?מוסכמה שלנו/i, "our convention", "מוסכמה שלנו"],
    [/לא ממקור/, "no source", "לא ממקור"],
    [/not clinical|not a validated|לא הנחיה קלינית|לא המלצה/i, "not clinical guidance", "לא הנחיה קלינית"],
    [/nothing is measured on this body|not measured (on this body|anatomy)|לא מדידה/i, "not measured", "לא נמדד"]];
  function badges(r, text){
    if (r.badge === 0) return []; if (r.badge) return [].concat(typeof r.badge === "function" ? r.badge(text) || [] : r.badge);
    var he = (text.match(/[\u0590-\u05FF]/g) || []).length * 2 > text.length / 2; return HONEST.filter(function(h){ return h[0].test(text); }).slice(0, 3).map(function(h){ return h[he ? 2 : 1]; });
  }
  /* the box's name in the store: the module's own id where there is one, else a short hash of how the text begins (numbers left out, they change) */
  function name(e, r, text){ var b = r.key || "box", h = 5381, s = text.replace(/[\d\s]+/g, "").slice(0, 60), i; if (r.one) return b; if (e.id) return b + ":" + e.id; for (i = 0; i < s.length; i++) h = (h * 33 ^ s.charCodeAt(i)) >>> 0; return b + ":" + h.toString(36); }
  function title(r, text){ if (r.t) return typeof r.t === "function" ? r.t(text) : r.t; var s = text.replace(/\s+/g, " ").trim(); return s.length <= 44 ? s : s.slice(0, 42).replace(/\s+\S*$/, "") + "…"; }       /* no title of its own: how the text begins */
  function fresh(x){ var text = x.b.textContent, g = x.a.querySelector(".ibx-g"), v = x.a.querySelector(".ibx-v"); if (x.d) return; if (x.t && x.t.textContent !== title(x.r, text)) x.t.textContent = title(x.r, text); if (g) g.remove(); tags(x, x.r, text); x.a.appendChild(v); }
  function keyOf(base){ var k = base, used = {}, i = 1; boxes().forEach(function(y){ used[y.k] = 1; }); while (used[k]) k = base + "#" + (++i); return k; }
  function dress(x, dir){                                                     /* the arrow, the handle, the names: the same on both kinds of box */
    var v = mk("span", "ibx-v"); v.innerHTML = ARROW; if (dir === "rtl"){ x.box.setAttribute("data-rtl", "1"); v.firstChild.style.transform = "scaleX(-1)"; }
    x.a.appendChild(v); x.box.setAttribute("data-ibx", x.k); x.box.__ibx = x; x.p.id = "ibx-p" + (++n); x.a.setAttribute("aria-controls", x.p.id);
    x.h.tabIndex = 0; x.h.setAttribute("role", "slider"); x.h.setAttribute("aria-orientation", "horizontal"); x.h.setAttribute("aria-label", "רוחב חלון ההסבר (Width)"); x.h.title = "גרור לשינוי הרוחב; לחיצה כפולה מחזירה (Drag: width; double-click: back)";
    x.p.appendChild(x.b); x.p.appendChild(x.h); wire(x); paint(x, isOpen(x)); if (RO) RO.observe(x.box);
    return x;
  }
  function tags(x, r, text){ var g = mk("span", "ibx-g"); badges(r, text).forEach(function(s){ var c = document.createElement("i"); c.textContent = s; c.dir = "auto"; g.appendChild(c); }); if (g.firstChild) x.a.appendChild(g); }
  function adopt(d, r){                                                       /* a <details> of a module that only explains */
    var a = d.querySelector(":scope > summary"); if (!a || d.__ibx) return null;
    var text = d.textContent, x = {k:keyOf(name(d, r, a.textContent)), r:r, d:d, box:d, a:a, p:mk("div", "ibx-p"), b:mk("div", "ibx-b"), s:mk("div", "ibx-s"), h:mk("span", "ibx-w")};
    Array.prototype.slice.call(d.childNodes).forEach(function(c){ if (c !== a) x.b.appendChild(c); });
    d.classList.add("ibx"); a.classList.add("ibx-a"); d.appendChild(x.s); d.appendChild(x.p);
    var t = mk("span", "ibx-t"); while (a.firstChild) t.appendChild(a.firstChild); a.appendChild(t); tags(x, r, text);
    a.addEventListener("click", function(){ x.u = 1; });
    d.addEventListener("toggle", function(){ if (x.u){ x.u = 0; rec(x.k)[slot()] = d.open ? 1 : 0; save(); } if (d.open !== x.open) paint(x, d.open); });
    return dress(x, getComputedStyle(a).direction);
  }
  function sections(root, r){                                                 /* one box per <h3> of a long overlay */
    Array.prototype.slice.call(root.children).filter(function(e){ return e.nodeName === "H3"; }).forEach(function(h){
      var L = [], s = h.nextElementSibling; while (s && s.nodeName !== "H3"){ if (!s.matches(".licence")) L.push(s); s = s.nextElementSibling; }
      if (L.length){ h.setAttribute("data-ibxt", "1"); h.style.display = "none"; wrap(L, {key:r.key + ":" + h.textContent.trim().slice(0, 28), one:1, t:h.textContent, desk:r.desk, badge:r.badge}); }
    });
  }
  function wrap(nodes, r){
    nodes = [].concat(nodes).filter(function(e){ return e && e.parentNode; }); if (!nodes.length) return null;
    if (nodes[0].closest("[data-ibxt]")) return of(nodes[0].closest(".ibx"));
    r = r || {}; var text = nodes.map(function(e){ return e.textContent; }).join(" "), dir = getComputedStyle(nodes[0].parentNode).direction, hd = mk("div", "ibx-h"), t = mk("span", "ibx-t"),
        x = {k:keyOf(name(nodes[0], r, text)), r:r, box:mk("div", "ibx"), p:mk("div", "ibx-p"), b:mk("div", "ibx-b"), s:mk("div", "ibx-s"), a:mk("button", "ibx-a"), h:mk("span", "ibx-w")};
    x.a.type = "button"; t.dir = "auto"; x.t = t; t.textContent = title(r, text); x.a.appendChild(t); tags(x, r, text); hd.appendChild(x.a);
    nodes[0].parentNode.insertBefore(x.box, nodes[0]); nodes.forEach(function(e){ e.setAttribute("data-ibxt", "1"); x.b.appendChild(e); });
    x.box.appendChild(hd); x.box.appendChild(x.s); x.box.appendChild(x.p);
    x.a.addEventListener("click", function(e){ e.stopPropagation(); e.preventDefault(); toggle(x, !x.open); });
    return dress(x, dir);
  }
  /* a panel that opens, closes or is resized: the boxes in it take the new room (and a box in a closed panel lets its popover go) */
  var RO = window.ResizeObserver ? new ResizeObserver(function(L){ L.forEach(function(e){ var x = of(e.target); if (!x || !x.box.isConnected) return; if (!e.contentRect.width){ unpop(x); return; } tall(x); if (x.open && x.lw !== Math.round(e.contentRect.width)){ x.lw = Math.round(e.contentRect.width); size(x); } }); }) : null;
  /* ---------- the rules ---------- */
  function add(list){ RULES = RULES.concat(list); sel = RULES.map(function(r){ return r.sel; }).join(","); if (started) scan(document); }
  function ruleOf(e){ for (var i = 0; i < RULES.length; i++) if (e.matches(RULES[i].sel)) return RULES[i]; return null; }
  function skip(e, r){ return e.hasAttribute("data-ibxt") || !!e.closest("[data-ibxt],details.ibx") || (e.textContent || "").trim().length < (r.min == null ? MIN : r.min); }
  function one(e){
    var r = ruleOf(e); if (r && r.det){ if (!e.__ibx) adopt(e, r); return; }
    if (r && r.h3){ if (Array.prototype.some.call(e.children, function(c){ return c.nodeName === "H3" && !c.hasAttribute("data-ibxt"); })) sections(e, r); return; }
    if (!r || skip(e, r)) return;
    var L = [e], s = e.nextElementSibling; while (s && ruleOf(s) === r && !s.hasAttribute("data-ibxt")){ L.push(s); s = s.nextElementSibling; }        /* texts of one kind in a row share one box */
    wrap(L, r);
  }
  function scan(root){ if (!sel || !root) return; if (root.nodeType === 1 && root.matches(sel)) one(root); Array.prototype.forEach.call(root.querySelectorAll ? root.querySelectorAll(sel) : [], one); }
  function watch(L){                                                          /* before the next paint, so a text never flashes unfolded */
    for (var i = 0; i < L.length; i++){
      var t = L[i].target; if (t.id === "lab-layer" || t.nodeName === "svg") continue;
      if (t.nodeType === 1 && sel){ if (t.matches(sel)) one(t); var w = t.closest("[data-ibxt]"), x = w && of(w.closest(".ibx")); if (x) fresh(x); }      /* a live text keeps its row's title and badges true */
      for (var a = L[i].addedNodes, j = 0; j < a.length; j++) if (a[j].nodeType === 1 && a[j].isConnected) scan(a[j]);
    }
  }
  function repaint(){ boxes().forEach(function(x){ paint(x, isOpen(x)); }); }
  var was = null;
  function resized(){ var s = slot() + upright(); if (s !== was){ was = s; repaint(); } else boxes().forEach(size); }
  function start(){
    if (started) return; started = true; was = slot() + upright(); scan(document);
    if (window.MutationObserver) new MutationObserver(watch).observe(document.body, {childList:true, subtree:true});
    window.addEventListener("resize", resized); window.addEventListener("scroll", follow, true);
  }
  function find(k){ return boxes().filter(function(x){ return x.k === k; })[0]; }
  return {add:add, wrap:wrap, scan:scan, start:start, phone:phone,
    set:function(k, open){ var x = find(k); if (x) toggle(x, !!open); return !!x; }, width:function(k, w){ var x = find(k); if (x){ setW(x, w); save(); } return x ? x.w : null; },
    reset:function(){ ST = {}; try { localStorage.removeItem(KEY); } catch (err){} repaint(); },
    state:function(){ return boxes().map(function(x){ return {key:x.k, open:x.open, w:x.w, max:x.R ? x.R.max : null, side:x.R ? x.R.side : null, pop:!!x.pop, shown:x.box.getClientRects().length > 0}; }); }};
})();
window.NMSKInfoBox = NMSKInfoBox;
