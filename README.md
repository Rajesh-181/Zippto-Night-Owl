# 🦉 Zippto Night Owl — Are Late-Night Orders Making or Losing Money?

**India AI Open • Round 2 — Data Analyst Submission**

> **Executive Verdict:** **Selective Continuation + End Free Delivery Immediately.**  
> Late-night delivery (00:00–04:00 IST) earns **+₹48.71/order** before fixed store overhead, but loses **₹21.52/order** (**−₹6.32 L** across 8 post-launch weeks) after including the **₹2,300/store-night** fixed cost across all 16 night-enabled stores (896 store-nights). **Hyderabad (−₹52.14/order)** and **Gurugram (−₹50.65/order)** drive 83.8% of losses, while **Bengaluru (−₹1.77/order)** and **Mumbai (−₹9.41/order)** are near breakeven. The free-delivery experiment produced a **+14.85%** aggregate order lift that **decayed from +36.57% (Week 9) to −0.03% (Week 16)** while eroding **−30.96%** of variable contribution margin per assigned user.

---

## 📊 Key Deliverables

| Deliverable | File | Description |
| :--- | :--- | :--- |
| **Interactive Dashboard (M5 + Bonuses)** | [`app.py`](app.py) | 11-page Streamlit + Plotly dashboard with global filters & CSV exports |
| **One-Page CFO Memo (M6)** | [`reports/cfo_memo.pdf`](reports/cfo_memo.pdf) | Executive one-page PDF decision memo |
| **Data Quality Audit (M1)** | [`reports/data_quality_report.pdf`](reports/data_quality_report.pdf) | Cleaning trail, timezone & refund traps, city variants |
| **All 12 Business Questions (M3)** | [`reports/answer_table.csv`](reports/answer_table.csv) & [`sql/all_12_questions.sql`](sql/all_12_questions.sql) | SQL + independent Python verification (`PASS` on 12/12) |
| **Experiment Analysis Report (M4)** | [`reports/experiment_report.pdf`](reports/experiment_report.pdf) | SRM check, user-level hypothesis tests, weekly novelty decay |
| **AI Judgment & Verification (M7)** | [`reports/AI_JUDGMENT_M7.md`](reports/AI_JUDGMENT_M7.md) | Transparent AI log & real mistakes caught during build |
| **20-Min Walkthrough Guide** | [`WALKTHROUGH_GUIDE.md`](WALKTHROUGH_GUIDE.md) | Beginner-friendly explanation & evaluator Q&A |
| **Automated Test Suite** | [`tests/test_analysis.py`](tests/test_analysis.py) | 14 pytest checks (data, financial, SQL, experiment, security) |

---

## ✅ Verified Answers to All 12 Official Business Questions

| # | Question | Verified Answer |
| :-: | :--- | :--- |
| 1 | Delivered orders after cleaning (all 16 weeks) | **316,981 delivered orders** |
| 2 | Net GMV by city since launch (ranked) | **#1 Bengaluru** ₹32,123,771.74 • **#2 Mumbai** ₹29,164,027.49 • **#3 Gurugram** ₹17,017,372.66 • **#4 Hyderabad** ₹16,815,852.52 |
| 3 | Share of orders since launch that are night orders | **16.89%** (29,343 / 173,726) |
| 4 | AOV (GMV) of night and day orders since launch | **Night:** ₹475.08 • **Day:** ₹575.30 |
| 5 | On-time % (delivered ≤ promised) since launch | **Night:** 80.31% • **Day:** 66.58% |
| 6 | Contribution margin / order since launch (incl. zero-order store-nights) | **Night:** −₹21.52/order (total −₹631,513.43) • **Day:** +₹97.17/order (total +₹14,030,313.76) |
| 7 | City with most negative CM per night order | **Hyderabad** (−₹52.14 / night order) |
| 8 | Night repeat rate (≥2 night orders among night customers) | **85.72%** (7,687 / 8,968) |
| 9 | Refund rate (refunded GMV / GMV) since launch | **Night:** 2.72% • **Day:** 1.81% |
| 10 | Duplicate order rows removed | **3,702** (1,133 exact + 2,569 cross-system/variant) |
| 11 | Raw rows with timestamps stamped in UTC | **102,224** (100% of `legacy_pos`, ISO-8601 `Z`) |
| 12 | Experiment: night orders / assigned user & lift | **free_delivery:** 0.7467 vs **control:** 0.6501 (**+14.85%** lift; decayed to **−0.03%** in W16) |

---

## 🏗️ Project Structure

```text
zippto-night-owl-india-ai-open/
├── app.py                          # Streamlit interactive dashboard (11 pages)
├── config.py                       # Paths, business rules & cost sheet constants
├── requirements.txt                # Free/open-source Python dependencies
├── WALKTHROUGH_GUIDE.md            # 20-minute evaluator walkthrough & Q&A
├── sql/
│   └── all_12_questions.sql        # All 12 ANSI SQL queries (SQLite/DuckDB compatible)
├── src/
│   ├── data_loader.py              # Read-only raw CSV loader
│   ├── data_cleaning.py            # M1 cleaning pipeline + SQLite DB builder
│   ├── unit_economics.py           # M2 contribution margin & store-nights grid
│   ├── questions_sql.py            # M3 SQL execution + Python cross-check
│   ├── experiment_analysis.py      # M4 SRM, hypothesis tests, novelty decay
│   ├── bonus_analytics.py          # Bonus A (daytime), B (forecast), C (safe SQL chat)
│   └── generate_pdfs.py            # Generates CFO memo, M1 & M4 PDF reports
├── reports/
│   ├── cfo_memo.pdf                # One-page CFO decision memo (M6)
│   ├── data_quality_report.pdf     # M1 audit report
│   ├── experiment_report.pdf       # M4 experiment report
│   ├── AI_JUDGMENT_M7.md           # M7 transparent AI usage & mistakes caught
│   └── answer_table.csv            # Consolidated 12-question answer table
└── tests/
    └── test_analysis.py            # 14 automated pytest checks
```

---

## 🚀 How to Reproduce Locally

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the full end-to-end pipeline + 14 automated tests (takes ~30s)
python run_pipeline.py

# 3. Launch the interactive dashboard
streamlit run app.py
```

---

## ☁️ Deploying Free on Streamlit Community Cloud

1. Push this repository to a **public GitHub repo** (do not commit secrets or private data).
2. Go to [share.streamlit.io](https://share.streamlit.io), sign in with GitHub, and select **New app**.
3. Choose repository → branch `main` → main file path `app.py` → click **Deploy**.
