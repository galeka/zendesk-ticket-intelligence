"""
Country Analysis Report Generator

Aggregates support tickets per country and produces:
  1. CSV summary  : country_analysis_<suffix>.csv
  2. Markdown     : country_analysis_<suffix>.md
  3. JSON (AI)    : country_analysis_<suffix>.json

Country is extracted from the `tags` column (primary) and the ticket
`subject` prefix (fallback) — e.g. tag "indonesia" or subject prefix
"[Cozmo MX - AAI]" maps to Mexico.

Usage (standalone):
    python -m src.ai.country_analysis

Usually called automatically as a step in run_weekly_pipeline.py.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd
from dotenv import dotenv_values
from openai import OpenAI

from src.utils.pipeline_io import (
    build_output_path,
    filter_by_date_range,
    format_date_range_label,
    get_date_range_from_env,
    get_suffix_from_env,
    resolve_input_path,
)


MODEL_NAME = "gpt-4.1-mini"
MAX_COUNTRIES_FOR_AI = 15


# ── country detection ────────────────────────────────────────────────────────

# Canonical country names used everywhere downstream.
KNOWN_COUNTRY_TAGS: Dict[str, str] = {
    # SEA
    "indonesia": "Indonesia",
    "malaysia": "Malaysia",
    "singapore": "Singapore",
    "vietnam": "Vietnam",
    "thailand": "Thailand",
    "philippines": "Philippines",
    "myanmar": "Myanmar",
    "cambodia": "Cambodia",
    "laos": "Laos",
    "brunei": "Brunei",
    "timor_leste": "Timor-Leste",
    # South Asia
    "india": "India",
    "pakistan": "Pakistan",
    "bangladesh": "Bangladesh",
    "sri_lanka": "Sri Lanka",
    "nepal": "Nepal",
    # East Asia
    "china": "China",
    "hong_kong": "Hong Kong",
    "hongkong": "Hong Kong",
    "taiwan": "Taiwan",
    "japan": "Japan",
    "korea": "South Korea",
    "south_korea": "South Korea",
    # LATAM
    "mexico": "Mexico",
    "colombia": "Colombia",
    "brazil": "Brazil",
    "argentina": "Argentina",
    "chile": "Chile",
    "peru": "Peru",
    "ecuador": "Ecuador",
    "uruguay": "Uruguay",
    # MEA
    "nigeria": "Nigeria",
    "kenya": "Kenya",
    "egypt": "Egypt",
    "south_africa": "South Africa",
    "saudi_arabia": "Saudi Arabia",
    "uae": "United Arab Emirates",
    "turkey": "Turkey",
    # NA / EU / Oceania
    "usa": "United States",
    "us": "United States",
    "united_states": "United States",
    "uk": "United Kingdom",
    "united_kingdom": "United Kingdom",
    "germany": "Germany",
    "france": "France",
    "spain": "Spain",
    "italy": "Italy",
    "netherlands": "Netherlands",
    "russia": "Russia",
    "australia": "Australia",
    "new_zealand": "New Zealand",
}

# Subject prefix country codes, e.g. "[Cozmo MX - AAI]"
SUBJECT_COUNTRY_CODES: Dict[str, str] = {
    "ID": "Indonesia",
    "MY": "Malaysia",
    "SG": "Singapore",
    "VN": "Vietnam",
    "TH": "Thailand",
    "PH": "Philippines",
    "MX": "Mexico",
    "CO": "Colombia",
    "BR": "Brazil",
    "AR": "Argentina",
    "CL": "Chile",
    "PE": "Peru",
    "IN": "India",
    "PK": "Pakistan",
    "BD": "Bangladesh",
    "CN": "China",
    "HK": "Hong Kong",
    "TW": "Taiwan",
    "JP": "Japan",
    "KR": "South Korea",
    "NG": "Nigeria",
    "KE": "Kenya",
    "EG": "Egypt",
    "ZA": "South Africa",
    "AE": "United Arab Emirates",
    "SA": "Saudi Arabia",
    "TR": "Turkey",
    "US": "United States",
    "GB": "United Kingdom",
    "UK": "United Kingdom",
    "AU": "Australia",
    "NZ": "New Zealand",
    "DE": "Germany",
    "FR": "France",
    "ES": "Spain",
    "IT": "Italy",
}

SUBJECT_PREFIX_RE = re.compile(r"\[([^\]]+)\]")


def detect_country_from_tags(tags: object) -> Optional[str]:
    if not isinstance(tags, str) or not tags.strip():
        return None
    parts = [p.strip().lower().replace(" ", "_") for p in tags.split(",")]
    for p in parts:
        if p in KNOWN_COUNTRY_TAGS:
            return KNOWN_COUNTRY_TAGS[p]
    return None


def detect_country_from_subject(subject: object) -> Optional[str]:
    if not isinstance(subject, str) or not subject.strip():
        return None
    match = SUBJECT_PREFIX_RE.search(subject)
    if not match:
        return None
    prefix = match.group(1)
    # Look for a 2-letter code surrounded by spaces, dashes, or word boundaries.
    for token in re.split(r"[\s\-_/]+", prefix):
        token_clean = token.strip().upper()
        if token_clean in SUBJECT_COUNTRY_CODES:
            return SUBJECT_COUNTRY_CODES[token_clean]
    return None


def attach_country(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    tag_country = df.get("tags", "").apply(detect_country_from_tags)
    subject_country = df.get("subject", "").apply(detect_country_from_subject)
    df["country"] = tag_country.fillna(subject_country).fillna("Unknown")
    return df


# ── data loading ─────────────────────────────────────────────────────────────

def load_client() -> OpenAI:
    env_path = Path(__file__).resolve().parents[2] / ".env"
    values = dotenv_values(env_path)
    api_key = values.get("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("OPENAI_API_KEY belum diisi di file .env")
    return OpenAI(api_key=api_key)


def load_dataset(suffix: str) -> pd.DataFrame:
    """Prefer ticket_clusters (richer data), fall back to analyzed_tickets."""
    try:
        path = resolve_input_path("ticket_clusters", suffix, "csv")
    except FileNotFoundError:
        path = resolve_input_path("analyzed_tickets", suffix, "csv")

    df = pd.read_csv(path, low_memory=False)
    if df.empty:
        raise ValueError(f"File input kosong: {path}")

    for col, default in [
        ("product_category", "Others"),
        ("service_category", "Technical Support"),
        ("cluster_name", "Unclassified"),
        ("priority_level", "Medium"),
        ("suggested_owner_team", "Unknown"),
        ("voc_sentiment", "Neutral"),
        ("root_cause", ""),
        ("summary", ""),
        ("subject", ""),
        ("tags", ""),
    ]:
        if col not in df.columns:
            df[col] = default
        df[col] = df[col].fillna(default).astype(str).str.strip()

    # ── Date range filter ────────────────────────────────────────────────────
    start_date, end_date = get_date_range_from_env()
    df = filter_by_date_range(df, start_date=start_date, end_date=end_date)

    if df.empty:
        raise ValueError(
            f"Tidak ada tiket dalam periode {format_date_range_label(start_date, end_date)}. "
            "Cek --start-date / --end-date."
        )

    # Parse created_at into a YYYY-MM bucket for temporal breakdowns.
    if "created_at" in df.columns:
        parsed = pd.to_datetime(df["created_at"], errors="coerce", utc=True)
        df["created_month"] = parsed.dt.strftime("%Y-%m").fillna("Unknown")
    else:
        df["created_month"] = "Unknown"

    return attach_country(df)


# ── aggregation ──────────────────────────────────────────────────────────────

def _top_n_dict(series: pd.Series, n: int = 5) -> Dict[str, int]:
    return (
        series.replace("", pd.NA)
        .dropna()
        .value_counts()
        .head(n)
        .astype(int)
        .to_dict()
    )


def build_country_summary(df: pd.DataFrame) -> pd.DataFrame:
    """One row per country with key metrics."""
    rows: List[Dict] = []

    for country, group in df.groupby("country", sort=False):
        priorities = group["priority_level"].value_counts().to_dict()
        sentiments = group["voc_sentiment"].value_counts().to_dict()

        # Dominant month + WoW-style growth: last vs previous month
        month_counts = (
            group["created_month"]
            .replace("Unknown", pd.NA)
            .dropna()
            .value_counts()
            .sort_index()
        )
        if len(month_counts) >= 2:
            last_month = month_counts.index[-1]
            prev_month = month_counts.index[-2]
            mom_delta = int(month_counts.iloc[-1] - month_counts.iloc[-2])
        else:
            last_month = month_counts.index[-1] if len(month_counts) else ""
            prev_month = ""
            mom_delta = 0

        rows.append(
            {
                "country": country,
                "ticket_count": int(len(group)),
                "urgent_count": int(priorities.get("Urgent", 0)),
                "high_count": int(priorities.get("High", 0)),
                "medium_count": int(priorities.get("Medium", 0)),
                "low_count": int(priorities.get("Low", 0)),
                "frustrated_count": int(sentiments.get("Frustrated", 0)),
                "negative_count": int(sentiments.get("Negative", 0)),
                "neutral_count": int(sentiments.get("Neutral", 0)),
                "positive_count": int(sentiments.get("Positive", 0)),
                "top_product_category": _first_or_blank(group["product_category"]),
                "top_service_category": _first_or_blank(group["service_category"]),
                "top_cluster": _first_or_blank(group["cluster_name"]),
                "top_owner_team": _first_or_blank(group["suggested_owner_team"]),
                "top_root_cause": _first_or_blank(group["root_cause"]),
                "first_month": month_counts.index[0] if len(month_counts) else "",
                "last_month": last_month,
                "last_month_count": int(month_counts.iloc[-1]) if len(month_counts) else 0,
                "prev_month": prev_month,
                "prev_month_count": int(month_counts.iloc[-2]) if len(month_counts) >= 2 else 0,
                "month_over_month_delta": mom_delta,
            }
        )

    out = pd.DataFrame(rows).sort_values("ticket_count", ascending=False).reset_index(drop=True)
    return out


def build_monthly_breakdown(df: pd.DataFrame) -> pd.DataFrame:
    """Long-format breakdown: country × month → ticket_count."""
    work = df[df["created_month"] != "Unknown"].copy()
    if work.empty:
        return pd.DataFrame(columns=["country", "month", "ticket_count"])

    grouped = (
        work.groupby(["country", "created_month"])
        .size()
        .reset_index(name="ticket_count")
        .rename(columns={"created_month": "month"})
        .sort_values(["country", "month"])
        .reset_index(drop=True)
    )
    return grouped


def build_product_category_breakdown(df: pd.DataFrame) -> pd.DataFrame:
    """Long-format breakdown: country × product × service_category → ticket_count."""
    grouped = (
        df.groupby(["country", "product_category", "service_category"])
        .size()
        .reset_index(name="ticket_count")
        .sort_values(["country", "ticket_count"], ascending=[True, False])
        .reset_index(drop=True)
    )
    return grouped


def _first_or_blank(series: pd.Series) -> str:
    s = series.replace("", pd.NA).dropna()
    if s.empty:
        return ""
    return str(s.value_counts().index[0])


def build_country_payload(df: pd.DataFrame, max_countries: int = MAX_COUNTRIES_FOR_AI) -> List[Dict]:
    """Per-country structured payload for the AI prompt (top-N countries only)."""
    payload: List[Dict] = []

    counts = df["country"].value_counts().head(max_countries)
    for country in counts.index:
        group = df[df["country"] == country]

        sample_summaries = (
            group["summary"]
            .replace("", pd.NA)
            .dropna()
            .head(5)
            .tolist()
        )

        # Monthly trend (last up to 6 months observed for this country)
        monthly = (
            group["created_month"]
            .replace("Unknown", pd.NA)
            .dropna()
            .value_counts()
            .sort_index()
        )
        monthly_trend = [
            {"month": str(m), "ticket_count": int(c)} for m, c in monthly.tail(6).items()
        ]

        # Top product × service-category combinations (top 8)
        ps = (
            group.groupby(["product_category", "service_category"])
            .size()
            .reset_index(name="ticket_count")
            .sort_values("ticket_count", ascending=False)
            .head(8)
        )
        product_service_breakdown = [
            {
                "product_category": row["product_category"],
                "service_category": row["service_category"],
                "ticket_count": int(row["ticket_count"]),
            }
            for _, row in ps.iterrows()
        ]

        payload.append(
            {
                "country": country,
                "ticket_count": int(len(group)),
                "priority_distribution": group["priority_level"].value_counts().to_dict(),
                "sentiment_distribution": group["voc_sentiment"].value_counts().to_dict(),
                "top_product_categories": _top_n_dict(group["product_category"], 5),
                "top_service_categories": _top_n_dict(group["service_category"], 5),
                "top_clusters": _top_n_dict(group["cluster_name"], 5),
                "top_owner_teams": _top_n_dict(group["suggested_owner_team"], 5),
                "top_root_causes": _top_n_dict(group["root_cause"], 5),
                "monthly_trend": monthly_trend,
                "product_service_breakdown": product_service_breakdown,
                "sample_summaries": sample_summaries,
            }
        )

    return payload


# ── AI prompt ────────────────────────────────────────────────────────────────

def build_prompt(total_tickets: int, country_payload: List[Dict]) -> str:
    payload_json = json.dumps(country_payload, ensure_ascii=False, indent=2)

    return f"""
