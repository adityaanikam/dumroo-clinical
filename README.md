# Mini clinical data platform

Turns four raw CSV files (patients, conditions, medications, observations) into a cleaned,
de-identified DuckDB database, and answers "how many patients" questions about it.

## Setup

Needs Python 3.13. In PowerShell, from this folder:

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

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
| `secret.key` | Key for the made-up IDs and date shifts. **Never share it** |

Use `--out` for another output folder. Set `DUMROO_KEY` to supply your own key.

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
| `demo.py` | The research question and some attacks |
| `tests/` | Invented data and the bad input tests |

Data: Coherent Data Set, MITRE, CC BY 4.0. It is not included here.
