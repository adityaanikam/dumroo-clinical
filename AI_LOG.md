# AI log

The AI tool is Claude Code (Claude Sonnet 5.6).

## What AI did

- Sun 27 Dec, planning: read the problem PDF, downloaded the data, ran check scripts on it,
  and proposed a requirement checklist, design, list of things to leave out and time plan.
  I approved the plan.
- The check scripts found two traps before any code was written: most globulin rows are
  labelled g/L but hold g/dL values, and counting a same-day HbA1c changes the answer.
- Sun 27 to Mon 28 Dec, build: wrote the pipeline, drug and unit rules, API, demo, tests,
  README and design page, and ran them.
- Sun 27 Dec, ingestion: I told AI to build with the agreed rules. It added the protein fix, a
  "read = kept + removed" check that counts rows separately from DuckDB, and ingestion tests.
- Mon 28 Dec, privacy: moved the key to an environment variable, replaced all ID numbers,
  hid error details, wrote the column table, the leak search and the date shift check.
- Mon 28 Dec, answer: wrote the SQL and pandas versions of the research question and the edge
  case tests. Both gave the same count at every step on the real data. Writing them showed that
  the two age rules differ for someone born on 29 February. I chose to keep 28 February as the
  birthday in other years, and AI changed the pandas script to follow that.
- Mon 28 Dec, API: tightened the input patterns, added API tests, rewrote the section on
  several queries and called a running server.
- Mon 28 Dec, bad inputs: wrote `break_it.py` and a second folder generator, and ran both.
- Mon 28 Dec, review: followed the README from a fresh clone, scanned the git history and
  reviewed the project as a judge.
- Mon 28 Dec, submission: rewrote the README in simple words, wrote the demo script and the
  one-page document. AI asked me what I changed or rejected, and listed only what I confirmed.
- Mon 28 Dec, final check: ran everything again from a fresh clone, searched for identifiers and
  probed the API, then fixed what I approved.
- Mon 28 Dec, proposal: ran the commands again and made the one-page proposal PDF for the
  submission form.

## What AI got wrong

- Found while making the proposal: `check_privacy.py` crashes with an unclear error if `out\`
  was built with a different key. Run `run.py` again with the current key first. Not fixed yet.
- Found in the final check: two entries above were dated a day late, the row log order changed
  between runs, and the design page did not say that ages can be subtracted too. All fixed.
- Found in the review: the README's first setup command failed on this Windows machine, a
  combination drug with an unlisted code lost an ingredient, and the one-page document was too
  long with an out of date AI log. All fixed.
- A file with a header and no rows ran as a success and saved an empty dataset, and a failed
  run left the previous database in place. AI found both while writing the bad input cases and
  fixed them.
- The first run crashed: the report looked for a table called `patients_work`, but AI had named
  it `patient_work` in the cleaning step. AI renamed it.
- The plan said the "refuse if removing one filter changes the count by 1 to 9" rule let the
  research question through. AI had not checked every filter. When built, the rule refused the
  question: switching off "after first drug" gave 70 instead of 66. AI removed that switch, so a
  lab result with a drug always means a later day.
- AI missed that 12,773 total protein results (2885-2) are labelled g/dL but hold g/L numbers,
  10 times too high. It had only checked tests that use more than one unit. Found in a second
  exploration on 27 Dec. Fixed in the ingestion step.
- AI's row numbers were off by one after an empty line in a file. Found by AI's own check while
  building ingestion, and fixed with a test. The real files have no empty lines.
- The first full run of the privacy step failed: repeated SSNs and payer IDs were put in the
  ID map more than once. The tests had passed because every ID in the made-up data was
  unique. Fixed, and the test data now repeats IDs like the real files.

## What I changed or rejected

- AI first saved the hash key to a file in the output folder. I had it read the key from an
  environment variable only.
- AI first dropped encounter and payer IDs. I had it replace all ID numbers with made-up ones.
