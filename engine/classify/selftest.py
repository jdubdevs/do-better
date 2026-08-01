#!/usr/bin/env python3
"""oversteer classifier + self-test harness (stdlib only).

The classifier is an LLM call gated by a self-test: it must label the trap-aware
fixtures correctly before it is trusted on real data. See ../SPEC.md.

  python selftest.py --selftest-offline   # wiring + gate logic + baseline demo, NO API/key
  python selftest.py --selftest           # validate the LLM classifier on fixtures (small spend)
  python selftest.py --run turns.json     # classify real turns -> dashboard (refuses unless selftest passed)

Model is PINNED (a measurement instrument never uses "latest"). Temperature 0.
Wire to any LLM by editing classify_llm(); default = Anthropic Messages API,
ANTHROPIC_API_KEY in env. In a multi-agent harness, dispatch a sub-agent instead.
"""
import argparse, json, os, re, sys, urllib.request
from pathlib import Path

HERE = Path(__file__).parent
FIXTURES = HERE / "fixtures.jsonl"
PROMPT = (HERE / "PROMPT.md").read_text()
MODEL = "claude-haiku-4-5-20251001"          # pinned
TRUST_FLAG = HERE / ".selftest-passed"

# The noisy deterministic baseline (what an LLM has to beat) — kept ONLY to
# demonstrate, offline, why it can't be trusted (it flags the traps).
DET = re.compile("|".join([
    r"\bnope\b", r"\bno that", r"that'?s (not|wrong)", r"you didn'?t", r"i told you",
    r"missing context", r"you'?re missing", r"sorry", r"let me rephrase", r"why (did|are) you",
]), re.I)


def load_fixtures():
    return [json.loads(l) for l in FIXTURES.read_text().splitlines() if l.strip()]


# --- schema readers (v2 fields, with fallback to the v1 single-class shape) -------
# v1 asked one mutually-exclusive class per turn. Measured on a real 4,875-turn corpus,
# 12 independent raters agreed only 38% of the time — because real turns are compound
# ("yes to that — but the CTA is off-brand") and each rater picked a different one of
# several true labels. Asking "does this turn CONTAIN a correction?" as its own binary
# measured 79% agreement on the same turns. So the rate now comes from Q1, and the
# 5-class label is kept as description only.
def lab_is_correction(lab):
    if "contains_correction" in lab:
        return bool(lab["contains_correction"])
    return lab.get("class") == "correcting_claude"          # v1 labels


def lab_types(lab):
    t = lab.get("correction_types")
    if isinstance(t, list):
        return [x for x in t if x]
    return [lab["type"]] if lab.get("type") else []          # v1 labels


def gold_is_correction(f):
    if "gold_contains_correction" in f:
        return bool(f["gold_contains_correction"])
    return f["gold_class"] == "correcting_claude"


def gold_types(f):
    if isinstance(f.get("gold_types"), list):
        return [x for x in f["gold_types"] if x]
    return [f["gold_type"]] if f.get("gold_type") else []


def baseline_label(text):
    # crude: any keyword hit -> correction. This is the thing that's WRONG.
    hit = bool(DET.search(text))
    return {"contains_correction": hit, "correction_types": [],
            "class": "correcting_claude" if hit else "neutral"}


