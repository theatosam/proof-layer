"""Flag AI-writing tells in a draft. Offline, Python 3 standard library only.

Companion to the humanizer skill (https://github.com/blader/humanizer, MIT), which is built on
Wikipedia's "Signs of AI writing". The skill rewrites; this tool only checks, so a draft can be
verified anywhere: a terminal, a pre-commit hook, CI. Section numbers (S1, S12...) match the skill.

Usage:
    python ai_tells.py draft.md
    python ai_tells.py draft.md --profile voice       # adds the short-form rhythm check (posts, notes)
    python ai_tells.py draft.md --profile british     # adds a US-spelling check
    python ai_tells.py draft.md --strict              # exit 1 on any hit
    python ai_tells.py draft.md --fix                 # strip invisible chars in place
    cat draft.txt | python ai_tells.py -

Exit code: 1 if any STRONG hit (or any hit with --strict), else 0.
"""
import argparse
import re
import sys

STRONG, WEAK = "STRONG", "weak"

# Em dash only; en dashes and " -- " are allowed.
DASH_RX = r"—"

# (section, severity, label, regex). Case-insensitive.
PATTERNS = [
    ("S8", STRONG, "em dash", DASH_RX),
    ("S1", STRONG, "not X but Y", r"\bnot (?:just|only|merely|simply)\b[^.;]{0,80}\bbut\b"
                                 r"|\bit'?s not\b[^.;]{0,60}[,;]\s*it'?s\b"
                                 r"|\bthis (?:does not|doesn'?t) mean\b"),
    ("S2", STRONG, "staged closer", r"\b(?:that is|that's) the real \w+|\bread that again\b"
                                   r"|\blet that sink in\b|\bthat distinction matters\b"
                                   r"|\bthe message was clear\b|\bthis shows the importance\b"),
    ("S3", STRONG, "deep-sounding saying", r"\bthe real question is\b|\bat its core\b|\bwhat really matters\b"
                                          r"|\bthe heart of the matter\b|\bthe deeper issue\b"
                                          r"|\bthe (?:language|currency|architecture) of\b"),
    ("S4", STRONG, "staged run-up", r"\blet'?s (?:dive in|dive into|explore|break (?:this|it) down)\b"
                                   r"|\bhere'?s what you need to know\b|\bwithout further ado\b"
                                   r"|\bhere'?s the thing\b|\bthe thing is\b|\blet'?s be honest\b"
                                   r"|\breal talk\b|(?:^|\n)\s*honestly\?"),
    ("S5", STRONG, "arguing with no one", r"\bdon'?t get me wrong\b|\bthis is not to say\b"
                                         r"|\bone might be tempted\b|\ba tempting approach\b"),
    ("S22", STRONG, "chatbot residue", r"\bi hope this helps\b|\bgreat question\b|\bcertainly!"
                                      r"|\bof course!|\byou'?re absolutely right\b"
                                      r"|\blet me know if you'?d like\b"),
    ("S23", STRONG, "knowledge-limit hedge", r"\bas of my last\b|\bnot (?:widely|extensively) documented\b"
                                            r"|\bbased on available information\b"),
    ("S12", WEAK, "AI word", r"\b(?:additionally|bolstered|crucial|deep dive|delve[sd]?|delving|enduring"
                             r"|garner(?:ed|s)?|interplay|intricac(?:y|ies)|intricate|meticulous(?:ly)?"
                             r"|pivotal|showcas(?:e|es|ed|ing)|tapestry|testament|underscor(?:e|es|ed|ing)"
                             r"|vibrant|align(?:s|ed)? with|landscape)\b"),
    ("S13", WEAK, "inflated significance", r"\bplays? a (?:key|vital|crucial|pivotal) role\b|\bsetting the stage\b"
                                          r"|\blasting legacy\b|\bindelible mark\b|\bevolving landscape\b"
                                          r"|\bthe future looks bright\b|\bexciting times\b"
                                          r"|\ba step in the right direction\b|\bcontinues to thrive\b"),
    ("S16", WEAK, "sales language", r"\bnestled\b|\bin the heart of\b|\bbreathtaking\b|\bstunning\b"
                                   r"|\brenowned\b|\bdiverse array\b|\bmust-visit\b|\bgroundbreaking\b"
                                   r"|\bcommitment to\b|\brich (?:cultural|history|heritage)\b"),
    ("S18", WEAK, "avoids is/has", r"\b(?:serves|stands|functions) as\b|\bboasts\b"),
    ("S15", WEAK, "-ing rider", r",\s(?:highlighting|underscoring|emphasizing|emphasising|showcasing"
                                r"|symbolizing|symbolising|reflecting|fostering|cultivating)\b"),
]

