---
name: post-mortem
description: A deeper, plain-language post-mortem of why an AI coding agent keeps going wrong — beyond the quick intent-check. Use when a pattern is recurring or costly (the same frustration 3+ times, or a session that went badly), or when the user says "do a real post-mortem", "dig into why this keeps happening". Offered by Do Better when the quick check isn't enough; produces a short coaching write-up, not a metrics report.
---

# post-mortem

The deep version of intent-check — for when something keeps going wrong and a one-line fix won't cut it. A lighter, user-facing adaptation of a forensic post-mortem: thorough on the *why*, plain on the *output*.

**Only run when warranted** — a recurring or costly pattern (same failure 3+ times, a session that clearly went sideways, or the user explicitly asks). It's higher-effort; don't reach for it on a single annoyance.

## Read across four surfaces (adapted from the full 6-surface forensic)
Work from the actual transcript(s) + the intent-check evidence — read them in full, don't skim.

1. **What happened** — the specific moments, in order. Quote the real turns where it broke down. Concrete, cited, no abstraction without an example.
2. **The pattern** — what recurs across those moments (and across sessions if you have them). Name it honestly, no softening: "the agent over-builds whenever the ask is vague," not "occasional scope variance."
3. **Did your setup fire?** — the adherence check. Did the user *have* a process/rule/constraint that should have prevented this, and was it followed? Three outcomes: they had no guardrail (→ add one), they had one and the agent ignored it (→ make it harder to ignore), or they had one but it was unclear (→ sharpen it).
4. **What to change** — the concrete fixes, ranked. A prompt template, a constraint to state up front, a setting, a workflow change — specific to *their* setup and stack.

*(Dropped from the heavy version: tool-quirk codification, external-research synthesis, and the "write it into your canon" machinery — those are for maintaining a knowledge base, not coaching a user.)*

## Output
A short write-up the user can actually use:
- 3-5 sentences on the pattern (what + why), in their language.
- The honest adherence finding.
- 2-3 ranked, concrete changes — each one they could do today.

Plain prose, not a scorecard. Save it to a file only if they want a record; otherwise just tell them.

## Discipline (so the post-mortem doesn't commit the sins it's diagnosing)
- Read everything in full; cite specific turns.
- Name failure patterns honestly — no deflecting onto "the tool," no CYA.
- Fixes must be specific and doable, not "be more careful."
