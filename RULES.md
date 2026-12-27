# Cleaning rules and how many rows each affected

Counts are for the hackathon data. Every run writes its own counts to `out/report.md` and the
affected line numbers to `out/row_log.csv`. All 1,891,032 rows are either kept or logged as
removed.

## Rows removed

| Rule | Why | Rows |
|---|---|---|
| Exact repeated lab result (encounter ignored) | The same result recorded twice | 1,271 |
| Image or text over 200 characters | Cannot be checked for identifiers | 2,144 |
| Text result shared by fewer than 10 patients | It may describe one person | 79 |
| Blank patient, code, date or value | The row cannot be used | 0 |
| Unknown patient | Nobody to attach it to | 0 |
| Not a real date, in the future, or before birth | Impossible | 0 |
| Unknown unit, not a number, or outside the possible range | Cannot be trusted | 0 |
| Unreadable line, repeated patient ID, bad birth date | Cannot be used | 0 |

## Values changed

| Rule | Why | Rows |
|---|---|---|
| Total protein labelled g/dL but in g/L: divided by 10 | 68 g/dL is not possible | 12,773 |
| Globulin labelled g/L but in g/dL: label fixed, number kept | 2.7 is normal in g/dL | 12,773 |
| Two spellings of a unit, or another unit, made standard | One unit per test | 14,670 |
| The word "null" as a unit: blanked | It is not a unit | 1,539 |
| Medication stops before it starts: stop date blanked | The start date still counts | 70 |

## Kept, but flagged or noted

| Rule | Why | Rows |
|---|---|---|
| Medication dated after death | Flagged; may be a real prescription record | 141 |
| Lab result dated after death | Flagged; most are death certificate entries | 2,050 |
| Blank stop date | Means still active | 33,896 |

## Other rules

- **Dates:** the calendar date as written (first ten characters). No time zone conversion.
- **Drug names:** RxNorm code to generic name using `rules/drug_names.csv`. A code that is not
  listed is matched by ingredient name, and a new ingredient in a combination is kept.
- **Units:** tests in `rules/units.csv` are converted and range checked. For any other test, a
  unit that differs from the most common one for that test is removed.
- **Age:** completed years. Born on 29 February counts from 28 February in other years.
