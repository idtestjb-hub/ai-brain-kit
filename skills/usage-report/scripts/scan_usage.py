"""Reads the session logs and writes one row per model call (merged by message ID).

  python -B scan_usage.py --out <folder> [--root <projects folder>]
Writes calls.csv and limit_events.csv in the output folder and prints a short summary.
"""
import argparse
import csv
import json
import os
import re

LIMIT_RE = re.compile(r"(usage limit|limit reached|hit your limit|5-hour limit|weekly limit)", re.I)
KEYS = ["id", "ts", "project", "session", "sidechain", "model", "inp", "cw", "cw5", "cw1h", "cr", "out"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--root", default=os.path.join(os.path.expanduser("~"), ".claude", "projects"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    calls, limits, files, bad = {}, [], 0, 0
    for dp, _, fns in os.walk(a.root):
        for fn in (f for f in fns if f.endswith(".jsonl")):
            files += 1
            path = os.path.join(dp, fn)
            parts = os.path.relpath(path, a.root).split(os.sep)
            project, sub = parts[0][-60:], "subagents" in parts
            with open(path, encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    limit = "limit" in line and ('"isApiErrorMessage":true' in line or '"error"' in line)
                    if '"usage"' not in line and not limit:
                        continue
                    try:
                        o = json.loads(line)
                    except ValueError:
                        bad += 1
                        continue
                    m = o.get("message") if isinstance(o.get("message"), dict) else {}
                    if o.get("type") != "assistant":
                        continue
                    if limit and LIMIT_RE.search(json.dumps(m.get("content", ""))[:400]):
                        limits.append((o.get("timestamp", ""), project, o.get("sessionId", "")))
                    u, mid = m.get("usage"), m.get("id")
                    if not u or not mid:
                        continue
                    cc = u.get("cache_creation") or {}
                    rec = {"id": mid, "ts": o.get("timestamp", ""), "project": project, "session": o.get("sessionId", ""),
                           "sidechain": int(bool(o.get("isSidechain")) or sub), "model": m.get("model", ""),
                           "inp": u.get("input_tokens") or 0, "cw": u.get("cache_creation_input_tokens") or 0,
                           "cw5": cc.get("ephemeral_5m_input_tokens") or 0, "cw1h": cc.get("ephemeral_1h_input_tokens") or 0,
                           "cr": u.get("cache_read_input_tokens") or 0, "out": u.get("output_tokens") or 0}
                    # the same message ID appears on several lines: keep the one with the most output
                    if mid not in calls or rec["out"] >= calls[mid]["out"]:
                        calls[mid] = rec
    with open(os.path.join(a.out, "calls.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=KEYS)
        w.writeheader()
        w.writerows(sorted(calls.values(), key=lambda r: r["ts"]))
    with open(os.path.join(a.out, "limit_events.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ts", "project", "session"])
        w.writerows(sorted(limits))
    ts = sorted(r["ts"] for r in calls.values() if r["ts"])
    print(f"files: {files} | unreadable lines: {bad} | model calls: {len(calls):,} | limit messages: {len(limits)}")
    if ts:
        print(f"period: {ts[0][:10]} to {ts[-1][:10]}")


if __name__ == "__main__":
    main()
