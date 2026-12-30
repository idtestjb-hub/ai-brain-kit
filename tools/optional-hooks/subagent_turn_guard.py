"""PreToolUse hook: a ceiling on the tool calls one sub-agent may make.

Counts only calls that carry an agent_id (made inside a sub-agent); the main session is never counted.
- At the ceiling: every tool is blocked except Write, so the agent can save its findings and report.
- Ten calls later: everything is blocked.
The reason goes to stderr with exit code 2, which the sub-agent's model can read. Any error lets the call pass.
Change the ceiling with the environment variable SUBAGENT_TOOL_CAP (default 300).
"""
import json
import os
import re
import sys
import time

CAP = int(os.environ.get("SUBAGENT_TOOL_CAP", "300"))
GRACE = 10
HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, 'state', 'subagent_turns')


def language():
    try:
        with open(os.path.join(HERE, 'language.txt'), encoding='utf-8') as f:
            return f.read().strip()
    except OSError:
        return 'en'


VI = language() == 'vi'


def bump(agent_id):
    os.makedirs(STATE, exist_ok=True)
    path = os.path.join(STATE, re.sub(r"[^A-Za-z0-9_-]", "_", agent_id)[:80])
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND)
    try:
        os.write(fd, b".")
    finally:
        os.close(fd)
    return os.path.getsize(path)


def tidy():
    # remove counters older than 3 days, about once in 50 calls
    if time.time() % 50 >= 1:
        return
    cutoff = time.time() - 3 * 86400
    for name in os.listdir(STATE):
        p = os.path.join(STATE, name)
        if os.path.getmtime(p) < cutoff:
            os.remove(p)


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        agent_id = payload.get("agent_id")
        if not agent_id:
            return 0
        n = bump(str(agent_id))
        tidy()
    except Exception:
        return 0
    tool = payload.get("tool_name", "")
    kind = payload.get("agent_type") or "sub-agent"
    if n <= CAP:
        return 0
    if n <= CAP + GRACE and tool == "Write":
        return 0
    print(
        f"Tran luot: {kind} da dung {n - 1} luot cong cu (tran {CAP}). Dung tim them. Neu chua ghi phat hien ra file thi ghi "
        "bang Write ngay, roi ket thuc bang bao cao: da xong gi, chua xong gi, phat hien nam o file nao." if VI else
        f"Ceiling reached: {kind} has made {n - 1} tool calls (ceiling {CAP}). Stop looking further. If your findings are not in a "
        "file yet, save them with Write now, then finish with a report: what is done, what is not, where the findings are.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
