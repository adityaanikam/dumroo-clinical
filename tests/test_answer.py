"""Edge cases of the research question. Every case is checked with both methods."""
import answer_pandas
import answer_sql
from run import run_pipeline
from tests.make_data import DIABETES, HEADERS, METFORMIN, hba1c, patient_id, write

START = "2018-05-20"


def patient(number, birth="1970-01-01", starts=(START,), diagnosed="2010-01-01",
            results=(("2019-01-01", 7.0),)):
    """The rows for one made-up patient who, by default, counts towards the answer."""
    who = patient_id(number)
    return {
        "patients": [[who, birth, "", f"999-00-{number:04d}", "", "", f"Firstname{number}",
                      f"Lastname{number}", "", f"{number} Invented Street", "F", "white", "nonhispanic"]],
        "conditions": [[diagnosed, "", who, DIABETES, "Diabetes"]],
        "medications": [[f"{day}T23:30:00Z" if day else "", "", who, *METFORMIN] for day in starts],
        "observations": [hba1c(number, day, value) for day, value in results],
    }


def both(tmp_path, *patients, repeat=False):
    """Runs both methods, checks that they agree and returns the step counts."""
    rows = {name: [row for p in patients for row in p[name]] for name in HEADERS}
    if repeat:
        for name in ["conditions", "medications", "observations"]:
            rows[name] += rows[name]
    data = write(tmp_path / "data", rows)
    run_pipeline(data, tmp_path / "out")
    from_sql = answer_sql.funnel(tmp_path / "out" / "clinical.duckdb")
    assert from_sql == answer_pandas.funnel(data)
    return from_sql


def test_18th_birthday_on_the_start_date_counts(tmp_path):
    steps = both(tmp_path, patient(1, birth="2000-05-20"), patient(2, birth="2000-05-21"))
    assert steps == [2, 2, 1, 1, 1, 1]  # the second is one day short of 18


def test_hba1c_on_the_same_day_does_not_count(tmp_path):
    steps = both(tmp_path, patient(1, results=[(START, 9.0)]), patient(2, results=[("2018-05-21", 9.0)]))
    assert steps == [2, 2, 2, 2, 1, 1]


def test_hba1c_of_exactly_5_7_does_not_count(tmp_path):
    steps = both(tmp_path, patient(1, results=[("2019-01-01", 5.7)]),
                 patient(2, results=[("2019-01-01", 5.71)]))
    assert steps == [2, 2, 2, 2, 2, 1]


def test_diagnosis_after_metformin_counts(tmp_path):
    assert both(tmp_path, patient(1, diagnosed="2020-12-31")) == [1, 1, 1, 1, 1, 1]


def test_the_earliest_metformin_row_decides(tmp_path):
    # Listed latest first: the 2015 start makes the 2016 result count, and the age 14 then.
    later = patient(1, starts=["2019-06-01", "2015-01-01"], results=[("2016-01-01", 7.0)])
    child = patient(2, birth="2000-06-01", starts=["2019-06-01", "2015-01-01"])
    assert both(tmp_path, later, child) == [2, 2, 1, 1, 1, 1]


def test_repeated_rows_change_nothing(tmp_path):
    assert both(tmp_path, patient(1), patient(2), repeat=True) == [2, 2, 2, 2, 2, 2]


def test_blank_values_are_ignored(tmp_path):
    blank_start = patient(1, starts=["", START], results=[("2019-01-01", 7.0)])
    blank_result = patient(2, results=[("2019-01-01", "")])
    only_blank_start = patient(3, starts=[""])
    steps = both(tmp_path, blank_start, blank_result, only_blank_start)
    assert steps == [3, 2, 2, 2, 1, 1]


def test_born_on_29_february_the_two_methods_disagree(tmp_path):
    """The brief does not say when such a person turns 18 in a year with no 29 February.

    DuckDB says 28 February. The pandas script says 1 March. Kept visible on purpose.
    """
    rows = patient(1, birth="2000-02-29", starts=["2018-02-28"])
    data = write(tmp_path / "data", rows)
    run_pipeline(data, tmp_path / "out")
    assert answer_sql.funnel(tmp_path / "out" / "clinical.duckdb")[-1] == 1
    assert answer_pandas.funnel(data)[-1] == 0
