"""Privacy rules, checked on small made-up data."""
import duckdb
import pytest

import check_privacy
import run
from check_privacy import check_shift, leaks_in, real_values, search_outputs
from tests.make_data import make_rows, write

EXTRA = {"conditions": "ENCOUNTER", "medications": "ENCOUNTER", "observations": "ENCOUNTER"}


def make_source(folder):
    """Made-up data that also has encounter and payer IDs."""
    data = write(folder, make_rows())
    for name, column in [*EXTRA.items(), ("medications", "PAYER")]:
        path = data / f"{name}.csv"
        lines = path.read_text(encoding="utf-8").splitlines()
        # Like the real files, one payer covers many prescriptions.
        number = (lambda i: 0) if column == "PAYER" else (lambda i: i)
        lines = [f"{lines[0]},{column}"] + [f"{line},{column.lower()}-secret-{number(i)}"
                                            for i, line in enumerate(lines[1:])]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    # The real files have a few patients who share an SSN.
    path = data / "patients.csv"
    path.write_text(path.read_text(encoding="utf-8").replace("999-00-0001", "999-00-0000"), encoding="utf-8")
    return data


def built(tmp_path, name="out"):
    data = make_source(tmp_path / "data")
    run.run_pipeline(data, tmp_path / name)
    return data, tmp_path / name


def column(out, sql):
    with duckdb.connect(str(out / "clinical.duckdb"), read_only=True) as db:
        return [row[0] for row in db.execute(sql).fetchall()]


def test_no_real_name_id_or_address_in_any_output(tmp_path):
    data, out = built(tmp_path)
    results = search_outputs(data, out)
    assert {what.split(":")[0] for what, _ in results} == {"clinical.duckdb", "report.md", "row_log.csv"}
    assert [result for result in results if result[1]] == []


def test_the_search_does_find_a_planted_identifier(tmp_path):
    data, out = built(tmp_path)
    (out / "notes.txt").write_text("Firstname3 lives at 3 Invented Street, SSN 999-00-0003", encoding="utf-8")
    assert dict(search_outputs(data, out))["notes.txt"] == 3


def test_every_id_is_replaced(tmp_path):
    _, out = built(tmp_path)
    for letter, different, sql in [
            ("P", 40, "select person_id from patients"), ("S", 39, "select ssn_id from patients"),
            ("D", 40, "select drivers_id from patients"), ("T", 40, "select passport_id from patients"),
            ("V", 40, "select visit_id from observations"), ("Y", 1, "select payer_id from medications")]:
        values = column(out, sql)
        assert len(values) == 40 and len(set(values)) == different
        assert all(v.startswith(letter) and len(v) == 17 for v in values)


def test_same_key_gives_same_ids_and_another_key_does_not(tmp_path, monkeypatch):
    sql = "select person_id from patients order by 1"
    first = column(built(tmp_path, "a")[1], sql)
    again = column(built(tmp_path, "b")[1], sql)
    monkeypatch.setenv("DUMROO_KEY", "a-different-key-" * 3)
    other = column(built(tmp_path, "c")[1], sql)
    assert first == again
    assert not set(first) & set(other)


def test_key_is_required_and_never_saved(tmp_path, monkeypatch):
    _, out = built(tmp_path)
    assert all(b"test-only-key" not in path.read_bytes() for path in out.iterdir())
    monkeypatch.delenv("DUMROO_KEY")
    with pytest.raises(SystemExit, match="DUMROO_KEY"):
        run.run_pipeline(tmp_path / "data", tmp_path / "none")
    assert not (tmp_path / "none").exists()


def test_shifting_keeps_ages_date_order_and_the_answer(tmp_path):
    data, out = built(tmp_path)
    same_timeline, answers, moved = check_shift(data, out)
    assert same_timeline
    assert answers == [25, 25]
    assert moved[1] == 40


def test_an_error_message_never_shows_data(tmp_path, monkeypatch, capsys):
    def broken(db):
        raise ValueError("bad value near Firstname3 999-00-0003")

    monkeypatch.setattr(run, "clean", broken)
    data = write(tmp_path / "data", make_rows())
    with pytest.raises(SystemExit) as stopped:
        run.main(["--data", str(data), "--out", str(tmp_path / "out")])
    shown = str(stopped.value) + "".join(capsys.readouterr())
    assert "ValueError" in shown
    assert stopped.value.__suppress_context__
    words, addresses = real_values(data)
    assert leaks_in(shown, words, addresses) == 0


def test_check_privacy_explains_a_different_key(tmp_path, monkeypatch):
    data, out = built(tmp_path)
    monkeypatch.setenv("DUMROO_KEY", "another-made-up-key-of-32-characters-or-more")
    monkeypatch.setattr("sys.argv", ["check_privacy.py", "--data", str(data), "--out", str(out)])
    with pytest.raises(SystemExit, match="different DUMROO_KEY"):
        check_privacy.main()
