"""Q461 helpers: a copy of a built Base page with this checkout's viewer modules injected, opened as a phone (touch, DPR 2, mobile).

The copy's html is re-rendered by the sync scripts of the modules Q461 changes (the same blocks the regen writes), plus the template's
viewport meta line, so a page built from main shows what a regen of this checkout would show.
"""
from __future__ import annotations

import importlib.util
import os
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "scripts/anatomy/q319"))
import verify_search_q319 as V            # noqa: E402  (serve / route)

SYNCS = ["sync_layout_q382", "sync_q301", "sync_quickcard_q321", "sync_q227", "sync_q298"]
META_OLD = '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">'


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def meta_new() -> str:
    t = (REPO / "viewer/zan_atlas.template.html").read_text(encoding="utf-8")
    for line in t.splitlines()[:8]:
        if line.startswith('<meta name="viewport"'):
            return line
    return META_OLD


def page_copy(src: Path, patch: bool = True, dst: Path | None = None) -> Path:
    dst = dst or Path("/dev/shm") / ("q461v_%s_%d" % (src.name, os.getpid()))
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    mods = [_load(n, REPO / "scripts" / (n + ".py")) for n in SYNCS] if patch else []
    for f in src.iterdir():
        if f.suffix == ".html":
            t = f.read_text(encoding="utf-8")
            if patch:
                for m in mods:
                    t = m.render(t)
                mn = meta_new()
                if mn != META_OLD and t.count(META_OLD):
                    t = t.replace(META_OLD, mn, 1)
            (dst / f.name).write_text(t, encoding="utf-8")
        else:
            os.symlink(f.resolve(), dst / f.name)
    return dst


# The keyboard of a real phone browser shrinks the VISUAL viewport only (Chrome Android >= 108, iOS Safari). Headless Chromium has no
# on-screen keyboard, so window.visualViewport is wrapped before the page runs: window.__q461kb(px, panTop) reports a visual viewport
# px shorter (and panned down by panTop, as iOS / Chrome do to bring a field into view), with resize + scroll events, the layout
# viewport untouched; __q461kb(0) is the keyboard gone. Everything else reads the real object.
FAKE_VV = """(() => { const real = window.visualViewport; if (!real) return; const fake = new EventTarget(); let ov = null;
  const g = k => () => (ov && k in ov) ? ov[k] : real[k];
  ['width', 'offsetLeft', 'pageLeft', 'pageTop', 'scale'].forEach(k => Object.defineProperty(fake, k, {get: g(k)}));
  Object.defineProperty(fake, 'height', {get: () => ov ? Math.max(1, real.height - ov.kb) : real.height});
  Object.defineProperty(fake, 'offsetTop', {get: () => ov ? ov.top : real.offsetTop});
  ['resize', 'scroll'].forEach(e => real.addEventListener(e, () => fake.dispatchEvent(new Event(e))));
  Object.defineProperty(window, 'visualViewport', {get: () => fake, configurable: true});
  window.__q461kb = (kb, top) => { ov = kb > 0 ? {kb: kb, top: top || 0} : null; fake.dispatchEvent(new Event('resize')); fake.dispatchEvent(new Event('scroll')); };
})();"""


def open_phone(pl, d: Path, w: int, h: int, errs: list, fake_vv: bool = False):
    srv, port = V.serve(d)
    b = pl.chromium.launch(args=V.ARGS, executable_path="/opt/pw-browsers/chromium")
    ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, is_mobile=True, has_touch=True)
    if fake_vv:
        ctx.add_init_script(FAKE_VV)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: errs.append("page error: " + str(e)))
    pg.route("**/*", V.route)
    html = sorted(d.glob("atlas_viewer*.html"))[0]
    pg.goto(f"http://127.0.0.1:{port}/{html.name}", wait_until="load", timeout=120000)
    pg.wait_for_function("window.NMSKQ301 && window.NMSKQ298 && window.NMSKSelectCtl", timeout=120000)
    try:
        pg.wait_for_selector('.mw-tile[data-mode="anat"]', timeout=120000)
        pg.evaluate("() => document.querySelector('.mw-tile[data-mode=\"anat\"]').click()"); pg.wait_for_timeout(3000)
    except Exception:
        pass
    pg.wait_for_function("window.NMSKQuick && window.NMSKHistory && NMSKHistory.active() && window.NMSKQ305 && NMSKQ305.ready()", timeout=120000)
    pg.wait_for_timeout(2000)
    return srv, b, ctx, pg


# every visible control the user can tap, with its size (the audit counts the ones under 40 / 44 px)
TAPS = """() => { const out = [], vw = innerWidth, vh = innerHeight;
  document.querySelectorAll('button, [role=button], a[href], input, select, summary, label.q3-chip, .q406-tab').forEach(e => {
    const r = e.getBoundingClientRect(); if (r.width < 2 || r.height < 2 || r.bottom < 0 || r.top > vh || r.right < 0 || r.left > vw) return;
    const s = getComputedStyle(e); if (s.visibility === 'hidden' || s.display === 'none' || +s.opacity === 0) return;
    let p = e, hid = false; while (p && p !== document.body) { const ps = getComputedStyle(p); if (ps.visibility === 'hidden' || ps.display === 'none' || +ps.opacity === 0) { hid = true; break; } p = p.parentElement; }
    if (hid) return;
    const cx = Math.min(vw - 1, Math.max(0, r.left + r.width / 2)), cy = Math.min(vh - 1, Math.max(0, r.top + r.height / 2));
    const top = document.elementFromPoint(cx, cy); const reach = !!top && (e === top || e.contains(top) || top.contains(e));
    out.push({id: e.id || '', cls: String(e.className || '').slice(0, 40), txt: (e.getAttribute('aria-label') || e.textContent || e.value || '').trim().slice(0, 24),
              w: Math.round(r.width), h: Math.round(r.height), x: Math.round(r.left), y: Math.round(r.top), reach: reach, fs: parseFloat(s.fontSize)}); });
  return out; }"""

PANELS = """() => { const vw = innerWidth, vh = innerHeight, out = [];
  document.querySelectorAll('body > *').forEach(e => { if (e.tagName === 'SCRIPT' || e.tagName === 'STYLE') return; const s = getComputedStyle(e);
    if (s.display === 'none' || s.visibility === 'hidden' || e.hidden) return; if (s.position !== 'fixed' && s.position !== 'absolute') return;
    const r = e.getBoundingClientRect(); if (r.width < 30 || r.height < 20 || r.bottom <= 0 || r.top >= vh) return;
    out.push({id: e.id || '', cls: String(e.className || '').slice(0, 30), l: Math.round(r.left), t: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height),
              cover: +(Math.max(0, Math.min(r.bottom, vh) - Math.max(r.top, 0)) / vh).toFixed(2)}); });
  const cv = document.getElementById('view').getBoundingClientRect();
  return {panels: out, canvas: [Math.round(cv.left), Math.round(cv.top), Math.round(cv.width), Math.round(cv.height)],
          hscroll: document.documentElement.scrollWidth > vw + 1 || document.body.scrollWidth > vw + 1, sw: document.documentElement.scrollWidth,
          vv: window.visualViewport ? [visualViewport.offsetTop, visualViewport.height] : null}; }"""


if __name__ == "__main__":
    # python3 q461lib.py <page dir> <out parent>: a lasting patched copy (same dir name) for the older verifiers, which take a page dir
    s = Path(sys.argv[1]); o = Path(sys.argv[2]) / s.name
    print(page_copy(s, True, o))
