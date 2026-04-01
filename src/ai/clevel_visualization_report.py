"""
C-Level Visualization Report Generator

Reads weekly_insight_report JSON + ticket_clusters CSV and produces
a self-contained HTML dashboard for executive/C-level consumption.

Usage (standalone):
    python -m src.ai.clevel_visualization_report

Or add to pipeline via run_weekly_pipeline.py as a step after
Weekly Insight Report.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd

from src.utils.pipeline_io import get_suffix_from_env, build_output_path, resolve_input_path


# ── helpers ──────────────────────────────────────────────────────────────────

def _safe_read_json(path: Path) -> Dict:
    if not path.exists():
        raise FileNotFoundError(f"File tidak ditemukan: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _safe_read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"File tidak ditemukan: {path}")
    return pd.read_csv(path)


def _parse_suffix_to_label(suffix: str) -> str:
    """'2026week13' → 'Week 13, 2026'"""
    try:
        year, week = suffix.split("week")
        return f"Week {int(week)}, {year}"
    except Exception:
        return suffix


def _prev_suffix(suffix: str) -> Optional[str]:
    """Return previous week suffix, or None on error."""
    try:
        year_str, week_str = suffix.split("week")
        year, week = int(year_str), int(week_str)
        if week == 1:
            return f"{year - 1}week52"
        return f"{year}week{week - 1}"
    except Exception:
        return None


# ── data loading ──────────────────────────────────────────────────────────────

def load_data(suffix: str) -> Dict:
    json_path = resolve_input_path("weekly_insight_report", suffix, "json")
    clusters_path = resolve_input_path("ticket_clusters", suffix, "csv")

    report = _safe_read_json(json_path)
    clusters_df = _safe_read_csv(clusters_path)

    total = len(clusters_df)

    priority_dist = (
        clusters_df["priority_level"]
        .fillna("Unknown")
        .value_counts()
        .to_dict()
    )

    sentiment_dist = (
        clusters_df["voc_sentiment"]
        .fillna("Unknown")
        .value_counts()
        .to_dict()
    )

    top_clusters = (
        clusters_df["cluster_name"]
        .fillna("Unknown")
        .value_counts()
        .head(12)
        .to_dict()
    )

    top_products = (
        clusters_df["product_category"]
        .fillna("Unknown")
        .value_counts()
        .head(6)
        .to_dict()
    )

    top_teams = (
        clusters_df["suggested_owner_team"]
        .fillna("Unknown")
        .value_counts()
        .head(8)
        .to_dict()
    )

    return {
        "suffix": suffix,
        "label": _parse_suffix_to_label(suffix),
        "total": total,
        "priority_dist": priority_dist,
        "sentiment_dist": sentiment_dist,
        "top_clusters": top_clusters,
        "top_products": top_products,
        "top_teams": top_teams,
        "report": report,
    }


def load_prev_data(suffix: str) -> Optional[Dict]:
    prev = _prev_suffix(suffix)
    if prev is None:
        return None
    try:
        return load_data(prev)
    except FileNotFoundError:
        return None


# ── chart helpers ─────────────────────────────────────────────────────────────

def _js_list(items: List) -> str:
    return json.dumps(items, ensure_ascii=False)


def _priority_color(label: str) -> str:
    colors = {
        "Critical": "#ef4444",
        "High": "#f97316",
        "Medium": "#eab308",
        "Low": "#22c55e",
    }
    return colors.get(label, "#94a3b8")


def _sentiment_color(label: str) -> str:
    colors = {
        "Frustrated": "#dc2626",
        "Negative": "#f97316",
        "Neutral": "#64748b",
        "Positive": "#16a34a",
        "Unknown": "#94a3b8",
    }
    return colors.get(label, "#94a3b8")


def _priority_badge(priority: str) -> str:
    color_map = {
        "Critical": "bg-red-100 text-red-800 border border-red-300",
        "High": "bg-orange-100 text-orange-800 border border-orange-300",
        "Medium": "bg-yellow-100 text-yellow-800 border border-yellow-300",
        "Low": "bg-green-100 text-green-800 border border-green-300",
    }
    cls = color_map.get(priority, "bg-gray-100 text-gray-700")
    return f'<span class="inline-block px-2 py-0.5 rounded text-xs font-semibold {cls}">{priority}</span>'


def _delta_badge(current: int, prev: int) -> str:
    delta = current - prev
    pct = round((delta / prev) * 100) if prev else 0
    arrow = "▲" if delta >= 0 else "▼"
    color = "text-red-500" if delta > 0 else "text-green-500"
    sign = "+" if delta >= 0 else ""
    return f'<span class="{color} text-sm font-medium">{arrow} {sign}{pct}% vs prev week</span>'


# ── HTML template ─────────────────────────────────────────────────────────────

def build_html(data: Dict, prev: Optional[Dict]) -> str:
    report = data["report"]
    suffix = data["suffix"]
    label = data["label"]
    total = data["total"]
    prev_total = prev["total"] if prev else None

    # --- sentiment numbers ---
    neg = data["sentiment_dist"].get("Negative", 0)
    frustrated = data["sentiment_dist"].get("Frustrated", 0)
    negative_total = neg + frustrated
    critical_count = sum(
        1
        for r in report.get("strategic_recommendations", [])
        + report.get("voice_of_customer_recommendations", [])
        if r.get("priority") == "Critical"
    )

    # --- chart data ---
    priority_labels = list(data["priority_dist"].keys())
    priority_values = list(data["priority_dist"].values())
    priority_colors = [_priority_color(l) for l in priority_labels]

    sentiment_labels = list(data["sentiment_dist"].keys())
    sentiment_values = list(data["sentiment_dist"].values())
    sentiment_colors = [_sentiment_color(l) for l in sentiment_labels]

    cluster_labels = list(data["top_clusters"].keys())
    cluster_values = list(data["top_clusters"].values())

    product_labels = list(data["top_products"].keys())
    product_values = list(data["top_products"].values())

    team_labels = list(data["top_teams"].keys())
    team_values = list(data["top_teams"].values())

    # --- WoW comparison ---
    wow_html = ""
    if prev:
        prev_neg = prev["sentiment_dist"].get("Negative", 0) + prev["sentiment_dist"].get("Frustrated", 0)
        rows = [
            ("Total Tickets", total, prev_total),
            ("Negative + Frustrated", negative_total, prev_neg),
        ]
        wow_rows = ""
        for name, cur, prv in rows:
            delta = cur - prv
            pct = round((delta / prv) * 100) if prv else 0
            arrow = "▲" if delta >= 0 else "▼"
            color = "text-red-500 font-semibold" if delta > 0 else "text-green-600 font-semibold"
            sign = "+" if delta >= 0 else ""
            wow_rows += f"""
            <tr class="border-b border-gray-100 hover:bg-gray-50">
              <td class="py-2 pr-6 text-gray-700">{name}</td>
              <td class="py-2 pr-4 text-right font-semibold">{cur}</td>
              <td class="py-2 pr-4 text-right text-gray-500">{prv}</td>
              <td class="py-2 text-right {color}">{arrow} {sign}{pct}%</td>
            </tr>"""
        wow_html = f"""
        <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
          <h3 class="text-base font-semibold text-gray-800 mb-4">Week-over-Week Comparison</h3>
          <table class="w-full text-sm">
            <thead>
              <tr class="border-b border-gray-200 text-gray-500 text-xs uppercase tracking-wide">
                <th class="pb-2 text-left">Metric</th>
                <th class="pb-2 text-right">This Week</th>
                <th class="pb-2 text-right">Last Week</th>
                <th class="pb-2 text-right">Change</th>
              </tr>
            </thead>
            <tbody>{wow_rows}</tbody>
          </table>
        </div>"""

    # --- risks list ---
    risks_html = "".join(
        f'<li class="flex gap-3 items-start"><span class="mt-1 flex-shrink-0 w-5 h-5 rounded-full bg-red-100 text-red-600 flex items-center justify-center text-xs font-bold">{i+1}</span><span class="text-gray-700 text-sm">{r}</span></li>'
        for i, r in enumerate(report.get("top_management_risks", []))
    )

    # --- recommendations table ---
    all_recs = [
        ("Strategic", r)
        for r in report.get("strategic_recommendations", [])
    ] + [
        ("VOC", r)
        for r in report.get("voice_of_customer_recommendations", [])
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
        <tr class="border-b border-gray-100 hover:bg-gray-50">
          <td class="py-3 pr-4 text-sm text-gray-800 leading-snug">{r.get("recommendation","")}</td>
          <td class="py-3 pr-4 text-sm text-gray-600 whitespace-nowrap">{r.get("owner_team","")}</td>
          <td class="py-3 pr-4 whitespace-nowrap">{badge}</td>
          <td class="py-3 whitespace-nowrap">{type_badge}</td>
        </tr>"""

    # --- next actions ---
    actions_html = "".join(
        f'<li class="flex gap-3 items-start text-sm text-gray-700"><span class="flex-shrink-0 mt-0.5 w-5 h-5 rounded border-2 border-blue-400 bg-blue-50"></span><span>{a}</span></li>'
        for a in report.get("next_week_actions", [])
    )

    # --- highlights ---
    highlights_html = "".join(
        f'<li class="flex gap-2 items-start text-sm text-gray-700"><span class="text-blue-500 flex-shrink-0 mt-0.5">•</span><span>{h}</span></li>'
        for h in report.get("key_highlights", [])
    )

    delta_html = _delta_badge(total, prev_total) if prev_total else ""

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
  <title>C-Level Insight Report — {label}</title>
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
      <p class="text-slate-400 text-sm uppercase tracking-widest font-medium mb-1">C-Level Support Intelligence</p>
      <h1 class="text-3xl font-bold">{report.get("report_title","Weekly Insight Report")}</h1>
      <p class="text-slate-300 mt-1 text-sm">Reporting Period: <span class="font-semibold text-white">{label}</span> &nbsp;|&nbsp; Generated: {__import__("datetime").date.today().isoformat()}</p>
    </div>
    <div class="text-right">
      <p class="text-slate-400 text-xs uppercase tracking-wide mb-1">Pipeline Suffix</p>
      <p class="font-mono font-semibold text-lg">{suffix}</p>
    </div>
  </div>
