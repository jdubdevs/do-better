#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# ///
"""correction-tracker — extract John's turns + per-turn context-token cost from
Claude Code transcripts, for the route-efficiency / correction-frequency metric.

The DETERMINISTIC extraction core (reusable, no API). Each John-turn gets the
context-token cost of the assistant response it triggered (input + cache tokens =
what re-compounded to answer it) + a deterministic frustration pre-flag (NOISY —
the real signal needs the Haiku intent-pass, which distinguishes correcting-Claude
from self-clarifying from frustrated; this flag just shows the keyword baseline).

Usage: correction-tracker.py <transcript.jsonl> [...] --out turns.json
"""
import json, sys, re, argparse

DET = re.compile("|".join([
    r"what are you doing", r"what is going on", r"what'?s going on", r"explain yourself",
    r"i told you", r"i'?ve told you", r"as i said", r"you didn'?t", r"you keep", r"you still",
    r"why did you", r"why are you", r"why would you", r"why didn'?t", r"that'?s not",
    r"that is not", r"not what i", r"that'?s wrong", r"\bnope\b", r"\bno that", r"missing context",
    r"you'?re missing", r"resisting", r"fight(ing)? me", r"frustrat", r"stop asking"]), re.I)


def is_john_turn(m):
    if not isinstance(m, dict) or m.get("role") != "user":
        return None
    c = m.get("content", "")
    if not isinstance(c, str):
        return None
    c = c.strip()
    if not c or c[0] == "<" or "command-name" in c or "local-command" in c or c[:40].find("stdout") >= 0:
        return None
    return c


def usage_tokens(m):
    u = (m or {}).get("usage") if isinstance(m, dict) else None
    if not u:
        return 0
    return u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0)


def extract(path):
    msgs = []
    for line in open(path, errors="ignore"):
        line = line.strip()
        if not line or line[0] != "{":
            continue
        try:
            msgs.append(json.loads(line))
        except Exception:
            continue
    turns = []
    for i, o in enumerate(msgs):
        text = is_john_turn(o.get("message", {}))
        if text is None:
            continue
        # context-token cost = the next assistant message's usage (what it re-read to answer)
        cost = 0
        for j in range(i + 1, min(i + 8, len(msgs))):
            mm = msgs[j].get("message", {})
            if isinstance(mm, dict) and mm.get("role") == "assistant":
                cost = usage_tokens(mm)
                if cost:
                    break
        turns.append({"text": text[:600], "ctx_tokens": cost, "det_flag": bool(DET.search(text))})
    return turns


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--out", default="turns.json")
    a = ap.parse_args()
    allt = []
    for p in a.paths:
        allt.extend(extract(p))
    allt = [{"id": f"t{k}", **t} for k, t in enumerate(allt)]   # stable per-turn id for the classifier
    json.dump(allt, open(a.out, "w"), indent=1, ensure_ascii=False)
    n = len(allt)
    flagged = sum(1 for t in allt if t["det_flag"])
    avg = sum(t["ctx_tokens"] for t in allt) / max(1, sum(1 for t in allt if t["ctx_tokens"]))
    print(f"turns={n}  det_flagged={flagged} ({100*flagged/max(1,n):.1f}%)  avg_ctx_tokens/turn={avg/1000:.0f}k  out={a.out}")


if __name__ == "__main__":
    main()