You are a senior Support Operations and Regional Service Management analyst.

You are given support ticket analytics aggregated PER COUNTRY for management review.

Your job:
1. Compare ticket patterns across countries (volume, priority mix, sentiment).
2. Identify country-specific issue themes — what is each country struggling with?
3. Highlight country-level operational risks and customer trust risks.
4. Recommend region/country-specific actions (not generic global actions).
5. Suggest the most appropriate owner team per recommendation.
6. Prioritize findings for leadership.

Important rules:
- Treat each country as its own micro-market with distinct support patterns.
- Look for outlier countries (unusually high frustration, unusual cluster mix,
  unusual product/service category).
- Use the monthly_trend per country to identify whether ticket volume is
  growing, declining, or stable; call out month-over-month spikes explicitly.
- Use product_service_breakdown to identify which (product, service category)
  pair is driving the load in each country.
- Mention country names explicitly in observations and recommendations.
- Distinguish localization gaps, regional product gaps, regional process gaps,
  and regional operations capacity gaps.
- Priority must be one of: Low, Medium, High, Critical.
- Provide at most 12 country-specific findings.

Dataset context:
- Total tickets analyzed: {total_tickets}
- Countries provided: {len(country_payload)}

Per-country aggregated data:
{payload_json}

Return ONLY valid JSON using this schema:
{{
  "executive_summary": {{
    "overall_observation": "string",
    "highest_volume_country": "string",
    "highest_risk_country": "string",
    "top_regional_risks": ["string"],
    "top_regional_opportunities": ["string"]
  }},
  "country_findings": [
    {{
      "country": "string",
      "ticket_count": 0,
      "headline": "string",
      "dominant_themes": ["string"],
      "voc_signal": "string",
      "trend_signal": "string",
      "primary_product_driver": "string",
      "business_impact": "string",
      "recommended_action": "string",
      "owner_team": "string",
      "priority": "Low | Medium | High | Critical"
    }}
  ]
}}
""".strip()


def call_ai(client: OpenAI, prompt: str) -> Dict:
    response = client.chat.completions.create(
        model=MODEL_NAME,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {
                "role": "system",
                "content": "You produce executive-ready country-level support operations analysis in strict JSON.",
            },
            {"role": "user", "content": prompt},
        ],
    )
    return json.loads(response.choices[0].message.content)


# ── output builders ──────────────────────────────────────────────────────────

def build_findings_dataframe(country_findings: List[Dict]) -> pd.DataFrame:
    rows = []
    for item in country_findings:
        rows.append(
            {
                "country": item.get("country", ""),
                "ticket_count": item.get("ticket_count", 0),
                "headline": item.get("headline", ""),
                "dominant_themes": "; ".join(item.get("dominant_themes", [])),
                "voc_signal": item.get("voc_signal", ""),
                "trend_signal": item.get("trend_signal", ""),
                "primary_product_driver": item.get("primary_product_driver", ""),
                "business_impact": item.get("business_impact", ""),
                "recommended_action": item.get("recommended_action", ""),
                "owner_team": item.get("owner_team", ""),
                "priority": item.get("priority", ""),
            }
        )
    return pd.DataFrame(rows)


def build_markdown_report(
    suffix: str,
    total_tickets: int,
    country_summary_df: pd.DataFrame,
    executive_summary: Dict,
    country_findings: List[Dict],
    monthly_breakdown_df: Optional[pd.DataFrame] = None,
    product_category_breakdown_df: Optional[pd.DataFrame] = None,
    period_label: str = "All time",
) -> str:
    lines: List[str] = []

    lines.append("# Country Analysis Report")
    lines.append("")
    lines.append(f"**Pipeline Suffix:** {suffix}")
    lines.append("")
    lines.append(f"**Periode:** {period_label}")
    lines.append("")
    lines.append(f"Total tickets analyzed: **{total_tickets}**")
    lines.append("")
    lines.append(f"Countries detected: **{len(country_summary_df)}**")
    lines.append("")

    lines.append("## Executive Summary")
    lines.append("")
    lines.append(executive_summary.get("overall_observation", ""))
    lines.append("")
    lines.append(f"- **Highest volume country:** {executive_summary.get('highest_volume_country', '')}")
    lines.append(f"- **Highest risk country:** {executive_summary.get('highest_risk_country', '')}")
    lines.append("")

    lines.append("### Top Regional Risks")
    lines.append("")
    for risk in executive_summary.get("top_regional_risks", [])[:5]:
        lines.append(f"- {risk}")
    lines.append("")

    lines.append("### Top Regional Opportunities")
    lines.append("")
    for opp in executive_summary.get("top_regional_opportunities", [])[:5]:
        lines.append(f"- {opp}")
    lines.append("")

    lines.append("## Country Volume Snapshot")
    lines.append("")
    lines.append("| Country | Tickets | Urgent | High | Frustrated | Negative | MoM Δ | Top Cluster |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |")
    for _, row in country_summary_df.head(20).iterrows():
        mom = int(row.get("month_over_month_delta", 0) or 0)
        mom_str = f"{'+' if mom > 0 else ''}{mom}"
        lines.append(
            f"| {row['country']} | {row['ticket_count']} | {row['urgent_count']} | "
            f"{row['high_count']} | {row['frustrated_count']} | {row['negative_count']} | "
            f"{mom_str} | {row['top_cluster']} |"
        )
    lines.append("")

    # Monthly breakdown pivot (country × month)
    if monthly_breakdown_df is not None and not monthly_breakdown_df.empty:
        lines.append("## Monthly Ticket Volume by Country")
        lines.append("")
        pivot = monthly_breakdown_df.pivot_table(
            index="country", columns="month", values="ticket_count", fill_value=0, aggfunc="sum"
        )
        # Order countries by total volume desc
        pivot = pivot.loc[pivot.sum(axis=1).sort_values(ascending=False).index]
        months = list(pivot.columns)
        header = "| Country | " + " | ".join(months) + " | Total |"
        sep = "| --- | " + " | ".join(["---:"] * len(months)) + " | ---: |"
        lines.append(header)
        lines.append(sep)
        for country in pivot.index:
            row_vals = [int(pivot.loc[country, m]) for m in months]
            total = sum(row_vals)
            cells = " | ".join(str(v) for v in row_vals)
            lines.append(f"| {country} | {cells} | {total} |")
        lines.append("")

    # Product × Service category breakdown per country (top combos shown)
    if product_category_breakdown_df is not None and not product_category_breakdown_df.empty:
        lines.append("## Top Product × Service-Category Combinations per Country")
        lines.append("")
        for country, group in product_category_breakdown_df.groupby("country", sort=False):
            top = group.sort_values("ticket_count", ascending=False).head(8)
            if top.empty:
                continue
            lines.append(f"### {country}")
            lines.append("")
            lines.append("| Product | Service Category | Tickets |")
            lines.append("| --- | --- | ---: |")
            for _, r in top.iterrows():
                lines.append(
                    f"| {r['product_category']} | {r['service_category']} | {int(r['ticket_count'])} |"
                )
            lines.append("")

    lines.append("## Country Findings")
    lines.append("")
    for idx, finding in enumerate(country_findings, start=1):
        lines.append(f"### {idx}. {finding.get('country', 'Unknown')} — {finding.get('headline', '')}")
        lines.append("")
        lines.append(f"**Ticket Count:** {finding.get('ticket_count', 0)}")
        lines.append("")
        themes = finding.get("dominant_themes", [])
        lines.append(f"**Dominant Themes:** {', '.join(themes) if themes else '-'}")
        lines.append("")
        lines.append(f"**Trend Signal:** {finding.get('trend_signal', '')}")
        lines.append("")
        lines.append(f"**Primary Product Driver:** {finding.get('primary_product_driver', '')}")
        lines.append("")
        lines.append(f"**Voice of Customer Signal:** {finding.get('voc_signal', '')}")
        lines.append("")
        lines.append(f"**Business Impact:** {finding.get('business_impact', '')}")
        lines.append("")
        lines.append(f"**Recommended Action:** {finding.get('recommended_action', '')}")
        lines.append("")
        lines.append(f"**Owner Team:** {finding.get('owner_team', '')}")
        lines.append("")
        lines.append(f"**Priority:** {finding.get('priority', '')}")
        lines.append("")

    return "\n".join(lines)


def save_outputs(
    suffix: str,
    country_summary_df: pd.DataFrame,
    findings_df: pd.DataFrame,
    monthly_breakdown_df: pd.DataFrame,
    product_category_breakdown_df: pd.DataFrame,
    markdown_text: str,
    raw_result: Dict,
) -> None:
    summary_path = build_output_path("country_summary", suffix, "csv")
    findings_path = build_output_path("country_findings", suffix, "csv")
    monthly_path = build_output_path("country_monthly_breakdown", suffix, "csv")
    product_path = build_output_path("country_product_category", suffix, "csv")
    md_path = build_output_path("country_analysis", suffix, "md")
    json_path = build_output_path("country_analysis", suffix, "json")

    country_summary_df.to_csv(summary_path, index=False, encoding="utf-8-sig")
    findings_df.to_csv(findings_path, index=False, encoding="utf-8-sig")
    monthly_breakdown_df.to_csv(monthly_path, index=False, encoding="utf-8-sig")
    product_category_breakdown_df.to_csv(product_path, index=False, encoding="utf-8-sig")
    md_path.write_text(markdown_text, encoding="utf-8")
    json_path.write_text(json.dumps(raw_result, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Country summary CSV     : {summary_path}")
    print(f"Country findings CSV    : {findings_path}")
    print(f"Monthly breakdown CSV   : {monthly_path}")
    print(f"Product/category CSV    : {product_path}")
    print(f"Markdown report         : {md_path}")
    print(f"JSON report             : {json_path}")


# ── main ─────────────────────────────────────────────────────────────────────

def main() -> None:
    suffix = get_suffix_from_env()
    print("Pipeline suffix:", suffix)

    # Tampilkan periode filter jika aktif
    start_date, end_date = get_date_range_from_env()
    period_label = format_date_range_label(start_date, end_date)
    print(f"Periode laporan: {period_label}")

    print("Load dataset & detect country per ticket...")
    df = load_dataset(suffix)
    total_tickets = len(df)
    print(f"Total tickets (setelah filter): {total_tickets}")

    country_summary_df = build_country_summary(df)
    print(f"Countries detected: {len(country_summary_df)}")
    print(country_summary_df[["country", "ticket_count", "last_month", "month_over_month_delta"]].head(10).to_string(index=False))

    monthly_breakdown_df = build_monthly_breakdown(df)
    product_category_breakdown_df = build_product_category_breakdown(df)
    print(f"Monthly breakdown rows  : {len(monthly_breakdown_df)}")
    print(f"Product×category rows   : {len(product_category_breakdown_df)}")

    print("\nPrepare AI payload...")
    country_payload = build_country_payload(df, max_countries=MAX_COUNTRIES_FOR_AI)

    print("Call AI for per-country insights...")
    client = load_client()
    prompt = build_prompt(total_tickets=total_tickets, country_payload=country_payload)
    result = call_ai(client, prompt)

    executive_summary = result.get("executive_summary", {})
    country_findings = result.get("country_findings", [])

    if not country_findings:
        raise ValueError("AI tidak mengembalikan country_findings")

    findings_df = build_findings_dataframe(country_findings)
    markdown_text = build_markdown_report(
        suffix=suffix,
        total_tickets=total_tickets,
        country_summary_df=country_summary_df,
        executive_summary=executive_summary,
        country_findings=country_findings,
        monthly_breakdown_df=monthly_breakdown_df,
        product_category_breakdown_df=product_category_breakdown_df,
        period_label=period_label,
    )

    save_outputs(
        suffix=suffix,
        country_summary_df=country_summary_df,
        findings_df=findings_df,
        monthly_breakdown_df=monthly_breakdown_df,
        product_category_breakdown_df=product_category_breakdown_df,
        markdown_text=markdown_text,
        raw_result=result,
    )

    print("\nTop Country Findings Preview:")
    preview_cols = ["country", "ticket_count", "headline", "owner_team", "priority"]
    print(findings_df[preview_cols].head(10).to_string(index=False))


if __name__ == "__main__":
    main()
