"""Generate crisp, executive vector PDFs using matplotlib:
- reports/cfo_memo.pdf (M6: Strictly ONE-PAGE CFO memo)
- reports/data_quality_report.pdf (M1: Data quality audit summary)
- reports/experiment_report.pdf (M4: Experiment & novelty effect report)
"""
import json
import textwrap
from pathlib import Path
from PIL import Image
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import numpy as np
import pandas as pd

from config import CLEAN_DATA_DIR, REPORTS_DIR


def save_fig_as_pdf(fig, out_path: Path, dpi: int = 220):
    """Render matplotlib figure via Agg PNG -> crisp PDF via Pillow (avoids blocked fontTools DLL)."""
    png_path = out_path.with_suffix(".tmp.png")
    fig.savefig(png_path, format="png", dpi=dpi, facecolor="white")
    plt.close(fig)
    with Image.open(png_path) as im:
        im.convert("RGB").save(out_path, "PDF", resolution=float(dpi))
    if png_path.exists():
        png_path.unlink()
    print(f"Saved: {out_path}")


def load_all():
    with open(CLEAN_DATA_DIR / "audit_summary.json", "r", encoding="utf-8") as f:
        audit = json.load(f)
    with open(REPORTS_DIR / "experiment_summary.json", "r", encoding="utf-8") as f:
        exp_sum = json.load(f)
    ue_sum = pd.read_csv(REPORTS_DIR / "unit_economics_summary.csv")
    ue_city = pd.read_csv(REPORTS_DIR / "unit_economics_by_city.csv")
    exp_wk = pd.read_csv(REPORTS_DIR / "experiment_weekly_novelty.csv")
    exp_tests = pd.read_csv(REPORTS_DIR / "experiment_metrics_tests.csv")
    cleaning_log = pd.read_csv(CLEAN_DATA_DIR / "cleaning_log.csv")
    return audit, exp_sum, ue_sum, ue_city, exp_wk, exp_tests, cleaning_log


