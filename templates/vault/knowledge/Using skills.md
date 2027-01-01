# Using skills

A skill is a folder with instructions for one kind of task. The assistant sees only the name and description of each skill until it needs one, then reads the rest.

## Call one

- **By name:** type `/<skill name>`, for example `/handoff`. Do this when you know which one you want.
- **By describing the task:** the assistant picks a skill whose description fits. If it does not, name the skill.

## Which one for which task

| You want to | Skill |
|---|---|
| find the cause of a hard bug | `diagnosing-bugs` |
| write a feature with tests first | `tdd` |
| review a change before merging | `code-review` |
| plan a larger change, then build it | `openspec-explore`, `openspec-propose`, `openspec-apply-change`, `openspec-archive-change` |
| design or check a screen | `ui-playbook` first, then `ui-ux-pro-max`; `antialgorithm` first when you want fresh directions |
| add motion, or fix motion that is there | `emil-design-eng` to add; `improve-animations` to review and fix |
| draw a diagram | `diagram-design` |
| write a measure or a query for Power BI | `dax`, `power-query` |
| look something up in primary sources | `research` |
| make text sound human | `plain-writing` for short business text, `avoid-ai-writing` for longer English |
| give work to another assistant | `delegate-task` |
| compare your way of working with a talk or article | `mirror-check` |
| see what your sessions cost | `usage-report` |
| end a long session | `handoff` |
| write a skill or an instruction file | `writing-for-agents` |

The full list is in `skills/README.md` of the kit.

## When you do not need one

- One edit, one question, one command. A skill costs reading time and context.
- The task has its own written rules in the project. Those win over a general skill.
- Two skills fit. Pick one; two sets of instructions pull in different directions.

## Keep the set healthy

- Write a skill after you have explained the same thing three times, not before.
- The description decides when a skill is used. State the task and the words you would say.
- Read a skill from someone else before you install it: it is instructions your assistant will follow. Look at its scripts too.
- Remove skills you do not use. Every description takes a little of each session.
- After adding or removing one, run `_tools/connect-clients.ps1` so your other assistants see it.
