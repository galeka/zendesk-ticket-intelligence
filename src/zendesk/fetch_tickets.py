import os
import time
from datetime import datetime, timezone

import pandas as pd
import requests
from dotenv import dotenv_values
from requests.auth import HTTPBasicAuth

from src.utils.pipeline_io import get_suffix_from_env, build_output_path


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

    year = int(os.getenv("FETCH_YEAR", "2025"))
    start_date = f"{year}-01-01"
    start_time_unix = to_unix_time(start_date)

    print("Testing Zendesk connection...")
    test_connection(base_url, auth)

    print(f"Fetching tickets from: {start_date} UTC")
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

    output_file = build_output_path("zendesk_tickets", suffix, "csv")
    df.to_csv(output_file, index=False, encoding="utf-8-sig")

    print(f"Done. Total tickets saved: {len(df)}")
    print(f"File saved at: {output_file}")


if __name__ == "__main__":
    main()
