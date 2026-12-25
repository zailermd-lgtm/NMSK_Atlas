/* Q483: which texts of the public page are explanations (selector -> title, badge). The private add-ons register theirs with NMSKInfoBox.add().
   Not here, on purpose: names, values, controls, warnings, live status lines ("n more are not labelled", "searching ..."), the hint line at the
   bottom (it already folds to its "?"), and one-line hints shorter than the row that would replace them. */
(function(){
  "use strict";
  var B = NMSKInfoBox, HOW = "איך זה עובד · How it works";
  function own(s){ return s.split(",").map(function(x){ return x.trim() + ":not([aria-live])"; }).join(","); }
  B.add([
    /* the help paragraphs that were behind the small "i" since Q294 */
    {sel:own("p.ss-hint, p.cp-hint, p.qv-hint, p.ln-hint, p.pp-hint, p.pp-help, p.ng-help, p.hint, p.mw-note, p.nmsk-tip, .img-help, .us-help"), key:"help", desk:0},
    /* innervation */
    {sel:".inn-ctl>p.inn-rule", key:"inn-rule", one:1, t:"איך צובעים · How it is coloured"},
    {sel:".inn-side p.inn-rule", key:"inn-conv", t:"כלל ומוסכמה · Rule, convention"},
    {sel:".inn-side p.inn-hint", key:"inn-hint"},
    {sel:".inn-band>.inn-sub~.inn-sub,.inn-band>.inn-cite,.inn-side .inn-cite", key:"inn-src", t:"הערות ומקורות · Notes, sources", min:80},
    {sel:"details.inn-info", key:"inn-info", one:1, det:1, badge:["our convention"]},
    /* muscles & nerves menu, attachments */
    {sel:".mx-help", key:"mx", one:1, t:"מה כל אפשרות מראה"},
    {sel:".nm-att .att-cite", key:"att-src", t:"מקור · Source", min:80},
    {sel:".nm-att p.att-hint,.nm-att p.att-cov1", key:"att-hint", one:1, t:"איך משתמשים, ומה יש בנתונים", badge:0},
    /* systems, layers, set-ups, cover, settings, saved items */
    {sel:"p.qg-sub", key:"qg-sub"},
    {sel:"p.cv-note", key:"cv-note", one:1, t:"Display covering, not anatomy", desk:0},
    {sel:"p.fv-note", key:"fv-note", one:1, t:"What a set-up keeps"},
    {sel:".q382-set>p", key:"set"},
    {sel:".lib-body p.lib-hint", key:"lib-hint", one:1, t:"מה נשמר"},
    /* labels, attachment points */
    {sel:"details.lb-help", key:"lab-help", one:1, det:1},
    {sel:"p.lg-foot", key:"lab-foot", one:1, t:"How to read the codes"},
    {sel:"p.pm-top,p.pm-not", key:"parts"},
    {sel:"details.pa-more", key:"pa-more", one:1, det:1},
    /* pose */
    {sel:"#pose-panel>.pz-badge", key:"pose", one:1, t:"Pose preview", badge:["kinematic approximation"]},
    {sel:"p.pz-solo-hint", key:"pose-solo", one:1, t:HOW},
    {sel:".pz-cnote", key:"pose-note"},
    {sel:"details.pz-help", key:"pose-help", det:1, badge:["approximation"]},
    /* selection: the notes of the fade and keep-visible boxes */
    {sel:"p.ssfb-n", key:"fade-floor", desk:0, t:HOW},
    /* the information drawer and the help window: one box per topic */
    {sel:"details.qi-sec", key:"info", det:1, badge:0},
    {sel:"#modal .sheet", key:"about", h3:1, badge:0},
    {sel:"p.q344-stats", key:"stats", one:1, min:1, t:"Page statistics", badge:0},
    /* the first-visit tour: its text is what the card is for, so it opens unfolded on a phone too */
    {sel:"p.nt-b", key:"tour", one:1, ph:1, min:1, t:"הסבר הצעד", badge:0}
  ]);
  if (document.body) B.start(); else document.addEventListener("DOMContentLoaded", B.start);
})();
