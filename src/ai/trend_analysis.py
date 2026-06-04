"""
Ticket Trend Analysis (Weekly + Monthly)

Scans ALL weekly outputs in outputs/ and produces trend reports:

  - Weekly trend  : per-week metrics across all available weeks, with WoW
                    deltas, persistent vs emerging clusters, VoC trajectory,
                    priority/team trends.
  - Monthly trend : the same metrics rolled up per calendar month, with MoM
                    deltas. A week that overlaps two months counts in both.

Each granularity (weekly, monthly, or both) produces:

  outputs/{granularity}_trend_analysis_{run_date}.md
  outputs/{granularity}_trend_analysis_{run_date}.json
  outputs/{granularity}_trend_analysis_{run_date}.html

Run-date suffix = date the analysis was generated (YYYYMMDD), so each run
gets its own snapshot.

Usage (standalone):
    python -m src.ai.trend_analysis --weekly --monthly
    python -m src.ai.trend_analysis --weekly
    python -m src.ai.trend_analysis --monthly
    python -m src.ai.trend_analysis --weekly --monthly --no-ai
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd
from dotenv import dotenv_values
from openai import OpenAI

from src.utils.pipeline_io import (
    build_output_path,
    group_weekly_suffixes_by_month,
    list_all_weekly_suffixes,
    resolve_input_path,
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


def _value_counts_dict(series: pd.Series) -> Dict[str, int]:
    return (
        series.fillna("Unknown")
        .astype(str)
        .str.strip()
        .replace("", "Unknown")
        .value_counts()
        .to_dict()
    )


def _delta_pct(current: int, previous: int) -> Optional[float]:
    if previous in (0, None):
        return None
    return round((current - previous) / previous * 100, 1)


# ── per-period aggregator ─────────────────────────────────────────────────────

def _aggregate_clusters_df(clusters_df: pd.DataFrame) -> Dict:
    out: Dict = {"total_tickets": int(len(clusters_df))}
    if "voc_sentiment" in clusters_df.columns:
        out["voc"] = _value_counts_dict(clusters_df["voc_sentiment"])
    if "priority_level" in clusters_df.columns:
        out["priority"] = _value_counts_dict(clusters_df["priority_level"])
    if "cluster_name" in clusters_df.columns:
        out["clusters"] = _value_counts_dict(clusters_df["cluster_name"])
    if "product_category" in clusters_df.columns:
        out["products"] = _value_counts_dict(clusters_df["product_category"])
    if "suggested_owner_team" in clusters_df.columns:
        out["teams"] = _value_counts_dict(clusters_df["suggested_owner_team"])
    return out


def load_weekly_clusters(suffix: str) -> Optional[pd.DataFrame]:
    try:
        path = resolve_input_path("ticket_clusters", suffix, "csv")
        return _safe_read_csv(path)
    except FileNotFoundError:
        return None


# ── weekly trend ──────────────────────────────────────────────────────────────

def build_weekly_trend() -> Dict:
    weekly_suffixes = list_all_weekly_suffixes()
    if not weekly_suffixes:
        raise FileNotFoundError(
            "Tidak ada weekly outputs (ticket_clusters_*.csv) di folder outputs/."
        )

    print(f"Scanning {len(weekly_suffixes)} weekly suffix(es): {weekly_suffixes}")

    per_week: List[Dict] = []
    cluster_week_counts: Dict[str, Dict[str, int]] = {}  # cluster -> {week: count}

    prev_total: Optional[int] = None
    for suffix in weekly_suffixes:
        df = load_weekly_clusters(suffix)
        if df is None:
            print(f"  - skip {suffix}: ticket_clusters not found")
            continue

        agg = _aggregate_clusters_df(df)
        total = agg["total_tickets"]
        wow = _delta_pct(total, prev_total) if prev_total is not None else None
        prev_total = total

        # Per-cluster matrix for persistence/emergence analysis
        if "cluster_name" in df.columns:
            for cluster, count in agg.get("clusters", {}).items():
                cluster_week_counts.setdefault(cluster, {})[suffix] = int(count)

        per_week.append(
            {
                "week_suffix": suffix,
                "total_tickets": total,
                "wow_pct": wow,
                "voc": agg.get("voc", {}),
                "priority": agg.get("priority", {}),
                "top_clusters": dict(
                    sorted(
                        agg.get("clusters", {}).items(),
                        key=lambda kv: kv[1],
                        reverse=True,
                    )[:8]
                ),
                "top_teams": dict(
                    sorted(
                        agg.get("teams", {}).items(),
                        key=lambda kv: kv[1],
                        reverse=True,
                    )[:5]
                ),
                "top_products": dict(
                    sorted(
                        agg.get("products", {}).items(),
                        key=lambda kv: kv[1],
                        reverse=True,
                    )[:5]
                ),
            }
        )

    if not per_week:
        raise FileNotFoundError("Tidak ada weekly clusters yang berhasil di-load.")

    # Persistent vs emerging clusters
    n_weeks = len(per_week)
    week_order = [w["week_suffix"] for w in per_week]
    persistent: List[Dict] = []
    emerging: List[Dict] = []
    declining: List[Dict] = []

    half = max(1, n_weeks // 2)
    first_half = set(week_order[:half])
    second_half = set(week_order[half:])

    for cluster, counts_by_week in cluster_week_counts.items():
        weeks_seen = len(counts_by_week)
        total = sum(counts_by_week.values())
        first_total = sum(counts_by_week.get(w, 0) for w in first_half)
        second_total = sum(counts_by_week.get(w, 0) for w in second_half)

        if weeks_seen >= max(2, round(n_weeks * 0.5)):
            persistent.append(
                {
                    "cluster_name": cluster,
                    "weeks_seen": weeks_seen,
                    "total_tickets": total,
                    "first_half_count": first_total,
                    "second_half_count": second_total,
                }
            )
        if first_total == 0 and second_total > 0:
            emerging.append(
                {
                    "cluster_name": cluster,
                    "weeks_seen": weeks_seen,
                    "total_tickets": total,
                    "first_half_count": first_total,
                    "second_half_count": second_total,
                }
            )
        if first_total > 0 and second_total == 0:
            declining.append(
                {
                    "cluster_name": cluster,
                    "weeks_seen": weeks_seen,
                    "total_tickets": total,
                    "first_half_count": first_total,
                    "second_half_count": second_total,
                }
            )

    persistent.sort(key=lambda x: (x["weeks_seen"], x["total_tickets"]), reverse=True)
    emerging.sort(key=lambda x: x["second_half_count"], reverse=True)
    declining.sort(key=lambda x: x["first_half_count"], reverse=True)

    # Overall summary
    totals = [w["total_tickets"] for w in per_week]
    overall = {
        "weeks_count": n_weeks,
        "first_week": week_order[0],
        "last_week": week_order[-1],
        "total_tickets": sum(totals),
        "avg_per_week": round(sum(totals) / n_weeks),
        "min_per_week": min(totals),
        "max_per_week": max(totals),
        "first_vs_last_pct": _delta_pct(totals[-1], totals[0]),
    }

    return {
        "granularity": "weekly",
        "overall": overall,
        "per_period": per_week,
        "persistent_clusters": persistent[:12],
        "emerging_clusters": emerging[:8],
        "declining_clusters": declining[:8],
    }


# ── monthly trend ─────────────────────────────────────────────────────────────

def build_monthly_trend() -> Dict:
    weekly_suffixes = list_all_weekly_suffixes()
    if not weekly_suffixes:
        raise FileNotFoundError(
            "Tidak ada weekly outputs (ticket_clusters_*.csv) di folder outputs/."
        )

    grouped = group_weekly_suffixes_by_month(weekly_suffixes)
    if not grouped:
        raise FileNotFoundError("Tidak ada bulan yang bisa diturunkan dari weekly outputs.")

    print(f"Monthly groups: {[(m, w) for m, w in grouped]}")

    per_month: List[Dict] = []
    cluster_month_counts: Dict[str, Dict[str, int]] = {}
    prev_total: Optional[int] = None

    for month_key, week_list in grouped:
        frames = []
        for suffix in week_list:
            df = load_weekly_clusters(suffix)
            if df is not None:
                df = df.copy()
                df["week_suffix"] = suffix
                frames.append(df)
        if not frames:
            continue
        month_df = pd.concat(frames, ignore_index=True)

        agg = _aggregate_clusters_df(month_df)
        total = agg["total_tickets"]
        mom = _delta_pct(total, prev_total) if prev_total is not None else None
        prev_total = total

        if "cluster_name" in month_df.columns:
            for cluster, count in agg.get("clusters", {}).items():
                cluster_month_counts.setdefault(cluster, {})[month_key] = int(count)

        per_month.append(
            {
                "month_suffix": month_key,
                "weeks_included": week_list,
                "total_tickets": total,
                "mom_pct": mom,
                "voc": agg.get("voc", {}),
                "priority": agg.get("priority", {}),
                "top_clusters": dict(
                    sorted(
                        agg.get("clusters", {}).items(),
                        key=lambda kv: kv[1],
                        reverse=True,
                    )[:10]
                ),
                "top_teams": dict(
                    sorted(
                        agg.get("teams", {}).items(),
                        key=lambda kv: kv[1],
                        reverse=True,
                    )[:5]
                ),
                "top_products": dict(
                    sorted(
                        agg.get("products", {}).items(),
                        key=lambda kv: kv[1],
                        reverse=True,
                    )[:5]
                ),
            }
        )

    n_months = len(per_month)
    month_order = [m["month_suffix"] for m in per_month]

    persistent: List[Dict] = []
    emerging: List[Dict] = []
    declining: List[Dict] = []

    half = max(1, n_months // 2)
    first_half = set(month_order[:half])
    second_half = set(month_order[half:])

    for cluster, counts_by_month in cluster_month_counts.items():
        months_seen = len(counts_by_month)
        total = sum(counts_by_month.values())
        first_total = sum(counts_by_month.get(m, 0) for m in first_half)
        second_total = sum(counts_by_month.get(m, 0) for m in second_half)

        if months_seen >= max(2, round(n_months * 0.5)):
            persistent.append(
                {
                    "cluster_name": cluster,
                    "months_seen": months_seen,
                    "total_tickets": total,
                    "first_half_count": first_total,
                    "second_half_count": second_total,
                }
            )
        if first_total == 0 and second_total > 0:
            emerging.append(
                {
                    "cluster_name": cluster,
                    "months_seen": months_seen,
                    "total_tickets": total,
                    "first_half_count": first_total,
                    "second_half_count": second_total,
                }
            )
        if first_total > 0 and second_total == 0:
            declining.append(
                {
                    "cluster_name": cluster,
                    "months_seen": months_seen,
                    "total_tickets": total,
                    "first_half_count": first_total,
                    "second_half_count": second_total,
                }
            )

    persistent.sort(key=lambda x: (x["months_seen"], x["total_tickets"]), reverse=True)
    emerging.sort(key=lambda x: x["second_half_count"], reverse=True)
    declining.sort(key=lambda x: x["first_half_count"], reverse=True)

    totals = [m["total_tickets"] for m in per_month]
    overall = {
        "months_count": n_months,
        "first_month": month_order[0] if month_order else None,
        "last_month": month_order[-1] if month_order else None,
        "total_tickets": sum(totals),
        "avg_per_month": round(sum(totals) / n_months) if n_months else 0,
        "min_per_month": min(totals) if totals else 0,
        "max_per_month": max(totals) if totals else 0,
        "first_vs_last_pct": _delta_pct(totals[-1], totals[0]) if len(totals) >= 2 else None,
    }

    return {
        "granularity": "monthly",
        "overall": overall,
        "per_period": per_month,
        "persistent_clusters": persistent[:12],
        "emerging_clusters": emerging[:8],
        "declining_clusters": declining[:8],
    }


# ── prompt + AI ───────────────────────────────────────────────────────────────

def build_prompt(data: Dict) -> str:
    payload = json.dumps(data, ensure_ascii=False, indent=2, default=str)
    granularity = data.get("granularity", "weekly")
    period_word = "week" if granularity == "weekly" else "month"

    return f"""
