# Changelog

## 1.5.3 (2027-01-01)

- **Safer diagrams:** `diagram-design` refuses damaged or hostile diagram files with a clear error instead of hanging, and an SVG export no longer overwrites its source file.
- **Newer skills:** `ui-ux-pro-max` (version of 29 December 2026) and `avoid-ai-writing` (30 December 2026).
- `usage-report` knows the prices of the newest models, and the price of cached input for Fable 5.1 is corrected.
- **No more dead links in the skills.** Links in `dax`, `line-art-animation` and `avoid-ai-writing` that went to files outside the kit now open the original repo. The build stops if a skill links to a file that is not there.
- Cloning the kit with git on Windows no longer changes the line ends of the skills, which made one of the `ui-ux-pro-max` tests fail. The ZIP was not affected.
- **To update:** run `tools\install.ps1` from the new kit as usual. A skill you already have is left as it is. To get the newer version of one you never changed, delete its folder in `~/.claude/skills` on the first machine, then run `install-skills.ps1 -Name <skill>` from the new kit.
- There is no 1.5.2; its changes are in this version.

## 1.5.1 (2027-01-01)

- **New skill `ui-playbook`:** how to design a screen from the question it answers, interaction patterns that have been tried, a test list with known traps, and working samples: a building you can turn and split, a meeting you can drag to another time, a full-screen button for tables, and a React 19 starter.
- To get it, update as usual: run `tools\install.ps1` from the new kit again on your first machine, with the same `-WorkFolder`.

## 1.5.0 (2027-01-01)

- **Move to a new machine.** `move-machine.ps1` (or `brain.py move-export` and `move-import` on a Mac) takes along what the brain does not sync: conversation history, plugins, settings, scheduled tasks and the desktop app's session list. The package goes from the old machine to the new one over Tailscale. Paths are rewritten when your user name or work folder differs, what the new machine already has is kept, and replaced files are backed up. Sign-ins never travel. Try `-DryRun` first. It relies on how the assistant stores its data today, which is not officially documented. The Mac version has only been tested with made-up folders.
- **Take a machine out of the brain:** `remove-peer.ps1` on the machines that stay, and `retire.ps1` on the one that leaves. Nothing is deleted unless you ask with `-DeleteLocalCopy`, and that refuses while the machine is still paired, because the deletion would reach every machine.
- **Sync on battery power.** A sign-in task made with Windows' default settings did not start, or stopped, while a laptop ran on battery. `check.ps1` now warns about it, and `repair-task.ps1` or running `install.ps1` again fixes it.
- Setup has five new choices, 9 to 13. The earlier numbers are the same.
- **To update:** run `tools\install.ps1` from the new kit again on your first machine, with the same `-WorkFolder`; the other machines get the new scripts by sync. Or use `Setup.cmd` in the new folder.
- **Two new skills for motion on screens:** `emil-design-eng` adds it, `improve-animations` reviews and fixes what is there. They arrive when you update as described above (set up before 1.4.0? Then run `install-skills.ps1` once, on one machine).
- A settings change no longer fails when another program, such as a virus scanner, holds Syncthing's settings file for a moment. The kit tries again for a few seconds.
- With several Python versions installed, the kit picks the newest one (it took 3.9 over 3.12).

## 1.4.0 (2026-12-30)

- **The brain no longer starts empty.** The first machine gets 25 skills for coding, reviews, planning, design, diagrams, Power BI, writing, research, handoffs and usage reports. A skill you already have under the same name is never touched, a deleted one does not come back, and a machine that joins receives them by sync. `-NoSkills` leaves them out. If you set up with an older kit, run `install-skills.ps1` once, on one machine.
- **Guides in the vault:** a working method, how to use skills, how to use shared knowledge, and 15 lessons learned. Your existing notes are kept; only missing files are added.
- **Four optional helper hooks, off by default:** a warning when a session gets long, a stop on handing off while background work runs, a limit for sub-agents, and a check of edited Python files. Turn them on per machine with `optional-hooks.ps1 -On`, in Setup, or with `brain.py optional-hooks --on` on a Mac.
- Syncthing restarts its own API when its settings change, which could cut off a call of the installer ("the response ended prematurely"). Such calls are now sent again.
- `install.ps1` stops, and changes nothing, when the vault already holds tools from another setup.
- Third-party skills are copied unchanged at a fixed version and keep their own licenses: see `THIRD-PARTY-NOTICES.md`.
- In the Setup menu, plan-usage warnings moved from 6 to 8.

## 1.3.3 (2026-12-30)

