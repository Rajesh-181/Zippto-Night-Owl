"""Read-only loader for raw Zippto Night Owl datasets."""
import pandas as pd
from config import RAW_DATA_DIR


def load_raw_tables() -> dict:
    """Load all raw CSV tables without modifying them."""
    return {
        "orders": pd.read_csv(RAW_DATA_DIR / "orders.csv", low_memory=False),
        "customers": pd.read_csv(RAW_DATA_DIR / "customers.csv"),
        "stores": pd.read_csv(RAW_DATA_DIR / "stores.csv"),
        "riders": pd.read_csv(RAW_DATA_DIR / "riders.csv"),
        "experiment_assignment": pd.read_csv(RAW_DATA_DIR / "experiment_assignment.csv"),
        "cost_rider_by_hour": pd.read_csv(RAW_DATA_DIR / "cost_rider_by_hour.csv"),
    }
