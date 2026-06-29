# Token spend — use ccusage (not oversteer)

oversteer deliberately does **not** measure your token bill. Total spend is a solved, off-the-shelf problem: [`ccusage`](https://github.com/ryoppippi/ccusage) reads Claude Code's local JSONL and reports usage grouped by day / week / month / session / billing-block. Reinventing it would be worse, not better.

So oversteer ships a thin **wrapper** — `./tokens.sh` — purely so the token-spend lens is one obvious command and you understand what it is, without us pretending we built it:

```bash
./tokens.sh              # -> ccusage session  (spend per coding session)
./tokens.sh daily        # spend per day
./tokens.sh monthly      # spend per month
./tokens.sh blocks       # spend per 5-hour billing block
```

`tokens.sh` is a one-liner over `npx -y ccusage@latest` — no install, no dependency added to this repo. It exists only so a newcomer doesn't have to go discover ccusage to answer "what did this cost."

## The three token lenses (don't confuse them)

| question | tool | where |
|---|---|---|
| **"what did my agent cost?"** (your bill) | **ccusage** | `./tokens.sh` — external, off-the-shelf |
| **"what did my *corrections* cost?"** (the re-compound tax) | **oversteer** | derived in `--run`: Σ context-tokens of corrected turns |
| "what did *one experiment* cost?" (A/B per task) | a controlled benchmark | e.g. ponytail's harness (`cost/turns` per cell) |

Same underlying `usage` data, three scopes. oversteer owns only the middle one — the cost specifically attributable to *correcting the agent* — because that's the number its whole reason-for-being (correction-frequency) makes meaningful. For everything else, `ccusage`.
