"""Zippto Night Owl — Interactive Executive & Analytical Dashboard (M5 + Bonuses A, B, C + M7).

Run locally:
    streamlit run app.py
"""
import gc
import json
import sqlite3
import urllib.request
import zipfile
from io import BytesIO
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from config import DB_PATH, RAW_DATA_DIR, CLEAN_DATA_DIR, REPORTS_DIR, NIGHT_STORE_COST_PER_STORE_NIGHT
from src.bonus_analytics import answer_natural_language_question, execute_safe_readonly_sql

DATASET_URL = "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip"


REQUIRED_SQLITE_TABLES = {
    "orders_clean",
    "store_nights",
    "refunds_clean",
    "customers",
    "stores",
    "riders",
    "experiment_assignment",
    "cost_rider_by_hour",
    "cleaning_log",
}


SMALL_TABLE_CSVS = {
    "store_nights": CLEAN_DATA_DIR / "store_nights_grid.csv",
    "refunds_clean": CLEAN_DATA_DIR / "refunds_clean.csv",
    "cleaning_log": CLEAN_DATA_DIR / "cleaning_log.csv",
    "customers": RAW_DATA_DIR / "customers.csv",
    "stores": RAW_DATA_DIR / "stores.csv",
    "riders": RAW_DATA_DIR / "riders.csv",
    "experiment_assignment": RAW_DATA_DIR / "experiment_assignment.csv",
    "cost_rider_by_hour": RAW_DATA_DIR / "cost_rider_by_hour.csv",
}


def _existing_tables() -> set[str]:
    if not DB_PATH.exists() or DB_PATH.stat().st_size == 0:
        return set()
    try:
        conn = sqlite3.connect(DB_PATH)
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        conn.close()
        return tables
    except Exception:
        return set()


def _repair_missing_small_tables(existing: set[str]) -> bool:
    """Fast, low-memory repair: load any missing small dimension/grid tables from committed CSVs."""
    missing = [t for t in SMALL_TABLE_CSVS if t not in existing]
    if not missing:
        return True
    try:
        conn = sqlite3.connect(DB_PATH)
        for tbl in missing:
            csv_path = SMALL_TABLE_CSVS[tbl]
            if not csv_path.exists():
                conn.close()
                return False
            pd.read_csv(csv_path).to_sql(tbl, conn, index=False, if_exists="replace")
        if "store_nights" in missing:
            conn.execute("CREATE INDEX IF NOT EXISTS idx_sn_city ON store_nights(city)")
        conn.commit()
        conn.close()
        return True
    except Exception:
        return False


@st.cache_resource(show_spinner="Preparing analytical database...")
def ensure_cloud_data_ready() -> bool:
    """On Streamlit Cloud (where large raw/DB files are gitignored), ensure all SQLite tables exist with low RAM."""
    existing = _existing_tables()
    if "orders_clean" in existing:
        if REQUIRED_SQLITE_TABLES.issubset(existing):
            return True
        if _repair_missing_small_tables(existing):
            return True

    RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not (RAW_DATA_DIR / "orders.csv").exists():
        with urllib.request.urlopen(DATASET_URL, timeout=120) as resp:
            raw_zip = resp.read()
        with zipfile.ZipFile(BytesIO(raw_zip)) as zf:
            for member in zf.namelist():
                fname = member.split("/")[-1]
                if fname and not member.endswith("/") and not fname.startswith("."):
                    target = RAW_DATA_DIR / fname
                    if not target.exists():
                        target.write_bytes(zf.read(member))
    from src.data_cleaning import run_cleaning_pipeline
    run_cleaning_pipeline()
    gc.collect()
    return True

