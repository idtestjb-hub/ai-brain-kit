"""Turns calls.csv into costs at API prices and shows where they go.

  python -B analyze_usage.py --out <folder with calls.csv> [--plan Max] [--week-pct 53 --reset 2026-11-28T17:00:00Z]
Details go to detail_sessions.csv in the same folder.
"""
import argparse
import csv
import json
import os
from collections import defaultdict
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
WEEK = timedelta(days=7)


def when(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--plan", default="Max")
    ap.add_argument("--week-pct", type=float, help="share of the weekly limit used, in percent")
    ap.add_argument("--reset", help="when the current week resets, ISO UTC")
    a = ap.parse_args()
    with open(os.path.join(HERE, "prices.json"), encoding="utf-8") as f:
        prices = json.load(f)
    fee = prices["plans_usd_month"].get(a.plan)
    rows, no_price = [], defaultdict(int)
    with open(os.path.join(a.out, "calls.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if not r["ts"] or r["model"] in ("", "<synthetic>"):
                continue
            name = next((k for k in sorted(prices["models"], key=len, reverse=True) if k in r["model"]), None)
            if not name:
                no_price[r["model"]] += 1
                continue
            p = prices["models"][name]
            for k in ("inp", "cw", "cw5", "cw1h", "cr", "out", "sidechain"):
                r[k] = int(r[k])
            cw5 = r["cw5"] if (r["cw5"] or r["cw1h"]) else r["cw"]
            r["parts"] = {"input": r["inp"] * p["input"] / 1e6, "cache writes": (cw5 * 1.25 + r["cw1h"] * 2) * p["input"] / 1e6,
                          "cache reads": r["cr"] * p["cache_read"] / 1e6, "output": r["out"] * p["output"] / 1e6}
            r["usd"], r["dt"], r["family"] = sum(r["parts"].values()), when(r["ts"]), name.split("-")[0]
            rows.append(r)
    if no_price:
        print("WARNING, no price in prices.json (left out):", dict(no_price))
    if not rows:
        print("No priced calls found.")
        return
    total = sum(r["usd"] for r in rows) or 1e-9
    print(f"prices checked {prices['_checked']} | calls: {len(rows):,} | cost at API prices: ${total:,.0f}")

    months, families = defaultdict(lambda: defaultdict(float)), sorted({r["family"] for r in rows})
    for r in rows:
        months[r["ts"][:7]][r["family"]] += r["usd"]
    print(f"\n[1] By month, USD at API prices (plan {a.plan}: ${fee}/month)")
    print("month | " + " | ".join(families) + " | total | times the fee")
    for m, d in sorted(months.items()):
        s = sum(d.values())
        print(f"{m} | " + " | ".join(f"{d[x]:,.0f}" for x in families) + f" | {s:,.0f} | {f'{s / fee:.1f}' if fee else '-'}")

    if a.week_pct and a.reset:
        end, now = when(a.reset), datetime.now(timezone.utc)
        weeks = defaultdict(float)
        for r in rows:
            weeks[(end - r["dt"]) // WEEK] += r["usd"]
        cap = weeks[0] / (a.week_pct / 100)
        gone = 1 - (end - now) / WEEK
        print(f"\n[2] This week: {a.week_pct:.0f}% used = ${weeks[0]:,.0f}, {gone * 100:.0f}% of the week gone; at this pace it ends near {a.week_pct / max(gone, 0.01):.0f}%")
        if cap:
            print("    earlier weeks, rough share of the limit: " + ", ".join(f"-{k}w {weeks[k] / cap * 100:.0f}%" for k in sorted(weeks) if 0 < k <= 8))
    else:
        print("\n[2] Weekly limit: skipped (give --week-pct and --reset)")

    parts = defaultdict(float)
    for r in rows:
        for k, v in r["parts"].items():
            parts[k] += v
    read, fresh = sum(r["cr"] for r in rows), sum(r["cw"] + r["inp"] for r in rows)
    print("\n[3] Cost by kind: " + ", ".join(f"{k} {v / total * 100:.0f}%" for k, v in parts.items()) + f" | {read / max(read + fresh, 1) * 100:.0f}% of input read from cache")

    who = defaultdict(lambda: [0.0, 0])
    for r in rows:
        x = who[("sub-agents" if r["sidechain"] else "main sessions", r["family"])]
        x[0] += r["usd"]
        x[1] += 1
    print("\n[4] Who spends it")
    for k, (usd, n) in sorted(who.items(), key=lambda i: -i[1][0]):
        print(f"{k[0]}, {k[1]}: ${usd:,.0f} ({usd / total * 100:.0f}%), {n:,} calls")

    ctx = defaultdict(list)
    for r in rows:
        if not r["sidechain"]:
            ctx[r["ts"][:7]].append(r["cr"] + r["cw"] + r["inp"])
    print("\n[5] Average context per call, main sessions: " + ", ".join(f"{m} {sum(v) / len(v) / 1000:,.0f}k" for m, v in sorted(ctx.items())))

    ses = defaultdict(lambda: {"usd": 0.0, "calls": 0, "sub": 0, "times": [], "project": ""})
    for r in rows:
        s = ses[r["session"]]
        s["usd"] += r["usd"]
        s["calls"] += 1
        s["sub"] += r["sidechain"]
        s["project"] = r["project"]
        if not r["sidechain"]:
            s["times"].append(r["dt"])
    top = sorted(ses.items(), key=lambda i: -i[1]["usd"])
    share = sum(s["usd"] for _, s in top[:max(1, len(top) // 10)]) / total * 100
    print(f"\n[6] {len(top)} sessions; the most expensive tenth makes {share:.0f}% of the cost. Top 5: " + ", ".join(f"${s['usd']:,.0f} ({s['calls']:,} calls, {s['sub']:,} by sub-agents)" for _, s in top[:5]))
    with open(os.path.join(a.out, "detail_sessions.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["session", "project", "usd", "calls", "sub_agent_calls"])
        w.writerows([k, s["project"], round(s["usd"], 2), s["calls"], s["sub"]] for k, s in top)

    active = 0.0
    for s in ses.values():
        t = sorted(s["times"])
        active += sum(g for g in ((y - x).total_seconds() for x, y in zip(t, t[1:])) if g <= 900)
    print(f"\n[7] Hours with activity (gaps over 15 minutes left out, parallel sessions counted separately): {active / 3600:,.0f}")


if __name__ == "__main__":
    main()
