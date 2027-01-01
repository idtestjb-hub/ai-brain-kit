"""Tests the move to a new machine with two made-up home folders. No network, no Syncthing, nothing real is touched.

  python3 -B tests/move_test.py [--kit <kit folder>] [--python <other interpreter>]
Windows and macOS. Exit code 1 when a check fails.
"""
import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--kit", default=str(Path(__file__).resolve().parent.parent))
ap.add_argument("--python", default=sys.executable)
args = ap.parse_args()
KIT = Path(args.kit).resolve()
WIN = sys.platform == "win32"
S = "\\" if WIN else "/"
ED = json.loads((KIT / "tools" / "edition.json").read_text(encoding="utf-8"))
ACC, ORG = "11111111-aaaa-4aaa-8aaa-111111111111", "22222222-bbbb-4bbb-8bbb-222222222222"
fails = 0


def ok(cond, what):
    global fails
    fails += not cond
    print(("PASS  " if cond else "FAIL  ") + what)


def lp(p):
    return "\\\\?\\" + str(p) if WIN else str(p)


def put(p, text, mtime=None):
    os.makedirs(lp(p.parent), exist_ok=True)
    with open(lp(p), "wb") as f:
        f.write(text if isinstance(text, bytes) else text.encode("utf-8"))
    if mtime:
        os.utime(lp(p), (mtime, mtime))


def putj(p, obj, mtime=None):
    put(p, json.dumps(obj, ensure_ascii=False, separators=(",", ":")), mtime)


def get(p):
    with open(lp(p), "rb") as f:
        return f.read().decode("utf-8")


def getj(p):
    return json.loads(get(p))


def there(p):
    return os.path.exists(lp(p))


