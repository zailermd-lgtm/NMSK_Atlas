/* Q294: less text on screen.
   (1) Abbreviations: hovering (mouse) or tapping a short label -- a structure label drawn as its abbreviation (the labels module
       puts the full name in data-full), an <abbr title>, or anything carrying data-full -- opens a tiny popup with the full name.
       A tap still does what it did before (a label still selects its structure); the popup closes on the next tap or after 4 s.
   (2) Help text behind a small "i": static hint paragraphs of the panels (never a live status line, which stays visible) are
       folded behind an "i" button placed where the text was; tapping it shows / hides the text. New panels (built later by the
       optional add-ons) are folded too (a mutation observer, throttled). */
var NMSKTips = (function(){
  "use strict";
  var pop = null, popFor = null, popT = 0, started = false, moT = 0, folded = 0;
  var HINTS = "p.ss-hint, p.cp-hint, p.qv-hint, p.ln-hint, p.pp-hint, p.pp-help, p.ng-help, p.hint, p.mw-note, p.nmsk-tip, .us-help, .img-help";
  function fullOf(t){
    if (!t || !t.closest) return null;
    var e = t.closest("[data-full], abbr[title]");
    if (!e) return null;
    var f = e.getAttribute("data-full") || (e.tagName === "ABBR" ? e.getAttribute("title") : null);
    if (!f || f === (e.textContent || "").trim()) return null;
    return {el:e, text:f};
  }
  function show(info, x, y){
    if (!pop){ pop = document.createElement("div"); pop.id = "abbr-pop"; pop.className = "abbr-pop"; pop.setAttribute("role", "tooltip"); document.body.appendChild(pop); }
    pop.textContent = info.text; pop.hidden = false; popFor = info.el;
    var r = info.el.getBoundingClientRect ? info.el.getBoundingClientRect() : {left:x, right:x, top:y, bottom:y};
    var w = Math.min(280, window.innerWidth - 16);
    pop.style.maxWidth = w + "px";
    var pr = pop.getBoundingClientRect(), left = Math.max(8, Math.min(window.innerWidth - pr.width - 8, (r.left + r.right) / 2 - pr.width / 2)), top = r.top - pr.height - 6;
    if (top < 4) top = r.bottom + 6;
    pop.style.left = left + "px"; pop.style.top = top + "px";
    clearTimeout(popT); popT = setTimeout(hide, 4000);
  }
  function hide(){ if (pop){ pop.hidden = true; } popFor = null; }
  function fold(root){
    var l = (root || document).querySelectorAll(HINTS);
    for (var i = 0; i < l.length; i++){
      var p = l[i];
      if (p.getAttribute("data-tip") || p.hasAttribute("aria-live") || p.closest("[aria-live]") || p.closest(".no-tip")) continue;
      if (!(p.textContent || "").trim() && !p.id) continue;
      p.setAttribute("data-tip", "1"); p.classList.add("tip-txt");
      var b = document.createElement("button");
      b.type = "button"; b.className = "tip-i"; b.textContent = "i"; b.setAttribute("aria-expanded", "false"); b.setAttribute("aria-label", "Show the explanation"); b.title = "Show / hide the explanation";
      b.addEventListener("click", (function(pp, bb){ return function(e){ e.stopPropagation(); var o = !pp.classList.contains("tip-open"); pp.classList.toggle("tip-open", o); bb.setAttribute("aria-expanded", String(o)); }; })(p, b));
      p.parentNode.insertBefore(b, p);
      folded++;
    }
  }
  /* ---- Q462, owner (2026-12-15, translated): "the anatomy interface is still not intuitive enough". Three first-use aids, all in
     Hebrew, none of them changes the page state or the undo history:
     (3) long-press for help on a touch screen: holding a button that has a title (the hover help of a mouse) for 0.55 s shows that
         title in the same small popup as (1); the press that showed it does nothing else (the click is swallowed once).
     (4) one "what can I do now" line, adapting to the state: nothing selected / one structure on the name card (a muscle with an
         animated action: its Play) / several marked / an action playing / Learn open. Its "?" starts the tour again, its "×" hides
         the line (remembered in this browser). Opaque and fixed, so the Q410 guard keeps it out of the figure window like any box. On a
         phone it steps aside while a card, a box or the keyboard needs the room.
     (5) a three-step tour on the first visit (dismissible, remembered: localStorage in try/catch -- without storage it simply shows
         again next time): select, act on what is selected (Play, Hide / Fade / Show only), go back (Undo, Show everything, Search).
         Step 1 moves on by itself once a structure is selected. ---- */
  var GKEY = "nmsk.q462.guide", G = {hint:true, tour:"new"}, hintEl = null, tourEl = null, tourStep = -1, lpT = 0, lpEat = 0, lpHeld = false, lpAt = null, lastHint = "";
  function gload(){ try { var o = JSON.parse(localStorage.getItem(GKEY) || "null"); if (o){ G.hint = o.hint !== false; G.tour = o.tour || "new"; } } catch (err){} }
  function gsave(){ try { localStorage.setItem(GKEY, JSON.stringify(G)); } catch (err){} }
  function el(tag, cls, txt){ var e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; }
  function phone(){ return window.innerWidth <= 560; }
  function small(){ return phone() || (window.innerHeight <= 500 && window.innerWidth <= 960); }      /* Q482: a phone, upright or sideways */
  function shown(e){ return !!(e && !e.hidden && e.getClientRects().length && getComputedStyle(e).visibility !== "hidden"); }
  function wallUp(){ var w = document.getElementById("mode-switch"); return shown(w); }
  function typing(){ var a = document.activeElement; return !!(a && (a.tagName === "INPUT" && !/^(checkbox|radio|range|button|color)$/.test(a.type) || a.tagName === "TEXTAREA" || a.isContentEditable)); }
  /* (3) long-press titles */
  function lpTarget(t){ var e = t && t.closest ? t.closest("button[title], [role=button][title], summary[title], label[title], a[title]") : null; return e && e.getAttribute("title") ? e : null; }
  function lpShow(b, x, y){ show({el:b, text:b.getAttribute("title")}, x, y); lpEat = Date.now(); lpHeld = true; clearTimeout(popT); popT = setTimeout(hide, 5000); lpAt = null; }
  function lpStart(e){
    lpHeld = false;   /* a new press: a held press the browser cancelled (no pointerup) must not eat this one's click */
    if (e.pointerType === "mouse") return;
    var b = lpTarget(e.target); if (!b) return;
    clearTimeout(lpT); lpAt = {x:e.clientX, y:e.clientY, el:b};
    lpT = setTimeout(function(){ if (lpAt) lpShow(b, lpAt.x, lpAt.y); }, 550);
  }
  function lpEnd(){ clearTimeout(lpT); lpAt = null; if (lpHeld){ lpHeld = false; lpEat = Date.now(); } }   /* Q463: the click that ends a held press is eaten however long it was held (timed from the release, not from the help) */
  function lpMove(e){ if (lpAt && Math.hypot(e.clientX - lpAt.x, e.clientY - lpAt.y) > 10) lpEnd(); }
  /* (4) the hint line */
  function NM(id){ try { var r = window.learnCtl && learnCtl.playInfo ? learnCtl.playInfo(id) : null; if (r) return {name:r.name, play:r.items.length > 0}; } catch (err){} return null; }
  function hintText(){
    var L = window.learnCtl, ps = L && L.playState ? L.playState() : null, Qc = window.NMSKQuick, C = window.NMSKSelectCtl, cur = null, marks = [];
    try { cur = Qc && Qc.current ? Qc.current() : null; } catch (err){}
    try { marks = C ? C.state().marks : []; } catch (err){}
    var lp = document.getElementById("ln-panel");
    if (ps && ps.on){ var pi = NM(ps.id); return {k:"play", t:"מוצגת פעולת " + (pi ? pi.name : "השריר") + ". ⏸ משהה, ⏹ עצור (או Esc) מחזיר את התנוחה בדיוק כפי שהייתה."}; }
    if (shown(lp)) return {k:"learn", t:"Learn: חפש שריר, קבוצה או תנועה, או לחץ על שריר בגוף; ▶ בכל שורה מדגים פעולה מצוטטת. הבחירה שלך לא משתנה. × סוגר."};
    if (marks.length >= 2) return {k:"many", t:"נבחרו " + marks.length + " מבנים. בתיבת הבחירה: Show only / Hide / Fade, או \"עמעם אחרים\". ניקוי: Clear selection · ביטול: Undo (Ctrl+Z) · הכל מההתחלה: להתחלה."};
    if (cur){
      var n = NM(cur), nm = "";
      try { var q = document.querySelector(".qc .qc-name"); nm = q ? q.textContent : ""; } catch (err){}
      if (n && n.play) return {k:"muscle", t:"בכרטיס: " + (nm || n.name) + ". ▶ פעולה — מראה מה השריר עושה. More… — הסתר / עמעם / הצג רק. Select (בחר) מוסיף לבחירה. Delete מסתיר, Insert מחזיר."};
      return {k:"one", t:"בכרטיס: " + (nm || "מבנה") + ". More… — הסתר / עמעם / הצג רק. Select (בחר) מוסיף לבחירה. Delete מסתיר, Insert מחזיר. לחיצה על מבנה אחר מחליפה."};
    }
    if (marks.length === 1) return {k:"one", t:"נבחר מבנה אחד. בתיבת הבחירה: Show only / Hide / Fade; לחיצה על מבנה בגוף פותחת את הכרטיס שלו."};
    return {k:"none", t:(phone() ? "הקש" : "לחץ") + " על מבנה בגוף כדי לראות את שמו ולפתוח את הכרטיס שלו. " + (phone() ? "גרירה מסובבת, צביטה מגדילה." : "גרירה מסובבת, גלגלת מגדילה.") + " חיפוש בשם: Search · ביטול: Undo."};
  }
  function hintBuild(){
    hintEl = el("div", "nmsk-hint"); hintEl.id = "nmsk-hint"; hintEl.setAttribute("dir", "rtl"); hintEl.setAttribute("role", "status"); hintEl.setAttribute("aria-live", "polite"); hintEl.hidden = true;
    var tx = el("span", "nh-t"); tx.id = "nmsk-hint-t";
    var q = el("button", "nh-q", "?"); q.type = "button"; q.title = "סיור קצר: איך פותחים מבנה, מה עושים איתו, איך חוזרים"; q.setAttribute("aria-label", q.title);
    q.addEventListener("click", function(e){ e.stopPropagation(); if (!G.hint){ G.hint = true; gsave(); lastHint = ""; hintTick(); return; } tourOpen(0); });
    var x = el("button", "nh-x", "×"); x.type = "button"; x.title = "קפל את שורת הרמז ל-? בלבד (נשמר בדפדפן הזה; לחיצה על ? פותחת אותה שוב)"; x.setAttribute("aria-label", "קפל את שורת הרמז");
    x.addEventListener("click", function(e){ e.stopPropagation(); G.hint = false; gsave(); hintTick(); });
    hintEl.appendChild(q); hintEl.appendChild(tx); hintEl.appendChild(x);
    document.body.appendChild(hintEl);
  }
  function busyPhone(){
    if (!phone()) return false;
    if (typing()) return true;
    var sel = [".qc", "#ss-panel", "#ln-panel", "#q301-sheet", "#q382-panel", "#pose-panel", "#pz-panel"];
    for (var i = 0; i < sel.length; i++){ var e = document.querySelector(sel[i]); if (shown(e)) return true; }
    return false;
  }
  function hintTick(){
    if (!hintEl) return;
    if (tourStep === 0 && tourEl && !tourEl.hidden && hintText().k !== "none") tourGo(1);      /* step 1 ("select something") is done by doing it */
    var off = wallUp() || document.body.classList.contains("mode-on") || busyPhone() || (tourEl && !tourEl.hidden);
    if (off){ if (!hintEl.hidden) hintEl.hidden = true; return; }
    hintEl.classList.toggle("nh-min", !G.hint);
    if (!G.hint){ hintEl.setAttribute("data-k", "min"); if (hintEl.hidden) hintEl.hidden = false; return; }
    var h = hintText();
    if (h.t !== lastHint){ lastHint = h.t; document.getElementById("nmsk-hint-t").textContent = h.t; hintEl.setAttribute("data-k", h.k); }
    if (hintEl.hidden) hintEl.hidden = false;
  }
  /* (5) the tour */
  var STEPS = [
    {t:"1 · לחיצה על מבנה", b:"לחצו (בטלפון: הקישו) על כל מבנה בגוף — נפתח כרטיס עם שמו בפינה. גרירה מסובבת את הגוף, גלגלת או צביטה מגדילה. אפשר גם לחפש בשם: Search."},
    {t:"2 · מה עושים עם המבנה", b:"בשריר: ▶ פעולה — מראה מה השריר עושה (המפרק זז, השריר נצבע). בכל מבנה: More… — הסתר (Hide), עמעם (Fade), הצג רק (Show only); Select (בחר) מוסיף אותו לבחירה כדי לעבוד עם כמה מבנים יחד."},
    {t:"3 · חזרה אחורה ועזרה", b:"Undo מבטל כל צעד (Ctrl+Z), Show everything מחזיר כל מה שהוסתר, להתחלה מחזיר הכל כמו בטעינת הדף. שורת הרמז בתחתית אומרת תמיד מה אפשר לעשות עכשיו; ה-? שבה מפעיל את הסיור שוב. בטלפון: לחיצה ארוכה על כפתור מסבירה אותו."}];
  function tourBuild(){
    tourEl = el("div", "nmsk-tour"); tourEl.id = "nmsk-tour"; tourEl.setAttribute("dir", "rtl"); tourEl.setAttribute("role", "dialog"); tourEl.setAttribute("aria-label", "סיור קצר"); tourEl.hidden = true;
    tourEl.innerHTML = '<div class="nt-h"><b class="nt-t"></b><button type="button" class="nt-x" aria-label="סגור את הסיור" title="סגור את הסיור (לא יופיע שוב; ? בשורת הרמז מפעיל אותו)">×</button></div>' +
      '<p class="nt-b"></p><div class="nt-r"><span class="nt-n"></span><button type="button" class="nt-skip">דלג</button><button type="button" class="nt-next">הבא</button></div>';
    tourEl.querySelector(".nt-x").addEventListener("click", function(e){ e.stopPropagation(); tourDone(); });
    tourEl.querySelector(".nt-skip").addEventListener("click", function(e){ e.stopPropagation(); tourDone(); });
    tourEl.querySelector(".nt-next").addEventListener("click", function(e){ e.stopPropagation(); if (tourStep >= STEPS.length - 1) tourDone(); else tourGo(tourStep + 1); });
    document.body.appendChild(tourEl);
  }
  var tourAt = 0;
  function tourGo(i){
    if (!tourEl) tourBuild();
    tourStep = i; tourAt = Date.now(); var s = STEPS[i];
    tourEl.querySelector(".nt-t").textContent = s.t; tourEl.querySelector(".nt-b").textContent = s.b;
    tourEl.querySelector(".nt-n").textContent = (i + 1) + " / " + STEPS.length;
    tourEl.querySelector(".nt-next").textContent = i >= STEPS.length - 1 ? "סיום" : "הבא";
    tourEl.setAttribute("data-step", String(i + 1)); tourEl.hidden = false;
  }
  function tourOpen(i){ tourGo(i || 0); if (hintEl) hintEl.hidden = true; }
  function tourDone(){ if (tourEl) tourEl.hidden = true; tourStep = -1; G.tour = "done"; gsave(); hintTick(); }
  function guideStart(){
    gload(); hintBuild();
    document.addEventListener("pointerdown", lpStart, true);
    /* not ended by pointercancel: a held touch may be cancelled by the browser's own long-press gesture, which is exactly this case */
    document.addEventListener("pointerup", lpEnd, true); document.addEventListener("pointermove", lpMove, true);
    document.addEventListener("contextmenu", function(e){
      var b = lpTarget(e.target); if (!b) return;
      if (lpAt && lpAt.el === b){ clearTimeout(lpT); lpShow(b, lpAt.x, lpAt.y); }          /* the browser's long-press came first */
      if (Date.now() - lpEat < 1500) e.preventDefault();
    }, true);
    document.addEventListener("click", function(e){ if (lpEat && Date.now() - lpEat < 1200 && lpTarget(e.target)){ lpEat = 0; e.preventDefault(); e.stopPropagation(); } }, true);
    /* the tour steps aside for good at the first press anywhere else than the figure or the tour itself (a toolbar button, a box): the user
       has started on their own; a press on the figure is step 1 being done, a press on the name card is following step 2 */
    function outside(e){ if (!tourEl || tourEl.hidden || !e.isTrusted || Date.now() - tourAt < 600) return; var tg = e.target; if (!tg || !tg.closest || tg.closest("#nmsk-tour, #nmsk-hint, .qc, #mode-switch") || tg.tagName === "CANVAS") return; tourDone(); }
    document.addEventListener("pointerdown", outside, true); document.addEventListener("click", outside, true);
    setInterval(function(){
      hintTick();
      if (tourEl && !tourEl.hidden && small() && document.body.classList.contains("mode-on")) tourDone();      /* Q482: on a phone a module that opens ends the tour: its card never lies on the module's controls */
      if (G.tour === "new" && tourStep < 0 && !wallUp() && !document.body.classList.contains("mode-on") && document.getElementById("view")){ G.tour = "shown"; tourGo(0); }
    }, 700);
  }
  function start(){
    if (started) return; started = true;
    document.addEventListener("pointerover", function(e){ if (e.pointerType !== "mouse") return; var f = fullOf(e.target); if (f) show(f, e.clientX, e.clientY); }, true);
    document.addEventListener("pointerout", function(e){ if (e.pointerType !== "mouse" || !popFor) return; if (!e.relatedTarget || !popFor.contains(e.relatedTarget)) { var f = fullOf(e.target); if (f && f.el === popFor) hide(); } }, true);
    document.addEventListener("click", function(e){ var f = fullOf(e.target); if (f){ show(f, e.clientX, e.clientY); } else if (pop && !pop.hidden && e.target !== pop) hide(); }, true);
    fold(document);
    if (window.MutationObserver) new MutationObserver(function(){ if (!moT) moT = setTimeout(function(){ moT = 0; fold(document); }, 400); }).observe(document.body, {childList:true, subtree:true});
    try { guideStart(); } catch (err){ if (window.console) console.error("guide", err); }
  }
  return {start:start, fold:fold, show:show, hide:hide, state:function(){ return {open:!!(pop && !pop.hidden), text:pop && !pop.hidden ? pop.textContent : null, folded:folded}; },
          /* Q462 */
          guide:function(){ return {hint:G.hint, tour:G.tour, step:tourStep, hintShown:!!(hintEl && !hintEl.hidden), hintKind:hintEl ? hintEl.getAttribute("data-k") : null, hintText:lastHint,
            tourShown:!!(tourEl && !tourEl.hidden)}; },
          tour:function(i){ if (i === false) tourDone(); else tourOpen(i || 0); return tourStep; }, hintTick:function(){ hintTick(); return lastHint; },
          setHint:function(on){ G.hint = !!on; gsave(); hintTick(); return G.hint; }};
})();
