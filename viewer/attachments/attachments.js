/* Q451: ORIGIN and INSERTION on the skeleton -- the Attachments panel (viewer/attachments/, synced into both templates by
   scripts/sync_attachments_q451.py; only the Z engine's glue starts it: the Base pages).
   Owner, 2026-12-11 (translated): "Allow ORIGIN and INSERTION of tendons, muscles and ligaments, and also fascia, according to the
   skeleton [different colours for each group, and clicking one end of a tissue gives the location of its other end]."
   Data: the page's sidecar attachments_q451.json (scripts/anatomy/q451/build_sidecar_q451.py): an INDEX of the attachment points the
   page already carries (parts_data.json, rule-based placements with their error bound), grouped muscle / tendon / ligament / fascia.
   No sidecar = no panel. Nothing here invents geometry:
     - each stored point is projected onto the nearest bone surface of THIS page (closest point on the bone's own triangles); the marker
       rides on that triangle (barycentric), so it follows the pose (window.__poseLive) and the reported shift is the projection distance;
     - the footprint is the bone surface within the stated error bound of that point (a disc cut out of the bone's own triangles in the
       shader); a point with no error figure gets OUR convention, 3 mm, said on the card;
     - an end with no placed point is listed greyed with the sidecar's reason, never drawn.
   Origin = filled disc, insertion = ring; one colour per group (legend). The structure itself is marked through the selection controller
   (markIds), the rest faded (Q430 fade box on the panel). A click on a marker, on the structure, or on a bone opens the card / the bone list;
   "show the other end" frames the opposite end, pulses it and draws a thin line between the two ends.
   State: an NMSKHistory provider "att451" (filters, search, the structure picked) -- Undo / Q421 keep-discard / the Q432 library carry it;
   the filters are kept in this browser too (localStorage, guarded).
     NMSKAttach.start(E)   E: {api, select(id), selectedId(), isPhone()}   (the engine's glue)
     .open() .close() .pick(key, side, end) .otherEnd() .consumeClick(ev) .markers() .state()
   Q470 (owner, 2026-12-17: "a convenient and simple access"): a BONE BROWSER on top of the panel -- Previous / Next bone and the bone list
   (each bone with its count of origins / insertions), the current bone's name and counts, a prominent "Include ligaments" switch (the same
   state as the ligament chip), the role shapes and the group colours said in one line, the data's coverage read from the sidecar, and a line
   that says what any filter is hiding (never a silent default). With a bone chosen the list shows what attaches THERE, by role; an end without
   a placed point is listed greyed.  .openBones(bone) .bones() .stepBone(+1|-1)  (the Muscles & nerves entry, viewer/attachments/access.js) */
