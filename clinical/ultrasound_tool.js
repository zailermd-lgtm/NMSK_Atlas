/* NMSK Atlas -- PRIVATE clinical layer (clinical/LICENSE_PRIVATE.md): ULTRASOUND mode, phase 2 of the imaging layer (Q228).
 *
 * Staged beside a viewer page as clinical_ultrasound_tool.js (+ clinical_ultrasound_tissues.json) by scripts/clinical/stage_clinical_files.py.
 * It is NOT referenced by the public templates: the imaging add-on (clinical_imaging_tool.js) loads it as an optional companion and hands it
 * the shared geometry package, worker, tissue mapping and the page API. Without it the pages are exactly as before.
 *
 * WHAT IT IS: a SIMULATION computed from the segmented anatomical MESHES, not a scan and not a wave solver. The image plane of a virtual
 * probe (linear / convex / sector, placed on the skin, tilted, optionally swept) is rasterised into tissue classes by the Q226 kernel;
 * a B-mode image is then built along straight beam lines: specular reflection at class interfaces ((Z2-Z1)/(Z2+Z1))^2 with an angle
 * dependence, transmission loss, frequency-dependent attenuation, class backscatter with seeded (clearly synthetic) speckle, nominal TGC,
 * lateral/axial resolution from frequency and focus, A-line reverberation behind air; shadowing and posterior enhancement emerge from
 * the physics above. Everything is listed in the Info panel. A test hook is exported on globalThis.NMSKUltrasoundLib (node). */
(function (G) {
  "use strict";
  var VERSION = "q228.3";                                                   // Q246: body-fixed speckle keeps the q228 line
  var DEG = Math.PI / 180;

  /* ========================================================================================================
   * 1. PURE LIBRARY (no DOM): vectors, probe frames, fan geometry, skin picking / normals, PCA, the B-mode simulation
   * ====================================================================================================== */
  function dot(a, b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }
  function cross(a, b) { return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]; }
  function add(a, b) { return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]; }
  function sub(a, b) { return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]; }
  function mul(a, s) { return [a[0] * s, a[1] * s, a[2] * s]; }
  function len(a) { return Math.hypot(a[0], a[1], a[2]); }
  function unit(a) { var l = len(a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; }
  function angleDeg(a, b) { var c = dot(unit(a), unit(b)); return Math.acos(Math.max(-1, Math.min(1, c))) / DEG; }
  function rodrigues(v, k, ang) {                                           // rotate v about the unit axis k by ang (rad)
    var c = Math.cos(ang), s = Math.sin(ang), kv = cross(k, v), kd = dot(k, v) * (1 - c);
    return [v[0] * c + kv[0] * s + k[0] * kd, v[1] * c + kv[1] * s + k[1] * kd, v[2] * c + kv[2] * s + k[2] * kd];
  }

  /* ---- probe frame --------------------------------------------------------------------------------------
   * N = outward skin normal; ref = preferred direction of the long axis (projected into the tangent plane): the marker end is where the
   * image starts (screen LEFT), u0 runs from the marker end to the other end (screen RIGHT). Rotation about N by rotDeg.
   * Tilt = the probe's handle leans by tiltDeg towards t = cos(dir) u0 + sin(dir) e0 (a rigid rotation of the whole probe about the contact
   * point, axis k = N x t), so the face normal becomes N' = cos(th) N + sin(th) t and the beam b = -N'. dir 0 = towards the far end (rocking in
   * the image plane), 180 = towards the marker end, 90 / 270 = heel / toe (fanning: the plane swings out sideways). */
  function tangentRef(N, ref) {
    var t = sub(ref, mul(N, dot(ref, N)));
    if (len(t) < 1e-3) { var alt = Math.abs(N[0]) < 0.9 ? [1, 0, 0] : [0, 0, 1]; t = sub(alt, mul(N, dot(alt, N))); }
    return unit(t);
  }
  function probeFrame(N, ref, rotDeg, tiltDeg, dirDeg) {
    N = unit(N);
    var u0 = tangentRef(N, ref);
    if (rotDeg) u0 = unit(rodrigues(u0, N, rotDeg * DEG));
    var e0 = cross(N, u0), th = (tiltDeg || 0) * DEG, ph = (dirDeg || 0) * DEG;
    var t = add(mul(u0, Math.cos(ph)), mul(e0, Math.sin(ph))), k = unit(cross(N, t));
    var Nn = rodrigues(N, k, th), u = rodrigues(u0, k, th), e = rodrigues(e0, k, th);
    return {N0: N, u0: u0, e0: e0, N: Nn, u: u, e: e, b: [-Nn[0], -Nn[1], -Nn[2]], k: k, tilt: tiltDeg || 0, dir: dirDeg || 0};
  }
  var REF = {long: [0, -1, 0], trans: [-1, 0, 0]};                          // longitudinal: marker cranial (u caudal); transverse: marker to the patient's right (u to the left)

  /* ---- tilt star: centre + 8 tilted frames ---- */
  var STAR_NAMES = ["away from marker (rock)", "away + heel", "heel (fan)", "toward marker + heel", "toward marker (rock)", "toward marker + toe", "toe (fan)", "away + toe"];
  var STAR_SHORT = ["away", "away+heel", "heel", "toward+heel", "toward", "toward+toe", "toe", "away+toe"];
  function starTilts(theta) {
    var out = [{id: 0, tilt: 0, dir: 0, name: "perpendicular (90°)", short: "90°"}], i;
    for (i = 0; i < 8; i++) out.push({id: i + 1, tilt: theta, dir: i * 45, name: STAR_NAMES[i], short: STAR_SHORT[i] + " " + theta + "°"});
    return out;
  }
  /* ---- sweep ---- */
  function sweepOffsets(n, spacing, centered, sign) {
    var out = [], k, s = sign < 0 ? -1 : 1;
    for (k = 0; k < n; k++) out.push(s * (centered ? (k - (n - 1) / 2) * spacing : k * spacing));
    return out;
  }
  var MATRIX = {3: [3, 1], 4: [2, 2], 5: [3, 2], 6: [3, 2], 7: [4, 2], 8: [4, 2], 9: [3, 3]};
  function matrixDims(n) { return MATRIX[Math.max(3, Math.min(9, n))]; }

  /* ---- fan geometry in plane coordinates: x lateral (screen right = u), y depth (down = beam b), origin = middle of the probe face ---- */
  function fanGeom(type, widthMm, radiusMm, fanDeg, depthMm) {
    var g = {type: type, w: widthMm, R: 0, alpha: 0, depth: depthMm, bx0: 0, bx1: 0, by0: 0, by1: depthMm};
    if (type === "linear") { g.bx0 = -widthMm / 2; g.bx1 = widthMm / 2; g.by0 = 0; }
    else if (type === "convex") {
      g.R = radiusMm; g.alpha = widthMm / (2 * radiusMm);
      g.bx0 = -(g.R + depthMm) * Math.sin(g.alpha); g.bx1 = -g.bx0; g.by0 = g.R * Math.cos(g.alpha) - g.R;
    } else {
      g.alpha = fanDeg / 2 * DEG; g.bx0 = -depthMm * Math.sin(g.alpha); g.bx1 = -g.bx0; g.by0 = 0;
    }
    return g;
  }
  function lineStart(g, i, nL) {                                            // -> [x0, y0, dx, dy]
    if (g.type === "linear") return [-g.w / 2 + (i + 0.5) * g.w / nL, 0, 0, 1];
    var th = -g.alpha + (i + 0.5) * 2 * g.alpha / nL, sn = Math.sin(th), cs = Math.cos(th);
    return [g.R * sn, g.R * cs - g.R, sn, cs];
  }
  /* raster plan: pixel size, raster window (margins for the skin seat), output window (what is displayed), line count and sample step */
  function planRaster(g, maxDim, opt) {
    opt = opt || {};
    var margin = opt.margin == null ? 18 : opt.margin, pad = opt.pad == null ? 7 : opt.pad;
    var xmin = g.bx0 - 2, xmax = g.bx1 + 2, ymin = g.by0 - margin, ymax = g.by1 + margin;
    var px = Math.max(opt.minPx || 0.08, Math.max(xmax - xmin, ymax - ymin) / maxDim);
    var W = Math.ceil((xmax - xmin) / px), H = Math.ceil((ymax - ymin) / px);
    var yo0 = g.by0 - pad, Wo = Math.ceil((g.bx1 - g.bx0) / px), Ho = Math.ceil((g.by1 - yo0) / px);
    var maxLines = opt.maxLines || 256, nL;
    if (g.type === "linear") nL = Math.round(g.w / px); else nL = Math.round(2 * g.alpha * (g.R + g.depth) / px);
    nL = Math.max(48, Math.min(maxLines, nL));
    return {px: px, W: W, H: H, xr0: xmin, yr0: ymin, xo0: g.bx0, yo0: yo0, Wo: Wo, Ho: Ho, nL: nL, ds: Math.max(0.08, px * 0.8), margin: margin, pad: pad};
  }

  /* Q294: the zoomed view is RE-SIMULATED, not magnified. win = [xa, ya, xb, yb] the visible part of the image (plane mm), px1 the new
   pixel. The fan is re-sampled with lines every ~px1 (lateral) and ds ~0.8 px1 (axial), but only the lines that reach the window
   (plus a beam-width margin) are simulated, down to the window's depth; the raster covers their whole path from the probe face (the
   attenuation and the shadows above the window are real). Kernel half-widths keep their 1x extent in millimetres (capA / capL). */
  function zoomPlan(g, base, win, px1, opt) {
    opt = opt || {};
    var m = opt.margin == null ? 4 : opt.margin, maxL = opt.maxLines || 4096, xa = win[0], ya = win[1], xb = win[2], yb = win[3];
    var nLt = g.type === "linear" ? Math.round(g.w / px1) : Math.round(2 * g.alpha * (g.R + g.depth) / px1);
    nLt = Math.max(base.nL, Math.min(maxL, nLt));
    var L0 = -1, L1 = -1, xr0 = 1e9, xr1 = -1e9, ybot = Math.min(g.by1, yb + m), sMax = 0, i;
    for (i = 0; i < nLt; i++) {
      var ls = lineStart(g, i, nLt), x0 = ls[0], y0 = ls[1], dx = ls[2], dy = ls[3];
      var sA = Math.max(0, (ya - m - y0) / dy), sB = Math.max(0, (ybot - y0) / dy), xA = x0 + dx * sA, xB = x0 + dx * sB;
      if (Math.max(xA, xB) < xa - m || Math.min(xA, xB) > xb + m) continue;
      if (L0 < 0) L0 = i; L1 = i;
      xr0 = Math.min(xr0, x0, xB); xr1 = Math.max(xr1, x0, xB); sMax = Math.max(sMax, sB);
    }
    if (L0 < 0) return null;
    var yr0 = base.yr0, xr0b = Math.max(base.xr0, xr0 - 2), xr1b = Math.min(base.xr0 + base.W * base.px, xr1 + 2), yr1 = Math.min(base.yr0 + base.H * base.px, ybot + base.margin + 2);
    var W = Math.ceil((xr1b - xr0b) / px1), H = Math.ceil((yr1 - yr0) / px1), Wo = Math.max(2, Math.ceil((xb - xa) / px1)), Ho = Math.max(2, Math.ceil((yb - ya) / px1));
    var ds = Math.max(0.025, px1 * 0.8), nLb = base.nL;
    return {px: px1, W: W, H: H, xr0: xr0b, yr0: yr0, xo0: xa, yo0: ya, Wo: Wo, Ho: Ho, nL: nLt, L0: L0, L1: L1, ds: ds, margin: base.margin, pad: base.pad,
      sMax: sMax + base.margin + 2, capA: Math.ceil(16 * base.ds / ds), capL: Math.ceil(28 * nLt / nLb), zoom: true};
  }
  /* ---- acoustic table -> typed arrays indexed by the imaging class id ---- */
  function compileAcoustics(US, C) {
    var n = 256, A = {
      z: new Float32Array(n), alpha: new Float32Array(n), bs: new Float32Array(n), speck: new Float32Array(n), sig: new Float32Array(n), diff: new Float32Array(n),
      tex: new Uint8Array(n), aOn: new Uint8Array(n), aTh: new Float32Array(n), aFl: new Float32Array(n), aMin: new Float32Array(n), logz: new Float32Array(n),
      gel: US.global.gel, g: US.global, missing: [], keys: [], tex_p: US.textures, art: US.artefacts
    };
    var bs0 = US.global.bs0, fb = US.classes.soft_unassigned, sds = US.global.soft_diffuse_scale;
    C.T.classes.forEach(function (cl, i) {
      var r = US.classes[cl.key]; if (!r) { r = fb; A.missing.push(cl.key); }
      A.keys[i] = cl.key; A.z[i] = r.z; A.alpha[i] = r.alpha; A.bs[i] = bs0 * Math.pow(10, r.bs_db / 10); A.speck[i] = r.speck;
      A.sig[i] = r.spec_sigma_deg * DEG; A.diff[i] = r.diffuse * (sds != null && r.z > 0.5 && r.z < 2.5 ? sds : 1); A.logz[i] = Math.log(r.z);   // Q383: soft-tissue interfaces are smooth sheets (see global.soft_diffuse_scale)
      A.tex[i] = r.texture === "muscle" ? 1 : r.texture === "tendon" ? 2 : r.texture === "nerve" ? 3 : r.texture === "fat" ? 4 : 0;
      if (r.aniso) { A.aOn[i] = 1; A.aTh[i] = r.aniso.theta_deg * DEG; A.aFl[i] = r.aniso.floor; A.aMin[i] = r.aniso.min_elong; }
    });
    A.airId = C.ids.air; A.fatId = C.ids.fat; A.gelZ = US.global.gel.z_mrayl; A.airFillMm = US.global.air_pocket_fill_mm || 12;
    /* Q383: the connective-tissue sheath of a structure (epimysium, epineurium, vessel wall). A thin collagen layer is not a class of the
       raster (it is thinner than a pixel), so it is an INTERFACE: wherever a beam line passes from one structure of the page into
       another, a sheathed class on either side gives a specular echo R = 2 r^2, r = (Zc - Z) / (Zc + Z) -- the two faces of a layer of
       collagen impedance Zc (the table's own tendon / ligament row) in tissue of impedance Z, added as intensities. */
    var shT = US.interfaces && US.interfaces.sheath;
    A.shR = new Float32Array(n); A.shOn = 0;
    if (shT && shT.classes) {
      var zc = US.classes[shT.collagen_class || "tendon_ligament"].z;
      C.T.classes.forEach(function (cl, i) { if (shT.classes.indexOf(cl.key) >= 0 && US.classes[cl.key]) { var rr = (zc - US.classes[cl.key].z) / (zc + US.classes[cl.key].z); A.shR[i] = 2 * rr * rr; A.shOn = 1; } });
      A.shSig = (shT.spec_sigma_deg || 18) * DEG; A.shDiff = shT.diffuse == null ? 0.2 : shT.diffuse; A.shGapMm = shT.min_gap_mm || 0.4; A.shRough = shT.rough == null ? 0 : shT.rough; A.shMaxR = shT.max_class_r == null ? 0.05 : shT.max_class_r;
    }
    /* Q317: an instrument is not a tissue and is not in C.T.classes, so it takes one of the ids those leave
       free (0-32 are the tissues, 255 is the gel) and is filled here by hand from the table's own block. */
    var ins = US.instruments && US.instruments.needle_steel;
    if (ins && ins.id > 32 && ins.id < 255) {
      var q = ins.id;
      A.z[q] = ins.z; A.logz[q] = Math.log(ins.z); A.alpha[q] = ins.alpha; A.bs[q] = bs0 * Math.pow(10, ins.bs_db / 10);
      A.speck[q] = ins.speck; A.sig[q] = ins.spec_sigma_deg * DEG; A.diff[q] = ins.diffuse; A.keys[q] = "needle_steel";
      A.needleId = q; A.needleElevHalf = ins.elev_half_mm;
    }
    return A;
  }

  /* ---- seeded hashing / value noise ---- */
  function hash3(a, b, c, s) {
    var h = Math.imul(a | 0, 0x27d4eb2d) ^ Math.imul(b | 0, 0x165667b1) ^ Math.imul(c | 0, 0x85ebca6b) ^ Math.imul(s | 0, 0xc2b2ae35);
    h ^= h >>> 15; h = Math.imul(h, 0x2c1b3c6d); h ^= h >>> 12; h = Math.imul(h, 0x297a2d39); h ^= h >>> 15;
    return h >>> 0;
  }
  function g4(h) { return (((h & 255) + ((h >>> 8) & 255) + ((h >>> 16) & 255) + (h >>> 24)) - 510) * 0.006766; }   // ~ N(0,1)
  /* exponential-distributed speckle intensity (mean 1) from a smooth complex gaussian field: trilinear smoothstep value noise, unit variance */
  function speckleE(x, y, z, seed) {
    var ix = Math.floor(x), iy = Math.floor(y), iz = Math.floor(z), fx = x - ix, fy = y - iy, fz = z - iz;
    fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy); fz = fz * fz * (3 - 2 * fz);
    var wx0 = 1 - fx, wy0 = 1 - fy, wz0 = 1 - fz, I = 0, Q = 0, a, b, c, w, h, h2;
    for (c = 0; c < 2; c++) for (b = 0; b < 2; b++) for (a = 0; a < 2; a++) {
      w = (a ? fx : wx0) * (b ? fy : wy0) * (c ? fz : wz0);
      h = hash3(ix + a, iy + b, iz + c, seed); h2 = Math.imul(h ^ (h >>> 16), 0x9e3779b1) ^ (h >>> 7);
      I += w * g4(h); Q += w * g4(h2);
    }
    var n2 = ((wx0 * wx0 + fx * fx) * (wy0 * wy0 + fy * fy) * (wz0 * wz0 + fz * fz)) || 1, nn = 1 / Math.sqrt(n2);
    I *= nn; Q *= nn;
    return (I * I + Q * Q) * 0.5;
  }
  var WF1 = 0, WF2 = 0, WNX = 0, WNY = 0, WNZ = 0, WW = 1;                   // WW: a weight 0..1 of the wall itself (the same from both of its sides)
  function worley(cx, cy, seed) {                                           // F1, F2 (cell units) of a jittered 2-D grid; (WNX, WNY) = from the nearest feature point to the second = the normal of the wall between them
    var ix = Math.floor(cx), iy = Math.floor(cy), f1 = 9, f2 = 9, i, j, x1 = 0, y1 = 0, x2 = 0, y2 = 0, h1 = 0, h2 = 0;
    for (j = -1; j <= 1; j++) for (i = -1; i <= 1; i++) {
      var h = hash3(ix + i, iy + j, 17, seed), fx = ix + i + (h & 1023) / 1023, fy = iy + j + ((h >>> 10) & 1023) / 1023, d = Math.hypot(cx - fx, cy - fy);
      if (d < f1) { f2 = f1; x2 = x1; y2 = y1; h2 = h1; f1 = d; x1 = fx; y1 = fy; h1 = h; } else if (d < f2) { f2 = d; x2 = fx; y2 = fy; h2 = h; }
    }
    WF1 = f1; WF2 = f2; WNX = x2 - x1; WNY = y2 - y1; WW = (((h1 >>> 20) + (h2 >>> 20)) & 1023) / 1023;
  }
  function worley3(cx, cy, cz, seed) {                                      // the same in 3-D (27 cells): F1, F2 and the wall normal (WNX, WNY, WNZ), cell units
    var ix = Math.floor(cx), iy = Math.floor(cy), iz = Math.floor(cz), f1 = 9, f2 = 9, i, j, k, x1 = 0, y1 = 0, z1 = 0, x2 = 0, y2 = 0, z2 = 0;
    for (k = -1; k <= 1; k++) for (j = -1; j <= 1; j++) for (i = -1; i <= 1; i++) {
      var h = hash3(ix + i, iy + j, iz + k, seed), fx = ix + i + (h & 1023) / 1023, fy = iy + j + ((h >>> 10) & 1023) / 1023, fz = iz + k + ((h >>> 20) & 1023) / 1023;
      var d = Math.sqrt((cx - fx) * (cx - fx) + (cy - fy) * (cy - fy) + (cz - fz) * (cz - fz));
      if (d < f1) { f2 = f1; x2 = x1; y2 = y1; z2 = z1; f1 = d; x1 = fx; y1 = fy; z1 = fz; } else if (d < f2) { f2 = d; x2 = fx; y2 = fy; z2 = fz; }
    }
    WF1 = f1; WF2 = f2; WNX = x2 - x1; WNY = y2 - y1; WNZ = z2 - z1;
  }

  /* ---- separable box blur x3 (~ gaussian) of a Float32 image, radius r px ---- */
  function boxPass(src, dst, W, H, r, horiz) {
    var x, y, i, acc, n = horiz ? W : H, m = horiz ? H : W, st = horiz ? 1 : W, ls = horiz ? W : 1, inv = 1 / (2 * r + 1);
    for (y = 0; y < m; y++) {
      var base = y * ls; acc = 0;
      for (i = -r; i <= r; i++) acc += src[base + Math.min(n - 1, Math.max(0, i)) * st];
      for (x = 0; x < n; x++) {
        dst[base + x * st] = acc * inv;
        acc += src[base + Math.min(n - 1, x + r + 1) * st] - src[base + Math.max(0, x - r) * st];
      }
    }
  }
  function blur3(a, W, H, r) {
    var t = new Float32Array(a.length), p;
    for (p = 0; p < 3; p++) { boxPass(a, t, W, H, r, true); boxPass(t, a, W, H, r, false); }
    return a;
  }

  /* ---- the B-mode simulation along beam lines ----------------------------------------------------------
   * o: {AC, geom, plan, lab(Uint8 W*H), sid(Uint16|null), freq, depthMm, gainDb, tgcDb, focusMm, speckle, textures, reverb, noise, seed, elevMm,
   *     frame:{O,u,b} (3-D plane frame at the probe face; world = O + u x + b y), axisOf(sid)->{a:[3],elong}|null}
   * -> {db(Float32 Wo*Ho, dB re liver, -200 outside the fan), W, H, ysk, contact, stats} */
  function simulate(o) {
    var t0 = Date.now(), AC = o.AC, GL = AC.g, g = o.geom, pl = o.plan, W = pl.W, H = pl.H, px = pl.px, lab = o.lab, sid = o.sid;
    /* Q294: a zoom plan (zoomPlan) simulates only the lines L0..L1 of a finer fan (nLt lines in all), down to sMax, for its window */
    var Lo = pl.L0 || 0, nLt = pl.nL, f = o.freq, depth = o.depthMm, lam = 1.54 / f, nL = pl.L1 != null ? pl.L1 - Lo + 1 : nLt, ds = pl.ds, nS = Math.floor(Math.min(depth, pl.sMax || depth) / ds) + 1, i, k, L;
    var axFw = GL.axial_cycles * lam / 2, Dap = Math.min(0.6 * g.w, 25), Fc = Math.max(5, o.focusMm), wF = 1.2 * lam * Fc / Dap, dof = 7 * lam * (Fc / Dap) * (Fc / Dap), wmin = 2.5 * lam + 0.2;
    /* Q383: the lateral width of an ARRAY. Receive is focused dynamically at every depth (width 1.2 lambda x F-number, the F-number held
       at beam.rx_fnumber until the aperture Dap is used up, then depth / Dap); transmit has one focus (beam.tx_fnumber) and widens
       geometrically away from it; the two-way width is the product of the two beams (1 / w^2 adds). Until Q383 the two-way beam was the
       transmit beam of a FIXED-focus transducer alone (7 lambda F#^2 depth of field): 1.6 mm wide 5 mm off the focus and 8 mm at the
       skin at 10 MHz, which smeared every interface outside the focal zone into a horizontal band. beam.array = false restores it. */
    var BM = GL.beam || {}, arrayBeam = BM.array !== false && !!GL.beam, FnR = BM.rx_fnumber || 2, FnT = BM.tx_fnumber || 4;
    /* Q407: the array's width is never below its own receive diffraction limit 1.2 lambda x rx_fnumber (the same formula); the old floor
       2.5 lambda + 0.2 mm (a fixed-focus element's) made every line near the skin 0.52-0.68 mm wide at 8-12 MHz where the formula gives
       0.31-0.46 mm: oblique fascia and septa were smeared ~1.6x wider than the beam this table states. beam.floor_legacy restores it. */
    if (arrayBeam && !BM.floor_legacy) wmin = 1.2 * lam * FnR;
    function latFw(s) {
      if (!arrayBeam) { var q = (s - Fc) / (dof / 2); return Math.min(8, Math.max(wmin, wF * Math.sqrt(1 + q * q))); }
      var z = s < 1 ? 1 : s, wr = 1.2 * lam * Math.max(FnR, z / Dap), wt = Math.hypot(1.2 * lam * FnT, (z - Fc) / FnT);
      return Math.min(8, Math.max(wmin, 1 / Math.sqrt(1 / (wr * wr) + 1 / (wt * wt))));
    }
    var AIR = AC.airId, GEL = 255, Zgel = AC.gelZ, maxGap = AC.gel.max_gap_mm, NID = AC.needleId == null ? -1 : AC.needleId;
    var attStep = new Float32Array(256), c;
    for (c = 0; c < 256; c++) attStep[c] = Math.pow(10, -AC.alpha[c] * f * ds / 100);
    var tgcRef = GL.tgc_alpha_ref_db_cm_mhz, Gt = new Float32Array(nS);
    /* Q383: time-gain compensation that FOLLOWS THE TISSUE (tgc.auto). A sonographer sets the TGC so that like tissue reads alike from
       top to bottom; the fixed 0.6 dB/cm/MHz curve left muscle (1.0) 8 dB darker per centimetre at 10 MHz and black below 2-3 cm. The
       gain at a depth is now the round-trip loss of the frame's own unshadowed beam lines there (the mean in dB over the lines that have
       not met bone, gas or another strong reflector), smoothed over tgc.smooth_mm, never falling, capped at tgc.max_db (beyond it the
       picture fades, as on a scanner that has run out of gain). Shadows stay (a shadowed line gets the gain of its neighbours) and so
       does posterior enhancement (a line through fluid has lost less than the mean). The user's "TGC far" slope is added on top.
       tgc.auto = false, or o.tgcFixed, gives the nominal curve again; a zoom window takes the gain curve of its full frame (o.tgcOf). */
    var TG = GL.tgc || {}, tgcAuto = !!TG.auto && !o.tgcFixed, tgA = new Float32Array(nS), tgSum = new Float64Array(nS), tgN = new Uint16Array(nS), shadeA = TG.shadow_alpha || 8, shadeR = TG.shadow_r || 0.2;
    for (k = 0; k < nS; k++) tgA[k] = 2 * tgcRef * f * (k * ds / 10);
    /* smoothed log-impedance for the interface normals */
    var ZS = new Float32Array(W * H), N = W * H;
    for (i = 0; i < N; i++) ZS[i] = AC.logz[lab[i]];
    blur3(ZS, W, H, Math.max(1, Math.round(0.9 / px)));
    function zsAt(X, Y) {                                                     // bilinear smoothed log-impedance at a plane position
      var fx = (X - pl.xr0) / px - 0.5, fy = (Y - pl.yr0) / px - 0.5, x0 = Math.floor(fx), y0 = Math.floor(fy), tx = fx - x0, ty = fy - y0;
      if (x0 < 0) { x0 = 0; tx = 0; } if (y0 < 0) { y0 = 0; ty = 0; } if (x0 > W - 2) { x0 = W - 2; tx = 1; } if (y0 > H - 2) { y0 = H - 2; ty = 1; }
      var b = y0 * W + x0;
      return (ZS[b] * (1 - tx) + ZS[b + 1] * tx) * (1 - ty) + (ZS[b + W] * (1 - tx) + ZS[b + W + 1] * tx) * ty;
    }
    /* the seat: first non-air pixel on the centre line (x = 0) between the top of the raster and +margin */
    var ix0 = Math.round((0 - pl.xr0) / px), ysk = 0, contact = false, iy;
    if (o.seat) { ysk = o.seat.ysk; contact = o.seat.contact; }                // Q294: a zoom window keeps the seat of its full frame (x = 0 may lie outside it)
    else {
      if (ix0 >= 0 && ix0 < W) for (iy = 0; iy < H; iy++) { if (lab[iy * W + ix0] !== AIR) { ysk = pl.yr0 + (iy + 0.5) * px; contact = iy > 0 && ysk <= pl.margin + 1e-6; break; } }
      if (!contact) ysk = 0;
      ysk = Math.max(-pl.margin + 1, Math.min(pl.margin - 1, ysk));
    }
    var P = new Float32Array(nS * nL), reverb = [], tex = !!o.textures, spk = !!o.speckle, seed = (o.seed | 0) || 1;
    /* Q291: the axial speckle cell is ~1.4 wavelengths (0.12 mm at 18 MHz), but this beam line is sampled every ds (>= 0.08 mm, usually
     * 0.8 px): a value-noise cell shorter than two samples would alias into per-sample white noise, so the grain is floored at 2 ds --
     * the display raster cannot show a finer grain anyway (the same floor latCell already has laterally, 0.4 mm). */
    var cellAx = Math.max(GL.speckle.cell_ax_wavelengths * lam, 2 * ds), cellZ = GL.speckle.elev_mm, elev = o.elevMm || 0, frame = o.frame, nStats = {specCount: 0, lost: 0, texSamples: 0, archSamples: 0, sepSamples: 0};
    var latCell = new Float32Array(nS), ref = o.ref || null;
    var shOn = !!(AC.shOn && sid && o.sheath !== false && tex), winN = GL.interface_window !== false && !!GL.beam;
    nStats.sheath = 0; nStats.fatSamples = 0;
    /* Q383: the direction of an interface at a raster pixel, from the shape of the entered region in the 7 x 7 window around it: the
       region's long axis (second moments of its pixels) runs ALONG the interface, whether the region is a half plane or a layer one
       pixel thin. The gradient of the smoothed impedance (Q228) vanishes inside a thin layer -- the fat-filled gap between two muscle
       meshes -- and such a layer then echoed at full strength at any angle; for a class interface the window is therefore used for
       thin layers only (thinOnly), the gradient everywhere else. -> |cos| of the angle between the beam and the normal, or -1 */
    function winCos(arr, pix0, val, val2, bx, by, thinOnly) {                   // the smaller of the two regions (entered / left) is the one with a shape
      var n0 = 0, mx = 0, my = 0, sxx = 0, syy = 0, sxy = 0, i2, j2, na = 0, nb = 0;
      for (j2 = -3; j2 <= 3; j2++) for (i2 = -3; i2 <= 3; i2++) { var w0 = arr[pix0 + j2 * W + i2]; if (w0 === val) na++; else if (w0 === val2) nb++; }
      if (nb >= 4 && nb < na) val = val2;
      for (j2 = -3; j2 <= 3; j2++) for (i2 = -3; i2 <= 3; i2++) if (arr[pix0 + j2 * W + i2] === val) { n0++; mx += i2; my += j2; sxx += i2 * i2; syy += j2 * j2; sxy += i2 * j2; }
      if (n0 < 4 || n0 > 45) return -1;
      mx /= n0; my /= n0; sxx = sxx / n0 - mx * mx; syy = syy / n0 - my * my; sxy = sxy / n0 - mx * my;
      var tr = sxx + syy, dq = Math.sqrt((sxx - syy) * (sxx - syy) + 4 * sxy * sxy), l1 = (tr + dq) / 2, l2 = (tr - dq) / 2;
      if (!(l1 > 1.35 * l2 + 0.05)) return -1;                                 // no clear long axis (a corner, a blob)
      if (thinOnly && l2 > 0.6) return -1;                                     // a thick region on both sides: the impedance gradient is the better normal there
      var a2 = 0.5 * Math.atan2(2 * sxy, sxx - syy);                           // the long axis; the normal is across it
      return Math.abs(-Math.sin(a2) * bx + Math.cos(a2) * by);
    }
    function shCls(a, b) { var r0 = (AC.z[a] - AC.z[b]) / (AC.z[a] + AC.z[b]); return r0 * r0 <= AC.shMaxR; }   // not at bone, gas or the gel: their own echo is the interface
    /* Q383: fat lobules -- a frame fixed in the body: the depth direction of the probe's reference frame and two tangents that do not turn with the probe */
    var fN = ref ? ref.b : frame ? frame.b : [0, 0, 1], fT1 = unit(cross(fN, Math.abs(fN[1]) < 0.9 ? [0, 1, 0] : [1, 0, 0])), fT2 = cross(fN, fT1);
    for (k = 0; k < nS; k++) latCell[k] = Math.max(0.4, latFw(k * ds) * 0.8);
    function latCellAt(y) { return Math.max(0.4, latFw(y < 0 ? 0 : y) * 0.8); }
    var lastSid = -1, lastAxis = null, lastArch = null;
    /* Q407: a sheet thinner than one raster pixel is still drawn one pixel wide (imaging_tool drawSheet: it must not vanish); its echo is
       then given its share of the pixel, t / px, of the backscatter and of the attenuation across it (its two faces reflect as they do
       at any thickness), so that it is NOT brighter, wider and more shadowing than its physical thickness. o.sheetT: the per-structure sheet thickness (0 = not a sheet). */
    var SFm = sid && o.sheetT ? o.sheetT : null, sfr = 1, prevSfr = 1;
    var tp = AC.tex_p;
    for (L = 0; L < nL; L++) {
      var ls = lineStart(g, L + Lo, nLt), x0 = ls[0], y0 = ls[1], dx = ls[2], dy = ls[3];
      var T = 1, prevZ = Zgel, prevCls = GEL, body = false, gap = 0, firstRev = -1, revVal = 0, bd = null, airUntil = -1, airNext = 0, fillK = Math.ceil(AC.airFillMm / ds);
      var shaded = false, prevQ = -1, prevQc = GEL, lastSh = -1e9;
      /* Tg: the transmission of the ANATOMY alone, for the gain statistic. An instrument in the picture (Q317: the needle) must not
         change the gain of the tissue around it: its own loss and shadow are left out (the tissue it displaced is taken as the
         tissue the beam was in), and a line it has blacked out is followed to the bottom for the statistic only (dead). */
      var Tg = 1, anat = GEL, viaI = false, dead = false;
      if (frame) bd = [frame.u[0] * dx + frame.b[0] * dy, frame.u[1] * dx + frame.b[1] * dy, frame.u[2] * dx + frame.b[2] * dy];
      for (k = 0; k < nS; k++) {
        var s = k * ds, X = x0 + dx * s, Y = y0 + dy * s + ysk;
        var jx = Math.floor((X - pl.xr0) / px), jy = Math.floor((Y - pl.yr0) / px), cls, pix = -1;
        if (jx < 0 || jy < 0 || jx >= W || jy >= H) cls = prevCls === GEL ? AIR : prevCls; else { pix = jy * W + jx; cls = lab[pix]; }
        if (!body) {
          if (cls === AIR) { gap += ds; if (gap > maxGap) { nStats.lost++; break; } cls = GEL; } else body = true;
        } else if (cls === AIR) {                                            // an air band thinner than airFillMm that tissue follows is a model artefact (overlapping skin shells), not a gas pocket: fat
          if (k >= airNext) {
            var kk2 = k + 1, kmx = Math.min(nS - 1, k + fillK), found = -1;
            for (; kk2 <= kmx; kk2++) {
              var jx2 = Math.floor((x0 + dx * kk2 * ds - pl.xr0) / px), jy2 = Math.floor((y0 + dy * kk2 * ds + ysk - pl.yr0) / px);
              if (jx2 < 0 || jy2 < 0 || jx2 >= W || jy2 >= H) break;
              if (lab[jy2 * W + jx2] !== AIR) { found = kk2; break; }
            }
            airUntil = found; airNext = found >= 0 ? found : k + 6;
          }
          if (k < airUntil) cls = AC.fatId;
        }
        var Z2 = cls === GEL ? Zgel : AC.z[cls];
        sfr = 1; if (SFm && pix >= 0) { var qf = sid[pix]; if (qf < 65534 && SFm[qf] > 0 && SFm[qf] < px) sfr = SFm[qf] / px; }
        if (cls !== prevCls) {
          var R = (Z2 - prevZ) / (Z2 + prevZ); R *= R;
          var fq = 1;
          if (k > 0 && prevCls !== GEL) {                                    // sub-sample position of the interface: where the smoothed log-impedance crosses the mid-level between the two classes
            var za = AC.logz[prevCls], zb = AC.logz[cls], mid = (za + zb) / 2, v0 = zsAt(X - dx * ds, Y - dy * ds), v1 = zsAt(X, Y);
            if (Math.abs(v1 - v0) > 1e-6) { fq = (mid - v0) / (v1 - v0); fq = fq < 0 ? 0 : fq > 1 ? 1 : fq; }
            var hf = Math.pow(10, -(AC.alpha[cls] - AC.alpha[prevCls]) * f * (1 - fq) * ds / 100); T *= hf;   // the last step spent (1 - fq) of its length in the new class
            if (cls !== NID && prevCls !== NID) Tg *= hf;
          }
          if (R > 1e-5) {
            var ang = 1, sg = cls === GEL ? 0.4 : Math.max(AC.sig[cls === GEL ? prevCls : cls], prevCls === GEL ? 0 : AC.sig[prevCls]), df = cls === GEL ? 0.25 : Math.max(AC.diff[cls], prevCls === GEL ? 0 : AC.diff[prevCls]);
            if (pix >= 0 && jx > 0 && jy > 0 && jx < W - 1 && jy < H - 1) {
              var cs = winN && cls !== GEL && jx >= 3 && jy >= 3 && jx < W - 3 && jy < H - 3 ? winCos(lab, pix, cls, prevCls, dx, dy, true) : -1;
              if (cs < 0) { var gx = ZS[pix + 1] - ZS[pix - 1], gy = ZS[pix + W] - ZS[pix - W], gl = Math.hypot(gx, gy); if (gl > 1e-7) cs = Math.abs(dx * gx + dy * gy) / gl; }
              if (cs >= 0) { var th = Math.acos(Math.min(1, cs)); ang = df + (1 - df) * Math.exp(-th * th / (2 * sg * sg)); }
            }
            var sp = T * T * R * ang;
            if (k > 0 && fq < 1) P[(k - 1) * nL + L] += sp * (1 - fq);
            P[k * nL + L] += sp * fq; nStats.specCount++;
            if (o.reverb && firstRev < 0 && R >= AC.art.reverb.r_min && k > 3) { firstRev = k; revVal = sp; }
            T *= (1 - R);
            if (cls === NID || prevCls === NID) viaI = true; else { Tg *= (1 - R); if (R >= shadeR) shaded = true; }
          }
          prevZ = Z2; prevCls = cls;
        }
        /* Q383: the sheath of a structure (see compileAcoustics): where the beam passes into another structure of the page */
        if (shOn && pix >= 0 && cls !== GEL) {
          var qn = sid[pix];
          if (qn !== prevQ) {
            if (prevQ >= 0 && body && k > 0 && s - lastSh >= AC.shGapMm) {
              var Rs = Math.max(AC.shR[cls], prevQc === GEL ? 0 : AC.shR[prevQc]);
              if (Rs > 0 && (cls === prevQc || shCls(cls, prevQc))) {
                var an2 = 1, wx2 = 0, wy2 = 0, ii, jj;
                if (jx >= 3 && jy >= 3 && jx < W - 3 && jy < H - 3) {             // the boundary's direction from the structure raster around the crossing
                  var cs2 = winCos(sid, pix, qn, prevQ, dx, dy);
                  if (cs2 < 0) { for (jj = -3; jj <= 3; jj++) for (ii = -3; ii <= 3; ii++) { var qq2 = sid[pix + jj * W + ii]; if (qq2 === qn) { wx2 += ii; wy2 += jj; } else if (qq2 === prevQ) { wx2 -= ii; wy2 -= jj; } } var wl = Math.hypot(wx2, wy2); if (wl > 1e-6) cs2 = Math.abs(dx * wx2 + dy * wy2) / wl; }
                  if (cs2 >= 0) { var th3 = Math.acos(Math.min(1, cs2)); an2 = AC.shDiff + (1 - AC.shDiff) * Math.exp(-th3 * th3 / (2 * AC.shSig * AC.shSig)); }
                }
                if (spk && AC.shRough > 0) an2 *= 1 - AC.shRough + AC.shRough * (ref && frame ? speckleE((frame.O[0] + frame.u[0] * X + frame.b[0] * Y - ref.O[0]) * 0.83, (frame.O[1] + frame.u[1] * X + frame.b[1] * Y - ref.O[1]) * 0.83, (frame.O[2] + frame.u[2] * X + frame.b[2] * Y - ref.O[2]) * 0.83, seed + 7) : speckleE(X / 1.2, Y / 1.2, 0, seed + 7));   // a sheath is not a mirror: its echo is grainy along its length (1.2 mm cells fixed in the body)
                var sp2 = T * T * Rs * an2;
                P[k * nL + L] += sp2; nStats.sheath++;
                T *= (1 - Rs); Tg *= (1 - Rs); lastSh = s;
              }
            }
            prevQ = qn; prevQc = cls;
          }
        }
        if (cls !== GEL) {
          var bsl = dead ? 0 : AC.bs[cls] * sfr;
          if (bsl > 0) {
            var m = 1;
            if (AC.aOn[cls] || (tex && AC.tex[cls])) {
              var axs = null, arc = null;
              if (sid && pix >= 0) { var q = sid[pix]; if (q < 65534) { if (q !== lastSid) { lastSid = q; lastAxis = o.axisOf ? o.axisOf(q) : null; lastArch = o.archOf ? o.archOf(q) : null; } axs = lastAxis; arc = lastArch; } }
              if ((axs && axs.elong >= (AC.aMin[cls] || 2.5)) || arc) {               // Q289: a muscle with architecture data is textured even when its mesh is not elongated (deltoid)
                /* Q407: the local fibre direction FIRST (a muscle with architecture data: its pennate fibre at this point, fibreAt), so that the
                   anisotropy below is taken against the fibres themselves and not against the mesh's long axis (they differ by the pennation
                   angle). No architecture row: the mesh's long axis (rule: line of the muscle / tendon centreline). */
                var wx = 0, wy = 0, wz = 0, a = axs ? axs.a : arc.a;
                if (frame) { wx = frame.O[0] + frame.u[0] * X + frame.b[0] * Y; wy = frame.O[1] + frame.u[1] * X + frame.b[1] * Y; wz = frame.O[2] + frame.u[2] * X + frame.b[2] * Y; }
                if (arc && AC.tex[cls] === 1 && frame) { a = fibreAt(arc, wx, wy, wz); if (tex) { if (arc._sep > 0.01) { m *= 1 + arc.gain * arc._sep; nStats.sepSamples++; } nStats.archSamples++; } }   // Q289: the local fibre direction (pennation) + documented septa
                if (AC.aOn[cls] && bd && a) { var ca = Math.abs(dot(bd, a)), dev = Math.asin(Math.min(1, ca)), qq = dev / AC.aTh[cls]; m *= AC.aFl[cls] + (1 - AC.aFl[cls]) * Math.exp(-qq * qq); nStats.anisoSamples = (nStats.anisoSamples || 0) + 1; }
                if (tex && AC.tex[cls] && frame) {
                  var e1 = Math.abs(a[1]) < 0.9 ? unit(cross(a, [0, 1, 0])) : unit(cross(a, [1, 0, 0])), e2 = cross(a, e1);
                  var tp1 = AC.tex[cls] === 2 ? tp.tendon : AC.tex[cls] === 3 ? tp.nerve : tp.muscle;        // Q317: 3 = nerve, on the muscle's cell/boundary construction
                  var cell = AC.tex[cls] === 2 ? tp1.fib_mm * 5 : tp1.cell_mm, lw = AC.tex[cls] === 2 ? tp1.fib_mm * 0.5 : tp1.line_mm;
                  /* Q407: a septum thinner than the beam-line sample is drawn at the sample-limited width with its echo ENERGY kept (gain x width),
                     not widened to the table's display width: line_phys_mm (0 = thinner than any sample) -> width max(phys, 1.5 ds), gain x lw / width */
                  var lwD = tp1.line_phys_mm != null ? Math.min(lw, Math.max(tp1.line_phys_mm, 1.5 * ds)) : lw, kE = lw / lwD;
                  worley((wx * e1[0] + wy * e1[1] + wz * e1[2]) / cell, (wx * e2[0] + wy * e2[1] + wz * e2[2]) / cell, 5);
                  var dd = (WF2 - WF1) * cell / lwD, wg = Math.exp(-dd * dd);
                  if (tp1.wall_keep != null) { var kw = (WW - (1 - tp1.wall_keep)) / tp1.wall_keep; wg *= kw <= 0 ? tp1.wall_faint : tp1.wall_faint + (1 - tp1.wall_faint) * kw; }   // Q383: not every septum is equally thick: a share of the walls (wall_keep) carries the bright lines, the rest stays faint
                  if (wg > 0.02 && tp1.wall_sigma_deg && bd) {                       // Q383: a septum is a sheet, a specular reflector: bright where the beam meets it square, faint where it runs along the beam
                    var nl2 = Math.hypot(WNX, WNY) || 1, nx2 = WNX / nl2, ny2 = WNY / nl2, cw = Math.abs(bd[0] * (e1[0] * nx2 + e2[0] * ny2) + bd[1] * (e1[1] * nx2 + e2[1] * ny2) + bd[2] * (e1[2] * nx2 + e2[2] * ny2));
                    var tw = Math.acos(cw > 1 ? 1 : cw), sw = tp1.wall_sigma_deg * DEG; wg *= tp1.wall_diffuse + (1 - tp1.wall_diffuse) * Math.exp(-tw * tw / (2 * sw * sw));
                  }
                  m *= (tp1.base || 1) * (1 + tp1.gain * kE * wg); nStats.texSamples++;
                }
              }
            }
            if (tex && AC.tex[cls] === 4 && frame && tp.fat) {                       // Q383: subcutaneous / interstitial fat: dark lobules between thin bright septa that lie mostly along the skin
              var tf = tp.fat, fx3 = frame.O[0] + frame.u[0] * X + frame.b[0] * Y, fy3 = frame.O[1] + frame.u[1] * X + frame.b[1] * Y, fz3 = frame.O[2] + frame.u[2] * X + frame.b[2] * Y;
              worley3((fx3 * fT1[0] + fy3 * fT1[1] + fz3 * fT1[2]) / tf.cell_mm, (fx3 * fT2[0] + fy3 * fT2[1] + fz3 * fT2[2]) / tf.cell_mm, (fx3 * fN[0] + fy3 * fN[1] + fz3 * fN[2]) / tf.thick_mm, 11);
              var d1 = WNX / tf.cell_mm, d2 = WNY / tf.cell_mm, d3 = WNZ / tf.thick_mm, dl = Math.hypot(d1, d2, d3) || 1, lwF = tf.line_phys_mm != null ? Math.min(tf.line_mm, Math.max(tf.line_phys_mm, 1.5 * ds)) : tf.line_mm, ddf = (WF2 - WF1) / (2 * dl * lwF), wf = Math.exp(-ddf * ddf);   // distance to the wall in mm / line width
              if (wf > 0.02 && bd) {
                var cf = Math.abs(bd[0] * (fT1[0] * d1 + fT2[0] * d2 + fN[0] * d3) + bd[1] * (fT1[1] * d1 + fT2[1] * d2 + fN[1] * d3) + bd[2] * (fT1[2] * d1 + fT2[2] * d2 + fN[2] * d3)) / dl;
                var tf2 = Math.acos(cf > 1 ? 1 : cf), sf = tf.wall_sigma_deg * DEG; wf *= tf.wall_diffuse + (1 - tf.wall_diffuse) * Math.exp(-tf2 * tf2 / (2 * sf * sf));
              }
              m *= 1 + tf.gain * (tf.line_mm / lwF) * wf; nStats.fatSamples++;
            }
            var sc = AC.speck[cls];
            if (spk && sc > 0.01) {
              if (ref && frame) {                                              // Q246: the speckle lattice is fixed in the body (reference frame of the star / sweep), so a tilted, slid or swept plane meets the same grain
                var qx = frame.O[0] + frame.u[0] * X + frame.b[0] * Y - ref.O[0], qy = frame.O[1] + frame.u[1] * X + frame.b[1] * Y - ref.O[1], qz = frame.O[2] + frame.u[2] * X + frame.b[2] * Y - ref.O[2];
                var rx = qx * ref.u[0] + qy * ref.u[1] + qz * ref.u[2], ry = qx * ref.b[0] + qy * ref.b[1] + qz * ref.b[2], rz = qx * ref.e[0] + qy * ref.e[1] + qz * ref.e[2];
                m *= 1 - sc + sc * speckleE(rx / latCellAt(ry), ry / cellAx, rz / cellZ, seed);
              } else m *= 1 - sc + sc * speckleE(X / latCell[k], Y / cellAx, (elev + (frame && frame.zoff || 0)) / cellZ, seed);
            }
            P[k * nL + L] += bsl * T * T * m;
          }
          if (cls !== NID) { anat = cls; if (AC.alpha[cls] >= shadeA) shaded = true; }
          if (!shaded && body) { tgSum[k] += Math.log(Tg); tgN[k]++; }
          prevSfr = sfr;
          if (sfr < 1) { T *= Math.pow(attStep[cls], sfr); Tg *= Math.pow(attStep[anat === GEL ? cls : anat], sfr); } else { T *= attStep[cls]; Tg *= attStep[anat === GEL ? cls : anat]; }
          if (T < 1e-13) { if (!viaI || shaded) break; dead = true; }
        }
      }
      if (firstRev > 0) reverb.push(L, firstRev, revVal);
    }
    if (o.tgcOf && o.tgcOf.A) {                                              // a zoom window: the gain curve of its full frame
      var tO = o.tgcOf; for (k = 0; k < nS; k++) { var kq = k * ds / tO.ds, k0q = Math.min(tO.A.length - 1, Math.floor(kq)), k1q = Math.min(tO.A.length - 1, k0q + 1); tgA[k] = tO.A[k0q] + (tO.A[k1q] - tO.A[k0q]) * (kq - k0q); }
    } else if (tgcAuto) {
      var need = Math.max(3, Math.round(nL * (TG.min_lines_frac || 0.06))), lastA = 0, slope = 2 * tgcRef * f * ds / 10, raw = new Float32Array(nS);
      for (k = 0; k < nS; k++) { if (tgN[k] >= need) lastA = Math.max(lastA, -8.685889638 * tgSum[k] / tgN[k]); else if (k > 0) lastA += slope; raw[k] = lastA; }   // -20 log10(T): the two-way loss; never falling
      var rS = Math.max(1, Math.round((TG.smooth_mm || 3) / ds)), accS = 0, cntS = 0, kmax = TG.max_db || 90;
      for (k = 0; k < nS; k++) {                                              // box smoothing (the gain is a slow curve, like the TGC sliders)
        accS = 0; cntS = 0; for (i = Math.max(0, k - rS); i <= Math.min(nS - 1, k + rS); i++) { accS += raw[i]; cntS++; }
        tgA[k] = Math.min(kmax, accS / cntS);
      }
    }
    for (k = 0; k < nS; k++) { Gt[k] = Math.pow(10, (tgA[k] + (o.tgcDb || 0) * (k * ds / depth)) / 10); var rb0 = k * nL, gk = Gt[k]; for (L = 0; L < nL; L++) P[rb0 + L] *= gk; }
    if (reverb.length) {
      var lv = AC.art.reverb.levels_db;
      for (i = 0; i < reverb.length; i += 3) {
        for (var mm = 2; mm <= 3; mm++) {
          var km = reverb[i + 1] * mm; if (km >= nS - 1) break;
          var amp = reverb[i + 2] * Math.pow(10, lv[mm - 2] / 10) * Gt[km];   // (the first echo was stored before the gain)
          P[km * nL + reverb[i]] += amp; P[(km + 1) * nL + reverb[i]] += amp * 0.5;
        }
      }
    }
    /* resolution: axial smoothing (rows) then lateral smoothing with the beam width at each depth */
    /* Q291: kernel half-widths reach ~2.5 sigma up to 16 (axial) / 28 (lateral) samples, so a 1-2 MHz pulse or beam is not cut to a narrower
     * box (the old caps 6 / 14 are not reached by an axial kernel above 3 MHz); at 18 MHz the axial pulse (0.11 mm) is below one sample and its pass is skipped. */
    var sa = axFw / 2.355 / ds;
    if (sa > 0.45) {
      var ra = Math.min(pl.capA || 16, Math.ceil(sa * 2.5)), ka = new Float32Array(2 * ra + 1), ss = 0, tmpR = new Float32Array(nL);
      for (i = -ra; i <= ra; i++) { ka[i + ra] = Math.exp(-i * i / (2 * sa * sa)); ss += ka[i + ra]; }
      for (i = 0; i < ka.length; i++) ka[i] /= ss;
      var Q = new Float32Array(P.length);
      for (k = 0; k < nS; k++) for (i = -ra; i <= ra; i++) { var kk = k + i; if (kk < 0 || kk >= nS) continue; var wgt = ka[i + ra], ob = k * nL, ib = kk * nL; for (L = 0; L < nL; L++) Q[ob + L] += wgt * P[ib + L]; }
      P = Q;
    }
    var rowT = new Float32Array(nL);
    for (k = 0; k < nS; k += 1) {
      var sdep = k * ds, dxl = g.type === "linear" ? g.w / nLt : 2 * g.alpha * (g.R + sdep) / nLt, sl = latFw(sdep) / 2.355 / Math.max(dxl, 1e-3);
      if (sl < 0.45) continue;
      var rl = Math.min(pl.capL || 28, Math.ceil(sl * 2.5)), kl = new Float32Array(2 * rl + 1), sk = 0, rb = k * nL;
      for (i = -rl; i <= rl; i++) { kl[i + rl] = Math.exp(-i * i / (2 * sl * sl)); sk += kl[i + rl]; }
      for (i = 0; i < kl.length; i++) kl[i] /= sk;
      for (L = 0; L < nL; L++) { var acc = 0, wsum = 0; for (i = -rl; i <= rl; i++) { var l2 = L + i; if (l2 < 0 || l2 >= nL) continue; acc += kl[i + rl] * P[rb + l2]; wsum += kl[i + rl]; } rowT[L] = acc / wsum; }
      for (L = 0; L < nL; L++) P[rb + L] = rowT[L];
    }
    /* scan conversion to the output window + dB re liver */
    var Wo = pl.Wo, Ho = pl.Ho, db = new Float32Array(Wo * Ho), bs0 = GL.bs0, ox, oy, R0 = g.R, linear = g.type === "linear";
    var nzF = Math.pow(10, GL.noise_floor_db / 10) * bs0, nseed = seed * 7 + 3;
    for (oy = 0; oy < Ho; oy++) {
      var Yo = pl.yo0 + (oy + 0.5) * px - ysk;
      for (ox = 0; ox < Wo; ox++) {
        var Xo = pl.xo0 + (ox + 0.5) * px, fl, sr;
        if (linear) { fl = (Xo + g.w / 2) / g.w * nLt - 0.5 - Lo; sr = Yo; }
        else { var ddx = Xo, ddy = Yo + R0, r = Math.hypot(ddx, ddy), th2 = Math.atan2(ddx, ddy); fl = (th2 + g.alpha) / (2 * g.alpha) * nLt - 0.5 - Lo; sr = r - R0; }
        var idx = oy * Wo + ox;
        if (fl < -0.5 || fl > nL - 0.5 || sr < 0 || sr > depth || (sr < 0.01 && !contact)) { db[idx] = -200; continue; }
        var kf = sr / ds, k0 = Math.min(nS - 2, Math.floor(kf)), tk = kf - k0, l0 = Math.max(0, Math.min(nL - 2, Math.floor(fl))), tl = Math.min(1, Math.max(0, fl - l0));
        var b0 = k0 * nL + l0, v = (P[b0] * (1 - tl) + P[b0 + 1] * tl) * (1 - tk) + (P[b0 + nL] * (1 - tl) + P[b0 + nL + 1] * tl) * tk;
        if (o.noise) {
          var hh, u1;
          if (ref && frame) {                                                // Q246: system noise is seeded by the position in the body (cell = one output pixel), not by the screen pixel
            var wy = Yo + ysk, qx2 = frame.O[0] + frame.u[0] * Xo + frame.b[0] * wy - ref.O[0], qy2 = frame.O[1] + frame.u[1] * Xo + frame.b[1] * wy - ref.O[1], qz2 = frame.O[2] + frame.u[2] * Xo + frame.b[2] * wy - ref.O[2];
            var nc = Math.max(px, 0.25);
            hh = hash3(Math.floor((qx2 * ref.u[0] + qy2 * ref.u[1] + qz2 * ref.u[2]) / nc), Math.floor((qx2 * ref.b[0] + qy2 * ref.b[1] + qz2 * ref.b[2]) / nc), Math.floor((qx2 * ref.e[0] + qy2 * ref.e[1] + qz2 * ref.e[2]) / nc), nseed);
          } else hh = hash3(ox, oy, 91, nseed);
          u1 = ((hh >>> 8) + 0.5) / 16777216; v += nzF * -Math.log(u1);
        }
        db[idx] = v > 1e-30 ? 4.342945 * Math.log(v / bs0) : -200;
      }
    }
    return {db: db, Wo: Wo, Ho: Ho, W: W, H: H, ysk: ysk, contact: contact, nL: nL, nS: nS, ms: Date.now() - t0, stats: nStats, latFw: latFw, axFw: axFw, tgc: {ds: ds, A: tgA, auto: tgcAuto}};
  }
  /* display mapping: dB re liver -> 0..255 (gain in dB, dynamic range, liver level at displayRef of the range) */
  function toGray(db, ref, gainDb, drDb) {
    var out = new Uint8ClampedArray(db.length), lo = -ref * drDb - gainDb, sc = 255 / drDb, i;
    for (i = 0; i < db.length; i++) out[i] = (db[i] - lo) * sc;
    return out;
  }

  /* ---- skin: nearest ray hit and smoothed normal -------------------------------------------------------
   * geo: the imaging geometry package (pos, idx global, tStart, bbox, skinList); keep(point)->bool optional (cut plane) */
  function rayBox(o, d, bb, tmax) {
    var t0 = 0, t1 = tmax, a;
    for (a = 0; a < 3; a++) {
      var inv = 1 / (d[a] || 1e-30), ta = (bb[a] - o[a]) * inv, tb = (bb[a + 3] - o[a]) * inv;
      if (ta > tb) { var q = ta; ta = tb; tb = q; }
      if (ta > t0) t0 = ta; if (tb < t1) t1 = tb; if (t0 > t1) return false;
    }
    return true;
  }
  function skinHit(geo, o, d, keep) {
    var best = null, pos = geo.pos, idx = geo.idx, si, t;
    for (si = 0; si < geo.skinList.length; si++) {
      var st = geo.skinList[si], bb = [geo.bbox[st * 6], geo.bbox[st * 6 + 1], geo.bbox[st * 6 + 2], geo.bbox[st * 6 + 3], geo.bbox[st * 6 + 4], geo.bbox[st * 6 + 5]];
      if (!rayBox(o, d, bb, best ? best.t : 1e9)) continue;
      for (t = geo.tStart[st]; t < geo.tStart[st + 1]; t++) {
        var a = idx[3 * t] * 3, b = idx[3 * t + 1] * 3, c = idx[3 * t + 2] * 3;
        var e1x = pos[b] - pos[a], e1y = pos[b + 1] - pos[a + 1], e1z = pos[b + 2] - pos[a + 2], e2x = pos[c] - pos[a], e2y = pos[c + 1] - pos[a + 1], e2z = pos[c + 2] - pos[a + 2];
        var px_ = d[1] * e2z - d[2] * e2y, py_ = d[2] * e2x - d[0] * e2z, pz_ = d[0] * e2y - d[1] * e2x, det = e1x * px_ + e1y * py_ + e1z * pz_;
        if (Math.abs(det) < 1e-12) continue;
        var inv = 1 / det, tx = o[0] - pos[a], ty = o[1] - pos[a + 1], tz = o[2] - pos[a + 2], u = (tx * px_ + ty * py_ + tz * pz_) * inv;
        if (u < 0 || u > 1) continue;
        var qx = ty * e1z - tz * e1y, qy = tz * e1x - tx * e1z, qz = tx * e1y - ty * e1x, v = (d[0] * qx + d[1] * qy + d[2] * qz) * inv;
        if (v < 0 || u + v > 1) continue;
        var tt = (e2x * qx + e2y * qy + e2z * qz) * inv;
        if (tt <= 1e-6 || (best && tt >= best.t)) continue;
        var pt = [o[0] + d[0] * tt, o[1] + d[1] * tt, o[2] + d[2] * tt];
        if (keep && !keep(pt)) continue;
        best = {t: tt, point: pt, tri: t, struct: st};
      }
    }
    return best;
  }
  /* area-weighted average of the skin triangle normals within `radius` mm of P (linear fall-off), oriented like the hit triangle (= towards the viewer) */
  function triNormal(geo, t) {
    var pos = geo.pos, idx = geo.idx, a = idx[3 * t] * 3, b = idx[3 * t + 1] * 3, c = idx[3 * t + 2] * 3;
    return cross([pos[b] - pos[a], pos[b + 1] - pos[a + 1], pos[b + 2] - pos[a + 2]], [pos[c] - pos[a], pos[c + 1] - pos[a + 1], pos[c + 2] - pos[a + 2]]);
  }
  function smoothNormal(geo, P, radius, refN, nearStruct) {
    var pos = geo.pos, idx = geo.idx, acc = [0, 0, 0], si, t, wsum = 0, ref = refN ? unit(refN) : null;
    for (si = 0; si < geo.skinList.length; si++) {
      var st = geo.skinList[si], bi = st * 6;
      if (P[0] < geo.bbox[bi] - radius || P[0] > geo.bbox[bi + 3] + radius || P[1] < geo.bbox[bi + 1] - radius || P[1] > geo.bbox[bi + 4] + radius || P[2] < geo.bbox[bi + 2] - radius || P[2] > geo.bbox[bi + 5] + radius) continue;
      for (t = geo.tStart[st]; t < geo.tStart[st + 1]; t++) {
        var a = idx[3 * t] * 3, b = idx[3 * t + 1] * 3, c = idx[3 * t + 2] * 3;
        var cx = (pos[a] + pos[b] + pos[c]) / 3 - P[0]; if (cx > radius || cx < -radius) continue;
        var cy = (pos[a + 1] + pos[b + 1] + pos[c + 1]) / 3 - P[1]; if (cy > radius || cy < -radius) continue;
        var cz = (pos[a + 2] + pos[b + 2] + pos[c + 2]) / 3 - P[2], dd = Math.hypot(cx, cy, cz); if (dd > radius) continue;
        var n = triNormal(geo, t);
        if (!ref) ref = unit(n);
        var w = 1 - dd / radius; if (dot(n, ref) < 0) n = [-n[0], -n[1], -n[2]];
        acc[0] += n[0] * w; acc[1] += n[1] * w; acc[2] += n[2] * w; wsum += w;
      }
    }
    return wsum > 0 && len(acc) > 1e-9 ? unit(acc) : (ref || [0, 0, 1]);
  }

  /* ---- PCA axis of a structure's vertices ---- */
  function pcaAxis(pos, v0, v1) {
    var nv = v1 - v0, step = Math.max(1, Math.floor(nv / 800)), k, cx = 0, cy = 0, cz = 0, m = 0;
    for (k = v0; k < v1; k += step) { cx += pos[3 * k]; cy += pos[3 * k + 1]; cz += pos[3 * k + 2]; m++; }
    if (m < 4) return null;
    cx /= m; cy /= m; cz /= m;
    var xx = 0, xy = 0, xz = 0, yy = 0, yz = 0, zz = 0;
    for (k = v0; k < v1; k += step) { var dx = pos[3 * k] - cx, dy = pos[3 * k + 1] - cy, dz = pos[3 * k + 2] - cz; xx += dx * dx; xy += dx * dy; xz += dx * dz; yy += dy * dy; yz += dy * dz; zz += dz * dz; }
    var a = [0.3, 1, 0.2], it, l;
    for (it = 0; it < 40; it++) {
      var nx = xx * a[0] + xy * a[1] + xz * a[2], ny = xy * a[0] + yy * a[1] + yz * a[2], nz = xz * a[0] + yz * a[1] + zz * a[2];
      l = Math.hypot(nx, ny, nz) || 1; a = [nx / l, ny / l, nz / l];
    }
    var lam1 = (xx * a[0] * a[0] + yy * a[1] * a[1] + zz * a[2] * a[2] + 2 * (xy * a[0] * a[1] + xz * a[0] * a[2] + yz * a[1] * a[2])) / m;
    var tr = (xx + yy + zz) / m, rest = Math.max(1e-9, (tr - lam1) / 2);
    return {a: a, c: [cx, cy, cz], elong: lam1 / rest};
  }
  /* "follow the organ": the rotation about N (given tilt) that puts the sweep direction e' closest to the organ axis; returns rotDeg and the sign */
  function followRotation(N, ref, tiltDeg, dirDeg, axis) {
    var best = null, r;
    for (r = 0; r < 360; r += 1) {
      var fr = probeFrame(N, ref, r, tiltDeg, dirDeg), c = Math.abs(dot(fr.e, axis));
      if (!best || c > best.c) best = {c: c, rot: r, sign: dot(fr.e, axis) >= 0 ? 1 : -1};
    }
    return best;
  }

  /* ---- Q289: muscle architecture -----------------------------------------------------------------------------
   * The frame is the muscle mesh's OWN three principal axes (a = long axis / line of action, w = width, t = thickness, from the
   * vertex covariance); the pennation angle is the cited value of ultrasound_tissues.json "architecture"; documented septa are
   * sheets placed in that frame by the stated rule. fibreAt() gives the local fibre direction and the septum weight at a point. */
  function eigSym3(m) {                                                    // Jacobi rotations on a symmetric 3x3 -> eigenpairs, largest first
    var A = [m[0].slice(), m[1].slice(), m[2].slice()], V = [[1, 0, 0], [0, 1, 0], [0, 0, 1]], it, p, q, r;
    for (it = 0; it < 30; it++) {
      p = 0; q = 1; if (Math.abs(A[0][2]) > Math.abs(A[p][q])) { p = 0; q = 2; } if (Math.abs(A[1][2]) > Math.abs(A[p][q])) { p = 1; q = 2; }
      if (Math.abs(A[p][q]) < 1e-12) break;
      var th = 0.5 * Math.atan2(2 * A[p][q], A[q][q] - A[p][p]), c = Math.cos(th), s = Math.sin(th);
      for (r = 0; r < 3; r++) { var arp = A[r][p], arq = A[r][q]; A[r][p] = c * arp - s * arq; A[r][q] = s * arp + c * arq; }
      for (r = 0; r < 3; r++) { var apr = A[p][r], aqr = A[q][r]; A[p][r] = c * apr - s * aqr; A[q][r] = s * apr + c * aqr; }
      for (r = 0; r < 3; r++) { var vrp = V[r][p], vrq = V[r][q]; V[r][p] = c * vrp - s * vrq; V[r][q] = s * vrp + c * vrq; }
    }
    return [0, 1, 2].map(function (k) { return {val: A[k][k], vec: unit([V[0][k], V[1][k], V[2][k]])}; }).sort(function (x, y) { return y.val - x.val; });
  }
  function pca3(pos, v0, v1) {
    var nv = v1 - v0, st = Math.max(1, Math.floor(nv / 4000)), k, c = [0, 0, 0], m = 0;
    for (k = v0; k < v1; k += st) { c[0] += pos[3 * k]; c[1] += pos[3 * k + 1]; c[2] += pos[3 * k + 2]; m++; }
    if (m < 6) return null;
    c = [c[0] / m, c[1] / m, c[2] / m];
    var C3 = [[0, 0, 0], [0, 0, 0], [0, 0, 0]], i, j;
    for (k = v0; k < v1; k += st) { var d = [pos[3 * k] - c[0], pos[3 * k + 1] - c[1], pos[3 * k + 2] - c[2]]; for (i = 0; i < 3; i++) for (j = 0; j < 3; j++) C3[i][j] += d[i] * d[j] / m; }
    var e = eigSym3(C3);
    return {c: c, a: e[0].vec, w: e[1].vec, t: e[2].vec, ev: e.map(function (x) { return x.val; }), step: st};
  }
  var KIND = {unipennate: 1, bipennate: 2, multipennate: 3, layered: 4};
  /* spec: one "architecture.muscles" row; o: {prox: a point nearer the proximal end, dirs: {anterior, medial, superior: unit vectors}, half, gain} */
  /* Q294: one bundle's own fibre axis -- from its origin side to its insertion side: the mean of the 15 % of its vertices furthest
     toward `ins` minus the mean of the 15 % furthest away (a fan-shaped muscle's bundles all converge on one insertion, so each
     bundle gets its own direction); no `ins` -> the subset's own principal axis. sel(k) picks the bundle's vertices. */
  function bundleAxis(pos, v0, v1, step, sel, ins, fallback, anc) {
    var P = [], k;
    for (k = v0; k < v1; k += step) if (!sel || sel(k)) P.push(k);
    if (P.length < 12) return fallback;
    if (anc && anc.i) {                                                     // placed markers: origin (else the bundle's own centroid) -> insertion
      var o0 = anc.o; if (!o0) { o0 = [0, 0, 0]; P.forEach(function (x) { o0[0] += pos[3 * x] / P.length; o0[1] += pos[3 * x + 1] / P.length; o0[2] += pos[3 * x + 2] / P.length; }); }
      var dd = sub(anc.i, o0); if (len(dd) > 5) return unit(dd);
    }
    if (ins) {
      P.sort(function (x, y) { return (pos[3 * x] * ins[0] + pos[3 * x + 1] * ins[1] + pos[3 * x + 2] * ins[2]) - (pos[3 * y] * ins[0] + pos[3 * y + 1] * ins[1] + pos[3 * y + 2] * ins[2]); });
      var n = Math.max(3, Math.round(P.length * 0.15)), lo = [0, 0, 0], hi = [0, 0, 0], q;
      for (q = 0; q < n; q++) { var a0 = P[q], b0 = P[P.length - 1 - q]; lo[0] += pos[3 * a0]; lo[1] += pos[3 * a0 + 1]; lo[2] += pos[3 * a0 + 2]; hi[0] += pos[3 * b0]; hi[1] += pos[3 * b0 + 1]; hi[2] += pos[3 * b0 + 2]; }
      var d = sub(hi, lo); return len(d) > 1e-6 ? unit(d) : fallback;
    }
    var c = [0, 0, 0]; P.forEach(function (x) { c[0] += pos[3 * x] / P.length; c[1] += pos[3 * x + 1] / P.length; c[2] += pos[3 * x + 2] / P.length; });
    var C3 = [[0, 0, 0], [0, 0, 0], [0, 0, 0]], i, j;
    P.forEach(function (x) { var e = [pos[3 * x] - c[0], pos[3 * x + 1] - c[1], pos[3 * x + 2] - c[2]]; for (i = 0; i < 3; i++) for (j = 0; j < 3; j++) C3[i][j] += e[i] * e[j]; });
    var v = eigSym3(C3)[0].vec; return dot(v, fallback) < 0 ? mul(v, -1) : v;
  }
  function tails(pos, v0, v1, step, sel, ins) {                            // mean of the 15 % of the (selected) vertices least / most toward ins
    var P = [], k; for (k = v0; k < v1; k += step) if (!sel || sel(k)) P.push(k);
    if (P.length < 12 || !ins) return null;
    P.sort(function (x, y) { return (pos[3 * x] * ins[0] + pos[3 * x + 1] * ins[1] + pos[3 * x + 2] * ins[2]) - (pos[3 * y] * ins[0] + pos[3 * y + 1] * ins[1] + pos[3 * y + 2] * ins[2]); });
    var n = Math.max(3, Math.round(P.length * 0.15)), lo = [0, 0, 0], hi = [0, 0, 0], q;
    for (q = 0; q < n; q++) { var a0 = P[q], b0 = P[P.length - 1 - q]; for (var c = 0; c < 3; c++) { lo[c] += pos[3 * a0 + c] / n; hi[c] += pos[3 * b0 + c] / n; } }
    return {lo: lo, hi: hi};
  }
  function frameAbout(a, w, t) {                                            // orthonormal (a, w', t') with w' as close to w as possible
    var w2 = sub(w, mul(a, dot(w, a))); if (len(w2) < 1e-3) w2 = sub(t, mul(a, dot(t, a)));
    w2 = unit(w2); return {a: a, w: w2, t: cross(a, w2)};
  }
  var OPP = {lateral: "medial", inferior: "superior", posterior: "anterior"};
  function dirOf(dirs, name) { if (!dirs || !name) return null; if (dirs[name]) return dirs[name]; var o = OPP[name]; return o && dirs[o] ? mul(dirs[o], -1) : null; }
  function bandP(spec, name) {                                              // a bundle's pennation: the size-weighted mean of the compartments its name matches
    var words = String(name).toLowerCase().replace(/[()]/g, " ").split(/\s+/).filter(function (x) { return x && x !== "part" && x !== "head" && x !== "and" && x !== "belly"; });
    var hit = (spec.c || []).filter(function (cp) { var n = String(cp[0]).toLowerCase(); return words.some(function (wd) { return n.indexOf(wd) >= 0; }); });
    var ws = 0, sp = 0; hit.forEach(function (cp) { var wt = Math.max(1, cp[2]); ws += wt; sp += cp[1] * wt; });
    return {p: (ws ? sp / ws : (spec.p || 0)), n: hit.length};
  }
  function archFrame(pos, v0, v1, spec, o) {
    var F = pca3(pos, v0, v1); if (!F) return null;
    var a = F.a, w = F.w, t = F.t, c = F.c, k, ext = function (ax) { var lo = 1e9, hi = -1e9; for (k = v0; k < v1; k += F.step) { var q = (pos[3 * k] - c[0]) * ax[0] + (pos[3 * k + 1] - c[1]) * ax[1] + (pos[3 * k + 2] - c[2]) * ax[2]; if (q < lo) lo = q; if (q > hi) hi = q; } return [lo, hi]; };
    var bun = o.bundle || null, pts = spec.parts || {};
    if (bun) {                                                              // Q294: a separate part mesh (Z: deltoid parts, pectoralis heads, the RF reflected head) = ONE bundle: its own origin-to-insertion axis
      var bi = dirOf(o.dirs, bun.ins || pts.ins), bAnc = o.anchor ? o.anchor(bun.name, !!bun.ins) : null, ba = bundleAxis(pos, v0, v1, F.step, null, bi, a, bAnc);
      var bf = frameAbout(dot(ba, a) < 0 ? mul(ba, -1) : ba, w, t); a = bf.a; w = bf.w; t = bf.t;
    }
    var la = ext(a);
    if (o.prox && Math.hypot(c[0] + a[0] * la[1] - o.prox[0], c[1] + a[1] * la[1] - o.prox[1], c[2] + a[2] * la[1] - o.prox[2]) < Math.hypot(c[0] + a[0] * la[0] - o.prox[0], c[1] + a[1] * la[0] - o.prox[1], c[2] + a[2] * la[0] - o.prox[2])) { a = mul(a, -1); la = [-la[1], -la[0]]; }
    var toward = function (ax, name) { var d = dirOf(o.dirs, name); return d && dot(ax, d) < 0 ? mul(ax, -1) : ax; };
    if (spec.parts && spec.parts.toward && (!spec.parts.axis || spec.parts.axis === "w")) w = toward(w, spec.parts.toward);
    (spec.septa || []).forEach(function (s) { if (s.toward) { if (s.normal === "t") t = toward(t, s.toward); else w = toward(w, s.toward); } });
    var lw = ext(w), lt = ext(t), kind = KIND[spec.t] || 0, p = (spec.p || 0) * DEG;
    if (bun && bun.p != null) p = bun.p * DEG;
    var ar = {a: a, w: w, t: t, c: c, la: la, lw: lw, lt: lt, kind: kind, p: p, p0: spec.p0 != null ? spec.p0 * DEG : null, p1: spec.p1 != null ? spec.p1 * DEG : null,
      half: o.half || 0.6, gain: o.gain || 6, sheets: [], bands: null, cOff: (lw[0] + lw[1]) / 2, _f: [0, 0, 0], _sep: 0, _band: -1, bundle: bun ? bun.name : null,
      src: bun ? (bAnc && bAnc.i ? (bAnc.o ? "origin and insertion markers" : "bundle centre to the insertion marker") : "rule: origin side to insertion side") : null};
    if (bun && bun.p != null) ar.p0 = ar.p1 = null;
    if (pts.bands && !o.noParts && !bun && pts.split !== "mesh") {
      /* Q294: the bundles of one mesh (the own pages' single deltoid / pectoralis major / trapezius): slabs along the band axis (a PCA
         axis "w" / "a" / "t", or a body direction such as "superior"), each with its OWN fibre axis (bundleAxis) and pennation */
      var bax = pts.axis === "a" ? a : pts.axis === "t" ? t : pts.axis === "w" || !pts.axis ? w : (dirOf(o.dirs, pts.axis) || w);
      if (pts.toward) { var tw = dirOf(o.dirs, pts.toward); if (tw && dot(bax, tw) < 0) bax = mul(bax, -1); }
      var lb = ext(bax), ins = dirOf(o.dirs, pts.ins), insW = tails(pos, v0, v1, F.step, null, ins);   // no insertion marker: the WHOLE muscle's insertion side is where its bundles converge
      ar.bax = bax; ar.lb = lb;
      ar.bands = pts.bands.map(function (b) {
        var bp = bandP(spec, b[2]), f0 = b[0], f1 = b[1];
        var sel = function (kk) { var q = ((pos[3 * kk] - c[0]) * bax[0] + (pos[3 * kk + 1] - c[1]) * bax[1] + (pos[3 * kk + 2] - c[2]) * bax[2] - lb[0]) / ((lb[1] - lb[0]) || 1); return q >= f0 && q <= f1; };
        var anc2 = o.anchor ? o.anchor(b[2]) : null, bIns = dirOf(o.dirs, b[3]) || ins;
        if (!(anc2 && anc2.i) && insW && bIns === ins) { var tl = tails(pos, v0, v1, F.step, sel, ins); if (tl) anc2 = {o: tl.lo, i: insW.hi, rule: true}; }
        var ba2 = bundleAxis(pos, v0, v1, F.step, sel, dirOf(o.dirs, b[3]) || ins, a, anc2), fr2 = frameAbout(dot(ba2, a) < 0 ? mul(ba2, -1) : ba2, w, t);
        return {f0: f0, f1: f1, name: b[2], p: bp.p * DEG, n: bp.n, a: fr2.a, w: fr2.w, t: fr2.t, src: anc2 && anc2.rule ? "rule: the bundle's origin side to the muscle's insertion side" : anc2 && anc2.i ? (anc2.o ? "origin and insertion markers" : "bundle centre to the insertion marker") : "rule: origin side to insertion side"};
      });
    }
    (spec.septa || []).forEach(function (s) {
      var axn = s.normal === "t" ? "t" : "w", L = axn === "t" ? lt : lw, cnt = s.count || 1, j;
      for (j = 0; j < cnt; j++) {
        var fr = s.count ? (j + 1) / (cnt + 1) : (s.at != null ? s.at : 0.5), span = s.span_alternate ? s.span_alternate[j % 2] : (s.span || [0, 1]);
        ar.sheets.push({ax: axn, off: L[0] + fr * (L[1] - L[0]), s0: span[0], s1: span[1], id: s.id, name: s.name});
      }
    });
    if (kind === 2 && ar.sheets.length && ar.sheets[0].ax === "w") ar.cOff = ar.sheets[0].off;
    ar.mOffs = ar.sheets.filter(function (s) { return s.ax === "w"; }).map(function (s) { return s.off; }).sort(function (x, y) { return x - y; });
    return ar;
  }
  function fibreAt(ar, x, y, z) {
    var dx = x - ar.c[0], dy = y - ar.c[1], dz = z - ar.c[2], a = ar.a, w = ar.w, t = ar.t;
    var da = dx * a[0] + dy * a[1] + dz * a[2], dw = dx * w[0] + dy * w[1] + dz * w[2], dt = dx * t[0] + dy * t[1] + dz * t[2];
    var ua = (da - ar.la[0]) / ((ar.la[1] - ar.la[0]) || 1); ua = ua < 0 ? 0 : ua > 1 ? 1 : ua;
    var th = ar.p0 != null ? ar.p0 + (ar.p1 - ar.p0) * ua : ar.p, i, sep = 0;
    ar._band = -1;
    if (ar.bands) {                                                        // Q294: the bundle the point lies in -> its own pennation AND its own fibre axis
      var bx = ar.bax || w, fw = ((dx * bx[0] + dy * bx[1] + dz * bx[2]) - (ar.lb || ar.lw)[0]) / (((ar.lb || ar.lw)[1] - (ar.lb || ar.lw)[0]) || 1);
      for (i = 0; i < ar.bands.length; i++) if (fw >= ar.bands[i].f0 && fw <= ar.bands[i].f1) { th = ar.bands[i].p; ar._band = i; if (ar.bands[i].a) { a = ar.bands[i].a; w = ar.bands[i].w; t = ar.bands[i].t; } break; }
    }
    for (i = 0; i < ar.sheets.length; i++) {
      var s = ar.sheets[i]; if (ua < s.s0 || ua > s.s1) continue;
      var q = ((s.ax === "t" ? dt : dw) - s.off) / ar.half, g = Math.exp(-q * q); if (g > sep) sep = g;
    }
    var ca = Math.cos(th), sa = Math.sin(th), sg = 1, ox = w;
    if (ar.kind === 1) ox = t;
    else if (ar.kind === 2) sg = dw - ar.cOff >= 0 ? -1 : 1;                              // converge distally on the central sheet
    else if (ar.kind === 3) { var j = 0; if (ar.mOffs.length) { while (j < ar.mOffs.length && ar.mOffs[j] < dw) j++; } else j = dw >= ar.cOff ? 1 : 0; sg = j % 2 ? 1 : -1; }
    else if (ar.kind === 4) { ox = t; var off4 = ar.sheets.length ? ar.sheets[0].off : (ar.lt[0] + ar.lt[1]) / 2; sg = dt - off4 >= 0 ? 1 : -1; }
    else { ca = 1; sa = 0; }
    var f = ar._f; f[0] = a[0] * ca + ox[0] * sa * sg; f[1] = a[1] * ca + ox[1] * sa * sg; f[2] = a[2] * ca + ox[2] * sa * sg;
    ar._sep = sep;
    return f;
  }

  /* ---- Q253: probe-frequency / depth mismatch check -----------------------------------------------------
   * Honest heuristic, not a clinical rule. Two independent checks, both grounded in numbers this tool already
   * uses elsewhere (never invented here):
   *   (a) low frequency on a shallow/small target: axial & lateral resolution both scale with wavelength
   *       (this tool's own info panel: "axial ~ 1.25 wavelengths; lateral = 1.2 lambda F/D"), so a <=5 MHz
   *       probe on a <=3 cm target (hand / wrist / foot / tendon scale) will be coarse.
   *   (b) high frequency too deep: round-trip attenuation loss_dB = 2 x alphaRef x freq x depthCm, using
   *       alphaRef = ultrasound_tissues.json global.tgc_alpha_ref_db_cm_mhz (the SAME nominal soft-tissue
   *       attenuation this tool's own time-gain-compensation already assumes, 0.6 dB/cm/MHz, cited there as
   *       "scanners use 0.5-0.7"). Above ~90 dB round trip the far field sits below any realistic gain + the
   *       default 60 dB display range, so it will read as very dark / unreadable. */
  function probeMismatch(freq, depthCm, alphaRef) {
    var ar = alphaRef > 0 ? alphaRef : 0.6;
    if (freq <= 5 && depthCm <= 3) {
      return {kind: "shallow_lowfreq", text: freq + " MHz on a " + depthCm + " cm-deep target: a low-frequency probe gives coarse resolution here (wavelength ∝ 1/f) — prefer a 10–18 MHz linear probe for hand / wrist / foot / tendon."};
    }
    var loss = 2 * ar * freq * depthCm;
    if (loss > 90) {                                                     // Q291: up to 18 MHz -- the same 90 dB limit gives the highest frequency that still reaches this depth
      var fMax = Math.floor(90 / (2 * ar * depthCm));
      return {kind: "deep_highfreq", loss: loss, fMax: fMax, text: freq + " MHz to " + depthCm + " cm: round-trip attenuation ≈ " + Math.round(loss) + " dB (" + ar + " dB/cm/MHz, this tool's own TGC reference) — the far field will be very dark — " +
        (fMax >= 6 ? "≤ " + fMax + " MHz keeps it under 90 dB." : "prefer a 1–5 MHz convex / sector probe for deep / abdominal targets.")};
    }
    return null;
  }

  /* ---- Q291: whole-MHz frequency range (1-18) and each probe's TYPICAL band as a soft hint, never a clamp ---------------------------- */
  function freqRange(US) {
    var r = US && US.freq_range_mhz, lo = r && r.min > 0 ? r.min : 1, hi = r && r.max >= lo ? r.max : 18, st = r && r.step > 0 ? r.step : 1;
    return {min: lo, max: hi, step: st, clamp: function (f) { f = Math.round((+f - lo) / st) * st + lo; return isFinite(f) ? Math.max(lo, Math.min(hi, f)) : lo; }};
  }
  function freqBandNote(freq, probeKey, US) {
    var p = US && US.probes && US.probes[probeKey], b = p && p.freq_band_mhz;
    if (!b) return null;
    var name = {linear: "linear", convex: "convex", sector: "sector"}[probeKey] || probeKey;
    if (freq >= b[0] && freq <= b[1]) return {inBand: true, band: b, text: "typical " + name + " band " + b[0] + "–" + b[1] + " MHz", he: "טווח אופייני \u2066" + b[0] + "–" + b[1] + " MHz\u2069"};
    return {inBand: false, band: b, text: freq + " MHz is outside the typical " + name + " band (" + b[0] + "–" + b[1] + " MHz) — still simulated", he: "מחוץ לטווח האופייני למתמר (\u2066" + b[0] + "–" + b[1] + " MHz\u2069) – עדיין מדומה"};
  }

  var LIB = {VERSION: VERSION, freqRange: freqRange, freqBandNote: freqBandNote, probeFrame: probeFrame, REF: REF, starTilts: starTilts, sweepOffsets: sweepOffsets, matrixDims: matrixDims, fanGeom: fanGeom, lineStart: lineStart,
    planRaster: planRaster, zoomPlan: zoomPlan, compileAcoustics: compileAcoustics, simulate: simulate, hash3: hash3, toGray: toGray, skinHit: skinHit, smoothNormal: smoothNormal, pcaAxis: pcaAxis,
    followRotation: followRotation, angleDeg: angleDeg, pca3: pca3, archFrame: archFrame, fibreAt: fibreAt, bandP: bandP, bundleAxis: bundleAxis, speckleE: speckleE, dot: dot, cross: cross, unit: unit, rodrigues: rodrigues, STAR_NAMES: STAR_NAMES, probeMismatch: probeMismatch};
  G.NMSKUltrasoundLib = LIB;
  if (typeof document === "undefined") return;

  /* ========================================================================================================
   * 2. ENGINE + UI (browser only)
   * ====================================================================================================== */
  var SCRIPT_BASE = (function () {
    try { var cs = document.currentScript; if (cs && cs.src) return cs.src.replace(/[^\/]*$/, ""); } catch (e) {}
    return "";
  })();
  var BADGE = "Simulated from meshes – not an ultrasound";
  var FS_MARK = "סימולציה מהמשים – לא סריקה";                               // Q289: the tiny in-image watermark of the clean full-screen CINE view

  var CODE_SRC = (function () { try { var cs = document.currentScript; return cs && cs.src ? "file" : "inline"; } catch (e) { return "inline"; } })();   // Q239
  function attachUltrasound(api, sh) {
    var tableSrc = "", usErr = null;
    var US = null, AC = null, C = null, T = null, geo = null, loadErr = null, loadPromise = null;
    var S = {
      open: false, mode: "star", probe: "linear", widths: {linear: 44, convex: 65, sector: 22}, freq: 10, depthCm: 5, gain: 0, tgc: 0, focusCm: 2.5, dr: 60,
      refKey: "long", rot: 0, tilt: 15, mTilt: 0, mTiltDir: 0, n: 6, spacing: 10, byTotal: false, total: 50, centered: false, sign: 1, follow: false, followSid: -1, followName: "",
      speckle: true, textures: true, reverb: true, noise: false, hidden: false, P: null, N: null, sel: 0, view: "matrix", lay: "auto", tab: "image", placing: false,
      cine: false, fps: 3, cineMode: "step", sec: "probe", pick3d: false, seed: 11,
      /* Q267 (4): "US diagnostic" preset -- suspected-pathology pick-list (collapses Controls, defaults CINE to
         continuous for THIS session only, pre-sets depth/dynamic-range/frequency, centres on a landmark the
         wizard below picks from this page's own structure list). preset = null | "tear" | "entrap" | "tendon" | "joint". */
      preset: null,
      /* Q267 (5): A/B side-by-side compare -- two independent probe placements (P2/N2), sharing every other
         control (depth, freq, gain, rotation, tilt/direction) with the primary placement. placeSlot picks which
         placement "Place on skin" currently arms. */
      ab: false, P2: null, N2: null, skinStruct2: -1, placeSlot: "A", abSnapMm: null,   // Q273: how far B was snapped from A's mirror image to reach skin (null = not seated by mirroring)
      /* Q267 (6): opt-in, OFF by default, live tissue-thickness readout at the cursor/cross-hair -- a SEPARATE
         toggle from the Q256 source-reliability dots (different system, viewer/parts_ui/parts_ui.js), per the brief. */
      thickness: false,
      /* Q289: CINE motion types (null = the Q257 continuous behaviour of the current mode) and their playback; extAuto = the 3-D window and
         the "long" sweep span the whole body part (the nearest long bone's length), else extCm (a window length centred on the probe) */
      /* Q473: the 3-D fibre lines and the other frames' plane outlines are opt-in (owner 2026-12-18: "many lines on the model, not clear why");
         by default the 3-D view shows the current image plane only */
      fibres3d: false, planes3d: false, motion: null, mBack: true, mLoop: true, mRev: false, mSpeed: 3, mPlane: null, extAuto: true, extCm: 30
    };
    var frames = [], views = [], root = null, ui = {}, timers = {}, gen = 0, keySeq = 0, perf = {last: null, hist: []}, axisCache = {}, firing = false, busy = false, overlay = null, lastOverlayKey = "";
    /* Q257: CONTINUOUS cine -- genuinely re-slices at every displayed position (not a snap between the step-cine's N precomputed
     * planes), at a reduced "live" quality tier so it stays real-time (same idea as the CT/MRI imaging kernel's tier-0-while-dragging
     * fast path). sweep mode: the elevational offset slides continuously across the configured total range, ping-ponging at the ends.
     * star mode: the tilt direction rotates continuously at the fixed tilt angle (a continuous fan, the probe's own tilt ring made smooth).
     * The position advances by REAL measured wall-clock time between frames, never by a fixed frame count, so a slower device shows
     * honestly coarser steps instead of a faked constant speed. */
    var contState = {active: false, pos: 0, dir: 1, lastT: 0, busy: false, measMs: 0, fpsActual: 0, raf: 0};
    function contQuality() { return {maxDim: 320, maxLines: 192}; }          // Q257: real headless-Chromium timing (own female, linear 5 cm ~24 ms, convex 15 cm ~? ms -- see PROJECT_STATE Q257) comfortably clears every fps budget (<=125 ms at fps 8) at this tier, the same one already used for the star ring / 6-9 frame sweep matrix
    function reqFrame(fn) { return G.setTimeout(function () { fn(Date.now()); }, 16); }   // Q257: setTimeout, not requestAnimationFrame -- verified empirically that rAF/BeginFrame production on this
    function cancelFrame(id) { G.clearTimeout(id); }                                       // page's headless-Chromium test harness can stall for seconds at a time (scratchpad/q257/debug_rafonly.py), the same
                                                                                             // reason every other timed loop in this file (timers.cine, the overlay poll) already uses setInterval/setTimeout, never rAF
    function contRangeMm() { var half = spacing() * Math.max(1, S.n - 1) / 2; return half; }               // same physical extent as the discrete sweep's own step x (n-1)
    function contOneWaySec() { return 6 / Math.max(1, S.fps); }              // fps selector reused as a SPEED proxy in continuous mode (fps 1 -> 6 s one-way / one turn, fps 8 -> 0.75 s)
    function contSpecSweep(offMm) {
      var sr = sweepRot(S.mTilt, S.mTiltDir);
      return {id: S.sel, tilt: S.mTilt, dir: S.mTiltDir, off: offMm, rotOverride: sr.rot,
        label: "live sweep  " + (offMm >= 0 ? "+" : "−") + Math.abs(Math.round(offMm * 10) / 10) + " mm", short: "live " + (offMm >= 0 ? "+" : "−") + Math.abs(Math.round(offMm)) + " mm"};
    }
    function contSpecStar(dirDeg) {
      return {id: S.sel, tilt: S.tilt, dir: dirDeg, off: 0, label: "live tilt " + S.tilt + "° · dir " + Math.round(dirDeg) + "°", short: "live " + Math.round(dirDeg) + "°"};
    }
    function contTick(now) {
      if (!contState.active) return;
      if (contState.busy || !S.P || !AC) { contState.raf = reqFrame(contTick); return; }
      if (!frames.length) ensureViews(frameSpecs());                           // Q479: a CINE started before the first pass was done waited for ever (the pass itself gives way to a playing CINE)
      if (S.view === "single" && contState.sel !== S.sel) { contState.sel = S.sel; relayoutViews(); }   // Q479: a new seat selects frame 0: show the view that is painted
      var dt = contState.lastT ? Math.min(250, now - contState.lastT) / 1000 : 0; contState.lastT = now;
      var spec, more = true;
      var hold = !!drag.on && drag.slot !== "B", sig0 = poseSig();
      if (!hold && S.motion && mPath && mPath.pk !== pathSig(mPath.kind) && !mBuilding) reseatMotion();   // Q479: the probe was moved / turned while playing
      if (hold || contState.reseat) spec = heldSpec();                         // Q479: under the finger (and until the new path is ready) the image is the probe's own seat
      else if (S.motion) {                                                     // Q289: a CINE motion type drives the probe along its mesh-derived path; the two Q257 branches below are untouched
        if (!mPath) { contState.raf = reqFrame(contTick); return; }
        more = motionStep(motionSpeed() * dt); spec = motionSpec(contState.pos);
      } else if (S.mode === "star") {
        var degPerSec = 360 / contOneWaySec(); contState.pos = ((contState.pos + degPerSec * dt) % 360 + 360) % 360; spec = contSpecStar(contState.pos);
      } else {
        var half = contRangeMm(), mmPerSec = (half * 2) / Math.max(0.2, contOneWaySec());
        contState.pos += contState.dir * mmPerSec * dt;
        if (contState.pos > half) { contState.pos = half; contState.dir = -1; } else if (contState.pos < -half) { contState.pos = -half; contState.dir = 1; }
        spec = contSpecSweep(contState.pos);
      }
      contState.busy = true; var t0 = Date.now(), at = hold || contState.reseat ? null : {pos: contState.pos, dir: contState.dir};
      computeFrame(spec, contQuality(), frames[S.sel]).then(function (fr) {
        contState.busy = false; if (!contState.active) return;
        if (sig0 !== poseSig() && !drag.on) { contState.raf = reqFrame(contTick); return; }   // Q479: computed for the seat the probe has just left: never shown
        if (!drag.on) livePose = null;
        if (contState.reseat && fr === frames[S.sel] && contState.heldFr === fr) { contState.raf = reqFrame(contTick); return; }   // the new path is being computed: the same image is not painted (nor the 3-D view redrawn) again
        contState.heldFr = fr;
        contState.measMs = Date.now() - t0; contState.fpsActual = Math.round((1000 / Math.max(1, contState.measMs)) * 10) / 10;
        frames[S.sel] = fr; frzNote(at); paintView(S.sel, fr); if (S.mode === "star" && !S.motion) drawSchematic(); overlayPaced(); updateContReadout(); syncFsBar();
        if (S.motion && mPath) { drawArrow(fr); if (!more) { motionDone(); return; } }
        contState.raf = reqFrame(contTick);
      }, function (err) { contState.busy = false; console.error("continuous cine:", err); contState.raf = reqFrame(contTick); });
    }
    /* Q289: during a CINE the image has priority; the 3-D probe / plane / fibre overlay follows at what the device can afford: no sooner
       than 3x its own last measured cost (a GPU redraw of ~10 ms -> every 40 ms; a software renderer taking seconds no longer stalls
       the re-slicing loop and the page's input handling behind it) */
    var ovPace = {last: 0, cost: 0};
    function overlayPaced() {
      var now = Date.now(); if (now - ovPace.last < Math.max(40, 3 * ovPace.cost)) return;
      ovPace.last = now; updateOverlay(); ovPace.cost = Date.now() - now;
    }
    /* ---------- Q479 (owner, 2026-12-23): the probe can be moved, turned and tilted WHILE the CINE plays; the image follows at once and the
     * CINE goes on from the new seat. Our convention for what "goes on" means:
     *   under the finger  the run holds still and the live tier re-slices the seat the finger is on (the plane keeps its orientation);
     *   released          sweep / star: the same run about the new seat; long / circ / track: the path is rebuilt from the new seat and
     *                     goes on, in the same direction, from the path point nearest to the probe; rot / tilt: about the new seat;
     *   turn / tilt pad   added to the plane the path prescribes (which was "across" / "along" the part at 90 deg to the skin). ---------- */
    function poseSig() { return [S.P, S.N, S.rot, S.refKey, S.mTilt ? S.mTilt + "@" + S.mTiltDir : "", S.follow ? S.followSid : -1].join("|"); }
    function pathSig(kind) {                                                  // what of the pose the PATH depends on
      var s = [S.P, S.N]; if (kind === "rot" || kind === "tilt") s.push(S.rot, S.refKey, S.follow ? S.followSid : -1); if (kind === "tilt") s.push(S.tilt); return s.join("|");
    }
    function leaned(tilt, dir) {                                              // a path's own tilt + the user's (star mode adds the user's itself: basedFrame)
      if (!(S.mTilt > 0) || starBase()) return {tilt: tilt, dir: dir};
      var x = tilt * Math.cos(dir * DEG) + S.mTilt * Math.cos(S.mTiltDir * DEG), y = tilt * Math.sin(dir * DEG) + S.mTilt * Math.sin(S.mTiltDir * DEG);
      return {tilt: Math.hypot(x, y), dir: ((Math.atan2(y, x) / DEG) % 360 + 360) % 360};
    }
    function pathTurn() { return mPath && mPath.unit === "mm" ? S.rot - mPath.rot0 : 0; }   // the user's turn since the path was chosen
    function heldSpec() {
      var L = "live · probe moved";
      if (S.motion && mPath) {
        if (drag.on && !drag.moved) { var s0 = motionSpec(contState.pos); return s0; }
        if (mPath.unit === "deg") { var s1 = motionSpec(contState.pos); s1.P = S.P; s1.N = S.N; s1.rotOverride += sweepRot(0, 0).rot - mPath.baseRot; return s1; }
        var u = perpTo(sampleAt(contState.pos).u, S.N); u = len(u) > 1e-3 ? unit(u) : tangentRef(unit(S.N), orientRef());
        var l0 = leaned(0, 0); return {id: S.sel, P: S.P, N: S.N, tilt: l0.tilt, dir: l0.dir, off: 0, rotOverride: rotFor(S.N, u) + pathTurn(), label: L, short: "live"};
      }
      if (S.cineMode !== "continuous") { var q = frameSpecs()[S.sel] || frameSpecs()[0]; if (drag.moved && S.mode !== "star") q.off = 0; return q; }
      if (S.mode === "star") return contSpecStar(contState.pos);
      if (drag.moved) { contState.pos = 0; contState.dir = 1; }                // the sweep goes on from the seat itself
      return contSpecSweep(contState.pos);
    }
    function nearestPos(m, P) {                                               // the path coordinate nearest to P (segments between samples; a skipped stretch counts by its ends)
      var s = m.samples, best = 0, bd = 1e30, k;
      for (k = 0; k < s.length; k++) {
        var a = s[k], b = s[k + 1], f = 0, q = a.P;
        if (b && !b.jump) { var d = sub(b.P, a.P), l2 = dot(d, d); f = l2 > 1e-9 ? Math.max(0, Math.min(1, dot(sub(P, a.P), d) / l2)) : 0; q = lerp3(a.P, b.P, f); }
        var e = dist3(q, P); if (e < bd) { bd = e; best = a.s + (b && !b.jump ? f * (b.s - a.s) : 0); }
      }
      return best;
    }
    function reseatMotion() {
      var kind = S.motion, old = mPath, dir0 = contState.dir, pos0 = contState.pos, sig = pathSig(kind); contState.reseat = true;
      buildMotion(kind).then(function (p) {
        contState.reseat = false; if (S.motion !== kind) return;
        p.rot0 = old.rot0; p.started = true; mPath = p; contState.dir = dir0; contState.lastT = 0;
        contState.pos = p.unit === "mm" ? nearestPos(p, S.P) : Math.max(0, Math.min(p.total, pos0));
        setStatus(); syncMotionUi(); if (old.region.name !== p.region.name) frameFs();   // the full-screen camera moves only to another body part
      }, function (e) {
        if (String(e && e.message) === "superseded") return;
        contState.reseat = false; old.pk = sig; setStatus("CINE " + kind + ": " + (e && e.message || e)); toastAll("לא ניתן לחשב מסלול מהמיקום החדש: " + (e && e.message || e));
        if (S.motion === kind) { S.motion = null; setCine(false); refresh(true); } syncMotionUi();
      });
    }
    /* ---------- Q479 (owner, 2026-12-23: "in the CINE also freeze, and then go back between the images with arrows"): pausing a continuous
     * CINE freezes it on the image shown; the arrows go through the positions it has played, each re-sliced there (so depth, gain, turn and
     * tilt changed since are in it: nothing stored is shown). Beyond the first / last played position the run goes on in its own steps.
     * Moving the probe while frozen re-slices the frozen plane at the new seat, and the arrows go on from there. The step CINE's arrows go
     * through its planes. Play / pause stays the one S.cine (Q440); `frz` only remembers where it stopped. ---------- */
    var frz = {on: false, hist: [], i: -1, sig: "", busy: false, again: false, stepT: 0}, FRZ_MAX = 600;
    function seatSig() { return S.motion ? S.motion + "|" + (mPath ? mPath.pk : "") : S.mode + "|" + S.P + "|" + S.N; }
    function frzNote(at) {                                                    // a position the CINE has just shown
      var sg = seatSig(); if (frz.sig !== sg) { frz.sig = sg; frz.hist = []; } if (!at) return;
      frz.hist.push(at); if (frz.hist.length > FRZ_MAX) frz.hist.shift(); frz.i = frz.hist.length - 1;
    }
    function frzStart() {
      frz.on = true; frz.mode = S.mode; frz.motion = S.motion; frz.sel = S.sel; frz.busy = frz.again = false;
      if (frz.sig === seatSig() && frz.hist.length) { frz.i = frz.hist.length - 1; contState.pos = frz.hist[frz.i].pos; contState.dir = frz.hist[frz.i].dir; }   // the image on the screen, not the one that was being computed
    }
    function frzOn() { return frz.on && S.cineMode === "continuous" /* Q491: only a continuous CINE freezes; in step mode heldSpec() asks frameSpecs(), which asked back here without end */ && !S.cine && S.view === "single" && !S.ab && !clip.on && frz.mode === S.mode && frz.motion === S.motion && frz.sel === S.sel && (!S.motion || !!mPath); }
    function frzSpec() {
      if (S.motion) return mPath.pk === pathSig(mPath.kind) ? motionSpec(contState.pos) : heldSpec();
      return drag.on ? heldSpec() : S.mode === "star" ? contSpecStar(contState.pos) : contSpecSweep(contState.pos);
    }
    function frzShow() {                                                      // re-slice the frozen position; only the last one asked for is painted
      if (frz.busy) { frz.again = true; return; } frz.busy = true; clearTimeout(pumpTimer); pumpPending = false; gen++;   // (a set still being computed is of another position)
      computeFrame(frzSpec(), contQuality(), frames[S.sel]).then(function (fr) {
        frz.busy = false; if (!frzOn()) return; if (frz.again) { frz.again = false; return frzShow(); }
        busy = false; frames[S.sel] = fr; paintView(S.sel, fr); if (S.mode === "star" && !S.motion) drawSchematic(); updateOverlay(); if (S.motion) drawArrow(fr); syncFsBar(); syncStep(); if (modeRefresh) modeRefresh();
      }, function (e) { frz.busy = false; console.error("frozen frame:", e); });
    }
    function stepCine(d) {
      if (!S.open || !S.P || !AC || S.ab || clip.on) return false;
      frz.stepT = Date.now(); if (S.cine) setCine(false);                     // an arrow while it plays freezes it first
      if (!frzOn()) {                                                         // the step CINE / a still set of planes
        var nF = frames.length; if (nF < 2) return false;
        if (S.view !== "single") S.view = "single";
        S.sel = (S.sel + d + nF) % nF; relayoutViews(); if (views[S.sel].fr) annotate(views[S.sel], views[S.sel].fr); syncUi(); updateOverlay(); syncStep(); if (modeRefresh) modeRefresh(); return true;
      }
      if (S.motion && mPath.pk !== pathSig(mPath.kind)) {                     // the probe was moved while frozen: the path through the new seat first
        var old = mPath; buildMotion(S.motion).then(function (p) {
          if (!frzOn()) return; p.rot0 = old.rot0; p.started = true; mPath = p; contState.pos = p.unit === "mm" ? nearestPos(p, S.P) : Math.max(0, Math.min(p.total, contState.pos)); frz.sig = ""; stepCine(d);
        }, function (e) { if (String(e && e.message) !== "superseded") toastAll("לא ניתן לחשב מסלול מהמיקום החדש: " + (e && e.message || e)); });
        return true;
      }
      if (frz.sig !== seatSig() || !frz.hist.length) { frz.sig = seatSig(); frz.hist = [{pos: contState.pos, dir: contState.dir}]; frz.i = 0; }
      var H = frz.hist, k = frz.i + d;
      if (k < 0 || k >= H.length) {
        var g = H.slice(1).map(function (h, j) { return Math.abs(h.pos - H[j].pos); }).filter(function (x) { return x > 1e-6 && x < 60; }).sort(function (a, b) { return a - b; }), st = g.length ? g[g.length >> 1] : frzStep(), at = H[k < 0 ? 0 : H.length - 1];
        contState.pos = at.pos; contState.dir = at.dir; if (mPath) mPath.done = false;
        if (k >= H.length) { frzAdvance(st); if (Math.abs(contState.pos - at.pos) < 0.25 * st) frzAdvance(st); /* the turning point was a hair away */ if (contState.pos === at.pos && contState.dir === at.dir) return false; H.push({pos: contState.pos, dir: contState.dir}); k = H.length - 1; }
        else { var b = at.pos - at.dir * st; if (S.motion) b = Math.max(0, Math.min(mPath.total, b)); else if (S.mode === "star") b = (b % 360 + 360) % 360; else { var hf = contRangeMm(); b = Math.max(-hf, Math.min(hf, b)); }
          if (Math.abs(b - at.pos) < 1e-6) return false; H.unshift({pos: b, dir: at.dir}); k = 0; }
      }
      frz.i = k; contState.pos = H[k].pos; contState.dir = H[k].dir; if (mPath) mPath.done = false;
      frzShow(); return true;
    }
    function frzStep() { return S.motion ? motionSpeed() * 0.1 : S.mode === "star" ? 36 / contOneWaySec() : contRangeMm() * 0.2 / Math.max(0.2, contOneWaySec()); }   // a tenth of a second of the run
    function frzAdvance(st) {
      if (S.motion) { motionStep(st); return; }
      if (S.mode === "star") { contState.pos = ((contState.pos + st) % 360 + 360) % 360; return; }
      var hf = contRangeMm(); contState.pos += contState.dir * st; if (contState.pos > hf) { contState.pos = hf; contState.dir = -1; } else if (contState.pos < -hf) { contState.pos = -hf; contState.dir = 1; }
    }
    function frzText() {                                                      // "frozen · image i / n" (n = images played so far)
      if (S.cine) return ""; if (frzOn()) return "הוקפא · " + (frz.hist.length ? (frz.i + 1) + " / " + frz.hist.length : "");
      return "";
    }
    var stepBtns = [];
    function stepBtn(d, cls) {
      var b = el("button", {type: "button", class: cls + " us-stp", "data-q479-step": String(d), text: d < 0 ? "❙◀" : "▶❙", title: d < 0 ? "התמונה הקודמת (חץ שמאלה) – מקפיא את ה-CINE" : "התמונה הבאה (חץ ימינה) – מקפיא את ה-CINE", "aria-label": d < 0 ? "התמונה הקודמת" : "התמונה הבאה"});
      var rep = 0, t0 = 0;
      b.addEventListener("click", function (e) { e.stopPropagation(); if (t0) { t0 = 0; return; } stepCine(d); if (fs.on) fsWake(); });
      b.addEventListener("pointerdown", function () { t0 = 0; clearTimeout(rep); rep = setTimeout(function go() { t0 = 1; if (!frz.busy) stepCine(d); if (fs.on) fsWake(); rep = setTimeout(go, 140); }, 450); });   // held: goes on
      ["pointerup", "pointercancel", "pointerleave"].forEach(function (n) { b.addEventListener(n, function () { clearTimeout(rep); }); });
      stepBtns.push(b); return b;
    }
    function syncStep() { stepBtns.forEach(function (b) { b.disabled = !!(S.ab || clip.on); }); if (fs.frz) { fs.frz.textContent = frzText(); fs.frz.hidden = !fs.frz.textContent; } }
    window.addEventListener("keydown", function (e) {                         // Left = back, Right = forward (time runs left to right, as in the bar), in the scan mode and its full screen
      if ((e.key !== "ArrowLeft" && e.key !== "ArrowRight") || e.altKey || e.ctrlKey || e.metaKey || e.shiftKey || !S.open || !S.P) return;
      if (!fs.on && !document.body.classList.contains("mode-us")) return;
      var tg = e.target, tn = tg && tg.tagName, own = tn === "INPUT" && (tg === fs.prog || tg.getAttribute("data-q479-scrub"));
      if (!own && (tn === "INPUT" || tn === "TEXTAREA" || tn === "SELECT" || (tg && tg.isContentEditable))) return;
      if (!own && tg && tg.closest && tg.closest("[role=menu],[role=slider],[role=tablist],[role=listbox]")) return;
      e.preventDefault(); e.stopImmediatePropagation(); stepCine(e.key === "ArrowLeft" ? -1 : 1); if (fs.on) fsWake();
    }, true);
    /* the step CINE under the finger: one live frame at the probe's seat (the set is recomputed on release) */
    var stepLive = false;
    function liveUnderFinger() {
      if (stepLive || !drag.on || !frames.length) return; stepLive = true; var sig = poseSig();
      computeFrame(heldSpec(), contQuality(), null).then(function (fr) {
        stepLive = false; if (!drag.on) return; frames[S.sel] = fr; paintView(S.sel, fr); if (sig !== poseSig()) liveUnderFinger();
      }, function (e) { stepLive = false; console.error("live frame:", e); });
    }
    function updateContReadout() { if (ui.contOut) ui.contOut.textContent = contState.active ? ("live ≈ " + contState.fpsActual + " fps (" + contState.measMs + " ms/frame)") : ""; }

    /* ---------- Q289: CINE MOTION TYPES -- an extension of the Q257 continuous cine above (same contTick loop, same live quality
     * tier, same wall-clock pacing), not a second cine. Each type is a path computed from THIS page's own meshes, never invented:
     *   long  = the probe slides along the body part: the nearest long bone's own PCA axis on a limb (its ends = the part's length),
     *           the body's cranio-caudal axis on the trunk; at every sample it is re-seated on the real skin, face at 90° to it;
     *   circ  = the probe goes round the body part at its own level: rays from the section centre outward meet the part's own skin,
     *           and the face stays at 90° to the smoothed skin normal there (Q228's 15 mm area-weighted normal);
     *   rot   = the probe turns about its own axis (the skin normal) on the placed point, 180° (a probe's plane repeats after 180°);
     *   tilt  = the probe fans heel <-> toe about its contact point by ± the Tilt slider;
     *   track = the probe follows a chosen structure: its centreline is the per-slice centroid of the structure's OWN mesh vertices
     *           along its principal axis (a course that doubles back on that axis is not represented), and at each centreline point
     *           the probe sits on the skin nearest above it, face at 90° to the skin.
     * Playback: one way or back and forth, optionally looped; speed in mm/s (deg/s for rot / tilt), advanced by measured time. */
    var MOTIONS = [["long", "אורכי"], ["circ", "היקפי"], ["rot", "סיבוב"], ["tilt", "הטיה"], ["track", "מעקב מבנה"]];
    var MOTION_TIP = {long: "סריקה רציפה לאורך חלק הגוף (ציר העצם הארוכה הקרובה / ציר הגוף), המתמר ב-90° לעור", circ: "סריקה היקפית סביב חלק הגוף בגובה המתמר, ב-90° לעור בכל נקודה",
      rot: "סיבוב המתמר סביב צירו במקום (180°)", tilt: "הטיית המתמר עקב ↔ בוהן סביב נקודת המגע (± זווית ההטיה)", track: "מעקב אחר מבנה נבחר לאורך קו המרכז של הרשת שלו"};
    var M_MM_S = [5, 10, 20, 40, 80], M_DEG_S = [10, 20, 40, 80, 160];
    var LONG_BONE = /^(humerus|radius|ulna|femur|tibia|fibula|clavicle)\b|metacarp|metatars|phalan/i;
    var mPath = null, mGen = 0, mBuilding = false, mInfo = null;
    function motionSpeed() { var i = Math.max(1, Math.min(5, S.mSpeed)) - 1; return mPath && mPath.unit === "deg" ? M_DEG_S[i] : M_MM_S[i]; }
    function trunkPoint() { var bb = geo.bodyBox; return [(bb.lo[0] + bb.hi[0]) / 2, bb.lo[1] + 0.72 * (bb.hi[1] - bb.lo[1]), (bb.lo[2] + bb.hi[2]) / 2]; }   // +Y is cranial on every page (REF.long)
    function dist3(a, b) { return Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]); }
    function perpTo(v, a) { return sub(v, mul(a, dot(v, a))); }
    /* the skin triangles whose centroid lies inside [lo, hi]: every path ray below tests only this subset, not the whole body's skin */
    function skinSub(lo, hi) {
      var out = [], pos = geo.pos, idx = geo.idx, si, t;
      for (si = 0; si < geo.skinList.length; si++) {
        var st = geo.skinList[si], b = st * 6;
        if (geo.bbox[b] > hi[0] || geo.bbox[b + 3] < lo[0] || geo.bbox[b + 1] > hi[1] || geo.bbox[b + 4] < lo[1] || geo.bbox[b + 2] > hi[2] || geo.bbox[b + 5] < lo[2]) continue;
        for (t = geo.tStart[st]; t < geo.tStart[st + 1]; t++) {
          var a = idx[3 * t] * 3, c = idx[3 * t + 1] * 3, e = idx[3 * t + 2] * 3;
          var x = (pos[a] + pos[c] + pos[e]) / 3; if (x < lo[0] || x > hi[0]) continue;
          var y = (pos[a + 1] + pos[c + 1] + pos[e + 1]) / 3; if (y < lo[1] || y > hi[1]) continue;
          var z = (pos[a + 2] + pos[c + 2] + pos[e + 2]) / 3; if (z < lo[2] || z > hi[2]) continue;
          out.push(t);
        }
      }
      return Uint32Array.from(out);
    }
    function boxAround(pts, pad) { var lo = [1e30, 1e30, 1e30], hi = [-1e30, -1e30, -1e30]; pts.forEach(function (p) { for (var a = 0; a < 3; a++) { lo[a] = Math.min(lo[a], p[a] - pad); hi[a] = Math.max(hi[a], p[a] + pad); } }); return [lo, hi]; }
    /* outward ray from inside the body -> the part's own skin: the first crossing, carried through any overlapping skin patches that
       follow within 6 mm (the Z pages' skin is a set of overlapping patches, see the Info panel) */
    function subHit(sub, o, d, maxT) {
      var pos = geo.pos, idx = geo.idx, hits = [], k;
      for (k = 0; k < sub.length; k++) {
        var t = sub[k], a = idx[3 * t] * 3, b = idx[3 * t + 1] * 3, c = idx[3 * t + 2] * 3;
        var e1x = pos[b] - pos[a], e1y = pos[b + 1] - pos[a + 1], e1z = pos[b + 2] - pos[a + 2], e2x = pos[c] - pos[a], e2y = pos[c + 1] - pos[a + 1], e2z = pos[c + 2] - pos[a + 2];
        var px_ = d[1] * e2z - d[2] * e2y, py_ = d[2] * e2x - d[0] * e2z, pz_ = d[0] * e2y - d[1] * e2x, det = e1x * px_ + e1y * py_ + e1z * pz_;
        if (Math.abs(det) < 1e-12) continue;
        var inv = 1 / det, tx = o[0] - pos[a], ty = o[1] - pos[a + 1], tz = o[2] - pos[a + 2], u = (tx * px_ + ty * py_ + tz * pz_) * inv;
        if (u < 0 || u > 1) continue;
        var qx = ty * e1z - tz * e1y, qy = tz * e1x - tx * e1z, qz = tx * e1y - ty * e1x, v = (d[0] * qx + d[1] * qy + d[2] * qz) * inv;
        if (v < 0 || u + v > 1) continue;
        var tt = (e2x * qx + e2y * qy + e2z * qz) * inv;
        if (tt > 1e-6 && tt < maxT) hits.push(tt);
      }
      if (!hits.length) return null;
      hits.sort(function (x, y) { return x - y; });
      var tEnd = hits[0]; for (k = 1; k < hits.length && hits[k] - tEnd < 6; k++) tEnd = hits[k];
      return {t: tEnd, point: [o[0] + d[0] * tEnd, o[1] + d[1] * tEnd, o[2] + d[2] * tEnd]};
    }
    function subNormal(sub, P, radius, ref) {                                  // LIB.smoothNormal's area-weighted, linearly faded normal, over the subset
      var pos = geo.pos, idx = geo.idx, acc = [0, 0, 0], k, w = 0;
      for (k = 0; k < sub.length; k++) {
        var t = sub[k], a = idx[3 * t] * 3, b = idx[3 * t + 1] * 3, c = idx[3 * t + 2] * 3;
        var cx = (pos[a] + pos[b] + pos[c]) / 3 - P[0]; if (cx > radius || cx < -radius) continue;
        var cy = (pos[a + 1] + pos[b + 1] + pos[c + 1]) / 3 - P[1]; if (cy > radius || cy < -radius) continue;
        var cz = (pos[a + 2] + pos[b + 2] + pos[c + 2]) / 3 - P[2], dd = Math.hypot(cx, cy, cz); if (dd > radius) continue;
        var n = triNormal(geo, t), f = 1 - dd / radius; if (dot(n, ref) < 0) n = mul(n, -1);
        acc = add(acc, mul(n, f)); w += f;
      }
      return w > 0 && len(acc) > 1e-9 ? unit(acc) : unit(ref);
    }
    /* the body part under the probe: the nearest long bone (bone class + a long-bone name, elongated, within 150 mm) gives a limb
       segment -- axis = that bone's own PCA axis oriented proximal -> distal (the end nearer the trunk is proximal), length = the bone's
       own extent along it. Otherwise the trunk: the cranio-caudal axis through the middle of the body at the probe's level. */
    function bodyRegion(P, N) {
      var best = null, i, R = 150, T = trunkPoint();
      for (i = 0; i < geo.n; i++) {
        var cl = classOf(i) || "", nm = String(geo.names[i] || "").replace(/^(right|left)\s+/i, "");
        if (cl.indexOf("bone") !== 0 || !LONG_BONE.test(nm)) continue;
        var b = i * 6; if (P[0] < geo.bbox[b] - R || P[0] > geo.bbox[b + 3] + R || P[1] < geo.bbox[b + 1] - R || P[1] > geo.bbox[b + 4] + R || P[2] < geo.bbox[b + 2] - R || P[2] > geo.bbox[b + 5] + R) continue;
        var v0 = geo.vStart[i], v1 = geo.vStart[i + 1], st = Math.max(1, Math.floor((v1 - v0) / 600)), k, dmin = 1e9;
        for (k = v0; k < v1; k += st) { var dd = Math.hypot(geo.pos[3 * k] - P[0], geo.pos[3 * k + 1] - P[1], geo.pos[3 * k + 2] - P[2]); if (dd < dmin) dmin = dd; }
        if (dmin < R && (!best || dmin < best.d)) best = {sid: i, d: dmin};
      }
      if (best) {
        var ax = axisOf(best.sid);
        if (ax && ax.elong > 3) {
          var a = ax.a.slice(), t0 = 1e9, t1 = -1e9, w0 = geo.vStart[best.sid], w1 = geo.vStart[best.sid + 1], s2 = Math.max(1, Math.floor((w1 - w0) / 2000)), q;
          for (q = w0; q < w1; q += s2) { var tq = (geo.pos[3 * q] - ax.c[0]) * a[0] + (geo.pos[3 * q + 1] - ax.c[1]) * a[1] + (geo.pos[3 * q + 2] - ax.c[2]) * a[2]; if (tq < t0) t0 = tq; if (tq > t1) t1 = tq; }
          if (dist3(add(ax.c, mul(a, t1)), T) < dist3(add(ax.c, mul(a, t0)), T)) { a = mul(a, -1); var sw = t0; t0 = -t1; t1 = -sw; }
          return {kind: "limb", sid: best.sid, name: String(geo.names[best.sid] || ""), a: a, c: ax.c, t0: t0, t1: t1, len: t1 - t0};
        }
      }
      var c = sub(P, mul(N, 100)), o = sub(P, mul(N, 2)), back = mul(N, -1), h, guard = 0;   // the far side of the trunk along the inward normal (skipping overlapping patches)
      while (guard++ < 4 && (h = LIB.skinHit(geo, o, back, null))) { if (h.t > 20) { c = mul(add(P, h.point), 0.5); break; } o = add(h.point, mul(back, 1)); }
      var bb = geo.bodyBox;
      return {kind: "trunk", sid: -1, name: "", a: [0, -1, 0], c: c, t0: -(bb.hi[1] - c[1]), t1: c[1] - bb.lo[1], len: null};
    }
    /* the window shown in 3D and swept by "long": the whole part (auto, on a limb) or a set length centred on the probe */
    function regionWindow(reg, P) {
      var tP = dot(sub(P, reg.c), reg.a);
      if (S.extAuto && reg.kind === "limb") return [reg.t0, reg.t1];
      var half = S.extCm * 5; return [Math.max(reg.t0, tP - half), Math.min(reg.t1, tP + half)];
    }
    function trackSid() {
      if (S.followSid >= 0) return S.followSid;
      var id = null; try { id = api.selectedId ? api.selectedId() : null; } catch (e) {}
      if (id == null || !geo) return -1;
      if (typeof id === "number") return id >= 0 && id < geo.n ? id : -1;
      for (var i = 0; i < geo.n; i++) if (geo.recs[i] && geo.recs[i].id === id) return i;
      return -1;
    }
    function rotFor(N, u) { var u0 = tangentRef(unit(N), orientRef()); return Math.atan2(dot(cross(u0, u), unit(N)), dot(u0, u)) / DEG; }
    /* image-plane long axis per sample: "long" = along the part / structure (marker proximal = screen left), "trans" = across it (marker
       to the patient's right where that is defined, then kept continuous along the path) */
    function orientSamples(smp, plane) {
      var prev = null;
      smp.forEach(function (s) {
        var w = s.w, u;
        if (plane === "long") { u = perpTo(w, s.N); if (len(u) < 1e-3) u = perpTo(cross(s.N, [1, 0, 0]), s.N); u = unit(u); }
        else {
          u = cross(s.N, w); if (len(u) < 1e-3) u = perpTo([1, 0, 0], s.N); u = unit(u);
          if (prev) { if (dot(u, prev) < 0) u = mul(u, -1); } else if (Math.abs(u[0]) > 0.3 && u[0] > 0) u = mul(u, -1);
        }
        s.u = u; s.rot = rotFor(s.N, u); prev = u;
      });
      var steps = smp.slice(1).map(function (s, k) { return dist3(s.P, smp[k].P); }), med = steps.slice().sort(function (x, y) { return x - y; })[steps.length >> 1] || 1, acc = 0;
      smp.forEach(function (s, k) { if (k) acc += steps[k - 1] > 4 * med ? med : steps[k - 1]; s.s = acc; s.jump = !!(k && steps[k - 1] > 4 * med); });   // across a skipped stretch the probe jumps (one step), it is not dragged through the body
      return acc;
    }
    function motionKey() {
      var sid = S.motion === "track" ? trackSid() : -1;
      return [S.motion, S.P && S.P.map(function (x) { return x.toFixed(1); }).join(), S.N && S.N.map(function (x) { return x.toFixed(3); }).join(), S.extAuto, S.extCm, S.mPlane || "", sid].concat(S.motion === "rot" || S.motion === "tilt" ? [S.rot, S.tilt, S.refKey, S.follow ? S.followSid : -1] : []).join("|");   // Q479: a turn of the probe is added to a sliding path's plane, it does not start the path again
    }
    function planeOf(kind) { return S.mPlane || (kind === "circ" ? "long" : "trans"); }
    function chunked(list, fn, done, my) {                                    // keeps the page responsive while a path is computed
      var k = 0; (function go() { if (my !== mGen) return; var t0 = Date.now(); while (k < list.length && Date.now() - t0 < 30) fn(list[k], k++); if (k < list.length) setTimeout(go, 0); else done(); })();
    }
    function buildMotion(kind) {                                              // -> Promise(path) for the current probe / settings
      var my = ++mGen, P = S.P.slice(), N = unit(S.N), reg = bodyRegion(P, N), win = regionWindow(reg, P), base = sweepRot(0, 0).rot;
      var path = {kind: kind, key: motionKey(), region: reg, win: win, unit: "mm", plane: planeOf(kind), samples: [], total: 0, baseRot: base, rot0: S.rot, pk: pathSig(kind), P0: P, N0: N, done: false};
      mBuilding = true; syncMotionUi(); setStatus("Computing the " + kind + " path from the meshes ...");
      return new Promise(function (resolve, reject) {
        function finish() {
          mBuilding = false;
          if (my !== mGen) return reject(new Error("superseded"));
          if (path.unit === "mm") {
            if (path.samples.length < 2) { syncMotionUi(); return reject(new Error(kind === "track" ? "no skin found above that structure" : "no skin found along the path")); }
            path.total = orientSamples(path.samples, path.plane);
          }
          resolve(path);
        }
        if (kind === "rot") { path.unit = "deg"; path.total = 180; return finish(); }
        if (kind === "tilt") { path.unit = "deg"; path.amp = Math.max(5, Math.min(30, S.tilt)); path.total = 2 * path.amp; return finish(); }
        var a = reg.a, c = reg.c, tP = dot(sub(P, c), a), A0 = add(c, mul(a, tP)), r0 = perpTo(sub(P, A0), a), list = [], sb, k;
        r0 = len(r0) > 1 ? unit(r0) : unit(perpTo(N, a));
        if (kind === "long") {
          var step = Math.max(3, (win[1] - win[0]) / 160), n = Math.max(2, Math.floor((win[1] - win[0]) / step) + 1);
          for (k = 0; k < n; k++) list.push(win[0] + k * step);
          var bx = boxAround([add(c, mul(a, win[0])), add(c, mul(a, win[1]))], 320); sb = skinSub(bx[0], bx[1]);
          chunked(list, function (t) {
            var O = add(c, mul(a, t)), h = subHit(sb, O, r0, 350);
            if (h) path.samples.push({t: t, P: h.point, N: subNormal(sb, h.point, 15, r0), w: a});
          }, function () {                                                     // keep the contiguous run of samples that contains the probe
            var s = path.samples, k0 = 0, i, gap = Math.max(25, step * 3);
            for (i = 1; i < s.length; i++) if (dist3(s[i].P, P) < dist3(s[k0].P, P)) k0 = i;
            var lo = k0, hi = k0; while (lo > 0 && dist3(s[lo - 1].P, s[lo].P) < gap) lo--; while (hi < s.length - 1 && dist3(s[hi + 1].P, s[hi].P) < gap) hi++;
            path.samples = s.slice(lo, hi + 1); finish();
          }, my);
        } else if (kind === "circ") {
          for (k = 0; k <= 120; k++) list.push(k * 3);
          var C = reg.kind === "limb" ? A0 : c, bx2 = boxAround([C], 320); sb = skinSub(bx2[0], bx2[1]); path.center = C;
          chunked(list, function (deg) {
            var r = unit(rodrigues(r0, a, deg * DEG)), h = subHit(sb, C, r, 350);
            if (h) path.samples.push({deg: deg, P: h.point, N: subNormal(sb, h.point, 15, r), w: a, t: h.t});
          }, function () {                                                     // where the part's skin is fused with a neighbour's (thighs at the groin, arm at the axilla) the ray
            var ts = path.samples.map(function (q) { return q.t; }).sort(function (x, y) { return x - y; }), med = ts[ts.length >> 1] || 0;   // runs on into the other part: those directions are skipped, not invented
            var n0 = path.samples.length; path.samples = path.samples.filter(function (q) { return q.t <= 1.6 * med; }); path.skipped = (n0 - path.samples.length) * 3; finish();
          }, my);
        } else if (kind === "track") {
          var sid = trackSid(); if (sid < 0) { mBuilding = false; return reject(new Error("no structure chosen")); }
          var cl = centreline(sid); path.sid = sid; path.name = String(geo.names[sid] || ""); path.centre = cl;
          if (!cl || cl.length < 2) { mBuilding = false; return reject(new Error("that structure is too small for a centreline")); }
          var bx3 = boxAround(cl, 260); sb = skinSub(bx3[0], bx3[1]);
          var h0 = nearestSkin(cl[0]), dPrev = h0 ? unit(sub(h0.point, cl[0])) : N;
          chunked(cl, function (Ck, i) {
            var Tk = unit(sub(cl[Math.min(cl.length - 1, i + 1)], cl[Math.max(0, i - 1)])), dp = perpTo(dPrev, Tk), bestH = null, bestD = null;
            dp = len(dp) > 1e-3 ? unit(dp) : unit(perpTo(N, Tk));
            [0, 20, -20, 40, -40].forEach(function (ang) { var d = unit(rodrigues(dp, Tk, ang * DEG)), h = subHit(sb, Ck, d, 300); if (h && (!bestH || h.t < bestH.t)) { bestH = h; bestD = d; } });
            if (bestH) { path.samples.push({i: i, P: bestH.point, N: subNormal(sb, bestH.point, 15, bestD), w: Tk, C: Ck, depth: bestH.t}); dPrev = bestD; }
          }, finish, my);
        } else { mBuilding = false; reject(new Error("unknown motion " + kind)); }
      });
    }
    /* centreline of a structure from its own mesh: vertices binned along the PCA axis (~5 mm slices), centroid per slice (>= 3 vertices),
       3-point smoothed, ordered proximal -> distal (the end nearer the trunk first) */
    function centreline(sid) {
      var ax = axisOf(sid); if (!ax) return null;
      var v0 = geo.vStart[sid], v1 = geo.vStart[sid + 1], st = Math.max(1, Math.floor((v1 - v0) / 8000)), k, t0 = 1e9, t1 = -1e9, ts = [];
      for (k = v0; k < v1; k += st) { var t = (geo.pos[3 * k] - ax.c[0]) * ax.a[0] + (geo.pos[3 * k + 1] - ax.c[1]) * ax.a[1] + (geo.pos[3 * k + 2] - ax.c[2]) * ax.a[2]; ts.push(t); if (t < t0) t0 = t; if (t > t1) t1 = t; }
      var L = t1 - t0, nb = Math.max(4, Math.min(160, Math.round(L / 5))), acc = [], j;
      for (j = 0; j < nb; j++) acc.push([0, 0, 0, 0]);
      for (k = v0, j = 0; k < v1; k += st, j++) { var bi = Math.min(nb - 1, Math.floor((ts[j] - t0) / (L || 1) * nb)), A = acc[bi]; A[0] += geo.pos[3 * k]; A[1] += geo.pos[3 * k + 1]; A[2] += geo.pos[3 * k + 2]; A[3]++; }
      var pts = acc.filter(function (A) { return A[3] >= 3; }).map(function (A) { return [A[0] / A[3], A[1] / A[3], A[2] / A[3]]; });
      if (pts.length < 2) return pts;
      var sm = pts.map(function (p, i) { if (!i || i === pts.length - 1) return p; return mul(add(add(pts[i - 1], mul(p, 2)), pts[i + 1]), 0.25); });
      var T = trunkPoint(); if (dist3(sm[sm.length - 1], T) < dist3(sm[0], T)) sm.reverse();
      return sm;
    }
    function lerp3(a, b, f) { return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f]; }
    function sampleAt(pos) {                                                 // linear interpolation between the two path samples around arc length pos
      var s = mPath.samples, lo = 0, hi = s.length - 1;
      if (pos <= s[0].s) return {P: s[0].P, N: s[0].N, u: s[0].u, k: 0, f: 0};
      if (pos >= s[hi].s) return {P: s[hi].P, N: s[hi].N, u: s[hi].u, k: hi, f: 0};
      while (hi - lo > 1) { var m = (lo + hi) >> 1; if (s[m].s <= pos) lo = m; else hi = m; }
      var f = (pos - s[lo].s) / Math.max(1e-9, s[hi].s - s[lo].s);
      if (s[hi].jump) { var j = f < 0.5 ? lo : hi; return {P: s[j].P, N: s[j].N, u: s[j].u, k: j, f: 0}; }
      var N =unit(lerp3(s[lo].N, s[hi].N, f)), u = unit(perpTo(lerp3(s[lo].u, s[hi].u, f), N));
      return {P: lerp3(s[lo].P, s[hi].P, f), N: N, u: u, k: lo, f: f};
    }
    function motionSpec(pos) {
      var m = mPath, round = function (x) { return Math.round(x); };
      if (m.unit === "deg") {
        if (m.kind === "rot") { var l1 = leaned(0, 0); return {id: S.sel, P: m.P0, N: m.N0, tilt: l1.tilt, dir: l1.dir, off: 0, rotOverride: m.baseRot + pos, label: "live rotate " + round(pos) + "° of 180°", short: "rot " + round(pos) + "°"}; }
        var ang = pos - m.amp, l2 = leaned(Math.abs(ang), ang >= 0 ? 90 : 270);
        return {id: S.sel, P: m.P0, N: m.N0, tilt: l2.tilt, dir: l2.dir, off: 0, rotOverride: m.baseRot, label: "live fan " + (ang >= 0 ? "heel " : "toe ") + Math.abs(round(ang)) + "°", short: "fan " + round(ang) + "°"};
      }
      var q = sampleAt(pos), l3 = leaned(0, 0);
      return {id: S.sel, P: q.P, N: q.N, tilt: l3.tilt, dir: l3.dir, off: 0, rotOverride: rotFor(q.N, q.u) + pathTurn(), label: "live " + m.kind + " " + round(pos) + " / " + round(m.total) + " mm", short: m.kind + " " + round(pos) + " mm"};
    }
    function motionStart() { var d0 = S.mRev ? -1 : 1; contState.pos = d0 > 0 ? 0 : mPath.total; contState.dir = d0; mPath.done = false; }
    /* one wall-clock step along the path; false once a run that does not loop has reached its end */
    function motionStep(dist) {
      var T = mPath.total, d0 = S.mRev ? -1 : 1, p = contState.pos + contState.dir * dist;
      if (p > T || p < 0) {
        var edge = p > T ? T : 0, outbound = contState.dir === d0;
        if (outbound && S.mBack) { contState.dir = -contState.dir; contState.pos = edge; return true; }   // turn round at the far end
        if (S.mLoop) { contState.pos = d0 > 0 ? 0 : T; contState.dir = d0; return true; }                 // back at the start: go again
        contState.pos = edge; return false;
      }
      contState.pos = p; return true;
    }
    function motionDone() {                                                  // a one-way / one back-and-forth run finished: keep its last frame on screen
      if (mPath) mPath.done = true;
      contState.active = false; if (contState.raf) { cancelFrame(contState.raf); contState.raf = 0; }
      S.cine = false; frzStart(); updateOverlay(); updateContReadout(); syncUi(); syncFsBar(); syncStep(); setStatus("CINE run finished (" + (S.mBack ? "back and forth" : "one way") + ").");
      if (modeRefresh) modeRefresh();
    }
    function ensureMotion() {                                                // (re)build the path when the probe / settings changed, then (re)start the run
      var key = motionKey();
      if (mPath && mPath.key === key && mPath.kind === S.motion) { if (mPath.done || !mPath.started) { motionStart(); mPath.started = true; } frameFs(); return; }
      var kind = S.motion, was = mPath && mPath.kind === kind && mPath.started && !mPath.done ? mPath : null, dir0 = contState.dir; mPath = null;
      buildMotion(kind).then(function (p) {
        if (S.motion !== kind) return;
        mPath = p; mPath.started = true; motionStart(); setStatus();
        if (was && was.pk !== p.pk && p.unit === "mm") { p.rot0 = was.rot0; contState.dir = dir0; contState.pos = nearestPos(p, S.P); }   // Q479: moved while paused, then played: from the new seat, not from the path's start
        syncMotionUi(); frameFs();
      }, function (e) {
        if (String(e && e.message) === "superseded") return;
        setStatus("CINE " + kind + ": " + (e && e.message || e)); toastAll("לא ניתן לחשב מסלול: " + (e && e.message || e));
        if (S.motion === kind) { S.motion = null; setCine(false); }
        syncMotionUi();
      });
    }
    function chooseMotion(k) {
      if (!geo || !S.P) { loadTable().then(function () { if (geo && S.P) chooseMotion(k); }); return; }
      if (S.motion === k && S.cine) { setCine(false); S.motion = null; if (mPath) mPath.started = false; syncMotionUi(); return; }   // a second tap on the playing type stops it
      if (mPath && (S.motion !== k || mPath.pk !== pathSig(k))) mPath.started = false;   // Q479: choosing a type starts its run; only play / pause goes on from the probe
      S.motion = k;
      if (k === "track" && trackSid() < 0) {                                 // nothing chosen yet: the next tap on a structure in the 3D view picks it
        setCine(false); S.pick3d = true; syncUi(); syncMotionUi(); setStatus("Tap the structure to track in the 3D view."); toastAll("הקש על המבנה למעקב במודל התלת-ממדי"); return;
      }
      if (S.ab) setAb(false);
      S.cineMode = "continuous"; setCine(false); setCine(true); syncMotionUi();
    }
    /* the direction arrow at the edge of the US image: the probe's travel projected into the 3-D view next to it (so it points the way
       the probe moves on screen), a curved arrow for a turn about the probe's own axis, and the anatomical name of the direction */
    function motionInfo(fr) {
      var m = mPath; if (!m || !fr) return null;
      var dirS = contState.dir, he = "", trav = null, curved = 0, pos = contState.pos, reg = m.region;
      if (m.kind === "rot") { curved = dirS > 0 ? -1 : 1; he = "סיבוב " + (dirS > 0 ? "נגד כיוון השעון" : "עם כיוון השעון") + " · " + Math.round(pos) + "°"; }
      else if (m.kind === "tilt") { var pf0 = LIB.probeFrame(m.N0, orientRef(), m.baseRot, 0, 0); trav = mul(pf0.e0, dirS); he = "הטיה לכיוון " + (dirS > 0 ? "העקב" : "הבוהן") + " · " + Math.round(pos - m.amp) + "°"; }
      else {
        var a = sampleAt(Math.max(0, pos - 3)).P, b = sampleAt(Math.min(m.total, pos + 3)).P; trav = mul(unit(sub(b, a)), dirS);
        if (m.kind === "circ") { var cw = dot(cross(sub(fr.O, m.center), trav), reg.a) > 0; he = "היקפי " + (cw ? "עם כיוון השעון" : "נגד כיוון השעון") + " (במבט מ" + (reg.kind === "limb" ? "פרוקסימלי" : "למעלה") + ") · " + Math.round(pos) + "/" + Math.round(m.total) + " מ\"מ" + (m.skipped ? " · דילוג " + m.skipped + "° (העור מחובר לחלק סמוך)" : ""); }
        else {
          var along = dot(trav, m.kind === "track" ? unit(sub(m.centre[m.centre.length - 1], m.centre[0])) : reg.a) >= 0, limb = m.kind === "track" ? !!(reg.kind === "limb") : reg.kind === "limb";
          he = (m.kind === "track" ? "מעקב " + m.name.replace(/_/g, " ") + " → " : "") + (along ? (limb ? "דיסטלי" : "קאודלי") : (limb ? "פרוקסימלי" : "קרניאלי")) + " · " + Math.round(pos) + "/" + Math.round(m.total) + " מ\"מ";
        }
      }
      var ang = null;
      if (trav) { try { var s0 = api.toScreen(fr.O), s1 = api.toScreen(add(fr.O, mul(trav, 30))); if (s0 && s1 && Math.hypot(s1[0] - s0[0], s1[1] - s0[1]) > 3) ang = Math.atan2(s1[1] - s0[1], s1[0] - s0[0]) / DEG; } catch (e) {} }
      return {kind: m.kind, he: he, ang: ang, curved: curved, toward: trav && ang == null ? (dot(trav, unit(sub(api.view().eye, fr.O))) > 0 ? "out" : "in") : null};
    }
    function drawArrow(fr) {
      if (!ui.arrow) return;
      var info = motionInfo(fr); mInfo = info; ui.arrowBox.hidden = !info; if (!info) return;
      var cv = ui.arrow, ctx = cv.getContext("2d"), W = cv.width, H = cv.height, cx = W / 2, cy = H / 2, R = W * 0.32;
      ctx.clearRect(0, 0, W, H); ctx.lineWidth = W * 0.07; ctx.strokeStyle = ctx.fillStyle = "#ffd37a"; ctx.lineCap = "round";
      function head(x, y, a) { var L = W * 0.2; ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x - L * Math.cos(a - 0.5), y - L * Math.sin(a - 0.5)); ctx.lineTo(x - L * Math.cos(a + 0.5), y - L * Math.sin(a + 0.5)); ctx.closePath(); ctx.fill(); }
      if (info.curved) {
        var a0 = -2.4, a1 = 1.3, cwise = info.curved > 0;
        ctx.beginPath(); ctx.arc(cx, cy, R, a0, a1); ctx.stroke();
        var ae = cwise ? a1 : a0, ex = cx + R * Math.cos(ae), ey = cy + R * Math.sin(ae);
        head(ex, ey, ae + (cwise ? Math.PI / 2 : -Math.PI / 2));
      } else if (info.ang != null) {
        var r = info.ang * DEG, x0 = cx - Math.cos(r) * R, y0 = cy - Math.sin(r) * R, x1 = cx + Math.cos(r) * R, y1 = cy + Math.sin(r) * R;
        ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1 - Math.cos(r) * W * 0.12, y1 - Math.sin(r) * W * 0.12); ctx.stroke(); head(x1, y1, r);
      } else {                                                               // travel straight toward / away from the 3-D camera
        ctx.beginPath(); ctx.arc(cx, cy, R, 0, 6.2832); ctx.stroke();
        if (info.toward === "out") { ctx.beginPath(); ctx.arc(cx, cy, W * 0.08, 0, 6.2832); ctx.fill(); }
        else { ctx.beginPath(); ctx.moveTo(cx - R * 0.6, cy - R * 0.6); ctx.lineTo(cx + R * 0.6, cy + R * 0.6); ctx.moveTo(cx + R * 0.6, cy - R * 0.6); ctx.lineTo(cx - R * 0.6, cy + R * 0.6); ctx.stroke(); }
      }
      ui.arrowTxt.textContent = info.he;
      ui.arrowBox.setAttribute("data-kind", info.kind); ui.arrowBox.setAttribute("data-ang", info.ang == null ? "" : String(Math.round(info.ang)));
    }

    /* ---------- Q289: the clean split full-screen CINE view: 3-D of the part | the live image (+ direction arrow, tiny watermark),
     * nothing else on screen. Exit: the small ✕ or Esc. The one secondary sheet (motion type, playback, speed, plane, window) opens
     * only from the small ⋯ handle. Inside the US workspace mode the mode's own docking does the placing; elsewhere a minimal copy. */
    var fs = {on: false, el: null, s3d: null, sUs: null, bar: null, play: null, prog: null, time: null, docks: [], cam: null, orbit: 0}, modeCtx = null, modeRedock = null, modeRefresh = null, FS_Z = 2147482000;
    function fsOn() { return fs.on; }
    function fsLayout() { return window.innerWidth >= window.innerHeight ? "row" : "col"; }   // phone portrait: 3-D above, image below; landscape / desktop: side by side
    function fsPlace(d) {
      var r = d.slot.getBoundingClientRect(), st = d.el.style, imp = {position: "fixed", left: r.left + "px", top: r.top + "px", width: r.width + "px", height: r.height + "px", right: "auto", bottom: "auto",
        margin: "0", "min-width": "0", "min-height": "0", "max-width": "none", "max-height": "none", "z-index": String(FS_Z + 1), overflow: "hidden", display: d.display || "", transform: "none", visibility: "visible"};
      Object.keys(imp).forEach(function (k) { if (imp[k] === "") st.removeProperty(k); else st.setProperty(k, imp[k], "important"); });
    }
    function modelEl() { return document.getElementById(api.kind === "webgl" ? "view" : "app"); }
    function fsDockAll() {
      if (modeCtx) { modeCtx.dock(root, fs.sUs, FS_Z + 1); modeCtx.modelDock([fs.s3d], FS_Z + 1); return; }
      if (!fs.docks.length) [[modelEl(), fs.s3d, ""], [root, fs.sUs, "flex"]].forEach(function (x) { if (x[0]) fs.docks.push({el: x[0], slot: x[1], style: x[0].getAttribute("style"), display: x[2]}); });
      fs.docks.forEach(fsPlace); fireResize();
    }
    function fsUndockAll() {
      if (modeCtx) { if (modeRedock) modeRedock(); return; }
      fs.docks.forEach(function (d) { if (d.style == null) d.el.removeAttribute("style"); else d.el.setAttribute("style", d.style); }); fs.docks = []; fireResize();
    }
    function fsRelayout() { if (!fs.on) return; fs.el.setAttribute("data-lay", fsLayout()); if (!modeCtx) fs.docks.forEach(fsPlace); fireResize(); relayoutViews(); frameFs(); placeP3(); }
    var fsIdleT = 0;
    function fsWake() { if (!fs.on) return; document.body.classList.remove("fs-idle"); clearTimeout(fsIdleT); fsIdleT = setTimeout(function () { if (fs.on && fs.sheet.hidden) document.body.classList.add("fs-idle"); }, 2600); }
    function syncFsBar() {
      if (!fs.bar) return;
      var playing = !!S.cine;                                                  // Q440: ONE state (S.cine) for every button, whatever the loop is doing this instant
      fs.play.textContent = playing ? "⏸" : "▶";
      fs.play.setAttribute("aria-label", playing ? "השהיה" : "נגן"); fs.play.setAttribute("aria-pressed", String(playing));
      if (fs.p3) { fs.p3.textContent = playing ? "❚❚ עצירה" : "▶ הפעלה"; fs.p3.setAttribute("aria-pressed", String(playing)); fs.p3.setAttribute("aria-label", playing ? "עצירת ה-CINE" : "הפעלת ה-CINE"); }
      if (mPath) {
        fs.prog.max = String(Math.round(mPath.total));
        fs.prog.value = String(Math.round(contState.pos));
        var u = mPath.unit === "deg" ? "°" : " mm";
        fs.time.textContent = Math.round(contState.pos) + u + " / " + Math.round(mPath.total) + u;
      } else {
        var half = contRangeMm(), lo = -half, hi = half;
        fs.prog.min = String(Math.round(lo)); fs.prog.max = String(Math.round(hi));
        fs.prog.value = String(Math.round(contState.pos));
        fs.time.textContent = (contState.pos >= 0 ? "+" : "") + Math.round(contState.pos * 10) / 10 + " mm";
      }
    }
    var fsScrubWas = false;
    function fsScrub(val) {
      var pos = +val;
      if (S.motion && mPath) {
        contState.pos = Math.max(0, Math.min(mPath.total, pos));
        if (frzOn()) { frz.hist = [{pos: contState.pos, dir: contState.dir}]; frz.i = 0; frz.sig = seatSig(); mPath.done = false; frzShow(); return; }   // Q479
        var spec = motionSpec(contState.pos);
        computeFrame(spec, contQuality(), frames[S.sel]).then(function (fr) {
          frames[S.sel] = fr; paintView(S.sel, fr); overlayPaced(); drawArrow(fr);
        });
      } else if (S.mode === "star") {
        contState.pos = ((pos % 360) + 360) % 360;
      } else {
        contState.pos = pos;
      }
      if (frzOn()) { frz.hist = [{pos: contState.pos, dir: contState.dir}]; frz.i = 0; frz.sig = seatSig(); frzShow(); }   // Q479: the frozen image follows the slider here too
      syncFsBar();
    }
    function buildFs() {
      if (fs.el) return;
      fs.s3d = el("div", {class: "fs-3d"}); fs.sUs = el("div", {class: "fs-us"});
      fs.x = el("button", {type: "button", class: "fs-x", "aria-label": "יציאה ממסך מלא (Esc)", title: "יציאה (Esc)", text: "✕", onclick: function () { setFs(false); }});
      fs.more = el("button", {type: "button", class: "fs-more", "aria-label": "אפשרויות", "aria-expanded": "false", title: "אפשרויות: סוג תנועה, השמעה, מהירות, טווח", text: "⋯", onclick: function () { fs.sheet.hidden = !fs.sheet.hidden; fs.more.setAttribute("aria-expanded", String(!fs.sheet.hidden)); fsWake(); }});
      fs.sheet = el("div", {class: "fs-sheet", hidden: true}, [freqStepper({he: true, label: "תדר", where: "fs"}), motionSheet({open: true, inFs: true}), tissueSheet({where: "fs"})]);   // Q291: the frequency too, from the one ⋯ sheet; Q440 labels / tissues / pulse
      fs.play = el("button", {type: "button", class: "fs-play", "aria-label": "נגן", text: "▶", onclick: function () { fsToggle(); }});
      /* Q440 (owner: "PLAY works in the view with the white background, but to stop it you have to go to the bar under the image"): a
         labelled play / pause on the 3-D half too, never faded; it, the bar's button, a tap on the image, Space and the scan menu all
         drive the one S.cine */
      fs.p3 = el("button", {type: "button", class: "fs-p3", "data-q440": "fs-p3", text: "▶ הפעלה", onclick: function (e) { e.stopPropagation(); fsToggle(); }});
      fs.lm = el("button", {type: "button", class: "fs-tb", "data-q440": "fs-lm", title: "תוויות בתמונה: ללא / קיצור / שם מלא", text: "Aa", onclick: function () { var o = ["none", "abbr", "full"]; setLblMode(o[(o.indexOf(TX.mode) + 1) % 3]); fsWake(); }});
      fs.tp = el("button", {type: "button", class: "fs-tb", "data-q440": "fs-tp", "data-q479-cyc": "1", title: "מיקום הטקסט: על התמונה / מחוץ לתמונה / מוסתר", text: "טקסט", onclick: function () { cyclePlace(); fsWake(); }});
      fs.fm = el("button", {type: "button", class: "fs-tb", "data-q440": "fs-fm", "aria-label": "גופן קטן יותר", text: "A−", onclick: function () { setFont(TX.font - 1); fsWake(); }});
      fs.fp = el("button", {type: "button", class: "fs-tb", "data-q440": "fs-fp", "aria-label": "גופן גדול יותר", text: "A+", onclick: function () { setFont(TX.font + 1); fsWake(); }});
      fs.prog = el("input", {type: "range", class: "fs-prog", min: "0", max: "100", value: "0", step: "1", "aria-label": "מיקום בסריקה"});
      fs.prog.addEventListener("pointerdown", function () { fsScrubWas = S.cine; if (S.cine) setCine(false); });
      fs.prog.addEventListener("input", function () { fsScrub(fs.prog.value); fsWake(); });
      fs.prog.addEventListener("pointerup", function () { if (fsScrubWas) { S.cineMode = "continuous"; setCine(true); } syncFsBar(); });
      fs.prog.addEventListener("click", function (e) { e.stopPropagation(); });
      fs.time = el("span", {class: "fs-time", text: "0 / 0"}); fs.frz = el("span", {class: "fs-frz", dir: "rtl", hidden: true}); fs.sb = stepBtn(-1, "fs-tb"); fs.sf = stepBtn(1, "fs-tb");
      var fsEsc = el("button", {type: "button", class: "fs-esc", "aria-label": "יציאה (Esc)", title: "יציאה ממסך מלא", text: "✕", onclick: function () { setFs(false); }});
      fs.bar = el("div", {class: "fs-bar"}, [fs.sb, fs.play, fs.sf, fs.prog, el("span", {class: "fs-tm"}, [fs.time, fs.frz]), fs.lm, fs.tp, fs.fm, fs.fp, fsEsc]);
      fs.el = el("div", {id: "us-cinefs", role: "dialog", "aria-label": "CINE מסך מלא", "data-lay": fsLayout()}, [fs.s3d, fs.sUs]);
      ["pointermove", "pointerdown", "keydown"].forEach(function (ev) { document.addEventListener(ev, fsWake, true); });
      [fs.el, fs.x, fs.more, fs.sheet, fs.bar, fs.p3].forEach(function (x) { document.body.appendChild(x); }); syncTx();
      window.addEventListener("resize", function () { if (fs.on && !firing) fsRelayout(); });
      /* Q440: window capture (the page's own Escape handlers -- show-all, quick card -- sit there too; #us-cinefs is an OPEN dialog while
         on, so show-all leaves the key alone); Space is not taken from a text field */
      window.addEventListener("keydown", function (e) {
        if (!fs.on || e.altKey || e.ctrlKey || e.metaKey) return;
        var tg = e.target && e.target.tagName;
        if (e.key === "Escape" || e.key === "Esc") { e.preventDefault(); e.stopImmediatePropagation(); setFs(false); }
        else if ((e.key === " " || e.key === "Spacebar") && tg !== "INPUT" && tg !== "TEXTAREA" && tg !== "SELECT") { e.preventDefault(); e.stopImmediatePropagation(); fsToggle(); }
      }, true);
    }
    function fsToggle() { if (S.cine) setCine(false); else { S.cineMode = "continuous"; setCine(true); } syncFsBar(); fsWake(); }
    function placeP3() { if (!fs.p3) return; if (!fs.on) { fs.p3.hidden = true; return; } var r = fs.s3d.getBoundingClientRect(); fs.p3.hidden = false; fs.p3.style.left = Math.round(r.left + r.width / 2) + "px"; fs.p3.style.top = Math.round(r.top + 10) + "px"; }
    /* frame the 3-D half on the part's window (its whole length, or the set window around the probe), looking from the probe's side */
    function frameFs() {
      if (!fs.on || !mPath || !geo) return;
      var reg = mPath.region, win = mPath.win, c = reg.c, a = reg.a, w0 = win[0], w1 = win[1];
      /* Q498: the probe itself is always in the frame. A probe moved by hand while paused can sit beyond the end of its part's window (dragged
         from the thigh up to the groin: the path keeps the thigh's window), and the 3-D half framed only that window: the probe and its pad were
         off the top (q294 J, tip y = -75 px). The window is widened to the probe's seat and the path's start (+-30 mm). */
      [S.P, mPath.P0].forEach(function (q) { if (!q) return; var tq = dot(sub(q, c), a); if (isFinite(tq)) { w0 = Math.min(w0, tq - 30); w1 = Math.max(w1, tq + 30); } });
      var mid = add(c, mul(a, (w0 + w1) / 2)), Lw = Math.max(60, w1 - w0);
      if (mPath.kind === "track" && mPath.centre) { var bxT = boxAround(mPath.centre, 0); mid = mul(add(bxT[0], bxT[1]), 0.5); Lw = Math.max(Lw, dist3(bxT[0], bxT[1])); }   // the tracked structure's whole course, at least the part's window
      var r = fs.s3d.getBoundingClientRect(), asp = r.width > 0 ? Math.max(1, r.height / r.width) : 1;
      try { api.focus(mid, Lw * 1.3 * asp + 120); } catch (e) {}
      var N = mPath.N0, h = Math.hypot(N[0], N[2]);
      if (h > 0.3 && api.orbit) {
        var azOf = function () { var v = api.view(); return Math.atan2(v.eye[0] - v.target[0], v.eye[2] - v.target[2]); };
        var want = Math.atan2(N[0], N[2]), wrap = function (x) { while (x > Math.PI) x -= 2 * Math.PI; while (x < -Math.PI) x += 2 * Math.PI; return x; };
        var d = wrap(want - azOf());
        if (Math.abs(d) > 0.05) { api.orbit(d); fs.orbit += d; if (Math.abs(wrap(want - azOf())) > Math.abs(d)) { api.orbit(-2 * d); fs.orbit -= 2 * d; } }
      }
      if (api.redraw) api.redraw();
    }
    function setFs(on) {
      on = !!on; if (on === fs.on) return;
      if (on) {
        if (!S.open) setOpen(true);
        buildFs(); fs.on = true; fs.orbit = 0;
        try { var v = api.view(); fs.cam = {t: v.target.slice(), d: dist3(v.eye, v.target)}; } catch (e) { fs.cam = null; }
        S.tab = "image"; document.body.classList.add("us-fs"); fs.el.hidden = false; fs.el.setAttribute("open", ""); fs.el.setAttribute("data-lay", fsLayout());
        if (S.view !== "single") { S.view = "single"; }
        fsDockAll(); relayoutViews(); fsWake(); placeP3();
        if (!S.motion) chooseMotion("long"); else if (!S.cine) { S.cineMode = "continuous"; setCine(true); } else frameFs();
      } else {
        fs.on = false; document.body.classList.remove("us-fs"); document.body.classList.remove("fs-idle"); fs.el.hidden = true; fs.el.removeAttribute("open"); placeP3(); fs.sheet.hidden = true; fs.more.setAttribute("aria-expanded", "false");
        fsUndockAll();
        if (fs.cam) { try { if (fs.orbit && api.orbit) api.orbit(-fs.orbit); api.focus(fs.cam.t, fs.cam.d); } catch (e) {} }
        applyLayout(); relayoutViews();
      }
      syncMotionUi(); if (modeRefresh) modeRefresh();
    }
    /* one compact control group, built for the panel, the US mode popover and the full-screen sheet; every copy stays in sync */
    var moSheets = [];
    function motionSheet(opts) {
      opts = opts || {};
      function b(text, attr, title, fn) { var x = el("button", Object.assign({type: "button", text: text, title: title || "", "aria-pressed": "false"}, attr)); x.addEventListener("click", function (e) { e.stopPropagation(); fn(); syncMotionUi(); }); return x; }
      function rng(attr, min, max, step, label, fn) { var x = el("input", Object.assign({type: "range", min: String(min), max: String(max), step: String(step), "aria-label": label}, attr)); x.addEventListener("input", function () { fn(+x.value); syncMotionUi(); }); x.addEventListener("click", function (e) { e.stopPropagation(); }); return x; }
      function restart() { if (mPath) mPath.started = false; if (S.motion && S.cine) { setCine(false); setCine(true); } }
      var chips = el("div", {class: "mo-row mo-chips"}, MOTIONS.map(function (m) { return b(m[1], {"data-mo": m[0]}, MOTION_TIP[m[0]], function () { chooseMotion(m[0]); }); }));
      var more = el("div", {class: "mo-more"}, [
        el("div", {class: "mo-row"}, [b("חד-כיווני", {"data-mp": "once"}, "מתחילת המסלול לסופו", function () { S.mBack = false; }), b("הלוך ושוב", {"data-mp": "back"}, "לסוף המסלול וחזרה", function () { S.mBack = true; }),
          b("לולאה", {"data-ml": "1"}, "חזרה על הריצה ללא הפסקה", function () { S.mLoop = !S.mLoop; }), b("⇆ מהקצה השני", {"data-mr": "1"}, "להתחיל מהקצה השני של המסלול", function () { S.mRev = !S.mRev; restart(); })]),
        el("div", {class: "mo-row"}, [el("label", {text: "מהירות"}), rng({"data-ms": "1"}, 1, 5, 1, "מהירות", function (v) { S.mSpeed = v; }), el("output", {"data-mso": "1"})]),
        el("div", {class: "mo-row"}, [el("label", {text: "מישור"}), b("רוחבי", {"data-pl": "trans"}, "התמונה חוצה את חלק הגוף / המבנה", function () { S.mPlane = "trans"; restart(); }), b("אורכי", {"data-pl": "long"}, "התמונה לאורך חלק הגוף / המבנה", function () { S.mPlane = "long"; restart(); })]),
        el("div", {class: "mo-row"}, [el("label", {text: "טווח"}), b("כל חלק הגוף", {"data-ea": "1"}, "התלת-ממד והסריקה האורכית באורך העצם הארוכה של חלק הגוף", function () { S.extAuto = !S.extAuto; restart(); }),
          rng({"data-ex": "1"}, 10, 60, 2, "טווח בס\"מ סביב המתמר", function (v) { S.extCm = v; S.extAuto = false; clearTimeout(timers.ext); timers.ext = setTimeout(restart, 250); }), el("output", {"data-exo": "1"})])
      ]);
      var tail = el("div", {class: "mo-row mo-tail"});
      if (!opts.open) { var mb = el("button", {type: "button", class: "mo-morebtn", "data-mm": "1", "aria-expanded": "false", text: "⋯ עוד", title: "השמעה, מהירות, מישור, טווח"}); mb.addEventListener("click", function (e) { e.stopPropagation(); more.hidden = !more.hidden; mb.setAttribute("aria-expanded", String(!more.hidden)); }); tail.appendChild(mb); more.hidden = true; }
      if (!opts.inFs) tail.appendChild(b("⛶ מסך מלא", {"data-fs": "1", class: "mo-fs"}, "תצוגה נקייה מפוצלת: תלת-ממד | אולטרסאונד (יציאה: ✕ או Esc)", function () { setFs(true); }));
      tail.appendChild(el("output", {class: "mo-st", "data-mst": "1"}));
      var box = el("div", {class: "us-mo", dir: "rtl"}, [chips, tail, more]);
      moSheets.push(box); syncMotionUi(); return box;
    }
    function syncMotionUi() {
      moSheets.forEach(function (box) {
        Array.prototype.forEach.call(box.querySelectorAll("[data-mo]"), function (x) { x.setAttribute("aria-pressed", String(S.motion === x.getAttribute("data-mo"))); });
        Array.prototype.forEach.call(box.querySelectorAll("[data-mp]"), function (x) { x.setAttribute("aria-pressed", String((x.getAttribute("data-mp") === "back") === !!S.mBack)); });
        var q = function (s) { return box.querySelector(s); }, pl = S.motion ? planeOf(S.motion) : (S.mPlane || "");
        q("[data-ml]").setAttribute("aria-pressed", String(!!S.mLoop)); q("[data-mr]").setAttribute("aria-pressed", String(!!S.mRev));
        q("[data-ms]").value = String(S.mSpeed); q("[data-mso]").textContent = ["איטי מאוד", "איטי", "בינוני", "מהיר", "מהיר מאוד"][S.mSpeed - 1] + " (" + M_MM_S[S.mSpeed - 1] + " מ\"מ/ש')";
        Array.prototype.forEach.call(box.querySelectorAll("[data-pl]"), function (x) { x.setAttribute("aria-pressed", String(pl === x.getAttribute("data-pl"))); x.disabled = S.motion === "rot" || S.motion === "tilt"; });
        var reg = mPath && mPath.region, auto = !!(S.extAuto && reg && reg.kind === "limb");
        q("[data-ea]").setAttribute("aria-pressed", String(!!S.extAuto)); q("[data-ex]").value = String(auto ? Math.min(60, Math.round(reg.len / 10)) : S.extCm);
        q("[data-exo]").textContent = auto ? (Math.round(reg.len / 10) + " ס\"מ (" + reg.name + ")") : (S.extCm + " ס\"מ סביב המתמר");
        q("[data-mst]").textContent = mBuilding ? "מחשב מסלול…" : (S.motion && mPath && S.cine ? "▶" : "");
        var f = q("[data-fs]"); if (f) f.setAttribute("aria-pressed", String(fs.on));
      });
      if (ui.arrowBox && !S.motion) ui.arrowBox.hidden = true;
      syncFsBar();
    }
    function toastAll(msg) { if (modeToast) modeToast(msg); else setStatus(msg); }
    var modeToast = null;

    /* ---------- table + geometry ---------- */
    var acousticP = null;
    function acousticTable() {                                                 // Q239: the table pasted into the page first, the sibling file (fetch, then XHR) as a fallback
      if (acousticP) return acousticP;
      var inl = sh.inline("nmsk-ultrasound-tissues"), p = null;
      if (inl) { try { var tj = JSON.parse(inl); tableSrc = "inline"; p = Promise.resolve(tj); } catch (e) { p = null; } }
      if (!p) { tableSrc = "file"; p = sh.loadJson("clinical_ultrasound_tissues.json"); }
      acousticP = p.then(function (t) { US = t; usErr = null; setDiag(); return t; }, function (e) { usErr = String(e && e.message || e); setDiag(); throw e; });
      return acousticP;
    }
    function nClasses() { var c = US && US.classes; return !c ? 0 : Array.isArray(c) ? c.length : Object.keys(c).length; }
    function diagText() {
      if (usErr) return {ok: false, text: "Ultrasound tool: NOT ready – acoustic table: " + usErr};
      if (!US) return {ok: null, text: "Ultrasound tool: loading acoustic table …"};
      if (loadErr) return {ok: false, text: "Ultrasound tool: NOT ready – " + loadErr};
      return {ok: true, text: "Ultrasound tool: ready (v" + VERSION + ", tissues " + nClasses() + ", code " + CODE_SRC + ", table " + tableSrc + ")"};
    }
    function setDiag() {
      var d = diagText(); sh.setUsDiag(d.ok, d.text, {version: VERSION, tissues: US ? nClasses() : 0, code: CODE_SRC, table: tableSrc});
      if (ui.diag) { ui.diag.textContent = d.text; ui.diag.className = "us-diag" + (d.ok === false ? " bad" : ""); ui.diag.title = d.text; }
    }
    function loadTable() {
      if (loadPromise) return loadPromise;
      loadPromise = acousticTable()
        .then(function (t) { US = t; return sh.ensure(function (m) { setStatus(m); }); })
        .then(function (x) { geo = geoR = x.geo; C = x.C; T = x.T; AC = LIB.compileAcoustics(US, C); syncPose(); if (S.P == null) defaultPlacement(); })
        .catch(function (e) { loadErr = String(e && e.message || e); console.error("ultrasound:", e); })
        .then(function () { setDiag(); });
      return loadPromise;
    }
    function classOf(sid) { return geo && C && geo.cls ? C.T.classes[geo.cls[sid]].key : null; }
    /* Q267 (4): "US diagnostic" preset -- a short pick-list of suspected-pathology categories, each pre-setting depth / dynamic
       range ("tissue contrast") / frequency (all parameters this tool already exposes, not invented), tied to the imaging
       kernel's own tissue-class key (clinical/data/imaging_tissues.json) so the landmark search below only offers structures
       of the relevant kind that this page's OWN geometry actually has. Depth/DR/freq are starting points for that category on
       a typical adult body, not a cited clinical protocol -- framed as such in the button's own title. */
    var PRESETS = [
      {key: "tear", label: "קרע שריר", clsKey: "muscle", depthCm: 4, dr: 55, freq: 12, question: "איזה שריר?"},
      {key: "entrap", label: "entrapment עצבי", clsKey: "nerve", depthCm: 3, dr: 50, freq: 12, question: "איזה עצב?"},
      {key: "tendon", label: "גיד-רצועה", clsKey: "tendon_ligament", depthCm: 2.5, dr: 45, freq: 12, question: "איזה גיד / רצועה?"},
      {key: "joint", label: "מפרק-בורסה", clsKey: "synovial", depthCm: 5, dr: 60, freq: 8, question: "איזה מפרק?"}
    ];
    /* Q407 (owner: "make sure the scan is comfortable to use"): standard EXAMS -- one click seats the probe for a common view, from the
       page's OWN meshes (the structure's slice at `frac` of its length along the reference axis, approached from outside: away from
       the reference bone / the body axis at that height), the probe's long side along (long) or across (trans) that axis, with a
       starting frequency / depth (typical starting values, not a cited protocol, the same framing as the presets above). */
    var EXAMS = [
      {key: "fds", he: "מכופפי האמה", label: "Forearm flexors", re: "^flexor_digitorum_superficialis_r$", refRe: "^radius_r$", axisRe: "^radius_r$", frac: 0.4, freq: 12, depthCm: 3.5},
      {key: "cts", he: "התעלה הקרפלית (עצב מדיאני)", label: "Carpal tunnel (median n.)", re: "^flexor_retinaculum_r$", refRe: "^(zan_)?capitate(_bone)?_r$", axisRe: "^radius_r$", frac: 0.5, freq: 15, depthCm: 2.5},
      {key: "biceps", he: "דו-ראשי הזרוע", label: "Biceps brachii", re: "^biceps_brachii_r$", refRe: "^humerus_r$", axisRe: "^humerus_r$", frac: 0.55, freq: 10, depthCm: 4},
      {key: "supra", he: "Supraspinatus", label: "Supraspinatus", re: "^supraspinatus_r$", refRe: "^scapula_r$", frac: 0.85, freq: 12, depthCm: 3.5, mode: "long"},
      {key: "rf", he: "הישר הירכי", label: "Rectus femoris", re: "^rectus_femoris_r$", refRe: "^femur_r$", axisRe: "^femur_r$", frac: 0.5, freq: 10, depthCm: 5.5},
      {key: "fem", he: "כלי הדם הפמורליים", label: "Femoral vessels", re: "^zan_femoral_artery_r$", refRe: "^femur_r$", frac: 0.92, freq: 10, depthCm: 4},
      {key: "gastro", he: "Gastrocnemius", label: "Gastrocnemius", re: "^gastrocnemius_r$", refRe: "^tibia_r$", axisRe: "^tibia_r$", frac: 0.45, freq: 8, depthCm: 6},
      {key: "achilles", he: "גיד אכילס", label: "Achilles tendon", re: "^zan_calcaneal_tendon_r$", refRe: "^tibia_r$", axisRe: "^tibia_r$", frac: 0.35, freq: 12, depthCm: 3, mode: "long", square: true},
      {key: "neck", he: "צוואר: תריס / קרוטיד", label: "Thyroid / carotid", re: "^zan_right_common_carotid_artery$", refRe: "^zan_vertebra_c5$", frac: 0.7, freq: 10, depthCm: 4},
      {key: "abd", he: "דופן הבטן", label: "Abdominal wall", re: "^rectus_abdominis_r$", refRe: "^zan_vertebra_l2$", frac: 0.6, freq: 10, depthCm: 4},
      {key: "liver", he: "כבד", label: "Liver", re: "^zan_liver$", refRe: "^zan_vertebra_l1$", frac: 0.5, freq: 4, depthCm: 14}
    ];
    function findId(re) { var rx = new RegExp(re), i; for (i = 0; i < geo.n; i++) if (rx.test(String((geo.recs[i] && geo.recs[i].id) || ""))) return i; return -1; }
    function examSeat(d, mode) {                                               // -> {T, out, u} or null
      var m = findId(d.re); if (m < 0) return null;
      var ax = d.axisRe ? findId(d.axisRe) : m; if (ax < 0) ax = m;
      var A = axisOf(ax); if (!A) return null; A = A.a;
      var v0 = geo.vStart[m], v1 = geo.vStart[m + 1], P = geo.pos, st = Math.max(1, Math.floor((v1 - v0) / 6000)), lo = 1e30, hi = -1e30, k, q;
      for (k = v0; k < v1; k += st) { q = P[3 * k] * A[0] + P[3 * k + 1] * A[1] + P[3 * k + 2] * A[2]; if (q < lo) lo = q; if (q > hi) hi = q; }
      var want = lo + d.frac * (hi - lo), c = [0, 0, 0], n = 0;
      for (k = v0; k < v1; k += st) { q = P[3 * k] * A[0] + P[3 * k + 1] * A[1] + P[3 * k + 2] * A[2]; if (Math.abs(q - want) < 6) { c[0] += P[3 * k]; c[1] += P[3 * k + 1]; c[2] += P[3 * k + 2]; n++; } }
      c = n ? mul(c, 1 / n) : structCentroid(m); if (!c) return null;
      var bb = geo.bodyBox, ref = d.refRe && findId(d.refRe) >= 0 ? structCentroid(findId(d.refRe)) : [(bb.lo[0] + bb.hi[0]) / 2, c[1], (bb.lo[2] + bb.hi[2]) / 2];
      var o = sub(c, ref); o = sub(o, mul(A, LIB.dot(o, A))); if (len(o) < 1e-6) return null; o = unit(o);
      return {T: c, out: o, u: mode === "long" ? unit(sub(A, mul(o, LIB.dot(A, o)))) : unit(LIB.cross(o, A))};
    }
    function applyExam(key, mode) {                                            // -> true when the probe was seated
      var d = EXAMS.filter(function (x) { return x.key === key; })[0]; if (!d || !geo) return false;
      mode = mode || d.mode || S.examMode || "trans";
      var v = examSeat(d, mode); if (!v) { setStatus(d.label + ": not found on this body."); return false; }
      histMark();
      var h = placeRay(add(v.T, mul(v.out, 400)), mul(v.out, -1), true);
      if (!h) { setStatus(d.label + ": no skin above it (cut away?)."); return false; }
      var u0 = LIB.probeFrame(S.N, LIB.REF.long, 0, 0, 0).u, ud = unit(sub(v.u, mul(S.N, LIB.dot(v.u, S.N))));
      S.refKey = "long"; S.rot = Math.round(((Math.atan2(LIB.dot(LIB.cross(u0, ud), S.N), LIB.dot(u0, ud)) / DEG) + 360) % 360);
      S.freq = d.freq; S.depthCm = d.depthCm; S.focusCm = d.depthCm * 0.5; S.mTilt = 0; S.exam = key; S.examMode = mode; S.sel = 0; S.view = "single"; frz.on = false;
      /* a tendon is bright only with the beam square to its fibres (crass1988: isoechoic with muscle 2-7 deg off): in the long axis the
         exam rocks the probe in its plane to the tilt (<= 30 deg) that brings the beam closest to square to the tendon's long axis, as a
         sonographer does ("heel-toe"); the user can rock it off again to see the anisotropy. */
      if (d.square && mode === "long") {
        var ta = axisOf(findId(d.re)), bestT = 0, bestD = 9, tt;
        if (ta) for (tt = -30; tt <= 30; tt += 0.5) { var pf2 = LIB.probeFrame(S.N, LIB.REF.long, S.rot, Math.abs(tt), tt >= 0 ? 0 : 180), dv = Math.abs(LIB.dot(pf2.N, ta.a)); if (dv < bestD - 1e-9) { bestD = dv; bestT = tt; } }
        S.mTilt = Math.round(Math.abs(bestT)); S.mTiltDir = bestT >= 0 ? 0 : 180;
      }
      histNote(true); syncUi(); relayoutViews(); refresh(true); if (modeRefresh) try { modeRefresh(); } catch (eR) {}
      setStatus(d.label + " (" + (mode === "long" ? "long axis" : "short axis") + "): " + d.freq + " MHz, " + d.depthCm + " cm -- typical starting values, rock / tilt for the brightest tendon or fascia.");
      return true;
    }
    function candidatesForClass(clsKey) {
      var out = [], i; if (!geo) return out;
      for (i = 0; i < geo.n; i++) if (classOf(i) === clsKey) out.push({sid: i, name: geo.names[i]});
      out.sort(function (a, b) { return a.name < b.name ? -1 : a.name > b.name ? 1 : 0; });
      return out;
    }
    function applyPreset(key) {
      var d = null, i; for (i = 0; i < PRESETS.length; i++) if (PRESETS[i].key === key) d = PRESETS[i];
      if (!d || !geo) return;
      S.preset = key;
      root.classList.add("ctl-off"); ui.ctlBtn.setAttribute("aria-pressed", "false");   // Q267 (4): collapse the non-imaging controls, reusing the existing Controls toggle
      S.cineMode = "continuous";                                         // defaulted for THIS preset only, never globally (Q257's step cine stays the default elsewhere)
      S.depthCm = d.depthCm; S.dr = d.dr; S.freq = d.freq; S.focusCm = d.depthCm * 0.5;
      syncUi(); setStatus(d.label + ": depth " + d.depthCm + " cm, dynamic range " + d.dr + " dB, " + d.freq + " MHz (typical starting values, not a cited protocol).");
      var cands = candidatesForClass(d.clsKey);
      if (!cands.length) { setStatus(ui.status.textContent + " No " + d.label + " structure found on this body: probe position unchanged."); hideWizard(); refresh(true); return; }
      if (cands.length === 1) { placeAtStructure(cands[0].sid, "A"); setStatus("Centred near " + cands[0].name + "."); hideWizard(); refresh(true); setCine(true); return; }
      showWizard(d, cands);
    }
    /* Q267 (10): the inline wizard strip, only ever shown when there is a REAL question to ask (>=2 candidates). Dismissible;
       dismissing it leaves the depth / dynamic range / CINE already applied above untouched -- only the landmark is skipped. */
    var pendingCands = [];
    function showWizard(d, cands) {
      if (!ui.wizard) return;
      pendingCands = cands; ui.wizQ.textContent = d.question; ui.wizInput.value = ""; renderWizard(""); ui.wizard.hidden = false;
    }
    function hideWizard() { if (ui.wizard) ui.wizard.hidden = true; }
    function renderWizard(q) {
      var ql = String(q || "").trim().toLowerCase(), rows = rankStructs(pendingCands.map(function (c) { return {id: recId(c.sid), name: c.name, sid: c.sid}; }), ql).slice(0, 60);   // Q479
      ui.wizRes.innerHTML = "";
      rows.forEach(function (c) {
        ui.wizRes.appendChild(btn(c.name.replace(/_/g, " "), abbrName(c.sid), function () {
          placeAtStructure(c.sid, "A"); setStatus("Centred near " + c.name + "."); hideWizard(); refresh(true); setCine(true);
        }));
      });
      if (!rows.length) ui.wizRes.appendChild(el("span", {class: "us-status", text: "No match."}));
    }
    /* Q289: the architecture frame of a muscle structure (cached): its id matched to ultrasound_tissues.json "architecture" (side
       suffix and page prefixes stripped; a separately meshed head falls back to its muscle, without the part bands) */
    var archCache = {};
    function archRow(sid) {
      var A = US && US.architecture; if (!A || !geo || sid < 0 || sid >= geo.n || classOf(sid) !== "muscle") return null;
      var id = String((geo.recs[sid] && geo.recs[sid].id) || "").toLowerCase().replace(/_zfill\d+$/, "").replace(/^zan_/, "").replace(/_(l|r)$/, ""), parts = id.split("_"), k;
      for (k = parts.length; k > 0; k--) { var key = parts.slice(0, k).join("_"); if (A.muscles[key]) return withBundle({key: key, row: A.muscles[key], exact: k === parts.length}, parts.slice(k)); }
      /* Q294: a part mesh named around its muscle (Z: "clavicular_part_of_deltoid_muscle", "sternocostal_head_of_pectoralis_major_muscle"):
         the longest architecture key found inside the id; the words around it name the bundle */
      var best = null, i2, j2;
      for (i2 = 0; i2 < parts.length; i2++) for (j2 = parts.length; j2 > i2; j2--) { var k2 = parts.slice(i2, j2).join("_"); if (A.muscles[k2] && (!best || k2.length > best.key.length)) best = {key: k2, i: i2, j: j2}; }
      if (best) return withBundle({key: best.key, row: A.muscles[best.key], exact: false}, parts.slice(0, best.i).concat(parts.slice(best.j)));
      return null;
    }
    function withBundle(m, rest) {                                           // the bundle a separate part mesh stands for (its words match one of the row's bands)
      var b = m.row.parts && m.row.parts.bands, words = rest.filter(function (x) { return x && !/^(part|of|head|muscle|the)$/.test(x); });
      if (!b) return m;
      if (!words.length && m.exact && m.row.parts.whole) words = [m.row.parts.whole];
      if (!words.length) return m;
      var hit = b.filter(function (x) { var nm = String(x[2]).toLowerCase(); return words.some(function (wd) { return nm.indexOf(wd) >= 0; }); })[0];
      if (hit) { var bp = LIB.bandP(m.row, hit[2]); m.bundle = {name: hit[2], p: bp.p, n: bp.n, ins: hit[3] || null}; }
      return m;
    }
    /* Q294: the placed part markers (parts_ui) that anchor a bundle's fibre axis: its origin marker (the origin row naming the bundle)
       and its insertion marker (one naming the bundle, else the insertion complex) -- on the mesh's own side */
    var mkReady = false;
    function anchorFn(key, side) {
      var pc = G.__partsCtl || G.partsCtl, L = pc && pc.anchors ? pc.anchors(key, side) : null; if (!L || !L.length) return null;
      return function (name, ownIns) {
        var words = String(name).toLowerCase().replace(/[()]/g, " ").split(/\s+/).filter(function (x) { return x && !/^(part|head|and|belly|of|the)$/.test(x); });
        var hit = function (m) { var t = (m.n + " " + m.d).toLowerCase(); return words.some(function (wd) { return t.indexOf(wd) >= 0; }); };
        var ins = L.filter(function (m) { return m.ty === "insertion_point"; }), org = L.filter(function (m) { return m.ty === "origin_part" && hit(m); })[0];
        /* Q493: a bundle whose data row gives its OWN insertion direction (the rectus femoris reflected head: "anterior", forward from the acetabular
           rim to join the direct tendon) is not anchored on the whole muscle's markers: since the muscle-level insertion marker (patella) and the
           composite origin marker exist, both heads got the same origin-to-patella axis (0 deg apart) and the reflected head's own direction was lost.
           Only a marker that names the bundle anchors it; otherwise the data's rule (origin side to insertion side of its own mesh) stands. */
        if (ownIns && !ins.filter(hit)[0]) return null;
        var i = ins.filter(hit)[0] || ins.filter(function (m) { return /complex/.test(m.id); })[0] || ins[0];
        return i ? {o: org ? org.xyz : null, i: i.xyz} : null;
      };
    }
    function archOf(sid) {
      var pcR = G.__partsCtl || G.partsCtl; if (!mkReady && pcR && pcR.anchors && pcR.anchors("deltoid", null) !== null) { mkReady = true; archCache = {}; }   // the markers arrived: rebuild with them
      if (archCache[sid] !== undefined) return archCache[sid];
      var m = archRow(sid), ar = null;
      if (m) {
        var bb = geo.bodyBox, cc = structCentroid(sid) || [0, 0, 0], midx = (bb.lo[0] + bb.hi[0]) / 2, R = US.architecture.render || {};
        ar = LIB.archFrame(geo.pos, geo.vStart[sid], geo.vStart[sid + 1], m.row, {prox: trunkPoint(), dirs: {anterior: [0, 0, 1], superior: [0, 1, 0], medial: [midx >= cc[0] ? 1 : -1, 0, 0]},
          half: R.septum_half_mm, gain: R.septum_gain, noParts: !m.exact, bundle: m.bundle || null,
          anchor: anchorFn(m.row.anchor || m.key, (/_(l|r)(_zfill\d+s?)?$/i.exec(String(geo.recs[sid] && geo.recs[sid].id)) || [0, ""])[1].toLowerCase() || null)});
        if (ar) { ar.key = m.key; ar.row = m.row; }
      }
      archCache[sid] = ar; return ar;
    }
    function archLabel(sid) {                                                // the badge line for the structure under the cursor
      if (sid == null || sid < 0 || sid >= 65534 || !geo || classOf(sid) !== "muscle") return "";
      var ar = archOf(sid);
      if (!ar) return " | fibres: generic line of action (mesh long axis), no architecture data";
      var r = ar.row, A = US.architecture, src = (r.pr && r.pr.length ? r.pr.map(function (k) { var x = A.references[k]; return x ? x.cite.split(".")[0] + " PMID " + x.pmid : k; }) : (r.s || []).map(function (i) { return A.sources[i].split(" -- ")[0]; })).join("; ");
      var sep = ar.sheets.length ? "; septa: " + ar.row.septa.map(function (x) { return x.name + " (" + x.refs.map(function (k) { return (A.references[k] || {}).pmid ? "PMID " + A.references[k].pmid : k; }).join(", ") + ")"; }).join("; ") : "";
      var bun = ar.bundle ? "; bundle: " + ar.bundle + " " + Math.round(ar.p / DEG * 10) / 10 + "°, axis " + ar.src : ar.bands && ar.bands[0].a ? "; " + ar.bands.length + " bundles, each with its own axis (" + ar.bands[0].src + ") and pennation" : "";   // Q294
      return " | fibres: " + (r.t || "?") + " " + (ar.bundle ? Math.round(ar.p / DEG * 10) / 10 : r.p0 != null ? r.p0 + "→" + r.p1 : r.p) + "° (" + src + ")" + sep + bun + " -- RULE-BASED layout in this mesh";
    }
    /* ---------- Q320: follow the joint pose ----------
       The page's pose controller bumps window.__poseRev (event "nmsk-pose-rev", the changed structure indices) and exposes the posed /
       rest vertices of every structure it moved (__poseLive(i) / __poseRestPos(i), null for one it never moved). This tool then reads a
       private copy of the package (`geo`, the rest package `geoR` stays untouched for the CT / MR tool) with the moved structures written in,
       sends only those structures to the slicing worker (sh.setPose) and asks for the posed set per slice (R.posed). The raster key carries
       the pose revision; at the model pose the term is empty and the rest vertices are written back, so the rest image is reproduced exactly.
       Per-structure caches (long axis, fibre architecture) are dropped for the moved structures. bodyBox stays the rest one (a reference
       frame for the default seat and the trunk point, not anatomy).
       PROBE: a probe on skin that moved rides with that skin patch (mean displacement of the skin vertices within 25 mm of the seat), then
       is re-seated on the posed skin along the patch's new normal, so it never ends up inside the moved limb. Its in-plane orientation is
       recomputed from the new normal exactly as for a fresh seat. The seat it had at rest is remembered and restored exactly when the pose
       returns to rest, unless the probe was moved by hand meanwhile. */
    var geoR = null, poseU = {seen: 0, rev: 0, posed: false, all: true, dirty: {}, view: null, restSent: {}, restPlace: null, fP: null, fP2: null};
    G.addEventListener && G.addEventListener("nmsk-pose-rev", function (e) {
      var ids = (e && e.detail && e.detail.ids) || [], k; for (k = 0; k < ids.length; k++) poseU.dirty[ids[k]] = 1;
      if (geoR && S.open) refresh();
    });
    function poseTerm() { return poseU.posed ? "pose" + poseU.rev : ""; }
    function boxInto(V, s) {
      var p = V.pos, a = V.vStart[s], b = V.vStart[s + 1], k, c, lo = [1e30, 1e30, 1e30], hi = [-1e30, -1e30, -1e30];
      for (k = a; k < b; k++) for (c = 0; c < 3; c++) { var v = p[3 * k + c]; if (v < lo[c]) lo[c] = v; if (v > hi[c]) hi[c] = v; }
      if (b > a) V.bbox.set([lo[0], lo[1], lo[2], hi[0], hi[1], hi[2]], s * 6);
    }
    function patchOf(P, ids) {                                               // the skin vertices of moved structures within 25 mm of P (indices)
      if (!P) return null;
      var out = [], R = 25, i, k;
      for (i = 0; i < ids.length; i++) {
        var s = ids[i]; if (!geo.skin[s]) continue;
        var b = s * 6; if (P[0] < geo.bbox[b] - R || P[0] > geo.bbox[b + 3] + R || P[1] < geo.bbox[b + 1] - R || P[1] > geo.bbox[b + 4] + R || P[2] < geo.bbox[b + 2] - R || P[2] > geo.bbox[b + 5] + R) continue;
        for (k = geo.vStart[s]; k < geo.vStart[s + 1]; k++) if (Math.hypot(geo.pos[3 * k] - P[0], geo.pos[3 * k + 1] - P[1], geo.pos[3 * k + 2] - P[2]) <= R) out.push(k);
      }
      if (!out.length) return null;
      var c0 = [0, 0, 0]; out.forEach(function (k2) { c0[0] += geo.pos[3 * k2]; c0[1] += geo.pos[3 * k2 + 1]; c0[2] += geo.pos[3 * k2 + 2]; });
      return {k: out, c: [c0[0] / out.length, c0[1] / out.length, c0[2] / out.length]};
    }
    function rideSeat(P, N, pt) {                                             // -> {P, N, struct} on the posed skin, or null
      var c1 = [0, 0, 0]; pt.k.forEach(function (k2) { c1[0] += geo.pos[3 * k2]; c1[1] += geo.pos[3 * k2 + 1]; c1[2] += geo.pos[3 * k2 + 2]; });
      var n = pt.k.length, d = [c1[0] / n - pt.c[0], c1[1] / n - pt.c[1], c1[2] / n - pt.c[2]];
      if (Math.hypot(d[0], d[1], d[2]) < 1e-6) return null;
      var P1 = [P[0] + d[0], P[1] + d[1], P[2] + d[2]], N1 = LIB.smoothNormal(geo, P1, 15, N);
      if (!N1 || !(Math.hypot(N1[0], N1[1], N1[2]) > 0.5)) N1 = N;
      if (LIB.dot(N1, N) < 0) N1 = [-N1[0], -N1[1], -N1[2]];
      var h = LIB.skinHit(geo, [P1[0] + N1[0] * 40, P1[1] + N1[1] * 40, P1[2] + N1[2] * 40], [-N1[0], -N1[1], -N1[2]], null);
      if (!h || h.t > 80) return {P: P1, N: N1, struct: -1};
      var N2 = LIB.smoothNormal(geo, h.point, 15, N1); if (LIB.dot(N2, N1) < 0) N2 = [-N2[0], -N2[1], -N2[2]];
      return {P: h.point, N: N2, struct: h.struct};
    }
    function syncPose() {                                                     // -> true when the geometry changed
      var rev = G.__poseRev | 0, liveF = G.__poseLive, restF = G.__poseRestPos;
      if (!geoR || rev === poseU.seen || typeof liveF !== "function") return false;
      var atRest = !!G.__poseAtRest, ids = [], i;
      if (poseU.all) { for (i = 0; i < geoR.n; i++) if (liveF(i)) ids.push(i); poseU.all = false; }
      else ids = Object.keys(poseU.dirty).map(Number);
      poseU.dirty = {}; poseU.seen = rev;
      if (!ids.length) return false;
      if (!poseU.view) { poseU.view = Object.assign({}, geoR, {pos: new Float32Array(geoR.pos), bbox: new Float32Array(geoR.bbox)}); geo = poseU.view; }
      var V = poseU.view, wasPosed = poseU.posed;
      if (!wasPosed && !atRest) poseU.restPlace = S.P ? {P: S.P, N: S.N, st: S.skinStruct, P2: S.P2, N2: S.N2, st2: S.skinStruct2} : null;
      if (poseU.restPlace && ((poseU.fP && S.P !== poseU.fP) || (poseU.fP2 && S.P2 !== poseU.fP2))) poseU.restPlace = null;   // moved by hand while posed
      var pA = patchOf(S.P, ids), pB = S.ab ? patchOf(S.P2, ids) : null, sent = [], live = [], rest = [];
      ids.forEach(function (s) {
        var L = liveF(s), Rr = restF ? restF(s) : null, a = V.vStart[s] * 3, b = V.vStart[s + 1] * 3;
        if (!L || L.length !== b - a) return;
        var first = !poseU.restSent[s];
        if (first) {                                                          // the package's own vertices ARE the rest unless it was read while posed (three.js engine)
          var g0 = geoR.pos.subarray(a, b), useR = false, k;
          if (Rr && Rr.length === b - a) for (k = 0; k < g0.length; k++) if (Math.abs(Rr[k] - g0[k]) > 1e-3) { useR = true; break; }
          poseU.restSent[s] = useR ? Rr : 1;
        }
        var rs = poseU.restSent[s] === 1 ? geoR.pos.subarray(a, b) : poseU.restSent[s];
        V.pos.set(atRest ? rs : L, a); boxInto(V, s);
        sent.push(s); live.push(new Float32Array(L)); rest.push(first && rs !== 1 && poseU.restSent[s] !== 1 ? new Float32Array(rs) : null);
        delete axisCache[s]; delete archCache[s]; delete genCache[s];
      });
      if (sent.length && sh.setPose) sh.setPose({ids: sent, live: live, rest: rest});
      poseU.posed = !atRest; poseU.rev = rev; axisCache.__follow = null; lastOverlayKey = "";
      if (atRest && poseU.restPlace) {                                        // back at the model pose: the seat it had there, exactly
        var rp = poseU.restPlace; S.P = rp.P; S.N = rp.N; S.skinStruct = rp.st; if (rp.P2) { S.P2 = rp.P2; S.N2 = rp.N2; S.skinStruct2 = rp.st2; }
        poseU.restPlace = null; poseU.fP = poseU.fP2 = null;
      } else {
        var sa = pA && rideSeat(S.P, S.N, pA), sb = pB && rideSeat(S.P2, S.N2, pB);
        if (sa) { S.P = sa.P; S.N = sa.N; if (sa.struct >= 0) S.skinStruct = sa.struct; }
        if (sb) { S.P2 = sb.P; S.N2 = sb.N; if (sb.struct >= 0) S.skinStruct2 = sb.struct; }
        poseU.fP = S.P; poseU.fP2 = S.P2;
        if (atRest) poseU.restPlace = null;
      }
      return true;
    }
    function axisOf(sid) {
      if (sid < 0 || sid >= geo.n) return null;
      var a = axisCache[sid];
      if (a === undefined) { a = LIB.pcaAxis(geo.pos, geo.vStart[sid], geo.vStart[sid + 1]); axisCache[sid] = a; }
      return a;
    }
    /* Q407: a thin sheet (fascia, septum, retinaculum: render 'sheet') has no fibre axis for the kernel -- its collagen runs in several
       directions in its own plane, and how bright it is with the beam's angle is already its SPECULAR interface (spec_sigma_deg). With
       the mesh's long axis it was textured as a tendon and dimmed by tendon anisotropy against an axis that lies IN the sheet. */
    function axisOfSim(sid) { return geo && geo.render && geo.render[sid] === 1 ? null : axisOf(sid); }

    /* ---------- probe placement on the skin ---------- */
    function cutKeep() {
      var c = api.cut(); if (!c) return null;
      var l = Math.hypot(c[0], c[1], c[2]) || 1, n = [c[0] / l, c[1] / l, c[2] / l], k = c[3] / l, th = api.cutSlab ? api.cutSlab() : 0;
      return function (p) { var d = n[0] * p[0] + n[1] * p[1] + n[2] * p[2] + k; return d >= -0.5 && (th <= 0 || d <= th + 0.5); };
    }
    function placeRay(o, d, quiet) {                                          // ray in root-local atlas mm -> sets P, N
      if (!geo) return null;
      var h = LIB.skinHit(geo, o, LIB.unit(d), cutKeep());
      if (!h) { if (!quiet) setStatus("No skin under that point (the ray misses the body, or the skin there is cut away)."); return null; }
      var nrm = LIB.smoothNormal(geo, h.point, 15, null, h.struct);
      if (LIB.dot(nrm, d) > 0) nrm = [-nrm[0], -nrm[1], -nrm[2]];             // outward = facing the viewer
      S.P = h.point; S.N = nrm; S.skinStruct = h.struct; axisCache.__follow = null;
      return h;
    }
    function abdomenPlacement() {                                              // first open: the anterior upper abdomen on the midline (62 % of the body height), a useful acoustic window on every page
      var bb = geo.bodyBox, cx = (bb.lo[0] + bb.hi[0]) / 2, cy = bb.lo[1] + 0.62 * (bb.hi[1] - bb.lo[1]), cz = (bb.lo[2] + bb.hi[2]) / 2;
      return placeRay([cx, cy, bb.hi[2] + 600], [0, 0, -1], true);
    }
    /* Q267 (4/5): nearest skin point to an arbitrary 3-D point P -- NOT a single fixed-direction ray (abdomenPlacement /
       defaultPlacement already do that, from directly above or from the camera eye), but a small fixed set of candidate
       directions, each cast as a ray from far outside the body TOWARD P (same LIB.skinHit() every placement already
       uses), keeping whichever hit lands closest to P. Good enough to seat a probe near a landmark that is not
       necessarily visible from "straight down" or "from the camera" -- still a geometric approximation the clinician
       can move afterward with "Place on skin", never claimed as exact. */
    var NEAREST_DIRS = (function () {
      var out = [], ax = [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], a, b, c;
      ax.forEach(function (d) { out.push(d); });
      for (a = -1; a <= 1; a += 2) for (b = -1; b <= 1; b += 2) for (c = -1; c <= 1; c += 2) out.push(LIB.unit([a, b, c]));
      return out;
    })();
    function nearestSkin(P) {
      if (!geo) return null;
      var best = null, i;
      for (i = 0; i < NEAREST_DIRS.length; i++) {
        var d = NEAREST_DIRS[i], o = [P[0] + d[0] * 700, P[1] + d[1] * 700, P[2] + d[2] * 700];
        var h = LIB.skinHit(geo, o, [-d[0], -d[1], -d[2]], null);
        if (h) { var dd = Math.hypot(h.point[0] - P[0], h.point[1] - P[1], h.point[2] - P[2]); h.out = d; h.dd = dd; if (!best || dd < best.dd) best = {h: h, dd: dd}; }   // Q273: h.out = the side the ray came from (outside the body), h.dd = how far the seat is from P
      }
      return best ? best.h : null;
    }
    /* Q273: seat slot B on the skin nearest to A's mirror image. The outward normal is taken from the ray that FOUND the skin
       (it always comes from outside the body) -- Q267 oriented it "away from the mirrored point", which inverted the probe
       whenever the mirror image itself lay outside the body (an arm hanging away from the trunk): B then started under the
       skin and the B-mode read NO SKIN CONTACT. Returns the snap distance (mm) or null when no skin was found at all. */
    function seatMirrorB() {
      if (!S.P) return null;
      var M = mirrorPoint(S.P), h = nearestSkin(M); if (!h) return null;
      var nrm = LIB.smoothNormal(geo, h.point, 15, null, h.struct);
      if (LIB.dot(nrm, h.out) < 0) nrm = [-nrm[0], -nrm[1], -nrm[2]];
      S.P2 = h.point; S.N2 = nrm; S.skinStruct2 = h.struct; S.abSnapMm = h.dd;
      return h.dd;
    }
    /* structure centroid, cheap (stride-sampled like LIB.pcaAxis) -- used only to pick a landmark point, not a measurement */
    function structCentroid(sid) {
      var v0 = geo.vStart[sid], v1 = geo.vStart[sid + 1], step = Math.max(1, Math.floor((v1 - v0) / 400)), k, cx = 0, cy = 0, cz = 0, m = 0;
      for (k = v0; k < v1; k += step) { cx += geo.pos[3 * k]; cy += geo.pos[3 * k + 1]; cz += geo.pos[3 * k + 2]; m++; }
      return m ? [cx / m, cy / m, cz / m] : null;
    }
    function placeAtStructure(sid, slot) {
      var c = structCentroid(sid); if (!c) return false;
      var h = nearestSkin(c); if (!h) return false;
      var nrm = LIB.smoothNormal(geo, h.point, 15, null, h.struct);
      if (slot !== "B") frz.on = false;                                      // Q479: a new site, not an edit of the frozen plane
      var outward = sub(h.point, c); if (LIB.dot(nrm, outward) < 0) nrm = [-nrm[0], -nrm[1], -nrm[2]];
      if (slot === "B") { S.P2 = h.point; S.N2 = nrm; S.skinStruct2 = h.struct; } else { S.P = h.point; S.N = nrm; S.skinStruct = h.struct; }
      return true;
    }
    function defaultPlacement(fromView) {                                      // "Screen centre": the skin under the centre of the 3D view
      if (!fromView && abdomenPlacement()) return;
      var v = api.view(), o = v.eye, d = [v.target[0] - v.eye[0], v.target[1] - v.eye[1], v.target[2] - v.eye[2]];
      if (!placeRay(o, d, true)) abdomenPlacement();
    }
    var modeArm = false;                                                 // Q272: the US workspace mode keeps "place on skin" armed after every tap
    function onPlaceClick(e) {
      var NT = G.NMSKClinicalTool; if (NT && NT.armFn && NT.active) return false;   // Q411: a tap the needle tool armed (the scan mode's injection section) is its own
      if (!S.open || (!S.placing && !S.pick3d) || !geo) return false;
      var r = api.ray(e);
      if (S.pick3d) {                                                         // choose the organ to follow
        S.pick3d = false; if (ui.pickBtn) ui.pickBtn.setAttribute("aria-pressed", "false");
        var h = api.pick(e);
        if (h && h.i != null) setFollow(h.i); else setStatus("Nothing picked.");
        return true;
      }
      var hit;
      if (S.ab && S.placeSlot === "B") {                                 // Q267 (5): "Place on skin" routes to whichever slot is currently armed
        hit = placeRay2(r.o, r.d, "B");
      } else { histMark(); hit = placeRay(r.o, r.d); if (hit) histNote(false); }   // Q383: a tap that moves the probe is a step of the page history (the click's own commit records it)
      S.placing = !!modeArm; syncUi();
      if (hit) { S.sel = 0; refresh(true); }
      return true;
    }
    function placeRay2(o, d, slot, quiet) {                              // Q267 (5): same as placeRay(), but writes into the B slot instead of S.P/S.N
      if (!geo) return null;
      var h = LIB.skinHit(geo, o, LIB.unit(d), cutKeep());
      if (!h) { if (!quiet) setStatus("No skin under that point (the ray misses the body, or the skin there is cut away)."); return null; }
      var nrm = LIB.smoothNormal(geo, h.point, 15, null, h.struct);
      if (LIB.dot(nrm, d) > 0) nrm = [-nrm[0], -nrm[1], -nrm[2]];
      S.P2 = h.point; S.N2 = nrm; S.skinStruct2 = h.struct;
      return h;
    }
    /* ---------- Q294 / Q383: direct probe handling on the 3-D view ----------
       A press that starts ON the drawn transducer and is held drags it over the skin; a press anywhere else is the engine's own
       (camera / whole scene), exactly as before. No arming step.
       - "On the transducer" (Q383) is a real hit test: the housing as drawn (every section of probeShape, at the selected frame's pose
         and seat) is projected to the screen, its convex hull is the target, with a margin for a finger (and a minimum target size
         when the transducer is only a few pixels long, as in the small 3-D thumbnail). A transducer hidden behind the body is not a
         target. Q294 tested a 36 / 46 px band along the lowest 30 mm only.
       - The CONTACT REFERENCE POINT (the centre of the face, where the transducer touches the skin; drawn as a dot, see overlayItems)
         follows the pointer: every move casts the pointer's ray -- shifted by the offset the press had from the contact point, so the
         transducer does not jump under the finger -- onto the skin mesh (placeRay: nearest hit, 15 mm area-weighted normal) and
         re-seats the transducer there. Rotation about the contact normal and the tilt stay as set. A ray that misses the skin
         changes nothing: the transducer stays at its last valid contact.
       - The camera and the model never move during such a drag (the events are taken in the capture phase and stopped).
       - One drag = one step of the page history (provider "us_probe" below).
       A small pad beside the probe: rotate 15 deg either way, tilt 5 deg per tap toward the marker / away / heel / toe, upright.
       Taps, never a slider (the owner's mobile rule). The pad hides when the probe is off screen, covered, or being dragged. */
    var drag = {on: false, id: null, last: 0, moved: 0, swallow: 0, slot: "A", ox: 0, oy: 0}, livePose = null, hdl = null;
    function probeTip() {
      if (!S.P) return null;
      /* Q499: a paused CINE draws the probe on its path frame. A seat moved by hand beyond the part's window (dragged from the thigh to the groin) is
         up to ~80 mm from that frame, so the pad sat on bare skin at the seat while the drawn probe was elsewhere: a drag from the pad grabbed nothing
         and orbited the camera (q294 J, JL run). The pad and the grab go with the probe as drawn. */
      var at = S.P;
      if (frzOn() && !drag.on && !S.ab) { var d = drawnProbes()[0]; if (d && d.O && dist3(d.O, S.P) > 30) at = d.O; }
      var p = api.toScreen(at); return p && isFinite(p[0]) ? p : null;
    }
    function probeGrip() { var fr = frames[S.sel] || frames[0]; if (!fr || !S.P) return null; var p = api.toScreen(toWorld(fr.O, fr.pf, 0, (fr.sim ? fr.sim.ysk : 0) - 30, 0)); return p && isFinite(p[0]) ? p : null; }
    function drawnProbes() {                                                   // the transducer(s) as drawn now: the selected frame's pose and seat (both slots in A / B)
      var out = [], f;
      if (S.ab) { [0, 1].forEach(function (i) { f = frames[i]; if (f) out.push({slot: i ? "B" : "A", O: f.O, pf: f.pf, geom: f.geom, ysk: f.sim ? f.sim.ysk : 0}); }); return out; }
      if (livePose) return [{slot: "A", O: livePose.O, pf: livePose.pf, geom: livePose.geom, ysk: 0}];
      f = frames[S.sel] || frames[0];
      return f ? [{slot: "A", O: f.O, pf: f.pf, geom: f.geom, ysk: f.sim ? f.sim.ysk : 0}] : [];
    }
    function contactOf(d) { return toWorld(d.O, d.pf, 0, d.ysk, 0); }          // the contact reference point: the centre of the face at the skin seat
    function hull2(pts) {                                                      // convex hull (monotone chain) of screen points
      var p = pts.slice().sort(function (a, b) { return a[0] - b[0] || a[1] - b[1]; }), n = p.length, h = [], i, lo;
      if (n < 3) return p;
      function cr(o, a, b) { return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]); }
      for (i = 0; i < n; i++) { while (h.length >= 2 && cr(h[h.length - 2], h[h.length - 1], p[i]) <= 0) h.pop(); h.push(p[i]); }
      lo = h.length + 1;
      for (i = n - 2; i >= 0; i--) { while (h.length >= lo && cr(h[h.length - 2], h[h.length - 1], p[i]) <= 0) h.pop(); h.push(p[i]); }
      h.pop(); return h;
    }
    function hullDist(h, x, y) {                                               // 0 inside the polygon, else the distance to its outline (px)
      var n = h.length, i, inside = n >= 3, best = 1e9;
      for (i = 0; i < n; i++) {
        var a = h[i], b = h[(i + 1) % n], ex = b[0] - a[0], ey = b[1] - a[1], L2 = ex * ex + ey * ey, t = L2 > 0 ? Math.max(0, Math.min(1, ((x - a[0]) * ex + (y - a[1]) * ey) / L2)) : 0;
        best = Math.min(best, Math.hypot(x - a[0] - ex * t, y - a[1] - ey * t));
        if (ex * (y - a[1]) - ey * (x - a[0]) < 0) inside = false;
      }
      return inside ? 0 : best;
    }
    function probeOutline(d) {                                                 // -> {hull, tip, w, h}: the drawn housing on screen
      var sh2 = probeShape(d.geom), pts = [], i, j, K = 10, tip = api.toScreen(contactOf(d));
      if (!tip || !isFinite(tip[0]) || !isFinite(tip[1])) return null;
      for (i = 0; i < sh2.st.length; i++) for (j = 0; j < K; j++) {
        var q = ringPt(sh2.st[i][1], sh2.st[i][2], 2 * Math.PI * j / K), p = api.toScreen(toWorld(d.O, d.pf, q[0], d.ysk - sh2.st[i][0], q[1]));
        if (p && isFinite(p[0]) && isFinite(p[1])) pts.push([p[0], p[1]]);
      }
      if (pts.length < 3) return null;
      var h = hull2(pts), x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
      h.forEach(function (p2) { x0 = Math.min(x0, p2[0]); x1 = Math.max(x1, p2[0]); y0 = Math.min(y0, p2[1]); y1 = Math.max(y1, p2[1]); });
      return {hull: h, tip: [tip[0], tip[1]], w: x1 - x0, h: y1 - y0};
    }
    function probeHit(x, y, touch) {                                           // -> {slot, dist, tip, margin} when (x, y) is on a drawn transducer, else null
      var best = null;
      drawnProbes().forEach(function (d) {
        var o = probeOutline(d); if (!o) return;
        var m = touch ? 18 : 7, need = touch ? 48 : 30, small = Math.min(o.w, o.h);
        if (small + 2 * m < need) m = (need - small) / 2;                      // a transducer of a few pixels still gets a usable target
        var dist = hullDist(o.hull, x, y); if (dist > m) return;
        var r = null; try { r = api.ray({clientX: x, clientY: y}); } catch (eR) {}
        if (r && geo) {                                                        // not a target when the body lies in front of it along this ray
          var dir = LIB.unit(r.d), tp = LIB.dot(sub(toWorld(d.O, d.pf, 0, d.ysk - 20, 0), r.o), dir), h = LIB.skinHit(geo, r.o, dir, cutKeep());
          if (h && h.t < tp - 45) return;
        }
        if (!best || dist < best.dist) best = {slot: d.slot, dist: dist, tip: o.tip, margin: m};
      });
      return best;
    }
    function nearProbe(x, y, touch) { return !!probeHit(x, y, touch); }
    /* Q383: the page history. Only moves made BY HAND (a drag, a tap on the skin, "Screen centre") are steps; the automatic seat on
       opening, a preset's seat and a seat riding a joint pose are not. The provider reads null while the tool is closed and until the
       first hand move of a session, and null stands for the seat the transducer had before that move -- so opening the tool adds no
       step, and a workspace mode that opened the tool owns the field (Q329: its entries fold away when the mode is left). */
    var histPose = null, histBase = null;
    function seatNow() { return S.P ? {P: S.P.map(function (v) { return Math.round(v * 1000) / 1000; }), N: S.N.map(function (v) { return Math.round(v * 1e5) / 1e5; }), st: S.skinStruct == null ? -1 : S.skinStruct} : null; }
    function histMark() { if (!histPose && !histBase) histBase = seatNow(); }  // before a hand move: the seat to come back to
    function histNote(now) {                                                   // after it
      var s = seatNow(); if (!s) return;
      histPose = histBase && JSON.stringify(histBase) === JSON.stringify(s) ? null : s;
      try { if (now && G.NMSKHistory && G.NMSKHistory.commit) G.NMSKHistory.commit(); } catch (eH) {}
    }
    function histApply(v) {
      if (!S.open) return;
      var s = v || histBase; if (!s || !s.P) { histPose = null; return; }
      if (!histBase) histBase = seatNow();
      S.P = s.P.slice(); S.N = s.N.slice(); S.skinStruct = s.st; axisCache.__follow = null; histPose = v ? s : null;
      S.sel = S.mode === "star" ? 0 : S.sel; if (ui.modeBtn1) syncUi(); refresh(true); placeHandles();
    }
    try { if (G.NMSKHistory && G.NMSKHistory.register) G.NMSKHistory.register("us_probe", {get: function () { return S.open ? histPose : null; }, set: histApply}); } catch (eReg) {}
    function dragTo(e) {
      var r = api.ray({clientX: e.clientX + drag.ox, clientY: e.clientY + drag.oy}), h = drag.slot === "B" ? placeRay2(r.o, r.d, "B", true) : placeRay(r.o, r.d, true); if (!h) return false;
      drag.moved++;
      if (drag.slot !== "B") {
        if (S.cine || frzOn()) { var hp = poseOf(heldSpec()); livePose = {O: hp.O, pf: hp.pf, geom: curGeom()}; }   // Q479: the drawn probe has the plane of the live image
        else livePose = {O: S.P.slice(), pf: basedFrame(S.N, S.rot, S.mode === "star" ? 0 : S.mTilt, S.mTiltDir), geom: curGeom()};
      }
      if (S.cine) overlayPaced(); else updateOverlay();
      if (S.cine && !contState.active && drag.slot !== "B") liveUnderFinger(); else refresh();
      return true;
    }
    function onDragDown(e) {
      if (!S.open || !S.P || !geo || drag.on || e.button > 0 || e.target !== api.canvas || S.pick3d) return;
      /* Q493: in the small 3-D thumbnail (a phone's scan mode: 88 px for the whole body) the finger margin around the drawn transducer covered much of the
         thumbnail, so a tap meant to PLACE the probe was taken as a grab of it and nothing moved. There a press is a tap (it places); the drag and the pad
         belong to the big 3-D view, as the pad already does (same size limit as placeHandles). */
      var cvD = api.canvas.getBoundingClientRect(); if (cvD.width < 200 || cvD.height < 160) return;
      var hit = probeHit(e.clientX, e.clientY, e.pointerType === "touch"); if (!hit) return;
      drag.on = true; drag.id = e.pointerId; drag.moved = 0; drag.last = 0; drag.slot = hit.slot; drag.ox = hit.tip[0] - e.clientX; drag.oy = hit.tip[1] - e.clientY;
      if (S.ab) { S.placeSlot = hit.slot; syncUi(); }
      try { if (G.NMSKHistory && G.NMSKHistory.commit) G.NMSKHistory.commit(); } catch (eH) {}   // what was pending is its own step
      if (drag.slot !== "B") histMark();
      e.preventDefault(); e.stopImmediatePropagation();
      try { api.canvas.setPointerCapture(e.pointerId); } catch (eC) {}
      if (hdl) hdl.hidden = true;
      setStatus("Sliding the probe over the skin ...");
    }
    function onDragMove(e) {
      if (!drag.on || e.pointerId !== drag.id) return;
      e.preventDefault(); e.stopImmediatePropagation();
      var now = Date.now(); if (now - drag.last < 45) return; drag.last = now; dragTo(e);
    }
    function onDragUp(e) {
      if (!drag.on || e.pointerId !== drag.id) return;
      e.preventDefault(); e.stopImmediatePropagation();
      if (e.type === "pointerup") dragTo(e);
      drag.on = false; drag.swallow = Date.now(); if (!S.cine && !frzOn()) S.sel = 0; refresh(true); setStatus();   // Q489: a step CINE keeps the plane it is on: picture 1 still had the image of the seat before the move, and it was shown until the new one was ready
      if (drag.slot !== "B" && drag.moved) histNote(true);
      placeHandles();
    }
    function blockTouch(e) { if (drag.on) { e.stopImmediatePropagation(); if (e.cancelable) e.preventDefault(); } }
    document.addEventListener("pointerdown", onDragDown, true);
    document.addEventListener("pointermove", onDragMove, true);
    document.addEventListener("pointerup", onDragUp, true); document.addEventListener("pointercancel", onDragUp, true);
    ["touchstart", "touchmove", "touchend"].forEach(function (t) { document.addEventListener(t, blockTouch, {capture: true, passive: false}); });
    document.addEventListener("click", function (e) { if (Date.now() - drag.swallow < 450 && e.target === api.canvas) { drag.swallow = 0; e.stopImmediatePropagation(); e.preventDefault(); } }, true);
    function tiltBy(dirDeg, deg) {                                            // add `deg` of lean toward dirDeg to the current tilt vector
      var d0 = S.mTiltDir * DEG, x = Math.cos(d0) * S.mTilt + Math.cos(dirDeg * DEG) * deg, y = Math.sin(d0) * S.mTilt + Math.sin(dirDeg * DEG) * deg, m = Math.hypot(x, y);
      if (m < 0.5) { S.mTilt = 0; } else { S.mTilt = Math.min(45, Math.round(m)); S.mTiltDir = Math.round(((Math.atan2(y, x) / DEG) % 360 + 360) % 360); }
      syncUi(); refresh(true);
    }
    function buildHandles() {
      if (hdl) return hdl;
      var mk = function (id, txt, title, fn) { var b = el("button", {type: "button", id: id, text: txt, title: title, "aria-label": title}); b.addEventListener("click", function (e) { e.stopPropagation(); fn(); placeHandles(); }); return b; };
      hdl = el("div", {id: "us-hdl", class: "us-hdl", role: "group", "aria-label": "Probe: rotate and tilt"}, [
        mk("us-h-rl", "⟲", "Rotate the probe 15° counter-clockwise", function () { rotateBy(15); }),
        mk("us-h-th", "▲", "Tilt 5° toward the heel (fan the image plane)", function () { tiltBy(90, 5); }),
        mk("us-h-rr", "⟳", "Rotate the probe 15° clockwise", function () { rotateBy(-15); }),
        mk("us-h-tm", "◀", "Tilt 5° toward the marker end (rock)", function () { tiltBy(180, 5); }),
        mk("us-h-t0", "⊙", "Upright: no tilt", function () { S.mTilt = 0; syncUi(); refresh(true); }),
        mk("us-h-ta", "▶", "Tilt 5° away from the marker (rock)", function () { tiltBy(0, 5); }),
        el("span", {class: "us-h-tilt", id: "us-h-val"}),
        mk("us-h-tt", "▼", "Tilt 5° toward the toe (fan the image plane)", function () { tiltBy(270, 5); }),
        el("span", {class: "us-h-tilt", id: "us-h-rot"})]);
      hdl.hidden = true; document.body.appendChild(hdl);
      return hdl;
    }
    function placeHandles() {
      if (!hdl) buildHandles();
      var p = S.open && S.P && !drag.on ? probeTip() : null, cv = api.canvas && api.canvas.getBoundingClientRect ? api.canvas.getBoundingClientRect() : null;
      if (!p || !cv || !(cv.width >= 200 && cv.height >= 160) || p[0] < cv.left || p[0] > cv.right || p[1] < cv.top || p[1] > cv.bottom) { hdl.hidden = true; return; }
      hdl.hidden = false; hdl.style.visibility = "hidden";
      var under = document.elementFromPoint(p[0], p[1]);
      if (under !== api.canvas && !(under && hdl.contains(under))) { hdl.hidden = true; hdl.style.visibility = ""; return; }
      var w = hdl.offsetWidth || 120, h = hdl.offsetHeight || 120, x = p[0] + 58, y = p[1] - h / 2;
      if (x + w > cv.right - 4) x = p[0] - 58 - w;
      if (contState.active && S.motion) { x = cv.left + 6; y = cv.top + 6; }   // Q479: during a travelling CINE the pad stays in the corner of the 3-D view (the probe runs away from under it)
      x = Math.max(cv.left + 4, Math.min(cv.right - w - 4, x)); y = Math.max(cv.top + 4, Math.min(cv.bottom - h - 4, y));
      hdl.style.left = Math.round(x) + "px"; hdl.style.top = Math.round(y) + "px"; hdl.style.visibility = "";
      var tv = document.getElementById("us-h-val"), rv = document.getElementById("us-h-rot");
      if (tv) tv.textContent = S.mTilt ? S.mTilt + "°" : "0°"; if (rv) rv.textContent = Math.round(S.rot) + "°";
    }
    setInterval(function () { if (S.open || (hdl && !hdl.hidden)) placeHandles(); }, 300);
    function setFollow(sid) {
      S.followSid = sid; S.followName = geo.names[sid] || ""; var a = LIB.pcaAxis(geo.pos, geo.vStart[sid], geo.vStart[sid + 1]);
      S.follow = !!a; if (!a) setStatus("That structure has too few vertices for a long axis."); else setStatus("Following " + S.followName + " (long axis from PCA, elongation " + a.elong.toFixed(1) + ")");
      syncUi(); refresh(true);
      if (S.motion === "track") { S.cineMode = "continuous"; setCine(false); setCine(true); }   // Q289: the structure to track was just picked
    }

    /* ---------- frames ---------- */
    function orientRef() { return LIB.REF[S.refKey] || LIB.REF.long; }
    function probeW() { return S.widths[S.probe]; }
    function curGeom() {
      var p = US.probes[S.probe];
      return LIB.fanGeom(S.probe, probeW(), p.radius_mm, p.fan_deg, S.depthCm * 10);
    }
    function sweepRot(tilt, dir) {                                            // follow-the-organ rotation (or the user's)
      if (S.follow && S.followSid >= 0) {
        var ax = LIB.pcaAxis(geo.pos, geo.vStart[S.followSid], geo.vStart[S.followSid + 1]);
        if (ax) { var b = LIB.followRotation(S.N, orientRef(), tilt, dir, ax.a); return {rot: b.rot - 0, sign: b.sign, axis: ax}; }
      }
      return {rot: S.rot, sign: S.sign, axis: null};
    }
    function frameSpecs() {
      if (clip.on) return [{id: 0, tilt: 0, dir: 0, off: 0, label: clip.oop ? "needle, out of plane" : "needle, in plane", short: "needle"}];   // Q325
      if (S.ab) {                                                        // Q267 (5): two independent placements, EVERY other control shared (depth/freq/gain/rotation/tilt/direction -- the same S.rot/S.mTilt/S.mTiltDir sliders the sweep mode already exposes)
        return [{id: 0, tilt: S.mTilt, dir: S.mTiltDir, off: 0, P: S.P, N: S.N, label: "A", short: "A"},
          {id: 1, tilt: S.mTilt, dir: S.mTiltDir, off: 0, P: S.P2 || S.P, N: S.N2 || S.N, label: "B", short: "B"}];
      }
      var out = [], i;
      if (S.mode === "star") {
        LIB.starTilts(S.tilt).forEach(function (t) { out.push({id: t.id, tilt: t.tilt, dir: t.dir, off: 0, short: t.short, label: t.id === 0 ? "90° (perpendicular)" : "tilt " + S.tilt + "° " + t.name}); });
      } else {
        var sr = sweepRot(S.mTilt, S.mTiltDir), step = spacing(), offs = LIB.sweepOffsets(S.n, step, S.centered, sr.sign);
        for (i = 0; i < S.n; i++) out.push({id: i, tilt: S.mTilt, dir: S.mTiltDir, off: offs[i], rotOverride: sr.rot, label: "#" + (i + 1) + "  " + (offs[i] >= 0 ? "+" : "−") + Math.abs(Math.round(offs[i] * 10) / 10) + " mm", short: "#" + (i + 1) + " " + (offs[i] >= 0 ? "+" : "\u2212") + Math.abs(Math.round(offs[i])) + " mm"});
      }
      if (frzOn() && out[S.sel]) { var fz = frzSpec(); fz.id = out[S.sel].id; out[S.sel] = fz; }   // Q479: a new depth, turn or seat re-slices the plane the CINE is frozen on
      return out;
    }
    function spacing() { return S.byTotal ? (S.n > 1 ? S.total / (S.n - 1) : S.total) : S.spacing; }
    /* Q294: the tilt handles lean the probe in EVERY mode: in the tilt star the user's tilt (S.mTilt toward S.mTiltDir) is the star's
       centre and the eight star tilts are taken about it; in the sweep / A-B modes it is the frames' own tilt (as before) */
    function starBase() { return S.mode === "star" && !S.ab && S.mTilt > 0; }
    function basedFrame(N0, rot, tilt, dir) {
      if (!starBase()) return LIB.probeFrame(N0, orientRef(), rot, tilt, dir);
      var b0 = LIB.probeFrame(N0, orientRef(), rot, S.mTilt, S.mTiltDir);
      return tilt ? LIB.probeFrame(b0.N, b0.u, 0, tilt, dir) : b0;
    }
    function poseOf(spec) {
      var rot = spec.rotOverride != null ? spec.rotOverride : S.rot;
      var P0 = spec.P || S.P, N0 = spec.N || S.N;                        // Q267 (5): an A/B-slot spec carries its OWN placement; every other spec still falls back to the single shared S.P/S.N exactly as before
      var pf = basedFrame(N0, rot, spec.tilt, spec.dir);
      var O = [P0[0] + pf.e[0] * spec.off, P0[1] + pf.e[1] * spec.off, P0[2] + pf.e[2] * spec.off], shift = 0;
      if (spec.off !== 0 && geo) {                                              // re-seat on the skin by sliding the face along the beam axis (stays in the same image plane, so planes stay parallel)
        var o2 = [O[0] + pf.N[0] * 60, O[1] + pf.N[1] * 60, O[2] + pf.N[2] * 60], h = LIB.skinHit(geo, o2, pf.b, null);
        if (h && h.t < 140) { shift = h.t - 60; O = h.point; }
      }
      return {pf: pf, O: O, shift: shift};
    }
    function visMask() {
      var m = new Uint8Array(geo.n), i; for (i = 0; i < geo.n; i++) { var v = true; try { v = !!api.visible(i); } catch (e) {} m[i] = v ? 1 : 0; } return m;
    }
    function quality(idx) {
      if (S.ab) return {maxDim: 440, maxLines: 256};                     // Q267 (5): always exactly 2 slots, both full quality
      if (S.mode === "star") return idx === S.sel ? {maxDim: 480, maxLines: 256} : {maxDim: 320, maxLines: 192};
      return S.n <= 4 ? {maxDim: 440, maxLines: 256} : S.n <= 6 ? {maxDim: 380, maxLines: 224} : {maxDim: 320, maxLines: 192};
    }
    function refFrame(spec) {                                                   // fixed frame of the whole star / sweep: the centre (perpendicular) frame, or the sweep's own tilt
      var N0 = spec.N || S.N, P0 = spec.P || S.P;
      var rot = spec.rotOverride != null ? spec.rotOverride : S.rot, pf = basedFrame(N0, rot, S.mode === "star" && !S.ab ? 0 : spec.tilt, S.mode === "star" && !S.ab ? 0 : spec.dir);
      return {O: P0, u: pf.u, b: pf.b, e: pf.e};
    }
    function simOpts(fr, extra) {
      var p = US.probes[S.probe];
      return Object.assign({AC: AC, geom: fr.geom, plan: fr.plan, lab: fr.lab, sid: fr.sid, freq: S.freq, depthMm: S.depthCm * 10, gainDb: S.gain, tgcDb: S.tgc, focusMm: S.focusCm * 10,
        speckle: S.speckle, textures: S.textures, reverb: S.reverb, noise: S.noise, seed: S.seed,        // Q246: ONE seed for every frame: the speckle belongs to the body, not to the frame
        elevMm: S.mode === "star" ? 0 : fr.spec.off, frame: {O: fr.O, u: fr.pf.u, b: fr.pf.b, e: fr.pf.e, zoff: 0}, ref: refFrame(fr.spec), axisOf: axisOfSim, archOf: archOf, sheetT: sheetMm()}, extra || {});
    }
    function rasterKey(spec, q) { var P0 = spec.P || S.P, N0 = spec.N || S.N; return [S.probe, probeW(), S.depthCm, P0.map(function (x) { return x.toFixed(2); }).join(), N0.map(function (x) { return x.toFixed(4); }).join(), spec.tilt, spec.dir, spec.off, spec.rotOverride != null ? spec.rotOverride : S.rot, S.refKey, q.maxDim, q.maxLines, S.hidden ? 1 : 0, starBase() ? S.mTilt + "@" + S.mTiltDir : "", poseTerm()].join("|"); }
    /* Q294: fascia and the other thin sheets (septa, aponeuroses, retinacula, capsules, dura) are drawn with their typical PHYSICAL
       thickness (ultrasound_tissues.json "sheet_thickness", cited per rule) instead of one raster pixel, so a sheet keeps the same
       thickness in millimetres at every pixel size -- the 1x image, a re-simulated zoom, the live CINE tier. */
    var sheetArr = null;
    function sheetMm() {
      if (sheetArr || !geo || !US || !US.sheet_thickness) return sheetArr;
      var st = US.sheet_thickness, rules = (st.rules || []).map(function (r) { return {re: new RegExp(r.re, "i"), mm: r.mm}; }), i, k;
      sheetArr = new Float32Array(geo.n);
      for (i = 0; i < geo.n; i++) {
        if (!geo.render || geo.render[i] !== 1) continue;
        var nm = (geo.names && geo.names[i]) || "", mm = st.default_mm;
        for (k = 0; k < rules.length; k++) if (rules[k].re.test(nm)) { mm = rules[k].mm; break; }
        sheetArr[i] = mm;
      }
      return sheetArr;
    }
    /* Q294: the zoomed view re-simulated at the finer pixel (LIB.zoomPlan) on the frame's own pose, seat and settings; a second canvas
       (v.hi) over the magnified image, on exactly the visible window. Not while a CINE plays (then the 1x frame is magnified). */
    function zoomSched(v, ms) { clearTimeout(v.zt); v.zt = setTimeout(function () { zoomSim(v); }, ms == null ? 240 : ms); }
    function hideHi(v) { if (v.hi) v.hi.style.display = "none"; v.hiOn = false; }
    function placeHi(v, fr) {
      if (!v.hi || !v.hiOn || !v.hiM || !v.box || !fr || v.hiM.fk !== fr.rk + "#" + fr.sig) { hideHi(v); return; }
      var ib = v.box, pl = fr.plan, sc = ib.s / pl.px, M = v.hiM;
      v.hi.style.display = ""; v.hi.style.left = (ib.x + (M.xa - pl.xo0) * sc) + "px"; v.hi.style.top = (ib.y + (M.ya - pl.yo0) * sc) + "px";
      v.hi.style.width = (M.Wo * M.px * sc) + "px"; v.hi.style.height = (M.Ho * M.px * sc) + "px";
    }
    function zoomSim(v) {
      var fr = frames[v.idx];
      if (!fr || !fr.sim || !v.z || !v.z.zoomed() || contState.active || S.cine || S.zoomResim === false) { hideHi(v); return Promise.resolve(null); }
      var r = v.wrap.getBoundingClientRect(), ib = v.box, pl = fr.plan; if (!ib || !(r.width > 4)) return Promise.resolve(null);
      var sc = ib.s / pl.px, cx0 = Math.max(0, ib.x), cy0 = Math.max(0, ib.y), cx1 = Math.min(r.width, ib.x + ib.w), cy1 = Math.min(r.height, ib.y + ib.h);
      var xa = pl.xo0 + (cx0 - ib.x) / sc, ya = pl.yo0 + (cy0 - ib.y) / sc, xb = pl.xo0 + (cx1 - ib.x) / sc, yb = pl.yo0 + (cy1 - ib.y) / sc;
      var dpr = Math.min(2, window.devicePixelRatio || 1), pxS = (xb - xa) / Math.max(1, (cx1 - cx0) * dpr);
      var px1 = Math.min(pl.px, Math.max(0.03, pxS, pl.px / v.z.k));
      if ((xb - xa) * (yb - ya) / (px1 * px1) > 1.4e6) px1 = Math.sqrt((xb - xa) * (yb - ya) / 1.4e6);
      var key = [fr.rk, fr.sig, xa.toFixed(2), ya.toFixed(2), xb.toFixed(2), yb.toFixed(2), px1.toFixed(4)].join("|");
      if (v.hiKey === key && v.hiOn) { placeHi(v, fr); return Promise.resolve(v.hiM); }
      var zp = LIB.zoomPlan(fr.geom, pl, [xa, ya, xb, yb], px1); if (!zp) { hideHi(v); return Promise.resolve(null); }
      var gen0 = (v.hiGen = (v.hiGen || 0) + 1), t0 = Date.now(), u = fr.pf.u, vv = fr.pf.N, n = LIB.cross(u, vv);
      var R = {key: "usz" + (++keySeq), W: zp.W, H: zp.H, O: fr.O, u: u, v: vv, n: n, u0: zp.xr0, v0: -zp.yr0, px: zp.px, smin: 0, smax: 0, s: 0, wantSid: true,
        skinMm: T.bone_model.skin_thickness_mm, ids: C.ids, bone: sh.boneParams(), mask: S.hidden ? visMask() : null, extTop: true, sheetMm: sheetMm(), posed: poseU.posed ? 1 : 0};
      return sh.runSlice(R).then(function (res) {
        if (gen0 !== v.hiGen || frames[v.idx] !== fr) return null;
        var zf = {spec: fr.spec, pf: fr.pf, O: fr.O, geom: fr.geom, plan: zp, lab: res.lab, sid: res.sid};
        var sim = LIB.simulate(simOpts(zf, {seat: {ysk: fr.sim.ysk, contact: fr.sim.contact}, tgcOf: fr.sim.tgc || null}));
        if (!v.hi) { v.hi = el("canvas", {class: "us-hi"}); v.wrap.insertBefore(v.hi, v.ann); v.hctx = v.hi.getContext("2d"); }
        v.hi.width = sim.Wo; v.hi.height = sim.Ho;
        var id = v.hctx.createImageData(sim.Wo, sim.Ho), gray = LIB.toGray(sim.db, US.global.display_ref_fraction, S.gain, S.dr), d = id.data, k;
        for (k = 0; k < sim.Wo * sim.Ho; k++) { var gg = gray[k], o = k * 4; d[o] = d[o + 1] = d[o + 2] = gg; d[o + 3] = 255; }
        v.hctx.putImageData(id, 0, 0);
        v.hiM = {xa: xa, ya: ya, xb: xb, yb: yb, px: px1, Wo: sim.Wo, Ho: sim.Ho, k: v.z.k, ms: Date.now() - t0, lines: zp.L1 - zp.L0 + 1, nLt: zp.nL, ds: zp.ds, fk: fr.rk + "#" + fr.sig, sim: sim, lab: res.lab, sid: res.sid, plan: zp};
        v.hiKey = key; v.hiOn = true; placeHi(v, fr);
        return v.hiM;
      });
    }
    /* Q317: the needle in the image. It is painted into a COPY of the anatomy labels, never into the cached
       raster itself -- computeFrame hands a previous frame's label buffer on by reference when the plane has
       not moved, and an instrument painted into that buffer would leak into every later frame. */
    var needle = null;
    function setNeedle(n) {
      needle = (n && n.A && n.B) ? {A: n.A.slice(), B: n.B.slice(), r: Math.max(0.05, +n.r_mm || 0.4)} : null;
      refresh(true);
      return !!needle;
    }
    function needleSig() {
      return needle ? needle.A.concat(needle.B).map(function (v) { return v.toFixed(2); }).join(",") + "," + needle.r.toFixed(2) : "";
    }
    /* Q325: the injection clip. The needle tool (clinical/needle_tool.js, NMSKClinicalTool.scanPath()) hands over its planned path:
       entry -> target in the CURRENT model frame (posed when the pose rig has moved the body; the tool's points ride the structures they
       were placed on). "Show in scan" seats the probe so that the scan plane CONTAINS the path -- in plane: the probe beside the entry
       (over the target when that lies farther along), its long axis along the needle's projection on the skin, its face rocked only
       inside that plane -- or, out of plane, crosses it at the target (the probe over the target, its long axis across the needle: the
       shaft is seen only where it crosses the plane). Then the tip advances entry -> target over clip.dur ms; each frame goes through
       the same needle painter as setNeedle(), so while the probe stays put the label raster is reused (rasterKey unchanged) and only the
       needle is re-painted and re-simulated (the frame's sig carries the needle). A new frame is asked for only when the previous one is
       done: on a slow, software-rendered machine the clip drops frames instead of queueing them, and its last frame is always the tip
       at the target. While the clip is on, one image is made (the needle plane), not the nine of the tilt star. */
    var clip = {on: false, oop: false, t: 1, playing: false, dur: 4000, steps: 12, t0: 0, timer: 0, hist: [], saved: null, path: null, tip: null, msg: "", hook: false};
    function clipPath() { var T = G.NMSKClinicalTool; try { var p = T && T.scanPath ? T.scanPath() : null; return p && p.A && p.B ? p : null; } catch (e) { return null; } }
    function clipAlign(path) {                                                 // -> true when the probe now looks at the path
      if (!geo || !path) return false;
      var E = path.A, Tg = path.B, d = sub(Tg, E), L = len(d); if (!(L > 0.5)) return false; d = mul(d, 1 / L);
      var hE = LIB.skinHit(geo, add(E, mul(d, -40)), d, null);                   // the skin where the needle goes in (its own skin piece, as placeRay)
      var N0 = hE && hE.t < 80 ? LIB.smoothNormal(geo, hE.point, 15, null, hE.struct) : null; if (!N0 || !(len(N0) > 0.5)) N0 = mul(d, -1);
      if (dot(N0, d) > 0) N0 = mul(N0, -1);
      N0 = LIB.unit(N0);
      var dt = sub(d, mul(N0, dot(d, N0))), ePl, P;
      if (len(dt) < 0.05) dt = LIB.probeFrame(N0, orientRef(), 0, 0, 0).u0;   // straight down: any plane through the needle holds it
      dt = LIB.unit(dt);
      if (!clip.oop) { ePl = LIB.unit(LIB.cross(dt, N0)); P = add(E, mul(dt, Math.max(dot(sub(Tg, E), dt), probeW() / 2 + 2))); }
      else { ePl = dt; P = add(Tg, mul(N0, dot(sub(E, Tg), N0))); }
      var h = LIB.skinHit(geo, add(P, mul(N0, 60)), mul(N0, -1), cutKeep());   // the ray lies in the plane, so the seat does too
      if (h && Math.abs(h.t - 60) < 40) P = h.point; else h = null;
      var Np = h ? LIB.smoothNormal(geo, P, 15, null, h.struct) : N0; if (!Np || !(len(Np) > 0.5)) Np = N0;
      if (dot(Np, N0) < 0) Np = mul(Np, -1);
      Np = sub(Np, mul(ePl, dot(Np, ePl))); Np = len(Np) > 0.2 ? LIB.unit(Np) : N0;
      var uW = LIB.unit(LIB.cross(ePl, Np)); if (!clip.oop && dot(uW, dt) < 0) uW = mul(uW, -1);   // frame e = cross(N, u) = the plane's normal
      var u0 = LIB.probeFrame(Np, orientRef(), 0, 0, 0).u0;
      if (S.ab) setAb(false);
      if (S.cine) setCine(false);
      S.P = P; S.N = Np; if (h) S.skinStruct = h.struct;
      S.rot = Math.atan2(dot(LIB.cross(u0, uW), Np), dot(u0, uW)) / DEG; S.mTilt = 0; S.mTiltDir = 0; S.mode = "star"; S.view = "single"; S.sel = 0;
      var depth = dot(sub(P, Tg), Np);
      S.depthCm = Math.max(2, Math.min(15, Math.ceil((depth + 12) / 5) * 0.5)); S.focusCm = Math.max(0.5, Math.min(S.depthCm, Math.round(depth / 5) * 0.5));
      axisCache.__follow = null; clip.path = {A: path.A.slice(), B: path.B.slice()}; clip.len = L;
      return true;
    }
    function clipNeedleAt(t) {
      var path = clipPath(); if (!path) return false;
      clip.t = Math.max(0, Math.min(1, t));
      var B = add(path.A, mul(sub(path.B, path.A), clip.t));
      needle = {A: path.A.slice(), B: B, r: Math.max(0.05, +path.r_mm || 0.4)};
      clip.tip = B; clip.target = path.B.slice();
      return true;
    }
    function clipSet(t) { if (!clipNeedleAt(t)) { clipStop(); return; } refresh(true); clipUi(); }
    function clipTick() {
      clearTimeout(clip.timer);
      if (!clip.playing || !clip.on) return;
      if (!S.open) { clip.playing = false; clipUi(); return; }
      if (busy || pumpPending) { clip.timer = setTimeout(clipTick, 15); return; }   // the previous frame is still being made: never queue
      var t = Math.min(1, (Date.now() - clip.t0) / clip.dur);
      clipSet(t);
      if (t >= 1) { clip.playing = false; clipUi(); return; }
      clip.timer = setTimeout(clipTick, 15);
    }
    function clipPlay(restart) {
      if (!clip.on) return;
      if (restart || clip.t >= 1) { clip.t = 0; clip.hist = []; }
      clip.playing = true; clip.t0 = Date.now() - clip.t * clip.dur;
      clipSet(clip.t); clipTick();
    }
    function clipPause() { clip.playing = false; clearTimeout(clip.timer); clipUi(); }
    function clipStep(k) { clipPause(); clipSet(Math.round(clip.t * clip.steps + k) / clip.steps); }
    function clipStop() {
      clipPause();
      if (!clip.on) { clipUi(); return; }
      clip.on = false; needle = null; clip.tip = null; clip.ovk = null;
      document.body.classList.remove("us-clip-on");
      var sv = clip.saved; if (sv) { S.mode = sv.mode; S.view = sv.view; S.sel = sv.sel; }
      frames = []; syncUi(); relayoutViews(); refresh(true);
    }
    function clipHook() {                                                      // the needle tool changed its plan (or cleared it)
      if (!clip.on) { clipUi(); return; }
      var p = clipPath();
      if (!p) { clipStop(); return; }
      var q = clip.path, moved = !q || Math.max(dist3(p.A, q.A), dist3(p.B, q.B)) > 0.01;
      if (moved && !clip.playing) { clipAlign(p); clipNeedleAt(clip.t); refresh(true); }
      clipUi();
    }
    function clipShow(o) {
      o = o || {};
      if (o.oop != null) clip.oop = !!o.oop;
      if (!clip.hook && G.NMSKClinicalTool && G.NMSKClinicalTool.hooks) { G.NMSKClinicalTool.hooks.push(clipHook); clip.hook = true; }
      if (!S.open) setOpen(true);
      return loadTable().then(function () {
        if (!AC || !geo) return false;
        syncPose();                                                            // the posed skin, before the probe is seated on it
        var path = clipPath();
        if (!path) { clip.msg = "Plan a needle path first (entry and target)."; clipUi(); return false; }
        if (!clip.on) clip.saved = {mode: S.mode, view: S.view, sel: S.sel};
        clipPause();
        if (!clipAlign(path)) { clip.msg = "The planned path is too short to show."; clipUi(); return false; }
        clip.on = true; clip.msg = ""; clip.hist = []; clip.ovk = null; document.body.classList.add("us-clip-on");
        frames = []; syncUi(); relayoutViews();
        clipSet(o.t != null ? o.t : 1);                                        // the whole planned path first
        if (o.play) clipPlay(true);
        return true;
      });
    }
    function clipInPlane(fr) {                                                 // signed distance of the path's ends from the frame's plane (mm)
      if (!fr || !clip.path) return null;
      var e = fr.pf.e, O = fr.O;
      return {A: dot(sub(clip.path.A, O), e), B: dot(sub(clip.path.B, O), e)};
    }
    function clipUi() {
      if (!ui.clip) return;
      var cpth = clipPath(), has = !!cpth, on = clip.on, forT = cpth && cpth.target_name ? " · " + cpth.target_name : "";   // Q411: which target the path is for
      ui.clip.hidden = !(has || on);
      ui.clipRun.forEach(function (b) { b.hidden = !on; });
      ui.clipShow.textContent = on ? "Re-align" : "Show in scan";
      ui.clipOop.setAttribute("aria-pressed", String(!!clip.oop));
      ui.clipPlay.textContent = clip.playing ? "❚❚" : "▶"; ui.clipPlay.title = clip.playing ? "Pause" : "Play: the tip advances from the entry to the target";
      ui.clipT.value = String(Math.round(clip.t * 1000));
      ui.clipTxt.textContent = clip.msg || (on ? (clip.oop ? "out of plane" : "in plane") + " · tip " + (clip.len * clip.t).toFixed(1) + " / " + clip.len.toFixed(1) + " mm" + forT : "a planned needle path" + forT);
    }
    function paintNeedle(fr) {
      var lab = fr.labA, nid = AC && AC.needleId;
      if (!needle || !lab || !nid) return lab;
      var pl = fr.plan, px = pl.px, W = pl.W, H = pl.H, O = fr.O, u = fr.pf.u, b = fr.pf.b, ev = fr.pf.e;
      function d3(P, k) { return (P[0] - O[0]) * k[0] + (P[1] - O[1]) * k[1] + (P[2] - O[2]) * k[2]; }
      var ax = d3(needle.A, u), ay = d3(needle.A, b), ae = d3(needle.A, ev);
      var bx = d3(needle.B, u), by = d3(needle.B, b), be = d3(needle.B, ev);
      /* Out of the scan plane the needle is not seen -- which is exactly why the in-plane approach is the one
         taught. Keep only the part of the shaft within elev_half_mm of the plane. */
      var half = (AC.needleElevHalf == null ? 0.6 : AC.needleElevHalf) + needle.r;
      var t0 = 0, t1 = 1, de = be - ae;
      if (Math.abs(de) < 1e-6) { if (Math.abs(ae) > half) return lab; }
      else {
        var ta = (-half - ae) / de, tb = (half - ae) / de;
        t0 = Math.max(0, Math.min(ta, tb)); t1 = Math.min(1, Math.max(ta, tb));
        if (t1 <= t0) return lab;
      }
      var x0 = ax + (bx - ax) * t0, y0 = ay + (by - ay) * t0, x1 = ax + (bx - ax) * t1, y1 = ay + (by - ay) * t1;
      var r = needle.r, ix0 = Math.floor((Math.min(x0, x1) - r - pl.xr0) / px), ix1 = Math.ceil((Math.max(x0, x1) + r - pl.xr0) / px);
      var iy0 = Math.floor((Math.min(y0, y1) - r - pl.yr0) / px), iy1 = Math.ceil((Math.max(y0, y1) + r - pl.yr0) / px);
      if (ix1 < 0 || iy1 < 0 || ix0 >= W || iy0 >= H) return lab;
      ix0 = Math.max(0, ix0); iy0 = Math.max(0, iy0); ix1 = Math.min(W - 1, ix1); iy1 = Math.min(H - 1, iy1);
      var out = new Uint8Array(lab);                                      // copy-on-write: the cache keeps the pristine raster
      var vx = x1 - x0, vy = y1 - y0, vv = vx * vx + vy * vy, rr = r * r, iy, ix, npx = 0, nin = 0, gm = fr.geom;   // Q325: npx painted, nin of them inside the image's footprint
      for (iy = iy0; iy <= iy1; iy++) {
        var py = pl.yr0 + (iy + 0.5) * px, row = iy * W;
        for (ix = ix0; ix <= ix1; ix++) {
          var pxx = pl.xr0 + (ix + 0.5) * px, wx = pxx - x0, wy = py - y0;
          var s = vv > 1e-9 ? Math.max(0, Math.min(1, (wx * vx + wy * vy) / vv)) : 0;
          var dx = wx - vx * s, dy = wy - vy * s;
          if (dx * dx + dy * dy <= rr) { out[row + ix] = nid; npx++; if (gm && pxx >= gm.bx0 && pxx <= gm.bx1 && py >= Math.max(0, gm.by0) && py <= gm.by1) nin++; }
        }
      }
      fr.needlePainted = true; fr.needlePx = npx; fr.needlePxIn = nin;
      return out;
    }
    function computeFrame(spec, q, prev) {                                    // -> Promise(frame)
      var pose = poseOf(spec), geom = curGeom(), plan = LIB.planRaster(geom, q.maxDim, {maxLines: q.maxLines});
      var fr = {spec: spec, pf: pose.pf, O: pose.O, shift: pose.shift, geom: geom, plan: plan, lab: null, labA: null, sid: null, rk: rasterKey(spec, q), pk: poseSig(), sim: null, ms: 0, kms: 0};
      fr.sig = [S.freq, S.depthCm, S.tgc, S.focusCm, S.speckle, S.textures, S.reverb, S.noise, S.seed, S.mode, needleSig()].join("|");
      if (prev && prev.sim && prev.rk === fr.rk && prev.sig === fr.sig) { prev.pk = fr.pk; return Promise.resolve(prev); }
      var t0 = Date.now(), pr;
      if (prev && prev.rk === fr.rk && prev.labA) { fr.labA = prev.labA; fr.sid = prev.sid; pr = Promise.resolve(); }
      else {
        var u = pose.pf.u, v = pose.pf.N, n = LIB.cross(u, v);
        var R = {key: "us" + (++keySeq), W: plan.W, H: plan.H, O: pose.O, u: u, v: v, n: n, u0: plan.xr0, v0: -plan.yr0, px: plan.px, smin: 0, smax: 0, s: 0, wantSid: true,
          skinMm: T.bone_model.skin_thickness_mm, ids: C.ids, bone: sh.boneParams(), mask: S.hidden ? visMask() : null, extTop: true, sheetMm: sheetMm(), posed: poseU.posed ? 1 : 0};
        pr = sh.runSlice(R).then(function (r) { fr.labA = r.lab; fr.sid = r.sid; fr.kms = r.ms; });
      }
      return pr.then(function () {
        var tS = Date.now();
        fr.lab = paintNeedle(fr);                                             // Q317: the same buffer when there is no needle
        fr.sim = LIB.simulate(simOpts(fr)); fr.simMs = Date.now() - tS; fr.ms = Date.now() - t0;
        return fr;
      });
    }
    var pumpTimer = null, pumpPending = false;
    /* Q491: a new picture that takes longer than a third of a second (a deep image, a slow phone) says so: a thin moving line on the top edge of the image,
       until the picture looked at is painted. Not during a CINE or the needle clip (they repaint all the time). It takes no clicks and moves nothing. */
    var busyFirst = false, busyN = 0;
    function busyShow() {                                                     // Q493: the line itself (the picture looked at, its top edge); false when there is no place for it
      var v = views[S.sel], w = v && v.wrap; if (!S.open || S.cine || clip.on || !w || !w.offsetParent) return false;
      var r = w.getBoundingClientRect(), t0 = Date.now(); if (r.width < 40) return false;
      if (!ui.busyBar) { ui.busyBar = el("div", {class: "us-busybar", role: "status", "aria-label": "\u05DE\u05D7\u05E9\u05D1 \u05EA\u05DE\u05D5\u05E0\u05D4"}); document.body.appendChild(ui.busyBar); }
      var st = ui.busyBar.style; st.left = Math.round(r.left) + "px"; st.top = Math.round(Math.max(0, r.top)) + "px"; st.width = Math.round(r.width) + "px";
      if (ui.busyBar.hidden !== false) busyN++; ui.busyBar.hidden = false;
      clearInterval(timers.busyI); timers.busyI = setInterval(function () { if (!busy || !busyFirst || !S.open || Date.now() - t0 > 15000) { clearInterval(timers.busyI); ui.busyBar.hidden = true; } }, 100);
      return true;
    }
    function busyUi() {
      if (timers.busyT || S.cine || clip.on) return;
      timers.busyT = setTimeout(function () { timers.busyT = 0; if (busy && busyFirst) busyShow(); }, 350);
    }
    function refresh(immediate) {
      clearTimeout(pumpTimer); pumpPending = true;
      pumpTimer = setTimeout(pump, immediate ? 0 : 70);
    }
    function pump() {
      pumpPending = false;
      if (!S.open || !AC || !S.P || contState.active) return;                 // Q257: continuous cine owns frames[S.sel] directly; the step pipeline stays out of its way while it plays

      var posedNow = syncPose();                                             // Q320: before the specs, so a probe riding the pose is placed first
      if (clip.on && posedNow) { var cp = clipPath(); if (cp && clipAlign(cp)) clipNeedleAt(clip.t); }   // Q325: the needle and its plane follow the pose
      var my = ++gen, specs = frameSpecs(), order = [], i, tAll = Date.now();
      ensureViews(specs);
      for (i = 0; i < specs.length; i++) order.push(i);
      order.sort(function (a, b) { return (a === S.sel ? -1 : 0) - (b === S.sel ? -1 : 0); });
      if (S.mode === "sweep" && S.view === "single") { /* only the selected frame is shown; the rest is computed afterwards for the matrix / cine */ }
      busy = true; setStatus("Simulating " + specs.length + " frame" + (specs.length > 1 ? "s" : "") + " ..."); busyFirst = true; busyUi();
      /* Q493: the Q491 line was never seen: the picture is computed ON the main thread, so its 0.35 s timer could only fire after the picture was already
         painted. When the picture looked at took longer than 0.35 s the last time, the line is shown BEFORE the work starts and the browser gets one frame
         to paint it (the line moves by a transform, which keeps moving while the page computes). Not during a CINE, the needle clip or a drag. */
      var pf0 = frames[order[0]], slow = !S.cine && !clip.on && !drag.on && !!pf0 && pf0.ms > 350 && busyShow();
      var k = 0, newFrames = new Array(specs.length);
      if (slow) { var went = false, go = function () { if (went) return; went = true; next(); }; try { requestAnimationFrame(function () { setTimeout(go, 0); }); } catch (eRaf) {} setTimeout(go, 80); }
      else next();
      function next() {
        if (my !== gen) return;
        if (k >= order.length) {
          frames = newFrames; busy = false; if (!drag.on) livePose = null;
          if (clip.on && needle && newFrames[0]) { var f0 = newFrames[0]; clip.hist.push({t: clip.t, at: Date.now(), px: f0.needlePainted ? f0.needlePx || 0 : 0, pxIn: f0.needlePainted ? f0.needlePxIn || 0 : 0, tip: needle.B.slice(), ms: Date.now() - tAll, plane: clipInPlane(f0)}); if (clip.hist.length > 400) clip.hist.shift(); }   // Q325
          perf.last = {n: specs.length, ms: Date.now() - tAll, per: newFrames.map(function (f) { return f.ms; })}; perf.hist.push(perf.last); if (perf.hist.length > 40) perf.hist.shift();
          /* Q325: while the clip plays only the needle in the image changes, never the probe: the 3-D overlay (and the 3-D redraw it
             costs -- the slow part in software rendering) is rebuilt only when the selected frame's probe pose changed */
          var f0k = clip.on && newFrames[0] ? newFrames[0].rk + "|" + (newFrames[0].sim ? newFrames[0].sim.ysk : 0) : null;
          setStatus(); if (!f0k || f0k !== clip.ovk) { clip.ovk = f0k; updateOverlay(); } return;
        }
        var idx = order[k++], prev = frames[idx];
        computeFrame(specs[idx], quality(idx), prev && prev.spec.id === specs[idx].id ? prev : null).then(function (fr) {
          if (my !== gen) return;
          newFrames[idx] = fr; paintView(idx, fr); if (idx === order[0]) busyFirst = false;   // Q491: the picture the user looks at is there
          setTimeout(next, 0);
        }, function (err) { busy = false; console.error("ultrasound frame:", err); setStatus("error: " + (err && err.message || err)); });
      }
    }
    function repaintAll() { frames.forEach(function (fr, i) { if (fr) paintView(i, fr); }); }

    /* ---------- 3D overlay (probe, image plane(s)) ---------- */
    function Geo() { this.pos = []; this.nrm = []; this.idx = []; }
    Geo.prototype.count = function () { return this.idx.length; };
    Geo.prototype.tri = function (a, b, c) {
      var n = LIB.cross(sub3(b, a), sub3(c, a)), l = Math.hypot(n[0], n[1], n[2]) || 1, base = this.pos.length / 3;
      [a, b, c].forEach(function (p) { this.pos.push(p[0], p[1], p[2]); this.nrm.push(n[0] / l, n[1] / l, n[2] / l); }, this);
      this.idx.push(base, base + 1, base + 2);
    };
    function sub3(a, b) { return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]; }
    function tube(g, a, b, r) {                                               // 4-sided prism along a-b
      var d = LIB.unit(sub3(b, a)), t = Math.abs(d[1]) < 0.9 ? [0, 1, 0] : [1, 0, 0], e1 = LIB.unit(LIB.cross(d, t)), e2 = LIB.cross(d, e1), ring = [[1, 0], [0, 1], [-1, 0], [0, -1]], i;
      function pt(p, q) { return [p[0] + (e1[0] * ring[q][0] + e2[0] * ring[q][1]) * r, p[1] + (e1[1] * ring[q][0] + e2[1] * ring[q][1]) * r, p[2] + (e1[2] * ring[q][0] + e2[2] * ring[q][1]) * r]; }
      for (i = 0; i < 4; i++) { var j = (i + 1) % 4, a0 = pt(a, i), a1 = pt(a, j), b0 = pt(b, i), b1 = pt(b, j); g.tri(a0, a1, b0); g.tri(a1, b1, b0); }
    }
    function ball(g, c, r) {                                                   // a small sphere (8 x 5), for the contact reference point
      var nU = 8, nV = 5, i, j, pt = function (iu, iv) { var th = Math.PI * iv / nV, ph = 2 * Math.PI * iu / nU, s = Math.sin(th); return [c[0] + r * s * Math.cos(ph), c[1] + r * Math.cos(th), c[2] + r * s * Math.sin(ph)]; };
      for (j = 0; j < nV; j++) for (i = 0; i < nU; i++) { var a = pt(i, j), b = pt(i + 1, j), d = pt(i, j + 1), e = pt(i + 1, j + 1); if (j > 0) g.tri(a, b, e); if (j < nV - 1) g.tri(a, e, d); }
    }
    function fanOutline(geom, nArc) {                                         // plane coordinates (x, y) of the image outline
      var pts = [], i, th;
      if (geom.type === "linear") return [[-geom.w / 2, 0], [geom.w / 2, 0], [geom.w / 2, geom.depth], [-geom.w / 2, geom.depth]];
      for (i = 0; i <= nArc; i++) { th = -geom.alpha + 2 * geom.alpha * i / nArc; pts.push([geom.R * Math.sin(th), geom.R * Math.cos(th) - geom.R]); }
      for (i = nArc; i >= 0; i--) { th = -geom.alpha + 2 * geom.alpha * i / nArc; pts.push([(geom.R + geom.depth) * Math.sin(th), (geom.R + geom.depth) * Math.cos(th) - geom.R]); }
      return pts;
    }
    function toWorld(O, pf, x, y, z) { return [O[0] + pf.u[0] * x + pf.b[0] * y + pf.e[0] * (z || 0), O[1] + pf.u[1] * x + pf.b[1] * y + pf.e[1] * (z || 0), O[2] + pf.u[2] * x + pf.b[2] * y + pf.e[2] * (z || 0)]; }
    /* Q294: a realistic transducer per type -- a lofted housing (rounded-rectangle sections) whose FACE is the type's real footprint:
       linear = flat, the array width + a 2.5 mm rim by a 13 mm elevation; convex = the array's arc (radius R) by 20 mm; sector (phased)
       = a small flat face (array + 4 mm rim) by 20 mm -- tapering into a grip; the orientation marker is a raised ridge on the housing's
       marker end (image LEFT, x < 0). Typical sizes from vendor probe sheets (linear L12-5 / L18-4 ~ 38-50 mm arrays, convex C5-1 /
       C5-2 R 40-60 mm, phased P4-2 ~ 20 mm). The face is drawn at the frame's own skin seat (y = ysk), so it sits ON the skin line the
       image starts from -- before, the face was drawn at the placement point (y = 0) whatever the seat. */
    function probeShape(geom) {
      var w = geom.w, ty = geom.type, st;
      if (ty === "convex") {
        var half = geom.R * Math.sin(geom.alpha) + 3, rise = geom.R - Math.sqrt(Math.max(0, geom.R * geom.R - half * half));
        st = [[0, half, 10], [rise + 5, half + 1, 12], [rise + 30, Math.max(20, half * 0.72), 14], [rise + 70, 19, 15], [rise + 125, 17, 14], [rise + 131, 14, 11]];
        return {st: st, faceX: half, faceZ: 10, curved: true, R: geom.R};
      }
      if (ty === "sector") { var hs = w / 2 + 4; st = [[0, hs, 10], [8, hs + 1, 11], [35, hs, 12], [110, 14, 12], [116, 11, 9]]; return {st: st, faceX: hs, faceZ: 10, curved: false}; }
      var hl = w / 2 + 2.5; st = [[0, hl, 6.5], [6, hl + 1, 8], [24, hl + 0.5, 9], [55, Math.max(14, hl - 5), 11], [118, 15, 12], [125, 12.5, 9.5]];
      return {st: st, faceX: hl, faceZ: 6.5, curved: false};
    }
    function ringPt(hx, hz, th) { var c = Math.cos(th), s2 = Math.sin(th); return [hx * (c < 0 ? -1 : 1) * Math.pow(Math.abs(c), 0.5), hz * (s2 < 0 ? -1 : 1) * Math.pow(Math.abs(s2), 0.5)]; }   // squircle (exponent 4)
    function probeMesh(g, O, pf, geom, ysk) {
      var sh2 = probeShape(geom), K = 28, rings = [], i, j, y0 = ysk || 0;
      sh2.st.forEach(function (row, si) {
        var ring = [];
        for (j = 0; j < K; j++) {
          var q = ringPt(row[1], row[2], 2 * Math.PI * j / K), y = y0 - row[0];
          if (si === 0 && sh2.curved) { var xx = Math.max(-sh2.R, Math.min(sh2.R, q[0])); y = y0 + (Math.sqrt(sh2.R * sh2.R - xx * xx) - sh2.R); }   // the convex face follows the array's arc
          ring.push(toWorld(O, pf, q[0], y, q[1]));
        }
        rings.push(ring);
      });
      for (i = 0; i + 1 < rings.length; i++) for (j = 0; j < K; j++) { var j2 = (j + 1) % K, A0 = rings[i][j], A1 = rings[i][j2], B0 = rings[i + 1][j], B1 = rings[i + 1][j2]; g.tri(A0, A1, B0); g.tri(A1, B1, B0); }
      var fc = toWorld(O, pf, 0, y0, 0), top = rings[rings.length - 1], tc = toWorld(O, pf, 0, y0 - sh2.st[sh2.st.length - 1][0], 0);
      for (j = 0; j < K; j++) { var j3 = (j + 1) % K; g.tri(fc, rings[0][j3], rings[0][j]); g.tri(tc, top[j], top[j3]); }
      return sh2;
    }
    function markerMesh(g, O, pf, geom, ysk) {                               // a ridge on the marker end (image left), from 4 to 18 mm above the face
      var sh2 = probeShape(geom), y0 = ysk || 0, x = -(sh2.curved ? sh2.faceX + 1 : sh2.st[1][1]) - 0.8, rise = sh2.curved ? sh2.st[1][0] - 5 : 0;
      tube(g, toWorld(O, pf, x, y0 - rise - 4, 0), toWorld(O, pf, x, y0 - rise - 18, 0), 1.4);
      tube(g, toWorld(O, pf, x + 0.4, y0 - rise - 4, -2.2), toWorld(O, pf, x + 0.4, y0 - rise - 4, 2.2), 1.0);
    }
    function probeInfo(vi) {                                                   // test hook: the drawn transducer vs the skin and the image
      var fr = frames[vi == null ? S.sel : vi]; if (!fr || !fr.sim) return null;
      var sh2 = probeShape(fr.geom), ysk = fr.sim.ysk, fc = toWorld(fr.O, fr.pf, 0, ysk, 0), b = fr.pf.b, gap = null;
      var h = LIB.skinHit(geo, add(fc, mul(b, -40)), b, cutKeep()); if (h) gap = h.t - 40;
      var mk = toWorld(fr.O, fr.pf, -(sh2.curved ? sh2.faceX + 1 : sh2.st[1][1]) - 0.8, ysk - 10, 0);
      return {type: fr.geom.type, arrayW: fr.geom.w, R: fr.geom.R || null, footX: 2 * sh2.faceX, footZ: 2 * sh2.faceZ, height: sh2.st[sh2.st.length - 1][0], ysk: ysk, contact: fr.sim.contact,
        gap: gap, face: fc, markerU: LIB.dot(sub(mk, fc), fr.pf.u), markerLeft: LIB.dot(sub(mk, fc), fr.pf.u) < 0, imageLeftX: fanOutline(fr.geom, 4)[0][0], px: fr.plan.px};
    }
    function overlayItems() {
      if (!S.open || !S.P || !frames.length) return null;
      var vw = api.view(), dist = Math.hypot(vw.eye[0] - vw.target[0], vw.eye[1] - vw.target[1], vw.eye[2] - vw.target[2]), r = Math.max(0.5, Math.min(3, dist / 900));
      var sel = frames[S.sel] || frames[0]; if (!sel) return null;
      var probeG = new Geo(), markG = new Geo(), fillG = new Geo(), lineG = new Geo(), selLine = new Geo(), axisG = new Geo();
      if (S.ab) {                                                        // Q267 (5): both probes are "live" at once, not just the selected slot
        frames.forEach(function (fr) { if (fr) { probeMesh(probeG, fr.O, fr.pf, fr.geom, fr.sim ? fr.sim.ysk : 0); markerMesh(markG, fr.O, fr.pf, fr.geom, fr.sim ? fr.sim.ysk : 0); } });
      } else if (livePose) { probeMesh(probeG, livePose.O, livePose.pf, livePose.geom, 0); markerMesh(markG, livePose.O, livePose.pf, livePose.geom, 0); }   // Q294: while the probe is dragged, it follows the finger at once
      else { probeMesh(probeG, sel.O, sel.pf, sel.geom, sel.sim ? sel.sim.ysk : 0); markerMesh(markG, sel.O, sel.pf, sel.geom, sel.sim ? sel.sim.ysk : 0); }
      frames.forEach(function (fr, i) {
        if (!fr) return;
        var out = fanOutline(fr.geom, 14).map(function (p) { return toWorld(fr.O, fr.pf, p[0], p[1] + (fr.sim ? fr.sim.ysk : 0)); }), n = out.length, j;
        var isSel = S.ab || i === S.sel;                                 // Q267 (5): both A and B count as "selected" for the overlay (both are live at once)
        if (!isSel && !(S.planes3d && !contState.active)) return;      // Q473: the other frames' planes only on request ("all frame planes"), never during a continuous CINE (they are the old step set)
        var target = isSel ? selLine : lineG;
        for (j = 0; j < n; j++) tube(target, out[j], out[(j + 1) % n], isSel ? r * 1.0 : r * 0.55);
        if (isSel || S.mode === "sweep") {
          var cen = [0, 0, 0]; out.forEach(function (p) { cen[0] += p[0] / n; cen[1] += p[1] / n; cen[2] += p[2] / n; });
          if (isSel) for (j = 0; j < n; j++) fillG.tri(cen, out[j], out[(j + 1) % n]);
        }
        if (isSel) tube(axisG, toWorld(fr.O, fr.pf, 0, -20 + (fr.sim ? fr.sim.ysk : 0)), toWorld(fr.O, fr.pf, 0, fr.geom.depth + (fr.sim ? fr.sim.ysk : 0)), r * 0.45);
      });
      /* Q383: the contact reference point -- the centre of the face where the transducer touches the skin, the point a drag moves over
         the skin. A dot with a dark rim, drawn over everything; its radius is kept near 5 px on screen (1.6 - 16 mm), so it stays
         readable when the transducer is small in the view. */
      var cDot = new Geo(), cRim = new Geo();
      drawnProbes().forEach(function (d) {
        var c = contactOf(d), a = api.toScreen(c), rt = LIB.cross(vw.dir || sub3(vw.target, vw.eye), [0, 1, 0]), rl = Math.hypot(rt[0], rt[1], rt[2]);
        rt = rl > 1e-6 ? [rt[0] / rl, rt[1] / rl, rt[2] / rl] : [1, 0, 0];
        var b2 = api.toScreen([c[0] + rt[0] * 10, c[1] + rt[1] * 10, c[2] + rt[2] * 10]), ppm = a && b2 ? Math.hypot(b2[0] - a[0], b2[1] - a[1]) / 10 : 0;
        var rad = Math.max(1.6, Math.min(16, ppm > 1e-4 ? 5 / ppm : 3));
        ball(cRim, c, rad * 1.45); ball(cDot, c, rad);
      });
      var fibG = new Geo(), sepG = new Geo();
      if (S.fibres3d) { try { fibreGeo(sel, r, fibG, sepG); } catch (eF) { console.error("fibre overlay:", eF); } }   // Q289
      return [["probe", probeG, {color: 0x39424d, alpha: 1, pass: "opaque", lit: true}], ["marker", markG, {color: 0xff5a3c, alpha: 1, pass: "opaque", lit: false}],
        ["fill", fillG, {color: 0x6cb4ff, alpha: 0.28, pass: "trans", lit: false}], ["lines", lineG, {color: 0xffd37a, alpha: 0.8, pass: "xray", lit: false}],
        ["sel", selLine, {color: 0x7fe0a0, alpha: 1, pass: "xray", lit: false}], ["axis", axisG, {color: 0xff9d8a, alpha: 0.9, pass: "xray", lit: false}],
        ["fibres", fibG, {color: 0xffc4b8, alpha: 0.55, pass: "xray", lit: false}], ["septa", sepG, {color: 0xfff0c0, alpha: 0.35, pass: "xray", lit: false}],
        ["contactRim", cRim, {color: 0x0b0f14, alpha: 0.9, pass: "xray", lit: false}], ["contact", cDot, {color: 0xffe14d, alpha: 1, pass: "xray", lit: false}]];
    }
    var OV_NAMES = ["probe", "marker", "fill", "lines", "sel", "axis", "fibres", "septa", "contactRim", "contact"];
    /* Q289: faint fibre lines (+ documented septa as thin sheets) of the muscles the selected image cuts, in the 3-D view: the same
       archFrame / fibreAt the B-mode uses, so both halves show one rule. A muscle without architecture data gets its line of action. */
    var genCache = {};
    function imageMuscles(fr, maxN) {
      if (!fr || !fr.sid) return [];
      var cnt = {}, k, n = fr.sid.length, st = Math.max(1, Math.floor(n / 6000));
      for (k = 0; k < n; k += st) { var q = fr.sid[k]; if (q < 65534 && classOf(q) === "muscle") cnt[q] = (cnt[q] || 0) + 1; }
      return Object.keys(cnt).map(Number).sort(function (x, y) { return cnt[y] - cnt[x]; }).slice(0, maxN);
    }
    function fibreGeo(fr, r, fibG, sepG, sids, rec) {
      (sids || imageMuscles(fr, 6)).forEach(function (sid) {
        var ar = archOf(sid), generic = !ar;
        if (generic) { if (genCache[sid] === undefined) genCache[sid] = LIB.archFrame(geo.pos, geo.vStart[sid], geo.vStart[sid + 1], {t: "fusiform", p: 0}, {prox: trunkPoint()}); ar = genCache[sid]; }
        if (!ar) return;
        var A = ar.a, W = ar.w, T = ar.t, c = ar.c, P = function (da, dw, dt) { return [c[0] + A[0] * da + W[0] * dw + T[0] * dt, c[1] + A[1] * da + W[1] * dw + T[1] * dt, c[2] + A[2] * da + W[2] * dw + T[2] * dt]; };
        if (generic) { tube(fibG, P(ar.la[0] * 0.9, 0, 0), P(ar.la[1] * 0.9, 0, 0), r * 0.35); return; }
        var L = Math.max(6, Math.min(28, 0.22 * (ar.la[1] - ar.la[0]))), i, j, k2;
        for (i = 0; i < 5; i++) for (j = 0; j < 6; j++) {                      // a 5 x 6 grid over the mid-thickness section of the mesh frame
          var da = ar.la[0] + (ar.la[1] - ar.la[0]) * (0.12 + 0.76 * i / 4), dw = ar.lw[0] * 0.75 + (ar.lw[1] - ar.lw[0]) * 0.75 * (j + 0.5) / 6, dt = (ar.lt[0] + ar.lt[1]) / 2 + (j % 2 ? 0.25 : -0.25) * (ar.lt[1] - ar.lt[0]);
          var p0 = P(da, dw, dt), f = LIB.fibreAt(ar, p0[0], p0[1], p0[2]).slice();
          if (rec) rec.push({sid: sid, p: p0, f: f, band: ar._band, bundle: ar._band >= 0 && ar.bands ? ar.bands[ar._band].name : ar.bundle});
          tube(fibG, [p0[0] - f[0] * L / 2, p0[1] - f[1] * L / 2, p0[2] - f[2] * L / 2], [p0[0] + f[0] * L / 2, p0[1] + f[1] * L / 2, p0[2] + f[2] * L / 2], r * 0.3);
        }
        ar.sheets.forEach(function (sh) {
          var a0 = ar.la[0] + sh.s0 * (ar.la[1] - ar.la[0]), a1 = ar.la[0] + sh.s1 * (ar.la[1] - ar.la[0]), o = ar.sheets && sh.ax === "t" ? ar.lw : ar.lt, q0 = o[0] * 0.8, q1 = o[1] * 0.8;
          var cn = sh.ax === "t" ? [P(a0, q0, sh.off), P(a1, q0, sh.off), P(a1, q1, sh.off), P(a0, q1, sh.off)] : [P(a0, sh.off, q0), P(a1, sh.off, q0), P(a1, sh.off, q1), P(a0, sh.off, q1)];
          sepG.tri(cn[0], cn[1], cn[2]); sepG.tri(cn[0], cn[2], cn[3]); sepG.tri(cn[0], cn[2], cn[1]); sepG.tri(cn[0], cn[3], cn[2]);
          for (k2 = 0; k2 < 4; k2++) tube(sepG, cn[k2], cn[(k2 + 1) % 4], r * 0.25);
        });
      });
    }
    function updateOverlay() {
      if (!overlay) overlay = makeOverlay(api);
      if (!overlay) return;
      var items = null; try { items = overlayItems(); } catch (e) { console.error("ultrasound overlay:", e); }
      OV_NAMES.forEach(function (nm) { overlay.remove(nm); });
      if (items) items.forEach(function (it) { overlay.set(it[0], [it[1]], it[2]); });
      var pg = S.open ? pinOverlay() : [], pk = pg.length ? pinGeoKey : "";   // Q440: the pinned tissues, re-uploaded only when the set / pose changed
      if (pk !== ovPinKey) { overlay.remove("pins"); if (pg.length) overlay.set("pins", pg, {color: 0xff3df2, alpha: 0.42, pass: "xray", lit: true}); ovPinKey = pk; }
      if (api.redraw) api.redraw();
    }
    var ovPinKey = "";
    function clearOverlay() { if (!overlay) return; OV_NAMES.forEach(function (nm) { overlay.remove(nm); }); overlay.remove("pins"); ovPinKey = ""; if (api.redraw) api.redraw(); }
    function makeOverlay(a) {
      if (a.three && a.three.THREE) return ThreeOverlay(a);
      if (a.webgl && a.webgl.gl) { try { return GLOverlay(a); } catch (e) { console.error("ultrasound GL overlay:", e); } }
      return null;
    }
    function ThreeOverlay(a) {
      var Th = a.three.THREE, rt = a.three.root, items = {};
      return {
        set: function (name, geos, spec) {
          this.remove(name);
          items[name] = geos.filter(function (g) { return g && g.count(); }).map(function (g) {
            var bg = new Th.BufferGeometry();
            bg.setAttribute("position", new Th.Float32BufferAttribute(g.pos, 3)); bg.setAttribute("normal", new Th.Float32BufferAttribute(g.nrm, 3));
            bg.setIndex(g.count() > 65535 ? new Th.Uint32BufferAttribute(g.idx, 1) : new Th.Uint16BufferAttribute(g.idx, 1)); bg.computeBoundingSphere();
            var col = new Th.Color(spec.color), m = spec.lit === false ? new Th.MeshBasicMaterial({color: col}) : new Th.MeshPhongMaterial({color: col, shininess: 40, specular: new Th.Color(0x555555)});
            m.side = Th.DoubleSide; m.opacity = spec.alpha == null ? 1 : spec.alpha; m.transparent = spec.pass !== "opaque" || m.opacity < 1; m.depthTest = spec.pass !== "xray"; m.depthWrite = spec.pass === "opaque";
            var mesh = new Th.Mesh(bg, m); mesh.renderOrder = spec.pass === "xray" ? 1000 : spec.pass === "trans" ? 900 : 0; mesh.frustumCulled = false; mesh.userData.overlay = true;
            rt.add(mesh); return mesh;
          });
        },
        remove: function (name) { (items[name] || []).forEach(function (m) { rt.remove(m); m.geometry.dispose(); m.material.dispose(); }); delete items[name]; },
        stat: function () { var o = {objects: 0, tris: {}}; Object.keys(items).forEach(function (k) { o.objects += items[k].length; o.tris[k] = items[k].reduce(function (a, m) { return a + m.geometry.index.count / 3; }, 0); });   // Q473 test hook
          o.inScene = rt.children.filter(function (m) { return m.userData && m.userData.overlay; }).length; return o; }
      };
    }
    function GLOverlay(a) {
      var gl = a.webgl.gl, items = {}, U = {};
      var VS = "attribute vec3 aPos;attribute vec3 aNrm;uniform mat4 uMVP;varying vec3 vN;varying vec3 vP;void main(){vN=aNrm;vP=aPos;gl_Position=uMVP*vec4(aPos,1.0);}";
      var FS = "#ifdef GL_FRAGMENT_PRECISION_HIGH\nprecision highp float;\n#else\nprecision mediump float;\n#endif\nvarying vec3 vN;varying vec3 vP;uniform vec3 uColor;uniform vec3 uEye;uniform float uAlpha;uniform float uLit;" +
        "void main(){vec3 n=normalize(vN);vec3 v=normalize(uEye-vP);if(dot(n,v)<0.0)n=-n;vec3 l=normalize(v+vec3(0.3,0.55,0.2));float d=max(dot(n,l),0.0);" +
        "vec3 c=uLit>0.5?uColor*(0.30+0.72*d):uColor;gl_FragColor=vec4(c,uAlpha);}";
      function sh2(t, s) { var o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o); if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(o)); return o; }
      var prog = gl.createProgram(); gl.attachShader(prog, sh2(gl.VERTEX_SHADER, VS)); gl.attachShader(prog, sh2(gl.FRAGMENT_SHADER, FS));
      gl.bindAttribLocation(prog, 0, "aPos"); gl.bindAttribLocation(prog, 1, "aNrm"); gl.linkProgram(prog);
      if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
      ["uMVP", "uColor", "uEye", "uAlpha", "uLit"].forEach(function (nm) { U[nm] = gl.getUniformLocation(prog, nm); });
      function rgb(h) { return [((h >> 16) & 255) / 255, ((h >> 8) & 255) / 255, (h & 255) / 255]; }
      function buf(type, data) { var b = gl.createBuffer(); gl.bindBuffer(type, b); gl.bufferData(type, data, gl.STATIC_DRAW); return b; }
      var self = {
        set: function (name, geos, spec) {
          this.remove(name);
          items[name] = geos.filter(function (g) { return g && g.count() && g.pos.length / 3 < 65535; }).map(function (g) {
            return {vb: buf(gl.ARRAY_BUFFER, new Float32Array(g.pos)), nb: buf(gl.ARRAY_BUFFER, new Float32Array(g.nrm)), ib: buf(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(g.idx)), count: g.idx.length, spec: spec, rgb: rgb(spec.color)};
          });
        },
        remove: function (name) { (items[name] || []).forEach(function (b) { gl.deleteBuffer(b.vb); gl.deleteBuffer(b.nb); gl.deleteBuffer(b.ib); }); delete items[name]; },
        stat: function () { var o = {objects: 0, tris: {}}; Object.keys(items).forEach(function (k) { o.objects += items[k].length; o.tris[k] = items[k].reduce(function (a, b) { return a + b.count / 3; }, 0); }); o.inScene = o.objects; return o; }   // Q473 test hook
      };
      function drawItem(b) {
        gl.uniform3f(U.uColor, b.rgb[0], b.rgb[1], b.rgb[2]); gl.uniform1f(U.uAlpha, b.spec.alpha == null ? 1 : b.spec.alpha); gl.uniform1f(U.uLit, b.spec.lit === false ? 0 : 1);
        gl.bindBuffer(gl.ARRAY_BUFFER, b.vb); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0); gl.bindBuffer(gl.ARRAY_BUFFER, b.nb); gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 0, 0);
        gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, b.ib); gl.drawElements(gl.TRIANGLES, b.count, gl.UNSIGNED_SHORT, 0);
      }
      a.webgl.onAfterDraw(function (ctx) {
        var all = []; Object.keys(items).forEach(function (k) { all = all.concat(items[k]); });
        if (!all.length) return;
        gl.useProgram(prog); gl.uniformMatrix4fv(U.uMVP, false, ctx.mvp); gl.uniform3f(U.uEye, ctx.eye[0], ctx.eye[1], ctx.eye[2]);
        gl.enableVertexAttribArray(0); gl.enableVertexAttribArray(1); gl.disable(gl.CULL_FACE); gl.enable(gl.DEPTH_TEST); gl.depthMask(true); gl.disable(gl.BLEND);
        all.filter(function (b) { return b.spec.pass === "opaque"; }).forEach(drawItem);
        gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false);
        all.filter(function (b) { return b.spec.pass === "trans"; }).forEach(drawItem);
        gl.disable(gl.DEPTH_TEST);
        all.filter(function (b) { return b.spec.pass === "xray"; }).forEach(drawItem);
        gl.enable(gl.DEPTH_TEST); gl.depthMask(true); gl.disable(gl.BLEND);
      });
      return self;
    }

    /* ====================================================================================================
     * UI
     * ================================================================================================== */
    var CSS = [
      ".us-hdl{position:fixed;z-index:2147482002;display:grid;grid-template-columns:repeat(3,36px);gap:3px;padding:4px;border-radius:12px;background:rgba(14,19,26,.82);border:1px solid #2a3646;touch-action:none}",
      ".us-hdl[hidden]{display:none}",
      ".us-hdl button{width:36px;height:36px;padding:0;border-radius:9px;border:1px solid #39506a;background:#1b2532;color:#e6edf5;font:600 17px/1 system-ui,sans-serif;cursor:pointer}",
      ".us-hdl button:active{background:#2b6cb0}",
      ".us-h-tilt{display:flex;align-items:center;justify-content:center;font:600 11px system-ui,sans-serif;color:#98a6b8}",
      "#us-root{--bg:#0e131a;--panel:#161d27;--line:#2a3646;--ink:#e6edf5;--dim:#98a6b8;--acc:#6cb4ff;--warn:#ff9d8a;position:fixed;z-index:81;background:var(--bg);color:var(--ink);font:13px/1.35 system-ui,-apple-system,Segoe UI,sans-serif;display:none;flex-direction:column;min-width:0;min-height:0;box-sizing:border-box;color-scheme:dark}",
      "#us-root *{box-sizing:border-box}",
      "body.nmsk-us #us-root{display:flex}",
      /* Q405: the split screen opens at 40 % of the width so the figure keeps >= 60 % (Q393 rule); the divider still drags */
      "body.nmsk-us.us-side #us-root{top:0;right:0;bottom:0;width:var(--us-w,40vw);border-left:1px solid var(--line)}",
      "body.nmsk-us.us-stack #us-root{left:0;right:0;bottom:0;height:var(--us-h,40vh);border-top:1px solid var(--line)}",
      "body.nmsk-us.us-tab #us-root{inset:0}",
      "body.nmsk-us.us-tab.us-t3d #us-root{display:none}",
      "body.nmsk-us.us-side #app{width:calc(100vw - var(--us-w,40vw))!important;grid-template-columns:minmax(0,1fr)!important;overflow:hidden}",
      "body.nmsk-us.us-side #app aside,body.nmsk-us.us-side #app #inspector,body.nmsk-us.us-stack #app:not(.phone) aside,body.nmsk-us.us-stack #app:not(.phone) #inspector{display:none!important}",
      "body.nmsk-us.us-stack #app:not(.phone){grid-template-columns:minmax(0,1fr)!important}",
      "body.nmsk-us.us-stack #app{height:calc(100vh - var(--us-h,40vh))!important;min-height:0}",
      "body.nmsk-us.us-side.us-z #view{width:calc(100vw - var(--us-w,40vw))!important;right:auto!important}",
      "body.nmsk-us.us-stack.us-z #view{height:calc(100vh - var(--us-h,40vh))!important;bottom:auto!important}",
      "body.nmsk-us.us-side.us-z #topright{right:calc(var(--us-w,40vw) + .9rem)!important}",
      "body.nmsk-us.us-side.us-z #cut-panel{right:calc(var(--us-w,40vw) + 12px)!important}",
      "@media (max-width:1300px){body.nmsk-us.us-side.us-z #topright{top:calc(2.7rem + var(--safe-t,0px))!important}}",
      "#us-div{position:absolute;z-index:3;background:transparent}",
      "body.us-side #us-div{left:-5px;top:0;bottom:0;width:10px;cursor:col-resize}",
      "body.us-stack #us-div{top:-5px;left:0;right:0;height:10px;cursor:row-resize}",
      "body.us-tab #us-div{display:none}",
      "#us-div:hover,#us-div.drag{background:rgba(108,180,255,.35)}",
      ".us-head{display:flex;align-items:center;gap:6px;padding:6px 8px 6px 64px;border-bottom:1px solid var(--line);flex:0 0 auto;flex-wrap:wrap}",   /* Q344: room for the shared grip + menu dots, so they cover no title */
      "@media (pointer:coarse){.us-head{padding-left:82px}}",
      "body.mode-on #nm-g-x-us-root,body.mode-on #nm-d-x-us-root{display:none!important}",   /* docked as a mode's picture it is not draggable */
      ".us-head b{font-size:14px}",
      ".us-badge{background:#3a1f1a;color:var(--warn);border:1px solid #7a3a2f;border-radius:999px;padding:2px 9px;font-weight:700;font-size:11.5px;letter-spacing:.02em}",
      ".us-sp{flex:1 1 8px}",
      "#us-root button,#us-root select,#us-root input{font:inherit;color:inherit}",
      "#us-root button{background:var(--panel);border:1px solid var(--line);border-radius:7px;padding:5px 9px;cursor:pointer;min-height:30px}",
      "#us-root button:hover{border-color:var(--acc)}",
      "#us-root button[aria-pressed=true],#us-root button.on{background:#1f3b5c;border-color:var(--acc);color:#fff}",
      "#us-root button:disabled{opacity:.45;cursor:default}",
      "#us-root select,#us-root input[type=number]{background:var(--panel);border:1px solid var(--line);border-radius:7px;padding:4px 6px;min-height:30px}",
      "#us-root input[type=range]{width:100%;accent-color:var(--acc);min-height:24px}",
      ".us-views{flex:1 1 0;min-height:0;display:grid;gap:4px;padding:4px;background:#000;position:relative}",
      ".us-views.star{grid-template-columns:1fr 2fr 1fr;grid-template-rows:1fr 2fr 1fr}",
      ".us-views.single{grid-template-columns:1fr;grid-template-rows:1fr}",
      ".us-view{position:relative;min-width:0;min-height:0;overflow:hidden;background:#000;border:1px solid #1d2733;touch-action:none;cursor:pointer}",
      ".us-view.us-act{border-color:var(--acc)}",
      ".us-gridb{display:none;position:absolute;left:6px;bottom:6px;z-index:6;width:40px;height:40px;padding:0!important;align-items:center;justify-content:center;border:1px solid #2a3542;border-radius:9px;background:rgba(10,14,20,.82);color:#cfe6ff;cursor:pointer}.us-gridb svg{display:block}.us-views.us-sm>.us-gridb{display:inline-flex}body.mode-us .us-views>.us-gridb{bottom:54px}body.us-fs .us-views>.us-gridb{display:none!important}",   /* Q483 */
      ".us-view canvas{position:absolute;image-rendering:auto}",
      ".us-view .ann{pointer-events:none;left:0;top:0}",
      ".us-view .us-hi{pointer-events:none;image-rendering:auto}",
      ".us-schem{position:absolute;left:6px;top:6px;width:84px;height:84px;background:rgba(10,14,20,.88);border:1px solid #2a3542;border-radius:7px;z-index:5;display:none;pointer-events:none}",
      "#us-root.ctl-off .us-ctl{display:none}",
      ".us-ctl .sec{display:contents}.us-ctl .sectabs{display:none;gap:4px;flex-wrap:wrap}.us-ctl .modrow{grid-column:1/-1}",
      "#us-root.ctl-tabs .us-ctl{grid-template-columns:1fr;max-height:36%}",
      "#us-root.ctl-tabs .sectabs{display:flex}",
      "#us-root.ctl-tabs .sec{display:grid;gap:6px}",
      "#us-root.ctl-tabs .sec:not(.us-act){display:none}",
      ".us-ctl.q393-us{grid-template-columns:1fr}#us-root .us-ctl.q393-us .sec{display:contents}#us-root .us-ctl.q393-us .sectabs{display:none}",   /* Q393: headings instead of tabs */
      /* Q264: overscroll-behavior:contain -- a touch-drag that scrolls this panel to its own boundary must not chain
         into the page/canvas beneath it (see PROJECT_STATE.md Q264). */
      ".us-ctl{flex:0 0 auto;max-height:46%;overflow:auto;overscroll-behavior:contain;padding:6px 8px 8px;border-top:1px solid var(--line);display:grid;gap:6px 14px;background:var(--bg);grid-template-columns:repeat(auto-fit,minmax(380px,1fr));align-content:start}",
      ".us-ctl>.us-status{grid-column:1/-1}",
      "body.us-tab .us-ctl{max-height:40%}",
      ".us-row{display:flex;gap:5px;align-items:center;flex-wrap:wrap}",
      ".us-row label{color:var(--dim);font-size:12px}",
      ".us-row .grow{flex:1 1 120px;min-width:90px}",
      ".us-row output{min-width:3.4em;color:#cfe6ff;font:12px ui-monospace,Menlo,monospace}",
      /* Q291: the −/+ frequency stepper (panel, mode card, full-screen sheet): 40 x 36 px targets, the value between them, the out-of-band note below */
      ".us-fq{display:flex;flex-direction:column;gap:4px;min-width:0}",
      ".us-fq .fq-row{display:flex;align-items:center;gap:6px;direction:ltr}",
      ".us-fq .fq-row label{color:inherit;opacity:.8;font-size:12.5px;direction:rtl}",
      ".us-fq .fq-b{min-width:40px;min-height:36px!important;padding:0 10px!important;border-radius:9px;font:700 18px/1 system-ui,sans-serif;touch-action:manipulation}",
      ".us-fq .fq-b:disabled{opacity:.4;cursor:default}",
      ".us-fq .fq-v{min-width:4.4em;text-align:center;font:600 13px ui-monospace,Menlo,monospace;color:inherit}",
      ".us-fq .fq-r{flex:1 1 120px;min-width:100px;min-height:30px;margin:0}",
      ".us-fq .fq-note{font-size:11.5px;line-height:1.3;color:#ffb13c;max-width:22em}",
      ".us-fq .fq-note:empty{display:none}",
      ".fs-sheet .us-fq{margin-bottom:8px;padding-bottom:8px;border-bottom:1px solid #2a3646}",
      ".us-read{font:12px/1.3 ui-monospace,Menlo,monospace;color:#cfe6ff;min-height:32px;padding:3px 8px;border-top:1px solid var(--line);flex:0 0 auto;word-break:break-word;max-height:3.9em;overflow:hidden}",
      ".us-status{color:var(--dim);font-size:11.5px}",
      ".us-info{position:absolute;inset:36px 0 0 0;background:var(--bg);z-index:7;overflow:auto;overscroll-behavior:contain;padding:10px 12px 40px;display:none}",
      ".us-info.show{display:block}",   /* Q499: z 5 -> 7, above the title row's window buttons (Q496, z 6): on a phone they stood over the sheet's first arrow */
      ".us-info h3{margin:14px 0 4px;font-size:14px}.us-info p,.us-info li{color:#c3cfdd}",
      ".us-info table{border-collapse:collapse;width:100%;font-size:11.5px;margin:4px 0}.us-info td,.us-info th{border:1px solid var(--line);padding:3px 5px;text-align:left;vertical-align:top}",
      ".us-info .st-verified_abstract{color:#7fe0a0}.us-info .st-secondary_checked{color:#d9e58a}.us-info .st-recalled_unverified{color:#ffb38a}.us-info .st-derived{color:#9fd0ff}.us-info .st-assumption{color:#c9b8ff}.us-info .st-owner_supplied{color:#ffe08a}",
      "#us-tab3d{position:fixed;z-index:91;right:8px;top:8px;display:none;gap:4px}",
      "body.nmsk-us.us-tab.us-t3d #us-tab3d{display:flex}",
      "#us-tab3d button{background:#161d27;color:#e6edf5;border:1px solid #2a3646;border-radius:999px;padding:6px 12px;min-height:34px;font:600 13px system-ui}",
      "#us-tab3d button[aria-pressed=true]{background:#1f3b5c;border-color:#6cb4ff}",
      ".us-diag{flex:0 0 auto;padding:2px 8px;font-size:11px;color:var(--dim);border-bottom:1px solid var(--line);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}",
      ".us-diag.bad{color:var(--warn);white-space:normal}",
      ".us-hint{flex:0 0 auto;padding:6px 8px;font-size:12px;background:#12263b;border-bottom:1px solid var(--acc);color:var(--ink)}",
      ".us-hint button{min-height:24px!important;padding:1px 8px!important;margin-left:6px}",
      "@media (max-width:760px),(max-width:900px) and (max-height:500px) and (orientation:landscape),(pointer:coarse) and (max-width:960px) and (max-height:500px) and (orientation:landscape){body.us-stack #us-root>.nm-grip,body.us-stack #us-root>.nm-dots{display:none!important}body.us-stack .us-head{padding:4px 8px;gap:4px}body.us-stack .us-head .us-badge{font-size:10.5px;padding:2px 6px}body.us-stack .us-head .us-sp{flex:0 0 100%;height:0}.us-diag:not(.bad){display:none}.us-hint{position:relative;min-height:46px;padding:3px 60px 3px 8px;font-size:11px;line-height:1.25}.us-hint button{position:absolute;right:6px;top:3px;min-width:44px;min-height:40px!important;margin:0}.us-read{min-height:0;max-height:1.5em;padding:2px 8px;font-size:11px;white-space:nowrap;text-overflow:ellipsis}}",   /* Q482: on a phone the lines of text give their height to the picture */
      /* Q267 (10): a thin, dismissible inline bar -- never a modal */
      ".us-wizard{flex:0 0 auto;display:flex;align-items:center;gap:6px;flex-wrap:wrap;padding:6px 8px;background:#1b2a1f;border-bottom:1px solid #3a6a46}",
      ".us-wizard[hidden]{display:none}",
      ".us-clip{flex:0 0 auto;display:flex;align-items:center;gap:6px;flex-wrap:wrap;padding:6px 8px;background:#18222f;border-bottom:1px solid var(--line)}",
      ".us-clip[hidden],.us-clip [hidden]{display:none}",
      ".us-clip input[type=range]{flex:1 1 110px;min-width:80px;margin:0}",
      ".us-clip .us-clip-t{color:var(--dim);font-variant-numeric:tabular-nums;white-space:nowrap}",
      ".us-wizard .wiz-q{font-weight:700;white-space:nowrap}",
      ".us-wizard input{min-width:120px;flex:0 1 160px}",
      ".us-wizard .wiz-res{display:flex;gap:4px;flex-wrap:wrap;max-height:4.6em;overflow:auto}",
      ".us-wizard .wiz-res button{min-height:26px;padding:2px 8px;font-size:12px}",
      ".us-wizard .wiz-x{margin-left:auto;min-height:26px;padding:1px 8px}",
      /* Q267 (6): opt-in tissue-thickness readout, a small non-intrusive strip near the view, separate from the Q256 dots */
      ".us-thick{flex:0 0 auto;padding:3px 8px;font:12px ui-monospace,Menlo,monospace;color:#cfe6ff;background:#10161f;border-bottom:1px solid var(--line)}",
      ".us-thick[hidden]{display:none}",
      "@media (max-width:520px),(max-height:520px){#us-root button{min-height:36px}#us-root select,#us-root input[type=number]{min-height:36px}}",
      /* Q289: CINE motion types + the clean split full-screen view */
      ".us-mo{display:grid;gap:6px;direction:rtl;font-family:Heebo,system-ui,sans-serif}",
      ".us-mo .mo-row{display:flex;gap:6px;flex-wrap:wrap;align-items:center}",
      ".us-mo .mo-more[hidden]{display:none}.us-mo .mo-more{display:grid;gap:6px}",
      ".us-mo button{min-height:34px;padding:4px 11px;border-radius:999px;font:600 13px Heebo,system-ui,sans-serif}",
      ".us-mo input[type=range]{flex:1 1 120px;min-width:110px;min-height:30px}",
      ".us-mo output{font-size:12px;opacity:.85}",
      ".us-mo .mo-st{margin-inline-start:auto}",
      ".us-arrow{position:absolute;left:8px;bottom:8px;z-index:6;display:flex;align-items:center;gap:6px;pointer-events:none;max-width:70%;direction:rtl}",
      ".us-arrow[hidden]{display:none}",
      ".us-arrow canvas{position:static;width:46px;height:46px;flex:0 0 auto;background:rgba(0,0,0,.45);border-radius:999px}",
      ".us-arrow span{font:700 12px Heebo,system-ui,sans-serif;color:#ffd37a;text-shadow:0 1px 2px #000,0 0 4px #000;line-height:1.25}",
      "#us-cinefs{position:fixed;inset:0;z-index:2147482000;background:#000;display:flex;flex-direction:row}",
      "#us-cinefs[hidden]{display:none}",
      "#us-cinefs[data-lay=col]{flex-direction:column}",
      "#us-cinefs .fs-3d,#us-cinefs .fs-us{flex:1 1 50%;min-width:0;min-height:0}",
      "#us-cinefs .fs-3d{background:#0b0f14}",
      ".fs-x,.fs-more{display:none;position:fixed;z-index:2147482003;top:calc(8px + env(safe-area-inset-top,0px));width:34px;height:34px;border-radius:999px;border:1px solid rgba(255,255,255,.18);background:rgba(10,14,20,.45);color:#fff;font:600 16px system-ui,sans-serif;cursor:pointer;transition:opacity .45s;align-items:center;justify-content:center;padding:0}",
      ".fs-x{left:8px;display:none!important}",
      ".fs-more{left:8px}",
      "body.us-fs .fs-more{display:flex}",
      "body.us-fs.fs-idle .fs-more{opacity:0}",
      ".fs-sheet{display:none;position:fixed;z-index:2147482003;left:8px;top:calc(50px + env(safe-area-inset-top,0px));width:min(430px,calc(100vw - 16px));max-height:60vh;overflow:auto;background:rgba(14,19,26,.96);border:1px solid #2a3646;border-radius:12px;padding:10px;color:#e6edf5}",
      "body.us-fs .fs-sheet:not([hidden]){display:block}",
      ".fs-sheet button{background:#161d27;border:1px solid #2a3646;color:#e6edf5;cursor:pointer}",
      ".fs-sheet button[aria-pressed=true]{background:#1f3b5c;border-color:#6cb4ff;color:#fff}",
      ".fs-sheet input[type=range]{accent-color:#6cb4ff}",
      "body.us-fs #us-root>*:not(.us-views){display:none!important}",
      "body.us-fs #us-root{border:0!important;background:#000!important}",
      "body.us-fs #us-root .us-views{padding:0;gap:0}",
      "body.us-fs #us-root .us-view{border:0;cursor:default}",
      "body.us-fs #us-root .us-schem{display:none!important}",
      "body.us-fs #app>header,body.us-fs #app>aside,body.us-fs #inspector,body.us-fs .mob-bar,body.us-fs #tools,body.us-fs #hover,body.us-fs #frame-note,body.us-fs #axes,body.us-fs #scalebar,body.us-fs #brand,body.us-fs #topright,body.us-fs #rail,body.us-fs #info,body.us-fs #foot,body.us-fs #modal,body.us-fs #cut-panel,body.us-fs #lab-layer,body.us-fs #lab-panel,body.us-fs #pm-panel,body.us-fs #ng-panel,body.us-fs #pose-panel,body.us-fs #pose-banner,body.us-fs #sym-banner,body.us-fs #sym-panel,body.us-fs #nmsk-clinical-bar,body.us-fs #nmsk-clinical-toast,body.us-fs #us-tab3d,body.us-fs #q301-bar,body.us-fs #q301-sheet{display:none!important}",   /* Q493: the page's control bar (Q301) was not in this list: opened from the scan panel, the "clean" full screen kept it on the 3-D half (4 rows, 191 px at 1400 px), under the play button, and a probe near the top was under it */
      "body.us-fs #app{grid-template-columns:minmax(0,1fr)!important;grid-template-rows:minmax(0,1fr)!important;min-height:0!important}",
      "body.us-fs #app>#stage{grid-column:1!important;grid-row:1!important}",
      ".fs-bar{display:none;position:fixed;bottom:0;left:0;right:0;z-index:2147482002;align-items:center;gap:10px;padding:8px 16px calc(8px + env(safe-area-inset-bottom,0px)) 16px;background:linear-gradient(transparent,rgba(0,0,0,.72));color:#fff;font:500 13px Heebo,system-ui,sans-serif;direction:ltr;transition:opacity .45s}",
      "body.us-fs .fs-bar{display:flex}",
      "body.us-fs.fs-idle .fs-bar{background:transparent}body.us-fs.fs-idle .fs-bar>*:not(.fs-play):not(.us-stp):not(.fs-tm),body.us-fs.fs-idle .fs-tm>*{opacity:.25}",   /* Q440: the play / pause never fades */
      ".fs-bar .fs-play{width:36px;height:36px;border-radius:50%;border:none;background:#2979ff;color:#fff;font-size:16px;cursor:pointer;display:flex;align-items:center;justify-content:center;padding:0;flex:0 0 auto;line-height:1;transition:background .15s}",
      ".fs-bar .fs-play:hover{background:#448aff}",
      ".fs-bar .fs-prog{flex:1 1 auto;height:4px;min-width:80px;accent-color:#2979ff;cursor:pointer}",
      ".fs-bar .fs-time{font-variant-numeric:tabular-nums;white-space:nowrap;min-width:70px;text-align:right;font-size:12px;opacity:.9}",
      /* Q440: labels / tissue display / pins / pulse sheet, the structure card, the pulse chip, the full-screen play pill + label buttons */
      ".us-tx{display:grid;gap:6px;direction:rtl;font-family:Heebo,system-ui,sans-serif}",
      ".us-tx .tx-row{display:flex;gap:6px;flex-wrap:wrap;align-items:center}",
      ".us-tx .tx-row>label{font-size:12.5px;opacity:.85;min-width:4.5em}",
      ".us-tx button{min-height:34px;padding:3px 10px;border-radius:999px;font:600 13px Heebo,system-ui,sans-serif;cursor:pointer}",
      ".us-tx input[type=range]{flex:1 1 110px;min-width:90px;min-height:28px}",
      ".us-tx input[type=search],.us-tx select{flex:1 1 160px;min-width:0;min-height:34px;border-radius:8px;padding:2px 8px;font:13px Heebo,system-ui,sans-serif}",
      ".us-tx output{font-size:12px;opacity:.85;min-width:3.6em}",
      ".us-tx .tx-sub{font-weight:700;font-size:12.5px;margin-top:4px}",
      ".us-tx .tx-cls .tx-sw{width:14px;height:14px;border-radius:4px;flex:0 0 auto}.us-tx .tx-cls .tx-nm{flex:1 1 8em;font-size:12.5px;min-width:6em}",
      ".us-tx .tx-cls button{min-height:30px;padding:2px 9px;font-size:12px}",
      ".us-tx .tx-res{display:flex;gap:4px;flex-wrap:wrap}.us-tx .tx-res:empty{display:none}",
      ".us-tx .tx-none{font-size:12px;opacity:.75}",
      ".us-tx .tx-pin{border-color:#ff3df2!important}",
      ".us-tx .tx-src summary{cursor:pointer;font-size:12px;font-weight:600}.us-tx .tx-src p{font-size:11.5px;line-height:1.35;margin:4px 0}",
      ".us-pop{position:absolute;z-index:8;background:rgba(14,19,26,.96);color:#e6edf5;border:1px solid #ff3df2;border-radius:10px;padding:8px 10px;display:flex;flex-wrap:wrap;gap:6px;align-items:center;font:13px Heebo,system-ui,sans-serif;box-shadow:0 6px 20px rgba(0,0,0,.4)}",
      ".us-pop[hidden]{display:none}.us-pop b{flex:1 1 100%;font-size:13px}.us-pop .us-pop-k{font-size:11.5px;opacity:.75;flex:1 1 auto}",
      ".us-pop button{min-height:36px;border-radius:999px;padding:3px 12px;background:#2a1030;border:1px solid #ff3df2;color:#fff;font:600 13px Heebo,system-ui,sans-serif;cursor:pointer}",
      ".us-pop .us-pop-x{background:transparent;border-color:#4a5868;padding:3px 10px}",
      /* Q465: the abbreviation key of the image */
      ".us-key{position:absolute;z-index:6;display:flex;flex-direction:column;gap:4px;align-items:stretch;pointer-events:auto;font:12px Heebo,system-ui,sans-serif;color:#e6edf5}",
      ".us-key[hidden]{display:none}.us-key:not(.side){flex-direction:column}",
      ".us-key .us-key-b{align-self:flex-start;min-height:32px;padding:2px 12px;border-radius:999px;background:rgba(14,19,26,.88);border:1px solid #5b6b7d;color:#fff;font:600 12.5px Heebo,system-ui,sans-serif;cursor:pointer}",
      ".us-key.side .us-key-b{order:-1}",
      ".us-key .us-key-l{overflow:auto;min-height:0;background:rgba(10,14,20,.9);border:1px solid #2d3a48;border-radius:8px;padding:5px 7px;display:grid;gap:2px}",
      ".us-key .us-key-l[hidden]{display:none}",
      ".us-key .us-key-r{display:flex;gap:6px;direction:ltr;text-align:left;line-height:1.3}.us-key .us-key-r b{flex:0 0 auto;color:#ffd37a;font-weight:700}.us-key .us-key-r b.gen{font-style:italic;font-weight:600}",
      ".us-key .us-key-r span{flex:1 1 auto;min-width:0;overflow-wrap:break-word;hyphens:auto}",
      ".us-key .us-key-n{font-size:11px;opacity:.75;margin-top:3px;direction:rtl;text-align:right}",
      ".us-view canvas.us-pc{position:absolute;left:auto;right:30px;top:4px;width:110px;height:32px;pointer-events:none;border-radius:6px;z-index:4}",
      ".fs-p3{display:none;position:fixed;z-index:2147482003;transform:translateX(-50%);min-height:44px;padding:0 20px;border-radius:999px;border:0;background:#2979ff;color:#fff;font:700 15px Heebo,system-ui,sans-serif;cursor:pointer;box-shadow:0 4px 14px rgba(0,0,0,.35)}",
      "body.us-fs .fs-p3:not([hidden]){display:inline-flex;align-items:center}",
      ".fs-p3[aria-pressed=true]{background:#c53030}",
      ".fs-bar .fs-frz{font-size:11px;white-space:nowrap;color:#ffd37a}.fs-bar .us-stp{width:36px;height:36px;font-size:11px;padding:0;letter-spacing:-1px}",
      ".fs-bar .fs-tb{height:30px;min-width:30px;border-radius:999px;border:1px solid rgba(255,255,255,.35);background:rgba(0,0,0,.45);color:#fff;font:700 12px system-ui,sans-serif;cursor:pointer;padding:0 8px;flex:0 0 auto}",
      "@media (max-width:520px){.fs-bar{flex-wrap:wrap;row-gap:6px;gap:6px;padding-left:8px;padding-right:8px}.fs-bar .fs-time{min-width:0;font-size:11px}.fs-bar .fs-tb{padding:0 6px;min-width:28px}.fs-bar::after{content:'';flex:0 0 100%;height:0;margin-top:-6px;order:1}.fs-tm~*{order:2}}",
      /* Q484: the "frozen i / n" counter had its own place in the wrapping row: pausing (or one digit more) added a row and ❙◀ ▶ ▶❙ moved from under the finger. On narrow screens it sits under the time, inside the row's height */
      ".fs-tm{display:contents}@media (max-width:900px){.fs-bar{gap:6px;padding-left:8px;padding-right:8px}.fs-bar .fs-prog{flex-basis:40px;min-width:40px}.fs-tm{display:flex;flex-direction:column;align-items:flex-end;justify-content:center;height:36px;line-height:1.25;flex:0 0 auto}}",
      ".fs-sheet .us-tx{margin-top:8px;padding-top:8px;border-top:1px solid #2a3646}",
      ".fs-sheet .us-tx button{background:#161d27;border:1px solid #2a3646;color:#e6edf5}.fs-sheet .us-tx button[aria-pressed=true]{background:#1f3b5c;border-color:#6cb4ff}",
      ".fs-bar .fs-esc{width:28px;height:28px;border-radius:50%;border:1px solid rgba(255,255,255,.3);background:rgba(0,0,0,.4);color:#fff;font-size:12px;cursor:pointer;display:flex;align-items:center;justify-content:center;padding:0;flex:0 0 auto}",
      /* Q491: the transport bar (step back / play-freeze / step on) and the bar's other buttons are finger-sized: 40 px with a mouse, 44 px on a touch or narrow screen;
         on those screens the idle bar fades to 60 % instead of 25 % (there is no hover to wake it, and the dim buttons could not be read) */
      ".fs-bar .fs-tb{height:36px}.fs-bar .us-stp{width:40px;height:40px}.fs-bar .fs-play{width:44px;height:44px}.fs-bar .fs-esc{width:36px;height:36px;font-size:14px}",
      "@media (max-width:900px),(pointer:coarse){.fs-bar .fs-tb{height:44px}.fs-bar .us-stp{width:44px;height:44px}.fs-bar .fs-esc{width:44px;height:44px}.fs-tm{height:44px}" +
      "body.us-fs.fs-idle .fs-bar>*:not(.fs-play):not(.us-stp):not(.fs-tm),body.us-fs.fs-idle .fs-tm>*{opacity:.6}}",
      "@media (min-width:380px) and (max-width:900px),(min-width:380px) and (pointer:coarse){.fs-bar .fs-tb:not(.us-stp){min-width:40px}}",
      /* (Q484 kept: where the bar is one tight row, 521-759 px, and on the narrowest phones, the widths are the old ones, so the longest counter still moves no button; the height is 44) */
      "@media (max-width:379px){.fs-bar .fs-esc{width:34px}}@media (max-width:359px){.fs-bar .us-stp{width:36px}.fs-bar .fs-play{width:36px;height:36px}}",
      "@media (min-width:521px) and (max-width:759px){.fs-bar .us-stp{width:36px}.fs-bar .fs-play{width:36px;height:36px}.fs-bar .fs-esc{width:28px;border-radius:999px}.fs-bar .fs-tb:not(.us-stp){min-width:30px}}",
      ".us-busybar{position:fixed;height:3px;z-index:2147482000;pointer-events:none;overflow:hidden;background:rgba(108,180,255,.28)}.us-busybar[hidden]{display:none}.us-busybar::after{content:'';position:absolute;top:0;bottom:0;left:0;width:35%;background:#6cb4ff;transform:translateX(-100%);will-change:transform;animation:usBusyQ491 1s linear infinite}@keyframes usBusyQ491{from{transform:translateX(-100%)}to{transform:translateX(286%)}}@media (prefers-reduced-motion:reduce){.us-busybar::after{animation:none;transform:none;left:0;width:100%;opacity:.7}}"
    ].join("\n");
    function el(tag, attrs, kids) {
      var e = document.createElement(tag);
      if (attrs) Object.keys(attrs).forEach(function (k) {
        if (k === "text") e.textContent = attrs[k]; else if (k === "html") e.innerHTML = attrs[k];
        else if (k.slice(0, 2) === "on") e.addEventListener(k.slice(2), attrs[k]); else e.setAttribute(k, attrs[k]);
      });
      (function addk(list) { list.forEach(function (c) { if (Array.isArray(c)) addk(c); else if (c) e.appendChild(c); }); })(kids || []);
      return e;
    }
    function chooseLayout() {
      var w = window.innerWidth, h = window.innerHeight;
      if (S.lay !== "auto") return S.lay;
      /* Q410: never full screen by default -- a phone gets the pane beside (sideways) or under (upright) the figure, which keeps its
         window; full screen ("tab") stays one tap away on the layout button, and the same button brings the figure back */
      return w >= h ? "side" : "stack";
    }
    function fireResize() { firing = true; try { window.dispatchEvent(new Event("resize")); } catch (e) {} firing = false; }
    function applyLayout() {
      var lay = chooseLayout(), b = document.body;
      ["us-side", "us-stack", "us-tab"].forEach(function (c) { b.classList.remove(c); });
      b.classList.toggle("nmsk-us", S.open);
      if (!S.open) { b.classList.remove("us-t3d"); b.classList.remove("us-z"); fireResize(); return; }
      b.classList.add("us-" + lay);
      b.classList.toggle("us-t3d", lay === "tab" && S.tab === "3d");
      b.classList.toggle("us-z", api.kind === "webgl");
      fireResize(); fitControls();
      setTimeout(function () { fitControls(); relayoutViews(); }, 60);
    }
    function fitControls() { if (!root) return; var h = root.getBoundingClientRect().height; root.classList.toggle("ctl-tabs", h > 0 && h < 1000); }

    function build() {
      if (root) return;
      var st = document.createElement("style"); st.textContent = CSS; document.head.appendChild(st);
      root = el("div", {id: "us-root", role: "region", "aria-label": "Ultrasound: simulated B-mode", "data-nmsk-move": "the scan panel"});   /* Q344: opts in to the shared drag grip + menu (viewer/q305) */
      var head = el("div", {class: "us-head"}, [
        el("b", {text: "Ultrasound"}), el("span", {class: "us-badge", text: BADGE}), el("span", {class: "us-sp"}),
        (ui.layBtn = el("button", {type: "button", title: "Layout: auto / side by side / stacked / full screen (tabs; tap again to come back)", onclick: cycleLayout, text: "◫"})),
        (ui.ctlBtn = el("button", {type: "button", id: "us-ctlbtn", title: "Show / hide the controls (more room for the images)", "aria-pressed": "true", onclick: function () { var off = root.classList.toggle("ctl-off"); ui.ctlBtn.setAttribute("aria-pressed", String(!off)); setTimeout(relayoutViews, 50); }, text: "Controls"})),
        el("button", {type: "button", title: "Assumptions, acoustic table, sources and limits of the simulation", onclick: function () { ui.info.classList.toggle("show"); }, text: "Info"}),
        el("button", {type: "button", title: "Save the selected image as PNG (with the badge)", onclick: savePng, text: "PNG"}),
        el("button", {type: "button", title: "Close ultrasound", "aria-label": "Close ultrasound", onclick: function () { setOpen(false); }, text: "✕"})
      ]);
      ui.info = el("div", {class: "us-info"});
      ui.diag = el("div", {class: "us-diag"}); ui.hint = el("div", {class: "us-hint", role: "note"}); ui.hint.style.display = "none";
      /* Q267 (10): the inline wizard strip -- a thin, dismissible bar, never a modal; shown only when applyPreset() finds a
         real question to ask (>=2 candidates for the chosen category). */
      ui.wizard = el("div", {class: "us-wizard", role: "note", hidden: true}, [
        (ui.wizQ = el("span", {class: "wiz-q"})),
        (ui.wizInput = el("input", {type: "search", placeholder: "name or abbreviation…", "aria-label": "Search", oninput: function () { renderWizard(ui.wizInput.value); }})),
        (ui.wizRes = el("span", {class: "wiz-res"})),
        btn("✕", "Dismiss (the depth / dynamic range / CINE already set above stay as they are)", hideWizard, {class: "wiz-x"})
      ]);
      /* Q325: the injection clip bar -- offered while the needle tool holds a planned path */
      ui.clipShow = btn("Show in scan", "Seat the probe so that the scan plane holds the planned needle path (in-plane approach)", function () { clipShow({}); });
      ui.clipOop = btn("out of plane", "Out-of-plane approach: the probe over the target, across the needle -- the shaft shows only where it crosses the plane", function () { clipShow({oop: !clip.oop}); }, {"aria-pressed": "false"});
      ui.clipPlay = btn("▶", "Play: the tip advances from the entry to the target", function () { if (clip.playing) clipPause(); else clipPlay(false); });
      ui.clipT = el("input", {type: "range", min: "0", max: "1000", step: "1", value: "1000", "aria-label": "Needle advance, entry to target", oninput: function () { clipPause(); clipSet(+this.value / 1000); }});
      ui.clipRun = [ui.clipPlay, btn("◀", "Step back", function () { clipStep(-1); }), btn("▶|", "Step forward", function () { clipStep(1); }),
        btn("↺", "Replay from the entry", function () { clipPlay(true); }), ui.clipT, btn("✕", "Leave the needle clip (the probe stays where it is)", function () { clipStop(); })];
      ui.clipTxt = el("span", {class: "us-clip-t", text: ""});
      ui.clip = el("div", {class: "us-clip", role: "group", "aria-label": "Injection clip", hidden: true}, [el("b", {text: "Needle"}), ui.clipShow, ui.clipOop].concat(ui.clipRun.slice(0, 4), [ui.clipT, ui.clipTxt, ui.clipRun[5]]));
      ui.views = el("div", {class: "us-views star"});
      ui.gridB = el("button", {type: "button", class: "us-gridb", "aria-pressed": "false", onclick: function (e) { e.stopPropagation(); ui.viewBtn.click(); }}); ui.views.appendChild(ui.gridB);   // Q483
      ui.schem = el("canvas", {class: "us-schem", width: "84", height: "84", "aria-hidden": "true"}); ui.views.appendChild(ui.schem);
      /* Q289: the scan-direction arrow, at the edge of the image area (shown while a CINE motion type plays) */
      ui.arrowBox = el("div", {class: "us-arrow", hidden: true, role: "img", "aria-label": "כיוון הסריקה"}, [(ui.arrow = el("canvas", {width: "92", height: "92"})), (ui.arrowTxt = el("span", {text: ""}))]);
      ui.views.appendChild(ui.arrowBox);
      ui.views.addEventListener("click", function () { if (views.some(function (w) { return w.pz && w.pz.busy(); })) return; if (fs.on) { if (!fs.sheet.hidden) { fs.sheet.hidden = true; fs.more.setAttribute("aria-expanded", "false"); } else setCine(!S.cine); fsWake(); } });   // full screen: tap the image = pause / play
      ui.read = el("div", {class: "us-read", text: "Click the skin in the 3D view to place the probe; hover an image for tissue, structure, depth and echo level."});
      /* Q267 (6): opt-in, off by default (S.thickness) -- see tog("thickness", ...) in buildControls() */
      ui.thick = el("div", {class: "us-thick", hidden: true});
      ui.ctl = el("div", {class: "us-ctl"}); buildControls(ui.ctl);
      /* Q393, owner: "less explanatory text, and the change options under clear headings, collapsed, opening by topic as needed". Always
         on top: the method (1 / 2), the probe, the frequency, the depth and the gain; below, titled sections that open one at a time (the
         last one is remembered); long notes become one line with the rest under "More". The section tabs give way to the headings. */
      try {
        var L393 = G.NMSKLayout;
        if (L393 && L393.accordion) {
          var c393 = ui.ctl, rowOf = function (x) { return x && x.closest ? x.closest(".us-row") : null; };
          var dep = rowOf(ui.depth), gain = rowOf(ui.gain);
          if (dep && gain && dep.parentNode) dep.parentNode.insertBefore(gain, dep.nextSibling);
          c393.classList.add("q393-us");
          var pk = Object.keys(ui).filter(function (k) { return k.indexOf("presetBtn_") === 0; })[0];
          L393.accordion(c393, {key: "us", wrap: [
            {title: "Presets", nodes: [pk ? rowOf(ui[pk]) : null, rowOf(ui.examSel)]},
            {title: "Placement and orientation", nodes: [rowOf(ui.placeBtn), rowOf(ui.rot)]},
            {title: "A / B compare", nodes: [rowOf(ui.abBtn)]},
            {title: "Tilt and sweep", nodes: [ui.starBox, ui.sweepBox]},
            {title: "Cine and frames", nodes: [ui.playBox]},
            {title: "Image: TGC, focus, dynamic range", nodes: [rowOf(ui.tgc), rowOf(ui.focus), rowOf(ui.dr)]},
            {title: "Simulation layers", nodes: [rowOf(ui.togs && ui.togs.speckle)]},
            {title: "Labels, tissue display, pulse", nodes: [ui.txBox]},
            {title: "More", nodes: [rowOf(ui.togs && ui.togs.hidden)]}]});
          L393.terse(c393, ".us-status", 110);
        }
      } catch (e393) {}
      var div = el("div", {id: "us-div", title: "Drag to resize"});
      div.addEventListener("pointerdown", function (e) {
        div.setPointerCapture(e.pointerId); div.classList.add("drag");
        var mv = function (ev) {
          if (document.body.classList.contains("us-side")) document.documentElement.style.setProperty("--us-w", Math.max(Math.min(300, window.innerWidth * 0.4), Math.min(window.innerWidth * 0.4, window.innerWidth - ev.clientX)) + "px");
          else document.documentElement.style.setProperty("--us-h", Math.max(Math.min(220, window.innerHeight * 0.4), Math.min(window.innerHeight * 0.4, window.innerHeight - ev.clientY)) + "px");
          clearTimeout(timers.rs); timers.rs = setTimeout(function () { fireResize(); relayoutViews(); }, 60);
        };
        var up = function () { div.classList.remove("drag"); div.removeEventListener("pointermove", mv); div.removeEventListener("pointerup", up); };
        div.addEventListener("pointermove", mv); div.addEventListener("pointerup", up);
      });
      [div, head, ui.diag, ui.hint, ui.wizard, ui.clip, ui.info, ui.views, ui.read, ui.thick, ui.ctl].forEach(function (x) { root.appendChild(x); });
      document.body.appendChild(root);
      var tabs = el("div", {id: "us-tab3d"}, [el("button", {type: "button", text: "3D", "aria-pressed": "true"}), el("button", {type: "button", text: "Place probe", onclick: function () { S.placing = true; syncUi(); setStatus("Tap the skin to place the probe."); }}),
        el("button", {type: "button", text: "Image ▸", onclick: function () { S.tab = "image"; applyLayout(); relayoutViews(); }})]);
      document.body.appendChild(tabs); ui.tabs = tabs;
      head.insertBefore(ui.to3d = el("button", {type: "button", text: "◂ 3D", title: "Back to the 3D model", onclick: function () { S.tab = "3d"; applyLayout(); }}), head.children[1]);
      window.addEventListener("resize", function () { if (S.open && !firing) { onePicture(); applyLayout(); updateLayoutUi(); } });
    }
    function cycleLayout() {
      var seq = ["auto", "side", "stack", "tab"]; S.lay = seq[(seq.indexOf(S.lay) + 1) % seq.length]; S.tab = "image"; applyLayout(); updateLayoutUi();
      ui.layBtn.title = "Layout: " + S.lay; setStatus("layout: " + S.lay);
    }
    function updateLayoutUi() { if (ui.to3d) ui.to3d.style.display = chooseLayout() === "tab" ? "" : "none"; }

    function slider(label, min, max, step, key, fmt, onchg, title) {
      var out = el("output", {text: ""}), inp = el("input", {type: "range", min: String(min), max: String(max), step: String(step), class: "grow", "aria-label": title || label});
      inp.addEventListener("input", function () { onchg(+inp.value); out.textContent = fmt(+inp.value); });
      ui[key] = inp; ui[key + "Out"] = out; ui[key + "Fmt"] = fmt;
      return el("div", {class: "us-row"}, [el("label", {text: label}), inp, out]);
    }
    function setSlider(key, v) { if (ui[key]) { ui[key].value = String(v); ui[key + "Out"].textContent = ui[key + "Fmt"](v); } }
    function btn(text, title, fn, extra) { return el("button", Object.assign({type: "button", text: text, title: title || "", onclick: fn}, extra || {})); }
    /* Q291: the transmit frequency, 1-18 MHz in whole-MHz steps -- one compact −/+ stepper built for the panel, the US mode card (with a
       slider between the buttons) and the full-screen sheet; every copy stays in sync. The probe's typical band is a soft hint: outside it
       a short note appears, nothing is blocked or clamped to the band. */
    function setFreq(f) {
      f = LIB.freqRange(US).clamp(f); if (f === S.freq) return;
      S.freq = f; syncUi(); syncFreqUi(); if (modeRefresh) modeRefresh(); refresh();
    }
    function stepFreq(d) { setFreq(S.freq + d * LIB.freqRange(US).step); }
    function freqStepper(o) {
      o = o || {};
      var r = LIB.freqRange(US), he = !!o.he;
      function b(t, d) {
        var x = el("button", {type: "button", class: "fq-b", "data-fq": d > 0 ? "+" : "-", text: t, "aria-label": he ? (d > 0 ? "תדר גבוה ב-1 MHz" : "תדר נמוך ב-1 MHz") : (d > 0 ? "Frequency 1 MHz higher" : "Frequency 1 MHz lower"),
          title: d > 0 ? "1 MHz higher: finer resolution, more attenuation, less depth" : "1 MHz lower: coarser resolution, less attenuation, more depth"});
        x.addEventListener("click", function (e) { e.stopPropagation(); stepFreq(d); });
        return x;
      }
      var minus = b("\u2212", -1), plus = b("+", 1), out = el("output", {class: "fq-v", "data-fqv": "1", "aria-live": "polite", dir: "ltr"}), rng = null;   /* Q344: "10 MHz" is one left-to-right island: in a right-to-left card it read "MHz 10" */
      if (o.range) {
        rng = el("input", {type: "range", class: "fq-r", min: String(r.min), max: String(r.max), step: String(r.step), "aria-label": he ? "תדר (MHz)" : "Frequency (MHz)"});
        rng.addEventListener("input", function () { setFreq(+rng.value); });
        rng.addEventListener("click", function (e) { e.stopPropagation(); });
      }
      var lab = o.label ? el("label", {}, [el("b", {text: o.label})]) : null, note = el("div", {class: "fq-note", "data-fqn": "1"});
      var kids = rng ? [el("div", {class: "hd"}, [lab, out]), el("div", {class: "fq-row"}, [minus, rng, plus]), note] : [el("div", {class: "fq-row"}, [lab, minus, out, plus]), note];
      var box = el("div", {class: "us-fq" + (o.cls ? " " + o.cls : ""), "data-fq-box": o.where || ""}, kids);
      (ui.fqSteps = ui.fqSteps || []).push({box: box, minus: minus, plus: plus, out: out, rng: rng, note: note, he: he});
      syncFreqUi();
      return box;
    }
    function syncFreqUi() {
      var r = LIB.freqRange(US), n = LIB.freqBandNote(S.freq, S.probe, US);
      (ui.fqSteps || []).forEach(function (q) {
        q.out.textContent = S.freq + " MHz"; q.minus.disabled = S.freq <= r.min; q.plus.disabled = S.freq >= r.max;
        if (q.rng) q.rng.value = String(S.freq);
        q.note.textContent = n && !n.inBand ? (q.he ? n.he : n.text) : "";
        q.box.title = n ? (q.he ? n.he : n.text) : "";
        q.box.setAttribute("data-band", n ? (n.inBand ? "in" : "out") : "");
      });
    }

    function buildControls(ctl) {
      var mrow = el("div", {class: "us-row modrow"}, [
        (ui.modeBtn1 = btn("1 · 90° + tilt star", "Mode 1: the probe perpendicular to the skin as the big central image, surrounded by images tilted in the main directions", function () { setMode("star"); })),
        (ui.modeBtn2 = btn("2 · tilt + sweep", "Mode 2: set position, tilt and rotation, then a series of parallel image planes along the sweep direction", function () { setMode("sweep"); })),
        el("span", {class: "us-sp"}),
        (ui.secTabs = el("div", {class: "sectabs"}, [["probe", "Probe"], ["mode", "Mode"], ["image", "Image"], ["more", "More"]].map(function (d) { return el("button", {type: "button", "data-sec": d[0], text: d[1], onclick: function () { setSec(d[0]); }}); })))
      ]);
      /* probe section */
      ui.probeBtns = {};
      var r1 = el("div", {class: "us-row"}, [
        ["linear", "convex", "sector"].map(function (k) { return (ui.probeBtns[k] = btn(k === "linear" ? "Linear" : k === "convex" ? "Convex" : "Sector", k === "linear" ? "Linear array, 38-50 mm footprint" : k === "convex" ? "Curvilinear, 60-70 mm footprint" : "Phased-array sector, 20-25 mm footprint", function () { setProbe(k); })); }),
        el("label", {text: "width"}), (ui.widthSel = el("select", {"aria-label": "Probe footprint width in mm", onchange: function () { S.widths[S.probe] = +ui.widthSel.value; refresh(); }}))
      ]);
      var r2 = el("div", {class: "us-row"}, [el("label", {text: "MHz"}), freqStepper({where: "panel"})]);   // Q291: 1-18 MHz in whole-MHz steps (was four fixed buttons)
      var r3 = slider("Depth", 2, 15, 0.5, "depth", function (v) { return v.toFixed(1) + " cm"; }, function (v) { S.depthCm = v; if (S.focusCm > v) { S.focusCm = v * 0.6; setSlider("focus", S.focusCm); } refresh(); }, "Depth in cm");
      /* Q267 (4): "US diagnostic" preset pick-list */
      var rPreset = el("div", {class: "us-row"}, [el("label", {text: "US diagnostic:"})].concat(PRESETS.map(function (d) {
        return (ui["presetBtn_" + d.key] = btn(d.label, "Depth " + d.depthCm + " cm, dynamic range " + d.dr + " dB, " + d.freq + " MHz, continuous CINE, controls collapsed, centred on a " + d.clsKey.replace("_", "/") + " landmark if one can be found and picked", function () { applyPreset(d.key); }));
      })));
      /* Q407: standard exams (see EXAMS) + short / long axis of the same exam */
      ui.examSel = el("select", {"aria-label": "Standard exam", title: "Seat the probe for a common view"}, [el("option", {value: "", text: "Exam…"})].concat(EXAMS.map(function (d) { return el("option", {value: d.key, text: d.label}); })));
      ui.examSel.addEventListener("change", function () { if (ui.examSel.value) applyExam(ui.examSel.value, (EXAMS.filter(function (x) { return x.key === ui.examSel.value; })[0] || {}).mode || "trans"); });
      ui.examAx = btn("Short / long", "The same exam in the other axis (probe turned 90°)", function () { if (S.exam) applyExam(S.exam, S.examMode === "long" ? "trans" : "long"); else { S.rot = (S.rot + 90) % 360; syncUi(); refresh(); } });
      var rExam = el("div", {class: "us-row"}, [el("label", {text: "Exam:"}), ui.examSel, ui.examAx]);
      ui.placeBtn = btn("Place on skin", "Arm, then click / tap the skin in the 3D view", function () { S.placing = !S.placing; syncUi(); setStatus(S.placing ? "Click or tap the skin in the 3D view." : ""); });
      var r4 = el("div", {class: "us-row"}, [ui.placeBtn, btn("Screen centre", "Put the probe on the skin at the centre of the 3D view", function () { histMark(); defaultPlacement(true); histNote(false); S.sel = 0; refresh(true); }),
        (ui.orLong = btn("Longitudinal", "Long axis along the body / limb axis, marker cranial (screen left = cranial)", function () { S.refKey = "long"; S.rot = 0; syncUi(); refresh(); })),
        (ui.orTrans = btn("Transverse", "Long axis across, marker to the patient's right (screen left = patient right)", function () { S.refKey = "trans"; S.rot = 0; syncUi(); refresh(); })),
        btn("Zoom to probe", "Move the 3D camera close to the probe", function () { if (S.P) { api.focus(S.P, 420); } })]);
      /* Q267 (5): A/B side-by-side compare -- a toggle, not a 3rd mode: two independent probe placements that share every
         other control (depth, freq, gain, rotation, tilt/direction). "Place on skin" above arms whichever slot is picked here. */
      var rAB = el("div", {class: "us-row"}, [
        (ui.abBtn = btn("A / B compare", "Show two linked probe views at once (one per slot below); every slider except placement stays shared", function () { setAb(!S.ab); })),
        el("span", {class: "us-status", text: "placing:"}),
        (ui.slotABtn = btn("A", "“Place on skin” now arms slot A", function () { S.placeSlot = "A"; syncUi(); })),
        (ui.slotBBtn = btn("B", "“Place on skin” now arms slot B", function () { S.placeSlot = "B"; syncUi(); })),
        (ui.mirrorBtn = btn("mirror B ← A", "Put B at A's point reflected across the body midline, re-seated on the real skin there", mirrorBtoA))
      ]);
      var r5 = slider("Rotate", 0, 359, 1, "rot", function (v) { return Math.round(v) + "°"; }, function (v) { S.rot = v; refresh(); }, "Free rotation of the probe about the skin normal");
      /* Q255: CW/CCW nudge buttons beside the free-rotation slider -- "rotate the probe" reads as a relative turn (as when
         rotating from a short-axis to a long-axis view), not just an absolute 0-359 dial; this is the honest fix (unlike
         tilt direction, free rotation has no natural handful of discrete landmark positions to offer as preset buttons, so
         a nudge pair is the right idiom here, matching rotateBy()'s own wraparound rather than the plain slider's clamp).
         Sense verified against LIB.probeFrame/rodrigues: N is the OUTWARD skin normal, so by the right-hand rule increasing
         S.rot turns counter-clockwise as seen by the examiner looking down the normal at the probe on the skin. */
      r5.appendChild(btn("⟲ CCW", "Rotate the probe 5° counter-clockwise about the skin normal (as seen looking down at the probe on the skin)", function () { rotateBy(5); }));
      r5.appendChild(btn("CW ⟳", "Rotate the probe 5° clockwise about the skin normal (as seen looking down at the probe on the skin)", function () { rotateBy(-5); }));
      /* mode section */
      ui.starBox = el("div", {style: "display:grid;gap:6px"}, [slider("Tilt", 5, 30, 1, "tilt", function (v) { return v + "°"; }, function (v) { S.tilt = v; drawSchematic(); refresh(); }, "Tilt angle of the surrounding images"),
        el("div", {class: "us-status", text: "Centre = 90° to the skin. Ring = the handle leaning towards (clockwise from the right): away from marker (rock), away + heel, heel, toward + heel, toward marker (rock), toward + toe, toe, away + toe. Click a ring image to make it the main image."})]);
      ui.dirBtns = {};
      ui.sweepBox = el("div", {style: "display:grid;gap:6px"}, [
        slider("Tilt", 0, 45, 1, "mtilt", function (v) { return v + "°"; }, function (v) { S.mTilt = v; refresh(); }, "Tilt angle of the image plane"),
        slider("Direction", 0, 359, 5, "mdir", function (v) { return Math.round(v) + "°"; }, function (v) { S.mTiltDir = v; refresh(); }, "Direction in which the handle leans (0 = away from marker, 90 = heel, 180 = toward marker, 270 = toe)"),
        el("div", {class: "us-row"}, [[["away", 0], ["heel", 90], ["toward", 180], ["toe", 270]].map(function (d) { return (ui.dirBtns[d[1]] = btn(d[0], "Handle leans " + d[0] + (d[1] % 180 ? " (fan: the plane swings sideways)" : " the marker (rock: inside the image plane)"), function () { S.mTiltDir = d[1]; syncUi(); refresh(); })); })]),
        el("div", {class: "us-row"}, [el("label", {text: "Frames"}), (ui.nSel = el("select", {"aria-label": "Number of frames 3 to 9", onchange: function () { S.n = +ui.nSel.value; S.sel = Math.min(S.sel, S.n - 1); refresh(true); }}, [3, 4, 5, 6, 7, 8, 9].map(function (n) { var d = LIB.matrixDims(n); return el("option", {value: String(n), text: n + " (" + d[0] + "×" + d[1] + ")"}); }))),
          (ui.byBtn = btn("by step", "Switch between giving the step between frames and the total distance", function () { S.byTotal = !S.byTotal; syncUi(); refresh(); })),
          (ui.ctrBtn = btn("centred", "Centre the series on the placed position (default: first frame at the position, frame k at k x step)", function () { S.centered = !S.centered; syncUi(); refresh(); })),
          (ui.revBtn = btn("reverse", "Sweep in the opposite direction", function () { S.sign = -S.sign; syncUi(); refresh(); }))]),
        slider("Step", 3, 50, 1, "step", function (v) { return v + " mm"; }, function (v) { S.spacing = v; ui.totOut.textContent = totalText(); refresh(); }, "Distance between frames 3 mm to 5 cm"),
        slider("Total", 3, 50, 1, "total", function (v) { return v + " mm"; }, function (v) { S.total = v; ui.totOut.textContent = totalText(); refresh(); }, "Total sweep distance 3 mm to 5 cm"),
        el("div", {class: "us-row"}, [(ui.totOut = el("output", {text: ""})),
          (ui.followBtn = btn("follow organ", "The sweep follows the long axis (PCA of the mesh) of the chosen structure", function () { if (S.followSid < 0) { S.pick3d = true; setStatus("Click the organ in the 3D view."); syncUi(); } else { S.follow = !S.follow; syncUi(); refresh(true); } })),
          (ui.pickBtn = btn("pick organ", "Click a structure in the 3D view to follow", function () { S.pick3d = !S.pick3d; syncUi(); setStatus(S.pick3d ? "Click the organ in the 3D view." : ""); })),
          (ui.pickImgBtn = btn("organ under cursor", "Follow the structure last read under the cursor / tap in an image", function () { if (ui.lastSid != null && ui.lastSid >= 0 && ui.lastSid < 65534) setFollow(ui.lastSid); else setStatus("Hover or tap a structure in an image first."); })),
          (ui.followOut = el("output", {text: ""}))])
      ]);
      /* Q253 (3/4): view / cine / frame scrub -- shared by BOTH modes (previously sweep-only, so star/tilt mode had no cine at all) */
      ui.playBox = el("div", {style: "display:grid;gap:6px"}, [
        el("div", {class: "us-row"}, [(ui.viewBtn = btn("matrix", "Matrix of all frames / one big frame", function () { if (S.view === "single" && S.cine && S.cineMode === "continuous") setCine(false); S.view = S.view === "matrix" ? "single" : "matrix"; syncUi(); relayoutViews(); })),
          (ui.cineBtn = btn("▶ cine", "Play through the frames in place, as a movie (one big frame; use “matrix” / “single” above to switch views)", function () { setCine(!S.cine); })),
          el("label", {text: "fps"}), (ui.fpsSel = el("select", {"aria-label": "Cine frames per second / continuous speed", onchange: function () { S.fps = +ui.fpsSel.value; if (S.cine) { setCine(false); setCine(true); } }}, [1, 2, 3, 5, 8].map(function (f) { return el("option", {value: String(f), text: String(f)}); })))]),
        el("div", {class: "us-row"}, [(ui.cineModeBtn = btn("continuous", "Continuous: the probe genuinely slides / fans through a smooth range of positions, re-slicing a new frame at every step (at a reduced “live” resolution to stay real-time) instead of snapping between the step mode's precomputed frames", function () { if (S.cine) setCine(false); var wasFz = frz.on; frz.on = false; S.cineMode = S.cineMode === "continuous" ? "step" : "continuous"; syncUi(); if (wasFz && S.open && S.P) refresh(true);   /* Q491: the frozen plane is not one of the step planes */ })),
          (ui.contOut = el("output", {text: ""}))]),
        (ui.moBox = motionSheet({})),                                     // Q289: CINE motion types (+ "⋯ עוד" for playback / speed / plane / window, ⛶ full screen)
        slider("Frame", 1, 9, 1, "frame", function (v) { return "#" + v; }, function (v) { selectFrame(v - 1); }, "Scroll through the frames (9 tilt directions in star mode, n planes in sweep mode); disabled while continuous cine plays")
      ]);
      /* image section */
      var im1 = slider("Gain", -25, 25, 1, "gain", function (v) { return (v > 0 ? "+" : "") + v + " dB"; }, function (v) { S.gain = v; repaintAll(); }, "Overall gain");
      var im2 = slider("TGC far", -15, 15, 1, "tgc", function (v) { return (v > 0 ? "+" : "") + v + " dB"; }, function (v) { S.tgc = v; refresh(); }, "Extra gain at the maximum depth (time-gain compensation)");
      var im3 = slider("Focus", 0.5, 15, 0.5, "focus", function (v) { return v.toFixed(1) + " cm"; }, function (v) { S.focusCm = v; refresh(); }, "Transmit focus depth");
      var im4 = slider("Dyn. range", 30, 90, 5, "dr", function (v) { return v + " dB"; }, function (v) { S.dr = v; repaintAll(); }, "Display dynamic range");
      ui.togs = {};
      function tog(key, text, title) { return (ui.togs[key] = btn(text, title, function () { S[key] = !S[key]; syncUi(); if (key === "hidden" || key === "speckle" || key === "textures" || key === "reverb" || key === "noise") refresh(true); if (key === "fibres3d" || key === "planes3d") updateOverlay(); })); }
      var im5 = el("div", {class: "us-row"}, [tog("speckle", "speckle", "Synthetic seeded speckle (clearly synthetic; off = smooth tissue levels)"), tog("textures", "muscle / tendon texture", "Documented class textures: muscle septa, tendon fibrils and anisotropy"),
        tog("reverb", "reverberation", "A-line repeats behind air / lung"), tog("noise", "system noise", "Synthetic electronic noise floor (default off)"),
        tog("fibres3d", "fibre lines (3D)", "Faint fibre lines (pennation from the cited architecture table, rule-based layout in the mesh) and documented septa / aponeuroses as thin sheets, for the muscles the selected image cuts"),
        tog("planes3d", "all frame planes (3D)", "Also outline in the 3-D view the image planes of the other frames of the tilt star / sweep (yellow); off = the current image plane only. Never drawn while a continuous CINE plays."),
        tog("thickness", "tissue thickness", "Opt-in, off by default -- a live readout of the contiguous tissue band under the cursor/cross-hair, measured from this tool's own per-pixel tissue classification (no reference range shown: not citable from this project's own sources). A separate toggle from the source-reliability dots in the main Parts panel.")]);
      ui.legend3d = el("div", {class: "us-legend3d", style: "font-size:11px;line-height:1.35;opacity:.85;margin:2px 0 4px", text: "3-D view: green outline + blue fill = the plane of the image shown; salmon line = the beam axis; yellow dot = the skin contact point; grey body with a red ridge = the transducer (ridge = marker side). On request: yellow outlines = the other frames' planes, pink lines = muscle fibres."});
      var mo1 = el("div", {class: "us-row"}, [tog("hidden", "hidden structures", "Leave out the structures hidden in the 3D view (virtual dissection; skin always stays). Default: the whole body is imaged, as in a real patient."),
        btn("reset", "Back to defaults (probe stays)", function () { resetDefaults(); })]);
      ui.status = el("div", {class: "us-status", text: ""});
      function sec(name, kids) { var d = el("div", {class: "sec", "data-sec": name}, kids); ui.secs[name] = d; return d; }
      ui.secs = {};
      ui.sweepOnly = ui.sweepBox; ui.starOnly = ui.starBox;
      ui.txBox = tissueSheet({where: "panel"});                          // Q440
      [mrow, sec("probe", [r1, r2, r3, rPreset, rExam, r4, rAB, r5]), sec("mode", [ui.starBox, ui.sweepBox, ui.playBox]), sec("image", [im1, im2, im3, im4, im5, ui.legend3d, ui.txBox]), sec("more", [mo1]), ui.status].forEach(function (x) { ctl.appendChild(x); });
      setSec(S.sec);
    }
    function setSec(name) {
      S.sec = name;
      Object.keys(ui.secs || {}).forEach(function (k) { ui.secs[k].classList.toggle("us-act", k === name); });
      Array.prototype.forEach.call(ui.secTabs.querySelectorAll("[data-sec]"), function (b) { b.setAttribute("aria-pressed", String(b.dataset.sec === name)); });
    }
    function totalText() { var sp = spacing(); return "step " + (Math.round(sp * 10) / 10) + " mm · total " + (Math.round(sp * (S.n - 1) * 10) / 10) + " mm"; }
    function syncUi() {
      if (!ui.modeBtn1) return;
      clipUi();                                                          // Q325
      ui.modeBtn1.setAttribute("aria-pressed", String(S.mode === "star")); ui.modeBtn2.setAttribute("aria-pressed", String(S.mode === "sweep"));
      ["linear", "convex", "sector"].forEach(function (k) { ui.probeBtns[k].setAttribute("aria-pressed", String(S.probe === k)); });
      if (US) {
        ui.widthSel.innerHTML = ""; US.probes[S.probe].width_mm.forEach(function (w) { ui.widthSel.appendChild(el("option", {value: String(w), text: w + " mm"})); });
        ui.widthSel.value = String(S.widths[S.probe]);
      }
      syncFreqUi();
      setSlider("depth", S.depthCm); setSlider("rot", S.rot); setSlider("tilt", S.tilt); setSlider("mtilt", S.mTilt); setSlider("mdir", S.mTiltDir); setSlider("step", S.spacing); setSlider("total", S.total);
      setSlider("gain", S.gain); setSlider("tgc", S.tgc); setSlider("focus", S.focusCm); setSlider("dr", S.dr); setSlider("frame", S.sel + 1);
      if (ui.frame) ui.frame.max = String(S.mode === "star" ? 9 : S.n);
      ui.nSel.value = String(S.n); ui.fpsSel.value = String(S.fps);
      ui.placeBtn.setAttribute("aria-pressed", String(S.placing)); ui.orLong.setAttribute("aria-pressed", String(S.refKey === "long")); ui.orTrans.setAttribute("aria-pressed", String(S.refKey === "trans"));
      ui.starBox.style.display = S.mode === "star" ? "" : "none"; ui.sweepBox.style.display = S.mode === "sweep" ? "" : "none";
      Object.keys(ui.dirBtns).forEach(function (d) { ui.dirBtns[d].setAttribute("aria-pressed", String(+d === S.mTiltDir)); });
      ui.byBtn.textContent = S.byTotal ? "by total" : "by step"; ui.byBtn.setAttribute("aria-pressed", String(S.byTotal));
      ui.ctrBtn.setAttribute("aria-pressed", String(S.centered)); ui.revBtn.setAttribute("aria-pressed", String(S.sign < 0));
      ui.step.disabled = S.byTotal; ui.total.disabled = !S.byTotal; ui.totOut.textContent = totalText();
      ui.followBtn.setAttribute("aria-pressed", String(S.follow)); ui.pickBtn.setAttribute("aria-pressed", String(S.pick3d)); ui.followOut.textContent = S.followSid >= 0 ? (S.followName + (S.follow ? "" : " (off)")) : "no organ chosen";
      ui.viewBtn.textContent = S.view === "matrix" ? "matrix" : "single"; ui.viewBtn.setAttribute("aria-pressed", String(S.view === "matrix")); ui.cineBtn.setAttribute("aria-pressed", String(S.cine));
      ui.cineModeBtn.setAttribute("aria-pressed", String(S.cineMode === "continuous")); if (ui.frame) ui.frame.disabled = S.cine && S.cineMode === "continuous"; updateContReadout();
      Object.keys(ui.togs).forEach(function (k) { ui.togs[k].setAttribute("aria-pressed", String(!!S[k])); });
      if (ui.tabs) ui.tabs.children[1].setAttribute("aria-pressed", String(S.placing));
      /* Q267 (5) */
      if (ui.abBtn) {
        ui.abBtn.setAttribute("aria-pressed", String(S.ab));
        ui.slotABtn.setAttribute("aria-pressed", String(S.placeSlot === "A")); ui.slotBBtn.setAttribute("aria-pressed", String(S.placeSlot === "B"));
        ui.slotABtn.disabled = ui.slotBBtn.disabled = ui.mirrorBtn.disabled = !S.ab;
        if (ui.playBox) ui.playBox.style.display = S.ab ? "none" : "";    // cine / matrix-single don't apply to a fixed 2-up compare
      }
      /* Q267 (6) */
      if (ui.togs.thickness) ui.togs.thickness.setAttribute("aria-pressed", String(S.thickness));
      if (!S.thickness && ui.thick) ui.thick.hidden = true;
    }
    function setMode(m) { frz.on = false; S.mode = m; S.sel = 0; setCine(false); axisCache = {}; syncUi(); updateLayoutUi(); relayoutViews(); frames = []; refresh(true); }
    function mirrorPoint(P) { var bb = geo.bodyBox, cx = (bb.lo[0] + bb.hi[0]) / 2; return [2 * cx - P[0], P[1], P[2]]; }
    function mirrorBtoA() {                                              // Q267 (5): B <- A's point reflected across the body midline (x), re-seated on the real skin there
      if (!S.P) { setStatus("Place A first."); return; }
      var dd = seatMirrorB();                                            // Q273
      if (dd == null) { setStatus("No skin found near the mirrored point; move B manually."); return; }
      setStatus(dd > 5 ? "B mirrored to the opposite side (snapped " + dd.toFixed(0) + " mm to the nearest skin)." : "B mirrored to the opposite side."); syncUi(); refresh(true);
    }
    function setAb(on) {                                                 // Q267 (5): side-by-side A/B compare -- two independent placements, every other control (depth/freq/gain/rotation/tilt/direction) shared
      on = !!on; if (on === S.ab) return;
      S.ab = on;
      if (on) {
        if (S.mode !== "sweep") S.mode = "sweep";                        // the sweep box carries both the Tilt AND Direction sliders this mode shares with both slots
        setCine(false);
        if (!S.P2 && S.P) {
          S.abSnapMm = null;
          if (seatMirrorB() == null) { S.P2 = S.P.slice(); S.N2 = S.N.slice(); }   // Q273 seat (nearest skin to the mirror image, outward by the finding ray); no skin at all: degrade to two adjustable probes at the same start point
        }
        S.placeSlot = "A"; S.sel = 0;
      }
      syncUi(); relayoutViews(); frames = []; refresh(true);
    }
    function setProbe(k) {
      S.probe = k; var p = US.probes[k]; S.freq = p.freq_default; S.depthCm = p.depth_default_cm; S.focusCm = S.depthCm * 0.5; syncUi(); refresh(true);
    }
    function resetDefaults() { S.gain = 0; S.tgc = 0; S.dr = 60; S.focusCm = S.depthCm * 0.5; S.speckle = true; S.textures = true; S.reverb = true; S.noise = false; S.rot = 0; S.mTilt = 0; S.tilt = 15; syncUi(); refresh(true); }
    function rotateBy(deltaDeg) { S.rot = ((S.rot + deltaDeg) % 360 + 360) % 360; setSlider("rot", S.rot); refresh(); }   // Q255: CW/CCW nudge, wraps 359<->0 (the plain slider only clamps)
    function selectFrame(i) { S.sel = Math.max(0, Math.min(frames.length ? frames.length - 1 : 8, i)); relayoutViews(); syncUi(); updateOverlay(); if (S.mode === "star") refresh(true); }
    function setCine(on) {
      var wasCine = S.cine, wasCont = contState.active, wasFrz = frzOn();        // Q440: pausing a playing CINE freezes the pulse at its phase; playing releases it
      clearInterval(timers.cine); contState.active = false; contState.busy = false; contState.reseat = false; contState.sel = -1; if (contState.raf) { cancelFrame(contState.raf); contState.raf = 0; }
      S.cine = !!on; if (S.cine) frz.on = false; else if (wasCont && frames[S.sel]) frzStart();
                                                                               // Q253: cine plays in BOTH modes; Q257 adds a genuinely continuous re-slicing mode alongside the step-through one
      if (S.cine && S.cineMode === "continuous") {
        if (S.view !== "single") { S.view = "single"; relayoutViews(); }       // a continuously sliding plane is one image, not a matrix of stale neighbours
        if (!S.motion && !wasFrz) { contState.pos = S.mode === "star" ? ((frames[S.sel] && frames[S.sel].spec && frames[S.sel].spec.dir) || 0) : 0; contState.dir = 1; }
        contState.lastT = 0; contState.measMs = 0; contState.fpsActual = 0; contState.active = true; contState.raf = reqFrame(contTick);
        if (S.motion) ensureMotion();                                          // Q289: (re)build the motion path if needed, resume or restart the run
      } else if (S.cine) {
        timers.cine = setInterval(function () { if (!frames.length || drag.on) return; var nF = S.mode === "star" ? 9 : S.n; var sg = poseSig(), k, f;
          for (k = 1; k <= nF; k++) { f = views[(S.sel + k) % nF]; if (f && f.fr && f.fr.pk === sg) break; }   // Q479: only frames of the probe's present seat are played (after a move the old ones wait to be replaced)
          if (k > nF) return; S.sel = (S.sel + k) % nF; relayoutViews(); annotate(views[S.sel], views[S.sel].fr); syncUi();   /* its text at once, not 30 ms later */ updateOverlay(); }, 1000 / S.fps);
      }
      if (!S.cine && wasCine && S.open && S.P && !S.motion && frames.length < frameSpecs().length) refresh();   // Q479: the set a CINE started without
      updateContReadout(); syncUi(); syncMotionUi(); if (!S.cine && S.motion && frames.length) updateOverlay();   // Q289: the paced 3-D overlay catches up on pause
      if (S.cine) pulse.frozen = false; else if (wasCine) pulse.frozen = true;
      pulseKick(); syncTx(); syncStep(); syncFsBar(); if (modeRefresh) { try { modeRefresh(); } catch (eR) {} }   // Q440: every play / pause button shows the one state
    }
    function modeHe() { var b = document.body.classList; return b.contains("mode-us") || b.contains("mode-cmp"); }   // Q273: inside a workspace mode the image's UI labels are Hebrew (the watermark, scale and orientation letters are not translated)
    function setStatus(t) {
      if (!ui.status) return;
      if (t) ui.status.textContent = t;
      else { var p = perf.last; ui.status.textContent = p ? p.n + " frame" + (p.n > 1 ? "s" : "") + " in " + p.ms + " ms (" + p.per.join("/") + " ms each) · " + (frames[S.sel] && frames[S.sel].sim ? (frames[S.sel].sim.contact ? "skin contact ok" : "NO skin contact: move the probe onto the body") : "") : ""; }
    }

    /* ---------- views ---------- */
    var STAR_CELL = {0: [2, 3], 1: [1, 3], 2: [1, 2], 3: [1, 1], 4: [2, 1], 5: [3, 1], 6: [3, 2], 7: [3, 3]};          // dir index -> [row, col]
    function ensureViews(specs) {
      var want = specs.length;
      if (views.length === want && views.mode === S.mode && views.ab === S.ab) return relayoutViews();
      views.forEach(function (v) { if (v.wrap.parentNode) v.wrap.parentNode.removeChild(v.wrap); if (v.chip) v.chip.hide(); });
      views = []; views.mode = S.mode; views.ab = S.ab;
      specs.forEach(function (sp, i) {
        var v = {idx: i, img: el("canvas", {}), ann: el("canvas", {class: "ann"}), hover: null};
        v.ctx = v.img.getContext("2d"); v.actx = v.ann.getContext("2d");
        v.wrap = el("div", {class: "us-view", "data-i": String(i), tabindex: "0", "aria-label": "frame " + (i + 1)}, [v.img, v.ann]);
        pinchView(v);                                                    // Q290: two-finger zoom / pan of this image
        if (G.NMSKMeasure) G.NMSKMeasure.surface(v.wrap, {name: "image " + (i + 1),      // Q294: measure in the image plane (mm), independent of the zoom
          toMM: function (e) { var fr = shownFr(v); if (!fr || !fr.sim || !v.box) return null; var r = v.wrap.getBoundingClientRect(), pl = fr.plan, sc = v.box.s / pl.px;
            return [pl.xo0 + (e.clientX - r.left - v.box.x) / sc, pl.yo0 + (e.clientY - r.top - v.box.y) / sc]; },
          fromMM: function (q) { var fr = shownFr(v); if (!fr || !fr.sim || !v.box) return null; var r = v.wrap.getBoundingClientRect(), pl = fr.plan, sc = v.box.s / pl.px;
            return [r.left + v.box.x + (q[0] - pl.xo0) * sc, r.top + v.box.y + (q[1] - pl.yo0) * sc]; }});
        v.wrap.addEventListener("click", function (e) { if (v.pz && v.pz.busy()) return; if (i !== S.sel || (S.small && S.view !== "single" && !S.ab)) { S.sel = i; if (S.small && !S.ab) S.view = "single"; relayoutViews(); syncUi(); updateOverlay(); if (S.mode === "star") refresh(true); } else if (txTap(v, e) && fs.on) e.stopPropagation(); });   // Q440: a tap on a label pins it, elsewhere on a structure opens its card
        v.wrap.addEventListener("pointermove", function (e) { v.hover = hoverAt(v, e); });
        v.wrap.addEventListener("pointerdown", function (e) { v.lastPT = e.pointerType || ""; v.hover = hoverAt(v, e); });   // Q465: touch vs mouse for the label tap
        ui.views.appendChild(v.wrap); views.push(v);
      });
      relayoutViews();
    }
    /* Q290: a pinch zooms the image toward the point between the fingers and a two-finger drag pans it (1x-8x, the image
       never leaves its frame); the image box is scaled, the overlay is redrawn at its own size -- scale ticks, the probe
       footprint and the fan outline follow the zoomed image, the text (header, orientation letters, badge, watermark) stays
       at its normal size on the visible part of the frame. The chip (only while zoomed) or a double-tap returns to 1:1. */
    function pinchView(v) {
      var P = window.NMSKPinch; if (!P) return;
      v.z = P.view(1, 8); v.tap = P.dbl();
      function redraw() {
        if (frames[v.idx]) annotate(v, frames[v.idx]);
        zoomSched(v);                                                     // Q294
        if (!v.chip) v.chip = P.chip(v.wrap, function () { v.z.reset(); redraw(); }, {pos: "bc", dy: 30});
        v.chip.set(v.z.k, v.z.zoomed());
      }
      v.zoomRedraw = redraw;
      v.pz = P.track(v.wrap, {move: function (f, x, y, dx, dy) { v.z.pan(dx, dy).about(x, y, f); redraw(); }});
      v.wrap.addEventListener("pointerup", function (e) { if (!v.pz.busy() && v.tap(e) && v.z.zoomed()) { v.z.reset(); redraw(); } });
    }
    /* Q483, owner (2026-12-25, translated): "on a phone, switching the scan pane to ONE picture instead of nine is better". On a small screen
       (the short side under 520 px, upright or sideways) the pane opens on the current picture; the step buttons / the scrubber reach the others,
       and the grid button on the picture shows all of them on demand (a tap on one brings it back alone). A larger screen keeps the nine. */
    function smallPane() { return Math.min(window.innerWidth, window.innerHeight) < 520; }
    function onePicture() {
      var sm = smallPane(); if (sm === !!S.small) return; S.small = sm;
      if (sm) { S.viewLg = S.view; S.view = "single"; } else if (S.viewLg) { S.view = S.viewLg; S.viewLg = null; }
      if (views.length) { syncUi(); relayoutViews(); }
    }
    function relayoutViews() {
      relayViews();
      if (!ui.gridB) return;
      var g = S.view !== "single", many = views.length > 1 && !S.ab && !clip.on; ui.views.classList.toggle("us-sm", !!S.small && many);
      ui.gridB.setAttribute("aria-pressed", String(g)); ui.gridB.title = g ? "תמונה אחת" : "כל התמונות (" + views.length + ")"; ui.gridB.setAttribute("aria-label", ui.gridB.title);
      ui.gridB.innerHTML = g ? '<svg viewBox="0 0 16 16" width="20" height="20"><rect x="2.5" y="2.5" width="11" height="11" rx="1.5" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>' : '<svg viewBox="0 0 16 16" width="20" height="20" fill="currentColor"><path d="M2 2h3.4v3.4H2zM6.3 2h3.4v3.4H6.3zM10.6 2H14v3.4h-3.4zM2 6.3h3.4v3.4H2zM6.3 6.3h3.4v3.4H6.3zM10.6 6.3H14v3.4h-3.4zM2 10.6h3.4V14H2zM6.3 10.6h3.4V14H6.3zM10.6 10.6H14V14h-3.4z"/></svg>';
    }
    function relayViews() {
      if (!ui.views) return;
      var vw = ui.views;
      drawSchematic();
      if (S.ab) {                                                        // Q267 (5): a fixed 2-up grid, always both slots, never a cine matrix
        vw.className = "us-views"; vw.style.gridTemplateColumns = window.innerWidth >= window.innerHeight ? "1fr 1fr" : ""; vw.style.gridTemplateRows = window.innerWidth >= window.innerHeight ? "1fr" : "1fr 1fr";
        views.forEach(function (v) { v.wrap.style.gridRow = ""; v.wrap.style.gridColumn = ""; v.wrap.style.display = ""; });
      } else if (S.mode === "star" && S.view !== "single") {                         // Q253: star mode can now also show one big cine-able frame (S.view === "single")
        vw.className = "us-views star";
        views.forEach(function (v, i) {
          var cell;
          if (i === S.sel) cell = [2, 2];
          else if (i === 0) cell = STAR_CELL[S.sel - 1];
          else cell = STAR_CELL[i - 1];
          v.wrap.style.gridRow = String(cell[0]); v.wrap.style.gridColumn = String(cell[1]); v.wrap.style.display = "";
        });
        vw.style.gridTemplateColumns = ""; vw.style.gridTemplateRows = "";
      } else if (S.view === "single") {
        vw.className = "us-views single"; vw.style.gridTemplateColumns = ""; vw.style.gridTemplateRows = "";
        views.forEach(function (v, i) { v.wrap.style.gridRow = ""; v.wrap.style.gridColumn = ""; v.wrap.style.display = i === S.sel ? "" : "none"; });
      } else {
        var d = LIB.matrixDims(S.n), cols = d[0], rows = d[1];
        if (window.innerHeight > window.innerWidth && Math.min(window.innerWidth, window.innerHeight) < 520 && S.n > 3) { var t = cols; cols = rows; rows = t; if (S.n === 9) { cols = 3; rows = 3; } }
        vw.className = "us-views"; vw.style.gridTemplateColumns = "repeat(" + cols + ",1fr)"; vw.style.gridTemplateRows = "repeat(" + rows + ",1fr)";
        views.forEach(function (v) { v.wrap.style.gridRow = ""; v.wrap.style.gridColumn = ""; v.wrap.style.display = ""; });
      }
      views.forEach(function (v, i) { v.wrap.classList.toggle("us-act", i === S.sel); });
      clearTimeout(timers.ann); timers.ann = setTimeout(function () { views.forEach(function (v, i) { if (frames[i] && frames[i].sim) annotate(v, frames[i]); }); }, 30);
    }
    /* Q253 (4): a small 2-D dial next to the acquired image, showing WHICH of the 8 tilt directions is on screen (centre = 90 deg
     * perpendicular). It reads only the already-computed spec for S.sel, so it tracks the slider AND cine automatically. */
    function drawSchematic() {
      if (!ui.schem) return;
      var show = S.mode === "star"; ui.schem.style.display = show ? "" : "none";
      if (!show || !frames.length) return;
      var ctx = ui.schem.getContext("2d"), w = ui.schem.width, h = ui.schem.height, cx = w / 2, cy = h / 2 - 4, R = 26;
      ctx.clearRect(0, 0, w, h); ctx.fillStyle = "#0a0e14"; ctx.fillRect(0, 0, w, h);
      var spec = (frames[S.sel] && frames[S.sel].spec) || frameSpecs()[S.sel] || {id: 0, tilt: 0};
      ctx.strokeStyle = "#3a4654"; ctx.lineWidth = 1; ctx.beginPath(); ctx.arc(cx, cy, R, 0, 6.2832); ctx.stroke();
      ctx.strokeStyle = "#263140"; ctx.beginPath(); ctx.moveTo(cx - R - 4, cy); ctx.lineTo(cx + R + 4, cy); ctx.stroke();   // skin line (this dial's own frame, not the body's)
      var i;
      for (i = 0; i < 8; i++) {
        var a = i * Math.PI / 4 - Math.PI / 2, on = spec.id === i + 1;
        ctx.fillStyle = on ? "#ff9d4a" : "#45535f";
        ctx.beginPath(); ctx.arc(cx + Math.cos(a) * R, cy + Math.sin(a) * R, on ? 4 : 2.2, 0, 6.2832); ctx.fill();
      }
      if (spec.id > 0) {
        var a2 = (spec.id - 1) * Math.PI / 4 - Math.PI / 2;
        ctx.strokeStyle = "#ff9d4a"; ctx.lineWidth = 2; ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(cx + Math.cos(a2) * R, cy + Math.sin(a2) * R); ctx.stroke();
      }
      ctx.fillStyle = spec.id === 0 ? "#ff9d4a" : "#5c6b7a"; ctx.beginPath(); ctx.arc(cx, cy, 4, 0, 6.2832); ctx.fill();
      ctx.fillStyle = "#cfe6ff"; ctx.font = "600 10px system-ui,sans-serif"; ctx.textAlign = "center";
      ctx.fillText(spec.id === 0 ? "90°" : spec.tilt + "°", cx, h - 15);
      ctx.font = "8.5px system-ui,sans-serif"; ctx.fillStyle = "#9fb0c2";
      ctx.fillText(spec.id === 0 ? "perpendicular" : (LIB.STAR_NAMES[spec.id - 1] || "").replace(/\s*\(.*\)$/, ""), cx, h - 5);
    }
    function paintView(i, fr) {
      var v = views[i]; if (!v || !fr || !fr.sim) return;
      var sim = fr.sim, cv = v.img;
      if (cv.width !== sim.Wo || cv.height !== sim.Ho) { cv.width = sim.Wo; cv.height = sim.Ho; v.imgData = null; }
      if (!v.imgData) v.imgData = v.ctx.createImageData(sim.Wo, sim.Ho);
      var gray = LIB.toGray(sim.db, US.global.display_ref_fraction, S.gain, S.dr), d = v.imgData.data, k, N = sim.Wo * sim.Ho;
      for (k = 0; k < N; k++) { var g = gray[k], o = k * 4; d[o] = d[o + 1] = d[o + 2] = g; d[o + 3] = 255; }
      v.ctx.putImageData(v.imgData, 0, 0);
      v.fr = fr;                                                          // Q465: the frame this view SHOWS (frames[] keeps the old set until a whole pass is done)
      if (TX.pulse) { pulseWarp(v, fr); pulseKick(); }                    // Q440: the arteries at the pulse's current phase
      annotate(v, fr);
      if (v.z && v.z.zoomed()) zoomSched(v);                              // Q294: a new frame under a zoom: re-simulate the visible window
    }
    /* Q479: the room the image has when the text stands outside it: a band above (the parameter lines), a column on each side (the names) */
    function outRegion(v, cw, ch) {
      if (TX.place !== "out" || cw < 300 || ch < 240 || !(v.idx === S.sel || S.ab)) return null;
      var g = TX.mode === "none" ? 0 : TX.mode === "abbr" && cw < 700 ? 66 : Math.round(Math.max(88, Math.min(230, cw * 0.23)));
      var top = fs.on ? 4 : cw >= 900 ? 48 : 62;
      return {x: g, y: top, w: cw - 2 * g, h: ch - top - 2, g: g, cw: cw, ch: ch};
    }
    function boxOf(v, fr, cw, ch) {
      if (fs.on && fs.bar && fsLayout() === "col") ch = Math.max(ch * 0.6, ch - fs.bar.getBoundingClientRect().height);   // Q479: on a phone the bar has two rows: the image ends above it
      var rg = v.reg = outRegion(v, cw, ch);
      if (rg) { var s1 = Math.min(rg.w / fr.sim.Wo, rg.h / fr.sim.Ho); return {x: rg.x + (rg.w - fr.sim.Wo * s1) / 2, y: rg.y, w: fr.sim.Wo * s1, h: fr.sim.Ho * s1, s: s1}; }
      var s = Math.min(cw / fr.sim.Wo, ch / fr.sim.Ho);
      return {x: (cw - fr.sim.Wo * s) / 2, y: (ch - fr.sim.Ho * s) / 2, w: fr.sim.Wo * s, h: fr.sim.Ho * s, s: s};
    }
    /* Q465: while a pass computes, frames[] still holds the previous set but paintView has already put the NEW image in the view; every
       caller that redraws the overlay (a hover's rAF, the 30 ms relayout timer, a label / font / group change, the pulse) passed
       frames[i] and so drew the previous site's labels over the new image -- and they stayed there (measured: after a standard exam the
       labels were the last exam's in 14 of 16 sites). The overlay, the hover readout, the pulse and the measure tool now always use the
       frame the view actually shows. */
    function hookFr(vi) { var i = vi == null ? S.sel : vi; return shownFr(views[i]) || frames[i]; }   // the test hooks read the shown frame too
    function shownFr(v) { return v ? (v.fr && v.fr.sim ? v.fr : frames[v.idx]) : null; }
    /* Q491: the "simulated" watermark is the phone's only honesty text on the image (the page badge is not shown there), and the swap button and the
       3-D thumbnail lay on it: only "FROM MESHES - NOT AN" could be read. It is written at the bottom of the image as before, or just above whichever of
       those boxes would cover it. Returns the y of the bottom edge of the text (box.y + box.h when nothing is in the way). */
    function markY(v, box, w, h) {
      var y = box.y + box.h, wr, k; v.wmLift = 0; if (fs.on) return y;
      try {
        wr = v.wrap.getBoundingClientRect(); var obs = [];
        Array.prototype.forEach.call(document.querySelectorAll(".mm-swap-btn, .mm-thumb-m"), function (e) {
          if (!e.offsetParent || e.contains(v.wrap)) return; var q = e.getBoundingClientRect(); if (q.width < 2 || q.height < 2) return;
          obs.push({x0: q.left - wr.left, y0: q.top - wr.top, x1: q.right - wr.left, y1: q.bottom - wr.top});
        });
        for (k = 0; k < 3; k++) obs.forEach(function (o) { if (o.x1 > box.x + box.w - 6 - w && o.x0 < box.x + box.w && o.y1 > y - h - 2 && o.y0 < y) y = o.y0 - 4; });
        if (y < box.y + box.h * 0.5) y = box.y + box.h;                        // never into the upper half: the header is there
      } catch (e) { y = box.y + box.h; }
      v.wmLift = box.y + box.h - y; v.wmBox = {x0: box.x + box.w - 6 - w, y0: y - h - 2, x1: box.x + box.w, y1: y};
      if (box.w >= 30 && v.wrap.offsetParent) wmSeen = {lift: v.wmLift, box: v.wmBox, g: [box.x, box.y, box.w, box.h]};   // Q494: the last view drawn on screen
      return y;
    }
    /* Q494: the watermark box the names keep clear of. A step CINE shows one view per picture; the views not on show are drawn with a 1 x 1 box, which
       left their own wmLift at 0, so the first drawing of every new picture laid a name on the watermark and the second moved it away (56 px, measured).
       In the single view the watermark stands where the last view on screen had it. */
    var wmSeen = null;
    function markBox(v, box) {
      var s = S.view === "single" && !S.ab ? wmSeen : null;
      if (s && Math.abs(s.g[0] - box.x) < 2 && Math.abs(s.g[1] - box.y) < 2 && Math.abs(s.g[2] - box.w) < 2 && Math.abs(s.g[3] - box.h) < 2) return s.lift > 0 ? s.box : null;
      return v.wmLift > 0 && v.wmBox ? v.wmBox : null;
    }
    function annotate(v, fr) {
      if (v && v.fr && v.fr.sim && v.fr !== fr) fr = v.fr;               // Q465
      var a = v.ann, ctx = v.actx; if (!a || !fr || !fr.sim) return;
      var r = v.wrap.getBoundingClientRect(), dpr = Math.min(2, window.devicePixelRatio || 1), cw = Math.max(1, Math.round(r.width)), ch = Math.max(1, Math.round(r.height));
      if (a.width !== cw * dpr || a.height !== ch * dpr) { a.width = cw * dpr; a.height = ch * dpr; a.style.width = cw + "px"; a.style.height = ch + "px"; }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, cw, ch); try { ctx.direction = "ltr"; } catch (eD) {}   // Q273: a Hebrew word followed by numbers must not be reordered by an RTL host
      var box = boxOf(v, fr, cw, ch), ib = box;                           // Q290: ib = the (zoomed) image, box = its visible part (the text sits there)
      if (v.z && v.z.zoomed()) {
        var z = v.z.clamp(cw, ch);
        ib = {x: z.k * box.x + z.tx, y: z.k * box.y + z.ty, w: z.k * box.w, h: z.k * box.h, s: z.k * box.s};
        var x0 = Math.max(0, ib.x), y0 = Math.max(0, ib.y);
        if (v.reg) { x0 = Math.max(x0, v.reg.x); y0 = Math.max(y0, v.reg.y); }
        box = {x: x0, y: y0, w: Math.min(v.reg ? v.reg.x + v.reg.w : cw, ib.x + ib.w) - x0, h: Math.min(v.reg ? v.reg.y + v.reg.h : ch, ib.y + ib.h) - y0, s: ib.s};
        if (v.reg) { ctx.fillStyle = "#000"; ctx.fillRect(0, 0, cw, v.reg.y); ctx.fillRect(0, 0, v.reg.x, ch); ctx.fillRect(v.reg.x + v.reg.w, 0, v.reg.g + 1, ch); }   // the zoomed image stays inside its own room
      }
      v.box = ib; v.vbox = box; placeHi(v, fr);
      v.img.style.left = ib.x + "px"; v.img.style.top = ib.y + "px"; v.img.style.width = ib.w + "px"; v.img.style.height = ib.h + "px";
      var tiny = box.w < 200, sim = fr.sim, pl = fr.plan, g = fr.geom, sc = ib.s / pl.px;       // css px per mm
      function X(x) { return ib.x + (x - pl.xo0) * sc; }
      function Y(y) { return ib.y + (y - pl.yo0) * sc; }
      ctx.font = "600 " + (tiny ? 9.5 : 11.5) + "px system-ui,sans-serif"; ctx.textBaseline = "middle";
      function txt(s, x, y, al, col) { ctx.textAlign = al; ctx.fillStyle = "rgba(0,0,0,.7)"; ctx.fillText(s, x + 1, y + 1); ctx.fillStyle = col || "#e8eef5"; ctx.fillText(s, x, y); }
      function txtSeq(parts, x, y, col) { parts.forEach(function (pt) { txt(pt, x, y, "left", col); x += ctx.measureText(pt).width; }); }   // Q273: segments drawn left-to-right one by one, so two Hebrew words with numbers between them never get bidi-reordered
      function wrapTxt(s, x, y, maxW, col) {                                   // Q253: word-wrap a warning line inside the box width
        var words = s.split(" "), line = "", lh = tiny ? 11 : 13, yy = y;
        for (var wi = 0; wi < words.length; wi++) {
          var test = line ? line + " " + words[wi] : words[wi];
          if (ctx.measureText(test).width > maxW && line) { txt(line, x, yy, "left", col); yy += lh; line = words[wi]; } else line = test;
        }
        if (line) txt(line, x, yy, "left", col);
      }
      /* probe footprint (top), marker dot on the LEFT. Q473: the face, the depth scale and the fan outline sit at the frame's skin seat
         (plane y = ysk), where the image starts -- as the 3-D view draws them; at y = 0 they were off the image by the seat */
      var ysk0 = sim.ysk || 0; function Ys(y) { return Y(y + ysk0); }
      ctx.fillStyle = "#59636f"; ctx.strokeStyle = "#9aa7b4"; ctx.lineWidth = 1;
      if (g.type === "convex") {
        ctx.beginPath();
        for (var q = 0; q <= 20; q++) { var th = -g.alpha + 2 * g.alpha * q / 20, px_ = g.R * Math.sin(th), py_ = g.R * Math.cos(th) - g.R; if (q === 0) ctx.moveTo(X(px_), Ys(py_)); else ctx.lineTo(X(px_), Ys(py_)); }
        for (q = 20; q >= 0; q--) { var th2 = -g.alpha + 2 * g.alpha * q / 20; ctx.lineTo(X((g.R + 5) * Math.sin(th2)), Ys((g.R + 5) * Math.cos(th2) - g.R - 5 - 0)); }
        ctx.closePath(); ctx.fill(); ctx.stroke();
      } else if (g.type === "sector") {
        ctx.beginPath(); ctx.moveTo(X(-g.w / 2), Ys(-6)); ctx.lineTo(X(g.w / 2), Ys(-6)); ctx.lineTo(X(g.w * 0.12), Ys(0)); ctx.lineTo(X(-g.w * 0.12), Ys(0)); ctx.closePath(); ctx.fill(); ctx.stroke();
      } else { ctx.fillRect(X(-g.w / 2), Ys(-3), g.w * sc, 3 * sc); ctx.strokeRect(X(-g.w / 2), Ys(-3), g.w * sc, 3 * sc); }
      var mx = g.type === "sector" ? -g.w / 2 + 2 : -g.w / 2 + 3;
      ctx.fillStyle = "#ff5a3c"; ctx.beginPath(); ctx.arc(X(mx), Ys(g.type === "convex" ? g.R * Math.cos(mx / g.R) - g.R - 2 : -3), tiny ? 2.5 : 3.5, 0, 6.2832); ctx.fill();
      /* depth scale (right edge, cm) */
      var xs = box.x + box.w - 1, majorCm = g.depth > 80 ? 2 : 1, cm;
      ctx.strokeStyle = "rgba(255,255,255,.85)"; ctx.lineWidth = 1;
      for (cm = 0; cm * 10 <= g.depth + 0.01; cm += 0.5) {
        var yy = Ys(cm * 10), major = Math.abs(cm - Math.round(cm)) < 1e-6 && Math.round(cm) % majorCm === 0;
        if (!major && (g.depth > 80 || tiny)) continue;
        if (Math.abs(cm - Math.round(cm)) > 1e-6 && !major && g.depth > 80) continue;
        ctx.beginPath(); ctx.moveTo(xs, yy); ctx.lineTo(xs - (major ? 9 : 5), yy); ctx.stroke();
        if (major && cm > 0 && !(tiny && cm % 2)) txt(String(Math.round(cm)), xs - 12, yy, "right", "#cfe6ff");
      }
      txt("cm", xs - 3, Ys(-3), "right", "#cfe6ff");
      /* fan outline (faint) */
      ctx.strokeStyle = "rgba(108,180,255,.28)"; ctx.setLineDash([3, 4]); ctx.beginPath();
      fanOutline(g, 24).forEach(function (p, k2) { if (k2 === 0) ctx.moveTo(X(p[0]), Ys(p[1])); else ctx.lineTo(X(p[0]), Ys(p[1])); }); ctx.closePath(); ctx.stroke(); ctx.setLineDash([]);
      try { keyPos(v, box, cw, ch); } catch (eK) { console.error("Q465 key:", eK); }   // Q465: placed first, the labels keep clear of it
      if (txNeeded()) { ctx.save(); try { drawTx(v, fr, ctx, ib, box, sc); } catch (eTx) { console.error("Q440 labels:", eTx); } ctx.restore(); } else { v.lbl = []; v.txTip = null; }   // Q440
      try { keyFill(v, box); } catch (eK2) { console.error("Q465 key:", eK2); }
      /* Q367: the plan's marker pair, the same as in the 3-D view (clinical/needle_tool.js NMSKPlanMarkers): the needle tip (sky-blue
         diamond) and the skin entry (orange ring), projected on the image plane; outside the plane (> 3 mm) or outside the image: dashed,
         at the nearest image edge */
      var MKS = G.NMSKPlanMarkers;
      if (clip.on && MKS && clip.path && fr.pf && fr.pf.e) {
        var mO = fr.O, mu = fr.pf.u, mb = fr.pf.b, me = fr.pf.e, mkd = function (P, k) { return (P[0] - mO[0]) * k[0] + (P[1] - mO[1]) * k[1] + (P[2] - mO[2]) * k[2]; };
        clip.mk = {};
        [["entry", clip.path.A], ["tip", clip.target || clip.path.B]].forEach(function (x) {
          var P = x[1]; if (!P) return;
          var px = X(mkd(P, mu)), py = Y(mkd(P, mb)), cx = Math.max(box.x + 9, Math.min(box.x + box.w - 9, px)), cy = Math.max(box.y + 9, Math.min(box.y + box.h - 9, py));
          var dashed = Math.abs(mkd(P, me)) > 3 || Math.abs(cx - px) > 0.5 || Math.abs(cy - py) > 0.5;
          MKS.draw2d(ctx, x[0], cx, cy, tiny ? 5 : 7, dashed);
          clip.mk[x[0]] = {x: cx, y: cy, inPlane: !dashed};
        });
      }
      /* orientation letters: left = marker side */
      var midY = box.y + box.h * 0.45;
      txt(LIB_dirLabel(fr.pf.u, true), box.x + 6, midY, "left", "#ffd37a"); txt(LIB_dirLabel(fr.pf.u, false), box.x + box.w - 22, midY, "right", "#ffd37a");
      if (!tiny) txt(LIB_dirLabel(fr.pf.b, false) + " ↓", box.x + box.w / 2, box.y + box.h - 22, "center", "#ffd37a");
      /* header */
      var he = modeHe();                                                   // Q273: the UI labels drawn into the image follow the workspace mode's language
      var iso = function (x) { return he ? "\u2066" + x + "\u2069" : x; };   // numbers after a Hebrew word: an isolated LTR run (LRI...PDI), so no bidi reordering of signs / degree marks
      var t1 = (tiny ? "" : g.type + " " + g.w + " mm \u00B7 ") + S.freq + " MHz \u00B7 " + S.depthCm + " cm" + (tiny ? "" : " \u00B7 " + (he ? "\u05D4\u05D2\u05D1\u05E8 " : "gain ") + iso((S.gain >= 0 ? "+" : "") + S.gain + " dB"));
      var hid = TX.place === "hide", out = !!v.reg; v.info = [];           // Q479
      if (ui.arrowTxt && v.idx === S.sel) ui.arrowTxt.style.display = hid ? "none" : "";
      if (ui.arrowBox && v.idx === S.sel) ui.arrowBox.style.bottom = fs.on && fs.bar ? Math.max(8, Math.round(v.wrap.getBoundingClientRect().bottom - fs.bar.getBoundingClientRect().top + 4)) + "px" : "";
      if (ui.arrowBox && v.idx === S.sel) ui.arrowBox.style.maxWidth = out && box.x > 120 ? Math.round(box.x - 12) + "px" : "";
      if (fs.on || hid) { /* Q289: clean full-screen view -- no header lines; Q479: hidden on request */ } else if (out) outInfo(v, ctx, cw, [t1, fr.spec.label], he, fr, sim);
      else if (box.h > 150) { txt(t1, box.x + 6, box.y + 10, "left"); txt(fr.spec.label, box.x + 6, box.y + (tiny ? 21 : 24), "left", "#9fd0ff"); }
      else txt(fr.spec.short || fr.spec.label, box.x + 4, box.y + 8, "left", "#9fd0ff");
      if (!tiny) {
        var tiltS = (Math.round(fr.pf.tilt * 10) / 10) + "\u00B0", normS = fr.pf.N.map(function (x) { return x.toFixed(2); }).join(",");
        if (fs.on || hid || out) { /* Q289 */ } else if (he) txtSeq(["\u05D4\u05D8\u05D9\u05D4 ", tiltS, " \u00B7 ", "\u05E0\u05D5\u05E8\u05DE\u05DC ", normS], box.x + 6, box.y + 38, "#b8c4d2");
        else txt("tilt " + tiltS + " \u00B7 normal " + normS, box.x + 6, box.y + 38, "left", "#b8c4d2");
        if (!fs.on && !hid && !out && (S.speckle || S.noise || S.textures)) txt((he ? "\u200E\u05E1\u05D9\u05E0\u05EA\u05D8\u05D9: " : "synthetic: ") + [S.speckle ? (he ? "\u05E1\u05E4\u05E7\u05DC" : "speckle") : "", S.textures ? (he ? "\u05DE\u05E8\u05E7\u05DE\u05D9\u05DD" : "textures") : "", S.noise ? (he ? "\u05E8\u05E2\u05E9" : "noise") : ""].filter(Boolean).join(", "), box.x + 6, box.y + 52, "left", "#ff9d8a");
        if (!sim.contact) txt(he ? "\u05D0\u05D9\u05DF \u05DE\u05D2\u05E2 \u05E2\u05DD \u05D4\u05E2\u05D5\u05E8" : "NO SKIN CONTACT", box.x + box.w / 2, box.y + box.h / 2, "center", "#ff6a5a");
        if (v.idx === S.sel && !hid && !out) {
          var mm = US && LIB.probeMismatch(S.freq, S.depthCm, US.global && US.global.tgc_alpha_ref_db_cm_mhz);
          if (mm) wrapTxt((he ? "\u05D0\u05D9-\u05D4\u05EA\u05D0\u05DE\u05D4 \u05DE\u05EA\u05DE\u05E8/\u05E2\u05D5\u05DE\u05E7: " : "PROBE/DEPTH MISMATCH: ") + mm.text, box.x + 6, box.y + 66, box.w - 12, "#ffb13c");
        }
      }
      /* Q289: the honesty watermark stays in the clean full-screen view too -- small, but always inside the image (a full-screen CINE is
         exactly what gets screen-recorded and passed on without the page around it) */
      if (fs.on) { ctx.font = "600 " + (box.w < 300 ? 9 : 10) + "px system-ui,sans-serif"; ctx.globalAlpha = 0.8; txt(FS_MARK, box.x + 6, box.y + 10, "left", "#ff9d8a"); ctx.globalAlpha = 1; }
      var bad = BADGE.toUpperCase(), bw2 = ctx.measureText(bad).width, one = bw2 + 12 <= box.w, wmY = markY(v, box, one ? bw2 + 8 : 130, one ? 14 : 24);   // Q491
      if (fs.on) { /* the watermark above replaces the badge */ } else if (one) txt(bad, box.x + box.w - 6, wmY - 8, "right", "#ff9d8a");
      else { txt("SIMULATED \u2013", box.x + box.w - 4, wmY - 17, "right", "#ff9d8a"); txt("NOT AN ULTRASOUND", box.x + box.w - 4, wmY - 7, "right", "#ff9d8a"); }
      /* cursor */
      if (v.hover && v.hover.fr === fr) { ctx.strokeStyle = "rgba(255,80,60,.9)"; ctx.beginPath(); ctx.arc(v.hover.cx, v.hover.cy, 6, 0, 6.2832); ctx.stroke(); }
    }
    /* Q479: the parameter lines in the band above the image: the same facts, one item after the other, wrapped to the view's width (4 lines) */
    function outInfo(v, ctx, cw, first, he, fr, sim) {
      var it = [[[first[0]], "#e8eef5"], [[first[1]], "#9fd0ff"], [[he ? "הטיה " : "tilt ", Math.round(fr.pf.tilt * 10) / 10 + "°", " · ", he ? "נורמל " : "normal ", fr.pf.N.map(function (x) { return x.toFixed(2); }).join(",")], "#b8c4d2"]];
      var syn = [S.speckle ? (he ? "ספקל" : "speckle") : "", S.textures ? (he ? "מרקמים" : "textures") : "", S.noise ? (he ? "רעש" : "noise") : ""].filter(Boolean).join(", ");
      if (syn) it.push([[(he ? "\u200Eסינתטי: " : "synthetic: ") + syn], "#ff9d8a"]);
      var mm = v.idx === S.sel && US ? LIB.probeMismatch(S.freq, S.depthCm, US.global && US.global.tgc_alpha_ref_db_cm_mhz) : null; if (mm) it.push([[(he ? "אי-התאמה מתמר/עומק: " : "PROBE/DEPTH MISMATCH: ") + mm.text], "#ffb13c"]);
      ctx.save(); ctx.font = "600 " + (cw < 520 ? 10 : 11.5) + "px system-ui,sans-serif"; ctx.textAlign = "left"; ctx.textBaseline = "middle";
      var x = 8, y = 9, top = v.reg.y - 6, W = function (s) { return ctx.measureText(s).width; };
      it.forEach(function (q) {
        var w = q[0].reduce(function (a, s) { return a + W(s); }, 0); if (x > 8 && x + w > cw - 8) { x = 8; y += 14; } if (y > top) return;
        ctx.fillStyle = q[1]; v.info.push(q[0].join(""));
        if (w > cw - 16 && q[0].length === 1) { var ws = q[0][0].split(" "), ln = ""; ws.forEach(function (z) { if (W(ln + " " + z) > cw - 16 && ln) { if (y <= top) ctx.fillText(ln, x, y); y += 14; ln = z; } else ln = ln ? ln + " " + z : z; }); if (y <= top) ctx.fillText(ln, x, y); x = cw; return; }
        q[0].forEach(function (s) { ctx.fillText(s, x, y); x += W(s); }); x += 18;
      });
      ctx.restore();
    }
    function LIB_dirLabel(d, neg) { var x = neg ? [-d[0], -d[1], -d[2]] : d; return sh.lib.dirLabel(x); }
    function hoverAt(v, e) {
      var fr = shownFr(v); if (!fr || !fr.sim || !v.box) return null;     // Q465: the shown frame
      var r = v.wrap.getBoundingClientRect(), cx = e.clientX - r.left, cy = e.clientY - r.top, box = v.box;
      var ox = (cx - box.x) / box.w * fr.sim.Wo, oy = (cy - box.y) / box.h * fr.sim.Ho;
      if (ox < 0 || oy < 0 || ox >= fr.sim.Wo || oy >= fr.sim.Ho) return null;
      var pl = fr.plan, x = pl.xo0 + ox * pl.px, y = pl.yo0 + oy * pl.px, db = fr.sim.db[Math.floor(oy) * fr.sim.Wo + Math.floor(ox)];
      var ry = y, rx = Math.floor((x - pl.xr0) / pl.px), rY = Math.floor((ry - pl.yr0) / pl.px), cls = "", name = "", sidv = -1;
      if (rx >= 0 && rY >= 0 && rx < pl.W && rY < pl.H && fr.lab) {
        var k = rY * pl.W + rx; cls = C.T.classes[fr.lab[k]].label; sidv = fr.sid ? fr.sid[k] : 65535;
        name = sidv === 65535 ? "no structure (baseline fat / outside)" : sidv === 65534 ? "skin rim (modelled)" : geo.names[sidv] + (geo.recs[sidv] ? " [" + geo.recs[sidv].id + "]" : "");
      }
      var P = toWorld(fr.O, fr.pf, x, ry);
      ui.lastSid = sidv;
      ui.read.textContent = cls + " | " + name + " | depth " + (y / 10).toFixed(1) + " cm, lateral " + x.toFixed(1) + " mm | echo " + (db > -150 ? (db >= 0 ? "+" : "") + db.toFixed(0) + " dB re liver" : "none") + " | atlas x " + P[0].toFixed(0) + " y " + P[1].toFixed(0) + " z " + P[2].toFixed(0) + " mm" + archLabel(sidv);   // Q289
      /* Q267 (6): live tissue-thickness readout, opt-in -- the contiguous run of the SAME per-pixel tissue-class id
         (fr.lab, the exact grid the simulation above and the imaging kernel already compute, nothing new) through the
         hovered lateral column, converted to mm by the raster's own px size. No "typical range" is shown: this project
         has no cited reference band for in-plane ultrasound tissue thickness to compare it against. */
      if (ui.thick) {
        if (S.thickness && rx >= 0 && rY >= 0 && rx < pl.W && rY < pl.H && fr.lab) {
          var labId = fr.lab[rY * pl.W + rx], top = rY, bot = rY;
          while (top > 0 && fr.lab[(top - 1) * pl.W + rx] === labId) top--;
          while (bot < pl.H - 1 && fr.lab[(bot + 1) * pl.W + rx] === labId) bot++;
          var mmThick = (bot - top + 1) * pl.px;
          ui.thick.textContent = "Tissue thickness at cursor: " + C.T.classes[labId].label + " ≈ " + mmThick.toFixed(1) + " mm (live measurement; no reference range shown)";
          ui.thick.hidden = false;
        } else ui.thick.hidden = true;
      }
      requestAnimationFrame(function () { annotate(v, fr); });
      return {fr: fr, cx: cx, cy: cy, sid: sidv, ox: ox, oy: oy};
    }
    function savePng() {
      var v = views[S.sel], fr = frames[S.sel]; if (!v || !fr || !fr.sim) return;
      var r = v.wrap.getBoundingClientRect(), s = window.devicePixelRatio || 1, out = document.createElement("canvas"); out.width = Math.max(256, Math.round(r.width * s)); out.height = Math.max(256, Math.round(r.height * s));
      var c = out.getContext("2d"); c.fillStyle = "#000"; c.fillRect(0, 0, out.width, out.height); c.imageSmoothingEnabled = true; c.imageSmoothingQuality = "high";
      c.drawImage(v.img, v.box.x * s, v.box.y * s, v.box.w * s, v.box.h * s); c.drawImage(v.ann, 0, 0, out.width, out.height);
      out = pngWithKey(out, v, s);                                         // Q465: a saved picture carries its abbreviation key
      out.toBlob(function (b) { var nm = "simulated_ultrasound_" + S.mode + "_" + (S.sel + 1) + ".png"; if (window.NMSKSave) { window.NMSKSave(b, nm); return; } var u = URL.createObjectURL(b), l = document.createElement("a"); l.href = u; l.download = nm; document.body.appendChild(l); l.click(); l.remove(); setTimeout(function () { URL.revokeObjectURL(u); }, 3000); });
    }

    /* ====================================================================================================
     * Q440 (owner, 2026-12-10): in the scan image -- (1) structure labels: none / abbreviation / full name, with a font size;
     * (2) display by tissue class (normal / colour tint / dimmed per class); (3) PINNED tissues that stay coloured along their whole
     * length in every later image and in the 3-D view until un-pinned or reset (a history provider: Undo / Redo / Reset / the memory
     * library carry them); (4) an arterial pulse simulator (literature-timed waveform, cited diameter change, arteries only, from the
     * atlas's own vessel classes); (5) the CINE play / pause from every place (see syncFsBar / fsToggle).
     * Everything here is DRAWN over the computed image (the overlay canvas) or warps the drawn image of an artery in place; the
     * simulated echo values and the tissue table are untouched.
     * ================================================================================================== */
    var TXK = "nmsk-scan-q440";
    var TCLS = [["mus", "שרירים", "#ff8a4c"], ["ten", "גידים / פסציה / רצועות", "#2fd3b0"], ["art", "עורקים", "#ff3b3b"], ["vein", "ורידים", "#3f8cff"],
      ["nerve", "עצבים", "#ffd23f"], ["bone", "עצם / סחוס", "#c39bff"], ["other", "אחר (איברים, עור, בלוטות)", "#b8c2cc"]];
    var TCOL = {}; TCLS.forEach(function (c) { TCOL[c[0]] = c[2]; });
    var PIN_COL = "#ff3df2", TX_ST = [["show", "רגיל"], ["tint", "צבע"], ["dim", "עמום"], ["outline", "קו מתאר"]], LBL_MODES = [["none", "ללא"], ["abbr", "קיצור"], ["full", "שם מלא"]];
    var PLACES = [["in", "על התמונה"], ["out", "מחוץ לתמונה"], ["hide", "מוסתר"]];   // Q479
    var TX = {mode: "none", font: 12, cls: {}, pulse: false, hr: 70, keyOpen: null, place: "in"};   // Q465: keyOpen null = by room (open in a side margin)
    TCLS.forEach(function (c) { TX.cls[c[0]] = "show"; });
    try { var tx0 = JSON.parse(localStorage.getItem(TXK) || "null"); if (tx0) { if (/^(none|abbr|full)$/.test(tx0.mode)) TX.mode = tx0.mode; if (tx0.font >= 9 && tx0.font <= 22) TX.font = Math.round(tx0.font);
      if (tx0.cls) Object.keys(TX.cls).forEach(function (k) { if (/^(show|tint|dim|outline)$/.test(tx0.cls[k])) TX.cls[k] = tx0.cls[k]; }); if (tx0.hr >= 40 && tx0.hr <= 160) TX.hr = Math.round(tx0.hr); TX.pulse = !!tx0.pulse; if (typeof tx0.keyOpen === "boolean") TX.keyOpen = tx0.keyOpen; if (/^(in|out|hide)$/.test(tx0.place)) TX.place = tx0.place; } } catch (eTx) {}
    function txSave() { try { localStorage.setItem(TXK, JSON.stringify(TX)); } catch (e) {} }
    var PINS = [], txSheets = [], pulse = {t: 0, last: 0, timer: 0, frozen: false};
    /* ---- tissue group of a structure: the imaging tissue class (the atlas's own mapping); vessels by the page's calibre table kind ---- */
    var grpArr = null, ABT = null, CALT = null;
    function pageTable(id, key) { try { var t = document.getElementById(id); if (t && t.textContent.trim().length > 2) { var j = JSON.parse(t.textContent); return (j && j[key]) || {}; } } catch (e) {} return {}; }
    function recId(sid) { return String((geo && geo.recs[sid] && geo.recs[sid].id) || ""); }
    function grpOf(sid) {
      if (!geo || sid == null || sid < 0 || sid >= geo.n) return -1;
      if (!grpArr || grpArr.length !== geo.n) {
        grpArr = new Int8Array(geo.n); if (!CALT) CALT = pageTable("nmsk-calibre", "c");
        var key = TCLS.map(function (c) { return c[0]; }), i;
        for (i = 0; i < geo.n; i++) {
          var k = classOf(i) || "", cal = CALT[recId(i)], kind = cal ? cal[0] : "", g = "other";
          if (k === "muscle") g = "mus";
          else if (k === "tendon_ligament" || k === "fibrocartilage") g = "ten";
          else if (k.indexOf("blood_") === 0) g = kind === "a" ? "art" : kind === "v" ? "vein" : k === "blood_artery" ? "art" : "vein";
          else if (k === "nerve" || k === "spinal_cord") g = "nerve";
          else if (/^bone_|^marrow|^cartilage$|^tooth$|^disc$/.test(k)) g = "bone";
          grpArr[i] = key.indexOf(g);
        }
      }
      return grpArr[sid];
    }
    function grpKey(sid) { var g = grpOf(sid); return g >= 0 ? TCLS[g][0] : null; }
    function isArtery(sid) { return grpKey(sid) === "art"; }
    function fbAbbr(nm) {
      var w = String(nm || "").replace(/\([^)]*\)/g, " ").split(/[^A-Za-z0-9]+/).filter(function (x) { return x && !/^(of|the|and|to|for|in|on|with|from|left|right)$/i.test(x); });
      if (!w.length) return "X";
      return w.length === 1 ? w[0].charAt(0).toUpperCase() + w[0].slice(1, 3).toLowerCase() : w.slice(0, 5).map(function (x) { return x.charAt(0).toUpperCase(); }).join("");
    }
    function sideOf(sid) { var id = recId(sid); return /_r$/.test(id) || /^right\b/i.test(geo.names[sid] || "") ? "R" : /_l$/.test(id) || /^left\b/i.test(geo.names[sid] || "") ? "L" : ""; }
    /* Q479 (owner, 2026-12-23: "muscles that are not marked"): the `soft_unlabelled_*` pieces are not a structure. They fill the space where
       the source scan, another person's (Visible Human) carried onto this body by its bones, shows soft tissue (not fat) and NO structure of
       this page has a mesh (Q295). Q481 measured it: in the limbs 75-97 % (M) / 76-86 % (F) of it lies outside the muscle envelope, between
       this body's muscles and its skin. Named as a gap, with the nearest muscle beside it */
    function isGap(sid) { return /^soft_unlabelled_/.test(recId(sid)); }
    /* Q481: the filler rule (gapRule, imaging_tool.js) on the shown image: {kind: rule | between | skin | open | none, sid, mm} */
    function gapAt(fr, x, y) {
      var q = frameTx(fr), I = G.NMSKImaging; if (!q || !I || !I.gapRule) return {kind: "none", sid: -1, mm: null};
      if (!q.gapG) q.gapG = {W: q.Wo, H: q.Ho, px: fr.plan.px, top: true, at: function (k) { return fr.sim.db[k] <= -150 ? -2 : q.os[k]; }};
      return I.gapRule(q.gapG, geo.recs, Math.floor(x) + 0.5, Math.floor(y) + 0.5);
    }
    function gapTip(h) {                                                     // one line for the pointer tip
      var g = h && h.fr && h.ox != null ? gapAt(h.fr, h.ox, h.oy) : null; if (!g || g.sid < 0) return "";
      var n = fullNameS(g.sid) + " " + g.mm.toFixed(1) + " mm";
      return g.kind === "rule" ? "≈ " + fullNameS(g.sid) + " · rule-based, by proximity " + g.mm.toFixed(1) + " mm (no mesh)" : (g.kind === "skin" ? "No mesh, between muscles and skin · nearest: " : "No mesh here · nearest: ") + n;
    }
    function fullName(sid) { if (isGap(sid)) return "No mesh here: soft tissue";   /* Q481: without the filler's region name, which is wrong in places (the "pelvis" mesh has parts at the foot) */ if (!ABT) ABT = pageTable("nmsk-abbrev", "a"); var t = ABT[recId(sid)]; return String((t && t[2]) || geo.names[sid] || recId(sid)).replace(/\s*\((?:left|right)\)\s*$/i, ""); }
    function abbrName(sid) { if (isGap(sid)) return "no mesh"; if (!ABT) ABT = pageTable("nmsk-abbrev", "a"); var t = ABT[recId(sid)]; if (t && t[0]) return t[0]; var s = sideOf(sid); return fbAbbr(geo.names[sid]) + (s ? "-" + s : ""); }
    /* Q465: the side is part of the name wherever the code carries it ('RA-R' = Rectus abdominis (R)): in full-name mode two sides in one
       image (abdominal wall, neck) were two identical labels. Generated codes (the page list's g = 1, or none in the list) are drawn in
       italics, as in the page's own abbreviation legend. */
    function sideTag(sid) { var m = /-([LR])(?=$|[\s.(])/.exec(abbrName(sid)); return m ? m[1] : isGap(sid) && /_[lr]$/.test(recId(sid)) ? recId(sid).slice(-1).toUpperCase() : sideOf(sid); }
    function fullNameS(sid) { var s = sideTag(sid); return fullName(sid) + (s ? " (" + s + ")" : ""); }
    function genCode(sid) { if (isGap(sid)) return false; if (!ABT) ABT = pageTable("nmsk-abbrev", "a"); var t = ABT[recId(sid)]; return !t || !t[0] || !!t[1]; }
    /* ---------- Q479 (owner, 2026-12-23): the structure searches of the scan mode (pinned tissue, landmark wizard, and through
     * NMSKUltrasound.rankStructs the injection section's three) also match the page's abbreviations, and put the probe's side first.
     * Rule-based, our convention. A hit's class: 0 the whole abbreviation, 1 its beginning (0.5 later when the page GENERATED the code),
     * 2 the name begins with the text, 3 a word in it does, 4 anywhere in the name / id. Then, inside a class: the side the probe is on and
     * midline structures before the other side, then the nearer to the probe. The side: that of most of the sided tissue in the image shown,
     * else which half of the body the seat is in; within 8 mm of the midline without such an image there is no preferred side. ---------- */
    var xSign = null;
    function probeSide() {
      if (!S.open || !geo || !S.P) return "";
      var v = views[S.sel], fr = v && shownFr(v), n = {R: 0, L: 0};
      if (fr && fr.sim && fr.pk === poseSig()) { var q = frameTx(fr); if (q) q.list.forEach(function (it) { var s = sideOf(it.sid); if (s) n[s] += it.n; }); }
      if (n.R + n.L > 0 && Math.max(n.R, n.L) >= 0.6 * (n.R + n.L)) return n.R > n.L ? "R" : "L";
      var mid = mirrorPoint([0, 0, 0])[0] / 2, i;
      if (xSign == null) { var c = 0; for (i = 0; i < geo.n; i++) { var sd = sideOf(i); if (sd) c += ((geo.bbox[6 * i] + geo.bbox[6 * i + 3]) / 2 - mid > 0) === (sd === "R") ? 1 : -1; } xSign = c >= 0 ? 1 : -1; }
      var x = (S.P[0] - mid) * xSign; return Math.abs(x) < 8 ? "" : x > 0 ? "R" : "L";
    }
    function idSide(id, nm) { return /_r$/.test(id) || /^right\b/i.test(nm || "") ? "R" : /_l$/.test(id) || /^left\b/i.test(nm || "") ? "L" : ""; }
    /* items [{id, name}] -> those that match q, best first; an empty q keeps every item (side, then distance, only) */
    function rankStructs(items, q) {
      q = String(q || "").trim().toLowerCase().replace(/\s+/g, " "); if (!ABT) ABT = pageTable("nmsk-abbrev", "a");
      var ps = probeSide(), sidBy = {}, i, out = [];
      if (S.open && geo && S.P) for (i = 0; i < geo.n; i++) sidBy[recId(i)] = i;
      items.forEach(function (it, k) {
        var id = String(it.id || ""), nm = String(it.name || "").toLowerCase().replace(/_/g, " "), t = ABT[id], full = String((t && t[2]) || "").toLowerCase(), code = String((t && t[0]) || fbAbbr(it.name)).toLowerCase(),
          bare = code.replace(/-[lr](?=$|[\s.(])/, ""), gen = !t || !t[0] || t[1] ? 0.5 : 0, c = q ? 9 : 0;
        if (q) {
          if (code === q || bare === q) c = gen; else if (code.indexOf(q) === 0) c = 1 + gen;
          else if (nm.indexOf(q) === 0 || full.indexOf(q) === 0) c = 2; else if ((" " + nm.replace(/[^a-z0-9]+/g, " ")).indexOf(" " + q) >= 0) c = 3;
          else if (nm.indexOf(q) >= 0 || full.indexOf(q) >= 0 || id.toLowerCase().indexOf(q) >= 0) c = 4;
        }
        if (c === 9) return;
        var sd = idSide(id, it.name), s = sidBy[id], d = 0, a;
        if (s != null) for (a = 0; a < 3; a++) { var g = Math.max(0, geo.bbox[6 * s + a] - S.P[a], S.P[a] - geo.bbox[6 * s + 3 + a]); d += g * g; }
        out.push({it: it, c: c, o: ps && sd && sd !== ps ? 1 : 0, d: Math.sqrt(d), k: k});
      });
      out.sort(function (x, y) { return x.c - y.c || x.o - y.o || x.d - y.d || x.k - y.k; });
      return out.map(function (x) { return x.it; });
    }
    function sidOfId(id) { if (!geo) return -1; for (var i = 0; i < geo.n; i++) if (recId(i) === id) return i; return -1; }
    function txSig() { return [TX.mode, TX.font, TCLS.map(function (c) { return TX.cls[c[0]]; }).join(""), PINS.join(",")].join("|"); }
    function txNeeded() { return TX.mode !== "none" || PINS.length > 0 || TX.pulse || TCLS.some(function (c) { return TX.cls[c[0]] !== "show"; }); }
    /* ---- chamfer (3-4) distance to the nearest pixel of another label; out of the grid counts as another label. Result in px. ---- */
    var NBF = [[-1, 0, 3], [0, -1, 3], [-1, -1, 4], [1, -1, 4]], NBB = [[1, 0, 3], [0, 1, 3], [1, 1, 4], [-1, 1, 4]];
    function chamfer(lab, W, H, x0, y0, w, h, edgeSame) {
      var d = new Float32Array(w * h), x, y, INF = 1e9;
      for (var q = 0; q < d.length; q++) d[q] = INF;
      function L(xx, yy) { return lab[(y0 + yy) * W + x0 + xx]; }
      function pass(fw) {
        var ys = fw ? 0 : h - 1, ye = fw ? h : -1, st = fw ? 1 : -1, nb = fw ? NBF : NBB;
        for (y = ys; y !== ye; y += st) for (x = fw ? 0 : w - 1; x !== (fw ? w : -1); x += st) {
          var p = y * w + x, me = L(x, y), best = d[p];
          for (var k = 0; k < 4; k++) {
            var nx = x + nb[k][0], ny = y + nb[k][1], c;
            if (nx < 0 || ny < 0 || nx >= w || ny >= h) { if (edgeSame) continue; c = nb[k][2]; } else c = (L(nx, ny) === me ? d[ny * w + nx] : 0) + nb[k][2];
            if (c < best) best = c;
          }
          d[p] = best;
        }
      }
      pass(true); pass(false);
      for (q = 0; q < d.length; q++) d[q] /= 3;
      return d;
    }
    /* ---- per frame: the structure of every OUTPUT pixel (the hover readout's own raster mapping), areas and label anchors (the pixel of a
       structure farthest from its outline), the arteries' regions for the pulse ---- */
    function frameTx(fr) {
      if (!fr || !fr.sim || !fr.sid || !geo) return null;
      if (fr.q440) return fr.q440;
      var sim = fr.sim, pl = fr.plan, Wo = sim.Wo, Ho = sim.Ho, os = new Int32Array(Wo * Ho), ox, oy, area = {};
      for (oy = 0; oy < Ho; oy++) {
        var rY = Math.floor((pl.yo0 + (oy + 0.5) * pl.px - pl.yr0) / pl.px);   // Q473: output y IS the plane y (simulate samples raster Y = depth + ysk at output y = depth + ysk); "+ ysk" here shifted every tint / label / pulse region by the seat (measured 12 px = 2.9 mm on a sliding CINE)
        for (ox = 0; ox < Wo; ox++) {
          var k = oy * Wo + ox, rx = Math.floor((pl.xo0 + (ox + 0.5) * pl.px - pl.xr0) / pl.px), s = -1;
          if (rx >= 0 && rY >= 0 && rx < pl.W && rY < pl.H && sim.db[k] > -150) { s = fr.sid[rY * pl.W + rx]; if (s >= 65534) s = -1; }
          os[k] = s; if (s >= 0) area[s] = (area[s] || 0) + 1;
        }
      }
      var dist = chamfer(os, Wo, Ho, 0, 0, Wo, Ho), anc = {};
      for (var k2 = 0; k2 < os.length; k2++) { var s2 = os[k2]; if (s2 < 0) continue; var a = anc[s2]; if (!a || dist[k2] > a.r) anc[s2] = {r: dist[k2], k: k2}; }
      /* Q465: up to three more anchors per structure, each the deepest pixel at least max(8, 2 r) px from every earlier one (r = that
         anchor's depth): when one is hidden under a label already placed, the next is tried */
      var ancs = {}; Object.keys(anc).forEach(function (s4) { ancs[s4] = [anc[s4]]; });
      for (var pass = 0; pass < 3; pass++) {
        var nxt = {};
        for (k2 = 0; k2 < os.length; k2++) { s2 = os[k2]; if (s2 < 0) continue; var L4 = ancs[s2], ok4 = true, x4 = k2 % Wo, y4 = Math.floor(k2 / Wo);
          for (var j4 = 0; j4 < L4.length && ok4; j4++) { var dx = x4 - L4[j4].k % Wo, dy = y4 - Math.floor(L4[j4].k / Wo), m = Math.max(8, 2 * L4[j4].r); if (dx * dx + dy * dy < m * m) ok4 = false; }
          if (!ok4) continue; var b2 = nxt[s2]; if (!b2 || dist[k2] > b2.r) nxt[s2] = {r: dist[k2], k: k2}; }
        var any4 = false; Object.keys(nxt).forEach(function (s5) { ancs[s5].push(nxt[s5]); any4 = true; }); if (!any4) break;
      }
      var list = Object.keys(area).map(Number).map(function (s3) { var a3 = anc[s3];
        return {sid: s3, n: area[s3], ax: a3.k % Wo + 0.5, ay: Math.floor(a3.k / Wo) + 0.5, r: a3.r, more: ancs[s3].slice(1).map(function (b3) { return [b3.k % Wo + 0.5, Math.floor(b3.k / Wo) + 0.5, b3.r]; })}; }).sort(function (p, q) { return q.n - p.n; });
      fr.q440 = {os: os, list: list, Wo: Wo, Ho: Ho, art: null, tint: null, tintSig: ""};
      return fr.q440;
    }
    /* ---- the tint layer: a Wo x Ho RGBA image, pinned tissues (magenta) over the class tints / dimming ---- */
    function hexRgb(h) { var n = parseInt(h.slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; }
    function tintCanvas(fr) {
      var q = frameTx(fr); if (!q) return null;
      var sig = txSig(); if (q.tint && q.tintSig === sig) return q.tint;
      var anyT = PINS.length || TCLS.some(function (c) { return TX.cls[c[0]] !== "show"; });
      if (!anyT) { q.tint = null; q.tintSig = sig; q.tintN = {pin: 0, tint: 0, dim: 0, outline: 0}; return null; }
      var pinSet = {}; PINS.forEach(function (id) { var s = sidOfId(id); if (s >= 0) pinSet[s] = 1; });
      var cv = q.tint && q.tint.width === q.Wo && q.tint.height === q.Ho ? q.tint : el("canvas", {width: String(q.Wo), height: String(q.Ho)});
      var c2 = cv.getContext("2d"), im = c2.createImageData(q.Wo, q.Ho), d = im.data, pc = hexRgb(PIN_COL), cols = TCLS.map(function (c) { return hexRgb(c[2]); }), st = TCLS.map(function (c) { return TX.cls[c[0]]; });
      var cache = {}, n = {pin: 0, tint: 0, dim: 0, outline: 0}, Wq = q.Wo, Hq = q.Ho, os = q.os;
      for (var k = 0; k < q.os.length; k++) {
        var s = q.os[k]; if (s < 0) continue;
        var o = k * 4;
        if (pinSet[s]) { d[o] = pc[0]; d[o + 1] = pc[1]; d[o + 2] = pc[2]; d[o + 3] = 130; n.pin++; continue; }
        var g = cache[s]; if (g === undefined) g = cache[s] = grpOf(s); if (g < 0) continue;
        if (st[g] === "tint") { d[o] = cols[g][0]; d[o + 1] = cols[g][1]; d[o + 2] = cols[g][2]; d[o + 3] = 100; n.tint++; }
        else if (st[g] === "dim") { d[o + 3] = 165; n.dim++; }
        else if (st[g] === "outline") {                                       // Q471: outline only -- the structure's own edge pixels stay, its interior is left empty (black, NOT an anechoic fluid)
          var xq = k % Wq, yq = (k - xq) / Wq;
          if ((xq > 0 && os[k - 1] !== s) || (xq < Wq - 1 && os[k + 1] !== s) || (yq > 0 && os[k - Wq] !== s) || (yq < Hq - 1 && os[k + Wq] !== s)) continue;
          d[o] = d[o + 1] = d[o + 2] = 0; d[o + 3] = 255; n.outline++;
        }
      }
      c2.putImageData(im, 0, 0); q.tint = cv; q.tintSig = sig; q.tintN = n;
      return cv;
    }
    /* ---- labels: placed in the visible image, pinned tissues first, then by area; inside the structure when the box fits there,
       else beside it with a leader line (8 directions, three distances); never over another label, the header, the scale or the badge ---- */
    /* ---- Q479 (owner, 2026-12-23: "in cine keep the place of the full or short name as constant as possible, with fewer jumps between the
       sections"): each view remembers where every name stood. While a CINE plays or the probe is dragged a name keeps its SCREEN place and
       only its leader line follows the structure; it moves only when the structure is out of the leader's reach (its depth + 30 % of the image's width, 90-180 px),
       and then by at most LBL_STEP px per image, never through another name; one that leaves the image and comes back takes its old place
       again if it is free; the names on show go before new ones (their area counts double, and they stay down to half the area a new name
       needs). A still image is laid out afresh. Rule-based, our convention. ---- */
    var LBL_STEP = 12, sharedLm = {};
    function reachOf(box) { return Math.max(90, Math.min(180, 0.3 * box.w)); }
    function lblMem(v, ib, fpx) {
      var h = S.view === "single" && !S.ab ? sharedLm : v, m = h.lm, k = [TX.mode, TX.place, fpx, fs.on].join("|"), cs = JSON.stringify(TX.cls) + PINS.join(), g = [ib.x, ib.y, ib.w, ib.h];
      if (!m || m.k !== k || m.g.some(function (a, i) { return Math.abs(a - g[i]) > 6; }) || (m.cs !== cs && !S.cine && !drag.on && !frzOn())) m = h.lm = {k: k, g: g, pos: {}, fr: null, keys: []};
      m.cs = cs;                                                             // a still image is laid out afresh when a tissue class or a pin changes, so its layout never depends on what was tried before
      return m;
    }
    function boxDist(r, x, y) { return Math.hypot(Math.max(r.x0 - x, 0, x - r.x1), Math.max(r.y0 - y, 0, y - r.y1)); }
    /* the point a leader ended on in the last image, still well on the same structure: it stays (the whole line then stands still) */
    function stillOn(q, ib, px2, x, y, sid, depth) {
      var ox = Math.floor((x - ib.x) / px2), oy = Math.floor((y - ib.y) / px2), n = 0;
      if (ox < 2 || oy < 2 || ox >= q.Wo - 2 || oy >= q.Ho - 2 || q.os[oy * q.Wo + ox] !== sid) return false;
      [[2, 0], [-2, 0], [0, 2], [0, -2]].forEach(function (d) { if (q.os[(oy + d[1]) * q.Wo + ox + d[0]] === sid) n++; });
      return n >= 3 || depth < 4;
    }
    function hits(r, o, p) { return r.x0 < o.x1 + p && r.x1 > o.x0 - p && r.y0 < o.y1 + p && r.y1 > o.y0 - p; }
    function drawTx(v, fr, ctx, ib, box, sc) {
      v.lbl = []; v.txTip = null;
      placePc(v);
      var q = frameTx(fr); if (!q) return;
      var tc = tintCanvas(fr);
      if (tc) { ctx.save(); ctx.imageSmoothingEnabled = false; ctx.drawImage(tc, ib.x, ib.y, ib.w, ib.h); ctx.restore(); }
      if (TX.mode === "none" || TX.place === "hide" || box.w < 30) return;   // (a view that is not on screen has no size: it must not disturb the names' memory)
                    // Q479: hidden text; the tints above stay
      var px2 = ib.w / q.Wo, phone = Math.min(window.innerWidth, window.innerHeight) < 520, maxN = box.w < 200 ? 6 : phone ? 10 : 16, fpx = box.w < 200 ? Math.max(8, TX.font - 3) : TX.font;
      var pinSet = {}; PINS.forEach(function (id, i) { pinSet[id] = i + 1; });
      var minN = Math.max(30, q.Wo * q.Ho * 0.003);
      var narrow = box.w < 200 && !v.reg; if (narrow && v.wrap.clientWidth >= 304) fpx = Math.max(9, TX.font - 1);
      var mem = lblMem(v, ib, fpx), same = mem.fr === fr, live = same || S.cine || drag.on || frzOn() || Date.now() - frz.stepT < 1500; if (!live) { mem.pos = {}; mem.keys = []; }
      var on0 = function (sid) { var m = mem.pos[sid]; return !!(m && m.on); }, wt = function (it) { return it.n * (on0(it.sid) ? 2 : 1); };
      /* Q479: every muscle that is at least 1 % of the image gets its name: they come first, are not cut by the number limit, and where the
         full name finds no room the abbreviation is written, then a smaller one; one with no room at all is in v.miss (the key lists it) */
      var bodyN = q.list.reduce(function (a, it) { return a + it.n; }, 0), isM = function (it) { return it.n >= 0.01 * bodyN && grpKey(it.sid) === "mus" && TX.cls.mus !== "dim"; }, isF = function (it) { return isM(it) || it.n >= 0.02 * bodyN; }, isP = function (it) { return isM(it) || it.n >= 0.05 * bodyN; }; v.miss = [];   // isF: named beyond the count limit (a muscle of 1 %, anything of 2 %); isP: placed first (a muscle, anything of 5 %)
      var cands = q.list.filter(function (it) { var g = grpKey(it.sid); return pinSet[recId(it.sid)] || (it.n >= minN * (on0(it.sid) ? 0.5 : 1) && g && TX.cls[g] !== "dim" && !/unlabel/i.test(recId(it.sid))); })
        .sort(function (a, b) { return (pinSet[recId(b.sid)] ? 1 : 0) - (pinSet[recId(a.sid)] ? 1 : 0) || (isP(b) ? 1 : 0) - (isP(a) ? 1 : 0) || wt(b) - wt(a); }).slice(0, maxN * 2);
      var obst = [{x0: box.x, y0: box.y, x1: box.x + Math.max(box.w * 0.72, fs.on ? 0 : 300), y1: box.y + (fs.on ? 18 : box.h > 150 ? 62 : 14)}, {x0: box.x + box.w - 26, y0: box.y, x1: box.x + box.w, y1: box.y + box.h},
        {x0: box.x + box.w - 200, y0: box.y + box.h - 18, x1: box.x + box.w, y1: box.y + box.h}, {x0: box.x + box.w - 140, y0: box.y, x1: box.x + box.w, y1: box.y + 42}];
      if (fs.on && fs.bar) { var fb = fs.bar.getBoundingClientRect(), wr = v.wrap.getBoundingClientRect(); obst.push({x0: -999, y0: fb.top - wr.top - 4, x1: 99999, y1: box.y + box.h + 999}); }   // the full-screen bar (Q465: the whole width, labels may sit in the margins)
      if (TX.pulse) obst.push({x0: box.x + 4, y0: box.y + pcTop(box) - 2, x1: box.x + 120, y1: box.y + pcTop(box) + 34});   // the pulse chip
      /* Q465: the orientation letters (left / right at 45 % of the height, the depth direction at the bottom) and the page's own chips over
         the image (probe chip, badge, swap button, 3-D thumbnail, the abbreviation key) are obstacles too -- labels sat on them */
      var midY = box.y + box.h * 0.45;
      obst.push({x0: box.x, y0: midY - 9, x1: box.x + 40, y1: midY + 9}, {x0: box.x + box.w - 64, y0: midY - 9, x1: box.x + box.w, y1: midY + 9});
      if (box.w >= 200) obst.push({x0: box.x + box.w / 2 - 32, y0: box.y + box.h - 32, x1: box.x + box.w / 2 + 32, y1: box.y + box.h - 12});
      var wmB = markBox(v, box); if (wmB) obst.push(wmB);                    // Q491, Q494: the watermark where it stands now
      /* Q465: a label may stand in the black margin beside the image (a deep image is a narrow strip: 14 cm at 4 MHz is ~210 px wide on a
         1400 px screen), joined to its structure by the leader line; the anchor itself is always in the image */
      var domObst = [], wr0 = v.wrap.getBoundingClientRect(), area = {x0: 2, y0: 2, x1: Math.round(wr0.width) - 2, y1: Math.round(wr0.height) - 2};
      if (!(area.x1 > box.x + box.w - 4)) area = {x0: box.x + 2, y0: box.y + 2, x1: box.x + box.w - 2, y1: box.y + box.h - 2};
      Array.prototype.forEach.call(document.querySelectorAll(".mm-badge, .mm-chip, .mm-swap-btn, .mm-thumb-m"), function (e) {
        if (!e.offsetParent || e.contains(v.wrap)) return; var q = e.getBoundingClientRect(); if (q.width < 2 || q.height < 2) return;
        var o = {x0: q.left - wr0.left, y0: q.top - wr0.top, x1: q.right - wr0.left, y1: q.bottom - wr0.top};
        if (o.x1 > area.x0 && o.x0 < area.x1 && o.y1 > area.y0 && o.y0 < area.y1) { obst.push(o); domObst.push(o); }
      });
      var kr = keyRect(v); if (kr) { obst.push(kr); domObst.push(kr); }
      if (box.w < 200 && area.x1 - area.x0 >= 300) maxN = phone ? 8 : 12;   // Q465: a narrow image with margins to label in
      var nM = cands.filter(function (it) { return isP(it) || pinSet[recId(it.sid)]; }).length;
      Array.prototype.splice.apply(cands, [nM, 0].concat(q.list.filter(function (it) { return isGap(it.sid) && !pinSet[recId(it.sid)] && it.n >= 0.04 * bodyN && TX.cls.other !== "dim"; })));   // a large gap says so itself, after the muscles
      if (v.reg) { v.reg.q = q; outLabels(v, ctx, ib, box, cands, mem, pinSet, px2, domObst, wr0); mem.fr = fr; var got = {}; v.lbl.forEach(function (l) { got[l.sid] = 1; }); v.miss = cands.filter(function (it) { return isM(it) && !got[it.sid]; }).map(function (it) { return it.sid; }); return hoverTip(v, fr, ctx, box, fpx); }   // Q479
      ctx.font = "600 " + fpx + "px system-ui,sans-serif"; ctx.textBaseline = "middle"; ctx.textAlign = "left";
      var placed = [], hBox = Math.round(fpx * 1.45), nowOn = {};
      function free(r) {
        if (r.x0 < area.x0 || r.y0 < area.y0 || r.x1 > area.x1 || r.y1 > area.y1) return false;
        var all = placed.concat(obst);
        for (var i = 0; i < all.length; i++) { var o = all[i]; if (r.x0 < o.x1 + 2 && r.x1 > o.x0 - 2 && r.y0 < o.y1 + 2 && r.y1 > o.y0 - 2) return false; }
        for (i = 0; i < v.lbl.length; i++) { var p = v.lbl[i]; if (p.lead && p.ax > r.x0 - 4 && p.ax < r.x1 + 4 && p.ay > r.y0 - 4 && p.ay < r.y1 + 4) return false; }   // Q465: never over another label's anchor dot
        return true;
      }
      function underObst(x, y) { return domObst.some(function (o) { return x > o.x0 - 3 && x < o.x1 + 3 && y > o.y0 - 3 && y < o.y1 + 3; }); }
      function underLabel(x, y) { return placed.some(function (o) { return x > o.x0 - 4 && x < o.x1 + 4 && y > o.y0 - 4 && y < o.y1 + 4; }); }
      function inside(r, sid) {                                                  // every corner + the middle edges of the box lie on the structure itself
        var pts = [[r.x0, r.y0], [r.x1, r.y0], [r.x0, r.y1], [r.x1, r.y1], [(r.x0 + r.x1) / 2, r.y0], [(r.x0 + r.x1) / 2, r.y1]];
        return pts.every(function (p) { var ox = Math.floor((p[0] - ib.x) / px2), oy = Math.floor((p[1] - ib.y) / px2); return ox >= 0 && oy >= 0 && ox < q.Wo && oy < q.Ho && q.os[oy * q.Wo + ox] === sid; });
      }
      function mid(r, sid) {                                                   // Q489: the anchor of a name written ON its structure: the box's middle or, where that pixel is a speck of something else (1 px, seen in a sliding CINE), the structure's nearest pixel to it
        var X = (r.x0 + r.x1) / 2, Y = (r.y0 + r.y1) / 2, cx = Math.floor((X - ib.x) / px2), cy = Math.floor((Y - ib.y) / px2), nx = Math.ceil((r.x1 - r.x0) / 2 / px2), ny = Math.ceil((r.y1 - r.y0) / 2 / px2), bd = 1e9, b = [X, Y];
        if (cx >= 0 && cy >= 0 && cx < q.Wo && cy < q.Ho && q.os[cy * q.Wo + cx] === sid) return b;
        for (var oy = Math.max(0, cy - ny); oy <= Math.min(q.Ho - 1, cy + ny); oy++) for (var ox = Math.max(0, cx - nx); ox <= Math.min(q.Wo - 1, cx + nx); ox++) {
          if (q.os[oy * q.Wo + ox] !== sid) continue; var x = ib.x + (ox + 0.5) * px2, y = ib.y + (oy + 0.5) * px2, d = Math.hypot(x - X, y - Y); if (d < bd) { bd = d; b = [x, y]; }
        }
        return b;
      }
      function hOf(T) { return T.tv === 2 ? Math.round(T.f * 1.35) : hBox; }
      function textOf(sid, tv) {
        var ab = TX.mode === "abbr" || tv > 0, gen = ab && genCode(sid), txt = ab ? abbrName(sid) : isGap(sid) ? "No mesh (soft tissue)" : fullNameS(sid), f = tv === 2 ? Math.max(8, fpx - 3) : fpx;
        ctx.font = (gen ? "italic " : "") + "600 " + f + "px system-ui,sans-serif"; return {gen: gen, txt: txt, f: f, tv: tv || 0, w: Math.ceil(ctx.measureText(txt).width) + (tv === 2 ? 11 : 14)};
      }
      function anchors(it) { return [[it.ax, it.ay, it.r]].concat(it.more || []).map(function (A) { return [ib.x + A[0] * px2, ib.y + A[1] * px2, A[2] * px2]; }).filter(function (A) { return !(A[0] < box.x || A[1] < box.y || A[0] > box.x + box.w || A[1] > box.y + box.h); }); }
      function put(it, T, r, lead, ax, ay, mv) {
        var id = recId(it.sid);
        placed.push(r); nowOn[it.sid] = 1; mem.pos[it.sid] = {x0: r.x0, y0: r.y0, ax: ax, ay: ay, on: true, mv: !!mv, tv: T.tv};
        v.lbl.push({sid: it.sid, id: id, text: T.txt, full: fullNameS(it.sid), gen: T.gen, x: r.x0, y: r.y0, w: r.x1 - r.x0, h: r.y1 - r.y0, font: T.f, lead: lead, ax: ax, ay: ay, pinned: !!pinSet[id], grp: grpKey(it.sid)});
      }
      /* Q479, first the names already on show, each at its own place */
      var kept = live ? cands.filter(function (it) { return on0(it.sid); }).filter(function (it, i) { return i < maxN || phone || isF(it) || isGap(it.sid); /* Q482: on a phone (a taller picture now) the 11th name on show was dropped here and laid out afresh in the same image: it jumped up to 166 px */ }).map(function (it) {
        var m = mem.pos[it.sid], T = textOf(it.sid, m.tv), r = {x0: m.x0, y0: m.y0, x1: m.x0 + T.w, y1: m.y0 + hOf(T)}, A = anchors(it);
        var bad = !A.length || r.x0 < area.x0 || r.y0 < area.y0 || r.x1 > area.x1 || r.y1 > area.y1 || obst.some(function (o) { return hits(r, o, 0); });
        if (bad) nowOn[it.sid] = 0;
        return bad ? null : {it: it, T: T, r: r, m: m, A: A};
      }).filter(Boolean) : [];
      function nearPix(sid, r, no) {                                         // the visible pixel of a structure nearest to a name's box
        var bd = 1e9, b = null; for (var oy = 1; oy < q.Ho; oy += 3) for (var ox = 1; ox < q.Wo; ox += 3) {
          if (q.os[oy * q.Wo + ox] !== sid) continue; var X0 = ib.x + (ox + 0.5) * px2, Y0 = ib.y + (oy + 0.5) * px2, d = boxDist(r, X0, Y0);
          if (d < bd && X0 > box.x && Y0 > box.y && X0 < box.x + box.w && Y0 < box.y + box.h && !no(X0, Y0)) { bd = d; b = [X0, Y0, 0]; }
        }
        return b;
      }
      kept.forEach(function (K) {
        var r = K.r, best = null, bd = 1e9; K.in_ = inside(r, K.it.sid);
        var R0 = K.it.r * px2, reach = R0 + reachOf(box);
        if (stillOn(q, ib, px2, K.m.ax, K.m.ay, K.it.sid, K.it.r) && boxDist(r, K.m.ax, K.m.ay) <= reach) best = [K.m.ax, K.m.ay, R0];
        else K.A.forEach(function (A) { var d = boxDist(r, A[0], A[1]) + 0.5 * Math.hypot(A[0] - K.m.ax, A[1] - K.m.ay); if (d < bd) { bd = d; best = A; } });
        if (!K.in_ && boxDist(r, best[0], best[1]) > reach * 0.75) best = nearPix(K.it.sid, r, function () { return false; }) || best;   // its deepest points are far, another part of it is near
        K.a = best; var dd = boxDist(r, best[0], best[1]); K.mv = !K.in_ && (dd > reach || (K.m.mv && dd > reach * 0.75));
        if (!K.mv || same) return;
        var dir = Math.atan2(best[1] - (r.y0 + r.y1) / 2, best[0] - (r.x0 + r.x1) / 2), st = Math.min(LBL_STEP, dd);
        [0, 30, -30, 60, -60, 90, -90].some(function (da) {
          var ux = Math.cos(dir + da * DEG) * st, uy = Math.sin(dir + da * DEG) * st, n = {x0: r.x0 + ux, y0: r.y0 + uy, x1: r.x1 + ux, y1: r.y1 + uy};
          if (n.x0 < area.x0 || n.y0 < area.y0 || n.x1 > area.x1 || n.y1 > area.y1 || obst.some(function (o) { return hits(n, o, 2); }) || kept.some(function (Q) { return Q !== K && hits(n, Q.r, 2); })) return false;
          K.r = n; K.in_ = inside(n, K.it.sid); return true;
        });
      });
      var under = function (x, y) { return kept.some(function (Q) { return !Q.off && x > Q.r.x0 - 4 && x < Q.r.x1 + 4 && y > Q.r.y0 - 4 && y < Q.r.y1 + 4; }) || underObst(x, y); };
      kept.forEach(function (K) {                                            // a leader's dot never lies under a name: another of the structure's anchors, else its nearest free pixel
        if (K.in_ || !under(K.a[0], K.a[1])) return;
        var alt = K.A.filter(function (A) { return !under(A[0], A[1]); }).sort(function (p, z) { return boxDist(K.r, p[0], p[1]) - boxDist(K.r, z[0], z[1]); })[0];
        if (!alt) alt = nearPix(K.it.sid, K.r, under);
        if (alt) K.a = alt; else { K.off = true; nowOn[K.it.sid] = 0; }
      });
      kept.forEach(function (K) { if (K.off) return; if (K.in_) K.a = mid(K.r, K.it.sid); put(K.it, K.T, K.r, !K.in_, K.a[0], K.a[1], K.mv); });
      function nPut() { return v.lbl.filter(function (l) { return !isGap(l.sid); }).length; }   // the marks of a gap do not take the place of a structure's name
      function lay(tv0) {
        cands.forEach(function (it) {
          if ((nPut() >= maxN && !isF(it) && !isGap(it.sid)) || nowOn[it.sid] || (nowOn[it.sid] === 0 && !same)) return;   // 0: it has just lost its place; it comes back in the next image, it does not jump
          for (var tv = isGap(it.sid) || !isF(it) ? 0 : Math.max(isM(it) ? tv0 : 0, TX.mode === "abbr" ? 1 : 0); tv < (isF(it) || isGap(it.sid) ? 3 : 1); tv++) if (tryPut(it, textOf(it.sid, tv))) return;
          if (isM(it)) v.miss.push(it.sid);
        });
      }
      lay(0);
      for (var tvm = 1; tvm < 3 && v.miss.length && !kept.length; tvm++) { placed.length = 0; v.lbl.length = 0; nowOn = {}; mem.pos = {}; v.miss = []; lay(tvm); }   // a muscle found no room among the full names: all the muscles in their abbreviations
      function openPix(sid) {                                                // Q479: up to 12 pixels of a structure, spread over it, that no name or chip covers (its deepest ones are)
        var P = [], out = []; for (var oy = 1; oy < q.Ho; oy += 4) for (var ox = 1; ox < q.Wo; ox += 4) {
          if (q.os[oy * q.Wo + ox] !== sid) continue; var X0 = ib.x + (ox + 0.5) * px2, Y0 = ib.y + (oy + 0.5) * px2;
          if (X0 > box.x + 3 && Y0 > box.y + 3 && X0 < box.x + box.w - 3 && Y0 < box.y + box.h - 3 && !underLabel(X0, Y0) && !underObst(X0, Y0)) P.push([X0, Y0, 3]);
        }
        for (var i = 0, st = Math.max(1, P.length / 12); i < P.length; i += st) out.push(P[Math.floor(i)]);
        return out;
      }
      function tryPut(it, T) {
        var w = T.w, h = hOf(T), m0 = live ? mem.pos[it.sid] : null;
        /* Q465: up to four anchors per structure (its deepest pixel, then the deepest ones well away from it): when one is hidden (under a
           label already placed, or a chip) or no place is free around it, the next is tried */
        var ANC = T.tv === 2 ? anchors(it).concat(openPix(it.sid)) : anchors(it), r = null, lead = false, ax = 0, ay = 0;
        if (m0) {                                                            // Q479: back in the image: its old place, when that is still near it
          var r0 = {x0: m0.x0, y0: m0.y0, x1: m0.x0 + w, y1: m0.y0 + h};
          if (free(r0)) ANC.some(function (A) {
            if (underLabel(A[0], A[1]) || underObst(A[0], A[1]) || boxDist(r0, A[0], A[1]) > A[2] + reachOf(box)) return false;
            var inn = inside(r0, it.sid); if (!inn && A[0] > r0.x0 - 4 && A[0] < r0.x1 + 4 && A[1] > r0.y0 - 4 && A[1] < r0.y1 + 4) return false;
            var C = inn ? mid(r0, it.sid) : A; r = r0; lead = !inn; ax = C[0]; ay = C[1]; return true;
          });
        }
        for (var ai = 0; ai < 2 * ANC.length && !r; ai++) {                     // first the anchors clear of the chips, then (as before) any
          var A0 = ANC[ai % ANC.length]; ax = A0[0]; ay = A0[1];
          if (underLabel(ax, ay) || (ai < ANC.length && underObst(ax, ay))) continue;
          r = {x0: ax - w / 2, y0: ay - h / 2, x1: ax + w / 2, y1: ay + h / 2}; lead = false;
          if (!(inside(r, it.sid) && free(r))) {
            r = null; var R0 = A0[2];
            /* three more rings (close to the anchor, and farther out) and 16 directions in the last ones -- a structure >= 1 % of the
               image went unlabelled in 2 of 16 sites with the first 24 places (measured) */
            var RINGS = [R0 + 10, R0 + 26, R0 + 46, 14, 30, R0 + 70, R0 + 100].concat(T.tv === 2 ? [R0 + 130, R0 + 165, R0 + 200] : []), ANG8 = [-90, -45, 0, 45, 90, 135, 180, -135], ANG16 = ANG8.concat([-67.5, -22.5, 22.5, 67.5, 112.5, 157.5, -157.5, -112.5]);
            for (var di = 0; di < RINGS.length && !r; di++) for (var a = 0, AN = di < 3 ? ANG8 : ANG16; a < AN.length && !r; a++) {
              var ang = AN[a] * Math.PI / 180, dd = RINGS[di], cx = ax + Math.cos(ang) * (dd + w / 2 * Math.abs(Math.cos(ang))), cy = ay + Math.sin(ang) * (dd + h / 2 * Math.abs(Math.sin(ang)));
              var rr = {x0: cx - w / 2, y0: cy - h / 2, x1: cx + w / 2, y1: cy + h / 2}; if (free(rr)) { r = rr; lead = true; }
            }
          }
        }
        if (r) put(it, T, r, lead, ax, ay, false);
        return !!r;
      }
      Object.keys(mem.pos).forEach(function (s) { if (!nowOn[s]) mem.pos[s].on = false; }); mem.fr = fr;
      v.lbl.forEach(function (l) {                                             // the leaders under all the names
        if (!l.lead) return; var col = l.pinned ? PIN_COL : (TCOL[l.grp] || "#e8eef5"); leader(ctx, l.ax, l.ay, Math.max(l.x, Math.min(l.x + l.w, l.ax)), Math.max(l.y, Math.min(l.y + l.h, l.ay)), col);
      });
      v.lbl.forEach(function (l) {
        var col = l.pinned ? PIN_COL : (TCOL[l.grp] || "#e8eef5");
        ctx.fillStyle = "rgba(8,12,18,.72)"; ctx.fillRect(l.x, l.y, l.w, l.h);
        ctx.fillStyle = col; ctx.fillRect(l.x, l.y, 4, l.h);                                 // the "marking": the label's own tissue colour (pin magenta)
        if (l.pinned) { ctx.strokeStyle = PIN_COL; ctx.lineWidth = 1.2; ctx.strokeRect(l.x + 0.5, l.y + 0.5, l.w - 1, l.h - 1); }
        ctx.font = (l.gen ? "italic " : "") + "600 " + l.font + "px system-ui,sans-serif"; ctx.fillStyle = "#ffffff"; ctx.fillText(l.text, l.x + (l.w > 0 && l.font < fpx ? 7 : 9), l.y + l.h / 2 + 0.5);
      });
      hoverTip(v, fr, ctx, box, fpx);
    }
    function leader(ctx, ax, ay, ex, ey, col) {
      ctx.strokeStyle = "rgba(0,0,0,.75)"; ctx.lineWidth = 3; ctx.beginPath(); ctx.moveTo(ax, ay); ctx.lineTo(ex, ey); ctx.stroke();
      ctx.strokeStyle = col; ctx.lineWidth = 1.3; ctx.beginPath(); ctx.moveTo(ax, ay); ctx.lineTo(ex, ey); ctx.stroke();
      ctx.fillStyle = col; ctx.beginPath(); ctx.arc(ax, ay, 2.4, 0, 6.2832); ctx.fill();
    }
    /* Q479, text outside: the names in the two columns beside the image. A new name takes the free place nearest its structure's height, on the
       structure's side (else the other); it then stays exactly there for as long as the CINE runs, only the leader moves */
    function outLabels(v, ctx, ib, box, cands, mem, pinSet, px2, domObst, wr0) {
      var rg = v.reg, wide = rg.g > 100, f = Math.min(TX.font, wide ? 16 : 11), lh = Math.round(f * 1.25), tw = rg.g - 18, taken = [], nowOn = {}, ob = domObst.slice();
      if (ui.arrowBox && !ui.arrowBox.hidden) { var qa = ui.arrowBox.getBoundingClientRect(); if (qa.width > 2) ob.push({x0: qa.left - wr0.left, y0: qa.top - wr0.top, x1: qa.right - wr0.left, y1: qa.bottom - wr0.top}); }
      if (fs.on && fs.bar) { var fb = fs.bar.getBoundingClientRect(); ob.push({x0: -999, y0: fb.top - wr0.top - 4, x1: 99999, y1: 99999}); }
      if (TX.pulse) ob.push({x0: box.x + 4, y0: box.y + pcTop(box) - 2, x1: box.x + 120, y1: box.y + pcTop(box) + 34});
      ctx.textBaseline = "middle";
      function wrap(s, font, max) {                                          // word wrap to the column, a longer word is cut with an ellipsis
        ctx.font = font; var out = [], ln = ""; s.split(" ").forEach(function (z) { var tt = ln ? ln + " " + z : z; if (ctx.measureText(tt).width > tw && ln) { out.push(ln); ln = z; } else ln = tt; }); if (ln) out.push(ln);
        if (out.length > max) { out = out.slice(0, max); out[max - 1] += " …"; }
        return out.map(function (z) { while (z.length > 2 && ctx.measureText(z).width > tw) z = z.replace(/.…?$/, "") + "…"; return z; });
      }
      function free(r) { return r.y0 >= rg.y && r.y1 <= rg.ch - 3 && !taken.concat(ob).some(function (o) { return hits(r, o, 1); }); }
      function at(side, y, h) { return side === "L" ? {x0: 3, y0: y, x1: rg.g - 6, y1: y + h} : {x0: rg.cw - rg.g + 6, y0: y, x1: rg.cw - 3, y1: y + h}; }
      cands.map(function (it) { return {it: it, m: mem.pos[it.sid]}; }).sort(function (a, b) { return (b.m && b.m.on ? 1 : 0) - (a.m && a.m.on ? 1 : 0); }).forEach(function (c) {
        var it = c.it, id = recId(it.sid), m = c.m, A = null, bd = 1e9, gen = TX.mode === "abbr" && genCode(it.sid), code = abbrName(it.sid), full = isGap(it.sid) ? "No mesh (soft tissue)" : fullNameS(it.sid), r = null, side = null;
        [[it.ax, it.ay, it.r]].concat(it.more || []).forEach(function (a, i) {
          var X0 = ib.x + a[0] * px2, Y0 = ib.y + a[1] * px2; if (X0 < box.x || Y0 < box.y || X0 > box.x + box.w || Y0 > box.y + box.h) return;
          var d = m ? Math.hypot(X0 - m.ax, Y0 - m.ay) : i; if (d < bd) { bd = d; A = [X0, Y0]; }
        });
        if (m && m.on && stillOn(v.reg.q, ib, px2, m.ax, m.ay, it.sid, it.r) && m.ax > box.x && m.ay > box.y && m.ax < box.x + box.w && m.ay < box.y + box.h) A = [m.ax, m.ay];
        if (!A) return;
        var bold = (gen ? "italic " : "") + "700 " + f + "px system-ui,sans-serif", reg = "600 " + (TX.mode === "abbr" ? Math.max(9, f - 1) : f) + "px system-ui,sans-serif";
        var L = TX.mode === "abbr" ? wrap(code, bold, 1).map(function (z) { return [z, bold, "#ffd37a"]; }).concat(wide ? wrap(full, reg, 2).map(function (z) { return [z, reg, "#e6edf5"]; }) : []) : wrap(full, reg, wide ? 2 : 3).map(function (z) { return [z, reg, "#ffffff"]; });
        var h = L.length * lh + 4;
        if (m) { r = at(m.side, m.y0, h); side = m.side; if (!free(r)) r = null; }
        if (!r) {
          var s1 = A[0] < box.x + box.w / 2 ? "L" : "R", y0 = Math.round(A[1] - h / 2);
          [s1, s1 === "L" ? "R" : "L"].some(function (s) {
            for (var d = 0; d < rg.ch; d += 4) for (var sg = 1; sg >= -1; sg -= 2) { var rr = at(s, y0 + sg * d, h); if (free(rr)) { r = rr; side = s; return true; } }
            return false;
          });
        }
        if (!r) return;
        var g = grpKey(it.sid), col = pinSet[id] ? PIN_COL : (TCOL[g] || "#e8eef5");
        taken.push(r); nowOn[it.sid] = 1; mem.pos[it.sid] = {side: side, x0: r.x0, y0: r.y0, ax: A[0], ay: A[1], on: true};
        v.lbl.push({sid: it.sid, id: id, text: TX.mode === "abbr" ? code : full, full: full, gen: gen, x: r.x0, y: r.y0, w: r.x1 - r.x0, h: r.y1 - r.y0, font: f, lead: true, ax: A[0], ay: A[1], pinned: !!pinSet[id], grp: g, side: side});
        leader(ctx, A[0], A[1], side === "L" ? r.x1 : r.x0, (r.y0 + r.y1) / 2, col);
        ctx.fillStyle = col; ctx.fillRect(side === "L" ? r.x1 - 3 : r.x0, r.y0, 3, h);
        ctx.textAlign = side === "L" ? "right" : "left";
        L.forEach(function (z, i) { ctx.font = z[1]; ctx.fillStyle = z[2]; ctx.fillText(z[0], side === "L" ? r.x1 - 7 : r.x0 + 7, r.y0 + 2 + lh * (i + 0.5)); });
      });
      Object.keys(mem.pos).forEach(function (s) { if (!nowOn[s]) mem.pos[s].on = false; });
    }
    function hoverTip(v, fr, ctx, box, fpx) {
      ctx.textAlign = "left";
      /* abbreviation mode: the full name of the structure under the pointer as a small tip (the hover readout keeps its own line) */
      if (TX.mode === "abbr" && v.hover && v.hover.fr === fr && v.hover.sid >= 0 && v.hover.sid < 65534) {
        var t = fullNameS(v.hover.sid), gn = isGap(v.hover.sid) ? gapTip(v.hover) : ""; if (gn) t = gn; ctx.font = "600 " + Math.max(11, fpx) + "px system-ui,sans-serif";
        var tw = ctx.measureText(t).width + 12, tx = Math.min(box.x + box.w - tw - 4, v.hover.cx + 12), ty = Math.max(box.y + 4, v.hover.cy - 28);
        ctx.fillStyle = "rgba(255,255,255,.94)"; ctx.fillRect(tx, ty, tw, fpx + 8); ctx.fillStyle = "#10161f"; ctx.fillText(t, tx + 6, ty + (fpx + 8) / 2 + 0.5);
        v.txTip = {text: t, x: tx, y: ty};
      }
    }
    function lblAt(v, x, y) { return (v.lbl || []).filter(function (l) { return x >= l.x && x <= l.x + l.w && y >= l.y && y <= l.y + l.h; })[0] || null; }
    /* ---- Q465: the abbreviation KEY of the image (owner 2026-12-15, "emphasis on the abbreviations during a scan"): code = name for every
       label drawn, generated codes in italics with the page legend's note. Before, the expansion was only a hover tip (none on a phone)
       and a tap pinned the structure. In the black margin beside the image when there is room (open by default), else a button at the
       image's lower left that opens the list over the image (closed by default; the labels keep clear of it). ---- */
    function keyHidden(v, box) { return TX.mode !== "abbr" || TX.place === "hide" || (v.reg && v.reg.g > 100) ||   /* Q479: hidden, or the names stand beside the image already */ v.idx !== S.sel || !box || box.w < 40 || v.wrap.clientWidth < 220; }   // by the view's width: a deep, narrow image on a phone needs its key most
    function keyPos(v, box, cw, ch) {
      if (keyHidden(v, box)) { if (v.key) v.key.hidden = true; return; }
      if (!v.key) {
        v.key = el("div", {class: "us-key", dir: "ltr", "data-q465-key": "1"});   // ltr box: the button sits at the image's left edge
        v.keyB = el("button", {type: "button", class: "us-key-b", dir: "rtl", "data-q465-keyb": "1", "aria-expanded": "false", text: "▸ מקרא קיצורים"});
        v.keyL = el("div", {class: "us-key-l", role: "list"});
        v.keyB.addEventListener("click", function (e) { e.stopPropagation(); TX.keyOpen = !keyOpen(v); txSave(); views.forEach(function (w, i) { var f = shownFr(w); if (f && f.sim) annotate(w, f); }); });
        ["click", "pointerdown", "pointermove", "wheel"].forEach(function (ev) { v.key.addEventListener(ev, function (e) { e.stopPropagation(); }); });
        v.key.appendChild(v.keyL); v.key.appendChild(v.keyB); v.wrap.appendChild(v.key);
      }
      var side = box.x >= 120;                                              // a black margin wide enough for the list (rows wrap below ~200 px)
      v.keySide = side; v.key.classList.toggle("side", side);
      v.key.hidden = false; v.keyL.hidden = !keyOpen(v);                   // before the labels are placed: they keep clear of the open list
      var st = v.key.style; st.left = st.top = st.bottom = st.width = st.maxHeight = "";
      if (side) { st.left = "6px"; st.top = Math.round(box.y + 8) + "px"; st.width = Math.round(Math.min(280, box.x - 12)) + "px"; st.maxHeight = Math.round(Math.max(80, box.h - 70)) + "px"; }
      else {
        var bot = ch - (box.y + box.h) + 8, wr = v.wrap.getBoundingClientRect();
        Array.prototype.forEach.call(document.querySelectorAll(".mm-badge, .mm-swap-btn"), function (e) {   // stand above the badge / swap button when they sit there
          if (!e.offsetParent) return; var q = e.getBoundingClientRect(); if (q.width < 2 || q.left - wr.left > box.x + 230 || q.right - wr.left < box.x) return;
          if (q.bottom - wr.top > box.y + box.h - 80 && q.top - wr.top < box.y + box.h + 4) bot = Math.max(bot, wr.bottom - q.top + 6);
        });
        if (fs.on && fs.bar) { var qf = fs.bar.getBoundingClientRect(); if (qf.height > 2) bot = Math.max(bot, wr.bottom - qf.top + 4); }   // Q479: above the full-screen bar (two rows on a phone)
        var kl = Math.max(6, box.x + 6); st.left = Math.round(kl) + "px"; st.bottom = Math.round(bot) + "px"; st.width = Math.round(Math.max(140, Math.min(300, cw - kl - 8))) + "px"; st.maxHeight = Math.round(Math.max(90, box.h * 0.55)) + "px";
      }
    }
    function keyOpen(v) { return TX.keyOpen == null ? !!v.keySide : !!TX.keyOpen; }
    function keyFill(v, box) {
      if (!v.key) return;
      var L = (v.lbl || []).concat((v.miss || []).map(function (s) { return {sid: s, text: abbrName(s), full: fullNameS(s) + " (no room on the image)", gen: genCode(s)}; }));
      if (keyHidden(v, box) || !L.length) { v.key.hidden = true; return; }
      var open = keyOpen(v), sig = L.map(function (l) { return l.text + "=" + l.full + (l.gen ? "*" : ""); }).join("|") + "|" + open;
      v.key.hidden = false; v.keyB.textContent = (open ? "▾ " : "▸ ") + "מקרא קיצורים (" + L.length + ")"; v.keyB.setAttribute("aria-expanded", String(open));
      v.keyL.hidden = !open;
      if (v.keySig === sig) return; v.keySig = sig;
      v.keyL.innerHTML = "";
      var seen = {}, anyGen = false;
      /* Q479: in a CINE every row keeps its line; a new name takes the line of one that left the image, else a new line at the end */
      var mk = (S.view === "single" && !S.ab ? sharedLm : v).lm;
      if (mk) {
        var by = {}, rows = mk.keys; L.forEach(function (l) { by[l.sid] = l; });
        for (var ki = 0; ki < rows.length; ki++) if (by[rows[ki]]) seen[rows[ki]] = 1;
        L.forEach(function (l) { if (seen[l.sid]) return; for (var j = 0; j < rows.length; j++) if (!by[rows[j]]) { rows[j] = l.sid; return; } rows.push(l.sid); });
        L = rows.map(function (s) { return by[s]; }); while (L.length && !L[L.length - 1]) L.pop(); seen = {};
      }
      L.forEach(function (l) {
        if (!l) { v.keyL.appendChild(el("div", {class: "us-key-r", "aria-hidden": "true", style: "visibility:hidden", text: "\u00a0"})); return; }
        var sk = isGap(l.sid) ? l.text + l.full : l.text; if (seen[sk]) return; seen[sk] = 1; anyGen = anyGen || l.gen;
        v.keyL.appendChild(el("div", {class: "us-key-r", role: "listitem", "data-q465-code": l.text, "data-q465-name": l.full}, [el("b", {class: l.gen ? "gen" : "", dir: "ltr", text: l.text}), el("span", {dir: "ltr", text: l.full})]));
      });
      if (anyGen) v.keyL.appendChild(el("div", {class: "us-key-n", dir: "rtl", text: "נטוי = קיצור שנוצר לפי כלל (מוסכמה שלנו), לא קיצור מקובל"}));
    }
    /* the saved PNG: in abbreviation mode the key (code = name) is written under the image, the picture grows by its lines */
    function pngWithKey(out, v, s) {
      var L = TX.mode === "abbr" && v && v.lbl ? v.lbl : []; if (!L.length) return out;
      var seen = {}, rows = L.filter(function (l) { if (seen[l.text]) return false; seen[l.text] = 1; return true; }), lh = Math.round(15 * s), pad = Math.round(8 * s);
      var o2 = document.createElement("canvas"); o2.width = out.width; o2.height = out.height + pad * 2 + lh * rows.length + (rows.some(function (l) { return l.gen; }) ? lh : 0);
      var c = o2.getContext("2d"); c.fillStyle = "#000"; c.fillRect(0, 0, o2.width, o2.height); c.drawImage(out, 0, 0);
      c.textBaseline = "middle"; c.textAlign = "left"; try { c.direction = "ltr"; } catch (e) {}
      rows.forEach(function (l, i) {
        var y = out.height + pad + lh * (i + 0.5);
        c.font = (l.gen ? "italic " : "") + "700 " + Math.round(12 * s) + "px system-ui,sans-serif"; c.fillStyle = "#ffd37a"; c.fillText(l.text, pad, y);
        var w = c.measureText(l.text).width; c.font = Math.round(12 * s) + "px system-ui,sans-serif"; c.fillStyle = "#e6edf5"; c.fillText("= " + l.full, pad + w + 6 * s, y);
      });
      if (rows.some(function (l) { return l.gen; })) { c.font = "italic " + Math.round(11 * s) + "px system-ui,sans-serif"; c.fillStyle = "#9fb0c2"; c.fillText("italic = generated by the page's rule (our convention), not an established abbreviation", pad, out.height + pad + lh * (rows.length + 0.5)); }
      return o2;
    }
    function keyRect(v) {                                                   // the key's box over the image (an obstacle for the labels); none in the margin
      if (!v.key || v.key.hidden) return null;                             // Q465: in the margin too, now that labels may stand there
      var q = v.key.getBoundingClientRect(), w = v.wrap.getBoundingClientRect(); if (q.width < 2) return null;
      return {x0: q.left - w.left, y0: q.top - w.top, x1: q.right - w.left, y1: q.bottom - w.top};
    }
    /* ---- pins ---- */
    function setPins(list, quiet) {
      var seen = {}; PINS = (list || []).filter(function (id) { if (typeof id !== "string" || seen[id]) return false; seen[id] = 1; return true; }).slice(0, 12);
      views.forEach(function (v, i) { if (frames[i] && frames[i].sim) annotate(v, frames[i]); });
      pinGeoKey = ""; if (S.open) updateOverlay(); syncTx();
      if (!quiet) { try { if (G.NMSKHistory && G.NMSKHistory.commit) G.NMSKHistory.commit(); } catch (e) {} }
    }
    function togglePin(sid) {
      var id = recId(sid); if (!id) return false;
      var on = PINS.indexOf(id) < 0; setPins(on ? PINS.concat([id]) : PINS.filter(function (x) { return x !== id; }));
      toastAll(on ? "📌 " + fullNameS(sid) + ": צבוע קבוע בכל מיקום, עד ביטול או איפוס" : "בוטל הצבע הקבוע: " + fullNameS(sid));
      return on;
    }
    try { if (G.NMSKHistory && G.NMSKHistory.register) G.NMSKHistory.register("us_pins", {get: function () { return PINS.length ? PINS.slice() : null; }, set: function (v) { setPins(v || [], true); }, reset: function () { setPins([], true); }}); } catch (eP) {}
    /* the pinned tissues in the 3-D view: their own triangles, tinted (drawn through what covers them, like the plane outline) */
    var pinGeoKey = "", pinGeos = [];
    function pinOverlay() {
      if (!geo || !PINS.length) return [];
      var key = PINS.join(",") + "|" + poseTerm(); if (key === pinGeoKey) return pinGeos;
      pinGeos = []; var g = new Geo(), P = geo.pos, I = geo.idx;
      PINS.forEach(function (id) {
        var s = sidOfId(id); if (s < 0) return;
        for (var t = geo.tStart[s]; t < geo.tStart[s + 1]; t++) {
          if (g.pos.length / 3 > 63000) { pinGeos.push(g); g = new Geo(); }
          var a = 3 * I[3 * t], b = 3 * I[3 * t + 1], c = 3 * I[3 * t + 2];
          g.tri([P[a], P[a + 1], P[a + 2]], [P[b], P[b + 1], P[b + 2]], [P[c], P[c + 1], P[c + 2]]);
        }
      });
      if (g.count()) pinGeos.push(g);
      pinGeoKey = key; return pinGeos;
    }
    /* the tap on the image: on a label -> pin / un-pin at once; elsewhere on a structure -> a small card (name, pin) */
    function txTap(v, e) {
      var r = v.wrap.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top, l = lblAt(v, x, y);
      /* Q465: with a mouse the hover tip already gives the full name, so a click on a label pins at once (Q440); a finger has no hover,
         so a tap on a label opens the structure's card -- its full name (the abbreviation's expansion) and the pin button -- instead of
         changing the image unasked */
      var touch = /^(touch|pen)$/.test(e.pointerType || v.lastPT || "");
      if (l && touch) { hidePop(v); showPop(v, l.sid, x, y); return true; }
      if (l) { togglePin(l.sid); return true; }
      if (fs.on) return false;
      try { var M = G.NMSKMeasure; if (M && M.ctl && M.ctl.state && M.ctl.state().tool) return false; } catch (eM) {}
      var h = hoverAt(v, e); if (!h || h.sid < 0 || h.sid >= 65534) { hidePop(v); return false; }
      showPop(v, h.sid, x, y, h); return true;
    }
    function hidePop(v) { if (v && v.pop) v.pop.hidden = true; }
    function showPop(v, sid, x, y, h) {
      if (!v.pop) {
        v.pop = el("div", {class: "us-pop", role: "dialog", "aria-label": "מבנה בתמונה", dir: "rtl"});
        v.pop.addEventListener("click", function (e) { e.stopPropagation(); }); v.pop.addEventListener("pointerdown", function (e) { e.stopPropagation(); });
        v.wrap.appendChild(v.pop);
      }
      var pinned = PINS.indexOf(recId(sid)) >= 0, g = grpKey(sid);
      v.pop.innerHTML = "";
      var ga = isGap(sid) && h && h.fr && h.ox != null ? gapAt(h.fr, h.ox, h.oy) : {kind: "none", sid: -1, mm: null};   // Q481
      v.pop.appendChild(el("b", {dir: "ltr", "data-q465-pop": "name", text: isGap(sid) ? (ga.kind === "rule" ? "≈ " + fullNameS(ga.sid) : fullNameS(sid)) : abbrName(sid) + " = " + fullNameS(sid)}));   // Q465: the code and its expansion
      if (isGap(sid)) {
        if (ga.kind === "rule") v.pop.appendChild(el("span", {class: "us-pop-k", "data-q481-rule": ga.mm.toFixed(1), text: "מבוסס כלל / המוסכמה שלנו: שויך לפי קרבה, " + ga.mm.toFixed(1) + " מ\"מ מהשריר (עד " + G.NMSKImaging.gapMm + " מ\"מ, במקום סגור בין מבנים). לא נמדד."}));
        v.pop.appendChild(el("span", {class: "us-pop-k", "data-q479-gap": "1", text: "פער במודל: אין כאן מבנה. הרקמה הרכה באה מסריקה של אדם אחר (Visible Human) שהותאמה לפי העצמות, וייתכן שאינה שייכת לגוף הזה."}));
        if (ga.kind === "skin") v.pop.appendChild(el("span", {class: "us-pop-k", "data-q481-skin": "1", text: "המקום נמצא בין השרירים של הגוף הזה לעור, ולכן לא שויך לשריר."}));
        if (ga.kind !== "rule" && ga.sid >= 0) v.pop.appendChild(el("span", {class: "us-pop-k", text: "השריר הקרוב ביותר בתמונה: \u2068" + fullNameS(ga.sid) + " " + ga.mm.toFixed(1) + " mm\u2069"}));
      }
      if (genCode(sid)) v.pop.appendChild(el("span", {class: "us-pop-k", text: "קיצור שנוצר לפי כלל (מוסכמה שלנו)"}));
      v.pop.appendChild(el("span", {class: "us-pop-k", text: (TCLS.filter(function (c) { return c[0] === g; })[0] || ["", ""])[1]}));
      var pb = el("button", {type: "button", "data-q440-pop": "pin", "aria-pressed": String(pinned), text: pinned ? "בטל צבע קבוע" : "📌 צבע קבוע לאורך כל המבנה"});
      pb.addEventListener("click", function (e) { e.stopPropagation(); togglePin(sid); hidePop(v); });
      var xb = el("button", {type: "button", class: "us-pop-x", "aria-label": "סגור", text: "✕"}); xb.addEventListener("click", function (e) { e.stopPropagation(); hidePop(v); });
      v.pop.appendChild(pb); v.pop.appendChild(xb); v.pop.hidden = false;
      var rw = v.wrap.getBoundingClientRect(), pw = Math.min(260, rw.width - 12);
      v.pop.style.width = pw + "px"; v.pop.style.left = Math.max(6, Math.min(rw.width - pw - 6, x - pw / 2)) + "px"; v.pop.style.maxHeight = Math.max(90, rw.height - 12) + "px"; v.pop.style.overflowY = "auto"; v.pop.style.zIndex = isGap(sid) ? "60" : "";
      v.pop.style.top = Math.max(6, Math.min(rw.height - Math.max(96, v.pop.offsetHeight + 6), y + 14)) + "px";   // Q481: inside the image at its real height
    }
    /* ---- the arterial pulse --------------------------------------------------------------------------------------------------
       waveform (relative diameter, 0 = end-diastole, 1 = peak systole) over one beat of 60/HR s: the systolic upstroke to the peak at
       1/3 of the ejection time, the fall to the dicrotic notch at the end of ejection (left-ventricular ejection time from the heart
       rate: Weissler 1968), a small dicrotic wave, then the diastolic run-off -- the diameter follows the pressure (Meinders & Hoeks
       2004). The shape between those times is OUR convention; the amplitude dD/D is per artery type (elastic 8 %, muscular 5 %, our
       convention inside the measured ranges cited on the info card). Veins: not pulsed. */
    var FEMALE = /female/i.test(String((document && document.title) || "") + " " + String((G.location && G.location.pathname) || ""));
    function lvetS(hr) { return Math.max(0.12, (FEMALE ? 418 - 1.6 * hr : 413 - 1.7 * hr) / 1000); }
    function pulseWave(ph, hr) {
      var T = 60 / hr, t = (((ph % 1) + 1) % 1) * T, ej = Math.min(lvetS(hr), 0.62 * T), tp = 0.33 * ej, tn = ej, td = Math.min(T - 0.02, tn + 0.12 * Math.min(1, T / 0.857));
      if (t < tp) return 0.5 - 0.5 * Math.cos(Math.PI * t / tp);
      if (t < tn) return 1 - 0.48 * Math.pow((t - tp) / (tn - tp), 1.3);
      if (t < td) return 0.52 + 0.07 * Math.sin(Math.PI * (t - tn) / (td - tn));
      return 0.52 * Math.pow(Math.max(0, 1 - (t - td) / (T - td)), 1.5);
    }
    var ELASTIC = /carotid|aorta|aortic|brachiocephalic|subclavian|common_iliac|pulmonary_trunk/i;
    function relDist(sid) { return ELASTIC.test(recId(sid)) ? 0.08 : 0.05; }
    function pulsePhase() { return (pulse.t * TX.hr / 60) % 1; }
    function pulseRunning() { return TX.pulse && !pulse.frozen && S.open; }
    function artRegions(fr) {                                                // the arteries in this image: signed distance + outward normal per region
      var q = frameTx(fr); if (!q) return [];
      if (q.art) return q.art;
      var out = [], Wo = q.Wo, Ho = q.Ho;
      q.list.forEach(function (it) {
        if (!isArtery(it.sid) || it.n < 6) return;
        var x0 = Wo, y0 = Ho, x1 = -1, y1 = -1, k;
        for (k = 0; k < q.os.length; k++) if (q.os[k] === it.sid) { var xx = k % Wo, yy = (k - xx) / Wo; if (xx < x0) x0 = xx; if (xx > x1) x1 = xx; if (yy < y0) y0 = yy; if (yy > y1) y1 = yy; }
        var Rm = Math.max(1, it.r), M = Math.max(3, Math.ceil(Rm)), pad = M + 3;
        x0 = Math.max(0, x0 - pad); y0 = Math.max(0, y0 - pad); x1 = Math.min(Wo - 1, x1 + pad); y1 = Math.min(Ho - 1, y1 + pad);
        var w = x1 - x0 + 1, h = y1 - y0 + 1, bin = new Int32Array(Wo * Ho);
        for (k = 0; k < q.os.length; k++) bin[k] = q.os[k] === it.sid ? 1 : 0;
        var dF = chamfer(bin, Wo, Ho, 0, 0, Wo, Ho, true), phi = new Float32Array(w * h), nx = new Float32Array(w * h), ny = new Float32Array(w * h), i, j;
        for (j = 0; j < h; j++) for (i = 0; i < w; i++) { var p = j * w + i; var gk = (y0 + j) * Wo + x0 + i; phi[p] = bin[gk] ? -(dF[gk] - 0.5) : Math.min(1e4, dF[gk] - 0.5); }
        for (j = 0; j < h; j++) for (i = 0; i < w; i++) {
          var pp = j * w + i, gx = phi[j * w + Math.min(w - 1, i + 1)] - phi[j * w + Math.max(0, i - 1)], gy = phi[Math.min(h - 1, j + 1) * w + i] - phi[Math.max(0, j - 1) * w + i], gl = Math.hypot(gx, gy) || 1;
          nx[pp] = gx / gl; ny[pp] = gy / gl;
        }
        out.push({sid: it.sid, id: recId(it.sid), x0: x0, y0: y0, w: w, h: h, phi: phi, nx: nx, ny: ny, R: Rm, M: M, rel: relDist(it.sid), D0mm: 2 * Rm * fr.plan.px, last: null});
      });
      q.art = out; return out;
    }
    function baseGray(fr) {
      var key = S.gain + "|" + S.dr;
      if (!fr.q440g || fr.q440gK !== key) { fr.q440g = LIB.toGray(fr.sim.db, US.global.display_ref_fraction, S.gain, S.dr); fr.q440gK = key; }
      return fr.q440g;
    }
    /* warp the drawn image of every artery to the diameter at the current phase: p takes the grey of p - n * disp(p), disp = delta at
       the wall, fading to 0 at the centre line and over one radius outside (the neighbouring tissue moves with the wall) */
    function pulseWarp(v, fr) {
      if (v && v.fr && v.fr.sim && v.fr !== fr) fr = v.fr;               // Q465: warp the image the view shows, never the previous pass's
      if (!v || !fr || !fr.sim || !v.imgData) return;
      var regs = TX.pulse ? artRegions(fr) : [];
      if (!regs.length) return;
      var gray = baseGray(fr), d = v.imgData.data, Wo = fr.sim.Wo, wv = pulseWave(pulsePhase(), TX.hr);
      regs.forEach(function (R) {
        var delta = R.rel * R.R * wv, w = R.w, h = R.h, i, j, lum = 0;        // R.R = the lumen half-width at end-diastole (px): dD/2 = rel * R
        for (j = 0; j < h; j++) for (i = 0; i < w; i++) {
          var p = j * w + i, ph = R.phi[p], f = ph < 0 ? Math.max(0, Math.min(1, 1 + ph / R.R)) : Math.max(0, 1 - ph / R.M), dsp = delta * f;
          var sx = i - R.nx[p] * dsp, sy = j - R.ny[p] * dsp, ix = Math.floor(sx), iy = Math.floor(sy), fx = sx - ix, fy = sy - iy;
          ix = Math.max(0, Math.min(w - 2, ix)); iy = Math.max(0, Math.min(h - 2, iy));
          var X0 = R.x0 + ix, Y0 = R.y0 + iy, g00 = gray[Y0 * Wo + X0], g10 = gray[Y0 * Wo + X0 + 1], g01 = gray[(Y0 + 1) * Wo + X0], g11 = gray[(Y0 + 1) * Wo + X0 + 1];
          var g = (g00 * (1 - fx) + g10 * fx) * (1 - fy) + (g01 * (1 - fx) + g11 * fx) * fy, o = ((R.y0 + j) * Wo + R.x0 + i) * 4;
          d[o] = d[o + 1] = d[o + 2] = g;
          var sp = R.phi[iy * w + ix] * (1 - fx) * (1 - fy) + R.phi[iy * w + ix + 1] * fx * (1 - fy) + R.phi[(iy + 1) * w + ix] * (1 - fx) * fy + R.phi[(iy + 1) * w + ix + 1] * fx * fy;
          if (sp <= 0) lum++;
        }
        R.last = {wave: wv, deltaPx: delta, lumenPx: lum, at: Date.now()};
        v.ctx.putImageData(v.imgData, 0, 0, R.x0, R.y0, w, h);
      });
    }
    function pulseTick() {
      clearTimeout(pulse.timer); pulse.timer = 0;
      if (!TX.pulse || !S.open) { pulse.last = 0; return; }
      var now = Date.now();
      if (pulseRunning()) { if (pulse.last) pulse.t += Math.min(0.25, (now - pulse.last) / 1000); pulse.last = now;
        views.forEach(function (v, i) { if (frames[i] && v.wrap.style.display !== "none") pulseWarp(v, frames[i]); }); }
      else pulse.last = 0;
      drawPulseChips();
      pulse.timer = setTimeout(pulseTick, 50);
    }
    function pulseKick() { if (TX.pulse && S.open && !pulse.timer) pulse.timer = setTimeout(pulseTick, 0); drawPulseChips(); }
    function setPulse(on, hr) {
      if (hr != null) TX.hr = Math.max(40, Math.min(160, Math.round(+hr)));
      if (on != null) { TX.pulse = !!on; if (TX.pulse) pulse.frozen = false; }
      txSave();
      if (!TX.pulse) { repaintAll(); } pulseKick(); syncTx();
    }
    /* the heart-rate chip with one beat of the trace and the moving phase dot, top right of every image */
    function pcTop(b) { return fs.on ? 22 : b.h > 150 ? 70 : 16; }          // under the image's header lines (left), where no mode control sits
    function placePc(v) {                                                    // the pulse chip: inside the visible image, clear of the scale and of the mode's own chips
      if (!v.pc || !v.vbox) return; var b = v.vbox; v.pc.style.right = "auto"; v.pc.style.left = Math.round(b.x + 6) + "px"; v.pc.style.top = Math.round(b.y + pcTop(b)) + "px";
    }
    function drawPulseChips() {
      views.forEach(function (v, i) {
        var fr = frames[i], has = TX.pulse && fr && fr.sim && artRegions(fr).length > 0, show = TX.pulse && fr && fr.sim;
        if (!v.pc) { if (!show) return; v.pc = el("canvas", {class: "us-pc", width: "220", height: "64", title: "סימולציית דופק עורקי (לא מדידה)", "aria-hidden": "true"}); v.wrap.appendChild(v.pc); }
        v.pc.style.display = show ? "" : "none"; if (!show) return; placePc(v);
        var c = v.pc.getContext("2d"), W = 220, H = 64; c.clearRect(0, 0, W, H); c.fillStyle = "rgba(8,12,18,.78)"; c.fillRect(0, 0, W, H);
        c.strokeStyle = "rgba(255,90,90,.55)"; c.lineWidth = 2; c.beginPath();
        for (var k = 0; k <= 60; k++) { var x = 8 + k / 60 * 120, y = 52 - pulseWave(k / 60, TX.hr) * 36; if (k) c.lineTo(x, y); else c.moveTo(x, y); } c.stroke();
        var ph = pulsePhase(); c.fillStyle = pulse.frozen ? "#9fb0c2" : "#ff5a5a"; c.beginPath(); c.arc(8 + ph * 120, 52 - pulseWave(ph, TX.hr) * 36, 4.5, 0, 6.2832); c.fill();
        c.fillStyle = "#fff"; c.font = "700 22px system-ui,sans-serif"; c.textAlign = "left"; c.textBaseline = "middle"; c.fillText("♥ " + TX.hr, 136, 22);
        c.font = "600 15px system-ui,sans-serif"; c.fillStyle = has ? "#ffb3b3" : "#9fb0c2"; c.fillText(pulse.frozen ? "❚❚ קפוא" : has ? "סימולציה" : "אין עורק", 136, 47);
      });
    }
    /* ---- the controls: one sheet built for the scan menu, the full-screen sheet and the panel; every copy stays in sync ---- */
    function setLblMode(m) { if (!/^(none|abbr|full)$/.test(m)) return; TX.mode = m; txSave(); views.forEach(function (v, i) { if (frames[i]) annotate(v, frames[i]); }); syncTx(); }
    /* ---- Q479 (owner, 2026-12-23): where the text goes. "in" = over the image (as before); "out" = the parameter lines in a band above the
       image and the structure names in two columns beside it, joined to their structures by leader lines (the image gives up that room; a
       tile too small for it keeps its text inside); "hide" = no parameter lines, names or key. In every state the image keeps the depth
       scale, the orientation letters and the "simulated" watermark: they belong to reading the image honestly (our convention). ---- */
    function setPlace(p) { if (!/^(in|out|hide)$/.test(p)) return; TX.place = p; txSave(); syncPlace(); views.forEach(function (v, i) { v.lm = null; sharedLm.lm = null; if (frames[i]) annotate(v, frames[i]); if (v.z && v.z.zoomed()) zoomSched(v); }); syncTx(); }
    function syncPlace() { document.body.classList.toggle("us-tx-off", TX.place !== "in"); }
    function cyclePlace() { var o = PLACES.map(function (x) { return x[0]; }); setPlace(o[(o.indexOf(TX.place) + 1) % 3]); }
    function setFont(px) { TX.font = Math.max(9, Math.min(22, Math.round(+px))); txSave(); views.forEach(function (v, i) { if (frames[i]) annotate(v, frames[i]); }); syncTx(); }
    function setCls(k, st) { if (!(k in TX.cls) || !/^(show|tint|dim|outline)$/.test(st)) return; TX.cls[k] = st; txSave(); views.forEach(function (v, i) { if (frames[i]) annotate(v, frames[i]); }); syncTx(); }
    function tissueSheet(o) {
      o = o || {};
      function b(text, attr, fn, title) { var x = el("button", Object.assign({type: "button", text: text, title: title || "", "aria-pressed": "false"}, attr)); x.addEventListener("click", function (e) { e.stopPropagation(); fn(); }); return x; }
      var parts = [];
      if (o.labels !== false) {
        parts.push(el("div", {class: "tx-row"}, [el("label", {text: "תוויות בתמונה"})].concat(LBL_MODES.map(function (m) { return b(m[1], {"data-q440-lm": m[0]}, function () { setLblMode(m[0]); }, m[0] === "abbr" ? "קיצור; השם המלא מופיע בריחוף / בנגיעה" : ""); }))));
        parts.push(el("div", {class: "tx-row"}, [el("label", {text: "מיקום הטקסט"})].concat(PLACES.map(function (m) { return b(m[1], {"data-q479-pl": m[0]}, function () { setPlace(m[0]); }, m[0] === "out" ? "שורות הנתונים מעל התמונה, שמות המבנים בצדדים עם קו מוביל" : m[0] === "hide" ? "ללא שורות נתונים, שמות ומקרא; סולם העומק, אותיות הכיוון וסימון הסימולציה נשארים" : ""); }))));
        var rng = el("input", {type: "range", min: "9", max: "22", step: "1", "data-q440-fr": "1", "aria-label": "גודל גופן התוויות"});
        rng.addEventListener("input", function () { setFont(+rng.value); }); rng.addEventListener("click", function (e) { e.stopPropagation(); });
        parts.push(el("div", {class: "tx-row"}, [el("label", {text: "גודל גופן"}), b("A−", {"data-q440-fs": "-1", "aria-label": "גופן קטן יותר"}, function () { setFont(TX.font - 1); }), rng,
          b("A+", {"data-q440-fs": "1", "aria-label": "גופן גדול יותר"}, function () { setFont(TX.font + 1); }), el("output", {"data-q440-fo": "1"})]));
      }
      if (o.classes !== false) {
        parts.push(el("div", {class: "tx-sub", text: "תצוגה לפי רקמה (רגיל / צבע / עמום / קו מתאר = ריק בפנים, לא נוזל)"}));
        TCLS.forEach(function (c) {
          parts.push(el("div", {class: "tx-row tx-cls", "data-q440-row": c[0]}, [el("span", {class: "tx-sw", style: "background:" + c[2]}), el("span", {class: "tx-nm", text: c[1]})]
            .concat(TX_ST.map(function (s) { return b(s[1], {"data-q440-cls": c[0], "data-st": s[0]}, function () { setCls(c[0], s[0]); }); }))));
        });
      }
      if (o.pins !== false) {
        parts.push(el("div", {class: "tx-sub", text: "📌 צבע קבוע למבנה (נשאר בכל מיקום, גם בתלת-ממד, עד ביטול / איפוס)"}));
        var sel = el("select", {"data-q440-pinsel": "1", "aria-label": "מבנה בתמונה לצביעה קבועה"});
        var q = el("input", {type: "search", "data-q440-pinq": "1", placeholder: "חיפוש מבנה: שם או קיצור…", title: "הצד שעליו המתמר מופיע ראשון (לפי כלל, מוסכמה שלנו)", "aria-label": "חיפוש מבנה לצביעה קבועה, לפי שם או קיצור"}), res = el("div", {class: "tx-res", "data-q440-pinres": "1"});
        q.addEventListener("input", function () {
          res.innerHTML = ""; var t = q.value.trim().toLowerCase(); if (t.length < 2 || !geo) return;
          var all = []; for (var i = 0; i < geo.n; i++) all.push({id: recId(i), name: geo.names[i], sid: i});
          rankStructs(all, t).slice(0, 8).forEach(function (h) { var s = h.sid;   // Q479
            res.appendChild(b("📌 " + abbrName(s) + " · " + fullNameS(s), {"data-q440-pinadd": recId(s), dir: "ltr"}, function () { if (PINS.indexOf(recId(s)) < 0) togglePin(s); q.value = ""; res.innerHTML = ""; })); });
          if (!res.firstChild) res.appendChild(el("span", {class: "tx-none", text: "אין התאמה."}));
        });
        q.addEventListener("click", function (e) { e.stopPropagation(); }); sel.addEventListener("click", function (e) { e.stopPropagation(); });
        parts.push(el("div", {class: "tx-row"}, [sel, b("📌 צבע", {"data-q440-pinbtn": "1"}, function () { var s = +sel.value; if (s >= 0 && PINS.indexOf(recId(s)) < 0) togglePin(s); })]));
        parts.push(el("div", {class: "tx-row"}, [q])); parts.push(res);
        parts.push(el("div", {class: "tx-row tx-pins", "data-q440-pins": "1"}));
      }
      if (o.pulse !== false) {
        parts.push(el("div", {class: "tx-sub", text: "דופק עורקי (סימולציה)"}));
        var hr = el("input", {type: "range", min: "40", max: "160", step: "1", "data-q440-hr": "1", "aria-label": "קצב לב"});
        hr.addEventListener("input", function () { setPulse(null, +hr.value); }); hr.addEventListener("click", function (e) { e.stopPropagation(); });
        parts.push(el("div", {class: "tx-row"}, [b("דופק: כבוי", {"data-q440-pulse": "1"}, function () { setPulse(!TX.pulse); }, "העורקים בתמונה פועמים (קוטר הלומן והדופן); הוורידים לא. נעצר עם עצירת ה-CINE."), el("label", {text: "קצב"}), hr, el("output", {"data-q440-hro": "1"})]));
        var src = el("details", {class: "tx-src"}, [el("summary", {text: "מה מבוסס מקורות ומה מוסכמה שלנו"})].concat(PULSE_NOTES.map(function (t) { return el("p", {text: t}); })));
        src.addEventListener("click", function (e) { e.stopPropagation(); });
        parts.push(src);
      }
      var box = el("div", {class: "us-tx", dir: "rtl", "data-q440-sheet": o.where || ""}, parts);
      txSheets.push(box); syncTx(); return box;
    }
    function syncTx() {
      syncPlace();
      var inImg = [], fr = frames[S.sel] || frames[0], q = fr ? frameTx(fr) : null;
      if (q) inImg = q.list.slice(0, 40).map(function (it) { return it.sid; }).sort(function (a, b2) { return fullName(a) < fullName(b2) ? -1 : 1; });
      txSheets.forEach(function (box) {
        var A = function (s, f) { Array.prototype.forEach.call(box.querySelectorAll(s), f); };
        A("[data-q440-lm]", function (x) { x.setAttribute("aria-pressed", String(x.getAttribute("data-q440-lm") === TX.mode)); });
        A("[data-q479-pl]", function (x) { x.setAttribute("aria-pressed", String(x.getAttribute("data-q479-pl") === TX.place)); });
        A("[data-q440-fr]", function (x) { x.value = String(TX.font); }); A("[data-q440-fo]", function (x) { x.textContent = TX.font + " px"; });
        A("[data-q440-cls]", function (x) { x.setAttribute("aria-pressed", String(TX.cls[x.getAttribute("data-q440-cls")] === x.getAttribute("data-st"))); });
        A("[data-q440-pulse]", function (x) { x.setAttribute("aria-pressed", String(TX.pulse)); x.textContent = TX.pulse ? (pulse.frozen ? "דופק: קפוא (CINE בעצירה)" : "דופק: פועל") : "דופק: כבוי"; });
        A("[data-q440-hr]", function (x) { x.value = String(TX.hr); }); A("[data-q440-hro]", function (x) { x.textContent = TX.hr + " לדקה"; });
        A("[data-q440-pinsel]", function (x) {
          var key = inImg.join(","); if (x.getAttribute("data-k") === key) return; x.setAttribute("data-k", key); x.innerHTML = "";
          x.appendChild(el("option", {value: "-1", text: inImg.length ? "מבנה בתמונה…" : "אין עדיין תמונה"}));
          inImg.forEach(function (s) { x.appendChild(el("option", {value: String(s), text: fullName(s)})); });
        });
        A("[data-q440-pins]", function (x) {
          var pk = PINS.join(",") + "|" + (geo ? 1 : 0); if (x.getAttribute("data-k") === pk) return; x.setAttribute("data-k", pk);   // rebuilt only when the set changed (a press on a chip is never lost to a rebuild)
          x.innerHTML = "";
          if (!PINS.length) { x.appendChild(el("span", {class: "tx-none", text: "אין מבנה צבוע קבוע. נגיעה על מבנה בתמונה (או על תווית) צובעת אותו."})); return; }
          PINS.forEach(function (id) { var s = sidOfId(id), c = el("button", {type: "button", class: "tx-pin", "data-q440-unpin": id, title: "ביטול הצבע הקבוע", text: "📌 " + (s >= 0 ? fullName(s) : id) + " ✕"}); c.addEventListener("click", function (e) { e.stopPropagation(); setPins(PINS.filter(function (z) { return z !== id; })); }); x.appendChild(c); });
          var all = el("button", {type: "button", class: "tx-pin", "data-q440-unpin": "*", text: "נקה הכל"}); all.addEventListener("click", function (e) { e.stopPropagation(); setPins([]); }); x.appendChild(all);
        });
      });
      Array.prototype.forEach.call(document.querySelectorAll("[data-q479-cyc]"), function (x) { x.textContent = "טקסט: " + {"in": "על התמונה", out: "בחוץ", hide: "מוסתר"}[TX.place]; });
      if (fs.lm) { fs.lm.textContent = "Aa: " + (LBL_MODES.filter(function (m) { return m[0] === TX.mode; })[0] || ["", ""])[1]; fs.lm.setAttribute("data-mode", TX.mode); }
    }
    var PULSE_NOTES = [
      "סימולציה, לא מדידה: העורקים מזוהים לפי סיווג הרקמות של האטלס עצמו (blood_artery וטבלת הקוטר של הדף); ורידים אינם פועמים כאן (פעימה ורידית / נשימתית לא מודלה).",
      "תזמון מבוסס מקורות: זמן הפליטה מהחדר השמאלי לפי קצב הלב: 413 − 1.7·HR ms בגברים, 418 − 1.6·HR ms בנשים (Weissler, Harris, Schoenfeld, Circulation 1968;37:149, PMID 5640345 – המשוואה מזכרון הטקסט המלא; התקציר אינו זמין). הגומה הדיקרוטית בסוף הפליטה. צורת הקוטר עוקבת אחרי צורת הלחץ (Meinders & Hoeks, Ultrasound Med Biol 2004;30:147, PMID 14998666).",
      "מוסכמה שלנו: צורת הגל בין הזמנים האלה (עלייה סינוסית עד שיא ב-⅓ מזמן הפליטה, ירידה לגומה, גל דיקרוטי קטן, דעיכה דיאסטולית); שינוי קוטר בסיסטולה 8% בעורקים אלסטיים (קרוטיד, אאורטה, תת-בריחי, איליאק משותף) ו-5% בעורקים שריריים.",
      "הטווחים שמהם נבחרו הערכים נמדדו ב-echo tracking: ΔD/D בקרוטיד המשותף, ירד עם הגיל ונמוך יותר בנשים (Reneman 1986, PMID 3523921; Van Merode 1988, PMID 3059646); ΔD/D בקרוטיד, בפמורלי ובברכיאלי (Kool 1994, PMID 8025904); ΔD/D % לאורך ההתפצלות הקרוטידית והפמורלית (Van Merode 1996, PMID 8603126). המספרים עצמם (כ-6–12% בקרוטיד של מבוגרים צעירים, כ-3–7% בעורקים שריריים) לקוחים מזכרון הטקסטים המלאים ואינם מופיעים בתקצירים – לא מאומתים.",
      "התמונה: הדופן של כל עורק בתמונה זזה כלפי חוץ ב-ΔD/2 כפול צורת הגל, והרקמה הסמוכה זזה איתה ודועכת לאפס במרחק רדיוס אחד; ערכי ההד המחושבים לא משתנים. דופלר / זרימה: אינם חלק ממודל התמונה (ראו 'לא מודל' בכרטיס המידע) ולכן לא מוצגים.",
      "השעון: אותו שעון קיר של ה-CINE; עצירת ה-CINE מקפיאה את הדופק בשלב שבו עמד, הפעלה ממשיכה."];

    /* ---------- info panel ---------- */
    function renderInfo() {
      var box = ui.info; if (!box) return; box.innerHTML = "";
      if (!US) { box.appendChild(el("p", {text: loadErr ? "Acoustic table not loaded: " + loadErr : "Loading acoustic table ..."})); return; }
      box.appendChild(el("h3", {text: "What you are looking at"}));
      box.appendChild(el("p", {html: "<b>A simulation computed from this viewer's segmented anatomical meshes – not an ultrasound.</b> The image plane of the virtual probe is intersected with every mesh (the Imaging mode's kernel); each pixel gets a tissue class, and a B-mode image is built along straight beam lines from the acoustic table below. It teaches where structures lie and how the probe movements (tilt, rock, fan, sweep) change the view; it must never be used to judge a patient or a scan."}));
      var how = ["Lines between structures (rule-based, Q383): wherever a beam passes from one muscle, nerve or vessel mesh into another structure, a thin bright echo stands for its connective-tissue sheath (epimysium, epineurium, vessel wall) – brightest where the beam meets the boundary square, fading where the boundary runs along the beam. The boundary is the mesh's own; the sheath's strength comes from the table's collagen impedance. Muscle septa and fat lobules are synthetic textures: the fibre direction and pennation are documented, the position of each single line is not.",
        "Per beam line: at every change of tissue class the reflected fraction is R = ((Z2 − Z1)/(Z2 + Z1))² times an angle factor exp(−θ²/2σ²) (θ = angle between the beam and the interface normal estimated from the smoothed impedance field; a diffuse floor for rough interfaces) and the transmitted intensity is multiplied by (1 − R).",
        "Inside a class: attenuation α f L (dB, α in dB/cm/MHz) and class backscatter (liver = 0 dB; relative echogenicity is qualitative) times two-way transmission; time-gain compensation assumes a nominal " + US.global.tgc_alpha_ref_db_cm_mhz + " dB/cm/MHz, so fluid (low attenuation) shows posterior enhancement and bone / lung / air show shadows – no separate switches.",
        "Resolution: axial ~ 1.25 wavelengths; lateral = that of an array (dynamic receive focus: 1.2 λ × F-number at every depth, never finer than 2.5 λ + 0.2 mm; the transmit focus matters little). Frequency 1–18 MHz in whole-MHz steps (−/+): it changes attenuation, wavelength (1.54 mm at 1 MHz, 0.086 mm at 18 MHz) and therefore both. Each probe shows a typical band as a hint, not a limit (linear 4–18, convex 1–6, sector 1–5 MHz; sources in the table file); outside it a short note appears. The gain follows the tissue with depth (a convention: what an examiner sets on the TGC sliders), up to 90 dB of round-trip loss; past that the far field darkens at high frequency – that is the physics, not a bug. Detail finer than the image raster cannot be shown: the axial speckle grain is held at two sample steps once 1.4 λ is shorter than that.",
        "Geometry: linear = parallel lines; convex = fan from a centre 60 mm behind the face; sector = fan from the footprint (90°). The beam axis is the smoothed skin normal (area-weighted over 15 mm); the probe is seated on the skin at its centre; air between the face and the skin is coupling gel up to 12 mm.",
        "Orientation: the marker is on the screen LEFT (and the dot on the probe). Longitudinal: marker cranial (screen left = cranial). Transverse: marker to the patient's right (screen left = patient right, the CT convention). Depth scale in cm on the right edge, footprint at the top.",
        "Tilt = the probe handle leans by the stated angle (rigid rotation about the contact point). 'Away / toward marker' = rocking inside the image plane; 'heel / toe' = fanning (the plane swings sideways). Which heel/toe side faces the examiner depends on where the examiner stands.",
        "Sweep: parallel planes, frame k at k × step along the plane normal (perpendicular to the image plane); 'follow organ' rotates the probe about the skin normal so that this direction lies as close as possible to the PCA long axis of the chosen structure.",
        "Cine: 'step' plays back the already-computed set of frames (the 9 tilt directions / n sweep planes) in place, as a movie. 'continuous' instead genuinely RE-SLICES a new frame at every displayed position as it slides (sweep) or fans (star tilt direction) smoothly through the range -- a real re-slice of the meshes each time, not an interpolation between the step frames -- at a reduced resolution so it keeps up in real time; the fps selector sets the target sweep/fan speed, and the readout next to it shows the actually achieved re-slice rate on this device, which can fall behind the target on a slow machine (shown honestly, not hidden).",
        "CINE motion types (continuous re-slicing as above): 'long' slides the probe along the body part -- on a limb the axis and length of the nearest long bone (its own PCA axis and extent), on the trunk the cranio-caudal axis -- re-seated on the real skin at every sample; 'circ' goes round the part at the probe's level (rays from the section centre to the part's own skin); 'rot' turns the probe 180° about its own axis; 'tilt' fans it heel <-> toe by ± the Tilt angle; 'track' follows a chosen structure along its centreline (per-5-mm-slice centroids of its own mesh along its principal axis -- a course that doubles back on that axis is not represented), the probe on the skin straight above it. The face stays at 90° to the smoothed skin normal throughout. One way or back and forth, optionally looped; the full-screen view shows the part in 3-D beside the image, with the scan direction as an arrow.",
        "Muscle fibres: inside a muscle the perimysium texture now follows the LOCAL fibre direction -- the mesh's own long axis tilted by the cited pennation angle (unipennate: toward the thickness axis; bipennate: converging on a central sheet; multipennate: alternating between sheets), so a longitudinal plane shows the pennation pattern and a transverse plane cross-cut fascicles, live during CINE. Documented septa / aponeuroses are hyperechoic sheets. Layout inside the mesh is rule-based; see 'Muscle fibres and septa' below.",
        "Model artefacts handled: an air band thinner than " + US.global.air_pocket_fill_mm + " mm along a beam that tissue follows again is treated as fat (the Z pages' skin is a set of overlapping patches; the slice kernel then labels gaps between skin layers as air); thin fascia / septa meshes are drawn one pixel wide and can show as bright lines with a stair-step on oblique planes.",
        "Synthetic parts: speckle (seeded value noise with Rayleigh statistics, attached to the sweep volume), muscle septa / tendon fibril textures, optional system noise: all labelled on the image and switchable off. Not modelled: " + US.artefacts.not_modelled.join("; ") + "."];
      var ul = el("ul"); how.forEach(function (t) { ul.appendChild(el("li", {text: t})); }); box.appendChild(ul);
      box.appendChild(el("h3", {text: "Labels, tissue display, pinned tissues, arterial pulse (Q440) -- what is measured, what is our convention"}));
      var ulQ = el("ul"); [
        "Labels: the structure of every image pixel is the one the hover readout reads (this page's own meshes); the abbreviation is the page's abbreviation table (generated where it has none); a label sits inside its structure when it fits, else beside it with a leader line; labels never overlap each other, the header, the depth scale or the badge (those that do not fit are left out).",
        "Q465 abbreviation key: in abbreviation mode a key beside the image (or behind the 'מקרא קיצורים' button when there is no room) lists code = name for every label drawn; a code in italics was GENERATED by the page's rule (initials / first letters, our convention, as in the page's own abbreviation legend), the others are established abbreviations; the side (R / L) is part of the name as it is of the code. Labels keep clear of the orientation letters, the chips over the image and the key, and never cover another label's anchor dot. Mouse: the hover tip names the structure and a click on a label pins it; touch: a tap on a label opens its card (code = name, pin button).",
        "Tissue display: the groups follow the imaging tissue class of each structure (vessels: the page's calibre table, artery / vein); 'colour' and 'dim' are drawn OVER the computed image, the echo values are unchanged. 'Outline' (Q471) keeps each structure's own edge pixels and paints its interior black over the image: an empty interior, NOT an anechoic fluid or a lumen. Pinned tissues (magenta) stay coloured in every later image and in the 3-D view until un-pinned or reset (they are part of Undo / Redo / Reset and of the memory library).",
        "Pulse -- cited: left-ventricular ejection time from heart rate, LVET = 413 - 1.7 HR ms (men), 418 - 1.6 HR ms (women) (Weissler AM, Harris WS, Schoenfeld CD. Systolic time intervals in heart failure in man. Circulation 1968;37:149-59, PMID 5640345, doi:10.1161/01.cir.37.2.149 -- the regression is recalled from the full text; the abstract is not available); the dicrotic notch at the end of ejection; the diameter waveform follows the pressure waveform (Meinders JM, Hoeks AP. Ultrasound Med Biol 2004;30:147-54, PMID 14998666, doi:10.1016/j.ultrasmedbio.2003.10.014).",
        "Pulse -- measured ranges behind our values: systolic relative diameter change dD/D of the common carotid measured by wall tracking, lower with age and in women (Reneman RS et al. Ultrasound Med Biol 1986;12:465-71, PMID 3523921; Van Merode T et al. Ultrasound Med Biol 1988;14:571-4, PMID 3059646); dD/D in the elastic carotid and the muscular femoral and brachial arteries (Kool MJ et al. Cardiovasc Res 1994;28:610-4, PMID 8025904); peak dD/D % along the carotid and femoral bifurcations (Van Merode T et al. J Vasc Res 1996;33:47-52, PMID 8603126). The figures (about 6-12 % carotid in young adults, about 3-7 % muscular arteries) are recalled from the full texts, not stated in the abstracts: UNVERIFIED.",
        "Pulse -- our convention: dD/D = 8 % for elastic arteries (carotid, aorta, brachiocephalic, subclavian, common iliac), 5 % for all other arteries; the waveform shape between the cited times (sinusoidal upstroke to a peak at 1/3 of ejection, fall to 0.52 at the notch, a 0.07 dicrotic wave, a power-law diastolic run-off); the wall moves out by dD/2, the tissue next to it follows and fades to 0 over one radius. Veins are not pulsed (venous / respiratory pulsation not modelled). No Doppler / flow: the image model has none.",
        "Text place (Q479), our convention: over the image / outside it (the parameter lines above, the names in two columns joined by leader lines; the image gives up that room) / hidden. The depth scale, the orientation letters and the 'simulated' watermark always stay on the image.",
        "Names during a CINE (Q479), rule-based, our convention: a name keeps its place on the screen and only its leader line follows the structure; it moves only when the structure is farther away than 30 % of the image's width (90-180 px, + the structure's own half-width), by at most " + LBL_STEP + " px per image; outside the image the columns do not move at all while the structure is in the image. A name is therefore not a measurement of where the structure lies: the dot at the end of its line is.",
        "Search (Q479), rule-based, our convention: names and the page's abbreviations; whole abbreviation, then its beginning, then names; within each, the side the probe is on (the side of most of the sided tissue in the image; else the body half under the probe) and midline structures before the other side, then the nearer to the probe.",
        "Moving the probe during a CINE (Q479), our convention: while it is held the run waits and the image is the plane under the finger; on release a sliding run is recomputed from the new seat and goes on from the nearest point of its path in the same direction; a turn or tilt from the pad is added to the plane of the path.",
        "\"No mesh\" (Q479, Q481): soft tissue (not fat) that no structure of this page covers. It comes from the scan of another person (Visible Human), carried onto this body by its bones (Q295), so it need not belong to this body; most of it in the limbs lies between this body's muscles and its skin. It is drawn as generic soft tissue. A tap says \"≈ muscle\" only as a rule-based assignment, our convention: the nearest muscle in the image, at most 4 mm away, where the place is enclosed between structures. Test of the rule: with this page's muscles thinned by 2 / 4 mm it names the removed tissue correctly in 94 / 97 %; whether the tissue belongs to a muscle at all is not tested by that. The scan's own muscle names are not used: carried over, they agree with this page inside its own muscles in only 45-48 %.",
        "Freeze and step (Q479), our convention: pause freezes the image shown; the arrows (❙◀ ▶❙ beside play, the Left / Right keys) go back and forward through the positions the CINE has played, each re-sliced there; past either end the run goes on in steps of its own usual size. An arrow while it plays freezes it.",
        "Clock: the CINE's wall clock; pausing a playing CINE freezes the pulse at its phase, playing releases it. Heart rate 40-160 / min, default 70."
      ].forEach(function (t) { ulQ.appendChild(el("li", {text: t})); }); box.appendChild(ulQ);
      box.appendChild(el("h3", {text: "Honest limits"}));
      var ul2 = el("ul"); US.honesty.forEach(function (t) { ul2.appendChild(el("li", {text: t})); }); box.appendChild(ul2);
      if (US.architecture) {                                                 // Q289: fibre direction + documented septa
        var AR = US.architecture;
        box.appendChild(el("h3", {text: "Muscle fibres and septa -- RULE-BASED layout, cited angles"}));
        var ul3 = el("ul"); AR.honesty.forEach(function (t) { ul3.appendChild(el("li", {text: t})); });
        Object.keys(AR.muscles).filter(function (k) { return AR.muscles[k].septa && AR.muscles[k].septa.length; }).forEach(function (k) {
          AR.muscles[k].septa.forEach(function (sp) { ul3.appendChild(el("li", {text: k.replace(/_/g, " ") + ": " + sp.name + " -- " + sp.rule + " [" + sp.refs.map(function (r) { var x = AR.references[r]; return x ? x.cite + " PMID " + x.pmid + " doi:" + x.doi : r; }).join("; ") + "]"})); });
        });
        ul3.appendChild(el("li", {text: Object.keys(AR.muscles).length + " muscles carry a cited pennation (the per-muscle source line is shown with the hover readout); every other muscle shows its generic line of action."}));
        box.appendChild(ul3);
      }
      box.appendChild(el("h3", {text: "Acoustic table (" + Object.keys(US.classes).length + " classes) – colour: green verified in an abstract, yellow owner-supplied, orange recalled / UNVERIFIED, blue derived, purple assumption"}));
      var tb = el("table"); tb.appendChild(el("tr", {html: "<th>class</th><th>Z MRayl</th><th>c m/s</th><th>α dB/cm/MHz</th><th>echo dB re liver</th><th>status</th><th>sources / note</th>"}));
      Object.keys(US.classes).forEach(function (k) {
        var c = US.classes[k], srcs = (c.src || []).map(function (s) { var rf = US.references[s]; return rf ? (rf.pmid ? "PMID " + rf.pmid : s) : s; }).join(", ");
        tb.appendChild(el("tr", {html: "<td>" + k + "</td><td>" + c.z + "</td><td>" + c.c + "</td><td>" + c.alpha + "</td><td>" + c.bs_db + "</td><td class='st-" + c.status + "'>" + c.status + "</td><td>" + srcs + (c.note ? " – " + c.note : "") + "</td>"}));
      });
      box.appendChild(tb);
      box.appendChild(el("h3", {text: "References"}));
      var ol = el("ul"); Object.keys(US.references).forEach(function (k) { var r = US.references[k]; ol.appendChild(el("li", {text: r.cite + (r.pmid ? " [PMID " + r.pmid + "]" : " [not in PubMed]") + " – " + r.used_for})); }); box.appendChild(ol);
      box.appendChild(el("p", {text: "The structure → tissue-class mapping is the one of the Imaging mode (see its Info panel); the bone model (cortex, canal) is its modelled interior."}));
    }

    /* ---------- toolbar button, open / close, test API ---------- */
    function addButton() {
      var host = sh.toolbarHost();                                            // the page's toolbar, else the floating bar (Q239: the button is always there)
      var b = el("button", {type: "button", id: "t-ultrasound", title: "Ultrasound: simulated B-mode from the meshes (not a scan)", "aria-pressed": "false", text: "Ultrasound", onclick: function () { setOpen(!S.open); }});
      var im = document.getElementById("t-imaging"), cut = document.getElementById("t-cut"), ref = im && im.parentNode === host ? im : cut;
      if (ref && ref.parentNode === host) host.insertBefore(b, ref.nextSibling); else host.appendChild(b);
      b.className = ref && ref.parentNode === host ? ref.className : (api.kind === "webgl" ? "pill" : "tool");
      b.classList.add("q301-scan");            /* Q318: how the public Imaging entry claims this button without naming it */
      if (api.kind === "webgl") b.textContent = "ultrasound";
      ui.btn = b;
    }
    function showUsHint() {                                                    // first-use hint, once per browser
      var seen = false; try { seen = localStorage.getItem("nmsk-ultrasound-hint") === "1"; } catch (e) {}
      if (seen || !ui.hint) return;
      ui.hint.textContent = "Simulated B-mode from the meshes (not a scan). The probe was placed for you: \u201CPlace probe\u201D, then a tap on the skin, moves it. ";
      ui.hint.appendChild(el("button", {type: "button", text: "OK", onclick: function () { ui.hint.style.display = "none"; try { localStorage.setItem("nmsk-ultrasound-hint", "1"); } catch (e) {} }}));
      ui.hint.style.display = "";
    }
    function setOpen(on) {
      if (on === S.open) return;
      if (on) {
        try { if (sh.isOpen()) sh.close(); } catch (e) {}
        build(); S.open = true; S.tab = "image"; onePicture(); applyLayout(); updateLayoutUi();
        if (ui.btn) ui.btn.setAttribute("aria-pressed", "true");
        setDiag(); showUsHint();
        setStatus("Loading acoustic table and geometry ...");
        loadTable().then(function () {
          if (!S.open) return;
          renderInfo();
          if (loadErr || !AC) { setStatus("Ultrasound unavailable: " + (loadErr || "table missing")); return; }
          if (AC.missing.length) console.warn("ultrasound: classes without acoustic row:", AC.missing);
          if (!S.initDone) { S.initDone = true; S.focusCm = S.depthCm * 0.5; var small = Math.min(window.innerWidth, window.innerHeight) < 520; if (small) S.sec = "probe"; if (Math.min(window.innerWidth, window.innerHeight) < 520) { root.classList.add("ctl-off"); ui.ctlBtn.setAttribute("aria-pressed", "false"); } var pp = US.probes[S.probe]; S.freq = pp.freq_default; S.depthCm = pp.depth_default_cm; S.focusCm = S.depthCm * 0.5; }
          syncUi(); applyLayout(); refresh(true);
        });
      } else {
        if (fs.on) setFs(false);                                           // Q289
        S.open = false; setCine(false); S.placing = false; S.pick3d = false; gen++; applyLayout(); clearOverlay();
        histPose = null; histBase = null;                                  // Q383: a new session of hand moves starts when the tool opens again
        if (ui.btn) ui.btn.setAttribute("aria-pressed", "false");
      }
    }
    sh.addClickHandler(onPlaceClick);
    addButton();
    acousticTable().then(function () {}, function () {}); setDiag();           // the cheap table now (state in the button tooltip); the geometry only when the panel opens
    var poll = setInterval(function () {                                       // keep the overlay's tube radius in step with the camera distance
      /* Q267 (9): the generic, page-level layout toggle sets a body class, "lay-compare", never naming this
         (private) tool -- watching for it here (not the other way around) keeps the public template's own layout
         code tool-agnostic, per this project's existing architecture (clinical/* is the only place that may name
         itself). Entering AB here only when ultrasound is ALSO the open tool (the body's own "nmsk-us" class). */
      if (document.body.classList.contains("lay-compare") && document.body.classList.contains("nmsk-us") && S.open && !S.ab) setAb(true);
      if (!S.open || !frames.length) return;
      var vw; try { vw = api.view(); } catch (e) { return; }
      var d = Math.round(Math.hypot(vw.eye[0] - vw.target[0], vw.eye[1] - vw.target[1], vw.eye[2] - vw.target[2]) / 120);
      if (String(d) !== lastOverlayKey) { lastOverlayKey = String(d); updateOverlay(); }
    }, 400);
    /* ---------- Q272: the "US אבחנתי" WORKSPACE MODE -- a re-skin of this tool (preset, CINE, A/B, thickness), hosted by the
       page's generic mode layer (viewer/modes/, window.NMSKModes). The B-mode panel (#us-root) itself is docked into the hero slot,
       the 3-D canvas into the thumbnail slot; every control below calls the same functions this tool's own panel calls. ---------- */
    var usModeCss = [
      "body.mode-us #us-root .us-head,body.mode-us #us-root #us-div,body.mode-us #us-root .us-diag,body.mode-us #us-root .us-hint,body.mode-us #us-root>.ibx,body.mode-us #us-root .us-info,body.mode-us #us-root>.us-status,body.mode-us #us-root .us-read{display:none!important}",
      "body.mode-us #us-root{border:0!important;background:#0B0F14!important}",
      "body.mode-us #us-root .us-thick{position:absolute;left:14px;top:12px;z-index:5;height:30px;padding:0 12px;border-radius:999px;background:rgba(43,108,176,.9);color:#fff;border:0;font:700 13px Heebo,system-ui,sans-serif;display:flex;align-items:center;direction:rtl}",
      "body.mode-us #us-root .us-thick[hidden]{display:none}",
      "body.mode-us #us-root .us-wizard{direction:rtl;font-family:Heebo,system-ui,sans-serif}",
      "body.mode-us #us-root:not(.ctl-off) .us-ctl{max-height:55%}",
      "body.mode-us .mm-note{font:12px Heebo,system-ui,sans-serif;color:#4a5568;direction:rtl;margin-inline-start:auto;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}",
      "body.mode-us .mm-note:empty{display:none}",
      ".mm-toast{position:fixed;left:50%;bottom:max(84px,calc(var(--mq-sb,0px) + 12px));transform:translateX(-50%);z-index:120;background:#1a202c;color:#fff;border-radius:10px;padding:9px 16px;font:600 13px Heebo,system-ui,sans-serif;direction:rtl;box-shadow:0 6px 24px rgba(0,0,0,.25)}",
      ".mm-toast[hidden]{display:none}",
      /* Q344: the hero chip and the badge sit on top of the scan image: an opaque dark plate keeps them readable on the bright image */
      "body.mode-us .mm-chip{background:rgba(14,19,26,.9);color:#fff;direction:rtl}body.mode-us .mm-chip b{color:#fff}",
      "body.mode-us:has(#us-root .us-clip:not([hidden])) .mm-chip,body.mode-us.us-tx-off .mm-chip{display:none}",   /* Q479: the same facts are in the band above the image, or hidden on request */
      "#us-menu .us-txp{white-space:nowrap;flex:0 0 auto;min-height:34px;padding:2px 12px;border-radius:999px;border:1px solid #CBD5E0;background:#fff;color:#1A202C;font:600 12.5px Heebo,system-ui,sans-serif;cursor:pointer}",   /* Q411: the needle row is at the top of the image: the probe chip (same facts as the image's own header) gives way */
      "body.mode-us .mm-badge{background:rgba(14,19,26,.92);color:#FFC27A}",
      /* Q344: the three orientation buttons (long / transverse / rotate) each took the full card width and the other two ran off the left edge of the
         screen (a white sliver at x = 0): they share the row */
      "body.mode-us .mc-row>.mm-sec{flex:1 1 0;width:auto;min-width:0;padding:0 6px}",
      /* Q344: on a phone the 3-D model is a 92 px thumbnail; one tap on this switch gives it the whole picture area (and back) */
      "body.mode-us .mm-swap-btn{display:none;position:absolute;left:10px;bottom:10px;z-index:7;height:36px;padding:0 14px;border-radius:999px;background:rgba(14,19,26,.92);color:#fff;border:1px solid #6B7686;font:700 13px Heebo,system-ui,sans-serif;direction:rtl;pointer-events:auto}",
      "@media (max-width:760px),(max-width:900px) and (max-height:500px) and (orientation:landscape),(pointer:coarse) and (max-width:960px) and (max-height:500px) and (orientation:landscape){body.mode-us .mm-swap-btn{display:inline-flex;align-items:center;height:40px}",
      "body.mode-us .mm-hero.mm-swap .mm-thumb-m{inset:0;right:0;bottom:0;width:auto;height:auto;border:0;border-radius:0;pointer-events:auto;z-index:5}}",
      /* Q491: on a phone the probe chip lay on the image's own first header line (the same facts: probe, MHz, depth) and cut it; it shows only while the 3-D model has the big pane.
         The scan menu's buttons are 44 px there (text modes, text place, font, per-tissue display, step / play) */
      "@media (max-width:760px),(max-width:900px) and (max-height:500px) and (orientation:landscape),(pointer:coarse) and (max-width:960px) and (max-height:500px) and (orientation:landscape){body.mode-us .mm-hero:not(.mm-swap) .mm-chip{display:none}}",
      "@media (max-width:760px),(pointer:coarse){#us-menu .us-tx button,#us-menu .us-txp{min-height:44px;min-width:44px}#us-menu .us-mg-b .mm-bar .us-stp{width:44px;height:44px}#us-menu .us-mg-b .mm-bar .mm-tog,#us-menu .us-mg-b .us-chips .mm-tog{height:44px}}",
      ".mm-mopop{margin-top:8px;padding:8px 10px;background:#fff;border:1px solid #E2E8F0;border-radius:12px}",
      ".mm-mopop[hidden]{display:none}",
      ".mm-mopop .us-mo button{background:#fff;border:1px solid #CBD5E0;color:#1A202C;cursor:pointer}",
      ".mm-card .us-fq .fq-b{background:#fff;border:1px solid #CBD5E0;color:#1A202C;cursor:pointer}",   /* Q291 */
      ".mm-card .us-fq .fq-v{color:#1A202C}.mm-card .us-fq .fq-note{color:#B7791F}",
      ".mm-mopop .us-mo button[aria-pressed=true]{background:#2B6CB0;border-color:#2B6CB0;color:#fff}",
      ".mm-mopop .us-mo button:disabled{opacity:.45}",
      "#us-menu .us-tx button{background:#fff;border:1px solid #CBD5E0;color:#1A202C}#us-menu .us-tx button[aria-pressed=true]{background:#2B6CB0;border-color:#2B6CB0;color:#fff}",   /* Q440 */
      "#us-menu .us-tx input[type=search],#us-menu .us-tx select{background:#fff;border:1px solid #CBD5E0;color:#1A202C}#us-menu .us-tx .tx-sub,#us-menu .us-tx label,#us-menu .us-tx output,#us-menu .us-tx .tx-nm{color:#20242B}",
      ".mm-mopop .us-mo output,.mm-mopop .us-mo label{color:#4A5568}",
      /* Q383: the ONE central menu of the scan workspace -- collapsible groups in a scrolling card under the 3-D view */
      ".us-menu{padding:10px 12px!important;gap:8px!important;overflow-y:auto;min-height:0;flex:1 1 auto;direction:rtl;font-family:Heebo,system-ui,sans-serif}",
      ".us-menu-h{display:flex;align-items:center;gap:8px;font-weight:700;font-size:14px;color:#20242B;padding:2px 4px}",
      ".us-menu-h span{font-weight:400;font-size:12px;color:#4A5568;margin-inline-start:auto}",
      ".us-mg{border:1px solid #E4E1D8;border-radius:12px;background:#fff;flex:0 0 auto}",
      ".us-mg>summary{list-style:none;cursor:pointer;min-height:44px;padding:0 12px;display:flex;align-items:center;gap:8px;font-weight:600;font-size:14px;color:#20242B;border-radius:12px;user-select:none}",
      ".us-mg>summary::-webkit-details-marker{display:none}",
      ".us-mg>summary::after{content:'\\25BE';color:#4A5568;margin-inline-start:auto;font-size:15px}",
      ".us-mg[open]>summary::after{content:'\\25B4'}",
      ".us-mg>summary:focus-visible{outline:2px solid #2B6CB0;outline-offset:1px}",
      ".us-mg-b{padding:2px 12px 12px;display:flex;flex-direction:column;gap:10px}",
      "#us-menu .us-mg-b .mm-bar .us-stp{width:40px;height:40px;padding:0;font-size:14px;font-weight:500;display:inline-flex;align-items:center;justify-content:center;border-radius:999px;border:1px solid #C9CDD3;background:#fff;color:#20242B}#us-menu .us-stpg{display:inline-flex;direction:ltr;align-items:center;gap:6px;flex:0 0 auto}",
      "#us-menu .us-mg-b .mm-bar{height:auto;flex:0 0 auto;flex-wrap:wrap;padding:0;border:0;border-radius:0;gap:8px;background:transparent}",
      "#us-menu .us-mg-b .mm-bar input[type=range]{flex:1 1 100%;min-height:28px}",
      "#us-menu .us-mg-b .mm-bar .mm-tog,#us-menu .us-mg-b .us-chips .mm-tog{margin:0;height:40px}",
      "#us-menu .us-mg-b .mm-bar .mm-tog.m-hide,#us-menu .us-mg-b .mm-bar .lb.fr,#us-menu .us-mg-b .m-hide{display:inline-flex}",
      "#us-menu .us-mg-b .mc-row.m-hide{display:flex;gap:8px}",
      "#us-menu .us-mg-b .mm-sl.m-hide{display:flex}",
      "#us-menu .us-mg-b .us-chips{display:flex;flex-wrap:wrap;gap:8px}",
      "#us-menu .us-mg-b .mm-note{white-space:normal;margin:0}",
      "#us-menu .us-mg-b .mm-mopop{margin-top:0}",
      "body.mode-us #us-root .ms-pane-b{display:none}",                    /* the ruler of every image tile: one entry in the menu instead (group "layers") */
      "body.mode-cmp #us-root .us-head,body.mode-cmp #us-root #us-div,body.mode-cmp #us-root .us-ctl,body.mode-cmp #us-root .us-diag,body.mode-cmp #us-root .us-hint,body.mode-cmp #us-root>.ibx,body.mode-cmp #us-root .us-info,body.mode-cmp #us-root>.us-status,body.mode-cmp #us-root .us-wizard,body.mode-cmp #us-root .us-read{display:none!important}",
      "body.mode-cmp #us-root{border:0!important}"
    ].join("\n");
    function usMode() {
      var ctx = null, ui2 = {}, prev = null;
      function h(tag, a, k) { return ctx.el(tag, a, k); }
      function svg(d, w) { var s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("width", w || 18); s.setAttribute("height", w || 18); s.setAttribute("aria-hidden", "true"); s.innerHTML = d; return s; }
      function playIcon() { return svg('<path d="M7 5l12 7-12 7z" fill="currentColor"/>'); }
      function pauseIcon() { return svg('<path d="M7 5h4v14H7zM13 5h4v14h-4z" fill="currentColor"/>'); }
      function chipSet(container, mobile, cls) {
        PRESETS.forEach(function (d) {
          var label = mobile ? {tear: "קרע שריר", entrap: "entrapment", tendon: "גיד / רצועה", joint: "מפרק"}[d.key] : {tear: "קרע שריר", entrap: "entrapment עצבי", tendon: "גיד / רצועה", joint: "מפרק / בורסה"}[d.key];
          var b = h("button", {type: "button", class: (cls || (mobile ? "mm-tog" : "mb-tog")) + " mi", "data-preset": d.key, "aria-pressed": "false", text: label, onclick: function () { choosePreset(d.key); }});
          container.appendChild(b);
        });
      }
      function choosePreset(key) {
        if (!geo) { setStatus("Loading ..."); loadTable().then(function () { choosePreset(key); }); return; }
        applyPreset(key);
        /* as automatic as possible: when the page's selected structure is one of the wizard's real candidates, take it */
        if (ui.wizard && !ui.wizard.hidden) {
          var sid = ctx.selectedId(), c = sid ? pendingCands.filter(function (x) { return x.sid === sid; })[0] : null;
          if (c) { placeAtStructure(c.sid, "A"); setStatus("Centred near " + c.name + "."); hideWizard(); refresh(true); setCine(true); }
        }
        refreshUi();
      }
      function toast(msg, ms) {
        if (!ui2.toast) { ui2.toast = h("div", {class: "mm-toast", role: "status"}); document.body.appendChild(ui2.toast); }
        ui2.toast.textContent = msg; ui2.toast.hidden = false; clearTimeout(ui2.toastT); ui2.toastT = setTimeout(function () { ui2.toast.hidden = true; }, ms || 4000);
      }
      function embedded() { try { return window.self !== window.top; } catch (e) { return true; } }
      function savePng() {                                                 // Q273: the active frame as a PNG through canvas.toBlob + a download anchor (a normal tab saves it;
        var v = views[S.sel] || views[0], fr = frames[S.sel] || frames[0];   // inside the artifact viewer's frame the platform may block downloads, so the user is told instead of nothing happening)
        if (!v || !v.img || !fr || !fr.sim) { toast("\u05D0\u05D9\u05DF \u05E2\u05D3\u05D9\u05D9\u05DF \u05EA\u05DE\u05D5\u05E0\u05D4 \u05DC\u05E9\u05DE\u05D9\u05E8\u05D4"); return; }
        try {
          var r = v.wrap.getBoundingClientRect(), sc = window.devicePixelRatio || 1, out = document.createElement("canvas");
          out.width = Math.max(256, Math.round(r.width * sc)); out.height = Math.max(256, Math.round(r.height * sc));
          var c2 = out.getContext("2d"); c2.fillStyle = "#000"; c2.fillRect(0, 0, out.width, out.height);
          if (v.box) c2.drawImage(v.img, v.box.x * sc, v.box.y * sc, v.box.w * sc, v.box.h * sc); else c2.drawImage(v.img, 0, 0, out.width, out.height);
          if (v.ann) c2.drawImage(v.ann, 0, 0, out.width, out.height);
          out = pngWithKey(out, v, sc);                                    // Q465
          out.toBlob(function (b) {
            if (!b) { toast("\u05D4\u05E9\u05DE\u05D9\u05E8\u05D4 \u05E0\u05DB\u05E9\u05DC\u05D4"); return; }
            if (window.NMSKSave) { window.NMSKSave(b, "nmsk-us-simulation-" + (S.sel + 1) + ".png"); return; }   /* Q433: the viewer's own save path */
            var u = URL.createObjectURL(b), a = document.createElement("a"); a.href = u; a.download = "nmsk-us-simulation-" + (S.sel + 1) + ".png"; document.body.appendChild(a); a.click(); a.remove();
            setTimeout(function () { URL.revokeObjectURL(u); }, 3000);
            /* a sandboxed frame without allow-downloads drops the click silently (no event reaches the page): say so instead of nothing */
            toast(embedded() ? "\u05D0\u05DD \u05D4\u05EA\u05DE\u05D5\u05E0\u05D4 \u05DC\u05D0 \u05E0\u05E9\u05DE\u05E8\u05D4 \u2013 \u05DC\u05D0 \u05D6\u05DE\u05D9\u05DF \u05D1\u05EA\u05E6\u05D5\u05D2\u05D4 \u05D6\u05D5; \u05E4\u05EA\u05D7\u05D5 \u05D0\u05EA \u05D4\u05E2\u05DE\u05D5\u05D3 \u05D1\u05DC\u05E9\u05D5\u05E0\u05D9\u05EA \u05E0\u05E4\u05E8\u05D3\u05EA" : "\u05D4\u05EA\u05DE\u05D5\u05E0\u05D4 \u05E0\u05E9\u05DE\u05E8\u05D4 (PNG)", embedded() ? 6000 : 3000);
          });
        } catch (e) { toast("\u05D4\u05E9\u05DE\u05D9\u05E8\u05D4 \u05E0\u05DB\u05E9\u05DC\u05D4: " + e.message); }
      }
      function build(c) {
        ctx = c;
        if (!document.getElementById("us-mode-css")) { var st = document.createElement("style"); st.id = "us-mode-css"; st.textContent = usModeCss; document.head.appendChild(st); }
        /* Q383 (owner: "the screen must be simplified while keeping all options, as scrolling menus or menus opening from a more central
           menu"): the image and the transducer control (the 3-D view with its pad) are the screen; EVERYTHING else -- the suspicion
           presets and "save image" that sat in the top bar, the CINE bar under the image, the settings card -- is one menu of
           collapsible groups in a scrolling card (#us-menu). Every control is the same element with the same handler as before, only
           re-parented; nothing was removed and no default changed. Only the first group (depth / frequency / gain) starts open. */
        ui2.mobText = h("div", {class: "mb-text mi", text: ""}); c.bar.chips.appendChild(ui2.mobText);
        ui2.save = h("button", {type: "button", class: "mm-sec mi", text: "שמור תמונה", onclick: savePng});
        /* main: hero + cine bar | side column */
        ui2.heroSlot = h("div", {class: "mslot"});
        ui2.chip = h("div", {class: "mm-chip", text: ""});
        ui2.thumbM = h("div", {class: "mm-thumb-m"}, [(ui2.thumbMSlot = h("div", {class: "mslot", style: "position:absolute;inset:0"}))]);
        ui2.swap = h("button", {type: "button", class: "mm-swap-btn mi", "aria-pressed": "false", text: "הצג מודל תלת-ממד", onclick: function () {
          var on = !ui2.hero.classList.contains("mm-swap"); ui2.hero.classList.toggle("mm-swap", on);
          ui2.swap.setAttribute("aria-pressed", String(on)); ui2.swap.textContent = on ? "הצג סריקה" : "הצג מודל תלת-ממד";
          try { window.dispatchEvent(new Event("resize")); } catch (e) {} setTimeout(function () { try { window.dispatchEvent(new Event("resize")); } catch (e) {} }, 60);
        }});
        var hero = ui2.hero = h("div", {class: "mm-hero"}, [ui2.heroSlot, ui2.chip, h("div", {class: "mm-badge", text: "סימולציה מהמשים – לא אולטרסאונד"}), ui2.thumbM, ui2.swap, buildSplit()]);
        ui2.play = h("button", {type: "button", class: "mm-play", "aria-label": "הפעל/עצור", onclick: function () { setCine(!S.cine); refreshUi(); }}, [playIcon()]);
        ui2.scrub = h("input", {type: "range", min: "0", max: "8", step: "1", value: "0", "aria-label": "CINE", "data-q479-scrub": "1", oninput: function () { G.NMSKUltrasound.set({sel: +this.value}); refreshUi(); }});
        ui2.frame = h("div", {class: "lb fr", text: ""});
        ui2.cont = h("button", {type: "button", class: "mm-tog", "aria-pressed": "false", text: "רציף", onclick: function () { if (S.cineMode !== "continuous") ui.cineModeBtn.click(); refreshUi(); }});
        ui2.step = h("button", {type: "button", class: "mm-tog m-hide", "aria-pressed": "false", text: "צעדים", onclick: function () { if (S.cineMode === "continuous") ui.cineModeBtn.click(); refreshUi(); }});
        ui2.thick = h("button", {type: "button", class: "mm-tog m-hide", "aria-pressed": "false", text: "עובי רקמה: כבוי", onclick: function () { if (ui.togs && ui.togs.thickness) ui.togs.thickness.click(); refreshUi(); }});
        ui2.note = h("div", {class: "mm-note", text: ""});
        /* Q289: CINE motion types -- one tap opens the short list, one tap on a type plays it; ⛶ = the clean split full screen */
        ui2.moPop = h("div", {class: "mm-mopop mi", hidden: true}, [motionSheet({open: false})]);
        ui2.moBtn = h("button", {type: "button", class: "mm-tog", "aria-expanded": "false", "aria-pressed": "false", text: "תנועה ▾", onclick: function () { ui2.moPop.hidden = !ui2.moPop.hidden; ui2.moBtn.setAttribute("aria-expanded", String(!ui2.moPop.hidden)); }});
        ui2.fsBtn = h("button", {type: "button", class: "mm-tog", title: "מסך מלא: תלת-ממד | אולטרסאונד (יציאה: ✕ או Esc)", "aria-label": "מסך מלא", text: "⛶", onclick: function () { setFs(true); }});
        var cine = h("div", {class: "mm-bar mi"}, [h("span", {class: "us-stpg", dir: "ltr"}, [stepBtn(-1, "us-stpm"), ui2.play, stepBtn(1, "us-stpm")]), h("label", {class: "lb", text: "CINE"}), ui2.moBtn, ui2.fsBtn, ui2.scrub, ui2.frame, ui2.cont, ui2.step]);
        ui2.chipsBox = h("div", {class: "us-chips"}); chipSet(ui2.chipsBox, false, "mm-tog");
        var col = h("div", {class: "mm-col"}, [hero]);
        /* side column */
        ui2.thumbSlot = h("div", {class: "mslot"});
        var thumb = h("div", {class: "mm-thumb"}, [ui2.thumbSlot, h("div", {class: "mm-cap mi", text: "גרור את המתמר על העור · הקשה מציבה אותו"})]);
        function sl(label, min, max, step, fmtv, get, set) {
          var out = h("span", {text: ""}), inp = h("input", {type: "range", min: String(min), max: String(max), step: String(step), "aria-label": label, oninput: function () { set(+this.value); refreshUi(); }});
          var box = h("div", {class: "mm-sl"}, [h("div", {class: "hd"}, [h("label", {}, [h("b", {text: label})]), out]), inp]);
          box._sync = function () { var v = get(), t = fmtv(v); inp.value = String(v); out.textContent = t; out.setAttribute("dir", /[A-Za-z]/.test(t) ? "ltr" : "rtl"); };   /* Q344: a Latin unit ("+0 dB") is its own left-to-right island: sign, digits, unit in that order */
          return box;
        }
        ui2.depth = sl("עומק", 2, 15, 0.5, function (v) { return v.toFixed(1) + " ס\"מ"; }, function () { return S.depthCm; }, function (v) { S.depthCm = v; if (S.focusCm > v) S.focusCm = v * 0.6; syncUi(); refresh(); });
        ui2.freq = freqStepper({he: true, label: "תדר", range: true, cls: "mm-sl", where: "card"}); ui2.freq._sync = syncFreqUi;   // Q291: 1-18 MHz, −/+ beside the slider
        ui2.gain = sl("הגבר", -20, 20, 1, function (v) { return (v >= 0 ? "+" : "") + v + " dB"; }, function () { return S.gain; }, function (v) { S.gain = v; syncUi(); refresh(true); });
        ui2.gain.classList.add("m-hide");
        ui2.orL = h("button", {type: "button", class: "mm-sec", text: "אורכי", onclick: function () { ui.orLong.click(); refreshUi(); }});
        ui2.orT = h("button", {type: "button", class: "mm-sec", text: "רוחבי", onclick: function () { ui.orTrans.click(); refreshUi(); }});
        ui2.rot = h("button", {type: "button", class: "mm-sec", text: "סובב", onclick: function () { S.rot = (S.rot + 15) % 360; syncUi(); refresh(); refreshUi(); }});
        var orRow = h("div", {class: "mc-row m-hide"}, [ui2.orL, ui2.orT, ui2.rot]);
        ui2.ab = h("button", {type: "button", class: "mm-primary", "aria-pressed": "false", text: "השווה לצד הנגדי (A/B)", onclick: function () { setAb(!S.ab); refreshUi(); }});
        ui2.adv = h("button", {type: "button", class: "mm-sec", "aria-pressed": "false", text: "הגדרות מתקדמות (מתמר, סריקה, ניגודיות)", onclick: function () { ui.ctlBtn.click(); refreshUi(); }});
        ui2.measure = h("button", {type: "button", class: "mm-sec", text: "מדידה על התמונה (מרחק, זוויות)", onclick: function () { var v = views[S.sel] || views[0], b = v && v.wrap ? v.wrap.querySelector(".ms-pane-b") : null; if (b) b.click(); else toast("אין עדיין תמונה למדידה"); }});
        /* Q407: the standard exams in the scan menu (EXAMS): one tap seats the probe; the button turns the same exam to the other axis */
        ui2.exam = h("select", {class: "mm-sec", "aria-label": "בדיקה נפוצה", onchange: function () { var k = this.value; if (k) applyExam(k, (EXAMS.filter(function (x) { return x.key === k; })[0] || {}).mode || "trans"); refreshUi(); }},
          [h("option", {value: "", text: "בחר בדיקה…"})].concat(EXAMS.map(function (d) { return h("option", {value: d.key, text: d.he || d.label}); })));
        ui2.examAx = h("button", {type: "button", class: "mm-sec", text: "החלף ציר: אורכי / רוחבי", onclick: function () { if (S.exam) applyExam(S.exam, S.examMode === "long" ? "trans" : "long"); else { S.rot = (S.rot + 90) % 360; syncUi(); refresh(); } refreshUi(); }});
        ui2.groups = {};
        function grp(key, title, kids, open) {
          var d = h("details", {class: "us-mg", "data-g": key}, [h("summary", {text: title}), h("div", {class: "us-mg-b"}, kids)]);
          if (open) d.open = true;
          ui2.groups[key] = d; return d;
        }
        ui2.injBox = h("div", {"data-q411": "host"});   // Q411: the injection section (built by the needle tool on entering the mode)
        var card = h("div", {class: "mm-card mi us-menu", id: "us-menu", role: "group", "aria-label": "תפריט הסריקה"}, [
          h("div", {class: "us-menu-h"}, [h("b", {text: "תפריט הסריקה"}), h("button", {type: "button", class: "us-txp", "data-q479-cyc": "1", title: "מיקום הטקסט: על התמונה / מחוץ לתמונה / מוסתר", text: "טקסט", onclick: cyclePlace}), h("span", {text: "הקש על כותרת לפתיחה"})]),
          grp("image", "תמונה: עומק · תדר · הגבר", [ui2.depth, ui2.freq, ui2.gain], true),
          grp("tissue", "תוויות, תצוגת רקמות וצבע קבוע", [tissueSheet({where: "menu", pulse: false})]),   // Q440
          grp("pulse", "דופק עורקי (סימולציה)", [tissueSheet({where: "menu-pulse", labels: false, classes: false, pins: false})]),
          grp("inj", "הזרקה: נקודת מטרה ומסלול", [ui2.injBox]),
          grp("exam", "בדיקות נפוצות", [ui2.exam, ui2.examAx]),
          grp("probe", "כיוון המתמר", [orRow]),
          grp("proto", "חשד קליני והשוואת צדדים", [ui2.chipsBox, ui2.ab, ui2.note]),
          grp("cine", "CINE ותנועה", [cine, ui2.moPop]),
          grp("layers", "שכבות ומדידה", [ui2.thick, ui2.measure]),
          grp("more", "שמירה והגדרות מתקדמות", [ui2.save, ui2.adv])]);
        var side = h("div", {class: "mm-side"}, [thumb, card]);
        c.main.appendChild(h("div", {class: "mm-fill"}, [col, side]));
        /* Q482: the phone sheet: play / step / scrub / full screen, the exam list and its axis, and the depth stay in the peek, at the top of the menu */
        ui2.sheet = c.sheet ? c.sheet(side, {title: "US אבחנתי", host: card, pins: [[cine.querySelector(".us-stpg"), ui2.scrub, ui2.fsBtn], [ui2.exam, ui2.examAx], ui2.depth]}) : null;
        c.dock(root, ui2.heroSlot, 81);
        c.modelDock([ui2.thumbSlot, ui2.thumbMSlot], 85);   // above the docked B-mode panel: on the phone the thumbnail sits inside the hero
        modeRedock = function () { c.dock(root, ui2.heroSlot, 81); c.modelDock([ui2.thumbSlot, ui2.thumbMSlot], 85); };   // Q289: back from the full-screen CINE
        modeRefresh = refreshUi; modeToast = function (m) { toast(m); };
      }
      /* Q511: the phone's split view -- the 3-D model above, the scan image below, a bar between them (model / split / scan, freeze or play,
         names, save). Entered by one tap ("split") next to the 3-D switch, left by the bar or by swiping it (up: the scan, down: the model);
         the choice is remembered. In it the sheet folds to its title row, so both pictures have room. */
      var SPLIT_KEY = "nmsk-us-split", phoneMQ = "(max-width:760px),(max-width:900px) and (max-height:500px) and (orientation:landscape),(pointer:coarse) and (max-width:960px) and (max-height:500px) and (orientation:landscape)";
      function splitOn() { return !!(ui2.hero && ui2.hero.classList.contains("mm-split")); }
      function setSwap(on) { if (ui2.hero.classList.contains("mm-swap") !== on) ui2.swap.click(); }
      function setSplit(on, then, keep) {
        ui2.hero.classList.toggle("mm-split", on); if (ui2.splitBtn) ui2.splitBtn.hidden = on;
        if (on) { ui2.hero.classList.remove("mm-swap"); ui2.swap.setAttribute("aria-pressed", "false"); ui2.swap.textContent = "הצג מודל תלת-ממד"; }
        if (!keep) { try { G.localStorage.setItem(SPLIT_KEY, on ? "1" : "0"); } catch (e) {} }
        if (ui2.sheet) ui2.sheet.set(on ? "min" : "peek");
        if (!on) setSwap(then === "model");
        namesLabel();
        [0, 80, 400].forEach(function (ms) { setTimeout(function () { try { window.dispatchEvent(new Event("resize")); } catch (e) {} }, ms); });
      }
      function namesLabel() { if (ui2.vbNames) ui2.vbNames.textContent = "שמות: " + ({"in": "על", out: "בצד", hide: "כבוי"}[TX.place] || "על"); }
      function buildSplit() {
        function b(txt, key, label, fn) { return h("button", {type: "button", "data-q511": key, "aria-label": label, title: label, text: txt, onclick: fn}); }
        ui2.vbNames = b("שמות", "names", "שמות המבנים: על התמונה / בצד / כבוי", function () { cyclePlace(); namesLabel(); });
        ui2.vbPlay = b("▶ CINE", "freeze", "הפעל CINE / הקפא", function () { ui2.play.click(); refreshUi(); });
        var bar = h("div", {class: "q511-vb mi", role: "toolbar", "aria-label": "תצוגה"}, [
          b("מודל", "model", "מודל תלת-ממד על כל המסך", function () { setSplit(false, "model"); }),
          b("סריקה", "scan", "תמונת הסריקה על כל המסך", function () { setSplit(false, "scan"); }),
          ui2.vbPlay, ui2.vbNames, b("שמור", "save", "שמור תמונה", function () { ui2.save.click(); })]);
        var y0 = null;
        bar.addEventListener("pointerdown", function (e) { y0 = e.clientY; });
        bar.addEventListener("pointerup", function (e) { if (y0 == null) return; var dy = e.clientY - y0; y0 = null; if (Math.abs(dy) > 36) setSplit(false, dy > 0 ? "model" : "scan"); });
        ui2.splitBtn = h("button", {type: "button", class: "q511-split mi", "data-q511": "split", "aria-label": "תצוגה מפוצלת: מודל למעלה, סריקה למטה", text: "פיצול", onclick: function () { setSplit(true); }});
        return h("div", {class: "q511-wrap"}, [bar]);
      }
      function splitCss() {
        if (document.getElementById("q511-us-css")) return;
        var st = document.createElement("style"); st.id = "q511-us-css";
        st.textContent = ".q511-wrap{display:none}.q511-split{display:none}" +
          "@media " + phoneMQ + "{.q511-wrap{display:contents}" +
          "#mode-shell .q511-split{display:inline-flex;align-items:center;justify-content:center;flex:0 0 auto;height:44px;min-width:56px;padding:0 10px;border-radius:999px;background:#1B222C;color:#fff;border:1px solid #6B7686;font:700 13px Heebo,system-ui,sans-serif}#mode-shell .q511-split[hidden]{display:none}" +
          "" +
          "@media (min-height:700px){body.mode-us .mm-swap-btn{height:44px}body.mode-us .mm-side .mm-tog,body.mode-us .mm-side .us-stp,body.mode-us .mm-side .mm-play{min-height:44px;min-width:44px}}" +
          ".us-hdl{grid-template-columns:repeat(3,44px)}.us-hdl button{width:44px;height:44px}" +
          ".q511-vb{display:none;position:absolute;z-index:8;gap:4px;padding:2px 4px;box-sizing:border-box;background:#0E131A;touch-action:none;direction:rtl}" +
          ".q511-vb button{flex:1 1 0;min-width:44px;min-height:44px;border-radius:10px;border:1px solid #4A5568;background:#1B2532;color:#E6EDF5;font:700 12.5px Heebo,system-ui,sans-serif;padding:0 2px;text-align:center}" +
          "body.mode-us .mm-hero.mm-split .q511-vb{display:flex;left:0;right:0;top:var(--q511-top,44%);height:48px}" +
          "body.mode-us .mm-hero.mm-split>.mslot:first-child{position:absolute;left:0;right:0;bottom:0;top:calc(var(--q511-top,44%) + 48px);height:auto}" +
          "body.mode-us .mm-hero.mm-split .mm-thumb-m{inset:0 0 auto 0;width:auto;height:var(--q511-top,44%);border:0;border-radius:0;pointer-events:auto}" +
          "body.mode-us .mm-hero.mm-split .mm-swap-btn,body.mode-us .mm-hero.mm-split .mm-badge,body.mode-us .mm-hero.mm-split .mm-chip{display:none}}" +
          "@media (max-height:500px) and (orientation:landscape) and (max-width:960px){body.mode-us .mm-hero.mm-split .mm-thumb-m{inset:0 auto 0 0;width:63%;height:auto}" +
          "body.mode-us .mm-hero.mm-split>.mslot:first-child{left:63%;top:0;bottom:100px}" +
          "body.mode-us .mm-hero.mm-split .q511-vb{left:63%;top:auto;bottom:0;height:100px;flex-wrap:wrap}body.mode-us .mm-hero.mm-split .q511-vb button{flex:1 1 30%}}";
        document.head.appendChild(st);
      }
      function splitEnter() {
        splitCss();
        if (ui2.splitBtn && ctx.bar && ctx.bar.chips) { ui2.splitBtn.hidden = false; ctx.bar.chips.appendChild(ui2.splitBtn); }
        ui2.hero.style.setProperty("--q511-top", Math.round(Math.max(window.innerHeight * 0.45, 190)) + "px");
        var want = false; try { want = G.localStorage.getItem(SPLIT_KEY) === "1"; } catch (e) {}
        var ph = false; try { ph = window.matchMedia(phoneMQ).matches; } catch (e) {}
        if (ph && want) setTimeout(function () { if (ctx) setSplit(true, null, true); }, 350);
        else { ui2.hero.classList.remove("mm-split"); if (ui2.splitBtn) ui2.splitBtn.hidden = false; }
        namesLabel();
      }
      function refreshUi() {
        if (!ctx) return;
        if (ui2.vbPlay) ui2.vbPlay.textContent = S.cine ? "❚❚ הקפא" : "▶ CINE";
        var n = Math.max(1, frames.length), cont = S.cineMode === "continuous";
        ui2.play.innerHTML = ""; ui2.play.appendChild(S.cine ? pauseIcon() : playIcon());
        ui2.scrub.max = String(n - 1); ui2.scrub.value = String(Math.min(S.sel, n - 1)); ui2.scrub.disabled = !!(S.cine && cont);
        ui2.frame.textContent = frzText() || "פריים " + (Math.min(S.sel, n - 1) + 1) + " / " + n;
        ui2.cont.setAttribute("aria-pressed", String(cont)); ui2.step.setAttribute("aria-pressed", String(!cont));
        ui2.thick.setAttribute("aria-pressed", String(!!S.thickness)); ui2.thick.textContent = "עובי רקמה: " + (S.thickness ? "פועל" : "כבוי");
        var mo = MOTIONS.filter(function (m) { return m[0] === S.motion; })[0];   // Q289
        ui2.moBtn.setAttribute("aria-pressed", String(!!mo)); ui2.moBtn.textContent = mo ? "תנועה: " + mo[1] + " ▾" : "תנועה ▾";
        var pr = {linear: "Linear", convex: "Convex", sector: "Sector"}[S.probe] || S.probe;
        ui2.chip.innerHTML = ""; ui2.chip.setAttribute("dir", "rtl");   /* Q344: the probe + frequency and the depth number are each their own bidi island, the mode word its own bold item */
        ui2.chip.appendChild(h("bdi", {dir: "ltr", text: pr + " " + S.freq + " MHz"})); ui2.chip.appendChild(document.createTextNode(" · "));
        ui2.chip.appendChild(h("bdi", {dir: "ltr", text: String(S.depthCm)})); ui2.chip.appendChild(document.createTextNode(" ס\"מ · ")); ui2.chip.appendChild(h("b", {text: cont ? "רציף" : "צעדים"}));
        var pd = PRESETS.filter(function (d) { return d.key === S.preset; })[0];
        ui2.mobText.textContent = pd ? pd.label : "";
        if (ui2.sheet) ui2.sheet.title("", ui2.chip.textContent);   // Q482
        Array.prototype.forEach.call(ctx.shell.querySelectorAll("[data-preset]"), function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-preset") === S.preset)); });
        [ui2.depth, ui2.freq, ui2.gain].forEach(function (b) { b._sync(); });
        ui2.orL.setAttribute("aria-pressed", String(S.refKey === "long")); ui2.orT.setAttribute("aria-pressed", String(S.refKey === "trans"));
        ui2.ab.setAttribute("aria-pressed", String(!!S.ab)); ui2.ab.textContent = S.ab ? "A/B פעיל – חזרה לתצוגה אחת" : "השווה לצד הנגדי (A/B)";
        ui2.note.textContent = S.ab && S.abSnapMm != null && S.abSnapMm > 5 ? "B הוצמד לעור הקרוב בצד הנגדי (" + Math.round(S.abSnapMm) + " מ\"מ מנקודת המראה)" : "";   // Q273
        var advOpen = root && !root.classList.contains("ctl-off");
        ui2.adv.setAttribute("aria-pressed", String(advOpen)); ui2.adv.textContent = advOpen ? "סגור הגדרות מתקדמות" : "הגדרות מתקדמות (מתמר, סריקה, ניגודיות)";
      }
      function enter(c) {
        modeCtx = c;                                                     // Q289: the full-screen CINE docks through the mode while it is on
        prev = {open: S.open, lay: S.lay, tab: S.tab, placing: S.placing, ctlOff: !!(root && root.classList.contains("ctl-off"))};
        if (!S.open) setOpen(true);
        S.lay = "tab"; S.tab = "image"; applyLayout(); updateLayoutUi();
        if (root && !root.classList.contains("ctl-off")) ui.ctlBtn.click();
        modeArm = true; S.placing = true; syncUi();
        c.dock(root, ui2.heroSlot, 81);
        injEnter(c);                                                     // Q411
        splitEnter();                                                    // Q511
        refreshUi();
      }
      function injEnter(c) {                                             // Q411: the needle tool's injection section, mounted once, entered with the mode
        var NT = G.NMSKClinicalTool;
        if (!ui2.inj && NT && NT.scanSection) { try { ui2.inj = NT.scanSection(h, {selectedId: function () { return c.selectedId(); }, btn: "mm-sec", primary: "mm-primary"}); ui2.injBox.appendChild(ui2.inj.el); } catch (e) { console.error("Q411 injection section:", e); } }
        if (ui2.inj) ui2.inj.enter();
        if (ui2.groups.inj) ui2.groups.inj.hidden = !ui2.inj;
      }
      function exit() {
        if (ui2.inj) { try { ui2.inj.exit(); } catch (e) { console.error(e); } }   // Q411
        if (fs.on) setFs(false); modeCtx = null;                         // Q289
        modeArm = false; S.placing = false;
        if (!prev.open) { setCine(false); setOpen(false); }
        else { if (root && root.classList.contains("ctl-off") !== prev.ctlOff) ui.ctlBtn.click(); }
        S.lay = prev.lay; S.tab = prev.tab; if (S.open) { applyLayout(); updateLayoutUi(); }
        if (ui2.toast) ui2.toast.hidden = true;
        syncUi(); ctx = null;
      }
      /* Q294: Reset (the page-wide history's button) -- the image controls back to their defaults, frequency / depth to the probe's
         defaults, every image back to 1:1; the probe stays where it is (the image would otherwise be lost) */
      function resetMode() { S.mTilt = 0; var pr = US && US.probes[S.probe]; if (pr) { if (pr.freq_default) S.freq = pr.freq_default; if (pr.depth_default_cm) S.depthCm = pr.depth_default_cm; } views.forEach(function (v) { if (v.z && v.z.zoomed()) { v.z.reset(); if (v.zoomRedraw) v.zoomRedraw(); } hideHi(v); }); if (S.cine) setCine(false); resetDefaults(); }
      return {title: "US אבחנתי", short: "US", build: build, enter: enter, exit: exit, refresh: refreshUi, reset: resetMode};
    }
    if (G.NMSKModes && G.NMSKModes.register) { try { G.NMSKModes.register("us", usMode()); } catch (eM) { console.error("US mode failed to register:", eM); } }
    /* Q432: the memory library's provider (viewer/library/library.js; this public-side name is "scan"). Saved while the tool is open:
       the transducer's seat and every image setting; restored by opening the tool and setting them back once its table has loaded (the
       first load resets frequency / depth to the probe's defaults, so the values go in after it). The text lists the settings; the image
       is the active frame as the "save image" button draws it. */
    var Q432K = ["mode", "probe", "widths", "freq", "depthCm", "gain", "tgc", "focusCm", "dr", "rot", "tilt", "mTilt", "mTiltDir", "n", "spacing", "byTotal", "total",
      "centered", "sign", "P", "N", "skinStruct", "sel", "lay", "ab", "P2", "N2", "skinStruct2", "speckle", "textures", "reverb", "noise", "thickness", "fibres3d", "planes3d"];
    function q432Get() {
      if (!S.open) return null;
      var o = {}; Q432K.forEach(function (k) { var v = S[k]; o[k] = v == null ? null : JSON.parse(JSON.stringify(v)); });
      o.q440 = JSON.parse(JSON.stringify(TX)); return o;                   // Q440: labels / font / tissue display / pulse (the pins ride the history snapshot)
    }
    function q432Set(v) {
      if (!v) { if (S.open) setOpen(false); return null; }
      if (!S.open) setOpen(true);
      return loadTable().then(function () {
        return new Promise(function (res) { var t0 = Date.now(), t = setInterval(function () { if (S.initDone || Date.now() - t0 > 15000) { clearInterval(t); res(); } }, 50); });
      }).then(function () {
        var p = {}; Q432K.forEach(function (k) { if (k in v && k !== "P" && k !== "N" && k !== "P2" && k !== "N2") p[k] = v[k]; });
        G.NMSKUltrasound.set(p);
        S.P = v.P ? v.P.slice() : null; S.N = v.N ? v.N.slice() : null; S.P2 = v.P2 ? v.P2.slice() : null; S.N2 = v.N2 ? v.N2.slice() : null;
        S.skinStruct = v.skinStruct; S.skinStruct2 = v.skinStruct2; axisCache.__follow = null;
        if (v.q440) { if (v.q440.cls) Object.keys(TX.cls).forEach(function (k) { if (v.q440.cls[k]) TX.cls[k] = v.q440.cls[k]; }); setLblMode(v.q440.mode || "none"); setPlace(v.q440.place || "in"); setFont(v.q440.font || 12); setPulse(!!v.q440.pulse, v.q440.hr || 70); }
        if (ui.modeBtn1) syncUi(); refresh(true); try { placeHandles(); } catch (e) {}
        return true;
      });
    }
    function q432Summary(v) {
      if (!v) return [];
      var f1 = function (x) { return x == null || !isFinite(x) ? "—" : (+x).toFixed(1); };
      return ["== סריקה מדומה / Scan simulation (ultrasound) settings ==",
        "מתמר / Probe: " + v.probe + " (" + (v.widths && v.widths[v.probe]) + " mm footprint) · תדר / Frequency: " + v.freq + " MHz · עומק / Depth: " + v.depthCm + " cm · מוקד / Focus: " + f1(v.focusCm) + " cm",
        "הגבר / Gain: " + v.gain + " dB · TGC: " + v.tgc + " · טווח דינמי / Dynamic range: " + v.dr + " dB · מצב / Mode: " + v.mode + " · סיבוב / Rotation: " + v.rot + "° · הטיה / Tilt: " + v.tilt + "°",
        "מיקום המתמר / Probe seat: [" + (v.P || []).map(f1).join(", ") + "] mm, normal [" + (v.N || []).map(function (x) { return (+x).toFixed(3); }).join(", ") + "]" + (v.ab ? " · B: [" + (v.P2 || []).map(f1).join(", ") + "] mm" : ""),
        "תוויות / Labels: " + ((v.q440 && v.q440.mode) || "none") + " · " + ((v.q440 && v.q440.font) || 12) + " px · דופק / Pulse: " + (v.q440 && v.q440.pulse ? "on, " + v.q440.hr + " / min (simulation)" : "off"),
        "The image is a simulation computed from the atlas surfaces and this page's private tissue table (" + VERSION + "); not a patient image."];
    }
    function q432Images() {
      var v = views[S.sel] || views[0], fr = frames[S.sel] || frames[0];
      if (!S.open || !v || !v.img || !fr || !fr.sim) return [];
      try {
        var r = v.wrap.getBoundingClientRect(), sc = window.devicePixelRatio || 1, out = document.createElement("canvas");
        out.width = Math.max(256, Math.round(r.width * sc)); out.height = Math.max(256, Math.round(r.height * sc));
        var c2 = out.getContext("2d"); c2.fillStyle = "#000"; c2.fillRect(0, 0, out.width, out.height);
        if (v.box) c2.drawImage(v.img, v.box.x * sc, v.box.y * sc, v.box.w * sc, v.box.h * sc); else c2.drawImage(v.img, 0, 0, out.width, out.height);
        if (v.ann) c2.drawImage(v.ann, 0, 0, out.width, out.height);
        return [{name: "scan", canvas: out}];
      } catch (e) { return []; }
    }
    try {
      var q432P = {order: 60, get: q432Get, set: q432Set, summary: q432Summary, images: q432Images};
      if (G.NMSKLibrary && G.NMSKLibrary.register) G.NMSKLibrary.register("scan", q432P); else (G.NMSKLibraryQ = G.NMSKLibraryQ || []).push(["scan", q432P]);
    } catch (eL) {}
    G.NMSKUltrasound = {
      version: VERSION,
      open: function () { setOpen(true); }, close: function () { setOpen(false); }, isOpen: function () { return S.open; },
      ready: function () { return loadTable().then(function () { if (loadErr) throw new Error(loadErr); return true; }); },
      state: function () { return JSON.parse(JSON.stringify(S)); },
      set: function (p) {
        Object.keys(p).forEach(function (k) {
          if (k === "probe") { setProbe(p.probe); } else if (k === "mode") { setMode(p.mode); } else if (k === "sel") { S.sel = p.sel; relayoutViews(); updateOverlay(); }
          else if (k === "gain" || k === "dr") { S[k] = p[k]; repaintAll(); } else if (k === "freq") { S.freq = LIB.freqRange(US).clamp(p.freq); /* Q291: whole MHz, 1-18 */ } else if (k === "P" || k === "N") S[k] = p[k].slice();
          else if (k === "widths") Object.assign(S.widths, p.widths); else if (k === "tab") { S.tab = p.tab; applyLayout(); } else if (k === "lay") { S.lay = p.lay; applyLayout(); updateLayoutUi(); }
          else if (k === "cine") setCine(p.cine); else if (k === "followSid") { if (p.followSid >= 0) setFollow(p.followSid); else { S.followSid = -1; S.follow = false; S.followName = ""; } } else S[k] = p[k];
        });
        if (ui.modeBtn1) syncUi();
        refresh(true);
      },
      /* place the probe where a ray from `from` along `dir` first meets the skin (atlas mm); returns {P, N} or null */
      placeRay: function (from, dir) {
        if (clip.on) return S.P ? {P: S.P.slice(), N: S.N.slice(), struct: S.skinStruct} : null;   // Q325: while the needle clip is on, the probe is seated by the clip (the page's auto-centring on opening must not move it off the needle)
        var h = placeRay(from, dir, true); if (h) { S.sel = 0; if (ui.modeBtn1) syncUi(); refresh(true); } return h ? {P: S.P.slice(), N: S.N.slice(), struct: h.struct} : null; },
      geo: function () { return geo; }, C: function () { return C; }, table: function () { return US; }, AC: function () { return AC; },
      /* Q317: put a needle in the image, or take it out. A and B are its two ends in the same atlas mm the
         meshes use (A the hub side, B the tip); r_mm is its shaft radius. Returns whether one is now set. */
      setNeedle: function (n) { return setNeedle(n); },
      clearNeedle: function () { return setNeedle(null); },
      /* Q325: the injection clip (see clipShow above). show({oop, t, play}) -> Promise(bool); state() for the checks */
      needleClip: {
        show: function (o) { return clipShow(o); }, play: function () { clipPlay(false); }, replay: function () { clipPlay(true); }, pause: function () { clipPause(); },
        step: function (k) { clipStep(k == null ? 1 : k); }, seek: function (t) { clipPause(); clipSet(+t); }, stop: function () { clipStop(); },
        config: function (o) { if (o && o.dur > 0) clip.dur = +o.dur; if (o && o.steps > 0) clip.steps = Math.round(o.steps); return {dur: clip.dur, steps: clip.steps}; },
        state: function () {
          return {on: clip.on, oop: clip.oop, t: clip.t, playing: clip.playing, dur: clip.dur, steps: clip.steps, len: clip.len || 0, msg: clip.msg, offered: !!(ui.clip && !ui.clip.hidden),
            tip: clip.tip ? clip.tip.slice() : null, target: clip.target ? clip.target.slice() : null, path: clip.path, mk: clip.mk || null, plane: clipInPlane(frames[0]), hist: clip.hist.slice(),
            frames: frames.length, px: frames[0] && frames[0].needlePainted ? frames[0].needlePx || 0 : 0, pxIn: frames[0] && frames[0].needlePainted ? frames[0].needlePxIn || 0 : 0};
        }
      },
      needle: function () { return needle ? {A: needle.A.slice(), B: needle.B.slice(), r_mm: needle.r} : null; },
      idle: function () { return new Promise(function (res) { var t0 = Date.now(), t = setInterval(function () { if (!busy && !pumpPending && frames.length && Date.now() - t0 > 150) { clearInterval(t); res(true); } if (Date.now() - t0 > 120000) { clearInterval(t); res(false); } }, 60); }); },
      frames: function () { return frames; }, views: function () { return views; }, perf: function () { return perf; }, busyLine: function () { return {shown: busyN, on: !!(ui.busyBar && !ui.busyBar.hidden)}; },
      /* Q294 test hooks: the zoom re-simulation and the depth profile of an image column (dB), at 1x (the frame) or in the zoom window */
      zoomNow: function (vi) { var v = views[vi == null ? S.sel : vi]; if (!v) return Promise.resolve(null); clearTimeout(v.zt); v.hiKey = null;
        return zoomSim(v).then(function (M) { return M ? {px: M.px, win: [M.xa, M.ya, M.xb, M.yb], Wo: M.Wo, Ho: M.Ho, k: M.k, ms: M.ms, lines: M.lines, nLt: M.nLt, ds: M.ds, basePx: frames[v.idx].plan.px} : null; }); },
      zoomTo: function (vi, k, cxFrac, cyFrac) { var v = views[vi == null ? S.sel : vi]; if (!v || !v.z) return false; var r = v.wrap.getBoundingClientRect();
        v.z.reset(); v.z.about(r.width * cxFrac, r.height * cyFrac, k); if (v.zoomRedraw) v.zoomRedraw(); return v.z.k; },
      profile: function (vi, xmm, which) {
        var v = views[vi == null ? S.sel : vi], fr = v && frames[v.idx]; if (!fr || !fr.sim) return null;
        var hi = which === "zoom", M = v.hiM, sim = hi ? (M && v.hiOn ? M.sim : null) : fr.sim, pl = hi ? (M && M.plan) : fr.plan; if (!sim) return null;
        var sid = hi ? M.sid : fr.sid, rp = pl, ox = Math.floor((xmm - pl.xo0) / pl.px); if (ox < 0 || ox >= sim.Wo) return null;
        var out = {px: pl.px, y0: pl.yo0, db: [], sheet: []}, oy;
        for (oy = 0; oy < sim.Ho; oy++) {
          out.db.push(Math.round(sim.db[oy * sim.Wo + ox] * 100) / 100);
          var Y = pl.yo0 + (oy + 0.5) * pl.px, jx = Math.floor((xmm - rp.xr0) / rp.px), jy = Math.floor((Y - rp.yr0) / rp.px), q = -1;
          if (sid && jx >= 0 && jy >= 0 && jx < rp.W && jy < rp.H) { var st = sid[jy * rp.W + jx]; if (st < 65534 && geo.render && geo.render[st] === 1) q = st; }
          out.sheet.push(q);
        }
        return out;
      },
      sheetMm: function (st) { var a = sheetMm(); return a && st != null ? a[st] : null; },
      /* Q294 test hooks: the sheet under an image point (its local surface normal from the mesh -> the expected drawn thickness),
         the transducer as drawn, the probe pad, the bundles of a muscle and the 3-D fibre lines */
      sheetAt: function (vi, xmm, ymm, st) {
        var fr = frames[vi == null ? S.sel : vi]; if (!fr || st == null || st < 0) return null;
        var X = add(add(fr.O, mul(fr.pf.u, xmm)), mul(fr.pf.b, ymm)), n = LIB.cross(fr.pf.u, fr.pf.N), t0 = geo.tStart[st], t1 = geo.tStart[st + 1], P = geo.pos, I = geo.idx, acc = [0, 0, 0], ref = null, cnt = 0, k;
        var tmm = sheetMm()[st];
        var best = 1e9, cand = [];
        for (k = t0; k < t1; k++) {                                          // the triangles the image point lies on (point-to-triangle distance), not just near by centroid
          var a = 3 * I[3 * k], b = 3 * I[3 * k + 1], c = 3 * I[3 * k + 2], A0 = [P[a], P[a + 1], P[a + 2]], e1 = [P[b] - P[a], P[b + 1] - P[a + 1], P[b + 2] - P[a + 2]], e2 = [P[c] - P[a], P[c + 1] - P[a + 1], P[c + 2] - P[a + 2]];
          var nn = LIB.cross(e1, e2), l = len(nn); if (!(l > 0)) continue; nn = mul(nn, 1 / l);
          var w = sub(X, A0), dpl = LIB.dot(w, nn); if (Math.abs(dpl) > 3) continue;
          var q = sub(w, mul(nn, dpl)), d11 = LIB.dot(e1, e1), d12 = LIB.dot(e1, e2), d22 = LIB.dot(e2, e2), q1 = LIB.dot(q, e1), q2 = LIB.dot(q, e2), den = d11 * d22 - d12 * d12; if (!(den > 0)) continue;
          var bu = (d22 * q1 - d12 * q2) / den, bv = (d11 * q2 - d12 * q1) / den, out = Math.max(0, -bu) + Math.max(0, -bv) + Math.max(0, bu + bv - 1), dist = Math.abs(dpl) + out * Math.sqrt(Math.max(d11, d22));
          if (dist < 3) cand.push([dist, nn]); if (dist < best) best = dist;
        }
        cand.forEach(function (cq) { if (cq[0] > best + 1.0) return; var nn2 = cq[1]; if (!ref) ref = nn2; if (LIB.dot(nn2, ref) < 0) nn2 = mul(nn2, -1); acc = add(acc, nn2); cnt++; });
        if (!cnt) return null;
        var m = LIB.unit(acc), mn = Math.abs(LIB.dot(m, n)), f = Math.min(3, 1 / Math.sqrt(Math.max(1e-6, 1 - mn * mn))), mb = Math.abs(LIB.dot(m, fr.pf.b));
        var mp = LIB.unit(sub(m, mul(n, LIB.dot(m, n))));
        return {st: st, name: geo.names[st], t: tmm, m: m, tris: cnt, dist: best, obl: Math.acos(Math.min(1, Math.sqrt(Math.max(0, 1 - mn * mn)))) / DEG, inPlane: tmm * f, alongBeam: tmm * f / Math.max(1e-3, Math.abs(LIB.dot(mp, fr.pf.b))), mb: mb};
      },
      probeInfo: function (vi) { return probeInfo(vi); },
      /* Q383 test hooks: the drawn transducer on screen (hull, contact point), the hit test of a press, the history seat */
      probeTarget: function (slot) { var L = drawnProbes(), d = L.filter(function (q) { return q.slot === (slot || "A"); })[0] || L[0], o = d && probeOutline(d); return o ? {hull: o.hull, tip: o.tip, w: o.w, h: o.h, contact: contactOf(d), slot: d.slot} : null; },
      probeHit: function (x, y, touch) { return probeHit(x, y, !!touch); },
      histSeat: function () { return {pose: histPose, base: histBase}; },
      /* Q383: the scan workspace's central menu (#us-menu): open / close a group by key, list the groups */
      menu: {
        open: function (k) { var d = document.querySelector('#us-menu details[data-g="' + k + '"]'); if (d) d.open = true; return !!d; },
        close: function (k) { var d = document.querySelector('#us-menu details[data-g="' + k + '"]'); if (d) d.open = false; return !!d; },
        groups: function () { return Array.prototype.map.call(document.querySelectorAll("#us-menu details[data-g]"), function (d) { return {key: d.getAttribute("data-g"), open: d.open, title: d.querySelector("summary").textContent, n: d.querySelectorAll("button, input, select").length}; }); }
      },
      skinAt: function (x, y) { var r = api.ray({clientX: x, clientY: y}), h = r && LIB.skinHit(geo, r.o, LIB.unit(r.d), cutKeep()); return h ? h.point : null; },
      handles: function () { placeHandles(); var h = document.getElementById("us-hdl"), tip = probeTip(), grip = probeGrip(); return {shown: !!h && !h.hidden, tip: tip, grip: grip, tilt: S.mTilt, dir: S.mTiltDir, rot: S.rot, dragging: drag.on, moves: drag.moved}; },
      /* Q431: the local fibre direction of muscle sid at point p (atlas mm, the current pose): the same archFrame / fibreAt the image and the
         3-D fibre lines use; null without architecture data for that muscle (the caller then says it uses the mesh's long axis) */
      fibreDir: function (sid, p) {
        if (!geo || sid == null || sid < 0 || sid >= geo.n || classOf(sid) !== "muscle") return null;
        var ar = archOf(sid); if (!ar) return null;
        var f = LIB.fibreAt(ar, p[0], p[1], p[2]).slice();
        return {f: LIB.unit(f), t: ar.row ? ar.row.t || null : null, deg: Math.round(ar.p / DEG * 10) / 10, bundle: ar.bundle || null, key: ar.key || null};
      },
      bundles: function (re) {
        var rx = new RegExp(re, "i"), out = [], i;
        for (i = 0; i < geo.n; i++) {
          var id = String((geo.recs[i] && geo.recs[i].id) || ""); if (!rx.test(id) || classOf(i) !== "muscle") continue;
          var a = archOf(i); if (!a) { out.push({sid: i, id: id, generic: true}); continue; }
          if (a.bands) a.bands.forEach(function (b, j) { out.push({sid: i, id: id, band: j, name: b.name, a: b.a || a.a, pDeg: b.p / DEG, n: b.n, f0: b.f0, f1: b.f1, src: b.src}); });
          else out.push({sid: i, id: id, band: -1, name: a.bundle || a.key, a: a.a, pDeg: a.p / DEG, kind: a.kind, key: a.key, src: a.src});
        }
        return out;
      },
      fibreLines: function (sids) { var rec = [], g1 = new Geo(), g2 = new Geo(); fibreGeo(frames[S.sel] || frames[0] || null, 1, g1, g2, sids, rec); return rec; },
      bandCentre: function (sid, band) {                                   // a mesh point inside one bundle (its slab's vertex mean) -- for the fibre checks
        var a = archOf(sid); if (!a) return null; var v0 = geo.vStart[sid], v1 = geo.vStart[sid + 1], P = geo.pos, c = [0, 0, 0], n = 0, k;
        for (k = v0; k < v1; k++) {
          if (band >= 0 && a.bands) { var b = a.bands[band], bx = a.bax || a.w, lb = a.lb || a.lw, q = ((P[3 * k] - a.c[0]) * bx[0] + (P[3 * k + 1] - a.c[1]) * bx[1] + (P[3 * k + 2] - a.c[2]) * bx[2] - lb[0]) / ((lb[1] - lb[0]) || 1); if (q < b.f0 + 0.03 || q > b.f1 - 0.03) continue; }
          c[0] += P[3 * k]; c[1] += P[3 * k + 1]; c[2] += P[3 * k + 2]; n++;
        }
        return n ? mul(c, 1 / n) : null;
      },
      cineStatus: function () { return {active: contState.active, pos: contState.pos, dir: contState.dir, measMs: contState.measMs, fpsActual: contState.fpsActual}; },
      /* one-off frame for tests / timing: spec {tilt, dir, off, rot, maxDim} -> Promise(frame) */
      frameNow: function (spec, q) { return loadTable().then(function () { return computeFrame(Object.assign({id: 0, tilt: 0, dir: 0, off: 0, label: "test"}, spec), q || {maxDim: 480, maxLines: 256}, null); }); },
      screenOf: function (p) { return api.toScreen(p); }, focusOn: function (p, d) { api.focus(p, d); }, view: function () { return api.view(); },
      overlayStats: function () { return overlay && overlay.stat ? overlay.stat() : {objects: 0, tris: {}, inScene: 0}; },   // Q473
      overlayItems: function () { var it = overlayItems(); return it ? it.map(function (x) { return [x[0], x[1].count()]; }) : null; },
      /* Q267 test hooks */
      setAb: function (on) { return loadTable().then(function () { setAb(on); return S.ab; }); },
      mirrorB: function () { mirrorBtoA(); },
      setPlaceSlot: function (slot) { S.placeSlot = slot === "B" ? "B" : "A"; syncUi(); },
      exam: function (key, mode) { return loadTable().then(function () { return applyExam(key, mode); }); }, exams: function () { return EXAMS.map(function (d) { return d.key; }); },   // Q407 test hooks
      applyPreset: function (key) { return loadTable().then(function () { applyPreset(key); return {preset: S.preset, wizard: ui.wizard && !ui.wizard.hidden, status: ui.status.textContent}; }); },
      wizardOptions: function () { return pendingCands.slice(0, 200).map(function (c) { return {sid: c.sid, name: c.name}; }); },
      pickWizard: function (sid) { var c = pendingCands.filter(function (x) { return x.sid === sid; })[0]; if (!c) return false; placeAtStructure(c.sid, "A"); hideWizard(); refresh(true); setCine(true); return true; },
      dismissWizard: function () { hideWizard(); },
      thicknessAt: function (vi) { var v = views[vi == null ? S.sel : vi]; return v && v.hover ? ui.thick.textContent : null; },
      classOf: function (sid) { return classOf(sid); },
      overlayLang: function () { return modeHe() ? "he" : "en"; },  // Q273 test hook: the language of the UI labels drawn into the B-mode image
      /* Q289 test hooks: CINE motion types + the clean full-screen view */
      motion: function (k) { return loadTable().then(function () { chooseMotion(k); return S.motion; }); },
      motionState: function () {
        var m = mPath;
        return {motion: S.motion, building: mBuilding, active: contState.active, cine: S.cine, pos: contState.pos, dir: contState.dir, done: !!(m && m.done), info: mInfo,
          opts: {back: S.mBack, loop: S.mLoop, rev: S.mRev, speed: S.mSpeed, plane: S.mPlane, extAuto: S.extAuto, extCm: S.extCm},
          path: m ? {kind: m.kind, unit: m.unit, total: m.total, n: m.samples.length, skipped: m.skipped || 0, plane: m.plane, win: m.win, sid: m.sid == null ? -1 : m.sid, name: m.name || "",
            region: {kind: m.region.kind, name: m.region.name, len: m.region.len, a: m.region.a}} : null};
      },
      pathSamples: function () { return mPath ? mPath.samples.map(function (q) { return {P: q.P, N: q.N, u: q.u, s: q.s, depth: q.depth == null ? null : q.depth}; }) : null; },
      fs: function (on) { setFs(on); return fs.on; },
      /* Q291 test hook: the B-mode kernel re-run on the selected frame's own body raster at any frequency (also off the 1-MHz grid, e.g.
         7.5 for the old preset), best of `reps` runs -> {ms, nonFinite, mean dB, image checksum}; nothing on screen changes */
      simAt: function (freq, reps) {
        var fr = frames[S.sel] || frames[0]; if (!fr || !fr.lab) return null;
        var best = 1e9, r = null, k, bad = 0, sum = 0, n = 0, h = 0;
        for (k = 0; k < Math.max(1, reps || 1); k++) { var t0 = performance.now(); r = LIB.simulate(simOpts(fr, {freq: freq})); best = Math.min(best, performance.now() - t0); }
        for (k = 0; k < r.db.length; k++) { var v = r.db[k]; if (!isFinite(v)) { bad++; continue; } if (v > -200) { sum += v; n++; } h = (h * 31 + Math.round(v * 4)) | 0; }
        return {ms: best, nonFinite: bad, mean: n ? sum / n : null, sum: h, nS: r.nS, nL: r.nL, Wo: r.Wo, Ho: r.Ho, ds: fr.plan.ds, px: fr.plan.px};
      },
      archInfo: function (sid) { var a = archOf(sid); return a ? {key: a.key, kind: a.kind, type: a.row.t, p: a.row.p, sheets: a.sheets.map(function (x) { return {ax: x.ax, off: x.off, s0: x.s0, s1: x.s1, id: x.id}; }), bands: a.bands, la: a.la, lw: a.lw, lt: a.lt, a: a.a, w: a.w, t: a.t, c: a.c, label: archLabel(sid)} : {generic: true, label: archLabel(sid)}; },
      fibreAt: function (sid, p) { var a = archOf(sid); return a ? {f: LIB.fibreAt(a, p[0], p[1], p[2]).slice(), sep: a._sep, band: a._band} : null; },
      imageMuscles: function () { return imageMuscles(frames[S.sel], 6).map(function (q) { return {sid: q, id: geo.recs[q] && geo.recs[q].id, arch: !!archOf(q)}; }); },
      /* Q440 test hooks */
      q440: {
        state: function () { var pg = S.open ? pinOverlay() : [], nt = 0; pg.forEach(function (g) { nt += g.count() / 3; });
          return {tx: JSON.parse(JSON.stringify(TX)), pins: PINS.slice(), frozen: pulse.frozen, phase: pulsePhase(), cine: S.cine, pin3dTris: nt, pin3dShown: ovPinKey !== "" && ovPinKey === pinGeoKey}; },
        boxes: function (grp, vi) {                                         // the bounding box (output px) of every structure of a group in the image
          var fr = hookFr(vi), q = frameTx(fr); if (!q) return [];
          var bx = {}; for (var k = 0; k < q.os.length; k++) { var s = q.os[k]; if (s < 0 || grpKey(s) !== grp) continue; var x = k % q.Wo, y = (k - x) / q.Wo, b = bx[s] || (bx[s] = [x, y, x, y, 0]); if (x < b[0]) b[0] = x; if (y < b[1]) b[1] = y; if (x > b[2]) b[2] = x; if (y > b[3]) b[3] = y; b[4]++; }
          return Object.keys(bx).map(function (s) { return {sid: +s, id: recId(+s), box: bx[s].slice(0, 4), n: bx[s][4]}; });
        },
        setLabels: function (m) { setLblMode(m); return TX.mode; }, setFont: function (px) { setFont(px); return TX.font; }, setClass: function (k, st) { setCls(k, st); return TX.cls[k]; },
        pin: function (x) { var s = typeof x === "number" ? x : sidOfId(x); if (s < 0) return false; if (PINS.indexOf(recId(s)) < 0) togglePin(s); return PINS.slice(); },
        unpin: function (id) { setPins(PINS.filter(function (z) { return z !== id; })); return PINS.slice(); }, clearPins: function () { setPins([]); return PINS.slice(); },
        labels: function (vi) { var v = views[vi == null ? S.sel : vi]; return v && v.lbl ? v.lbl.map(function (l) { return Object.assign({}, l); }) : []; },
        tip: function (vi) { var v = views[vi == null ? S.sel : vi]; return v ? v.txTip : null; },
        inImage: function (vi) { var fr = hookFr(vi), q = frameTx(fr); return q ? q.list.map(function (it) { return {sid: it.sid, id: recId(it.sid), n: it.n, grp: grpKey(it.sid), name: fullName(it.sid), abbr: abbrName(it.sid)}; }) : []; },
        tintStats: function (vi) { var fr = hookFr(vi); if (!fr) return null; tintCanvas(fr); return fr.q440 && fr.q440.tintN ? Object.assign({}, fr.q440.tintN) : {pin: 0, tint: 0, dim: 0, outline: 0}; },
        grp: function (sid) { return grpKey(sid); },
        pulse: function (on, hr) { setPulse(on, hr); return {on: TX.pulse, hr: TX.hr}; },
        pulseState: function (vi) { var fr = hookFr(vi), regs = fr && fr.sim ? artRegions(fr) : [];
          return {on: TX.pulse, frozen: pulse.frozen, running: pulseRunning(), hr: TX.hr, phase: pulsePhase(), wave: pulseWave(pulsePhase(), TX.hr), t: pulse.t, lvet: lvetS(TX.hr), female: FEMALE,
            arteries: regs.map(function (R) { return {sid: R.sid, id: R.id, rel: R.rel, D0mm: R.D0mm, R: R.R, box: [R.x0, R.y0, R.w, R.h], last: R.last}; })}; },
        wave: function (ph, hr) { return pulseWave(ph, hr || TX.hr); },
        tap: function (vi, x, y) { var v = views[vi == null ? S.sel : vi]; if (!v) return null; var r = v.wrap.getBoundingClientRect(); return txTap(v, {clientX: r.left + x, clientY: r.top + y}); },
        placeAt: function (id) { var s = sidOfId(id); if (s < 0 || !placeAtStructure(s, "A")) return false; S.sel = 0; refresh(true); return true; },
        pngKeyPx: function () { var v = views[S.sel], c = document.createElement("canvas"); c.width = 300; c.height = 200; return pngWithKey(c, v, 1).height - 200; },   // Q465: the key's height under a saved PNG
        fsButtons: function () { return {bar: fs.play ? fs.play.textContent : null, pill: fs.p3 ? fs.p3.textContent : null, pillShown: !!(fs.p3 && !fs.p3.hidden && fs.on)}; }
      },
      /* Q479: the ranked structure search (also used by the needle tool's injection section) and test hooks */
      gapAt: function (vi, x, y) { var v = views[vi == null ? S.sel : vi], f = v && shownFr(v); return f ? gapAt(f, x, y) : null; },   // Q481
      rankStructs: function (items, q) { return rankStructs(items, q); }, probeSide: function () { return probeSide(); },
      q479: function () { var v = views[S.sel], f = v && shownFr(v); return {place: TX.place, reseat: !!contState.reseat, building: mBuilding, dragging: drag.on, live: !!livePose, fresh: !!f && f.pk === poseSig(), O: f ? f.O.slice() : null, u: f ? f.pf.u.slice() : null, N: f ? f.pf.N.slice() : null, miss: ((v && v.miss) || []).map(recId), frozen: frzOn(), hist: frz.hist.map(function (h) { return h.pos; }), at: frz.i, frzBusy: frz.busy, region: v && v.reg ? {x: v.reg.x, y: v.reg.y, w: v.reg.w, h: v.reg.h, g: v.reg.g} : null, info: v && v.info ? v.info.slice() : [], vbox: v ? v.vbox : null, mark: v && v.wmBox ? {lift: v.wmLift, box: v.wmBox} : null}; },
      setTextPlace: function (p) { setPlace(p); return TX.place; },
      fsState: function () { return {on: fs.on, lay: fs.el ? fs.el.getAttribute("data-lay") : null, idle: document.body.classList.contains("fs-idle"), sheet: !!(fs.sheet && !fs.sheet.hidden)}; }
    };
    return {};
  }

  /* Q483: this tool's explanations as info boxes (viewer/infobox/): a row with an arrow at its side, folded on a phone */
  if (G.NMSKInfoBox) G.NMSKInfoBox.add([
    {sel: ".us-info", key: "us-info", h3: 1, desk: 0, badge: 0},
    {sel: ".us-legend3d", key: "us-legend", one: 1, t: "What the lines in the 3-D view mean", badge: 0},
    {sel: ".us-hint", key: "us-hint", one: 1, t: "The probe was placed for you", badge: ["simulated"]},
    {sel: "details.tx-src", key: "us-src", det: 1},
    {sel: ".us-tx .tx-sub", key: "us-sub"},
    {sel: "#us-menu .mm-note", key: "us-note", t: "על הבדיקה הזו"}]);
  G.NMSKUltrasoundAddon = {attach: function (api, shared) { return attachUltrasound(api, shared); }, VERSION: VERSION};
})(typeof window !== "undefined" ? window : globalThis);