def generate_cfo_memo(audit, exp_sum, ue_sum, ue_city, exp_wk):
    """Create a tight, executive ONE-PAGE A4/Letter PDF CFO Memo."""
    fig = plt.figure(figsize=(8.27, 11.69), facecolor="white")  # A4 portrait
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    # Header banner
    ax.add_patch(FancyBboxPatch((3, 90.5), 94, 7.2, boxstyle="round,pad=0.3,rounding_size=0.8", facecolor="#0F172A", edgecolor="none"))
    ax.text(5.5, 95.1, "ZIPPTO NIGHT OWL – LATE-NIGHT DELIVERY BUSINESS REVIEW", color="white", fontsize=12.5, fontweight="bold")
    ax.text(5.0, 92.2, "MEMORANDUM  |  TO: CFO   |   FROM: Data Analytics Team   |   DATE: Dec 2026   |   SCOPE: Weeks 9–16 Post-Launch (28 Sep – 22 Nov 2026)", color="#CBD5E1", fontsize=6.1)

    # Executive Decision Box
    ax.add_patch(FancyBboxPatch((3, 81.2), 94, 7.8, boxstyle="round,pad=0.3,rounding_size=0.6", facecolor="#FEF3C7", edgecolor="#D97706", linewidth=1.2))
    ax.text(5.0, 86.7, "1. EXECUTIVE DECISION:  SELECTIVE CONTINUATION  +  IMMEDIATELY END FREE-DELIVERY PROMO", color="#92400E", fontsize=9.0, fontweight="bold")
    ax.text(
        5.0, 82.6,
        "Do NOT expand blanket 00:00–04:00 IST operations. Retain night delivery in Bengaluru & Mumbai (near breakeven),\n"
        "consolidate night stores in Hyderabad & Gurugram (83.8% of loss), and end free delivery — lift vanished & margin fell.",
        color="#451A03", fontsize=7.0, linespacing=1.45,
    )

    # 3 Strongest Evidence Cards
    cards = [
        ("NIGHT CM / ORDER", "Rs -21.52", "Total loss: Rs -6.32 L (8 wks)\nPre-store CM: +Rs 48.71/ord\nFixed store cost: Rs 70.23/ord", "#DC2626", "#FEF2F2"),
        ("WORST TWO CITIES", "Hyd -Rs 52.14", "Gurugram: -Rs 50.65/order\nMumbai: -Rs 9.41/order\nBengaluru: -Rs 1.77/order", "#EA580C", "#FFF7ED"),
        ("FREE-DELIVERY LIFT", "+36.6% → -0.03%", "Collapsed W9 to W16 (p=0.002)\nVariable CM/user: -30.96%\n(Rs 27.82 vs Rs 40.30 ctrl)", "#4F46E5", "#EEF2FF"),
    ]
    for idx, (lbl, big, sub, ec, fc) in enumerate(cards):
        x0 = 3 + idx * 32
        ax.add_patch(FancyBboxPatch((x0, 69.2), 30, 10.2, boxstyle="round,pad=0.2,rounding_size=0.6", facecolor=fc, edgecolor=ec, linewidth=1.1))
        ax.text(x0 + 1.8, 77.3, f"EVIDENCE #{idx+1}  •  {lbl}", color=ec, fontsize=6.6, fontweight="bold")
        ax.text(x0 + 1.8, 74.0, big, color="#0F172A", fontsize=12.5, fontweight="bold")
        ax.text(x0 + 1.8, 70.2, sub, color="#334155", fontsize=6.5, linespacing=1.35)

    # Section 3: Night vs Day Summary Table
    ax.text(3.2, 66.2, "2. NIGHT VS DAY FINANCIAL PERFORMANCE (CLEANED, DELIVERED, SINCE LAUNCH)", color="#0F172A", fontsize=8.4, fontweight="bold")
    night_r = ue_sum[ue_sum["segment"] == "Night"].iloc[0]
    day_r = ue_sum[ue_sum["segment"] == "Day"].iloc[0]
    tbl_data = [
        ["Metric", "Night (00–04 IST)", "Day (04–24 IST)", "Delta / Note"],
        ["Delivered Orders", f"{int(night_r['orders']):,}", f"{int(day_r['orders']):,}", "16.89% night share"],
        ["Average Order Value (GMV)", f"Rs {night_r['aov']:.2f}", f"Rs {day_r['aov']:.2f}", "Rs -100.22 lower at night"],
        ["On-Time Delivery %", f"{night_r['ontime_pct']:.2f}%", f"{day_r['ontime_pct']:.2f}%", "+13.73 pp faster at night"],
        ["Refund Rate (% of GMV)", f"{night_r['refund_rate_pct']:.2f}%", f"{day_r['refund_rate_pct']:.2f}%", "+0.91 pp higher at night"],
        ["Variable CM (pre-store) / ord", f"Rs +{night_r['cm_pre_store_per_order']:.2f}", f"Rs +{day_r['cm_pre_store_per_order']:.2f}", "Higher rider cost (Rs 58 vs 34)"],
        ["Fixed Night Store Cost / ord", f"Rs -{night_r['night_store_cost_total']/night_r['orders']:.2f}", "Rs 0.00", "896 store-nights x Rs 2,300"],
        ["Net Contribution Margin / ord", f"Rs {night_r['cm_official_per_order']:.2f}", f"Rs +{day_r['cm_official_per_order']:.2f}", "Total Night: Rs -6.32 L"],
    ]
    tbl_ax = fig.add_axes([0.03, 0.455, 0.94, 0.195])
    tbl_ax.axis("off")
    table = tbl_ax.table(cellText=tbl_data[1:], colLabels=tbl_data[0], loc="center", cellLoc="center",
                         colWidths=[0.30, 0.21, 0.21, 0.28])
    table.auto_set_font_size(False)
    table.set_fontsize(7.2)
    table.scale(1, 1.38)
    for (r, c), cell in table.get_celld().items():
        cell.set_edgecolor("#E2E8F0")
        if r == 0:
            cell.set_facecolor("#0F172A")
            cell.get_text().set_color("white")
            cell.get_text().set_fontweight("bold")
        elif r == 7:
            cell.set_facecolor("#FEE2E2")
            cell.get_text().set_fontweight("bold")
        elif r % 2 == 0:
            cell.set_facecolor("#F8FAFC")

    # Section 4 & 5: Two compact embedded charts side by side
    ax.text(3.2, 43.2, "3. CITY PROFITABILITY (CM / NIGHT ORDER)", color="#0F172A", fontsize=8.3, fontweight="bold")
    ax.text(51.5, 43.2, "4. EXPERIMENT WEEKLY NOVELTY DECAY", color="#0F172A", fontsize=8.3, fontweight="bold")

    cn = ue_city[ue_city["day_part"] == "Night"].sort_values("cm_official_per_order")
    ax_c = fig.add_axes([0.125, 0.235, 0.34, 0.18])
    colors_c = ["#DC2626", "#EA580C", "#F59E0B", "#0D9488"]
    bars = ax_c.barh(cn["city"], cn["cm_official_per_order"], color=colors_c, height=0.58)
    ax_c.axvline(0, color="#0F172A", linewidth=0.8, linestyle="--")
    for b, val in zip(bars, cn["cm_official_per_order"]):
        if val < -25:
            ax_c.text(val / 2, b.get_y() + b.get_height()/2, f"Rs {val:.2f}",
                      va="center", ha="center", fontsize=6.6, color="white", fontweight="bold")
        else:
            ax_c.text(1.5, b.get_y() + b.get_height()/2, f"Rs {val:.2f}",
                      va="center", ha="left", fontsize=6.6, color="#0F172A", fontweight="bold")
    ax_c.set_xlim(-60, 18)
    ax_c.tick_params(labelsize=6.8)
    ax_c.set_title("Includes Rs 5.15 L fixed cost / city", fontsize=6.7, color="#475569")
    ax_c.spines["top"].set_visible(False)
    ax_c.spines["right"].set_visible(False)

    ax_e = fig.add_axes([0.555, 0.235, 0.405, 0.18])
    wks = [f"W{w}" for w in exp_wk["week_num"]]
    ax_e.plot(range(len(wks)), exp_wk["lift_pct"], marker="o", linewidth=2.2, color="#2563EB", markersize=5)
    ax_e.set_xticks(range(len(wks)))
    ax_e.set_xticklabels(wks)
    ax_e.axhline(0, color="#DC2626", linewidth=0.9, linestyle="--")
    for i, y in enumerate(exp_wk["lift_pct"]):
        label = f"{y:+.2f}%" if abs(y) < 0.1 else f"{y:+.1f}%"
        if i == 1:
            ax_e.annotate(label, (i, y), xytext=(5, 7), textcoords="offset points", ha="left", fontsize=5.8, fontweight="bold", color="#1E3A8A")
        elif i == 2:
            ax_e.annotate(label, (i, y), xytext=(0, -11), textcoords="offset points", ha="center", fontsize=5.8, fontweight="bold", color="#1E3A8A")
        else:
            ax_e.annotate(label, (i, y), xytext=(0, 7), textcoords="offset points", ha="center", fontsize=5.8, fontweight="bold", color="#1E3A8A")
    ax_e.set_xlim(-0.55, len(wks) - 0.45)
    ax_e.set_ylim(-8, 48)
    ax_e.tick_params(labelsize=6.8)
    ax_e.set_title("Night orders/user lift (slope = -4.26 pp/wk, p=0.002)", fontsize=6.8, color="#475569")
    ax_e.spines["top"].set_visible(False)
    ax_e.spines["right"].set_visible(False)

    # Bottom two columns: Key Risks & Recommended Action Plan
    ax.add_patch(FancyBboxPatch((3, 5.2), 45.5, 14.8, boxstyle="round,pad=0.2,rounding_size=0.5", facecolor="#F8FAFC", edgecolor="#CBD5E1", linewidth=0.9))
    ax.text(4.8, 17.8, "5. MAIN BUSINESS RISKS", color="#0F172A", fontsize=8.0, fontweight="bold")
    risks = (
        "• Fixed-cost drag: Rs 2,300/store-night requires ~47.2\n"
        "  orders/store-night to break even at current unit margin.\n"
        "• Promo leakage: Free delivery waived Rs 25/order fee,\n"
        "  cutting variable CM/user by -31% with zero lasting lift.\n"
        "• Refund exposure: Night refund rate (2.72%) is 50%\n"
        "  higher than day (1.81%) — quality/stockout check needed.\n"
        "• Data risk mitigated: Fixed 102,224 UTC rows, 3,702\n"
        "  duplicates, 900 test orders & 13 city spelling variants."
    )
    ax.text(4.8, 6.6, risks, color="#334155", fontsize=6.9, linespacing=1.42)

    ax.add_patch(FancyBboxPatch((51.5, 5.2), 45.5, 14.8, boxstyle="round,pad=0.2,rounding_size=0.5", facecolor="#ECFDF5", edgecolor="#10B981", linewidth=0.9))
    ax.text(53.3, 17.8, "6. RECOMMENDED NEXT STEPS (90 DAYS)", color="#065F46", fontsize=8.0, fontweight="bold")
    steps = (
        "1. End free delivery now (immediate): Save ~Rs 12.48\n"
        "   variable CM per assigned user; test min-basket threshold.\n"
        "2. Consolidate Hyderabad & Gurugram: Reduce 4 → 2\n"
        "   night-enabled stores/city to halve fixed cost (save ~Rs 5.15 L).\n"
        "3. Optimize Bengaluru & Mumbai: Introduce small-cart\n"
        "   fee or Rs 499+ bundles to lift AOV above breakeven.\n"
        "4. Fix night refunds & re-measure: Root-cause 2.72%\n"
        "   refund rate; run 4-week profitability check on pruned network."
    )
    ax.text(53.3, 6.6, steps, color="#064E3B", fontsize=6.9, linespacing=1.42)

    ax.text(50, 2.2, "Prepared from cleaned Zippto Night Owl v1.1 dataset (316,981 delivered orders; 100% SQL + Python reconciled)  |  One-Page CFO Memo",
            ha="center", fontsize=6.4, color="#64748B")

    out_path = REPORTS_DIR / "cfo_memo.pdf"
    save_fig_as_pdf(fig, out_path)


