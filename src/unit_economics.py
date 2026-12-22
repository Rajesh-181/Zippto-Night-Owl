"""M2: Unit economics, contribution margin waterfall, and profitability breakdowns."""
import json
import sqlite3
import numpy as np
import pandas as pd

from config import (
    DB_PATH,
    REPORTS_DIR,
    GROSS_MARGIN_RATE,
    PACKAGING_COST_PER_ORDER,
    NIGHT_STORE_COST_PER_STORE_NIGHT,
)


def compute_unit_economics() -> dict:
    conn = sqlite3.connect(DB_PATH)
    orders_post = pd.read_sql_query("SELECT * FROM orders_clean WHERE since_launch = 1", conn)
    store_nights = pd.read_sql_query("SELECT * FROM store_nights", conn)
    conn.close()

    # --- Overall Night vs Day summary (since launch) ---
    summary_rows = []
    for part, is_n in [("Night", 1), ("Day", 0), ("Total", None)]:
        sub = orders_post if is_n is None else orders_post[orders_post["is_night"] == is_n]
        n_orders = len(sub)
        gmv = float(sub["gmv"].sum())
        refunds = float(sub["refund_amount"].sum())
        discounts = float(sub["discount"].sum())
        delivery_fee = float(sub["delivery_fee"].sum())
        net_gmv = gmv - refunds
        goods_margin_pre_ref = GROSS_MARGIN_RATE * (gmv - discounts)
        net_rev_official = goods_margin_pre_ref + delivery_fee
        net_rev_post_ref = GROSS_MARGIN_RATE * (gmv - refunds - discounts) + delivery_fee
        rider_cost = float(sub["rider_cost_per_order"].sum())
        pack_cost = float(sub["packaging_cost"].sum())

        # Include ALL store-nights (including zero-order store-nights!) for Night & Total
        if is_n in (1, None):
            night_store_cost = float(store_nights["night_store_cost"].sum())
            active_store_cost = float(store_nights.loc[store_nights["has_orders"] == 1, "night_store_cost"].sum())
            zero_order_store_cost = float(store_nights.loc[store_nights["has_orders"] == 0, "night_store_cost"].sum())
            n_store_nights = len(store_nights)
            n_zero_sn = int((store_nights["has_orders"] == 0).sum())
        else:
            night_store_cost = 0.0
            active_store_cost = 0.0
            zero_order_store_cost = 0.0
            n_store_nights = 0
            n_zero_sn = 0

        cm_pre_store = net_rev_official - rider_cost - pack_cost
        cm_official = cm_pre_store - night_store_cost
        cm_post_ref = net_rev_post_ref - rider_cost - pack_cost - night_store_cost

        summary_rows.append({
            "segment": part,
            "orders": n_orders,
            "gmv": round(gmv, 2),
            "refunds": round(refunds, 2),
            "net_gmv": round(net_gmv, 2),
            "discounts": round(discounts, 2),
            "delivery_fee": round(delivery_fee, 2),
            "goods_margin_22pct": round(goods_margin_pre_ref, 2),
            "net_revenue_official": round(net_rev_official, 2),
            "net_revenue_post_refund": round(net_rev_post_ref, 2),
            "rider_cost": round(rider_cost, 2),
            "packaging_cost": round(pack_cost, 2),
            "night_store_cost_total": round(night_store_cost, 2),
            "night_store_cost_active": round(active_store_cost, 2),
            "night_store_cost_zero_order": round(zero_order_store_cost, 2),
            "store_nights_total": n_store_nights,
            "store_nights_zero_order": n_zero_sn,
            "cm_pre_store_total": round(cm_pre_store, 2),
            "cm_official_total": round(cm_official, 2),
            "cm_post_refund_total": round(cm_post_ref, 2),
            "aov": round(gmv / n_orders, 2),
            "refund_rate_pct": round(100.0 * refunds / gmv, 2),
            "ontime_pct": round(100.0 * sub["is_on_time"].mean(), 2),
            "cm_pre_store_per_order": round(cm_pre_store / n_orders, 2),
            "cm_official_per_order": round(cm_official / n_orders, 2),
            "cm_post_refund_per_order": round(cm_post_ref / n_orders, 2),
            "cm_margin_pct_of_gmv": round(100.0 * cm_official / gmv, 2),
        })

    summary_df = pd.DataFrame(summary_rows)
    summary_df.to_csv(REPORTS_DIR / "unit_economics_summary.csv", index=False)

    # --- City x Day/Night profitability (including zero-order store-nights per city!) ---
    city_rows = []
    for city in sorted(orders_post["city"].unique()):
        sn_city = store_nights[store_nights["city"] == city]
        for part, is_n in [("Night", 1), ("Day", 0)]:
            sub = orders_post[(orders_post["city"] == city) & (orders_post["is_night"] == is_n)]
            n_orders = len(sub)
            gmv = float(sub["gmv"].sum())
            refunds = float(sub["refund_amount"].sum())
            discounts = float(sub["discount"].sum())
            delivery_fee = float(sub["delivery_fee"].sum())
            net_rev = GROSS_MARGIN_RATE * (gmv - discounts) + delivery_fee
            net_rev_post_ref = GROSS_MARGIN_RATE * (gmv - refunds - discounts) + delivery_fee
            rider_cost = float(sub["rider_cost_per_order"].sum())
            pack_cost = float(sub["packaging_cost"].sum())
            night_store_cost = float(sn_city["night_store_cost"].sum()) if is_n == 1 else 0.0
            n_zero_sn = int((sn_city["has_orders"] == 0).sum()) if is_n == 1 else 0
            cm_pre_store = net_rev - rider_cost - pack_cost
            cm_official = cm_pre_store - night_store_cost
            cm_post_ref = net_rev_post_ref - rider_cost - pack_cost - night_store_cost

            city_rows.append({
                "city": city,
                "day_part": part,
                "orders": n_orders,
                "gmv": round(gmv, 2),
                "refunds": round(refunds, 2),
                "net_gmv": round(gmv - refunds, 2),
                "discounts": round(discounts, 2),
                "delivery_fee": round(delivery_fee, 2),
                "net_revenue_official": round(net_rev, 2),
                "rider_cost": round(rider_cost, 2),
                "packaging_cost": round(pack_cost, 2),
                "night_store_cost": round(night_store_cost, 2),
                "store_nights_zero_order": n_zero_sn,
                "cm_pre_store_total": round(cm_pre_store, 2),
                "cm_official_total": round(cm_official, 2),
                "cm_post_refund_total": round(cm_post_ref, 2),
                "aov": round(gmv / n_orders, 2) if n_orders else 0.0,
                "refund_rate_pct": round(100.0 * refunds / gmv, 2) if gmv else 0.0,
                "ontime_pct": round(100.0 * sub["is_on_time"].mean(), 2) if n_orders else 0.0,
                "cm_pre_store_per_order": round(cm_pre_store / n_orders, 2) if n_orders else 0.0,
                "cm_official_per_order": round(cm_official / n_orders, 2) if n_orders else 0.0,
                "cm_post_refund_per_order": round(cm_post_ref / n_orders, 2) if n_orders else 0.0,
                "night_store_cost_per_order": round(night_store_cost / n_orders, 2) if (is_n == 1 and n_orders) else 0.0,
            })

    city_df = pd.DataFrame(city_rows)
    city_df.to_csv(REPORTS_DIR / "unit_economics_by_city.csv", index=False)

    # --- Hourly economics (since launch) ---
    # Distribute total fixed night store cost proportionally to night order count across hours 0..3 for display;
    # keep unallocated view explicit too.
    total_night_orders = int((orders_post["is_night"] == 1).sum())
    total_night_store_cost = float(store_nights["night_store_cost"].sum())
    fixed_cost_per_night_order = total_night_store_cost / total_night_orders if total_night_orders else 0.0

    hourly_rows = []
    for hr in range(24):
        sub = orders_post[orders_post["order_hour"] == hr]
        n = len(sub)
        if n == 0:
            continue
        gmv = float(sub["gmv"].sum())
        refunds = float(sub["refund_amount"].sum())
        discounts = float(sub["discount"].sum())
        dfee = float(sub["delivery_fee"].sum())
        net_rev = GROSS_MARGIN_RATE * (gmv - discounts) + dfee
        rc = float(sub["rider_cost_per_order"].sum())
        pc = float(sub["packaging_cost"].sum())
        nsc = fixed_cost_per_night_order * n if hr < 4 else 0.0
        cm_pre = net_rev - rc - pc
        cm_off = cm_pre - nsc
        hourly_rows.append({
            "order_hour": hr,
            "hour_band": sub["hour_band"].iloc[0],
            "day_part": "Night" if hr < 4 else "Day",
            "orders": n,
            "gmv": round(gmv, 2),
            "aov": round(gmv / n, 2),
            "refund_rate_pct": round(100.0 * refunds / gmv, 2),
            "ontime_pct": round(100.0 * sub["is_on_time"].mean(), 2),
            "rider_cost_per_order": round(rc / n, 2),
            "net_revenue_per_order": round(net_rev / n, 2),
            "cm_pre_store_per_order": round(cm_pre / n, 2),
            "night_store_cost_per_order_alloc": round(nsc / n, 2),
            "cm_official_per_order": round(cm_off / n, 2),
            "cm_official_total": round(cm_off, 2),
        })

    hourly_df = pd.DataFrame(hourly_rows)
    hourly_df.to_csv(REPORTS_DIR / "unit_economics_by_hour.csv", index=False)

    # --- Hour-band summary ---
    band_df = orders_post.groupby("hour_band", as_index=False).agg(
        orders=("order_id", "count"),
        gmv=("gmv", "sum"),
        refunds=("refund_amount", "sum"),
        discounts=("discount", "sum"),
        delivery_fee=("delivery_fee", "sum"),
        net_revenue=("net_revenue_pre_refund", "sum"),
        rider_cost=("rider_cost_per_order", "sum"),
        packaging_cost=("packaging_cost", "sum"),
        cm_pre_store=("cm_pre_store_cost", "sum"),
        ontime_pct=("is_on_time", lambda s: round(100.0 * s.mean(), 2)),
    )
    band_df["night_store_cost"] = np.where(band_df["hour_band"].str.startswith("00-03"), total_night_store_cost, 0.0)
    band_df["cm_official_total"] = band_df["cm_pre_store"] - band_df["night_store_cost"]
    band_df["cm_official_per_order"] = (band_df["cm_official_total"] / band_df["orders"]).round(2)
    band_df["aov"] = (band_df["gmv"] / band_df["orders"]).round(2)
    band_df.to_csv(REPORTS_DIR / "unit_economics_by_band.csv", index=False)

    # --- Waterfall for Night (per order and total) ---
    night_row = summary_df[summary_df["segment"] == "Night"].iloc[0].to_dict()
    day_row = summary_df[summary_df["segment"] == "Day"].iloc[0].to_dict()

    # Check breakeven night orders per store-night
    cm_pre_per_night_order = night_row["cm_pre_store_per_order"]
    breakeven_orders_per_store_night = (
        NIGHT_STORE_COST_PER_STORE_NIGHT / cm_pre_per_night_order if cm_pre_per_night_order > 0 else None
    )

    result = {
        "night_summary": night_row,
        "day_summary": day_row,
        "city_night": city_df[city_df["day_part"] == "Night"].sort_values("cm_official_per_order").to_dict(orient="records"),
        "breakeven_orders_per_store_night": round(breakeven_orders_per_store_night, 1) if breakeven_orders_per_store_night else None,
        "note_on_refunds": "Official cost_sheet.json defines Net revenue = 22%*(GMV - discount) + delivery_fee. Refund-adjusted CM is also computed for sensitivity.",
    }
    with open(REPORTS_DIR / "unit_economics_key.json", "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)

    print("=== M2 UNIT ECONOMICS SUMMARY (Since Launch) ===")
    print(summary_df[["segment", "orders", "aov", "refund_rate_pct", "ontime_pct", "cm_pre_store_per_order", "cm_official_per_order", "cm_post_refund_per_order", "cm_official_total"]].to_string(index=False))
    print("\n=== CITY NIGHT PROFITABILITY (Sorted worst to best) ===")
    print(city_df[city_df["day_part"] == "Night"].sort_values("cm_official_per_order")[["city", "orders", "aov", "cm_pre_store_per_order", "night_store_cost_per_order", "cm_official_per_order", "cm_official_total", "store_nights_zero_order"]].to_string(index=False))
    print("\n=== HOURLY NIGHT vs SELECTED DAY ===")
    print(hourly_df[["order_hour", "orders", "aov", "rider_cost_per_order", "cm_pre_store_per_order", "cm_official_per_order"]].head(8).to_string(index=False))
    return result


if __name__ == "__main__":
    compute_unit_economics()