def brain(home, *a):
    r = subprocess.run([args.python, "-B", str(KIT / "tools" / "mac" / "brain.py"), *a, "--home-root", str(home)],
                       capture_output=True, encoding="utf-8", env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    return r.returncode, r.stdout + r.stderr


def enc(p):
    return re.sub(r"[^A-Za-z0-9]", "-", str(p))


def snap(root):
    out = {}
    for r, _d, fs in os.walk(lp(root)):
        for f in fs:
            q = os.path.join(r, f)
            with open(q, "rb") as h:
                out[q] = hashlib.sha256(h.read()).hexdigest()
    return out


def app_of(home, new):
    if not WIN:
        return home / "Library" / "Application Support" / "Claude"
    return home / "AppData" / "Local" / "Claude-Data" / "claude_test" if new else home / "AppData" / "Roaming" / "Claude"


def machine(home, work, new):
    work.mkdir(parents=True, exist_ok=True)
    cfg = home / ".claude"
    mem = cfg / "projects" / enc(work) / "memory"
    put(mem / "MEMORY.md", "TEST DATA shared memory " + home.name)
    put(cfg / "CLAUDE.md", "TEST DATA instructions " + home.name)
    put(cfg / "rules" / "r.md", "TEST DATA rule " + home.name)
    putj(home / ED["stateDirName"] / "brain.json", {"workFolder": str(work), "memoryDir": str(mem), "guiPort": 1})
    app = app_of(home, new)
    putj(app / "config.json", {"lastKnownAccountUuid": ACC, "oauth:tokenCache": "TEST-SECRET-TOKEN"})
    return cfg, mem, app


T = Path(os.path.realpath(tempfile.mkdtemp(prefix="move-")))
try:
    A, B = T / "users" / "Cũ.Đặng", T / "users" / "newname"
    WA, WB = A / "Tài liệu" / "Work", T / "other" / "Work"
    cA, mA, aA = machine(A, WA, False)
    cB, mB, aB = machine(B, WB, True)

    # ---- the old machine
    J = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))
    said = {"role": "assistant", "content": [{"type": "thinking", "thinking": f"I read {WA}{S}a.txt", "signature": "SIG"}]}
    chat = "\n".join([J({"type": "user", "cwd": str(WA / "sub"), "message": {"role": "user", "content": f"open {WA}"}}),
                      J({"type": "assistant", "cwd": str(WA / "sub"), "message": said}),
                      J({"type": "relocated", "relocatedCwd": str(A / "elsewhere"), "n": 1}), "not json", ""])
    put(cA / "projects" / enc(WA / "sub") / "s1.jsonl", chat, 1_700_000_000)
    put(cA / "projects" / enc(A / "elsewhere") / "memory" / "own.md", "TEST DATA own memory")
    put(cA / "projects" / enc(A / "elsewhere") / "s2.jsonl", J({"cwd": str(A / "elsewhere")}) + "\n")
    deep = cA / "projects" / enc(WA) / "s3" / ("d" * 90) / ("e" * 90) / "tệp tiếng Việt ạ ư đ.txt"
    put(deep, "TEST DATA deep")
    put(cA / "projects" / enc(WA) / "same.jsonl", '{"old":1}\n', 1_700_000_000)
    put(cA / "projects" / enc(WA) / "newer.jsonl", '{"old":2}\n', 1_800_000_000)
    put(cA / ".credentials.json", "TEST-SECRET-LOGIN")
    put(aA / "local-agent-mode-sessions" / "x" / ".claude" / ".credentials.json", "TEST-SECRET-LOGIN")
    put(aA / "buddy-tokens.json", "TEST-SECRET-TOKEN")
    put(cA / "scheduled-tasks" / "việc-1" / "SKILL.md", "TEST DATA task")
    putj(cA / "plugins" / "installed_plugins.json", {"p": [{"installPath": str(cA / "plugins" / "cache" / "p")}]})
    put(cA / "plugins" / "cache" / "p" / "x.json", J({"path": str(A)}))
    put(cA / "history.jsonl", J({"display": "old", "project": str(WA)}) + "\n")
    state = str(A / ED["stateDirName"]).replace("\\", "/")
    hook = lambda c: {"hooks": [{"type": "command", "command": c}]}
    putj(cA / "settings.json", {
        "model": "old", "onlyOld": {"dir": str(WA)}, "permissions": {"allow": ["A", "B"]},
        "env": {"CLAUDE_CODE_PLUGIN_DIRS": state + "/usage-guard", "K": "v"},
        "hooks": {"PostToolUse": [hook(f'"C:/Py/python.exe" -B "{str(cA)}/run_shared_hook.py" x'), hook(f"mine {A}{S}h.py")],
                  "Stop": [hook(f"python {state}/optional-hooks/context_guard.py")]}})
    sessA = aA / "claude-code-sessions" / ACC / ORG
    putj(sessA / "local_1.json", {"sessionId": "local_1", "cwd": str(WA / "sub"), "title": "Phiên một"})
    putj(sessA / "scheduled-tasks.json", {"scheduledTasks": [{"id": "t1", "filePath": str(cA / "scheduled-tasks" / "việc-1" / "SKILL.md")}]})
    putj(sessA / "archived-sessions.idx", {"v": 1, "archived": ["local_1", "local_9"]})
    (aA / "git-shadow" / "refs").mkdir(parents=True)
    putj(aA / "git-worktrees.json", {"cwds": {str(WA): 1}})
    putj(aA / "claude_desktop_config.json", {"mcpServers": {"m": {}}, "preferences": {
        "remoteToolsDeviceName": "OLD", "epitaxyPrefs": {"dframe-group-scopes": {"s": {
            "groups": [{"id": "g1", "name": "One"}, {"id": "g2", "name": "Two"}], "assignments": {"a": "g1", "b": "g2"}, "order": {"g1": ["a", "c"]}}}}}})
    outside = T / "outside"
    put(outside / "secret.txt", "TEST DATA outside")
    link = cA / "projects" / "linked"
    if WIN:
        subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(outside)], capture_output=True, check=True)
    else:
        os.symlink(outside, link)

    # ---- what the new machine already has
    putj(cB / "settings.json", {"model": "new", "permissions": {"allow": ["B", "C"]}, "hooks": {"PostToolUse": [hook("new-kit run_shared_hook.py x")]}})
    pB = cB / "projects" / enc(WB)
    put(pB / "same.jsonl", '{"new":1}\n', 1_750_000_000)      # newer than the packed one
    put(pB / "newer.jsonl", '{"new":2}\n', 1_700_000_000)     # older than the packed one
    put(cB / "history.jsonl", J({"display": "new"}) + "\n")
    sessB = aB / "claude-code-sessions" / ACC / ORG
    putj(sessB / "local_2.json", {"sessionId": "local_2", "cwd": str(WB)})
    putj(sessB / "archived-sessions.idx", {"v": 1, "archived": ["local_2"]})
    putj(aB / "claude_desktop_config.json", {"preferences": {"theme": "x", "epitaxyPrefs": {"dframe-group-scopes": {"s": {
        "groups": [{"id": "g1", "name": "Mine"}], "assignments": {"a": "g3"}, "order": {"g1": ["z"]}}}}}})

    put(cA / "reports" / "r.html", "TEST DATA report")
    pack = T / "pack"
    before = snap(A)
    rc, out = brain(A, "move-export", "--folder", str(pack), "--dry-run")
    ok(rc == 0 and "DRY RUN" in out and not pack.exists() and snap(A) == before, "export --dry-run writes nothing")
    rest = out.split("NOT packed")[-1]
    ok("reports (" in rest and not re.search(r"rules|credentials|projects|settings", rest.split("DRY RUN")[0]), "export names the folders it leaves out")
    rc, out = brain(A, "move-export", "--folder", str(pack))
    ok(rc == 0 and snap(A) == before, "export packs and leaves the old machine unchanged")
    if rc:
        print(out)
    with tarfile.open(pack / "brain-move.tgz") as tf:
        names = tf.getnames()
        blob = b"".join(tf.extractfile(m).read() for m in tf.getmembers() if m.isfile())
    ok(b"TEST-SECRET" not in blob and not [n for n in names if "credentials" in n or n.endswith(("app/config.json", "buddy-tokens.json"))],
       "package: no sign-in files or tokens")
    ok(not [n for n in names if re.match(r"config/(rules|CLAUDE|skills|hooks|handoffs)", n)] and b"shared memory" not in blob
       and b"own memory" in blob, "package: what syncs stays out, other folders' memory goes in")
    ok(b"TEST DATA outside" not in blob and "projects/linked" in out, "package: links are listed, not followed")
    ok(brain(A, "move-export", "--folder", str(pack))[0] == 1, "export refuses to overwrite a package")

    before = snap(B)
    rc, out = brain(B, "move-import", "--folder", str(pack), "--dry-run")
    ok(rc == 0 and "DRY RUN" in out and snap(B) == before, "import --dry-run writes nothing")
    putj(aB / "config.json", {"lastKnownAccountUuid": "other"})
    shutil.move(str(aB / "claude-code-sessions"), str(T / "aside"))
    rc, out = brain(B, "move-import", "--folder", str(pack))
    ok(rc == 1 and "another account" in out, "import refuses another account")
    shutil.move(str(T / "aside"), str(aB / "claude-code-sessions"))
    putj(aB / "config.json", {"lastKnownAccountUuid": ACC, "oauth:tokenCache": "NEW"})
    man = getj(pack / "manifest.json")
    putj(pack / "manifest.json", dict(man, os="other"))
    ok("another operating system" in brain(B, "move-import", "--folder", str(pack))[1], "import refuses another operating system")
    putj(pack / "manifest.json", dict(man, archive=dict(man["archive"], sha256="0")))
    ok("damaged" in brain(B, "move-import", "--folder", str(pack))[1], "import refuses a damaged package")
    putj(pack / "manifest.json", man)

    keepB = {p: get(p) for p in (cB / "CLAUDE.md", cB / "rules" / "r.md", mB / "MEMORY.md", aB / "config.json", sessB / "local_2.json")}
    rc, out = brain(B, "move-import", "--folder", str(pack))
    ok(rc == 0, "import finishes")
    if rc:
        print(out)
    ok(all(get(p) == v for p, v in keepB.items()), "synced files, sign-in and own sessions of the new machine are untouched")
    s1 = cB / "projects" / enc(WB / "sub") / "s1.jsonl"
    want = chat.replace('"cwd":' + J(str(WA / "sub")), '"cwd":' + J(str(WB / "sub"))).replace(J(str(A / "elsewhere")), J(str(B / "elsewhere")))
    ok(there(s1) and get(s1) == want, "history: folder renamed, working folder rewritten, everything said is byte for byte the same")
    ok(there(s1) and abs(os.path.getmtime(lp(s1)) - 1_700_000_000) < 2, "history keeps its dates")
    ok(there(cB / "projects" / enc(B / "elsewhere") / "memory" / "own.md"), "memory of other folders arrives under the new name")
    ok(there(pB / "s3" / ("d" * 90) / ("e" * 90) / "tệp tiếng Việt ạ ư đ.txt"), "long path and Vietnamese file name")
    ok(get(pB / "same.jsonl") == '{"new":1}\n' and get(pB / "newer.jsonl") == '{"old":2}\n', "the newer file wins")
    bk = list((B / (ED["stateDirName"] + "-backup")).glob("before-move-import-*"))
    ok(len(bk) == 1 and [get(p) for p in bk[0].rglob("newer.jsonl")] == ['{"new":2}\n'] and there(bk[0] / "config" / "settings.json"),
       "replaced and merged files are backed up")
    s = getj(cB / "settings.json")
    ok(s["model"] == "new" and s["onlyOld"] == {"dir": str(WB)} and s["permissions"]["allow"] == ["B", "C", "A"] and s["env"] == {"K": "v"},
       "settings: this machine wins, missing ones added, paths rewritten")
    cmds = [h["command"] for g in s["hooks"]["PostToolUse"] for h in g["hooks"]]
    ok(cmds == ["new-kit run_shared_hook.py x", f"mine {B}{S}h.py"] and "Stop" not in s["hooks"], "settings: the old machine's kit hooks stay out, own hooks come along")
    ok(getj(cB / "plugins" / "installed_plugins.json")["p"][0]["installPath"] == str(cB / "plugins" / "cache" / "p"), "plugins: install path rewritten")
    ok([json.loads(x)["display"] for x in get(cB / "history.jsonl").splitlines()] == ["old", "new"]
       and json.loads(get(cB / "history.jsonl").splitlines()[0])["project"] == str(WB), "prompt history joined")
    ok(getj(sessB / "local_1.json") == {"sessionId": "local_1", "cwd": str(WB / "sub"), "title": "Phiên một"}, "app: session with the new path")
    ok(getj(sessB / "scheduled-tasks.json")["scheduledTasks"][0]["filePath"] == str(cB / "scheduled-tasks" / "việc-1" / "SKILL.md"), "app: scheduled task points here")
    ok(getj(sessB / "archived-sessions.idx")["archived"] == ["local_2", "local_1", "local_9"], "app: archived list joined")
    ok(getj(aB / "git-worktrees.json") == {"cwds": {str(WB): 1}} and (aB / "git-shadow" / "refs").is_dir(), "app: paths used as keys, empty folders")
    d = getj(aB / "claude_desktop_config.json")
    g = d["preferences"]["epitaxyPrefs"]["dframe-group-scopes"]["s"]
    ok([x["name"] for x in g["groups"]] == ["Mine", "Two"] and g["assignments"] == {"a": "g3", "b": "g2"} and g["order"] == {"g1": ["z", "a", "c"]}
       and "remoteToolsDeviceName" not in d["preferences"] and "m" in d["mcpServers"], "app: sidebar groups joined, old device name left out")
    left = [p for p, h in snap(B).items() if p.endswith(".move-part")]
    ok(not left, "no half-written files")
    before = {k: v for k, v in snap(B).items() if "-backup" not in k}
    rc, out = brain(B, "move-import", "--folder", str(pack))
    ok(rc == 0 and {k: v for k, v in snap(B).items() if "-backup" not in k} == before, "a second import changes nothing")

    # ---- a package that tries to write elsewhere
    evil = T / "evil"
    evil.mkdir()
    with tarfile.open(evil / "brain-move.tgz", "w:gz") as tf:
        for n in ("config/../../escaped.txt", "config/rules/bad.md", "/abs.txt", "config/projects/../../x.txt", "app/config.json",
                  "config/projects/" + enc(WB) + "/memory/bad.md", "config/projects/x/.credentials.json"):
            ti = tarfile.TarInfo(n)
            ti.size = 4
            tf.addfile(ti, io.BytesIO(b"evil"))
        ti = tarfile.TarInfo("config/projects/ln")
        ti.type, ti.linkname = tarfile.SYMTYPE, str(outside)
        tf.addfile(ti)
    raw = (evil / "brain-move.tgz").read_bytes()
    putj(evil / "manifest.json", dict(man, archive={"file": "brain-move.tgz", "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}))
    allb = {k: v for k, v in snap(T).items() if "-backup" not in k}
    rc, out = brain(B, "move-import", "--folder", str(evil))
    ok(rc == 0 and {k: v for k, v in snap(T).items() if "-backup" not in k} == allb and "not accepted" in out, "a package cannot write outside the listed items")

    rc, out = brain(B, "move-cleanup", "--folder", str(pack))
    ok(rc == 0 and not pack.exists(), "cleanup deletes the package")

    # ---- retire on the old machine (Syncthing not running): only the synced part goes
    sys.path.insert(0, str(KIT / "tools" / "mac"))
    import brain as br
    st = A / ED["stateDirName"] / "syncthing"
    der = b"TEST DATA certificate"
    import base64
    put(st / "cert.pem", "-----BEGIN CERTIFICATE-----\n" + base64.b64encode(der).decode() + "\n-----END CERTIFICATE-----\n")
    me = br.device_id_from_cert(str(st))
    conf = '<configuration><device id="%s" name="me"/>%s<gui><apikey>x</apikey></gui></configuration>'
    put(st / "config.xml", conf % (me, '<device id="OTHER" name="desk"/>'))
    put(A / ED["vaultName"] / "AGENTS.md", "TEST DATA vault")
    vlink = A / ED["vaultName"] / "memory"
    if WIN:
        subprocess.run(["cmd", "/c", "mklink", "/J", str(vlink), str(outside)], capture_output=True, check=True)
    else:
        os.symlink(outside, vlink)
    before = snap(A)
    rc, out = brain(A, "retire", "--delete-local-copy", "--yes")
    ok(rc == 1 and "still paired with: desk" in out and snap(A) == before, "retire --delete-local-copy refuses while paired")
    put(st / "config.xml", conf % (me, ""))
    before = snap(A)
    rc, out = brain(A, "retire", "--delete-local-copy", "--dry-run")
    ok(rc == 0 and snap(A) == before, "retire --dry-run changes nothing")
    rc, out = brain(A, "retire", "--yes")
    ok(rc == 0 and snap(A) == before, "retire keeps every file by default")
    rc, out = brain(A, "retire", "--delete-local-copy", "--yes")
    ok(rc == 0 and not (A / ED["vaultName"]).exists() and not (cA / "rules").exists() and not mA.exists() and not (A / ED["stateDirName"]).exists(),
       "retire --delete-local-copy deletes the copy")
    if rc:
        print(out)
    ok((outside / "secret.txt").exists() and there(deep) and (cA / ".credentials.json").exists(), "retire: link targets, history and sign-in stay")
    s = getj(cA / "settings.json")
    ok("Stop" not in s["hooks"] and len(s["hooks"]["PostToolUse"]) == 1 and "CLAUDE_CODE_PLUGIN_DIRS" not in s["env"], "retire: the kit's hooks are out of settings.json")
finally:
    for r, ds, _f in os.walk(lp(T)):      # links first: never delete through them
        for x in list(ds):
            q = os.path.join(r, x)
            if os.path.islink(q) or (WIN and os.lstat(q).st_reparse_tag == 0xA0000003):
                (os.rmdir if WIN else os.unlink)(q)
                ds.remove(x)
    shutil.rmtree(lp(T))
print(f"\nMove test: {fails} failure(s).")
sys.exit(1 if fails else 0)
