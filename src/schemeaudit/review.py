"""The file review. Opens the evidence for sampled loans only, as an auditor would."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from schemeaudit.config import RAW_DIR


def open_files(sample: pd.DataFrame, raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    evidence = pd.read_csv(raw_dir / "file_evidence.csv")
    out = sample.merge(evidence, on="loan_id", how="left", validate="one_to_one")
    if out["supported_amount"].isna().any():
        raise ValueError("A sampled loan has no file. Record it as an error, do not replace it with another loan.")
    out["result"] = (out["amount"] - out["supported_amount"] > 1).map({True: "Not fully supported", False: "Supported"})
    return out