var NMSKAttach = (function(){
  "use strict";
  var URL = "attachments_q451.json", PKEY = "nmsk.att451.v1", CONV_MM = 3, HIT_PX = 14;
  var D = null, E = null, api = null, started = false, on = false, IX = null, panel = null, ui = {}, hooked = false, GL = null;
  var st = {g:{mus:true, ten:true, lig:true, fas:true}, ro:"both", sc:"all", b:"", rg:"", q:"", pk:null};
  var bone = null, lastClick = null, lastSel, saved = null, ownMarks = null, fly = null, pulse = null, line = false, tick = 0, msg = "";
  var drawn = {markers:0, patches:0, byGroup:{}, line:0, pulse:0}, tagBox = null, tags = [], flyN = 0;
  var GEO = {};
  var RO = {o:"מוצא", i:"אחיזה"}, ROE = {o:"origin", i:"insertion"};
  function esc(s){ return String(s == null ? "" : s).replace(/[&<>"]/g, function(c){ return {"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;"}[c]; }); }
  function pretty(s){ s = String(s || "").replace(/_/g, " ").trim(); return s ? s.charAt(0).toUpperCase() + s.slice(1) : ""; }
  function sideTxt(s){ return s === "r" ? "ימין" : s === "l" ? "שמאל" : ""; }
  function hex(h){ var n = parseInt(String(h).slice(1), 16); return [(n >> 16 & 255) / 255, (n >> 8 & 255) / 255, (n & 255) / 255]; }
  function sel(){ try { return (api && api.selection && api.selection()) || window.NMSKSelectCtl || null; } catch (e){ return window.NMSKSelectCtl || null; } }
  function grp(k){ for (var i = 0; i < D.groups.length; i++) if (D.groups[i].k === k) return D.groups[i]; return null; }
  function el(tag, attrs, html){ var e = document.createElement(tag); Object.keys(attrs || {}).forEach(function(k){ if (attrs[k] != null) e.setAttribute(k, attrs[k]); }); if (html != null) e.innerHTML = html; return e; }
  function rd(){ try { var j = JSON.parse(localStorage.getItem(PKEY) || "null"); return j && typeof j === "object" ? j : null; } catch (e){ return null; } }
  function wr(){ try { localStorage.setItem(PKEY, JSON.stringify({g:st.g, ro:st.ro, sc:st.sc, b:st.b, rg:st.rg})); } catch (e){} }
  function redraw(){ if (api && api.redraw) api.redraw(); }

  /* ---------------- index over the sidecar and the page ---------------- */
  function index(){
    if (IX) return IX;
    var recs = api.list() || [], byId = {}, byI = {}, bones = [], byMesh = {}, byKey = {}, mk = [], bnames = {}, rgs = {};
    recs.forEach(function(r){ byId[r.id] = r; byI[r.i] = r; if (r.cat === "bone") bones.push(r); });
    D.items.forEach(function(it){
      byKey[it.k] = it; rgs[it.rg] = 1;
      Object.keys(it.m || {}).forEach(function(s){ (it.m[s] || []).forEach(function(id){ if (byId[id] && !byMesh[id]) byMesh[id] = {it:it, s:s}; }); });
      it.ends.forEach(function(e){
        if (e.bone) bnames[e.bone] = 1;
        if (e.sub) return;   /* Q535: a detail row of a curated structure is listed in the card, not drawn */
        Object.keys(e.pts || {}).forEach(function(s){
          var p = e.pts[s];
          mk.push({n:mk.length, it:it, end:e, s:s, role:e.r, g:it.g, xyz:p.xyz, e:p.e, c:p.c, rule:p.rule, eb:p.eb, conv:!(p.e > 0), tm:p.tm || null});
        });
      });
    });
    IX = {byId:byId, byI:byI, bones:bones, byMesh:byMesh, byKey:byKey, mk:mk, bnames:Object.keys(bnames).sort(), rgs:Object.keys(rgs).sort()};
    return IX;
  }
  /* ---------------- the page's bone geometry (rest), closest point on a triangle ---------------- */
  function geo(i){
    if (GEO[i]) return GEO[i];
    var g = null; try { g = api.geometry ? api.geometry(i) : null; } catch (e){ g = null; }
    if (!g || !g.pos || !g.idx) return (GEO[i] = {bad:true});
    var nv = g.pos.length / 3, cnt = new Uint32Array(nv + 1), t, k;
    for (t = 0; t < g.idx.length; t++) cnt[g.idx[t] + 1]++;
    for (k = 0; k < nv; k++) cnt[k + 1] += cnt[k];
    var fill = cnt.slice(0, nv), adj = new Uint32Array(g.idx.length);
    for (t = 0; t < g.idx.length; t++) adj[fill[g.idx[t]]++] = (t / 3) | 0;
    return (GEO[i] = {pos:g.pos, idx:g.idx, off:cnt, adj:adj, nv:nv});
  }
  function cpt(p, a, b, c){   /* Ericson, Real-Time Collision Detection 5.1.5: closest point on triangle abc to p, as barycentrics */
    var ab = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], ac = [c[0] - a[0], c[1] - a[1], c[2] - a[2]], ap = [p[0] - a[0], p[1] - a[1], p[2] - a[2]];
    function dot(u, v){ return u[0] * v[0] + u[1] * v[1] + u[2] * v[2]; }
    var d1 = dot(ab, ap), d2 = dot(ac, ap); if (d1 <= 0 && d2 <= 0) return [1, 0, 0];
    var bp = [p[0] - b[0], p[1] - b[1], p[2] - b[2]], d3 = dot(ab, bp), d4 = dot(ac, bp); if (d3 >= 0 && d4 <= d3) return [0, 1, 0];
    var vc = d1 * d4 - d3 * d2; if (vc <= 0 && d1 >= 0 && d3 <= 0){ var v = d1 / (d1 - d3); return [1 - v, v, 0]; }
    var cp = [p[0] - c[0], p[1] - c[1], p[2] - c[2]], d5 = dot(ab, cp), d6 = dot(ac, cp); if (d6 >= 0 && d5 <= d6) return [0, 0, 1];
    var vb = d5 * d2 - d1 * d6; if (vb <= 0 && d2 >= 0 && d6 <= 0){ var w = d2 / (d2 - d6); return [1 - w, 0, w]; }
    var va = d3 * d6 - d5 * d4; if (va <= 0 && (d4 - d3) >= 0 && (d5 - d6) >= 0){ var w2 = (d4 - d3) / ((d4 - d3) + (d5 - d6)); return [0, 1 - w2, w2]; }
    var den = 1 / (va + vb + vc), v2 = vb * den, w3 = vc * den; return [1 - v2 - w3, v2, w3];
  }
  function vtx(P, i){ return [P[3 * i], P[3 * i + 1], P[3 * i + 2]]; }
  function bary(P, tri, bc){ var a = 3 * tri[0], b = 3 * tri[1], c = 3 * tri[2];
    return [bc[0] * P[a] + bc[1] * P[b] + bc[2] * P[c], bc[0] * P[a + 1] + bc[1] * P[b + 1] + bc[2] * P[c + 1], bc[0] * P[a + 2] + bc[1] * P[b + 2] + bc[2] * P[c + 2]]; }
  function d3(a, b){ return Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]); }
  /* the stored point onto the nearest bone surface of this page (bones whose box is within 30 mm; the marker keeps its triangle);
     Q535: a point whose target is a fascia, ligament, tendon ... (m.tm) goes onto that target's mesh instead */
  function project(m){
    if (m.bi !== undefined) return m.bi >= 0;
    var p = m.xyz, best = null, PAD = 30, cand = m.tm ? m.tm.map(function(id){ return IX.byId[id]; }).filter(Boolean) : IX.bones;
    if (m.tm && !cand.length){ m.bi = -1; m.why = "רקמת היעד אינה בעמוד"; return false; }
    cand.forEach(function(r){
      if (p[0] < r.bmin[0] - PAD || p[0] > r.bmax[0] + PAD || p[1] < r.bmin[1] - PAD || p[1] > r.bmax[1] + PAD || p[2] < r.bmin[2] - PAD || p[2] > r.bmax[2] + PAD) return;
      var G = geo(r.i); if (G.bad) return;
      var P = G.pos, bv = -1, bd = 1e18;
      for (var v = 0; v < G.nv; v++){ if (G.off[v] === G.off[v + 1]) continue; /* Q558: a vertex without a triangle cannot carry the marker */ var dx = P[3 * v] - p[0], dy = P[3 * v + 1] - p[1], dz = P[3 * v + 2] - p[2], dd = dx * dx + dy * dy + dz * dz; if (dd < bd){ bd = dd; bv = v; } }
      if (bv < 0 || (best && Math.sqrt(bd) > best.d + 20)) return;
      for (var q = G.off[bv]; q < G.off[bv + 1]; q++){
        var t = G.adj[q], tri = [G.idx[3 * t], G.idx[3 * t + 1], G.idx[3 * t + 2]], bc = cpt(p, vtx(P, tri[0]), vtx(P, tri[1]), vtx(P, tri[2])), x = bary(P, tri, bc), dd2 = d3(x, p);
        if (!best || dd2 < best.d) best = {d:dd2, bi:r.i, tri:tri, bc:bc, x:x};
      }
    });
    if (!best){ m.bi = -1; m.why = m.tm ? "רקמת היעד רחוקה מהנקודה השמורה" : "אין עצם בטווח 30 מ\"מ מהנקודה השמורה"; return false; }
    m.bi = best.bi; m.tri = best.tri; m.bc = best.bc; m.rest = best.x; m.shift = best.d; m.R = m.e > 0 ? m.e : CONV_MM;
    return true;
  }
  /* the footprint: the bone's triangles that come within R of the point (the shader cuts the exact disc) */
  function patchOf(m){
    if (m.pt) return m.pt;
    var G = geo(m.bi), P = G.pos, c = m.rest, R = m.R, out = [];
    for (var t = 0; t < G.idx.length; t += 3){
      var a = G.idx[t], b = G.idx[t + 1], cc = G.idx[t + 2];
      if (Math.abs(P[3 * a] - c[0]) > R + 40 || Math.abs(P[3 * a + 1] - c[1]) > R + 40 || Math.abs(P[3 * a + 2] - c[2]) > R + 40) continue;
      var bc = cpt(c, vtx(P, a), vtx(P, b), vtx(P, cc)); if (d3(bary(P, [a, b, cc], bc), c) <= R) out.push(a, b, cc);
    }
    return (m.pt = out);
  }
  function livePos(bi){ var l = null; try { l = window.__poseLive ? window.__poseLive(bi) : null; } catch (e){ l = null; } var G = geo(bi); return l && l.length === G.pos.length ? l : G.pos; }
  function posOf(m){ return project(m) ? bary(livePos(m.bi), m.tri, m.bc) : null; }

  /* ---------------- which markers are shown ---------------- */
  function boneKey(m){ return m.end.bone || ""; }
  function passes(it){
    if (!st.g[it.g]) return false;
    if (st.rg && it.rg !== st.rg) return false;
    if (st.q){ var q = st.q.toLowerCase(); if (String(it.n).toLowerCase().indexOf(q) < 0 && String(it.k).replace(/_/g, " ").indexOf(q) < 0) return false; }
    if (st.b && !it.ends.some(function(e){ return e.bone === st.b; })) return false;
    return true;
  }
  function shown(){
    if (!on) return [];
    var pk = st.pk;
    return IX.mk.filter(function(m){
      var mine = pk && pk.k === m.it.k && pk.s === m.s;
      if (mine) return project(m);
      if (st.sc === "sel") return false;
      if (!passes(m.it)) return false;
      if (st.ro !== "both" && m.role !== st.ro) return false;
      if (st.b && boneKey(m) !== st.b) return false;
      return project(m);
    });
  }

  /* ---------------- WebGL: footprints (disc cut from the bone's triangles), markers, the line ---------------- */
  var VSP = "attribute vec3 aP;attribute vec3 aC;attribute float aR;uniform mat4 uM;uniform vec3 uEye;varying vec3 vW;varying vec3 vC;varying float vR;" +
            "void main(){vW=aP;vC=aC;vR=aR;vec3 d=uEye-aP;float l=length(d);gl_Position=uM*vec4(aP+(l>0.0?d/l*0.6:vec3(0.0)),1.0);}";
  var FSP = "precision mediump float;uniform vec4 uC;uniform vec4 uClip;uniform vec4 uClip2;varying vec3 vW;varying vec3 vC;varying float vR;" +
            "void main(){if(dot(vW,uClip.xyz)+uClip.w>0.0||dot(vW,uClip2.xyz)+uClip2.w>0.0)discard;float r=length(vW-vC)/vR;if(r>1.0)discard;" +
            "gl_FragColor=vec4(uC.rgb,uC.a*(r>0.82?1.0:0.62));}";
  var VSM = "attribute vec3 aP;uniform mat4 uM;uniform vec3 uEye;uniform float uPt;varying vec3 vW;" +
            "void main(){vW=aP;vec3 d=uEye-aP;float l=length(d);gl_Position=uM*vec4(aP+(l>0.0?d/l*1.5:vec3(0.0)),1.0);gl_PointSize=uPt;}";
  var FSM = "precision mediump float;uniform vec4 uC;uniform vec4 uO;uniform float uRing;uniform float uPts;uniform vec4 uClip;uniform vec4 uClip2;varying vec3 vW;" +
            "void main(){if(dot(vW,uClip.xyz)+uClip.w>0.0||dot(vW,uClip2.xyz)+uClip2.w>0.0)discard;if(uPts<0.5){gl_FragColor=uC;return;}" +
            "vec2 q=gl_PointCoord-0.5;float r=length(q)*2.0;if(r>1.0)discard;" +
            "if(uRing>0.5){if(r<0.42)discard;gl_FragColor=(r>0.86||r<0.54)?uO:uC;}else{gl_FragColor=r>0.74?uO:uC;}}";
  function prog(gl, vs, fs, attrs, unis){
    function sh(t, s){ var o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o); if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(o)); return o; }
    var p = gl.createProgram(); gl.attachShader(p, sh(gl.VERTEX_SHADER, vs)); gl.attachShader(p, sh(gl.FRAGMENT_SHADER, fs));
    attrs.forEach(function(a, i){ gl.bindAttribLocation(p, i, a); }); gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    var U = {}; unis.forEach(function(n){ U[n] = gl.getUniformLocation(p, n); });
    return {p:p, U:U};
  }
  function glInit(gl){
    if (GL && GL.gl === gl) return GL;
    GL = {gl:gl, P:prog(gl, VSP, FSP, ["aP", "aC", "aR"], ["uM", "uEye", "uC", "uClip", "uClip2"]),
          M:prog(gl, VSM, FSM, ["aP"], ["uM", "uEye", "uPt", "uC", "uO", "uRing", "uPts", "uClip", "uClip2"]),
          pb:gl.createBuffer(), cb:gl.createBuffer(), rb:gl.createBuffer(), mb:gl.createBuffer(), sig:"", runs:[], mruns:[], nP:0};
    return GL;
  }
  function fill(G, list){
    var sig = (window.__poseRev || 0) + "|" + list.map(function(m){ return m.n; }).join(",") + "|" + (st.pk ? st.pk.k + st.pk.s + (st.pk.ix ? st.pk.ix.o + "." + st.pk.ix.i : "") : "") + "|" + (line ? 1 : 0);
    if (sig === G.sig) return;
    var P = [], C = [], R = [], runs = [], M = [], mruns = [], gl = G.gl;
    ["mus", "ten", "lig", "fas"].forEach(function(g){
      var s0 = P.length / 3;
      list.forEach(function(m){
        if (m.g !== g) return;
        var tri = patchOf(m), L = livePos(m.bi), c = bary(L, m.tri, m.bc);
        for (var k = 0; k < tri.length; k++){ var v = 3 * tri[k]; P.push(L[v], L[v + 1], L[v + 2]); C.push(c[0], c[1], c[2]); R.push(m.R); }
      });
      if (P.length / 3 > s0) runs.push([g, s0, P.length / 3 - s0]);
      ["o", "i"].forEach(function(ro){
        var m0 = M.length / 3;
        list.forEach(function(m){ if (m.g === g && m.role === ro){ var x = posOf(m); M.push(x[0], x[1], x[2]); } });
        if (M.length / 3 > m0) mruns.push([g, ro, m0, M.length / 3 - m0]);
      });
    });
    var lineAt = -1;
    if (line && st.pk){ var ab = ends(st.pk); if (ab.o && ab.i){ var a = posOf(ab.o), b = posOf(ab.i); lineAt = M.length / 3; M.push(a[0], a[1], a[2], b[0], b[1], b[2]); } }
    gl.bindBuffer(gl.ARRAY_BUFFER, G.pb); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(P), gl.DYNAMIC_DRAW);
    gl.bindBuffer(gl.ARRAY_BUFFER, G.cb); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(C), gl.DYNAMIC_DRAW);
    gl.bindBuffer(gl.ARRAY_BUFFER, G.rb); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(R), gl.DYNAMIC_DRAW);
    gl.bindBuffer(gl.ARRAY_BUFFER, G.mb); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(M.length ? M : [0, 0, 0]), gl.DYNAMIC_DRAW);
    G.sig = sig; G.runs = runs; G.mruns = mruns; G.nP = P.length / 3; G.lineAt = lineAt;
  }
  function draw(g){
    drawn = {markers:0, patches:0, byGroup:{}, line:0, pulse:0, tris:0};
    if (!on || !D){ placeTags([]); return; }
    var list = shown();
    if (!list.length){ placeTags([]); return; }
    var gl = g.gl, G = glInit(gl), dpr = window.devicePixelRatio || 1, ph = E.isPhone && E.isPhone();
    fill(G, list);
    var c1 = g.clip || [0, 0, 0, -1], c2 = g.clip2 || [0, 0, 0, -1];
    gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false);
    /* footprints: on the bone's own surface, depth-tested (a footprint on the far side of a bone is not seen through it) */
    var A = G.P, U = A.U; gl.useProgram(A.p);
    gl.uniformMatrix4fv(U.uM, false, g.mvp); gl.uniform3f(U.uEye, g.eye[0], g.eye[1], g.eye[2]);
    gl.uniform4f(U.uClip, c1[0], c1[1], c1[2], c1[3]); gl.uniform4f(U.uClip2, c2[0], c2[1], c2[2], c2[3]);
    gl.bindBuffer(gl.ARRAY_BUFFER, G.pb); gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, G.cb); gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, G.rb); gl.enableVertexAttribArray(2); gl.vertexAttribPointer(2, 1, gl.FLOAT, false, 0, 0);
    gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL);
    G.runs.forEach(function(r){ var c = hex(grp(r[0]).col); gl.uniform4f(U.uC, c[0], c[1], c[2], 0.85); gl.drawArrays(gl.TRIANGLES, r[1], r[2]); drawn.patches += r[2] / 3; });
    drawn.tris = G.nP / 3;
    gl.disableVertexAttribArray(2); gl.disableVertexAttribArray(1);
    /* markers: origin = filled disc, insertion = ring, in the group's colour; faint where hidden, full where seen */
    var B = G.M, V = B.U; gl.useProgram(B.p);
    gl.uniformMatrix4fv(V.uM, false, g.mvp); gl.uniform3f(V.uEye, g.eye[0], g.eye[1], g.eye[2]);
    gl.uniform4f(V.uClip, c1[0], c1[1], c1[2], c1[3]); gl.uniform4f(V.uClip2, c2[0], c2[1], c2[2], c2[3]);
    gl.bindBuffer(gl.ARRAY_BUFFER, G.mb); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
    var px = (ph ? 15 : 12) * dpr;
    gl.uniform1f(V.uPts, 1);
    [[false, 0.5], [true, 1]].forEach(function(pass){
      if (pass[0]){ gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL); } else gl.disable(gl.DEPTH_TEST);
      G.mruns.forEach(function(r){
        var c = hex(grp(r[0]).col);
        gl.uniform4f(V.uC, c[0], c[1], c[2], pass[1]); gl.uniform4f(V.uO, 0.08, 0.09, 0.11, pass[1] * 0.95);
        gl.uniform1f(V.uRing, r[1] === "i" ? 1 : 0); gl.uniform1f(V.uPt, px);
        gl.drawArrays(gl.POINTS, r[2], r[3]);
        if (pass[0]){ drawn.markers += r[3]; drawn.byGroup[r[0]] = (drawn.byGroup[r[0]] || 0) + r[3]; }
      });
    });
    gl.disable(gl.DEPTH_TEST);
    if (G.lineAt >= 0){ gl.uniform1f(V.uPts, 0); gl.uniform4f(V.uC, 0.07, 0.08, 0.1, 0.9); gl.drawArrays(gl.LINES, G.lineAt, 2); drawn.line = 1; }
    /* the pulse on the end the camera was sent to */
    if (pulse){
      var age = (performance.now() - pulse.t0) / 1000;
      if (age > 2.4) pulse = null;
      else {
        var pm = pulse.m, x = posOf(pm), cc = hex(grp(pm.g).col), sz = px * (1.6 + 0.9 * Math.abs(Math.sin(age * Math.PI * 2)));
        var tmp = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, tmp); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(x), gl.STREAM_DRAW); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
        gl.uniform1f(V.uPts, 1); gl.uniform1f(V.uRing, 1); gl.uniform1f(V.uPt, sz); gl.uniform4f(V.uC, cc[0], cc[1], cc[2], 1); gl.uniform4f(V.uO, 1, 1, 1, 1);
        gl.drawArrays(gl.POINTS, 0, 1); gl.deleteBuffer(tmp); drawn.pulse = 1;
        requestAnimationFrame(redraw);
      }
    }
    gl.depthMask(true); gl.depthFunc(gl.LESS);
    placeTags(st.pk ? list.filter(function(m){ return m.it.k === st.pk.k && m.s === st.pk.s; }) : []);
  }
  /* the on-model tags of the picked structure's ends: "origin / insertion" beside each marker.
     Q540: no two tags overlap.  A tag keeps its last offset from its point while that offset is free, so it does not flicker
     while the camera moves; only then the others are placed, in the fixed marker order.  A far tag goes back when a place TAG_BACK px nearer is free.  A leader line runs
     from the point to its tag; a new place that covers no other point and crosses no other leader comes first.  Tags stay over the model's
     canvas, not under a panel or button while there is room beside it (tagCov: there was none).  A tag with no free place, or whose point is off the canvas, is hidden. */
  var tagSvg = null, tagPos = {}, tagCov = {}, tagFor = "", TAG_GAP = 3, TAG_BACK = 80;
  function placeTags(list){
    if (!tagBox){
      tagBox = el("div", {class:"att-tags", "aria-hidden":"true"}); document.body.appendChild(tagBox);
      tagSvg = document.createElementNS("http://www.w3.org/2000/svg", "svg"); tagSvg.setAttribute("class", "att-leads"); tagBox.appendChild(tagSvg);
    }
    while (tags.length < list.length){ var t = el("div", {class:"att-tag"}); tagBox.appendChild(t); tags.push(t); }
    var cr = api.canvasRect ? api.canvasRect() : api.canvas && api.canvas.getBoundingClientRect ? api.canvas.getBoundingClientRect() : null, X0 = cr ? Math.max(0, cr.left) : 0, Y0 = cr ? Math.max(0, cr.top) : 0;
    var W = cr ? Math.min(window.innerWidth, cr.right) : window.innerWidth, H = cr ? Math.min(window.innerHeight, cr.bottom) : window.innerHeight, who = list.length ? list[0].it.k + "|" + list[0].s : "", put = [], leads = [], pts = [], h = "";
    if (who !== tagFor){ tagFor = who; tagPos = {}; tagCov = {}; }
    tags.forEach(function(t, k){
      var m = list[k], p = m && api.toScreen ? api.toScreen(posOf(m)) : null;
      if (!p || p[0] < X0 || p[1] < Y0 || p[0] > W || p[1] > H){ t.hidden = true; return; }
      var tx = RO[m.role] + numTxt(m.end) + " · " + tgtName(m);
      t.hidden = false; if (t.textContent !== tx || t._w0 !== W){ t.textContent = tx; t._w0 = W; t._w = t.offsetWidth; t._h = t.offsetHeight; }
      t.style.borderColor = grp(m.g).col; pts.push({t:t, id:m.n, x:Math.round(p[0]), y:Math.round(p[1]), c:tagCov[m.n], w:t._w, h:t._h});
    });
    function box(q, o){ return [q.x + o[0], q.y + o[1], q.x + o[0] + q.w, q.y + o[1] + q.h]; }
    function lead(q, b){ return [q.x, q.y, Math.max(b[0], Math.min(q.x, b[2])), Math.max(b[1], Math.min(q.y, b[3]))]; }
    function hit(b, l){ for (var i = 0; i <= 16; i++){ var x = l[0] + (l[2] - l[0]) * i / 16, y = l[1] + (l[3] - l[1]) * i / 16; if (x > b[0] && x < b[2] && y > b[1] && y < b[3]) return true; } return false; }
    function free(b, clear, gap, q){   /* clear 2: no other leader crossed either; 1: no point covered; 0: no tag covered */
      if (b[0] < X0 + 2 || b[1] < Y0 + 2 || b[2] > W - 2 || b[3] > H - 2) return false;
      for (var i = 0; i < put.length; i++){ var c = put[i]; if (b[0] < c[2] + gap && b[2] + gap > c[0] && b[1] < c[3] + gap && b[3] + gap > c[1]) return false; }
      if (clear > 1){ var l = lead(q, b); if (leads.some(function(m){ return hit(b, m); }) || put.some(function(c){ return hit(c, l); })) return false; }
      return !clear || pts.every(function(p){ return p.x < b[0] - 7 || p.x > b[2] + 7 || p.y < b[1] - 7 || p.y > b[3] + 7; });
    }
    function open(b){   /* the model's canvas, and no panel or button, under the tag (the tags themselves take no pointer) */
      var y = (b[1] + b[3]) / 2; return [b[0] + 6, (b[0] + b[2]) / 2, b[2] - 6].every(function(x){ var e = document.elementFromPoint(x, y); return !!e && e.tagName === "CANVAS"; });
    }
    function far(q, o){ var dx = Math.max(o[0], 0, -o[0] - q.w), dy = Math.max(o[1], 0, -o[1] - q.h); return Math.sqrt(dx * dx + dy * dy); }
    function find(q){   /* the nearest free place: beside the point, then row by row up and down, then against a screen edge */
      var best = null, bd = 1e9, step = q.h + TAG_GAP, n = Math.ceil((H - Y0) / step), xs = [10, -q.w - 10, 34, -q.w - 34, -q.w / 2, X0 + 4 - q.x, W - 4 - q.w - q.x];
      [2, 1, 0, -1].forEach(function(clear){
        for (var r = 0; r <= 2 * n && !best; r++){
          var dy = (r % 2 ? 1 : -1) * Math.ceil(r / 2) * step - q.h / 2 - 6;
          xs.forEach(function(dx){ var o = [Math.round(dx), Math.round(dy)], d = far(q, o); if (d < bd && free(box(q, o), Math.max(clear, 0), TAG_GAP, q) && (clear < 0 || open(box(q, o)))){ best = o; bd = d; } });
        }
      });
      return best;
    }
    function put1(q, o){ q.o = o; q.b = box(q, o); q.l = lead(q, q.b); put.push(q.b); leads.push(q.l); }
    function take(q){ put.splice(put.indexOf(q.b), 1); leads.splice(leads.indexOf(q.l), 1); }
    pts.forEach(function(q){ var o = tagPos[q.id]; if (o && free(box(q, o), 0, 0, q) && (q.c || open(box(q, o)))) put1(q, o); });     /* every tag that can stay, stays; only then the others look for a place */
    pts.forEach(function(q){
      var f;
      if (!q.o){ f = find(q); if (f) put1(q, f); }
      else if (q.c || far(q, q.o) > TAG_BACK){ take(q); f = find(q); put1(q, f && (q.c ? open(box(q, f)) : far(q, f) < far(q, q.o) - TAG_BACK) ? f : q.o); }
    });
    pts.forEach(function(q){
      if (!q.o){ q.t.hidden = true; delete tagPos[q.id]; return; }
      tagPos[q.id] = q.o; tagCov[q.id] = !open(q.b); q.t.style.left = q.b[0] + "px"; q.t.style.top = q.b[1] + "px";
      var d = 'd="M' + q.l[0] + " " + q.l[1] + "L" + q.l[2] + " " + q.l[3] + '"';
      h += '<path class="att-lead0" ' + d + '/><path class="att-lead" data-n="' + q.id + '" ' + d + "/>";
    });
    if (tagSvg._h !== h){ tagSvg._h = h; tagSvg.innerHTML = h; }
  }

  /* Q535: "insertion 3/7" when a structure has several; the name of what the point sits on (a bone, or a fascia / ligament mesh) */
  function numTxt(e){ return e && e.of > 1 ? " " + e.n + "/" + e.of : ""; }
  function tgtName(m){ var r = project(m) && m.tm ? IX.byI[m.bi] : null; return r ? String(r.name || r.id) : m.end.tn ? m.end.tn : pretty(m.end.bone || (m.end.tg || "")); }
  /* ---------------- picking a structure: highlight (marks + fade), card ---------------- */
  function roleList(pk, ro){ return IX.mk.filter(function(m){ return m.it.k === pk.k && m.s === pk.s && m.role === ro && project(m); }); }
  /* the current pair: the origin and insertion the user is on (st.pk.ix; the first of each by default) */
  function ends(pk){
    var o = roleList(pk, "o"), i = roleList(pk, "i"), ix = pk.ix || {};
    return {o:o.length ? o[Math.max(0, ix.o || 0) % o.length] : null, i:i.length ? i[Math.max(0, ix.i || 0) % i.length] : null, no:o.length, ni:i.length};
  }
  function meshIds(it, s){
    var ids = (it.m && it.m[s]) || [];
    if (!ids.length && it.pm) ids = it.pm[s] || [];
    if (!ids.length && it.m){ Object.keys(it.m).forEach(function(k){ ids = ids.concat(it.m[k]); }); }
    return ids.filter(function(id){ return !!IX.byId[id]; });
  }
  function sidesOf(it){
    var s = {}; it.ends.forEach(function(e){ Object.keys(e.pts || {}).forEach(function(k){ s[k] = 1; }); });
    Object.keys(it.m || {}).forEach(function(k){ s[k] = 1; });
    var L = Object.keys(s).filter(function(k){ return k === "r" || k === "l" || k === "m"; });
    L.sort(function(a, b){ return "rlm".indexOf(a) - "rlm".indexOf(b); });
    return L.length ? L : ["r"];
  }
  function highlight(it, s){
    var C = sel(); if (!C || !C.markIds) return;
    if (!saved && C.snapshot) saved = C.snapshot();
    var ids = it ? meshIds(it, s) : [];
    var n = ids.length ? C.markIds(ids, true, true, true) : 0;
    if (n && C.setGroup) C.setGroup("oth", "fade", true);
    ownMarks = n ? ids.slice().sort().join(",") : null;
  }
  function pick(k, s, end, quiet, mn){
    var it = IX.byKey[k]; if (!it) return false;
    if (!s){ s = sidesOf(it)[0]; }
    var other = !st.pk || st.pk.k !== k || st.pk.s !== s;
    st.pk = {k:k, s:s, end:end || null, ix:{o:-1, i:-1}}; line = false; bone = null;
    if (mn != null && end){ var L0 = roleList(st.pk, end); for (var q = 0; q < L0.length; q++) if (L0[q].n === mn) st.pk.ix[end] = q; }
    var seen = inUse();
    if (!quiet) highlight(it, s);
    render(); redraw();
    if (!quiet && seen) stayOpen(other);
    return true;
  }
  /* Q540: a phone or an upright tablet shows one window at a time (NMSKLayout, FOLD).  A tap on the model opens the name card, newer than this
     panel, which folded to its tab with the card or bone list just asked for inside it.  When the panel was in sight at the tap it stays and
     the name card waits in its tab.  The same when the panel opens with a structure picked before: the Selected window opens in the same moment.
     (The Selected window that a later pick opens is layout.js's own rule, Q542.)  The panel is low there: it scrolls to a new card, which
     would otherwise lie under the controls. */
  var tapSeen = null;
  function inSight(){ return !!panel && !panel.hidden && !panel.classList.contains("q406-fold") && !panel.classList.contains("nm-col"); }
  function tapped(){ return !!(tapSeen && tapSeen.v && Date.now() - tapSeen.t < 4000); }
  function inUse(){ return inSight() || tapped(); }
  function hold(){ var L = window.NMSKLayout; if (!L || !L.dock || !L.unfold) return; try { L.dock(); if (on && !panel.hidden && !inSight()) L.unfold("#nm-att"); } catch (e){} }
  function stayOpen(other){
    var L = window.NMSKLayout; if (!L || !L.sheetMode) return;
    if (tapped()){ hold(); setTimeout(hold, 500); }      /* the name card can open a moment after the tap */
    if (other && L.sheetMode()) ui.card.scrollIntoView({block:"start"});
  }
  function unpick(){ st.pk = null; line = false; var C = sel(); if (C && ownMarks && C.markIds) C.markIds([], true, true, true); ownMarks = null; render(); redraw(); }
  /* the camera to a point, in steps (a short flight, not a jump) */
  function flyTo(p, dist){
    var v = api.view ? api.view() : null; if (!v){ api.focus(p, dist); return; }
    var a = v.target.slice(), d0 = d3(v.eye, v.target), d1 = dist || Math.min(d0, 320), t0 = performance.now(), T = 520;
    fly = {to:p.slice(), at:t0}; flyN++;
    (function step(){
      var u = Math.min(1, (performance.now() - t0) / T), e = u < 0.5 ? 2 * u * u : 1 - Math.pow(-2 * u + 2, 2) / 2;
      api.focus([a[0] + (p[0] - a[0]) * e, a[1] + (p[1] - a[1]) * e, a[2] + (p[2] - a[2]) * e], d0 + (d1 - d0) * e);
      if (u < 1) requestAnimationFrame(step); else fly.done = performance.now();
    })();
  }
  function centreOf(ids){
    var lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9];
    ids.forEach(function(id){ var r = IX.byId[id]; if (!r) return; for (var k = 0; k < 3; k++){ lo[k] = Math.min(lo[k], r.bmin[k]); hi[k] = Math.max(hi[k], r.bmax[k]); } });
    return lo[0] < 1e9 ? [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2] : null;
  }
  /* "show the other end": the end opposite to the one clicked (or the insertion when the structure was picked as a whole) */
  function otherEnd(){
    if (!st.pk) return {ok:false, why:"לא נבחר מבנה"};
    var it = IX.byKey[st.pk.k], from = st.pk.end || "o", to = from === "o" ? "i" : "o", Lt = roleList(st.pk, to), ix = st.pk.ix || (st.pk.ix = {o:-1, i:-1});
    if (Lt.length) ix[to] = (ix[to] + 1) % Lt.length;   /* Q535: each visit to the other role goes on to its next point (insertion 1/5, 2/5 ...) */
    var ab = ends(st.pk), m = ab[to];
    if (it.bony && to === "o"){   /* a tendon: its other end is the muscle */
      var me = it.muscle_end || {}, pt = me.pts && me.pts[st.pk.s];
      var c = pt ? pt.xyz : centreOf(meshIds({m:it.pm || {}}, st.pk.s));
      if (!c){ msg = "לקצה השרירי של הגיד אין נקודה בעמוד"; render(); return {ok:false, why:msg}; }
      flyTo(c, 300); line = false; msg = pt ? "הקצה השרירי: צומת שריר-גיד (נקודה ממוקמת בכלל)" : "הקצה השרירי: " + (me.why || "") + " — המצלמה ממסגרת את השריר";
      render(); redraw(); return {ok:true, to:"muscle", at:c};
    }
    if (!m){
      var miss = it.ends.filter(function(e){ return e.r === to; })[0];
      msg = "ל" + RO[to] + " אין נקודה ממוקמת בצד הזה" + (miss && miss.why ? ": " + miss.why : "");
      render(); return {ok:false, why:msg};
    }
    var x = posOf(m);
    flyTo(x, 300); pulse = {m:m, t0:performance.now()}; line = !!(ab.o && ab.i); st.pk.end = to;
    msg = Lt.length > 1 ? RO[to] + " " + (ix[to] + 1) + "/" + Lt.length + " מהנקודות הממוקמות: " + (m.end.lab || m.end.lm || "") + " — לחיצה נוספת (דרך הקצה השני) עוברת לבאה" : "";
    render(); redraw();
    return {ok:true, to:to, at:x};
  }

  /* ---------------- the card ---------------- */
  function srcTxt(keys){ return (keys || []).map(function(k){ var r = D.refs[k]; return r ? r.t : k; }).join(" · "); }
  function srcHtml(keys){ return (keys || []).map(function(k){ var r = D.refs[k]; if (!r) return esc(k);
    return r.doi ? '<a href="https://doi.org/' + esc(r.doi) + '" target="_blank" rel="noopener">' + esc(r.t) + "</a>" : esc(r.t); }).join(" · "); }
  var STB = {"verified":["att-ok", "מאומת", "נבדק מול המקור המצוטט (עמוד בספר או תקציר המאמר)"], "recalled-unverified":["att-unv", "לא מאומת", "ספר לימוד מהזיכרון; לא נבדק מול עמוד"],
             "contested":["att-ctd", "שנוי במחלוקת", "המקורות חלוקים; שני הצדדים מצוטטים"]};
  var TKH = {fascia:"פאסיה", ligament:"רצועה", tendon:"גיד", retinaculum:"רטינקולום", aponeurosis:"אפונאורוזיס", capsule:"קופסית המפרק", meniscus:"מניסקוס", membrane:"קרום", skin:"עור", sclera:"סקלרה", viscera:"איבר"};
  function endRows(it, s, role){
    var L = it.ends.filter(function(e){ return e.r === role; });
    if (it.q535) L.sort(function(a, b){ return (a.sub ? 1 : 0) - (b.sub ? 1 : 0) || (a.n || 0) - (b.n || 0); });
    else L.sort(function(a, b){ return (b.pts && b.pts[s] ? 1 : 0) - (a.pts && a.pts[s] ? 1 : 0); });
    if (!L.length) return '<li class="att-grey">אין רישום בנתוני העמוד</li>';
    return L.map(function(e){
      var p = e.pts && e.pts[s], m = p ? IX.mk.filter(function(x){ return x.end === e && x.s === s; })[0] : null, ok = m && project(m);
      var bm = ok ? IX.byI[m.bi] : null;
      var meta = ok ? "נקודה ממוקמת (" + esc(pretty(m.rule)) + ") · גבול שגיאה " + (m.conv ? CONV_MM + " מ\"מ — המוסכמה שלנו (אין נתון)" : (+m.e).toFixed(1) + " מ\"מ") +
                 " · הוטלה על " + esc(bm ? bm.name : "העצם") + " (הזזה " + m.shift.toFixed(1) + " מ\"מ)" : esc((p ? m && m.why : e.why) || "אין נקודה ממוקמת");
      if (e.q535 || e.sub){
        var sb = STB[e.st] || null, tk = e.tk && e.tk !== "bone" ? TKH[e.tk] || e.tk : "";
        return '<li class="' + (ok ? "" : "att-grey") + (e.sub ? " att-detail" : "") + '"' + (ok ? ' data-end="' + role + '" data-mn="' + m.n + '"' : "") + ">" +
          (e.of > 1 ? '<span class="att-num">' + e.n + "/" + e.of + "</span> " : "") + (e.sub ? '<span class="att-sub">פירוט: </span>' : "") +
          "<b>" + esc(e.lab || e.lm || e.t || "") + "</b>" + (tk ? ' <span class="att-tk">' + esc(tk) + "</span>" : "") +
          (sb ? ' <span class="' + sb[0] + '" title="' + esc(sb[2]) + '">' + sb[1] + "</span>" : (e.u ? ' <span class="att-unv">לא מאומת</span>' : "")) +
          (e.var ? ' <span class="att-sub" title="לא בכל גוף">וריאנט</span>' : "") +
          '<div class="att-sub">' + meta + "</div>" + (e.note ? '<div class="att-sub">' + esc(e.note) + "</div>" : "") +
          (e.src && e.src.length ? '<div class="att-cite">' + srcHtml(e.src) + "</div>" : "") + "</li>";
      }
      return '<li class="' + (ok ? "" : "att-grey") + '"' + (ok ? ' data-end="' + role + '" data-mn="' + m.n + '"' : "") + '><b>' + esc(pretty(e.bone || "—")) + "</b> · " + esc(e.lm || e.t || "") +
        (e.via ? ' <span class="att-sub">(דרך ' + esc(pretty(e.via)) + ")</span>" : "") + (e.u ? ' <span class="att-unv" title="ספר לימוד בלבד; לא נבדק מול מקור ראשוני">לא מאומת</span>' : "") +
        (e.conv ? ' <span class="att-sub" title="לרצועה ולפאסיה יש שתי אחיזות; &quot;מוצא&quot; ו&quot;אחיזה&quot; כאן הם לפי מוסכמת הנתונים">לפי מוסכמה</span>' : "") +
        '<div class="att-sub">' + meta + "</div>" + (e.src && e.src.length ? '<div class="att-cite">' + srcHtml(e.src) + "</div>" : "") + "</li>";
    }).join("");
  }
  function cardHtml(){
    var pk = st.pk, it = IX.byKey[pk.k], G = grp(it.g), ab = ends(pk), h = [];
    h.push('<div class="att-ct"><i style="background:' + esc(G.col) + '"></i><h3 data-att="name">' + esc(it.n) + "</h3>" +
           (pk.s !== "m" ? '<span class="att-sub">(' + sideTxt(pk.s) + ")</span>" : "") + '<button type="button" class="att-mini" data-a="unpick" title="נקה בחירה">×</button></div>');
    var sides = sidesOf(it);
    if (sides.length > 1) h.push('<div class="att-seg" role="group">' + sides.map(function(s){ return '<button type="button" data-side="' + s + '" aria-pressed="' + (s === pk.s) + '">' + (sideTxt(s) || "אמצע") + "</button>"; }).join("") + "</div>");
    h.push('<div class="att-sub">' + esc(G.he) + " · " + esc(pretty(it.rg)) + "</div>");
    if (it.bony){
      var me = it.muscle_end || {};
      h.push('<h4>קצה שרירי</h4><ul class="att-ends"><li' + (me.pts && me.pts[pk.s] ? "" : ' class="att-grey"') + "><b>" + esc((me.via || []).map(pretty).join(", ")) + "</b> · " + esc(me.lm || "") +
             '<div class="att-sub">' + esc(me.pts && me.pts[pk.s] ? "צומת שריר-גיד ממוקם" : (me.why || "")) + "</div></li></ul>");
      h.push('<h4>קצה גרמי</h4><ul class="att-ends" data-att="ins">' + endRows(it, pk.s, "i") + endRows(it, pk.s, "o").replace('<li class="att-grey">אין רישום בנתוני העמוד</li>', "") + "</ul>");
    } else {
      if (it.q535 && it.q535.note) h.push('<p class="att-sub" data-att="q535">' + esc(it.q535.note) + "</p>");
      h.push('<h4><span class="att-k o"></span>' + RO.o + ' <small>origin</small></h4><ul class="att-ends" data-att="org">' + endRows(it, pk.s, "o") + "</ul>");
      h.push('<h4><span class="att-k i"></span>' + RO.i + ' <small>insertion</small></h4><ul class="att-ends" data-att="ins">' + endRows(it, pk.s, "i") + "</ul>");
    }
    if (ab.o && ab.i){
      var now = d3(posOf(ab.o), posOf(ab.i)), rest = d3(ab.o.rest, ab.i.rest), posed = window.__poseAtRest === false;
      h.push('<p class="att-span" data-att="span" data-mm="' + now.toFixed(1) + '"><b>מרחק בין הקצוות' + (ab.no > 1 || ab.ni > 1 ? " (" + RO.o + numTxt(ab.o.end) + " ↔ " + RO.i + numTxt(ab.i.end) + ")" : "") + ":</b> " + now.toFixed(0) + " מ\"מ" + (posed ? " בתנוחה הנוכחית (" + rest.toFixed(0) + " מ\"מ בתנוחת המודל)" : "") +
             '<br><span class="att-sub">נמדד בעמוד: קו ישר בין שתי הנקודות שעל העצם — לא אורך המבנה לאורך מסלולו.</span></p>');
    } else h.push('<p class="att-span att-grey" data-att="span">אין מרחק: לא לשני הקצוות יש נקודה ממוקמת בצד הזה.</p>');
    if (it.act && (it.act.a.length || it.act.j.length)){
      h.push("<h4>מפרקים ופעולה</h4>" + (it.act.j.length ? '<div data-att="joints">מפרקים שהפעולות המצוטטות מזיזות (מודל התנוחה): <b>' + esc(it.act.j.map(pretty).join(", ")) + "</b></div>" : "") +
             (it.act.a.length ? '<ul class="att-act">' + it.act.a.map(function(a){ return "<li>" + esc(a) + "</li>"; }).join("") + "</ul>" : "") + '<div class="att-cite">' + esc(it.act.s) + "</div>");
    } else if (it.rec && (it.rec.joint || it.rec.fn)){
      h.push("<h4>" + (it.g === "lig" ? "מפרק ותפקיד" : "תפקיד") + "</h4>" + (it.rec.joint ? '<div data-att="joints">מפרק (לפי הרשומה): <b>' + esc(pretty(it.rec.joint)) + "</b></div>" : "") +
             (it.rec.fn ? '<p class="att-fn">' + esc(it.rec.fn) + "</p>" : "") + (it.rec.s ? '<div class="att-cite">' + esc(it.rec.s) + "</div>" : ""));
    } else h.push('<p class="att-sub">אין בעמוד נתוני פעולה או מפרק למבנה הזה.</p>');
    h.push('<div class="att-row"><button type="button" class="att-pri" data-a="other" id="att-other">הצג את הקצה השני</button>' +
           '<button type="button" data-a="frame">מסגר את המבנה</button></div>');
    if (msg) h.push('<p class="att-msg" data-att="msg">' + esc(msg) + "</p>");
    return h.join("");
  }
  function boneHtml(){
    var r = IX.byId[bone.id], rows = IX.mk.filter(function(m){ return project(m) && m.bi === bone.i && st.g[m.g]; }), near = 35;
    rows.forEach(function(m){ m._d = bone.p ? d3(posOf(m), bone.p) : null; });
    rows.sort(function(a, b){ return (a._d == null ? 0 : a._d) - (b._d == null ? 0 : b._d) || String(a.it.n).localeCompare(String(b.it.n)); });
    var h = ['<div class="att-ct"><h3 data-att="bone">' + esc(r ? r.name : bone.id) + '</h3><button type="button" class="att-mini" data-a="unbone" title="סגור">×</button></div>'];
    if (!rows.length){ h.push('<p class="att-sub">בקבוצות שנבחרו אין נקודת מוצא או אחיזה ממוקמת על העצם הזה.</p>'); return h.join(""); }
    var nearN = bone.p ? rows.filter(function(m){ return m._d <= near; }).length : 0;
    h.push('<div class="att-sub" data-att="bone-n">' + rows.length + " נקודות על העצם" + (bone.p ? " · " + nearN + " באזור הלחיצה (עד " + near + " מ\"מ)" : "") + "</div>");
    D.groups.forEach(function(G){
      var L = rows.filter(function(m){ return m.g === G.k; }); if (!L.length) return;
      h.push('<h4><i class="att-dot" style="background:' + esc(G.col) + '"></i>' + esc(G.he) + " (" + L.length + ")</h4>");
      ["o", "i"].forEach(function(ro){
        var LL = L.filter(function(m){ return m.role === ro; }); if (!LL.length) return;
        h.push('<div class="att-sub"><span class="att-k ' + ro + '" style="--c:' + esc(G.col) + '"></span>' + RO[ro] + "</div><ul class=\"att-list\" data-att=\"bone-" + G.k + "-" + ro + "\">" + LL.map(function(m){
          return '<li><button type="button" data-pick="' + esc(m.it.k) + '" data-side="' + m.s + '" data-end="' + m.role + '"' + (m._d != null && m._d <= near ? ' class="att-near"' : "") + ">" + esc(m.it.n) +
                 ' <span class="att-sub">' + esc(m.end.lm || "") + (m._d != null ? " · " + m._d.toFixed(0) + " מ\"מ" : "") + "</span></button></li>"; }).join("") + "</ul>");
      });
    });
    return h.join("");
  }
  function listHtml(){
    if (st.sc === "sel") return '<p class="att-sub">מוצגים רק הקצוות של המבנה הנבחר. בחרו מבנה ברשימה, במודל, או לחצו על עצם.</p>';
    if (st.b) return boneListHtml();
    var L = D.items.filter(passes), h = [];
    var nPts = 0; L.forEach(function(it){ it.ends.forEach(function(e){ nPts += Object.keys(e.pts || {}).length; }); });
    h.push('<div class="att-sub" data-att="list-n">' + L.length + " מבנים · " + nPts + " נקודות ממוקמות" + "</div>");
    D.groups.forEach(function(G){
      var LL = L.filter(function(it){ return it.g === G.k; }); if (!LL.length) return;
      h.push('<details class="att-grp"' + (LL.length <= 12 ? " open" : "") + '><summary><i class="att-dot" style="background:' + esc(G.col) + '"></i>' + esc(G.he) + " (" + LL.length + ")</summary><ul class=\"att-list\">" +
        LL.map(function(it){
          var o = it.ends.some(function(e){ return (e.r === "o" || it.bony) && Object.keys(e.pts || {}).length; }), i = it.ends.some(function(e){ return e.r === "i" && Object.keys(e.pts || {}).length; });
          var none = !o && !i, why = none ? (it.ends[0] && it.ends[0].why) || "אין נקודה ממוקמת" : "";
          return '<li><button type="button" data-pick="' + esc(it.k) + '"' + (none ? ' class="att-grey" title="' + esc(why) + '"' : "") + ">" + esc(it.n) +
                 ' <span class="att-sub">' + (it.bony ? (o || i ? "קצה גרמי ✓" : "ללא נקודה") : (o ? "מוצא ✓" : "מוצא —") + " · " + (i ? "אחיזה ✓" : "אחיזה —")) + "</span></button></li>";
        }).join("") + "</ul></details>");
    });
    return h.join("");
  }

  /* ---------------- the panel (a Q421 window) ---------------- */
  function build(){
    if (panel) return panel;
    panel = el("div", {id:"nm-att", class:"nm-att", role:"dialog", "aria-label":"מוצא ואחיזה", dir:"rtl", hidden:"hidden"});
    var gchips = D.groups.map(function(G){
      return '<button type="button" class="att-chip" data-g="' + G.k + '" aria-pressed="true" title="' + esc(G.en) + '"><i style="background:' + esc(G.col) + '"></i>' + esc(G.he) + "<small></small></button>";
    }).join("");
    var bopts = '<option value="">כל העצמות · All bones (' + IX.bnames.length + ")</option>" + IX.bnames.map(function(b){ var c = boneCounts(b, true);
      return '<option value="' + esc(b) + '">' + "\u2068" + esc(pretty(b)) + "\u2069 — " + c.o + " מוצא · " + c.i + " אחיזה" + "</option>"; }).join("");
    var ropts = '<option value="">כל האזורים</option>' + IX.rgs.map(function(b){ return '<option value="' + esc(b) + '">' + esc(pretty(b)) + "</option>"; }).join("");
    panel.innerHTML = '<div class="at-head"><b>מוצא ואחיזה</b><span class="att-en">Attachments</span><button type="button" class="att-x" id="nm-att-x" aria-label="סגור" title="סגור">×</button></div>' +
      '<div class="att-body"><section class="att-ctl">' +
      '<div class="att-bones" data-att="bones"><button type="button" class="att-bstep" data-a="bprev" title="Previous bone">הקודמת · Prev</button>' +
      '<select id="att-b" aria-label="עצם · Bone">' + bopts + '</select><button type="button" class="att-bstep" data-a="bnext" title="Next bone">הבאה · Next</button></div>' +
      '<div class="att-bnow" data-att="bnow"></div>' +
      '<label class="att-ligsw" data-att="ligsw"><input type="checkbox" id="att-lig" checked> <b>כולל רצועות</b> <span class="att-sub">Include ligaments</span></label>' +
      '<div class="att-legend" data-att="legend">' + gchips + "</div>" +
      '<div class="att-keys" data-att="keys"><span>צבע = סוג המבנה</span><span><span class="att-k o"></span>עיגול מלא = מוצא (origin)</span><span><span class="att-k i"></span>טבעת = אחיזה (insertion)</span></div>' +
      '<p class="att-off" data-att="off" hidden></p>' +
      '<div class="att-seg" role="group" data-att="ro"><button type="button" data-ro="both">שניהם</button><button type="button" data-ro="o">מוצאים בלבד</button><button type="button" data-ro="i">אחיזות בלבד</button></div>' +
      '<div class="att-seg" role="group" data-att="sc"><button type="button" data-sc="all">כל המסוננים</button><button type="button" data-sc="sel">רק הנבחר</button></div>' +
      '<div class="att-f"><input type="search" id="att-q" placeholder="חיפוש לפי שם" aria-label="חיפוש לפי שם"><select id="att-rg" aria-label="אזור">' + ropts + "</select></div>" +
      '<p class="att-hint">לחיצה על נקודת חיבור, על מבנה או על עצם פותחת את הכרטיס. <a href="#" data-a="info">מה נמדד ומה המוסכמה שלנו</a></p>' +
      '<p class="att-cov1" data-att="cov">' + covLine() + "</p></section>" +
      '<section class="att-card" data-att="card" aria-live="polite"></section><section class="att-res" data-att="list"></section></div>';
    document.body.appendChild(panel);
    ui = {card:panel.querySelector(".att-card"), list:panel.querySelector(".att-res"), ctl:panel.querySelector(".att-ctl"), q:panel.querySelector("#att-q"),
          b:panel.querySelector("#att-b"), rg:panel.querySelector("#att-rg"), body:panel.querySelector(".att-body"), lig:panel.querySelector("#att-lig"),
          bnow:panel.querySelector("[data-att=bnow]"), off:panel.querySelector("[data-att=off]")};
    var C = sel(), fb = null; try { fb = C && C.fadeBox ? C.fadeBox({fading:true, cls:"att-fb"}) : null; } catch (e){ fb = null; }
    if (fb) ui.ctl.appendChild(fb);
    panel.querySelector("#nm-att-x").addEventListener("click", function(){ close(); });
    panel.addEventListener("click", function(e){
      var b = e.target.closest("button, a"); if (!b) return;
      if (b.hasAttribute("data-g")){ st.g[b.getAttribute("data-g")] = !st.g[b.getAttribute("data-g")]; changed(); }
      else if (b.hasAttribute("data-ro")){ st.ro = b.getAttribute("data-ro"); changed(); }
      else if (b.hasAttribute("data-sc")){ st.sc = b.getAttribute("data-sc"); changed(); }
      else if (b.hasAttribute("data-pick")) pick(b.getAttribute("data-pick"), b.getAttribute("data-side"), b.getAttribute("data-end"));
      else if (b.hasAttribute("data-side") && st.pk){ pick(st.pk.k, b.getAttribute("data-side"), null); }
      else if (b.getAttribute("data-a") === "other") otherEnd();
      else if (b.getAttribute("data-a") === "frame" && st.pk){ var c = centreOf(meshIds(IX.byKey[st.pk.k], st.pk.s)); if (c) flyTo(c, 420); }
      else if (b.getAttribute("data-a") === "unpick") unpick();
      else if (b.getAttribute("data-a") === "unbone"){ bone = null; render(); }
      else if (b.getAttribute("data-a") === "bprev") stepBone(-1);
      else if (b.getAttribute("data-a") === "bnext") stepBone(1);
      else if (b.getAttribute("data-a") === "unhide"){ ["mus", "ten", "lig", "fas"].forEach(function(k){ st.g[k] = true; }); st.ro = "both"; st.rg = ""; st.q = ""; st.sc = "all"; if (ui.q) ui.q.value = ""; changed(); }
      else if (b.getAttribute("data-a") === "info"){ e.preventDefault(); try { if (window.NMSKInfo && NMSKInfo.open) NMSKInfo.open("att451"); } catch (e2){} }
    });
    ui.card.addEventListener("click", function(e){
      var li = e.target.closest("li[data-end]"); if (!li || e.target.closest("button")) return;
      var ro = li.getAttribute("data-end"), mn = +li.getAttribute("data-mn"), L = roleList(st.pk, ro), q = -1;
      for (var k = 0; k < L.length; k++) if (L[k].n === mn) q = k;
      if (q < 0 && L.length) q = 0;
      if (q >= 0){ var m = L[q]; st.pk.ix = st.pk.ix || {o:-1, i:-1}; st.pk.ix[ro] = q; st.pk.end = ro; flyTo(posOf(m), 300); pulse = {m:m, t0:performance.now()}; line = true; render(); redraw(); }
    });
    ui.q.addEventListener("input", function(){ st.q = ui.q.value.trim(); changed(true); });
    ui.b.addEventListener("change", function(){ st.b = ui.b.value; changed(); flyBone(); });
    ui.lig.addEventListener("change", function(){ st.g.lig = !!ui.lig.checked; changed(); });
    ui.rg.addEventListener("change", function(){ st.rg = ui.rg.value; changed(); });
    window.addEventListener("keydown", function(e){ if (e.key === "Escape" && panel && !panel.hidden && panel.contains(document.activeElement)) close(); }, true);
    /* Q540: a pick and the search text are how one finds a structure, not changes to keep: NMSKWin's keep / discard question comes only when a
       filter differs from the opening.  (window, capture: before NMSKWin's own listener on the document) */
    window.addEventListener("click", function(e){
      var t = e.target && e.target.closest ? e.target.closest("#nm-att-x") : null, W = window.NMSKWin;
      if (!t || closing || !W || !W.close || filters() !== openF) return;
      e.preventDefault(); e.stopImmediatePropagation(); closing = true;
      try { if (!W.close("att451", "keep")) close(); } finally { closing = false; }
    }, true);
    try { if (window.NMSKMove && NMSKMove.add) NMSKMove.add({key:"att451", el:"nm-att", at:"tl", label:"the attachments", first:true, head:".at-head", into:function(){ return panel.querySelector(".at-head"); }}); } catch (e){}
    return panel;
  }
  var closing = false, openF = null;
  function filters(){ var v = getState(); return [v.g, v.ro, v.sc, v.b, v.rg].join("|"); }
  function changed(typing){ wr(); render(); redraw(); if (!typing && window.NMSKHistory && NMSKHistory.commit) { try { NMSKHistory.commit(); } catch (e){} } }
  function syncCtl(){
    if (!panel) return;
    Array.prototype.forEach.call(panel.querySelectorAll("[data-g]"), function(b){
      var k = b.getAttribute("data-g"); b.setAttribute("aria-pressed", String(!!st.g[k]));
      var n = 0; IX.mk.forEach(function(m){ if (m.g === k) n++; }); b.querySelector("small").textContent = " " + n;
    });
    Array.prototype.forEach.call(panel.querySelectorAll("[data-ro]"), function(b){ b.setAttribute("aria-pressed", String(b.getAttribute("data-ro") === st.ro)); });
    Array.prototype.forEach.call(panel.querySelectorAll("[data-sc]"), function(b){ b.setAttribute("aria-pressed", String(b.getAttribute("data-sc") === st.sc)); });
    if (ui.q && ui.q.value.trim() !== st.q && document.activeElement !== ui.q) ui.q.value = st.q;
    if (ui.b) ui.b.value = st.b; if (ui.rg) ui.rg.value = st.rg;
    if (ui.lig) ui.lig.checked = !!st.g.lig;
    if (ui.bnow){
      var k = IX.bnames.indexOf(st.b);
      if (k < 0) ui.bnow.innerHTML = '<span class="att-sub">בחרו עצם (רשימה, הקודמת / הבאה) או לחצו על עצם במודל · Pick a bone</span>';
      else { var c = boneCounts(st.b, false);
        ui.bnow.innerHTML = "<bdi><b>" + esc(pretty(st.b)) + '</b></bdi> <span class="att-sub">(עצם <bdi>' + (k + 1) + "/" + IX.bnames.length + "</bdi>)</span> · <span>" + c.o + " מוצאים</span> · <span>" + c.i + " אחיזות</span>" +
          (c.grey ? ' · <span class="att-grey">' + c.grey + " ללא נקודה (באפור)</span>" : ""); }
    }
    if (ui.off){
      var hid = [];
      D.groups.forEach(function(G){ if (!st.g[G.k]) hid.push(G.he + " (" + D.coverage[G.k].structures + ")"); });
      if (st.ro !== "both") hid.push(st.ro === "o" ? "האחיזות" : "המוצאים");
      if (st.rg) hid.push("אזורים אחרים מ-" + pretty(st.rg)); if (st.q) hid.push('מה שלא מתאים לחיפוש "' + st.q + '"'); if (st.sc === "sel") hid.push("כל מה שלא נבחר");
      ui.off.hidden = !hid.length;
      ui.off.innerHTML = hid.length ? "<b>מוסתרים כעת · Hidden now:</b> " + esc(hid.join(", ")) + ' <button type="button" data-a="unhide">הצג הכל · Show all</button>' : "";
    }
  }
  /* Q470: the bone browser */
  function boneCounts(b, all){   /* ends on bone b: placed origins / insertions, and ends with no placed point (all = every group, else the groups shown) */
    var c = {o:0, i:0, grey:0};
    D.items.forEach(function(it){
      if (!all && !st.g[it.g]) return;
      it.ends.forEach(function(e){ if (e.bone !== b) return; if (Object.keys(e.pts || {}).length) c[e.r === "o" ? "o" : "i"]++; else c.grey++; });
    });
    return c;
  }
  function covLine(){
    var c = D.coverage, L = D.groups.map(function(G){ var x = c[G.k]; return G.he + " " + x.structures + (G.k === "ten" ? " (" + x.both_placed + " עם שני הקצוות)" : ""); }), grey = 0;
    D.groups.forEach(function(G){ grey += c[G.k].no_point; });
    return "<b>בנתונים:</b> " + esc(L.join(" · ")) + ". " + grey + " מבנים ללא נקודה ממוקמת מוצגים באפור, לא מצוירים.";
  }
  function flyBone(){
    if (!st.b || !on) return;
    var M = IX.mk.filter(function(m){ return boneKey(m) === st.b && st.g[m.g] && project(m); }), R = M.filter(function(m){ return m.s !== "l"; });
    var P = (R.length ? R : M).map(posOf);   /* one side (the right, or the midline) framed, not both limbs at once */
    if (!P.length){ msg = "לעצם הזו אין נקודה ממוקמת בקבוצות המוצגות"; render(); return; }
    msg = "";
    var lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9];
    P.forEach(function(p){ for (var k = 0; k < 3; k++){ lo[k] = Math.min(lo[k], p[k]); hi[k] = Math.max(hi[k], p[k]); } });
    flyTo([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2], Math.max(260, 2.4 * d3(lo, hi)));
  }
  function stepBone(d){
    var L = IX.bnames, k = L.indexOf(st.b);
    k = k < 0 ? (d > 0 ? 0 : L.length - 1) : (k + d + L.length) % L.length;
    if (st.pk) unpick(); bone = null;
    st.b = L[k]; changed(); flyBone();
    return st.b;
  }
  function openBones(b){
    if (!open()) return false;
    if (st.pk) unpick(); bone = null; st.sc = "all";
    if (b && IX.bnames.indexOf(b) >= 0) st.b = b;
    else if (IX.bnames.indexOf(st.b) < 0){ var best = null; IX.bnames.forEach(function(n){ var c = boneCounts(n, true); if (!best || c.o + c.i > best.n) best = {b:n, n:c.o + c.i}; }); st.b = best ? best.b : ""; }
    changed(); flyBone();
    try { var s = panel.querySelector("[data-att=bones]"); if (s && s.scrollIntoView) s.scrollIntoView({block:"nearest"}); } catch (e){}
    return true;
  }
  function boneListHtml(){
    var h = [], tot = 0;
    D.groups.forEach(function(G){
      if (!st.g[G.k]) return;
      var rows = {o:[], i:[]};
      D.items.forEach(function(it){
        if (it.g !== G.k || !passes(it)) return;
        it.ends.forEach(function(e){ if (e.bone === st.b) rows[e.r === "o" ? "o" : "i"].push({it:it, e:e, ok:Object.keys(e.pts || {}).length > 0}); });
      });
      var n = rows.o.length + rows.i.length; if (!n) return; tot += n;
      h.push('<h4><i class="att-dot" style="background:' + esc(G.col) + '"></i>' + esc(G.he) + " (" + n + ")</h4>");
      ["o", "i"].forEach(function(ro){
        var L = rows[ro]; if (!L.length) return;
        L.sort(function(a, b){ return (b.ok ? 1 : 0) - (a.ok ? 1 : 0) || String(a.it.n).localeCompare(String(b.it.n)); });
        h.push('<div class="att-sub"><span class="att-k ' + ro + '" style="--c:' + esc(G.col) + '"></span>' + RO[ro] + " · " + ROE[ro] + '</div><ul class="att-list" data-att="bl-' + G.k + "-" + ro + '">' + L.map(function(x){
          return '<li><button type="button" data-pick="' + esc(x.it.k) + '" data-end="' + ro + '"' + (x.ok ? "" : ' class="att-grey" title="' + esc(x.e.why || "אין נקודה ממוקמת") + '"') + ">" + esc(x.it.n) +
                 ' <span class="att-sub">' + esc(x.e.lm || "") + (x.ok ? "" : " · ללא נקודה") + "</span></button></li>"; }).join("") + "</ul>");
      });
    });
    return '<div class="att-sub" data-att="list-n">' + tot + " קצוות על " + esc(pretty(st.b)) + "</div>" + (tot ? h.join("") : '<p class="att-sub">בקבוצות המוצגות אין מוצא או אחיזה על העצם הזו.</p>');
  }
  function render(){
    if (!panel || panel.hidden) return;
    syncCtl();
    ui.card.innerHTML = st.pk ? cardHtml() : bone ? boneHtml() : "";
    ui.card.hidden = !(st.pk || bone);
    ui.list.innerHTML = listHtml();
  }
  /* the page's selection drives the card: a structure with attachments -> its card; a bone -> what attaches there */
  function follow(){
    if (!on) return;
    var id = null; try { id = E.selectedId(); } catch (e){ id = null; }
    if (id === lastSel) return;
    lastSel = id;
    if (!id) return;
    var hit = IX.byMesh[id], r = IX.byId[id];
    if (hit){ if (!(st.pk && st.pk.k === hit.it.k && st.pk.s === hit.s)) pick(hit.it.k, hit.s, null); return; }
    if (r && r.cat === "bone"){
      var p = lastClick && lastClick.i === r.i && Date.now() - lastClick.t < 4000 ? lastClick.p : null;
      bone = {id:id, i:r.i, p:p}; if (st.pk){ st.pk = null; line = false; } render(); redraw(); if (inUse()) stayOpen(true);
    }
  }
  function front(){
    if (!panel || panel.hidden) return;
    var z = 60;
    Array.prototype.forEach.call(document.body.children, function(e){
      if (e === panel || e.hidden) return; var s = getComputedStyle(e), v = parseInt(s.zIndex, 10);
      if ((s.position === "fixed" || s.position === "absolute") && s.display !== "none" && v > z && v < 100000) z = v;
    });
    panel.style.zIndex = String(z + 1);
  }
  function open(){
    if (!started || !D) return false;
    build(); var fresh = panel.hidden; if (fresh) openF = filters(); panel.hidden = false; on = true; lastSel = undefined;
    try { if (api.categoryOn && !api.categoryOn("bone")){ api.setCategoryOn("bone", true); msg = "שכבת העצם הודלקה: הסימנים יושבים על העצמות."; } } catch (e){}
    if (!hooked && api.webgl && api.webgl.onAfterDraw){ api.webgl.onAfterDraw(function(g){ try { draw(g); } catch (err){ console.error("attachments markers:", err); } }); hooked = true; }
    if (!tick) tick = setInterval(follow, 250);
    render(); front(); redraw();
    if (st.pk){ highlight(IX.byKey[st.pk.k], st.pk.s); if (fresh) hold(); }
    try { if (window.NMSKLayout && NMSKLayout.guard) setTimeout(function(){ NMSKLayout.guard(); }, 30); } catch (e){}
    return true;
  }
  function close(){
    if (panel) panel.hidden = true;
    on = false; placeTags([]); if (tick){ clearInterval(tick); tick = 0; }
    var C = sel();   /* the marks this panel set are its own: the user's marks from before come back (Undo still has both) */
    try { if (C && ownMarks && C.snapshot && C.snapshot().marks.slice().sort().join(",") === ownMarks){ if (saved) C.restore(saved); else C.markIds([], true, true, true); } } catch (e){}
    saved = null; ownMarks = null; bone = null; pulse = null; line = false;
    redraw();
    try { if (window.NMSKLayout && NMSKLayout.guard) setTimeout(function(){ NMSKLayout.guard(); }, 30); } catch (e){}
    return true;
  }
  /* a click on the model: a marker under it (within HIT_PX) is this panel's; anything else goes on to the page (its point is kept for the bone list) */
  function consumeClick(ev){
    if (!on || !D) return false;
    tapSeen = {t:Date.now(), v:inSight()};
    var best = null, R = (E.isPhone && E.isPhone() ? 20 : HIT_PX);
    shown().forEach(function(m){
      var p = api.toScreen(posOf(m)); if (!p) return;
      var d = Math.hypot(p[0] - ev.clientX, p[1] - ev.clientY), mine = st.pk && st.pk.k === m.it.k && st.pk.s === m.s;
      if (d <= R && (!best || d - (mine ? 4 : 0) < best.d)) best = {m:m, d:d - (mine ? 4 : 0)};
    });
    if (best){ pick(best.m.it.k, best.m.s, best.m.role, false, best.m.n); lastSel = (function(){ try { return E.selectedId(); } catch (e){ return null; } })(); return true; }
    lastClick = null;
    try {
      var h = api.pick(ev), ry = api.ray(ev);
      if (h && ry && IX.bones.some(function(r){ return r.i === h.i; })){
        var G = geo(h.i), L = livePos(h.i), bt = null;
        for (var t = 0; t < G.idx.length; t += 3){
          var a = vtx(L, G.idx[t]), b = vtx(L, G.idx[t + 1]), c = vtx(L, G.idx[t + 2]), tt = rayTri(ry.o, ry.d, a, b, c);
          if (tt != null && (bt == null || tt < bt)) bt = tt;
        }
        if (bt != null) lastClick = {i:h.i, t:Date.now(), p:[ry.o[0] + ry.d[0] * bt, ry.o[1] + ry.d[1] * bt, ry.o[2] + ry.d[2] * bt]};
      }
    } catch (e){ lastClick = null; }
    return false;
  }
  function rayTri(o, d, a, b, c){   /* Moller-Trumbore */
    var e1 = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], e2 = [c[0] - a[0], c[1] - a[1], c[2] - a[2]];
    var p = [d[1] * e2[2] - d[2] * e2[1], d[2] * e2[0] - d[0] * e2[2], d[0] * e2[1] - d[1] * e2[0]], det = e1[0] * p[0] + e1[1] * p[1] + e1[2] * p[2];
    if (Math.abs(det) < 1e-9) return null;
    var inv = 1 / det, s = [o[0] - a[0], o[1] - a[1], o[2] - a[2]], u = (s[0] * p[0] + s[1] * p[1] + s[2] * p[2]) * inv; if (u < 0 || u > 1) return null;
    var q = [s[1] * e1[2] - s[2] * e1[1], s[2] * e1[0] - s[0] * e1[2], s[0] * e1[1] - s[1] * e1[0]], v = (d[0] * q[0] + d[1] * q[1] + d[2] * q[2]) * inv; if (v < 0 || u + v > 1) return null;
    var t = (e2[0] * q[0] + e2[1] * q[1] + e2[2] * q[2]) * inv; return t > 0 ? t : null;
  }

  /* ---------------- state: history provider, library provider, preferences ---------------- */
  function getState(){ return {g:["mus", "ten", "lig", "fas"].filter(function(k){ return st.g[k]; }).join(","), ro:st.ro, sc:st.sc, b:st.b, rg:st.rg, q:st.q, pk:st.pk ? st.pk.k + "|" + st.pk.s : ""}; }
  function setState(v){
    if (!v || typeof v !== "object") return;
    var gs = String(v.g == null ? "mus,ten,lig,fas" : v.g).split(",");
    ["mus", "ten", "lig", "fas"].forEach(function(k){ st.g[k] = gs.indexOf(k) >= 0; });
    st.ro = {both:1, o:1, i:1}[v.ro] ? v.ro : "both"; st.sc = v.sc === "sel" ? "sel" : "all";
    st.b = v.b || ""; st.rg = v.rg || ""; st.q = v.q || "";
    var pk = String(v.pk || "").split("|");
    if (pk[0] && IX && IX.byKey[pk[0]]){ if (!(st.pk && st.pk.k === pk[0] && st.pk.s === pk[1])) st.pk = {k:pk[0], s:pk[1] || "r", end:null}; }
    else { st.pk = null; line = false; }
    wr(); render(); redraw();
  }
  function summary(v){
    v = v || getState();
    var it = v.pk ? IX && IX.byKey[v.pk.split("|")[0]] : null, L = ["מוצא ואחיזה / Attachments: groups " + v.g + ", " + ({both:"origins + insertions", o:"origins only", i:"insertions only"}[v.ro] || v.ro) +
      (v.b ? ", bone " + v.b : "") + (v.rg ? ", region " + v.rg : "") + (v.q ? ", search \"" + v.q + "\"" : "")];
    if (it){
      var s = v.pk.split("|")[1], ab = ends({k:it.k, s:s});
      L.push("  picked: " + it.n + " (" + s + ")" + (ab.o && ab.i ? ", straight-line span between the two placed ends " + d3(posOf(ab.o), posOf(ab.i)).toFixed(1) + " mm (measured on the page)" : ""));
    }
    return L;
  }
  function infoSection(){
    var I = window.NMSKInfo; if (!I || !I.add || infoSection.done) return; infoSection.done = 1;
    I.add({key:"att451", title:"Origins & insertions: what is measured, what is our convention", order:72, build:function(){
      var c = D.coverage, rows = D.groups.map(function(G){ var x = c[G.k]; return "<tr><td>" + esc(G.en) + "</td><td>" + x.structures + "</td><td>" + x.o_placed + "</td><td>" + x.i_placed + "</td><td>" + x.both_placed + "</td><td>" + x.no_point + "</td></tr>"; }).join("");
      return "<p><b>Measured / from the data.</b> Every marker is an attachment point this page already carries (its parts data): the end of the structure's own mesh that touches the bone, " +
        "snapped to the nearest bone-surface point, with the error bound the data states (" + esc(D.rules.end_snap_bone) + "). The panel projects it onto the nearest bone triangle of this page " +
        "(the shift is on the card) so it follows the pose; the coloured patch is the bone surface within the error bound. The span is the straight line between the two placed ends, measured on the page in the current pose.</p>" +
        "<p><b>Our convention.</b> The four groups come from the data's structure class (retinacula counted with the fasciae); colours are ours. A tendon's bony end is its parent muscle's own placed point on the bone its record names " +
        "(the page does not separate tendon from muscle). For ligaments and fasciae \"origin\" and \"insertion\" are the data's own wording <i>by convention</i>. A point without an error figure is drawn at " + CONV_MM + " mm. " +
        "Joints listed for a muscle are those its cited actions move in the pose rig.</p>" +
        "<p><b>Not shown.</b> Ends without a placed point are listed greyed with the data's reason; nothing is drawn for them.</p>" +
        "<table class=\"att-cov\"><tr><th>group</th><th>structures</th><th>origin placed</th><th>insertion placed</th><th>both</th><th>no point</th></tr>" + rows + "</table>";
    }});
  }
  function entries(){
    var G = window.NMSKGroups;
    if (G && G.addTo && !entries.g){ entries.g = G.addTo("systems", {label:"מוצא ואחיזה על השלד", title:"Attachments: origins and insertions of muscles, tendons, ligaments and fascia on the bones", run:function(){ if (G.close) G.close(); open(); }}); }
    var sp = document.getElementById("q382-panel");
    if (sp && !document.getElementById("att-set")){
      var row = el("div", {class:"att-setrow", id:"att-set", dir:"rtl"}, "<span>מוצא ואחיזה של שרירים, גידים, רצועות ופאסיות על השלד</span>");
      var b = el("button", {type:"button", id:"att-set-open"}, "פתח"); b.addEventListener("click", function(){ if (window.NMSKLayout && NMSKLayout.close) NMSKLayout.close(); open(); });
      row.appendChild(b); sp.appendChild(row);
    }
    infoSection();
  }
  var api0 = {
    start:function(e){
      if (started || !e || !e.api || !window.fetch) return api0;
      E = e; api = e.api; started = true;
      var r = rd(); if (r) setState0(r);
      fetch(URL).then(function(x){ if (!x.ok) throw new Error("no " + URL); return x.json(); }).then(function(j){
        if (!j || j.schema !== "nmsk.attachments.v1") return;
        D = j; index();
        if (window.NMSKHistory && NMSKHistory.register) NMSKHistory.register("att451", {get:getState, set:setState, reset:function(){ setState({}); }});
        var lib = {get:getState, set:setState, summary:summary, order:60};
        if (window.NMSKLibrary && NMSKLibrary.register) NMSKLibrary.register("att451", lib); else (window.NMSKLibraryQ = window.NMSKLibraryQ || []).push(["att451", lib]);
        entries(); setInterval(entries, 1000);
      }).catch(function(){});
      return api0;
    },
    open:open, close:close, openBones:openBones, stepBone:function(d){ return on ? stepBone(d) : null; }, bones:function(){ return IX ? IX.bnames.slice() : []; }, pick:function(k, s, end){ return on ? pick(k, s, end) : false; }, unpick:unpick, otherEnd:otherEnd, consumeClick:consumeClick,
    data:function(){ return D; },
    markers:function(){
      if (!on) return [];
      return shown().map(function(m){ var x = posOf(m), p = api.toScreen(x); return {n:m.n, k:m.it.k, name:m.it.n, g:m.g, role:m.role, s:m.s, xyz:x, rest:m.rest, shift:m.shift, R:m.R, bi:m.bi, bone:m.end.bone, screen:p,
                                         num:m.end.n || null, of:m.end.of || null, lab:m.end.lab || null, tk:m.end.tk || null, tm:m.tm, st:m.end.st || null}; });
    },
    state:function(){
      return {loaded:!!D, started:started, open:on, st:getState(), pick:st.pk ? {k:st.pk.k, s:st.pk.s, end:st.pk.end, ix:st.pk.ix || null} : null, bone:bone ? {id:bone.id, p:bone.p} : null, drawn:drawn, line:line,
              pulse:!!pulse, fly:fly ? {to:fly.to, done:!!fly.done, n:flyN} : null, msg:msg, coverage:D ? D.coverage : null,
              colours:D ? D.groups.map(function(G){ return G.col; }) : null, tags:tags.filter(function(t){ return !t.hidden; }).map(function(t){ return t.textContent; }),
              bone_now:st.b ? {b:st.b, k:IX.bnames.indexOf(st.b), of:IX.bnames.length, counts:boneCounts(st.b, false)} : null};
    }
  };
  function setState0(v){ /* preferences before the data: no pick, no history */ var gs = v.g; if (gs && typeof gs === "object") ["mus", "ten", "lig", "fas"].forEach(function(k){ if (typeof gs[k] === "boolean") st.g[k] = gs[k]; });
    if ({both:1, o:1, i:1}[v.ro]) st.ro = v.ro; if (v.sc === "sel" || v.sc === "all") st.sc = v.sc; if (typeof v.b === "string") st.b = v.b; if (typeof v.rg === "string") st.rg = v.rg; }
  return api0;
})();
window.NMSKAttach = NMSKAttach;
window.__att451State = function(){ return NMSKAttach.state(); };
