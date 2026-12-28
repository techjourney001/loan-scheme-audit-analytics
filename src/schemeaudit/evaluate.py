"""Can the sample be trusted? Draw it many times and compare the estimate with the true error.

python -m schemeaudit.evaluate --draws 1000
"""

from __future__ import annotations

import argparse
import json

import numpy as np

from schemeaudit import database, sampling
from schemeaudit.config import OUTPUT_DIR, SAMPLE_SEED
from schemeaudit.generate import simulate


def evaluate(draws: int) -> dict:
    data = simulate()
    loans = data["loans"].merge(data["file_evidence"], on="loan_id")
    total = loans["amount"].sum()
    truth = float((loans["amount"] - loans["supported_amount"]).sum() / total)
    supported = loans.set_index("loan_id")["supported_amount"]
    rates, limits = [], []
    for seed in range(1, draws + 1):
        s = sampling.random_sample(loans, seed=seed)
        r = sampling.estimate(s.assign(supported_amount=s["loan_id"].map(supported)), total)
        rates.append(r["error_rate"])
        limits.append(r["upper_limit_rate"])
    # The targeted sample does not depend on the seed much; one draw shows how far it would mislead.
    con = database.build()
    sample = sampling.draw(
        database.table(con, "loans", "loan_id"),
        database.table(con, "exceptions", "rule_id, unit_id"),
        database.table(con, "rules", "rule_id"),
        SAMPLE_SEED,
    )
    mixed = sample.assign(supported_amount=sample["loan_id"].map(supported))
    return {
        "draws": draws,
        "true_error_rate": round(truth, 4),
        "average_estimate": round(float(np.mean(rates)), 4),
        "upper_limit_covers_truth": round(float(np.mean(np.array(limits) >= truth)), 3),
        "average_upper_limit": round(float(np.mean(limits)), 4),
        "estimate_with_targeted_items": round(float((1 - mixed["supported_amount"] / mixed["amount"]).mean()), 4),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--draws", type=int, default=1000)
    result = evaluate(parser.parse_args().draws)
    (OUTPUT_DIR / "evaluation.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