</header>

<main class="max-w-7xl mx-auto px-6 py-8 space-y-8">

  <!-- KPI CARDS -->
  <section class="grid grid-cols-2 md:grid-cols-4 gap-4">
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <p class="text-xs text-gray-500 uppercase tracking-wide mb-1">Total Tickets</p>
      <p class="text-4xl font-bold text-slate-800">{total}</p>
      <div class="mt-2">{delta_html}</div>
    </div>
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <p class="text-xs text-gray-500 uppercase tracking-wide mb-1">Critical Recommendations</p>
      <p class="text-4xl font-bold text-red-600">{critical_count}</p>
      <p class="text-xs text-gray-500 mt-2">Require immediate action</p>
    </div>
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <p class="text-xs text-gray-500 uppercase tracking-wide mb-1">Negative + Frustrated</p>
      <p class="text-4xl font-bold text-orange-500">{negative_total}</p>
      <p class="text-xs text-gray-500 mt-2">of {total} tickets ({round(negative_total/total*100) if total else 0}%)</p>
    </div>
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <p class="text-xs text-gray-500 uppercase tracking-wide mb-1">High Priority Tickets</p>
      <p class="text-4xl font-bold text-amber-500">{data["priority_dist"].get("High", 0)}</p>
      <p class="text-xs text-gray-500 mt-2">Needs follow-up this week</p>
    </div>
  </section>

  <!-- EXECUTIVE SUMMARY -->
  <section class="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
    <h2 class="text-lg font-semibold text-gray-800 mb-3 flex items-center gap-2">
      <span class="w-1 h-6 bg-slate-700 rounded-full inline-block"></span>
      Executive Summary
    </h2>
    <p class="text-gray-700 leading-relaxed">{report.get("executive_summary","")}</p>
    <div class="mt-4">
      <h3 class="text-sm font-semibold text-gray-600 mb-2 uppercase tracking-wide">Key Highlights</h3>
      <ul class="space-y-1.5">{highlights_html}</ul>
    </div>
  </section>

  <!-- CHARTS ROW 1 -->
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

  <!-- CHART ROW 2: Top Clusters + Owner Teams -->
  <section class="grid grid-cols-1 md:grid-cols-2 gap-4">
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <h3 class="text-sm font-semibold text-gray-700 mb-4">Top Ticket Clusters</h3>
      <canvas id="clusterChart"></canvas>
    </div>
    <div class="bg-white rounded-xl shadow-sm border border-gray-200 p-5">
      <h3 class="text-sm font-semibold text-gray-700 mb-4">Tickets by Owner Team</h3>
      <canvas id="teamChart"></canvas>
    </div>
  </section>

  <!-- WoW COMPARISON -->
  {wow_html}

  <!-- MANAGEMENT RISKS -->
  <section class="bg-white rounded-xl shadow-sm border border-red-100 p-6">
    <h2 class="text-lg font-semibold text-gray-800 mb-4 flex items-center gap-2">
      <span class="w-1 h-6 bg-red-500 rounded-full inline-block"></span>
      Top Management Risks
    </h2>
    <ul class="space-y-3">{risks_html}</ul>
  </section>

  <!-- RECOMMENDATIONS TABLE -->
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
      <tbody>{rec_rows}</tbody>
    </table>
  </section>

  <!-- VOC SUMMARY -->
  <section class="bg-white rounded-xl shadow-sm border border-purple-100 p-6">
    <h2 class="text-lg font-semibold text-gray-800 mb-3 flex items-center gap-2">
      <span class="w-1 h-6 bg-purple-500 rounded-full inline-block"></span>
      Voice of Customer
    </h2>
    <p class="text-gray-700 leading-relaxed">{report.get("voice_of_customer_summary","")}</p>
  </section>

  <!-- NEXT WEEK ACTIONS -->
  <section class="bg-white rounded-xl shadow-sm border border-blue-100 p-6">
    <h2 class="text-lg font-semibold text-gray-800 mb-4 flex items-center gap-2">
      <span class="w-1 h-6 bg-blue-500 rounded-full inline-block"></span>
      Next Week Actions
    </h2>
    <ul class="space-y-3">{actions_html}</ul>
  </section>

  <!-- CLOSING NOTE -->
  <section class="bg-slate-800 text-white rounded-xl p-6">
    <h2 class="text-base font-semibold mb-2 text-slate-300">Management Closing Note</h2>
    <p class="text-slate-200 leading-relaxed text-sm">{report.get("management_closing_note","")}</p>
  </section>

  <footer class="text-center text-xs text-gray-400 pb-8">
    Generated by AI Ticket Intelligence Pipeline &nbsp;|&nbsp; {label} &nbsp;|&nbsp; Confidential — For Executive Use Only
  </footer>

