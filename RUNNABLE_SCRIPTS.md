# 🚀 Runnable Scripts Guide

Dokumentasi lengkap semua script yang bisa dijalankan di project **AI Ticket Summarizer**.

---

## 1️⃣ **create_env.sh** – Environment Setup
Setup environment, virtual environment, dan install dependencies.

| Aspect | Detail |
|--------|--------|
| **Purpose** | Initialize project environment |
| **When to Run** | First time setup, setelah git clone |
| **Command** | `./create_env.sh` |
| **Prerequisites** | Python 3.8+, requirements.txt tersedia |
| **Expected Output** | ✅ Virtual environment created<br>✅ Dependencies installed<br>✅ Ready message |
| **Duration** | ~30-60 seconds |
| **Notes** | Hanya perlu dijalankan sekali. Script otomatis membuat venv jika belum ada. |

**Output Files Created:**
- `venv/` – Python virtual environment

---

## 2️⃣ **run_backlog_report.sh** – Backlog & Aging Ticket Report
Generate statistical report tentang backlog tiket dan ticket aging.

| Aspect | Detail |
|--------|--------|
| **Purpose** | Analyze unsolved & aging tickets with CX metrics |
| **When to Run** | Weekly untuk monitoring backlog |
| **Primary Command** | `./run_backlog_report.sh` |
| **Mode: sample** | `./run_backlog_report.sh sample` |
| **Mode: existing CSV** | `./run_backlog_report.sh existing` |
| **Mode: fetch from Zendesk** | `./run_backlog_report.sh fetch` |
| **With custom dates** | `./run_backlog_report.sh sample 2026-05-02 2026-05-08` |
| **Show help** | `./run_backlog_report.sh help` |
| **Prerequisites** | `.env` file (untuk mode fetch) |
| **Duration** | ~5-15 seconds |

**Expected Output Files (in `outputs/`):**
```
✅ backlog_raw_20260508.csv           ← semua tiket
✅ backlog_unsolved_20260508.csv      ← tiket belum selesai  
✅ backlog_updated_20260508.csv       ← tiket diupdate periode ini
✅ backlog_summary_20260508.csv       ← ringkasan statistik
✅ backlog_report_20260508.html       ← laporan visual (dapat dibuka di browser)
```

**Sample Output Preview:**
```
──── Hasil Kalkulasi ────
Total unsolved (per 08 May 2026) : 20
Updated dalam periode             : 37
Solved dalam periode              : 17
Breakdown status (unsolved)       : {'Hold': 2, 'Open': 3, 'Pending': 15}
PICs (5)                          : {'Muhammad Zulfikar': 7, 'Haikal Amrullah': 5, ...}
```

---

## 3️⃣ **run_weekly_pipeline.sh** – Weekly AI Analysis Pipeline
Run comprehensive weekly analysis dengan clustering, root cause analysis, country insights, & C-level reports.

| Aspect | Detail |
|--------|--------|
| **Purpose** | Weekly aggregation + AI-driven analysis |
| **When to Run** | Every week (Senin pagi, misalnya) |
| **Default (fetch)** | `./run_weekly_pipeline.sh` |
| **Mode: fetch** | `./run_weekly_pipeline.sh fetch` |
| **Mode: no-fetch** | `./run_weekly_pipeline.sh nofetch` |
| **Show help** | `./run_weekly_pipeline.sh help` |
| **Prerequisites** | `.env` (Zendesk credentials + OpenAI API key) |
| **Duration** | ~1-5 minutes |

**Expected Output Files (in `outputs/`, suffix `YYYYweekWW`):**
```
✅ zendesk_tickets_2026week19.csv              ← raw data from Zendesk
✅ clean_tickets_2026week19.csv                ← preprocessed
✅ analyzed_tickets_2026week19.csv             ← dengan AI analysis
✅ ticket_clusters_2026week19.csv              ← clustering hasil
✅ root_cause_analysis_2026week19.csv/.md      ← root cause insights
✅ country_summary_2026week19.csv              ← per-country breakdown
✅ country_analysis_2026week19.md/.json        ← country insights + recommendations
✅ clevel_country_report_2026week19.html       ← executive country report
✅ weekly_insight_report_2026week19.md/.json   ← full insights
✅ weekly_recommendations_2026week19.csv       ← actionable recommendations
✅ clevel_report_2026week19.html               ← executive summary (HTML)
```

---

## 4️⃣ **run_monthly_pipeline.sh** – Monthly Analysis Pipeline
Monthly aggregation dengan performance metrics & recommendations.

| Aspect | Detail |
|--------|--------|
| **Purpose** | Monthly CX performance analysis + recommendations |
| **When to Run** | First day of next month, atau end of month |
| **Default (previous month)** | `./run_monthly_pipeline.sh` |
| **Specific month** | `./run_monthly_pipeline.sh 2026 4` |
| **Skip AI analysis** | `./run_monthly_pipeline.sh 2026 4 skip_ai` |
| **Show help** | `./run_monthly_pipeline.sh help` |
| **Prerequisites** | `.env` (OpenAI API key, optional Zendesk) |
| **Duration** | ~2-5 minutes |

