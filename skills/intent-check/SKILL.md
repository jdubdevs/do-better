---
name: intent-check
description: Find where the user keeps correcting their AI coding agent and why — the moments, the pattern (skipped their process · wrong fact · over-built · lost context), and what to do about it. Use when the user asks "where did this go sideways", "why do I keep redoing this", "what keeps going wrong with my AI", or as the default check inside Do Better. Reads the user's own recent session transcript locally.
---

# intent-check

Diagnose the user's *correction pattern* — where they had to step in and steer the agent, and why. Evidence comes from the bundled engine; the plain-language read is yours.

## How it works (extraction is deterministic, diagnosis is the LLM)
1. **Locate the recent session transcript.** Default Claude Code location: `~/.claude/projects/**/*.jsonl` (newest = current). If on another agent, see the README for where its transcript lives.
2. **Extract (deterministic, free):**
   ```bash
   python3 engine/correction_tracker.py <transcript.jsonl> --out /tmp/turns.json
   ```
   Returns each user turn + the context-token cost of the response it triggered + a noisy keyword pre-flag. This is evidence, not judgment — no hallucination.
3. **Diagnose intent/tone (the LLM job).** Classify each turn using `engine/classify/PROMPT.md` (temperature 0): is the user `correcting_claude` (+type: routing_load · knowledge · output_quality · context), `self_clarifying`, `directive`, `positive`, or `neutral`, and are they `frustrated`? **The deterministic keyword flag is NOT the answer** — it mislabels the traps ("sorry, let me rephrase" is the user fixing *themselves*, not a correction; "nope, this works" is approval). Apply the rubric; name the evidence span for each label. *(Power users can dispatch a small/cheap model for this; the rubric is model-agnostic. `engine/classify/selftest.py --selftest` validates a classifier against fixtures before trusting it.)*

## What you report
For the user, in their language:
- **The moments** — 2-4 concrete turns where they corrected the agent, quoted, by type.
- **The pattern** — what's actually happening ("your agent keeps building more than you asked" / "it forgets a constraint you set early"). One named pattern, not a list of stats.
- **The cost** — only if notable: corrections re-read a lot of context each time; surface the token cost of corrections plainly ("each redo made it re-read ~X tokens").
- **What to do** — one or two highest-leverage fixes specific to *their* setup (a constraint to state up front, a rule to add, a habit to change).

## Don't
- Don't present a dashboard or raw percentages as the answer — they're your evidence.
- Don't trust the keyword flag over the rubric.
- Don't escalate to a deep post-mortem yourself — that's Do Better's offer to make.
