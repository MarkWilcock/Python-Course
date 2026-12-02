"""
Match drug returns against the issues they relate to.

Each row of the input CSV is a supply of a drug to a patient:
  - a positive CostOfDrug is an issue (drug given out)
  - a negative CostOfDrug is a return (drug sent back)
  - a zero CostOfDrug is ignored

Each return is offset against the patient's issues using these rules, in order,
until the return is fully covered:
  1. Same patient and drug, issued 0-14 days before the return
  2. Same patient and drug, any date
  3. Same patient, any drug
Within each rule the issue closest in date is used first.

Matched cost is taken off the issue, and its volume is reduced in proportion.
The output lists the issues that are left, plus any part of a return that
could not be matched.
"""

import csv
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import datetime

INPUT_FILE = "input.csv"
OUTPUT_FILE = "output_processed.csv"
INPUT_DATE_FORMAT = "%d/%m/%Y"
OUTPUT_DATE_FORMAT = "%Y-%m-%d"
MATCH_WINDOW_DAYS = 14
TOLERANCE = 1e-6  # amounts smaller than this count as zero
OUTPUT_COLUMNS = ["NHSNO", "DrugCode", "DateOfSupply", "CostOfDrug", "VolumeAdministered"]


@dataclass
class Supply:
    """One row of the input: an issue (positive cost) or a return (negative cost)."""

    nhs_no: str
    drug_code: str
    date: datetime
    cost: float
    volume: float

    @classmethod
    def from_csv_row(cls, row):
        return cls(
            nhs_no=row["NHSNO"],
            drug_code=row["DrugCode"],
            date=datetime.strptime(row["DateOfSupply"], INPUT_DATE_FORMAT),
            cost=float(row["CostOfDrug"]),
            volume=float(row["VolumeAdministered"]),
        )

    def to_csv_row(self):
        return {
            "NHSNO": self.nhs_no,
            "DrugCode": self.drug_code,
            "DateOfSupply": self.date.strftime(OUTPUT_DATE_FORMAT),
            "CostOfDrug": self.cost,
            "VolumeAdministered": self.volume,
        }


def load_issues_and_returns(path):
    """Read the input CSV and split its rows into issues and returns."""
    issues = []
    returns = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            supply = Supply.from_csv_row(row)
            if supply.cost > 0:
                issues.append(supply)
            elif supply.cost < 0:
                returns.append(supply)
    return issues, returns


def build_indexes(issues):
    """Group issues by (patient, drug) and by patient, each group in date order."""
    issues_by_patient_drug = defaultdict(list)
    issues_by_patient = defaultdict(list)
    for issue in sorted(issues, key=lambda issue: issue.date):
        issues_by_patient_drug[(issue.nhs_no, issue.drug_code)].append(issue)
        issues_by_patient[issue.nhs_no].append(issue)
    return issues_by_patient_drug, issues_by_patient


def find_candidates(issues, return_date, window_days=None):
    """
    Return the issues that still have cost left, closest in date to the return first.
    If window_days is given, only issues supplied 0 to window_days days before the
    return are included.
    """

    def days_before_return(issue):
        return (return_date - issue.date).days

    candidates = [issue for issue in issues if issue.cost > TOLERANCE]
    if window_days is not None:
        candidates = [
            issue for issue in candidates if 0 <= days_before_return(issue) <= window_days
        ]
    return sorted(candidates, key=lambda issue: abs(days_before_return(issue)))


def apply_matches(candidates, remaining_cost, remaining_vol):
    """
    Take cost from each candidate issue in turn until the return is covered.
    Returns the cost and volume of the return still left to match.
    """
    for issue in candidates:
        if remaining_cost <= TOLERANCE:
            break

        matched_cost = min(remaining_cost, issue.cost)
        proportion = matched_cost / issue.cost
        matched_vol = issue.volume * proportion

        issue.cost -= matched_cost
        issue.volume -= matched_vol

        remaining_cost -= matched_cost
        remaining_vol -= matched_vol

    return remaining_cost, remaining_vol


def match_return(return_row, issues_by_patient_drug, issues_by_patient):
    """
    Offset one return against the patient's issues, trying each rule in order.
    Returns the unmatched part of the return, or None if it was fully matched.
    """
    remaining_cost = abs(return_row.cost)
    remaining_vol = abs(return_row.volume)

    same_drug = issues_by_patient_drug.get((return_row.nhs_no, return_row.drug_code), [])
    same_patient = issues_by_patient.get(return_row.nhs_no, [])

    rules = [
        (same_drug, MATCH_WINDOW_DAYS),  # 1. same drug, within the window
        (same_drug, None),  # 2. same drug, any date
        (same_patient, None),  # 3. same patient, any drug
    ]

    for issues, window_days in rules:
        if remaining_cost <= TOLERANCE:
            break
        candidates = find_candidates(issues, return_row.date, window_days)
        remaining_cost, remaining_vol = apply_matches(candidates, remaining_cost, remaining_vol)

    if remaining_cost <= TOLERANCE:
        return None
    return replace(return_row, cost=-remaining_cost, volume=-remaining_vol)


def write_output(path, rows):
    """Write rows to CSV, sorted by patient, drug and date."""
    rows = sorted(rows, key=lambda row: (row.nhs_no, row.drug_code, row.date))
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=OUTPUT_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow(row.to_csv_row())


def main():
    issues, returns = load_issues_and_returns(INPUT_FILE)
    issues_by_patient_drug, issues_by_patient = build_indexes(issues)

    result_rows = []
    for return_row in returns:
        unmatched = match_return(return_row, issues_by_patient_drug, issues_by_patient)
        if unmatched is not None:
            result_rows.append(unmatched)

    result_rows += [issue for issue in issues if abs(issue.cost) > TOLERANCE]

    write_output(OUTPUT_FILE, result_rows)
    print("Processing complete. Output saved to:", OUTPUT_FILE)


if __name__ == "__main__":
    main()
