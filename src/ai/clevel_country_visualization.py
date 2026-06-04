"""
C-Level Country Visualization Report

Reads country_analysis JSON + country_summary CSV + ticket_clusters CSV,
and produces a self-contained HTML dashboard with:

  1. Regional overview (cross-country comparison: volume, priority, sentiment)
  2. Per-country detail panel with interactive country selector — KPIs,
     priority/sentiment doughnuts, top products/clusters/owner teams,
     and the AI-generated finding for that country.
  3. All-country findings table.

Usage (standalone):
    python -m src.ai.clevel_country_visualization

Or as a step in run_weekly_pipeline.py after Country Analysis.

Output:
    outputs/clevel_country_report_<suffix>.html
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd

from src.ai.country_analysis import attach_country
from src.utils.pipeline_io import (
    build_output_path,
    format_date_range_label,
    get_date_range_from_env,
    get_suffix_from_env,
    resolve_input_path,
)


# ── helpers (color + small utilities) ───────────────────────────────────────

PRIORITY_COLOR = {
    "Critical": "#ef4444",
    "High": "#f97316",
    "Medium": "#eab308",
    "Low": "#22c55e",
    "Urgent": "#dc2626",
    "Unknown": "#94a3b8",
}

SENTIMENT_COLOR = {
    "Frustrated": "#dc2626",
    "Negative": "#f97316",
    "Neutral": "#64748b",
    "Positive": "#16a34a",
    "Unknown": "#94a3b8",
}

PRIORITY_BADGE_CLASS = {
    "Critical": "bg-red-100 text-red-800 border border-red-300",
    "High": "bg-orange-100 text-orange-800 border border-orange-300",
    "Medium": "bg-yellow-100 text-yellow-800 border border-yellow-300",
    "Low": "bg-green-100 text-green-800 border border-green-300",
}


def _parse_suffix_to_label(suffix: str) -> str:
    try:
        year, week = suffix.split("week")
        return f"Week {int(week)}, {year}"
    except Exception:
        return suffix


def _safe_read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"File tidak ditemukan: {path}")
    return pd.read_csv(path)


def _safe_read_json(path: Path) -> Dict:
    if not path.exists():
        raise FileNotFoundError(f"File tidak ditemukan: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _top_n_dict(series: pd.Series, n: int = 5) -> Dict[str, int]:
    return (
        series.replace("", pd.NA)
        .dropna()
        .value_counts()
        .head(n)
        .astype(int)
        .to_dict()
    )


def _priority_badge(priority: str) -> str:
    cls = PRIORITY_BADGE_CLASS.get(priority, "bg-gray-100 text-gray-700 border border-gray-200")
    return f'<span class="inline-block px-2 py-0.5 rounded text-xs font-semibold {cls}">{priority or "—"}</span>'


# ── data loading ─────────────────────────────────────────────────────────────

def _load_optional_csv(base_name: str, suffix: str) -> Optional[pd.DataFrame]:
    try:
        path = resolve_input_path(base_name, suffix, "csv")
    except FileNotFoundError:
        return None
    return pd.read_csv(path)


def load_data(suffix: str) -> Dict:
    summary_path = resolve_input_path("country_summary", suffix, "csv")
    json_path = resolve_input_path("country_analysis", suffix, "json")
    clusters_path = resolve_input_path("ticket_clusters", suffix, "csv")

    summary_df = _safe_read_csv(summary_path)
    ai_result = _safe_read_json(json_path)
    clusters_df = _safe_read_csv(clusters_path)

    monthly_df = _load_optional_csv("country_monthly_breakdown", suffix)
    product_cat_df = _load_optional_csv("country_product_category", suffix)

    # Re-derive country per ticket so we can build per-country breakdowns.
    clusters_df = attach_country(clusters_df)

    # Build a per-country detail dict (charts + finding).
    findings_by_country = {
        f.get("country", ""): f for f in ai_result.get("country_findings", [])
    }

    # Prepare monthly + product/category lookups grouped per country
    monthly_by_country: Dict[str, List[Dict]] = {}
    if monthly_df is not None and not monthly_df.empty:
        for c, g in monthly_df.groupby("country"):
            monthly_by_country[str(c)] = [
                {"month": str(row["month"]), "ticket_count": int(row["ticket_count"])}
                for _, row in g.sort_values("month").iterrows()
            ]

    product_cat_by_country: Dict[str, List[Dict]] = {}
    if product_cat_df is not None and not product_cat_df.empty:
        for c, g in product_cat_df.groupby("country"):
            top = g.sort_values("ticket_count", ascending=False).head(8)
            product_cat_by_country[str(c)] = [
                {
                    "product_category": str(row["product_category"]),
                    "service_category": str(row["service_category"]),
                    "ticket_count": int(row["ticket_count"]),
                }
                for _, row in top.iterrows()
            ]

    countries: List[Dict] = []
    for _, row in summary_df.iterrows():
        country = str(row["country"])
        group = clusters_df[clusters_df["country"] == country]

        priority_dist = (
            group.get("priority_level", pd.Series(dtype=str))
            .fillna("Unknown")
            .value_counts()
            .astype(int)
            .to_dict()
        )
        sentiment_dist = (
            group.get("voc_sentiment", pd.Series(dtype=str))
            .fillna("Unknown")
            .value_counts()
            .astype(int)
            .to_dict()
        )

        countries.append(
            {
                "country": country,
                "ticket_count": int(row["ticket_count"]),
                "urgent": int(row.get("urgent_count", 0)),
                "high": int(row.get("high_count", 0)),
                "medium": int(row.get("medium_count", 0)),
                "low": int(row.get("low_count", 0)),
                "frustrated": int(row.get("frustrated_count", 0)),
                "negative": int(row.get("negative_count", 0)),
                "neutral": int(row.get("neutral_count", 0)),
                "positive": int(row.get("positive_count", 0)),
                "top_product_category": str(row.get("top_product_category", "")),
                "top_service_category": str(row.get("top_service_category", "")),
                "top_cluster": str(row.get("top_cluster", "")),
                "top_owner_team": str(row.get("top_owner_team", "")),
                "first_month": str(row.get("first_month", "") or ""),
                "last_month": str(row.get("last_month", "") or ""),
                "last_month_count": int(row.get("last_month_count", 0) or 0),
                "prev_month": str(row.get("prev_month", "") or ""),
                "prev_month_count": int(row.get("prev_month_count", 0) or 0),
                "month_over_month_delta": int(row.get("month_over_month_delta", 0) or 0),
                "priority_dist": priority_dist,
                "sentiment_dist": sentiment_dist,
                "top_products": _top_n_dict(group.get("product_category", pd.Series(dtype=str)), 6),
                "top_clusters": _top_n_dict(group.get("cluster_name", pd.Series(dtype=str)), 6),
                "top_teams": _top_n_dict(group.get("suggested_owner_team", pd.Series(dtype=str)), 6),
                "monthly": monthly_by_country.get(country, []),
                "product_service": product_cat_by_country.get(country, []),
                "finding": findings_by_country.get(country, {}),
            }
        )

    countries.sort(key=lambda c: c["ticket_count"], reverse=True)

    total_tickets = int(summary_df["ticket_count"].sum()) if not summary_df.empty else 0

    # Cross-country monthly matrix: union of all months observed
    all_months: List[str] = []
    if monthly_df is not None and not monthly_df.empty:
        all_months = sorted(monthly_df["month"].astype(str).unique().tolist())

    # Date range label (from env vars set by run_weekly_pipeline)
    start_date, end_date = get_date_range_from_env()
    period_label = format_date_range_label(start_date, end_date)

    return {
        "suffix": suffix,
        "label": _parse_suffix_to_label(suffix),
        "period_label": period_label,
        "total_tickets": total_tickets,
        "country_count": len(summary_df),
        "executive_summary": ai_result.get("executive_summary", {}),
        "countries": countries,
        "all_months": all_months,
    }


# ── HTML builder ─────────────────────────────────────────────────────────────

def build_html(data: Dict) -> str:
    suffix = data["suffix"]
    label = data["label"]
    period_label = data.get("period_label", "All time")
    total = data["total_tickets"]
    countries = data["countries"]
    exec_summary = data["executive_summary"]

    if not countries:
        raise ValueError("Tidak ada data country untuk divisualisasikan.")

    highest_volume_country = exec_summary.get("highest_volume_country") or countries[0]["country"]
    highest_risk_country = exec_summary.get("highest_risk_country") or ""

    # Cross-country comparison datasets
    comparison_labels = [c["country"] for c in countries]
    comparison_volumes = [c["ticket_count"] for c in countries]
    comparison_neg_pct = [
        round(((c["frustrated"] + c["negative"]) / c["ticket_count"]) * 100)
        if c["ticket_count"]
        else 0
        for c in countries
    ]

    # Cross-country monthly trend matrix (union of months across all countries)
    all_months = data.get("all_months", [])
    trend_palette = [
        "#6366f1", "#0ea5e9", "#10b981", "#f97316",
        "#dc2626", "#a855f7", "#eab308", "#14b8a6",
        "#ef4444", "#22c55e", "#8b5cf6", "#3b82f6",
    ]
    trend_datasets = []
    # Show only the top-8 countries by volume in the trend chart to avoid noise
    for idx, c in enumerate(countries[:8]):
        by_month = {m["month"]: m["ticket_count"] for m in c.get("monthly", [])}
        series = [by_month.get(m, 0) for m in all_months]
        trend_datasets.append(
            {
                "label": c["country"],
                "data": series,
                "borderColor": trend_palette[idx % len(trend_palette)],
                "backgroundColor": trend_palette[idx % len(trend_palette)] + "33",
                "tension": 0.3,
                "borderWidth": 2,
                "pointRadius": 3,
                "fill": False,
            }
        )

    # Country selector options (ordered by volume desc)
    options_html = "".join(
        f'<option value="{idx}">{c["country"]} ({c["ticket_count"]} tickets)</option>'
        for idx, c in enumerate(countries)
    )

    # Pre-computed JSON for JS
    countries_json = json.dumps(countries, ensure_ascii=False)
    priority_color_json = json.dumps(PRIORITY_COLOR, ensure_ascii=False)
    sentiment_color_json = json.dumps(SENTIMENT_COLOR, ensure_ascii=False)

    # Risks / opportunities lists
    risks_html = "".join(
        f'<li class="flex gap-3 items-start"><span class="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-red-100 text-red-600 flex items-center justify-center text-xs font-bold">{i+1}</span><span class="text-gray-700 text-sm">{r}</span></li>'
        for i, r in enumerate(exec_summary.get("top_regional_risks", [])[:6])
    )
    opps_html = "".join(
        f'<li class="flex gap-3 items-start"><span class="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-emerald-100 text-emerald-600 flex items-center justify-center text-xs font-bold">{i+1}</span><span class="text-gray-700 text-sm">{r}</span></li>'
        for i, r in enumerate(exec_summary.get("top_regional_opportunities", [])[:6])
    )

    # All-country findings table rows
    table_rows = ""
    for c in countries:
        f = c.get("finding") or {}
        table_rows += f"""
        <tr class="border-b border-gray-100 hover:bg-gray-50 align-top">
          <td class="py-3 pr-4 font-semibold text-gray-800 whitespace-nowrap">{c['country']}</td>
          <td class="py-3 pr-4 text-right tabular-nums text-gray-700">{c['ticket_count']}</td>
          <td class="py-3 pr-4 text-sm text-gray-700 leading-snug">{f.get('headline','—')}</td>
          <td class="py-3 pr-4 text-sm text-gray-600 whitespace-nowrap">{f.get('owner_team','—')}</td>
          <td class="py-3 whitespace-nowrap">{_priority_badge(f.get('priority',''))}</td>
        </tr>"""

    today_iso = __import__("datetime").date.today().isoformat()

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>C-Level Country Insight Report — {label}</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
  <style>
    body {{ font-family: 'Inter', system-ui, sans-serif; background: #f8fafc; }}
    @media print {{ .no-print {{ display: none; }} }}
    canvas {{ max-height: 260px; }}
  </style>
</head>
<body class="text-gray-900">

<!-- HEADER -->
<header class="bg-gradient-to-r from-slate-900 to-slate-700 text-white px-8 py-8 print:py-4">
  <div class="max-w-7xl mx-auto flex items-center justify-between flex-wrap gap-4">
    <div>
      <p class="text-slate-400 text-sm uppercase tracking-widest font-medium mb-1">C-Level Country Intelligence</p>
      <h1 class="text-3xl font-bold">Country-Level Support Insight</h1>
      <p class="text-slate-300 mt-1 text-sm">Reporting Period: <span class="font-semibold text-white">{label}</span> &nbsp;|&nbsp; Generated: {today_iso}</p>
      <p class="text-slate-300 mt-0.5 text-sm">Ticket Period: <span class="font-semibold text-emerald-300">{period_label}</span></p>
    </div>
    <div class="text-right">
      <p class="text-slate-400 text-xs uppercase tracking-wide mb-1">Pipeline Suffix</p>
      <p class="font-mono font-semibold text-lg">{suffix}</p>
    </div>
  </div>
</header>

<main class="max-w-7xl mx-auto px-6 py-8 space-y-8">

  <!-- KPI CARDS (regional) -->
  <section class="grid grid-cols-2 md:grid-cols-4 gap-4">
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <p class="text-xs text-gray-500 uppercase tracking-wide mb-1">Countries Detected</p>
      <p class="text-4xl font-bold text-slate-800">{data['country_count']}</p>
      <p class="text-xs text-gray-500 mt-2">Including untagged tickets ("Unknown")</p>
    </div>
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <p class="text-xs text-gray-500 uppercase tracking-wide mb-1">Total Tickets</p>
      <p class="text-4xl font-bold text-slate-800">{total}</p>
      <p class="text-xs text-gray-500 mt-2">Across all countries this period</p>
    </div>
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <p class="text-xs text-gray-500 uppercase tracking-wide mb-1">Highest Volume</p>
      <p class="text-2xl font-bold text-blue-600 mt-1">{highest_volume_country}</p>
      <p class="text-xs text-gray-500 mt-2">Top market by ticket volume</p>
    </div>
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <p class="text-xs text-gray-500 uppercase tracking-wide mb-1">Highest Risk</p>
      <p class="text-2xl font-bold text-red-600 mt-1">{highest_risk_country or '—'}</p>
      <p class="text-xs text-gray-500 mt-2">From AI executive summary</p>
    </div>
  </section>

  <!-- EXECUTIVE SUMMARY -->
  <section class="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
    <h2 class="text-lg font-semibold text-gray-800 mb-3 flex items-center gap-2">
      <span class="w-1 h-6 bg-slate-700 rounded-full inline-block"></span>
      Regional Executive Summary
    </h2>
    <p class="text-gray-700 leading-relaxed">{exec_summary.get('overall_observation', '')}</p>

    <div class="grid grid-cols-1 md:grid-cols-2 gap-6 mt-5">
      <div>
        <h3 class="text-sm font-semibold text-gray-600 mb-2 uppercase tracking-wide">Top Regional Risks</h3>
        <ul class="space-y-2">{risks_html or '<li class="text-sm text-gray-400">—</li>'}</ul>
      </div>
      <div>
        <h3 class="text-sm font-semibold text-gray-600 mb-2 uppercase tracking-wide">Top Regional Opportunities</h3>
        <ul class="space-y-2">{opps_html or '<li class="text-sm text-gray-400">—</li>'}</ul>
      </div>
    </div>
  </section>

  <!-- CROSS-COUNTRY COMPARISON CHARTS -->
  <section class="grid grid-cols-1 md:grid-cols-2 gap-4">
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <h3 class="text-sm font-semibold text-gray-700 mb-4">Tickets by Country</h3>
      <canvas id="countryVolumeChart"></canvas>
    </div>
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <h3 class="text-sm font-semibold text-gray-700 mb-4">Negative + Frustrated % by Country</h3>
      <canvas id="countryNegPctChart"></canvas>
    </div>
  </section>

  <!-- CROSS-COUNTRY MONTHLY TREND -->
  <section class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
    <div class="flex items-center justify-between flex-wrap gap-2 mb-4">
      <h3 class="text-sm font-semibold text-gray-700">Monthly Ticket Trend by Country</h3>
      <p class="text-xs text-gray-500">Top 8 countries by total volume</p>
    </div>
    <canvas id="monthlyTrendChart" style="max-height: 320px;"></canvas>
  </section>

  <!-- COUNTRY DETAIL PANEL -->
  <section class="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
    <div class="flex items-center justify-between flex-wrap gap-3 mb-5">
      <h2 class="text-lg font-semibold text-gray-800 flex items-center gap-2">
        <span class="w-1 h-6 bg-blue-500 rounded-full inline-block"></span>
        Country Detail
      </h2>
      <div class="flex items-center gap-2">
        <label for="countrySelect" class="text-sm text-gray-600">Select country:</label>
        <select id="countrySelect" class="border border-gray-300 rounded px-3 py-1.5 text-sm bg-white shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-200">
          {options_html}
        </select>
      </div>
    </div>

    <!-- Per-country KPI cards -->
    <div class="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
      <div class="bg-slate-50 border border-slate-200 rounded-lg p-4">
        <p class="text-xs text-gray-500 uppercase tracking-wide mb-1">Total Tickets</p>
        <p id="kpiTotal" class="text-3xl font-bold text-slate-800">—</p>
      </div>
      <div class="bg-orange-50 border border-orange-200 rounded-lg p-4">
        <p class="text-xs text-orange-700 uppercase tracking-wide mb-1">High + Urgent</p>
        <p id="kpiHigh" class="text-3xl font-bold text-orange-700">—</p>
      </div>
      <div class="bg-red-50 border border-red-200 rounded-lg p-4">
        <p class="text-xs text-red-700 uppercase tracking-wide mb-1">Negative + Frustrated</p>
        <p id="kpiNeg" class="text-3xl font-bold text-red-700">—</p>
        <p id="kpiNegPct" class="text-xs text-red-600 mt-1">—</p>
      </div>
      <div class="bg-emerald-50 border border-emerald-200 rounded-lg p-4">
        <p class="text-xs text-emerald-700 uppercase tracking-wide mb-1">Top Owner Team</p>
        <p id="kpiTeam" class="text-base font-semibold text-emerald-800 mt-1">—</p>
        <p id="kpiTopProduct" class="text-xs text-emerald-700 mt-1">—</p>
      </div>
    </div>

    <!-- Per-country charts -->
    <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
      <div class="border border-gray-200 rounded-lg p-4">
        <h4 class="text-sm font-semibold text-gray-700 mb-3">Priority Distribution</h4>
        <canvas id="priorityChart"></canvas>
      </div>
      <div class="border border-gray-200 rounded-lg p-4">
        <h4 class="text-sm font-semibold text-gray-700 mb-3">Customer Sentiment</h4>
        <canvas id="sentimentChart"></canvas>
      </div>
      <div class="border border-gray-200 rounded-lg p-4">
        <h4 class="text-sm font-semibold text-gray-700 mb-3">Tickets by Month</h4>
        <p id="monthlyMomNote" class="text-xs text-gray-500 mb-2">—</p>
        <canvas id="monthlyChart"></canvas>
      </div>
      <div class="border border-gray-200 rounded-lg p-4">
        <h4 class="text-sm font-semibold text-gray-700 mb-3">Top Ticket Clusters</h4>
        <canvas id="clusterChart"></canvas>
      </div>
      <div class="border border-gray-200 rounded-lg p-4 md:col-span-2">
        <h4 class="text-sm font-semibold text-gray-700 mb-3">Top Product × Service Category</h4>
        <canvas id="productServiceChart" style="max-height: 320px;"></canvas>
      </div>
    </div>

    <!-- AI Finding for the selected country -->
    <div id="findingBlock" class="mt-6 bg-gradient-to-r from-indigo-50 to-blue-50 border border-indigo-100 rounded-lg p-5">
      <div class="flex items-start justify-between flex-wrap gap-3">
        <div>
          <p class="text-xs text-indigo-700 uppercase tracking-wide font-semibold mb-1">AI Country Finding</p>
          <h3 id="findingHeadline" class="text-base font-semibold text-gray-800">—</h3>
        </div>
        <div id="findingPriority" class="shrink-0"></div>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 gap-4 mt-4 text-sm">
        <div>
          <p class="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1">Dominant Themes</p>
          <ul id="findingThemes" class="list-disc list-inside text-gray-700 space-y-1"></ul>
        </div>
        <div>
          <p class="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1">Trend Signal</p>
          <p id="findingTrend" class="text-gray-700">—</p>
        </div>
        <div>
          <p class="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1">Primary Product Driver</p>
          <p id="findingProduct" class="text-gray-700">—</p>
        </div>
        <div>
          <p class="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1">Voice of Customer</p>
          <p id="findingVoc" class="text-gray-700">—</p>
        </div>
        <div>
          <p class="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1">Business Impact</p>
          <p id="findingImpact" class="text-gray-700">—</p>
        </div>
        <div>
          <p class="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1">Recommended Action</p>
          <p id="findingAction" class="text-gray-700">—</p>
        </div>
        <div>
          <p class="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-1">Owner Team</p>
          <p id="findingOwner" class="text-gray-700 font-medium">—</p>
        </div>
      </div>
    </div>
  </section>

  <!-- ALL COUNTRY FINDINGS TABLE -->
  <section class="bg-white rounded-xl shadow-sm border border-gray-200 p-6 overflow-x-auto">
    <h2 class="text-lg font-semibold text-gray-800 mb-4 flex items-center gap-2">
      <span class="w-1 h-6 bg-purple-500 rounded-full inline-block"></span>
      All Country Findings
    </h2>
    <table class="w-full text-sm">
      <thead>
        <tr class="border-b border-gray-200 text-gray-500 text-xs uppercase tracking-wide">
          <th class="pb-3 text-left pr-4">Country</th>
          <th class="pb-3 text-right pr-4">Tickets</th>
          <th class="pb-3 text-left pr-4">Headline</th>
          <th class="pb-3 text-left pr-4">Owner Team</th>
          <th class="pb-3 text-left">Priority</th>
        </tr>
      </thead>
      <tbody>{table_rows}</tbody>
    </table>
  </section>

  <footer class="text-center text-xs text-gray-400 pb-8">
    Generated by AI Ticket Intelligence Pipeline &nbsp;|&nbsp; {label} &nbsp;|&nbsp; Confidential — For Executive Use Only
  </footer>

</main>

<script>
const COUNTRIES = {countries_json};
const PRIORITY_COLOR = {priority_color_json};
const SENTIMENT_COLOR = {sentiment_color_json};
const PRIORITY_BADGE_COLOR_BG = {{
  "Critical": "bg-red-100 text-red-800 border-red-300",
  "High": "bg-orange-100 text-orange-800 border-orange-300",
  "Medium": "bg-yellow-100 text-yellow-800 border-yellow-300",
  "Low": "bg-green-100 text-green-800 border-green-300"
}};

// ── cross-country charts ────────────────────────────────────────────────────
const COMP_LABELS = {json.dumps(comparison_labels, ensure_ascii=False)};
const COMP_VOLUMES = {json.dumps(comparison_volumes)};
const COMP_NEG_PCT = {json.dumps(comparison_neg_pct)};

new Chart(document.getElementById('countryVolumeChart'), {{
  type: 'bar',
  data: {{ labels: COMP_LABELS, datasets: [{{ data: COMP_VOLUMES, backgroundColor: '#6366f1', borderRadius: 4 }}] }},
  options: {{
    indexAxis: 'y',
    plugins: {{ legend: {{ display: false }} }},
    scales: {{ x: {{ grid: {{ color: '#f1f5f9' }} }}, y: {{ ticks: {{ font: {{ size: 11 }} }} }} }}
  }}
}});

new Chart(document.getElementById('countryNegPctChart'), {{
  type: 'bar',
  data: {{
    labels: COMP_LABELS,
    datasets: [{{
      data: COMP_NEG_PCT,
      backgroundColor: COMP_NEG_PCT.map(v => v >= 50 ? '#dc2626' : v >= 30 ? '#f97316' : '#22c55e'),
      borderRadius: 4
    }}]
  }},
  options: {{
    indexAxis: 'y',
    plugins: {{
      legend: {{ display: false }},
      tooltip: {{ callbacks: {{ label: (ctx) => ctx.parsed.x + '%' }} }}
    }},
    scales: {{
      x: {{ beginAtZero: true, max: 100, ticks: {{ callback: v => v + '%' }}, grid: {{ color: '#f1f5f9' }} }},
      y: {{ ticks: {{ font: {{ size: 11 }} }} }}
    }}
  }}
}});

// ── cross-country monthly trend ─────────────────────────────────────────────
const TREND_MONTHS = {json.dumps(all_months, ensure_ascii=False)};
const TREND_DATASETS = {json.dumps(trend_datasets, ensure_ascii=False)};
if (TREND_MONTHS.length && TREND_DATASETS.length) {{
  new Chart(document.getElementById('monthlyTrendChart'), {{
    type: 'line',
    data: {{ labels: TREND_MONTHS, datasets: TREND_DATASETS }},
    options: {{
      responsive: true,
      maintainAspectRatio: false,
      interaction: {{ mode: 'index', intersect: false }},
      plugins: {{ legend: {{ position: 'bottom', labels: {{ font: {{ size: 11 }} }} }} }},
      scales: {{
        x: {{ grid: {{ color: '#f1f5f9' }}, ticks: {{ font: {{ size: 11 }} }} }},
        y: {{ beginAtZero: true, grid: {{ color: '#f1f5f9' }}, ticks: {{ precision: 0 }} }}
      }}
    }}
  }});
}}

// ── per-country interactive charts ──────────────────────────────────────────
let priorityChart, sentimentChart, monthlyChart, clusterChart, productServiceChart;
const STACK_PALETTE = ['#6366f1', '#0ea5e9', '#10b981', '#f97316', '#dc2626', '#a855f7', '#eab308', '#14b8a6'];

function dictToLabels(d) {{ return Object.keys(d || {{}}); }}
function dictToValues(d) {{ return Object.values(d || {{}}); }}

function colorFor(label, palette) {{
  return palette[label] || '#94a3b8';
}}

function buildDoughnut(canvasId, dict, palette) {{
  const labels = dictToLabels(dict);
  const values = dictToValues(dict);
  const colors = labels.map(l => colorFor(l, palette));
  const ctx = document.getElementById(canvasId);
  return new Chart(ctx, {{
    type: 'doughnut',
    data: {{ labels: labels, datasets: [{{ data: values, backgroundColor: colors, borderColor: '#fff', borderWidth: 2 }}] }},
    options: {{
      plugins: {{ legend: {{ position: 'bottom', labels: {{ font: {{ size: 11 }} }} }} }},
      cutout: '62%'
    }}
  }});
}}

function buildHBar(canvasId, dict, color) {{
  const labels = dictToLabels(dict);
  const values = dictToValues(dict);
  const ctx = document.getElementById(canvasId);
  return new Chart(ctx, {{
    type: 'bar',
    data: {{ labels: labels, datasets: [{{ data: values, backgroundColor: color, borderRadius: 4 }}] }},
    options: {{
      indexAxis: 'y',
      plugins: {{ legend: {{ display: false }} }},
      scales: {{ x: {{ grid: {{ color: '#f1f5f9' }} }}, y: {{ ticks: {{ font: {{ size: 10 }} }} }} }}
    }}
  }});
}}

function priorityBadgeHtml(priority) {{
  const cls = PRIORITY_BADGE_COLOR_BG[priority] || 'bg-gray-100 text-gray-700 border-gray-200';
  const label = priority || '—';
  return '<span class="inline-block px-2 py-0.5 rounded text-xs font-semibold border ' + cls + '">' + label + '</span>';
}}

function renderCountry(idx) {{
  const c = COUNTRIES[idx];
  if (!c) return;

  // KPI cards
  document.getElementById('kpiTotal').textContent = c.ticket_count;
  document.getElementById('kpiHigh').textContent = (c.high + c.urgent);
  const neg = (c.negative + c.frustrated);
  document.getElementById('kpiNeg').textContent = neg;
  const negPct = c.ticket_count ? Math.round((neg / c.ticket_count) * 100) : 0;
  document.getElementById('kpiNegPct').textContent = negPct + '% of ' + c.ticket_count + ' tickets';
  document.getElementById('kpiTeam').textContent = c.top_owner_team || '—';
  document.getElementById('kpiTopProduct').textContent = 'Top product: ' + (c.top_product_category || '—');

  // Charts: destroy existing then rebuild
  if (priorityChart) priorityChart.destroy();
  if (sentimentChart) sentimentChart.destroy();
  if (monthlyChart) monthlyChart.destroy();
  if (clusterChart) clusterChart.destroy();
  if (productServiceChart) productServiceChart.destroy();

  priorityChart = buildDoughnut('priorityChart', c.priority_dist, PRIORITY_COLOR);
  sentimentChart = buildDoughnut('sentimentChart', c.sentiment_dist, SENTIMENT_COLOR);
  clusterChart = buildHBar('clusterChart', c.top_clusters, '#10b981');

  // Monthly bar chart with MoM annotation
  const monthly = c.monthly || [];
  const monthLabels = monthly.map(m => m.month);
  const monthValues = monthly.map(m => m.ticket_count);
  monthlyChart = new Chart(document.getElementById('monthlyChart'), {{
    type: 'bar',
    data: {{ labels: monthLabels, datasets: [{{ data: monthValues, backgroundColor: '#6366f1', borderRadius: 4 }}] }},
    options: {{
      plugins: {{ legend: {{ display: false }} }},
      scales: {{
        x: {{ grid: {{ display: false }}, ticks: {{ font: {{ size: 11 }} }} }},
        y: {{ beginAtZero: true, grid: {{ color: '#f1f5f9' }}, ticks: {{ precision: 0 }} }}
      }}
    }}
  }});

  const momNote = document.getElementById('monthlyMomNote');
  if (c.last_month) {{
    const arrow = c.month_over_month_delta > 0 ? '▲' : (c.month_over_month_delta < 0 ? '▼' : '•');
    const sign = c.month_over_month_delta > 0 ? '+' : '';
    const colorClass = c.month_over_month_delta > 0 ? 'text-red-600' : (c.month_over_month_delta < 0 ? 'text-green-600' : 'text-gray-500');
    momNote.innerHTML = '<span class="' + colorClass + ' font-medium">' + arrow + ' ' + sign + c.month_over_month_delta + '</span> tickets vs ' + (c.prev_month || 'previous month') + ' (latest: ' + c.last_month + ' = ' + c.last_month_count + ')';
  }} else {{
    momNote.textContent = '—';
  }}

  // Product × Service-Category stacked bar (one product per row, service categories stacked)
  const ps = c.product_service || [];
  const products = [];
  const serviceCats = [];
  ps.forEach(item => {{
    if (!products.includes(item.product_category)) products.push(item.product_category);
    if (!serviceCats.includes(item.service_category)) serviceCats.push(item.service_category);
  }});
  const psDatasets = serviceCats.map((sc, i) => ({{
    label: sc,
    data: products.map(p => {{
      const hit = ps.find(x => x.product_category === p && x.service_category === sc);
      return hit ? hit.ticket_count : 0;
    }}),
    backgroundColor: STACK_PALETTE[i % STACK_PALETTE.length],
    borderRadius: 3,
    borderSkipped: false
  }}));
  productServiceChart = new Chart(document.getElementById('productServiceChart'), {{
    type: 'bar',
    data: {{ labels: products, datasets: psDatasets }},
    options: {{
      responsive: true,
      maintainAspectRatio: false,
      indexAxis: 'y',
      plugins: {{ legend: {{ position: 'bottom', labels: {{ font: {{ size: 11 }} }} }} }},
      scales: {{
        x: {{ stacked: true, beginAtZero: true, grid: {{ color: '#f1f5f9' }}, ticks: {{ precision: 0 }} }},
        y: {{ stacked: true, ticks: {{ font: {{ size: 11 }} }} }}
      }}
    }}
  }});

  // Finding
  const f = c.finding || {{}};
  document.getElementById('findingHeadline').textContent = f.headline || ('No AI finding for ' + c.country);
  document.getElementById('findingTrend').textContent = f.trend_signal || '—';
  document.getElementById('findingProduct').textContent = f.primary_product_driver || '—';
  document.getElementById('findingVoc').textContent = f.voc_signal || '—';
  document.getElementById('findingImpact').textContent = f.business_impact || '—';
  document.getElementById('findingAction').textContent = f.recommended_action || '—';
  document.getElementById('findingOwner').textContent = f.owner_team || '—';
  document.getElementById('findingPriority').innerHTML = priorityBadgeHtml(f.priority);

  const themes = f.dominant_themes || [];
  const themesEl = document.getElementById('findingThemes');
  themesEl.innerHTML = '';
  if (themes.length === 0) {{
    const li = document.createElement('li');
    li.textContent = '—';
    li.className = 'text-gray-400 list-none';
    themesEl.appendChild(li);
  }} else {{
    themes.forEach(t => {{
      const li = document.createElement('li');
      li.textContent = t;
      themesEl.appendChild(li);
    }});
  }}
}}

document.getElementById('countrySelect').addEventListener('change', (e) => {{
  renderCountry(parseInt(e.target.value, 10));
}});

// initial render: highest-volume country (index 0 since COUNTRIES is sorted desc)
renderCountry(0);
</script>

</body>
</html>"""
    return html


# ── main ─────────────────────────────────────────────────────────────────────

def main() -> None:
    suffix = get_suffix_from_env()
    print("Pipeline suffix:", suffix)

    print("Loading country data...")
    data = load_data(suffix)
    print(f"Countries: {data['country_count']} | Total tickets: {data['total_tickets']}")

    print("Building country HTML visualization...")
    html = build_html(data)

    out_path = build_output_path("clevel_country_report", suffix, "html")
    out_path.write_text(html, encoding="utf-8")
    print(f"C-Level country report saved: {out_path}")


if __name__ == "__main__":
    main()