def classify_llm(turns, model=MODEL):
    """turns: [{"id","text"}]. Returns {id: {class,type,frustrated,evidence}}.
    Anthropic Messages API via stdlib urllib. Edit this one function to swap LLMs."""
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        sys.exit("ANTHROPIC_API_KEY not set (needed for --selftest / --run; --selftest-offline needs no key).")
    # Batch so a cross-session pull (hundreds of turns) never overruns the output
    # window — one call's JSON array stays well under max_tokens. Labels merge by id.
    BATCH = 40
    out = {}
    for i in range(0, len(turns), BATCH):
        chunk = turns[i:i + BATCH]
        user = "Label these turns. Return ONLY a JSON array of objects, one per turn.\n\n" + \
            json.dumps([{"id": t["id"], "text": t["text"]} for t in chunk], ensure_ascii=False)
        body = json.dumps({
            "model": model, "max_tokens": 4096, "temperature": 0,
            "system": PROMPT, "messages": [{"role": "user", "content": user}],
        }).encode()
        req = urllib.request.Request(
            "https://api.anthropic.com/v1/messages", data=body, method="POST",
            headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
        with urllib.request.urlopen(req, timeout=120) as r:
            txt = json.loads(r.read())["content"][0]["text"]
        arr = json.loads(txt[txt.find("["): txt.rfind("]") + 1])
        out.update({o["id"]: o for o in arr})
    return out


def score(pred, fixtures):
    """Returns (trusted: bool, report: list[str]).

    Gates on Q1 (contains_correction) — the field the rate is computed from.
    `class` is scored but held to a looser bar: it is descriptive, and on compound
    turns two careful raters can reasonably differ without harming the measurement.
    """
    rep, trap_fail, recall_fail, cls_ok = [], 0, 0, 0
    q1_ok, type_ok, type_n = 0, 0.0, 0
    for f in fixtures:
        p = pred.get(f["id"], {})
        gq1, pq1 = gold_is_correction(f), lab_is_correction(p)
        q1_ok += (gq1 == pq1)
        cls_ok += (p.get("class") == f["gold_class"])
        # trap gate — called a correction where there is none
        if not gq1 and pq1:
            trap_fail += 1
            rep.append(f"  TRAP FAIL [{f['id']}] gold=no-correction pred=correction :: {f['text']!r}")
        # recall gate — missed a real correction
        if gq1 and not pq1:
            recall_fail += 1
            rep.append(f"  RECALL FAIL [{f['id']}] missed a real correction :: {f['text']!r}")
        # type gate — set overlap (Jaccard), since types are multi-label now
        if gq1:
            type_n += 1
            g, q = set(gold_types(f)), set(lab_types(p))
            type_ok += (len(g & q) / len(g | q)) if (g | q) else 1.0
    n = len(fixtures)
    q1_rate, cls_rate = q1_ok / n, cls_ok / n
    type_rate = (type_ok / type_n) if type_n else 1.0
    gates = {
        "trap (must be 0 fails)": trap_fail == 0,
        "recall (must be 0 misses)": recall_fail == 0,
        "contains_correction >= 90%": q1_rate >= 0.90,
        "type overlap >= 70%": type_rate >= 0.70,
        "class (descriptive) >= 70%": cls_rate >= 0.70,
    }
    rep.append(f"  contains_correction: {q1_rate:.0%} | type overlap: {type_rate:.0%} | class: {cls_rate:.0%}")
    for g, ok in gates.items():
        rep.append(f"  [{'PASS' if ok else 'FAIL'}] {g}")
    return all(gates.values()), rep


def cmd_offline(fx):
    print("== --selftest-offline (no API) ==")
    print(f"fixtures: {len(fx)} parsed from {FIXTURES.name}")
    base = {f["id"]: baseline_label(f["text"]) for f in fx}
    trusted, rep = score(base, fx)
    print("\nDeterministic keyword baseline scored against gold (this is what the LLM must BEAT):")
    print("\n".join(rep))
    print(f"\nbaseline trusted? {trusted}  <-  expected FALSE (it flags the traps; that's why the LLM exists).")
    print("gate logic + fixtures OK. Run --selftest to validate the real classifier.")
    return 0


def cmd_selftest(fx):
    print(f"== --selftest (model={MODEL}, temp=0) ==")
    pred = classify_llm(fx)
    trusted, rep = score(pred, fx)
    print("\n".join(rep))
    if trusted:
        TRUST_FLAG.write_text(MODEL)
        print("\nTRUSTED. Classifier may now score real data (--run).")
        return 0
    print("\nUNTRUSTED — refusing to score real data. Fix the prompt/fixtures and re-run.")
    return 1


def cmd_run(fx, turns_path):
    if not TRUST_FLAG.exists():
        print("Run --selftest first (the classifier must be validated before it scores real data).")
        return 1
    turns = json.loads(Path(turns_path).read_text())
    rows = turns if isinstance(turns, list) else turns.get("turns", [])
    pred = classify_llm(rows)
    (HERE / "labels.json").write_text(json.dumps(pred, indent=2, ensure_ascii=False))
    corr = [r for r in rows if lab_is_correction(pred.get(r["id"], {}))]
    by_type, frust, tok = {}, 0, 0
    for r in rows:
        p = pred.get(r["id"], {})
        if lab_is_correction(p):
            for ty in (lab_types(p) or ["unspecified"]):
                by_type[ty] = by_type.get(ty, 0) + 1   # multi-label: a turn can add to 2 types
            tok += r.get("ctx_tokens", 0)
        frust += bool(p.get("frustrated"))
    n = len(rows) or 1
    print(f"== oversteer dashboard ({len(rows)} turns) ==")
    print(f"correction-rate: {len(corr)/n:.1%}  ({len(corr)}/{n})")
    for t, c in sorted(by_type.items(), key=lambda x: -x[1]):
        print(f"   {t:14} {c}")
    print(f"frustration-rate: {frust/n:.1%}")
    tot_tok = sum(r.get("ctx_tokens", 0) for r in rows)
    share = (100 * tok / tot_tok) if tot_tok else 0
    print(f"ctx-tokens in correction turns: {tok:,} of {tot_tok:,} ({share:.1f}%)")
    print("   (measured across 178 sessions this runs ~4% — the real cost of correcting is")
    print("    your attention and your turns, not tokens. Read the rate, not this number.)")
    print(f"per-turn labels + evidence -> {(HERE/'labels.json')}")
    return 0


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--selftest-offline", action="store_true")
    g.add_argument("--selftest", action="store_true")
    g.add_argument("--run", metavar="turns.json")
    a = ap.parse_args()
    fx = load_fixtures()
    if a.selftest_offline:
        sys.exit(cmd_offline(fx))
    if a.selftest:
        sys.exit(cmd_selftest(fx))
    sys.exit(cmd_run(fx, a.run))


if __name__ == "__main__":
    main()
