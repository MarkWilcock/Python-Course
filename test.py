import csv
from datetime import datetime
from collections import defaultdict
 
input_file = "input.csv"
output_file = "output_processed.csv"
 
# =====================================================
# LOAD DATA
# =====================================================
 
rows = []
 
with open(input_file, newline='', encoding='utf-8-sig') as f:
    reader = csv.DictReader(f)
 
    for r in reader:
        r['DateOfSupply'] = datetime.strptime(
            r['DateOfSupply'],
            "%d/%m/%Y"
        )
        r['CostOfDrug'] = float(r['CostOfDrug'])
        r['VolumeAdministered'] = float(r['VolumeAdministered'])
 
        rows.append(r)
 
# =====================================================
# SPLIT ISSUES / RETURNS
# =====================================================
 
issues = []
returns = []
 
for r in rows:
    if r['CostOfDrug'] > 0:
        issues.append(r.copy())
    elif r['CostOfDrug'] < 0:
        returns.append(r.copy())
 
# =====================================================
# BUILD INDEXES
# =====================================================
 
drug_index = defaultdict(list)
nhs_index = defaultdict(list)
 
for issue in issues:
 
    drug_index[
        (issue['NHSNO'], issue['DrugCode'])
    ].append(issue)
 
    nhs_index[
        issue['NHSNO']
    ].append(issue)
 
# Sort indexed lists by date
 
for key in drug_index:
    drug_index[key].sort(
        key=lambda x: x['DateOfSupply']
    )
 
for key in nhs_index:
    nhs_index[key].sort(
        key=lambda x: x['DateOfSupply']
    )
 
# =====================================================
# MATCHING FUNCTION
# =====================================================
 
def apply_matches(
    ret,
    candidates,
    remaining_cost,
    remaining_vol
):
    """
    Match return against candidate issues.
    """
 
    for issue in candidates:
 
        if remaining_cost <= 0:
            break
 
        if issue['CostOfDrug'] <= 0:
            continue
 
        original_cost = issue['CostOfDrug']
 
        take_cost = min(
            remaining_cost,
            issue['CostOfDrug']
        )
 
        proportion = take_cost / original_cost
 
        take_vol = (
            issue['VolumeAdministered']
            * proportion
        )
 
        issue['CostOfDrug'] -= take_cost
        issue['VolumeAdministered'] -= take_vol
 
        remaining_cost -= take_cost
        remaining_vol -= take_vol
 
    return remaining_cost, remaining_vol
 
# =====================================================
# PROCESS RETURNS
# =====================================================
 
result_rows = []
 
for ret in returns:
 
    remaining_cost = abs(ret['CostOfDrug'])
    remaining_vol = abs(ret['VolumeAdministered'])
 
    key = (
        ret['NHSNO'],
        ret['DrugCode']
    )
 
    ret_date = ret['DateOfSupply']
 
    # -------------------------------------------------
    # PRIORITY 1
    # Same NHSNO + DrugCode within 14 days
    # -------------------------------------------------
 
    same_drug = drug_index.get(key, [])
 
    candidates = []
 
    for issue in same_drug:
 
        if issue['CostOfDrug'] <= 0:
            continue
 
        diff = (
            ret_date - issue['DateOfSupply']
        ).days
 
        if 0 <= diff <= 14:
            candidates.append(
                (diff, issue)
            )
 
    candidates.sort(key=lambda x: x[0])
 
    remaining_cost, remaining_vol = apply_matches(
        ret,
        [c[1] for c in candidates],
        remaining_cost,
        remaining_vol
    )
 
    # -------------------------------------------------
    # PRIORITY 2
    # Same NHSNO + DrugCode closest date
    # -------------------------------------------------
 
    if remaining_cost > 0:
 
        candidates = []
 
        for issue in same_drug:
 
            if issue['CostOfDrug'] <= 0:
                continue
 
            diff = abs(
                (
                    ret_date
                    - issue['DateOfSupply']
                ).days
            )
 
            candidates.append(
                (diff, issue)
            )
 
        candidates.sort(key=lambda x: x[0])
 
        remaining_cost, remaining_vol = apply_matches(
            ret,
            [c[1] for c in candidates],
            remaining_cost,
            remaining_vol
        )
 
    # -------------------------------------------------
    # PRIORITY 3
    # Same NHSNO closest date
    # -------------------------------------------------
 
    if remaining_cost > 0:
 
        candidates = []
 
        for issue in nhs_index.get(
            ret['NHSNO'],
            []
        ):
 
            if issue['CostOfDrug'] <= 0:
                continue
 
            diff = abs(
                (
                    ret_date
                    - issue['DateOfSupply']
                ).days
            )
 
            candidates.append(
                (diff, issue)
            )
 
        candidates.sort(key=lambda x: x[0])
 
        remaining_cost, remaining_vol = apply_matches(
            ret,
            [c[1] for c in candidates],
            remaining_cost,
            remaining_vol
        )
 
    # -------------------------------------------------
    # UNMATCHED RETURN
    # -------------------------------------------------
 
    if remaining_cost > 0:
 
        unmatched = ret.copy()
 
        unmatched['CostOfDrug'] = -remaining_cost
        unmatched['VolumeAdministered'] = -remaining_vol
 
        result_rows.append(unmatched)
 
# =====================================================
# REMAINING ISSUES
# =====================================================
 
for issue in issues:
 
    if abs(issue['CostOfDrug']) > 0.000001:
        result_rows.append(issue)
 
# =====================================================
# OUTPUT
# =====================================================
 
result_rows.sort(
    key=lambda x: (
        x['NHSNO'],
        x['DrugCode'],
        x['DateOfSupply']
    )
)
 
with open(
    output_file,
    "w",
    newline='',
    encoding='utf-8'
) as f:
 
    writer = csv.DictWriter(
        f,
        fieldnames=result_rows[0].keys()
    )
 
    writer.writeheader()
 
    for r in result_rows:
 
        out = r.copy()
 
        out['DateOfSupply'] = (
            out['DateOfSupply']
            .strftime("%Y-%m-%d")
        )
 
        writer.writerow(out)
 
print(
    "Processing complete. Output saved to:",
    output_file)
