# AI Brain kit: one shared brain for your AI assistants on all your Windows machines

The kit gives your AI coding assistants (the one that keeps its settings in `~/.claude`, plus Codex, Gemini/Antigravity, OpenCode, GitHub Copilot and Cursor if installed) one shared "brain" across your machines:

- main instructions (`~/.claude/CLAUDE.md`), rules, skills, agents, commands, handoffs and hooks;
- the automatic memory of your main work folder;
- a notes vault (`~/AI Brain`) you can open in Obsidian or any editor.

It does not start empty: 25 skills, a working method, guides for using skills and shared knowledge, and lessons learned come with it (see [What is in the brain](#what-is-in-the-brain-when-you-start)).

Everything syncs with **Syncthing, only over your own Tailscale network**: no cloud storage, no public relays. Sign-ins, `settings.json` and conversation history never sync.

> Windows 10/11. macOS support is **experimental** (see [macOS](#macos-experimental)): it was tested on one Mac (Apple silicon, macOS 15) paired with Windows machines.

## What you need on every machine

1. **Tailscale**, signed in to **your own** account (all your machines in the same tailnet). Do not join someone else's tailnet.
2. **winget** (App Installer from the Microsoft Store; present on current Windows).
3. Optional: **Python 3** for hooks (the kit can install it).

## 1. Download

Download the kit: the ZIP attached to the latest **Release** on GitHub, or **Code > Download ZIP**. Unzip it and open the folder that contains `Setup.cmd`, `tools\` and `templates\`. Windows often adds one more folder level: with **Code > Download ZIP** the right folder is usually `Downloads\ai-brain-kit-main\ai-brain-kit-main`. What changed in each version is in `CHANGELOG.md`.

## 2. The easy way: double-click `Setup.cmd`

If Windows asks whether to run a file downloaded from the internet, choose **Run**. Setup unblocks the kit's files, checks Tailscale (and offers to install it), lets you pick your work folder in a normal folder window, and does the rest.

**First machine:** choose **1 Start a new brain**. Then edit `~/.claude/CLAUDE.md` with your own rules.

**Each additional machine** (three short steps, no IDs to copy):
1. On a machine that already has the brain: Setup > **Invite another machine**. It shows an **invite code** (`AIB1-...`) and the same code as a QR. Send the text to the new machine any way you like (a note to yourself, a chat with yourself, or scan the QR with your phone).
2. On the new machine: Setup > **2 Join**, paste the code, pick the work folder.
3. Back on the first machine: Setup > **Accept a new machine**. It shows the new machine's name and address; say yes only if you recognise it.

The new machine's own `CLAUDE.md`, rules, skills, handoffs, hooks and memory are moved to a backup folder first, so the first sync does not create conflict copies. Running Setup again later gives you **Check**, **Reconnect AI tools** and **Hooks**.

If your organisation controls which scripts may run on the PC, Setup stops and says so: ask your IT team. The kit never tries to get around such a policy.

## 3. The same with commands

Open PowerShell in the kit folder, unblock the files once (`Get-ChildItem -Recurse | Unblock-File`), and run each script as `powershell -NoProfile -ExecutionPolicy Bypass -File tools\<script>.ps1 ...` (the flag applies to that one run only; it changes no system setting).

| Step | Command |
|---|---|
| First machine (the work folder must exist: `mkdir "D:\Work"`) | `tools\install.ps1 -WorkFolder "D:\Work"` |
| Invite code, on a machine with the brain | `tools\invite.ps1` |
| New machine joins | `tools\install.ps1 -WorkFolder "D:\Work" -Invite AIB1-...` |
| Accept it, on the inviting machine | `tools\accept.ps1` |

After the first install the tools also live in `~\AI Brain\_tools`. The installer waits up to 30 minutes for the first sync, then links the vault and AI tools; if it times out, run the same command again. Without an invite code you can still pair by hand: `install.ps1 ... -PeerId <Device ID> -PeerIp <100.x.y.z>` on the new machine and `add-peer.ps1 -PeerId ... -PeerIp ... -PeerName ...` on the other.

To keep syncing while one machine is off, invite and accept so that every machine is paired with every other one.

## What is in the brain when you start

**Skills.** The first machine gets the skills in `skills/` ([list](skills/README.md)); the others receive them by sync. A skill you already have under the same name is kept as it is, and a skill you delete does not come back. Leave them all out with `install.ps1 -NoSkills`. Set up with an older kit? Unzip the new one and run `tools\install-skills.ps1` once, on one machine (`-DryRun` lists what it would add, `-Name tdd,dax` adds only those).

Most skills are other people's work, copied unchanged at a fixed version with their license: see [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md). The kit's MIT license does not cover them. Skills are instructions your assistant follows, and some include scripts, so read a skill before you rely on it.

**Guides**, in `~/AI Brain/knowledge/`:

| Note | Helps you |
|---|---|
| `Working method.md` | give work to an assistant and check what comes back |
| `Using skills.md` | pick the right skill, or none |
| `Using shared knowledge.md` | decide what to write where, and what to read first |
| `Lessons learned.md` | avoid mistakes that cost others a day |

They are yours to change. An existing vault keeps its own files; only missing ones are added when you run `install.ps1` from the new kit again.

## macOS (experimental)

Needs Python 3 (`python3 --version` in Terminal; macOS offers to install it if missing) and Tailscale signed in to the same account as your other machines.

1. Unzip the kit and open Terminal in its folder (`cd ~/Downloads/<kit folder>`).
2. Create your work folder if it is new: `mkdir -p ~/Work`.
3. First machine of your brain: `python3 tools/mac/brain.py install --work-folder ~/Work`
   Joining an existing brain: get an invite code from a machine that has it (Setup > Invite on Windows, or `python3 tools/mac/brain.py invite` on a Mac), then:
   `python3 tools/mac/brain.py install --work-folder ~/Work --invite AIB1-...`
   and accept it on the inviting machine.
4. Check: `python3 tools/mac/brain.py check`. Other commands: `invite`, `accept`, `connect-clients`, `register-hooks`, `optional-hooks`, `install-skills`, `usage-guard`.

The Mac installer downloads the official Syncthing release from Syncthing's GitHub page, verifies its SHA-256 checksum, keeps it in `~/.ai-brain/bin`, and starts it at login with a LaunchAgent.

## 4. Hooks (optional)

Put shared hook scripts (`<name>.py`) in `~/.claude/hooks/` and list them in `~/.claude/hooks/hooks.json`, for example:
```json
{ "hooks": [ { "name": "py_syntax_check", "event": "PostToolUse", "matcher": "Write|Edit|MultiEdit", "timeout": 15 } ] }
```
The hooks and the list sync; each machine's `settings.json` does not. So on **every** machine run:
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\AI Brain\_tools\register-hooks.ps1" -InstallPython
```
Run it again whenever `hooks.json` changes. Add `-PersonalMemory` on machines where you also want notes that stay on that machine only (`~/.claude/personal-memory/`).

### Helper hooks that come with the kit (off by default)

| Hook | What it does |
|---|---|
| `context_guard` | warns at 30%, 50% and 70% of the session's context, and asks for a handoff from 50% |
| `handoff_guard` | stops a `handoff` while this session still has background work running (`handoff!` goes ahead anyway) |
| `subagent_turn_guard` | stops a sub-agent after 300 tool calls, so it reports instead of going in circles |
| `py_syntax_check` | checks a Python file right after the assistant edits it |

Turn them on per machine in Setup (**Helper hooks**) or with:
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\AI Brain\_tools\optional-hooks.ps1" -On
```
Add names to choose (`-On context_guard,handoff_guard`), `-Off` to turn them off, nothing for the status. On a Mac: `python3 tools/mac/brain.py optional-hooks --on`. They need Python 3, stay on this machine, and `settings.json` is backed up first. If your model's context is not 1,000,000 tokens, set the environment variable `BRAIN_CONTEXT_WINDOW`.

## 4b. Plan-usage warnings (optional, off by default)

A small mod warns when your plan's usage limits (the 5-hour and weekly windows) get close: at 80% and 90% you see a notice and the assistant suggests which other assistant could continue the task; at 95% the assistant finishes the step in progress and writes a handoff (section "Handoff" in `AGENTS.md`), so another assistant or a later session can pick up. It works with the assistant whose settings live in `~/.claude/settings.json`, in a recent version (the desktop app has it; update the command-line version if it is older).

Turn it on per machine, in Setup (**Plan-usage warnings**) or with:
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\AI Brain\_tools\usage-guard.ps1" -On -Warn 80 -Prepare 90 -Handoff 95
```
`-Off` turns it off, no option shows the status, and `install.ps1 -UsageGuard` turns it on during the install. On a Mac: `python3 tools/mac/brain.py usage-guard --on` (or `--off`). The mod is copied to `~/.ai-brain/usage-guard` (it does not sync), and one line is added to the `env` block of that machine's `settings.json`, after a backup; your other settings stay as they are. New sessions pick it up.

## 5. Move the data to another drive (optional)

Close all AI apps (also from the tray), then:
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\AI Brain\_tools\move-data.ps1" -DataRoot "E:\AI-Brain" -Check
powershell -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\AI Brain\_tools\move-data.ps1" -DataRoot "E:\AI-Brain"
```
The real folders move to the new drive; junctions with the same names stay in your profile, so nothing else changes. The new folder is readable only by you, SYSTEM and Administrators. Moving does **not** encrypt anything: use BitLocker if the drive could be removed or stolen. Delete the backup folder the script names once all works (it holds your sign-in files). Never delete the junctions in your profile.

## 6. Check

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\AI Brain\_tools\check.ps1"
```

If it reports a problem with **start at sign-in**, run `repair-task.ps1` from the same folder (`-DryRun` first shows what it would change).

## Tests (for anyone changing the kit)

Every push and pull request on GitHub runs the tests in `.github/workflows/tests.yml`: quick checks of every script in Windows PowerShell 5.1 and PowerShell 7, the macOS tool's self-test, and a full install of two machines that pair, sync and switch the optional parts on and off. The GitHub runner has no Tailscale, so `tests/ci-prepare.ps1` gives it a stand-in address; that script only runs on GitHub.

To run the two-machine test on your own PC (Tailscale signed in, Syncthing and Python installed), from the kit folder:

```powershell
pwsh -NoProfile -File tests\e2e.ps1 -Kit . -WorkRoot C:\Temp\kit-e2e
```

It uses its own folders and ports and stops its own Syncthing copies at the end, so your real brain is not touched.

## What syncs, what does not

| Syncs (all machines) | Stays on each machine |
|---|---|
| `CLAUDE.md`, `rules/`, `skills/`, `agents/`, `commands/`, `handoffs/`, `hooks/` | sign-ins, `settings.json`, plugins, connectors |
| memory of the main work folder | conversation history, other folders' memory |
| the vault | `~/.claude/personal-memory/`, hook temp files |

After adding a skill or editing `AGENTS.md`, run `_tools/connect-clients.ps1` on each machine so the other AI tools see it. Add `-DryRun` first to list what it would change (`register-hooks.ps1` takes `-DryRun` too).

| Tool | Gets the shared instructions in | Gets the skills in |
|---|---|---|
| Codex | `~/.codex/AGENTS.md` | `~/.agents/skills` |
| Gemini / Antigravity | `~/.gemini/GEMINI.md` | `~/.gemini/config/skills`, `~/.gemini/antigravity/skills` |
| OpenCode | `~/.config/opencode/AGENTS.md` | — |
| GitHub Copilot (VS Code and CLI) | `~/.copilot/copilot-instructions.md` | `~/.copilot/skills` |
| Cursor | no user-level file: paste `AGENTS.md` once into Cursor Settings > Rules | reads `~/.claude/skills` by itself |

A tool's existing file that the kit did not write is backed up before the first overwrite.

## Safety

- Keep secrets (passwords, keys, tokens) and data files out of the brain.
- Do not edit the same file on two machines while one is offline; merge any `*.sync-conflict-*` file by hand.
- Keep Obsidian Sync off: the vault contains junctions.

## Uninstall

1. Task Scheduler: delete the task "AI Brain - Syncthing"; quit Syncthing.
2. Delete `~/.ai-brain` (Syncthing state). Your vault and `~/.claude` stay as normal folders.
3. Optionally remove the hook entries the kit added to `~/.claude/settings.json` (a backup sits next to it).
