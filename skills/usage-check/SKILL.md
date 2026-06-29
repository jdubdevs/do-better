---
name: usage-check
description: Show the user what their AI coding agent is costing them, in plain language. Use when the user asks "what's this costing me", "how much am I spending on AI", "token usage", "am I burning money", or as the spend lens inside Do Better. Delegates to the off-the-shelf ccusage tool; nothing is reinvented.
---

# usage-check

Tell the user what their agent costs — clearly, without making them learn a billing tool.

## How it works
Token spend is a solved problem — [`ccusage`](https://github.com/ryoppippi/ccusage) reads the local usage logs. This skill just runs it and translates the output.

```bash
engine/tokens.sh            # ccusage session  (spend per session)
engine/tokens.sh daily      # per day
engine/tokens.sh monthly    # per month
engine/tokens.sh blocks     # per 5-hour billing block
```

`ccusage` covers Claude Code, **Codex, OpenCode, and Amp** out of the box — so this works beyond Claude Code (`ccusage codex`, etc.).

## What you report
- The headline number in plain terms ("about $X this week, mostly in three long sessions").
- Where it's going, if a pattern jumps out (one or two heavy sessions / days).
- A grounded tip only if warranted — e.g., long sessions re-read everything each turn, so clearing/starting fresh sooner is the lever. Don't moralize about spend.

## Boundary
This is *spend* — the bill. It is **not** the cost of corrections specifically (that's `intent-check`, which ties token cost to the moments you had to step in). Keep the two distinct.
