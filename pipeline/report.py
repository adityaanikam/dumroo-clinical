"""Writes what happened to the rows: a summary and a line-by-line log."""


def write_report(db, out):
    lines = ["# Pipeline report", "", "## Rows", "", "| File | Read | Removed | Kept |", "|---|---|---|---|"]
    for name in ["patients", "conditions", "medications", "observations"]:
        removed = db.execute("select count(*) from row_log where file = ? and action = 'removed'",
                             [name]).fetchone()[0]
        kept = db.execute(f"select count(*) from {name}_work").fetchone()[0]
        unreadable = db.execute("""select count(*) from row_log where file = ?
                                   and reason = 'line could not be read as CSV'""", [name]).fetchone()[0]
        read = db.execute(f"select count(*) from raw_{name}").fetchone()[0] + unreadable
        lines.append(f"| {name} | {read} | {removed} | {kept} |")

    lines += ["", "## What each rule did", "", "| File | Action | Reason | Rows |", "|---|---|---|---|"]
    for row in db.execute("""select file, action, reason, count(*) from row_log
                             group by all order by file, action, reason""").fetchall():
        lines.append("| " + " | ".join(str(part) for part in row) + " |")

    blanks = db.execute("""select
        (select count(*) from conditions_work where stop_date is null),
        (select count(*) from medications_work where stop_date is null),
        (select count(*) from observations_work where unit = '')""").fetchone()
    lines += ["", "## Blank values that are kept", "",
              f"- Conditions with no stop date (still active): {blanks[0]}",
              f"- Medications with no stop date (still active): {blanks[1]}",
              f"- Results with no unit (text and scores): {blanks[2]}", ""]

    text = "\n".join(lines)
    (out / "report.md").write_text(text, encoding="utf-8")
    log_path = str(out / "row_log.csv").replace("'", "''")
    db.execute(f"copy (select * from row_log order by file, line) to '{log_path}' (header true)")
    return text