def generate_data_quality_pdf(audit, cleaning_log):
    fig = plt.figure(figsize=(8.27, 11.69), facecolor="white")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    ax.add_patch(FancyBboxPatch((3, 91), 94, 6.5, boxstyle="round,pad=0.3,rounding_size=0.6", facecolor="#0F172A", edgecolor="none"))
    ax.text(5.5, 94.8, "M1: DATA QUALITY AUDIT & CLEANING REPORT", color="white", fontsize=12.5, fontweight="bold")
    ax.text(5.5, 92.2, f"Raw Rows: {audit['raw_rows']:,}   →   Clean Delivered Orders: {audit['delivered_orders_clean']:,}   |   Zero Silent Deletions", color="#CBD5E1", fontsize=8)

    # Reconciliation table
    t_ax = fig.add_axes([0.04, 0.54, 0.92, 0.34])
    t_ax.axis("off")
    cols = ["Step", "Issue", "Rows Affected", "Before → After", "Resolution"]
    rows = []
    for r in cleaning_log.itertuples():
        wrapped_issue = textwrap.fill(str(r.issue), width=28)
        wrapped_corr = textwrap.fill(str(r.correction_method), width=42)
        rows.append([str(r.step), wrapped_issue, f"{int(r.affected_rows):,}", f"{int(r.rows_before):,} → {int(r.rows_after):,}", wrapped_corr])
    tbl = t_ax.table(cellText=rows, colLabels=cols, loc="center", cellLoc="left", colWidths=[0.06, 0.25, 0.12, 0.18, 0.39])
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(6.3)
    tbl.scale(1, 2.55)
    for (r, c), cell in tbl.get_celld().items():
        cell.set_edgecolor("#E2E8F0")
        if r == 0:
            cell.set_facecolor("#0F172A")
            cell.get_text().set_color("white")
            cell.get_text().set_fontweight("bold")
        elif r % 2 == 0:
            cell.set_facecolor("#F8FAFC")

    # City variants chart
    cv_ax = fig.add_axes([0.20, 0.16, 0.72, 0.33])
    cv = pd.Series(audit["city_variant_counts"]).sort_values()
    labels = [f"'{k}'" if k != k.strip() else k for k in cv.index]
    cv_ax.barh(labels, cv.values, color="#2563EB")
    cv_ax.set_title("13 Raw City Spelling Variants (Including Trailing Spaces!) Standardized to 4 Cities", fontsize=9, fontweight="bold")
    cv_ax.tick_params(labelsize=7.5)
    cv_ax.spines["top"].set_visible(False)
    cv_ax.spines["right"].set_visible(False)

    ax.add_patch(FancyBboxPatch((3, 3.8), 94, 8.2, boxstyle="round,pad=0.3,rounding_size=0.5", facecolor="#FEF2F2", edgecolor="#DC2626", linewidth=0.9))
    tz_msg = textwrap.fill(
        f"Key Timezone Catch: Converting {audit['utc_raw_rows']:,} legacy_pos UTC rows to IST reclassified {audit['tz_reclassified_total']:,} delivered orders between night & day.",
        width=105,
    )
    ref_msg = textwrap.fill(
        "Key Refund Catch: Linking refunds by order_id (not refund timestamp) prevented 2,946 day refunds from being misassigned to night orders.",
        width=105,
    )
    ax.text(4.8, 9.2, tz_msg, fontsize=7.0, color="#991B1B", fontweight="bold", va="center", linespacing=1.35)
    ax.text(4.8, 5.8, ref_msg, fontsize=7.0, color="#991B1B", fontweight="bold", va="center", linespacing=1.35)

    out_path = REPORTS_DIR / "data_quality_report.pdf"
    save_fig_as_pdf(fig, out_path)


