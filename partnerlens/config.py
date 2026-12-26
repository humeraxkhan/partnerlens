"""Settings used across the project. Change limits here, not inside the code."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
REPORT_DIR = ROOT / "reports"
LOG_DIR = ROOT / "logs"
DB_PATH = DATA_DIR / "partnerlens.db"
RAW_CSV = DATA_DIR / "bordereaux_raw.csv"
PARTNERS_CSV = DATA_DIR / "partners.csv"
FX_CSV = DATA_DIR / "fx_rates.csv"
PLANTED_CSV = DATA_DIR / "planted_issues.csv"
AUDIT_LOG = LOG_DIR / "audit.jsonl"

REPORTING_CURRENCY = "USD"
VALID_CURRENCIES = ("USD", "GBP", "EUR")

YEARS = (2023, 2024, 2025)
LATEST_YEAR = 2025

# Concentration limits, as a share of the latest year's premium.
# A breach is only ever flagged for a person. The AI never decides what to do.
LIMITS = {"line_of_business": 0.30, "region": 0.25, "partner_name": 0.20}
ESCALATE = "ESCALATE TO A HUMAN"
