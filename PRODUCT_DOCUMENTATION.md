# AI Ticket Intelligence Pipeline — Product Documentation

**Product Name:** AI Ticket Intelligence Pipeline (codename: `ai-ticket-summarizer`)
**Document Type:** Formal Product Documentation
**Document Version:** 1.0
**Status:** Active — Internal Analytics Tooling
**Audience:** Customer Experience leadership, Support Operations, Product, Engineering, and Solutions/Implementation teams.

---

## 1. Executive Summary

The AI Ticket Intelligence Pipeline is an internal analytics product that converts raw Zendesk support tickets into structured business intelligence. It automates the workflow that a Customer Experience (CX) analyst would traditionally perform manually — reading tickets, tagging them, clustering recurring issues, hypothesising root causes, and producing executive narratives — and runs it on a weekly, monthly, and trend-based cadence.

The product addresses three persistent pain points in support operations:

1. Manual ticket analysis does not scale beyond a few hundred tickets per week.
2. Insights derived from tickets are inconsistent across analysts and reporting cycles.
3. Leadership requires a single, repeatable view of product health, operational efficiency, and Voice of Customer (VoC) signals.

The pipeline outputs include enriched ticket datasets, issue clusters, root cause analyses, executive markdown reports, machine-readable JSON, recommendation tables, and self-contained HTML dashboards suitable for C-level review.

---

## 2. Business Value & Use Cases

### 2.1 Strategic Outcomes

The pipeline is designed to support four strategic outcomes:

- **Product Health Visibility** — surface product categories that generate disproportionate ticket volume or recurring failure modes.
- **Operational Efficiency** — quantify ticket distribution across teams and priority levels to identify workload concentration and bottlenecks.
- **Voice of Customer Sensing** — measure customer sentiment trajectories to detect emerging dissatisfaction before it becomes attrition.
- **Decision-Ready Reporting** — produce executive narratives with explicit recommendations, eliminating manual report assembly.

### 2.2 Primary Use Cases

| Use Case | Primary Consumer | Cadence |
|---|---|---|
| Weekly support intelligence review | Support Ops, Product Managers | Weekly |
| Monthly performance review | CX Leadership, Department Heads | Monthly |
| Cross-period trend assessment | Executive Leadership, Strategy | On demand |
| Country-level performance analysis | Regional Heads, BD/Sales | Weekly / Monthly |
| Root cause investigation for clustered issues | Product, Engineering | Weekly / Ad hoc |

---

## 3. Product Capabilities

### 3.1 AI Ticket Analysis

Each ticket is enriched with the following AI-derived attributes:

- Ticket **summary** — short paraphrase of the issue.
- **Product category** — constrained to a fixed taxonomy of fintech identity-verification products (e.g., `ID Card OCR`, `Liveness detection SDK`, `Fraud Score`, `OneStop Platform`).
- **Service category** — one of `Technical Support`, `Integration Support`, `Change Request`, `Data & Report Request`, `Billing & Invoice`, `Account & Access`, `Non-Product Inquiry`.
- **Root cause hypothesis** — free-form AI-generated explanation.
- **Suggested owner team** — one of `Support Ops`, `Product`, `Engineering`, `Solutions/Implementation`, `Finance`, `Customer Success`, `BD/Sales`, `Security`, or `Unknown`.
- **Voice of Customer sentiment** — `Positive`, `Neutral`, `Negative`, or `Frustrated`, derived through keyword-based heuristics applied on top of the cleaned ticket text.

### 3.2 Ticket Clustering

After enrichment, tickets are passed individually through a clustering prompt that assigns:

- `cluster_name` — a human-readable issue grouping (e.g., *Liveness Verification Failure*, *Billing Usage Clarification*).
- `cluster_reason` — rationale for the grouping.
- `priority_level` — `High`, `Medium`, or `Low`.

This stage transforms thousands of one-off tickets into a small set of recurring issue clusters that can be tracked over time.

