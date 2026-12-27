# Design on one page

**Flow:** four CSV files → in memory: load, clean, de-identify → `clinical.duckdb` →
`POST /count`. Raw data is never written to disk.

## Design

- **Cleaning:** every change is logged by file, line and reason, never by value. For each file,
  rows read = kept + removed, or nothing is saved. Rules and counts: `RULES.md`.
- **Privacy:** every ID number becomes a keyed hash (key from an environment variable). Names,
  addresses, birth dates, places and money amounts are not copied (`PRIVACY.md`).
- **Date shifting:** one shift per patient. Age is worked out before shifting and saved on
  each event, so the answer cannot change.
- **Refusals:** counts under 10 (including 0), fewer than 10 others, or 1 to 9 away from the
  same query with one filter removed. That last check is our own feature; the idea came from
  the brief's "several queries" question.

## Several queries that reveal one person

If HbA1c `> 6.0` gives 40 and `> 6.1` gives 39, one person is between them. Adding a drug or
diagnosis to both queries then tells facts about that person. Our check removes whole filters,
so it does **not** stop changed thresholds: on the real data `> 5.7` and `>= 5.7` differ by 2.
To stop it: require a login, log the patients each query matched, refuse a new set that
differs from an earlier one by 1 to 9, allow only fixed thresholds and age bands, limit query
numbers, or add noise if exact counts are not needed.

## Limits

- Pseudonymised, not anonymous. The key plus the raw data can link IDs back.
- Gets through (`break_it.py`): a wrong unit label whose number still looks possible; a wrong
  unit for a test with no range; results after death (flagged only).
- A difference of 0 is allowed, so "everyone here also has X" can be learned.
- With a drug, a lab test can only be asked for after its first start.

## Left out, and why

Web screen (`/docs` is enough), AI queries (harder to make safe), Docker and workflow tools
(one command does it), login and query history (described above), noise (the question needs an
exact count).

## AI log

- **Used for:** Claude Code planned, explored the data, wrote the code, tests and documents,
  and reviewed them.
- **Got wrong:** said a privacy rule would allow the research question, and it refused it;
  missed total protein values 10 times too high; let repeated SSNs break the ID map though
  tests passed; let a header-only file run as a success; lost an ingredient of an unlisted
  combination drug.
- **I changed or rejected:** key from the environment instead of a saved file; replace all ID
  numbers instead of dropping some; 29 February birthdays count from the 28th.

Full log: `AI_LOG.md`.
