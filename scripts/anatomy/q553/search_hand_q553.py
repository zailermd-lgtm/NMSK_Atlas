"""Q553: the hands for the search checks. Opens Search from the control bar, types, scrolls with a real finger (raw touch events) or the wheel,
and reads what is on the screen. Used by verify_search_walk_q553.py, q306/verify_q306.py and q298/verify_q298.py."""
from __future__ import annotations

HIT = """(sel) => { const e = document.querySelector(sel); if (!e) return {state: 'missing'}; const r = e.getBoundingClientRect(); if (!r.width || !r.height) return {state: 'hidden'};
  const x = r.left + r.width / 2, y = r.top + r.height / 2, h = document.elementFromPoint(x, y);
  return {state: 'shown', x, y, r: [r.left, r.top, r.width, r.height].map(Math.round), disabled: !!e.disabled, ok: !!h && (h === e || e.contains(h)),
          hit: h ? h.tagName + (h.id ? '#' + h.id : '') : 'outside the screen'}; }"""
ROWS = """() => { const l = document.getElementById('list'), rows = [...l.querySelectorAll('button.item')].filter(e => e.getClientRects().length); if (!rows.length) return {n: 0};
  const at = e => { const r = e.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2, h = document.elementFromPoint(x, y), w = e.parentElement;
    return {name: e.querySelector('.t').firstChild.textContent.trim(), id: w ? w.getAttribute('data-q8id') : null, x, y, ok: !!h && (h === e || e.contains(h)), hit: h ? h.tagName + (h.id ? '#' + h.id : '') : 'outside the screen'}; };
  const A = rows.map(at); return {n: rows.length, pressable: A.filter(a => a.ok).length, first: A[0], last: A[A.length - 1]}; }"""
# where a finger lies on the rows: the part of the sheet's body that is on the screen, from the first row down
PAD = """() => { const s = (document.querySelector('#q301-sheet .qg-sbody') || document.getElementById('list').parentElement).getBoundingClientRect(), l = document.getElementById('list').getBoundingClientRect();
  const t = Math.max(s.top, Math.min(l.top, s.bottom - 60)), b = Math.min(s.bottom, innerHeight); return [s.left + s.width / 2 - 40, t, b]; }"""
SHEET = "() => { const s = document.getElementById('q301-sheet'); return !!s && !s.hidden && s.getClientRects().length > 0; }"
# the structure the page calls selected, and the name card on the screen
NOW = """() => { const x = document.getElementById('q8-exp'), n = document.getElementById('q8-selname'), c = [...document.querySelectorAll('.qc')].filter(e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden')[0];
  return {selected: x && !x.hidden && n && n.firstChild ? n.firstChild.textContent.trim() : null, card: c ? c.innerText.split('\\n')[0].trim() : null, value: document.getElementById('search').value,
          hist: window.NMSKHistory ? NMSKHistory.state() : null}; }"""


class Hand:
    def __init__(self, pg, ctx, touch):
        self.pg, self.touch, self.cdp = pg, touch, ctx.new_cdp_session(pg) if touch else None

    def at(self, x, y):
        self.pg.touchscreen.tap(x, y) if self.touch else self.pg.mouse.click(x, y)

    def press(self, sel):
        """press where the element is, as a person does; says what was there"""
        h = self.pg.evaluate(HIT, sel)
        if h["state"] == "shown" and h["ok"]:
            self.at(h["x"], h["y"])
        return h

    def open(self):
        """Search from the control bar, unless the box is on the screen already"""
        if self.pg.evaluate(HIT, "#search").get("ok"):
            return True
        if self.pg.evaluate(SHEET) and self.pg.evaluate("() => !!document.querySelector('#q301-sheet #search')"):
            self.pg.evaluate("() => document.getElementById('search').scrollIntoView({block: 'nearest'})")
        else:
            self.pg.evaluate("() => { const b = document.getElementById('qg-mark'); if (b) b.scrollIntoView({inline: 'center', block: 'nearest'}); }")
            self.press("#qg-mark")
        self.pg.wait_for_timeout(900)
        return self.pg.evaluate(HIT, "#search").get("ok") is True

    def type(self, q):
        """a press in the box, the old words away, the new ones key by key"""
        self.press("#search"); self.pg.wait_for_timeout(200)
        self.pg.evaluate("() => document.getElementById('search').select()"); self.pg.keyboard.press("Delete")
        self.pg.keyboard.type(q, delay=15); self.pg.wait_for_timeout(1100)

    def swipe(self, x, y, dy, steps=5):
        s = lambda t, p: self.cdp.send("Input.dispatchTouchEvent", {"type": t, "touchPoints": p})
        s("touchStart", [{"x": x, "y": y}])
        for i in range(1, steps + 1):
            s("touchMove", [{"x": x, "y": y + dy * i / steps}]); self.pg.wait_for_timeout(16)
        self.pg.wait_for_timeout(100); s("touchEnd", []); self.pg.wait_for_timeout(200)

    def hold(self, x, y, ms=1100):
        self.cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y}]}); self.pg.wait_for_timeout(ms)
        self.cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []}); self.pg.wait_for_timeout(400)

    def to_last_row(self, most=45):
        """finger strokes (or wheel turns) over the rows until the last one can be pressed; (strokes, the row)"""
        prev, a = None, self.pg.evaluate(ROWS)
        for i in range(most):
            if not a["n"] or a["last"]["ok"]:
                return i, a
            x, t, b = self.pg.evaluate(PAD)
            if self.touch:
                self.swipe(x, b - 16, -max(40, b - t - 30))
            else:
                self.pg.mouse.move(x, (t + b) / 2); self.pg.mouse.wheel(0, 500); self.pg.wait_for_timeout(250)
            a = self.pg.evaluate(ROWS)
            if prev is not None and a["n"] and abs(a["last"]["y"] - prev) < 1:
                return i + 1, a
            prev = a["last"]["y"] if a["n"] else None
        return most, a
