"""
VoiceKhata WhatsApp Bot
Run: uvicorn whatsapp_bot:app --port 8000
Tunnel: ngrok http 8000
"""
import os, tempfile, requests
from fastapi import FastAPI, Form, Response
from twilio.twiml.messaging_response import MessagingResponse
from twilio.rest import Client as TwilioClient
import sys
sys.path.insert(0, os.path.dirname(__file__))

from audio.transcriber import transcribe
from ai.extractor import extract_entries, extract_entries_mock
from db.ledger import init_db, insert_entries_bulk, get_monthly_summary
from datetime import date

app = FastAPI()
init_db()

from dotenv import load_dotenv
load_dotenv()
GROK_KEY = os.environ.get("GROK_API_KEY", "")
print(f"DEBUG GROK KEY: {GROK_KEY[:10]}...")
TWILIO_SID = os.environ.get("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH = os.environ.get("TWILIO_AUTH_TOKEN", "")
TWILIO_FROM = os.environ.get("TWILIO_WHATSAPP_FROM", "whatsapp:+14155238886")  # sandbox number


@app.post("/whatsapp")
async def whatsapp_webhook(
    From: str = Form(...),
    Body: str = Form(default=""),
    MediaUrl0: str = Form(default=""),
    MediaContentType0: str = Form(default=""),
    NumMedia: str = Form(default="0"),
):
    response_text = await process_message(Body, MediaUrl0, MediaContentType0, int(NumMedia))

    twiml = MessagingResponse()
    twiml.message(response_text)
    return Response(content=str(twiml), media_type="application/xml")


async def process_message(body: str, media_url: str, media_type: str, num_media: int) -> str:
    today = date.today().isoformat()

    # ── Voice note received ──────────────────────────────────────────────
    if num_media > 0 and "audio" in media_type:
        try:
            transcript = _download_and_transcribe(media_url)
        except Exception as e:
            return f"❌ Audio samajh nahi aaya: {e}\nText mein likhke bhejo."

        if not transcript:
            return "❌ Awaaz clear nahi thi. Dobara try karo."
        print(f"DEBUG TRANSCRIPT: {transcript}")

        if len(transcript.split()) < 2:
            return f"🎤 Suna: '{transcript}'\nAur clearly boliye, thoda paas se."
        
        return await _extract_and_save(transcript, today)

    # ── Text message received ────────────────────────────────────────────
    elif body.strip():
        text = body.strip().lower()

        # Commands
        if any(w in text for w in ["summary", "report", "kitna", "total"]):
            return _get_summary()

        if any(w in text for w in ["help", "madad", "kya", "?"]):
            return _help_message()

        # Treat as a text entry
        return await _extract_and_save(body.strip(), today)

    return _help_message()


async def _extract_and_save(transcript: str, today: str) -> str:
    try:
        if GROK_KEY:
            result = extract_entries(transcript, GROK_KEY, today)
        else:
            result = extract_entries_mock(transcript)

        entries = result.get("entries", [])
        if not entries:
            return f"🤔 Kuch samajh nahi aaya: '{transcript}'\nExample: 'aaj 200 chai beci 40 rupaye'"

        insert_entries_bulk(entries)

        # Build confirmation message
        lines = [f"✅ *{len(entries)} entr{'y' if len(entries)==1 else 'ies'} logged!*\n"]
        total_income  = sum(e["amount"] for e in entries if e["type"] == "income")
        total_expense = sum(e["amount"] for e in entries if e["type"] == "expense")

        for e in entries:
            arrow = "📈" if e["type"] == "income" else "📉"
            qty_str = f"{e['quantity']} {e.get('unit','')}" if e.get("quantity") else ""
            lines.append(f"{arrow} {e['item'].title()} {qty_str} — ₹{e['amount']:,.0f}")

        if total_income:
            lines.append(f"\n💰 Aaj ki kamai: *₹{total_income:,.0f}*")
        if total_expense:
            lines.append(f"💸 Aaj ka kharcha: *₹{total_expense:,.0f}*")

        conf = result.get("confidence", "high")
        if conf == "low":
            lines.append("\n⚠️ _Thoda unclear tha — check kar lena._")

        return "\n".join(lines)

    except Exception as e:
        return f"❌ Error: {e}\nDobara try karo."


def _download_and_transcribe(media_url: str) -> str:
    print(f"DEBUG SID: {TWILIO_SID[:6]}... AUTH: {TWILIO_AUTH[:6]}...")
    """Download Twilio audio and transcribe with Whisper."""
    auth = (TWILIO_SID, TWILIO_AUTH) if TWILIO_SID else None
    r = requests.get(media_url, auth=auth, timeout=30)
    r.raise_for_status()

    suffix = ".ogg"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as f:
        f.write(r.content)
        ogg_path = f.name

    # Convert ogg to wav for better Whisper compatibility
    wav_path = ogg_path.replace(".ogg", ".wav")
    os.system(f'ffmpeg -i "{ogg_path}" -ar 16000 -ac 1 -y "{wav_path}" -loglevel quiet')
    tmp_path = wav_path if os.path.exists(wav_path) else ogg_path

    result = transcribe(tmp_path)
    print(f"DEBUG RAW RESULT: {result}")
    return result.get("text", "").strip()


def _get_summary() -> str:
    today = date.today()
    summary = get_monthly_summary(today.year, today.month)
    income  = summary.get("income",  {}).get("total", 0) or 0
    expense = summary.get("expense", {}).get("total", 0) or 0
    profit  = income - expense
    month   = today.strftime("%B")

    return (
        f"📊 *{month} Summary*\n\n"
        f"💰 Income:  ₹{income:,.0f}\n"
        f"💸 Expense: ₹{expense:,.0f}\n"
        f"{'✅' if profit >= 0 else '⚠️'} Profit:  ₹{profit:,.0f}\n\n"
        f"_VoiceKhata se powered_ 📒"
    )


def _help_message() -> str:
    return (
        "📒 *VoiceKhata* — Bol ke likho!\n\n"
        "Voice note bhejo ya text karo:\n"
        "• _'aaj 200 chai beci 40 rupaye each'_\n"
        "• _'2 kg milk kharida 100 mein'_\n"
        "• _'bijli bill 850 bhara'_\n\n"
        "Commands:\n"
        "• *summary* — is mahine ka hisaab\n"
        "• *help* — ye message\n\n"
        "Hindi, Hinglish, English — sab chalega! 🙏"
    )