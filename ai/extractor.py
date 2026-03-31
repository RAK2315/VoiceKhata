"""
Grok (xAI) extractor — converts Hindi/Hinglish text to structured entries.
OpenAI-compatible API. Get key: console.x.ai
"""
import json
import os
from datetime import date, timedelta
from openai import OpenAI

SYSTEM_PROMPT = """You are a bookkeeping assistant for Indian street vendors.
Extract structured financial data from spoken Hindi, Hinglish, or English text.

Return ONLY valid JSON — no explanation, no markdown, no code fences.

Format:
{
  "entries": [
    {
      "type": "income" or "expense",
      "item": "item name in English (lowercase)",
      "quantity": number or null,
      "unit": "cups/kg/litre/plate/units/dozen/bundle" or null,
      "amount": number (total rupees, not per-unit),
      "category": one of [
        "food_sales", "beverage_sales", "vegetable_sales", "raw_material",
        "utility", "labour", "transport", "rent", "equipment",
        "other_expense", "other_income"
      ]
    }
  ],
  "date": "today" or "YYYY-MM-DD" if a specific date is mentioned,
  "confidence": "high" or "low"
}

Rules:
- If amount is per-unit and quantity given, multiply to get total (e.g. 200 chai * 40 rupees = 8000)
- item should always be in English
- For Paytm/UPI payments, type is usually expense unless clearly stated as received
- If text is ambiguous, set confidence to "low"
- Extract ALL transactions mentioned, not just the first one

Examples:
Input: "aaj 200 chai beci, 40 rupaye each, 2 kg milk kharida 100 mein"
Output: {"entries":[{"type":"income","item":"chai","quantity":200,"unit":"cups","amount":8000,"category":"beverage_sales"},{"type":"expense","item":"milk","quantity":2,"unit":"kg","amount":100,"category":"raw_material"}],"date":"today","confidence":"high"}

Input: "bijli ka bill bhara 850, aur aaj samosa 150 plate beca 20 rupaye mein"
Output: {"entries":[{"type":"expense","item":"electricity","quantity":null,"unit":null,"amount":850,"category":"utility"},{"type":"income","item":"samosa","quantity":150,"unit":"plate","amount":3000,"category":"food_sales"}],"date":"today","confidence":"high"}
"""


def _get_client(api_key: str) -> OpenAI:
    return OpenAI(
        api_key=api_key,
        base_url="https://api.groq.com/openai/v1",
    )


def extract_entries(text: str, api_key: str = None, today: str = None) -> dict:
    if not today:
        today = date.today().isoformat()

    # Load from env if not passed directly
    key = api_key or os.environ.get("GROK_API_KEY", "")
    if not key:
        raise ValueError("No GROK_API_KEY found. Set it in .env or pass directly.")

    client = _get_client(key)
    response = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user",   "content": f"Today's date is {today}.\n\nInput: {text}\nOutput:"}
        ],
        temperature=0.1,
        max_tokens=1024,
    )

    raw = response.choices[0].message.content.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    raw = raw.strip()

    parsed = json.loads(raw)

    for entry in parsed.get("entries", []):
        entry_date = parsed.get("date", "today")
        if entry_date == "today":
            entry["date"] = today
        elif entry_date == "yesterday":
            entry["date"] = (date.fromisoformat(today) - timedelta(days=1)).isoformat()
        else:
            entry["date"] = entry_date if entry_date else today

    return parsed


def extract_entries_mock(text: str) -> dict:
    today = date.today().isoformat()
    return {
        "entries": [
            {"type": "income",  "item": "chai", "quantity": 200, "unit": "cups",
             "amount": 8000, "category": "beverage_sales", "date": today},
            {"type": "expense", "item": "milk", "quantity": 2,   "unit": "kg",
             "amount": 100,  "category": "raw_material",   "date": today},
        ],
        "date": today, "confidence": "high"
    }