</main>

<script>
const PRIORITY_LABELS = {_js_list(priority_labels)};
const PRIORITY_VALUES = {_js_list(priority_values)};
const PRIORITY_COLORS = {_js_list(priority_colors)};

const SENTIMENT_LABELS = {_js_list(sentiment_labels)};
const SENTIMENT_VALUES = {_js_list(sentiment_values)};
const SENTIMENT_COLORS = {_js_list(sentiment_colors)};

const CLUSTER_LABELS = {_js_list(cluster_labels)};
const CLUSTER_VALUES = {_js_list(cluster_values)};

const PRODUCT_LABELS = {_js_list(product_labels)};
const PRODUCT_VALUES = {_js_list(product_values)};

const TEAM_LABELS = {_js_list(team_labels)};
const TEAM_VALUES = {_js_list(team_values)};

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
  data: {{
    labels: PRODUCT_LABELS,
    datasets: [{{ data: PRODUCT_VALUES, backgroundColor: '#6366f1', borderRadius: 4, borderSkipped: false }}]
  }},
  options: {{
    indexAxis: 'y',
    plugins: {{ legend: {{ display: false }} }},
    scales: {{ x: {{ grid: {{ display: false }} }}, y: {{ ticks: {{ font: {{ size: 10 }} }} }} }}
  }}
}});

