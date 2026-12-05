#!/usr/bin/env python
"""claim_check.py - flag numbers in a spec, plan or report that carry no evidence tag.

Standalone and offline: reads one local markdown file, Python 3 standard library only.

The rule it enforces: every factual claim carries one of these tags, on the same line or bullet:
    [checked: file:line or command]   someone looked at the code, data or output
    [source: URL or name]             an outside source said it (say whose number it is)
    [guess]                           judgment, not checked
    [decision]                        a choice the author or the spec makes (a price, a cap, a date)
A line with a URL or a file:line reference counts as tagged too.

What gets flagged: a line with a quantity (money, a percentage, a multiplier, or a number of 2+ digits
that isn't a date, time, version or step number) and no tag. Words like "most" are not flagged: the
tool catches the checkable kind of claim, and the tags make the rest visible by habit. Code blocks,
headings and the "## Log" / "## Issues" / "## Change log" sections are skipped.

Usage:
    python claim_check.py plan.md
    python claim_check.py plan.md --section "Spec"     # only the section whose heading contains "Spec"
Exit code 1 when anything is flagged, so a hook, CI step or agent can stop on it.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

TAG_RE = re.compile(r"\[(checked|source|guess|decision)\b[^\]]*\]|https?://|\b[\w./-]+\.(py|md|json|csv|html):\d+", re.I)
SKIP_SECTIONS = re.compile(r"^#{1,6}\s+(log|issues|change log|changelog)\b", re.I)
MONTHS = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
NOT_CLAIMS = [
    r"\b\d{4}-\d{2}-\d{2}\b",                                   # 2026-11-17
    r"\b\d{1,2}:\d{2}\b",                                        # 14:00
    rf"\b\d{{1,2}}\s+{MONTHS}\b(\s+\d{{4}})?", rf"\b{MONTHS}\s+\d{{1,2}}\b(,?\s+\d{{4}})?",  # 17 Nov 2026
    r"\b(?:19|20)\d{2}\b",                                       # a bare year
    r"\b(?:checkpoint|step|line|lines|call|day|week|episode|tier|phase|slice|item|rule|law|check|"
    r"finding|option|section|part|round|v|version|python|node|lighthouse)\s?#?\d+(?:\.\d+)*\b",
    r"#\d+", r"\bv\d+[\w-]*", r"\b\d+(?:st|nd|rd|th)\b",
    r"[\w./-]+\.(?:py|md|json|csv|html|js|css)\b", r"`[^`]*`",  # paths and inline code
    r"\b\d+x\d+\b", r"\b\d{3,4}px\b",                            # sizes
]
NOT_RE = re.compile("|".join(NOT_CLAIMS), re.I)
CURRENCY = r"[$€£¥₹₵]\s?\d|\b(?:USD|EUR|GBP|CAD|AUD|INR|NGN|GHS|KES|ZAR)\s?\d"
QUANTITY_RE = re.compile(CURRENCY + r"|\b\d[\d,.]*\s?(?:%|percent|x\b|k\b|m\b|USD|EUR|GBP|credits?|hours?|h\b|"
                         r"minutes?|min\b|days?|weeks?|months?|users?|customers?|requests?|emails?|leads?|"
                         r"calls?|sites?|replies|stars?|downloads?)|"
                         r"\b\d{2,}[\d,.]*\b", re.I)


def claims(lines: list[str], section: str | None) -> list[tuple[int, str]]:
    out, in_code, skipping, inside = [], False, False, section is None
    level = 0
    bullet_tagged = False
    caption_tagged = False  # a table takes its tag from the line just above it (its caption)
    for n, raw in enumerate(lines, 1):
        line = raw.rstrip()
        if line.lstrip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        head = re.match(r"^(#{1,6})\s+(.*)", line)
        if head:
            depth = len(head.group(1))
            if section is not None:
                if section.lower() in head.group(2).lower():
                    inside, level = True, depth
                elif inside and depth <= level:
                    inside = False
            skipping = bool(SKIP_SECTIONS.match(line))
            continue
        if not inside or skipping or not line.strip():
            continue
        # A bullet's continuation lines share its tag.
        is_row = line.lstrip().startswith("|")
        if not is_row:
            caption_tagged = bool(TAG_RE.search(line))
        if re.match(r"^\s*([-*]|\d+\.)\s", line):
            bullet_tagged = bool(TAG_RE.search(line))
        tagged = bool(TAG_RE.search(line)) or (raw.startswith("  ") and bullet_tagged) or (is_row and caption_tagged)
        if tagged:
            continue
        stripped = NOT_RE.sub(" ", re.sub(r"^\s*(?:[-*>|]|\d+\.)\s*", "", line))
        if QUANTITY_RE.search(stripped):
            out.append((n, line.strip()))
    return out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("file", type=Path)
    p.add_argument("--section", help="only check the section whose heading contains this text")
    a = p.parse_args()
    if not a.file.exists():
        sys.exit(f"No such file: {a.file}")
    found = claims(a.file.read_text(encoding="utf-8").splitlines(), a.section)
    if not found:
        print(f"claim_check: {a.file.name}: every number carries a tag.")
        return 0
    print(f"claim_check: {a.file.name}: {len(found)} line(s) with a number and no tag "
          "([checked: ...] / [source: ...] / [guess] / [decision]):")
    for n, text in found:
        print(f"  {n:>4}: {text[:160]}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
