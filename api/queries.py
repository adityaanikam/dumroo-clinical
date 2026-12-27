"""Turns a count query into SQL, and decides when the answer must be refused."""

# No answer may describe a group smaller than this.
MIN_GROUP = 10

# Only these can reach the SQL text. Every value from the user goes in as a parameter.
OPERATORS = {">": ">", ">=": ">=", "<": "<", "<=": "<="}


def build_sql(query):
    """Returns (sql, parameters) counting the patients who match every filter."""
    parts, wheres, params = [], [], []

    drug = query.get("drug")
    if drug:
        # One row per patient: the first day on the drug and their age on that day.
        parts.append("""first_drug as (
            select person_id, min(start_date) as first_date,
                   arg_min(age_at_start, start_date) as age
            from medications
            where list_contains(string_split(generic_name, ' / '), ?)
            group by person_id)""")
        params.append(drug.strip().lower())
        wheres.append("p.person_id in (select person_id from first_drug)")
        if query.get("min_age") is not None:
            wheres.append("p.person_id in (select person_id from first_drug where age >= ?)")

    if query.get("min_age") is not None:
        params.append(query["min_age"])

    if query.get("diagnosis"):
        wheres.append("p.person_id in (select person_id from conditions where code = ?)")
        params.append(query["diagnosis"])

    lab = query.get("lab")
    if lab:
        join, later = "", ""
        # With a drug, only results from a later day than its first start count. There is
        # no "any time" option: comparing the two answers would expose a few patients.
        if drug:
            join = "join first_drug f using (person_id)"
            later = "and o.date > f.first_date"
        wheres.append(f"""p.person_id in (
            select person_id from observations o {join}
            where o.code = ? and o.value_num {OPERATORS[lab['op']]} ? {later})""")
        params += [lab["code"], lab["value"]]

    with_part = "with " + ", ".join(parts) if parts else ""
    where_part = " and ".join(wheres) if wheres else "true"
    return f"{with_part} select count(*) from patients p where {where_part}", params


def count(db, query):
    sql, params = build_sql(query)
    return db.execute(sql, params).fetchone()[0]


def looser_queries(query):
    """The same query with one filter taken away, once for each filter."""
    if query.get("diagnosis"):
        yield {**query, "diagnosis": None}
    if query.get("lab"):
        yield {**query, "lab": None}
    if query.get("min_age") is not None:
        yield {**query, "min_age": None}
    if query.get("drug"):
        yield {**query, "drug": None, "min_age": None}


def is_small(number):
    return 0 < number < MIN_GROUP


def safe_count(db, query):
    """Returns the count, or None if answering would expose a small group."""
    matched = count(db, query)
    if matched < MIN_GROUP:
        return None

    everyone = db.execute("select count(*) from patients").fetchone()[0]
    if is_small(everyone - matched):
        return None

    # Two answers that differ by a few patients reveal those patients.
    for looser in looser_queries(query):
        if is_small(count(db, looser) - matched):
            return None

    return matched
