"""Made-up patient IDs, date shifting, and writing the safe tables.

Only the columns selected in save() reach the disk. Names, addresses, ID numbers,
birth dates, places and encounter IDs are never copied.
"""
import hashlib
import hmac
import os
import re
import secrets
from pathlib import Path

MAX_SHIFT_DAYS = 365
# Ages above this are all reported as this, because very old patients are rare.
MAX_AGE = 90


def secret_key(out):
    """From the DUMROO_KEY variable, or a random key kept next to the results."""
    if os.environ.get("DUMROO_KEY"):
        return os.environ["DUMROO_KEY"].encode()
    path = Path(out) / "secret.key"
    if not path.exists():
        path.write_text(secrets.token_hex(32), encoding="utf-8")
    return path.read_text(encoding="utf-8").strip().encode()


def keyed_number(key, text):
    """Same key and text always give the same number. Without the key it cannot be redone."""
    return int(hmac.new(key, text.encode(), hashlib.sha256).hexdigest()[:16], 16)


def make_ids(db, key, shift):
    db.execute("create table ids (id varchar, person_id varchar, shift_days integer)")
    rows = []
    for (patient_id,) in db.execute("select id from patients_work").fetchall():
        person_id = f"P{keyed_number(key, 'id:' + patient_id):016x}"
        # Always 1 to 365 days into the past, so no date ends up in the future.
        days = -(1 + keyed_number(key, "shift:" + patient_id) % MAX_SHIFT_DAYS) if shift else 0
        rows.append((patient_id, person_id, days))
    db.executemany("insert into ids values (?, ?, ?)", rows)


def words(text):
    return set(re.split(r"[^0-9a-z-]+", text.lower()))


def scrub_free_text(db):
    """Blanks any text field that contains a name, ID number or address from patients.csv."""
    identifiers = db.execute("""
        select Id, SSN, DRIVERS, PASSPORT, FIRST, LAST, MAIDEN from raw_patients
    """).fetchall()
    single_words = {value.lower() for row in identifiers for value in row if value and len(value) > 2}
    addresses = {row[0].lower() for row in db.execute(
        "select ADDRESS from raw_patients where ADDRESS is not null").fetchall()}

    def unsafe(text):
        return bool(words(text) & single_words) or any(address in text.lower() for address in addresses)

    fields = [("conditions", "code"), ("medications", "code"), ("observations", "code"),
              ("conditions", "description"), ("medications", "description"),
              ("medications", "generic_name"), ("observations", "description"),
              ("observations", "value_text"), ("observations", "unit"),
              ("patients", "gender"), ("patients", "race"), ("patients", "ethnicity")]
    db.execute("create table unsafe_text (text varchar)")
    for name, column in fields:
        table = f"{name}_work"
        found = db.execute(f"select distinct {column} from {table} where {column} is not null").fetchall()
        bad = [row for row in found if unsafe(row[0])]
        if not bad:
            continue
        db.execute("delete from unsafe_text")
        db.executemany("insert into unsafe_text values (?)", bad)
        matches = f"{column} in (select text from unsafe_text)"
        db.execute(f"""insert into row_log select '{name}', line, 'changed',
                       'identifying text blanked in {column}' from {table} where {matches}""")
        db.execute(f"update {table} set {column} = null where {matches}")


def age_on(date_column):
    """Completed years on that date, worked out before any shifting."""
    return f"least(date_sub('year', p.birth_date, {date_column}), {MAX_AGE})"


def save(db, out):
    path = Path(out) / "clinical.duckdb"
    path.unlink(missing_ok=True)
    quoted = str(path).replace("'", "''")
    db.execute(f"attach '{quoted}' as safe")

    joined = "join patients_work p on p.id = t.patient join ids i on i.id = t.patient"
    db.execute("""create table safe.patients as
        select i.person_id, p.gender, p.race, p.ethnicity, p.death_date + i.shift_days as death_date
        from patients_work p join ids i using (id) order by i.person_id""")
    db.execute(f"""create table safe.conditions as
        select i.person_id, t.start_date + i.shift_days as start_date,
               t.stop_date + i.shift_days as stop_date, t.code, t.description,
               {age_on('t.start_date')} as age_at_start
        from conditions_work t {joined} order by i.person_id, start_date""")
    db.execute(f"""create table safe.medications as
        select i.person_id, t.start_date + i.shift_days as start_date,
               t.stop_date + i.shift_days as stop_date, t.code, t.generic_name,
               {age_on('t.start_date')} as age_at_start
        from medications_work t {joined} order by i.person_id, start_date""")
    db.execute(f"""create table safe.observations as
        select i.person_id, t.start_date + i.shift_days as date, t.code, t.description,
               t.value_num, t.value_text, t.unit, {age_on('t.start_date')} as age_at_date
        from observations_work t {joined} order by i.person_id, date""")
    db.execute("detach safe")


def protect(db, out, shift=True):
    make_ids(db, secret_key(out), shift)
    scrub_free_text(db)
    save(db, out)