### 3.3 Root Cause Analysis

Clustered tickets are aggregated and submitted to a root-cause analysis routine that produces both a CSV table and a markdown narrative. Typical systemic causes surfaced include product-design gaps, documentation gaps, integration misconfiguration, and recurring customer misunderstanding patterns.

### 3.4 Country-Level Analysis

Tickets are also analysed by country/region to produce a separate country-focused dataset and a C-level visualization. This enables regional leaders to assess local workload, sentiment, and product issue mix independently of the global view.

### 3.5 Weekly Insight Report

The weekly insight report is the primary tactical artefact for Support Operations and Product. It consolidates volume statistics, top clusters, sentiment distribution, operational risks, and forward-looking recommendations into a single executive-ready markdown document, accompanied by a JSON sidecar and an HTML C-level visualization.

### 3.6 Monthly Performance Review

The monthly pipeline rolls up all weekly outputs that fall inside a calendar month and produces:

- A monthly performance markdown report and JSON sidecar.
- A monthly recommendations CSV.
- A monthly aggregates JSON.
- A self-contained HTML executive dashboard.

A week that overlaps two calendar months is intentionally counted in both monthly reports, since the underlying weekly artefact covers the full ISO week.

### 3.7 Trend Analysis (Weekly + Monthly)

The trend analysis module scans every weekly output available in the `outputs/` directory and produces longitudinal views:

- **Volume trajectory** across weeks and months.
- **Persistent issues** — clusters that appear across many periods.
- **Emerging issues** — clusters appearing only in the most recent half of the time window.
- **Declining issues** — clusters fading out in the most recent half.
- **VoC trajectory** — improving, stable, or worsening sentiment.
- **Operational signals** — workload concentration shifts and priority mix changes.
- **Strategic recommendations** that only become visible at the trend level.

---

## 4. System Architecture

### 4.1 High-Level Pipeline Flow

```
Zendesk API
    │
    ▼
[Fetch Tickets]            ── outputs/zendesk_tickets_<suffix>.csv
    │
    ▼
[Prepare Dataset]          ── outputs/clean_tickets_<suffix>.csv
    │
    ▼
[AI Batch Analysis]        ── outputs/analyzed_tickets_<suffix>.csv
    │
    ▼
[Ticket Clustering]        ── outputs/ticket_clusters_<suffix>.csv
    │
    ▼
[Root Cause Analysis]      ── outputs/root_cause_analysis_<suffix>.{csv,md}
    │
    ▼
[Country Analysis]         ── outputs/country_*.csv
    │
    ▼
[C-Level Country Viz]      ── outputs/clevel_country_*.html
    │
    ▼
[Weekly Insight Report]    ── outputs/weekly_insight_report_<suffix>.{md,json}
    │
    ▼
[C-Level Visualization]    ── outputs/clevel_report_<suffix>.html
```

The monthly pipeline and trend analysis consume the weekly artefacts already present in `outputs/` and do not call the Zendesk API directly.

### 4.2 Suffix Convention

All weekly artefacts use the ISO suffix `YYYYweekWW` (for example, `2026week18`). Monthly artefacts use `YYYY-MM`. Trend artefacts use the run date `YYYYMMDD`. The suffix is derived from `src/utils/pipeline_io.py` and is consistent across all modules.

### 4.3 Module Map

