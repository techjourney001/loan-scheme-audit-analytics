"""Create fictional lender records with known breaches, and the file evidence an auditor would find.

`file_evidence.csv` stands for the paper file. Only the review step may open it, and only for sampled loans.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from schemeaudit.config import LOANS, RAW_DIR, SEED

LENDERS = ["Alder Bank", "Birch Finance", "Cedar Bank", "Elm Capital", "Hazel Bank", "Maple Lending", "Oak Bank", "Rowan Finance"]
SHARE = [0.27, 0.05, 0.20, 0.07, 0.16, 0.06, 0.14, 0.05]
# How often each lender breaks a rule. Lenders are not equally careful, and not careless in the same way.
RATES = {
    "R02": [0.004, 0.012, 0.005, 0.045, 0.006, 0.008, 0.004, 0.018],
    "R03": [0.002, 0.004, 0.001, 0.018, 0.002, 0.006, 0.001, 0.003],
    "R05": [0.001, 0.001, 0.026, 0.002, 0.001, 0.001, 0.001, 0.007],
    "R06": [0.001, 0.002, 0.001, 0.003, 0.001, 0.001, 0.001, 0.002],
    "R07": [0.004, 0.036, 0.005, 0.020, 0.004, 0.006, 0.003, 0.005],
    "R08": [0.0003, 0.001, 0.0002, 0.006, 0.0003, 0.0005, 0.0002, 0.0008],
    "R09": [0.010, 0.012, 0.008, 0.030, 0.075, 0.010, 0.008, 0.012],
    "R10": [0.004, 0.005, 0.003, 0.035, 0.004, 0.006, 0.003, 0.004],
}
# Turnover evidence that is missing or does not support the loan: visible in the paper file only.
FILE_ERROR = [0.030, 0.060, 0.025, 0.140, 0.030, 0.050, 0.020, 0.060]
CUT_OFF = pd.Timestamp("2020-03-01")
MONTHS = pd.period_range("2020-05", "2021-04", freq="M")


def simulate(n: int = LOANS, seed: int = SEED) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    who = rng.choice(len(LENDERS), n, p=SHARE)

    def breach(rule: str) -> np.ndarray:
        return rng.random(n) < np.array(RATES[rule])[who]

    turnover = np.round(np.clip(rng.lognormal(11.6, 0.9, n), 8_000, 5_000_000), 0)
    amount = np.round(np.clip(turnover * rng.uniform(0.12, 0.25, n), 2_000, 50_000) / 100) * 100
    amount = np.minimum(amount, np.floor(turnover * 0.25))
    too_big = breach("R02") & (turnover < 150_000)
    amount = np.where(too_big, np.round(np.minimum(turnover * rng.uniform(0.30, 0.60, n), 50_000), 0), amount)
    over_limit = rng.random(n) < 0.0004
    amount = np.where(over_limit, 55_000, amount)
    turnover = np.where(over_limit, 400_000, turnover)

    approved = pd.Timestamp("2020-05-04") + pd.to_timedelta(np.clip(rng.gamma(1.8, 45, n), 0, 340).astype(int), unit="D")
    paid = approved + pd.to_timedelta(rng.integers(1, 12, n), unit="D")
    checked = approved - pd.to_timedelta(rng.integers(0, 5, n), unit="D")
    early = breach("R07")
    checked = checked.where(~early, paid + pd.to_timedelta(rng.integers(1, 25, n), unit="D"))
    started = CUT_OFF - pd.to_timedelta(rng.integers(30, 7_000, n), unit="D")
    started = started.where(~breach("R03"), CUT_OFF + pd.to_timedelta(rng.integers(1, 120, n), unit="D"))
    dissolved = pd.Series(pd.NaT, index=range(n), dtype="datetime64[ns]")
    gone = breach("R08")
    dissolved[gone] = (paid - pd.to_timedelta(rng.integers(5, 200, n), unit="D"))[gone]

    loans = pd.DataFrame(
        {
            "loan_id": [f"L{i:06d}" for i in range(1, n + 1)],
            "lender": np.array(LENDERS)[who],
            "business_no": [f"{i:08d}" for i in 10_000_000 + np.arange(n)],
            "turnover": turnover,
            "amount": amount,
            "interest_rate": np.where(breach("R05"), 2.75, 2.50),
            "term_months": np.where(breach("R06"), 144, rng.choice([72, 120], n, p=[0.8, 0.2])),
            "trading_since": started,
            "approved_on": approved,
            "identity_checked_on": checked,
            "paid_on": paid,
        }
    )
    # One business, two loans, often at two lenders. No single lender can see this.
    pairs = rng.choice(n, (150, 2), replace=False)
    for column in ("business_no", "turnover", "trading_since"):
        loans.loc[pairs[:, 1], column] = loans.loc[pairs[:, 0], column].to_numpy()
    loans.loc[pairs[:, 1], "amount"] = np.minimum(
        loans.loc[pairs[:, 1], "amount"], np.floor(loans.loc[pairs[:, 1], "turnover"] * 0.25)
    )
    dissolved[pairs[:, 1]] = pd.NaT
    dissolved[pairs[:, 0]] = pd.NaT
    register = pd.DataFrame({"business_no": loans["business_no"], "dissolved_on": dissolved.to_numpy()}).drop_duplicates(
        "business_no"
    )

    c = loans[rng.random(n) < 0.09].reset_index(drop=True)
    k, cw = len(c), np.array([LENDERS.index(x) for x in c["lender"]])
    owed = (c["amount"] * rng.uniform(0.70, 1.0, k)).round(2)
    fast = rng.random(k) < np.array(RATES["R09"])[cw]
    over = rng.random(k) < np.array(RATES["R10"])[cw]
    demand = c["paid_on"] + pd.to_timedelta(rng.integers(390, 700, k), unit="D")
    claims = pd.DataFrame(
        {
            "claim_id": [f"G{i:05d}" for i in range(1, k + 1)],
            "loan_id": c["loan_id"],
            "balance_owed": owed,
            "demand_on": demand,
            "claimed_on": demand + pd.to_timedelta(np.where(fast, rng.integers(5, 60, k), rng.integers(60, 200, k)), unit="D"),
            "claim_amount": np.where(over, owed * rng.uniform(1.02, 1.15, k), owed).round(2),
        }
    )

    loans["month"] = loans["paid_on"].dt.to_period("M").astype(str)
    returns = (
        loans.groupby(["lender", "month"])["amount"]
        .agg(["count", "sum"])
        .reindex(pd.MultiIndex.from_product([LENDERS, MONTHS.astype(str)], names=["lender", "month"]), fill_value=0)
        .reset_index()
        .rename(columns={"count": "loans_reported", "sum": "amount_reported"})
    )
    due = returns["month"].map(lambda m: pd.Period(m).end_time.normalize() + pd.Timedelta(days=10))
    slow = np.where(returns["lender"] == "Rowan Finance", 0.40, 0.04)
    delay = np.where(rng.random(len(returns)) < slow, rng.integers(1, 20, len(returns)), -rng.integers(0, 9, len(returns)))
    returns["sent_on"] = due + pd.to_timedelta(delay, unit="D")
    wrong = (returns["lender"] == "Maple Lending") & returns["month"].isin(["2020-08", "2020-09", "2020-12"]) | (
        (returns["lender"] == "Cedar Bank") & (returns["month"] == "2020-07")
    )
    returns["amount_reported"] = returns["amount_reported"].where(~wrong, (returns["amount_reported"] * 1.034).round(0))

    # Files are worse where the records already break a rule, so targeted loans overstate the error rate.
    suspect = (loans["amount"] > loans["turnover"] * 0.25 + 1) | (loans["trading_since"] > CUT_OFF) | early
    bad = rng.random(n) < np.array(FILE_ERROR)[who] + 0.40 * suspect
    share = np.where(rng.random(n) < 0.5, 1.0, rng.uniform(0.1, 0.9, n))
    evidence = pd.DataFrame(
        {"loan_id": loans["loan_id"], "supported_amount": np.where(bad, loans["amount"] * (1 - share), loans["amount"]).round(2)}
    )
    return {
        "loans": loans.drop(columns="month"),
        "business_register": register,
        "claims": claims,
        "lender_returns": returns,
        "file_evidence": evidence,
    }


def write(raw_dir: Path = RAW_DIR, n: int = LOANS, seed: int = SEED) -> None:
    raw_dir.mkdir(parents=True, exist_ok=True)
    for name, frame in simulate(n, seed).items():
        frame.to_csv(raw_dir / f"{name}.csv", index=False)
