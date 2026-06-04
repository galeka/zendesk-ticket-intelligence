"""
Monthly Performance Review Report

Aggregates the weekly outputs (analyzed_tickets, ticket_clusters,
weekly_recommendations, weekly_insight_report.json) for a given calendar
month and produces an executive-ready monthly performance report.

Outputs (saved under outputs/):
  - monthly_performance_report_{YYYY-MM}.json   (raw AI result + aggregates)
  - monthly_performance_report_{YYYY-MM}.md     (markdown report)
  - monthly_recommendations_{YYYY-MM}.csv       (recommendations table)

Usage (standalone):
    python -m src.ai.monthly_performance_report --year 2026 --month 4

If --year/--month are omitted, defaults to the previous calendar month.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd
from dotenv import dotenv_values
from openai import OpenAI

from src.utils.pipeline_io import (
    build_output_path,
    get_month_suffix,
    parse_month_suffix,
    resolve_input_path,
    weekly_suffixes_in_month,
)


MODEL_NAME = "gpt-4.1-mini"


# ── infra ─────────────────────────────────────────────────────────────────────

def load_client() -> OpenAI:
    env_path = Path(__file__).resolve().parents[2] / ".env"
    values = dotenv_values(env_path)
    api_key = values.get("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("OPENAI_API_KEY belum diisi di file .env")
    return OpenAI(api_key=api_key)


def _safe_read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"File tidak ditemukan: {path}")
    return pd.read_csv(path)


def _safe_read_json(path: Path) -> Dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


# ── aggregation ───────────────────────────────────────────────────────────────

def _value_counts_records(series: pd.Series, label: str, top_n: int) -> List[Dict]:
    s = (
        series.fillna("Unknown")
        .astype(str)
        .str.strip()
        .replace("", "Unknown")
        .value_counts()
        .head(top_n)
        .reset_index()
    )
    s.columns = [label, "count"]
    return s.to_dict(orient="records")


def _per_week_volume(per_week: Dict[str, int]) -> List[Dict]:
    return [{"week_suffix": k, "total_tickets": v} for k, v in sorted(per_week.items())]


def collect_monthly_data(year: int, month: int) -> Dict:
    """Aggregate all weekly outputs whose ISO week overlaps the target month."""
    month_suffix = get_month_suffix(year, month)
    weekly_suffixes = weekly_suffixes_in_month(year, month)

    if not weekly_suffixes:
        raise FileNotFoundError(
            f"Tidak menemukan weekly outputs (ticket_clusters_*.csv) untuk {month_suffix}. "
            f"Jalankan run_weekly_pipeline dulu untuk minggu-minggu di bulan tersebut."
        )

    print(f"Found {len(weekly_suffixes)} weekly suffix(es) for {month_suffix}: {weekly_suffixes}")

    combined_clusters: List[pd.DataFrame] = []
    combined_analyzed: List[pd.DataFrame] = []
    combined_recs: List[pd.DataFrame] = []
    weekly_reports: List[Dict] = []
    per_week_total: Dict[str, int] = {}
    per_week_voc: Dict[str, Dict[str, int]] = {}
    per_week_priority: Dict[str, Dict[str, int]] = {}
    weekly_loaded: List[str] = []

    for suffix in weekly_suffixes:
        try:
            clusters_path = resolve_input_path("ticket_clusters", suffix, "csv")
            clusters_df = _safe_read_csv(clusters_path)
        except FileNotFoundError:
            print(f"  - skip {suffix}: ticket_clusters not found")
            continue

        clusters_df = clusters_df.copy()
        clusters_df["week_suffix"] = suffix
        combined_clusters.append(clusters_df)

        per_week_total[suffix] = len(clusters_df)
        if "voc_sentiment" in clusters_df.columns:
            per_week_voc[suffix] = (
                clusters_df["voc_sentiment"].fillna("Unknown").astype(str).value_counts().to_dict()
            )
        if "priority_level" in clusters_df.columns:
            per_week_priority[suffix] = (
                clusters_df["priority_level"].fillna("Unknown").astype(str).value_counts().to_dict()
            )

        try:
            analyzed_df = _safe_read_csv(resolve_input_path("analyzed_tickets", suffix, "csv"))
            analyzed_df = analyzed_df.copy()
            analyzed_df["week_suffix"] = suffix
            combined_analyzed.append(analyzed_df)
        except FileNotFoundError:
            pass

        try:
            recs_df = _safe_read_csv(resolve_input_path("weekly_recommendations", suffix, "csv"))
            recs_df = recs_df.copy()
            recs_df["week_suffix"] = suffix
            combined_recs.append(recs_df)
        except FileNotFoundError:
            pass

        weekly_json = _safe_read_json(
            Path("outputs") / f"weekly_insight_report_{suffix}.json"
        )
        if weekly_json:
            weekly_reports.append({"week_suffix": suffix, "report": weekly_json})

        weekly_loaded.append(suffix)

    if not combined_clusters:
        raise FileNotFoundError(
            f"Tidak ada ticket_clusters yang berhasil diload untuk {month_suffix}."
        )

    clusters_all = pd.concat(combined_clusters, ignore_index=True)
    analyzed_all = (
        pd.concat(combined_analyzed, ignore_index=True) if combined_analyzed else pd.DataFrame()
    )
    recs_all = pd.concat(combined_recs, ignore_index=True) if combined_recs else pd.DataFrame()

    total_tickets = len(clusters_all)

    aggregates: Dict = {
        "month_suffix": month_suffix,
        "year": year,
        "month": month,
        "weeks_included": weekly_loaded,
        "total_tickets": total_tickets,
        "per_week_volume": _per_week_volume(per_week_total),
        "per_week_voc_distribution": [
            {"week_suffix": k, **v} for k, v in sorted(per_week_voc.items())
        ],
        "per_week_priority_distribution": [
            {"week_suffix": k, **v} for k, v in sorted(per_week_priority.items())
        ],
    }

    # Top-level distributions (whole month)
    if "product_category" in clusters_all.columns:
        aggregates["top_product_categories"] = _value_counts_records(
            clusters_all["product_category"], "product_category", 10
        )
    if "service_category" in clusters_all.columns:
        aggregates["top_service_categories"] = _value_counts_records(
            clusters_all["service_category"], "service_category", 10
        )
    if "cluster_name" in clusters_all.columns:
        aggregates["top_clusters"] = _value_counts_records(
            clusters_all["cluster_name"], "cluster_name", 15
        )
    if "suggested_owner_team" in clusters_all.columns:
        aggregates["top_owner_teams"] = _value_counts_records(
            clusters_all["suggested_owner_team"], "suggested_owner_team", 10
        )
    if "priority_level" in clusters_all.columns:
        aggregates["priority_distribution"] = _value_counts_records(
            clusters_all["priority_level"], "priority_level", 10
        )
    if "voc_sentiment" in clusters_all.columns:
        aggregates["voc_distribution"] = _value_counts_records(
            clusters_all["voc_sentiment"], "voc_sentiment", 10
        )

    # Root cause: prefer analyzed_tickets if present, else clusters
    rc_source = (
        analyzed_all if "root_cause" in analyzed_all.columns else clusters_all
    )
    if "root_cause" in rc_source.columns:
        aggregates["top_root_causes"] = _value_counts_records(
            rc_source["root_cause"], "root_cause", 12
        )

    # Recurring clusters (appearing in 2+ weeks)
    recurring: List[Dict] = []
    if "cluster_name" in clusters_all.columns:
        cluster_week_matrix = (
            clusters_all.assign(
                cluster_name=clusters_all["cluster_name"].fillna("Unknown").astype(str)
            )
            .groupby(["cluster_name", "week_suffix"])
            .size()
            .reset_index(name="count")
        )
        per_cluster = cluster_week_matrix.groupby("cluster_name").agg(
            weeks_seen=("week_suffix", "nunique"),
            total=("count", "sum"),
        )
        recurring_df = (
            per_cluster[per_cluster["weeks_seen"] >= 2]
            .sort_values(["weeks_seen", "total"], ascending=[False, False])
            .head(12)
            .reset_index()
        )
        recurring = recurring_df.to_dict(orient="records")
    aggregates["recurring_clusters"] = recurring

    # Voice of Customer: monthly breakdown by product
    voc_by_product: List[Dict] = []
    if {"product_category", "voc_sentiment"}.issubset(clusters_all.columns):
        voc_by_product = (
            clusters_all.groupby(["product_category", "voc_sentiment"])
            .size()
            .reset_index(name="count")
            .sort_values("count", ascending=False)
            .head(20)
            .to_dict(orient="records")
        )
    aggregates["voc_by_product"] = voc_by_product

    # Carry over weekly executive summaries so AI can synthesize them
    aggregates["weekly_summaries"] = [
        {
            "week_suffix": item["week_suffix"],
            "title": item["report"].get("report_title", ""),
            "executive_summary": item["report"].get("executive_summary", ""),
            "key_highlights": item["report"].get("key_highlights", [])[:6],
            "top_management_risks": item["report"].get("top_management_risks", [])[:6],
        }
        for item in weekly_reports
    ]

    # Recommendations rolled up across weeks
    if not recs_all.empty:
        rec_keep = ["week_suffix", "recommendation_type", "recommendation", "owner_team", "priority"]
        rec_keep = [c for c in rec_keep if c in recs_all.columns]
        aggregates["weekly_recommendations_sample"] = (
            recs_all[rec_keep].head(50).to_dict(orient="records")
        )
    else:
        aggregates["weekly_recommendations_sample"] = []

    return aggregates


# ── prompt + AI ───────────────────────────────────────────────────────────────

def build_prompt(data: Dict) -> str:
    payload = json.dumps(data, ensure_ascii=False, indent=2, default=str)
    return f"""
