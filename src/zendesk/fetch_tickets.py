import os
import time
from datetime import datetime, timezone

import pandas as pd
import requests
from dotenv import dotenv_values
from requests.auth import HTTPBasicAuth

from src.utils.pipeline_io import (
    build_output_path,
    filter_by_date_range,
    format_date_range_label,
    get_date_range_from_env,
    get_suffix_from_env,
)


def load_config() -> dict:
    env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".env")
    values = dotenv_values(env_path)

    subdomain = values.get("ZENDESK_SUBDOMAIN")
    email = values.get("ZENDESK_USER_EMAIL")
    token = values.get("ZENDESK_API_TOKEN")

    if not subdomain:
        raise ValueError("ZENDESK_SUBDOMAIN is not set in .env")
    if not email:
        raise ValueError("ZENDESK_USER_EMAIL is not set in .env")
    if not token:
        raise ValueError("ZENDESK_API_TOKEN is not set in .env")

    return {
        "subdomain": subdomain,
        "email": email,
        "token": token,
    }


def build_auth(email: str, token: str) -> HTTPBasicAuth:
    return HTTPBasicAuth(f"{email}/token", token)


def test_connection(base_url: str, auth: HTTPBasicAuth) -> None:
    url = f"{base_url}/api/v2/users/me.json"
    response = requests.get(url, auth=auth, timeout=30)

    if response.status_code == 401:
        raise PermissionError("401 Unauthorized. Check your email, token, or auth format.")
    if response.status_code == 403:
        raise PermissionError("403 Forbidden. This account does not have API access.")

    response.raise_for_status()
    user = response.json().get("user", {})
    print(f"Connection successful. Logged in as: {user.get('name')} | {user.get('email')}")


def to_unix_time(date_str: str) -> int:
    dt = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    return int(dt.timestamp())


def fetch_incremental_tickets(base_url: str, auth: HTTPBasicAuth, start_time_unix: int, per_page: int = 1000) -> list[dict]:
    tickets: list[dict] = []
    url = f"{base_url}/api/v2/incremental/tickets/cursor.json?start_time={start_time_unix}&per_page={per_page}"

    while url:
        response = requests.get(url, auth=auth, timeout=60)

        if response.status_code == 429:
            retry_after = int(response.headers.get("Retry-After", "60"))
            print(f"Rate limit hit. Waiting {retry_after} seconds...")
            time.sleep(retry_after)
            continue

        if response.status_code == 401:
            raise PermissionError("401 Unauthorized. Check your email and API token.")
        if response.status_code == 403:
            raise PermissionError("403 Forbidden. Check Zendesk account permissions.")

        response.raise_for_status()
        data = response.json()

        batch = data.get("tickets", [])
        tickets.extend(batch)
        print(f"Fetched {len(batch)} tickets. Total: {len(tickets)}")

        has_more = data.get("meta", {}).get("has_more", False)
        next_url = data.get("links", {}).get("after")

        if has_more and next_url:
            url = next_url
        else:
            url = None

    return tickets


def tickets_to_dataframe(tickets: list[dict]) -> pd.DataFrame:
    rows = []

    for ticket in tickets:
        rows.append(
            {
                "ticket_id": ticket.get("id"),
                "subject": ticket.get("subject"),
                "description": ticket.get("description"),
                "status": ticket.get("status"),
                "priority": ticket.get("priority"),
                "type": ticket.get("type"),
                "created_at": ticket.get("created_at"),
                "updated_at": ticket.get("updated_at"),
                "via_channel": (ticket.get("via") or {}).get("channel"),
                "tags": ", ".join(ticket.get("tags", [])) if ticket.get("tags") else "",
                "requester_id": ticket.get("requester_id"),
                "assignee_id": ticket.get("assignee_id"),
                "organization_id": ticket.get("organization_id"),
            }
        )

    return pd.DataFrame(rows)


def main() -> None:
    suffix = get_suffix_from_env()
    config = load_config()

    base_url = f"https://{config['subdomain']}.zendesk.com"
    auth = build_auth(config["email"], config["token"])

    # Prioritaskan FILTER_START_DATE jika di-set, fallback ke FETCH_YEAR
    filter_start, filter_end = get_date_range_from_env()

    if filter_start is not None:
        fetch_start_str = str(filter_start)
    else:
        year = int(os.getenv("FETCH_YEAR", "2025"))
        fetch_start_str = f"{year}-01-01"

    start_time_unix = to_unix_time(fetch_start_str)

    period_label = format_date_range_label(filter_start, filter_end)
    print("Tes koneksi ke Zendesk...")
    test_connection(base_url, auth)

    print(f"Mulai tarik tiket sejak : {fetch_start_str} UTC")
    if filter_end is not None:
        print(f"Filter sampai          : {filter_end} (diterapkan setelah fetch)")
    tickets = fetch_incremental_tickets(
        base_url=base_url,
        auth=auth,
        start_time_unix=start_time_unix,
        per_page=1000,
    )

    if not tickets:
        print("No tickets found.")
        return

    df = tickets_to_dataframe(tickets)
    print(f"Total tiket dari Zendesk: {len(df)}")

    # Terapkan date range filter (terutama end_date, karena Zendesk incremental
    # API tidak mendukung filter end_date secara native)
    if filter_start is not None or filter_end is not None:
        df = filter_by_date_range(df, start_date=filter_start, end_date=filter_end)
        print(f"Tiket setelah filter periode '{period_label}': {len(df)}")

    if df.empty:
        print(f"Tidak ada tiket dalam periode {period_label}.")
        return

    output_file = build_output_path("zendesk_tickets", suffix, "csv")
    df.to_csv(output_file, index=False, encoding="utf-8-sig")

    print(f"Done. Total tickets saved: {len(df)}")
    print(f"File saved at: {output_file}")


if __name__ == "__main__":
    main()
