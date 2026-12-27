"""Cleaning rules. Every removed, changed or flagged row is written to row_log.

The log holds the file, line number and reason only, never the value itself,
so it cannot leak anything about a patient.
"""
import re
from pathlib import Path

RULES = Path(__file__).resolve().parent.parent / "rules"

# A text result is kept only if this many different patients share it.
MIN_PATIENTS_FOR_TEXT = 10
# Anything longer than this is an encoded image or a free-text note.
MAX_TEXT_LENGTH = 200


def day(column):
    """SQL for the calendar date as written. '2020-01-31T23:00:00Z' is 2020-01-31."""
    return (f"case when regexp_full_match({column}, '\\d{{4}}-\\d{{2}}-\\d{{2}}(T.*)?') "
            f"then try_cast(left({column}, 10) as date) end")


def log(db, file, table, action, reason, where):
    db.execute(f"insert into row_log select '{file}', line, '{action}', '{reason}' from {table} where {where}")


def remove(db, file, table, reason, where):
    log(db, file, table, "removed", reason, where)
    db.execute(f"delete from {table} where {where}")


def blank(column):
    return f"({column} is null or trim({column}) = '')"


def clean_patients(db):
    db.execute(f"""
        create table patients_work as
        select line, Id as id, {day('BIRTHDATE')} as birth_date, {day('DEATHDATE')} as death_date,
               DEATHDATE as death_raw, GENDER as gender, RACE as race, ETHNICITY as ethnicity
        from raw_patients
    """)
    remove(db, "patients", "patients_work", "no patient ID", blank("id"))
    remove(db, "patients", "patients_work", "same patient ID used twice",
           "line not in (select min(line) from patients_work group by id)")
    remove(db, "patients", "patients_work", "birth date missing or impossible",
           "birth_date is null or birth_date > current_date or birth_date < date '1900-01-01'")

    bad_death = (f"not {blank('death_raw')} and (death_date is null "
                 "or death_date < birth_date or death_date > current_date)")
    log(db, "patients", "patients_work", "changed", "impossible death date blanked", bad_death)
    db.execute(f"update patients_work set death_date = null where {bad_death}")


def check_event(db, file, table, required):
    """Checks shared by conditions, medications and observations."""
    for column, reason in required:
        remove(db, file, table, reason, blank(column))
    remove(db, file, table, "unknown patient",
           f"not exists (select 1 from patients_work p where p.id = {table}.patient)")
    remove(db, file, table, "date is not a real date", "start_date is null")
    remove(db, file, table, "date is in the future", "start_date > current_date")
    remove(db, file, table, "date is before birth",
           f"start_date < (select birth_date from patients_work p where p.id = {table}.patient)")


def remove_repeats(db, file, table, columns):
    remove(db, file, table, "repeated row",
           f"line in (select line from {table} qualify row_number() over (partition by {columns} order by line) > 1)")


def flag_after_death(db, file, table):
    log(db, file, table, "flagged", "dated after death (kept)",
        f"start_date > (select death_date from patients_work p where p.id = {table}.patient)")


def clean_periods(db, file):
    """Conditions and medications: something with a start date and maybe a stop date."""
    table = f"{file}_work"
    db.execute(f"""
        create table {table} as
        select line, PATIENT as patient, CODE as code, DESCRIPTION as description,
               START as start_raw, STOP as stop_raw,
               {day('START')} as start_date, {day('STOP')} as stop_date
        from raw_{file}
    """)
    check_event(db, file, table, [("patient", "no patient ID"), ("code", "no code"),
                                  ("start_raw", "no start date")])

    # "Repeated" means every column of the original row is the same.
    columns = [row[0] for row in db.execute(f"describe raw_{file}").fetchall() if row[0] != "line"]
    same = ", ".join(f'"{column}"' for column in columns)
    remove(db, file, table, "repeated row", f"""line in (select line from raw_{file}
           where line in (select line from {table})
           qualify row_number() over (partition by {same} order by line) > 1)""")

    bad_stop = (f"not {blank('stop_raw')} and (stop_date is null "
                "or stop_date < start_date or stop_date > current_date)")
    log(db, file, table, "changed", "stop date before start or impossible, blanked", bad_stop)
    db.execute(f"update {table} set stop_date = null where {bad_stop}")
    flag_after_death(db, file, table)


# Words in a drug name that describe the dose, not the drug.
DOSE_WORDS = {"actuat", "pack", "unit"}


def name_unlisted_drug(description, ingredients):
    """Generic name for a drug code that is not in drug_names.csv."""
    text = (description or "").lower().strip()
    names = []
    for part in text.split(" / "):
        known = [i for i in ingredients if re.search(rf"\b{re.escape(i)}\b", part)]
        if known:
            names += known
        elif " / " in text:
            # A combination: keep the new ingredient too, the first real word of its part.
            words = [w for w in re.findall(r"[a-z]{4,}", part) if w not in DOSE_WORDS]
            names += words[:1]
    return " / ".join(sorted(set(names))) or text or "unknown"


def add_drug_names(db):
    """Maps each RxNorm code to its ingredients. Unlisted codes are matched by name."""
    db.execute("create table drug_names as select * from read_csv(?, header=true, all_varchar=true)",
               [str(RULES / "drug_names.csv")])
    db.execute("""
        create table ingredients as
        select distinct unnest(string_split(generic_name, ' / ')) as ingredient from drug_names
    """)
    db.execute("alter table medications_work add column generic_name varchar")
    db.execute("""update medications_work set generic_name = d.generic_name
                  from drug_names d where medications_work.code = d.code""")

    log(db, "medications", "medications_work", "flagged", "drug code not in drug_names.csv",
        "generic_name is null")
    ingredients = [row[0] for row in db.execute("select ingredient from ingredients").fetchall()]
    unlisted = db.execute("""select distinct description from medications_work
                             where generic_name is null""").fetchall()
    for (description,) in unlisted:
        db.execute("""update medications_work set generic_name = ?
                      where generic_name is null and description is not distinct from ?""",
                   [name_unlisted_drug(description, ingredients), description])


