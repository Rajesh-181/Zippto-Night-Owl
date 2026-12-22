# 🎤 20-Minute Technical Walkthrough Guide — Zippto Night Owl

This beginner-friendly guide walks you through **every part of the submission** so you can confidently explain the project in a 20-minute evaluator interview — without pretending you manually typed every line of code.

---

## Suggested 20-Minute Structure

### 1. Project Overview (2 min)
- **Goal:** Determine whether Zippto's late-night delivery (00:00–04:00 IST, launched Week 9 on 28 Sep 2026) makes or loses money, evaluate the free-delivery experiment, and deliver an actionable CFO recommendation.
- **Bottom Line:** Night delivery **loses ₹21.52/order** (−₹6.32 L in 8 weeks) after fixed store costs. **Recommendation:** Keep Bengaluru & Mumbai, consolidate Hyderabad & Gurugram, and **end free delivery immediately**.

### 2. Dataset Structure (2 min)
- Raw `orders.csv`: **340,249 rows** over 16 weeks (`2026-08-03` to `2026-11-22` IST), plus `customers.csv` (42,000), `stores.csv` (28 stores; **16 night-enabled**, 4 per city), `riders.csv` (240), `experiment_assignment.csv` (42,000), `cost_sheet.json`, and `cost_rider_by_hour.csv`.
- Raw data in `Datasets/` was **never modified**.

### 3. Data Cleaning & Timezone Handling — M1 (3 min)
Walk through `src/data_cleaning.py` and `reports/data_quality_report.pdf`:
- **UTC → IST conversion:** `102,224` rows from `legacy_pos` end in `Z` (UTC). Converting them to IST (`+5:30`) prevents **15,779 delivered orders** from flipping between Night and Day!
- **City spelling standardization:** 13 raw variants (including trailing spaces like `'bengaluru '` and `'hyderabad '`) → 4 canonical cities (**102,359 rows fixed**, 0 mismatches with `stores.csv`).
- **Duplicates removed:** **3,702 extra rows** sharing an `order_id` (`1,133` exact duplicates + `2,569` cross-system `app`/`legacy_pos` pairs).
- **Test orders removed:** `900` unique QA rows (`is_test=True`, `customer_id='C_TEST_QA'`; 917 raw rows before dedup).
- **Refunds linked by `order_id` (HUGE catch!):** `10,005` negative rows (`-R` suffix). Joining by refund timestamp would have assigned **2,946 day refunds to night orders** and **0 night refunds to night orders**.
- **Final clean delivered orders:** **316,981** across 16 weeks (`173,726` since launch; `29,343` night orders = **16.89%**).

### 4. SQL Methodology — M3 (2 min)
- Every one of the 12 official business questions is saved in `sql/all_12_questions.sql` and executed against `data/zippto_clean.sqlite`.
- Every answer is **independently cross-checked in Python** (`src/questions_sql.py`) with zero discrepancies.

### 5. Unit Economics — M2 (3 min)
From `cost_sheet.json`:
- `Net Revenue = 22% × (GMV − Discount) + Delivery Fee`
- `Contribution Margin = Net Revenue − Rider Cost − Packaging (₹7) − Night Store Cost (₹2,300/store-night)`
- **Night per order:** +₹48.71 before fixed store cost → **−₹21.52/order** after subtracting ₹70.23/order of fixed store cost (`16 × 56 × ₹2,300 = ₹2,060,800`).
- **Zero-order store-nights check:** We built the full Cartesian grid of **896 store-nights** (`16 × 56`) so zero-order nights would never be silently dropped; **0 of 896** had zero orders.
- **City breakdown:** Bengaluru (**−₹1.77**), Mumbai (**−₹9.41**), Gurugram (**−₹50.65**), Hyderabad (**−₹52.14**).

### 6. Experiment Analysis — M4 (3 min)
- **Randomization check:** 42,000 assigned users (`21,098` free_delivery, `20,902` control). **SRM p = 0.3389** (balanced 50/50!). Pre-launch order balance p = 0.8257.
- **Unit of analysis:** **Assigned user** (ITT), never individual orders.
- **Key results:**
  - Night orders / assigned user: **0.7467 vs 0.6501 (+14.85%, p < 0.0001)**
  - Variable CM pre-store / assigned user: **₹27.82 vs ₹40.30 (−30.96%, p < 0.0001)**
- **Novelty decay:** Weekly lift collapsed from **+36.57% (W9)** to **−0.03% (W16)** (`slope = −4.26 pp/week, R² = 0.814, p = 0.0022`).

### 7. Dashboard & Bonus Features (2 min)
- `app.py` has **11 interactive pages**, global filters (City, Hour Band, Week, Experiment Group, Night/Day), CSV exports, empty-state handling.
- **Bonus A:** Night users place **3.439** daytime orders vs **3.437** for day-only users (incremental, no cannibalization, observational).
- **Bonus B:** Pure-NumPy Additive Holt-Winters forecast (**MAPE = 3.29%**) predicts **14,157 night orders** over the next 4 weeks with 80%/95% prediction intervals.
- **Bonus C:** Safe read-only SQL assistant (`SELECT`/`WITH` only; blocks `DROP`, `DELETE`, `UPDATE`, etc. — verified by pytest!).

### 8. AI Usage, Mistakes & CFO Recommendation (3 min)
- Highlight the **real mistake caught**: forgetting `.str.strip()` on raw city names caused 20,665 unmapped rows until our assertion caught `'bengaluru '` and `'hyderabad '`.
- Close with the **CFO Memo (`reports/cfo_memo.pdf`)**: End free delivery immediately, consolidate Hyderabad & Gurugram (4→2 stores), and optimize Bengaluru/Mumbai to push past breakeven (~47.2 orders/store-night).

---

## Likely Evaluator Questions & Concise Answers

1. **Why is the overall lift +14.85% if you recommend ending free delivery?**  
   *Because aggregate lift hides a severe novelty decay (+36.57% in W9 → −0.03% in W16, p=0.0022) and ignores unit economics: waiving the ₹25 delivery fee destroyed 30.96% of variable CM per assigned user.*
2. **Why did you link refunds by `order_id` instead of timestamp?**  
   *Because refunds happen hours later. Using refund timestamp puts 2,946 day-order refunds into the 00–04 IST window and leaves actual night orders with 0 refunds!*
3. **Why did you use `assigned user` instead of `order` for the t-test?**  
   *Because randomization happened at the customer level (`experiment_assignment.csv`). Orders placed by the same customer are correlated; treating orders as independent artificially shrinks p-values.*
4. **Did you include zero-order store-nights?**  
   *Yes — we explicitly constructed all 896 store-nights (16 night-enabled stores × 56 post-launch nights × ₹2,300 = ₹2,060,800) and verified 0 had zero orders.*
5. **Is the 94.60% vs 78.14% retention comparison causal?**  
   *No — it is observational. High-frequency users are naturally more likely to place at least one night order and also stay active longer.*