| Module | Responsibility |
|---|---|
| `src/zendesk/fetch_tickets.py` | Authenticates to Zendesk, runs the incremental tickets cursor endpoint, normalises responses to a DataFrame, and persists the raw weekly CSV. |
| `src/processing/clean_text.py` | Applies text-normalisation rules to ticket subject and description fields. |
| `src/processing/prepare_dataset.py` | Concatenates subject and description, applies cleaning, and emits the `clean_tickets` CSV. |
| `src/ai/summarizer.py` | Defines the constrained taxonomies (product, service, owner team) and the JSON-mode OpenAI prompt for ticket enrichment. |
| `src/ai/run_batch_analysis.py` | Iterates over cleaned tickets, calls the summarizer per ticket, and adds VoC sentiment via keyword heuristic. |
| `src/ai/cluster_tickets.py` | Calls a clustering prompt per ticket to derive cluster name, reason, and priority. |
| `src/ai/root_cause_analysis.py` | Aggregates clusters and produces both CSV and markdown root-cause narratives, capped at the top 30 clusters submitted to the model. |
| `src/ai/country_analysis.py` | Produces country/region-level aggregations and enriched analyses. |
| `src/ai/clevel_country_visualization.py` | Generates a self-contained HTML dashboard for country-level executive review. |
| `src/ai/weekly_insight_report.py` | Builds the weekly executive markdown and JSON, including count summaries and AI-generated narrative. |
| `src/ai/clevel_visualization_report.py` | Generates a self-contained weekly HTML dashboard. |
| `src/ai/monthly_performance_report.py` | Aggregates weekly artefacts inside a calendar month and emits the monthly markdown, JSON, recommendations CSV, and aggregates JSON. |
| `src/ai/monthly_clevel_visualization.py` | Generates a self-contained monthly HTML executive dashboard. |
| `src/ai/trend_analysis.py` | Scans all weekly outputs and produces weekly and monthly trend reports in markdown, JSON, and HTML. |
| `src/utils/pipeline_io.py` | Centralised helpers for suffix derivation, output path construction, ISO-week math, and grouping weekly suffixes by month. |
| `src/run_weekly_pipeline.py` | Orchestrates the weekly pipeline as a sequence of subprocess calls. |
| `src/run_monthly_pipeline.py` | Orchestrates the monthly performance review and HTML visualization. |
| `src/run_trend_analysis.py` | Thin wrapper that dispatches to `src.ai.trend_analysis`. |

### 4.4 External Dependencies

- **Zendesk REST API** — incremental tickets cursor endpoint, authenticated via API token using HTTP Basic Auth.
- **OpenAI API** — model `gpt-4.1-mini` in JSON-response mode for enrichment, clustering, root-cause, weekly, monthly, and trend analyses.

---

## 5. Technology Stack

| Layer | Technology |
|---|---|
| Language | Python 3.11+ |
| Data processing | `pandas`, `numpy`, `pyarrow` |
| HTTP & APIs | `requests`, `openai` |
| Configuration | `python-dotenv` |
| Visualization | `streamlit`, `altair`, `Jinja2` (for HTML reports) |
| Validation | `pydantic`, `jsonschema` |
| Resilience | `tenacity` |
| Clustering / ML | `scikit-learn` |
| Packaging | virtualenv, `requirements.txt` |

---

## 6. Setup & Configuration

### 6.1 Prerequisites

- Python 3.11 or newer.
- A Zendesk account with API access and a working API token.
- An OpenAI API key with access to `gpt-4.1-mini`.
- Windows PowerShell (for the `create_env.ps1` helper) or a POSIX shell (for the `.sh` runners).

### 6.2 Environment Bootstrap

On Windows, the project ships a helper script that creates the virtual environment, activates it, upgrades `pip`, and installs all dependencies:

```
powershell -ExecutionPolicy Bypass -File .\create_env.ps1
```

Equivalent manual setup on any platform:

```
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # macOS / Linux
pip install --upgrade pip
pip install -r requirements.txt
```

### 6.3 Environment Variables

Copy `.env.example` to `.env` and populate the following keys:

```
ZENDESK_SUBDOMAIN=your_subdomain
ZENDESK_USER_EMAIL=your_email
ZENDESK_API_TOKEN=your_token
OPENAI_API_KEY=your_openai_key
```

The `.env` file is read by `dotenv_values` and is required for both the Zendesk fetch step and any AI-backed step. The file must never be committed to the repository.

