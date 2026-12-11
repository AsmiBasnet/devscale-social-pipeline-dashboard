"""
One-command pipeline runner for the simulated B2B social content project.

    python run_all.py            # full pipeline
    python run_all.py --skip-tests
    python run_all.py --dashboard   # ...then launch Streamlit

Steps: generate data -> chunked SQLite build -> validate -> predict -> scenarios -> sensitivity -> queue replay ->
data dictionary -> tests. Stops at the first failing step.
"""

import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = sys.executable

STEPS = [
    ("Generate simulated database", [PY, "generate_data.py"]),
    ("Build constrained SQLite database (chunked)", [PY, "build_database.py"]),
    ("Validate database integrity", [PY, "validate_database.py", "b2b_social_pipeline.db"]),
    ("Train & evaluate acceptance model", [PY, "predict_acceptance.py"]),
    ("Run policy scenarios", [PY, "run_scenarios.py"]),
    ("Run sensitivity analysis", [PY, "sensitivity_analysis.py"]),
    ("Replay review-queue orderings", [PY, "queue_prioritizer.py"]),
    ("Build data dictionary", [PY, "tools/build_data_dictionary.py"]),
    ("Run unit tests", [PY, "-m", "pytest", "-q"]),
]


def main():
    parser = argparse.ArgumentParser(description="Run the full simulated analytics pipeline")
    parser.add_argument("--skip-tests", action="store_true", help="skip the pytest step")
    parser.add_argument("--dashboard", action="store_true", help="launch the Streamlit dashboard at the end")
    parser.add_argument("--quiet", action="store_true", help="hide each step's output unless it fails")
    args = parser.parse_args()

    steps = [s for s in STEPS if not (args.skip_tests and "pytest" in s[1])]
    started = time.time()
    for i, (name, cmd) in enumerate(steps, 1):
        print(f"\n[{i}/{len(steps)}] {name} ...", flush=True)
        t0 = time.time()
        result = subprocess.run(cmd, cwd=ROOT, capture_output=args.quiet, text=True)
        if result.returncode != 0:
            if args.quiet:
                print(result.stdout[-3000:], result.stderr[-3000:])
            print(f"[x] '{name}' failed (exit {result.returncode}). Stopping.")
            sys.exit(result.returncode)
        print(f"[+] {name} done in {time.time() - t0:.1f}s")

    print(f"\n[+] Pipeline complete in {time.time() - started:.1f}s")
    if args.dashboard:
        subprocess.run([PY, "-m", "streamlit", "run", "app.py"], cwd=ROOT)


if __name__ == "__main__":
    main()
