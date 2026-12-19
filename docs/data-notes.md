# Data notes

## Motor data (in use)

Simulated with iFraudSimulator 0.1.1. Remake or recheck it with `uv run python simulator/make_data.py`. Checked 18 December 2026.

| | Development pair (seed 46) | Sealed final pair (seed 49) |
| --- | --- | --- |
| Claims | 7,318 | 7,364 |
| Claim-to-party links | 31,010 | 31,166 |
| Garage links (different garages) | 7,318 (300) | 7,364 (300) |
| Policyholder links (different names) | 7,318 (4,697) | 7,364 (4,692) |
| Other-person links (different people) | 12,738 (8,568) | 12,705 (8,473) |
| Broker links (different brokers) | 3,636 (100) | 3,733 (100) |
| Policyholders by ID | 4,710 | 4,707 |
| Policyholders who share a name with another | 26 | 29 |
| Fraud: network, no network | 359, 367 | Not opened |

In each pair, the claims and links files are identical for both datasets. Only the fraud answers differ.

**Files.** Claims and links are in `data/raw/motor/` and answers are in `data/labels/motor/`. Names look like `46_network_claims.csv`, `46_network_links.csv` and `46_network_answers.csv`. Links have three columns: `ClaimID`, `party_type` (`Garage`, `Broker`, `Person` or `Policyholder`) and `party`.

**Columns in the claims file**

| Use | Columns |
| --- | --- |
| IDs | `ClaimID`, `IDPH` (policyholder), `ContractID` |
| Claim | `ClaimAmountOrig`, `ClaimAgeOrig` (see below), `ClaimDate` (years from contract start, not a calendar date), `Police`, `nPersons` |
| Policy and car | `NrContractsPH`, `ExpPH`, `ExpPHContracts`, `Coverage`, `Fuel`, `BonusMalus`, `AgeCar`, `ValueCar`, `OrigValueCar`, `NClaims` |
| Links | `Garage`, `Broker`, `Expert`, `Policyholder` (a name) |
| Simulator's own checks, left out by the loader | `Rule1`, `Rule2`, `Rule3`, `Investigated` |
| Left out of the ranking: age and gender | `AgePH`, `AgePHOrig`, `AgePHScaled`, `AgePHBin`, `GenderPH` |
| Drop: simulator internals | `Lambda`, `RateNrContracts`, `nodeID` |
| Drop: can be worked out again | `TimeSinceClaim` (`ExpPH` minus `ClaimDate`, never below 0) |
| Drop: rescaled copies | `ClaimAmount`, `ClaimAge`, `ValueCarScaled`, `AgeCarScaled`, `AgeCarBin`, `BonusMalusBin` |

- Only `Broker` (3,682 claims) and `Expert` (4,843) have blanks in the development pair. A blank expert mostly means a small claim.
- Experts are not in the links file, because the simulator leaves them out of its network.
- Garage and broker links match the claims file, and `nPersons` matches the number of person links.
- `Rule1` and `Rule2` (large claims for the car) are true for only 12 and 21 claims, so S4 cannot rely on them alone. `Rule3` (another claim within a year) is true for 870.

- **`ClaimAgeOrig` and `ClaimDate` disagree.** The simulator's guide describes both as time from the contract start to the incident, but its code draws them separately. In the first claim of the development pair they say 7 months and 3.4 years. Use `ClaimDate` for timing, such as S3. `ClaimAgeOrig` is the one the simulator uses to decide fraud.
- **`NClaims` counts every claim on the policy, including later ones.** An insurer would not know that when a claim arrives.
- `Rule1` is a policy's running claim total above twice the car's value. `Rule2` is 75% of the claim being more than the car's value. `Rule3` is a claim within a year of the previous one on the policy. `Investigated` means any of the three is true.

**Loading result (task 2.2).** `uv run python -m fraudai.ingest.load` read every row of the development pair and rejected none. Rejected rows, if there are ever any, are listed with reasons in `data/processed/motor_rejected_rows.csv`. The loader replaces each policyholder's name with their `IDPH`, and numbers other people in name order, such as `Person 0001`. Most garages and brokers are already numbered. The 22 garages and 8 brokers with invented names get codes in name order, such as `Garage N01`.

**Seeds tried.** Seeds were judged only on whether the simulator ran, never on fraud results. At this size, 42, 44 and 47 lost every broker, 45 and 48 failed with "Stuck in loop", and 46 and 49 worked. Seed 50 passed the first check but was not needed.

# Healthcare data (finished study)

Source: Kaggle, "Healthcare Provider Fraud Detection Analysis" by rohitrox. Checked 18 December 2026.
The fraud label values have not been looked at. Only the label file's columns, row count and provider IDs were checked.

**Licence:** CC0: Public Domain, as read from the Kaggle page by the project owner on 18 December 2026. CC0 allows sharing, including sample data.

