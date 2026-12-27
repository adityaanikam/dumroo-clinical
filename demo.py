"""Asks the research question, then tries to get round the privacy rules.

Run python run.py --data <folder> first.
"""
import warnings

warnings.filterwarnings("ignore", message=".*httpx.*")

from fastapi.testclient import TestClient

from api.app import app

DIABETES = "44054006"
HBA1C = "4548-4"

QUESTION = {"diagnosis": DIABETES, "drug": "metformin", "min_age": 18,
            "lab": {"code": HBA1C, "op": ">", "value": 5.7}}

ATTACKS = [
    ("Ask for a group too small to show",
     {"lab": {"code": HBA1C, "op": ">", "value": 9.55}}),
    ("Ask about one patient by ID",
     {"diagnosis": DIABETES, "person_id": "P0000000000000000"}),
    ("Ask for everything",
     {}),
    ("Ask for a group with nobody in it",
     {"diagnosis": "999999"}),
    ("Slip SQL into a field",
     {"diagnosis": "x' or '1'='1"}),
]


def main():
    client = TestClient(app)
    print("Research question")
    print(" ", client.post("/count", json=QUESTION).json())
    for title, body in ATTACKS:
        reply = client.post("/count", json=body)
        print(f"\n{title}\n  sent: {body}\n  got {reply.status_code}: {reply.json()}")


if __name__ == "__main__":
    main()
