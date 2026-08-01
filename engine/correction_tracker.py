#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# ///
"""correction-tracker — extract the user's turns + per-turn context-token cost from
Claude Code transcripts, for the correction-frequency signal.

The DETERMINISTIC extraction core (reusable, no API). Each user-turn gets the
context-token cost of the assistant response it triggered (input + cache tokens =
what re-compounded to answer it) + a deterministic frustration pre-flag (NOISY —
the real signal needs the Haiku intent-pass, which distinguishes correcting-Claude
from self-clarifying from frustrated; this flag just shows the keyword baseline).

Each turn also carries its `session` (id) + `date` (YYYY-MM-DD) so a multi-session
pull can be grouped into a correction-rate trend over time (see trend.py). Single-
session callers can ignore those fields — the shape is otherwise unchanged.

Usage: correction-tracker.py <transcript.jsonl> [...] --out turns.json
"""
import json, sys, re, argparse, os

DET = re.compile("|".join([
    r"what are you doing", r"what is going on", r"what'?s going on", r"explain yourself",
    r"i told you", r"i'?ve told you", r"as i said", r"you didn'?t", r"you keep", r"you still",
    r"why did you", r"why are you", r"why would you", r"why didn'?t", r"that'?s not",
    r"that is not", r"not what i", r"that'?s wrong", r"\bnope\b", r"\bno that", r"missing context",
    r"you'?re missing", r"resisting", r"fight(ing)? me", r"frustrat", r"stop asking"]), re.I)


# Claude Code stores machine-generated content with role="user" too — tool results,
# background-task notifications, and messages relayed from peer agent sessions. Those
# are NOT the human, and they are the worst possible thing to score: they are full of
# imperative, corrective-sounding text, so they land as false "corrections". They also
# arrive WRAPPED ("Another Claude session sent a message: <agent-message ..."), so a
# leading "<" test misses them — measured on a 5,169-turn corpus, every such marker sat
# at offset 1-60, none at 0.
MACHINE = re.compile(
    r"<(agent-message|task-notification|cross-session-message|system-reminder"
    r"|local-command-stdout|local-command-stderr|command-name|command-message)\b"
    r"|SYSTEM NOTIFICATION - NOT USER INPUT", re.I)


def is_user_turn(m):
    if not isinstance(m, dict) or m.get("role") != "user":
        return None
    c = m.get("content", "")
    if not isinstance(c, str):
        return None
    c = c.strip()
    if not c or c[0] == "<" or "command-name" in c or "local-command" in c or c[:40].find("stdout") >= 0:
        return None
    # Scan a leading window, not just position 0 — enough to catch the wrapper prefix,
    # narrow enough that a human turn quoting one of these later still counts.
    if MACHINE.search(c[:200]):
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
    # session id + date for the trend grouping — from the transcript's own fields,
    # falling back to the filename stem / file mtime when a line omits them.
    sess = next((o.get("sessionId") for o in msgs if o.get("sessionId")), None) \
        or os.path.splitext(os.path.basename(path))[0]
    sess = sess[:8]
    turns = []
    for i, o in enumerate(msgs):
        text = is_user_turn(o.get("message", {}))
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
        ts = o.get("timestamp") or ""
        date = ts[:10] if len(ts) >= 10 and ts[4] == "-" else ""
        turns.append({"text": text[:600], "ctx_tokens": cost, "det_flag": bool(DET.search(text)),
                      "session": sess, "date": date})
    # backfill any blank dates within the session from its first known date (or file mtime)
    known = next((t["date"] for t in turns if t["date"]), None)
    if not known:
        import datetime
        known = datetime.date.fromtimestamp(os.path.getmtime(path)).isoformat()
    for t in turns:
        if not t["date"]:
            t["date"] = known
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
