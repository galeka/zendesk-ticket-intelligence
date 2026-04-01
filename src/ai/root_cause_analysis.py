from pathlib import Path
import json
from typing import List, Dict

import pandas as pd
from dotenv import dotenv_values
from openai import OpenAI

from src.utils.pipeline_io import get_suffix_from_env, build_output_path, resolve_input_path


MODEL_NAME = "gpt-4.1-mini"
MAX_CLUSTERS_FOR_AI = 30


def load_client() -> OpenAI:
    env_path = Path(__file__).resolve().parents[2] / ".env"
    values = dotenv_values(env_path)

    api_key = values.get("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("OPENAI_API_KEY belum diisi di file .env")

    return OpenAI(api_key=api_key)


def load_dataset(suffix: str) -> pd.DataFrame:
    input_file = resolve_input_path("ticket_clusters", suffix, "csv")
    df = pd.read_csv(input_file)

    if df.empty:
        raise ValueError("File ticket_clusters kosong")

    required_cols = [
        "product_category",
        "service_category",
        "cluster_name",
        "priority_level",
    ]
    for col in required_cols:
        if col not in df.columns:
            raise ValueError(f"Kolom wajib tidak ditemukan: {col}")

    df["product_category"] = df["product_category"].fillna("Others").astype(str).str.strip()
    df["service_category"] = df["service_category"].fillna("Technical Support").astype(str).str.strip()
    df["cluster_name"] = df["cluster_name"].fillna("Unclassified").astype(str).str.strip()
    df["priority_level"] = df["priority_level"].fillna("Medium").astype(str).str.strip()
    df["suggested_owner_team"] = df.get("suggested_owner_team", "Unknown").fillna("Unknown").astype(str).str.strip()
    df["summary"] = df.get("summary", "").fillna("").astype(str).str.strip()
    df["root_cause"] = df.get("root_cause", "").fillna("").astype(str).str.strip()
    df["voc_sentiment"] = df.get("voc_sentiment", "Neutral").fillna("Neutral").astype(str).str.strip()

    return df


def summarize_clusters(df: pd.DataFrame, max_clusters: int = MAX_CLUSTERS_FOR_AI) -> List[Dict]:
    grouped = (
        df.groupby(
            ["product_category", "service_category", "cluster_name", "suggested_owner_team"],
            dropna=False,
        )
        .agg(
            ticket_count=("cluster_name", "size"),
            high_priority_count=("priority_level", lambda s: int((s == "High").sum())),
            urgent_priority_count=("priority_level", lambda s: int((s == "Urgent").sum())),
            negative_sentiment_count=("voc_sentiment", lambda s: int((s == "Negative").sum())),
            frustrated_sentiment_count=("voc_sentiment", lambda s: int((s == "Frustrated").sum())),
        )
        .reset_index()
        .sort_values(
            [
                "ticket_count",
                "urgent_priority_count",
                "high_priority_count",
                "frustrated_sentiment_count",
                "negative_sentiment_count",
            ],
            ascending=[False, False, False, False, False],
        )
    )

    summaries = []

    for _, row in grouped.head(max_clusters).iterrows():
        product_category = row["product_category"]
        service_category = row["service_category"]
        cluster_name = row["cluster_name"]
        owner_team = row["suggested_owner_team"]

        cluster_df = df[
            (df["product_category"] == product_category)
            & (df["service_category"] == service_category)
            & (df["cluster_name"] == cluster_name)
            & (df["suggested_owner_team"] == owner_team)
        ].copy()

        top_root_causes = (
            cluster_df["root_cause"]
            .replace("", pd.NA)
            .dropna()
            .value_counts()
            .head(5)
            .index
            .tolist()
        )

        sample_summaries = (
            cluster_df["summary"]
            .replace("", pd.NA)
            .dropna()
            .head(5)
            .tolist()
        )

        sentiment_distribution = (
            cluster_df["voc_sentiment"]
            .value_counts()
            .to_dict()
        )

        summaries.append(
            {
                "product_category": product_category,
                "service_category": service_category,
                "cluster_name": cluster_name,
                "suggested_owner_team": owner_team,
                "ticket_count": int(row["ticket_count"]),
                "high_priority_count": int(row["high_priority_count"]),
                "urgent_priority_count": int(row["urgent_priority_count"]),
                "negative_sentiment_count": int(row["negative_sentiment_count"]),
                "frustrated_sentiment_count": int(row["frustrated_sentiment_count"]),
                "top_root_causes": top_root_causes,
                "sentiment_distribution": sentiment_distribution,
                "sample_summaries": sample_summaries,
            }
        )

    return summaries


def build_prompt(total_tickets: int, cluster_summaries: List[Dict]) -> str:
    clusters_json = json.dumps(cluster_summaries, ensure_ascii=False, indent=2)

    return f"""
You are a senior Support Operations, Product Operations, and Service Management analyst.

You are given aggregated support ticket clusters for management review.

Your job is to:
1. Identify the most important recurring issue themes.
2. Infer the most likely systemic root causes behind those themes.
3. Explain the business and operational impact.
4. Recommend strategic actions.
5. Suggest the most appropriate owner team for each action.
6. Prioritize the findings for leadership.
7. Consider voice of customer sentiment as a signal of urgency, friction, and customer trust risk.

Important rules:
- Focus on systemic and recurring issues, not one-off ticket details.
- Prefer actionable management insights over technical jargon.
- Consolidate similar patterns when appropriate.
- Distinguish product domain from service demand.
- Highlight whether an issue is mainly a product gap, service/process gap, routing gap, documentation gap, self-service gap, or integration gap.
- Use sentiment signals to identify customer trust or escalation risk.
- Provide at most 8 findings.
- Priority must be one of: Low, Medium, High, Critical

Dataset context:
- Total tickets analyzed: {total_tickets}

Aggregated clusters:
{clusters_json}

Return ONLY valid JSON using this schema:
{{
  "executive_summary": {{
    "overall_observation": "string",
    "top_risks": ["string", "string", "string"],
    "top_opportunities": ["string", "string", "string"]
  }},
  "findings": [
    {{
      "finding_title": "string",
      "product_category": "string",
      "service_category": "string",
      "primary_clusters": ["string"],
      "current_owner_signal": "string",
      "why_it_happens": "string",
      "business_impact": "string",
      "voc_signal": "string",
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
                "content": "You produce executive-ready support operations analysis in strict JSON.",
            },
            {
                "role": "user",
                "content": prompt,
            },
        ],
    )

    content = response.choices[0].message.content
    return json.loads(content)


def build_findings_dataframe(findings: List[Dict]) -> pd.DataFrame:
    rows = []

    for item in findings:
        rows.append(
            {
                "finding_title": item.get("finding_title", ""),
                "product_category": item.get("product_category", ""),
                "service_category": item.get("service_category", ""),
                "primary_clusters": "; ".join(item.get("primary_clusters", [])),
                "current_owner_signal": item.get("current_owner_signal", ""),
                "why_it_happens": item.get("why_it_happens", ""),
                "business_impact": item.get("business_impact", ""),
                "voc_signal": item.get("voc_signal", ""),
                "recommended_action": item.get("recommended_action", ""),
                "owner_team": item.get("owner_team", ""),
                "priority": item.get("priority", ""),
            }
        )

    return pd.DataFrame(rows)


def build_markdown_report(total_tickets: int, executive_summary: Dict, findings: List[Dict], suffix: str) -> str:
    overall_observation = executive_summary.get("overall_observation", "")
    top_risks = executive_summary.get("top_risks", [])
    top_opportunities = executive_summary.get("top_opportunities", [])

    lines = []
    lines.append("# Root Cause Analysis Report")
    lines.append("")
    lines.append(f"**Pipeline Suffix:** {suffix}")
    lines.append("")
    lines.append(f"Total tickets analyzed: **{total_tickets}**")
    lines.append("")
    lines.append("## Executive Summary")
    lines.append("")
    lines.append(overall_observation)
    lines.append("")

    lines.append("### Top Risks")
    lines.append("")
    for risk in top_risks[:3]:
        lines.append(f"- {risk}")
    lines.append("")

    lines.append("### Top Opportunities")
    lines.append("")
    for opp in top_opportunities[:3]:
        lines.append(f"- {opp}")
    lines.append("")

    lines.append("## Strategic Findings")
    lines.append("")

    for idx, finding in enumerate(findings, start=1):
        lines.append(f"### {idx}. {finding.get('finding_title', 'Untitled Finding')}")
        lines.append("")
        lines.append(f"**Product Category:** {finding.get('product_category', '')}")
        lines.append("")
        lines.append(f"**Service Category:** {finding.get('service_category', '')}")
        lines.append("")
        lines.append(f"**Primary Clusters:** {', '.join(finding.get('primary_clusters', []))}")
        lines.append("")
        lines.append(f"**Current Owner Signal:** {finding.get('current_owner_signal', '')}")
        lines.append("")
        lines.append(f"**Why It Happens:** {finding.get('why_it_happens', '')}")
        lines.append("")
        lines.append(f"**Business Impact:** {finding.get('business_impact', '')}")
        lines.append("")
        lines.append(f"**Voice of Customer Signal:** {finding.get('voc_signal', '')}")
        lines.append("")
        lines.append(f"**Recommended Action:** {finding.get('recommended_action', '')}")
        lines.append("")
        lines.append(f"**Owner Team:** {finding.get('owner_team', '')}")
        lines.append("")
        lines.append(f"**Priority:** {finding.get('priority', '')}")
        lines.append("")

    return "\\n".join(lines)


def save_outputs(markdown_text: str, findings_df: pd.DataFrame, suffix: str) -> None:
    md_path = build_output_path("root_cause_analysis", suffix, "md")
    csv_path = build_output_path("root_cause_analysis", suffix, "csv")

    md_path.write_text(markdown_text, encoding="utf-8")
    findings_df.to_csv(csv_path, index=False, encoding="utf-8-sig")

    print(f"Markdown report saved: {md_path}")
    print(f"CSV report saved: {csv_path}")


def main() -> None:
    suffix = get_suffix_from_env()

    print("Load dataset...")
    df = load_dataset(suffix)

    total_tickets = len(df)
    print(f"Total tickets: {total_tickets}")

    print("Prepare cluster summaries...")
    cluster_summaries = summarize_clusters(df, max_clusters=MAX_CLUSTERS_FOR_AI)

    print(f"Cluster summaries prepared: {len(cluster_summaries)}")

    print("Call AI for systemic root cause analysis...")
    client = load_client()
    prompt = build_prompt(total_tickets=total_tickets, cluster_summaries=cluster_summaries)
    result = call_ai(client, prompt)

    executive_summary = result.get("executive_summary", {})
    findings = result.get("findings", [])

    if not findings:
        raise ValueError("AI tidak mengembalikan findings")

    findings_df = build_findings_dataframe(findings)
    markdown_text = build_markdown_report(
        total_tickets=total_tickets,
        executive_summary=executive_summary,
        findings=findings,
        suffix=suffix,
    )

    save_outputs(markdown_text, findings_df, suffix)

    print("\\nTop Findings Preview:")
    preview_cols = ["finding_title", "product_category", "service_category", "owner_team", "priority"]
    print(findings_df[preview_cols].head(10).to_string(index=False))


if __name__ == "__main__":
    main()