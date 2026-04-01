from __future__ import annotations

import argparse
import os
import subprocess
import sys

from src.utils.pipeline_io import get_week_suffix


def run_step(step_name: str, command: list[str], env: dict) -> None:
    print(f"\n=== RUN: {step_name} ===")
    print("Command:", " ".join(command))

    result = subprocess.run(command, env=env)
    if result.returncode != 0:
        raise RuntimeError(f"Step gagal: {step_name}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run weekly ticket intelligence pipeline.")
    parser.add_argument("--year", type=int, default=None, help="ISO year for suffix, example: 2026")
    parser.add_argument("--week", type=int, default=None, help="ISO week for suffix, example: 12")
    parser.add_argument("--fetch-year", type=int, default=None, help="Ticket year to fetch from Zendesk")
    parser.add_argument("--skip-fetch", action="store_true", help="Skip Zendesk fetch step")
    args = parser.parse_args()

    suffix = get_week_suffix(args.year, args.week)
    fetch_year = args.fetch_year if args.fetch_year is not None else (args.year if args.year is not None else None)

    env = os.environ.copy()
    env["PIPELINE_SUFFIX"] = suffix
    if fetch_year is not None:
        env["FETCH_YEAR"] = str(fetch_year)

    python_exe = sys.executable

    steps = []
    if not args.skip_fetch:
        steps.append(("Fetch Zendesk Tickets", [python_exe, "-m", "src.zendesk.fetch_tickets"]))

    steps.extend(
        [
            ("Prepare Dataset", [python_exe, "-m", "src.processing.prepare_dataset"]),
            ("Run Batch Analysis", [python_exe, "-m", "src.ai.run_batch_analysis"]),
            ("Cluster Tickets", [python_exe, "-m", "src.ai.cluster_tickets"]),
            ("Root Cause Analysis", [python_exe, "-m", "src.ai.root_cause_analysis"]),
            ("Weekly Insight Report", [python_exe, "-m", "src.ai.weekly_insight_report"]),
            ("C-Level Visualization Report", [python_exe, "-m", "src.ai.clevel_visualization_report"]),
        ]
    )

    print("Pipeline suffix:", suffix)
    if fetch_year is not None:
        print("Fetch year:", fetch_year)

    for step_name, command in steps:
        run_step(step_name, command, env)

    print("\n=== PIPELINE SELESAI ===")
    print("Cek folder outputs untuk hasil file dengan suffix:", suffix)


if __name__ == "__main__":
    main()