You are a senior Support Operations and Service Management analyst.

Your task is to generate a MONTHLY performance review report based on
support ticket analytics aggregated across the weeks of one calendar month.

Audience:
- Support leadership
- Product leadership
- Operations leadership
- Cross-functional stakeholders

Your monthly report must:
1. Summarize the month at-a-glance (volume, trend across weeks, key shifts).
2. Compare weeks within the month: identify spikes, downward trends, and
   week-over-week movement that matters for management.
3. Highlight RECURRING issues (clusters/root causes seen in multiple weeks)
   and call out which are systemic vs which are likely transient.
4. Synthesize Voice of Customer signals across the month: where is
   frustration concentrated, is it improving or worsening, and which
   product/service surfaces are driving it.
5. Surface operational performance signals: workload distribution across
   owner teams, priority mix (Critical/High share), and any team
   overload/bottlenecks.
6. Provide strategic recommendations for the upcoming month, with owner
   team and priority. Recommendations should be informed by patterns that
   ONLY become visible when you look at the full month, not a single week.
7. Provide an action list for the first week of next month.

Important rules:
- Focus on patterns across weeks, not individual tickets.
- Distinguish: product issues vs process issues vs documentation/self-service
  gaps vs routing issues.
- If a recurring cluster appears in many weeks, treat it as elevated risk
  even if its weekly count is moderate.
