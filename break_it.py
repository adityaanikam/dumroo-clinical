"""Feeds the pipeline bad input and shows what happens. Made-up data only.

    python break_it.py

Each case is really run. The verdict is worked out from what was saved or answered:
  STOPPED      the bad input was removed or refused
  FIXED        it was saved, with the correct value
  GOT THROUGH  it was saved or answered when it should not have been
"""
import csv
import os
import secrets
import tempfile
import warnings
from pathlib import Path

warnings.filterwarnings("ignore", message=".*httpx.*")

import duckdb
from fastapi.testclient import TestClient

import run
from api.app import app
from tests.make_data import DIABETES, HBA1C, hba1c, make_rows, patient_id, write

MARK = "2012-03-04"  # the date every bad lab result carries, so it can be found again
verdicts = []


def pipeline(rows, folder, change=None):
    """Writes the data, runs the pipeline and returns (output folder, stop message)."""
    data = write(folder / "data", rows)
    if change:
        change(data)
    out = folder / "out"
    try:
        run.run_pipeline(data, out, shift=False)
    except SystemExit as stop:
        return out, str(stop)
    return out, None


def saved(out, sql):
    with duckdb.connect(str(out / "clinical.duckdb"), read_only=True) as db:
        return db.execute(sql).fetchall()


def reasons(out, file, line):
    with open(out / "row_log.csv", encoding="utf-8") as log:
        return [f"{r['action']}: {r['reason']}" for r in csv.DictReader(log)
                if r["file"] == file and r["line"] == str(line)]


def show(title, sent, did, reason, verdict):
    verdicts.append((verdict, title))
    print(f"\n[{verdict}] {title}\n  went in : {sent}\n  did     : {did}\n  reason  : {reason}")


def bad_row(folder, title, file, row, truth=None, extra=()):
    """Adds one bad row. `truth` is what should be saved; None means nothing should be."""
    rows = make_rows()
    rows[file] += list(extra)
    rows[file].append(row)
    line = len(rows[file]) + 1  # line 1 is the header
    out, _ = pipeline(rows, folder)

    if file == "observations":
        found = saved(out, f"select round(value_num, 1), unit from observations "
                           f"where cast(date as varchar) = '{row[0][:10]}' and code = '{row[2]}'")
    else:
        found = saved(out, f"select code from {file} where cast(start_date as varchar) = '{row[0][:10]}'")
    if not found:
        verdict, did = "STOPPED", "the row was not saved"
    else:
        verdict = "FIXED" if found[0] == truth else "GOT THROUGH"
        did = f"saved as {' '.join(str(v) for v in found[0])}"
    show(title, ", ".join(map(str, row)), did, "; ".join(reasons(out, file, line)) or "nothing recorded", verdict)


def lab_cases(temp):
    print("\n=== 1. Lab results in the wrong unit")
    bad_row(temp(), "HbA1c in a unit we do not know", "observations", hba1c(0, MARK, 130, "mg/dL"))
    bad_row(temp(), "HbA1c 48 mmol/mol (correct answer: 6.5 %)", "observations",
            hba1c(0, MARK, 48, "mmol/mol"), truth=(6.5, "%"))
    bad_row(temp(), "HbA1c 48 wrongly labelled %", "observations", hba1c(0, MARK, 48))
    bad_row(temp(), "HbA1c 6.0 % wrongly labelled mmol/mol", "observations", hba1c(0, MARK, 6.0, "mmol/mol"))

    def weight(number, date, value):
        return [f"{date}T08:00:00Z", patient_id(number), "29463-7", "Body Weight", str(value), "kg", "numeric"]

    bad_row(temp(), "Body weight in pounds labelled kg", "observations", weight(0, MARK, 180),
            extra=[weight(n, "2011-01-01", 70) for n in range(5)])


