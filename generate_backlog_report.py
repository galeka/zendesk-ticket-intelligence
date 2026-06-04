#!/usr/bin/env python3
"""
Backlog and Aging Ticket Weekly Report Generator
Advance.AI | Zendesk Ticket Statistics

Usage:
    python generate_backlog_report.py --mode sample
    python generate_backlog_report.py --mode existing
    python generate_backlog_report.py --mode fetch

Options:
    --mode        sample   : pakai data contoh (tidak perlu file/API)
                  existing : pakai CSV terbaru dari data/raw atau outputs/
                  fetch    : tarik data langsung dari Zendesk API
    --start-date  Tanggal awal periode (format: YYYY-MM-DD, default: 7 hari lalu)
    --end-date    Tanggal akhir periode (format: YYYY-MM-DD, default: hari ini)
    --output      Nama file output HTML (default: backlog_report_<tanggal>.html)
    --pic-map     Path ke file CSV pemetaan assignee_id -> nama (opsional)
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path


# ──────────────────────────────────────────────────────────────────────────────
# Dependency check
# ──────────────────────────────────────────────────────────────────────────────

def check_deps(mode: str) -> None:
    missing = []
    try:
        import pandas  # noqa: F401
    except ImportError:
        missing.append("pandas")

    if mode == "fetch":
        try:
            import requests  # noqa: F401
        except ImportError:
            missing.append("requests")
        try:
            from dotenv import dotenv_values  # noqa: F401
        except ImportError:
            missing.append("python-dotenv")

    if missing:
        print(f"[ERROR] Dependensi belum terinstall: {', '.join(missing)}")
        print(f"Jalankan: pip install {' '.join(missing)}")
        sys.exit(1)


# ──────────────────────────────────────────────────────────────────────────────
# Sample Data Generator
# ──────────────────────────────────────────────────────────────────────────────

def generate_sample_data(end_date: datetime) -> list[dict]:
    """Generate realistic sample ticket data."""
    start_sample = end_date - timedelta(days=60)

    # Sample PICs
    pics = [
        {"id": 101, "name": "Haikal Amrullah"},
        {"id": 102, "name": "Muhammad Zulfikar"},
        {"id": 103, "name": "Rowling"},
        {"id": 104, "name": "Cheeny Aban"},
        {"id": 105, "name": "Andri Setiawan"},
    ]

    tickets = []
    ticket_id = 10001

    # Generate ~30 tickets spread over 60 days
    import random
    random.seed(42)

    statuses_unsolved = ["pending", "open", "hold"]
    statuses_all = ["pending", "open", "hold", "solved", "closed"]

    for i in range(50):
        created_offset = random.randint(0, 55)
        updated_offset = random.randint(0, min(created_offset, 7))
        created_dt = start_sample + timedelta(days=created_offset)
        updated_dt = end_date - timedelta(days=updated_offset)

        if updated_dt < created_dt:
            updated_dt = created_dt + timedelta(days=1)
        if updated_dt > end_date:
            updated_dt = end_date

        pic = random.choice(pics)
        # Make most tickets pending (match screenshot)
        if i < 15:
            status = "pending"
            updated_dt = end_date - timedelta(days=random.randint(0, 6))
        elif i < 20:
            status = random.choice(["open", "hold"])
            updated_dt = end_date - timedelta(days=random.randint(0, 6))
        else:
            status = random.choice(["solved", "closed"])
            updated_dt = end_date - timedelta(days=random.randint(0, 14))

        tickets.append({
            "ticket_id": ticket_id,
            "subject": f"Sample ticket {ticket_id} - issue description",
            "status": status,
            "priority": random.choice(["normal", "high", "low", "urgent"]),
            "type": random.choice(["problem", "question", "incident", "task"]),
            "created_at": created_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "updated_at": updated_dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "assignee_id": pic["id"],
            "assignee_name": pic["name"],
            "via_channel": random.choice(["email", "web", "api"]),
            "tags": "",
            "requester_id": random.randint(200, 300),
            "organization_id": random.randint(1, 5),
        })
        ticket_id += 1

    return tickets


# ──────────────────────────────────────────────────────────────────────────────
# Load Existing Data
# ──────────────────────────────────────────────────────────────────────────────

def find_latest_csv(search_dirs: list[str]) -> str | None:
    """Find the most recently modified CSV file in the given directories."""
    candidates = []
    for d in search_dirs:
        p = Path(d)
        if p.exists():
            for f in p.glob("zendesk_tickets*.csv"):
                candidates.append((f.stat().st_mtime, str(f)))
    if not candidates:
        return None
    candidates.sort(reverse=True)
    return candidates[0][1]


def load_existing_data(pic_map_path: str | None = None) -> list[dict]:
    """Load tickets from existing CSV files."""
    import pandas as pd

    script_dir = Path(__file__).parent
    search_dirs = [
        str(script_dir / "outputs"),
        str(script_dir / "data" / "raw"),
        str(script_dir / "data" / "processed"),
    ]

    csv_path = find_latest_csv(search_dirs)
    if not csv_path:
        print("[ERROR] Tidak ditemukan file zendesk_tickets*.csv di folder outputs/, data/raw/, atau data/processed/")
        print("Coba gunakan mode 'sample' atau 'fetch' terlebih dahulu.")
        sys.exit(1)

    print(f"[INFO] Memuat data dari: {csv_path}")
    df = pd.read_csv(csv_path, dtype=str)
    df = df.fillna("")

    # Build PIC name mapping
    pic_map = {}
    if pic_map_path and Path(pic_map_path).exists():
        with open(pic_map_path, encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                pic_map[str(row.get("assignee_id", ""))] = row.get("name", "")
        print(f"[INFO] PIC map dimuat: {len(pic_map)} entri")

    # Try to find a users CSV alongside the tickets CSV
    tickets_dir = Path(csv_path).parent
    for user_file in tickets_dir.glob("*user*.csv"):
        try:
            udf = pd.read_csv(user_file, dtype=str).fillna("")
            if "id" in udf.columns and "name" in udf.columns:
                for _, row in udf.iterrows():
                    pic_map[str(row["id"])] = row["name"]
                print(f"[INFO] User map dari {user_file.name}: {len(pic_map)} entri")
                break
        except Exception:
            pass

    tickets = []
    for _, row in df.iterrows():
        row_dict = row.to_dict()
        assignee_id = str(row_dict.get("assignee_id", ""))
        assignee_name = pic_map.get(assignee_id, f"Agent-{assignee_id}" if assignee_id else "Unassigned")
        row_dict["assignee_name"] = assignee_name
        tickets.append(row_dict)

    print(f"[INFO] Total tiket dimuat: {len(tickets)}")
    return tickets


# ──────────────────────────────────────────────────────────────────────────────
# Fetch from Zendesk
# ──────────────────────────────────────────────────────────────────────────────

def load_zendesk_config() -> dict:
    from dotenv import dotenv_values

    script_dir = Path(__file__).parent
    env_path = script_dir / ".env"

    if not env_path.exists():
        print(f"[ERROR] File .env tidak ditemukan di: {env_path}")
        sys.exit(1)

    values = dotenv_values(str(env_path))
    subdomain = values.get("ZENDESK_SUBDOMAIN", "").strip()
    email = values.get("ZENDESK_USER_EMAIL", "").strip()
    token = values.get("ZENDESK_API_TOKEN", "").strip()

    if not subdomain:
        print("[ERROR] ZENDESK_SUBDOMAIN belum diisi di .env")
        sys.exit(1)
    if not email:
        print("[ERROR] ZENDESK_USER_EMAIL belum diisi di .env")
        sys.exit(1)
    if not token:
        print("[ERROR] ZENDESK_API_TOKEN belum diisi di .env")
        sys.exit(1)

    return {"subdomain": subdomain, "email": email, "token": token}


def zendesk_get(url: str, auth: tuple, timeout: int = 30) -> dict:
    import requests

    while True:
        resp = requests.get(url, auth=auth, timeout=timeout)
        if resp.status_code == 429:
            wait = int(resp.headers.get("Retry-After", "60"))
            print(f"  Rate limit. Menunggu {wait} detik...")
            time.sleep(wait)
            continue
        if resp.status_code == 401:
            print("[ERROR] 401 Unauthorized. Cek email dan API token di .env")
            sys.exit(1)
        if resp.status_code == 403:
            print("[ERROR] 403 Forbidden. Akun tidak punya izin API Zendesk.")
            sys.exit(1)
        resp.raise_for_status()
        return resp.json()


def fetch_zendesk_data(start_date: datetime, end_date: datetime) -> list[dict]:
    """Fetch tickets from Zendesk API for the given period + fetch user names."""
    import requests
    from requests.auth import HTTPBasicAuth

    config = load_zendesk_config()
    base_url = f"https://{config['subdomain']}.zendesk.com"
    auth = HTTPBasicAuth(f"{config['email']}/token", config["token"])

    # Test connection
    print("[INFO] Menguji koneksi ke Zendesk...")
    data = zendesk_get(f"{base_url}/api/v2/users/me.json", auth)
    me = data.get("user", {})
    print(f"[INFO] Login berhasil sebagai: {me.get('name')} | {me.get('email')}")

    # Fetch tickets using incremental export from start of year
    year = start_date.year
    start_unix = int(datetime(year, 1, 1, tzinfo=timezone.utc).timestamp())
    print(f"[INFO] Mengambil tiket sejak {year}-01-01 ...")

    tickets_raw = []
    url = f"{base_url}/api/v2/incremental/tickets/cursor.json?start_time={start_unix}&per_page=1000"

    while url:
        data = zendesk_get(url, auth, timeout=60)
        batch = data.get("tickets", [])
        tickets_raw.extend(batch)
        print(f"  Fetched {len(batch)} tiket | Total: {len(tickets_raw)}")
        has_more = data.get("meta", {}).get("has_more", False)
        next_url = data.get("links", {}).get("after")
        url = next_url if has_more and next_url else None

    print(f"[INFO] Total tiket dari Zendesk: {len(tickets_raw)}")

    # Collect unique assignee IDs
    assignee_ids = {str(t.get("assignee_id")) for t in tickets_raw if t.get("assignee_id")}

    # Fetch user names in batches of 100
    print(f"[INFO] Mengambil nama {len(assignee_ids)} agent...")
    user_map: dict[str, str] = {}

    id_list = list(assignee_ids)
    for i in range(0, len(id_list), 100):
        batch_ids = ",".join(id_list[i : i + 100])
        data = zendesk_get(f"{base_url}/api/v2/users/show_many.json?ids={batch_ids}", auth)
        for user in data.get("users", []):
            user_map[str(user["id"])] = user.get("name", f"Agent-{user['id']}")

    print(f"[INFO] Nama agent berhasil dimuat: {len(user_map)} entri")

    # Convert to unified dict format
    tickets = []
    for t in tickets_raw:
        assignee_id = str(t.get("assignee_id", ""))
        tickets.append({
            "ticket_id": t.get("id"),
            "subject": t.get("subject", ""),
            "status": (t.get("status") or "").lower(),
            "priority": t.get("priority", ""),
            "type": t.get("type", ""),
            "created_at": t.get("created_at", ""),
            "updated_at": t.get("updated_at", ""),
            "assignee_id": assignee_id,
            "assignee_name": user_map.get(assignee_id, f"Agent-{assignee_id}" if assignee_id else "Unassigned"),
            "via_channel": (t.get("via") or {}).get("channel", ""),
            "tags": ", ".join(t.get("tags", [])) if t.get("tags") else "",
            "requester_id": t.get("requester_id", ""),
            "organization_id": t.get("organization_id", ""),
        })

    return tickets


# ──────────────────────────────────────────────────────────────────────────────
# Statistics Calculator
# ──────────────────────────────────────────────────────────────────────────────

def parse_dt(dt_str: str) -> datetime | None:
    """Parse ISO datetime string to datetime (UTC-aware)."""
    if not dt_str:
        return None
    s = dt_str.strip()
    for fmt in (
        "%Y-%m-%dT%H:%M:%SZ",        # 2026-04-28T12:00:00Z
        "%Y-%m-%dT%H:%M:%S+00:00",   # 2026-04-28T12:00:00+00:00
        "%Y-%m-%dT%H:%M:%S",         # 2026-04-28T12:00:00
        "%Y-%m-%d %H:%M:%S",         # 2026-04-28 12:00:00
        "%Y-%m-%d",                  # 2026-04-28
    ):
        try:
            dt = datetime.strptime(s, fmt)
            return dt.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    # Last resort: try just the date part
    try:
        dt = datetime.strptime(s[:10], "%Y-%m-%d")
        return dt.replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    return None


UNSOLVED_STATUSES = {"new", "open", "pending", "hold"}
SOLVED_STATUSES = {"solved", "closed"}


def calculate_stats(
    tickets: list[dict],
    start_date: datetime,
    end_date: datetime,
) -> dict:
    """
    Calculate weekly backlog statistics:
    - Unsolved tickets as of end_date
    - Tickets updated in the [start_date, end_date] period
    - Status breakdown
    - Unsolved per PIC
    """

    # Normalize dates to UTC midnight
    start_dt = start_date.replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=timezone.utc)
    end_dt = end_date.replace(hour=23, minute=59, second=59, microsecond=0, tzinfo=timezone.utc)

    # ── 1. Unsolved tickets as of end_date ───────────────────────────────────
    unsolved_tickets = []
    for t in tickets:
        status = str(t.get("status", "")).strip().lower()
        if status not in UNSOLVED_STATUSES:
            continue
        # Ticket must have been created on or before end_date
        created = parse_dt(str(t.get("created_at", "")))
        if created and created > end_dt:
            continue
        unsolved_tickets.append(t)

    # Status breakdown for unsolved
    status_breakdown: dict[str, int] = {}
    for t in unsolved_tickets:
        status = str(t.get("status", "unknown")).strip().lower().capitalize()
        status_breakdown[status] = status_breakdown.get(status, 0) + 1

    # PIC breakdown for unsolved
    pic_breakdown: dict[str, int] = {}
    for t in unsolved_tickets:
        name = str(t.get("assignee_name", "Unassigned")).strip()
        if not name:
            name = "Unassigned"
        pic_breakdown[name] = pic_breakdown.get(name, 0) + 1
    # Sort by count descending
    pic_sorted = sorted(pic_breakdown.items(), key=lambda x: x[1], reverse=True)

    # ── 2. Updated tickets in period ────────────────────────────────────────
    updated_in_period = []
    for t in tickets:
        updated = parse_dt(str(t.get("updated_at", "")))
        if updated and start_dt <= updated <= end_dt:
            updated_in_period.append(t)

    solved_in_period = [
        t for t in updated_in_period
        if str(t.get("status", "")).strip().lower() in SOLVED_STATUSES
    ]

    # Status breakdown for updated-in-period tickets (unsolved ones)
    period_unsolved = [
        t for t in updated_in_period
        if str(t.get("status", "")).strip().lower() in UNSOLVED_STATUSES
    ]
    period_status_breakdown: dict[str, int] = {}
    for t in period_unsolved:
        status = str(t.get("status", "unknown")).strip().lower().capitalize()
        period_status_breakdown[status] = period_status_breakdown.get(status, 0) + 1

    return {
        "end_date": end_dt,
        "start_date": start_dt,
        "total_unsolved": len(unsolved_tickets),
        "status_breakdown": dict(sorted(status_breakdown.items())),
        "pic_breakdown": pic_sorted,
        "total_updated_in_period": len(updated_in_period),
        "total_solved_in_period": len(solved_in_period),
        "period_status_breakdown": dict(sorted(period_status_breakdown.items())),
    }


# ──────────────────────────────────────────────────────────────────────────────
# CSV Dump
# ──────────────────────────────────────────────────────────────────────────────

def dump_csv(tickets: list[dict], stats: dict, out_dir: Path, date_suffix: str) -> dict[str, Path]:
    """
    Dump 4 CSV files ke out_dir:
      backlog_raw_<suffix>.csv          – semua tiket yang di-load/fetch
      backlog_unsolved_<suffix>.csv     – tiket unsolved per end_date
      backlog_updated_<suffix>.csv      – tiket yang diupdate dalam periode
      backlog_summary_<suffix>.csv      – ringkasan statistik (PIC + status)
    Returns dict nama -> Path.
    """
    import csv as csv_mod

    out_dir.mkdir(parents=True, exist_ok=True)
    files: dict[str, Path] = {}

    # Kolom yang ditulis (urutan tetap, field kosong → "")
    TICKET_FIELDS = [
        "ticket_id", "subject", "status", "priority", "type",
        "created_at", "updated_at", "via_channel",
        "assignee_id", "assignee_name", "requester_id", "organization_id",
        "tags",
    ]

    def write_tickets(path: Path, rows: list[dict]) -> None:
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv_mod.DictWriter(f, fieldnames=TICKET_FIELDS, extrasaction="ignore")
            writer.writeheader()
            for row in rows:
                writer.writerow({k: row.get(k, "") for k in TICKET_FIELDS})

    start_dt = stats["start_date"]
    end_dt   = stats["end_date"]

    # ── 1. Raw (semua tiket) ──────────────────────────────────────────────────
    raw_path = out_dir / f"backlog_raw_{date_suffix}.csv"
    write_tickets(raw_path, tickets)
    files["raw"] = raw_path

    # ── 2. Unsolved per end_date ──────────────────────────────────────────────
    unsolved = []
    for t in tickets:
        status = str(t.get("status", "")).strip().lower()
        if status not in UNSOLVED_STATUSES:
            continue
        created = parse_dt(str(t.get("created_at", "")))
        if created and created > end_dt:
            continue
        unsolved.append(t)

    unsolved_path = out_dir / f"backlog_unsolved_{date_suffix}.csv"
    write_tickets(unsolved_path, unsolved)
    files["unsolved"] = unsolved_path

    # ── 3. Updated dalam periode ──────────────────────────────────────────────
    updated = [
        t for t in tickets
        if (lambda u: u and start_dt <= u <= end_dt)(parse_dt(str(t.get("updated_at", ""))))
    ]
    updated_path = out_dir / f"backlog_updated_{date_suffix}.csv"
    write_tickets(updated_path, updated)
    files["updated"] = updated_path

    # ── 4. Summary (status + PIC breakdown) ──────────────────────────────────
    summary_path = out_dir / f"backlog_summary_{date_suffix}.csv"
    with open(summary_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv_mod.writer(f)

        writer.writerow(["# Periode", start_dt.strftime("%Y-%m-%d"), "s/d", end_dt.strftime("%Y-%m-%d")])
        writer.writerow([])

        writer.writerow(["## Unsolved Ticket by Status", f"(per {end_dt.strftime('%d %b %Y')})"])
        writer.writerow(["Status", "Total"])
        for status, count in stats["status_breakdown"].items():
            writer.writerow([status, count])
        writer.writerow(["TOTAL", stats["total_unsolved"]])
        writer.writerow([])

        writer.writerow(["## Updated Ticket in Period"])
        writer.writerow(["Metric", "Total"])
        writer.writerow(["Tickets Updated", stats["total_updated_in_period"]])
        writer.writerow(["Solved in Period", stats["total_solved_in_period"]])
        writer.writerow([])

        writer.writerow(["## Period Status Breakdown (Unsolved)"])
        writer.writerow(["Status", "Total"])
        for status, count in stats["period_status_breakdown"].items():
            writer.writerow([status, count])
        writer.writerow([])

        writer.writerow(["## Unsolved Ticket per PIC"])
        writer.writerow(["Name", "Total"])
        for name, count in stats["pic_breakdown"]:
            writer.writerow([name, count])

    files["summary"] = summary_path
    return files


# ──────────────────────────────────────────────────────────────────────────────
# HTML Report Generator
# ──────────────────────────────────────────────────────────────────────────────

def fmt_date(dt: datetime, short: bool = False) -> str:
    months_id = {
        1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "Mei",
        6: "Jun", 7: "Jul", 8: "Agu", 9: "Sep", 10: "Okt",
        11: "Nov", 12: "Des",
    }
    if short:
        return f"{dt.day} {months_id[dt.month]} {dt.year}"
    months_en = {
        1: "January", 2: "February", 3: "March", 4: "April", 5: "May",
        6: "June", 7: "July", 8: "August", 9: "September", 10: "October",
        11: "November", 12: "December",
    }
    return f"{dt.day} {months_en[dt.month]} {dt.year}"


def build_status_rows(breakdown: dict[str, int]) -> str:
    if not breakdown:
        return '<tr><td colspan="2" style="text-align:center;color:#888;">–</td></tr>'
    rows = ""
    for status, count in breakdown.items():
        rows += f"<tr><td>{status}</td><td>{count}</td></tr>"
    return rows


def build_pic_rows(pic_sorted: list[tuple[str, int]]) -> str:
    if not pic_sorted:
        return '<tr><td colspan="2" style="text-align:center;color:#888;">Tidak ada data</td></tr>'
    rows = ""
    for i, (name, count) in enumerate(pic_sorted):
        bg = "#eef2ff" if i % 2 == 0 else "#ffffff"
        rows += f'<tr style="background:{bg}"><td>{name}</td><td style="text-align:center;font-weight:600;">{count}</td></tr>'
    return rows


def generate_html(stats: dict, mode_label: str) -> str:
    end_dt = stats["end_date"]
    start_dt = stats["start_date"]

    end_str = fmt_date(end_dt, short=True)
    start_str = fmt_date(start_dt, short=True)
    generated_at = datetime.now().strftime("%d %b %Y %H:%M")

    status_rows = build_status_rows(stats["status_breakdown"])
    period_status_rows = build_status_rows(stats["period_status_breakdown"])
    pic_rows = build_pic_rows(stats["pic_breakdown"])

    # ── unsolved total row ──
    total_unsolved = stats["total_unsolved"]
    total_updated = stats["total_updated_in_period"]
    total_solved_period = stats["total_solved_in_period"]

    html = f"""<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Backlog & Aging Ticket Report – {end_str}</title>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}

    body {{
      font-family: 'Segoe UI', Arial, sans-serif;
      background: #f0f2f5;
      color: #1a1a2e;
      min-height: 100vh;
      padding: 24px;
    }}

    /* ── Page wrapper ── */
    .page {{
      max-width: 960px;
      margin: 0 auto;
      background: #ffffff;
      border-radius: 12px;
      overflow: hidden;
      box-shadow: 0 4px 24px rgba(0,0,0,0.10);
    }}

    /* ── Header ── */
    .header {{
      background: #1e3a5f;
      padding: 24px 32px 20px;
      display: flex;
      align-items: center;
      gap: 16px;
    }}
    .logo-box {{
      background: #4ade80;
      border-radius: 8px;
      width: 44px; height: 44px;
      display: flex; align-items: center; justify-content: center;
      font-weight: 900; font-size: 18px; color: #1e3a5f;
      flex-shrink: 0;
    }}
    .header-text h1 {{
      color: #ffffff;
      font-size: 24px;
      font-weight: 700;
      letter-spacing: -0.3px;
    }}
    .header-text .subtitle {{
      color: #94b8d9;
      font-size: 13px;
      margin-top: 2px;
    }}

    /* ── Meta bar ── */
    .meta-bar {{
      background: #f7f9fc;
      border-bottom: 1px solid #e0e7ef;
      padding: 8px 32px;
      font-size: 12px;
      color: #64748b;
      display: flex;
      justify-content: space-between;
    }}

    /* ── Content ── */
    .content {{ padding: 28px 32px 32px; }}

    /* ── Divider ── */
    .divider {{
      height: 3px;
      background: linear-gradient(90deg, #e63946 0%, #e63946 30%, transparent 100%);
      border-radius: 2px;
      margin: 24px 0;
    }}

    /* ── Top section: two columns ── */
    .top-section {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 24px;
    }}

    /* ── Section title ── */
    .section-title {{
      font-size: 15px;
      font-weight: 700;
      color: #1e3a5f;
      margin-bottom: 14px;
    }}

    /* ── Summary box (Total Unsolved) ── */
    .summary-box {{
      background: #1e3a5f;
      border-radius: 8px;
      display: flex;
      align-items: stretch;
      overflow: hidden;
      margin-bottom: 14px;
    }}
    .summary-box .label {{
      background: #2d5282;
      color: #ffffff;
      font-size: 13px;
      font-weight: 600;
      padding: 12px 16px;
      flex: 1;
    }}
    .summary-box .value {{
      background: #4a90d9;
      color: #ffffff;
      font-size: 20px;
      font-weight: 800;
      padding: 12px 24px;
      display: flex;
      align-items: center;
      min-width: 60px;
      justify-content: center;
    }}

    /* ── Metric cards (period) ── */
    .metric-cards {{
      display: flex;
      gap: 16px;
      margin-bottom: 16px;
    }}
    .metric-card {{
      flex: 1;
      text-align: center;
      background: #f0f6ff;
      border-radius: 8px;
      padding: 14px 8px 10px;
      border: 1px solid #dbeafe;
    }}
    .metric-card .mc-label {{
      font-size: 11px;
      color: #64748b;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.5px;
      margin-bottom: 6px;
    }}
    .metric-card .mc-value {{
      font-size: 32px;
      font-weight: 800;
      color: #1e3a5f;
    }}
    .metric-card.solved .mc-value {{ color: #16a34a; }}

    /* ── Data table ── */
    .data-table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 13px;
    }}
    .data-table thead tr {{
      background: #1e3a5f;
    }}
    .data-table thead th {{
      color: #ffffff;
      font-weight: 600;
      padding: 10px 14px;
      text-align: left;
    }}
    .data-table tbody tr:nth-child(odd)  {{ background: #eef2ff; }}
    .data-table tbody tr:nth-child(even) {{ background: #ffffff; }}
    .data-table tbody td {{
      padding: 9px 14px;
      border-bottom: 1px solid #e8edf5;
    }}

    /* ── PIC section ── */
    .pic-section {{
      margin-top: 8px;
    }}
    .pic-title {{
      text-align: center;
      font-size: 16px;
      font-weight: 700;
      color: #1e3a5f;
      margin-bottom: 14px;
    }}
    .pic-table-wrap {{
      max-width: 520px;
      margin: 0 auto;
    }}
    .pic-table {{
      width: 100%;
      border-collapse: collapse;
      font-size: 13.5px;
      border-radius: 8px;
      overflow: hidden;
      box-shadow: 0 2px 8px rgba(0,0,0,0.07);
    }}
    .pic-table thead tr {{ background: #1e3a5f; }}
    .pic-table thead th {{
      color: #ffffff;
      font-weight: 600;
      padding: 11px 20px;
      text-align: left;
    }}
    .pic-table thead th:last-child {{ text-align: center; }}
    .pic-table tbody td {{
      padding: 10px 20px;
      border-bottom: 1px solid #e8edf5;
    }}

    /* ── Footer ── */
    .footer {{
      text-align: center;
      padding: 14px 32px 20px;
      font-size: 12px;
      color: #94a3b8;
      border-top: 1px solid #e8edf5;
    }}

    @media (max-width: 640px) {{
      .top-section {{ grid-template-columns: 1fr; }}
      body {{ padding: 12px; }}
      .content {{ padding: 20px 16px; }}
    }}
  </style>
</head>
<body>
<div class="page">

  <!-- Header -->
  <div class="header">
    <div class="logo-box">A</div>
    <div class="header-text">
      <h1>Backlog and Aging Ticket on Zendesk</h1>
      <div class="subtitle">Weekly Report · Data source: {mode_label}</div>
    </div>
  </div>

  <!-- Meta bar -->
  <div class="meta-bar">
    <span>Generated: {generated_at}</span>
    <span>Periode: {start_str} – {end_str}</span>
  </div>

  <div class="content">

    <!-- Red divider -->
    <div class="divider"></div>

    <!-- Top: two columns -->
    <div class="top-section">

      <!-- Left: Unsolved as of end date -->
      <div>
        <div class="section-title">Ticket Status by {end_str}</div>

        <div class="summary-box">
          <div class="label">Total Unsolved Ticket</div>
          <div class="value">{total_unsolved}</div>
        </div>

        <table class="data-table">
          <thead>
            <tr><th>Status</th><th>Total</th></tr>
          </thead>
          <tbody>
            {status_rows}
          </tbody>
        </table>
      </div>

      <!-- Right: Updated in period -->
      <div>
        <div class="section-title">Updated Ticket between {start_str} &ndash; {end_str}</div>

        <div class="metric-cards">
          <div class="metric-card">
            <div class="mc-label">Tickets Updated</div>
            <div class="mc-value">{total_updated}</div>
          </div>
          <div class="metric-card solved">
            <div class="mc-label">Solved Tickets</div>
            <div class="mc-value">{total_solved_period}</div>
          </div>
        </div>

        <table class="data-table">
          <thead>
            <tr><th>Status</th><th>Total</th></tr>
          </thead>
          <tbody>
            {period_status_rows}
          </tbody>
        </table>
      </div>

    </div><!-- /top-section -->

    <!-- Divider -->
    <div class="divider"></div>

    <!-- Bottom: PIC breakdown -->
    <div class="pic-section">
      <div class="pic-title">Unsolved Ticket per PIC</div>
      <div class="pic-table-wrap">
        <table class="pic-table">
          <thead>
            <tr><th>Name</th><th>Total</th></tr>
          </thead>
          <tbody>
            {pic_rows}
          </tbody>
        </table>
      </div>
    </div>

  </div><!-- /content -->

  <div class="footer">ADVANCE.AI &nbsp;·&nbsp; Zendesk Ticket Intelligence</div>
</div>
</body>
</html>"""

    return html


# ──────────────────────────────────────────────────────────────────────────────
# Main
# ──────────────────────────────────────────────────────────────────────────────

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate Backlog & Aging Ticket weekly HTML report",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Contoh:
  python generate_backlog_report.py --mode sample
  python generate_backlog_report.py --mode existing --start-date 2026-04-25 --end-date 2026-05-01
  python generate_backlog_report.py --mode fetch --end-date 2026-05-01
  python generate_backlog_report.py --mode existing --pic-map data/agents.csv
        """,
    )
    parser.add_argument(
        "--mode",
        choices=["sample", "existing", "fetch"],
        default="sample",
        help="Mode sumber data: sample | existing | fetch (default: sample)",
    )
    parser.add_argument(
        "--start-date",
        type=str,
        default=None,
        help="Tanggal awal periode YYYY-MM-DD (default: 7 hari sebelum end-date)",
    )
    parser.add_argument(
        "--end-date",
        type=str,
        default=None,
        help="Tanggal akhir periode YYYY-MM-DD (default: hari ini)",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="Nama file output HTML (default: outputs/backlog_report_<YYYYMMDD>.html)",
    )
    parser.add_argument(
        "--pic-map",
        type=str,
        default=None,
        help="Path ke CSV pemetaan assignee_id,name untuk mode 'existing'",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    # ── Dates ──────────────────────────────────────────────────────────────
    today = datetime.now(tz=timezone.utc)

    if args.end_date:
        try:
            end_date = datetime.strptime(args.end_date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        except ValueError:
            print(f"[ERROR] Format --end-date tidak valid: {args.end_date}. Gunakan YYYY-MM-DD")
            sys.exit(1)
    else:
        end_date = today

    if args.start_date:
        try:
            start_date = datetime.strptime(args.start_date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        except ValueError:
            print(f"[ERROR] Format --start-date tidak valid: {args.start_date}. Gunakan YYYY-MM-DD")
            sys.exit(1)
    else:
        start_date = end_date - timedelta(days=6)

    print(f"\n{'='*52}")
    print(f"  Backlog & Aging Ticket Report Generator")
    print(f"{'='*52}")
    print(f"  Mode      : {args.mode.upper()}")
    print(f"  Periode   : {start_date.strftime('%Y-%m-%d')} s/d {end_date.strftime('%Y-%m-%d')}")
    print(f"{'='*52}\n")

    # ── Check deps & load data ──────────────────────────────────────────────
    check_deps(args.mode)

    if args.mode == "sample":
        print("[INFO] Menggunakan data sampel...")
        tickets = generate_sample_data(end_date)
        mode_label = "Sample Data"
    elif args.mode == "existing":
        print("[INFO] Memuat data dari file CSV yang ada...")
        tickets = load_existing_data(args.pic_map)
        mode_label = "Existing CSV"
    else:  # fetch
        print("[INFO] Mengambil data dari Zendesk API...")
        tickets = fetch_zendesk_data(start_date, end_date)
        mode_label = "Zendesk API (Live)"

    # ── Output dir ──────────────────────────────────────────────────────────
    script_dir = Path(__file__).parent
    out_dir = script_dir / "outputs"
    out_dir.mkdir(parents=True, exist_ok=True)
    date_suffix = end_date.strftime("%Y%m%d")

    # ── Calculate stats ─────────────────────────────────────────────────────
    print("[INFO] Menghitung statistik...")
    stats = calculate_stats(tickets, start_date, end_date)

    print(f"\n── Hasil Kalkulasi ──────────────────────────────")
    print(f"  Total unsolved (per {end_date.strftime('%d %b %Y')}) : {stats['total_unsolved']}")
    print(f"  Updated dalam periode                          : {stats['total_updated_in_period']}")
    print(f"  Solved dalam periode                           : {stats['total_solved_in_period']}")
    print(f"  Breakdown status (unsolved): {stats['status_breakdown']}")
    print(f"  PICs ({len(stats['pic_breakdown'])}): {dict(stats['pic_breakdown'][:5])}")

    # ── Dump CSV ─────────────────────────────────────────────────────────────
    print("\n[INFO] Menyimpan CSV raw data...")
    csv_files = dump_csv(tickets, stats, out_dir, date_suffix)
    for label, path in csv_files.items():
        print(f"  💾  [{label}] {path.name}")

    # ── Generate HTML ───────────────────────────────────────────────────────
    print("\n[INFO] Membuat HTML report...")
    html = generate_html(stats, mode_label)

    # ── Output path ─────────────────────────────────────────────────────────
    if args.output:
        out_path = Path(args.output)
    else:
        filename = f"backlog_report_{date_suffix}.html"
        out_path = out_dir / filename

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")

    print(f"\n{'='*52}")
    print(f"  ✅  Semua file berhasil dibuat di outputs/")
    print(f"{'='*52}")
    print(f"  📊  backlog_raw_{date_suffix}.csv       ← semua tiket")
    print(f"  🔴  backlog_unsolved_{date_suffix}.csv  ← tiket belum selesai")
    print(f"  🔄  backlog_updated_{date_suffix}.csv   ← diupdate dalam periode")
    print(f"  📋  backlog_summary_{date_suffix}.csv   ← ringkasan statistik")
    print(f"  🌐  backlog_report_{date_suffix}.html   ← laporan visual")
    print(f"{'='*52}\n")


if __name__ == "__main__":
    main()