- **Sync no longer stops silently after a Syncthing upgrade.** An upgrade through winget can remove the program file that the sign-in task starts, so sync stopped after the next restart. `check.ps1` now reports a task whose program is gone or that is turned off, and the new `repair-task.ps1` fixes it (`-DryRun` shows the change first; if Windows refuses, it prints what to run as administrator).
- `install.ps1` finishes even when Windows does not let it set the sign-in task, and tells you what to do.
- `move-data.ps1` waits until Syncthing has let go of its files before copying them.

## 1.3.2 (2026-11-17)

- When a step of the two-machine test fails, the test now prints what the kit command said, so a failure on GitHub can be traced without rerunning it on your PC. A missing folder link is reported as a failed check instead of stopping the whole test.
- The automatic tests run once per commit; creating a release no longer starts a second, identical run.

## 1.3.1 (2026-11-17)

- **Automatic tests on GitHub:** every push and pull request now runs the kit's tests: every script is checked in Windows PowerShell 5.1 and PowerShell 7, the macOS tool runs its self-test, and two fake machines install, pair, sync and turn hooks and plan-usage warnings on and off. The result shows as a check mark next to each commit.
- The kit now includes its tests in `tests/`, so you can run the two-machine test on your own PC (see "Tests" in the guide). Nothing changes for an existing install.

## 1.3.0 (2026-11-16)

- **Plan-usage warnings (optional, off by default):** a small mod warns when the plan's 5-hour or weekly usage limit reaches 80% and 90%, and at 95% asks the assistant to finish the current step and write a handoff. The three levels can be changed. Turn it on or off per machine in Setup, with `usage-guard.ps1 -On/-Off`, `install.ps1 -UsageGuard`, or `brain.py usage-guard --on/--off` on a Mac. It only adds one line to that machine's `settings.json` (backed up first) and does not sync. `check` shows whether it is on.
- **Handoff format:** the templates for `AGENTS.md` and `CLAUDE.md` now ask every handoff to say where it came from (`Handed off from: <machine> · <assistant> · <model>`) and who should continue (`Suggested next: <assistant> · <model> · <effort> (<reason>)`), and to end with one line to paste into the new session. An assistant that cannot write to `~/.claude/handoffs/` writes the handoff in its working folder instead. Existing vaults keep their own `AGENTS.md`; copy the new section in by hand if you want it.
- The build's leak scan also checks for the builder's own user and machine names.

## 1.2.0 (2026-11-15)

- **Double-click setup:** `Setup.cmd` opens a guided menu. It checks Tailscale (and offers to install it), lets you pick the work folder in a folder window, and runs the install. Run it again later to invite or accept machines, check, reconnect AI tools or turn on hooks. It stops with a plain message if your organisation controls which scripts may run.
- **Invite codes:** pairing no longer needs Device IDs and IPs copied by hand. `invite.ps1` shows one code (`AIB1-...`) and the same code as a QR; the new machine joins with `install.ps1 -Invite <code>`, and `accept.ps1` on the inviting machine adds it after you confirm its name. Codes are checked for typos and for the right kit.
- **macOS (experimental):** `tools/mac/brain.py` installs, invites, accepts, checks and connects AI tools on a Mac. It downloads the official Syncthing release, verifies its checksum and checks that the file it keeps is a macOS program. Tested on a MacBook (Apple silicon, macOS 15) joined to a Windows machine.
- A join that stopped part-way can now be run again: the files the installer itself writes into the vault no longer count as "vault not empty".

## 1.1.1 (2026-11-15)

Fixes found by installing the kit on a clean Windows machine (Windows Sandbox).

- `install.ps1` and `register-hooks.ps1` install Syncthing and Python from the `winget` source only, so a missing or broken Microsoft Store source no longer stops the install.
- Tailscale is found in `C:\Program Files\Tailscale` even when the PowerShell window was opened before Tailscale was installed.
- Clearer message when the work folder does not exist; the guide now says to create it first.
- The guide explains where the downloaded ZIP unzips to and which folder to open.

## 1.1.0 (2026-11-15)

- `-DryRun` for `connect-clients.ps1` and `register-hooks.ps1`: list what would change before changing it.
- GitHub Copilot support (`~/.copilot/copilot-instructions.md`, `~/.copilot/skills`); a note for Cursor, which has no user-level instructions file.

## 1.0.0 (2026-11-15)

- First public release: one shared brain (instructions, rules, skills, handoffs, hooks, automatic memory and a notes vault) for AI assistants on all your Windows machines, synced with Syncthing over Tailscale only.
- MIT license.
