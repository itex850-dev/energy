import asyncio
import logging

from aiogram import Bot, Dispatcher, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo
from sqlalchemy import select

from .config import Settings
from .db import SessionLocal
from .models import Order

log = logging.getLogger(__name__)
router = Router()
_bot: Bot | None = None


def set_bot(bot: Bot) -> None:
    global _bot
    _bot = bot


async def notify(chat_id: int, text: str) -> None:
    if _bot:
        await _bot.send_message(chat_id, text)


async def notify_admins(settings: Settings, text: str) -> None:
    for admin_id in settings.admin_id_set:
        await notify(admin_id, text)


def shop_keyboard(url: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Открыть магазин", web_app=WebAppInfo(url=url))]])


def register_handlers(settings: Settings) -> None:
    @router.message(CommandStart())
    async def start(message: Message) -> None:
        await message.answer(
            "⚡️ LIT ENERGY SHOP\n\n"
            "Энергетики Lit Energy и Gorilla, Доширак, чипсы и сладости.\n"
            "Выбирай вкус, добавляй товары в корзину и оформляй доставку в Telegram.",
            reply_markup=shop_keyboard(settings.webapp_url),
        )

    @router.message(Command("support"))
    async def support(message: Message) -> None:
        await message.answer(f"Поддержка: @{settings.support_username}")

    @router.message(Command("orders"))
    async def orders(message: Message) -> None:
        if message.from_user is None or message.from_user.id not in settings.admin_id_set:
            return
        async with SessionLocal() as session:
            rows = (await session.scalars(select(Order).order_by(Order.created_at.desc()).limit(20))).all()
        text = "\n".join(f"{row.number} · {row.total_minor / 100:.2f} ₴ · {row.status}" for row in rows) or "Заказов нет"
        await message.answer(text)


async def run_bot(settings: Settings) -> None:
    if not settings.bot_token:
        log.warning("BOT_TOKEN is empty; Telegram bot is disabled")
        return
    bot = Bot(settings.bot_token)
    set_bot(bot)
    register_handlers(settings)
    dp = Dispatcher()
    dp.include_router(router)
    try:
        await bot.delete_webhook(drop_pending_updates=False)
        await dp.start_polling(bot, allowed_updates=["message"], handle_signals=False)
    finally:
        await bot.session.close()
