"""One-way Telegram notices ("scheduled", "failed"). Nothing waits for a reply.

Needs TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID; without them, or if Telegram is down, the notice is
skipped with a warning, so a notice can never stop the pipeline.
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import requests

from scripts.env_config import load_dotenv


def telegram(text: str, html: bool = False) -> bool:
    load_dotenv()
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip(), os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat:
        print("   (no Telegram notice: TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID not set)")
        return False
    payload = {"chat_id": chat, "text": text[:3900], "disable_web_page_preview": True}
    if html:
        payload["parse_mode"] = "HTML"
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage", json=payload, timeout=30)
        ok = r.ok and r.json().get("ok")
    except (requests.RequestException, ValueError) as e:
        print(f"   [warn] Telegram notice not sent: {e}")
        return False
    if not ok:
        print(f"   [warn] Telegram notice not sent: {r.text[:200]}")
    return bool(ok)
