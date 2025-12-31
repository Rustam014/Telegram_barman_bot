import os

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
PORT = int(os.getenv("PORT", 8080))

if not TELEGRAM_TOKEN:
    raise ValueError("TELEGRAM_TOKEN is missing")

BARMAN_IDS = {
    5970322216,  # <-- твой Telegram user_id
}