---

## 7. Operations Guide

### 7.1 Running the Weekly Pipeline

The weekly pipeline supports two operating modes.

**Default (fetch fresh data from Zendesk):**

```
.\run_weekly_pipeline.bat                     # Windows
./run_weekly_pipeline.sh                      # macOS / Linux
python -m src.run_weekly_pipeline             # cross-platform
```

**Without re-fetching (reuse the existing weekly CSV in `outputs/`):**

```
.\run_weekly_pipeline.bat nofetch
python -m src.run_weekly_pipeline --skip-fetch
```

**Targeting a specific ISO week:**

```
python -m src.run_weekly_pipeline --year 2026 --week 12 --fetch-year 2026
```

The pipeline orchestrator emits `PIPELINE_SUFFIX` and (optionally) `FETCH_YEAR` into the subprocess environment so each step writes to consistent suffixed paths.

### 7.2 Running the Monthly Pipeline

**Default — review the previous calendar month:**

```
.\run_monthly_pipeline.bat
python -m src.run_monthly_pipeline
```

**Targeting a specific month:**

```
.\run_monthly_pipeline.bat 2026 4
python -m src.run_monthly_pipeline --year 2026 --month 4
```

**Aggregates only (skip AI narrative):**

```
.\run_monthly_pipeline.bat 2026 4 skip_ai
python -m src.run_monthly_pipeline --year 2026 --month 4 --skip-ai
```

The monthly pipeline reads existing weekly artefacts (`ticket_clusters_*.csv`, `analyzed_tickets_*.csv`, `weekly_recommendations_*.csv`, `weekly_insight_report_*.json`); each constituent week must therefore have been produced by the weekly pipeline beforehand.

### 7.3 Running Trend Analysis

```
python -m src.run_trend_analysis              # weekly + monthly
python -m src.run_trend_analysis --weekly
python -m src.run_trend_analysis --monthly
python -m src.run_trend_analysis --no-ai      # aggregates only
```

Equivalent batch and shell wrappers:

```
.\run_trend_analysis.bat
.\run_trend_analysis.bat weekly
.\run_trend_analysis.bat both skip_ai
./run_trend_analysis.sh
```

### 7.4 Scheduling

The `.bat` and `.sh` runners are designed to be invoked by a scheduler. Recommended cadence:

- Weekly pipeline: every Monday morning (covers the previous ISO week).
- Monthly pipeline: first business day of each month (covers the previous calendar month).
- Trend analysis: end of each month, after the monthly pipeline completes.

On Windows, this is typically configured in Task Scheduler. On macOS or Linux, `cron` or `launchd` are appropriate.

---

## 8. Output Artefacts

### 8.1 Weekly Outputs

The weekly suffix is `YYYYweekWW`.

- `zendesk_tickets_<suffix>.csv` — raw tickets pulled from Zendesk.
- `clean_tickets_<suffix>.csv` — normalised text dataset ready for AI analysis.
- `analyzed_tickets_<suffix>.csv` — enriched tickets with category, root cause, owner team, and VoC sentiment.
- `ticket_clusters_<suffix>.csv` — clustered tickets with priority and cluster reason.
- `root_cause_analysis_<suffix>.csv` — tabular root-cause findings.
- `root_cause_analysis_<suffix>.md` — narrative root-cause report.
- `weekly_insight_report_<suffix>.md` — executive markdown report.
- `weekly_insight_report_<suffix>.json` — machine-readable sidecar of the same report.
- `weekly_recommendations_<suffix>.csv` — recommendations table.
- `clevel_report_<suffix>.html` — self-contained executive dashboard.
- `clevel_country_*.html` — country-level executive visualization.

### 8.2 Monthly Outputs

The monthly suffix is `YYYY-MM`.

