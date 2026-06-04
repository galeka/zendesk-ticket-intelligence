
# AI Ticket Intelligence Pipeline

AI-powered analytics pipeline that transforms raw Zendesk support tickets into actionable insights for Support, Product, and Operations leadership.

This project automatically analyzes tickets, detects patterns, identifies systemic root causes, and generates executive-ready weekly insight reports.

---

# Overview

Support teams often manage thousands of tickets every month. Manually analyzing trends, identifying product issues, and producing management reports is slow and inconsistent.

This project solves that problem by automating the entire analysis pipeline using Python and AI.

The system converts ticket data into:

• Product issue insights  
• Service demand analytics  
• Root cause analysis  
• Voice of Customer sentiment  
• Strategic recommendations  
• Executive weekly reports  

---

# Key Capabilities

### AI Ticket Analysis
Each ticket is analyzed and enriched with:

• Ticket summary  
• Product category classification  
• Service category classification  
• Root cause hypothesis  
• Owner team recommendation  
• Voice of Customer sentiment

---

### Automatic Ticket Clustering
The system automatically groups similar tickets into issue clusters to detect recurring problems.

Examples:

• Missing Required Information  
• Liveness Verification Failure  
• Fraud Detection False Positive  
• Billing Usage Clarification  

---

### Root Cause Analysis

Clustered issues are analyzed to identify systemic causes such as:

• Product design gaps  
• Documentation issues  
• Integration problems  
• Customer misunderstanding patterns  

---

### Voice of Customer Analysis

Customer sentiment is extracted from ticket conversations.

Possible classifications:

Positive  
Neutral  
Negative  
Frustrated  

This helps detect rising dissatisfaction or friction in product workflows.

---

### Weekly Executive Insight Report

The system generates an executive-level management report including:

• Executive summary  
• Product health signals  
• Operational risks  
• Customer sentiment trends  
• Strategic recommendations  
• Next-week action items  

---

### Trend Analysis (Weekly + Monthly)

In addition to per-period reports, the system can produce a TREND analysis
that scans all weekly outputs available and surfaces:

• Volume trajectory across weeks and months  
• Persistent issues (clusters seen in many periods)  
• Emerging issues (clusters appearing only in the recent half)  
• Declining issues (clusters disappearing in the recent half)  
• Voice of Customer trajectory (improving / worsening)  
• Operational signals (workload concentration, priority mix shift)  
• Strategic recommendations that only become visible at trend level  

Run it with:

python -m src.run_trend_analysis              # weekly + monthly  
python -m src.run_trend_analysis --weekly  
python -m src.run_trend_analysis --monthly  
python -m src.run_trend_analysis --no-ai      # aggregates only  

Or `run_trend_analysis.bat` / `run_trend_analysis.sh`.

Outputs (suffix `YYYYMMDD` = run date):

outputs/weekly_trend_analysis_YYYYMMDD.{md,json,html}  
outputs/weekly_trend_aggregates_YYYYMMDD.json  
outputs/monthly_trend_analysis_YYYYMMDD.{md,json,html}  
outputs/monthly_trend_aggregates_YYYYMMDD.json  

---

### Monthly Performance Review

The system also rolls up the weekly outputs into a monthly performance
review for executive consumption. Use it at month-end to review the
just-finished month across all weeks.

It produces:

• Volume & week-over-week trend across the month  
• Recurring issues (clusters seen in multiple weeks)  
• Voice of Customer trend (improving / stable / worsening)  
• Operational performance (team load, priority mix)  
• Strategic recommendations with rationale  
• Next-month action items  
• A self-contained HTML executive dashboard  

Run it with:

python -m src.run_monthly_pipeline --year 2026 --month 4

Or simply double-click `run_monthly_pipeline.bat` (Windows) — defaults to
the previous calendar month.

Outputs:

outputs/monthly_performance_report_YYYY-MM.md  
outputs/monthly_performance_report_YYYY-MM.json  
outputs/monthly_recommendations_YYYY-MM.csv  
outputs/monthly_aggregates_YYYY-MM.json  
outputs/monthly_clevel_report_YYYY-MM.html  

---

# Architecture

Pipeline Flow

Zendesk Tickets  
↓  
Dataset Preparation  
↓  
AI Ticket Analysis  
↓  
Ticket Clustering  
↓  
Root Cause Analysis  
↓  
Weekly Insight Report  

---

# Project Structure

src/

ai/  
summarizer.py  
run_batch_analysis.py  
cluster_tickets.py  
root_cause_analysis.py  
weekly_insight_report.py  
clevel_visualization_report.py  
monthly_performance_report.py  
monthly_clevel_visualization.py  
trend_analysis.py  

processing/  
prepare_dataset.py  

zendesk/  
fetch_tickets.py  

utils/  
pipeline_io.py  

run_weekly_pipeline.py  
run_monthly_pipeline.py  
run_trend_analysis.py  

outputs/

---

# Setup

## 1 Install Python

Recommended version:

Python 3.11 or newer

---

## 2 Create virtual environment

python -m venv venv

Activate:

Windows

venv\Scripts\activate

---

## 3 Install dependencies

pip install pandas python-dotenv openai requests

---

## 4 Configure environment variables

Create a `.env` file in project root.

Example:

ZENDESK_SUBDOMAIN=your_subdomain  
ZENDESK_USER_EMAIL=your_email  
ZENDESK_API_TOKEN=your_token  

OPENAI_API_KEY=your_openai_key  

---

# Running the Pipeline

The pipeline can run step-by-step or fully automated.

---

## Full Automated Pipeline

Run the full analysis pipeline:

python -m src.run_weekly_pipeline --year 2026 --week 12 --fetch-year 2026

This executes:

1 Fetch Zendesk tickets  
2 Prepare dataset  
3 AI ticket analysis  
4 Ticket clustering  
5 Root cause analysis  
6 Weekly management report  

---

# Output Files

Key outputs:

outputs/

zendesk_tickets_YYYYweekWW.csv  
clean_tickets_YYYYweekWW.csv  
analyzed_tickets_YYYYweekWW.csv  
ticket_clusters_YYYYweekWW.csv  
root_cause_analysis_YYYYweekWW.md  
weekly_insight_report_YYYYweekWW.md  
weekly_recommendations_YYYYweekWW.csv  

---

# Example Insights

The system can automatically detect insights such as:

Product Issues

• Fraud detection false positives increasing  
• OCR failures on certain ID formats  

Operational Issues

• High volume of data report requests  
• Integration misconfiguration across partners  

Customer Signals

• Increased frustration around verification failures  
• Confusion around API documentation  

---

# Automation

The pipeline can be scheduled using Windows Task Scheduler with the provided batch script.

run_weekly_pipeline.bat

This enables automated weekly support intelligence reports.

---

# Future Improvements

Potential roadmap:

• Incident spike detection  
• Product health scoring  
• Support workload forecasting  
• Real-time support dashboards  
• Slack / email alert integration  

---

# License

Internal experimentation and analytics tooling.
