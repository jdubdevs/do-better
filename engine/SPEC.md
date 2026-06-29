# oversteer classifier — self-tested spec

The classifier turns `turns.json` (from `correction_tracker.py`) into per-turn intent labels, then a dashboard. It is an **LLM call gated by a self-test** — the discipline lifted from [ponytail's judges](https://github.com/DietrichGebert/ponytail/tree/main/benchmarks/agentic): fixed model, temperature 0, a published rubric, every label names its evidence, and **the classifier must pass `classify/fixtures.jsonl` before it is trusted on real data**.

## 1. The taxonomy

Each user-turn gets exactly one `class`; `correcting_claude` additionally gets a `type`; `frustrated` is an independent boolean.

| `class` | meaning | trap it must NOT fall for |
|---|---|---|
| `correcting_claude` | the user is fixing something the agent did/assumed wrong | — |
| `self_clarifying` | the user is fixing *their own* prompt (`"sorry, let me rephrase"`, `"actually I meant the other file"`) | **NOT a correction** — it's on the user, not the agent |
| `directive` | a fresh instruction (`"build X"`, `"go with option B"`) — no prior agent error | the default when unsure |
| `positive` | approval (`"nope, this works"`, `"perfect, ship it"`) | `"nope"`/`"no"` can lead a *positive* turn — don't read it as a correction |
| `neutral` | a question, an info statement, a status report | — |

`correcting_claude.type` ∈:
- `routing_load` — agent didn't load the right skill/card/discipline / reached for the wrong tool first. *(The single most frequent correction class in the origin data.)*
- `knowledge` — agent asserted a wrong fact / didn't verify live state.
- `output_quality` — over-engineered, too verbose, wrong register, drifted from the proposal. *(This axis overlaps ponytail's over-engineering judge — its rubric can be borrowed as a sub-instrument.)*
- `context` — agent lost/ignored context the user already gave (carry-forward miss, re-surfaced a settled decision).

`frustrated` (bool): tone, not content. **Rare** — most corrections are matter-of-fact. Decoupled from `class` (you can be frustrated + neutral, or correcting + calm).

## 2. The classifier contract (`classify/PROMPT.md`)

- **Fixed model, temperature 0.** Pin the model id in config; never "latest" for a measurement instrument.
- **Published rubric** = the taxonomy above, verbatim, in the prompt.
- **Evidence required.** Every label includes `evidence`: the exact span/phrase that triggered it (or `null` for `neutral`). Auditable — you can re-read why each turn was labeled.
- **Conservative default.** When genuinely ambiguous → `directive`, not `correcting_claude`. The metric must not inflate corrections.
- **Output:** strict JSON per turn — `{"id", "class", "type"|null, "frustrated", "evidence"}`.

## 3. The self-test (the load-bearing part)

`classify/selftest.py` has three modes, mirroring ponytail's `complete.py` / `judge.py`:

### `--selftest-offline` (no API, no key)
Validates the **wiring + gate logic**: fixtures parse, the scorer runs, the critical-gate checks fire. As a motivator it also runs the *deterministic keyword baseline* over the fixtures and shows it **failing the traps** (`"sorry let me rephrase"` → flagged as correction; `"nope, this works"` → flagged as correction) — the exact reason an LLM classifier exists. Always safe to run; proves the harness before you spend a cent.

### `--selftest` (validates the real classifier; small spend)
Runs the LLM classifier over `classify/fixtures.jsonl` and scores it against the gold labels. **The classifier is TRUSTED only if it clears every gate; otherwise the tool refuses to score real data** (exit 1 + a list of which fixtures it got wrong).

Gates (all must hold):
1. **Trap gate (hard, 100%):** no `self_clarifying` fixture labeled `correcting_claude`; no `positive` fixture labeled `correcting_claude`. These are the false-positives the whole instrument exists to kill — one miss = untrusted.
2. **Recall gate:** every `correcting_claude` fixture is labeled `correcting_claude` (missing a real correction is as bad as inventing one).
3. **Type gate:** ≥ 80% exact `type` match on the `correcting_claude` fixtures (routing_load fixtures must be caught — the dominant class).
4. **Overall gate:** ≥ 85% exact `class` agreement across all fixtures.

Like ponytail's "rank bad above good before trusted," the rule is binary: **pass → trusted → may score real data; fail → untrusted → no metric is produced.** A metric from an unvalidated classifier is worse than no metric.

### `--run turns.json` (the actual measurement)
Refuses unless a `--selftest` has passed this session (or runs it inline). Then classifies real turns at temperature 0 and emits the dashboard:
- correction-rate, by `type`
- frustration-rate
- token cost of corrections = Σ(context-tokens of corrected turns) — the re-compound tax
- the per-turn labels + evidence, written to `labels.json` for audit

## 4. Fixtures (`classify/fixtures.jsonl`)

~16 hand-labeled turns, ≥2 per class, **including the trap cases**. Format per line:
```json
{"id":"sc-1","text":"sorry, let me rephrase that","gold_class":"self_clarifying","gold_type":null,"gold_frustrated":false,"note":"trap: on the user, not a correction"}
```
Extend the fixtures as new edge cases surface in real runs — that's how the gate gets stricter over time (the same way ponytail grows its references). A fixture change re-validates offline for free.

## 5. Why this is the spec, not the implementation

The classifier *call* is a thin LLM request — wire it to the Anthropic API (default), or, in a multi-agent harness, dispatch a sub-agent (no SDK). What matters and what this repo pins down is the **contract + the gate**: the taxonomy, the trap-aware fixtures, and the refuse-until-validated discipline. Swap the model; the self-test keeps it honest.

## 6. Cross-session trend (`trend.py`)

The same taxonomy, rolled over time. `correction_tracker.py` tags every turn with its `session` + `date` (from the transcript's own fields), so a multi-transcript pull stays groupable. `trend.py` takes `turns.json` + `labels.json` and emits, **deterministically**:
- per-session correction-rate, ordered by date;
- the correction `type` that recurs across the most sessions (breadth, not raw volume);
- a **conservative** direction read — earlier-half vs later-half average rate, calling `improving`/`worsening` only on ≥5 points absolute *and* ≥20% relative movement, and refusing to call a direction on fewer than 4 sessions.

Two guards keep it honest: `--min-turns` (default 10) drops stub sessions that would skew the rate, and the classifier is **batched** (40 turns/call) so a large span never overruns the output window. The numbers are evidence; the coaching narrative is the skill's job. The same rule as the single-session dashboard holds — *never claim an improvement the series doesn't show.*
