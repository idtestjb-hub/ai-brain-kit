# Working method

How to give work to an assistant and get back something you can rely on.

## 1. Agree the scope first

Before any analysis or change, have it list: which files (live or copies), all sheets or folders, the real period in the data, the number of rows. Say OK, then let it start. Most wasted hours come from work on the wrong copy or half the data.

## 2. Settle the rules before the logic

Ask for the rules it will apply, in plain words: what counts as a duplicate, how blanks and zeros are treated, which calendar counts the days. When there are two sensible ways, you choose. A wrong assumption gives a clean-looking wrong result.

## 3. Ask for a result, not for steps

"The monthly file with these columns, totals equal to the detail sheet" works better than a list of clicks. Say what done looks like and how you will check it.

## 4. Debug with a table

When the cause is not clear, keep a table and update it after every try:

| Possible cause | For | Against | Test that could rule it out | State |
|---|---|---|---|---|

Name the cause only when one row is left standing. Note tests that can miss the problem.

## 5. Change real files with care

1. Back up, and check that the file is not open.
2. Try on a copy, or with a dry run that lists what would change.
3. Read the list, then run it for real, as a separate step.
4. Open the result and compare it with what you expected.

## 6. Check before "done"

- Run the tests; for a file, open it; for a page, look at it.
- Compare totals with the source.
- Look for what must not be there: private data, keys, temporary paths.
- The report says what was used, what was checked, and **what was not checked**.

## 7. Sub-agents

Use one when the work is separate and large: wide searches, reading many files, an independent review. Do small things yourself.

A good order names the goal, the files, what is already ruled out, a **limit** ("one pass, then report"), and where to write findings as it goes. Use a small model for searching and reading.

## 8. Context and cost

- Every turn re-reads the whole session, so a long session costs more per turn than a fresh one.
- Start a new session for a new subject. Hand off when the session is about half full, while the assistant still remembers clearly.
- Let scripts print a summary and write the details to a file.
- Images stay in the session once read. Put several pages into one image and read each once.
