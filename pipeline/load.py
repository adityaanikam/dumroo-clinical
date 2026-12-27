"""Read the four CSV files into temporary tables, everything as text."""
from pathlib import Path

COLUMNS = {
    "patients": ["Id", "BIRTHDATE", "DEATHDATE", "SSN", "DRIVERS", "PASSPORT", "FIRST", "LAST",
                 "MAIDEN", "ADDRESS", "GENDER", "RACE", "ETHNICITY"],
    "conditions": ["START", "STOP", "PATIENT", "CODE", "DESCRIPTION"],
    "medications": ["START", "STOP", "PATIENT", "CODE", "DESCRIPTION"],
    "observations": ["DATE", "PATIENT", "CODE", "DESCRIPTION", "VALUE", "UNITS", "TYPE"],
}


def load(db, folder):
    """Creates raw_<name> tables. Each row gets `line`, its line number in the file."""
    folder = Path(folder)
    db.execute("create table row_log (file varchar, line bigint, action varchar, reason varchar)")

    for name, needed in COLUMNS.items():
        path = folder / f"{name}.csv"
        if not path.is_file():
            raise SystemExit(f"Missing file: {path}")

        # Lines that cannot be parsed go into reject tables instead of stopping the run.
        db.execute(f"""
            create or replace temp table parsed as
            select * from read_csv(?, header=true, all_varchar=true, delim=',', quote='"',
                                   escape='"', strict_mode=true, store_rejects=true,
                                   rejects_table='bad_lines', rejects_scan='bad_scans')
        """, [str(path)])

        found = {row[0] for row in db.execute("describe parsed").fetchall()}
        missing = [column for column in needed if column not in found]
        if missing:
            raise SystemExit(f"{name}.csv is missing columns: {', '.join(missing)}")

        db.execute("create or replace temp table bad as select distinct line from bad_lines")
        db.execute(f"""
            insert into row_log
            select '{name}', line, 'removed', 'line could not be read as CSV' from bad
        """)

        # Line 1 is the header. Unreadable lines were skipped, so count them back in.
        db.execute(f"create table raw_{name} as select rowid + 2 as line, * from parsed")
        for (bad_line,) in db.execute("select line from bad order by line").fetchall():
            db.execute(f"update raw_{name} set line = line + 1 where line >= ?", [bad_line])

        db.execute("drop table if exists bad_lines")
        db.execute("drop table if exists bad_scans")
