"""Makes a second data folder: same columns as the real files, different made-up patients.

    python -m tests.make_second_folder data/second

The groups are planted, so the right answer is known before the pipeline runs.
"""
import csv
import sys
from pathlib import Path

HEADERS = {
    "patients": "Id,BIRTHDATE,DEATHDATE,SSN,DRIVERS,PASSPORT,PREFIX,FIRST,LAST,SUFFIX,MAIDEN,MARITAL,RACE,"
                "ETHNICITY,GENDER,BIRTHPLACE,ADDRESS,CITY,STATE,COUNTY,ZIP,LAT,LON,HEALTHCARE_EXPENSES,"
                "HEALTHCARE_COVERAGE",
    "conditions": "START,STOP,PATIENT,ENCOUNTER,CODE,DESCRIPTION",
    "medications": "START,STOP,PATIENT,PAYER,ENCOUNTER,CODE,DESCRIPTION,BASE_COST,PAYER_COVERAGE,DISPENSES,"
                   "TOTALCOST,REASONCODE,REASONDESCRIPTION",
    "observations": "DATE,PATIENT,ENCOUNTER,CODE,DESCRIPTION,VALUE,UNITS,TYPE",
}

# Drug codes and names that are not in rules/drug_names.csv.
METFORMIN = ("861007", "Metformin hydrochloride 850 MG Oral Tablet")
COMBINATION = ("861819", "sitagliptin 50 MG / metformin hydrochloride 500 MG Oral Tablet")

# group: (patients, born, diabetes, HbA1c day, HbA1c value, unit). Metformin starts 2015-03-10.
GROUPS = {
    "counts": (23, "1975-06-15", True, "2016-01-01", "7.4", "%"),
    "child": (10, "2002-06-15", True, "2016-01-01", "7.4", "%"),
    "same day only": (10, "1975-06-15", True, "2015-03-10", "7.4", "%"),
    "exactly 5.7": (10, "1975-06-15", True, "2016-01-01", "5.7", "%"),
    "no diabetes": (10, "1975-06-15", False, "2016-01-01", "7.4", "%"),
    "counts, mmol/mol": (12, "1975-06-15", True, "2016-01-01", "58", "mmol/mol"),
}
EXPECTED_ANSWER = GROUPS["counts"][0] + GROUPS["counts, mmol/mol"][0]


def rows():
    tables = {name: [] for name in HEADERS}
    number = 0
    for group, (size, born, diabetes, day, value, unit) in GROUPS.items():
        for _ in range(size):
            number += 1
            who, visit = f"second-patient-{number:03d}", f"second-visit-{number:03d}"
            tables["patients"].append([
                who, born, "", f"888-11-{number:04d}", f"S8{number:07d}", f"X8{number:07d}X", "Mx.",
                f"Madeup{number}", f"Person{number}", "", "", "S", "white", "nonhispanic", "F", "Nowhere",
                f"{number} Pretend Road", "Faketown", "Nostate", "Nocounty", "00000", "0.0", "0.0",
                "1000.0", "500.0"])
            if diabetes:
                tables["conditions"].append(["2014-01-01", "", who, visit, "44054006", "Diabetes"])
            drug = COMBINATION if number % 5 == 0 else METFORMIN
            tables["medications"].append([
                "2015-03-10T22:45:00Z", "", who, "second-payer-1", visit, *drug, "1.00", "0.00", "1",
                "1.00", "", ""])
            tables["observations"].append([
                f"{day}T09:00:00Z", who, visit, "4548-4", "Hemoglobin A1c", value, unit, "numeric"])
    return tables


def main(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    tables = rows()
    for name, header in HEADERS.items():
        with open(folder / f"{name}.csv", "w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(header.split(","))
            writer.writerows(tables[name])
    print(f"{len(tables['patients'])} made-up patients written to {folder}. "
          f"Planted answer: {EXPECTED_ANSWER}")


if __name__ == "__main__":
    main(sys.argv[1])
