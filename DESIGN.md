# Design on one page

## How it works

CSV files → in memory: load, clean, de-identify → `clinical.duckdb` → `POST /count`.
Raw data is never written to disk.

## Decisions

- **Every change is logged** by file, line number and reason, never by value.
- **Dates** are the calendar date as written. No time zone conversion.
- **Units:** most globulin rows say g/L but the numbers are g/dL, so a value that already fits
  the standard range is relabelled, not divided. Total protein is the reverse: rows labelled
  g/dL hold g/L numbers and are divided by 10. Other tests keep their most common unit.
- **Row check:** for every file, rows read = rows kept + rows removed, or nothing is saved.
- **Privacy:** every ID number becomes a keyed hash (HMAC) with a key from the environment.
  Names, addresses, birth dates, places and money amounts are not copied (`PRIVACY.md`).
  Errors show only their type, so a raw row is never printed. Images and long notes are dropped. A text result
  shared by fewer than 10 patients is dropped, since it may describe one person.
- **Date shifting:** one shift per patient. Age is saved on each event, worked out before
  shifting and capped at 90, so the age 18 rule cannot change.
- **Refusals:** counts under 10, counts that leave fewer than 10 others, and counts within
  1 to 9 of the same query with one filter removed (our own feature; the idea came from the
  brief's "several queries" question). One refusal message for all, so it gives no hint.

## Several queries that reveal one person

Each answer can be safe on its own while the difference between two is not. A made-up example:
HbA1c `> 6.0` with a diagnosis gives 40, and `> 6.1` gives 39. Both are allowed, but one person
is between 6.0 and 6.1. Add a drug to both queries: if the difference is still 1, that person
takes the drug. Each repeat of this reveals another fact about the same person.

Today we block counts under 10, under 10 others, and a difference of 1 to 9 from the same query
with one filter removed. We do **not** block changed thresholds, ages or codes: on the real data
`> 5.7` gives 66 and `>= 5.7` gives 68, which exposes 2 patients. To prevent it:

1. Require a login, and log each user's queries with the set of patients each matched.
2. Refuse a new query whose set differs from any earlier one by 1 to 9 patients, however the
   query is written. Share the log between users who work together.
3. Allow only fixed lab thresholds and age bands, so near-identical queries cannot be made.
4. Limit queries per user, and review unusual patterns.
5. If exact numbers are not required, add noise (differential privacy) with a total budget.

## Limits

- Data is pseudonymised, not anonymous. Rare diagnoses could still identify someone who has
  the database file. Treat it as sensitive.
- Whoever has the key and the raw data can link IDs back.
- A difference of 0 is allowed, so "everyone in this group also has X" can be learned.
- **Gets through** (`break_it.py`): a wrong unit label whose number still looks possible
  (6.0 % labelled mmol/mol is saved as 2.7 %); a wrong unit for a test with no range (pounds as
  kg); results dated after death (flagged only).
- A combination drug with a code we do not list keeps only the ingredients we know.
- With a drug, a lab test can only be asked for after its first start.
- Someone born on 29 February counts as 18 from 28 February in a year without that day. The
  brief does not say; this was our choice. No such patient is in the given data.
- Drugs not in `drug_names.csv` are matched by ingredient name or keep their full name.
- Ranges are set only for the tests in `units.csv`.
- Prescriptions and results dated after death are flagged and kept.

## Left out, and why

No web screen (`/docs` is enough), no plain-English AI queries (harder to make safe), no
Docker or workflow tools (one command does it), no login or query history (described above),
no noise on counts (the research question needs an exact answer), no cost or payer columns,
no online drug lookups.

## AI log, short version

Claude Code wrote the plan and the code; the full log is in `AI_LOG.md`. It got wrong: the
plan said the filter check would allow the research question, and it refused it.
