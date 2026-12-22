"""End-to-end reproducible pipeline runner for Zippto Night Owl.

Runs every analytical stage in order and verifies results with pytest:
    python run_pipeline.py
"""
import subprocess
import sys
import time

STEPS = [
    ("M1: Data Cleaning & SQLite DB Build", [sys.executable, "-m", "src.data_cleaning"]),
    ("M2: Unit Economics & Store-Nights Grid", [sys.executable, "-m", "src.unit_economics"]),
    ("M3: All 12 Business Questions (SQL + Python)", [sys.executable, "-m", "src.questions_sql"]),
    ("M4: Experiment & Novelty Effect Analysis", [sys.executable, "-m", "src.experiment_analysis"]),
    ("Bonus A & B: Daytime Behaviour + 4-Week Forecast", [sys.executable, "-m", "src.bonus_analytics"]),
    ("M6/Reports: Generate Vector-Sized PDF Reports", [sys.executable, "-m", "src.generate_pdfs"]),
    ("Automated Validation: Run Pytest Suite", [sys.executable, "-m", "pytest", "-v"]),
]


def main() -> int:
    start_all = time.time()
    print("=" * 72)
    print("ZIPPTO NIGHT OWL — COMPLETE REPRODUCIBLE PIPELINE")
    print("=" * 72)

    for idx, (label, cmd) in enumerate(STEPS, start=1):
        print(f"\n[{idx}/{len(STEPS)}] {label}...")
        t0 = time.time()
        res = subprocess.run(cmd)
        if res.returncode != 0:
            print(f"\nFAILED at step {idx}: {label} (exit code {res.returncode})")
            return res.returncode
        print(f"    Completed in {time.time() - t0:.1f}s")

    print("\n" + "=" * 72)
    print(f"ALL {len(STEPS)} STAGES PASSED in {time.time() - start_all:.1f}s!")
    print("Launch dashboard with:  streamlit run app.py")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
