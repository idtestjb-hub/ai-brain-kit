"""Checks the kit's skills and optional hooks without installing anything for real. No network.

  python3 -B tests/skills_hooks.py [--kit <kit folder>]
Uses a temporary home folder. Exit code 1 when a check fails.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--kit", default=str(Path(__file__).resolve().parent.parent))
KIT = Path(ap.parse_args().kit).resolve()
T = KIT / "tools"
fails = 0


def ok(cond, what):
    global fails
    fails += not cond
    print(("PASS  " if cond else "FAIL  ") + what)


def run(*a, stdin=None, env=None):
    r = subprocess.run([sys.executable, "-B", *map(str, a)], input=stdin, capture_output=True, encoding="utf-8",
                       env=dict(os.environ, PYTHONIOENCODING="utf-8", **(env or {})))
    return r.returncode, r.stdout, r.stderr


# ---- skills: front matter, license, list
sk = KIT / "skills"
names = sorted(p.name for p in sk.iterdir() if p.is_dir())
listed = re.findall(r"^\| `([^`]+)`", (sk / "README.md").read_text(encoding="utf-8"), re.M)
ok(sorted(listed) == names, f"skills/README.md lists all {len(names)} skills")
third = re.findall(r"^\| ([a-z0-9-]+) \| https", (KIT / "THIRD-PARTY-NOTICES.md").read_text(encoding="utf-8"), re.M)
ok(third and all((sk / n / "LICENSE").is_file() for n in third), f"{len(third)} third-party skills carry a LICENSE")
bad = []
for n in names:
    t = (sk / n / "SKILL.md").read_text(encoding="utf-8-sig") if (sk / n / "SKILL.md").is_file() else ""
    fm = re.match(r"---\r?\n(.*?)\r?\n---", t, re.S)
    if not fm or not re.search(rf"^name:\s*[\"']?{re.escape(n)}[\"']?\s*$", fm.group(1), re.M) or "description:" not in fm.group(1):
        bad.append(n)
ok(not bad, f"every SKILL.md has its own name and a description {bad or ''}")
broken = []
for n in names:
    if n in third:
        continue
    for f in (sk / n).rglob("*.md"):
        for link in re.findall(r"\]\(([^)#:]+\.(?:md|py|ps1|json))\)", f.read_text(encoding="utf-8")):
            if not (f.parent / link).exists():
                broken.append(f"{n}: {link}")
ok(not broken, f"links inside the kit's own skills work {broken or ''}")

with tempfile.TemporaryDirectory() as td:
    home = Path(td)
    ed = json.loads((T / "edition.json").read_text(encoding="utf-8-sig"))
    cfg, state = home / ".claude", home / ed["stateDirName"]
    # ---- install-skills in the macOS tool
    (cfg / "skills" / "tdd").mkdir(parents=True)
    (cfg / "skills" / "tdd" / "SKILL.md").write_text("mine", encoding="utf-8")
    brain = T / "mac" / "brain.py"
    c, out, err = run(brain, "install-skills", "--home-root", home, "--dry-run")
    ok(c == 0 and len(os.listdir(cfg / "skills")) == 1, "install-skills --dry-run copies nothing " + err)
    c, out, err = run(brain, "install-skills", "--home-root", home)
    ok(c == 0 and sorted(os.listdir(cfg / "skills")) == names, "install-skills copies every skill " + err)
    ok("kept your own: tdd" in out and os.listdir(cfg / "skills" / "tdd") == ["SKILL.md"]
       and (cfg / "skills" / "tdd" / "SKILL.md").read_text(encoding="utf-8") == "mine", "a skill of your own is untouched")

    # ---- optional hooks: on, off, other settings kept
    sp = cfg / "settings.json"
    mine = {"model": "x", "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "mine"}]}]}}
    sp.write_text(json.dumps(mine), encoding="utf-8")
    c, out, err = run(brain, "optional-hooks", "--home-root", home, "--on")
    s = json.loads(sp.read_text(encoding="utf-8"))
    ok(c == 0 and s["model"] == "x" and len(s["hooks"]["UserPromptSubmit"]) == 2 and len(s["hooks"]["PreToolUse"]) == 2, "optional-hooks --on adds to the settings " + err)
    d = state / "optional-hooks"

    # ---- what the hooks do, in both languages
    now = datetime.now(timezone.utc).isoformat()
    long_ = home / "long.jsonl"
    long_.write_text("".join(json.dumps(x) + "\n" for x in [
        {"type": "user", "message": {"content": "hi"}},
        {"type": "assistant", "message": {"model": "m", "usage": {"input_tokens": 560000, "output_tokens": 1000}, "content": []}}]), encoding="utf-8")
    busy = home / "busy.jsonl"
    busy.write_text(json.dumps({"type": "user", "timestamp": now, "message": {"content": [
        {"type": "tool_result", "tool_use_id": "t", "content": "Command running in background with ID: ab12"}]}}) + "\n", encoding="utf-8")
    for lang, warn, stop in (("en", "Warning", "Not yet"), ("vi", "C\u1ea3nh b\u00e1o", "Ch\u01b0a n\u00ean")):
        (d / "language.txt").write_text(lang, encoding="utf-8")
        _, out, _ = run(d / "context_guard.py", stdin=json.dumps({"session_id": "s-" + lang, "transcript_path": str(long_)}))
        ok(out and warn in json.loads(out)["systemMessage"], f"context_guard warns at 56% ({lang})")
        _, out, _ = run(d / "handoff_guard.py", stdin=json.dumps({"prompt": "handoff", "transcript_path": str(busy)}))
        j = json.loads(out or "{}")
        ok(j.get("decision") == "block" and stop in j["reason"], f"handoff_guard stops a handoff with work running ({lang})")
    _, out, _ = run(d / "handoff_guard.py", stdin=json.dumps({"prompt": "handoff!", "transcript_path": str(busy)}))
    ok("decision" not in json.loads(out or "{}") and out, "handoff_guard lets \"handoff!\" through")
    _, out, _ = run(d / "handoff_guard.py", stdin=json.dumps({"prompt": "handoff", "transcript_path": str(long_)}))
    ok("handoff-guard" in out and "block" not in out, "handoff_guard passes when nothing is running")
    codes = [run(d / "subagent_turn_guard.py", stdin=json.dumps({"agent_id": "a", "tool_name": "Read"}), env={"SUBAGENT_TOOL_CAP": "2"})[0] for _ in range(3)]
    codes.append(run(d / "subagent_turn_guard.py", stdin=json.dumps({"agent_id": "a", "tool_name": "Write"}), env={"SUBAGENT_TOOL_CAP": "2"})[0])
    codes.append(run(d / "subagent_turn_guard.py", stdin=json.dumps({"tool_name": "Read"}), env={"SUBAGENT_TOOL_CAP": "2"})[0])
    ok(codes == [0, 0, 2, 0, 0], f"subagent_turn_guard blocks after the ceiling, lets Write and the main session through {codes}")

    c, out, err = run(brain, "optional-hooks", "--home-root", home, "--off")
    ok(c == 0 and json.loads(sp.read_text(encoding="utf-8")) == mine, "optional-hooks --off puts the settings back " + err)

# ---- a call that loses its connection is sent again (macOS tool)
srv = subprocess.Popen([sys.executable, "-B", str(Path(__file__).resolve().parent / "flaky_server.py")], stdout=subprocess.PIPE, encoding="utf-8")
port = srv.stdout.readline().strip()
code = (f"import sys; sys.path.insert(0, {str(T / 'mac')!r}); import brain; s = object.__new__(brain.St); s.key = 'x'; "
        f"s.base = 'http://127.0.0.1:{port}'; print(s.call('PATCH', '/rest/config/gui', {{'a': 1}})['myID'])")
r = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, encoding="utf-8")
srv.kill()
ok(r.stdout.strip() == "ok", "a call cut off by a Syncthing restart is sent again " + r.stderr[-300:])

print(f"\n{fails} failure(s)")
sys.exit(1 if fails else 0)
