# M7: AI Judgment, Verification & Mistakes Caught

This section transparently documents how AI was used during the development of the **Zippto Night Owl** analysis, how every quantitative result was independently verified, and **real mistakes/issues caught and resolved** during development.

---

## 1. Where AI Was Used
AI assisted in:
- Rapid schema profiling and anomaly discovery across `orders.csv` (340,249 rows) and dimension tables.
- Writing modular Python pipelines (`src/data_cleaning.py`, `src/unit_economics.py`, `src/experiment_analysis.py`, `src/bonus_analytics.py`).
- Authoring ANSI SQL queries for all 12 business questions (`sql/all_12_questions.sql`).
- Designing the interactive 11-page Streamlit dashboard (`app.py`), PDF memo generator (`src/generate_pdfs.py`), and automated `pytest` suite (`tests/test_analysis.py`).

## 2. How AI-Generated Code & Numbers Were Verified
- **Dual-Engine Cross-Check:** Every official business question (Q1–Q12) was executed in **SQL (`sqlite3`)** and independently cross-checked in **Python (`pandas`)** using automated assertions (`assert abs(sql_val - py_val) < 0.05`).
- **Full Row-Count Conservation:** Verified that `duplicates (3,702) + test_orders (900) + refunds (10,005) + cancelled (8,661) + delivered_clean (316,981) == raw_rows (340,249)`.
- **Cartesian Store-Night Grid:** Verified that `16 night-enabled stores × 56 post-launch nights × ₹2,300 = ₹2,060,800` reconciles to the penny.
- **Automated Test Suite:** 14 automated tests in `tests/test_analysis.py` pass (`python -m pytest -v`).

## 3. Genuine Mistake #1 Caught During Development (Trailing Spaces in City Names)
- **What went wrong:** In the first draft of `CITY_MAP`, we standardized raw city names using `.str.lower().map(CITY_MAP)` without calling `.str.strip()`.
- **How it was discovered:** An automated data-integrity assertion (`assert orders_raw["city_clean"].isna().sum() == 0`) immediately failed, flagging **20,665 unmapped rows**.
- **Root cause:** Raw `orders.csv` contained trailing whitespace in `'bengaluru '` (11,624 rows) and `'hyderabad '` (9,041 rows).
- **How it was fixed:** Updated `standardize_city()` to call `.astype(str).str.strip().str.lower().map(CITY_MAP)`. Unmapped rows dropped from **20,665 → 0**, and 100% of orders matched `stores.csv` city labels (`city_store_mismatch_count == 0`).

## 4. Genuine Environment Issue #2 Caught & Solved (Blocked Native DLLs)
- **What went wrong:** Windows Application Control blocked loading native Cython DLLs for `duckdb` (`_duckdb`), `statsmodels.statespace` (`_cfa_simulation_smoother`), and `matplotlib`'s PDF backend (`fontTools.misc.bezierTools`).
- **How it was resolved:** Rather than relying on fragile workarounds, we switched cleanly to:
  1. Built-in `sqlite3` with ANSI SQL queries (fully DuckDB-compatible).
  2. Pure-NumPy additive Holt-Winters optimizer (`scipy.optimize.minimize`) + `scikit-learn` `Ridge` for Bonus B forecasting.
  3. Matplotlib `Agg` high-DPI PNG rendering wrapped cleanly into vector-sized PDFs via `Pillow`.

## 5. Where Human Judgment Was Essential
- Interpreting the **experiment result**: A naive glance at the aggregate **+14.85%** order lift might recommend keeping free delivery. Human analytical judgment required inspecting the **weekly novelty curve** (+36.57% in W9 collapsing to **−0.03%** in W16) alongside **unit economics** (−30.96% variable CM per user) to correctly recommend **ending free delivery immediately**.
- Choosing **Selective Continuation** (keeping near-breakeven Bengaluru/Mumbai, consolidating Hyderabad/Gurugram) instead of a knee-jerk blanket shutdown.
