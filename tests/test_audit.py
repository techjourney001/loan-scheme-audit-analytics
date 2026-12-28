import numpy as np
import pandas as pd
import pytest
from openpyxl import load_workbook

from schemeaudit import database, generate, review, sampling, workbook


@pytest.fixture(scope="session")
def raw(tmp_path_factory):
    folder = tmp_path_factory.mktemp("raw")
    generate.write(folder, 12_000, seed=5)
    return folder


@pytest.fixture(scope="session")
def con(raw):
    return database.build(raw)


@pytest.fixture(scope="session")
def frames(con):
    return {
        n: database.table(con, n, o)
        for n, o in (
            ("loans", "loan_id"),
            ("rules", "rule_id"),
            ("status", "lender, rule_id"),
            ("exceptions", "rule_id, unit_id"),
            ("reconciliation", "lender, month"),
        )
    }


def found(frames, rule):
    return set(frames["exceptions"].query("rule_id == @rule")["unit_id"])


def test_loan_rules_match_a_separate_pandas_check(frames, raw):
    """Every loan rule written a second time, in another language, must find the same loans."""
    x = frames["loans"].merge(
        pd.read_csv(raw / "business_register.csv", dtype={"business_no": str}, parse_dates=["dissolved_on"]), on="business_no"
    )
    checks = {
        "R01": x["amount"] > 50_000,
        "R02": x["amount"] > 0.25 * x["turnover"] + 1,
        "R03": x["trading_since"] > "2020-03-01",
        "R05": (x["interest_rate"] - 2.5).abs() > 0.001,
        "R06": x["term_months"] > 120,
        "R07": x["identity_checked_on"] > x["paid_on"],
        "R08": x["dissolved_on"] <= x["paid_on"],
    }
    for rule, broken in checks.items():
        assert found(frames, rule) == set(x.loc[broken, "loan_id"]), rule
        assert broken.any(), rule
    later = x.sort_values(["paid_on", "loan_id"]).duplicated("business_no")
    assert found(frames, "R04") == set(x.sort_values(["paid_on", "loan_id"]).loc[later, "loan_id"])


def test_claim_rules_match_a_separate_pandas_check(frames, raw):
    c = pd.read_csv(raw / "claims.csv", parse_dates=["demand_on", "claimed_on"])
    assert found(frames, "R09") == set(c.loc[(c["claimed_on"] - c["demand_on"]).dt.days < 60, "claim_id"])
    assert found(frames, "R10") == set(c.loc[c["claim_amount"] > c["balance_owed"] + 1, "claim_id"])


def small(tmp_path, **changes):
    """One clean loan with chosen values, to test the edge of a rule."""
    loan = {
        "loan_id": "L1",
        "lender": "Alder Bank",
        "business_no": "00000001",
        "turnover": 200_000,
        "amount": 50_000,
        "interest_rate": 2.5,
        "term_months": 120,
        "trading_since": "2020-03-01",
        "approved_on": "2020-05-05",
        "identity_checked_on": "2020-05-06",
        "paid_on": "2020-05-06",
        **changes,
    }
    pd.DataFrame([loan]).to_csv(tmp_path / "loans.csv", index=False)
    pd.DataFrame([{"business_no": "00000001", "dissolved_on": "2020-05-07"}]).to_csv(
        tmp_path / "business_register.csv", index=False
    )
    pd.DataFrame(
        [
            {
                "claim_id": "G1",
                "loan_id": "L1",
                "balance_owed": 100.0,
                "demand_on": "2021-01-01",
                "claimed_on": "2021-03-02",
                "claim_amount": 100.0,
            }
        ]
    ).to_csv(tmp_path / "claims.csv", index=False)
    pd.DataFrame(
        [
            {
                "lender": "Alder Bank",
                "month": "2020-05",
                "loans_reported": 1,
                "amount_reported": loan["amount"],
                "sent_on": "2020-06-10",
            }
        ]
    ).to_csv(tmp_path / "lender_returns.csv", index=False)
    return set(database.build(tmp_path).execute("SELECT rule_id FROM exceptions").df()["rule_id"])


