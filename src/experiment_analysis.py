"""M4: Free-delivery experiment analysis, randomization/SRM check, hypothesis tests & novelty effect."""
import json
import sqlite3
import numpy as np
import pandas as pd
from scipy import stats

from config import DB_PATH, REPORTS_DIR


def welch_ci(a: np.ndarray, b: np.ndarray, alpha: float = 0.05):
    diff = float(np.mean(a) - np.mean(b))
    se = float(np.sqrt(np.var(a, ddof=1) / len(a) + np.var(b, ddof=1) / len(b)))
    t_stat, p_val = stats.ttest_ind(a, b, equal_var=False)
    # Welch-Satterthwaite df
    va, vb = np.var(a, ddof=1) / len(a), np.var(b, ddof=1) / len(b)
    df_w = (va + vb) ** 2 / ((va ** 2) / (len(a) - 1) + (vb ** 2) / (len(b) - 1))
    t_crit = stats.t.ppf(1 - alpha / 2, df_w)
    return diff, se, float(t_stat), float(p_val), diff - t_crit * se, diff + t_crit * se


def run_experiment_analysis() -> dict:
    conn = sqlite3.connect(DB_PATH)
    exp = pd.read_sql_query("SELECT * FROM experiment_assignment", conn)
    cust = pd.read_sql_query("SELECT * FROM customers", conn)
    orders = pd.read_sql_query("SELECT * FROM orders_clean", conn)
    conn.close()

    # Merge customers + experiment assignment
    users = exp.merge(cust, on="customer_id", how="left")
    users["signup_date_dt"] = pd.to_datetime(users["signup_date"])
    users["tenure_days"] = (pd.Timestamp("2026-09-28") - users["signup_date_dt"]).dt.days

    # --- A. Randomization & SRM validation ---
    n_fd = int((users["experiment_group"] == "free_delivery").sum())
    n_ct = int((users["experiment_group"] == "control").sum())
    n_total = len(users)
    srm_chi2, srm_p = stats.chisquare([n_fd, n_ct], [n_total / 2, n_total / 2])

    # City balance check (chi-square)
    city_ct = pd.crosstab(users["city"], users["experiment_group"])
    city_chi2, city_p, _, _ = stats.chi2_contingency(city_ct)

    # Pre-launch baseline check (Weeks 1-8)
    pre = orders[orders["since_launch"] == 0]
    pre_agg = pre.groupby("customer_id", as_index=False).agg(
        pre_orders=("order_id", "count"),
        pre_gmv=("gmv", "sum"),
    )
    users = users.merge(pre_agg, on="customer_id", how="left")
    users["pre_orders"] = users["pre_orders"].fillna(0)
    users["pre_gmv"] = users["pre_gmv"].fillna(0.0)

    fd_u = users[users["experiment_group"] == "free_delivery"]
    ct_u = users[users["experiment_group"] == "control"]

    _, _, t_tenure, p_tenure, _, _ = welch_ci(fd_u["tenure_days"].values, ct_u["tenure_days"].values)
    _, _, t_pre_ord, p_pre_ord, _, _ = welch_ci(fd_u["pre_orders"].values, ct_u["pre_orders"].values)
    _, _, t_pre_gmv, p_pre_gmv, _, _ = welch_ci(fd_u["pre_gmv"].values, ct_u["pre_gmv"].values)

    # --- B. Post-launch user-level ITT metrics (since launch = weeks 9-16) ---
    post = orders[orders["since_launch"] == 1].copy()
    post_night = post[post["is_night"] == 1].copy()

    # Check treatment fidelity (delivery_fee at night!)
    fee_check = post_night.groupby("experiment_group")["delivery_fee"].agg(["count", "mean", "min", "max"]).to_dict(orient="index")

    post_all_agg = post.groupby("customer_id", as_index=False).agg(
        all_orders=("order_id", "count"),
        all_gmv=("gmv", "sum"),
        all_net_rev=("net_revenue_pre_refund", "sum"),
        all_cm_pre_store=("cm_pre_store_cost", "sum"),
        all_cm_alloc=("cm_order_official", "sum"),
    )
    post_night_agg = post_night.groupby("customer_id", as_index=False).agg(
        night_orders=("order_id", "count"),
        night_gmv=("gmv", "sum"),
        night_net_rev=("net_revenue_pre_refund", "sum"),
        night_delivery_fee=("delivery_fee", "sum"),
        night_cm_pre_store=("cm_pre_store_cost", "sum"),
        night_cm_alloc=("cm_order_official", "sum"),
    )

    users = users.merge(post_all_agg, on="customer_id", how="left")
    users = users.merge(post_night_agg, on="customer_id", how="left")
    fill_cols = [c for c in users.columns if c.startswith(("all_", "night_"))]
    for c in fill_cols:
        users[c] = users[c].fillna(0.0)
    users["converted_night"] = (users["night_orders"] >= 1).astype(int)
    users["converted_any"] = (users["all_orders"] >= 1).astype(int)

    fd = users[users["experiment_group"] == "free_delivery"]
    ct = users[users["experiment_group"] == "control"]

    # --- C. Hypothesis testing across all key metrics (user = unit of randomization!) ---
    metrics_spec = [
        ("Night conversion rate (proportion)", "converted_night", "proportion"),
        ("Night orders per assigned user", "night_orders", "continuous"),
        ("All orders per assigned user", "all_orders", "continuous"),
        ("Night GMV per assigned user (Rs)", "night_gmv", "continuous"),
        ("Night net revenue per assigned user (Rs)", "night_net_rev", "continuous"),
        ("Night delivery fee per assigned user (Rs)", "night_delivery_fee", "continuous"),
        ("Night CM pre-store per assigned user (Rs)", "night_cm_pre_store", "continuous"),
        ("Night CM (incl. store cost alloc) / user (Rs)", "night_cm_alloc", "continuous"),
        ("Overall CM pre-store per assigned user (Rs)", "all_cm_pre_store", "continuous"),
    ]

    test_rows = []
    for label, col, mtype in metrics_spec:
        a, b = fd[col].values, ct[col].values
        diff, se, stat_val, p_val, ci_lo, ci_hi = welch_ci(a, b)
        mean_fd, mean_ct = float(np.mean(a)), float(np.mean(b))
        lift_pct = (100.0 * (mean_fd - mean_ct) / abs(mean_ct)) if mean_ct != 0 else np.nan
        # Non-parametric check for count/skewed metrics
        if mtype == "proportion":
            _, p_alt = stats.chi2_contingency(
                [[int(a.sum()), int(len(a) - a.sum())], [int(b.sum()), int(len(b) - b.sum())]]
            )[:2]
            test_name = "Two-sample z/Welch t-test (chi-sq verified)"
        else:
            _, p_alt = stats.mannwhitneyu(a, b, alternative="two-sided")
            test_name = "Welch two-sample t-test (Mann-Whitney verified)"

        test_rows.append({
            "metric": label,
            "control_mean": round(mean_ct, 4),
            "treatment_mean": round(mean_fd, 4),
            "diff_treat_minus_ctrl": round(diff, 4),
            "lift_pct": round(lift_pct, 2) if not np.isnan(lift_pct) else None,
            "ci_95_low": round(ci_lo, 4),
            "ci_95_high": round(ci_hi, 4),
            "t_stat": round(stat_val, 3),
            "p_value": round(p_val, 6),
            "alt_p_value": round(float(p_alt), 6),
            "statistically_significant_5pct": "Yes" if p_val < 0.05 else "No",
            "test_used": test_name,
        })

    # Order-level descriptive comparison (clearly flagged as non-randomized unit!)
    order_level = []
    for grp_name in ["control", "free_delivery"]:
        sub = post_night[post_night["experiment_group"] == grp_name]
        order_level.append({
            "experiment_group": grp_name,
            "night_orders": len(sub),
            "aov": round(float(sub["gmv"].mean()), 2),
            "avg_delivery_fee": round(float(sub["delivery_fee"].mean()), 2),
            "avg_discount": round(float(sub["discount"].mean()), 2),
            "cm_pre_store_per_order": round(float(sub["cm_pre_store_cost"].mean()), 2),
            "cm_alloc_per_order": round(float(sub["cm_order_official"].mean()), 2),
        })

    tests_df = pd.DataFrame(test_rows)
    tests_df.to_csv(REPORTS_DIR / "experiment_metrics_tests.csv", index=False)
    order_level_df = pd.DataFrame(order_level)
    order_level_df.to_csv(REPORTS_DIR / "experiment_order_level.csv", index=False)

    # --- D. Weekly Novelty Effect Analysis (Weeks 9 to 16) ---
    weekly_rows = []
    for wk in sorted(post_night["week_num"].unique()):
        wk_orders = post_night[post_night["week_num"] == wk]
        wk_start = wk_orders["week_start"].iloc[0]
        wk_counts = wk_orders.groupby("customer_id").size()
        wk_cm = wk_orders.groupby("customer_id")["cm_pre_store_cost"].sum()

        c_fd = fd["customer_id"].map(wk_counts).fillna(0).values
        c_ct = ct["customer_id"].map(wk_counts).fillna(0).values
        diff, _, _, p_val, ci_lo, ci_hi = welch_ci(c_fd, c_ct)
        m_fd, m_ct = float(np.mean(c_fd)), float(np.mean(c_ct))
        lift_pct = 100.0 * (m_fd - m_ct) / m_ct if m_ct > 0 else 0.0

        cm_fd = float(fd["customer_id"].map(wk_cm).fillna(0).mean())
        cm_ct = float(ct["customer_id"].map(wk_cm).fillna(0).mean())

        weekly_rows.append({
            "week_num": int(wk),
            "week_label": f"W{int(wk)} ({wk_start})",
            "week_start": wk_start,
            "ctrl_night_orders_per_user": round(m_ct, 4),
            "treat_night_orders_per_user": round(m_fd, 4),
            "diff": round(diff, 4),
            "lift_pct": round(lift_pct, 2),
            "ci_95_low": round(ci_lo, 4),
            "ci_95_high": round(ci_hi, 4),
            "p_value": round(p_val, 6),
            "ctrl_cm_pre_store_per_user": round(cm_ct, 2),
            "treat_cm_pre_store_per_user": round(cm_fd, 2),
            "cm_diff_per_user": round(cm_fd - cm_ct, 2),
            "ctrl_orders": int(c_ct.sum()),
            "treat_orders": int(c_fd.sum()),
        })

    weekly_df = pd.DataFrame(weekly_rows)
    weekly_df.to_csv(REPORTS_DIR / "experiment_weekly_novelty.csv", index=False)

    # Trend test on weekly lift (novelty decay?)
    slope, intercept, r_val, p_trend, std_err = stats.linregress(weekly_df["week_num"], weekly_df["lift_pct"])

    # Also compute city-level experiment lift
    city_exp_rows = []
    for city in sorted(users["city"].unique()):
        uc = users[users["city"] == city]
        a = uc.loc[uc["experiment_group"] == "free_delivery", "night_orders"].values
        b = uc.loc[uc["experiment_group"] == "control", "night_orders"].values
        diff, _, _, p_val, ci_lo, ci_hi = welch_ci(a, b)
        city_exp_rows.append({
            "city": city,
            "ctrl_users": len(b),
            "treat_users": len(a),
            "ctrl_rate": round(float(np.mean(b)), 4),
            "treat_rate": round(float(np.mean(a)), 4),
            "lift_pct": round(100.0 * diff / float(np.mean(b)), 2),
            "p_value": round(p_val, 6),
        })
    city_exp_df = pd.DataFrame(city_exp_rows)
    city_exp_df.to_csv(REPORTS_DIR / "experiment_by_city.csv", index=False)

    summary = {
        "randomization": {
            "total_assigned": n_total,
            "free_delivery_users": n_fd,
            "control_users": n_ct,
            "share_free_delivery_pct": round(100.0 * n_fd / n_total, 2),
            "srm_chi2": round(float(srm_chi2), 4),
            "srm_p_value": round(float(srm_p), 4),
            "srm_status": "PASS (balanced 50/50)" if srm_p >= 0.01 else "WARNING (SRM detected)",
            "city_balance_chi2": round(float(city_chi2), 4),
            "city_balance_p_value": round(float(city_p), 4),
            "tenure_p_value": round(float(p_tenure), 4),
            "pre_launch_orders_p_value": round(float(p_pre_ord), 4),
            "pre_launch_gmv_p_value": round(float(p_pre_gmv), 4),
            "pre_launch_orders_ctrl_mean": round(float(ct_u["pre_orders"].mean()), 4),
            "pre_launch_orders_treat_mean": round(float(fd_u["pre_orders"].mean()), 4),
        },
        "delivery_fee_fidelity": fee_check,
        "novelty_trend": {
            "slope_pct_pts_per_week": round(float(slope), 2),
            "r_squared": round(float(r_val ** 2), 3),
            "p_value": round(float(p_trend), 4),
            "week9_lift_pct": float(weekly_df.iloc[0]["lift_pct"]),
            "week16_lift_pct": float(weekly_df.iloc[-1]["lift_pct"]),
            "first_4wk_avg_lift_pct": round(float(weekly_df.iloc[:4]["lift_pct"].mean()), 2),
            "last_4wk_avg_lift_pct": round(float(weekly_df.iloc[4:]["lift_pct"].mean()), 2),
        },
    }
    with open(REPORTS_DIR / "experiment_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("=== M4 EXPERIMENT RANDOMIZATION & SRM ===")
    print(json.dumps(summary["randomization"], indent=2))
    print("\n=== M4 TREATMENT VS CONTROL (USER-LEVEL ITT) ===")
    print(tests_df[["metric", "control_mean", "treatment_mean", "lift_pct", "ci_95_low", "ci_95_high", "p_value", "statistically_significant_5pct"]].to_string(index=False))
    print("\n=== M4 WEEKLY NOVELTY EFFECT ===")
    print(weekly_df[["week_label", "ctrl_night_orders_per_user", "treat_night_orders_per_user", "lift_pct", "p_value", "cm_diff_per_user"]].to_string(index=False))
    print("\nNovelty trend:", summary["novelty_trend"])
    return summary


if __name__ == "__main__":
    run_experiment_analysis()
