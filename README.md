# proof-layer

Small offline checks for AI output you plan to put your name on. Most AI tooling is about getting the model to do more. These tools do the opposite job: they stop a draft before it reaches a reader, when it states something nobody checked or sounds like nobody wrote it.

Each tool is one Python file, standard library only, no network, no install. Each one exists because something went wrong first, and the story is written down next to it.

```mermaid
flowchart LR
    A[AI draft: spec, plan, post] --> B{claim_check}
    B -- untagged number --> C[Check it, source it, or mark it a guess]
    C --> B
    B -- every number tagged --> E{ai_tells}
    E -- strong hit --> F[Rewrite the passage]
    F --> E
    E -- clean --> D[Reader]
```

## claim_check.py

Flags every line in a markdown file that states a number without saying where the number came from.

**Install:** copy `claim_check.py` into your project. Python 3, nothing else.

**Run:** `python claim_check.py plan.md` (add `--section "Spec"` to check one section). Exits 1 when anything is flagged, so a hook, a CI step or an agent loop can stop on it.

**The tags.** Every claim with a number carries one, on the same line or bullet:

| Tag | Means |
|-----|-------|
| `[checked: file:line or command]` | someone looked at the code, data or output |
| `[source: URL or name]` | an outside source said it (say whose number it is) |
| `[guess]` | judgment, not checked |
| `[decision]` | a choice, not a fact (a price, a cap, a date) |

Dates, times, versions, step numbers, file paths and code are ignored. Words like "most" are not flagged on purpose: the tool catches the claims you can check, and the habit of tagging makes the rest visible.

**The scar (17 Nov 2026).** A spec written by my AI assistant reached me with three claims stated as facts: the daily send cap on my mailboxes, a rule inside one of my scripts, and how many sites in a lead list were missing tap-to-call. All three were wrong. None of them looked wrong, because a wrong number written flatly reads exactly like a right one. Since that day every spec runs through this check before I read it, and a guess has to say it is a guess.

**Before:**

```
$ python claim_check.py examples/spec-bad.md
claim_check: spec-bad.md: 2 line(s) with a number and no tag ([checked: ...] / [source: ...] / [guess] / [decision]):
     7: - The email provider allows 500 sends a day on the free plan.
    12: - Expected lift: 40% more signups in the first month.
```

**After:**

```
$ python claim_check.py examples/spec-good.md
claim_check: spec-good.md: every number carries a tag.
```

The numbers stayed in. The 500 got a source and the 40% got admitted as a guess, so whoever reads the plan knows which numbers to trust.

## ai_tells.py

Lints a draft for the patterns that make writing read as machine-made: the "not just X, but Y" contrast, the staged run-up ("let's dive in"), the deep-sounding closer, em dashes, chatbot residue, stock AI words, and invisible characters left behind by copy-paste.

**Install:** copy `ai_tells.py` into your project. Python 3, nothing else.

**Run:** `python ai_tells.py draft.md`. Exits 1 on any STRONG hit. Options:

- `--profile voice` adds a rhythm check for posts and notes: no more than two short sentences in a row, no flat run of same-length paragraphs, the hook alone on the first line.
- `--profile british` flags US spellings.
- `--strict` fails on weak hits too, and `--fix` strips invisible characters in place.

It is the checking half of the [humanizer](https://github.com/blader/humanizer) skill, which rewrites. Section numbers in the output (S1, S8, S22) match that skill's list, so a hit points you to the fix.

**The scars.** On 13 Oct 2026 I noticed that nothing checked my writing for AI patterns before it went out, so I wrote this lint. On 25 Oct a draft passed it clean and the humanizer still found four structural tells in it. Since then the lint is the floor and the rewrite runs anyway. On 18 Nov the rhythm check was still an opt-in flag, and it got skipped on every post drafted that day. Now `--profile voice` turns it on by default.

**Before:**

```
$ python ai_tells.py examples/ai-draft.md
examples/ai-draft.md:1: [S4 STRONG] staged run-up: "Let's dive into"
examples/ai-draft.md:3: [S1 STRONG] not X but Y: 'not just a checklist, but'
examples/ai-draft.md:3: [S12 weak] AI word: 'pivotal'
examples/ai-draft.md:3: [S3 STRONG] deep-sounding saying: 'At its core'
examples/ai-draft.md:3: [S8 STRONG] em dash: '—'
examples/ai-draft.md:5: [S2 STRONG] staged closer: "That's the real problem"
examples/ai-draft.md:5: [S4 STRONG] staged run-up: "Here's the thing"
examples/ai-draft.md:7: [S22 STRONG] chatbot residue: 'I hope this helps'

8 hits (7 strong) in 66 words.
```

**After:**

```
$ python ai_tells.py examples/clean.md --profile voice
0 hits (0 strong) in 84 words.
RHYTHM: pass.
```

## Coming next

One tool per release, each with its story:

- A guard hook that blocks an agent from reading secrets or breaking a hard rule.
- The debrief convention: how each tool logs its own failures so the same friction gets fixed after it shows up twice.

## Licence

MIT. See [LICENSE](LICENSE).