@pytest.mark.parametrize(
    "changes, broken",
    [
        ({}, set()),  # exactly on every limit is allowed
        ({"amount": 50_001, "turnover": 400_000}, {"R01"}),
        ({"turnover": 199_000}, {"R02"}),
        ({"trading_since": "2020-03-02"}, {"R03"}),
        ({"interest_rate": 2.75}, {"R05"}),
        ({"term_months": 121}, {"R06"}),
        ({"identity_checked_on": "2020-05-07"}, {"R07"}),
        ({"identity_checked_on": None}, {"R07"}),  # no record of a check counts as no check
    ],
)
def test_edges_of_each_rule(tmp_path, changes, broken):
    assert small(tmp_path, **changes) == broken


def test_status_follows_the_limits(frames):
    s = frames["status"]
    expected = np.select([s["breach_rate"] >= s["red"], s["breach_rate"] >= s["amber"]], ["Red", "Amber"], "Green")
    assert (s["status"] == expected).all()
    assert len(s) == 8 * 12
    assert s["breaches"].sum() == len(frames["exceptions"])


def test_records_reconcile_to_the_loans(frames):
    r = frames["reconciliation"]
    assert r["amount_in_records"].sum() == pytest.approx(frames["loans"]["amount"].sum())
    assert set(r.loc[r["difference_rate"].abs() > 0.005, "lender"]) == {"Maple Lending", "Cedar Bank"}


def test_same_seed_draws_the_same_sample(frames):
    a, b = (sampling.draw(frames["loans"], frames["exceptions"], frames["rules"], 1) for _ in range(2))
    pd.testing.assert_frame_equal(a, b)
    assert a["loan_id"].is_unique
    assert a["reason"].str.len().gt(0).all()
    assert not a.equals(sampling.draw(frames["loans"], frames["exceptions"], frames["rules"], 2))


def test_larger_loans_are_chosen_more_often(frames):
    loans = frames["loans"]
    large = loans["amount"] > loans["amount"].median()
    share = np.mean(
        [sampling.random_sample(loans, seed=s)["loan_id"].isin(loans.loc[large, "loan_id"]).mean() for s in range(30)]
    )
    assert share == pytest.approx(loans.loc[large, "amount"].sum() / loans["amount"].sum(), abs=0.03)


def test_upper_limit_with_no_errors_is_the_known_value():
    # No errors in 100 items at 95%: 1 - 0.05 ** (1 / 100)
    assert sampling.upper_limit(np.zeros(100), 100) == pytest.approx(1 - 0.05**0.01)
    assert sampling.upper_limit(np.array([1.0] + [0.0] * 99), 100) == pytest.approx(0.0466, abs=0.0002)


def test_estimate_ignores_targeted_files():
    r = pd.DataFrame(
        {"sample": ["Random"] * 4 + ["Targeted"] * 4, "amount": 100.0, "supported_amount": [100, 100, 100, 60, 0, 0, 0, 0]}
    )
    e = sampling.estimate(r, 1_000)
    assert e["error_rate"] == pytest.approx(0.10) and e["estimated_error"] == 100


def test_a_missing_file_stops_the_review(tmp_path):
    pd.DataFrame({"loan_id": ["L1"], "supported_amount": [5.0]}).to_csv(tmp_path / "file_evidence.csv", index=False)
    sample = pd.DataFrame({"loan_id": ["L2"], "amount": [10.0]})
    with pytest.raises(ValueError, match="no file"):
        review.open_files(sample, tmp_path)


def test_checks_cannot_see_the_files(con):
    assert "file_evidence" not in con.execute("SELECT table_name FROM information_schema.tables").df()["table_name"].tolist()


def test_workbook_has_formulas_and_every_exception(frames, raw, tmp_path):
    reviewed = review.open_files(sampling.draw(frames["loans"], frames["exceptions"], frames["rules"], 1), raw)
    total = frames["loans"]["amount"].sum()
    path = tmp_path / "w.xlsx"
    workbook.write(
        path,
        frames["rules"],
        frames["status"],
        frames["exceptions"],
        reviewed,
        frames["reconciliation"],
        sampling.estimate(reviewed, total),
        total,
    )
    wb = load_workbook(path)
    assert wb.sheetnames[0] == "Summary"
    assert wb["Exceptions"].max_row == len(frames["exceptions"]) + 3
    assert wb["Status"]["H4"].value.startswith("=IF(")
