"""Основной файл запуска Telegram-бота ToolsAI Stack."""

import asyncio
import logging
import os
import sys
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.client.telegram import TelegramAPIServer
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message
from dotenv import load_dotenv

# Импортируем ВСЕ функции валидации, включая rate-limit
from validators import validate_name, validate_contact, validate_task, check_rate_limit

# ==========================================
# 1. НАСТРОЙКА ЛОГИРОВАНИЯ
# ==========================================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

# ==========================================
# 2. БЕЗОПАСНАЯ ЗАГРУЗКА ПЕРЕМЕННЫХ (.env)
# ==========================================
load_dotenv()
raw_token = os.getenv("BOT_TOKEN")
if raw_token is None:
    raise ValueError("Критическая ошибка: Переменная BOT_TOKEN не найдена в файле .env")
BOT_TOKEN: str = raw_token

raw_admin_id = os.getenv("ADMIN_ID")
if raw_admin_id is None:
    raise ValueError("Критическая ошибка: Переменная ADMIN_ID не найдена в файле .env")
ADMIN_ID: int = int(raw_admin_id)


# ==========================================
# 3. МАШИНА СОСТОЯНИЙ (FSM) ДЛЯ ЗАЯВОК
# ==========================================
class ConsultationStates(StatesGroup):
    waiting_for_name = State()
    waiting_for_contact = State()
    waiting_for_task = State()


dp = Dispatcher()


@dp.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext) -> None:
    """Начало диалога с проверкой лимита частоты."""
    user_id = message.from_user.id if message.from_user else 0

    # 1. ПРОВЕРКА RATE-LIMIT (самая первая защита)
    is_allowed, error_message = check_rate_limit(user_id)
    if not is_allowed:
        await message.answer(f"⏳ {error_message}")
        return  # Прерываем выполнение, диалог не начинается

    # 2. Если лимит не превышен, начинаем диалог
    await state.clear()
    await message.answer(
        "Здравствуйте! 👋\n\n"
        "Я помощник канала ToolsAI Stack.\n"
        "Готов принять вашу заявку на консультацию по AI-инструментам для бизнеса.\n\n"
        "Как к вам можно обращаться? (Введите ваше имя)"
    )
    await state.set_state(ConsultationStates.waiting_for_name)


@dp.message(ConsultationStates.waiting_for_name)
async def process_name(message: Message, state: FSMContext) -> None:
    if not message.text:
        await message.answer("⚠️ Пожалуйста, введите ваше имя **текстом**.")
        return
    user_input = message.text
    is_valid, error_message = validate_name(user_input)
    if not is_valid:
        await message.answer(
            f"⚠️ {error_message}\n\nВы ввели: <code>{user_input}</code>\n\nПожалуйста, попробуйте ещё раз."
        )
        return
    await state.update_data(name=user_input)
    await message.answer(
        "Отлично! А как с вами лучше связаться?\n(Например: ваш Telegram @username, номер телефона или email)"
    )
    await state.set_state(ConsultationStates.waiting_for_contact)


@dp.message(ConsultationStates.waiting_for_contact)
async def process_contact(message: Message, state: FSMContext) -> None:
    if not message.text:
        await message.answer("⚠️ Пожалуйста, введите ваш контакт **текстом**.")
        return
    user_input = message.text
    is_valid, error_message = validate_contact(user_input)
    if not is_valid:
        await message.answer(
            f"⚠️ {error_message}\n\nВы ввели: <code>{user_input}</code>\n\nПожалуйста, попробуйте ещё раз."
        )
        return
    await state.update_data(contact=user_input)
    await message.answer(
        "Понял. И последний вопрос:\nКратко опишите вашу задачу или вопрос по AI-инструментам для бизнеса."
    )
    await state.set_state(ConsultationStates.waiting_for_task)


@dp.message(ConsultationStates.waiting_for_task)
async def process_task(message: Message, state: FSMContext, bot: Bot) -> None:
    if not message.text:
        await message.answer("⚠️ Пожалуйста, опишите вашу задачу **текстом**.")
        return
    user_input = message.text
    is_valid, error_message = validate_task(user_input)
    if not is_valid:
        display_input = user_input[:50] + "..." if len(user_input) > 50 else user_input
        await message.answer(
            f"⚠️ {error_message}\n\nВы ввели: <code>{display_input}</code>\n\nПожалуйста, попробуйте ещё раз."
        )
        return

    user_data = await state.get_data()
    name = user_data.get("name", "Не указано")
    contact = user_data.get("contact", "Не указано")
    task = user_input
    user_id = message.from_user.id if message.from_user else "Неизвестно"

    admin_message = (
        f"🔔 <b>Новая заявка на консультацию!</b>\n\n"
        f"👤 <b>Имя:</b> {name}\n"
        f"📞 <b>Контакт:</b> {contact}\n"
        f"📝 <b>Задача:</b> {task}\n\n"
        f"🆔 ID пользователя: <code>{user_id}</code>"
    )

    try:
        await bot.send_message(chat_id=ADMIN_ID, text=admin_message, parse_mode="HTML")
        await message.answer(
            "✅ <b>Спасибо!</b>\n\nВаша заявка успешно отправлена. Я свяжусь с вами в ближайшее время."
        )
    except Exception as e:
        logger.error(f"Ошибка отправки заявки админу: {e}")
        await message.answer(
            "⚠️ Произошла техническая ошибка при отправке заявки. Пожалуйста, попробуйте позже."
        )

    await state.clear()


# ==========================================
# 4. ТОЧКА ВХОДА
# ==========================================
async def main() -> None:
    logger.info("Запуск бота...")
    custom_api_url = os.getenv("TELEGRAM_API_URL")
    if custom_api_url:
        logger.info(f"Используется кастомный API сервер: {custom_api_url}")
        custom_api = TelegramAPIServer.from_base(custom_api_url)
        session = AiohttpSession(api=custom_api)
        bot = Bot(
            token=BOT_TOKEN,
            session=session,
            default=DefaultBotProperties(parse_mode="HTML"),
        )
    else:
        logger.info("Используется стандартный API сервер Telegram")
        bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))

    try:
        logger.info("Начинаю опрос серверов Telegram (Long Polling)...")
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
