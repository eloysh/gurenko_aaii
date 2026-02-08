from __future__ import annotations

import asyncio
from typing import Optional

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder

from .config import settings
from .db import ensure_user, get_credits, apply_referral, grant_share_bonus, add_credits


def _admins() -> set[int]:
    out=set()
    for part in (settings.ADMIN_IDS or "").split(","):
        part=part.strip()
        if part.isdigit():
            out.add(int(part))
    return out


bot = Bot(token=settings.BOT_TOKEN, parse_mode="HTML")
dp = Dispatcher()


def kb_main(telegram_id: int):
    kb = InlineKeyboardBuilder()
    if settings.WEBAPP_URL:
        kb.button(text="🚀 Открыть mini‑app", url=settings.WEBAPP_URL)
    if settings.CHANNEL_URL:
        kb.button(text="📢 Канал", url=settings.CHANNEL_URL)
    kb.button(text="💳 Мои кредиты", callback_data="credits")
    kb.button(text="🎁 Бонус за репост", callback_data="share")
    kb.adjust(1)
    return kb.as_markup()


@dp.message(CommandStart())
async def start(message: Message):
    # referral: /start <referrer_id>
    referrer_id: Optional[int] = None
    if message.text:
        parts = message.text.split(maxsplit=1)
        if len(parts) == 2 and parts[1].isdigit():
            referrer_id = int(parts[1])

    user = message.from_user
    await ensure_user(user.id, user.username, user.first_name, referrer_id=referrer_id)
    if referrer_id:
        await apply_referral(referrer_id=referrer_id, new_user_id=user.id)

    credits = await get_credits(user.id)

    text = (
        "<b>Привет! Я creator_kristina.ai 🤍</b>\n\n"
        "Я генерирую через <b>Hugging Face Inference Providers (serverless)</b>:\n"
        "• 🖼️ изображения\n• 🎬 видео (text→video / photo→video)\n• 🎙️ аудио (TTS)\n• 💬 чат\n\n"
        f"Твои кредиты: <b>{credits}</b>\n"
        "<i>Новым пользователям — 2 бесплатные генерации.</i>\n\n"
        "🎁 Хочешь ещё бесплатную генерацию? Нажми <b>Бонус за репост</b> и поделись ссылкой на канал/бота — и получишь +1 кредит на выбор (фото или видео)."
    )

    await message.answer(text, reply_markup=kb_main(user.id))


@dp.callback_query(F.data == "credits")
async def cb_credits(call: CallbackQuery):
    credits = await get_credits(call.from_user.id)
    await call.answer()
    await call.message.answer(f"Твои кредиты: <b>{credits}</b>")


@dp.callback_query(F.data == "share")
async def cb_share(call: CallbackQuery):
    await call.answer()

    uid = call.from_user.id
    bot_link = settings.BOT_URL or ""
    channel_link = settings.CHANNEL_URL or ""

    share_text = (
        "🎁 <b>Бесплатная генерация за репост</b>\n\n"
        "1) Поделись с другом (или в сториз/чат):\n"
        f"• бот: {bot_link}?start={uid}\n"
        f"• канал: {channel_link}\n\n"
        "2) Вернись сюда и нажми кнопку <b>Я поделился(ась)</b> — дам +1 кредит на выбор (фото или видео)."
    )

    kb = InlineKeyboardBuilder()
    kb.button(text="✅ Я поделился(ась)", callback_data="share_done")
    kb.adjust(1)

    await call.message.answer(share_text, reply_markup=kb.as_markup())


@dp.callback_query(F.data == "share_done")
async def cb_share_done(call: CallbackQuery):
    uid = call.from_user.id
    ok = await grant_share_bonus(uid)
    if ok:
        await call.answer("Бонус начислен!", show_alert=True)
    else:
        await call.answer("Бонус уже начислялся раньше.", show_alert=True)


@dp.message(Command("credits"))
async def cmd_credits(message: Message):
    credits = await get_credits(message.from_user.id)
    await message.answer(f"Твои кредиты: <b>{credits}</b>")


@dp.message(Command("menu"))
async def cmd_menu(message: Message):
    credits = await get_credits(message.from_user.id)
    await message.answer(
        f"Меню. Твои кредиты: <b>{credits}</b>",
        reply_markup=kb_main(message.from_user.id),
    )


@dp.message(Command("addcredits"))
async def cmd_addcredits(message: Message):
    # Admin helper: /addcredits <user_id> <amount>
    if message.from_user.id not in _admins():
        return
    parts = (message.text or "").split()
    if len(parts) != 3 or not parts[1].isdigit() or not parts[2].lstrip('-').isdigit():
        await message.answer("Использование: /addcredits <user_id> <amount>")
        return
    user_id = int(parts[1])
    amount = int(parts[2])
    await add_credits(user_id, amount)
    await message.answer("OK")


async def run_polling():
    await dp.start_polling(bot)