- `monthly_performance_report_<YYYY-MM>.md`
- `monthly_performance_report_<YYYY-MM>.json`
- `monthly_recommendations_<YYYY-MM>.csv`
- `monthly_aggregates_<YYYY-MM>.json`
- `monthly_clevel_report_<YYYY-MM>.html`

### 8.3 Trend Outputs

The trend suffix is the run date `YYYYMMDD`.

- `weekly_trend_analysis_<YYYYMMDD>.{md,json,html}`
- `weekly_trend_aggregates_<YYYYMMDD>.json`
- `monthly_trend_analysis_<YYYYMMDD>.{md,json,html}`
- `monthly_trend_aggregates_<YYYYMMDD>.json`

---

## 9. Statistical & Analytical Methodology

### 9.1 Category Distribution

The pipeline produces frequency distributions for product categories, service categories, owner teams, and priority levels. These distributions feed the executive reports and form the basis of the workload-concentration view.

### 9.2 Cluster-Level Aggregation

After clustering, ticket counts are aggregated per cluster name. The top clusters by volume are surfaced in both weekly and monthly reports, alongside their associated priority mix and dominant owner team.

### 9.3 Voice of Customer Scoring

VoC sentiment is currently derived from a deterministic keyword heuristic:

- *Frustrated* — escalation language such as `urgent`, `angry`, `frustrated`, `complaint`, `escalate`, `unacceptable`.
- *Negative* — failure language such as `failed`, `error`, `issue`, `cannot`, `rejected`.
- *Positive* — gratitude or resolution language such as `thanks`, `resolved`, `works now`.
- *Neutral* — fallback when no keyword matches.

This heuristic is deterministic, fast, and cheap, but it is intentionally conservative; replacing it with a model-based classifier is part of the roadmap (see Section 12).

### 9.4 Persistence, Emergence, and Decline

Trend analysis splits the available time series into two halves and compares cluster presence across halves to derive *persistent*, *emerging*, and *declining* clusters. This produces a stable signal even when absolute volumes shift between periods.

### 9.5 Operational Recommendations

Each report includes recommendations that the system is designed to express in a SMART form (specific, measurable, achievable, relevant, time-bound). Recommendations are split into two categories aligned with the project charter:

- **Efficiency Boosters (Internal)** — automation, response templates, triage logic, training needs, SOP refinements.
- **Customer Satisfaction Drivers (External)** — product or documentation improvements, FAQ updates, and proactive interventions to reduce ticket creation.

---

## 10. Data Governance & Security

- **Credentials** — Zendesk and OpenAI credentials are stored exclusively in the local `.env` file. The repository ignores `.env` via `.gitignore` and only ships `.env.example` as a template.
- **Authentication** — Zendesk requests use HTTP Basic authentication of the form `email/token : api_token`, in line with Zendesk's API token convention.
- **Rate limiting** — the Zendesk fetcher honours `429` responses and waits for the `Retry-After` interval before resuming. The AI batch analysis includes a small `sleep(0.2)` between calls to soften OpenAI rate-limit pressure.
- **PII handling** — ticket payloads can contain personal data. The `outputs/` directory must be treated as confidential and is intended for internal consumption only. The repository does not commit any output files.
- **Auditability** — every artefact is suffixed by ISO week, calendar month, or run date, which makes the archive deterministic and each report reproducible from the inputs that produced it.

---

## 11. Operational Runbook

### 11.1 Common Failures

| Symptom | Likely Cause | Resolution |
|---|---|---|
| `Virtual environment belum ada` from the `.bat` runner | `venv` directory was never created. | Run `create_env.ps1` first. |
| `.env tidak ditemukan` | `.env` file is missing in the project root. | Copy `.env.example` to `.env` and populate the values. |
| `401 Unauthorized` on Zendesk fetch | Invalid `ZENDESK_USER_EMAIL` / `ZENDESK_API_TOKEN`, or token revoked. | Reissue the API token in Zendesk admin and update `.env`. |
| `403 Forbidden` on Zendesk fetch | The Zendesk user does not have API permission. | Grant the user API access in Zendesk. |
| AI step produces `parse_error` summaries | OpenAI response could not be parsed as JSON. | Fallback values are written; rerun with the same suffix to retry only the affected step. |
| Monthly pipeline finds no weekly artefacts | The target month's weekly pipelines were never executed. | Run the weekly pipeline for each ISO week that overlaps the target month, then re-run the monthly pipeline. |

