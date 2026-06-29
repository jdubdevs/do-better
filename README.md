# Do Better

**When your AI coding agent keeps making you step in — point it here, and it tells you why and how to fix it.**

You're working with an AI agent (Claude Code, Cursor, Codex). It's mostly great, but you keep having to correct it — redo the same ask, re-explain a thing you already said, rein it in when it over-builds. *Do Better* reads your own session, finds those moments, names the pattern, and coaches you to steer it better — in plain language, fit to how you actually work.

It is **not** a dashboard. The output is a human answer: *here's where it went sideways, here's why, here's the one thing to change.*

> Built for **Claude Code** (works out of the box). Cursor/Codex users — see [Other agents](#other-agents); you can point your own agent at this repo and have it set itself up.

## Who this is for

- People using an AI coding agent who keep having to correct it — from **non-technical "vibe-coders"** who just want it to stop fighting them, to **engineers** running Claude Code all day who want to see where the loop leaks.
- Anyone who's ever thought *"is this actually helping, or am I just getting better at cleaning up after it?"*

## The suite

| skill | what it answers |
|---|---|
| **`do-better`** | the front door — say "do better" / "this is driving me nuts" and it runs the right check and coaches you |
| **`intent-check`** | *where* do you keep correcting it, and *why* (skipped your process · wrong fact · over-built · lost context) |
| **`usage-check`** | what is it *costing* you (plain-language token spend) |
| **`post-mortem`** | a deeper pass when one pattern keeps recurring — offered when the quick check isn't enough |

## How it works — facts are deterministic, judgment is the model

```
your session log ──▶ extractor (deterministic, free) ──▶ classifier (model, self-tested) ──▶ your AI coaches you
                     pulls the turns + token cost          reads tone/intent                  plain, fit to your setup
```

The split is the point: a **CLI** pulls the evidence (no hallucination), the **model** reads intent and tone, and **your AI** turns it into a plain answer in your words. The rigor lives in the engine; the warmth lives in the conversation.

## Why a model, not keywords (the honest before/after)

A naive keyword flag is wrong far more than it's right. On a labeled fixture set, the bundled self-test shows it scoring **29%** and tripping on the obvious traps — it reads *"sorry, let me rephrase"* (you fixing your own prompt) and *"nope, this works"* (approval) as if they were corrections:

```
$ python3 engine/classify/selftest.py --selftest-offline
  TRAP FAIL [sc-1] gold=self_clarifying pred=correcting_claude :: 'sorry, let me rephrase that'
  TRAP FAIL [po-1] gold=positive       pred=correcting_claude :: 'nope, this works — ship it'
  class agreement: 29%
```

A rubric-driven model read fixes that. On a 156-turn sample, the model read flagged **5.1%** of turns as real corrections versus **1.3%** for the keyword baseline — about **4× cleaner** signal. And the classifier won't score your data until it passes that self-test (it must label the traps correctly first) — an un-validated classifier is just a vibe.

*(Honest scope: validated on a labeled fixture set, not benchmarked at scale. The classifier is bring-your-own-model.)*

## Quick start (Claude Code)

```bash
git clone https://github.com/<you>/do-better && cd do-better
# point Claude Code at the skills (copy or symlink into ~/.claude/skills/, or install as a plugin)
```

Then, mid-session, when it frustrates you:

```
/do-better
```

It finds your recent session, runs the checks, and talks you through it. No setup files to edit — your AI does the onboarding.

To try the engine directly:
```bash
python3 engine/correction_tracker.py ~/.claude/projects/**/*.jsonl --out turns.json
python3 engine/classify/selftest.py --selftest-offline   # see the gate, no API key needed
engine/tokens.sh                                          # your spend (via ccusage)
```

## Other agents <a id="other-agents"></a>

Do Better is **Claude-Code-first**, but portable:

- **Token spend already works elsewhere.** `usage-check` delegates to [`ccusage`](https://github.com/ryoppippi/ccusage), which supports **Codex, OpenCode, and Amp** (`engine/tokens.sh codex`, etc.).
- **For Cursor / Codex / another agent:** the only Claude-Code-specific piece is *where the session transcript lives* and its JSONL shape (`engine/correction_tracker.py` reads `~/.claude/projects/**/*.jsonl`). The engine is ~90 lines of stdlib + one prompt — so the easiest path is to **point your own agent at this repo and say "set this up for my agent"**: it can read the extractor, find your agent's transcript/log location, and adapt the parser. The classifier prompt + self-test are model- and agent-agnostic as-is.

## What's *Claude Code*? (if you're newer to this)

Claude Code is Anthropic's AI coding agent that runs in your terminal and keeps a local log of each session. Do Better reads that log — locally, nothing uploaded — to show you where the agent and you keep getting crossed up.

## Privacy

Everything runs locally on your own machine, against your own session logs. Nothing is sent anywhere except the per-turn classification call to whatever model you choose to use.

## Author / license

Built by **John Weng** — a practitioner-scholar who got tired of re-correcting his own AI and measured it instead (on his own sessions, each correction re-read roughly **half a million tokens** of context — the tax this is built to cut). MIT.
