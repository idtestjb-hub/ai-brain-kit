---
name: handoff
description: Close a long session and write a handoff file so a new session, another machine or another assistant can go on. Use when the user types /handoff or "handoff", or when a session is about half full.
argument-hint: "What will the next session work on?"
---

# Handoff

A new session starts empty. The handoff file is all it knows, so write for a reader who saw nothing of this session.

## 1. Tidy up first

1. **Background work of this session** (sub-agents, background commands): results come back only here. Wait if it takes a few minutes; otherwise stop it and write "not finished", or list it and tell the user to keep this session open.
2. **Outside jobs** (servers, scheduled tasks, CI): note the job and how to check it.
3. **Files half edited:** finish the step or undo it.
4. **Results in a temporary folder:** copy them into the project, or to `~/.claude/handoffs/<handoff name>-files/`. Never point a handoff at a temporary folder.

If only one or two turns of work are left, finish them here instead.

## 2. Write the file

Save it as `~/.claude/handoffs/<yyyy-mm-dd>-<project>-P<n>.md`. `P<n>` counts the sessions on the same piece of work. Write from what you already know; do not re-read long files.

```
# Handoff: <the next task in one line>

Handed off from: <machine> · <assistant> · <model>
Suggested next: <assistant> · <model> · <effort> (<short reason>)
Local data: <not needed, or: needs <machine>, <path>>

## Read first
At most three files that are really needed. Mark the rest "when needed".

## State
What is done, with commits or file paths. What was checked, and what was not.

## Decided by the user
Decisions with their dates. Do not reopen them.

## Open
- [ ] Next steps, in order.
- [ ] Questions waiting for the user.

## Running
Background work and where its result will be, or "nothing".
```

## 3. End the reply

Do not paste the file. Give:
1. the suggested assistant, model and effort, in one line;
2. one line to paste as the first message of the new session:
   `Continue [Project] (from <machine> · <assistant> <model> → use <assistant> · model <model> · effort <level>): read ~/.claude/handoffs/<file>.md and follow it`
3. one line about this session: it can be archived, or it must stay open because of <work>.

Words the user types after `/handoff` describe the next session's task.