You are a senior Support Operations and Service Management analyst.

Your task is to interpret a ticket-volume TREND across multiple {period_word}s
and produce a concise executive narrative.

Audience:
- Support leadership
- Product leadership
- Operations leadership

Your trend report must:
1. Describe the overall trajectory (rising / falling / stable / mixed) and
   quantify it (use first-vs-last % from `overall`).
2. Call out specific {period_word}s where volume jumped or dropped sharply.
3. Identify PERSISTENT issues (clusters seen in many {period_word}s) and
   classify them as systemic vs background-noise based on volume.
4. Identify EMERGING issues (clusters that only appear in the more recent
   half of the timeline) and assess management urgency.
5. Identify DECLINING issues (clusters that disappeared in the more recent
   half) and explain why this matters (often signals a fix shipped).
6. Describe Voice of Customer trajectory across {period_word}s — is
   frustration concentrating, dispersing, or stable?
7. Describe operational signals — is workload concentrating in fewer teams?
   is the priority mix shifting heavier (more Critical/High)?
8. Provide forward-looking strategic recommendations (with owner + priority)
   that ONLY become visible by looking at the trend, not a single period.

Important rules:
- Be concise, executive-friendly, action-oriented.
- Distinguish noise from signal.
- An emerging cluster with 1 ticket is not yet a trend; flag the threshold.
- A persistent cluster with declining volume is a "shrinking-but-known"
  problem; treat differently from a persistent + growing one.

