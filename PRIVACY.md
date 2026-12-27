# What happens to every column

**Keep** = saved as it is (after cleaning). **Replace** = saved as a made-up or shifted value.
**Remove** = never saved.

## patients.csv

| Column | Action | Why |
|---|---|---|
| Id | Replace | Keyed hash, `person_id`. Links the four tables |
| BIRTHDATE | Remove | Identifying. Age is saved on each event instead |
| DEATHDATE | Replace | Shifted like the patient's other dates |
| SSN | Replace | Keyed hash, `ssn_id` |
| DRIVERS | Replace | Keyed hash, `drivers_id` |
| PASSPORT | Replace | Keyed hash, `passport_id` |
| PREFIX | Remove | Part of the name |
| FIRST | Remove | Name |
| LAST | Remove | Name |
| SUFFIX | Remove | Part of the name |
| MAIDEN | Remove | Name |
| MARITAL | Remove | Not needed for any query, and narrows down a person |
| RACE | Keep | Needed for research on groups. See the note below |
| ETHNICITY | Keep | Same |
| GENDER | Keep | Same |
| BIRTHPLACE | Remove | Exact place |
| ADDRESS | Remove | Exact location |
| CITY | Remove | Location |
| STATE | Remove | Location, not needed |
| COUNTY | Remove | Location |
| ZIP | Remove | Location |
| LAT | Remove | Exact location |
| LON | Remove | Exact location |
| HEALTHCARE_EXPENSES | Remove | A nearly unique number per person |
| HEALTHCARE_COVERAGE | Remove | Same |

## conditions.csv

| Column | Action | Why |
|---|---|---|
| START | Replace | Shifted |
| STOP | Replace | Shifted |
| PATIENT | Replace | Same `person_id` |
| ENCOUNTER | Replace | Keyed hash, `visit_id` |
| CODE | Keep | The diagnosis |
| DESCRIPTION | Keep | Name of the diagnosis. Blanked if it contains a name, ID or address |

## medications.csv

| Column | Action | Why |
|---|---|---|
| START | Replace | Shifted. The time of day is dropped |
| STOP | Replace | Shifted. The time of day is dropped |
| PATIENT | Replace | Same `person_id` |
| PAYER | Replace | Keyed hash, `payer_id` |
| ENCOUNTER | Replace | Keyed hash, `visit_id` |
| CODE | Keep | The drug code |
| DESCRIPTION | Replace | By the generic drug name |
| BASE_COST | Remove | Not needed, and money amounts can be matched to bills |
| PAYER_COVERAGE | Remove | Same |
| DISPENSES | Remove | Not needed |
| TOTALCOST | Remove | Same as BASE_COST |
| REASONCODE | Remove | Not needed; diagnoses are in conditions |
| REASONDESCRIPTION | Remove | Same |

## observations.csv

| Column | Action | Why |
|---|---|---|
| DATE | Replace | Shifted. The time of day is dropped |
| PATIENT | Replace | Same `person_id` |
| ENCOUNTER | Replace | Keyed hash, `visit_id` |
| CODE | Keep | The test |
| DESCRIPTION | Keep | Name of the test. Blanked if it contains a name, ID or address |
| VALUE | Keep | Numbers in one unit. Text only if 10 or more patients share it; images removed |
| UNITS | Keep | The standard unit |
| TYPE | Remove | Replaced by two columns, `value_num` and `value_text` |

## Note

Gender, race, ethnicity, diagnoses and ages together could still point to a rare person. The
database is pseudonymised, not anonymous. The API only gives counts of 10 or more.
