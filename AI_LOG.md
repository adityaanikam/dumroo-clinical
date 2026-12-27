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

## What AI got wrong

- The first run crashed: the report looked for a table called `patients_work`, but AI had named
  it `patient_work` in the cleaning step. AI renamed it.
- The plan said the "refuse if removing one filter changes the count by 1 to 9" rule let the
  research question through. AI had not checked every filter. When built, the rule refused the
  question: switching off "after first drug" gave 70 instead of 66. AI removed that switch, so a
  lab result with a drug always means a later day.
- AI missed that 12,773 total protein results (2885-2) are labelled g/dL but hold g/L numbers,
  10 times too high. It had only checked tests that use more than one unit. Found in a second
  exploration on 28 Dec. The pipeline does not fix it yet.

## What I changed or rejected
