# Mini clinical data platform

This turns four raw patient files into one clean, private DuckDB database. You can then ask
"how many patients" questions. It never shows a single patient's records.

## Setup (once)

You need Python 3.13 and Git. Run these in PowerShell.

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

Set a secret key. It makes the made-up IDs and date shifts. It is never saved to a file.

```powershell
$env:DUMROO_KEY = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
```

The key lasts until you close the window. Use the same key again to get the same IDs.

Download the data from the link in the problem statement and unzip it into a `data\` folder
here, so the files are in `data\coherent-clinical-data-csv\`. Git ignores that folder.

If `py` is not found, use `python`. On macOS or Linux, use `python3`, use `.venv/bin/` in place
of `.venv\Scripts\`, and set the key with `export DUMROO_KEY=...` (32 characters or more).

## Run

One command does the whole pipeline. Point `--data` at the folder with the four CSV files.

```powershell
.venv\Scripts\python run.py --data data\coherent-clinical-data-csv
```

It writes three files to `out\` (change it with `--out`):

| File | What it is |
|---|---|
| `clinical.duckdb` | The clean, private tables |
| `report.md` | Rows read, kept and removed, and what each rule did |
| `row_log.csv` | One line per affected row: file, row number, action, reason |

## Ask questions

Do the run step first. The API and `demo.py` read its database in `out\`.

The research question, answered two ways (SQL and pandas), step by step:

```powershell
.venv\Scripts\python answer.py --data data\coherent-clinical-data-csv
```

This reads the database directly, so do not publish the step counts.

The API gives counts only, and refuses small groups:

```powershell
.venv\Scripts\uvicorn api.app:app
```

Open http://127.0.0.1:8000/docs and use `POST /count` with this body:

```json
{"diagnosis": "44054006", "drug": "metformin", "min_age": 18,
 "lab": {"code": "4548-4", "op": ">", "value": 5.7}}
```

`diagnosis` is a SNOMED code, `drug` is a generic name and `lab.code` is a LOINC code. With a
drug, a lab result only counts if it is from a later day than the first start of that drug.

## Check it

| Command | What it shows |
|---|---|
| `.venv\Scripts\python demo.py` | The research answer and some refused queries |
| `.venv\Scripts\python break_it.py` | Bad input, including what gets through. Made-up data |
| `.venv\Scripts\python check_privacy.py --data data\coherent-clinical-data-csv` | No real names, IDs or addresses in the outputs |
| `.venv\Scripts\python -m pytest` | All tests. Made-up data, no download needed |

To try a second folder with the same columns, different patients and unlisted drug codes:

```powershell
.venv\Scripts\python -m tests.make_second_folder data\second
```

```powershell
.venv\Scripts\python run.py --data data\second --out out_second
```

## Files

| File | What it does |
|---|---|
| `run.py` | Runs the steps below in order |
| `pipeline/load.py` | Reads the CSVs as text and logs lines it cannot read |
| `pipeline/clean.py` | Cleaning rules: blanks, unknown patients, dates, repeats, drugs, units |
| `pipeline/privacy.py` | Made-up IDs, date shift, and saves only safe columns |
| `pipeline/report.py` | Checks row counts, writes the report and row log |
| `rules/drug_names.csv` | Drug code to generic name |
| `rules/units.csv` | Unit conversions and possible ranges |
| `api/queries.py` | Builds the count query and decides when to refuse |
| `api/app.py` | The API and its input checks |
| `answer.py`, `answer_sql.py`, `answer_pandas.py` | The research question two ways |
| `demo.py`, `break_it.py`, `check_privacy.py` | The checks above |
| `tests/` | Made-up data and tests |

More: [DESIGN.md](DESIGN.md) (one page), [RULES.md](RULES.md) (every cleaning rule),
[PRIVACY.md](PRIVACY.md) (every column), [AI_LOG.md](AI_LOG.md).

Data: Coherent Data Set, MITRE, CC BY 4.0. It is not included here.
