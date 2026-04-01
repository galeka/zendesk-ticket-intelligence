
import json

PRODUCT_CATEGORIES = [
"Advance Score","AML Watchlist Profile","AML Watchlist Search","Bank Account Check","Blacklist Check",
"Capture","CKYC","Common Phone Number Detection","Credit Score 3.0","Credit Score cateB",
"Database ID Validation","Email Detection","Extended Telecom Score","Face Comparison","Face Search",
"Facebook Account Detection","Fraud Face","Fraud Score","Fraud Wall","Global Image Quality Check",
"Global Image Quality Check API","High-Risk List Check","ID Card Masking","ID Card OCR","ID Check",
"ID Credit EVAL Score CateA","ID Credit EVAL Score CateB","ID Forgery Detection","Identity Check",
"Identity Verification","IFSC Code Check","H5 Liveness Detection","Liveness detection SDK",
"Multi Platform Detection New","Multi Platform Score","Multi-Platform-Complex Detection",
"Multiplatform Score cateB","Non Product","OCR KK","OCR KTP","OCR NPWP","One Sentry",
"One Sentry Marketplace","OneStop Platform","Others","PAN Aadhaar Binding Check","PAN Status Check",
"Risky Faces","Social Media Detection","Tele Status Check","Telecom Authentication","Telecom ID Check",
"Telecom Score 3.0","Video KYC","Income Verification","User Authentication","Global ID Forgery Detection"
]

SERVICE_CATEGORIES = [
"Technical Support","Integration Support","Change Request","Data & Report Request",
"Billing & Invoice","Account & Access","Non-Product Inquiry"
]

OWNER_TEAMS = [
"Support Ops","Product","Engineering","Solutions/Implementation",
"Finance","Customer Success","BD/Sales","Security","Unknown"
]

SYSTEM_PROMPT = f"""
You are a senior support operations analyst for a fintech identity verification platform.

Return JSON with keys:
summary
product_category
service_category
root_cause
suggested_owner_team
"""

def build_user_prompt(ticket_text:str)->str:
    return f"Ticket text:\n{ticket_text}"

def parse_json_response(content:str)->dict:
    try:
        return json.loads(content)
    except:
        return {
            "summary":"parse_error",
            "product_category":"Others",
            "service_category":"Technical Support",
            "root_cause":"Unknown",
            "suggested_owner_team":"Unknown"
        }

def analyze_ticket(client,model,ticket_text:str)->dict:
    response = client.chat.completions.create(
        model=model,
        temperature=0,
        response_format={"type":"json_object"},
        messages=[
            {"role":"system","content":SYSTEM_PROMPT},
            {"role":"user","content":build_user_prompt(ticket_text)}
        ]
    )
    content = response.choices[0].message.content
    return parse_json_response(content)
