# oversteer

**How often did you have to correct your coding agent — and about what?**

`oversteer` measures the *correction-frequency* of an AI coding-agent loop (Claude Code, etc.) from your real session transcripts: how often you correct the agent, **by type** (routing/load · knowledge · output-quality · context), how often you're *frustrated* (a separate, rarer signal), and what those corrections **cost in tokens**. No off-the-shelf tool measures this — every "frustration" repo is generic ML (video/review emotion); this is the agent-loop version.

It's the **observational** half of an agent-efficiency picture. The **controlled** half — A/B-testing a skill or config change on seeded tasks — is what [ponytail's agentic benchmark](https://github.com/DietrichGebert/ponytail/tree/main/benchmarks/agentic) does. oversteer tells you *which corrections actually happen in the wild*; a controlled benchmark tells you *whether a fix removes them*. Use both.

## What it is (and isn't)

- **Is:** a passive metric over your own transcripts. Deterministic extraction (free, stdlib) → an LLM intent-classifier (auditable, self-tested) → a correction-rate dashboard.
- **Isn't:** a benchmark, a linter, or a token-spend meter. For total token spend, use [`ccusage`](https://github.com/ryoppippi/ccusage) — see [TOKEN-SPEND.md](TOKEN-SPEND.md). oversteer only derives the *token cost of corrections* (the re-compound tax), not your bill.

## Pipeline

```
transcripts.jsonl  --(correction_tracker.py, deterministic, free)-->  turns.json
turns.json         --(classify/, LLM, temperature 0, SELF-TESTED)-->  labels + dashboard
```

1. **Extract** (deterministic, no API):
   ```bash
   ./correction_tracker.py ~/.claude/projects/**/*.jsonl --out turns.json
   ```
   Pulls each of *your* turns + the context-token cost of the response it triggered + a noisy keyword pre-flag.

2. **Classify** (LLM, but only after it passes its self-test — see [SPEC.md](SPEC.md)):
   ```bash
   python classify/selftest.py --selftest-offline   # wiring + gate logic, no API, no key
   python classify/selftest.py --selftest           # validate the classifier on fixtures (small spend)
   python classify/selftest.py --run turns.json      # classify your real turns -> dashboard
   ```
   The classifier **will not score your data until it correctly labels the fixtures** — the trap cases (`"sorry let me rephrase"` = you clarifying *yourself*, not a correction; `"nope, this works"` = positive despite the "nope") must be right or the run is refused. This is borrowed straight from ponytail's `--selftest` discipline.

## Why "self-tested" is the whole point

A naive keyword flag mislabels ~4× as many turns (validated: 5.1% intent-read vs 1.3% noisy-deterministic on a 156-turn sample). An LLM fixes that — *if you can trust it*. So the classifier is gated: fixed model, temperature 0, a published rubric, every label names the evidence span, and it must pass `fixtures.jsonl` (including the traps) before any real scoring. An un-self-tested classifier is just a vibe.

## The three measures

| measure | source | scope |
|---|---|---|
| **correction-rate by type** | oversteer classifier | the core signal |
| **frustration-rate** | oversteer classifier | rarer, decoupled from corrections |
| **token cost of corrections** | extractor (`usage`) × correction labels | the re-compound tax |
| *total token spend* | **`ccusage`** (external) | your bill — *not* oversteer's job |

## Status

Extraction core is production-tested. Classifier ships as a **spec + self-test harness + fixtures** ([SPEC.md](SPEC.md)) — wire it to your LLM of choice (Claude default). MIT.
