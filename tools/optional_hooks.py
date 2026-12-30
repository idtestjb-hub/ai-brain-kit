"""Turns the kit's optional hooks on or off on this machine. Used by optional-hooks.ps1 and mac/brain.py.

  optional_hooks.py --config <~/.claude> --state <kit state folder> [--lang en] [--on [names]] [--off [names]] [--dry-run]
Without --on or --off it prints the status. Hooks are copied to <state>/optional-hooks, which does not sync, and
registered in this machine's settings.json (backed up first). Other settings and hooks stay as they are.
"""
import argparse
import datetime
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "optional-hooks")
HOOKS = {
    "context_guard": ("UserPromptSubmit", None, 10, "warns when a session gets long"),
    "handoff_guard": ("UserPromptSubmit", None, 20, "stops a handoff while background work is running"),
    "subagent_turn_guard": ("PreToolUse", "*", 10, "stops a sub-agent after 300 tool calls"),
    "py_syntax_check": ("PostToolUse", "Edit|Write|MultiEdit", 20, "checks a Python file right after an edit"),
}


def name_of(command, dst):
    """The kit hook a settings.json command starts, or None when the command is not ours."""
    c = command.replace("\\", "/").lower()
    base = dst.replace("\\", "/").lower() + "/"
    return next((n for n in HOOKS if base + n + ".py" in c), None)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--state", required=True)
    ap.add_argument("--lang", default="en")
    ap.add_argument("--settings-path")
    ap.add_argument("--on", nargs="*")
    ap.add_argument("--off", nargs="*")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    if a.on is not None and a.off is not None:
        sys.exit("Use --on or --off, not both.")
    dst = os.path.join(a.state, "optional-hooks")
    path = a.settings_path or os.path.join(a.config, "settings.json")
    settings = {}
    if os.path.isfile(path):
        with open(path, encoding="utf-8-sig") as f:
            settings = json.load(f)
    groups = settings.get("hooks", {})
    on = {name_of(h.get("command", ""), dst) for ev in groups.values() for g in ev for h in g.get("hooks", [])} - {None}

    if a.on is None and a.off is None:
        for n, (_ev, _m, _t, what) in HOOKS.items():
            state = "off" if n not in on else ("on" if os.path.isfile(os.path.join(dst, n + ".py")) else "BROKEN: file missing, turn it on again")
            print(f"  {n:<20} {state:<4} {what}")
        return 0

    chosen = [x for part in (a.on if a.on is not None else a.off) for x in part.split(",") if x] or list(HOOKS)
    bad = [n for n in chosen if n not in HOOKS]
    if bad:
        sys.exit(f"Unknown hook: {', '.join(bad)}. Choose from: {', '.join(HOOKS)}")

    # Take our entries for the chosen hooks out, then add them back when turning on. Nothing else is touched.
    for ev in list(groups):
        kept = []
        for g in groups[ev]:
            hs = [h for h in g.get("hooks", []) if name_of(h.get("command", ""), dst) not in chosen]
            if hs or not g.get("hooks"):
                kept.append(dict(g, hooks=hs) if "hooks" in g else g)
        if kept:
            groups[ev] = kept
        else:
            del groups[ev]
    if a.on is not None:
        py = os.path.abspath(sys.executable).replace("\\", "/")
        for n in chosen:
            ev, matcher, timeout, _what = HOOKS[n]
            g = {"matcher": matcher} if matcher else {}
            g["hooks"] = [{"type": "command", "command": f'"{py}" -B "{dst}/{n}.py"'.replace("\\", "/"), "timeout": timeout}]
            groups.setdefault(ev, []).append(g)
    if groups:
        settings["hooks"] = groups
    else:
        settings.pop("hooks", None)

    word = "on" if a.on is not None else "off"
    if a.dry_run:
        print(f"DRY RUN: would turn {word}: {', '.join(chosen)}. {path} would get these hooks:")
        print(json.dumps(settings.get("hooks", {}), indent=2, ensure_ascii=True))
        return 0
    if a.on is not None:
        os.makedirs(dst, exist_ok=True)
        for n in chosen:
            shutil.copyfile(os.path.join(SRC, n + ".py"), os.path.join(dst, n + ".py"))
        with open(os.path.join(dst, "language.txt"), "w", encoding="utf-8") as f:
            f.write(a.lang)
    if os.path.isfile(path):
        shutil.copyfile(path, f"{path}.bak-{datetime.datetime.now():%Y%m%d-%H%M%S-%f}")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".new"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(settings, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)
    if a.off is not None:  # after settings.json no longer names them
        for n in chosen:
            if os.path.isfile(os.path.join(dst, n + ".py")):
                os.remove(os.path.join(dst, n + ".py"))
    print(f"Turned {word}: {', '.join(chosen)}. New sessions pick it up.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