# ---------------------------------------------------------------------------
# Page Configuration & Styling
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Zippto Night Owl — Unit Economics & Experiment Dashboard",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container { padding-top: 1.4rem; padding-bottom: 2rem; }
    .kpi-card {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-left: 4px solid #2563eb;
        border-radius: 10px;
        padding: 14px 16px;
        margin-bottom: 8px;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
    }
    .kpi-card.neg { border-left-color: #dc2626; }
    .kpi-card.pos { border-left-color: #0d9488; }
    .kpi-label { font-size: 0.78rem; color: #64748b; font-weight: 600; text-transform: uppercase; letter-spacing: 0.03em; }
    .kpi-val { font-size: 1.45rem; font-weight: 700; color: #0f172a; margin-top: 2px; }
    .kpi-sub { font-size: 0.75rem; color: #475569; margin-top: 2px; }
    .badge-pass { background:#dcfce7; color:#166534; padding:2px 8px; border-radius:999px; font-weight:600; font-size:0.78rem; }
    .badge-warn { background:#fef3c7; color:#92400e; padding:2px 8px; border-radius:999px; font-weight:600; font-size:0.78rem; }
    .badge-loss { background:#fee2e2; color:#991b1b; padding:2px 8px; border-radius:999px; font-weight:600; font-size:0.78rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

PALETTE = {
    "Night": "#4F46E5",
    "Day": "#0D9488",
    "free_delivery": "#2563EB",
    "control": "#64748B",
    "pos": "#0D9488",
    "neg": "#DC2626",
}


def kpi_html(label: str, value: str, sub: str = "", tone: str = "neutral") -> str:
    cls = f"kpi-card {tone}" if tone in ("pos", "neg") else "kpi-card"
    return f'<div class="{cls}"><div class="kpi-label">{label}</div><div class="kpi-val">{value}</div><div class="kpi-sub">{sub}</div></div>'


def fmt_inr(val: float, dec: int = 0) -> str:
    sign = "-" if val < 0 else ""
    av = abs(val)
    if dec == 0:
        return f"{sign}₹{av:,.0f}"
    return f"{sign}₹{av:,.{dec}f}"


def fmt_cr_lakh(val: float) -> str:
    sign = "-" if val < 0 else ""
    av = abs(val)
    if av >= 1e7:
        return f"{sign}₹{av / 1e7:.2f} Cr"
    if av >= 1e5:
        return f"{sign}₹{av / 1e5:.2f} L"
    return fmt_inr(val, 0)


# ---------------------------------------------------------------------------
# Cached Data Loading
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner="Loading cleaned Zippto Night Owl dataset...")
def load_orders_data() -> pd.DataFrame:
    conn = sqlite3.connect(DB_PATH)
    cols = (
        "order_id, customer_id, store_id, city, order_date, order_hour, hour_band, "
        "day_part, is_night, since_launch, week_num, week_start, is_weekend, "
        "gmv, discount, delivery_fee, refund_amount, is_refunded, net_gmv, "
        "is_on_time, promised_minutes, delivered_minutes, experiment_group, "
        "net_revenue_pre_refund, net_revenue_post_refund, rider_cost_per_order, "
        "packaging_cost, night_store_cost_alloc, cm_pre_store_cost, cm_order_official, "
        "cm_order_post_refund"
    )
    df = pd.read_sql_query(f"SELECT {cols} FROM orders_clean", conn)
    conn.close()
    for col in ("city", "hour_band", "day_part", "experiment_group", "store_id"):
        if col in df.columns:
            df[col] = df[col].astype("category")
    for col in ("order_hour", "is_night", "since_launch", "week_num", "is_weekend", "is_refunded", "is_on_time"):
        if col in df.columns:
            df[col] = df[col].astype("int16")
    return df


@st.cache_data
def load_supporting_tables() -> dict:
    with open(CLEAN_DATA_DIR / "audit_summary.json", "r", encoding="utf-8") as f:
        audit = json.load(f)
    with open(REPORTS_DIR / "experiment_summary.json", "r", encoding="utf-8") as f:
        exp_sum = json.load(f)
    with open(REPORTS_DIR / "bonus_a_summary.json", "r", encoding="utf-8") as f:
        bonus_a_sum = json.load(f)
    with open(REPORTS_DIR / "bonus_b_summary.json", "r", encoding="utf-8") as f:
        bonus_b_sum = json.load(f)

    return {
        "audit": audit,
        "cleaning_log": pd.read_csv(CLEAN_DATA_DIR / "cleaning_log.csv"),
        "store_nights": pd.read_csv(CLEAN_DATA_DIR / "store_nights_grid.csv"),
        "answer_table": pd.read_csv(REPORTS_DIR / "answer_table.csv"),
        "ue_summary": pd.read_csv(REPORTS_DIR / "unit_economics_summary.csv"),
        "ue_city": pd.read_csv(REPORTS_DIR / "unit_economics_by_city.csv"),
        "ue_hour": pd.read_csv(REPORTS_DIR / "unit_economics_by_hour.csv"),
        "exp_sum": exp_sum,
        "exp_tests": pd.read_csv(REPORTS_DIR / "experiment_metrics_tests.csv"),
        "exp_weekly": pd.read_csv(REPORTS_DIR / "experiment_weekly_novelty.csv"),
        "exp_city": pd.read_csv(REPORTS_DIR / "experiment_by_city.csv"),
        "exp_order_lvl": pd.read_csv(REPORTS_DIR / "experiment_order_level.csv"),
        "bonus_a_sum": bonus_a_sum,
        "bonus_a_cohort": pd.read_csv(REPORTS_DIR / "bonus_a_cohort_summary.csv"),
        "bonus_a_city": pd.read_csv(REPORTS_DIR / "bonus_a_by_city.csv"),
        "night_freq": pd.read_csv(REPORTS_DIR / "night_order_frequency_dist.csv"),
        "bonus_b_sum": bonus_b_sum,
        "bonus_b_val": pd.read_csv(REPORTS_DIR / "bonus_b_model_validation.csv"),
        "bonus_b_daily": pd.read_csv(REPORTS_DIR / "bonus_b_forecast_daily.csv"),
        "bonus_b_weekly": pd.read_csv(REPORTS_DIR / "bonus_b_forecast_weekly.csv"),
    }


ensure_cloud_data_ready()
orders_all = load_orders_data()
sup = load_supporting_tables()

# ---------------------------------------------------------------------------
# Sidebar Navigation & Global Filters
# ---------------------------------------------------------------------------
st.sidebar.markdown("## 🦉 Zippto Night Owl")
st.sidebar.caption("India AI Open • Round 2 Business Review")

PAGES = [
    "1. Executive Overview",
    "2. Data Quality Audit",
    "3. Night vs Day Analysis",
    "4. City Performance",
    "5. Unit Economics Waterfall",
    "6. Customer Behaviour",
    "7. Experiment Analysis",
    "8. Hourly Analysis",
    "9. Bonus: Forecast & Daytime",
    "10. Ask the Data (AI SQL)",
    "11. 12 Questions & AI Judgment",
]
page = st.sidebar.radio("Navigate", PAGES, index=0)

st.sidebar.markdown("---")
st.sidebar.markdown("### Global Filters")

scope_option = st.sidebar.radio(
    "Time Window",
    ["Since Launch (W9–W16)", "All 16 Weeks (W1–W16)"],
    index=0,
    help="Official KPIs for night delivery are defined 'since launch' (on or after 28 Sep 2026, 00:00 IST).",
)

all_cities = sorted(orders_all["city"].unique().tolist())
sel_cities = st.sidebar.multiselect("City", all_cities, default=all_cities)

all_bands = [
    "00-03 (Night)", "04-05 (Early Morning)", "06-11 (Morning)",
    "12-17 (Afternoon)", "18-21 (Evening)", "22-23 (Late Evening)",
]
avail_bands = [b for b in all_bands if b in orders_all["hour_band"].unique()]
sel_bands = st.sidebar.multiselect("Hour Band", avail_bands, default=avail_bands)

all_weeks = sorted(orders_all["week_num"].unique().tolist())
wk_min, wk_max = (9, 16) if scope_option.startswith("Since") else (1, 16)
sel_weeks = st.sidebar.slider("Week Range", min_value=1, max_value=16, value=(wk_min, wk_max))

sel_exp = st.sidebar.multiselect(
    "Experiment Group", ["free_delivery", "control"], default=["free_delivery", "control"]
)
sel_daypart = st.sidebar.multiselect("Night / Day", ["Night", "Day"], default=["Night", "Day"])

# Apply filters safely
mask = (
    orders_all["city"].isin(sel_cities)
    & orders_all["hour_band"].isin(sel_bands)
    & orders_all["week_num"].between(sel_weeks[0], sel_weeks[1])
    & orders_all["experiment_group"].isin(sel_exp)
    & orders_all["day_part"].isin(sel_daypart)
)
if scope_option.startswith("Since"):
    mask &= orders_all["since_launch"] == 1

df_f = orders_all.loc[mask].copy()

# Compute matching store-nights cost for selected cities & post-launch weeks
sn_df = sup["store_nights"].copy()
sn_df["order_date_dt"] = pd.to_datetime(sn_df["order_date"])
sn_df["week_num"] = 9 + ((sn_df["order_date_dt"] - pd.Timestamp("2026-09-28")).dt.days // 7)
sn_f = sn_df[
    sn_df["city"].isin(sel_cities)
    & sn_df["week_num"].between(max(9, sel_weeks[0]), sel_weeks[1])
]
# Only include night store cost when Night is selected AND 00-03 band is selected
include_night_fixed = ("Night" in sel_daypart) and ("00-03 (Night)" in sel_bands) and (len(sel_exp) > 0)
if include_night_fixed:
    # Scale fixed cost proportionally only if a single experiment group is isolated (for fair display)
    exp_scale = 1.0 if len(sel_exp) == 2 else 0.5
    total_fixed_night_cost = float(sn_f["night_store_cost"].sum()) * exp_scale
else:
    total_fixed_night_cost = 0.0

st.sidebar.markdown("---")
st.sidebar.caption(f"Filtered orders: **{len(df_f):,}** / {len(orders_all):,}")
if df_f.empty:
    st.warning("No orders match the current filter selection. Please widen at least one filter in the sidebar.")
    st.stop()


# Helper: aggregated unit economics on filtered slice
def compute_filtered_kpis(d: pd.DataFrame, fixed_cost: float) -> dict:
    n = len(d)
    gmv = float(d["gmv"].sum())
    refunds = float(d["refund_amount"].sum())
    net_gmv = gmv - refunds
    discounts = float(d["discount"].sum())
    dfee = float(d["delivery_fee"].sum())
    net_rev = float(d["net_revenue_pre_refund"].sum())
    rider = float(d["rider_cost_per_order"].sum())
    pack = float(d["packaging_cost"].sum())
    cm_pre = net_rev - rider - pack
    cm_net = cm_pre - fixed_cost
    n_night = int((d["is_night"] == 1).sum())
    n_cust_night = d.loc[d["is_night"] == 1, "customer_id"].nunique()
    if n_cust_night > 0:
        rep_cust = int((d.loc[d["is_night"] == 1].groupby("customer_id").size() >= 2).sum())
        repeat_rate = 100.0 * rep_cust / n_cust_night
    else:
        repeat_rate = 0.0
    return {
        "orders": n,
        "gmv": gmv,
        "refunds": refunds,
        "net_gmv": net_gmv,
        "discounts": discounts,
        "dfee": dfee,
        "net_rev": net_rev,
        "rider": rider,
        "pack": pack,
        "fixed_cost": fixed_cost,
        "cm_pre": cm_pre,
        "cm_net": cm_net,
        "cm_per_order": cm_net / n if n else 0.0,
        "aov": gmv / n if n else 0.0,
        "refund_rate": 100.0 * refunds / gmv if gmv else 0.0,
        "ontime_pct": 100.0 * float(d["is_on_time"].mean()) if n else 0.0,
        "night_share": 100.0 * n_night / n if n else 0.0,
        "repeat_rate": repeat_rate,
    }


kpis = compute_filtered_kpis(df_f, total_fixed_night_cost)

# ===========================================================================
# PAGE 1: EXECUTIVE OVERVIEW
# ===========================================================================
if page == "1. Executive Overview":
    st.title("🦉 Zippto Night Owl — Executive Overview")
    st.markdown(
        "**Core Question:** *Are late-night orders (00:00–04:00 IST) making or losing money?*  "
        "| **CFO Verdict:** <span class='badge-warn'>SELECTIVE CONTINUATION • END FREE DELIVERY</span>",
        unsafe_allow_html=True,
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.markdown(kpi_html("Delivered Orders", f"{kpis['orders']:,}", f"Night share: {kpis['night_share']:.2f}%"), unsafe_allow_html=True)
    c2.markdown(kpi_html("Total GMV", fmt_cr_lakh(kpis["gmv"]), f"Net GMV: {fmt_cr_lakh(kpis['net_gmv'])}"), unsafe_allow_html=True)
    c3.markdown(kpi_html("Avg Order Value", fmt_inr(kpis["aov"], 2), f"Refund rate: {kpis['refund_rate']:.2f}%"), unsafe_allow_html=True)
    cm_tone = "pos" if kpis["cm_net"] >= 0 else "neg"
    c4.markdown(kpi_html("Contribution Margin", fmt_cr_lakh(kpis["cm_net"]), f"{fmt_inr(kpis['cm_per_order'], 2)} / order", cm_tone), unsafe_allow_html=True)

    c5, c6, c7, c8 = st.columns(4)
    c5.markdown(kpi_html("On-Time Delivery", f"{kpis['ontime_pct']:.2f}%", "Within promised minutes"), unsafe_allow_html=True)
    c6.markdown(kpi_html("Night Repeat Rate", f"{kpis['repeat_rate']:.2f}%", "≥2 night orders / night customer"), unsafe_allow_html=True)
    c7.markdown(kpi_html("Night Store Fixed Cost", fmt_cr_lakh(kpis["fixed_cost"]), "Includes all zero-order nights"), unsafe_allow_html=True)
    c8.markdown(kpi_html("Experiment Lift (W9–16)", "+14.85%", "Decayed: +36.6% → -0.03%", "neg"), unsafe_allow_html=True)

    st.markdown("---")
    # Night vs Day comparison table
    left, right = st.columns([1.2, 1])
    with left:
        st.subheader("Night vs Day Performance (Filtered Slice)")
        comp_rows = []
        for part in ["Night", "Day"]:
            sub = df_f[df_f["day_part"] == part]
            if sub.empty:
                continue
            fc = total_fixed_night_cost if part == "Night" else 0.0
            mk = compute_filtered_kpis(sub, fc)
            comp_rows.append({
                "Segment": part,
                "Orders": f"{mk['orders']:,}",
                "GMV": fmt_cr_lakh(mk["gmv"]),
                "AOV": fmt_inr(mk["aov"], 2),
                "On-Time %": f"{mk['ontime_pct']:.2f}%",
                "Refund %": f"{mk['refund_rate']:.2f}%",
                "CM Pre-Store / Ord": fmt_inr(mk["cm_pre"] / mk["orders"], 2),
                "CM Net / Ord": fmt_inr(mk["cm_per_order"], 2),
                "Total CM": fmt_inr(mk["cm_net"], 0),
            })
        st.dataframe(pd.DataFrame(comp_rows), use_container_width=True, hide_index=True)

        st.info(
            "**Executive Takeaway:** On a *variable* basis, night orders earn **+₹48.71/order** before fixed store overhead. "
            "Once the **₹2,300/store-night** fixed cost (**₹70.23/order**) is deducted across all 16 night-enabled stores, "
            "night delivery loses **₹21.52/order** (**-₹6.32 L** in 8 weeks) — driven mainly by **Hyderabad (-₹52.14)** and **Gurugram (-₹50.65)**."
        )

    with right:
        st.subheader("Weekly Order Volume Trend")
        wk = df_f.groupby(["week_num", "day_part"], as_index=False).size().rename(columns={"size": "orders"})
        fig = px.bar(
            wk, x="week_num", y="orders", color="day_part", barmode="stack",
            color_discrete_map=PALETTE, labels={"week_num": "Week", "orders": "Delivered Orders", "day_part": "Segment"},
        )
        fig.update_layout(height=320, margin=dict(l=10, r=10, t=20, b=10), legend=dict(orientation="h", y=1.1))
        st.plotly_chart(fig, use_container_width=True)

    csv_bytes = df_f.head(50000).to_csv(index=False).encode("utf-8")
    st.download_button("⬇️ Download Filtered Orders Sample (CSV)", data=csv_bytes, file_name="zippto_filtered_orders.csv", mime="text/csv")


# ===========================================================================
# PAGE 2: DATA QUALITY AUDIT (M1)
# ===========================================================================
elif page == "2. Data Quality Audit":
    st.title("🧹 M1: Data Quality Audit & Cleaning Trail")
    aud = sup["audit"]
    c1, c2, c3, c4 = st.columns(4)
    c1.markdown(kpi_html("Raw Rows", f"{aud['raw_rows']:,}", "orders.csv untouched"), unsafe_allow_html=True)
    c2.markdown(kpi_html("Clean Delivered", f"{aud['delivered_orders_clean']:,}", "All 16 weeks", "pos"), unsafe_allow_html=True)
    c3.markdown(kpi_html("Duplicates Removed", f"{aud['duplicate_order_id_rows_removed']:,}", f"{aud['exact_duplicate_rows']:,} exact + cross-system", "neg"), unsafe_allow_html=True)
    c4.markdown(kpi_html("UTC Raw Rows", f"{aud['utc_raw_rows']:,}", "100% legacy_pos ('Z')", "neg"), unsafe_allow_html=True)

    c5, c6, c7, c8 = st.columns(4)
    c5.markdown(kpi_html("City Rows Fixed", f"{aud['city_rows_standardized']:,}", f"{aud['city_raw_variants']} raw spellings → 4"), unsafe_allow_html=True)
    c6.markdown(kpi_html("Test Orders Removed", f"{aud['test_rows_removed_after_dedup']:,}", f"{aud['test_rows_raw']:,} raw (C_TEST_QA)"), unsafe_allow_html=True)
    c7.markdown(kpi_html("Refund Rows Linked", f"{aud['refund_rows_separated']:,}", fmt_cr_lakh(aud["total_refund_gmv"]) + " refunded"), unsafe_allow_html=True)
    c8.markdown(kpi_html("TZ Reclassified", f"{aud['tz_reclassified_total']:,}", "Would flip night/day if UTC=IST", "neg"), unsafe_allow_html=True)

    st.subheader("Step-by-Step Cleaning Audit Log")
    st.dataframe(sup["cleaning_log"], use_container_width=True, hide_index=True)

    col_a, col_b = st.columns(2)
    with col_a:
        st.subheader("Row Reconciliation Waterfall")
        fig_wf = go.Figure(go.Waterfall(
            orientation="v",
            measure=["absolute", "relative", "relative", "relative", "relative", "total"],
            x=["Raw Rows", "Duplicates", "Test Orders", "Refund Rows", "Cancelled", "Clean Delivered"],
            y=[aud["raw_rows"], -aud["duplicate_order_id_rows_removed"], -aud["test_rows_removed_after_dedup"],
               -aud["refund_rows_separated"], -aud["cancelled_rows_excluded"], aud["delivered_orders_clean"]],
            textposition="outside",
            decreasing={"marker": {"color": "#DC2626"}},
            totals={"marker": {"color": "#0D9488"}},
        ))
        fig_wf.update_layout(height=360, margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig_wf, use_container_width=True)

    with col_b:
        st.subheader("Raw City Spelling Variants Standardized")
        cv = pd.DataFrame(list(aud["city_variant_counts"].items()), columns=["Raw City String", "Raw Row Count"])
        cv["Raw City String"] = cv["Raw City String"].apply(lambda s: f"'{s}'" if s != s.strip() else s)
        fig_cv = px.bar(cv.sort_values("Raw Row Count"), x="Raw Row Count", y="Raw City String", orientation="h", color_discrete_sequence=["#2563EB"])
        fig_cv.update_layout(height=360, margin=dict(l=10, r=10, t=20, b=10))
        st.plotly_chart(fig_cv, use_container_width=True)

    st.warning(
        "**Critical Join Catch:** In the raw data, **2,946 day-order refunds** occurred between 00:00–04:00 IST while **1,357 night-order refunds** occurred during the day. "
        "Joining refunds by `order_id` (stripping `-R`) instead of refund timestamp prevents catastrophic night vs day refund distortion."
    )


# ===========================================================================
# PAGE 3: NIGHT VS DAY ANALYSIS
# ===========================================================================
elif page == "3. Night vs Day Analysis":
    st.title("🌗 Night vs Day Comparison")
    ue = sup["ue_summary"]
    ue_nd = ue[ue["segment"].isin(["Night", "Day"])]

    c1, c2 = st.columns(2)
    with c1:
        fig_aov = px.bar(
            ue_nd, x="segment", y="aov", color="segment", color_discrete_map=PALETTE, text="aov",
            title="Average Order Value (₹) — Since Launch", labels={"segment": "", "aov": "AOV (₹)"},
        )
        fig_aov.update_traces(texttemplate="₹%{text:.2f}", textposition="outside")
        fig_aov.update_layout(height=330, showlegend=False)
        st.plotly_chart(fig_aov, use_container_width=True)
    with c2:
        fig_ot = px.bar(
            ue_nd, x="segment", y="ontime_pct", color="segment", color_discrete_map=PALETTE, text="ontime_pct",
            title="On-Time Delivery % — Since Launch", labels={"segment": "", "ontime_pct": "On-Time %"},
        )
        fig_ot.update_traces(texttemplate="%{text:.2f}%", textposition="outside")
        fig_ot.update_layout(height=330, showlegend=False, yaxis_range=[0, 100])
        st.plotly_chart(fig_ot, use_container_width=True)

    c3, c4 = st.columns(2)
    with c3:
        fig_ref = px.bar(
            ue_nd, x="segment", y="refund_rate_pct", color="segment", color_discrete_map=PALETTE, text="refund_rate_pct",
            title="Refund Rate (% of GMV) — Since Launch", labels={"segment": "", "refund_rate_pct": "Refund Rate (%)"},
        )
        fig_ref.update_traces(texttemplate="%{text:.2f}%", textposition="outside")
        fig_ref.update_layout(height=330, showlegend=False)
        st.plotly_chart(fig_ref, use_container_width=True)
    with c4:
        fig_cm = px.bar(
            ue_nd, x="segment", y=["cm_pre_store_per_order", "cm_official_per_order"], barmode="group",
            title="CM per Order: Before vs After Fixed Night Store Cost",
            labels={"value": "₹ / Order", "segment": "", "variable": "Metric"},
            color_discrete_sequence=["#2563EB", "#DC2626"],
        )
        fig_cm.add_hline(y=0, line_dash="dash", line_color="#0f172a")
        fig_cm.update_layout(height=330, legend=dict(orientation="h", y=1.12))
        st.plotly_chart(fig_cm, use_container_width=True)

    st.subheader("Daily Night vs Day GMV (Filtered)")
    daily = df_f.groupby(["order_date", "day_part"], as_index=False)["gmv"].sum()
    fig_d = px.line(daily, x="order_date", y="gmv", color="day_part", color_discrete_map=PALETTE,
                    labels={"order_date": "Date (IST)", "gmv": "GMV (₹)", "day_part": ""})
    fig_d.update_layout(height=330, margin=dict(l=10, r=10, t=20, b=10))
    st.plotly_chart(fig_d, use_container_width=True)


# ===========================================================================
# PAGE 4: CITY PERFORMANCE
# ===========================================================================
elif page == "4. City Performance":
    st.title("🏙️ City Profitability & Night vs Day Performance")
    city_df = sup["ue_city"].copy()
    city_n = city_df[city_df["day_part"] == "Night"].sort_values("cm_official_per_order")

    c1, c2 = st.columns(2)
    with c1:
        fig_c = px.bar(
            city_n, x="city", y="cm_official_per_order", text="cm_official_per_order",
            color="cm_official_per_order", color_continuous_scale=["#DC2626", "#F97316", "#FACC15"],
            title="Night Contribution Margin per Order by City (₹)",
            labels={"city": "City", "cm_official_per_order": "CM / Night Order (₹)"},
        )
        fig_c.add_hline(y=0, line_dash="dash", line_color="#0f172a")
        fig_c.update_traces(texttemplate="₹%{text:.2f}", textposition="outside")
        fig_c.update_layout(height=360, coloraxis_showscale=False)
        st.plotly_chart(fig_c, use_container_width=True)

    with c2:
        fig_gmv = px.bar(
            city_df, x="city", y="net_gmv", color="day_part", barmode="group",
            color_discrete_map=PALETTE, title="Net GMV by City (Night vs Day, Since Launch)",
            labels={"city": "City", "net_gmv": "Net GMV (₹)", "day_part": ""},
        )
        fig_gmv.update_layout(height=360)
        st.plotly_chart(fig_gmv, use_container_width=True)

    st.subheader("City-Level Economics Table (Incl. ₹5.15 L Fixed Night Store Cost / City)")
    st.dataframe(city_df, use_container_width=True, hide_index=True)

    st.success(
        "**Strategic Opportunity:** Bengaluru (**-₹1.77/order**) and Mumbai (**-₹9.41/order**) are near breakeven — "
        "adding just **~1–2 extra orders per store-night** (or trimming fixed store hours) makes them profitable. "
        "Hyderabad (**-₹52.14/order**) and Gurugram (**-₹50.65/order**) account for **83.8%** of total night losses."
    )


# ===========================================================================
# PAGE 5: UNIT ECONOMICS WATERFALL (M2)
# ===========================================================================
elif page == "5. Unit Economics Waterfall":
    st.title("💰 M2: Unit Economics & Contribution Margin Waterfall")
    mode = st.radio("View Mode", ["Per Order (₹)", "Total Since Launch (₹)"], horizontal=True)
    ue_n = sup["ue_summary"][sup["ue_summary"]["segment"] == "Night"].iloc[0]
    n_ord = ue_n["orders"]
    div = n_ord if mode.startswith("Per") else 1.0

    st.markdown(
        "**Official `cost_sheet.json` Formula:** `Net Revenue = 22% × (GMV − Discount) + Delivery Fee`  "
        "| `Contribution Margin = Net Revenue − Rider Cost − Packaging − Night Store Cost (incl. zero-order store-nights)`"
    )

    labels = ["Goods Margin\n(22% of GMV−Disc)", "Delivery Fee", "Rider Cost", "Packaging Cost", "Night Store\nFixed Cost", "Contribution Margin"]
    vals = [
        ue_n["goods_margin_22pct"] / div,
        ue_n["delivery_fee"] / div,
        -ue_n["rider_cost"] / div,
        -ue_n["packaging_cost"] / div,
        -ue_n["night_store_cost_total"] / div,
        ue_n["cm_official_total"] / div,
    ]
    fig_wf = go.Figure(go.Waterfall(
        orientation="v",
        measure=["relative", "relative", "relative", "relative", "relative", "total"],
        x=labels,
        y=vals,
        text=[fmt_inr(v, 2 if div > 1 else 0) for v in vals],
        textposition="outside",
        increasing={"marker": {"color": "#0D9488"}},
        decreasing={"marker": {"color": "#DC2626"}},
        totals={"marker": {"color": "#4F46E5"}},
    ))
    fig_wf.update_layout(height=420, title=f"Night Order Financial Waterfall — {mode}", margin=dict(l=20, r=20, t=50, b=20))
    st.plotly_chart(fig_wf, use_container_width=True)

    st.subheader("Full GMV-to-Contribution-Margin Reconciliation Table")
    st.dataframe(sup["ue_summary"], use_container_width=True, hide_index=True)

    st.caption(
        f"Note: Fixed night store cost = **16 night-enabled stores × 56 nights × ₹{NIGHT_STORE_COST_PER_STORE_NIGHT:,.0f} = ₹2,060,800** "
        "(zero-order store-nights explicitly checked: **0 out of 896** had zero orders)."
    )


# ===========================================================================
# PAGE 6: CUSTOMER BEHAVIOUR
# ===========================================================================
elif page == "6. Customer Behaviour":
    st.title("👥 Customer Behaviour & Retention")
    c1, c2, c3 = st.columns(3)
    c1.markdown(kpi_html("Night Repeat Rate", "85.72%", "7,687 / 8,968 night customers ≥2 orders", "pos"), unsafe_allow_html=True)
    c2.markdown(kpi_html("Night User Day Orders", "3.439", "vs 3.437 for Day-only users"), unsafe_allow_html=True)
    c3.markdown(kpi_html("W9-12 → W13-16 Retention", "94.60%", "vs 78.14% for Day-only users", "pos"), unsafe_allow_html=True)

    col_a, col_b = st.columns(2)
    with col_a:
        nf = sup["night_freq"]
        fig_nf = px.bar(
            nf, x="night_orders_placed", y="customer_count",
            title="Distribution of Night Orders per Night Customer (Since Launch)",
            labels={"night_orders_placed": "Night Orders Placed", "customer_count": "Unique Customers"},
            color_discrete_sequence=["#4F46E5"],
        )
        fig_nf.update_layout(height=360)
        st.plotly_chart(fig_nf, use_container_width=True)

    with col_b:
        st.subheader("Cohort Comparison (Observational, Non-Causal)")
        st.dataframe(sup["bonus_a_cohort"], use_container_width=True, hide_index=True)
        st.info(
            "**Finding:** Night customers order virtually the *exact same* number of daytime orders (**3.439 vs 3.437**) "
            "and GMV (**₹1,976.54 vs ₹1,978.02**) as day-only customers. Night orders are incremental — neither cannibalizing "
            "nor strongly boosting daytime orders."
        )


# ===========================================================================
# PAGE 7: EXPERIMENT ANALYSIS (M4)
# ===========================================================================
elif page == "7. Experiment Analysis":
    st.title("🧪 M4: Free-Delivery Experiment & Novelty Effect")
    rand = sup["exp_sum"]["randomization"]
    nt = sup["exp_sum"]["novelty_trend"]

    c1, c2, c3, c4 = st.columns(4)
    c1.markdown(kpi_html("Assigned Users", f"{rand['total_assigned']:,}", f"50.23% Treat / 49.77% Ctrl"), unsafe_allow_html=True)
    c2.markdown(kpi_html("SRM Check", f"p = {rand['srm_p_value']:.4f}", rand["srm_status"], "pos"), unsafe_allow_html=True)
    c3.markdown(kpi_html("Overall Order Lift", "+14.85%", "0.7467 vs 0.6501 (p < 0.0001)", "pos"), unsafe_allow_html=True)
    c4.markdown(kpi_html("CM Pre-Store Lift", "-30.96%", "₹27.82 vs ₹40.30 / user", "neg"), unsafe_allow_html=True)

    st.subheader("Weekly Novelty Effect — Lift Collapsed from +36.6% to -0.03%")
    wk_e = sup["exp_weekly"]
    col_l, col_r = st.columns([1.3, 1])
    with col_l:
        fig_nov = go.Figure()
        fig_nov.add_trace(go.Scatter(
            x=wk_e["week_label"], y=wk_e["lift_pct"], mode="lines+markers+text",
            text=[f"{v:+.1f}%" for v in wk_e["lift_pct"]], textposition="top center",
            line=dict(color="#2563EB", width=3), marker=dict(size=9),
            name="Lift % (Free Delivery vs Control)",
        ))
        fig_nov.add_hline(y=0, line_dash="dash", line_color="#DC2626")
        fig_nov.update_layout(
            height=360, yaxis_title="Lift in Night Orders / User (%)",
            title=f"Weekly Lift Decay (Slope = {nt['slope_pct_pts_per_week']} pp/wk, R² = {nt['r_squared']}, p = {nt['p_value']})",
            margin=dict(l=10, r=10, t=45, b=10),
        )
        st.plotly_chart(fig_nov, use_container_width=True)

    with col_r:
        fig_cm_u = go.Figure()
        fig_cm_u.add_trace(go.Bar(x=wk_e["week_label"], y=wk_e["ctrl_cm_pre_store_per_user"], name="Control", marker_color="#64748B"))
        fig_cm_u.add_trace(go.Bar(x=wk_e["week_label"], y=wk_e["treat_cm_pre_store_per_user"], name="Free Delivery", marker_color="#DC2626"))
        fig_cm_u.update_layout(
            height=360, barmode="group", yaxis_title="Variable CM / Assigned User (₹)",
            title="Weekly Variable CM per Assigned User", legend=dict(orientation="h", y=1.12),
            margin=dict(l=10, r=10, t=45, b=10),
        )
        st.plotly_chart(fig_cm_u, use_container_width=True)

    st.subheader("Statistical Hypothesis Testing (Assigned User = Unit of Randomization)")
    st.dataframe(sup["exp_tests"], use_container_width=True, hide_index=True)

    with st.expander("View City-Level Experiment Lift & Randomization Balance Checks"):
        c_a, c_b = st.columns(2)
        c_a.dataframe(sup["exp_city"], use_container_width=True, hide_index=True)
        c_b.json(rand)


# ===========================================================================
# PAGE 8: HOURLY ANALYSIS
# ===========================================================================
elif page == "8. Hourly Analysis":
    st.title("⏰ Hourly Demand, Margin & Delivery Performance")
    hr = sup["ue_hour"].copy()

    c1, c2 = st.columns(2)
    with c1:
        fig_ho = px.bar(
            hr, x="order_hour", y="orders", color="day_part", color_discrete_map=PALETTE,
            title="Delivered Orders by IST Hour (Since Launch)", labels={"order_hour": "Hour (IST)", "orders": "Orders"},
        )
        fig_ho.update_layout(height=340)
        st.plotly_chart(fig_ho, use_container_width=True)
    with c2:
        fig_hcm = px.bar(
            hr, x="order_hour", y="cm_official_per_order", color="day_part", color_discrete_map=PALETTE,
            title="Contribution Margin per Order by IST Hour (₹)", labels={"order_hour": "Hour (IST)", "cm_official_per_order": "CM / Order (₹)"},
        )
        fig_hcm.add_hline(y=0, line_dash="dash", line_color="#0f172a")
        fig_hcm.update_layout(height=340)
        st.plotly_chart(fig_hcm, use_container_width=True)

    c3, c4 = st.columns(2)
    with c3:
        fig_hgmv = px.line(
            hr, x="order_hour", y="gmv", markers=True, color_discrete_sequence=["#2563EB"],
            title="Total GMV by IST Hour (₹)", labels={"order_hour": "Hour (IST)", "gmv": "GMV (₹)"},
        )
        fig_hgmv.update_layout(height=320)
        st.plotly_chart(fig_hgmv, use_container_width=True)
    with c4:
        fig_hot = px.line(
            hr, x="order_hour", y="ontime_pct", markers=True, color_discrete_sequence=["#0D9488"],
            title="On-Time Delivery % by IST Hour", labels={"order_hour": "Hour (IST)", "ontime_pct": "On-Time %"},
        )
        fig_hot.update_layout(height=320, yaxis_range=[40, 100])
        st.plotly_chart(fig_hot, use_container_width=True)

    st.dataframe(hr, use_container_width=True, hide_index=True)


# ===========================================================================
# PAGE 9: BONUS A & B (DAYTIME BEHAVIOUR + 4-WEEK FORECAST)
# ===========================================================================
elif page == "9. Bonus: Forecast & Daytime":
    st.title("🚀 Bonus A & B: 4-Week Night Demand Forecast & Daytime Behaviour")
    tab_b, tab_a = st.tabs(["Bonus B: 4-Week Night Demand Forecast", "Bonus A: Night Users' Daytime Behaviour"])

    with tab_b:
        bs = sup["bonus_b_sum"]
        st.markdown(f"**Best Model:** `{bs['best_model']}` | **Validation:** {bs['validation_split']}")
        c1, c2, c3 = st.columns(3)
        c1.markdown(kpi_html("Historical 8 Weeks", f"{bs['historical_total_8wk']:,}", "W9–W16 night orders"), unsafe_allow_html=True)
        c2.markdown(kpi_html("Forecast Next 4 Weeks", f"{bs['forecast_total_4wk']:,}", f"~{bs['forecast_avg_daily']}/night avg", "pos"), unsafe_allow_html=True)
        best_val = next(
            (r for r in bs["validation_results"] if r["model"] == bs["best_model"]),
            min(bs["validation_results"], key=lambda r: r["rmse"]),
        )
        c3.markdown(kpi_html("Holdout MAPE", f"{best_val['mape_pct']:.2f}%", f"RMSE: {best_val['rmse']:.2f} ({best_val['model'].split(' (')[0]})"), unsafe_allow_html=True)

        fc = sup["bonus_b_daily"]
        hist = fc[fc["type"] == "Historical"]
        pred = fc[fc["type"] == "Forecast"]
        fig_fc = go.Figure()
        fig_fc.add_trace(go.Scatter(x=hist["order_date"], y=hist["night_orders"], name="Historical", line=dict(color="#0F172A", width=2)))
        fig_fc.add_trace(go.Scatter(x=pred["order_date"], y=pred["upper_95"], mode="lines", line=dict(width=0), showlegend=False))
        fig_fc.add_trace(go.Scatter(
            x=pred["order_date"], y=pred["lower_95"], mode="lines", line=dict(width=0),
            fill="tonexty", fillcolor="rgba(37, 99, 235, 0.16)", name="95% Prediction Interval",
        ))
        fig_fc.add_trace(go.Scatter(x=pred["order_date"], y=pred["night_orders"], name="4-Week Forecast", line=dict(color="#2563EB", width=2.5, dash="dash")))
        fig_fc.update_layout(height=400, title="Daily Night Orders: Historical (W9–W16) & 4-Week Forecast (W17–W20)", xaxis_title="Date", yaxis_title="Night Orders")
        st.plotly_chart(fig_fc, use_container_width=True)

        st.subheader("Time-Based Model Validation Leaderboard (14-Day Holdout)")
        st.dataframe(sup["bonus_b_val"], use_container_width=True, hide_index=True)
        st.caption("Limitations: " + " | ".join(bs["limitations"]))

    with tab_a:
        st.subheader("Do Night Users Order More During the Day?")
        st.dataframe(sup["bonus_a_cohort"], use_container_width=True, hide_index=True)
        bc = sup["bonus_a_city"]
        fig_ba = px.bar(
            bc, x="city", y="avg_post_day_orders", color="cohort", barmode="group",
            title="Avg Daytime Orders per Customer (Since Launch) by City & Cohort",
            color_discrete_sequence=["#64748B", "#4F46E5"],
        )
        fig_ba.update_layout(height=360)
        st.plotly_chart(fig_ba, use_container_width=True)
        st.warning(sup["bonus_a_sum"]["causal_warning"])


# ===========================================================================
# PAGE 10: BONUS C — ASK THE DATA AI SQL ASSISTANT
# ===========================================================================
elif page == "10. Ask the Data (AI SQL)":
    st.title("💬 Bonus C: Ask the Data (Safe Read-Only SQL Assistant)")
    st.caption("Ask a business question in plain English — or run a safe read-only SQL query directly against the cleaned SQLite database (`zippto_clean.sqlite`). Write/DDL statements are strictly blocked.")

    examples = [
        "Which city has the worst night margin?",
        "What is the most profitable hour?",
        "Are night customers repeat customers?",
        "Did free delivery increase orders?",
        "What is the refund rate by city?",
        "What is the on-time delivery percentage?",
    ]
    st.markdown("**Quick questions:**")
    q_cols = st.columns(3)
    preset = None
    for i, ex in enumerate(examples):
        if q_cols[i % 3].button(ex, key=f"btn_{i}", use_container_width=True):
            preset = ex

    user_q = st.text_input("Ask a question about Zippto Night Owl:", value=preset or "Which city has the worst night margin?")
    if st.button("Run Verified Query", type="primary") or preset:
        ans = answer_natural_language_question(user_q)
        st.subheader(ans["title"])
        st.write(ans["explanation"])
        with st.expander("View Generated Read-Only SQL", expanded=True):
            st.code(ans["sql"], language="sql")
        if ans["error"]:
            st.error(ans["error"])
        else:
            st.dataframe(ans["result_df"], use_container_width=True, hide_index=True)

    st.markdown("---")
    st.subheader("Custom Read-Only SQL Sandbox")
    custom_sql = st.text_area(
        "Enter SELECT / WITH query:",
        value="SELECT city, day_part, COUNT(*) AS orders, ROUND(AVG(gmv), 2) AS aov FROM orders_clean WHERE since_launch = 1 GROUP BY city, day_part;",
        height=100,
    )
    if st.button("Execute Safe SQL"):
        res_df, err = execute_safe_readonly_sql(custom_sql)
        if err:
            st.error(err)
        else:
            st.dataframe(res_df, use_container_width=True, hide_index=True)


# ===========================================================================
# PAGE 11: M3 ALL 12 QUESTIONS & M7 AI JUDGMENT
# ===========================================================================
elif page == "11. 12 Questions & AI Judgment":
    st.title("📋 M3: All 12 Official Business Questions & M7: AI Judgment")
    tab1, tab2 = st.tabs(["M3: All 12 Questions & SQL", "M7: AI Judgment & Verification"])

    with tab1:
        at = sup["answer_table"]
        for row in at.itertuples():
            with st.expander(f"Q{row.q_num:02d}: {row.question}  →  **{row.answer}**"):
                st.markdown(f"**Verified Answer:** `{row.answer}`  |  **Python Check:** <span class='badge-pass'>{row.python_verified}</span>", unsafe_allow_html=True)
                st.caption(row.notes)
                st.code(row.sql_query, language="sql")
        st.download_button(
            "⬇️ Download All 12 Answers (CSV)",
            data=at.to_csv(index=False).encode("utf-8"),
            file_name="answer_table.csv",
            mime="text/csv",
        )

    with tab2:
        st.markdown(
            """
            ### M7: Transparent AI Usage, Mistake Caught & Human Verification

            1. **Where AI Assisted:** Schema profiling, Python cleaning pipeline (`src/data_cleaning.py`), SQLite query authoring (`sql/all_12_questions.sql`), unit economics waterfall, SciPy hypothesis tests, Streamlit UI, and automated pytest suite.
            2. **Independent Verification:** Every single one of the 12 official business questions was calculated twice — once in SQL (`sqlite3`) and once independently in Python (`pandas`) — with automated `assert` checks and `pytest` tests.
            3. **Genuine Mistake Caught During Development:**
               - **Mistake:** During initial city-name standardization, the dictionary mapped `'bengaluru'`, `'bangalore'`, `'blr'`, `'hyderabad'`, and `'hyd'` without calling `.strip()` on raw city strings.
               - **How Discovered:** An automated assertion (`assert orders_raw["city_clean"].isna().sum() == 0`) immediately flagged **20,665 unmapped rows**!
               - **Root Cause:** Raw `orders.csv` contained trailing spaces in `'bengaluru '` (11,624 rows) and `'hyderabad '` (9,041 rows).
               - **Correction:** Added `.str.strip().str.lower()` prior to mapping, reducing unmapped rows from **20,665 → 0** and confirming 100% agreement with `stores.csv`.
            4. **Second Real Environment Catch:** Windows Application Control blocked Cython DLLs for `duckdb` and `statsmodels.statespace`. We caught this immediately on import and switched cleanly to built-in `sqlite3` (ANSI SQL compatible with DuckDB) and a pure-NumPy additive Holt-Winters optimizer — preserving full reproducibility with zero external DLL blockers.
            5. **Human Judgment Required:** Choosing the CFO recommendation (*selective continuation + ending free delivery* rather than blanket shutdown) required weighing near-breakeven Bengaluru/Mumbai losses against the collapsed novelty curve (+36.6% → -0.03%) and fixed store overhead.
            """
        )
