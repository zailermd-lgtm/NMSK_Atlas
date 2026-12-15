/* Q432: the MEMORY LIBRARY -- save what is on the screen (the set-up, the plans and their numbers) as a library item, and keep it.
   Owner (2026-12-08, translated): "It should be possible to save a model of calculations and plans and the like into a memory
   library. An image file / 3-D file + text file."
   An item is four things, made when it is saved, all on this page (no server; the page is one static file):
     state.json  the full state: ONE history snapshot (NMSKHistory.snapshot() -- every registered provider's get(), the same object
                 the Favorites, the model reset and Undo use, so a module that joins the page later is carried for free) plus what
                 the history leaves out on purpose and the library needs: the providers registered HERE (the camera; the optional
                 add-ons register their own plans / settings through NMSKLibrary.register -- this public file never names them).
     image.png   the 3-D view as drawn (captured inside the engine's own draw, so it is exact under software rendering too), with the
                 image panes an add-on hands over (images()) beside it, and a caption strip.
     model.glb   glTF 2.0 binary of the structures that are chosen (marked / the open card / what the plans name) or, when nothing is
                 chosen, the visible ones nearest the view centre up to a vertex budget -- the page's own meshes, in their CURRENT pose
                 (window.__poseLive), each a named node in its colour as shown; an add-on's plan geometry (geometry()) as plain tubes and
                 points, named "PLAN ..." and tagged as planning geometry, not anatomy. Units: the nodes are in the atlas millimetres,
                 the root node scales them to metres (glTF's unit), said in the file's extras.
     notes.txt   a Hebrew + English summary: what was chosen, the numbers of the calculations as the add-ons report them (summary()),
                 the page's own convention text for an imaging style in use. Nothing is computed here that the page did not compute.
   Storage: IndexedDB in this browser (every call guarded: a private window or blocked site data gives a session-only list, said on
   the screen, and export still works). A quota error or an item over the size cap is said, with export offered instead. Export: one
   ZIP (stored, no compression, built here: no library) with the four files; Export all: one ZIP with a folder per item and an index.
   Import reads either back (and a bare state.json); opening an item restores it.
     NMSKLibrary.register(name, {get, set, summary, images, geometry, focus, order})   a provider (an add-on may queue it in
                                                                                       window.NMSKLibraryQ before this file starts)
     NMSKLibrary.start(E)   E: {api, key, label, sex, capture(cb), focus(), colorOf(i), engine:{...}}  (the engine's glue)
     .open() .close() .save(meta) .items() .get(id) .openItem(id) .update(id, meta) .remove(id) .exportBlob(id) .exportAllBlob()
     .importBlob(blob) .snapshot() .restore(state) .build() .zip(files) .unzip(buf) .storage() .state() */