# British spelling check for --profile british.
US_SPELLING = r"\b(?!(?:size|seize|prize|capsize|maize)s?\b)\w+iz(?:e|ed|es|ing|ation|ations)\b" \
              r"|\bprogram(?:s)?\b(?!me)|\bcenter(?:s|ed)?\b|\bcolor\w*|\bbehavior\w*|\bfavor\w*|\blabor\b"

# Invisible characters (what "watermark removers" strip). Zero-width, bidi marks,
# soft hyphen, Unicode tag chars: STRONG, removed by --fix. Odd spaces: weak
# (NBSP is legit in French typography), turned into plain spaces by --fix.
INVISIBLE_RX = re.compile("[­᠎​-‏‪-‮⁠-⁤⁦-⁩﻿"
                          "\U000e0000-\U000e007f]")
ODD_SPACE_RX = re.compile("[  -   　]")

SKIP = re.compile(r"```.*?```|`[^`\n]*`|https?://\S+|\A---\n.*?\n---\n", re.S)


def scrub(text):
    """Blank out code, URLs and frontmatter but keep line numbers stable."""
    return SKIP.sub(lambda m: re.sub(r"[^\n]", " ", m.group()), text)


def scan(text, profile):
    pats = list(PATTERNS)
    if profile == "british":
        pats.append(("UK", WEAK, "US spelling (use British)", US_SPELLING))
    clean = scrub(text)
    hits = []
    for sec, sev, label, rx in pats:
        for m in re.finditer(rx, clean, re.I):
            line = clean.count("\n", 0, m.start()) + 1
            hits.append((line, sec, sev, label, m.group().strip()))
    # Invisibles are checked on the raw text: they matter inside code and URLs too.
    for rx, sev, label in ((INVISIBLE_RX, STRONG, "invisible character"),
                           (ODD_SPACE_RX, WEAK, "odd space")):
        for m in rx.finditer(text):
            if m.start() == 0 and m.group() == "﻿":
                continue  # file BOM, harmless
            line = text.count("\n", 0, m.start()) + 1
            hits.append((line, "INV", sev, label, f"U+{ord(m.group()):04X}"))
    return sorted(hits)


SHORT_WORDS = 9  # a sentence this short or shorter counts as "short" in the rhythm check


