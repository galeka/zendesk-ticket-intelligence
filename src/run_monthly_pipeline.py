"""
Monthly Pipeline Runner

Runs the monthly performance review and the monthly C-level HTML
visualization for a given calendar month.

Usage:
    python -m src.run_monthly_pipeline --year 2026 --month 4

If --year and --month are omitted, defaults to the previous calendar
month (typical case: review the just-finished month at month-end).

Steps:
    1. Monthly Performance Report   (src.ai.monthly_performance_report)
    2. Monthly C-Level Visualization (src.ai.monthly_clevel_visualization)
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys

from src.utils.pipeline_io import get_month_suffix, parse_month_suffix


def run_step(step_name: str, command: list[str], env: dict) -> None:
    print(f"\n=== RUN: {step_name} ===")
    print("Command:", " ".join(command))
    result = subprocess.run(command, env=env)
    if result.returncode != 0:
        raise RuntimeError(f"Step gagal: {step_name}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run monthly ticket intelligence pipeline."
    )
    parser.add_argument("--year", type=int, default=None, help="Calendar year, e.g. 2026")
    parser.add_argument("--month", type=int, default=None, help="Calendar month 1..12")
    parser.add_argument(
        "--month-suffix",
        type=str,
        default=None,
        help="Override with explicit YYYY-MM (e.g. 2026-04).",
    )
    parser.add_argument(
        "--skip-ai",
        action="store_true",
        help="Skip the AI call in the monthly performance report.",
    )
    parser.add_argument(
        "--skip-html",
        action="store_true",
        help="Skip the monthly C-level HTML visualization step.",
    )
    args = parser.parse_args()

    if args.month_suffix:
        year, month = parse_month_suffix(args.month_suffix)
    else:
        suffix = get_month_suffix(args.year, args.month)
        year, month = parse_month_suffix(suffix)

    month_suffix = get_month_suffix(year, month)

    env = os.environ.copy()
    env["PIPELINE_MONTH_SUFFIX"] = month_suffix

    python_exe = sys.executable

    print("Monthly pipeline suffix:", month_suffix)

    report_cmd = [
        python_exe,
        "-m",
        "src.ai.monthly_performance_report",
        "--year",
        str(year),
        "--month",
        str(month),
    ]
    if args.skip_ai:
        report_cmd.append("--no-ai")

    steps = [("Monthly Performance Report", report_cmd)]

    if not args.skip_html and not args.skip_ai:
        steps.append(
            (
                "Monthly C-Level Visualization",
                [
                    python_exe,
                    "-m",
                    "src.ai.monthly_clevel_visualization",
                    "--year",
                    str(year),
                    "--month",
                    str(month),
                ],
            )
        )

    for step_name, command in steps:
        run_step(step_name, command, env)

    print("\n=== MONTHLY PIPELINE SELESAI ===")
    print(f"Cek folder outputs untuk file dengan suffix: {month_suffix}")


if __name__ == "__main__":
    main()