- Use voice of customer trend (improving / stable / worsening) as a
  management signal.
- Be concise, executive-friendly, action-oriented.
- The reporting period MUST be the month described by the suffix
  (format YYYY-MM).

Return ONLY valid JSON with this schema:
{{
  "report_title": "string",
  "reporting_period": "string (e.g. 'April 2026')",
  "month_suffix": "string (YYYY-MM)",
  "executive_summary": "string",
  "monthly_kpis": {{
    "total_tickets": "integer",
    "weeks_covered": "integer",
    "average_tickets_per_week": "integer",
    "trend": "rising | stable | falling | mixed",
    "voc_trend": "improving | stable | worsening | mixed"
  }},
  "key_highlights": ["string"],
  "recurring_issues": [
    {{
      "issue": "string",
      "weeks_seen": "integer",
      "ticket_count": "integer",
      "interpretation": "string"
    }}
  ],
  "top_management_risks": ["string"],
  "voice_of_customer_summary": "string",
  "voice_of_customer_recommendations": [
    {{
      "recommendation": "string",
      "owner_team": "string",
      "priority": "Low | Medium | High | Critical"
    }}
  ],
  "operational_performance": {{
    "summary": "string",
    "team_load_observations": ["string"],
    "priority_mix_observations": ["string"]
  }},
  "strategic_recommendations": [
    {{
      "recommendation": "string",
      "owner_team": "string",
      "priority": "Low | Medium | High | Critical",
      "rationale": "string"
    }}
  ],
  "next_month_actions": ["string"],
  "management_closing_note": "string"
}}

