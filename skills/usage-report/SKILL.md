---
name: usage-report
description: Measure what your assistant sessions cost and where it goes, from the session logs on this machine - at API prices, against the plan fee, by model, sub-agent, cache and session. Use when asked whether usage is high, whether the plan pays off, or what burns the limit.
---

# Usage report

Reads the logs in `~/.claude/projects` on this machine only. Nothing is sent anywhere.

1. **Say the scope and wait for OK:** machine, number of `*.jsonl` files, period, size. Other machines keep their own logs.
2. **Check the prices** in `scripts/prices.json`. If `_checked` is older than about a month, or the script reports a model without a price, look up the current API and plan prices and update the file.
3. **Run**, with an output folder outside any synced folder:

   ```
   python -B <this skill>/scripts/scan_usage.py --out <folder>
   python -B <this skill>/scripts/analyze_usage.py --out <folder> --plan Max
   ```

   If the user can read the weekly limit in the app, add `--week-pct <percent used> --reset <reset time, ISO UTC>`.
4. **Report four things**, each number with its section: **money** [1] against the plan fee, **limit** [2], **efficiency** [3]–[6] (model mix, sub-agents, cache, context per turn, the few sessions that cost most), **time** [7]. How many hours the assistant saved cannot be read from the logs: ask, do not estimate.
5. **End with what is not checked**, and save the totals in a memory note so the next report can compare.

## Traps

- **Count by message ID, not by log line.** One call is repeated over several lines; counting lines gives several times too much. The scan already merges them.
- **The estimated share of the weekly limit is rough.** It assumes the limit follows API prices.
- **Prices apply to the whole period.** If a price changed on the way, say so.
