#!/usr/bin/env python3
"""Q488: keep the muscle-heads module (viewer/heads/: search, card chooser and state of the named heads) identical in both templates.

One <style> + one <script> between the `<!-- Q488 html begin -->` / `<!-- Q488 html end -->` markers, right after the Q343 block.
Inert on a page without the nmsk-q488 block (every page but the two Base ones) or whose engine never calls NMSKHeads.start().

    python3 scripts/sync_heads_q488.py          # rewrite both templates from the fragments
    python3 scripts/sync_heads_q488.py --check  # exit 1 if a template is out of date
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TEMPLATES = [REPO / "viewer" / "atlas_viewer.template.html", REPO / "viewer" / "zan_atlas.template.html"]
D = REPO / "viewer" / "heads"
BEGIN, END = "<!-- Q488 html begin -->", "<!-- Q488 html end -->"
AFTER = "<!-- Q343 html end -->"


def fragment() -> str:
    css = (D / "heads.css").read_text(encoding="utf-8").rstrip("\n")
    js = (D / "heads.js").read_text(encoding="utf-8").rstrip("\n")
    return f"<style>\n{css}\n</style>\n<script>\n{js}\n</script>"


def render(text: str) -> str:
    if text.count(BEGIN) == 0 and text.count(END) == 0:
        if text.count(AFTER) != 1:
            raise SystemExit("Q488 needs the Q343 end marker exactly once to place itself after")
        i = text.index(AFTER) + len(AFTER)
        text = text[:i] + "\n" + BEGIN + "\n" + END + text[i:]
    if text.count(BEGIN) != 1 or text.count(END) != 1:
        raise SystemExit("Q488 marker pair must occur exactly once")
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
