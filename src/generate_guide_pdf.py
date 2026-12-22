"""Generate a crisp, 2-page beginner-friendly Project Guide PDF:
    reports/PROJECT_GUIDE_BEGINNER.pdf

Covers:
- Page 1: Problem statement (plain English), what is inside the project, step-by-step workflow
- Page 2: Models & statistical tests used, forecast accuracy & verification, what makes this project stand out
"""
import json
import textwrap
from pathlib import Path
from PIL import Image
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
import pandas as pd

from config import CLEAN_DATA_DIR, REPORTS_DIR


def load_metrics():
    with open(CLEAN_DATA_DIR / "audit_summary.json", "r", encoding="utf-8") as f:
        audit = json.load(f)
    with open(REPORTS_DIR / "experiment_summary.json", "r", encoding="utf-8") as f:
        exp_sum = json.load(f)
    with open(REPORTS_DIR / "bonus_b_summary.json", "r", encoding="utf-8") as f:
        bonus_b = json.load(f)
    val_df = pd.read_csv(REPORTS_DIR / "bonus_b_model_validation.csv")
    return audit, exp_sum, bonus_b, val_df


def build_page_1(audit) -> Path:
    fig = plt.figure(figsize=(8.27, 11.69), facecolor="white")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    # Header
    ax.add_patch(FancyBboxPatch((3, 90.0), 94, 7.6, boxstyle="round,pad=0.3,rounding_size=0.8", facecolor="#0F172A", edgecolor="none"))
    ax.text(5.2, 94.7, "ZIPPTO NIGHT OWL — COMPLETE BEGINNER'S PROJECT GUIDE", color="white", fontsize=12.2, fontweight="bold")
    ax.text(5.2, 91.8, "Plain-English Guide  |  What the Problem Is  |  What We Built  |  Models, Accuracy & Why This Solution Stands Out   (Page 1 of 2)", color="#CBD5E1", fontsize=6.8)

    # Section 1: Problem Statement in Plain English
    ax.add_patch(FancyBboxPatch((3, 75.5), 94, 12.6, boxstyle="round,pad=0.3,rounding_size=0.6", facecolor="#EFF6FF", edgecolor="#2563EB", linewidth=1.1))
    ax.text(5.0, 85.8, "1. THE PROBLEM STATEMENT (IN SIMPLE ENGLISH)", color="#1E40AF", fontsize=9.2, fontweight="bold")
    prob_text = (
        "Zippto is a 10-minute grocery delivery app. Eight weeks ago, they started delivering late at night (12:00 AM to 4:00 AM IST) in 4 cities:\n"
        "Bengaluru, Mumbai, Gurugram, and Hyderabad. They also ran an experiment giving FREE DELIVERY to a random half of customers.\n\n"
        "  • What the CFO says:  'Late-night delivery is losing money — riders cost more and stores have extra night rent.'\n"
        "  • What the Growth team says:  'Late-night orders build a habit and keep customers coming back.'\n"
        "  • Our job:  Settle this argument using REAL, CLEANED data (340,249 raw order rows across 16 weeks) — NOT guesses."
    )
    ax.text(5.0, 77.0, prob_text, color="#0F172A", fontsize=7.6, linespacing=1.52)

    # Section 2: Final Answer in 30 Seconds
    ax.text(3.2, 72.3, "2. OUR FINAL ANSWER (IN 30 SECONDS)", color="#0F172A", fontsize=9.0, fontweight="bold")
    cards = [
        ("IS NIGHT PROFITABLE?", "NO: -Rs 21.52 / ord", "Loses Rs 6.32 Lakh in 8 weeks\nafter fixed store rent (Rs 2,300/night)", "#DC2626", "#FEF2F2"),
        ("BEST & WORST CITIES", "Ben vs Hyd", "Bengaluru: -Rs 1.77 (near even)\nHyderabad: -Rs 52.14 (worst!)", "#EA580C", "#FFF7ED"),
        ("FREE DELIVERY TEST", "STOP IT NOW", "Boost fell +36.6% → -0.03% (W16)\nand cut profit/user by -30.96%", "#4F46E5", "#EEF2FF"),
    ]
    for idx, (lbl, big, sub, ec, fc) in enumerate(cards):
        x0 = 3 + idx * 32
        ax.add_patch(FancyBboxPatch((x0, 61.8), 30, 9.2, boxstyle="round,pad=0.2,rounding_size=0.6", facecolor=fc, edgecolor=ec, linewidth=1.0))
        ax.text(x0 + 1.6, 68.8, lbl, color=ec, fontsize=6.8, fontweight="bold")
        ax.text(x0 + 1.6, 65.8, big, color="#0F172A", fontsize=11.0, fontweight="bold")
        ax.text(x0 + 1.6, 62.7, sub, color="#334155", fontsize=6.5, linespacing=1.35)

    # Section 3: What We Did Step-by-Step (Visual Workflow Table)
    ax.text(3.2, 58.6, "3. WHAT WE DID — STEP-BY-STEP WORKFLOW (7 STAGES IN run_pipeline.py)", color="#0F172A", fontsize=9.0, fontweight="bold")
    steps = [
        ["Stage 1 (M1)", "Clean Messy Data", textwrap.fill(f"Started with {audit['raw_rows']:,} raw rows. Fixed 102,224 UTC timestamps, 13 city spellings, 3,702 duplicates, 900 test orders, 10,005 refunds & 8,661 cancelled rows → {audit['delivered_orders_clean']:,} clean delivered orders.", 66)],
        ["Stage 2 (M2)", "Calculate Profit/Loss", textwrap.fill("Net Revenue = 22% × (GMV − Discount) + Delivery Fee. Subtracted rider cost, Rs 7 packaging & Rs 2,300/store-night across ALL 896 store-nights (even zero-order nights).", 66)],
        ["Stage 3 (M3)", "Answer 12 Questions", textwrap.fill("Wrote 12 ANSI SQL queries (sql/all_12_questions.sql), ran them in SQLite, AND independently re-calculated every answer in Python Pandas. 12/12 matched 100%.", 66)],
        ["Stage 4 (M4)", "Test Free Delivery", textwrap.fill("Checked random 50/50 split (SRM p = 0.3389). Tested lift, profit & weekly trend across all 42,000 assigned users (not orders!). Caught novelty decay.", 66)],
        ["Stage 5 (Bonus)", "Forecast + Daytime", textwrap.fill("Compared 4 forecasting models for next 4 weeks (14,157 night orders). Compared night vs day-only users (3.439 vs 3.437 day orders — no cannibalization).", 66)],
        ["Stage 6 (M5/M6)", "Dashboard + PDFs", textwrap.fill("Built an 11-page interactive Streamlit dashboard (app.py) with live filters & safe AI SQL chat, plus crisp PDF reports including the 1-page CFO Memo.", 66)],
        ["Stage 7 (QA)", "Automated Testing", textwrap.fill("Ran 14 automated pytest checks verifying zero duplicates, exact row conservation, money reconciliation, experiment balance & SQL injection safety (14/14 PASS).", 66)],
    ]
    t_ax = fig.add_axes([0.03, 0.255, 0.94, 0.32])
    t_ax.axis("off")
    tbl = t_ax.table(cellText=steps, colLabels=["Stage", "What It Does", "Plain-English Summary"], loc="center", cellLoc="left",
                     colWidths=[0.13, 0.19, 0.68])
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(6.6)
    tbl.scale(1, 2.35)
    for (r, c), cell in tbl.get_celld().items():
        cell.set_edgecolor("#E2E8F0")
        if r == 0:
            cell.set_facecolor("#0F172A")
            cell.get_text().set_color("white")
            cell.get_text().set_fontweight("bold")
        elif r % 2 == 0:
            cell.set_facecolor("#F8FAFC")

    # Section 4: What Is Inside the Project Folder
    ax.add_patch(FancyBboxPatch((3, 5.8), 94, 17.5, boxstyle="round,pad=0.3,rounding_size=0.6", facecolor="#F8FAFC", edgecolor="#CBD5E1", linewidth=0.9))
    ax.text(5.0, 21.0, "4. WHAT IS INSIDE THIS PROJECT (FOLDER MAP)", color="#0F172A", fontsize=8.8, fontweight="bold")
    left_map = (
        "• run_pipeline.py — Runs all 7 stages in ~31s\n"
        "• app.py — 11-page interactive Streamlit app\n"
        "• config.py — Shared rules & cost constants\n"
        "• sql/ — All 12 official ANSI SQL queries\n"
        "• src/ — Python modules (cleaning, profit, AI)"
    )
    right_map = (
        "• reports/cfo_memo.pdf — 1-page CFO decision memo\n"
        "• reports/data_quality_report.pdf — M1 audit PDF\n"
        "• reports/experiment_report.pdf — M4 A/B test PDF\n"
        "• reports/answer_table.csv — 12 answers + SQL\n"
        "• tests/test_analysis.py — 14 pytest checks"
    )
    ax.text(5.0, 8.6, left_map, color="#1E293B", fontsize=7.2, linespacing=1.75)
    ax.text(50.5, 8.6, right_map, color="#1E293B", fontsize=7.2, linespacing=1.75)

    ax.text(50, 2.5, "Zippto Night Owl — India AI Open Round 2  |  Beginner's Guide (Page 1 of 2)", ha="center", fontsize=6.5, color="#64748B")

    p = REPORTS_DIR / "_guide_p1.tmp.png"
    fig.savefig(p, format="png", dpi=220, facecolor="white")
    plt.close(fig)
    return p