// Clusters horizontal bar
new Chart(document.getElementById('clusterChart'), {{
  type: 'bar',
  data: {{
    labels: CLUSTER_LABELS,
    datasets: [{{ data: CLUSTER_VALUES, backgroundColor: '#0ea5e9', borderRadius: 4, borderSkipped: false }}]
  }},
  options: {{
    indexAxis: 'y',
    plugins: {{ legend: {{ display: false }} }},
    scales: {{ x: {{ grid: {{ color: '#f1f5f9' }} }}, y: {{ ticks: {{ font: {{ size: 10 }} }} }} }}
  }}
}});

// Teams horizontal bar
new Chart(document.getElementById('teamChart'), {{
  type: 'bar',
  data: {{
    labels: TEAM_LABELS,
    datasets: [{{ data: TEAM_VALUES, backgroundColor: '#10b981', borderRadius: 4, borderSkipped: false }}]
  }},
  options: {{
    indexAxis: 'y',
    plugins: {{ legend: {{ display: false }} }},
    scales: {{ x: {{ grid: {{ color: '#f1f5f9' }} }}, y: {{ ticks: {{ font: {{ size: 10 }} }} }} }}
  }}
}});
</script>

</body>
</html>"""

    return html


# ── main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    suffix = get_suffix_from_env()
    print("Pipeline suffix:", suffix)

    print("Loading data...")
    data = load_data(suffix)
    prev = load_prev_data(suffix)
    if prev:
        print(f"Previous week data found: {prev['suffix']}")
    else:
        print("No previous week data — WoW comparison skipped.")

    print("Building HTML visualization...")
    html = build_html(data, prev)

    out_path = build_output_path("clevel_report", suffix, "html")
    out_path.write_text(html, encoding="utf-8")
    print(f"C-Level report saved: {out_path}")


if __name__ == "__main__":
    main()
