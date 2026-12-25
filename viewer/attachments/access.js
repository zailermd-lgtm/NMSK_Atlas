/* Q470: ONE way in to muscles, nerves and attachments (viewer/attachments/access.js, synced with the Attachments panel by
   scripts/sync_attachments_q451.py). Owner, 2026-12-17 (translated): "In MUSCLE INNERVATION we need myotomes, dermatomes, peripheral
   innervation, and the option to go through the bones with the attachment points of the muscles by origin and insertion, with the option to
   add ligaments" -- and, told that all of it exists: "A convenient and simple access."
   So: one named button on the bar ("Muscles & nerves", the Q301 groups bar, a direct entry -- q301.js) opens one small window with four big
   plain choices; each opens the EXISTING tool already in the right mode, nothing rebuilt:
     myo    Myotomes   -> the Muscle innervation mode (viewer/innervation), Show = Muscles, colour by ROOT (Q480: a myotome is a root)
     derm   Dermatomes -> the same mode, Show = Skin (dermatomes)
     cut    Cutaneous nerves (Q475) -> the same mode, Show = Skin (cutaneous nerves): the skin by peripheral (named) cutaneous nerve
     nerve  Nerves of a muscle -> the same mode, muscles; the search field takes the cursor (desktop) -- tap or type a muscle
     bones  Bones: where muscles attach -> the Attachments panel (viewer/attachments) on its bone browser (Q470)
   The two tools never sit on the screen together: the mode closes the panel, the panel leaves the mode. Undo / the library keep working
   because both tools are history providers already ("inn", "att451"); this window holds no state of its own.
     NMSKMuscleAccess.open() .close() .toggle() .go(k) .avail() .isOpen() .state() */
