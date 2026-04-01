# AI Ticket Summarizer - Quickstart

Panduan singkat untuk setup dan menjalankan pipeline mingguan.

## Prerequisites

- Windows + PowerShell
- Python 3.11 atau lebih baru
- Akses Zendesk API
- OpenAI API key

## 1) Setup Environment

Jalankan dari root project:

`powershell -ExecutionPolicy Bypass -File .\create_env.ps1`

Script ini akan:
- membuat `venv` jika belum ada
- mengaktifkan virtual environment
- upgrade `pip`
- install dependency dari `requirements.txt`

## 2) Buat File `.env`

Salin `.env.example` ke `.env`, lalu ganti placeholder dengan kredensial asli. Isi minimal:

```env
ZENDESK_SUBDOMAIN=your_subdomain
ZENDESK_USER_EMAIL=your_email
ZENDESK_API_TOKEN=your_token
OPENAI_API_KEY=your_openai_key
```

## 3) Jalankan Pipeline

### Default (fetch data Zendesk)

`.\run_weekly_pipeline.bat`

atau eksplisit:

`.\run_weekly_pipeline.bat fetch`

### Tanpa fetch Zendesk (pakai data existing di `outputs`)

`.\run_weekly_pipeline.bat nofetch`

## Output

Semua output akan tersimpan di folder `outputs`, misalnya:
- `zendesk_tickets_YYYYweekWW.csv`
- `clean_tickets_YYYYweekWW.csv`
- `analyzed_tickets_YYYYweekWW.csv`
- `ticket_clusters_YYYYweekWW.csv`
- `root_cause_analysis_YYYYweekWW.md`
- `weekly_insight_report_YYYYweekWW.md`

## Troubleshooting Cepat

- Jika `.bat` error `Virtual environment belum ada`:
  - jalankan `create_env.ps1` dulu.
- Jika `.bat` error `.env tidak ditemukan`:
  - buat file `.env` di root project.
- Jika fetch Zendesk gagal `401/403`:
  - cek `ZENDESK_USER_EMAIL`, `ZENDESK_API_TOKEN`, dan permission API.
