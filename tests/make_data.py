"""Small invented data in the same layout as the real files. No real or downloaded records."""
import csv

DIABETES = "44054006"
HBA1C = "4548-4"
METFORMIN = ("860975", "24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet")

HEADERS = {
    "patients": ["Id", "BIRTHDATE", "DEATHDATE", "SSN", "DRIVERS", "PASSPORT", "FIRST", "LAST",
                 "MAIDEN", "ADDRESS", "GENDER", "RACE", "ETHNICITY"],
    "conditions": ["START", "STOP", "PATIENT", "CODE", "DESCRIPTION"],
    "medications": ["START", "STOP", "PATIENT", "CODE", "DESCRIPTION"],
    "observations": ["DATE", "PATIENT", "CODE", "DESCRIPTION", "VALUE", "UNITS", "TYPE"],
}


def patient_id(number):
    return f"test-patient-{number}"


def hba1c(number, date, value, unit="%"):
    return [f"{date}T08:00:00Z", patient_id(number), HBA1C, "Hemoglobin A1c", str(value), unit, "numeric"]


def make_rows(patients=40, with_high_hba1c=25):
    """Every patient has diabetes and takes metformin. The first few also have a high HbA1c later."""
    rows = {name: [] for name in HEADERS}
    for number in range(patients):
        rows["patients"].append([
            patient_id(number), "1970-05-20", "", f"999-00-{number:04d}", f"S{number:08d}", f"X{number:08d}",
            f"Firstname{number}", f"Lastname{number}", "", f"{number} Invented Street", "F", "white",
            "nonhispanic"])
        rows["conditions"].append(["2009-01-10", "", patient_id(number), DIABETES, "Diabetes"])
        rows["medications"].append(["2010-03-01T23:30:00Z", "", patient_id(number), *METFORMIN])
        value = 7.0 if number < with_high_hba1c else 5.0
        rows["observations"].append(hba1c(number, "2011-06-15", value))
    return rows


def write(folder, rows):
    folder.mkdir(parents=True, exist_ok=True)
    for name, header in HEADERS.items():
        with open(folder / f"{name}.csv", "w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(header)
            writer.writerows(rows[name])
    return folder
