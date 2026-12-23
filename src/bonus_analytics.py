"""Bonus A, B, and C analytics:
- Bonus A: Night users' daytime behaviour (cohort comparison, clearly non-causal)
- Bonus B: 4-week night demand forecast (daily & weekly, time-based validation, prediction intervals)
- Bonus C: Safe read-only SQL query engine for Ask the Data AI chat
"""
import json
import re
import sqlite3
import numpy as np
import pandas as pd
from scipy import stats
from scipy.optimize import minimize
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error

from config import DB_PATH, REPORTS_DIR


# ---------------------------------------------------------------------------
# BONUS A: Night Users' Daytime Behaviour
# ---------------------------------------------------------------------------
def compute_bonus_a() -> dict:
    conn = sqlite3.connect(DB_PATH)
    orders = pd.read_sql_query("SELECT * FROM orders_clean", conn)
    cust = pd.read_sql_query("SELECT * FROM customers", conn)
    conn.close()

    post = orders[orders["since_launch"] == 1].copy()
    pre = orders[orders["since_launch"] == 0].copy()

    # Classify customers based on post-launch night orders
    night_cust_ids = set(post.loc[post["is_night"] == 1, "customer_id"].unique())
    all_users = cust[["customer_id", "city", "signup_date"]].copy()
    all_users["is_night_user"] = all_users["customer_id"].isin(night_cust_ids).astype(int)
    all_users["cohort"] = np.where(all_users["is_night_user"] == 1, "Night User (>=1 night order)", "Day-Only / Non-Night User")

    # Post-launch daytime activity
    post_day = post[post["is_night"] == 0].groupby("customer_id", as_index=False).agg(
        post_day_orders=("order_id", "count"),
        post_day_gmv=("gmv", "sum"),
        post_day_cm=("cm_pre_store_cost", "sum"),
    )
    # Post-launch night activity
    post_night = post[post["is_night"] == 1].groupby("customer_id", as_index=False).agg(
        post_night_orders=("order_id", "count"),
        post_night_gmv=("gmv", "sum"),
    )
    # Pre-launch activity (baseline check for selection bias!)
    pre_agg = pre.groupby("customer_id", as_index=False).agg(
        pre_orders=("order_id", "count"),
        pre_gmv=("gmv", "sum"),
    )

    # Retention: active in both early post-launch (W9-W12) and late post-launch (W13-W16)
    early_active = set(post.loc[post["week_num"] <= 12, "customer_id"].unique())
    late_active = set(post.loc[post["week_num"] >= 13, "customer_id"].unique())
    all_users["active_early"] = all_users["customer_id"].isin(early_active).astype(int)
    all_users["active_late"] = all_users["customer_id"].isin(late_active).astype(int)

    df = (
        all_users.merge(post_day, on="customer_id", how="left")
        .merge(post_night, on="customer_id", how="left")
        .merge(pre_agg, on="customer_id", how="left")
    )
    for c in ["post_day_orders", "post_day_gmv", "post_day_cm", "post_night_orders", "post_night_gmv", "pre_orders", "pre_gmv"]:
        df[c] = df[c].fillna(0.0)
    df["has_post_day_order"] = (df["post_day_orders"] > 0).astype(int)
    df["retained_w13_16"] = np.where(df["active_early"] == 1, df["active_late"], np.nan)

    # Cohort summary
    summary = []
    for cohort_name, grp in df.groupby("cohort"):
        early_grp = grp[grp["active_early"] == 1]
        summary.append({
            "cohort": cohort_name,
            "customers": len(grp),
            "avg_pre_launch_orders": round(float(grp["pre_orders"].mean()), 3),
            "avg_pre_launch_gmv": round(float(grp["pre_gmv"].mean()), 2),
            "avg_post_day_orders": round(float(grp["post_day_orders"].mean()), 3),
            "avg_post_day_gmv": round(float(grp["post_day_gmv"].mean()), 2),
            "avg_post_day_cm": round(float(grp["post_day_cm"].mean()), 2),
            "pct_also_ordered_day": round(100.0 * float(grp["has_post_day_order"].mean()), 2),
            "avg_post_night_orders": round(float(grp["post_night_orders"].mean()), 3),
            "retention_w9_12_to_w13_16_pct": round(100.0 * float(early_grp["active_late"].mean()), 2) if len(early_grp) else 0.0,
        })
    summary_df = pd.DataFrame(summary)
    summary_df.to_csv(REPORTS_DIR / "bonus_a_cohort_summary.csv", index=False)

    # City-level breakdown for dashboard
    city_day = df.groupby(["city", "cohort"], as_index=False).agg(
        customers=("customer_id", "count"),
        avg_post_day_orders=("post_day_orders", "mean"),
        avg_post_day_gmv=("post_day_gmv", "mean"),
        avg_pre_orders=("pre_orders", "mean"),
    )
    city_day.to_csv(REPORTS_DIR / "bonus_a_by_city.csv", index=False)

    # Welch t-test on post-launch day orders AND pre-launch orders (to flag selection bias!)
    nu = df[df["is_night_user"] == 1]
    du = df[df["is_night_user"] == 0]
    t_post, p_post = stats.ttest_ind(nu["post_day_orders"], du["post_day_orders"], equal_var=False)
    t_pre, p_pre = stats.ttest_ind(nu["pre_orders"], du["pre_orders"], equal_var=False)

    # Distribution of night order frequency for night customers (also used on Page 6)
    night_freq = (
        post[post["is_night"] == 1]
        .groupby("customer_id")
        .size()
        .value_counts()
        .sort_index()
        .reset_index()
    )
    night_freq.columns = ["night_orders_placed", "customer_count"]
    night_freq.to_csv(REPORTS_DIR / "night_order_frequency_dist.csv", index=False)

    out = {
        "cohort_summary": summary,
        "post_day_orders_t_stat": round(float(t_post), 3),
        "post_day_orders_p_value": round(float(p_post), 6),
        "pre_launch_orders_t_stat": round(float(t_pre), 3),
        "pre_launch_orders_p_value": round(float(p_pre), 6),
        "causal_warning": "Observational cohort comparison only — NOT causal. Pre-launch baseline orders MUST be compared to check selection bias.",
    }
    with open(REPORTS_DIR / "bonus_a_summary.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print("=== BONUS A: NIGHT USERS' DAYTIME BEHAVIOUR ===")
    print(summary_df.to_string(index=False))
    return out


# ---------------------------------------------------------------------------
# BONUS B: 4-Week Night Demand Forecast (28 days ahead)
# ---------------------------------------------------------------------------
def compute_bonus_b() -> dict:
    conn = sqlite3.connect(DB_PATH)
    daily = pd.read_sql_query(
        """
        SELECT order_date, COUNT(*) AS night_orders, SUM(gmv) AS night_gmv
        FROM orders_clean
        WHERE since_launch = 1 AND is_night = 1
        GROUP BY order_date
        ORDER BY order_date
        """,
        conn,
    )
    conn.close()

    daily["date"] = pd.to_datetime(daily["order_date"])
    daily = daily.sort_values("date").reset_index(drop=True)
    y = daily["night_orders"].astype(float).values

    # Time-based holdout validation: first 42 days train, last 14 days (2 weeks) test
    train_len = 42
    y_train, y_test = y[:train_len], y[train_len:]
    dates_test = daily["date"].iloc[train_len:].values

    # Helper: Pure-NumPy additive seasonal decomposition + linear trend (day-of-week dummies)
    dow_idx = np.arange(len(y)) % 7
    X_all = np.column_stack([
        np.arange(len(y), dtype=float),
        np.eye(7)[dow_idx],
    ])
    X_train, X_test = X_all[:train_len], X_all[train_len:]

    # Model 1: Seasonal Naive (same day last week, lag=7)
    snaive_pred = np.array([y_train[-7 + (i % 7)] for i in range(len(y_test))])

    # Model 2: 7-day Moving Average
    ma_pred = np.full(len(y_test), np.mean(y_train[-7:]))

    # Model 3: Ridge Regression (Trend + Day-of-Week Seasonality)
    ridge_val = Ridge(alpha=1.0)
    ridge_val.fit(X_train, y_train)
    ridge_pred = ridge_val.predict(X_test)

    # Model 4: Pure-NumPy Additive Holt-Winters (level + weekly seasonality=7)
    def fit_hw_add(series, m=7):
        def loss(params):
            alpha, gamma = params
            if not (0.01 <= alpha <= 0.99 and 0.01 <= gamma <= 0.99):
                return 1e12
            level = np.mean(series[:m])
            season = [series[i] - level for i in range(m)]
            sse = 0.0
            for t in range(len(series)):
                s_old = season[t % m]
                yhat = level + s_old
                sse += (series[t] - yhat) ** 2
                level_new = alpha * (series[t] - s_old) + (1 - alpha) * level
                season[t % m] = gamma * (series[t] - level_new) + (1 - gamma) * s_old
                level = level_new
            return sse

        res = minimize(loss, [0.2, 0.2], method="Nelder-Mead")
        alpha, gamma = np.clip(res.x, 0.01, 0.99)
        level = np.mean(series[:m])
        season = [series[i] - level for i in range(m)]
        fitted = []
        for t in range(len(series)):
            s_old = season[t % m]
            fitted.append(level + s_old)
            level_new = alpha * (series[t] - s_old) + (1 - alpha) * level
            season[t % m] = gamma * (series[t] - level_new) + (1 - gamma) * s_old
            level = level_new
        return np.array(fitted), level, season, (float(alpha), float(gamma))

    def fc_hw_add(level, season, start_t, horizon, m=7):
        return np.array([level + season[(start_t + h) % m] for h in range(horizon)])

    _, lvl_v, seas_v, _ = fit_hw_add(y_train, m=7)
    hw_nt_pred = fc_hw_add(lvl_v, seas_v, len(y_train), len(y_test), m=7)

    def eval_model(name, pred):
        mae = mean_absolute_error(y_test, pred)
        rmse = np.sqrt(mean_squared_error(y_test, pred))
        mape = np.mean(np.abs((y_test - pred) / y_test)) * 100.0
        return {"model": name, "mae": round(float(mae), 2), "rmse": round(float(rmse), 2), "mape_pct": round(float(mape), 2)}

    val_results = [
        eval_model("Seasonal Naive (lag 7)", snaive_pred),
        eval_model("7-Day Moving Average", ma_pred),
        eval_model("Ridge (Trend + Day-of-Week Seasonal)", ridge_pred),
        eval_model("Holt-Winters (Weekly Seasonal, Pure NumPy)", hw_nt_pred),
    ]
    val_df = pd.DataFrame(val_results).sort_values("rmse")
    val_df.to_csv(REPORTS_DIR / "bonus_b_model_validation.csv", index=False)

    best_model_name = val_df.iloc[0]["model"]

    # Refit best model on all 56 days and forecast 28 days (4 weeks) ahead
    if "Holt-Winters" in best_model_name:
        fitted_all, lvl_f, seas_f, _ = fit_hw_add(y, m=7)
        resid_std = float(np.std(y - fitted_all, ddof=1))
        fc_mean = fc_hw_add(lvl_f, seas_f, len(y), 28, m=7)
    elif "Ridge" in best_model_name:
        ridge_f = Ridge(alpha=1.0).fit(X_all, y)
        resid_std = float(np.std(y - ridge_f.predict(X_all), ddof=1))
        future_t = np.arange(len(y), len(y) + 28, dtype=float)
        X_fut = np.column_stack([future_t, np.eye(7)[np.arange(len(y), len(y) + 28) % 7]])
        fc_mean = ridge_f.predict(X_fut)
    elif "Moving Average" in best_model_name:
        fc_mean = np.full(28, np.mean(y[-7:]))
        resid_std = float(np.std(y[7:] - pd.Series(y).rolling(7).mean().shift(1).dropna().values, ddof=1))
    else:
        fc_mean = np.array([y[-7 + (i % 7)] for i in range(28)])
        resid_std = float(np.std(y[7:] - y[:-7], ddof=1))

    # Expanding-horizon 80% & 95% prediction intervals
    h = np.arange(1, 29)
    # Mild horizon scaling for forecast uncertainty
    se_h = resid_std * np.sqrt(1 + 0.03 * (h - 1))
    fc_lower_95 = np.maximum(0, fc_mean - 1.96 * se_h)
    fc_upper_95 = fc_mean + 1.96 * se_h
    fc_lower_80 = np.maximum(0, fc_mean - 1.28 * se_h)
    fc_upper_80 = fc_mean + 1.28 * se_h

    fc_dates = pd.date_range(daily["date"].max() + pd.Timedelta(days=1), periods=28, freq="D")

    hist_out = pd.DataFrame({
        "order_date": daily["order_date"],
        "type": "Historical",
        "night_orders": daily["night_orders"].astype(float),
        "lower_80": np.nan,
        "upper_80": np.nan,
        "lower_95": np.nan,
        "upper_95": np.nan,
    })
    fc_out = pd.DataFrame({
        "order_date": fc_dates.strftime("%Y-%m-%d"),
        "type": "Forecast",
        "night_orders": np.round(fc_mean, 1),
        "lower_80": np.round(fc_lower_80, 1),
        "upper_80": np.round(fc_upper_80, 1),
        "lower_95": np.round(fc_lower_95, 1),
        "upper_95": np.round(fc_upper_95, 1),
    })
    combined_fc = pd.concat([hist_out, fc_out], ignore_index=True)
    combined_fc.to_csv(REPORTS_DIR / "bonus_b_forecast_daily.csv", index=False)

    # Weekly summary (Historical W9-W16 + Forecast W17-W20)
    daily["week_num"] = 9 + (np.arange(len(daily)) // 7)
    wk_hist = daily.groupby("week_num", as_index=False)["night_orders"].sum()
    wk_hist["type"] = "Historical"
    wk_hist["lower_95"] = np.nan
    wk_hist["upper_95"] = np.nan

    fc_wk_rows = []
    for w_idx in range(4):
        s, e = w_idx * 7, (w_idx + 1) * 7
        m_sum = float(np.sum(fc_mean[s:e]))
        # Sum variance conservatively assuming modest daily correlation
        sd_sum = float(np.sqrt(np.sum(se_h[s:e] ** 2)))
        fc_wk_rows.append({
            "week_num": 17 + w_idx,
            "night_orders": round(m_sum, 0),
            "type": "Forecast",
            "lower_95": round(max(0, m_sum - 1.96 * sd_sum), 0),
            "upper_95": round(m_sum + 1.96 * sd_sum, 0),
        })
    wk_combined = pd.concat([wk_hist, pd.DataFrame(fc_wk_rows)], ignore_index=True)
    wk_combined.to_csv(REPORTS_DIR / "bonus_b_forecast_weekly.csv", index=False)

    summary = {
        "best_model": best_model_name,
        "validation_split": "42 days train (W9-W14) / 14 days test (W15-W16)",
        "validation_results": val_results,
        "historical_total_8wk": int(daily["night_orders"].sum()),
        "forecast_total_4wk": int(round(float(np.sum(fc_mean)), 0)),
        "forecast_avg_daily": round(float(np.mean(fc_mean)), 1),
        "limitations": [
            "Only 8 post-launch weeks (56 nights) available — cannot detect annual or holiday seasonality.",
            "Assumes current store footprint (16 night-enabled stores) and experiment allocation stay unchanged.",
            "Free-delivery novelty decay could slightly soften forecast demand relative to historical average.",
        ],
    }
    with open(REPORTS_DIR / "bonus_b_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("\n=== BONUS B: 4-WEEK NIGHT DEMAND FORECAST ===")
    print(val_df.to_string(index=False))
    print(f"Best model: {best_model_name} | 4-week forecast total: {summary['forecast_total_4wk']:,} night orders")
    return summary


# ---------------------------------------------------------------------------
# BONUS C: Safe Read-Only SQL Assistant (Natural Language -> Verified SQL)
# ---------------------------------------------------------------------------
FORBIDDEN_SQL_PATTERNS = re.compile(
    r"\b(DROP|DELETE|INSERT|UPDATE|ALTER|CREATE|REPLACE|TRUNCATE|ATTACH|DETACH|PRAGMA|VACUUM|GRANT|REVOKE)\b",
    re.IGNORECASE,
)

NL_INTENTS = [
    {
        "keywords": ["worst", "negative", "losing", "margin", "profit", "cm"],
        "title": "Worst City by Night Contribution Margin per Order",
        "sql": """WITH city_sn AS (SELECT city, SUM(night_store_cost) AS night_store_cost FROM store_nights GROUP BY city),
city_ord AS (
  SELECT city, COUNT(*) AS night_orders,
         SUM(0.22 * (gmv - discount) + delivery_fee - rider_cost_per_order - packaging_cost) AS cm_pre_store
  FROM orders_clean WHERE since_launch = 1 AND is_night = 1 GROUP BY city
)
SELECT o.city, o.night_orders,
       ROUND((o.cm_pre_store - s.night_store_cost) / o.night_orders, 2) AS cm_per_night_order_inr,
       ROUND(o.cm_pre_store - s.night_store_cost, 2) AS total_night_cm_inr
FROM city_ord o JOIN city_sn s ON o.city = s.city
ORDER BY cm_per_night_order_inr ASC;""",
        "explanation": "Compares all 4 cities' night contribution margin per order including each city's fixed Rs 515,200 night store cost.",
    },
    {
        "keywords": ["hour", "hourly", "profitable", "best hour", "worst hour"],
        "title": "Most & Least Profitable Hours (Since Launch)",
        "sql": """SELECT order_hour, day_part, COUNT(*) AS orders,
       ROUND(AVG(gmv), 2) AS aov_inr,
       ROUND(AVG(rider_cost_per_order), 2) AS avg_rider_cost_inr,
       ROUND(AVG(cm_pre_store_cost), 2) AS cm_pre_store_per_order_inr,
       ROUND(AVG(cm_order_official), 2) AS cm_incl_store_alloc_per_order_inr
FROM orders_clean
WHERE since_launch = 1
GROUP BY order_hour, day_part
ORDER BY cm_incl_store_alloc_per_order_inr DESC;""",
        "explanation": "Shows hourly unit economics from hour 0 (00:00 IST) through hour 23 (23:59 IST).",
    },
    {
        "keywords": ["repeat", "loyal", "returning", "twice"],
        "title": "Night Repeat Rate (Customers with >=2 Night Orders)",
        "sql": """WITH c AS (
  SELECT customer_id, COUNT(*) AS night_orders
  FROM orders_clean WHERE since_launch = 1 AND is_night = 1 GROUP BY customer_id
)
SELECT COUNT(*) AS night_customers,
       SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
       ROUND(100.0 * SUM(CASE WHEN night_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_rate_pct,
       ROUND(AVG(night_orders), 2) AS avg_night_orders_per_night_customer
FROM c;""",
        "explanation": "Uses unique night customers since launch as the denominator.",
    },
    {
        "keywords": ["experiment", "free delivery", "control", "lift", "promo"],
        "title": "Free-Delivery Experiment Results (Night Orders per Assigned User)",
        "sql": """WITH u AS (
  SELECT e.customer_id, e.experiment_group,
         COALESCE(SUM(CASE WHEN o.since_launch = 1 AND o.is_night = 1 THEN 1 ELSE 0 END), 0) AS night_orders
  FROM experiment_assignment e
  LEFT JOIN orders_clean o ON e.customer_id = o.customer_id
  GROUP BY e.customer_id, e.experiment_group
)
SELECT experiment_group, COUNT(*) AS assigned_users,
       SUM(night_orders) AS total_night_orders,
       ROUND(1.0 * SUM(night_orders) / COUNT(*), 4) AS night_orders_per_user
FROM u GROUP BY experiment_group ORDER BY experiment_group DESC;""",
        "explanation": "Intent-to-treat comparison across all 42,000 assigned users.",
    },
    {
        "keywords": ["refund", "return", "cancel"],
        "title": "Refund Rate by City & Day/Night (Since Launch)",
        "sql": """SELECT city, day_part, COUNT(*) AS orders,
       ROUND(SUM(refund_amount), 2) AS refunded_gmv_inr,
       ROUND(SUM(gmv), 2) AS total_gmv_inr,
       ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 2) AS refund_rate_pct
FROM orders_clean WHERE since_launch = 1
GROUP BY city, day_part
ORDER BY refund_rate_pct DESC;""",
        "explanation": "Refunds are joined to parent delivered orders by order_id (not refund timestamp).",
    },
    {
        "keywords": ["on-time", "ontime", "late", "delivery time", "sla"],
        "title": "On-Time Delivery Performance by City & Day/Night",
        "sql": """SELECT city, day_part, COUNT(*) AS orders,
       ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min,
       ROUND(AVG(promised_minutes), 2) AS avg_promised_min,
       ROUND(100.0 * AVG(is_on_time), 2) AS on_time_pct
FROM orders_clean WHERE since_launch = 1
GROUP BY city, day_part
ORDER BY day_part DESC, on_time_pct DESC;""",
        "explanation": "On-time is defined as delivered_minutes <= promised_minutes.",
    },
    {
        "keywords": ["aov", "basket", "order value", "gmv", "revenue"],
        "title": "GMV & Average Order Value (Night vs Day Since Launch)",
        "sql": """SELECT day_part, COUNT(*) AS orders,
       ROUND(SUM(gmv), 2) AS gross_gmv_inr,
       ROUND(SUM(net_gmv), 2) AS net_gmv_inr,
       ROUND(AVG(gmv), 2) AS aov_inr
FROM orders_clean WHERE since_launch = 1
GROUP BY day_part ORDER BY day_part DESC;""",
        "explanation": "Gross and net GMV plus average order value for delivered orders since launch.",
    },
]


def execute_safe_readonly_sql(sql: str) -> tuple[pd.DataFrame | None, str | None]:
    """Execute strictly read-only SELECT / WITH queries against zippto_clean.sqlite."""
    cleaned = sql.strip().rstrip(";").strip()
    if not cleaned:
        return None, "Please enter a SQL query."
    if not re.match(r"^(SELECT|WITH)\b", cleaned, re.IGNORECASE):
        return None, "Blocked: Only read-only SELECT or WITH queries are permitted."
    if FORBIDDEN_SQL_PATTERNS.search(cleaned):
        return None, "Blocked: Query contains a forbidden write/DDL keyword."
    if ";" in cleaned:
        return None, "Blocked: Multiple SQL statements are not allowed."

    try:
        ro_uri = f"{DB_PATH.resolve().as_uri()}?mode=ro"
        conn = sqlite3.connect(ro_uri, uri=True)
        df = pd.read_sql_query(cleaned, conn)
        conn.close()
        return df, None
    except Exception as exc:
        return None, f"SQL Error: {exc}"


def answer_natural_language_question(question: str) -> dict:
    """Match a natural language question to a verified read-only SQL query and execute it."""
    q_low = question.lower().strip()
    # Optional city filter extraction
    mentioned_city = None
    for city in ["bengaluru", "bangalore", "blr", "mumbai", "bombay", "gurugram", "gurgaon", "hyderabad", "hyd"]:
        if city in q_low:
            mapping = {
                "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
                "mumbai": "Mumbai", "bombay": "Mumbai",
                "gurugram": "Gurugram", "gurgaon": "Gurugram",
                "hyderabad": "Hyderabad", "hyd": "Hyderabad",
            }
            mentioned_city = mapping[city]
            break

    best_match = None
    best_score = 0
    for intent in NL_INTENTS:
        score = sum(1 for kw in intent["keywords"] if kw in q_low)
        if score > best_score:
            best_score = score
            best_match = intent

    if best_match is None:
        best_match = NL_INTENTS[0]
        note = "Showing closest validated business query (no exact keyword match)."
    else:
        note = best_match["explanation"]

    sql = best_match["sql"]
    if mentioned_city and "WHERE since_launch = 1" in sql and "GROUP BY city" not in sql:
        sql = sql.replace("WHERE since_launch = 1", f"WHERE since_launch = 1 AND city = '{mentioned_city}'", 1)
        note += f" Filtered to {mentioned_city}."

    df, err = execute_safe_readonly_sql(sql)
    return {
        "title": best_match["title"],
        "explanation": note,
        "sql": sql,
        "result_df": df,
        "error": err,
    }


if __name__ == "__main__":
    compute_bonus_a()
    compute_bonus_b()
