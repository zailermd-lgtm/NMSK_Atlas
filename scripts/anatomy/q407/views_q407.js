() => {
  /* Q407 audit views: a structure of the page, probe along (long) or across (trans) its own long axis, seated from outside.
     out = from a reference (bone centroid / the body axis at that height) to the target, perpendicular to the structure axis. */
  const U = window.NMSKUltrasound, L = window.NMSKUltrasoundLib, geo = U.geo();
  const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]], mul = (a, s) => [a[0] * s, a[1] * s, a[2] * s];
  const dot = L.dot, cross = L.cross, unit = L.unit;
  const find = re => { const rx = new RegExp(re); for (let i = 0; i < geo.n; i++) { const id = String((geo.recs[i] && geo.recs[i].id) || ''); if (rx.test(id)) return i; } return -1; };
  const verts = (sid, step) => { const out = [], v0 = geo.vStart[sid], v1 = geo.vStart[sid + 1]; for (let k = v0; k < v1; k += (step || 1)) out.push([geo.pos[3 * k], geo.pos[3 * k + 1], geo.pos[3 * k + 2]]); return out; };
  const cen = sid => { const v = verts(sid); let c = [0, 0, 0]; v.forEach(p => { c = add(c, p); }); return mul(c, 1 / v.length); };
  const axis = sid => L.pcaAxis(geo.pos, geo.vStart[sid], geo.vStart[sid + 1]).a;
  const perp = (v, a) => sub(v, mul(a, dot(v, a)));
  const bb = geo.bodyBox, mid = [(bb.lo[0] + bb.hi[0]) / 2, 0, (bb.lo[2] + bb.hi[2]) / 2];
  function site(o) {
    const m = find(o.re); if (m < 0) return {err: 'missing ' + o.re};
    const ax = o.axisRe ? axis(find(o.axisRe)) : axis(m);
    const vs = verts(m), q = vs.map(p => dot(p, ax)), lo = Math.min(...q), hi = Math.max(...q), want = lo + (o.frac == null ? 0.5 : o.frac) * (hi - lo);
    let c = cen(m); const near = vs.filter(p => Math.abs(dot(p, ax) - want) < 6); if (near.length) { c = [0, 0, 0]; near.forEach(p => { c = add(c, p); }); c = mul(c, 1 / near.length); }
    let ref; if (o.refRe) { const r = find(o.refRe); if (r < 0) return {err: 'missing ' + o.refRe}; ref = cen(r); } else ref = [mid[0], c[1], mid[2]];
    let out = o.out ? o.out : unit(perp(sub(c, ref), ax));
    if (o.anterior) { out = o.anterior; }
    return {T: c, out: out, u: o.mode === 'long' ? unit(perp(ax, out)) : unit(cross(out, ax)), freq: o.freq, depthCm: o.depthCm, sid: m};
  }
  const S = {
    forearm_fds_trans: {re: '^flexor_digitorum_superficialis_r$', refRe: '^radius_r$', axisRe: '^radius_r$', mode: 'trans', frac: 0.4, freq: 12, depthCm: 3.5},
    forearm_fds_long: {re: '^flexor_digitorum_superficialis_r$', refRe: '^radius_r$', axisRe: '^radius_r$', mode: 'long', frac: 0.4, freq: 12, depthCm: 3.5},
    biceps_trans: {re: '^biceps_brachii_r$', refRe: '^humerus_r$', axisRe: '^humerus_r$', mode: 'trans', frac: 0.55, freq: 10, depthCm: 4},
    biceps_long: {re: '^biceps_brachii_r$', refRe: '^humerus_r$', axisRe: '^humerus_r$', mode: 'long', frac: 0.55, freq: 10, depthCm: 4},
    rf_trans: {re: '^rectus_femoris_r$', refRe: '^femur_r$', axisRe: '^femur_r$', mode: 'trans', frac: 0.5, freq: 10, depthCm: 5.5},
    rf_long: {re: '^rectus_femoris_r$', refRe: '^femur_r$', axisRe: '^femur_r$', mode: 'long', frac: 0.5, freq: 10, depthCm: 5.5},
    vl_fascia_lata_trans: {re: '^vastus_lateralis_r$', refRe: '^femur_r$', axisRe: '^femur_r$', mode: 'trans', frac: 0.5, freq: 10, depthCm: 5},
    gastroc_trans: {re: '^gastrocnemius_r$', refRe: '^tibia_r$', axisRe: '^tibia_r$', mode: 'trans', frac: 0.45, freq: 8, depthCm: 6},
    gastroc_long: {re: '^gastrocnemius_r$', refRe: '^tibia_r$', axisRe: '^tibia_r$', mode: 'long', frac: 0.45, freq: 8, depthCm: 6},
    tib_ant_crural_trans: {re: '^tibialis_anterior_r$', refRe: '^fibula_r$', axisRe: '^tibia_r$', mode: 'trans', frac: 0.5, freq: 10, depthCm: 4},
    achilles_long: {re: '^zan_calcaneal_tendon_r$', refRe: '^tibia_r$', axisRe: '^tibia_r$', mode: 'long', frac: 0.35, freq: 12, depthCm: 3},
    achilles_trans: {re: '^zan_calcaneal_tendon_r$', refRe: '^tibia_r$', axisRe: '^tibia_r$', mode: 'trans', frac: 0.35, freq: 12, depthCm: 3},
    supraspinatus_long: {re: '^supraspinatus_r$', refRe: '^scapula_r$', mode: 'long', frac: 0.85, freq: 12, depthCm: 3.5},
    thyroid_trans: {re: '^zan_thyroid_gland$', refRe: '^zan_vertebra_c6$', mode: 'trans', axisRe: null, frac: 0.5, freq: 12, depthCm: 4},
    carotid_trans: {re: '^zan_right_common_carotid_artery$', refRe: '^zan_vertebra_c5$', mode: 'trans', frac: 0.7, freq: 10, depthCm: 4},
    femoral_trans: {re: '^zan_femoral_artery_r$', refRe: '^femur_r$', mode: 'trans', frac: 0.92, freq: 10, depthCm: 4},
    liver_trans: {re: '^zan_liver$', refRe: '^zan_vertebra_l1$', mode: 'trans', frac: 0.5, freq: 4, depthCm: 14},
    rectus_abd_trans: {re: '^rectus_abdominis_r$', refRe: '^zan_vertebra_l2$', mode: 'trans', frac: 0.6, freq: 10, depthCm: 4},
    tibia_bone_trans: {re: '^tibia_r$', mode: 'trans', frac: 0.5, freq: 12, depthCm: 3},
    carpal_trans: {re: '^flexor_retinaculum_r$', refRe: '^(zan_)?capitate(_bone)?_r$', axisRe: '^radius_r$', mode: 'trans', frac: 0.5, freq: 15, depthCm: 2.5}
  };
  const b64 = u8 => { let s = ''; for (let i = 0; i < u8.length; i += 32768) s += String.fromCharCode.apply(null, u8.subarray(i, Math.min(u8.length, i + 32768))); return btoa(s); };
  async function capture(nm, extra, q) {
    const v = site(S[nm]); if (v.err) return v;
    const h = U.placeRay(add(v.T, mul(v.out, 400)), mul(v.out, -1)); if (!h) return {err: 'no skin'};
    const u0 = L.probeFrame(h.N, L.REF.long, 0, 0, 0).u, ud = unit(perp(v.u, h.N)), rot = (Math.atan2(dot(cross(u0, ud), h.N), dot(u0, ud)) * 180 / Math.PI + 360) % 360;
    U.set({probe: 'linear'}); U.set(Object.assign({refKey: 'long', rot: rot, freq: v.freq, depthCm: v.depthCm, focusCm: v.depthCm * 0.5, gain: 0, dr: 60, tgc: 0, mTilt: 0, speckle: true, textures: true, reverb: true, noise: false}, extra || {}));
    const fr = await U.frameNow(Object.assign({}, (extra && extra.spec) || {}), q || {maxDim: 480, maxLines: 256});
    const sim = fr.sim, gray = L.toGray(sim.db, U.table().global.display_ref_fraction, 0, 60), meta = {};
    const seen = {}; for (let i = 0; i < fr.sid.length; i += 2) seen[fr.sid[i]] = 1;
    Object.keys(seen).forEach(k => { const q = +k; if (q < geo.n) meta[q] = [(geo.recs[q] && geo.recs[q].id) || '', geo.render ? geo.render[q] : 0, U.sheetMm(q) || 0, U.classOf(q)]; });
    return {P: h.P, N: h.N, rot: rot, Wo: sim.Wo, Ho: sim.Ho, W: fr.plan.W, H: fr.plan.H, plan: fr.plan, freq: v.freq, depthMm: v.depthCm * 10, contact: sim.contact, axFw: sim.axFw, lat5: sim.latFw(5), lat15: sim.latFw(15),
      u: fr.pf.u, b: fr.pf.b, O: fr.O, stats: sim.stats, target: v.sid,
      gray: b64(new Uint8Array(gray.buffer)), db: b64(new Uint8Array(sim.db.buffer)), lab: b64(fr.lab), sid: b64(new Uint8Array(fr.sid.buffer, fr.sid.byteOffset, fr.sid.byteLength)), ids: meta,
      keys: window.NMSKImaging.table().classes.map(c => c.key)};
  }
  window.Q407V = {names: Object.keys(S), capture};
}