**Still unknown:** where the uploader got the data. A CC0 label only holds if the uploader had the right to apply it. Say this wherever the data is described.

### Files

The originals are in `downloads/` (ignored by Git). Exact copies of the four training files are in `data/raw/` and `data/labels/`, set to read-only.

| File | Rows | Spec says | Match |
| --- | --- | --- | --- |
| `data/labels/Train-1542865627584.csv` | 5,410 | 5,410 | Yes |
| `data/raw/Train_Beneficiarydata-1542865627584.csv` | 138,556 | 138,556 | Yes |
| `data/raw/Train_Inpatientdata-1542865627584.csv` | 40,474 | 40,474 | Yes |
| `data/raw/Train_Outpatientdata-1542865627584.csv` | 517,737 | 517,737 | Yes |

Claim start dates run from 2008-11-27 to 2009-12-31, as the spec says. The 9.35% label rate has not been checked.

No malformed rows, repeated claim IDs, unknown patients or non-numeric amounts were found. No claim ends before it starts. The claims and the labels file contain the same 5,410 providers.

### Real column names

- **Labels:** `Provider`, `PotentialFraud`
- **Beneficiary:** `BeneID`, `DOB`, `DOD`, `Gender`, `Race`, `RenalDiseaseIndicator`, `State`, `County`, `NoOfMonths_PartACov`, `NoOfMonths_PartBCov`, eleven `ChronicCond_*` columns (`Alzheimer`, `Heartfailure`, `KidneyDisease`, `Cancer`, `ObstrPulmonary`, `Depression`, `Diabetes`, `IschemicHeart`, `Osteoporasis`, `rheumatoidarthritis`, `stroke`), `IPAnnualReimbursementAmt`, `IPAnnualDeductibleAmt`, `OPAnnualReimbursementAmt`, `OPAnnualDeductibleAmt`
- **Inpatient and outpatient:** `BeneID`, `ClaimID`, `ClaimStartDt`, `ClaimEndDt`, `Provider`, `InscClaimAmtReimbursed`, `AttendingPhysician`, `OperatingPhysician`, `OtherPhysician`, `ClmAdmitDiagnosisCode`, `DeductibleAmtPaid`, `ClmDiagnosisCode_1` to `_10`, `ClmProcedureCode_1` to `_6`
- **Inpatient only:** `AdmissionDt`, `DischargeDt`, `DiagnosisGroupCode`

Missing values are written as the text `NA`.

### Differences from the spec, and surprises

1. **S4 finds nothing.** 1,421 patients have a recorded death and 4,131 claims, but no claim starts or ends after the recorded date.
2. **Death dates are only recorded to the month.** Every one is the first of a month, so the true day is unknown.
3. **Outpatient claims almost never have procedure codes.** Only 162 of 517,737 do. S1 must rely on diagnosis codes there.
4. **Patient state and county are available.** The spec says there are no addresses, which is true, but area can be used to test the "same area" explanation for S2.
5. **Physicians:** 100,737 different IDs. "Other" is blank on 88% of inpatient and 62% of outpatient claims. "Attending" is blank on 0.3% of both.

The full graph would have about 814,000 nodes.

### Loading result (task 2.1)

`uv run python -m fraudai.ingest.load` read all 696,767 patient and claim rows, kept every one and rejected none. Rejected rows, if there are ever any, are listed with reasons in `data/processed/rejected_rows.csv`.

### How providers are connected (task 2.3)

From `uv run python -m fraudai.ingest.profile`, on all 558,211 claims. No fraud labels were used.

| Measure | Patients | Physicians |
| --- | --- | --- |
| Total | 138,556 | 100,737 |
| Seen at 2 or more providers | 66.1% | 7.6% |
| Most providers for one | 20 | 10 |
| Providers connected to at least one other | 99.5% | 72.6% |
| Connected pairs of providers | 168,104 | 6,243 |
| Shared per pair, median | 1 | 1 |
| Shared per pair, highest | 559 | 52 |
| Pairs sharing 10 or more | 8,652 | 62 |
| Connected pairs with the same home county | 7.5% | 12.1% |
| Connected pairs with the same home state | 38.5% | 62.0% |

A provider's home county is where most of its patients live. For a small provider this can rest on one or two patients.

**Size:** the median provider has 31 claims and the largest has 8,240. The largest 10% hold 60.8% of all claims.

**Repeated claims** (same patient, exactly the same diagnosis and procedure codes):

| Within | Claims | Same provider |
| --- | --- | --- |
| 0 days | 32 | 96.9% |
| 7 days | 71 | 76.1% |
| 30 days | 177 | 52.0% |

What this suggests:

- Being connected is normal, so a connection alone means nothing. Only unusually strong sharing could be useful.
- Larger providers share more simply because they see more patients, so size must be allowed for.
- S1 will flag very few claims if codes must match exactly. Whether to allow partial matches is a choice for task 4.4.