### 11.2 Re-running a Single Step

Each pipeline step is callable as a standalone module — for example:

```
python -m src.ai.cluster_tickets
python -m src.ai.weekly_insight_report
```

When invoked outside the orchestrator, the suffix can be supplied via the `PIPELINE_SUFFIX` environment variable (or `PIPELINE_MONTH_SUFFIX` for monthly modules). This is the supported mechanism for re-running a single step without re-executing the entire pipeline.

---

## 12. Roadmap

The following enhancements are tracked as future product improvements:

- **Model-based VoC classifier** to replace the keyword heuristic, with human-labelled validation set.
- **Incident spike detection** with automated alerting when ticket volume or priority mix exceeds historical thresholds.
- **Product health scoring** combining volume, sentiment, and root-cause severity into a single per-product index.
- **Support workload forecasting** to predict next-period staffing requirements.
- **Real-time support dashboards** consuming the same artefacts the pipeline already produces.
- **Slack / email alert integration** for top-priority clusters and emerging issues identified by the trend analysis.
- **First Response Time, Resolution Time, SLA achievement, and reopen rate** metrics, contingent on Zendesk extracting the relevant metric events.
- **First Contact Resolution rate** as a per-cluster measure of self-service viability.

---

## 13. Project Structure

```
ai-ticket-summarizer/
├── README.md                                # Quickstart guide (Bahasa Indonesia)
├── README_AI_Ticket_Intelligence.md         # Original product README
├── PRODUCT_DOCUMENTATION.md                 # This document
├── requirements.txt
├── .env.example
├── create_env.ps1
├── run_weekly_pipeline.bat / .sh
├── run_monthly_pipeline.bat / .sh
├── run_trend_analysis.bat / .sh
├── app/
├── config/
├── data/
├── prompts/
├── tests/
├── outputs/                                 # Generated artefacts (gitignored)
└── src/
    ├── ai/
    │   ├── summarizer.py
    │   ├── run_batch_analysis.py
    │   ├── cluster_tickets.py
    │   ├── root_cause_analysis.py
    │   ├── country_analysis.py
    │   ├── clevel_country_visualization.py
    │   ├── weekly_insight_report.py
    │   ├── clevel_visualization_report.py
    │   ├── monthly_performance_report.py
    │   ├── monthly_clevel_visualization.py
    │   └── trend_analysis.py
    ├── processing/
    │   ├── clean_text.py
    │   └── prepare_dataset.py
    ├── zendesk/
    │   └── fetch_tickets.py
    ├── utils/
    │   └── pipeline_io.py
    ├── run_weekly_pipeline.py
    ├── run_monthly_pipeline.py
    └── run_trend_analysis.py
```

---

## 14. Glossary

- **ISO Week (`YYYYweekWW`)** — the canonical weekly identifier used as a file suffix; matches Python's `datetime.isocalendar()`.
- **VoC** — Voice of Customer; the sentiment classification attached to each ticket.
- **Cluster** — an issue grouping derived by the AI clustering step; the unit of recurring-issue tracking.
- **Persistent / Emerging / Declining issue** — categorisations produced by the trend analysis based on cluster presence across the first and second halves of the available time window.
- **C-Level Report** — the self-contained HTML executive dashboard suitable for distribution to senior leadership without server dependencies.

---

## 15. Licence

This project is internal experimentation and analytics tooling and is not distributed under an open-source licence. Access, modification, and distribution are governed by the owning organisation's internal policies.

---

*End of document.*
