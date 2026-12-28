"""Searches every output for real identifiers, and checks the date shift.

    python check_privacy.py --data <source folder> --out out

It prints counts only, never the identifiers themselves.
"""
import argparse
import re
import tempfile
from pathlib import Path

import duckdb

from api.queries import safe_count
from demo import QUESTION
from run import run_pipeline

PATIENT_FIELDS = ["Id", "SSN", "DRIVERS", "PASSPORT", "FIRST", "LAST", "MAIDEN"]


def read(data, name):
    path = str(Path(data) / f"{name}.csv").replace("\\", "/").replace("'", "''")
    return f"read_csv('{path}', header=true, all_varchar=true)"


def real_values(data):
    """Returns (single-word names and IDs, street addresses) from the source files."""
    db = duckdb.connect()
    values = set()
    for field in PATIENT_FIELDS:
        values |= {r[0] for r in db.execute(f"select {field} from {read(data, 'patients')}").fetchall() if r[0]}
    for name, field in [("conditions", "ENCOUNTER"), ("medications", "ENCOUNTER"),
                        ("medications", "PAYER"), ("observations", "ENCOUNTER")]:
        columns = [r[0] for r in db.execute(f"describe select * from {read(data, name)}").fetchall()]
        if field in columns:
            values |= {r[0] for r in db.execute(f"select distinct {field} from {read(data, name)}").fetchall() if r[0]}
    addresses = {r[0].lower() for r in db.execute(f"select ADDRESS from {read(data, 'patients')}").fetchall() if r[0]}
    return {v.lower() for v in values if len(v) > 2}, addresses


def leaks_in(text, words, addresses):
    """How many different real identifiers appear in this text."""
    text = text.lower()
    found = set(re.split(r"[^0-9a-z-]+", text)) & words
    found |= {address for address in addresses if address in text}
    return len(found)


def search_outputs(data, out):
    """Returns a list of (what was searched, number of identifiers found)."""
    words, addresses = real_values(data)
    results = []
    for path in sorted(Path(out).iterdir()):
        if path.suffix == ".duckdb":
            with duckdb.connect(str(path), read_only=True) as db:
                for (table,) in db.execute("show tables").fetchall():
                    for column, kind, *_ in db.execute(f"describe {table}").fetchall():
                        values = db.execute(f"select distinct {column}::varchar from {table}").fetchall()
                        text = "\n".join(v for (v,) in values if v)
                        results.append((f"{path.name}: {table}.{column}", leaks_in(text, words, addresses)))
            # Also the raw bytes, for anything left behind outside the tables.
            content = path.read_bytes().decode("latin-1").lower()
            shapes = re.findall(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|\d{3}-\d{2}-\d{4}", content)
            results.append((f"{path.name}: raw bytes (ID and SSN shapes)", len(set(shapes) & words)))
        else:
            text = path.read_text(encoding="utf-8", errors="replace")
            results.append((path.name, leaks_in(text, words, addresses)))
    return results


def timeline(path):
    """Every dated fact, with dates counted from the patient's first event."""
    with duckdb.connect(str(path), read_only=True) as db:
        return sorted(db.execute("""
            with events as (
                select person_id, 'condition start' what, code, start_date d, age_at_start age from conditions
                union all select person_id, 'condition stop', code, stop_date, age_at_start from conditions
                union all select person_id, 'drug start', code, start_date, age_at_start from medications
                union all select person_id, 'drug stop', code, stop_date, age_at_start from medications
                union all select person_id, 'result', code, date, age_at_date from observations
                union all select person_id, 'death', '', death_date, null from patients)
            select person_id, what, code, d - min(d) over (partition by person_id), age from events
            where d is not null""").fetchall(), key=str)


def check_shift(data, out):
    with tempfile.TemporaryDirectory() as folder:
        run_pipeline(data, folder, shift=False)
        real, shifted = Path(folder) / "clinical.duckdb", Path(out) / "clinical.duckdb"
        same_timeline = timeline(real) == timeline(shifted)
        answers, moved = [], None
        for path in (real, shifted):
            with duckdb.connect(str(path), read_only=True) as db:
                answers.append(safe_count(db, QUESTION))
        with duckdb.connect(str(shifted), read_only=True) as db:
            db.execute(f"attach '{str(real).replace(chr(39), chr(39) * 2)}' as real (read_only)")
            moved = db.execute("""
                select count(*), count(*) filter (where a.d <> b.d), min(b.d - a.d), max(b.d - a.d) from
                (select person_id, min(date) d from observations group by 1) a
                join (select person_id, min(date) d from real.observations group by 1) b using (person_id)
            """).fetchone()
    return same_timeline, answers, moved


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True)
    parser.add_argument("--out", default="out")
    args = parser.parse_args()

    words, addresses = real_values(args.data)
    print(f"Searching for {len(words)} real names and IDs and {len(addresses)} addresses\n")
    source = (Path(args.data) / "patients.csv").read_text(encoding="utf-8")
    print(f"Control: the same search on the source patients.csv finds {leaks_in(source, words, addresses)}\n")

    results = search_outputs(args.data, args.out)
    for what, found in results:
        print(f"  {found:>3}  {what}")
    total = sum(found for _, found in results)
    print(f"\nIdentifiers found in outputs: {total}")

    same, answers, moved = check_shift(args.data, args.out)
    if not moved[0]:
        raise SystemExit(f"Cannot compare dates: the patient IDs in {args.out} were made with a different "
                         "DUMROO_KEY. Run run.py again with this key, then this check.")
    print(f"\nPatients with results: {moved[0]}, of which moved: {moved[1]} "
          f"(by {-moved[3]} to {-moved[2]} days earlier)")
    print(f"Ages and gaps between dates identical with and without shifting: {same}")
    print(f"Research answer without shifting: {answers[0]}, with shifting: {answers[1]}")
    if total or not same or answers[0] != answers[1]:
        raise SystemExit("FAILED")
    print("PASSED")


if __name__ == "__main__":
    main()
