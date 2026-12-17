#!/usr/bin/env python3
"""Q451: keep the Attachments panel module identical in both templates.

Owner (2026-12-11, translated): "Allow ORIGIN and INSERTION of tendons, muscles and ligaments, and also fascia, according to the skeleton
[different colours for each group, and clicking one end of a tissue gives the location of its other end]."

viewer/attachments/{attachments.css, attachments.js} are the single source; each template carries them verbatim as one <style> + one
<script>, between the `<!-- Q451 html begin -->` / `<!-- Q451 html end -->` marker lines, right after the Q432 block (NMSKMove, NMSKWin,
NMSKLayout, NMSKLibrary exist by then). Only an engine's own glue starts it (NMSKAttach.start): the Z engine's (Base pages) does; the own
engine's template carries the code inert (Combined / Imaging-based are frozen, 2026-11-13).

    python3 scripts/sync_attachments_q451.py          # rewrite both templates from the fragments
    python3 scripts/sync_attachments_q451.py --check  # exit 1 if a template is out of date
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TEMPLATES = [REPO / "viewer" / "atlas_viewer.template.html", REPO / "viewer" / "zan_atlas.template.html"]
D = REPO / "viewer" / "attachments"
JS = ["attachments.js", "access.js"]   # Q470: the Muscles & nerves entry
CSS = ["attachments.css", "access.css"]
BEGIN, END = "<!-- Q451 html begin -->", "<!-- Q451 html end -->"
AFTER = "<!-- Q432 html end -->"


def fragment() -> str:
    css = "\n".join((D / n).read_text(encoding="utf-8").rstrip("\n") for n in CSS)
    js = "\n".join((D / n).read_text(encoding="utf-8").rstrip("\n") for n in JS)
    return f"<style>\n{css}\n</style>\n<script>\n{js}\n</script>"


def render(text: str) -> str:
    if text.count(BEGIN) == 0 and text.count(END) == 0:
        # first run: open the marker pair immediately after the Q432 block
        if text.count(AFTER) != 1:
            raise SystemExit("Q451 needs the Q432 end marker exactly once to place itself after")
        i = text.index(AFTER) + len(AFTER)
        text = text[:i] + "\n" + BEGIN + "\n" + END + text[i:]
    if text.count(BEGIN) != 1 or text.count(END) != 1:
        raise SystemExit("Q451 marker pair must occur exactly once")
    i, j = text.index(BEGIN) + len(BEGIN), text.index(END)
    return text[:i] + "\n" + fragment() + "\n" + text[j:]


def main() -> int:
    check = "--check" in sys.argv
    bad = 0
    for t in TEMPLATES:
        old = t.read_text(encoding="utf-8")
        new = render(old)
        if new != old:
            if check:
                print(f"out of date: {t.relative_to(REPO)}")
                bad = 1
            else:
                t.write_text(new, encoding="utf-8")
                print(f"synced {t.relative_to(REPO)}")
        else:
            print(f"up to date: {t.relative_to(REPO)}")
    return bad


if __name__ == "__main__":
    raise SystemExit(main())
