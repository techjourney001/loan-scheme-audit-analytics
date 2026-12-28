"""Choose the loans to open, and estimate the error in the whole scheme from the random part.

Two samples with two purposes:
  random    chosen in proportion to value (monetary unit sampling). Supports an estimate of the whole scheme.
  targeted  chosen because the checks found something. Finds problems, and must never be used for an estimate.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import beta

from schemeaudit.config import CONFIDENCE, RANDOM_SAMPLE, TARGETED_PER_LENDER


def random_sample(loans: pd.DataFrame, size: int = RANDOM_SAMPLE, seed: int = 0) -> pd.DataFrame:
    """Every £1 has the same chance: random order, random start, then a fixed step in pounds."""
    rng = np.random.default_rng(seed)
    order = loans.sort_values("loan_id").iloc[rng.permutation(len(loans))]
    step = order["amount"].sum() / size
    points = rng.uniform(0, step) + step * np.arange(size)
    chosen = np.searchsorted(order["amount"].cumsum().to_numpy(), points)
    out = order.iloc[chosen][["loan_id", "lender", "amount"]].reset_index(drop=True)
    # Loans are at most £55,000 and the step is far larger, so no loan can be hit twice.
    return out.assign(sample="Random", reason=f"Chosen by value, one pound in every {step:,.0f}")


def targeted_sample(
    loans: pd.DataFrame, exceptions: pd.DataFrame, rules: pd.DataFrame, exclude: set[str], per_lender: int = TARGETED_PER_LENDER
) -> pd.DataFrame:
    """For each lender, the loans with the most critical breaches, then the largest value involved."""
    e = exceptions[exceptions["loan_id"].notna()].merge(rules[["rule_id", "critical", "rule"]], on="rule_id")
    g = (
        e.groupby("loan_id")
        .agg(
            critical=("critical", "sum"),
            breaches=("rule_id", "count"),
            value=("value_at_risk", "sum"),
            reason=("rule", lambda s: "; ".join(sorted(set(s)))),
        )
        .reset_index()
    )
    g = g[~g["loan_id"].isin(exclude)].merge(loans[["loan_id", "lender", "amount"]], on="loan_id")
    g = g.sort_values(["lender", "critical", "breaches", "value", "loan_id"], ascending=[True, False, False, False, True])
    return g.groupby("lender").head(per_lender)[["loan_id", "lender", "amount", "reason"]].assign(sample="Targeted")


def draw(loans: pd.DataFrame, exceptions: pd.DataFrame, rules: pd.DataFrame, seed: int) -> pd.DataFrame:
    first = random_sample(loans, seed=seed)
    second = targeted_sample(loans, exceptions, rules, set(first["loan_id"]))
    both = pd.concat([first, second], ignore_index=True)
    both.insert(0, "item", range(1, len(both) + 1))
    return both[["item", "sample", "loan_id", "lender", "amount", "reason"]]


def upper_limit(taints: np.ndarray, size: int, confidence: float = CONFIDENCE) -> float:
    """Stringer bound: the highest error rate that is still reasonable, given the errors found."""
    t = np.sort(taints[taints > 0])[::-1]

    def rate(k: int) -> float:
        return float(beta.ppf(confidence, k + 1, size - k))

    bound = rate(0)
    for k, taint in enumerate(t, start=1):
        bound += (rate(k) - rate(k - 1)) * taint
    return bound


def estimate(reviewed: pd.DataFrame, total: float) -> dict:
    """Unsupported lending in the whole scheme. Uses the random items only."""
    r = reviewed[reviewed["sample"] == "Random"]
    taints = (1 - r["supported_amount"] / r["amount"]).clip(lower=0).to_numpy()
    rate, limit = float(taints.mean()), upper_limit(taints, len(r))
    everything = (1 - reviewed["supported_amount"] / reviewed["amount"]).clip(lower=0)
    return {
        "items": len(r),
        "items_with_errors": int((taints > 0.005).sum()),
        "error_rate": round(rate, 4),
        "upper_limit_rate": round(float(limit), 4),
        "estimated_error": round(rate * total),
        "upper_limit": round(limit * total),
        "rate_if_targeted_items_were_mixed_in": round(float(everything.mean()), 4),
    }
