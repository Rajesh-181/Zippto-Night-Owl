"""Configuration and business constants for Zippto Night Owl analysis."""
from pathlib import Path
import json

BASE_DIR = Path(__file__).resolve().parent
RAW_DATA_DIR = BASE_DIR / "Datasets"
CLEAN_DATA_DIR = BASE_DIR / "data" / "cleaned"
DB_PATH = BASE_DIR / "data" / "zippto_clean.sqlite"
REPORTS_DIR = BASE_DIR / "reports"
SQL_DIR = BASE_DIR / "sql"
ASSETS_DIR = BASE_DIR / "assets"

for d in (CLEAN_DATA_DIR, REPORTS_DIR, SQL_DIR, ASSETS_DIR):
    d.mkdir(parents=True, exist_ok=True)

# Official business definitions (from questions.md & README.md)
DATA_START_DATE = "2026-08-03"      # Week 1 Monday (IST)
LAUNCH_TIMESTAMP = "2026-09-28 00:00:00"  # Week 9 Monday 00:00 IST
DATA_END_DATE = "2026-11-22"        # Week 16 Sunday (IST)
TOTAL_WEEKS = 16
POST_LAUNCH_NIGHTS = 56             # 8 weeks * 7 nights

NIGHT_START_HOUR = 0                # 00:00 IST inclusive
NIGHT_END_HOUR = 4                  # 04:00 IST exclusive (00:00-03:59:59)

# Standardized city mapping (after .strip())
CITY_MAP = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

def load_cost_sheet() -> dict:
    with open(RAW_DATA_DIR / "cost_sheet.json", "r", encoding="utf-8") as f:
        return json.load(f)

COST_SHEET = load_cost_sheet()
GROSS_MARGIN_RATE = float(COST_SHEET["gross_margin_on_goods"])
PACKAGING_COST_PER_ORDER = float(COST_SHEET["packaging_cost_per_order"])
NIGHT_STORE_COST_PER_STORE_NIGHT = float(COST_SHEET["night_store_cost_per_store_per_night_inr"])
