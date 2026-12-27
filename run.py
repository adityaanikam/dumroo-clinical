"""One command: python run.py --data <folder with the four CSV files>"""
import argparse
import time
from pathlib import Path

import duckdb

from pipeline.clean import clean
from pipeline.load import load
from pipeline.privacy import protect, secret_key
from pipeline.report import check_counts, write_report


def run_pipeline(data, out, shift=True):
    secret_key()  # fail straight away if it is not set
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    # Remove earlier results, so a failed run cannot be mistaken for a successful one.
    for name in ["clinical.duckdb", "report.md", "row_log.csv"]:
        (out / name).unlink(missing_ok=True)

    # Raw data only ever lives in memory: no temporary files on disk.
    db = duckdb.connect(config={"temp_directory": ""})
    totals = load(db, data)
    clean(db)
    counts = check_counts(db, totals)
    protect(db, out, shift)
    report = write_report(db, out, counts)
    db.close()
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Clean and de-identify the clinical CSV files.")
    parser.add_argument("--data", required=True, help="folder holding the four CSV files")
    parser.add_argument("--out", default="out", help="folder for the results (default: out)")
    args = parser.parse_args(argv)

    started = time.perf_counter()
    try:
        print(run_pipeline(args.data, args.out))
    except Exception as error:
        # An error message can quote a raw row, so only the kind of error is shown.
        raise SystemExit(f"The pipeline failed ({type(error).__name__}). "
                         "Details are hidden so that no patient data is printed.") from None
    print(f"Time taken: {time.perf_counter() - started:.1f} seconds")


if __name__ == "__main__":
    main()
