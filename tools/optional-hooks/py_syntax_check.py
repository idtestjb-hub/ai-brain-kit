"""PostToolUse hook: syntax-check a .py file right after the assistant edits it.

Reads the hook payload from stdin. Parses the file with ast (no __pycache__ written).
On a syntax error, prints it to stderr and exits 2 so the assistant sees it and fixes it.
Anything else (not a .py file, unreadable file) exits 0 silently.
"""
import ast
import json
import sys


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0
    tool_input = payload.get("tool_input") or {}
    tool_response = payload.get("tool_response") or {}
    path = tool_input.get("file_path") or tool_response.get("filePath") or ""
    if not path.lower().endswith(".py"):
        return 0
    try:
        with open(path, "r", encoding="utf-8-sig") as fh:
            source = fh.read()
    except Exception:
        return 0
    try:
        ast.parse(source, filename=path)
    except SyntaxError as err:
        line = (err.text or "").rstrip()
        print(f"Python syntax error in {path}, line {err.lineno}: {err.msg}", file=sys.stderr)
        if line:
            print(f"    {line}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