var NMSKMuscleAccess = (function(){
  "use strict";
  var box = null, last = null, lastErr = "";
  var CH = [
    {k:"myo", he:"מיוטומים — שרירים לפי שורש", en:"Myotomes (muscles by root)", hint:"כל שריר בצבעי השורשים שלו. משם אפשר לעבור למקלעת (גזע, חלוקה, מיתר) ולעצב הפריפרי."},
    {k:"derm", he:"דרמטומים — העור לפי עצב", en:"Dermatomes (skin by nerve)", hint:"העור בצבע הדרמטום. לחצו על אזור בעור או על רמה בציר."},
    {k:"cut", he:"עצבים עוריים — העור לפי עצב היקפי", en:"Cutaneous nerves (skin by peripheral nerve)", hint:"העור בצבע העצב העורי (למשל LFCN, סורלי, רדיאלי שטחי). לחצו על אזור: העצב, מוצאו והדרמטום החופף."},
    {k:"nerve", he:"העצבים של שריר", en:"Nerves of a muscle", hint:"כל שריר בצבע העצב הפריפרי שלו; שריר עם שני עצבים צבוע בשניהם. הקלידו שם שריר או לחצו עליו במודל."},
    {k:"bones", he:"עצמות: איפה השרירים נאחזים", en:"Bones: where muscles attach", hint:"עוברים עצם-עצם (הקודמת / הבאה): מוצאים ואחיזות של שרירים, גידים, רצועות ופאסיות."}
  ];
  function esc(s){ return String(s == null ? "" : s).replace(/[&<>"]/g, function(c){ return {"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;"}[c]; }); }
  function phone(){ return window.innerWidth <= 560; }
  function innReady(){ try { return !!(window.NMSKModes && NMSKModes.state().registered.indexOf("inn") >= 0 && window.NMSKInnervation); } catch (e){ return false; } }
  function dermReady(){ try { var d = NMSKInnervation.data(); return !!(d && d.q450); } catch (e){ return false; } }
  function cutReady(){ try { var d = NMSKInnervation.data(); return !!(d && d.q450 && d.q475); } catch (e){ return false; } }   /* Q475 */
  function attReady(){ try { return !!(window.NMSKAttach && NMSKAttach.data && NMSKAttach.data()); } catch (e){ return false; } }
  function ok(k){ return k === "bones" ? attReady() : k === "derm" ? innReady() && dermReady() : k === "cut" ? innReady() && cutReady() : innReady(); }
  function avail(){ return attReady(); }   /* the Base pages: only their engine glue starts the Attachments panel (the frozen pages carry this inert) */
  function front(){
    var z = 70;
    Array.prototype.forEach.call(document.body.children, function(e){
      if (e === box || e.hidden) return; var s = getComputedStyle(e), v = parseInt(s.zIndex, 10);
      if ((s.position === "fixed" || s.position === "absolute") && s.display !== "none" && v > z && v < 100000) z = v;
    });
    box.style.zIndex = String(z + 1);
  }
  function build(){
    if (box) return box;
    box = document.createElement("div");
    box.id = "nm-mxa"; box.className = "nm-mxa"; box.setAttribute("role", "dialog"); box.setAttribute("aria-label", "Muscles & nerves"); box.setAttribute("dir", "rtl"); box.hidden = true;
    box.innerHTML = '<div class="mx-head"><b>שרירים ועצבים</b><span class="mx-en">Muscles &amp; nerves</span><button type="button" class="mx-x" data-mx="x" aria-label="סגור" title="סגור">×</button></div>' +
      '<div class="mx-list">' + CH.map(function(c){
        return '<button type="button" class="mx-ch" data-mx="' + c.k + '"><span class="mx-t">' + esc(c.he) + '</span><span class="mx-e" dir="ltr">' + esc(c.en) + "</span></button>";
      }).join("") + '<div class="mx-help"><ul>' + CH.map(function(c){ return "<li><b>" + esc(c.he) + ":</b> " + esc(c.hint) + "</li>"; }).join("") + "</ul></div></div>";
    document.body.appendChild(box);
    box.addEventListener("click", function(e){
      var b = e.target.closest("button[data-mx]"); if (!b) return;
      var k = b.getAttribute("data-mx");
      if (k === "x") close(); else go(k);
    });
    window.addEventListener("keydown", function(e){ if (e.key === "Escape" && box && !box.hidden){ close(); } }, true);
    return box;
  }
  function sync(){
    if (!box) return;
    Array.prototype.forEach.call(box.querySelectorAll(".mx-ch"), function(b){
      var k = b.getAttribute("data-mx"), on = ok(k);
      b.disabled = !on; b.title = on ? "" : "Not available on this page";
    });
  }
  function open(){
    if (!avail()) return false;
    build(); sync(); box.hidden = false; front();
    try { var f = box.querySelector(".mx-ch:not([disabled])"); if (f && !phone()) f.focus(); } catch (e){}
    return true;
  }
  function close(){ if (box) box.hidden = true; return true; }
  function toggle(){ return box && !box.hidden ? close() : open(); }
  function commit(){ try { if (window.NMSKHistory && NMSKHistory.commit) NMSKHistory.commit(); } catch (e){} }
  /* the mode may still be on its way in (the engine not ready yet): the choice is applied once it is in */
  function whenInn(fn, t0){
    t0 = t0 || Date.now();
    var cur = null; try { cur = NMSKModes.current(); } catch (e){}
    if (cur === "inn"){ try { fn(NMSKInnervation); } catch (e2){ lastErr = String(e2); } commit(); return; }
    if (Date.now() - t0 > 15000){ lastErr = "the innervation mode did not open"; return; }
    setTimeout(function(){ whenInn(fn, t0); }, 150);
  }
  function go(k){
    if (!ok(k)) return false;
    close(); last = k; lastErr = "";
    try { if (window.NMSKGroups && NMSKGroups.close) NMSKGroups.close(); } catch (e){}
    if (k === "bones"){
      try { if (window.NMSKModes && NMSKModes.current && NMSKModes.current()) NMSKModes.exit(); } catch (e1){}
      var r = NMSKAttach.openBones(); commit(); return r;
    }
    try { if (window.NMSKAttach && NMSKAttach.state && NMSKAttach.state().open) NMSKAttach.close(); } catch (e3){}
    NMSKModes.enter("inn");
    whenInn(function(I){
      if (k === "derm"){ I.setLayer("derm"); return; }
      if (k === "cut"){ I.setLayer("cut"); return; }     // Q475: the skin by peripheral cutaneous nerve
      I.setLayer("myo"); I.setBy(k === "myo" ? "root" : "nerve");
      if (k === "nerve"){
        var q = document.querySelector(".inn-side .inn-q");
        if (q){ try { q.scrollIntoView({block:"nearest"}); } catch (e4){} if (!phone()){ try { q.focus(); } catch (e5){} } }
      }
    });
    return true;
  }
  function isOpen(){ return !!(box && !box.hidden); }
  /* inside the Muscle innervation mode the page's bar is covered by the mode's own bar: the same entry sits there too (the mode clears its
     bar on entry, so it is put back while the mode is on), so bones / dermatomes / myotomes stay one tap away from inside the mode */
  function modeBtn(){
    var cur = null; try { cur = window.NMSKModes ? NMSKModes.current() : null; } catch (e){}
    var end = document.getElementById("mb-end"), b = document.getElementById("mxa-mb");
    if (cur !== "inn" || !end || !avail()){ if (b) b.remove(); return; }
    var row = document.querySelector(".inn-side .mq-row"), at = row || end;      /* Q482: on a phone it sits beside the search, in the sheet: in the bar it pushed undo / redo off the screen */
    if (b && b.parentNode === at) return;
    if (b) b.remove();
    b = document.createElement("button"); b.type = "button"; b.id = "mxa-mb"; b.className = "mxa-mb"; b.textContent = "Muscles & nerves";
    b.title = "שרירים ועצבים: myotomes, dermatomes, cutaneous nerves, the nerves of a muscle, the bones' attachments";
    b.addEventListener("click", function(e){ e.stopPropagation(); toggle(); });
    at.insertBefore(b, row ? null : end.firstChild);
  }
  setInterval(modeBtn, 400);
  return {open:open, close:close, toggle:toggle, go:go, avail:avail, isOpen:isOpen,
          active:function(){ var a = false; try { a = NMSKModes.current() === "inn" || NMSKAttach.state().open; } catch (e){} return isOpen() || a; },
          state:function(){ return {open:isOpen(), avail:avail(), last:last, err:lastErr, choices:CH.map(function(c){ return {k:c.k, ok:ok(c.k)}; })}; }};
})();
window.NMSKMuscleAccess = NMSKMuscleAccess;
