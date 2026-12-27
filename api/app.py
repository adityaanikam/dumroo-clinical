"""The query API. It only ever returns a number of patients.

Start it with: uvicorn api.app:app
"""
import os
from typing import Literal

import duckdb
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from api.queries import MIN_GROUP, safe_count

app = FastAPI(title="Mini clinical data platform")

REFUSAL = (f"Refused: the answer would describe fewer than {MIN_GROUP} patients, "
           "directly or by comparison with a wider query.")


class Lab(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(pattern=r"^[A-Za-z0-9-]{1,20}$", description="LOINC code, for example 4548-4 for HbA1c")
    op: Literal[">", ">=", "<", "<="]
    value: float = Field(allow_inf_nan=False, description="in the standard unit for the test")


class CountQuery(BaseModel):
    # An unknown field, such as a patient ID or a birth date, is an error.
    model_config = ConfigDict(extra="forbid")

    diagnosis: str | None = Field(None, pattern=r"^[0-9]{1,20}$", description="SNOMED code")
    drug: str | None = Field(None, max_length=100, pattern=r"^[A-Za-z0-9 ./+%()\[\]-]+$",
                             description="generic name, for example metformin")
    min_age: int | None = Field(None, ge=0, le=90, description="age when the drug was first started")
    lab: Lab | None = Field(None, description="with a drug: tested on a later day than its first start")

    @model_validator(mode="after")
    def check_filters(self):
        if not (self.diagnosis or self.drug or self.lab):
            raise ValueError("give at least a diagnosis, a drug or a lab test")
        if not self.drug and self.min_age is not None:
            raise ValueError("min_age needs a drug")
        return self


@app.exception_handler(RequestValidationError)
def bad_request(request: Request, error: RequestValidationError):
    # Say which field is wrong, but do not repeat what was sent.
    problems = [{"field": ".".join(str(p) for p in e["loc"]), "problem": e["msg"]} for e in error.errors()]
    return JSONResponse(status_code=422, content={"detail": problems})


@app.post("/count")
def count_patients(query: CountQuery):
    path = os.environ.get("DUMROO_DB", "out/clinical.duckdb")
    if not os.path.isfile(path):
        raise HTTPException(503, "No database yet. Run: python run.py --data <folder>")
    with duckdb.connect(path, read_only=True) as db:
        number = safe_count(db, query.model_dump())
    if number is None:
        raise HTTPException(403, REFUSAL)
    return {"patients": number}