def rhythm(text):
    """Short-form rhythm check for posts and notes. Weak hits only.
    R1 more than 2 short sentences in a row inside a paragraph; R2 three or more paragraphs in a row with
    the same sentence count (flat blocks); R3 hook not alone on line 1; R4 takeaway not alone on the last line;
    R5 three or more long one-sentence blocks in a row."""
    clean = scrub(text)
    # R3/R4 are post rules. A text with markdown headings is a doc or several drafts, not one post.
    is_doc = bool(re.search(r"^#{1,6}\s", clean, re.M))
    paras = []  # (start line, [sentences], text)
    for m in re.finditer(r"\S(?:.*?\S)?(?=\n\s*\n|\s*\Z)", clean, re.S):
        block = m.group()
        if block.lstrip().startswith("[CHECK]"):
            continue  # a note to the editor, not post text
        # Headings are not sentences, and list numbers ("2.") must not split into their own short sentence.
        body = re.sub(r"^#{1,6}\s.*$", "", block, flags=re.M)
        body = re.sub(r"^\s*(?:\d+[.)]|[-*])\s+", "", body, flags=re.M).strip()
        if not body:
            continue
        sents = [x for x in re.split(r"(?<=[.!?])\s+", body) if x]
        paras.append((clean.count("\n", 0, m.start()) + 1, sents, body))
    hits = []
    for line, sents, _ in paras:
        run = 0
        for x in sents:
            run = run + 1 if len(x.split()) <= SHORT_WORDS else 0
            if run == 3:
                hits.append((line, "RHY", WEAK, "3 short sentences in a row (merge with and/but/comma)", x[:40]))
    counts = [len(s_) for _, s_, _ in paras]
    i = 0
    while i < len(counts):
        j = i
        while j + 1 < len(counts) and counts[j + 1] == counts[i]:
            j += 1
        if j - i + 1 >= 3 and counts[i] >= 2:
            hits.append((paras[i][0], "RHY", WEAK, f"{j - i + 1} blocks in a row of {counts[i]} sentences (flat)", ""))
        i = j + 1
    # R5: three or more one-sentence blocks in a row where each sentence is long reads as flat
    # as R2 does; short punch lines stacked on purpose stay allowed.
    run = []
    for line, sents, _ in paras + [(0, ["", ""], "")]:
        if len(sents) == 1 and len(sents[0].split()) > SHORT_WORDS:
            run.append(line)
            continue
        if len(run) >= 3:
            hits.append((run[0], "RHY", WEAK, f"{len(run)} long one-sentence blocks in a row (merge two into one block)", ""))
        run = []
    if is_doc:
        return hits
    if paras and counts[0] > 1:
        hits.append((paras[0][0], "RHY", WEAK, "hook not alone on line 1", paras[0][2][:40]))
    # A closing question to the reader is a fine last line.
    if len(paras) > 2 and counts[-1] > 1 and not paras[-1][2].rstrip().endswith("?"):
        hits.append((paras[-1][0], "RHY", WEAK, "takeaway not alone on the last line", paras[-1][2][:40]))
    return hits


def strip_invisibles(text):
    """Remove invisible characters and turn odd spaces into plain spaces."""
    bom = "﻿" if text.startswith("﻿") else ""
    return bom + ODD_SPACE_RX.sub(" ", INVISIBLE_RX.sub("", text[len(bom):]))


def main():
    ap = argparse.ArgumentParser(description="Flag AI-writing tells in a draft.")
    ap.add_argument("path", help="file to check, or - for stdin")
    ap.add_argument("--profile", choices=["voice", "british", "neutral"], default="neutral")
    ap.add_argument("--rhythm", action="store_true", help="run the short-form rhythm check (on by default with --profile voice)")
    ap.add_argument("--no-rhythm", action="store_true", help="skip the rhythm check even with --profile voice")
    ap.add_argument("--strict", action="store_true", help="exit 1 on any hit, not only STRONG")
    ap.add_argument("--fix", action="store_true",
                    help="strip invisible characters and odd spaces (file: in place; stdin: to stdout)")
    a = ap.parse_args()

    if a.path == "-":
        text = sys.stdin.read()
    else:
        with open(a.path, encoding="utf-8") as f:
            text = f.read()
    if a.fix:
        fixed = strip_invisibles(text)
        if a.path == "-":
            sys.stdout.write(fixed)
            sys.exit(0)
        if fixed != text:
            with open(a.path, "w", encoding="utf-8", newline="") as f:
                f.write(fixed)
            print(f"Fixed: removed {len(text) - len(fixed)} invisible chars, normalised odd spaces.\n")
        text = fixed
    hits = scan(text, a.profile)
    # Rhythm runs by default with the voice profile: as an opt-in flag it got skipped.
    run_rhythm = (a.rhythm or a.profile == "voice") and not a.no_rhythm
    rhy = rhythm(text) if run_rhythm else []
    hits = sorted(hits + rhy)
    words = len(re.findall(r"\b\w+\b", scrub(text)))

    for line, sec, sev, label, match in hits:
        print(f"{a.path}:{line}: [{sec} {sev}] {label}: {match!r}")
    strong = sum(1 for h in hits if h[2] == STRONG)
    print(f"\n{len(hits)} hits ({strong} strong) in {words} words.")
    if rhy:
        print(f"RHYTHM: {len(rhy)} hit(s), fix every one before the draft goes out.")
    elif run_rhythm:
        print("RHYTHM: pass.")
    if hits and not strong and not rhy:
        print("Weak hits only: act when several cluster in one passage.")
    sys.exit(1 if strong or (a.strict and hits) else 0)


if __name__ == "__main__":
    main()
