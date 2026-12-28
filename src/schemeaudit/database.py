"""Load the records into DuckDB and run the checks."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

from schemeaudit.config import RAW_DIR, RULES_FILE, SQL_DIR

# Types are fixed, not guessed: a business number is text, and a date column with no dates is still a date column.
# file_evidence is left out on purpose. The checks must not see the paper files.
SOURCES = {
    "loans": {
        "loan_id": "VARCHAR",
        "business_no": "VARCHAR",
        "turnover": "DOUBLE",
        "amount": "DOUBLE",
        "interest_rate": "DOUBLE",
        "trading_since": "DATE",
        "approved_on": "DATE",
        "identity_checked_on": "DATE",
        "paid_on": "DATE",
    },
    "business_register": {"business_no": "VARCHAR", "dissolved_on": "DATE"},
    "claims": {
        "loan_id": "VARCHAR",
        "balance_owed": "DOUBLE",
        "claim_amount": "DOUBLE",
        "demand_on": "DATE",
        "claimed_on": "DATE",
    },
    "lender_returns": {"month": "VARCHAR", "amount_reported": "DOUBLE", "sent_on": "DATE"},
}


def build(raw_dir: Path = RAW_DIR) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    for name, columns in SOURCES.items():
        types = "{" + ", ".join(f"'{c}': '{t}'" for c, t in columns.items()) + "}"
        con.execute(
            f"CREATE TABLE {name} AS SELECT * FROM read_csv(?, header = true, types = {types})", [str(raw_dir / f"{name}.csv")]
        )
    con.execute(
        "CREATE TABLE rules AS SELECT * FROM read_csv(?, header = true, types = {'clause': 'VARCHAR'})", [str(RULES_FILE)]
    )
    for script in ("reconciliation", "exceptions", "status"):
        con.execute((SQL_DIR / f"{script}.sql").read_text(encoding="utf-8"))
    return con


def table(con: duckdb.DuckDBPyConnection, name: str, order: str) -> pd.DataFrame:
    return con.execute(f"SELECT * FROM {name} ORDER BY {order}").df()
