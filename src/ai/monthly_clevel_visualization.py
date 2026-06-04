"""
Monthly C-Level Visualization Report

Reads:
  - outputs/monthly_performance_report_{YYYY-MM}.json   (AI report)
  - outputs/monthly_aggregates_{YYYY-MM}.json           (raw aggregates)

Produces:
  - outputs/monthly_clevel_report_{YYYY-MM}.html        (single-file dashboard)

Usage (standalone):
    python -m src.ai.monthly_clevel_visualization --year 2026 --month 4
"""

from __future__ import annotations

import argparse
import calendar
import json
from datetime import date
from pathlib import Path
from typing import Dict, List

from src.utils.pipeline_io import (
    build_output_path,
    get_month_suffix,
    parse_month_suffix,
)


# ── helpers ──────────────────────────────────────────────────────────────────

def _read_json(path: Path) -> Dict:
    if not path.exists():
        raise FileNotFoundError(f"File tidak ditemukan: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _js(data) -> str:
    return json.dumps(data, ensure_ascii=False)


def _priority_color(label: str) -> str:
    return {
        "Critical": "#ef4444",
        "High": "#f97316",
        "Medium": "#eab308",
        "Low": "#22c55e",
    }.get(label, "#94a3b8")


def _sentiment_color(label: str) -> str:
    return {
        "Frustrated": "#dc2626",
        "Negative": "#f97316",
        "Neutral": "#64748b",
        "Positive": "#16a34a",
        "Unknown": "#94a3b8",
    }.get(label, "#94a3b8")


def _priority_badge(priority: str) -> str:
    color_map = {
        "Critical": "bg-red-100 text-red-800 border border-red-300",
        "High": "bg-orange-100 text-orange-800 border border-orange-300",
        "Medium": "bg-yellow-100 text-yellow-800 border border-yellow-300",
        "Low": "bg-green-100 text-green-800 border border-green-300",
    }
    cls = color_map.get(priority, "bg-gray-100 text-gray-700")
    return f'<span class="inline-block px-2 py-0.5 rounded text-xs font-semibold {cls}">{priority}</span>'


def _trend_badge(trend: str) -> str:
    trend = (trend or "").lower()
    arrow_map = {
        "rising": ("▲", "text-red-500", "Rising"),
        "falling": ("▼", "text-green-600", "Falling"),
        "stable": ("▶", "text-slate-500", "Stable"),
        "mixed": ("◆", "text-amber-500", "Mixed"),
        "improving": ("▲", "text-green-600", "Improving"),
        "worsening": ("▼", "text-red-500", "Worsening"),
    }
    arrow, color, label = arrow_map.get(trend, ("•", "text-gray-500", trend or "—"))
    return f'<span class="{color} text-sm font-semibold">{arrow} {label}</span>'


def _month_label(month_suffix: str) -> str:
    try:
        year, month = parse_month_suffix(month_suffix)
        return f"{calendar.month_name[month]} {year}"
    except Exception:
        return month_suffix


# ── HTML ─────────────────────────────────────────────────────────────────────

def build_html(result: Dict, aggregates: Dict) -> str:
    month_suffix = result.get("month_suffix") or aggregates.get("month_suffix", "")
    label = result.get("reporting_period") or _month_label(month_suffix)
    total = aggregates.get("total_tickets", 0)
    weeks_included = aggregates.get("weeks_included", [])

    # KPIs
    kpis = result.get("monthly_kpis", {}) or {}
    avg_per_week = kpis.get(
        "average_tickets_per_week",
        round(total / len(weeks_included)) if weeks_included else 0,
    )
    trend_badge = _trend_badge(kpis.get("trend", ""))
    voc_trend_badge = _trend_badge(kpis.get("voc_trend", ""))

    # Distributions
    priority_dist = {
        item["priority_level"]: item["count"]
        for item in aggregates.get("priority_distribution", [])
    }
    sentiment_dist = {
        item["voc_sentiment"]: item["count"]
        for item in aggregates.get("voc_distribution", [])
    }

    neg = sentiment_dist.get("Negative", 0)
    frustrated = sentiment_dist.get("Frustrated", 0)
    negative_total = neg + frustrated
    high_priority = priority_dist.get("High", 0) + priority_dist.get("Critical", 0)

    critical_count = sum(
        1
        for r in (
            result.get("strategic_recommendations", [])
            + result.get("voice_of_customer_recommendations", [])
        )
        if r.get("priority") == "Critical"
    )

    # Per-week volume series
    per_week = aggregates.get("per_week_volume", [])
    week_labels = [r["week_suffix"] for r in per_week]
    week_values = [r["total_tickets"] for r in per_week]

    # VoC per-week (stacked bar)
    voc_categories = ["Frustrated", "Negative", "Neutral", "Positive", "Unknown"]
    per_week_voc = aggregates.get("per_week_voc_distribution", [])
    voc_series = {cat: [] for cat in voc_categories}
    voc_week_labels = [row["week_suffix"] for row in per_week_voc]
    for row in per_week_voc:
        for cat in voc_categories:
            voc_series[cat].append(int(row.get(cat, 0)))

    # Priority chart
    priority_labels = list(priority_dist.keys())
    priority_values = list(priority_dist.values())
    priority_colors = [_priority_color(l) for l in priority_labels]

    # Sentiment chart
    sentiment_labels = list(sentiment_dist.keys())
    sentiment_values = list(sentiment_dist.values())
    sentiment_colors = [_sentiment_color(l) for l in sentiment_labels]

    # Top clusters / teams / products
    top_clusters = aggregates.get("top_clusters", [])[:12]
    cluster_labels = [c["cluster_name"] for c in top_clusters]
    cluster_values = [c["count"] for c in top_clusters]

    top_products = aggregates.get("top_product_categories", [])[:6]
    product_labels = [c["product_category"] for c in top_products]
    product_values = [c["count"] for c in top_products]

    top_teams = aggregates.get("top_owner_teams", [])[:8]
    team_labels = [c["suggested_owner_team"] for c in top_teams]
    team_values = [c["count"] for c in top_teams]

    # Recurring issues table (from AI; fallback to aggregates)
    recurring_ai = result.get("recurring_issues", [])
    if not recurring_ai:
        recurring_ai = [
            {
                "issue": r["cluster_name"],
                "weeks_seen": r["weeks_seen"],
                "ticket_count": r["total"],
                "interpretation": "Appeared in multiple weeks of this month.",
            }
            for r in aggregates.get("recurring_clusters", [])[:10]
        ]
    recurring_rows = ""
    for item in recurring_ai:
        recurring_rows += f"""
        <tr class="border-b border-gray-100 hover:bg-gray-50">
          <td class="py-3 pr-4 text-sm text-gray-800">{item.get('issue','')}</td>
          <td class="py-3 pr-4 text-sm text-center font-semibold">{item.get('weeks_seen','')}</td>
          <td class="py-3 pr-4 text-sm text-right">{item.get('ticket_count','')}</td>
          <td class="py-3 text-sm text-gray-600 leading-snug">{item.get('interpretation','')}</td>
        </tr>"""

    # Risks
    risks_html = "".join(
        f'<li class="flex gap-3 items-start"><span class="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-red-100 text-red-600 flex items-center justify-center text-xs font-bold">{i+1}</span><span class="text-gray-700 text-sm">{r}</span></li>'
        for i, r in enumerate(result.get("top_management_risks", []))
    )

    # Highlights
    highlights_html = "".join(
        f'<li class="flex gap-2 items-start text-sm text-gray-700"><span class="text-blue-500 flex-shrink-0 mt-0.5">•</span><span>{h}</span></li>'
        for h in result.get("key_highlights", [])
    )

    # Recommendations
    all_recs = [("Strategic", r) for r in result.get("strategic_recommendations", [])] + [
        ("VOC", r) for r in result.get("voice_of_customer_recommendations", [])
    ]
    rec_rows = ""
    for rtype, r in all_recs:
        badge = _priority_badge(r.get("priority", ""))
        type_badge = (
            '<span class="inline-block px-2 py-0.5 rounded text-xs font-semibold bg-blue-100 text-blue-800 border border-blue-200">Strategic</span>'
            if rtype == "Strategic"
            else '<span class="inline-block px-2 py-0.5 rounded text-xs font-semibold bg-purple-100 text-purple-800 border border-purple-200">VOC</span>'
        )
        rec_rows += f"""
        <tr class="border-b border-gray-100 hover:bg-gray-50 align-top">
          <td class="py-3 pr-4 text-sm text-gray-800 leading-snug">
            <div>{r.get('recommendation','')}</div>
            {f'<div class="text-xs text-gray-500 mt-1">{r.get("rationale","")}</div>' if r.get('rationale') else ''}
          </td>
          <td class="py-3 pr-4 text-sm text-gray-600 whitespace-nowrap">{r.get("owner_team","")}</td>
          <td class="py-3 pr-4 whitespace-nowrap">{badge}</td>
          <td class="py-3 whitespace-nowrap">{type_badge}</td>
        </tr>"""

    # Next month actions
    actions_html = "".join(
        f'<li class="flex gap-3 items-start text-sm text-gray-700"><span class="flex-shrink-0 mt-0.5 w-5 h-5 rounded border-2 border-blue-400 bg-blue-50"></span><span>{a}</span></li>'
        for a in result.get("next_month_actions", [])
    )

    # Operational performance section
    op = result.get("operational_performance", {}) or {}
    team_obs_html = "".join(
        f'<li class="text-sm text-gray-700 flex gap-2 items-start"><span class="text-emerald-500 mt-0.5">•</span><span>{x}</span></li>'
        for x in op.get("team_load_observations", [])
    )
    pri_obs_html = "".join(
        f'<li class="text-sm text-gray-700 flex gap-2 items-start"><span class="text-amber-500 mt-0.5">•</span><span>{x}</span></li>'
        for x in op.get("priority_mix_observations", [])
    )

    sentiment_pct = round(negative_total / total * 100) if total else 0

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>Monthly Performance Review — {label}</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
  <style>
    body {{ font-family: 'Inter', system-ui, sans-serif; background: #f8fafc; }}
    @media print {{ .no-print {{ display: none; }} }}
    canvas {{ max-height: 280px; }}
  </style>
</head>
<body class="text-gray-900">

<header class="bg-gradient-to-r from-indigo-900 to-slate-700 text-white px-8 py-8 print:py-4">
  <div class="max-w-7xl mx-auto flex items-center justify-between flex-wrap gap-4">
    <div>
      <p class="text-indigo-200 text-sm uppercase tracking-widest font-medium mb-1">Monthly Performance Review</p>
      <h1 class="text-3xl font-bold">{result.get("report_title","Monthly Performance Review")}</h1>
      <p class="text-slate-300 mt-1 text-sm">
        Reporting Period: <span class="font-semibold text-white">{label}</span>
        &nbsp;|&nbsp; Weeks: <span class="font-mono">{', '.join(weeks_included)}</span>
        &nbsp;|&nbsp; Generated: {date.today().isoformat()}
      </p>
    </div>
    <div class="text-right">
      <p class="text-indigo-200 text-xs uppercase tracking-wide mb-1">Month Suffix</p>
      <p class="font-mono font-semibold text-lg">{month_suffix}</p>
    </div>
  </div>
</header>

<main class="max-w-7xl mx-auto px-6 py-8 space-y-8">

  <!-- KPI CARDS -->
  <section class="grid grid-cols-2 md:grid-cols-5 gap-4">
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <p class="text-xs text-gray-500 uppercase tracking-wide mb-1">Total Tickets</p>
      <p class="text-4xl font-bold text-slate-800">{total}</p>
      <p class="text-xs text-gray-500 mt-2">across {len(weeks_included)} weeks</p>
    </div>
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <p class="text-xs text-gray-500 uppercase tracking-wide mb-1">Avg / Week</p>
      <p class="text-4xl font-bold text-slate-800">{avg_per_week}</p>
      <div class="mt-2">{trend_badge}</div>
    </div>
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <p class="text-xs text-gray-500 uppercase tracking-wide mb-1">Critical Recs</p>
      <p class="text-4xl font-bold text-red-600">{critical_count}</p>
      <p class="text-xs text-gray-500 mt-2">need exec attention</p>
    </div>
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <p class="text-xs text-gray-500 uppercase tracking-wide mb-1">Negative + Frustrated</p>
      <p class="text-4xl font-bold text-orange-500">{negative_total}</p>
      <p class="text-xs text-gray-500 mt-2">{sentiment_pct}% &nbsp;·&nbsp; {voc_trend_badge}</p>
    </div>
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <p class="text-xs text-gray-500 uppercase tracking-wide mb-1">High + Critical Tickets</p>
      <p class="text-4xl font-bold text-amber-500">{high_priority}</p>
      <p class="text-xs text-gray-500 mt-2">priority workload</p>
    </div>
  </section>

  <!-- EXECUTIVE SUMMARY -->
  <section class="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
    <h2 class="text-lg font-semibold text-gray-800 mb-3 flex items-center gap-2">
      <span class="w-1 h-6 bg-indigo-700 rounded-full inline-block"></span>
      Executive Summary
    </h2>
    <p class="text-gray-700 leading-relaxed">{result.get("executive_summary","")}</p>
    <div class="mt-4">
      <h3 class="text-sm font-semibold text-gray-600 mb-2 uppercase tracking-wide">Key Highlights</h3>
      <ul class="space-y-1.5">{highlights_html}</ul>
    </div>
  </section>

  <!-- VOLUME TREND + VOC TREND -->
  <section class="grid grid-cols-1 md:grid-cols-2 gap-4">
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <h3 class="text-sm font-semibold text-gray-700 mb-4">Weekly Volume Trend</h3>
      <canvas id="volumeChart"></canvas>
    </div>
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <h3 class="text-sm font-semibold text-gray-700 mb-4">Voice of Customer by Week</h3>
      <canvas id="vocTrendChart"></canvas>
    </div>
  </section>

  <!-- DISTRIBUTION CHARTS -->
  <section class="grid grid-cols-1 md:grid-cols-3 gap-4">
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <h3 class="text-sm font-semibold text-gray-700 mb-4">Priority Distribution</h3>
      <canvas id="priorityChart"></canvas>
    </div>
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <h3 class="text-sm font-semibold text-gray-700 mb-4">Customer Sentiment</h3>
      <canvas id="sentimentChart"></canvas>
    </div>
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <h3 class="text-sm font-semibold text-gray-700 mb-4">Top Product Categories</h3>
      <canvas id="productChart"></canvas>
    </div>
  </section>

  <!-- TOP CLUSTERS + TEAMS -->
  <section class="grid grid-cols-1 md:grid-cols-2 gap-4">
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <h3 class="text-sm font-semibold text-gray-700 mb-4">Top Ticket Clusters (Month)</h3>
      <canvas id="clusterChart"></canvas>
    </div>
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <h3 class="text-sm font-semibold text-gray-700 mb-4">Tickets by Owner Team</h3>
      <canvas id="teamChart"></canvas>
    </div>
  </section>

  <!-- RECURRING ISSUES -->
  <section class="bg-white rounded-xl shadow-sm border border-amber-100 p-6 overflow-x-auto">
    <h2 class="text-lg font-semibold text-gray-800 mb-4 flex items-center gap-2">
      <span class="w-1 h-6 bg-amber-500 rounded-full inline-block"></span>
      Recurring Issues (Multi-Week)
    </h2>
    <table class="w-full text-sm">
      <thead>
        <tr class="border-b border-gray-200 text-gray-500 text-xs uppercase tracking-wide">
          <th class="pb-3 text-left pr-4">Issue / Cluster</th>
          <th class="pb-3 text-center pr-4">Weeks Seen</th>
          <th class="pb-3 text-right pr-4">Ticket Count</th>
          <th class="pb-3 text-left">Interpretation</th>
        </tr>
      </thead>
      <tbody>{recurring_rows or '<tr><td colspan="4" class="py-4 text-center text-gray-500 text-sm">No recurring multi-week issues detected.</td></tr>'}</tbody>
    </table>
  </section>

  <!-- MANAGEMENT RISKS -->
  <section class="bg-white rounded-xl shadow-sm border border-red-100 p-6">
    <h2 class="text-lg font-semibold text-gray-800 mb-4 flex items-center gap-2">
      <span class="w-1 h-6 bg-red-500 rounded-full inline-block"></span>
      Top Management Risks
    </h2>
    <ul class="space-y-3">{risks_html or '<li class="text-sm text-gray-500">No risks reported.</li>'}</ul>
  </section>

  <!-- OPERATIONAL PERFORMANCE -->
  <section class="bg-white rounded-xl shadow-sm border border-emerald-100 p-6">
    <h2 class="text-lg font-semibold text-gray-800 mb-3 flex items-center gap-2">
      <span class="w-1 h-6 bg-emerald-500 rounded-full inline-block"></span>
      Operational Performance
    </h2>
    <p class="text-gray-700 leading-relaxed text-sm">{op.get("summary","")}</p>
    <div class="grid grid-cols-1 md:grid-cols-2 gap-6 mt-4">
      <div>
        <h3 class="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-2">Team Load</h3>
        <ul class="space-y-2">{team_obs_html or '<li class="text-sm text-gray-500">No observations.</li>'}</ul>
      </div>
      <div>
        <h3 class="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-2">Priority Mix</h3>
        <ul class="space-y-2">{pri_obs_html or '<li class="text-sm text-gray-500">No observations.</li>'}</ul>
      </div>
    </div>
  </section>

  <!-- RECOMMENDATIONS -->
  <section class="bg-white rounded-xl shadow-sm border border-gray-200 p-6 overflow-x-auto">
    <h2 class="text-lg font-semibold text-gray-800 mb-4 flex items-center gap-2">
      <span class="w-1 h-6 bg-blue-500 rounded-full inline-block"></span>
      Recommendations
    </h2>
    <table class="w-full text-sm">
      <thead>
        <tr class="border-b border-gray-200 text-gray-500 text-xs uppercase tracking-wide">
          <th class="pb-3 text-left pr-4">Recommendation</th>
          <th class="pb-3 text-left pr-4">Owner Team</th>
          <th class="pb-3 text-left pr-4">Priority</th>
          <th class="pb-3 text-left">Type</th>
        </tr>
      </thead>
      <tbody>{rec_rows or '<tr><td colspan="4" class="py-4 text-center text-gray-500 text-sm">No recommendations.</td></tr>'}</tbody>
    </table>
  </section>

  <!-- VOC SUMMARY -->
  <section class="bg-white rounded-xl shadow-sm border border-purple-100 p-6">
    <h2 class="text-lg font-semibold text-gray-800 mb-3 flex items-center gap-2">
      <span class="w-1 h-6 bg-purple-500 rounded-full inline-block"></span>
      Voice of Customer
    </h2>
    <p class="text-gray-700 leading-relaxed">{result.get("voice_of_customer_summary","")}</p>
  </section>

  <!-- NEXT MONTH ACTIONS -->
  <section class="bg-white rounded-xl shadow-sm border border-blue-100 p-6">
    <h2 class="text-lg font-semibold text-gray-800 mb-4 flex items-center gap-2">
      <span class="w-1 h-6 bg-blue-500 rounded-full inline-block"></span>
      Next Month Actions
    </h2>
    <ul class="space-y-3">{actions_html or '<li class="text-sm text-gray-500">No actions defined.</li>'}</ul>
  </section>

  <!-- CLOSING NOTE -->
  <section class="bg-slate-800 text-white rounded-xl p-6">
    <h2 class="text-base font-semibold mb-2 text-slate-300">Management Closing Note</h2>
    <p class="text-slate-200 leading-relaxed text-sm">{result.get("management_closing_note","")}</p>
  </section>

  <footer class="text-center text-xs text-gray-400 pb-8">
    Generated by AI Ticket Intelligence Pipeline · Monthly Performance Review · {label} · Confidential — For Executive Use Only
  </footer>

</main>

<script>
const WEEK_LABELS = {_js(week_labels)};
const WEEK_VALUES = {_js(week_values)};

const VOC_WEEK_LABELS = {_js(voc_week_labels)};
const VOC_FRUSTRATED = {_js(voc_series["Frustrated"])};
const VOC_NEGATIVE = {_js(voc_series["Negative"])};
const VOC_NEUTRAL = {_js(voc_series["Neutral"])};
const VOC_POSITIVE = {_js(voc_series["Positive"])};
const VOC_UNKNOWN = {_js(voc_series["Unknown"])};

const PRIORITY_LABELS = {_js(priority_labels)};
const PRIORITY_VALUES = {_js(priority_values)};
const PRIORITY_COLORS = {_js(priority_colors)};

const SENTIMENT_LABELS = {_js(sentiment_labels)};
const SENTIMENT_VALUES = {_js(sentiment_values)};
const SENTIMENT_COLORS = {_js(sentiment_colors)};

const CLUSTER_LABELS = {_js(cluster_labels)};
const CLUSTER_VALUES = {_js(cluster_values)};

const PRODUCT_LABELS = {_js(product_labels)};
const PRODUCT_VALUES = {_js(product_values)};

const TEAM_LABELS = {_js(team_labels)};
const TEAM_VALUES = {_js(team_values)};

// Volume trend (line)
new Chart(document.getElementById('volumeChart'), {{
  type: 'line',
  data: {{
    labels: WEEK_LABELS,
    datasets: [{{
      label: 'Tickets',
      data: WEEK_VALUES,
      borderColor: '#4f46e5',
      backgroundColor: 'rgba(99,102,241,0.15)',
      tension: 0.3,
      fill: true,
      pointBackgroundColor: '#4f46e5',
      pointRadius: 5
    }}]
  }},
  options: {{
    plugins: {{ legend: {{ display: false }} }},
    scales: {{ y: {{ beginAtZero: true, grid: {{ color: '#f1f5f9' }} }} }}
  }}
}});

// VoC trend (stacked bar)
new Chart(document.getElementById('vocTrendChart'), {{
  type: 'bar',
  data: {{
    labels: VOC_WEEK_LABELS,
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
    scales: {{
      x: {{ stacked: true }},
      y: {{ stacked: true, beginAtZero: true, grid: {{ color: '#f1f5f9' }} }}
    }}
  }}
}});

// Priority doughnut
new Chart(document.getElementById('priorityChart'), {{
  type: 'doughnut',
  data: {{ labels: PRIORITY_LABELS, datasets: [{{ data: PRIORITY_VALUES, backgroundColor: PRIORITY_COLORS, borderWidth: 2, borderColor: '#fff' }}] }},
  options: {{ plugins: {{ legend: {{ position: 'bottom', labels: {{ font: {{ size: 11 }} }} }} }}, cutout: '62%' }}
}});

// Sentiment doughnut
new Chart(document.getElementById('sentimentChart'), {{
  type: 'doughnut',
  data: {{ labels: SENTIMENT_LABELS, datasets: [{{ data: SENTIMENT_VALUES, backgroundColor: SENTIMENT_COLORS, borderWidth: 2, borderColor: '#fff' }}] }},
  options: {{ plugins: {{ legend: {{ position: 'bottom', labels: {{ font: {{ size: 11 }} }} }} }}, cutout: '62%' }}
}});

// Product bar
new Chart(document.getElementById('productChart'), {{
  type: 'bar',
  data: {{ labels: PRODUCT_LABELS, datasets: [{{ data: PRODUCT_VALUES, backgroundColor: '#6366f1', borderRadius: 4 }}] }},
  options: {{ indexAxis: 'y', plugins: {{ legend: {{ display: false }} }}, scales: {{ x: {{ grid: {{ display: false }} }}, y: {{ ticks: {{ font: {{ size: 10 }} }} }} }} }}
}});

// Cluster bar
new Chart(document.getElementById('clusterChart'), {{
  type: 'bar',
  data: {{ labels: CLUSTER_LABELS, datasets: [{{ data: CLUSTER_VALUES, backgroundColor: '#0ea5e9', borderRadius: 4 }}] }},
  options: {{ indexAxis: 'y', plugins: {{ legend: {{ display: false }} }}, scales: {{ x: {{ grid: {{ color: '#f1f5f9' }} }}, y: {{ ticks: {{ font: {{ size: 10 }} }} }} }} }}
}});

// Team bar
new Chart(document.getElementById('teamChart'), {{
  type: 'bar',
  data: {{ labels: TEAM_LABELS, datasets: [{{ data: TEAM_VALUES, backgroundColor: '#10b981', borderRadius: 4 }}] }},
  options: {{ indexAxis: 'y', plugins: {{ legend: {{ display: false }} }}, scales: {{ x: {{ grid: {{ color: '#f1f5f9' }} }}, y: {{ ticks: {{ font: {{ size: 10 }} }} }} }} }}
}});
</script>

</body>
</html>"""
    return html


# ── entry ─────────────────────────────────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate monthly C-level HTML dashboard from monthly_performance_report outputs."
    )
    parser.add_argument("--year", type=int, default=None)
    parser.add_argument("--month", type=int, default=None)
    parser.add_argument("--month-suffix", type=str, default=None)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.month_suffix:
        year, month = parse_month_suffix(args.month_suffix)
    else:
        suffix = get_month_suffix(args.year, args.month)
        year, month = parse_month_suffix(suffix)
    month_suffix = get_month_suffix(year, month)
    print(f"Building monthly C-level HTML for {month_suffix}")

    report_path = Path("outputs") / f"monthly_performance_report_{month_suffix}.json"
    aggregates_path = Path("outputs") / f"monthly_aggregates_{month_suffix}.json"

    result = _read_json(report_path)
    aggregates = _read_json(aggregates_path)

    html = build_html(result, aggregates)
    out_path = build_output_path("monthly_clevel_report", month_suffix, "html")
    out_path.write_text(html, encoding="utf-8")
    print(f"Monthly C-Level report saved: {out_path}")


if __name__ == "__main__":
    main()
