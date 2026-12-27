"""The research question, answered with SQL on the private dataset.

Each step keeps only the patients who also passed the steps before it.
"""
import duckdb

SQL = """
with first_metformin as (
    -- The earliest START of any metformin row, and the age on that day.
    select person_id, min(start_date) as first_date, arg_min(age_at_start, start_date) as age
    from medications
    where list_contains(string_split(generic_name, ' / '), 'metformin')
    group by person_id
),
later_hba1c as (
    -- HbA1c results from a later day than the first metformin date.
    select o.person_id, max(o.value_num) as highest
    from observations o join first_metformin m using (person_id)
    where o.code = '4548-4' and o.date > m.first_date
    group by o.person_id
),
facts as (
    select p.person_id,
           m.person_id is not null as on_metformin,
           coalesce(m.age >= 18, false) as adult,
           p.person_id in (select person_id from conditions where code = '44054006') as diabetes,
           h.person_id is not null as tested_later,
           coalesce(h.highest > 5.7, false) as high_later
    from patients p
    left join first_metformin m using (person_id)
    left join later_hba1c h using (person_id)
)
select count(*),
       count(*) filter (where on_metformin),
       count(*) filter (where on_metformin and adult),
       count(*) filter (where on_metformin and adult and diabetes),
       count(*) filter (where on_metformin and adult and diabetes and tested_later),
       count(*) filter (where on_metformin and adult and diabetes and high_later)
from facts
"""

STEPS = [
    "All patients",
    "Has a metformin row",
    "Aged 18 or over on the first metformin date",
    "Also has diabetes (44054006), any date",
    "Also has an HbA1c on a later day",
    "Also has one of those above 5.7%",
]


def funnel(database):
    with duckdb.connect(str(database), read_only=True) as db:
        return list(db.execute(SQL).fetchone())