var NMSKLibrary = (function(){
  "use strict";
  var P = [], E = null, on = false, mem = [], db = null, mode = "none", why = "", panel = null, listEl = null, msgEl = null, stEl = null;
  var DBN = "nmsk-library-q432", ST = "items", ITEM_CAP = 40 * 1024 * 1024, VBUDGET = 450000, THUMB = 168, last = null, saves = 0, seq = 0;
  var SCHEMA = "nmsk.library.v1";
  function $(s, r){ try { return (r || document).querySelector(s); } catch (e){ return null; } }
  function el(tag, attrs, kids){
    var e = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function(k){
      var v = attrs[k]; if (v == null) return;
      if (k === "text") e.textContent = v; else if (k === "cls") e.className = v;
      else if (k.slice(0, 2) === "on" && typeof v === "function") e.addEventListener(k.slice(2), v);
      else e.setAttribute(k, v);
    });
    (kids || []).forEach(function(c){ if (c) e.appendChild(typeof c === "string" ? document.createTextNode(c) : c); });
    return e;
  }
  function canon(v){
    if (Array.isArray(v)) return "[" + v.map(canon).join(",") + "]";
    if (v && typeof v === "object") return "{" + Object.keys(v).sort().map(function(k){ return JSON.stringify(k) + ":" + canon(v[k]); }).join(",") + "}";
    return JSON.stringify(v === undefined ? null : v);
  }
  function say(m, bad){ last = m; if (msgEl){ msgEl.textContent = m || ""; msgEl.hidden = !m; msgEl.classList.toggle("lib-bad", !!bad); } }
  function fmtDate(t){ try { return new Date(t).toLocaleString("he-IL", {day:"numeric", month:"short", year:"numeric", hour:"2-digit", minute:"2-digit"}); } catch (e){ return String(t); } }
  function r3(x){ return Math.round(x * 1000) / 1000; }

  /* ---------------- providers ---------------- */
  function register(name, p){
    if (!name || !p || typeof p.get !== "function") return false;
    p.name = name; P = P.filter(function(q){ return q.name !== name; }); P.push(p);
    P.sort(function(a, b){ return (a.order || 50) - (b.order || 50); });
    return true;
  }
  function drain(){
    var Q = window.NMSKLibraryQ; if (!Q || !Q.length) return;
    while (Q.length){ var x = Q.shift(); try { register(x[0], x[1]); } catch (e){} }
  }
  function each(fn){ P.forEach(function(p){ try { fn(p); } catch (err){ if (window.console) console.error("library: " + p.name, err); } }); }

  /* ---------------- state ---------------- */
  function snapshot(){
    drain();
    var H = window.NMSKHistory, M = window.NMSKModes;
    try { if (H && H.commit) H.commit(); } catch (e){}
    var s = {schema:SCHEMA, model:E ? E.key : null, modelLabel:E ? E.label : null, page:document.title, at:new Date().toISOString(),
             mode:M && M.current ? (M.current() || null) : null, history:H && H.snapshot ? H.snapshot() : null, lib:{}};
    each(function(p){ s.lib[p.name] = p.get(); });
    return JSON.parse(JSON.stringify(s));
  }
  /* compare two states the way the library restores them (the history part and the library part; time and labels excluded) */
  function same(a, b){ return canon({h:a.history, l:a.lib, m:a.mode || null}) === canon({h:b.history, l:b.lib, m:b.mode || null}); }
  function later(ms){ return new Promise(function(r){ setTimeout(r, ms || 0); }); }
  function restore(s){
    drain();
    if (!s || s.schema !== SCHEMA) return Promise.reject(new Error("not a library state"));
    if (E && s.model && s.model !== E.key) return Promise.reject(new Error("model"));
    var H = window.NMSKHistory, M = window.NMSKModes, cur = M && M.current ? M.current() || null : null;
    var p0 = Promise.resolve();
    if (M && (s.mode || null) !== cur){
      p0 = p0.then(function(){ try { if (s.mode) M.enter(s.mode); else if (M.exit) M.exit(); } catch (e){} return later(400); });
    }
    return p0.then(function(){
      /* 1. the history part (the pose with it: the add-ons' points below are then placed on the posed body) */
      if (H && H.restore && s.history) H.restore(s.history);
      /* 2. the library providers in their order (the camera last); a provider whose tool has to load first returns a promise */
      var waits = [];
      each(function(p){ if (p.set && p.name in s.lib && (p.order || 50) < 100){ var r = p.set(s.lib[p.name]); if (r && typeof r.then === "function") waits.push(r.catch(function(){})); } });
      return Promise.all(waits);
    }).then(function(){
      /* 3. the history part again: a provider above may have moved a part of it (a plan marks and fades); applyObj touches only what differs */
      if (H && H.restore && s.history) H.restore(s.history);
      each(function(p){ if (p.set && p.name in s.lib && (p.order || 50) >= 100) p.set(s.lib[p.name]); });
      return later(60);
    }).then(function(){
      each(function(p){ if (p.set && p.after && p.name in s.lib) p.after(s.lib[p.name]); });
      try { if (H && H.commit) H.commit(); } catch (e){}      /* ONE Undo step takes the whole restore back */
      return true;
    });
  }

  /* ---------------- image ---------------- */
  function capture3d(){
    return new Promise(function(res){
      var done = false, t = setTimeout(function(){ if (!done){ done = true; res(null); } }, 4000);
      try { E.capture(function(c){ if (done) return; done = true; clearTimeout(t); res(c); }); } catch (e){ done = true; clearTimeout(t); res(null); }
    });
  }
  function toBlob(c, type, q){
    return new Promise(function(res){
      try { c.toBlob(function(b){ res(b); }, type || "image/png", q); } catch (e){ res(null); }
    });
  }
  function compose(main, extra, caption){
    var parts = [main].concat(extra.map(function(x){ return x.canvas; })).filter(function(c){ return c && c.width > 0 && c.height > 0; });
    if (!parts.length){ var b = document.createElement("canvas"); b.width = 640; b.height = 360; parts = [b]; }
    var H0 = Math.min(1400, Math.max.apply(null, parts.map(function(c){ return c.height; }))), x = 0;
    var sc = parts.map(function(c){ return H0 / c.height; }), W = 0;
    parts.forEach(function(c, k){ W += Math.round(c.width * sc[k]); });
    W = Math.min(4096, W);
    var cap = 44, out = document.createElement("canvas"); out.width = W; out.height = H0 + cap;
    var g = out.getContext("2d"); g.fillStyle = "#101418"; g.fillRect(0, 0, out.width, out.height);
    parts.forEach(function(c, k){ var w = Math.round(c.width * sc[k]); g.drawImage(c, x, 0, w, H0); x += w; });
    g.fillStyle = "#F2F4F7"; g.font = "600 18px system-ui, -apple-system, 'Segoe UI', sans-serif"; g.textBaseline = "middle";
    g.direction = "rtl"; g.textAlign = "right"; g.fillText(caption, W - 12, H0 + cap / 2);
    return out;
  }
  function thumb(c){
    try {
      var k = THUMB / Math.max(1, c.width), t = document.createElement("canvas");
      t.width = THUMB; t.height = Math.max(1, Math.round(c.height * k));
      t.getContext("2d").drawImage(c, 0, 0, t.width, t.height);
      return t.toDataURL("image/jpeg", 0.72);
    } catch (e){ return ""; }
  }

  /* ---------------- 3-D (glTF 2.0 binary) ---------------- */
  function rgbOf(c){
    if (Array.isArray(c)) return c.slice(0, 3).map(function(v){ return Math.max(0, Math.min(1, +v || 0)); });
    var m = /^#?([0-9a-f]{6})$/i.exec(String(c || ""));
    if (m){ var n = parseInt(m[1], 16); return [(n >> 16 & 255) / 255, (n >> 8 & 255) / 255, (n & 255) / 255]; }
    m = /rgb\((\d+),\s*(\d+),\s*(\d+)/.exec(String(c || ""));
    return m ? [+m[1] / 255, +m[2] / 255, +m[3] / 255] : [0.6, 0.6, 0.6];
  }
  function lin(c){ return c.map(function(v){ return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }); }   /* glTF baseColorFactor is linear */
  function normals(pos, idx){
    var n = new Float32Array(pos.length), k;
    for (k = 0; k < idx.length; k += 3){
      var a = idx[k] * 3, b = idx[k + 1] * 3, c = idx[k + 2] * 3;
      var ux = pos[b] - pos[a], uy = pos[b + 1] - pos[a + 1], uz = pos[b + 2] - pos[a + 2], vx = pos[c] - pos[a], vy = pos[c + 1] - pos[a + 1], vz = pos[c + 2] - pos[a + 2];
      var x = uy * vz - uz * vy, y = uz * vx - ux * vz, z = ux * vy - uy * vx;
      n[a] += x; n[a + 1] += y; n[a + 2] += z; n[b] += x; n[b + 1] += y; n[b + 2] += z; n[c] += x; n[c + 1] += y; n[c + 2] += z;
    }
    for (k = 0; k < n.length; k += 3){ var l = Math.hypot(n[k], n[k + 1], n[k + 2]) || 1; n[k] /= l; n[k + 1] /= l; n[k + 2] /= l; }
    return n;
  }
  function tube(A, B, r, seg){                          /* a plain open cylinder A-B, `seg` sides, two end fans */
    var d = [B[0] - A[0], B[1] - A[1], B[2] - A[2]], L = Math.hypot(d[0], d[1], d[2]) || 1; d = d.map(function(v){ return v / L; });
    var t = Math.abs(d[1]) < 0.9 ? [0, 1, 0] : [1, 0, 0], u = [d[1] * t[2] - d[2] * t[1], d[2] * t[0] - d[0] * t[2], d[0] * t[1] - d[1] * t[0]];
    var ul = Math.hypot(u[0], u[1], u[2]); u = u.map(function(v){ return v / ul; });
    var w = [d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0]], pos = [], idx = [], k;
    for (k = 0; k < seg; k++){
      var a = 2 * Math.PI * k / seg, cx = Math.cos(a) * r, cy = Math.sin(a) * r;
      [A, B].forEach(function(P0){ pos.push(P0[0] + u[0] * cx + w[0] * cy, P0[1] + u[1] * cx + w[1] * cy, P0[2] + u[2] * cx + w[2] * cy); });
    }
    pos.push(A[0], A[1], A[2], B[0], B[1], B[2]);
    var cA = 2 * seg, cB = 2 * seg + 1;
    for (k = 0; k < seg; k++){
      var i0 = 2 * k, i1 = 2 * ((k + 1) % seg);
      idx.push(i0, i1, i0 + 1, i1, i1 + 1, i0 + 1, cA, i1, i0, cB, i0 + 1, i1 + 1);
    }
    return {pos:new Float32Array(pos), idx:new Uint16Array(idx)};
  }
  function octa(C, r){
    var v = [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], pos = [];
    v.forEach(function(q){ pos.push(C[0] + q[0] * r, C[1] + q[1] * r, C[2] + q[2] * r); });
    return {pos:new Float32Array(pos), idx:new Uint16Array([0, 2, 4, 2, 1, 4, 1, 3, 4, 3, 0, 4, 2, 0, 5, 1, 2, 5, 3, 1, 5, 0, 3, 5])};
  }
  function chosen(){
    var api = E.api, set = {}, out = [];
    function add(i){ if (i != null && i >= 0 && !set[i]){ set[i] = 1; out.push(i); } }
    try { (E.focus ? E.focus() : []).forEach(add); } catch (e){}
    each(function(p){ if (p.focus) (p.focus() || []).forEach(add); });
    return out.filter(function(i){ return !!api.list()[i]; });
  }
  function glb(){
    var api = E.api, recs = api.list(), pick = chosen(), why3 = "", omitted = 0, vis = 0;
    var cand = pick.length ? pick : recs.filter(function(r){ return api.visible(r.i); }).map(function(r){ return r.i; });
    if (!pick.length){
      vis = cand.length;
      var c = E.target ? E.target() : [0, 0, 0];
      cand.sort(function(a, b){
        function d(i){ var r = recs[i]; return Math.hypot((r.bmin[0] + r.bmax[0]) / 2 - c[0], (r.bmin[1] + r.bmax[1]) / 2 - c[1], (r.bmin[2] + r.bmax[2]) / 2 - c[2]); }
        return d(a) - d(b);
      });
      why3 = "nothing chosen: the visible structures nearest the view centre";
    } else why3 = "the chosen structures (selected, the open card, what the plans name)";
    var meshes = [], verts = 0, live = typeof window.__poseLive === "function" ? window.__poseLive : null, posed = 0;
    cand.forEach(function(i){
      var g = api.geometry(i); if (!g || !g.pos || !g.idx || !g.idx.length) return;
      if (verts + g.pos.length / 3 > VBUDGET && meshes.length){ omitted++; return; }
      var L = live ? live(i) : null, pos = g.pos;
      if (L && L.length === g.pos.length){ pos = L; posed++; }
      verts += pos.length / 3;
      meshes.push({name:recs[i].name + " [" + recs[i].id + "]", id:recs[i].id, pos:new Float32Array(pos), idx:g.idx, col:rgbOf(E.colorOf ? E.colorOf(i) : null), kind:"anatomy", layer:recs[i].cat});
    });
    var plan = [];
    each(function(p){
      if (!p.geometry) return;
      (p.geometry() || []).forEach(function(gq){
        var parts = [];
        (gq.segs || []).forEach(function(s){ parts.push(tube(s[0], s[1], gq.r || 0.6, 10)); });
        (gq.points || []).forEach(function(q){ parts.push(octa(q, gq.pr || 2)); });
        if (!parts.length) return;
        var n = parts.reduce(function(a, q){ return a + q.pos.length; }, 0), pos = new Float32Array(n), idx = [], o = 0;
        parts.forEach(function(q){ pos.set(q.pos, o); var base = o / 3; for (var k = 0; k < q.idx.length; k++) idx.push(q.idx[k] + base); o += q.pos.length; });
        plan.push({name:"PLAN " + gq.name, id:gq.name, pos:pos, idx:new Uint16Array(idx), col:rgbOf(gq.color), kind:"planning geometry, not anatomy", note:gq.note || ""});
      });
    });
    var all = meshes.concat(plan);
    if (!all.length) return null;
    /* buffers */
    var chunks = [], off = 0, views = [], acc = [], mats = [], matKey = {}, gm = [], nodes = [];
    function push(arr, target){
      var b = new Uint8Array(arr.buffer, arr.byteOffset, arr.byteLength), pad = (4 - (b.byteLength % 4)) % 4;
      chunks.push(b); if (pad) chunks.push(new Uint8Array(pad));
      views.push({buffer:0, byteOffset:off, byteLength:b.byteLength, target:target}); off += b.byteLength + pad; return views.length - 1;
    }
    all.forEach(function(m){
      var n = normals(m.pos, m.idx), lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity], k;
      for (k = 0; k < m.pos.length; k += 3) for (var c = 0; c < 3; c++){ var v = m.pos[k + c]; if (v < lo[c]) lo[c] = v; if (v > hi[c]) hi[c] = v; }
      var vp = push(m.pos, 34962), vn = push(n, 34962), vi = push(m.idx, 34963);
      acc.push({bufferView:vp, componentType:5126, count:m.pos.length / 3, type:"VEC3", min:lo, max:hi});
      acc.push({bufferView:vn, componentType:5126, count:n.length / 3, type:"VEC3"});
      acc.push({bufferView:vi, componentType:5123, count:m.idx.length, type:"SCALAR"});
      var key = m.col.map(function(v){ return Math.round(v * 255); }).join(",") + (m.kind === "anatomy" ? "" : "p"), mi = matKey[key];
      if (mi == null){ mi = matKey[key] = mats.length; mats.push({name:(m.kind === "anatomy" ? "rgb(" : "plan rgb(") + key.replace("p", "") + ")", pbrMetallicRoughness:{baseColorFactor:lin(m.col).concat([1]), metallicFactor:0, roughnessFactor:0.7}, doubleSided:true}); }
      gm.push({name:m.name, primitives:[{attributes:{POSITION:acc.length - 3, NORMAL:acc.length - 2}, indices:acc.length - 1, material:mi, mode:4}]});
      nodes.push({name:m.name, mesh:gm.length - 1, extras:{id:m.id, kind:m.kind, layer:m.layer || null, note:m.note || undefined}});
    });
    var info = {meshes:meshes.length, plan:plan.length, verts:verts, omitted:omitted, posed:posed, rule:why3, visible:vis};
    nodes.push({name:"NMSK atlas (mm -> m)", scale:[0.001, 0.001, 0.001], children:all.map(function(m, k){ return k; }),
                extras:{units:"child nodes are in the atlas millimetres; this root scales them to metres (glTF unit)", frame:api.frame || "", page:document.title,
                        source:"the page's own meshes in their current pose; colours as shown on the page", plan:"nodes named PLAN are planning geometry drawn by the page, not anatomy"}});
    var J = {asset:{version:"2.0", generator:"NMSK Atlas memory library (Q432)"}, scene:0, scenes:[{name:document.title, nodes:[nodes.length - 1]}],
             nodes:nodes, meshes:gm, materials:mats, accessors:acc, bufferViews:views, buffers:[{byteLength:off}], extras:info};
    var js = new TextEncoder().encode(JSON.stringify(J)), jp = (4 - js.byteLength % 4) % 4, total = 12 + 8 + js.byteLength + jp + 8 + off;
    var out = new Uint8Array(total), dv = new DataView(out.buffer), o2 = 0;
    dv.setUint32(0, 0x46546C67, true); dv.setUint32(4, 2, true); dv.setUint32(8, total, true);
    dv.setUint32(12, js.byteLength + jp, true); dv.setUint32(16, 0x4E4F534A, true); out.set(js, 20); for (var p2 = 0; p2 < jp; p2++) out[20 + js.byteLength + p2] = 0x20;
    o2 = 20 + js.byteLength + jp; dv.setUint32(o2, off, true); dv.setUint32(o2 + 4, 0x004E4942, true); o2 += 8;
    chunks.forEach(function(b){ out.set(b, o2); o2 += b.byteLength; });
    return {blob:new Blob([out], {type:"model/gltf-binary"}), info:info};
  }

  /* ---------------- text ---------------- */
  function nameOf(id){
    var r = E.api.list(), k;
    if (typeof id === "number") return r[id] ? r[id].name : String(id);
    for (k = 0; k < r.length; k++) if (r[k].id === id) return r[k].name;
    return String(id);
  }
  var BODY = "\n== מה נבחר / What was chosen ==\n";
  function head(meta, st){                               /* the part an edit of the title / note / tags rewrites */
    var L = [];
    L.push("NMSK Atlas — ספריית זיכרון / memory library");
    L.push("כותרת / Title: " + (meta.title || ""));
    L.push("מודל / Model: " + (st.modelLabel || "") + "   (" + st.page + ")");
    L.push("נשמר / Saved: " + st.at);
    if (meta.tags && meta.tags.length) L.push("תגיות / Tags: " + meta.tags.join(", "));
    if (meta.note) { L.push(""); L.push("הערה / Note:"); L.push(meta.note); }
    return L.join("\n") + "\n";
  }
  function text(meta, st, g3){                           /* the body is measured once, when the item is saved (the providers read the page as it is) */
    var L = [], H = st.history || {}, l = st.lib || {};
    L.push(head(meta, st) + BODY.replace(/\n$/, "").replace(/^\n/, ""));
    var eng = H.engine || {}, sel = H.selection || {};
    L.push("כרטיס פתוח / Open card: " + (eng.sel != null ? nameOf(eng.sel) : "—"));
    var mk = (sel.marks || []).map(nameOf);
    L.push("מבנים נבחרים / Selected structures (" + mk.length + "): " + (mk.length ? mk.slice(0, 60).join("; ") + (mk.length > 60 ? " …" : "") : "—"));
    if (eng.on) L.push("שכבות מוצגות / Layers shown: " + eng.on.join(", ") + (eng.solo ? "  (solo: " + eng.solo + ")" : "") + (eng.side && eng.side !== "both" ? "  (side: " + eng.side + ")" : ""));
    if ((eng.hid || []).length) L.push("מוסתרים / Hidden structures: " + eng.hid.length);
    if (H.pose) L.push("תנוחה / Pose: " + (H.pose.j ? Object.keys(H.pose.j).length + " joint values set (the pose provider's own record)" : "rest"));
    else L.push("תנוחה / Pose: rest (or no pose rig on this page)");
    if (H.cut && H.cut.on) L.push("חיתוך / Cut: on");
    if (H.slices && H.slices.on) L.push("פרוסות / Cross-sections: on");
    var ms = window.measureCtl && measureCtl.state ? measureCtl.state().list : [];
    if (ms && ms.length){
      L.push(""); L.push("== מדידות / Measurements (the page's measure tool) ==");
      ms.forEach(function(m, k){ L.push((k + 1) + ". " + (m.label || m.kind) + ": " + (m.value == null ? "—" : r3(m.value) + " " + (m.unit || "")) + (m.note ? "  (" + m.note + ")" : "")); });
    }
    each(function(p){
      if (!p.summary) return;
      var s = p.summary(l[p.name]);
      if (s && s.length){ L.push(""); s.forEach(function(x){ L.push(x); }); }
    });
    var rs = H.renderstyle;
    if (rs && rs.m && rs.m !== "colour"){
      L.push(""); L.push("== סגנון הדמיה ומוסכמות / Imaging style and conventions (as the page states them) ==");
      L.push("Style: " + rs.m);
      var t = window.NMSKInfo && NMSKInfo.text ? NMSKInfo.text("styles") : "";
      if (t) L.push(t);
    }
    L.push(""); L.push("== קבצים / Files ==");
    L.push("state.json — the full state (opens this item again); image.png — the 3-D view" + (g3 && g3.images ? " + " + g3.images + " image pane(s)" : "") + ";");
    if (g3 && g3.info){
      var I = g3.info;
      L.push("model.glb — glTF 2.0: " + I.meshes + " atlas mesh(es) (" + I.posed + " in the current pose), " + I.plan + " plan object(s), " + I.verts + " vertices. Rule: " + I.rule +
             (I.omitted ? "; " + I.omitted + " more left out (vertex budget " + VBUDGET + ")" : "") + ". Units mm under a root node scaled to metres. Colours as shown on the page.");
    } else L.push("model.glb — not made (no geometry on this page)");
    L.push("");
    L.push("Planning / education aid only: not clinical guidance. Numbers are the page's own measurements on its atlas meshes; anything the page calls a convention stays a convention.");
    return L.join("\n");
  }

  /* ---------------- ZIP (stored) ---------------- */
  var CRC = null;
  function crc32(u){
    if (!CRC){ CRC = new Uint32Array(256); for (var n = 0; n < 256; n++){ var c = n; for (var k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; CRC[n] = c >>> 0; } }
    var x = 0xFFFFFFFF; for (var i = 0; i < u.length; i++) x = CRC[(x ^ u[i]) & 255] ^ (x >>> 8);
    return (x ^ 0xFFFFFFFF) >>> 0;
  }
  function u8(x){
    if (x instanceof Uint8Array) return Promise.resolve(x);
    if (typeof x === "string") return Promise.resolve(new TextEncoder().encode(x));
    if (x && x.arrayBuffer) return x.arrayBuffer().then(function(b){ return new Uint8Array(b); });
    if (x instanceof ArrayBuffer) return Promise.resolve(new Uint8Array(x));
    return Promise.resolve(new Uint8Array(0));
  }
  function zip(files){                                   /* files: [{name, data}] -> Promise(Blob) */
    return Promise.all(files.map(function(f){ return u8(f.data); })).then(function(D){
      var d = new Date(), dt = ((d.getHours() << 11) | (d.getMinutes() << 5) | (d.getSeconds() >> 1)) & 0xFFFF, dd = (((d.getFullYear() - 1980) << 9) | ((d.getMonth() + 1) << 5) | d.getDate()) & 0xFFFF;
      var parts = [], cd = [], off = 0;
      files.forEach(function(f, k){
        var nm = new TextEncoder().encode(f.name), data = D[k], crc = crc32(data), h = new Uint8Array(30 + nm.length), v = new DataView(h.buffer);
        v.setUint32(0, 0x04034b50, true); v.setUint16(4, 20, true); v.setUint16(6, 0x0800, true); v.setUint16(8, 0, true); v.setUint16(10, dt, true); v.setUint16(12, dd, true);
        v.setUint32(14, crc, true); v.setUint32(18, data.length, true); v.setUint32(22, data.length, true); v.setUint16(26, nm.length, true); v.setUint16(28, 0, true); h.set(nm, 30);
        var c = new Uint8Array(46 + nm.length), w = new DataView(c.buffer);
        w.setUint32(0, 0x02014b50, true); w.setUint16(4, 20, true); w.setUint16(6, 20, true); w.setUint16(8, 0x0800, true); w.setUint16(10, 0, true); w.setUint16(12, dt, true); w.setUint16(14, dd, true);
        w.setUint32(16, crc, true); w.setUint32(20, data.length, true); w.setUint32(24, data.length, true); w.setUint16(28, nm.length, true); w.setUint32(42, off, true); c.set(nm, 46);
        parts.push(h, data); cd.push(c); off += h.length + data.length;
      });
      var cdl = cd.reduce(function(a, c){ return a + c.length; }, 0), e = new Uint8Array(22), ev = new DataView(e.buffer);
      ev.setUint32(0, 0x06054b50, true); ev.setUint16(8, files.length, true); ev.setUint16(10, files.length, true); ev.setUint32(12, cdl, true); ev.setUint32(16, off, true);
      return new Blob(parts.concat(cd, [e]), {type:"application/zip"});
    });
  }
  function inflate(data){
    if (typeof DecompressionStream !== "function") return Promise.reject(new Error("compressed ZIP entries need a newer browser"));
    var s = new Blob([data]).stream().pipeThrough(new DecompressionStream("deflate-raw"));
    return new Response(s).arrayBuffer().then(function(b){ return new Uint8Array(b); });
  }
  function unzip(buf){                                   /* -> Promise({name: Uint8Array}) */
    var u = buf instanceof Uint8Array ? buf : new Uint8Array(buf), v = new DataView(u.buffer, u.byteOffset, u.byteLength), e = -1, k;
    for (k = u.length - 22; k >= Math.max(0, u.length - 66000); k--) if (v.getUint32(k, true) === 0x06054b50){ e = k; break; }
    if (e < 0) return Promise.reject(new Error("not a ZIP file"));
    var n = v.getUint16(e + 10, true), p = v.getUint32(e + 16, true), out = {}, jobs = [];
    for (k = 0; k < n; k++){
      if (v.getUint32(p, true) !== 0x02014b50) return Promise.reject(new Error("damaged ZIP directory"));
      var meth = v.getUint16(p + 10, true), cs = v.getUint32(p + 20, true), nl = v.getUint16(p + 28, true), xl = v.getUint16(p + 30, true), cl = v.getUint16(p + 32, true), lo = v.getUint32(p + 42, true);
      var name = new TextDecoder().decode(u.subarray(p + 46, p + 46 + nl)), ds = lo + 30 + v.getUint16(lo + 26, true) + v.getUint16(lo + 28, true), data = u.subarray(ds, ds + cs);
      if (meth === 0) out[name] = data;
      else if (meth === 8) (function(nm, d){ jobs.push(inflate(d).then(function(r){ out[nm] = r; })); })(name, data);
      p += 46 + nl + xl + cl;
    }
    return Promise.all(jobs).then(function(){ return out; });
  }

  /* ---------------- storage ---------------- */
  function openDb(){
    /* the storage answers asynchronously; on a busy page (the geometry still decoding) that can take seconds. Until it answers the list is
       kept in memory; when it answers late, what was saved meanwhile is moved into it. A refusal or an error is final for this visit. */
    return new Promise(function(res){
      var idb = null; try { idb = window.indexedDB; } catch (e){ idb = null; }
      if (!idb){ mode = "memory"; why = "IndexedDB is not available here"; res(null); return; }
      var done = false, t = setTimeout(function(){ if (!done){ done = true; mode = "memory"; why = "the browser has not opened its storage yet"; res(null); } }, 8000);
      try {
        var rq = idb.open(DBN, 1);
        rq.onupgradeneeded = function(){ try { rq.result.createObjectStore(ST, {keyPath:"id"}); } catch (e){} };
        rq.onsuccess = function(){
          db = rq.result; mode = "idb"; why = "";
          var late = mem.slice(); mem = [];
          late.reduce(function(p, it){ return p.then(function(){ return dbPut(it).catch(function(){ mem.push(it); }); }); }, Promise.resolve()).then(function(){ if (panel && !panel.hidden) paint(); });
          if (!done){ done = true; clearTimeout(t); res(db); }
        };
        rq.onerror = function(){ if (done) return; done = true; clearTimeout(t); mode = "memory"; why = "the browser refused its storage (private window or blocked site data)"; res(null); };
      } catch (e){ done = true; clearTimeout(t); mode = "memory"; why = "the browser refused its storage (" + (e && e.name || "error") + ")"; res(null); }
    });
  }
  function tx(kind, fn){
    return new Promise(function(res, rej){
      try {
        var t = db.transaction(ST, kind), s = t.objectStore(ST), r = fn(s);
        t.oncomplete = function(){ res(r && "result" in r ? r.result : true); };
        t.onerror = function(){ rej(t.error || (r && r.error) || new Error("storage error")); };
        t.onabort = function(){ rej(t.error || new Error("storage aborted")); };
      } catch (e){ rej(e); }
    });
  }
  function dbAll(){ return db ? tx("readonly", function(s){ return s.getAll(); }).catch(function(){ return mem.slice(); }) : Promise.resolve(mem.slice()); }
  function dbPut(it){
    if (!db){ mem = mem.filter(function(x){ return x.id !== it.id; }); mem.push(it); return Promise.resolve(true); }
    return tx("readwrite", function(s){ return s.put(it); });
  }
  function dbDel(id){
    if (!db){ mem = mem.filter(function(x){ return x.id !== id; }); return Promise.resolve(true); }
    return tx("readwrite", function(s){ return s.delete(id); });
  }
  function dbGet(id){
    if (!db) return Promise.resolve(mem.filter(function(x){ return x.id === id; })[0] || null);
    return tx("readonly", function(s){ return s.get(id); });
  }
  function quotaErr(e){ var n = e && (e.name || "") + " " + (e.message || ""); return /quota|full|space/i.test(n); }

  /* ---------------- the item ---------------- */
  function newId(){ return "L" + Date.now().toString(36) + "-" + (++seq).toString(36) + Math.random().toString(36).slice(2, 6); }
  function build(meta){                                   /* -> Promise(item) : everything made from the page as it is now */
    meta = meta || {};
    var st = snapshot(), extra = [];
    each(function(p){ if (p.images) (p.images() || []).forEach(function(x){ if (x && x.canvas) extra.push(x); }); });
    var title = String(meta.title || "").trim().slice(0, 120) || ((st.modelLabel || "") + " · " + fmtDate(st.at));
    return capture3d().then(function(c3){
      var cap = title + " · " + (st.modelLabel || "") + " · " + fmtDate(st.at), img = compose(c3, extra, cap), th = thumb(img), g3 = null;
      try { g3 = glb(); } catch (e){ if (window.console) console.error("library glb", e); g3 = null; }
      var M = {title:title, note:String(meta.note || "").slice(0, 4000), tags:(meta.tags || []).map(function(t){ return String(t).trim(); }).filter(Boolean).slice(0, 20)};
      var txt = text(M, st, {images:extra.length, info:g3 ? g3.info : null});
      return toBlob(img, "image/png").then(function(png){
        var it = {id:meta.id || newId(), title:M.title, note:M.note, tags:M.tags, model:st.model, modelLabel:st.modelLabel, sex:E.sex || "",
                  created:meta.created || st.at, updated:st.at, state:st, png:png, thumb:th, glb:g3 ? g3.blob : null, glbInfo:g3 ? g3.info : null, txt:txt, captured:!!c3};
        it.size = (png ? png.size : 0) + (it.glb ? it.glb.size : 0) + txt.length * 2 + JSON.stringify(st).length;
        return it;
      });
    });
  }
  function stateJson(it){
    return JSON.stringify({schema:SCHEMA, meta:{id:it.id, title:it.title, note:it.note, tags:it.tags, model:it.model, modelLabel:it.modelLabel, sex:it.sex, created:it.created, updated:it.updated, glb:it.glbInfo},
                           state:it.state}, null, 1);
  }
  function files(it, dir){
    var d = dir ? dir + "/" : "", F = [{name:d + "state.json", data:stateJson(it)}];
    if (it.png) F.push({name:d + "image.png", data:it.png});
    if (it.glb) F.push({name:d + "model.glb", data:it.glb});
    F.push({name:d + "notes.txt", data:"﻿" + it.txt});
    return F;
  }
  function slug(s){ return String(s || "item").replace(/[\\/:*?"<>|\s]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 60) || "item"; }
  function viaViewer(blob, name){                           /* Q433: the artifact viewer grants no plain download links; its `downloads` capability saves the file after the viewer confirms */
    try {
      var c = window.claude;
      if (c && c.use) return c.use("downloads").then(function(d){
        if (!d) return false;
        return d.save({filename:name, data:blob}).then(function(){ say("הקובץ " + name + " נשמר."); return true; },
          function(e){ if (e && e.code === "declined"){ say("השמירה בוטלה."); return true; } return false; });
      }, function(){ return false; });
    } catch (e){}
    return Promise.resolve(false);
  }
  function download(blob, name){
    viaViewer(blob, name).then(function(done){ if (!done) linkDownload(blob, name); });
  }
  function linkDownload(blob, name){
    try {
      var u = URL.createObjectURL(blob), a = el("a", {href:u, download:name}); document.body.appendChild(a); a.click(); a.remove();
      setTimeout(function(){ URL.revokeObjectURL(u); }, 4000);
      var emb = false; try { emb = window.self !== window.top; } catch (e){ emb = true; }
      say(emb ? "הקובץ " + name + " הוכן. אם ההורדה לא התחילה, התצוגה הזו חוסמת הורדות: פתחו את העמוד בלשונית נפרדת." : "הקובץ " + name + " הורד.");
    } catch (e){ say("ההורדה נכשלה: " + (e && e.message), true); }
  }
  window.NMSKSave = function(blob, name){ return viaViewer(blob, name).then(function(done){ if (!done) linkDownload(blob, name); }); };   /* Q433: one save path for every file the page generates */
  var pending = null;                                      /* a built item that the store would not take: export is offered */
  function save(meta){
    if (!on) return Promise.reject(new Error("library not started"));
    say("שומר… (תמונה, מודל תלת-ממדי וטקסט)");
    return build(meta).then(function(it){
      if (it.size > ITEM_CAP){
        pending = it; paint();
        say("הפריט גדול מדי לשמירה בדפדפן (" + Math.round(it.size / 1048576) + " MB, המגבלה " + Math.round(ITEM_CAP / 1048576) + " MB). ייצאו אותו לקובץ: \"ייצוא בלי לשמור\".", true);
        return {ok:false, reason:"cap", item:it};
      }
      return dbPut(it).then(function(){
        saves++; pending = null;
        say(mode === "idb" ? "נשמר בספרייה: " + it.title : "נשמר לזמן הפעלה זו בלבד (האחסון בדפדפן חסום): " + it.title + ". ייצאו קובץ כדי לשמור אותו.");
        return paint().then(function(){ return {ok:true, id:it.id, item:it}; });
      }, function(e){
        pending = it; paint();
        say(quotaErr(e) ? "האחסון בדפדפן מלא: הפריט לא נשמר. ייצאו אותו לקובץ (\"ייצוא בלי לשמור\") או מחקו פריטים ישנים."
                        : "הדפדפן לא שמר את הפריט (" + (e && (e.name || e.message)) + "). ייצאו אותו לקובץ: \"ייצוא בלי לשמור\".", true);
        return {ok:false, reason:quotaErr(e) ? "quota" : "error", item:it};
      });
    });
  }
  function openItem(id){
    return dbGet(id).then(function(it){
      if (!it){ say("הפריט לא נמצא.", true); return false; }
      return restore(it.state).then(function(){ say("נפתח: " + it.title); setTimeout(front, 300); setTimeout(front, 1500); return true; }, function(e){
        say(e && e.message === "model" ? "הפריט נשמר במודל אחר (" + (it.modelLabel || it.model) + "): פתחו אותו בעמוד של אותו מודל." : "הפריט לא נפתח: " + (e && e.message), true);
        return false;
      });
    });
  }
  function update(id, meta){
    return dbGet(id).then(function(it){
      if (!it) return false;
      if (meta.title != null) it.title = String(meta.title).trim().slice(0, 120) || it.title;
      if (meta.note != null) it.note = String(meta.note).slice(0, 4000);
      if (meta.tags != null) it.tags = meta.tags.map(function(t){ return String(t).trim(); }).filter(Boolean).slice(0, 20);
      it.updated = new Date().toISOString();
      var b = String(it.txt || ""), k = b.indexOf(BODY);   /* the note and title are in the text file too; the measured body stays as it was saved */
      it.txt = head({title:it.title, note:it.note, tags:it.tags}, it.state) + (k >= 0 ? b.slice(k) : "\n" + b);
      return dbPut(it).then(function(){ paint(); say("עודכן: " + it.title); return true; });
    });
  }
  function remove(id){ return dbDel(id).then(function(){ paint(); say("נמחק."); return true; }); }
  function exportBlob(id){ return (typeof id === "object" ? Promise.resolve(id) : dbGet(id)).then(function(it){ return it ? zip(files(it)) : null; }); }
  function exportAllBlob(){
    return dbAll().then(function(L){
      var F = [{name:"library.json", data:JSON.stringify({schema:SCHEMA + ".all", at:new Date().toISOString(), page:document.title,
                items:L.map(function(it){ return {dir:it.id, title:it.title, model:it.model, created:it.created}; })}, null, 1)}];
      L.forEach(function(it){ F = F.concat(files(it, it.id)); });
      return zip(F).then(function(b){ return {blob:b, n:L.length}; });
    });
  }
  function fromFiles(F, dir){                              /* -> item from the four files of one folder */
    var d = dir ? dir + "/" : "", sj = F[d + "state.json"]; if (!sj) return null;
    var j = JSON.parse(new TextDecoder().decode(sj)); if (!j || j.schema !== SCHEMA || !j.state) throw new Error("state.json is not a library state");
    var m = j.meta || {}, txt = F[d + "notes.txt"] ? new TextDecoder().decode(F[d + "notes.txt"]).replace(/^﻿/, "") : "";
    var it = {id:m.id || newId(), title:m.title || "ללא שם", note:m.note || "", tags:m.tags || [], model:m.model || j.state.model, modelLabel:m.modelLabel || j.state.modelLabel, sex:m.sex || "",
              created:m.created || j.state.at, updated:m.updated || j.state.at, state:j.state, png:F[d + "image.png"] ? new Blob([F[d + "image.png"]], {type:"image/png"}) : null,
              glb:F[d + "model.glb"] ? new Blob([F[d + "model.glb"]], {type:"model/gltf-binary"}) : null, glbInfo:m.glb || null, txt:txt, thumb:"", imported:true};
    it.size = (it.png ? it.png.size : 0) + (it.glb ? it.glb.size : 0) + txt.length * 2 + JSON.stringify(j.state).length;
    return it;
  }
  function thumbOf(it){
    if (!it.png || typeof createImageBitmap !== "function") return Promise.resolve(it);
    return createImageBitmap(it.png).then(function(bm){ var c = document.createElement("canvas"); c.width = bm.width; c.height = bm.height; c.getContext("2d").drawImage(bm, 0, 0); it.thumb = thumb(c); return it; }, function(){ return it; });
  }
  function importBlob(blob){
    return u8(blob).then(function(u){
      if (u.length > 2 && u[0] === 0x7B){                  /* a bare state.json */
        return {"state.json":u};
      }
      return unzip(u);
    }).then(function(F){
      var dirs = {}, L = [];
      Object.keys(F).forEach(function(n){ var m = /^(?:(.*)\/)?state\.json$/.exec(n); if (m) dirs[m[1] || ""] = 1; });
      Object.keys(dirs).forEach(function(d){ var it = fromFiles(F, d); if (it) L.push(it); });
      if (!L.length) throw new Error("no state.json in the file");
      return Promise.all(L.map(thumbOf));
    }).then(function(L){
      return dbAll().then(function(have){
        var ids = {}; have.forEach(function(x){ ids[x.id] = 1; });
        var n = 0, chain = Promise.resolve();
        L.forEach(function(it){ chain = chain.then(function(){ if (ids[it.id]) it.id = newId(); return dbPut(it).then(function(){ n++; }); }); });
        return chain.then(function(){ paint(); say("יובאו " + n + " פריטים" + (mode === "idb" ? "." : " (לזמן הפעלה זו בלבד: האחסון בדפדפן חסום).")); return {n:n, ids:L.map(function(x){ return x.id; })}; },
          function(e){ paint(); say(quotaErr(e) ? "האחסון בדפדפן מלא: יובאו " + n + " בלבד." : "הייבוא נעצר: " + (e && e.message), true); return {n:n, error:String(e && e.message)}; });
      });
    }, function(e){ say("הקובץ לא יובא: " + (e && e.message), true); return {n:0, error:String(e && e.message)}; });
  }

  /* ---------------- the panel ---------------- */
  function tagsOf(s){ return String(s || "").split(/[,،]/).map(function(t){ return t.trim(); }).filter(Boolean); }
  function build_panel(){
    if (panel) return panel;
    panel = el("div", {id:"nm-lib", cls:"nm-lib", role:"dialog", "aria-label":"ספריית זיכרון", dir:"rtl", hidden:"hidden"});
    var head = el("div", {cls:"lib-head"}, [el("b", {text:"ספריית זיכרון"}), el("span", {cls:"lib-en", text:"Library"}),
      el("button", {type:"button", cls:"lib-x", id:"nm-lib-x", "aria-label":"סגור", title:"סגור", text:"×", onclick:function(){ close(); }})]);
    var tIn = el("input", {type:"text", id:"lib-title", maxlength:"120", placeholder:"שם הפריט (לא חובה)", "aria-label":"שם הפריט"});
    var nIn = el("textarea", {id:"lib-note", rows:"2", maxlength:"4000", placeholder:"הערה חופשית", "aria-label":"הערה"});
    var gIn = el("input", {type:"text", id:"lib-tags", placeholder:"תגיות, מופרדות בפסיק", "aria-label":"תגיות"});
    var sv = el("button", {type:"button", id:"lib-save", cls:"lib-pri", text:"שמור את המצב הנוכחי", onclick:function(){
      sv.disabled = true;
      save({title:tIn.value, note:nIn.value, tags:tagsOf(gIn.value)}).then(function(r){ sv.disabled = false; if (r && r.ok){ tIn.value = ""; nIn.value = ""; gIn.value = ""; } }, function(e){ sv.disabled = false; say("השמירה נכשלה: " + (e && e.message), true); });
    }});
    var saveBox = el("details", {cls:"lib-sec", open:"open"}, [el("summary", {text:"שמירה"}),
      el("p", {cls:"lib-hint", text:"נשמרים: המצב המלא (בחירה, מבט, תנוחה, חיתוכים, תכניות ומדידות), תמונה, מודל תלת-ממדי (glb) וקובץ טקסט עם המספרים."}),
      tIn, nIn, gIn, sv]);
    stEl = el("p", {cls:"lib-st", id:"lib-storage"});
    var fileIn = el("input", {type:"file", id:"lib-file", accept:".zip,.json,application/zip,application/json", hidden:"hidden", onchange:function(){
      var f = fileIn.files && fileIn.files[0]; if (!f) return; importBlob(f).then(function(){ fileIn.value = ""; });
    }});
    var tools = el("div", {cls:"lib-row"}, [
      el("button", {type:"button", id:"lib-expall", text:"ייצוא הכל (ZIP)", onclick:function(){ exportAllBlob().then(function(r){ if (!r.n){ say("הספרייה ריקה."); return; } download(r.blob, "nmsk-library-" + slug(E.key) + ".zip"); }); }}),
      el("button", {type:"button", id:"lib-imp", text:"ייבוא…", onclick:function(){ fileIn.click(); }}), fileIn]);
    var pend = el("div", {cls:"lib-row", id:"lib-pending", hidden:"hidden"}, [el("button", {type:"button", id:"lib-pexp", text:"ייצוא בלי לשמור", onclick:function(){
      if (!pending) return; zip(files(pending)).then(function(b){ download(b, slug(pending.title) + ".zip"); }); }})]);
    msgEl = el("p", {cls:"lib-msg", id:"lib-msg", "aria-live":"polite", hidden:"hidden"});
    listEl = el("div", {cls:"lib-list", id:"lib-list"});
    var listBox = el("details", {cls:"lib-sec", open:"open"}, [el("summary", {text:"פריטים שמורים"}), listEl]);
    panel.appendChild(head);
    var body = el("div", {cls:"lib-body"}, [saveBox, stEl, tools, pend, msgEl, listBox]);
    panel.appendChild(body);
    document.body.appendChild(panel);
    panel.addEventListener("pointerdown", front, true);
    window.addEventListener("keydown", function(e){ if (e.key === "Escape" && panel && !panel.hidden && panel.contains(document.activeElement)){ close(); } }, true);
    try { if (window.NMSKMove && NMSKMove.add) NMSKMove.add({key:"library", el:"nm-lib", at:"tr", label:"the library", first:true, head:".lib-head", into:function(){ return $("#nm-lib .lib-head"); }}); } catch (e){}
    return panel;
  }
  function card(it){
    var row = el("div", {cls:"lib-it", "data-id":it.id});
    var im = el("img", {cls:"lib-th", alt:"", src:it.thumb || ""}); if (!it.thumb) im.hidden = true;
    var other = E && it.model && it.model !== E.key;
    var meta = el("div", {cls:"lib-m"}, [el("b", {cls:"lib-t", text:it.title}),
      el("span", {cls:"lib-d", text:fmtDate(it.created) + " · " + (it.modelLabel || it.model || "") + (it.sex ? " (" + it.sex + ")" : "") + " · " + Math.max(1, Math.round((it.size || 0) / 1024)) + " KB"})]);
    if (it.tags && it.tags.length){ var tg = el("span", {cls:"lib-tags"}); it.tags.forEach(function(t){ tg.appendChild(el("i", {text:t})); }); meta.appendChild(tg); }
    if (it.note){ meta.appendChild(el("details", {cls:"lib-n"}, [el("summary", {text:"הערה"}), el("p", {text:it.note})])); }
    if (other) meta.appendChild(el("span", {cls:"lib-o", text:"נשמר במודל אחר: נפתח רק בעמוד של אותו מודל"}));
    var acts = el("div", {cls:"lib-acts"});
    var bo = el("button", {type:"button", "data-a":"open", text:"פתח", onclick:function(){ openItem(it.id); }}); if (other) bo.disabled = true;
    acts.appendChild(bo);
    acts.appendChild(el("button", {type:"button", "data-a":"edit", text:"ערוך", onclick:function(){ editRow(row, it); }}));
    acts.appendChild(el("button", {type:"button", "data-a":"export", text:"ייצוא", onclick:function(){ exportBlob(it.id).then(function(b){ if (b) download(b, slug(it.title) + ".zip"); }); }}));
    acts.appendChild(el("button", {type:"button", "data-a":"delete", cls:"lib-del", text:"מחק", onclick:function(){ askDel(row, it); }}));
    row.appendChild(im); row.appendChild(meta); row.appendChild(acts);
    return row;
  }
  function askDel(row, it){
    if (row.querySelector(".lib-ask")) return;
    var q = el("div", {cls:"lib-ask", role:"group"}, [el("span", {text:"למחוק את \"" + it.title + "\"? אי אפשר לבטל."}),
      el("button", {type:"button", "data-a":"confirm", cls:"lib-del", text:"מחק", onclick:function(){ remove(it.id); }}),
      el("button", {type:"button", "data-a":"cancel", text:"ביטול", onclick:function(){ q.remove(); }})]);
    row.appendChild(q);
  }
  function editRow(row, it){
    if (row.querySelector(".lib-ed")) return;
    var t = el("input", {type:"text", value:it.title, "aria-label":"שם", maxlength:"120"}), n = el("textarea", {rows:"2", "aria-label":"הערה"}), g = el("input", {type:"text", value:(it.tags || []).join(", "), "aria-label":"תגיות"});
    n.value = it.note || "";
    var f = el("div", {cls:"lib-ed"}, [t, n, g, el("div", {cls:"lib-row"}, [
      el("button", {type:"button", "data-a":"store", cls:"lib-pri", text:"שמור שינויים", onclick:function(){ update(it.id, {title:t.value, note:n.value, tags:tagsOf(g.value)}); }}),
      el("button", {type:"button", "data-a":"cancel", text:"ביטול", onclick:function(){ f.remove(); }})])]);
    row.appendChild(f);
  }
  function paint(){
    if (!panel) return Promise.resolve();
    var pe = $("#lib-pending"); if (pe) pe.hidden = !pending;
    if (stEl) stEl.textContent = mode === "idb" ? "הפריטים נשמרים בדפדפן זה (לא בשרת). מחשב אחר או ניקוי נתוני האתר לא יכירו אותם: ייצאו קובץ לשמירה ארוכה."
      : "האחסון בדפדפן חסום (" + why + "): הפריטים נשמרים רק עד סגירת העמוד. ייצוא לקובץ עובד.";
    if (stEl) stEl.classList.toggle("lib-bad", mode !== "idb");
    return dbAll().then(function(L){
      L.sort(function(a, b){ return String(b.created).localeCompare(String(a.created)); });
      listEl.innerHTML = "";
      if (!L.length) listEl.appendChild(el("p", {cls:"lib-hint", text:"אין עדיין פריטים. \"שמור את המצב הנוכחי\" יוסיף את הראשון."}));
      L.forEach(function(it){ listEl.appendChild(card(it)); });
    });
  }
  /* on top of the other boxes when it is opened, pressed, or has just opened an item (opening an item can bring up other boxes -- the
     selection box with the restored marks -- which on a phone share the band under the figure with this one) */
  function front(){
    if (!panel || panel.hidden) return;
    var z = 60;
    Array.prototype.forEach.call(document.body.children, function(e){
      if (e === panel || e.hidden) return;
      var st = getComputedStyle(e), v = parseInt(st.zIndex, 10);
      if ((st.position === "fixed" || st.position === "absolute") && st.display !== "none" && v > z && v < 100000) z = v;
    });
    panel.style.zIndex = String(z + 1);
  }
  function open(){
    if (!on) return false;
    build_panel(); panel.hidden = false; paint(); front();
    try { if (window.NMSKLayout && NMSKLayout.guard) setTimeout(function(){ NMSKLayout.guard(); }, 30); } catch (e){}
    return true;
  }
  function close(){ if (panel) panel.hidden = true; try { if (window.NMSKLayout && NMSKLayout.guard) setTimeout(function(){ NMSKLayout.guard(); }, 30); } catch (e){} return true; }
  /* the entries: the Favorites group of the control bar (the library is what Favorites keep, plus the view, the files and the plans),
     and a row in the Settings panel */
  function entries(){
    var G = window.NMSKGroups;
    if (G && G.addTo && !entries.g){ entries.g = G.addTo("favorites", {label:"ספריית זיכרון (שמירה, תמונה, תלת-ממד, טקסט)", title:"Library: save the set-up with an image, a 3-D file and a text file", run:function(){ if (G.close) G.close(); open(); }}); }
    var sp = document.getElementById("q382-panel");
    if (sp && !document.getElementById("lib-set")){
      sp.appendChild(el("div", {cls:"lib-setrow", id:"lib-set", dir:"rtl"}, [el("span", {text:"ספריית זיכרון: שמירה, ייצוא וייבוא של מצבים"}),
        el("button", {type:"button", id:"lib-set-open", text:"פתח", onclick:function(){ if (window.NMSKLayout && NMSKLayout.close) NMSKLayout.close(); open(); }})]));
    }
  }
  var api = {
    register:register,
    start:function(e){
      if (on || !e || !e.api) return api;
      E = e; on = true; drain();
      openDb().then(function(){ if (panel && !panel.hidden) paint(); });
      entries(); setInterval(entries, 1000);
      return api;
    },
    open:open, close:close, save:save, openItem:openItem, update:update, remove:remove,
    items:function(){ return dbAll().then(function(L){ return L.map(function(it){ return {id:it.id, title:it.title, note:it.note, tags:it.tags, model:it.model, modelLabel:it.modelLabel, sex:it.sex, created:it.created, size:it.size, hasPng:!!it.png, hasGlb:!!it.glb, txt:it.txt, glbInfo:it.glbInfo, thumb:!!it.thumb}; }); }); },
    get:dbGet, exportBlob:exportBlob, exportAllBlob:exportAllBlob, importBlob:importBlob,
    snapshot:snapshot, restore:restore, same:same, build:build, glb:glb, zip:zip, unzip:unzip, crc32:crc32,
    providers:function(){ drain(); return P.map(function(p){ return p.name; }); },
    storage:function(){ return {mode:mode, why:why}; },
    pending:function(){ return pending ? {title:pending.title, size:pending.size} : null; },
    cap:function(v){ if (v > 0) ITEM_CAP = v; return ITEM_CAP; },
    state:function(){ return {on:on, open:!!(panel && !panel.hidden), mode:mode, why:why, saves:saves, msg:last, providers:P.map(function(p){ return p.name; }), model:E ? E.key : null}; }
  };
  return api;
})();
window.NMSKLibrary = NMSKLibrary;
