# Mini clinical data platform

Turns four raw CSV files (patients, conditions, medications, observations) into a cleaned,
de-identified DuckDB database, and answers "how many patients" questions about it.

## Setup

Needs Python 3.13 and Git. In PowerShell:

```powershell
git clone https://github.com/adityaanikam/dumroo-clinical
```

```powershell
cd dumroo-clinical
```

```powershell
py -3.13 -m venv .venv
```

```powershell
.venv\Scripts\pip install -r requirements.txt
```

If `py` is not found, use `python` instead. On macOS or Linux use `python3`, and
`.venv/bin/` in place of `.venv\Scripts\`.

Get the data from the download link in the problem statement and unzip it anywhere outside
git (a `data\` folder here is ignored).

## Set the key

Made-up IDs and date shifts come from a secret key in the `DUMROO_KEY` environment variable
(32 characters or more). It is never written to a file. This makes a new one for the current
PowerShell window:

```powershell
$env:DUMROO_KEY = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
```

Keep the same key to get the same IDs again. A new key gives new IDs.

## Run

```powershell
.venv\Scripts\python run.py --data C:\path\to\coherent-clinical-data-csv
```

This writes to `out\`:

| File | What it is |
|---|---|
| `clinical.duckdb` | The cleaned, de-identified tables |
| `report.md` | Rows read, kept and removed per file, and how many each rule affected |
| `row_log.csv` | One line per affected row: file, line number, action, reason. No values |

Use `--out` for another output folder. `RULES.md` lists every cleaning rule and `PRIVACY.md`
what happens to every column.

To search the outputs for real names, IDs and addresses, and to compare answers with and
without date shifting:

```powershell
.venv\Scripts\python check_privacy.py --data C:\path\to\coherent-clinical-data-csv
```

## Ask questions

```powershell
.venv\Scripts\uvicorn api.app:app
```

Open http://127.0.0.1:8000/docs and use `POST /count`. The research question:

```json
{"diagnosis": "44054006", "drug": "metformin", "min_age": 18,
 "lab": {"code": "4548-4", "op": ">", "value": 5.7}}
```

`diagnosis` is a SNOMED code, `drug` a generic name, `lab.code` a LOINC code. When a drug is
given, the lab result must be from a later day than the drug's first start.

## The research question, two ways

```powershell
.venv\Scripts\python answer.py --data C:\path\to\coherent-clinical-data-csv
```

Shows how many patients remain after each condition, from SQL on the private database
(`answer_sql.py`) and from pandas on the raw files (`answer_pandas.py`). It stops with an error
if they differ. It reads the database directly, so do not publish the step counts.

## Bad input, and a second folder

One command, made-up data only. Each case shows what went in, what happened and the reason:

```powershell
.venv\Scripts\python break_it.py
```

A second folder with the real column layout, different patients and unlisted drug codes:

```powershell
.venv\Scripts\python -m tests.make_second_folder data\second
```

```powershell
.venv\Scripts\python run.py --data data\second --out out_second
```

## Demo and tests

```powershell
.venv\Scripts\python demo.py
```

```powershell
.venv\Scripts\python -m pytest -v
```

`demo.py` needs `run.py` to have been run first. The tests use small invented data and need
no download.

## Files

| File | What it does |
|---|---|
| `run.py` | Runs the steps below in order |
| `pipeline/load.py` | Reads the CSVs as text into memory, logs unreadable lines |
| `pipeline/clean.py` | Cleaning rules: blanks, unknown patients, dates, repeats, drugs, units |
| `pipeline/privacy.py` | Made-up IDs, date shift, text scrub, writes the safe tables |
| `pipeline/report.py` | Writes the report and row log |
| `rules/drug_names.csv` | RxNorm code to generic name |
| `rules/units.csv` | Unit conversions and possible ranges |
| `api/queries.py` | Builds the count query and decides when to refuse |
| `api/app.py` | FastAPI endpoint and input checks |
| `check_privacy.py` | Searches the outputs for identifiers, checks the date shift |
| `answer.py` | The research question by SQL and by pandas, step by step |
| `break_it.py` | Bad input cases, including the ones that get through |
| `demo.py` | The research question and some attacks |
| `tests/` | Invented data and the bad input tests |

Data: Coherent Data Set, MITRE, CC BY 4.0. It is not included here.