Return ONLY valid JSON with this schema:
{{
  "report_title": "string",
  "granularity": "weekly | monthly",
  "trend_summary": "string",
  "overall_trajectory": "rising | falling | stable | mixed",
  "voc_trajectory": "improving | stable | worsening | mixed",
  "highlights": ["string"],
  "persistent_issues": [
    {{ "issue": "string", "interpretation": "string", "verdict": "systemic | background" }}
  ],
  "emerging_issues": [
    {{ "issue": "string", "interpretation": "string", "urgency": "Low | Medium | High | Critical" }}
  ],
  "declining_issues": [
    {{ "issue": "string", "interpretation": "string" }}
  ],
  "operational_observations": ["string"],
  "voc_observations": ["string"],
  "strategic_recommendations": [
    {{ "recommendation": "string", "owner_team": "string", "priority": "Low | Medium | High | Critical", "rationale": "string" }}
  ],
  "closing_note": "string"
}}

Trend input data:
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
                "content": "You write executive ticket trend analysis reports in strict JSON.",
            },
            {"role": "user", "content": prompt},
        ],
    )
    return json.loads(response.choices[0].message.content)


# ── markdown ──────────────────────────────────────────────────────────────────

def build_markdown(result: Dict, data: Dict) -> str:
    granularity = data.get("granularity", "weekly")
    period_word = "Week" if granularity == "weekly" else "Month"
    period_key = "week_suffix" if granularity == "weekly" else "month_suffix"
    delta_key = "wow_pct" if granularity == "weekly" else "mom_pct"
    overall = data.get("overall", {})

    lines: List[str] = []
    lines.append(f"# {result.get('report_title', f'{period_word}ly Trend Analysis')}")
    lines.append("")
    lines.append(f"**Granularity:** {granularity}")
    lines.append("")
    lines.append(
        f"**Range:** {overall.get(f'first_{granularity[:-2]}', '')} → {overall.get(f'last_{granularity[:-2]}', '')}"
        if False
        else f"**Range:** {overall.get('first_week') or overall.get('first_month', '')} → {overall.get('last_week') or overall.get('last_month', '')}"
    )
    lines.append("")

    lines.append("## Overall")
    lines.append("")
    lines.append(f"- Periods covered: **{overall.get(f'{granularity[:-2]}s_count', overall.get('weeks_count', overall.get('months_count', 0)))}**")
    lines.append(f"- Total tickets: **{overall.get('total_tickets', 0)}**")
    lines.append(f"- Avg per {period_word.lower()}: **{overall.get('avg_per_week') or overall.get('avg_per_month', 0)}**")
    lines.append(f"- Min/Max: **{overall.get('min_per_week') or overall.get('min_per_month', 0)} / {overall.get('max_per_week') or overall.get('max_per_month', 0)}**")
    fvl = overall.get("first_vs_last_pct")
    if fvl is not None:
        lines.append(f"- First vs Last: **{fvl:+.1f}%**")
    lines.append(f"- Overall trajectory (AI): **{result.get('overall_trajectory', '')}**")
    lines.append(f"- VoC trajectory (AI): **{result.get('voc_trajectory', '')}**")
    lines.append("")

    lines.append("## Trend Summary")
    lines.append("")
    lines.append(result.get("trend_summary", ""))
    lines.append("")

    if result.get("highlights"):
        lines.append("## Highlights")
        lines.append("")
        for h in result["highlights"]:
            lines.append(f"- {h}")
        lines.append("")

    # Per-period table
    lines.append(f"## Per-{period_word} Volume")
    lines.append("")
    lines.append(f"| {period_word} | Tickets | Δ vs prev | Top cluster |")
    lines.append("|---|---:|---:|---|")
    for row in data.get("per_period", []):
        top_cluster = next(iter(row.get("top_clusters", {}).keys()), "")
        delta = row.get(delta_key)
        delta_s = f"{delta:+.1f}%" if isinstance(delta, (int, float)) else "—"
        lines.append(f"| {row[period_key]} | {row['total_tickets']} | {delta_s} | {top_cluster} |")
    lines.append("")

    # Persistent / emerging / declining
    if result.get("persistent_issues"):
        lines.append("## Persistent Issues")
        lines.append("")
        for item in result["persistent_issues"]:
            lines.append(
                f"- **{item.get('issue','')}** ({item.get('verdict','')}): {item.get('interpretation','')}"
            )
        lines.append("")

    if result.get("emerging_issues"):
        lines.append("## Emerging Issues")
        lines.append("")
        for item in result["emerging_issues"]:
            lines.append(
                f"- **{item.get('issue','')}** (urgency: {item.get('urgency','')}): {item.get('interpretation','')}"
            )
        lines.append("")

    if result.get("declining_issues"):
        lines.append("## Declining Issues")
        lines.append("")
        for item in result["declining_issues"]:
            lines.append(f"- **{item.get('issue','')}**: {item.get('interpretation','')}")
        lines.append("")

    if result.get("operational_observations"):
        lines.append("## Operational Observations")
        lines.append("")
        for o in result["operational_observations"]:
            lines.append(f"- {o}")
        lines.append("")

    if result.get("voc_observations"):
        lines.append("## Voice of Customer Observations")
        lines.append("")
        for o in result["voc_observations"]:
            lines.append(f"- {o}")
        lines.append("")

    if result.get("strategic_recommendations"):
        lines.append("## Strategic Recommendations")
        lines.append("")
        for idx, item in enumerate(result["strategic_recommendations"], start=1):
            lines.append(f"### {idx}. {item.get('recommendation','')}")
            lines.append("")
            lines.append(f"**Owner:** {item.get('owner_team','')}  |  **Priority:** {item.get('priority','')}")
            lines.append("")
            if item.get("rationale"):
                lines.append(f"**Rationale:** {item['rationale']}")
                lines.append("")

    lines.append("## Closing Note")
    lines.append("")
    lines.append(result.get("closing_note", ""))
    lines.append("")

    return "\n".join(lines)


