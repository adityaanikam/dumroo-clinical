"""The count API, checked on small made-up data."""
import pytest
from fastapi.testclient import TestClient

from api.app import app
from run import run_pipeline
from tests.make_data import DIABETES, HBA1C, make_rows, patient_id, write

OTHER = "111111"


@pytest.fixture
def ask(tmp_path, monkeypatch):
    """Builds a database where the first `with_other` of 40 patients have a second diagnosis."""

    def build(with_other=20):
        rows = make_rows(patients=40, with_high_hba1c=25)
        rows["conditions"] += [["2012-01-01", "", patient_id(n), OTHER, "Other"] for n in range(with_other)]
        # Every row twice with a different date: patients must still be counted once.
        rows["conditions"] += [["2013-01-01", *row[1:]] for row in rows["conditions"]]
        run_pipeline(write(tmp_path / "data", rows), tmp_path / "out")
        monkeypatch.setenv("DUMROO_DB", str(tmp_path / "out" / "clinical.duckdb"))
        client = TestClient(app)
        return lambda body: client.post("/count", json=body)

    return build


@pytest.mark.parametrize("body, patients", [
    ({"diagnosis": OTHER}, 20),
    ({"drug": "metformin"}, 40),
    ({"drug": "Metformin"}, 40),
    ({"lab": {"code": HBA1C, "op": ">", "value": 5.7}}, 25),
    ({"diagnosis": DIABETES, "drug": "metformin"}, 40),
    ({"diagnosis": DIABETES, "drug": "metformin", "min_age": 18,
      "lab": {"code": HBA1C, "op": ">", "value": 5.7}}, 25),
])
def test_counts_each_patient_once_and_returns_only_a_number(ask, body, patients):
    reply = ask()(body)
    assert reply.status_code == 200
    assert reply.json() == {"patients": patients}


def test_zero_and_nine_get_the_same_refusal_and_ten_is_answered(ask):
    nine = ask(with_other=9)({"diagnosis": OTHER})
    nobody = ask(with_other=9)({"diagnosis": "999999"})
    assert nine.status_code == nobody.status_code == 403
    assert nine.content == nobody.content
    assert "9" not in nine.text
    assert ask(with_other=10)({"diagnosis": OTHER}).json() == {"patients": 10}


@pytest.mark.parametrize("body", [
    {},
    {"diagnosis": "x' or '1'='1"},
    {"drug": "metformin'; drop table patients; --"},
    {"drug": "a" * 101},
    {"lab": {"code": "4548-4 or 1=1", "op": ">", "value": 5}},
    {"lab": {"code": HBA1C, "op": "; drop", "value": 5}},
    {"lab": {"code": HBA1C, "op": ">", "value": "high"}},
    {"drug": "metformin", "min_age": -1},
    {"min_age": 18, "diagnosis": DIABETES},
    {"diagnosis": DIABETES, "group_by": "person_id"},
])
def test_bad_input_is_rejected(ask, body):
    assert ask()(body).status_code == 422


def test_there_is_no_way_to_list_records(ask):
    ask()
    client = TestClient(app)
    assert client.get("/patients").status_code == 404
    assert client.get("/count").status_code == 405
