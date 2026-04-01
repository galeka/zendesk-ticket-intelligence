from pathlib import Path
import json
from typing import Dict, List

import pandas as pd
from dotenv import dotenv_values
from openai import OpenAI

from src.utils.pipeline_io import get_suffix_from_env, build_output_path, resolve_input_path


MODEL_NAME = "gpt-4.1-mini"


def load_client() -> OpenAI:
    env_path = Path(__file__).resolve().parents[2] / ".env"
    values = dotenv_values(env_path)

    api_key = values.get("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("OPENAI_API_KEY belum diisi di file .env")

    return OpenAI(api_key=api_key)


def safe_read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"File tidak ditemukan: {path}")
    return pd.read_csv(path)


def safe_read_text(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8")


def make_count_summary(series: pd.Series, label_name: str, top_n: int) -> List[Dict]:
    summary = (
        series.fillna("Unknown")
        .astype(str)
        .str.strip()
        .replace("", "Unknown")
        .value_counts()
        .head(top_n)
        .reset_index()
    )
    summary.columns = [label_name, "count"]
    return summary.to_dict(orient="records")


def infer_voc_sentiment(text: str) -> str:
    text = str(text).lower()

    frustrated_keywords = [
        "urgent", "asap", "immediately", "immediate", "angry", "frustrated",
        "unacceptable", "terrible", "worst", "escalate", "complaint", "still not working",
        "again", "repeated", "multiple times", "very disappointed"
    ]
    negative_keywords = [
        "failed", "failure", "error", "issue", "problem", "cannot", "can't",
        "unable", "rejected", "delay", "wrong", "mismatch", "not received", "stuck"
    ]
    positive_keywords = [
        "thanks", "thank you", "resolved", "works now", "appreciate", "great"
    ]

    if any(k in text for k in frustrated_keywords):
        return "Frustrated"
    if any(k in text for k in negative_keywords):
        return "Negative"
    if any(k in text for k in positive_keywords):
        return "Positive"
    return "Neutral"


def prepare_inputs(suffix: str) -> Dict:
    analyzed_path = resolve_input_path("analyzed_tickets", suffix, "csv")
    clusters_path = resolve_input_path("ticket_clusters", suffix, "csv")
    root_cause_csv_path = resolve_input_path("root_cause_analysis", suffix, "csv")

    try:
        root_cause_md_path = resolve_input_path("root_cause_analysis", suffix, "md")
        root_cause_md = safe_read_text(root_cause_md_path)
    except FileNotFoundError:
        root_cause_md_path = None
        root_cause_md = ""

    analyzed_df = safe_read_csv(analyzed_path)
    clusters_df = safe_read_csv(clusters_path)
    root_cause_df = safe_read_csv(root_cause_csv_path)

    if "voc_sentiment" not in analyzed_df.columns:
        source_series = analyzed_df.get("clean_text", "").fillna("").astype(str)
        analyzed_df["voc_sentiment"] = source_series.apply(infer_voc_sentiment)

    if "voc_sentiment" not in clusters_df.columns:
        source_series = clusters_df.get("clean_text", "").fillna("").astype(str)
        clusters_df["voc_sentiment"] = source_series.apply(infer_voc_sentiment)

    total_tickets = len(clusters_df)

    top_product_categories = make_count_summary(clusters_df["product_category"], "product_category", 10)
    top_service_categories = make_count_summary(clusters_df["service_category"], "service_category", 10)
    top_clusters = make_count_summary(clusters_df["cluster_name"], "cluster_name", 15)
    top_owner_teams = make_count_summary(clusters_df["suggested_owner_team"], "suggested_owner_team", 10)
    priority_distribution = make_count_summary(clusters_df["priority_level"], "priority_level", 10)
    top_root_causes = make_count_summary(analyzed_df["root_cause"], "root_cause", 10)
    voc_distribution = make_count_summary(clusters_df["voc_sentiment"], "voc_sentiment", 10)

    voc_by_product = (
        clusters_df.groupby(["product_category", "voc_sentiment"])
        .size()
        .reset_index(name="count")
        .sort_values(["count"], ascending=[False])
        .head(20)
        .to_dict(orient="records")
    )

    voc_by_service = (
        clusters_df.groupby(["service_category", "voc_sentiment"])
        .size()
        .reset_index(name="count")
        .sort_values(["count"], ascending=[False])
        .head(20)
        .to_dict(orient="records")
    )

    sample_tickets = []
    sample_cols = [
        "product_category",
        "service_category",
        "cluster_name",
        "summary",
        "root_cause",
        "priority_level",
        "suggested_owner_team",
        "voc_sentiment",
    ]

    available_cols = [c for c in sample_cols if c in clusters_df.columns]
    if available_cols:
        sample_tickets = clusters_df[available_cols].head(25).to_dict(orient="records")

    top_findings = root_cause_df.head(8).to_dict(orient="records")

    return {
        "suffix": suffix,
        "total_tickets": total_tickets,
        "top_product_categories": top_product_categories,
        "top_service_categories": top_service_categories,
        "top_clusters": top_clusters,
        "top_owner_teams": top_owner_teams,
        "priority_distribution": priority_distribution,
        "top_root_causes": top_root_causes,
        "voc_distribution": voc_distribution,
        "voc_by_product": voc_by_product,
        "voc_by_service": voc_by_service,
        "top_findings": top_findings,
        "sample_tickets": sample_tickets,
        "root_cause_analysis_markdown": root_cause_md[:14000],
        "source_files": {
            "analyzed_tickets": str(analyzed_path),
            "ticket_clusters": str(clusters_path),
            "root_cause_analysis_csv": str(root_cause_csv_path),
            "root_cause_analysis_md": str(root_cause_md_path) if root_cause_md_path else "",
        },
    }


def build_prompt(data: Dict) -> str:
    payload = json.dumps(data, ensure_ascii=False, indent=2)

    return f"""
You are a senior Support Operations and Service Management analyst.

Your task is to generate a weekly management insight report based on support ticket analytics.

Audience:
- Support leadership
- Product leadership
- Operations leadership
- Cross-functional stakeholders

Your report must:
1. Summarize the overall ticket situation.
2. Highlight the most important patterns and operational risks.
3. Explain what matters most for management attention.
4. Recommend practical next actions.
5. Incorporate voice of customer sentiment into the analysis.
6. Give practical recommendations specifically informed by voice of customer.
7. Keep the tone executive-friendly, concise, and actionable.

Important rules:
- Focus on patterns, not individual tickets.
- Emphasize recurring issues, business impact, and operational efficiency.
- Distinguish product issues, process issues, routing issues, and self-service/documentation gaps.
- Use voice of customer sentiment as a management signal for frustration, trust risk, repeat friction, and escalation likelihood.
- Keep recommendations realistic and ownership-oriented.
- Avoid overly technical jargon unless necessary.
- Prefer concise management language.
- If the reporting period is not explicitly available, infer it from the suffix when possible.

Return ONLY valid JSON with this schema:
{{
  "report_title": "string",
  "reporting_period": "string",
  "executive_summary": "string",
  "key_highlights": [
    "string"
  ],
  "top_management_risks": [
    "string"
  ],
  "voice_of_customer_summary": "string",
  "voice_of_customer_recommendations": [
    {{
      "recommendation": "string",
      "owner_team": "string",
      "priority": "Low | Medium | High | Critical"
    }}
  ],
  "strategic_recommendations": [
    {{
      "recommendation": "string",
      "owner_team": "string",
      "priority": "Low | Medium | High | Critical"
    }}
  ],
  "next_week_actions": [
    "string"
  ],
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
                "content": "You write executive-ready weekly support insight reports in strict JSON.",
            },
            {
                "role": "user",
                "content": prompt,
            },
        ],
    )

    return json.loads(response.choices[0].message.content)


def build_markdown(result: Dict, data: Dict) -> str:
    lines: List[str] = []

    lines.append(f"# {result.get('report_title', 'Weekly Insight Report')}")
    lines.append("")
    lines.append(f"**Reporting Period:** {result.get('reporting_period', data.get('suffix', 'Current Week'))}")
    lines.append("")
    lines.append(f"**Pipeline Suffix:** {data.get('suffix', '')}")
    lines.append("")
    lines.append(f"**Total Tickets Analyzed:** {data.get('total_tickets', 0)}")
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

    lines.append("## Strategic Recommendations")
    lines.append("")
    for idx, item in enumerate(result.get("strategic_recommendations", []), start=1):
        lines.append(f"### {idx}. {item.get('recommendation', '')}")
        lines.append("")
        lines.append(f"**Owner Team:** {item.get('owner_team', '')}")
        lines.append("")
        lines.append(f"**Priority:** {item.get('priority', '')}")
        lines.append("")

    lines.append("## Next Week Actions")
    lines.append("")
    for item in result.get("next_week_actions", []):
        lines.append(f"- {item}")
    lines.append("")

    lines.append("## Closing Note")
    lines.append("")
    lines.append(result.get("management_closing_note", ""))
    lines.append("")

    lines.append("## Data Snapshot")
    lines.append("")
    lines.append("### Top Product Categories")
    lines.append("")
    for item in data.get("top_product_categories", [])[:5]:
        lines.append(f"- {item['product_category']}: {item['count']}")
    lines.append("")

    lines.append("### Top Service Categories")
    lines.append("")
    for item in data.get("top_service_categories", [])[:5]:
        lines.append(f"- {item['service_category']}: {item['count']}")
    lines.append("")

    lines.append("### Top Clusters")
    lines.append("")
    for item in data.get("top_clusters", [])[:8]:
        lines.append(f"- {item['cluster_name']}: {item['count']}")
    lines.append("")

    lines.append("### Top Owner Teams")
    lines.append("")
    for item in data.get("top_owner_teams", [])[:8]:
        lines.append(f"- {item['suggested_owner_team']}: {item['count']}")
    lines.append("")

    lines.append("### Priority Distribution")
    lines.append("")
    for item in data.get("priority_distribution", []):
        lines.append(f"- {item['priority_level']}: {item['count']}")
    lines.append("")

    lines.append("### Voice of Customer Distribution")
    lines.append("")
    for item in data.get("voc_distribution", []):
        lines.append(f"- {item['voc_sentiment']}: {item['count']}")
    lines.append("")

    lines.append("### Top Root Causes")
    lines.append("")
    for item in data.get("top_root_causes", [])[:5]:
        lines.append(f"- {item['root_cause']}: {item['count']}")
    lines.append("")

    return "\\n".join(lines)


def build_recommendation_df(result: Dict, suffix: str) -> pd.DataFrame:
    rows = []

    for item in result.get("strategic_recommendations", []):
        rows.append(
            {
                "suffix": suffix,
                "recommendation_type": "Strategic",
                "recommendation": item.get("recommendation", ""),
                "owner_team": item.get("owner_team", ""),
                "priority": item.get("priority", ""),
            }
        )

    for item in result.get("voice_of_customer_recommendations", []):
        rows.append(
            {
                "suffix": suffix,
                "recommendation_type": "Voice of Customer",
                "recommendation": item.get("recommendation", ""),
                "owner_team": item.get("owner_team", ""),
                "priority": item.get("priority", ""),
            }
        )

    return pd.DataFrame(rows)


def save_outputs(markdown_text: str, recommendations_df: pd.DataFrame, result: Dict, suffix: str) -> None:
    md_path = build_output_path("weekly_insight_report", suffix, "md")
    csv_path = build_output_path("weekly_recommendations", suffix, "csv")
    json_path = build_output_path("weekly_insight_report", suffix, "json")

    md_path.write_text(markdown_text, encoding="utf-8")
    recommendations_df.to_csv(csv_path, index=False, encoding="utf-8-sig")
    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Markdown report saved: {md_path}")
    print(f"Recommendations CSV saved: {csv_path}")
    print(f"JSON report saved: {json_path}")


def main() -> None:
    suffix = get_suffix_from_env()

    print("Pipeline suffix:", suffix)
    print("Load analytics inputs...")
    data = prepare_inputs(suffix)

    print("Call AI for weekly management report...")
    client = load_client()
    prompt = build_prompt(data)
    result = call_ai(client, prompt)

    markdown_text = build_markdown(result, data)
    recommendations_df = build_recommendation_df(result, suffix)

    save_outputs(markdown_text, recommendations_df, result, suffix)

    print("\\nPreview:")
    print("Title:", result.get("report_title", ""))
    print("Period:", result.get("reporting_period", ""))
    print("Strategic Recommendations:", len(result.get("strategic_recommendations", [])))
    print("VOC Recommendations:", len(result.get("voice_of_customer_recommendations", [])))


if __name__ == "__main__":
    main()