def generate_experiment_pdf(exp_sum, exp_tests, exp_wk):
    fig = plt.figure(figsize=(8.27, 11.69), facecolor="white")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    ax.add_patch(FancyBboxPatch((3, 91), 94, 6.5, boxstyle="round,pad=0.3,rounding_size=0.6", facecolor="#0F172A", edgecolor="none"))
    ax.text(5.5, 94.8, "M4: FREE-DELIVERY EXPERIMENT & NOVELTY ANALYSIS REPORT", color="white", fontsize=12, fontweight="bold")
    r = exp_sum["randomization"]
    ax.text(5.5, 92.2, f"n = {r['total_assigned']:,} Assigned Users  |  SRM p = {r['srm_p_value']} ({r['srm_status']})  |  Unit: Assigned User (ITT)", color="#CBD5E1", fontsize=7.8)

    t_ax = fig.add_axes([0.04, 0.55, 0.92, 0.32])
    t_ax.axis("off")
    cols = ["Metric", "Control", "Treatment", "Lift %", "95% CI", "p-value", "Sig?"]
    rows = []
    for row in exp_tests.itertuples():
        lift_s = f"{row.lift_pct:+.2f}%" if pd.notna(row.lift_pct) else "N/A"
        wrapped_metric = textwrap.fill(str(row.metric), width=32)
        rows.append([wrapped_metric, f"{row.control_mean:.4f}", f"{row.treatment_mean:.4f}", lift_s,
                     f"[{row.ci_95_low:.3f}, {row.ci_95_high:.3f}]", f"{row.p_value:.4f}", row.statistically_significant_5pct])
    tbl = t_ax.table(cellText=rows, colLabels=cols, loc="center", cellLoc="center",
                     colWidths=[0.33, 0.105, 0.105, 0.09, 0.185, 0.10, 0.085])
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(6.3)
    tbl.scale(1, 1.95)
    for (rr, cc), cell in tbl.get_celld().items():
        cell.set_edgecolor("#E2E8F0")
        if rr == 0:
            cell.set_facecolor("#0F172A")
            cell.get_text().set_color("white")
            cell.get_text().set_fontweight("bold")
        elif rr % 2 == 0:
            cell.set_facecolor("#F8FAFC")

    ax_w = fig.add_axes([0.10, 0.22, 0.80, 0.27])
    wks = [f"W{w}" for w in exp_wk["week_num"]]
    ax_w.plot(range(len(wks)), exp_wk["lift_pct"], marker="o", linewidth=2.5, color="#2563EB", markersize=7)
    ax_w.set_xticks(range(len(wks)))
    ax_w.set_xticklabels(wks)
    ax_w.axhline(0, color="#DC2626", linestyle="--", linewidth=1)
    for i, y in enumerate(exp_wk["lift_pct"]):
        label = f"{y:+.2f}%" if abs(y) < 0.1 else f"{y:+.1f}%"
        if i == 1:
            ax_w.annotate(label, (i, y), xytext=(8, 7), textcoords="offset points", ha="left", fontsize=7.6, fontweight="bold", color="#1E3A8A")
        elif i == 2:
            ax_w.annotate(label, (i, y), xytext=(0, -14), textcoords="offset points", ha="center", fontsize=7.6, fontweight="bold", color="#1E3A8A")
        else:
            ax_w.annotate(label, (i, y), xytext=(0, 9), textcoords="offset points", ha="center", fontsize=7.6, fontweight="bold", color="#1E3A8A")
    ax_w.set_xlim(-0.5, len(wks) - 0.5)
    ax_w.set_title("Weekly Lift Decay: Novelty Effect Completely Vanished by Week 16", fontsize=10, fontweight="bold")
    ax_w.set_ylabel("Night Orders / User Lift (%)")
    ax_w.set_ylim(-9, 46)
    ax_w.spines["top"].set_visible(False)
    ax_w.spines["right"].set_visible(False)

    ax.add_patch(FancyBboxPatch((3, 5.2), 94, 8.6, boxstyle="round,pad=0.3,rounding_size=0.5", facecolor="#FEF2F2", edgecolor="#DC2626", linewidth=0.9))
    conc_1 = textwrap.fill(
        "Conclusion: Free delivery created a statistically significant but temporary (+14.85% overall; -0.03% by W16) order lift",
        width=98,
    )
    conc_2 = textwrap.fill(
        "while destroying -30.96% of variable contribution margin per assigned user (Rs 27.82 vs Rs 40.30). Recommendation: END PROMO.",
        width=98,
    )
    ax.text(4.8, 11.1, conc_1, fontsize=7.2, fontweight="bold", color="#0F172A", va="center", linespacing=1.3)
    ax.text(4.8, 7.6, conc_2, fontsize=7.2, color="#991B1B", fontweight="bold", va="center", linespacing=1.3)

    out_path = REPORTS_DIR / "experiment_report.pdf"
    save_fig_as_pdf(fig, out_path)


if __name__ == "__main__":
    audit, exp_sum, ue_sum, ue_city, exp_wk, exp_tests, cleaning_log = load_all()
    generate_cfo_memo(audit, exp_sum, ue_sum, ue_city, exp_wk)
    generate_data_quality_pdf(audit, cleaning_log)
    generate_experiment_pdf(exp_sum, exp_tests, exp_wk)
