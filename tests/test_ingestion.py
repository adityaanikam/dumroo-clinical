"""Loading and normalization, checked on small made-up data."""
import duckdb
import pytest

from pipeline.report import check_counts
from run import run_pipeline
from tests.make_data import make_rows, patient_id, write


def run(tmp_path, rows, shift=False):
    """Runs without date shifting by default, so dates can be compared with the input."""
    out = tmp_path / "out"
    report = run_pipeline(write(tmp_path / "data", rows), out, shift=shift)
    return out, report


def query(out, sql):
    with duckdb.connect(str(out / "clinical.duckdb"), read_only=True) as db:
        return db.execute(sql).fetchall()


def lab(code, value, unit, type="numeric", date="2012-01-01T08:00:00Z", patient=0):
    return [date, patient_id(patient), code, "test", str(value), unit, type]


def test_all_four_files_are_in_one_store(tmp_path):
    out, _ = run(tmp_path, make_rows())
    tables = {row[0] for row in query(out, "show tables")}
    assert tables == {"patients", "conditions", "medications", "observations"}


def test_calendar_date_is_kept_as_written(tmp_path):
    # 23:30 UTC is already the next day in India. The date must not move.
    out, _ = run(tmp_path, make_rows())
    assert query(out, "select distinct cast(start_date as varchar) from medications") == [("2010-03-01",)]


def test_drug_gets_its_generic_name(tmp_path):
    out, _ = run(tmp_path, make_rows())
    assert query(out, "select distinct generic_name from medications") == [("metformin",)]


@pytest.mark.parametrize("code, value, unit, stored, stored_unit", [
    ("2885-2", 68.0, "g/dL", 6.8, "g/dL"),    # label wrong, number is g/L
    ("2885-2", 7.0, "g/dL", 7.0, "g/dL"),     # already correct
    ("10834-0", 2.7, "g/L", 2.7, "g/dL"),     # label wrong, number is g/dL
    ("10834-0", 27.0, "g/L", 2.7, "g/dL"),    # a real g/L number
    ("1742-6", 30.0, "[iU]/L", 30.0, "U/L"),  # two spellings of one unit
])
def test_one_unit_per_lab_test(tmp_path, code, value, unit, stored, stored_unit):
    rows = make_rows()
    rows["observations"].append(lab(code, value, unit))
    out, _ = run(tmp_path, rows)
    found = query(out, f"select round(value_num, 2), unit from observations where code = '{code}'")
    assert found == [(stored, stored_unit)]


def test_the_word_null_is_not_a_unit(tmp_path):
    rows = make_rows()
    rows["observations"] += [lab("69453-9", "Stroke", "null", "text", patient=n) for n in range(12)]
    out, _ = run(tmp_path, rows)
    assert query(out, "select distinct unit from observations where code = '69453-9'") == [("",)]


def test_every_row_is_kept_or_logged(tmp_path):
    rows = make_rows()
    rows["observations"] += [
        rows["observations"][0],                                   # repeated
        lab("4548-4", 7, "%", patient=999),                        # unknown patient
        lab("4548-4", 7, "%", date="2011-13-01T00:00:00Z"),        # not a date
    ]
    rows["conditions"].append(["2010-01-01", "too", "many", "fields", "in", "this", "line"])
    out, report = run(tmp_path, rows)
    assert "| observations | 43 | 40 | 3 | yes |" in report
    assert "| conditions | 41 | 40 | 1 | yes |" in report

    log = (out / "row_log.csv").read_text(encoding="utf-8").splitlines()
    assert log[0] == "file,line,action,reason"
    # Line 1 is the header, so the first added row is line 42.
    assert "observations,42,removed,repeated row" in log
    assert "observations,43,removed,unknown patient" in log
    assert "observations,44,removed,date is not a real date" in log
    assert "conditions,42,removed,line could not be read as CSV" in log
    assert not any("test-patient" in line or "Firstname" in line for line in log)


def test_run_stops_if_rows_go_missing():
    db = duckdb.connect()
    db.execute("create table row_log (file varchar, line bigint, action varchar, reason varchar)")
    db.execute("create table patients_work (line bigint)")
    with pytest.raises(SystemExit, match="read 5 rows but kept 0 and removed 0"):
        check_counts(db, {"patients": 5})


def test_row_numbers_stay_right_after_an_empty_line(tmp_path):
    data = write(tmp_path / "data", make_rows())
    path = data / "observations.csv"
    lines = path.read_text(encoding="utf-8").split("\n")
    repeated = lines[1]
    # An empty line becomes line 3, and a repeat of the first row is added at the end.
    lines = lines[:2] + [""] + lines[2:-1] + [repeated, ""]
    path.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    out = tmp_path / "out"
    run_pipeline(data, out)
    log = (out / "row_log.csv").read_text(encoding="utf-8")
    assert f"observations,{len(lines) - 1},removed,repeated row" in log


@pytest.mark.parametrize("text", ["", "START,STOP,PATIENT,CODE,DESCRIPTION\n"])
def test_an_empty_file_stops_the_run(tmp_path, text):
    data = write(tmp_path / "data", make_rows())
    (data / "conditions.csv").write_text(text, encoding="utf-8")
    with pytest.raises(SystemExit, match="conditions.csv is empty"):
        run_pipeline(data, tmp_path / "out")


def test_a_failed_run_leaves_no_old_results(tmp_path):
    out, _ = run(tmp_path, make_rows())
    (tmp_path / "data" / "conditions.csv").unlink()
    with pytest.raises(SystemExit, match="Missing file"):
        run_pipeline(tmp_path / "data", out)
    assert not list(out.iterdir())


def test_unlisted_combination_drug_keeps_every_ingredient(tmp_path):
    rows = make_rows()
    for row in rows["medications"]:
        row[3], row[4] = "000000", "sitagliptin 50 MG / metformin hydrochloride 500 MG Oral Tablet"
    out, _ = run(tmp_path, rows)
    assert query(out, "select distinct generic_name from medications") == [("metformin / sitagliptin",)]