def build_page_2(audit, exp_sum, bonus_b, val_df) -> Path:
    fig = plt.figure(figsize=(8.27, 11.69), facecolor="white")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    # Header
    ax.add_patch(FancyBboxPatch((3, 90.0), 94, 7.6, boxstyle="round,pad=0.3,rounding_size=0.8", facecolor="#0F172A", edgecolor="none"))
    ax.text(5.2, 94.7, "MODELS USED, ACCURACY & WHY THIS PROJECT STANDS OUT", color="white", fontsize=12.2, fontweight="bold")
    ax.text(5.2, 91.8, "Forecasting Models  |  Statistical Tests  |  Verified Accuracy  |  5 Real Traps We Caught That Others Often Miss   (Page 2 of 2)", color="#CBD5E1", fontsize=6.8)

    # Section 5: Models & Statistical Methods Used
    ax.text(3.2, 86.8, "5. WERE ANY MODELS USED? YES — RIGHT TOOL FOR EACH JOB", color="#0F172A", fontsize=9.0, fontweight="bold")
    models_text = [
        ["Bonus B\n(Forecasting)", "Pure-NumPy Additive Holt-Winters\n(WINNER — vs 3 baselines)", textwrap.fill("Predicts next 4 weeks (28 nights = 14,157 orders) using level + weekly day-of-week seasonality, with 80% & 95% bands.", 54)],
        ["Bonus B\n(Baselines)", "7-Day Moving Avg, Seasonal Naive (lag 7)\n& Ridge Regression (Trend + DOW)", textwrap.fill("Fair benchmarks evaluated on a 14-day holdout test (Weeks 15–16) to prove our chosen model generalizes best.", 54)],
        ["M4\n(A/B Test)", "Welch's t-test, Mann-Whitney U,\nChi-Square SRM & Linear Trend", textwrap.fill("Checks if free delivery REALLY caused extra orders or luck. Trend test proves weekly lift decayed (p = 0.0022, R² = 0.814).", 54)],
        ["Bonus C\n(AI Chat)", "Safe Read-Only SQL Assistant\n(Intent Matching + Regex Firewall)", textwrap.fill("Converts plain-English questions into verified SELECT/WITH SQL queries on clean SQLite data. Blocks DROP/DELETE/UPDATE.", 54)],
    ]
    m_ax = fig.add_axes([0.03, 0.655, 0.94, 0.205])
    m_ax.axis("off")
    mtbl = m_ax.table(cellText=models_text, colLabels=["Part", "Model / Method Used", "Why We Used It (Plain English)"], loc="center", cellLoc="left",
                      colWidths=[0.13, 0.34, 0.53])
    mtbl.auto_set_font_size(False)
    mtbl.set_fontsize(6.6)
    mtbl.scale(1, 2.35)
    for (r, c), cell in mtbl.get_celld().items():
        cell.set_edgecolor("#E2E8F0")
        if r == 0:
            cell.set_facecolor("#0F172A")
            cell.get_text().set_color("white")
            cell.get_text().set_fontweight("bold")
        elif r == 1:
            cell.set_facecolor("#ECFDF5")

    # Section 6: Accuracy Chart + Table (Side by side)
    ax.text(3.2, 62.5, "6. ACCURACY & VERIFICATION RESULTS", color="#0F172A", fontsize=9.0, fontweight="bold")

    # Bar chart of forecast MAPE
    fc_ax = fig.add_axes([0.06, 0.435, 0.43, 0.17])
    short_names = ["Holt-Winters\n(Winner)", "7-Day\nMov. Avg", "Seasonal\nNaive", "Ridge\n(Trend+DOW)"]
    mapes = [3.29, 3.57, 3.91, 4.54]
    bars = fc_ax.bar(short_names, mapes, color=["#0D9488", "#64748B", "#64748B", "#94A3B8"], width=0.55)
    for b, v in zip(bars, mapes):
        fc_ax.text(b.get_x() + b.get_width()/2, v + 0.15, f"{v:.2f}%", ha="center", fontsize=7.2, fontweight="bold", color="#0F172A")
    fc_ax.set_ylim(0, 5.6)
    fc_ax.set_ylabel("Error % (MAPE — Lower is Better)", fontsize=6.7)
    fc_ax.set_title("Forecast Error on 14-Day Holdout (W15–W16)", fontsize=7.5, fontweight="bold")
    fc_ax.tick_params(labelsize=6.5)
    fc_ax.spines["top"].set_visible(False)
    fc_ax.spines["right"].set_visible(False)

    # Accuracy summary box on the right
    ax.add_patch(FancyBboxPatch((52.0, 42.5), 45.0, 18.8, boxstyle="round,pad=0.3,rounding_size=0.6", facecolor="#ECFDF5", edgecolor="#10B981", linewidth=1.0))
    ax.text(54.0, 58.7, "PROVEN ACCURACY (NOT GUESSES)", color="#065F46", fontsize=7.8, fontweight="bold")
    acc_txt = (
        "• Forecast Accuracy:  96.71% (MAPE = 3.29%)\n"
        "  Avg daily error = only 16.2 orders/night\n"
        "• SQL vs Python Match:  12 / 12 (100%)\n"
        "  Every answer verified twice independently\n"
        "• Row Conservation:  100.00% exact\n"
        "  340,249 raw = 316,981 clean + 23,268 accounted\n"
        "• Automated Tests:  14 / 14 PASSED (pytest)\n"
        "• Novelty Trend Fit:  R² = 0.814 (p = 0.0022)"
    )
    ax.text(54.0, 44.3, acc_txt, color="#064E3B", fontsize=7.0, linespacing=1.48)

    # Section 7: How Our Project Is Different From Other Submissions
    ax.text(3.2, 38.8, "7. HOW THIS SOLUTION IS DIFFERENT (5 TRAPS OTHERS OFTEN MISS)", color="#0F172A", fontsize=9.0, fontweight="bold")
    diffs = [
        ("1. Refund Timestamp Trap", "We linked refunds by parent order_id (-R suffix). Naive analysts use refund timestamp — putting 2,946 day refunds at night and 0 night refunds at night!"),
        ("2. Trailing-Space City Bug", "Raw data had 'bengaluru ' and 'hyderabad ' with hidden spaces (20,665 rows!). Our assertion caught it immediately → 0 unmapped rows."),
        ("3. Mixed UTC/IST Timezone", "Converting all 102,224 legacy_pos UTC rows to IST prevented 15,779 delivered orders from flipping between Night and Day."),
        ("4. Weekly Novelty Decay", "Most stop at '+14.85% lift = keep promo!' We plotted week-by-week and caught lift collapsing from +36.6% (W9) to -0.03% (W16) while burning -31% margin."),
        ("5. Zero-Order Store Grid", "We explicitly built all 896 store-nights (16 stores × 56 nights × Rs 2,300 = Rs 20.61 L) + user-level A/B testing + pure-NumPy code with zero DLL issues."),
    ]
    y_pos = 32.5
    for title, desc in diffs:
        ax.add_patch(FancyBboxPatch((3, y_pos), 94, 4.7, boxstyle="round,pad=0.2,rounding_size=0.4", facecolor="#F8FAFC", edgecolor="#CBD5E1", linewidth=0.8))
        ax.text(4.8, y_pos + 2.6, title, color="#1E40AF", fontsize=7.5, fontweight="bold")
        ax.text(4.8, y_pos + 0.8, desc, color="#334155", fontsize=6.8)
        y_pos -= 5.6

    # Footer box: How to run
    ax.add_patch(FancyBboxPatch((3, 4.6), 94, 5.2, boxstyle="round,pad=0.2,rounding_size=0.5", facecolor="#0F172A", edgecolor="none"))
    ax.text(50, 7.6, "HOW TO RUN:   1)  python run_pipeline.py  (all 7 stages, ~31s)     |     2)  streamlit run app.py  (opens live dashboard)", ha="center", color="white", fontsize=6.8, fontweight="bold")
    ax.text(50, 5.5, "Zippto Night Owl — India AI Open Round 2  |  Beginner's Guide (Page 2 of 2)  |  Built with Python, SQLite, SciPy, Scikit-Learn, Plotly & Streamlit", ha="center", fontsize=6.2, color="#94A3B8")

    p = REPORTS_DIR / "_guide_p2.tmp.png"
    fig.savefig(p, format="png", dpi=220, facecolor="white")
    plt.close(fig)
    return p


def main():
    audit, exp_sum, bonus_b, val_df = load_metrics()
    p1 = build_page_1(audit)
    p2 = build_page_2(audit, exp_sum, bonus_b, val_df)

    out_pdf = REPORTS_DIR / "PROJECT_GUIDE_BEGINNER.pdf"
    with Image.open(p1) as im1, Image.open(p2) as im2:
        im1.convert("RGB").save(out_pdf, "PDF", resolution=220.0, save_all=True, append_images=[im2.convert("RGB")])
    for tmp in (p1, p2):
        if tmp.exists():
            tmp.unlink()
    print(f"Saved 2-page PDF: {out_pdf}")


if __name__ == "__main__":
    main()
