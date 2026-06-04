"""
Trend Analysis Runner

Thin wrapper that dispatches to src.ai.trend_analysis. Exists so users can
treat the trend analysis as a top-level pipeline command, consistent with
run_weekly_pipeline / run_monthly_pipeline.

Usage:
    python -m src.run_trend_analysis              # both weekly + monthly
    python -m src.run_trend_analysis --weekly
    python -m src.run_trend_analysis --monthly
    python -m src.run_trend_analysis --no-ai      # aggregates only
"""

from __future__ import annotations

from src.ai.trend_analysis import main as trend_main


def main() -> None:
    trend_main()


if __name__ == "__main__":
    main()