# ── HTML dashboard ────────────────────────────────────────────────────────────

def _js(d) -> str:
    return json.dumps(d, ensure_ascii=False)


def build_html(result: Dict, data: Dict) -> str:
    granularity = data.get("granularity", "weekly")
    period_word = "Week" if granularity == "weekly" else "Month"
    period_key = "week_suffix" if granularity == "weekly" else "month_suffix"
    delta_key = "wow_pct" if granularity == "weekly" else "mom_pct"

    overall = data.get("overall", {})
    per_period = data.get("per_period", [])
    period_labels = [p[period_key] for p in per_period]
    period_totals = [p["total_tickets"] for p in per_period]

    # Stacked VoC across periods
    voc_categories = ["Frustrated", "Negative", "Neutral", "Positive", "Unknown"]
    voc_series = {cat: [] for cat in voc_categories}
    for p in per_period:
        voc_dict = p.get("voc", {})
        for cat in voc_categories:
            voc_series[cat].append(int(voc_dict.get(cat, 0)))

    # Stacked priority across periods
    pri_categories = ["Critical", "High", "Medium", "Low", "Unknown"]
    pri_series = {cat: [] for cat in pri_categories}
    for p in per_period:
        pri_dict = p.get("priority", {})
        for cat in pri_categories:
            pri_series[cat].append(int(pri_dict.get(cat, 0)))

    overall_traj = (result.get("overall_trajectory") or "").lower()
    voc_traj = (result.get("voc_trajectory") or "").lower()

    def _badge(traj: str) -> str:
        m = {
            "rising": ("▲", "text-red-500", "Rising"),
            "falling": ("▼", "text-green-600", "Falling"),
            "stable": ("▶", "text-slate-500", "Stable"),
            "mixed": ("◆", "text-amber-500", "Mixed"),
            "improving": ("▲", "text-green-600", "Improving"),
            "worsening": ("▼", "text-red-500", "Worsening"),
        }
        arrow, color, label = m.get(traj, ("•", "text-gray-500", traj or "—"))
        return f'<span class="{color} text-sm font-semibold">{arrow} {label}</span>'

    def _priority_badge(p: str) -> str:
        cmap = {
            "Critical": "bg-red-100 text-red-800 border border-red-300",
            "High": "bg-orange-100 text-orange-800 border border-orange-300",
            "Medium": "bg-yellow-100 text-yellow-800 border border-yellow-300",
            "Low": "bg-green-100 text-green-800 border border-green-300",
        }
        cls = cmap.get(p, "bg-gray-100 text-gray-700")
        return f'<span class="inline-block px-2 py-0.5 rounded text-xs font-semibold {cls}">{p}</span>'

    def _urgency_badge(u: str) -> str:
        return _priority_badge(u)

    # Per-period table rows
    rows_html = ""
    for p in per_period:
        delta = p.get(delta_key)
        if isinstance(delta, (int, float)):
            delta_color = "text-red-500" if delta >= 0 else "text-green-600"
            sign = "+" if delta >= 0 else ""
            delta_html = f'<span class="{delta_color} font-medium">{sign}{delta:.1f}%</span>'
        else:
            delta_html = '<span class="text-gray-400">—</span>'
        top_cluster = next(iter(p.get("top_clusters", {}).keys()), "")
        rows_html += f"""
        <tr class="border-b border-gray-100 hover:bg-gray-50">
          <td class="py-2 pr-4 text-sm font-mono">{p[period_key]}</td>
          <td class="py-2 pr-4 text-sm text-right font-semibold">{p['total_tickets']}</td>
          <td class="py-2 pr-4 text-sm text-right">{delta_html}</td>
          <td class="py-2 text-sm text-gray-700">{top_cluster}</td>
        </tr>"""

    # Persistent issues
    persistent_html = "".join(
        f"""
        <tr class="border-b border-gray-100 hover:bg-gray-50 align-top">
          <td class="py-2 pr-4 text-sm text-gray-800">{i.get('issue','')}</td>
          <td class="py-2 pr-4 text-xs">
            <span class="inline-block px-2 py-0.5 rounded font-semibold
            {'bg-red-100 text-red-800' if i.get('verdict')=='systemic' else 'bg-slate-100 text-slate-700'}">
            {i.get('verdict','')}</span>
          </td>
          <td class="py-2 text-sm text-gray-600 leading-snug">{i.get('interpretation','')}</td>
        </tr>"""
        for i in result.get("persistent_issues", [])
    )

    emerging_html = "".join(
        f"""
        <tr class="border-b border-gray-100 hover:bg-gray-50 align-top">
          <td class="py-2 pr-4 text-sm text-gray-800">{i.get('issue','')}</td>
          <td class="py-2 pr-4 whitespace-nowrap">{_urgency_badge(i.get('urgency',''))}</td>
          <td class="py-2 text-sm text-gray-600 leading-snug">{i.get('interpretation','')}</td>
        </tr>"""
        for i in result.get("emerging_issues", [])
    )

    declining_html = "".join(
        f"""
        <tr class="border-b border-gray-100 hover:bg-gray-50 align-top">
          <td class="py-2 pr-4 text-sm text-gray-800">{i.get('issue','')}</td>
          <td class="py-2 text-sm text-gray-600 leading-snug">{i.get('interpretation','')}</td>
        </tr>"""
        for i in result.get("declining_issues", [])
    )

    rec_rows = ""
    for r in result.get("strategic_recommendations", []):
        rec_rows += f"""
        <tr class="border-b border-gray-100 hover:bg-gray-50 align-top">
          <td class="py-3 pr-4 text-sm text-gray-800 leading-snug">
            <div>{r.get('recommendation','')}</div>
            {f'<div class="text-xs text-gray-500 mt-1">{r.get("rationale","")}</div>' if r.get('rationale') else ''}
          </td>
          <td class="py-3 pr-4 text-sm text-gray-600 whitespace-nowrap">{r.get('owner_team','')}</td>
          <td class="py-3 whitespace-nowrap">{_priority_badge(r.get('priority',''))}</td>
        </tr>"""

    obs_html = "".join(
        f'<li class="text-sm text-gray-700 flex gap-2 items-start"><span class="text-emerald-500 mt-0.5">•</span><span>{x}</span></li>'
        for x in result.get("operational_observations", [])
    )
    voc_obs_html = "".join(
        f'<li class="text-sm text-gray-700 flex gap-2 items-start"><span class="text-purple-500 mt-0.5">•</span><span>{x}</span></li>'
        for x in result.get("voc_observations", [])
    )

    title = result.get("report_title", f"{period_word}ly Trend Analysis")
    range_label = f"{overall.get('first_week') or overall.get('first_month','')} → {overall.get('last_week') or overall.get('last_month','')}"
    fvl = overall.get("first_vs_last_pct")
    fvl_html = f"{fvl:+.1f}%" if isinstance(fvl, (int, float)) else "—"

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>{title}</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
  <style>
    body {{ font-family: 'Inter', system-ui, sans-serif; background: #f8fafc; }}
    canvas {{ max-height: 280px; }}
  </style>
</head>
<body class="text-gray-900">

<header class="bg-gradient-to-r from-slate-900 to-indigo-800 text-white px-8 py-8">
  <div class="max-w-7xl mx-auto flex items-center justify-between flex-wrap gap-4">
    <div>
      <p class="text-indigo-200 text-sm uppercase tracking-widest font-medium mb-1">Ticket Trend Analysis · {granularity.title()}</p>
      <h1 class="text-3xl font-bold">{title}</h1>
      <p class="text-slate-300 mt-1 text-sm">Range: <span class="font-mono">{range_label}</span> · Generated: {date.today().isoformat()}</p>
    </div>
    <div class="text-right">
      <p class="text-indigo-200 text-xs uppercase tracking-wide mb-1">Periods</p>
      <p class="font-mono font-semibold text-lg">{len(per_period)}</p>
    </div>
  </div>
</header>

<main class="max-w-7xl mx-auto px-6 py-8 space-y-8">

  <!-- KPI cards -->
  <section class="grid grid-cols-2 md:grid-cols-5 gap-4">
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <p class="text-xs text-gray-500 uppercase tracking-wide mb-1">Total Tickets</p>
      <p class="text-4xl font-bold text-slate-800">{overall.get('total_tickets', 0)}</p>
    </div>
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <p class="text-xs text-gray-500 uppercase tracking-wide mb-1">Avg / {period_word}</p>
      <p class="text-4xl font-bold text-slate-800">{overall.get('avg_per_week') or overall.get('avg_per_month', 0)}</p>
    </div>
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <p class="text-xs text-gray-500 uppercase tracking-wide mb-1">First vs Last</p>
      <p class="text-3xl font-bold text-slate-800">{fvl_html}</p>
      <div class="mt-2">{_badge(overall_traj)}</div>
    </div>
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <p class="text-xs text-gray-500 uppercase tracking-wide mb-1">VoC Trajectory</p>
      <div class="text-2xl mt-1">{_badge(voc_traj)}</div>
    </div>
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <p class="text-xs text-gray-500 uppercase tracking-wide mb-1">Min / Max per {period_word}</p>
      <p class="text-2xl font-bold text-slate-800">{overall.get('min_per_week') or overall.get('min_per_month', 0)} / {overall.get('max_per_week') or overall.get('max_per_month', 0)}</p>
    </div>
  </section>

  <!-- Trend summary -->
  <section class="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
    <h2 class="text-lg font-semibold text-gray-800 mb-3 flex items-center gap-2">
      <span class="w-1 h-6 bg-indigo-700 rounded-full inline-block"></span>
      Trend Summary
    </h2>
    <p class="text-gray-700 leading-relaxed">{result.get('trend_summary','')}</p>
  </section>

  <!-- Charts -->
  <section class="grid grid-cols-1 md:grid-cols-2 gap-4">
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <h3 class="text-sm font-semibold text-gray-700 mb-4">Volume per {period_word}</h3>
      <canvas id="volumeChart"></canvas>
    </div>
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <h3 class="text-sm font-semibold text-gray-700 mb-4">Voice of Customer per {period_word}</h3>
      <canvas id="vocChart"></canvas>
    </div>
  </section>

  <section class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
    <h3 class="text-sm font-semibold text-gray-700 mb-4">Priority Mix per {period_word}</h3>
    <canvas id="priorityChart"></canvas>
  </section>

  <!-- Per-period table -->
  <section class="bg-white rounded-xl shadow-sm border border-gray-200 p-6 overflow-x-auto">
    <h2 class="text-lg font-semibold text-gray-800 mb-4 flex items-center gap-2">
      <span class="w-1 h-6 bg-slate-700 rounded-full inline-block"></span>
      Per-{period_word} Volume
    </h2>
    <table class="w-full text-sm">
      <thead>
        <tr class="border-b border-gray-200 text-gray-500 text-xs uppercase tracking-wide">
          <th class="pb-2 text-left pr-4">{period_word}</th>
          <th class="pb-2 text-right pr-4">Tickets</th>
          <th class="pb-2 text-right pr-4">Δ vs prev</th>
          <th class="pb-2 text-left">Top Cluster</th>
        </tr>
      </thead>
      <tbody>{rows_html}</tbody>
    </table>
  </section>

  <!-- Persistent / emerging / declining -->
  <section class="grid grid-cols-1 lg:grid-cols-3 gap-4">
    <div class="bg-white rounded-xl shadow-sm border border-slate-200 p-5">
      <h3 class="text-base font-semibold text-slate-800 mb-3">Persistent Issues</h3>
      <table class="w-full text-sm">
        <tbody>{persistent_html or '<tr><td class="py-3 text-sm text-gray-500">None.</td></tr>'}</tbody>
      </table>
    </div>
    <div class="bg-white rounded-xl shadow-sm border border-amber-200 p-5">
      <h3 class="text-base font-semibold text-amber-700 mb-3">Emerging Issues</h3>
      <table class="w-full text-sm">
        <tbody>{emerging_html or '<tr><td class="py-3 text-sm text-gray-500">None.</td></tr>'}</tbody>
      </table>
    </div>
    <div class="bg-white rounded-xl shadow-sm border border-emerald-200 p-5">
      <h3 class="text-base font-semibold text-emerald-700 mb-3">Declining Issues</h3>
      <table class="w-full text-sm">
        <tbody>{declining_html or '<tr><td class="py-3 text-sm text-gray-500">None.</td></tr>'}</tbody>
      </table>
    </div>
  </section>

  <!-- Observations -->
  <section class="grid grid-cols-1 md:grid-cols-2 gap-4">
    <div class="bg-white rounded-xl shadow-sm border border-emerald-100 p-6">
      <h2 class="text-lg font-semibold text-gray-800 mb-3 flex items-center gap-2">
        <span class="w-1 h-6 bg-emerald-500 rounded-full inline-block"></span>
        Operational Observations
      </h2>
      <ul class="space-y-2">{obs_html or '<li class="text-sm text-gray-500">No observations.</li>'}</ul>
    </div>
    <div class="bg-white rounded-xl shadow-sm border border-purple-100 p-6">
      <h2 class="text-lg font-semibold text-gray-800 mb-3 flex items-center gap-2">
        <span class="w-1 h-6 bg-purple-500 rounded-full inline-block"></span>
        Voice of Customer Observations
      </h2>
      <ul class="space-y-2">{voc_obs_html or '<li class="text-sm text-gray-500">No observations.</li>'}</ul>
    </div>
  </section>

  <!-- Recommendations -->
  <section class="bg-white rounded-xl shadow-sm border border-gray-200 p-6 overflow-x-auto">
    <h2 class="text-lg font-semibold text-gray-800 mb-4 flex items-center gap-2">
      <span class="w-1 h-6 bg-blue-500 rounded-full inline-block"></span>
      Strategic Recommendations
    </h2>
    <table class="w-full text-sm">
      <thead>
        <tr class="border-b border-gray-200 text-gray-500 text-xs uppercase tracking-wide">
          <th class="pb-3 text-left pr-4">Recommendation</th>
          <th class="pb-3 text-left pr-4">Owner Team</th>
          <th class="pb-3 text-left">Priority</th>
        </tr>
      </thead>
      <tbody>{rec_rows or '<tr><td colspan="3" class="py-4 text-center text-gray-500 text-sm">No recommendations.</td></tr>'}</tbody>
    </table>
  </section>

  <!-- Closing -->
  <section class="bg-slate-800 text-white rounded-xl p-6">
    <h2 class="text-base font-semibold mb-2 text-slate-300">Closing Note</h2>
    <p class="text-slate-200 leading-relaxed text-sm">{result.get('closing_note','')}</p>
  </section>

  <footer class="text-center text-xs text-gray-400 pb-8">
    Generated by AI Ticket Intelligence Pipeline · Trend Analysis ({granularity}) · Confidential
  </footer>

</main>

<script>
const PERIOD_LABELS = {_js(period_labels)};
const PERIOD_TOTALS = {_js(period_totals)};

const VOC_FRUSTRATED = {_js(voc_series['Frustrated'])};
const VOC_NEGATIVE   = {_js(voc_series['Negative'])};
const VOC_NEUTRAL    = {_js(voc_series['Neutral'])};
const VOC_POSITIVE   = {_js(voc_series['Positive'])};
const VOC_UNKNOWN    = {_js(voc_series['Unknown'])};

const PRI_CRITICAL = {_js(pri_series['Critical'])};
const PRI_HIGH     = {_js(pri_series['High'])};
const PRI_MEDIUM   = {_js(pri_series['Medium'])};
const PRI_LOW      = {_js(pri_series['Low'])};
const PRI_UNKNOWN  = {_js(pri_series['Unknown'])};

new Chart(document.getElementById('volumeChart'), {{
  type: 'line',
  data: {{
    labels: PERIOD_LABELS,
    datasets: [{{
      label: 'Tickets',
      data: PERIOD_TOTALS,
      borderColor: '#4f46e5',
      backgroundColor: 'rgba(99,102,241,0.15)',
      tension: 0.3, fill: true,
      pointBackgroundColor: '#4f46e5', pointRadius: 5
    }}]
  }},
  options: {{
    plugins: {{ legend: {{ display: false }} }},
    scales: {{ y: {{ beginAtZero: true, grid: {{ color: '#f1f5f9' }} }} }}
  }}
}});

new Chart(document.getElementById('vocChart'), {{
  type: 'bar',
  data: {{
    labels: PERIOD_LABELS,
    datasets: [
      {{ label: 'Frustrated', data: VOC_FRUSTRATED, backgroundColor: '#dc2626' }},
      {{ label: 'Negative',   data: VOC_NEGATIVE,   backgroundColor: '#f97316' }},
      {{ label: 'Neutral',    data: VOC_NEUTRAL,    backgroundColor: '#64748b' }},
      {{ label: 'Positive',   data: VOC_POSITIVE,   backgroundColor: '#16a34a' }},
      {{ label: 'Unknown',    data: VOC_UNKNOWN,    backgroundColor: '#94a3b8' }}
    ]
  }},
  options: {{
    plugins: {{ legend: {{ position: 'bottom', labels: {{ font: {{ size: 11 }} }} }} }},
    scales: {{ x: {{ stacked: true }}, y: {{ stacked: true, beginAtZero: true, grid: {{ color: '#f1f5f9' }} }} }}
  }}
}});

new Chart(document.getElementById('priorityChart'), {{
  type: 'bar',
  data: {{
    labels: PERIOD_LABELS,
    datasets: [
      {{ label: 'Critical', data: PRI_CRITICAL, backgroundColor: '#ef4444' }},
      {{ label: 'High',     data: PRI_HIGH,     backgroundColor: '#f97316' }},
      {{ label: 'Medium',   data: PRI_MEDIUM,   backgroundColor: '#eab308' }},
      {{ label: 'Low',      data: PRI_LOW,      backgroundColor: '#22c55e' }},
      {{ label: 'Unknown',  data: PRI_UNKNOWN,  backgroundColor: '#94a3b8' }}
    ]
  }},
  options: {{
    plugins: {{ legend: {{ position: 'bottom', labels: {{ font: {{ size: 11 }} }} }} }},
    scales: {{ x: {{ stacked: true }}, y: {{ stacked: true, beginAtZero: true, grid: {{ color: '#f1f5f9' }} }} }}
  }}
}});
</script>
</body>
</html>"""
    return html


# ── outputs ───────────────────────────────────────────────────────────────────

def save_outputs(result: Dict, data: Dict, granularity: str, run_date: str) -> Dict[str, Path]:
    base = f"{granularity}_trend_analysis"
    md_path = build_output_path(base, run_date, "md")
    json_path = build_output_path(base, run_date, "json")
    html_path = build_output_path(base, run_date, "html")
    aggregates_path = build_output_path(f"{granularity}_trend_aggregates", run_date, "json")

    md_path.write_text(build_markdown(result, data), encoding="utf-8")
    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    html_path.write_text(build_html(result, data), encoding="utf-8")
    aggregates_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )

    print(f"  Markdown: {md_path}")
    print(f"  JSON    : {json_path}")
    print(f"  HTML    : {html_path}")
    print(f"  Raw agg : {aggregates_path}")
    return {"md": md_path, "json": json_path, "html": html_path, "aggregates": aggregates_path}


# ── runner ────────────────────────────────────────────────────────────────────

def _stub_result(data: Dict) -> Dict:
    """Fallback result when --no-ai is set, so md/html still render."""
    granularity = data.get("granularity", "weekly")
    return {
        "report_title": f"{granularity.title()} Trend Analysis (no-AI run)",
        "granularity": granularity,
        "trend_summary": "Aggregates only — AI narrative skipped (--no-ai).",
        "overall_trajectory": "",
        "voc_trajectory": "",
        "highlights": [],
        "persistent_issues": [
            {"issue": p["cluster_name"], "interpretation": "Persistent across periods.", "verdict": "systemic"}
            for p in data.get("persistent_clusters", [])[:8]
        ],
        "emerging_issues": [
            {"issue": p["cluster_name"], "interpretation": "Appears only in recent half.", "urgency": "Medium"}
            for p in data.get("emerging_clusters", [])[:5]
        ],
        "declining_issues": [
            {"issue": p["cluster_name"], "interpretation": "Disappeared in recent half."}
            for p in data.get("declining_clusters", [])[:5]
        ],
        "operational_observations": [],
        "voc_observations": [],
        "strategic_recommendations": [],
        "closing_note": "",
    }


def run_for(granularity: str, run_date: str, use_ai: bool, client: Optional[OpenAI]) -> None:
    print(f"\n=== {granularity.upper()} TREND ===")
    if granularity == "weekly":
        data = build_weekly_trend()
    elif granularity == "monthly":
        data = build_monthly_trend()
    else:
        raise ValueError(f"Unknown granularity: {granularity}")

    if use_ai:
        if client is None:
            client = load_client()
        print("Calling AI for trend narrative...")
        prompt = build_prompt(data)
        result = call_ai(client, prompt)
    else:
        print("--no-ai flag: skipping OpenAI call.")
        result = _stub_result(data)

    print("Writing outputs...")
    save_outputs(result, data, granularity, run_date)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Run weekly and/or monthly ticket trend analysis.")
    p.add_argument("--weekly", action="store_true", help="Run weekly granularity trend.")
    p.add_argument("--monthly", action="store_true", help="Run monthly granularity trend.")
    p.add_argument("--no-ai", action="store_true", help="Skip the OpenAI call; aggregates + minimal report only.")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    if not args.weekly and not args.monthly:
        # Default: do both
        args.weekly = True
        args.monthly = True

    run_date = date.today().strftime("%Y%m%d")
    print(f"Trend analysis run date: {run_date}")

    client = None if args.no_ai else load_client()

    if args.weekly:
        run_for("weekly", run_date, use_ai=not args.no_ai, client=client)
    if args.monthly:
        run_for("monthly", run_date, use_ai=not args.no_ai, client=client)

    print("\n=== TREND ANALYSIS DONE ===")


if __name__ == "__main__":
    main()
