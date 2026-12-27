"""Answers the research question two ways and compares them.

    python answer.py --data <source folder> --out out

Run run.py first. This is a check for whoever holds the data: it reads the database directly,
so it is not limited by the API's small group rule. Do not publish the step counts.
"""
import argparse
from pathlib import Path

import answer_pandas
import answer_sql


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True)
    parser.add_argument("--out", default="out")
    args = parser.parse_args()

    from_sql = answer_sql.funnel(Path(args.out) / "clinical.duckdb")
    from_pandas = answer_pandas.funnel(args.data)

    print(f"{'Patients remaining after each condition':<46}{'SQL':>8}{'pandas':>8}")
    for step, a, b in zip(answer_sql.STEPS, from_sql, from_pandas):
        print(f"{step:<46}{a:>8}{b:>8}{'' if a == b else '   DIFFERENT'}")

    if from_sql != from_pandas:
        raise SystemExit("\nThe two methods DO NOT match. Find out why before using either number.")
    print(f"\nBoth methods match. Answer: {from_sql[-1]}")


if __name__ == "__main__":
    main()
