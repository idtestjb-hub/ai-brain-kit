---
name: plain-writing
description: Check and fix text for readers who are in a hurry, so it does not sound like a machine wrote it. Use when writing or reviewing documents, e-mails, web pages, diagrams or notices for people outside the project, or when the user says "plain", "too formal" or "sounds like AI".
---

# Plain writing

The reader skims, often on a phone. Good text sounds like a colleague explaining: short sentences, a subject and a verb, what happens and who does it.

Read `references/en.md` before you check or write.

## Check (the default)

1. Read every word the reader sees. In HTML and SVG that includes titles, buttons and `alt` text. Skip code and comments.
2. Compare each sentence with the patterns. One sentence that matches several gets one row.
3. Reply with a numbered table, so the user can approve by number:

   | # | Where (file:line) | Now | Suggestion | Why (pattern) |
   |---|---|---|---|---|

4. Below it: how much you read, what you left on purpose and why, and questions such as "who does this step?".

Do not touch the file yet.

## Fix (after the user approves)

1. Back the file up, unless it is clean in git.
2. Change only the approved rows, in the original file.
3. Text in SVG does not wrap: shorten it or split the line, then look at the result.
4. Compare old and new: every number, date, code and abbreviation is still the same.

Text you write yourself for these readers: check it against the patterns, fix it, then hand it over.

## Leave as it is

- Figures, dates, units, codes, product names, and button names as the screen shows them.
- Quotes, including their mistakes.
- Short items in tables and logs.
- How certain a statement is: "planned" and "to be confirmed" stay.
