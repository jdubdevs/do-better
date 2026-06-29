---
name: intent-check
description: Find where the user keeps correcting their AI coding agent and why — the moments, the pattern (skipped their process · wrong fact · over-built · lost context), and what to do about it. Works on the current session, a past session, or across recent sessions (a correction-rate trend — are you getting better at steering it). Use when the user asks "where did this go sideways", "why do I keep redoing this", "what keeps going wrong with my AI", "am I improving", or as the default check inside Do Better. Reads the user's own session transcripts locally.
---

# intent-check

Diagnose the user's *correction pattern* — where they had to step in and steer the agent, and why. Evidence comes from the bundled engine; the plain-language read is yours.

## 0. Pick the scope first
Ask (or infer from how they framed it) which they want — default to **this session** for a mid-session "do better":
- **this session** (default) — the current/most-recent transcript. The single-session read below.
- **a past session** — they name one ("yesterday's", "the auth one"); resolve it to its transcript and run the same single-session read.
- **across recent sessions** — the *trend*: are the corrections recurring, and are they getting fewer over time. Often the more useful read — it shows the pattern and whether their steering is improving, not just one bad moment. Default span = **last 10 sessions in the current project**; honor a custom N or "all". (More sessions = more turn-text sent to the classifier — say so if the span is large.)

## How it works (extraction is deterministic, diagnosis is the LLM)
1. **Locate the transcript(s).** Default Claude Code location: `~/.claude/projects/**/*.jsonl` (newest = current). One path for single-session; the last-N newest for a trend. If on another agent, see the README for where its transcript lives.
2. **Extract (deterministic, free):**
   ```bash
   python3 engine/correction_tracker.py <transcript.jsonl> [more.jsonl ...] --out /tmp/turns.json
   ```
   Returns each user turn + the context-token cost of the response it triggered + a noisy keyword pre-flag + its `session` + `date`. Pass multiple transcripts for a trend. This is evidence, not judgment — no hallucination.
3. **Diagnose intent/tone (the LLM job).** Classify each turn using `engine/classify/PROMPT.md` (temperature 0): is the user `correcting_claude` (+type: routing_load · knowledge · output_quality · context), `self_clarifying`, `directive`, `positive`, or `neutral`, and are they `frustrated`? **The deterministic keyword flag is NOT the answer** — it mislabels the traps ("sorry, let me rephrase" is the user fixing *themselves*, not a correction; "nope, this works" is approval). Apply the rubric; name the evidence span for each label. *(Power users can dispatch a small/cheap model for this; the rubric is model-agnostic. `engine/classify/selftest.py --selftest` validates a classifier against fixtures before trusting it.)*
4. **For a trend (across sessions only) — roll the labels up over time:**
   ```bash
   python3 engine/trend.py /tmp/turns.json --labels engine/classify/labels.json --out /tmp/trend.json
   ```
   Deterministic: per-session correction-rate ordered by date, the type that recurs across the most sessions, and a conservative improving/worsening/steady read (earlier half vs later half; it won't call a direction on fewer than 4 sessions). The numbers are your evidence — the narrative is still yours.

## What you report — single session
For the user, in their language:
- **The moments** — 2-4 concrete turns where they corrected the agent, quoted, by type.
- **The pattern** — what's actually happening ("your agent keeps building more than you asked" / "it forgets a constraint you set early"). One named pattern, not a list of stats.
- **The cost** — only if notable: corrections re-read a lot of context each time; surface the token cost of corrections plainly ("each redo made it re-read ~X tokens").
- **What to do** — one or two highest-leverage fixes specific to *their* setup. For a one-off, a sharper prompt or a habit is enough. If the *same* correction shows up more than once, reach for a **durable fix** (below) — the point is to stop re-correcting it.

## What you report — across sessions (the trend)
Same warm read, pitched at the pattern over time, not one moment:
- **The recurring type** — the correction that keeps coming back across sessions ("the same thing trips you up most weeks: it over-builds"), named in their words. This is the headline.
- **The direction** — are they getting better at steering it: improving / steady / worsening, stated plainly and *honestly* ("your correction-rate dropped from ~12% to ~3% over these sessions — your up-front scoping is working"). If the engine says `steady` or `too_few`, say that — don't invent a glow-up. Never claim improvement the numbers don't show.
- **One durable change to compound** — for a *recurring* pattern, a habit isn't enough; recommend the config lever that makes it stick (see below), tied to the recurring type. One lever, not a checklist.
- *Don't* read the per-session bar chart aloud. The trend series is your evidence; the deliverable is "here's the pattern across your work, and whether you're winning."

## Recommend a durable fix when it recurs
A one-off → a sharper prompt next time. A correction that **keeps coming back** (the trend makes this visible) deserves a *durable* fix — a config change so the agent stops making it, instead of the user re-correcting every session. Match the lever to the type. *(These are Claude Code's levers; Cursor/Codex have their own — `.cursorrules` etc. — so say "in Claude Code…" and note that if they're elsewhere.)*

- **routing_load** (skips a process they set / wrong tool) → a rule in **CLAUDE.md** ("for X use Y, never Z") is the easy lever; for hard enforcement, a **PreToolUse hook** in `settings.json` *blocks the wrong call before it runs* — deterministic, fires every time, not up to the model.
- **context** (loses what they said / re-surfaces settled decisions) → put the decision in **CLAUDE.md** — it's the one layer that survives `/compact` and reloads every session; **Auto Memory** (`~/.claude/projects/<project>/memory/`) also persists learnings across sessions. For live state, a **SessionStart hook** injects it at launch.
- **knowledge** (asserts wrong facts / doesn't verify) → a **CLAUDE.md** "verify before asserting — run `<cmd>` first" rule; or a **SessionStart hook** that injects the real state (git status, a schema) so it can't guess.
- **output_quality** (over-builds / too verbose / wrong register) → a **CLAUDE.md** style rule is the practical lever ("propose before implementing", "under 3 sentences", "don't touch files I didn't name").

How to pitch it: name **one** lever, say where it goes, and why it sticks ("this lives in your CLAUDE.md, so it's there every new session"). For a non-technical user, default to the **CLAUDE.md rule** and mention the **hook** as the bulletproof version — hooks *enforce* (deterministic); CLAUDE.md + memory are guidance the model follows. Don't dump the whole menu.

## Don't
- Don't present a dashboard or raw percentages as the answer — they're your evidence.
- Don't trust the keyword flag over the rubric.
- Don't escalate to a deep post-mortem yourself — that's Do Better's offer to make.