def date_cases(temp):
    print("\n=== 2. Impossible dates")
    for title, date in [("30 February", "2012-02-30"), ("A date in the future", "2999-01-01"),
                        ("A date before birth", "1950-01-01")]:
        bad_row(temp(), title, "observations", hba1c(0, date, 7.0))

    rows = make_rows()
    rows["patients"][0][2] = "2011-12-31"  # patient 0 has died
    rows["observations"].append(hba1c(0, MARK, 7.0))
    out, _ = pipeline(rows, temp())
    found = saved(out, f"select count(*) from observations where date = '{MARK}'")[0][0]
    show("A lab result dated after the patient died", f"died 2011-12-31, result dated {MARK}",
         "saved" if found else "not saved", "; ".join(reasons(out, "observations", len(rows["observations"]) + 1)),
         "GOT THROUGH" if found else "STOPPED")


def patient_cases(temp):
    print("\n=== 3. Records for an unknown patient")
    bad_row(temp(), "Lab result", "observations", hba1c(999, MARK, 7.0))
    bad_row(temp(), "Diagnosis", "conditions", [MARK, "", patient_id(999), DIABETES, "Diabetes"])


def query_cases(temp):
    print("\n=== 4. Queries built to single out one patient")
    rows = make_rows(patients=40, with_high_hba1c=25)
    rows["observations"][30] = hba1c(30, "2011-06-15", 6.0)  # one patient has exactly 6.0
    rows["observations"][31] = hba1c(31, "2011-06-15", 9.0)  # one patient has the only 9.0
    out, _ = pipeline(rows, temp())
    os.environ["DUMROO_DB"] = str(out / "clinical.duckdb")
    client = TestClient(app)

    def lab(op, value):
        return {"diagnosis": DIABETES, "lab": {"code": HBA1C, "op": op, "value": value}}

    def ask(body):
        reply = client.post("/count", json=body)
        return reply.status_code, reply.json()

    status, answer = ask(lab(">", 8.0))
    show("Only one patient matches", lab(">", 8.0), f"{status} {answer}", "fewer than 10 patients",
         "STOPPED" if status == 403 else "GOT THROUGH")

    wider, narrower = ask(lab(">", 6.0)), ask(lab(">=", 6.0))
    both = wider[0] == narrower[0] == 200
    difference = narrower[1]["patients"] - wider[1]["patients"] if both else None
    show("Two allowed thresholds, subtracted", "HbA1c > 6.0, then >= 6.0",
         f"{wider[1]} and {narrower[1]}" + (f", so exactly {difference} patient has 6.0" if both else ""),
         "nothing: our check removes whole filters, it does not compare thresholds",
         "GOT THROUGH" if both else "STOPPED")


def file_cases(temp):
    print("\n=== 5. A missing column or an empty file")
    header = "START,STOP,PATIENT,CODE,DESCRIPTION\n"
    for title, text in [("conditions.csv without its CODE column", "START,STOP,PATIENT,DESCRIPTION\n"
                         f"2010-01-01,,{patient_id(1)},Diabetes\n"),
                        ("conditions.csv with no bytes at all", ""),
                        ("conditions.csv with a header and no rows", header)]:
        folder = temp()
        out, stop = pipeline(make_rows(), folder,
                             lambda data: (data / "conditions.csv").write_text(text, encoding="utf-8"))
        stopped = stop and not (out / "clinical.duckdb").exists()
        show(title, repr(text[:60]), "the run stopped and saved nothing" if stopped else "the run finished",
             stop or "nothing", "STOPPED" if stopped else "GOT THROUGH")


def main():
    os.environ["DUMROO_KEY"] = secrets.token_hex(32)  # throwaway key for made-up data
    with tempfile.TemporaryDirectory() as root:
        def temp():
            return Path(tempfile.mkdtemp(dir=root))

        for cases in [lab_cases, date_cases, patient_cases, query_cases, file_cases]:
            cases(temp)

    print("\n=== Summary")
    for verdict in ["STOPPED", "FIXED", "GOT THROUGH"]:
        titles = [title for v, title in verdicts if v == verdict]
        print(f"{verdict}: {len(titles)}")
        if verdict == "GOT THROUGH":
            for title in titles:
                print(f"  - {title}")


if __name__ == "__main__":
    main()
