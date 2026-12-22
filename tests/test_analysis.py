"""Automated validation test suite for Zippto Night Owl analysis.

Run with: pytest -v
"""
import json
import sqlite3
import pandas as pd
import pytest

from config import DB_PATH, CLEAN_DATA_DIR, REPORTS_DIR, RAW_DATA_DIR
from src.bonus_analytics import execute_safe_readonly_sql


@pytest.fixture(scope="module")
def orders():
    return pd.read_csv(CLEAN_DATA_DIR / "orders_delivered_clean.csv")


@pytest.fixture(scope="module")
def store_nights():
    return pd.read_csv(CLEAN_DATA_DIR / "store_nights_grid.csv")


@pytest.fixture(scope="module")
def audit():
    with open(CLEAN_DATA_DIR / "audit_summary.json", "r", encoding="utf-8") as f:
        return json.load(f)


# --- DATA QUALITY TESTS ---
def test_no_duplicate_order_ids(orders):
    assert orders["order_id"].duplicated().sum() == 0


def test_only_canonical_cities(orders):
    expected = {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
    assert set(orders["city"].unique()) == expected


def test_no_test_orders(orders):
    assert (orders["customer_id"] == "C_TEST_QA").sum() == 0


def test_delivered_only_and_positive_gmv(orders):
    assert (orders["status"] == "DELIVERED").all()
    assert (orders["gmv"] > 0).all()


def test_night_classification_ist(orders):
    night_hours = set(orders.loc[orders["is_night"] == 1, "order_hour"].unique())
    day_hours = set(orders.loc[orders["is_night"] == 0, "order_hour"].unique())
    assert night_hours.issubset({0, 1, 2, 3})
    assert day_hours.isdisjoint({0, 1, 2, 3})


def test_no_pre_launch_night_orders(orders):
    assert ((orders["since_launch"] == 0) & (orders["is_night"] == 1)).sum() == 0


def test_all_night_orders_from_night_enabled_stores(orders):
    assert ((orders["is_night"] == 1) & (orders["store_night_enabled"] == 0)).sum() == 0


def test_refund_reconciliation(orders, audit):
    assert int(orders["refund_count"].sum()) == audit["refund_rows_separated"]
    assert abs(orders["refund_amount"].sum() - audit["total_refund_gmv"]) < 0.05


def test_raw_row_reconciliation(audit):
    total_accounted = (
        audit["duplicate_order_id_rows_removed"]
        + audit["test_rows_removed_after_dedup"]
        + audit["refund_rows_separated"]
        + audit["cancelled_rows_excluded"]
        + audit["delivered_orders_clean"]
    )
    assert total_accounted == audit["raw_rows"]


# --- FINANCIAL / UNIT ECONOMICS TESTS ---
def test_store_nights_grid_complete(store_nights):
    assert len(store_nights) == 16 * 56  # 896 store-nights
    assert abs(store_nights["night_store_cost"].sum() - 2_060_800.0) < 0.01


def test_unit_economics_reconciles_to_sql(orders, store_nights):
    post_night = orders[(orders["since_launch"] == 1) & (orders["is_night"] == 1)]
    py_net_rev = (0.22 * (post_night["gmv"] - post_night["discount"]) + post_night["delivery_fee"]).sum()
    py_cm = py_net_rev - post_night["rider_cost_per_order"].sum() - post_night["packaging_cost"].sum() - store_nights["night_store_cost"].sum()

    df_summary = pd.read_csv(REPORTS_DIR / "unit_economics_summary.csv")
    row_n = df_summary[df_summary["segment"] == "Night"].iloc[0]
    assert abs(py_cm - row_n["cm_official_total"]) < 0.05


# --- ANALYTICAL & EXPERIMENT TESTS ---
def test_all_12_answers_generated_and_passed():
    ans = pd.read_csv(REPORTS_DIR / "answer_table.csv")
    assert len(ans) == 12
    assert (ans["python_verified"] == "PASS").all()


def test_experiment_srm_and_assignment():
    with open(REPORTS_DIR / "experiment_summary.json", "r", encoding="utf-8") as f:
        exp_sum = json.load(f)
    assert exp_sum["randomization"]["total_assigned"] == 42000
    assert exp_sum["randomization"]["srm_p_value"] > 0.01


# --- BONUS C SAFETY TEST ---
def test_readonly_sql_blocks_destructive_queries():
    _, err1 = execute_safe_readonly_sql("DROP TABLE orders_clean;")
    assert err1 is not None
    _, err2 = execute_safe_readonly_sql("DELETE FROM orders_clean WHERE 1=1;")
    assert err2 is not None
    df, err3 = execute_safe_readonly_sql("SELECT COUNT(*) AS n FROM orders_clean")
    assert err3 is None and int(df.iloc[0, 0]) == 316981
