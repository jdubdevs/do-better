#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# ///
"""trend — roll session-tagged turns + their labels into a correction-rate trend
over time. The cross-session view: not one bad moment, but the recurring pattern
and whether the user is actually getting better at steering the agent.

DETERMINISTIC aggregation (no API). Inputs are produced upstream:
  - turns.json   : correction_tracker.py output (each turn carries session + date)
  - labels.json  : classify/selftest.py --run output ({id: {class,type,...}})

Groups turns by session (ordered by the session's earliest date), computes each
session's correction-rate / dominant type / frustration, and a conservative
direction read (improving | worsening | steady) from earlier-half vs later-half.
The numbers are evidence; the coaching narrative is the skill's job, not this.

Usage: trend.py turns.json [--labels classify/labels.json] [--out trend.json]
"""
import json, argparse
from pathlib import Path
from collections import defaultdict

CORR = "correcting_claude"


# The rate comes from Q1 (contains_correction), not from the descriptive 5-class label.
# Real turns are compound — "yes to that, but the CTA is off-brand" is an approval AND a
# correction — and forcing one class onto them measured 38% inter-rater agreement vs 79%
# for the binary. Falls back to the v1 single-class shape so older labels.json still read.
def is_correction(lab):
    if "contains_correction" in lab:
        return bool(lab["contains_correction"])
    return lab.get("class") == CORR


def corr_types(lab):
    t = lab.get("correction_types")
    if isinstance(t, list):
        return [x for x in t if x]
    return [lab["type"]] if lab.get("type") else []


def load(p):
    return json.loads(Path(p).read_text())


def build(turns, labels):
    # group by session; each session keeps its turns + earliest date
    byses = defaultdict(lambda: {"turns": [], "date": None})
    for t in turns:
        s = byses[t.get("session", "?")]
        s["turns"].append(t)
        d = t.get("date") or ""
        if d and (s["date"] is None or d < s["date"]):
            s["date"] = d
    sessions = []
    for sid, s in byses.items():
        rows = s["turns"]
        n = len(rows) or 1
        corr, by_type, frust, tok = [], {}, 0, 0
        for r in rows:
            lab = labels.get(r["id"], {})
            if is_correction(lab):
                corr.append(r)
                for ty in (corr_types(lab) or ["unspecified"]):
                    by_type[ty] = by_type.get(ty, 0) + 1   # multi-label: one turn may add to 2
                tok += r.get("ctx_tokens", 0)
            frust += bool(lab.get("frustrated"))
        dom = max(by_type.items(), key=lambda x: x[1])[0] if by_type else None
        sessions.append({
            "session": sid, "date": s["date"] or "", "turns": len(rows),
            "corrections": len(corr), "correction_rate": round(len(corr) / n, 4),
            "dominant_type": dom, "by_type": by_type,
            "frustration_rate": round(frust / n, 4), "correction_ctx_tokens": tok,
        })
    # order by date, then session id (stable)
    sessions.sort(key=lambda x: (x["date"], x["session"]))
    return sessions


def direction(sessions):
    """Conservative earlier-half vs later-half read on correction-rate.
    Needs >=4 sessions to call a direction; below that it's 'too few'."""
    if len(sessions) < 4:
        return {"verdict": "too_few", "early_rate": None, "late_rate": None,
                "delta_pts": None, "note": "need >=4 sessions to read a trend"}
    mid = len(sessions) // 2
    early = sessions[:mid]
    late = sessions[mid:]
    er = sum(s["correction_rate"] for s in early) / len(early)
    lr = sum(s["correction_rate"] for s in late) / len(late)
    delta = lr - er  # negative = fewer corrections later = improving
    # meaningful = >=5 percentage points absolute AND >=20% relative
    rel = (delta / er) if er else 0
    if delta <= -0.05 and rel <= -0.20:
        verdict = "improving"
    elif delta >= 0.05 and rel >= 0.20:
        verdict = "worsening"
    else:
        verdict = "steady"
    return {"verdict": verdict, "early_rate": round(er, 4), "late_rate": round(lr, 4),
            "delta_pts": round(delta * 100, 1)}


def recurring_type(sessions):
    """Which correction type recurs across the most sessions (breadth, not volume)."""
    breadth, volume = defaultdict(int), defaultdict(int)
    for s in sessions:
        for ty, c in s["by_type"].items():
            breadth[ty] += 1
            volume[ty] += c
    if not breadth:
        return None
    top = max(breadth.items(), key=lambda x: (x[1], volume[x[0]]))[0]
    return {"type": top, "in_sessions": breadth[top], "of_sessions": len(sessions),
            "total": volume[top]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("turns")
    ap.add_argument("--labels", default=str(Path(__file__).parent / "classify" / "labels.json"))
    ap.add_argument("--out", default="trend.json")
    ap.add_argument("--min-turns", type=int, default=10,
                    help="ignore sessions shorter than this in the trend (stub sessions skew the rate)")
    a = ap.parse_args()
    turns = load(a.turns)
    labels = load(a.labels)
    allses = build(turns, labels)
    sessions = [s for s in allses if s["turns"] >= a.min_turns]
    dropped = len(allses) - len(sessions)
    out = {"sessions": sessions, "direction": direction(sessions),
           "recurring": recurring_type(sessions),
           "span": {"sessions": len(sessions), "dropped_short": dropped,
                    "min_turns": a.min_turns,
                    "from": sessions[0]["date"] if sessions else None,
                    "to": sessions[-1]["date"] if sessions else None}}
    Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False))
    d = out["direction"]
    drop = f", {dropped} short dropped" if dropped else ""
    print(f"== correction-rate trend ({out['span']['sessions']} sessions{drop}, "
          f"{out['span']['from']} -> {out['span']['to']}) ==")
    for s in sessions:
        bar = "#" * round(s["correction_rate"] * 40)
        print(f"  {s['date']}  {s['session']}  {s['correction_rate']:5.0%} "
              f"{bar:<40} {s['corrections']}/{s['turns']}  {s['dominant_type'] or '-'}")
    if d["verdict"] in ("improving", "worsening", "steady"):
        print(f"\ndirection: {d['verdict'].upper()}  "
              f"(early {d['early_rate']:.0%} -> late {d['late_rate']:.0%}, {d['delta_pts']:+.0f} pts)")
    else:
        print(f"\ndirection: {d['note']}")
    r = out["recurring"]
    if r:
        print(f"recurring type: {r['type']} (in {r['in_sessions']}/{r['of_sessions']} sessions, {r['total']} total)")
    print(f"full series -> {a.out}")


if __name__ == "__main__":
    main()
