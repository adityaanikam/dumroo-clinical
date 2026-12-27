"""One command: python run.py --data <folder with the four CSV files>"""
import argparse
import time
from pathlib import Path

import duckdb

from pipeline.clean import clean
from pipeline.load import load
from pipeline.privacy import protect
from pipeline.report import check_counts, write_report


def run_pipeline(data, out, shift=True):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)

    # Raw data only ever lives in memory.
    db = duckdb.connect()
    totals = load(db, data)
    clean(db)
    counts = check_counts(db, totals)
    protect(db, out, shift)
    report = write_report(db, out, counts)
    db.close()
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Clean and de-identify the clinical CSV files.")
    parser.add_argument("--data", required=True, help="folder holding the four CSV files")
    parser.add_argument("--out", default="out", help="folder for the results (default: out)")
    args = parser.parse_args()
    started = time.perf_counter()
    print(run_pipeline(args.data, args.out))
    print(f"Time taken: {time.perf_counter() - started:.1f} seconds")
