# Zendesk Ticket Intelligence

An automated pipeline that reads your Zendesk support tickets, analyzes them with AI, and produces a weekly management report — so you get product insights, recurring issue trends, customer sentiment, and action recommendations without manually reading thousands of tickets.

---

## What This Tool Does

Each week, the pipeline:

1. **Pulls tickets** from Zendesk for the current year
2. **Analyzes each ticket** with AI — categorizes it, summarizes it, identifies root cause and owner team
3. **Groups similar tickets** into issue clusters (e.g. "Verification Failure", "Billing Inquiry")
4. **Runs root cause analysis** across clusters to surface systemic problems
5. **Generates a weekly report** with executive summary, risks, voice-of-customer sentiment, and recommendations
6. **Builds an HTML dashboard** for C-level / leadership viewing

**Output is a set of files** in the `outputs/` folder — CSV spreadsheets, Markdown reports, and an HTML dashboard you can open in any browser.

---

## Before You Start

You will need:

| What | Why | Where to get it |
|------|-----|-----------------|
| A Windows PC | The setup scripts are Windows-based | — |
| Python 3.11 or newer | Runs the pipeline code | [python.org/downloads](https://www.python.org/downloads/) |
| Zendesk subdomain | Identifies your Zendesk account | Your Zendesk URL: `https://YOUR_SUBDOMAIN.zendesk.com` |
| Zendesk user email | The account used to call the API | Your Zendesk login email |
| Zendesk API token | Password for the API (not your login password) | See [How to get a Zendesk API token](#how-to-get-a-zendesk-api-token) |
| OpenAI API key | Powers the AI analysis | See [How to get an OpenAI API key](#how-to-get-an-openai-api-key) |

---

## One-Time Setup

You only need to do this once. Follow each step in order.

---

### Step 1 — Install Python

1. Go to [python.org/downloads](https://www.python.org/downloads/)
2. Click **Download Python 3.11** (or the latest 3.x version)
3. Run the installer
4. **Important:** On the first screen, check the box that says **"Add Python to PATH"** before clicking Install

To verify Python is installed, open a terminal (see below) and type:

```
python --version
```

You should see something like `Python 3.11.x`.

> **How to open a terminal on Windows:**
> Press the `Windows` key, type `cmd`, and press Enter. A black window will open — that is your terminal.

---

### Step 2 — Download This Project

If you have Git installed:

```
git clone https://github.com/galeka/zendesk-ticket-intelligence.git
cd zendesk-ticket-intelligence
```

If you don't have Git, click the green **Code** button on this GitHub page → **Download ZIP** → extract it to a folder on your computer.

---

### Step 3 — Run the Setup Script

Open a terminal in the project folder. The easiest way:

1. Open File Explorer and navigate to the project folder
2. Click the address bar at the top, type `cmd`, and press Enter — a terminal opens in that folder

Then run:

```
powershell -ExecutionPolicy Bypass -File .\create_env.ps1
```

This script will:
- Create a virtual environment (an isolated Python workspace just for this project)
- Install all the required packages automatically

Wait for it to finish. You should see `Setup selesai.` at the end.

---

### Step 4 — Create Your `.env` File (Credentials)

The `.env` file stores your private credentials. It is never uploaded to GitHub.

1. In the project folder, find the file named `.env.example`
2. Make a copy of it and rename the copy to `.env` (remove the `.example` part)
3. Open `.env` with Notepad or any text editor
4. Fill in your four credentials:

```
ZENDESK_SUBDOMAIN=yourcompany
ZENDESK_USER_EMAIL=you@yourcompany.com
ZENDESK_API_TOKEN=paste_your_token_here
OPENAI_API_KEY=paste_your_key_here
```

> **ZENDESK_SUBDOMAIN** is just the first part of your Zendesk URL.
> If your Zendesk URL is `https://acme.zendesk.com`, your subdomain is `acme`.

Save the file. Do not share this file with anyone.

---

### Step 5 — Configure Your Product Categories and Teams

The pipeline needs to know your product catalog and internal team names so the AI can categorize tickets correctly.

1. In the project folder, find `config.example.json`
2. Make a copy and rename it to `config.json`
3. Open `config.json` with Notepad or any text editor
4. Replace the placeholder values with your real products, service types, and team names

Example:

```json
{
  "product_categories": [
    "Identity Verification",
    "Fraud Detection",
    "OCR Service",
    "Credit Score",
    "Others"
  ],
  "service_categories": [
    "Technical Support",
    "Integration Support",
    "Change Request",
    "Data & Report Request",
    "Billing & Invoice",
    "Account & Access",
    "Non-Product Inquiry"
  ],
  "owner_teams": [
    "Engineering",
    "Product",
    "Support Ops",
    "Finance",
    "Customer Success",
    "Unknown"
  ]
}
```

**Tips:**
- List every product your support team handles under `product_categories`
- `service_categories` describes the *type* of request (what the customer needs)
- `owner_teams` should match your actual internal team names
- Always keep `"Others"` and `"Unknown"` as the last items in each list as a catch-all
- `config.json` is gitignored — your real values stay on your machine only

---

## Running the Pipeline

### Weekly Run (Standard)

Double-click `run_weekly_pipeline.bat` in the project folder, **or** run it from the terminal:

```
.\run_weekly_pipeline.bat
```

This fetches fresh tickets from Zendesk and runs the full analysis. It usually takes **5–20 minutes** depending on your ticket volume and OpenAI response times.

### Re-run Analysis Without Re-fetching Tickets

If tickets are already downloaded and you only want to re-run the AI analysis:

```
.\run_weekly_pipeline.bat nofetch
```

This is faster and saves Zendesk API calls.

### What Happens During a Run

You will see progress messages like:

```
=== RUN: Fetch Zendesk Tickets ===
Fetched 250 tickets. Total: 250
...
=== RUN: Run Batch Analysis ===
...
=== RUN: Weekly Insight Report ===
...
=== PIPELINE SELESAI ===
```

A log file is automatically saved in the `logs/` folder with a timestamp.

---

## Understanding Your Output Files

All output files are saved in the `outputs/` folder, named with the year and week number (e.g. `2026week14`).

| File | What it contains |
|------|-----------------|
| `zendesk_tickets_*.csv` | Raw ticket data pulled from Zendesk |
| `clean_tickets_*.csv` | Tickets with cleaned text, ready for AI |
| `analyzed_tickets_*.csv` | Each ticket enriched with AI summary, category, root cause, sentiment |
| `ticket_clusters_*.csv` | Tickets grouped into issue clusters with priority levels |
| `root_cause_analysis_*.md` | Markdown report: systemic findings, business impact, recommendations |
| `root_cause_analysis_*.csv` | Same findings as a spreadsheet |
| `weekly_insight_report_*.md` | Full executive weekly report in Markdown |
| `weekly_insight_report_*.json` | Same report as JSON (for integrations) |
| `weekly_recommendations_*.csv` | All recommendations as a spreadsheet |
| `clevel_report_*.html` | Visual HTML dashboard — open in Chrome or Edge |

> **Tip:** Open the `.html` file in your browser for the best visual summary. Share the `.md` or `.csv` files with your team.

---

## Monthly Performance Review

Setelah beberapa minggu output mingguan terkumpul, jalankan review bulanan untuk menggabungkan tren, recurring issues, VoC, dan operational performance ke satu laporan eksekutif bulanan.

### Default (review bulan kalender sebelumnya)

```
.\run_monthly_pipeline.bat
```

### Spesifik bulan tertentu

```
.\run_monthly_pipeline.bat 2026 4
```

### Skip AI (hanya hitung agregat)

```
.\run_monthly_pipeline.bat 2026 4 skip_ai
```

### Output bulanan

| File | Isi |
|------|-----|
| `monthly_performance_report_YYYY-MM.md` | Laporan eksekutif bulanan |
| `monthly_performance_report_YYYY-MM.json` | Same report as JSON |
| `monthly_recommendations_YYYY-MM.csv` | Rekomendasi sebagai spreadsheet |
| `monthly_aggregates_YYYY-MM.json` | Agregat data bulanan |
| `monthly_clevel_report_YYYY-MM.html` | HTML dashboard untuk C-level |

> Pipeline bulanan membaca file weekly yang sudah ada di `outputs/`. Pastikan minggu-minggu di bulan target sudah dijalankan lewat `run_weekly_pipeline.bat` terlebih dahulu.

---

## Trend Analysis (Mingguan + Bulanan)

Analisa tren tiket lintas semua minggu dan bulan yang ada di `outputs/`. Gunakan untuk melihat persistent issues, emerging issues, declining issues, trajectory volume, dan trajectory VoC dalam satu laporan eksekutif.

### Default (weekly + monthly + AI narrative)

```
.\run_trend_analysis.bat
```

macOS/Linux: `./run_trend_analysis.sh`

### Hanya weekly atau monthly

```
.\run_trend_analysis.bat weekly
.\run_trend_analysis.bat monthly
```

### Skip AI (hanya aggregates)

```
.\run_trend_analysis.bat both skip_ai
```

### Output trend (suffix `YYYYMMDD` = tanggal run)

| File | Isi |
|------|-----|
| `weekly_trend_analysis_YYYYMMDD.{md,json,html}` | Laporan tren mingguan |
| `weekly_trend_aggregates_YYYYMMDD.json` | Agregat mingguan |
| `monthly_trend_analysis_YYYYMMDD.{md,json,html}` | Laporan tren bulanan |
| `monthly_trend_aggregates_YYYYMMDD.json` | Agregat bulanan |

---

## Automating the Weekly Run

To run the pipeline automatically every Monday morning, use Windows Task Scheduler:

1. Press `Windows` key → search **Task Scheduler** → open it
2. Click **Create Basic Task** on the right panel
3. Name it `Zendesk Weekly Intelligence`
4. Set trigger: **Weekly** → choose **Monday** at your preferred time
5. Action: **Start a program**
6. Program: browse to `run_weekly_pipeline.bat` in your project folder
7. Start in: set to your project folder path (e.g. `C:\Users\YourName\zendesk-ticket-intelligence`)
8. Finish

The pipeline will now run automatically each week and the output will be ready in `outputs/`.

---

## How to Get a Zendesk API Token

1. Log in to your Zendesk account
2. Click your profile picture (top-right) → **Admin Center**
3. In the left sidebar, go to **Apps and Integrations** → **Zendesk API**
4. Under **Token Access**, make sure it is **Enabled**
5. Click **Add API token**
6. Give it a name (e.g. `AI Pipeline`) and copy the token
7. Paste it as `ZENDESK_API_TOKEN` in your `.env` file

> The token is only shown once. Copy it immediately and store it in your `.env` file.

---

## How to Get an OpenAI API Key

1. Go to [platform.openai.com](https://platform.openai.com)
2. Log in or create an account
3. Click your profile (top-right) → **API keys**
4. Click **Create new secret key**
5. Give it a name (e.g. `Zendesk Pipeline`) and copy the key
6. Paste it as `OPENAI_API_KEY` in your `.env` file

> You will need a funded OpenAI account. Running the pipeline on a typical week of tickets costs roughly $0.50–$3.00 depending on volume.

---

## Troubleshooting

**"Virtual environment not found" error when running the `.bat` file**
→ Run the setup script first: `powershell -ExecutionPolicy Bypass -File .\create_env.ps1`

**".env file not found" error**
→ Make sure you created `.env` (not `.env.example`) in the project root folder.

**401 Unauthorized from Zendesk**
→ Check that `ZENDESK_USER_EMAIL` and `ZENDESK_API_TOKEN` are correct in your `.env`. Make sure Token Access is enabled in Zendesk Admin Center.

**403 Forbidden from Zendesk**
→ The Zendesk user account doesn't have API access permission. Ask your Zendesk administrator.

**Warning: "config.json not found"**
→ Copy `config.example.json` to `config.json` and fill in your product and team names (Step 5 above).

**Pipeline is very slow**
→ This is normal for large ticket volumes. OpenAI processes tickets one by one with a short delay to avoid rate limits. A run with 500 tickets may take 20–30 minutes.

**Output files are empty or missing**
→ Check the log file in `logs/` — it records the exact error from each step.

---

## Project Structure (for reference)

```
zendesk-ticket-intelligence/
├── .env.example          ← Template for your credentials (copy to .env)
├── config.example.json   ← Template for your categories (copy to config.json)
├── run_weekly_pipeline.bat  ← Double-click to run the pipeline
├── create_env.ps1        ← One-time environment setup script
├── requirements.txt      ← Python package list
├── outputs/              ← All generated reports (gitignored)
├── logs/                 ← Run logs (gitignored)
└── src/
    ├── zendesk/          ← Ticket fetching from Zendesk
    ├── processing/       ← Text cleaning
    ├── ai/               ← AI analysis, clustering, reporting
    └── utils/            ← Shared helpers
```

---

## Security Notes

- Your `.env` and `config.json` files are **gitignored** — they will never be uploaded to GitHub
- Your Zendesk API token and OpenAI key stay on your local machine only
- Ticket data in `outputs/` is also gitignored — customer data is never committed

---

## License

Internal analytics tooling. Not for redistribution.
