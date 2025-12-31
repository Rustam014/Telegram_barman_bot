from aiogram import Bot, Dispatcher

from config import TELEGRAM_TOKEN

def create_bot() -> Bot:
    return Bot(token=TELEGRAM_TOKEN)

def create_dispatcher() -> Dispatcher:
    return Dispatcher()
