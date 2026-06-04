from __future__ import annotations

import argparse
import os
import subprocess
import sys

from src.utils.pipeline_io import get_week_suffix, parse_date_arg, format_date_range_label


def run_step(step_name: str, command: list[str], env: dict) -> None:
    print(f"\n=== RUN: {step_name} ===")
    print("Command:", " ".join(command))

    result = subprocess.run(command, env=env)
    if result.returncode != 0:
        raise RuntimeError(f"Step failed: {step_name}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run weekly ticket intelligence pipeline.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Contoh pemakaian:
  # Jalankan pipeline penuh untuk week 21
  python -m src.run_weekly_pipeline --year 2026 --week 21

  # Filter laporan ke periode kustom (gunakan CSV yang sudah ada)
  python -m src.run_weekly_pipeline --skip-fetch --year 2026 --week 21 \\
      --start-date 2026-04-23 --end-date 2026-05-17

  # Hanya jalankan country + visualization (skip semua AI step sebelumnya)
  python -m src.run_weekly_pipeline --skip-fetch --skip-analysis \\
      --year 2026 --week 21 --start-date 2026-04-23 --end-date 2026-05-17
""",
    )
    parser.add_argument("--year", type=int, default=None, help="ISO year untuk suffix, contoh: 2026")
    parser.add_argument("--week", type=int, default=None, help="ISO week untuk suffix, contoh: 21")
    parser.add_argument("--fetch-year", type=int, default=None, help="Tahun tiket yang di-fetch dari Zendesk")
    parser.add_argument("--skip-fetch", action="store_true", help="Skip step fetch Zendesk")
    parser.add_argument(
        "--skip-analysis",
        action="store_true",
        help="Skip step AI analysis (batch, cluster, root cause) — langsung ke country & visualization",
    )
    parser.add_argument(
        "--start-date",
        type=str,
        default=None,
        metavar="YYYY-MM-DD",
        help="Filter tiket mulai tanggal ini (inklusif). Contoh: 2026-04-23",
    )
    parser.add_argument(
        "--end-date",
        type=str,
        default=None,
        metavar="YYYY-MM-DD",
        help="Filter tiket sampai tanggal ini (inklusif). Contoh: 2026-05-17",
    )
    args = parser.parse_args()

    # Validasi format tanggal jika diberikan
    start_date = parse_date_arg(args.start_date) if args.start_date else None
    end_date = parse_date_arg(args.end_date) if args.end_date else None

    if start_date and end_date and start_date > end_date:
        parser.error(f"--start-date ({start_date}) tidak boleh lebih besar dari --end-date ({end_date})")

    suffix = get_week_suffix(args.year, args.week)
    fetch_year = args.fetch_year if args.fetch_year is not None else (args.year if args.year is not None else None)

    env = os.environ.copy()
    env["PIPELINE_SUFFIX"] = suffix

    if fetch_year is not None:
        env["FETCH_YEAR"] = str(fetch_year)

    # Pass date range ke semua subprocess via env vars
    if start_date is not None:
        env["FILTER_START_DATE"] = str(start_date)
    if end_date is not None:
        env["FILTER_END_DATE"] = str(end_date)

    python_exe = sys.executable

    steps = []

    # Step 1: Fetch (opsional)
    if not args.skip_fetch:
        steps.append(("Fetch Zendesk Tickets", [python_exe, "-m", "src.zendesk.fetch_tickets"]))

    # Step 2: Prepare dataset (selalu dijalankan kecuali skip-analysis)
    if not args.skip_analysis:
        steps.extend(
            [
                ("Prepare Dataset", [python_exe, "-m", "src.processing.prepare_dataset"]),
                ("Run Batch Analysis", [python_exe, "-m", "src.ai.run_batch_analysis"]),
                ("Cluster Tickets", [python_exe, "-m", "src.ai.cluster_tickets"]),
                ("Root Cause Analysis", [python_exe, "-m", "src.ai.root_cause_analysis"]),
            ]
        )
    else:
        print("[INFO] --skip-analysis aktif: melewati Prepare Dataset, Batch Analysis, Cluster, Root Cause.")

    # Step 3: Country & visualization (selalu dijalankan)
    steps.extend(
        [
            ("Country Analysis", [python_exe, "-m", "src.ai.country_analysis"]),
            ("C-Level Country Visualization", [python_exe, "-m", "src.ai.clevel_country_visualization"]),
            ("Weekly Insight Report", [python_exe, "-m", "src.ai.weekly_insight_report"]),
            ("C-Level Visualization Report", [python_exe, "-m", "src.ai.clevel_visualization_report"]),
        ]
    )

    # Print ringkasan konfigurasi
    print("=" * 60)
    print("Pipeline suffix :", suffix)
    if fetch_year is not None:
        print("Fetch year      :", fetch_year)
    period_label = format_date_range_label(start_date, end_date)
    print("Periode laporan :", period_label)
    if start_date or end_date:
        print("  FILTER_START_DATE :", env.get("FILTER_START_DATE", "—"))
        print("  FILTER_END_DATE   :", env.get("FILTER_END_DATE", "—"))
    print("=" * 60)

    for step_name, command in steps:
        run_step(step_name, command, env)

    print("\n=== PIPELINE SELESAI ===")
    print("Periode        :", period_label)
    print("Cek folder outputs untuk hasil file dengan suffix:", suffix)


if __name__ == "__main__":
    main()
