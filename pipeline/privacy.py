"""Made-up IDs, date shifting, and writing the safe tables.

Only the columns selected in save() reach the disk. Every ID number is replaced with a
keyed hash (HMAC). Names, addresses, places and birth dates are never copied.
PRIVACY.md lists every source column and what happens to it.
"""
import hashlib
import hmac
import os
import re
from pathlib import Path

KEY_VARIABLE = "DUMROO_KEY"
MIN_KEY_LENGTH = 32
MAX_SHIFT_DAYS = 365
# Ages above this are all reported as this, because very old patients are rare.
MAX_AGE = 90

# Where each kind of ID number comes from, and the letter its made-up ID starts with.
ID_SOURCES = {
    "patient": ("P", ["select Id from raw_patients"]),
    "ssn": ("S", ["select SSN from raw_patients"]),
    "drivers": ("D", ["select DRIVERS from raw_patients"]),
    "passport": ("T", ["select PASSPORT from raw_patients"]),
    "visit": ("V", [f"select ENCOUNTER from raw_{name}" for name in ["conditions", "medications", "observations"]]),
    "payer": ("Y", ["select PAYER from raw_medications"]),
}


def secret_key():
    """The key is only ever read from the environment. It is never written anywhere."""
    key = os.environ.get(KEY_VARIABLE, "")
    if len(key) < MIN_KEY_LENGTH:
        raise SystemExit(f"Set the {KEY_VARIABLE} environment variable to a secret of at least "
                         f"{MIN_KEY_LENGTH} characters. See README.md.")
    return key.encode()


def keyed_hash(key, text):
    """Same key and text always give the same result. Without the key it cannot be redone."""
    return hmac.new(key, text.encode(), hashlib.sha256).hexdigest()[:16]


def has_column(db, table, column):
    return column in [row[0] for row in db.execute(f"describe {table}").fetchall()]


def make_ids(db, key, shift):
    """Builds two in-memory tables: real ID to made-up ID, and each patient's date shift."""
    # Optional columns may be absent in another folder. Treat them as empty.
    for table, column in [("raw_conditions", "ENCOUNTER"), ("raw_medications", "ENCOUNTER"),
                          ("raw_observations", "ENCOUNTER"), ("raw_medications", "PAYER")]:
        if not has_column(db, table, column):
            db.execute(f"alter table {table} add column {column} varchar")

    db.execute("create table id_map (kind varchar, real varchar, fake varchar)")
    for kind, (letter, queries) in ID_SOURCES.items():
        union = " union ".join(queries)
        # A set: the same ID on many rows must get exactly one entry in the map.
        values = sorted({row[0] for row in db.execute(union).fetchall() if row[0]})
        fakes = [letter + keyed_hash(key, f"{kind}:{value}") for value in values]
        if values:
            db.execute("insert into id_map select ?, unnest(?), unnest(?)", [kind, values, fakes])

    db.execute("create table shifts (id varchar, shift_days integer)")
    patients = [row[0] for row in db.execute("select id from patients_work").fetchall()]
    # Always 1 to 365 days into the past, so no date ends up in the future.
    days = [-(1 + int(keyed_hash(key, f"shift:{p}"), 16) % MAX_SHIFT_DAYS) if shift else 0
            for p in patients]
    db.execute("insert into shifts select unnest(?), unnest(?)", [patients, days])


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


def fake(kind, column):
    """SQL that looks up the made-up ID for a real one."""
    return f"(select fake from id_map where kind = '{kind}' and real = {column})"


def event_source(name):
    """A cleaned event table joined to its patient, date shift and made-up IDs.

    The raw row is joined back by line number only to pick up its other ID columns.
    """
    sql = f"""from {name}_work t
        join raw_{name} r on r.line = t.line
        join patients_work p on p.id = t.patient
        join shifts s on s.id = t.patient
        join id_map who on who.kind = 'patient' and who.real = t.patient
        left join id_map visit on visit.kind = 'visit' and visit.real = r.ENCOUNTER"""
    if name == "medications":
        sql += " left join id_map payer on payer.kind = 'payer' and payer.real = r.PAYER"
    return sql


def save(db, out):
    path = Path(out) / "clinical.duckdb"
    # Build under another name, so a failed run never leaves a half-written database.
    part = path.with_suffix(".part")
    part.unlink(missing_ok=True)
    path.unlink(missing_ok=True)
    quoted = str(part).replace("'", "''")
    db.execute(f"attach '{quoted}' as safe")

    db.execute(f"""create table safe.patients as
        select {fake('patient', 'p.id')} as person_id,
               {fake('ssn', 'r.SSN')} as ssn_id,
               {fake('drivers', 'r.DRIVERS')} as drivers_id,
               {fake('passport', 'r.PASSPORT')} as passport_id,
               p.gender, p.race, p.ethnicity, p.death_date + s.shift_days as death_date
        from patients_work p join raw_patients r on r.line = p.line join shifts s on s.id = p.id
        order by person_id""")
    db.execute(f"""create table safe.conditions as
        select who.fake as person_id, visit.fake as visit_id,
               t.start_date + s.shift_days as start_date, t.stop_date + s.shift_days as stop_date,
               t.code, t.description, {age_on('t.start_date')} as age_at_start
        {event_source('conditions')} order by person_id, start_date""")
    db.execute(f"""create table safe.medications as
        select who.fake as person_id, visit.fake as visit_id, payer.fake as payer_id,
               t.start_date + s.shift_days as start_date, t.stop_date + s.shift_days as stop_date,
               t.code, t.generic_name, {age_on('t.start_date')} as age_at_start
        {event_source('medications')} order by person_id, start_date""")
    db.execute(f"""create table safe.observations as
        select who.fake as person_id, visit.fake as visit_id, t.start_date + s.shift_days as date,
               t.code, t.description, t.value_num, t.value_text, t.unit,
               {age_on('t.start_date')} as age_at_date
        {event_source('observations')} order by person_id, date""")
    db.execute("detach safe")
    part.rename(path)


def protect(db, out, shift=True):
    make_ids(db, secret_key(), shift)
    scrub_free_text(db)
    save(db, out)