Analytics input:
{payload}
""".strip()


def call_ai(client: OpenAI, prompt: str) -> Dict:
    response = client.chat.completions.create(
        model=MODEL_NAME,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {
                "role": "system",
                "content": "You write executive-ready MONTHLY support performance reports in strict JSON.",
            },
            {"role": "user", "content": prompt},
        ],
    )
    return json.loads(response.choices[0].message.content)


# ── markdown ──────────────────────────────────────────────────────────────────

def build_markdown(result: Dict, data: Dict) -> str:
    lines: List[str] = []
    month_suffix = data.get("month_suffix", "")

    lines.append(f"# {result.get('report_title', 'Monthly Performance Review')}")
    lines.append("")
    lines.append(f"**Reporting Period:** {result.get('reporting_period', month_suffix)}")
    lines.append("")
    lines.append(f"**Month Suffix:** {month_suffix}")
    lines.append("")
    lines.append(f"**Weeks Included:** {', '.join(data.get('weeks_included', []))}")
    lines.append("")
    lines.append(f"**Total Tickets Analyzed:** {data.get('total_tickets', 0)}")
    lines.append("")

    kpis = result.get("monthly_kpis", {}) or {}
    if kpis:
        lines.append("## Monthly KPIs")
        lines.append("")
        lines.append(f"- Total tickets: **{kpis.get('total_tickets', data.get('total_tickets', 0))}**")
        lines.append(f"- Weeks covered: **{kpis.get('weeks_covered', len(data.get('weeks_included', [])))}**")
        lines.append(f"- Avg tickets / week: **{kpis.get('average_tickets_per_week', '')}**")
        lines.append(f"- Volume trend: **{kpis.get('trend', '')}**")
        lines.append(f"- VoC trend: **{kpis.get('voc_trend', '')}**")
        lines.append("")

    lines.append("## Executive Summary")
    lines.append("")
    lines.append(result.get("executive_summary", ""))
    lines.append("")

    lines.append("## Key Highlights")
    lines.append("")
    for item in result.get("key_highlights", []):
        lines.append(f"- {item}")
    lines.append("")

    lines.append("## Recurring Issues")
    lines.append("")
    for item in result.get("recurring_issues", []):
        lines.append(
            f"- **{item.get('issue', '')}** "
            f"(weeks: {item.get('weeks_seen', '')}, tickets: {item.get('ticket_count', '')}) — "
            f"{item.get('interpretation', '')}"
        )
    lines.append("")

    lines.append("## Top Management Risks")
    lines.append("")
    for item in result.get("top_management_risks", []):
        lines.append(f"- {item}")
    lines.append("")

    lines.append("## Voice of Customer Summary")
    lines.append("")
    lines.append(result.get("voice_of_customer_summary", ""))
    lines.append("")

    lines.append("## Voice of Customer Recommendations")
    lines.append("")
    for idx, item in enumerate(result.get("voice_of_customer_recommendations", []), start=1):
        lines.append(f"### VOC {idx}. {item.get('recommendation', '')}")
        lines.append("")
        lines.append(f"**Owner Team:** {item.get('owner_team', '')}")
        lines.append("")
        lines.append(f"**Priority:** {item.get('priority', '')}")
        lines.append("")

    op = result.get("operational_performance", {}) or {}
    if op:
        lines.append("## Operational Performance")
        lines.append("")
        lines.append(op.get("summary", ""))
        lines.append("")
        if op.get("team_load_observations"):
            lines.append("**Team Load Observations:**")
            lines.append("")
            for obs in op.get("team_load_observations", []):
                lines.append(f"- {obs}")
            lines.append("")
        if op.get("priority_mix_observations"):
            lines.append("**Priority Mix Observations:**")
            lines.append("")
            for obs in op.get("priority_mix_observations", []):
                lines.append(f"- {obs}")
            lines.append("")

    lines.append("## Strategic Recommendations")
    lines.append("")
    for idx, item in enumerate(result.get("strategic_recommendations", []), start=1):
        lines.append(f"### {idx}. {item.get('recommendation', '')}")
        lines.append("")
        lines.append(f"**Owner Team:** {item.get('owner_team', '')}")
        lines.append("")
        lines.append(f"**Priority:** {item.get('priority', '')}")
        lines.append("")
        if item.get("rationale"):
            lines.append(f"**Rationale:** {item.get('rationale', '')}")
            lines.append("")

    lines.append("## Next Month Actions")
    lines.append("")
    for item in result.get("next_month_actions", []):
        lines.append(f"- {item}")
    lines.append("")

    lines.append("## Closing Note")
    lines.append("")
    lines.append(result.get("management_closing_note", ""))
    lines.append("")

    # Data snapshot
    lines.append("## Data Snapshot")
    lines.append("")

    lines.append("### Per-Week Volume")
    lines.append("")
    for row in data.get("per_week_volume", []):
        lines.append(f"- {row['week_suffix']}: {row['total_tickets']}")
    lines.append("")

    if data.get("top_clusters"):
        lines.append("### Top Clusters (Month)")
        lines.append("")
        for item in data["top_clusters"][:10]:
            lines.append(f"- {item['cluster_name']}: {item['count']}")
        lines.append("")

    if data.get("recurring_clusters"):
        lines.append("### Recurring Clusters (Multi-Week)")
        lines.append("")
        for item in data["recurring_clusters"]:
            lines.append(
                f"- {item['cluster_name']}: weeks={item['weeks_seen']}, total={item['total']}"
            )
        lines.append("")

    if data.get("priority_distribution"):
        lines.append("### Priority Distribution")
        lines.append("")
        for item in data["priority_distribution"]:
            lines.append(f"- {item['priority_level']}: {item['count']}")
        lines.append("")

    if data.get("voc_distribution"):
        lines.append("### Voice of Customer Distribution")
        lines.append("")
        for item in data["voc_distribution"]:
            lines.append(f"- {item['voc_sentiment']}: {item['count']}")
        lines.append("")

    if data.get("top_owner_teams"):
        lines.append("### Top Owner Teams")
        lines.append("")
        for item in data["top_owner_teams"][:8]:
            lines.append(f"- {item['suggested_owner_team']}: {item['count']}")
        lines.append("")

    if data.get("top_root_causes"):
        lines.append("### Top Root Causes")
        lines.append("")
        for item in data["top_root_causes"][:8]:
            lines.append(f"- {item['root_cause']}: {item['count']}")
        lines.append("")

    return "\n".join(lines)


# ── outputs ───────────────────────────────────────────────────────────────────

def build_recommendation_df(result: Dict, month_suffix: str) -> pd.DataFrame:
    rows = []
    for item in result.get("strategic_recommendations", []):
        rows.append(
            {
                "month_suffix": month_suffix,
                "recommendation_type": "Strategic",
                "recommendation": item.get("recommendation", ""),
                "owner_team": item.get("owner_team", ""),
                "priority": item.get("priority", ""),
                "rationale": item.get("rationale", ""),
            }
        )
    for item in result.get("voice_of_customer_recommendations", []):
        rows.append(
            {
                "month_suffix": month_suffix,
                "recommendation_type": "Voice of Customer",
                "recommendation": item.get("recommendation", ""),
                "owner_team": item.get("owner_team", ""),
                "priority": item.get("priority", ""),
                "rationale": "",
            }
        )
    return pd.DataFrame(rows)


def save_outputs(
    markdown_text: str,
    recommendations_df: pd.DataFrame,
    result: Dict,
    aggregates: Dict,
    month_suffix: str,
) -> Dict[str, Path]:
    md_path = build_output_path("monthly_performance_report", month_suffix, "md")
    csv_path = build_output_path("monthly_recommendations", month_suffix, "csv")
    json_path = build_output_path("monthly_performance_report", month_suffix, "json")
    aggregates_path = build_output_path("monthly_aggregates", month_suffix, "json")

    md_path.write_text(markdown_text, encoding="utf-8")
    recommendations_df.to_csv(csv_path, index=False, encoding="utf-8-sig")
    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    aggregates_path.write_text(
        json.dumps(aggregates, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )

    print(f"Markdown report saved: {md_path}")
    print(f"Recommendations CSV saved: {csv_path}")
    print(f"AI JSON report saved: {json_path}")
    print(f"Aggregates JSON saved: {aggregates_path}")

    return {
        "md": md_path,
        "csv": csv_path,
        "json": json_path,
        "aggregates": aggregates_path,
    }


# ── entry ─────────────────────────────────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate monthly performance review from weekly outputs."
    )
    parser.add_argument("--year", type=int, default=None, help="Calendar year, e.g. 2026")
    parser.add_argument("--month", type=int, default=None, help="Calendar month 1..12")
    parser.add_argument(
        "--month-suffix",
        type=str,
        default=None,
        help="Override with explicit YYYY-MM (e.g. 2026-04). Takes precedence over --year/--month.",
    )
    parser.add_argument(
        "--no-ai",
        action="store_true",
        help="Skip the AI call. Aggregates and per-week analytics still get written.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    if args.month_suffix:
        year, month = parse_month_suffix(args.month_suffix)
    else:
        # get_month_suffix already handles default to previous month
        suffix = get_month_suffix(args.year, args.month)
        year, month = parse_month_suffix(suffix)

    month_suffix = get_month_suffix(year, month)
    print(f"Monthly performance review for: {month_suffix}")

    print("Aggregating weekly outputs...")
    data = collect_monthly_data(year, month)

    if args.no_ai:
        print("--no-ai flag set; skipping OpenAI call.")
        aggregates_path = build_output_path("monthly_aggregates", month_suffix, "json")
        aggregates_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
        )
        print(f"Aggregates JSON saved: {aggregates_path}")
        return

    print("Calling AI for monthly performance report...")
    client = load_client()
    prompt = build_prompt(data)
    result = call_ai(client, prompt)

    # Ensure month_suffix is recorded in the result
    result.setdefault("month_suffix", month_suffix)

    markdown_text = build_markdown(result, data)
    recommendations_df = build_recommendation_df(result, month_suffix)
    save_outputs(markdown_text, recommendations_df, result, data, month_suffix)

    print("\nPreview:")
    print("Title:", result.get("report_title", ""))
    print("Period:", result.get("reporting_period", ""))
    print(
        "Strategic Recs:",
        len(result.get("strategic_recommendations", [])),
        "| VOC Recs:",
        len(result.get("voice_of_customer_recommendations", [])),
    )


if __name__ == "__main__":
    main()
