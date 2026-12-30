---
name: delegate-task
description: Decide which assistant should do a task (this one, another vendor's, or a cheaper model), write the brief, and check the result. Use when the user asks who should do something, wants to hand work to another assistant, or is close to a usage limit.
---

# Delegate a task

Whoever delegates also checks. The other assistant only does the work.

## 1. Answer five questions, in order. The first "yes" decides.

| # | Question | If yes |
|---|---|---|
| 1 | Does the task hold confidential or personal data? | Only an assistant approved for that data |
| 2 | Does it need tools or sign-ins that only one assistant has? | That assistant |
| 3 | Does it need what a running session knows and has not written down? | That session |
| 4 | Are the rules still unclear? | Settle them with the user first |
| 5 | Is it short, self-contained, with a result you can test, and is checking much cheaper than doing? | Delegate it |

Five times "no": do it here. If the chosen assistant has used 80% or more of its limit, take the next one or wait for the reset.

**Model:** a small model for searching, reading and clear small edits; a strong one for design, hard bugs and unclear requirements.

## 2. Prepare a separate place

- **Git repo:** a worktree on its own branch.
- **Loose files:** a copy in a new folder, with `git init` and one commit, so there is a diff to read.

Write `brief.md` outside that folder's repo:

```
Task: <the result wanted, in one sentence>
Folder: <path>. Change or create only: <files>.
Done when: <a command that must pass, or a condition you can check>.
The scope and rules here are approved: do not stop to ask. Put doubts in your final answer.
Rules: no commits, no branch changes; test data only; no network unless the task needs it; <style rules>.
Final answer: files changed, checks run and their results, anything you are unsure of.
```

## 3. Propose, then wait for OK

Show the five answers, one line `Delegate to: <assistant> · <model> · <effort>` with the reason, and the brief. Start nothing before the user agrees. Do not use an option that skips the other tool's sandbox or approvals.

## 4. Check, cheapest first

1. `git status` and `git diff --stat`: only the named files changed, no new commits.
2. Run the "Done when" command yourself.
3. Search the diff for secrets, personal data and invented facts.
4. Read the whole diff.

**First failure:** add `To fix:` to the brief with each error (file, line, wrong, right) and send it back once. **Second failure:** finish it here.

## 5. Bring it home

Merge or copy back only what you checked, then remove the worktree. Before deleting a folder, look for links that point out of it. Report who did it, how many rounds, what you checked and what you fixed.
