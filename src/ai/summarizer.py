
import json
import os
from pathlib import Path

_CONFIG_PATH = Path(__file__).resolve().parents[2] / "config.json"
_EXAMPLE_PATH = Path(__file__).resolve().parents[2] / "config.example.json"

_DEFAULT_SERVICE_CATEGORIES = [
    "Technical Support", "Integration Support", "Change Request",
    "Data & Report Request", "Billing & Invoice", "Account & Access",
    "Non-Product Inquiry",
]
_DEFAULT_OWNER_TEAMS = [
    "Support Ops", "Product", "Engineering", "Solutions/Implementation",
    "Finance", "Customer Success", "BD/Sales", "Security", "Unknown",
]


def _load_pipeline_config() -> dict:
    if _CONFIG_PATH.exists():
        with open(_CONFIG_PATH, encoding="utf-8") as f:
            return json.load(f)

    print(
        f"[WARNING] config.json not found at {_CONFIG_PATH}. "
        "Copy config.example.json to config.json and fill in your products and teams. "
        "Using default values for now."
    )
    if _EXAMPLE_PATH.exists():
        with open(_EXAMPLE_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {}


_cfg = _load_pipeline_config()

PRODUCT_CATEGORIES: list[str] = _cfg.get("product_categories", ["Others"])
SERVICE_CATEGORIES: list[str] = _cfg.get("service_categories", _DEFAULT_SERVICE_CATEGORIES)
OWNER_TEAMS: list[str] = _cfg.get("owner_teams", _DEFAULT_OWNER_TEAMS)


SYSTEM_PROMPT = f"""
You are a senior support operations analyst for a fintech identity verification platform.

Return JSON with keys:
summary
product_category
service_category
root_cause
suggested_owner_team

For product_category, you MUST pick exactly one value from this list:
{PRODUCT_CATEGORIES}
If no product matches, use "Others".

For service_category, pick from: {SERVICE_CATEGORIES}
For suggested_owner_team, pick from: {OWNER_TEAMS}
"""

def build_user_prompt(ticket_text: str) -> str:
    return f"Ticket text:\n{ticket_text}"

def parse_json_response(content: str) -> dict:
    try:
        return json.loads(content)
    except Exception:
        return {
            "summary": "parse_error",
            "product_category": "Others",
            "service_category": "Technical Support",
            "root_cause": "Unknown",
            "suggested_owner_team": "Unknown",
        }

def analyze_ticket(client, model, ticket_text: str) -> dict:
    response = client.chat.completions.create(
        model=model,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(ticket_text)},
        ],
    )
    content = response.choices[0].message.content
    return parse_json_response(content)
