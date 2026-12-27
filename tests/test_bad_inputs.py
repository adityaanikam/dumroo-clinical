"""Each test feeds the pipeline or the API something bad and checks the response."""
import duckdb
import pytest
from fastapi.testclient import TestClient

from api.app import app
from run import run_pipeline
from tests.make_data import DIABETES, HBA1C, HEADERS, METFORMIN, hba1c, make_rows, patient_id, write

QUESTION = {"diagnosis": DIABETES, "drug": "metformin", "min_age": 18,
            "lab": {"code": HBA1C, "op": ">", "value": 5.7}}


def run(tmp_path, rows):
    out = tmp_path / "out"
    run_pipeline(write(tmp_path / "data", rows), out)
    return out


def query(out, sql):
    with duckdb.connect(str(out / "clinical.duckdb"), read_only=True) as db:
        return db.execute(sql).fetchall()


def reasons(out):
    text = (out / "row_log.csv").read_text(encoding="utf-8")
    return [line.split(",", 3)[3] for line in text.splitlines()[1:]]


def ask(out, monkeypatch, body):
    monkeypatch.setenv("DUMROO_DB", str(out / "clinical.duckdb"))
    return TestClient(app).post("/count", json=body)


# Units

def test_hba1c_in_another_unit_is_converted(tmp_path):
    rows = make_rows()
    rows["observations"].append(hba1c(0, "2012-01-01", 48, "mmol/mol"))
    out = run(tmp_path, rows)
    assert query(out, "select count(*) from observations where round(value_num, 1) = 6.5 and unit = '%'") == [(1,)]


@pytest.mark.parametrize("value, unit, reason", [
    (130, "mg/dL", "unknown unit for this test"),
    (48, "%", "value outside the possible range"),
    ("high", "%", "value is not a number"),
])
def test_bad_lab_result_is_removed(tmp_path, value, unit, reason):
    rows = make_rows()
    rows["observations"].append(hba1c(0, "2012-01-01", value, unit))
    out = run(tmp_path, rows)
    assert reason in reasons(out)
    assert query(out, "select count(*) from observations") == [(40,)]


# Dates, patients, rows

@pytest.mark.parametrize("date, reason", [
    ("2011-02-30", "date is not a real date"),
    ("2999-01-01", "date is in the future"),
    ("1950-01-01", "date is before birth"),
])
def test_impossible_date_is_removed(tmp_path, date, reason):
    rows = make_rows()
    rows["observations"].append(hba1c(0, date, 7.0))
    assert reason in reasons(run(tmp_path, rows))


def test_record_for_unknown_patient_is_removed(tmp_path):
    rows = make_rows()
    rows["observations"].append(hba1c(999, "2012-01-01", 7.0))
    assert "unknown patient" in reasons(run(tmp_path, rows))


def test_repeated_row_is_counted_once(tmp_path):
    rows = make_rows()
    rows["observations"].append(rows["observations"][0])
    out = run(tmp_path, rows)
    assert reasons(out).count("repeated row") == 1


def test_broken_line_is_logged_and_the_run_continues(tmp_path):
    rows = make_rows()
    rows["conditions"].insert(0, ["2010-01-01", "too", "many", "fields", "in", "this", "line"])
    out = run(tmp_path, rows)
    log = (out / "row_log.csv").read_text(encoding="utf-8")
    assert "conditions,2,removed,line could not be read as CSV" in log
    assert query(out, "select count(*) from conditions") == [(40,)]


def test_missing_column_stops_with_a_clear_message(tmp_path):
    data = write(tmp_path / "data", make_rows())
    (data / "conditions.csv").write_text("START,PATIENT\n2010-01-01,x\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="missing columns: STOP, CODE, DESCRIPTION"):
        run_pipeline(data, tmp_path / "out")


# Privacy

def test_no_identifier_reaches_any_output(tmp_path):
    rows = make_rows()
    note = ["2012-01-01T08:00:00Z", patient_id(3), "99999-9", "Note", "call Firstname3 Lastname3", "", "text"]
    rows["observations"].append(note)
    rows["conditions"].append(["2012-01-01", "", patient_id(4), "1", "Seen at 4 Invented Street"])
    out = run(tmp_path, rows)

    everything = str([query(out, f"select * from {table}") for table in HEADERS])
    everything += (out / "report.md").read_text(encoding="utf-8")
    everything += (out / "row_log.csv").read_text(encoding="utf-8")
    for secret in ["test-patient", "Firstname", "Lastname", "Invented Street", "999-00-", "1970-05-20"]:
        assert secret not in everything


def test_dates_move_but_the_answer_does_not(tmp_path, monkeypatch):
    data = write(tmp_path / "data", make_rows())
    answers, days = [], []
    for name, shift in [("shifted", True), ("real", False)]:
        run_pipeline(data, tmp_path / name, shift=shift)
        answers.append(ask(tmp_path / name, monkeypatch, QUESTION).json())
        days.append(query(tmp_path / name, "select min(date) from observations"))
    assert answers == [{"patients": 25}, {"patients": 25}]
    assert days[0] != days[1]


def test_hba1c_on_the_first_metformin_day_does_not_count(tmp_path, monkeypatch):
    rows = make_rows(patients=40, with_high_hba1c=25)
    # A high result later the same day, for the 15 patients who have no other high result.
    # (With only one such patient the query would be refused, see the guard tests below.)
    rows["observations"] += [hba1c(number, "2010-03-01", 9.0) for number in range(25, 40)]
    out = run(tmp_path, rows)
    assert ask(out, monkeypatch, QUESTION).json() == {"patients": 25}


# Queries built to single someone out

@pytest.mark.parametrize("with_high_hba1c, why", [
    (1, "only one patient matches"),
    (35, "all but five match, so those five would be known"),
])
def test_small_group_is_refused(tmp_path, monkeypatch, with_high_hba1c, why):
    out = run(tmp_path, make_rows(patients=40, with_high_hba1c=with_high_hba1c))
    assert ask(out, monkeypatch, QUESTION).status_code == 403, why


def test_query_one_patient_away_from_a_wider_one_is_refused(tmp_path, monkeypatch):
    rows = make_rows(patients=60, with_high_hba1c=30)
    del rows["conditions"][0]  # one patient with a high result has no diabetes diagnosis
    out = run(tmp_path, rows)
    assert ask(out, monkeypatch, {"drug": "metformin", "lab": QUESTION["lab"]}).status_code == 200
    assert ask(out, monkeypatch, QUESTION).status_code == 403


def test_asking_for_a_patient_is_rejected_without_repeating_it(tmp_path, monkeypatch):
    out = run(tmp_path, make_rows())
    reply = ask(out, monkeypatch, {"diagnosis": DIABETES, "person_id": "P123456"})
    assert reply.status_code == 422
    assert "P123456" not in reply.text


def test_drug_name_is_found_for_a_code_not_in_the_list(tmp_path, monkeypatch):
    rows = make_rows()
    for row in rows["medications"]:
        row[3], row[4] = "000000", METFORMIN[1]
    out = run(tmp_path, rows)
    assert ask(out, monkeypatch, QUESTION).json() == {"patients": 25}
