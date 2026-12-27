# Demo script (3 to 4 minutes)

## Before you press record

Open PowerShell in the project folder, make the text large, then run these. Do not show this
part, so the key stays off the screen.

```powershell
$env:DUMROO_KEY = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
```

```powershell
cls
```

## 0:00 to 0:20. The task

**Say:** "This turns four raw patient files into one clean, private database. Researchers can
ask how many patients match something, but they can never see one patient. All patients here
are synthetic."

## 0:20 to 1:15. Run the pipeline

```powershell
.venv\Scripts\python run.py --data data\coherent-clinical-data-csv
```

**Say:** "One command loads all four files. Here, rows read equals rows kept plus rows removed,
for every file. If not, nothing is saved."

Point at the rules table.

**Say:** "Every change is counted with its reason. Two traps were in the units. Total protein was
labelled grams per decilitre but the numbers were grams per litre, so I divide by ten. Globulin
was the reverse: only the label was wrong, so the number stays. Names and addresses are not
saved, ID numbers are replaced with keyed hashes, and each patient's dates are shifted."

## 1:15 to 1:55. The research question

```powershell
.venv\Scripts\python answer.py --data data\coherent-clinical-data-csv
```

**Say:** "Adults on metformin with type 2 diabetes, with an HbA1c above 5.7 on a later day than
their first metformin date. I calculate it twice: SQL on the private database, and pandas on the
raw files. Both give 66, and they agree at every step."

## 1:55 to 2:35. The API refuses small counts

```powershell
.venv\Scripts\python demo.py
```

**Say:** "This calls the API. The research question gets 66. A group under ten is refused. Zero
gets the same message, so you cannot tell zero from nine. Asking for one patient by ID is
rejected, and so is SQL in a field."

## 2:35 to 3:30. Bad input tests

```powershell
.venv\Scripts\python break_it.py
```

Scroll up slowly. Stop on one unit case, one date case and the unknown patient. Then scroll to
the summary.

**Say:** "These use made-up data. A lab result in an unknown unit is removed. 30 February is
removed. A record for an unknown patient is removed. A missing column stops the run.
I also show what gets through. A wrong unit label can pass if the number still looks possible.
And two queries with slightly different thresholds can be subtracted to find one patient."

## 3:30 to 3:45. Close

**Say:** "To close that last gap I would log which patients each query matched, and refuse a new
query that differs from an old one by only a few people. That is explained in the design page."

## If something goes wrong

- "Set the DUMROO_KEY environment variable": run the key line again.
- "No database yet": run the pipeline command first.
