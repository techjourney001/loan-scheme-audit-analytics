"""Paths and audit settings."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
SQL_DIR = ROOT / "sql"
OUTPUT_DIR = ROOT / "output"
IMAGES_DIR = ROOT / "images"
RULES_FILE = ROOT / "rules.csv"

SEED = 2024
LOANS = 40_000

SAMPLE_SEED = 730  # written in the audit file, so anyone can draw the same sample again
RANDOM_SAMPLE = 180  # loans chosen in proportion to their value, for an estimate of the whole scheme
TARGETED_PER_LENDER = 10  # loans chosen because of what the checks found
CONFIDENCE = 0.95
