"""Run the audit: records, checks, sample, file review, workbook and charts.

python -m schemeaudit.run
"""

from __future__ import annotations

import json

from schemeaudit import charts, database, generate, review, sampling, workbook
from schemeaudit.config import OUTPUT_DIR, SAMPLE_SEED


def main() -> None:
    (OUTPUT_DIR / "model").mkdir(parents=True, exist_ok=True)
    print("1/4 Creating records")
    generate.write()
    print("2/4 Testing every loan, claim and return against 12 rules")
    con = database.build()
    loans, rules = database.table(con, "loans", "loan_id"), database.table(con, "rules", "rule_id")
    status = database.table(con, "status", "lender, rule_id")
    exceptions = database.table(con, "exceptions", "rule_id, unit_id")
    reconciliation = database.table(con, "reconciliation", "lender, month")
    print("3/4 Drawing the sample and reviewing the files")
    sample = sampling.draw(loans, exceptions, rules, SAMPLE_SEED)
    reviewed = review.open_files(sample)
    total = float(loans["amount"].sum())
    result = sampling.estimate(reviewed, total)
    print("4/4 Writing the workbook and charts")
    status.round(5).to_csv(OUTPUT_DIR / "status.csv", index=False)
    reviewed.to_csv(OUTPUT_DIR / "file_review.csv", index=False)
    reconciliation.round(5).to_csv(OUTPUT_DIR / "reconciliation.csv", index=False)
    for name, frame in (
        ("loans", loans),
        ("exceptions", exceptions),
        ("rules", rules),
        ("lenders", status[["lender"]].drop_duplicates()),
    ):
        frame.to_csv(OUTPUT_DIR / "model" / f"{name}.csv", index=False)
    workbook.write(OUTPUT_DIR / "audit_workbook.xlsx", rules, status, exceptions, reviewed, reconciliation, result, total)

    second = exceptions[exceptions["rule_id"] == "R04"]
    hidden = second.apply(lambda e: not e["finding"].endswith(e["lender"]), axis=1)
    targeted = reviewed[reviewed["sample"] == "Targeted"]
    summary = {
        "loans": len(loans),
        "money_lent": round(total),
        "breaches": len(exceptions),
        "loans_with_a_breach": int(exceptions["loan_id"].nunique()),
        "status": status["status"].value_counts().to_dict(),
        "critical_red": int(((status["status"] == "Red") & status["critical"]).sum()),
        "second_loans": len(second),
        "second_loans_no_single_lender_could_see": int(hidden.sum()),
        "file_review": result,
        "targeted_files": {"items": len(targeted), "items_with_errors": int((targeted["result"] != "Supported").sum())},
    }
    (OUTPUT_DIR / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    charts.matrix(status, "Elm Capital breaks the most rules, and each lender has its own weak point")
    charts.count_or_rate(status, "Cedar Bank has the most breaches. Elm Capital breaks the rules most often.")
    charts.estimate(result, "Mixing in targeted files would overstate the error rate")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