def clean_observations(db):
    db.execute(f"""
        create table observations_work as
        select line, PATIENT as patient, CODE as code, DESCRIPTION as description,
               DATE as start_raw, {day('DATE')} as start_date, VALUE as raw_value,
               coalesce(trim(UNITS), '') as unit, lower(coalesce(TYPE, '')) as type,
               null::double as value_num, null::varchar as value_text
        from raw_observations
    """)
    table, file = "observations_work", "observations"
    check_event(db, file, table, [("patient", "no patient ID"), ("code", "no code"),
                                  ("start_raw", "no date"), ("raw_value", "no value")])
    remove_repeats(db, file, table, "patient, start_raw, code, raw_value, unit")

    # Some rows hold the word "null" where the unit should be empty.
    log(db, file, table, "changed", "the word null as a unit, blanked", "lower(unit) = 'null'")
    db.execute(f"update {table} set unit = '' where lower(unit) = 'null'")

    # Text results: drop images and notes, then anything rare enough to point at one person.
    remove(db, file, table, "image or long free text",
           f"type <> 'numeric' and length(raw_value) > {MAX_TEXT_LENGTH}")
    remove(db, file, table, "text result shared by too few patients", f"""type <> 'numeric' and raw_value in (
           select raw_value from {table} where type <> 'numeric'
           group by raw_value having count(distinct patient) < {MIN_PATIENTS_FOR_TEXT})""")
    db.execute(f"update {table} set value_text = raw_value where type <> 'numeric'")

    db.execute(f"update {table} set value_num = try_cast(raw_value as double) where type = 'numeric'")
    remove(db, file, table, "value is not a number",
           "type = 'numeric' and (value_num is null or not isfinite(value_num))")
    convert_units(db)
    flag_after_death(db, file, table)


def convert_units(db):
    """One unit per lab test.

    Tests listed in units.csv are converted and range checked. For every other test the
    most common unit is taken as correct and rows in any other unit are removed.
    """
    db.execute("""create table unit_rules as select * from read_csv(?, header=true,
                  types={'code': 'varchar', 'unit': 'varchar', 'canonical_unit': 'varchar'})""",
               [str(RULES / "units.csv")])
    table, file = "observations_work", "observations"
    listed = "type = 'numeric' and code in (select code from unit_rules)"

    remove(db, file, table, "unknown unit for this test", f"""{listed} and not exists (
           select 1 from unit_rules r where r.code = {table}.code and r.unit = {table}.unit)""")

    # Some rows carry the wrong label: the number is already in the correct unit.
    wrong_label = f"""type = 'numeric' and exists (select 1 from unit_rules r
        where r.code = {table}.code and r.unit = {table}.unit and r.label_may_be_wrong
        and {table}.value_num between r.low and r.high)"""
    log(db, file, table, "changed", "unit label was wrong, number kept", wrong_label)
    db.execute(f"""update {table} set unit = r.canonical_unit from unit_rules r
                   where r.code = {table}.code and r.unit = {table}.unit and r.label_may_be_wrong
                   and {table}.value_num between r.low and r.high""")

    # The reverse case: the label says the standard unit but the number is far too big.
    too_big = f"""type = 'numeric' and exists (select 1 from unit_rules r
        where r.code = {table}.code and r.unit = {table}.unit and {table}.value_num > r.high
        and {table}.value_num * r.mislabel_factor between r.low and r.high)"""
    log(db, file, table, "changed", "unit label was wrong, number converted", too_big)
    db.execute(f"""update {table} set value_num = value_num * r.mislabel_factor, unit = r.canonical_unit
                   from unit_rules r
                   where {table}.type = 'numeric' and r.code = {table}.code and r.unit = {table}.unit
                   and {table}.value_num > r.high
                   and {table}.value_num * r.mislabel_factor between r.low and r.high""")

    needs_change = f"""type = 'numeric' and exists (select 1 from unit_rules r
        where r.code = {table}.code and r.unit = {table}.unit and r.unit <> r.canonical_unit)"""
    log(db, file, table, "changed", "converted to the standard unit", needs_change)
    db.execute(f"""update {table} set value_num = value_num * r.factor + r."offset", unit = r.canonical_unit
                   from unit_rules r
                   where {table}.type = 'numeric' and r.code = {table}.code and r.unit = {table}.unit""")

    remove(db, file, table, "value outside the possible range", f"""type = 'numeric' and exists (
           select 1 from unit_rules r where r.code = {table}.code and r.unit = r.canonical_unit
           and ({table}.value_num < r.low or {table}.value_num > r.high))""")

    db.execute(f"""create temp table usual_unit as
        select code, unit from {table} where type = 'numeric' and code not in (select code from unit_rules)
        group by code, unit
        qualify row_number() over (partition by code order by count(*) desc, unit) = 1""")
    remove(db, file, table, "unit differs from the usual unit for this test", f"""type = 'numeric'
           and exists (select 1 from usual_unit u where u.code = {table}.code and u.unit <> {table}.unit)""")


def clean(db):
    clean_patients(db)
    clean_periods(db, "conditions")
    clean_periods(db, "medications")
    add_drug_names(db)
    clean_observations(db)
