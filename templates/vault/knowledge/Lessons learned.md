# Lessons learned

Each one comes from real work that went wrong, or nearly did. Add your own below; keep the form: what happened, what to do.

## Files and scripts

1. **A failed fix does not stop the next command.** A patch failed, but the next command in the same call still ran the old script and overwrote a live file. Patch in one step, check it, run in the next.
2. **A scratch folder can hold a door to real data.** A clean-up followed folder links (junctions) out of a test folder and deleted live files. Before any recursive delete or move, list the links and remove them first.
3. **Delete only what you made.** Two sessions shared one dated folder; one tidied up and took the other's results. Give every session its own folder and delete by name.
4. **Test a new safety check on a copy.** Trying it on the live file is how the file gets damaged.
5. **Put scripts in a file.** Backslashes, quotes and accents pasted straight into a shell command change on the way. Write the script to disk, then run it.
6. **An upgrade can break what starts the program.** After an update, check that scheduled tasks still point to a file that exists.

## Checking

7. **You see what you expect.** An accent was wrong in a large title although the extracted text was right. Enlarge titles and compare them with a known good version.
8. **"No errors" is not "correct".** Compare the numbers with the source as well.
9. **An empty result may be a broken test.** Before you say "nothing found", make sure the search can find something you know is there.

## Sub-agents and cost

10. **An agent without a stop goes round in circles.** One checking a 77-page document read every page about 44 times and never reported. Give a limit, ask for notes every ten items, and start a fresh agent rather than reviving a stuck one.
11. **Count calls once.** Logs repeat the same call on several lines; adding up lines gave more than five times the real usage.

## Working with people

12. **Finish the job.** Do not hand back a list of steps the assistant can do itself. When a person really has to click, give the direct link.
13. **Draw from the reader's seat.** Someone who fills in a form and gets a file needs three boxes, not the machinery behind them.
14. **Ask before the third version.** After one or two diagrams or drafts on a subject, check that another one is wanted.
15. **Say where the result will be** before a long run starts, not after.
