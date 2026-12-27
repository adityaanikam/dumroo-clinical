"""The research question again, with pandas on the raw CSV files.

A second opinion on answer_sql.py, so it shares no code with the pipeline: no cleaned data,
no drug list, no unit file. It prints counts only.
"""
from pathlib import Path

import pandas as pd


def read(data, name, columns):
    return pd.read_csv(Path(data) / f"{name}.csv", usecols=columns, dtype=str)


def calendar_date(text):
    """The date as written: the first ten characters, with no time zone conversion."""
    return pd.to_datetime(text.str[:10], format="%Y-%m-%d", errors="coerce")


def funnel(data):
    patients = read(data, "patients", ["Id", "BIRTHDATE"]).dropna().drop_duplicates("Id")
    patients["birth"] = calendar_date(patients["BIRTHDATE"])
    patients = patients.dropna(subset="birth").set_index("Id")

    medications = read(data, "medications", ["START", "PATIENT", "DESCRIPTION"])
    metformin = medications[medications["DESCRIPTION"].str.contains("metformin", case=False, na=False)]
    first = calendar_date(metformin["START"]).groupby(metformin["PATIENT"]).min().dropna()

    on_metformin = patients.join(first.rename("first_date"), how="inner")
    born, start = on_metformin["birth"].dt, on_metformin["first_date"].dt
    before_birthday = (start.month < born.month) | ((start.month == born.month) & (start.day < born.day))
    # Born on 29 February: in a year without that day, the birthday is 28 February.
    leap_birthday = ((born.month == 2) & (born.day == 29)
                     & (start.month == 2) & (start.day == 28) & ~start.is_leap_year)
    age = start.year - born.year - (before_birthday & ~leap_birthday).astype(int)
    adults = set(on_metformin.index[age >= 18])

    conditions = read(data, "conditions", ["PATIENT", "CODE"])
    diabetes = adults & set(conditions.loc[conditions["CODE"] == "44054006", "PATIENT"])

    observations = read(data, "observations", ["DATE", "PATIENT", "CODE", "VALUE", "UNITS"])
    hba1c = observations[observations["CODE"] == "4548-4"].copy()
    value = pd.to_numeric(hba1c["VALUE"], errors="coerce")
    # Percent is the standard unit. mmol/mol has a published conversion. Anything else is unusable.
    percent = value.where(hba1c["UNITS"] == "%")
    percent = percent.fillna((value / 10.929 + 2.15).where(hba1c["UNITS"] == "mmol/mol"))
    hba1c["percent"] = percent.where(percent.between(2, 25))
    hba1c["date"] = calendar_date(hba1c["DATE"])

    later = hba1c.dropna(subset=["percent", "date"]).join(first.rename("first_date"), on="PATIENT", how="inner")
    later = later[later["date"] > later["first_date"]]
    tested = diabetes & set(later["PATIENT"])
    high = diabetes & set(later.loc[later["percent"] > 5.7, "PATIENT"])

    return [len(patients), len(on_metformin), len(adults), len(diabetes), len(tested), len(high)]
