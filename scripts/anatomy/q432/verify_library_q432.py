#!/usr/bin/env python3
"""Q432: the memory library -- save the set-up, the plans and their numbers as an item (state + image + 3-D file + text), open it again,
export / import it as a ZIP. Base pages (Base M / Base F).

Owner, 2026-12-08 (translated): "It should be possible to save a model of calculations and plans and the like into a memory library.
An image file / 3-D file + text file."

Checked in headless Chromium (software rendering) on a built page carrying the current viewer modules and private add-ons:
  * the library's entry is in the control bar (Favorites group) and in Settings; the panel opens, is a window (NMSKWin: handle,
    minimize, its own close), and on the screen it stays out of the Q410 figure window; no horizontal overflow;
  * a state is set through the page's own controls / APIs: marked structures, a camera turned and zoomed, an injection
    plan (entry + tip on a muscle, a saved point, a tissue marked "on the way"); "save" with a title / note / tags (real typing + click);
  * the item's image is a real PNG (decoded, the 3-D view not blank), its model.glb is valid glTF 2.0 binary (header, JSON chunk,
    BIN chunk, every accessor inside its bufferView, POSITION min / max true, vertex count > 0, the plan's needle path as a PLAN node,
    every anatomy node a real structure id of the page), its text holds the title, the note, the marked names, the path length and
    tip-to-entry numbers exactly as the needle tool reports them;
  * the state is changed (camera, marks, card, needle cleared), the item is opened with a real click: the snapshot equals the saved one
    (history providers + library providers, canonical JSON), camera / marks / needle entry + tip / saved point / marked tissue checked
    one by one; one Undo takes the restore back;
  * Export -> the ZIP is read HERE with Python's zipfile (CRC checked) -> state.json / image.png / model.glb / notes.txt; the item is
    deleted with a real click + confirm; the ZIP is imported through the file input; the imported item opens to the same state;
  * Export all / import all (two items, one ZIP); the item size cap gives the "export without saving" path; a state from the other
    model is refused with a message;
  * storage blocked (indexedDB throws, localStorage throws): the page still starts, the library says so, saving keeps the item for the
    session and export still gives a valid ZIP; no page errors.

    python3 scripts/anatomy/q432/verify_library_q432.py <build dir> [--size 1400x800] [--shots DIR] [--skip-blocked]
Prints Q432_LIBRARY_OK when every check passes.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import socket
import struct
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

from playwright.sync_api import sync_playwright

ARGS = ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
MUSCLES = ["biceps_brachii_r", "brachialis_r", "gastrocnemius_r", "deltoid_r", "biceps_brachii_l"]
BLOCK = """(() => {
  try { Object.defineProperty(window, 'indexedDB', {configurable: true, get() { throw new DOMException('blocked by the test', 'SecurityError'); }}); } catch (e) {}
  try { Object.defineProperty(window, 'localStorage', {configurable: true, get() { throw new DOMException('blocked by the test', 'SecurityError'); }}); } catch (e) {}
})();"""


def serve(d):
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close()
    srv = subprocess.Popen([sys.executable, "-m", "http.server", str(p), "--bind", "127.0.0.1", "-d", str(d)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1); return srv, p


PROBE = r"""async ([phase, arg]) => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const L = window.NMSKLibrary, T = window.NMSKClinicalTool, N = window.NeedlePath, H = window.NMSKHistory, SC = window.NMSKSelectCtl;
  const Q = s => document.querySelector(s), QA = s => Array.from(document.querySelectorAll(s));
  const vis = e => { if (!e || e.hidden) return false; const s = getComputedStyle(e); if (s.display === 'none' || s.visibility === 'hidden') return false; const r = e.getBoundingClientRect(); return r.width > 4 && r.height > 4; };
  const canon = v => Array.isArray(v) ? '[' + v.map(canon).join(',') + ']' : (v && typeof v === 'object') ? '{' + Object.keys(v).sort().map(k => JSON.stringify(k) + ':' + canon(v[k])).join(',') + '}' : JSON.stringify(v === undefined ? null : v);
  const b64 = async blob => { const u = new Uint8Array(await blob.arrayBuffer()); let s = ''; for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode.apply(null, u.subarray(i, i + 32768)); return btoa(s); };
  if (phase === 'ready') return {lib: L.state(), storage: L.storage(), providers: L.providers(), clin: !!T};
  if (phase === 'entries') {
    const G = window.NMSKGroups; let inBar = false;
    if (G && G.members) { try { inBar = JSON.stringify(G.members('favorites')).indexOf('ספריית זיכרון') >= 0; } catch (e) {} }
    return {inBar, settings: !!Q('#lib-set-open') || null};
  }
  if (phase === 'openBar') {   // the Favorites group's sheet, then the library member, with clicks on the real buttons
    const G = window.NMSKGroups; G.open('favorites'); await sleep(600);
    const b = QA('button').filter(x => vis(x) && /ספריית זיכרון/.test(x.textContent || ''))[0];
    if (!b) return {ok: false};
    b.click(); await sleep(900); return {ok: vis(Q('#nm-lib'))};
  }
  if (phase === 'settingsRow') {
    const Ly = window.NMSKLayout; Ly.open(); await sleep(1300);
    const r = Q('#lib-set-open'); const shown = vis(r); if (Ly.close) Ly.close(); await sleep(300); return shown;
  }
  if (phase === 'panel') {
    const p = Q('#nm-lib'); if (!p) return null;
    const r = p.getBoundingClientRect(), fw = window.NMSKLayout && NMSKLayout.figureWindow ? NMSKLayout.figureWindow() : null;
    const W = window.NMSKWin ? NMSKWin.state().wins.filter(w => w.key === 'library')[0] || null : null;
    const btns = QA('#nm-lib button').filter(vis).map(b => { const q = b.getBoundingClientRect(); return {t: (b.textContent || '').trim(), h: q.height, w: q.width}; });
    return {vis: vis(p), r: {l: r.left, t: r.top, r: r.right, b: r.bottom, w: r.width, h: r.height}, fw, win: W, vw: innerWidth, vh: innerHeight,
            scrollW: document.documentElement.scrollWidth, btns, storageLine: (Q('#lib-storage') || {}).textContent || ''};
  }
  if (phase === 'setState') {
    // marks + an open card (the selection controller's public API), an injection plan (the needle tool's harness API)
    let id = null; for (const m of arg) if (T.byId[m] && T.byId[m].length) { id = m; break; }
    if (!id) return {err: 'no muscle'};
    const i = T.byId[id][0], r = T.recs[i], c = [0, 1, 2].map(k => (r.bmin[k] + r.bmax[k]) / 2);
    const marks = [id].concat(T.recs.filter(x => x.cat === 'bone' && x.side === r.side).slice(0, 2).map(x => x.id));
    SC.markIds(marks, true, true, false); await sleep(400);
    H.commit();
    N.toggle(true); await sleep(300);
    const sx = r.side === 'l' ? 1 : -1, E = [c[0] + sx * 45, c[1] + 6, c[2] + 25], Tp = c.slice();
    N.setPoints(E, Tp, null, id); await sleep(600);
    const sp = N.addSavedPoint();
    N.setPoints([E[0], E[1] + 8, E[2]], [Tp[0], Tp[1] + 5, Tp[2]], null, id); await sleep(500);
    const nb = T.recs.filter(x => (x.cat === 'nerve' || x.cat === 'vessel') && Math.hypot(...[0, 1, 2].map(k => (x.bmin[k] + x.bmax[k]) / 2 - c[k])) < 120).slice(0, 1);
    if (nb.length) T.keepMark(T.byId[nb[0].id][0], true);
    await sleep(800); H.commit();
    return {id, marks, saved: !!sp, keep: nb.map(x => x.id), report: N.report()};
  }
  if (phase === 'snap') return L.snapshot();
  if (phase === 'type') { const e = Q(arg[0]); e.focus(); return true; }
  if (phase === 'items') return await L.items();
  if (phase === 'waitItems') { const t0 = Date.now(); while (Date.now() - t0 < 240000) { const it = await L.items(); if (it.length >= arg) return it; await sleep(500); } return await L.items(); }
  if (phase === 'msg') return L.state().msg;
  if (phase === 'png') {
    const it = await L.get(arg); if (!it || !it.png) return null;
    const bm = await createImageBitmap(it.png), c = document.createElement('canvas'); c.width = bm.width; c.height = bm.height;
    const g = c.getContext('2d'); g.drawImage(bm, 0, 0);
    const d = g.getImageData(0, 0, c.width, Math.max(1, c.height - 44)).data; let n = 0, s = 0, s2 = 0;
    for (let k = 0; k < d.length; k += 4 * 97) { const y = 0.2126 * d[k] + 0.7152 * d[k + 1] + 0.0722 * d[k + 2]; n++; s += y; s2 += y * y; }
    const sig = new Uint8Array(await it.png.slice(0, 8).arrayBuffer());
    return {w: bm.width, h: bm.height, bytes: it.png.size, sig: Array.from(sig), mean: s / n, sd: Math.sqrt(Math.max(0, s2 / n - (s / n) * (s / n))), captured: it.captured, thumb: (it.thumb || '').slice(0, 22)};
  }
  if (phase === 'blob') { const it = await L.get(arg[0]); const b = it && it[arg[1]]; return b ? await b64(b) : null; }
  if (phase === 'ids') { const ids = {}; T.recs.forEach(r => { ids[r.id] = 1; }); return Object.keys(ids); }
  if (phase === 'txt') { const it = await L.get(arg); return it ? it.txt : null; }
  if (phase === 'change') {
    SC.clear ? SC.clear() : SC.restore({marks: []}); await sleep(300);
    N.clear(); N.clearSavedPoints(); T.keepClear(); await sleep(300);
    H.commit(); return L.snapshot();
  }
  if (phase === 'clickItem') {   // a real click on an item's button (arg: [id, action])
    const b = Q(`#nm-lib .lib-it[data-id="${arg[0]}"] button[data-a="${arg[1]}"]`); if (!b) return false;
    b.scrollIntoView({block: 'center'}); return true;
  }
  if (phase === 'compare') {
    const a = arg, b = L.snapshot();
    const keys = {}; Object.keys(a.history || {}).forEach(k => { if (canon(a.history[k]) !== canon((b.history || {})[k])) keys['h.' + k] = [a.history[k], (b.history || {})[k]]; });
    Object.keys(a.lib || {}).forEach(k => { if (canon(a.lib[k]) !== canon((b.lib || {})[k])) keys['l.' + k] = [a.lib[k], (b.lib || {})[k]]; });
    const sub = {}; Object.keys(keys).forEach(k => { const [x, y] = keys[k]; if (x && y && typeof x === 'object' && !Array.isArray(x)) Object.keys(Object.assign({}, x, y)).forEach(f => { if (canon(x[f]) !== canon(y[f])) sub[k + '.' + f] = [x[f], y[f]]; }); else sub[k] = [x, y]; });
    return {same: L.same(a, b), diff: Object.keys(keys), detail: JSON.stringify(sub).slice(0, 1500)};
  }
  if (phase === 'undo') { const before = L.snapshot(); H.undo(); await sleep(1500); const after = L.snapshot(); return {changed: !L.same(before, after), canRedo: H.canRedo()}; }
  if (phase === 'redo') { H.redo(); await sleep(1500); return true; }
  if (phase === 'exportOne') { const b = await L.exportBlob(arg); return b ? await b64(b) : null; }
  if (phase === 'exportAll') { const r = await L.exportAllBlob(); return {n: r.n, b64: await b64(r.blob)}; }
  if (phase === 'importB64') { const s = atob(arg), u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return await L.importBlob(new Blob([u])); }
  if (phase === 'removeAll') { for (const it of await L.items()) await L.remove(it.id); return (await L.items()).length; }
  if (phase === 'openApi') { return await L.openItem(arg); }
  if (phase === 'restoreOther') { const s = L.snapshot(); s.model = s.model === 'base_m' ? 'base_f' : 'base_m'; try { await L.restore(s); return 'restored'; } catch (e) { return String(e.message); } }
  if (phase === 'cap') { L.cap(arg); return true; }
  if (phase === 'save') { const r = await L.save(arg); return {ok: r.ok, reason: r.reason || null, id: r.id || null, pending: L.pending(), msg: L.state().msg, pexp: vis(Q('#lib-pexp'))}; }
  if (phase === 'minimize') {
    const W = window.NMSKWin; if (!W) return null; W.minimize('library', true); await sleep(700);
    const p = Q('#nm-lib'), h1 = p.getBoundingClientRect().height, body = vis(Q('#nm-lib .lib-body'));
    W.minimize('library', false); await sleep(700);
    return {h1, body, h2: p.getBoundingClientRect().height, back: vis(Q('#nm-lib .lib-body'))};
  }
  if (phase === 'close') { const x = Q('#nm-lib-x'); x.click(); await sleep(500); return !vis(Q('#nm-lib')); }
  return {err: 'phase?'};
}"""


def glb_check(raw: bytes, ids: set):
    """An independent reader of the GLB container (no glTF library): header, chunks, accessors vs bufferViews, POSITION bounds."""
    out = {"ok": False}
    if len(raw) < 28: out["why"] = "short"; return out
    magic, ver, total = struct.unpack_from("<III", raw, 0)
    out.update(magic=hex(magic), ver=ver, total=total, size=len(raw))
    if magic != 0x46546C67 or ver != 2 or total != len(raw): out["why"] = "header"; return out
    jl, jt = struct.unpack_from("<II", raw, 12)
    if jt != 0x4E4F534A or jl % 4: out["why"] = "json chunk"; return out
    J = json.loads(raw[20:20 + jl].decode("utf-8"))
    o = 20 + jl
    bl, bt = struct.unpack_from("<II", raw, o)
    if bt != 0x004E4942: out["why"] = "bin chunk"; return out
    binc = raw[o + 8:o + 8 + bl]
    if J["asset"]["version"] != "2.0" or J["buffers"][0]["byteLength"] > bl: out["why"] = "asset / buffer"; return out
    size = {5126: 4, 5123: 2, 5125: 4}; comp = {"VEC3": 3, "SCALAR": 1}
    verts = 0; bad = []
    for k, a in enumerate(J["accessors"]):
        v = J["bufferViews"][a["bufferView"]]
        need = a["count"] * size[a["componentType"]] * comp[a["type"]]
        if need > v["byteLength"] or v["byteOffset"] + v["byteLength"] > bl or v["byteOffset"] % 4: bad.append(k)
    for m in J["meshes"]:
        for pr in m["primitives"]:
            pa = J["accessors"][pr["attributes"]["POSITION"]]; verts += pa["count"]
            v = J["bufferViews"][pa["bufferView"]]
            xs = struct.unpack_from("<%df" % (pa["count"] * 3), binc, v["byteOffset"])
            lo = [min(xs[c::3]) for c in range(3)]; hi = [max(xs[c::3]) for c in range(3)]
            if any(abs(lo[c] - pa["min"][c]) > 1e-3 or abs(hi[c] - pa["max"][c]) > 1e-3 for c in range(3)): bad.append("minmax " + m["name"])
            ia = J["accessors"][pr["indices"]]; iv = J["bufferViews"][ia["bufferView"]]
            ix = struct.unpack_from("<%dH" % ia["count"], binc, iv["byteOffset"])
            if ix and max(ix) >= pa["count"]: bad.append("index " + m["name"])
    nodes = J["nodes"]; root = nodes[J["scenes"][0]["nodes"][0]]
    anat = [n for n in nodes if (n.get("extras") or {}).get("kind") == "anatomy"]
    plan = [n for n in nodes if str(n.get("name", "")).startswith("PLAN ")]
    out.update(ok=not bad, bad=bad[:5], verts=verts, meshes=len(J["meshes"]), anat=len(anat), plan=[n["name"] for n in plan],
               unknown=[n["extras"]["id"] for n in anat if n["extras"]["id"] not in ids][:5], root_scale=root.get("scale"), info=J.get("extras"))
    return out


def zip_read(b64: str):
    raw = base64.b64decode(b64)
    z = zipfile.ZipFile(io.BytesIO(raw))
    bad = z.testzip()
    return raw, {n: z.read(n) for n in z.namelist()}, bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("build")
    ap.add_argument("--size", default="1400x800")
    ap.add_argument("--shots", default="")
    ap.add_argument("--skip-blocked", action="store_true")
    a = ap.parse_args()
    d = Path(a.build).resolve(); W, H = (int(x) for x in a.size.split("x"))
    fails, errs = [], []

    def check(msg, ok):
        print(("  ok   " if ok else "  FAIL ") + msg, flush=True)
        if not ok: fails.append(msg)
        return ok

    srv, port = serve(d)
    html = sorted(d.glob("atlas_viewer*.html"))
    url = f"http://127.0.0.1:{port}/{html[0].name if html else 'index.html'}"
    tmp = Path(tempfile.mkdtemp(prefix="q432_"))

    def open_page(b, init=None):
        ctx = b.new_context(viewport={"width": W, "height": H}, has_touch=W < 520, is_mobile=W < 520)
        if init: ctx.add_init_script(init)
        pg = ctx.new_page(); pg.set_default_timeout(120000)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.route("**/*", lambda rq: rq.abort() if "fonts.g" in rq.request.url else rq.continue_())
        pg.goto(url, wait_until="load", timeout=240000)
        try:
            pg.wait_for_selector('.mw-tile[data-mode="anat"]', timeout=180000)
            pg.click('.mw-tile[data-mode="anat"]'); pg.wait_for_timeout(2500)
        except Exception:
            print("     (no mode wall to dismiss)")
        pg.wait_for_function("window.NMSKLibrary && NMSKLibrary.state().on && window.NMSKClinicalTool && window.NMSKHistory && NMSKHistory.active() && window.__poseApi && __poseApi.ready()", timeout=240000)
        pg.wait_for_timeout(2500)
        return ctx, pg

    def shot(pg, tag):
        if a.shots:
            Path(a.shots).mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(Path(a.shots) / f"q432_{d.name}_{W}x{H}_{tag}.png"))

    try:
        with sync_playwright() as pl:
            b = pl.chromium.launch(args=ARGS, executable_path="/opt/pw-browsers/chromium")
            ctx, pg = open_page(b)
            P = lambda ph, arg=None: pg.evaluate(PROBE, [ph, arg])
            print(f"=== {d.name} @ {W}x{H} ===", flush=True)
            try: pg.wait_for_function("NMSKLibrary.storage().mode === 'idb'", timeout=60000)   # the storage may answer late on a busy page
            except Exception: pass
            r = P("ready")
            check(f"the library started on this page (storage {r['storage']['mode']}; providers {r['providers']})",
                  r["lib"]["on"] and r["storage"]["mode"] == "idb" and {"camera", "needle"} <= set(r["providers"]))
            P("removeAll")
            e = P("entries")
            check("the library is a member of the control bar's Favorites group", e["inBar"])
            if W > 560: check("Settings carries a row that opens the library", P("settingsRow"))
            o = P("openBar")
            check("the bar's member opens the library panel (real clicks)", o["ok"])
            pg.wait_for_timeout(2500)
            p = P("panel")
            check(f"the panel is on the screen and inside it ({p['r']})", p and p["vis"] and p["r"]["l"] >= -1 and p["r"]["r"] <= p["vw"] + 1 and p["r"]["b"] <= p["vh"] + 1)
            check(f"no horizontal page scroll ({p['scrollW']} <= {p['vw']})", p["scrollW"] <= p["vw"] + 1)
            fw = p["fw"]
            if fw:
                ov = min(p["r"]["r"], fw["r"]) - max(p["r"]["l"], fw["l"]) > 4 and min(p["r"]["b"], fw["b"]) - max(p["r"]["t"], fw["t"]) > 4
                if ov and W <= 560:   # narrow upright screens: the guaranteed part of the window is down to the sheet line
                    ov = p["r"]["t"] < fw["t"] + (fw["b"] - fw["t"]) * 0.98 and p["r"]["t"] < H * 0.55
                check(f"the panel stays out of the figure window ({fw})", not ov)
            check(f"the panel is a window: handle and minimize (NMSKWin {p['win']})", p["win"] and p["win"]["present"] and p["win"]["minBtn"])
            small = [x for x in p["btns"] if x["h"] < 30]
            check(f"every button is at least 30 px high ({small[:3]})", not small)
            shot(pg, "panel")
            m = P("minimize")
            check(f"minimize hides the body and keeps the title row, restore brings it back ({m})", m and not m["body"] and m["back"] and m["h1"] < m["h2"])

            # ---- a state: marks + open card, a plan, a camera ----
            s = P("setState", MUSCLES)
            check(f"a plan was set (target {s.get('id')}, path {s.get('report') and round(s['report']['length_mm'], 2)} mm, marked on the way {s.get('keep')})", s.get("report") and s.get("saved"))
            cv = pg.query_selector("#view").bounding_box()
            cx, cy = cv["x"] + cv["width"] * 0.5, cv["y"] + cv["height"] * 0.42
            pg.mouse.move(cx, cy); pg.mouse.down(); pg.mouse.move(cx + 70, cy + 20, steps=6); pg.mouse.up(); pg.wait_for_timeout(600)
            pg.mouse.move(cx, cy); pg.mouse.wheel(0, -240); pg.wait_for_timeout(1200)
            pg.evaluate("() => NMSKLibrary.open()"); pg.wait_for_timeout(800)
            pg.fill("#lib-title", "Q432 test plan"); pg.fill("#lib-note", "note: biceps plan, two points"); pg.fill("#lib-tags", "test, needle")
            S0 = P("snap")
            pg.click("#lib-save", timeout=60000)
            it = P("waitItems", 1)
            check(f"save made one item ({len(it)}; message: {P('msg')})", len(it) == 1)
            if not it: raise RuntimeError("no item")
            I = it[0]; iid = I["id"]
            check(f"the item carries title, note, tags, model and the four parts ({I['title']}, {I['tags']}, {I['model']}, png {I['hasPng']}, glb {I['hasGlb']})",
                  I["title"] == "Q432 test plan" and I["note"].startswith("note:") and I["tags"] == ["test", "needle"] and I["model"] in ("base_m", "base_f") and I["hasPng"] and I["hasGlb"] and I["thumb"])
            shot(pg, "saved")
            g = P("png", iid)
            check(f"image.png is a real PNG with the 3-D view in it ({g['w']}x{g['h']}, {g['bytes']} B, captured {g['captured']}, sd {g['sd']:.1f})",
                  g and g["sig"][:4] == [137, 80, 78, 71] and g["w"] >= 200 and g["h"] >= 150 and g["captured"] and g["sd"] > 6)
            ids = set(P("ids"))
            gl = glb_check(base64.b64decode(P("blob", [iid, "glb"])), ids)
            check(f"model.glb is valid glTF 2.0 binary ({gl.get('size')} B, {gl.get('meshes')} meshes, {gl.get('verts')} vertices, bad {gl.get('bad')})", gl["ok"] and gl["verts"] > 0)
            check(f"its anatomy nodes are the page's own structures ({gl.get('anat')} nodes, unknown ids {gl.get('unknown')}) and the root scales mm to m ({gl.get('root_scale')})",
                  gl.get("anat", 0) > 0 and not gl.get("unknown") and gl.get("root_scale") == [0.001, 0.001, 0.001])
            check(f"the plan's needle path and points are PLAN nodes ({gl.get('plan')})", any("needle path" in x for x in gl.get("plan", [])) and any("saved point" in x for x in gl.get("plan", [])))
            tx = P("txt", iid); rp = s["report"]
            f1 = lambda x: f"{x:.1f}"
            need = ["Q432 test plan", "note: biceps plan", f1(rp["length_mm"]) + " mm", "[" + ", ".join(f1(x) for x in rp["target"]) + "]", "[" + ", ".join(f1(x) for x in rp["entry"]) + "]",
                    "Clearances" if True else "", "Saved points (1)", "Marked on the way", "View: azimuth"]
            miss = [n for n in need if n and n not in tx]
            check(f"notes.txt holds the title, the note, the path length, the tip and entry and the readouts (missing {miss})", not miss)
            check("notes.txt is Hebrew + English", "ספריית זיכרון" in tx and "Needle plan" in tx and "תכנון מחט" in tx)

            # ---- change -> open -> exactly the saved state ----
            pg.mouse.move(cx, cy); pg.mouse.down(); pg.mouse.move(cx - 120, cy - 30, steps=6); pg.mouse.up(); pg.wait_for_timeout(600)
            S1 = P("change")
            c = P("compare", S0)
            check(f"the state was changed before opening ({c['diff']})", not c["same"] and "l.camera" in c["diff"] and "l.needle" in c["diff"] and "h.selection" in c["diff"])
            P("clickItem", [iid, "open"]); pg.click(f'#nm-lib .lib-it[data-id="{iid}"] button[data-a="open"]'); pg.wait_for_timeout(4000)
            c = P("compare", S0)
            check(f"opening the item restores the saved state exactly (history + library providers; differing: {c['diff']} {'' if c['same'] else c['detail']})", c["same"])
            u = P("undo")
            check("one Undo takes the restore back", u["changed"])
            P("redo")
            shot(pg, "opened")

            # ---- export -> delete -> import -> open ----
            raw, F, bad = zip_read(P("exportOne", iid))
            check(f"the exported ZIP reads with Python's zipfile, CRCs good ({sorted(F)}, bad {bad})", bad is None and set(F) == {"state.json", "image.png", "model.glb", "notes.txt"})
            sj = json.loads(F["state.json"]); g2 = glb_check(F["model.glb"], ids)
            check("in it: state.json (schema, meta, state), image.png (PNG), model.glb (valid), notes.txt (the same text)",
                  sj.get("schema") == "nmsk.library.v1" and sj["meta"]["title"] == "Q432 test plan" and F["image.png"][:4] == b"\x89PNG" and g2["ok"]
                  and F["notes.txt"].decode("utf-8").lstrip("﻿") == tx)
            zp = tmp / "item.zip"; zp.write_bytes(raw)
            P("clickItem", [iid, "delete"]); pg.click(f'#nm-lib .lib-it[data-id="{iid}"] button[data-a="delete"]'); pg.wait_for_timeout(500)
            pg.click(f'#nm-lib .lib-it[data-id="{iid}"] button[data-a="confirm"]'); pg.wait_for_timeout(1500)
            check("delete asks first and then removes the item", len(P("items")) == 0)
            P("change")
            pg.set_input_files("#lib-file", str(zp));
            it2 = P("waitItems", 1)
            check(f"importing the ZIP through the file input brings the item back ({len(it2)}: {P('msg')})", len(it2) == 1 and it2[0]["title"] == "Q432 test plan" and it2[0]["hasGlb"])
            if it2:
                P("clickItem", [it2[0]["id"], "open"]); pg.click(f'#nm-lib .lib-it[data-id="{it2[0]["id"]}"] button[data-a="open"]'); pg.wait_for_timeout(4000)
                c = P("compare", S0)
                check(f"the imported item opens to the same state ({c['diff']} {'' if c['same'] else c['detail']})", c["same"])

            # ---- export all / import all ----
            r2 = P("save", {"title": "second", "note": "", "tags": []})
            check("a second item saves", r2["ok"])
            ea = P("exportAll")
            raw2, F2, bad2 = zip_read(ea["b64"])
            idx = json.loads(F2.get("library.json", b"{}") or b"{}")
            check(f"Export all: one ZIP, an index and a folder per item ({ea['n']} items, {len(F2)} files, CRC bad {bad2})",
                  bad2 is None and ea["n"] == 2 and len(idx.get("items", [])) == 2 and sum(1 for n in F2 if n.endswith("/state.json")) == 2)
            P("removeAll")
            ri = P("importB64", ea["b64"])
            check(f"Import all brings both back ({ri})", ri.get("n") == 2 and len(P("items")) == 2)

            # ---- size cap / other model ----
            P("cap", 2000)
            rc = P("save", {"title": "too big", "note": "", "tags": []})
            check(f"over the size cap the item is not stored and 'export without saving' is offered ({rc['reason']}, {rc['msg'][:60]})", not rc["ok"] and rc["reason"] == "cap" and rc["pexp"])
            P("cap", 40 * 1024 * 1024)
            ro = P("restoreOther")
            check(f"a state of the other model is refused ({ro})", ro == "model")
            check("the close button closes the panel", P("close"))
            P("removeAll")
            ctx.close()

            # ---- storage blocked ----
            if not a.skip_blocked:
                ctx, pg = open_page(b, BLOCK)
                P = lambda ph, arg=None: pg.evaluate(PROBE, [ph, arg])
                r = P("ready")
                check(f"storage blocked: the page starts and the library says so ({r['storage']})", r["lib"]["on"] and r["storage"]["mode"] == "memory")
                pg.evaluate("() => NMSKLibrary.open()"); pg.wait_for_timeout(1200)
                p = P("panel")
                check(f"the panel tells the user ({p['storageLine'][:70]}…)", "חסום" in p["storageLine"])
                rs = P("save", {"title": "blocked", "note": "", "tags": []})
                check(f"saving keeps the item for the session ({rs['msg'][:70]})", rs["ok"] and len(P("items")) == 1)
                rawb, Fb, badb = zip_read(P("exportOne", rs["id"]))
                check("and export still gives a valid ZIP with the four files", badb is None and len(Fb) == 4 and glb_check(Fb["model.glb"], ids)["ok"])
                shot(pg, "blocked")
                ctx.close()
            b.close()
    finally:
        srv.terminate()
    real = [x for x in errs if "ResizeObserver" not in x]
    check(f"no page errors ({real[:3]})", not real)
    print(("Q432_LIBRARY_OK" if not fails else f"Q432_LIBRARY_FAIL ({len(fails)})") + f" {d.name} {W}x{H}", flush=True)
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