**Expected Output Files (in `outputs/`, suffix `YYYY-MM`):**
```
✅ monthly_performance_report_2026-04.md     ← full performance analysis
✅ monthly_performance_report_2026-04.json   ← structured data
✅ monthly_recommendations_2026-04.csv       ← SMART recommendations
✅ monthly_aggregates_2026-04.json           ← raw aggregates
✅ monthly_clevel_report_2026-04.html        ← executive HTML report
```

**Example Usage:**
```bash
# Run untuk April 2026
./run_monthly_pipeline.sh 2026 4

# Run untuk April 2026 tanpa AI (agregat saja)
./run_monthly_pipeline.sh 2026 4 skip_ai

# Run untuk bulan sebelumnya (default)
./run_monthly_pipeline.sh
```

---

## 5️⃣ **run_trend_analysis.sh** – Trend Analysis
Analyze trends over time (weekly & monthly).

| Aspect | Detail |
|--------|--------|
| **Purpose** | Trend analysis combining weekly + monthly insights |
| **When to Run** | Monthly untuk long-term trend analysis |
| **Default (both)** | `./run_trend_analysis.sh` |
| **Weekly only** | `./run_trend_analysis.sh weekly` |
| **Monthly only** | `./run_trend_analysis.sh monthly` |
| **Skip AI** | `./run_trend_analysis.sh both skip_ai` |
| **Show help** | `./run_trend_analysis.sh help` |
| **Prerequisites** | `.env` (OpenAI API key) |
| **Duration** | ~3-8 minutes |

**Expected Output Files (in `outputs/`, suffix `YYYYMMDD`):**
```
✅ weekly_trend_analysis_20260508.md        ← weekly trend insights
✅ weekly_trend_analysis_20260508.json      ← structured weekly trends
✅ weekly_trend_analysis_20260508.html      ← visual weekly report
✅ weekly_trend_aggregates_20260508.json    ← raw aggregates (weekly)
✅ monthly_trend_analysis_20260508.md       ← monthly trend insights
✅ monthly_trend_analysis_20260508.json     ← structured monthly trends
✅ monthly_trend_analysis_20260508.html     ← visual monthly report
✅ monthly_trend_aggregates_20260508.json   ← raw aggregates (monthly)
```

---

## 📋 **Recommended Execution Order**

### **First Time Setup:**
```bash
# 1. Setup environment (satu kali)
./create_env.sh

# 2. Test dengan sample data
./run_backlog_report.sh sample
```

### **Weekly Workflow:**
```bash
# Senin pagi
./run_weekly_pipeline.sh          # pull latest data dari Zendesk + analyze

# Atau jika skip fetch (untuk testing)
./run_weekly_pipeline.sh nofetch
```

### **Monthly Workflow:**
```bash
# Awal bulan berikutnya
./run_monthly_pipeline.sh                    # bulan sebelumnya (otomatis)
./run_monthly_pipeline.sh 2026 4             # atau spesifik bulan
./run_trend_analysis.sh                      # combine trends
```

### **Ad-hoc Reports:**
```bash
# Kapan saja diperlukan backlog report
./run_backlog_report.sh fetch 2026-05-02 2026-05-08
./run_backlog_report.sh existing              # dari CSV existing di outputs/
```

---

## 🔑 **Environment Variables**

Semua script memerlukan `.env` file di root project:

```bash
# Zendesk (untuk fetch mode)
ZENDESK_SUBDOMAIN=your-subdomain
ZENDESK_USER_EMAIL=your@email.com
ZENDESK_API_TOKEN=your_api_token

# OpenAI (untuk AI analysis)
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4           # atau gpt-3.5-turbo

# Optional
LOG_LEVEL=INFO
```

---

## ✅ **Troubleshooting**

| Issue | Solution |
|-------|----------|
| `Python 3.8+ tidak ditemukan` | Install Python 3.8+ atau gunakan `brew install python` |
| `File .env tidak ditemukan` | Buat `.env` di root project dengan credentials |
| `bad substitution` error | Script sudah fixed (perbaikan di run_backlog_report.sh) |
| `ModuleNotFoundError` | Jalankan `./create_env.sh` untuk install dependencies |
| `API rate limit exceeded` | Tunggu beberapa menit, atau gunakan `skip_ai` flag |

---

## 📁 **Output Directory Structure**

```
outputs/
├── backlog_*.csv              ← dari run_backlog_report.sh
├── backlog_report_*.html      ← visual backlog report
├── zendesk_tickets_*.csv      ← dari run_weekly_pipeline.sh
├── analyzed_tickets_*.csv
├── root_cause_analysis_*.md
├── clevel_report_*.html       ← executive reports
├── monthly_*.md/.json/.csv    ← dari run_monthly_pipeline.sh
├── *_trend_*.md/.json/.html   ← dari run_trend_analysis.sh
└── ...

logs/
├── backlog_report_*.log
├── pipeline_*.log
├── monthly_pipeline_*.log
└── trend_*.log
```

---

## 🎯 **Quick Start Summary**

```bash
# Setup (first time only)
./create_env.sh

# Test dengan sample
./run_backlog_report.sh sample 2026-05-02 2026-05-08

# Weekly analysis
./run_weekly_pipeline.sh

# Monthly analysis
./run_monthly_pipeline.sh 2026 4

# Trend analysis
./run_trend_analysis.sh
```

All outputs will be in `outputs/` folder dan ready untuk review! 🎉
