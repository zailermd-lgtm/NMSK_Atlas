#!/usr/bin/env python3
"""Q483: keep the info-box module identical in both templates.

Owner (2026-12-25, translated): "all explanation text, expansions and the like must be a collapsible window, for example with a small arrow
button at the side, plus the option to change the width of the window that opens".

viewer/infobox/{infobox.css, infobox.js, rules.js} are the single source; each template carries them verbatim as one <style> + one <script>
between the `<!-- Q483 html begin -->` / `<!-- Q483 html end -->` marker lines, right after the Q382 block. rules.js names the public pages'
own texts; the private add-ons register theirs from clinical/*.js through NMSKInfoBox.add().

    python3 scripts/sync_infobox_q483.py          # rewrite both templates from the fragments
    python3 scripts/sync_infobox_q483.py --check  # exit 1 if a template is out of date
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TEMPLATES = [REPO / "viewer" / "atlas_viewer.template.html", REPO / "viewer" / "zan_atlas.template.html"]
D = REPO / "viewer" / "infobox"
JS, CSS = ["infobox.js", "rules.js"], ["infobox.css"]
BEGIN, END = "<!-- Q483 html begin -->", "<!-- Q483 html end -->"
AFTER = "<!-- Q382 html end -->"


def fragment() -> str:
    css = "\n".join((D / n).read_text(encoding="utf-8").rstrip("\n") for n in CSS)
    js = "\n".join((D / n).read_text(encoding="utf-8").rstrip("\n") for n in JS)
    return f"<style>\n{css}\n</style>\n<script>\n{js}\n</script>"


def render(text: str) -> str:
    if text.count(BEGIN) == 0 and text.count(END) == 0:
        if text.count(AFTER) != 1:
            raise SystemExit("Q483 needs the Q382 end marker exactly once to place itself after")
        i = text.index(AFTER) + len(AFTER)
        text = text[:i] + "\n" + BEGIN + "\n" + END + text[i:]
    if text.count(BEGIN) != 1 or text.count(END) != 1:
        raise SystemExit("Q483 marker pair must occur exactly once")
    i, j = text.index(BEGIN) + len(BEGIN), text.index(END)
    return text[:i] + "\n" + fragment() + "\n" + text[j:]


def main() -> int:
    check, bad = "--check" in sys.argv, 0
    for t in TEMPLATES:
        old = t.read_text(encoding="utf-8")
        new = render(old)
        if new == old:
            print(f"up to date: {t.relative_to(REPO)}")
        elif check:
            print(f"out of date: {t.relative_to(REPO)}")
            bad = 1
        else:
            t.write_text(new, encoding="utf-8")
            print(f"synced {t.relative_to(REPO)}")
    return bad


if __name__ == "__main__":
    raise SystemExit(main())
