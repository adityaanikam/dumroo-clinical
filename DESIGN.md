# Mini clinical data platform: design on one page

**Flow:** four CSV files → clean and make private (in memory) → `clinical.duckdb` → `POST /count`.
Raw data is never written to disk.

## Design

- **Cleaning:** every change is logged with file, row number and reason, never the value. For
  each file, rows read = rows kept + rows removed, or nothing is saved. Rules are in `RULES.md`.
- **Privacy:** every ID number becomes a keyed hash. The key comes from an environment variable.
  Names, addresses, birth dates, places and money amounts are not saved (`PRIVACY.md`).
- **Date shifting:** all of one patient's dates move by the same number of days. Age is worked
  out before the shift and saved with each event, so the answer does not change.
- **Refusals:** the API refuses a count under 10 (also 0), or one that leaves fewer than 10
  others. Our own feature: it also refuses if removing one filter changes the count by 1 to 9.
  The idea came from the problem's "several queries" question.

## Several queries that reveal one person

Say HbA1c `> 6.0` gives 40 and `> 6.1` gives 39. One person is between them. Asking both again
with a drug added tells us if that person takes it. Our check removes whole filters, so it does
**not** stop changed thresholds or ages: on the real data `> 5.7` and `>= 5.7` differ by 2
patients, and so do minimum ages 32 and 33.
To stop it: require a login, log which patients each query matched, refuse a new query that
differs from an old one by 1 to 9 patients, allow only fixed thresholds and age bands, and limit
the number of queries. If exact counts are not needed, add noise.

## Limits

- The data is pseudonymised, not anonymous. The key plus the raw data can link IDs back.
- Some bad input gets through (`break_it.py`): a wrong unit label when the number still looks
  possible, a wrong unit for a test with no range, and results dated after death (only flagged).
- A difference of 0 is allowed, so "everyone in this group also has X" can be learned.
- With a drug, a lab test can only be counted after the first start of that drug.

## Left out, and why

- **Web screen:** FastAPI's `/docs` page is enough.
- **AI queries:** harder to make safe and to explain.
- **Docker and workflow tools:** one command already does the job.
- **Login and query history:** described above; the problem does not ask for code.
- **Noise on counts:** the research question needs an exact answer.

## AI log

- **Used for:** Claude Code planned, explored the data, wrote the code, tests and documents, and
  reviewed them.
- **What it got wrong:** it said a privacy rule would allow the research question, but the rule
  refused it. It missed total protein values that were 10 times too high. Repeated SSNs broke
  its ID map although its tests passed. A file with only a header ran as a success. A new
  combination drug lost one ingredient. All are fixed.
- **What I changed or rejected:** I had it read the key from an environment variable, not save
  it to a file. I had it replace all ID numbers, not drop some of them.

Full log: `AI_LOG.md`.
