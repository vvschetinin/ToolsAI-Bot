"""Основной файл запуска Telegram-бота ToolsAI Stack."""

import asyncio
import logging
import os
import socket
import sys

import aiohttp
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message
from dotenv import load_dotenv

# ==========================================
# 1. НАСТРОЙКА ЛОГИРОВАНИЯ И ФИЛЬТР ШУМА
# ==========================================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)


class VPNNoiseFilter(logging.Filter):
    """Скрывает безвредные ошибки обрыва SSL-соединения от VPN."""

    def filter(self, record):
        msg = record.getMessage()
        if (
            "RECORD_LAYER_FAILURE" in msg
            or "Unclosed client session" in msg
            or "Unclosed connector" in msg
        ):
            return False
        return True


logging.getLogger("asyncio").addFilter(VPNNoiseFilter())
logging.getLogger("aiohttp").addFilter(VPNNoiseFilter())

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
# 3. РЕШЕНИЕ ПРОБЛЕМ СЕТИ (WINDOWS + VPN)
# ==========================================
class IPv4AiohttpSession(AiohttpSession):
    """Кастомная сессия для стабильной работы через VPN на Windows."""

    async def create_session(self) -> aiohttp.ClientSession:
        connector = aiohttp.TCPConnector(
            family=socket.AF_INET,
            ttl_dns_cache=300,
            limit=0,
        )
        timeout = aiohttp.ClientTimeout(total=60.0)
        return aiohttp.ClientSession(connector=connector, timeout=timeout)


# ==========================================
# 4. МАШИНА СОСТОЯНИЙ (FSM) ДЛЯ ЗАЯВОК
# ==========================================
class ConsultationStates(StatesGroup):
    waiting_for_name = State()
    waiting_for_contact = State()
    waiting_for_task = State()


dp = Dispatcher()


@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    """Начало диалога."""
    await state.clear()  # Сбрасываем предыдущие состояния, если они были
    await message.answer(
        "Здравствуйте! 👋\n\n"
        "Я помощник канала ToolsAI Stack. \n"
        "Готов принять вашу заявку на консультацию по AI-инструментам для бизнеса.\n\n"
        "Как к вам можно обращаться? (Введите ваше имя)"
    )
    await state.set_state(ConsultationStates.waiting_for_name)


@dp.message(ConsultationStates.waiting_for_name)
async def process_name(message: Message, state: FSMContext) -> None:
    """Сохраняем имя и спрашиваем контакт."""
    await state.update_data(name=message.text)
    await message.answer(
        "Отлично! А как с вами лучше связаться? \n"
        "(Например: ваш Telegram @username, номер телефона или email)"
    )
    await state.set_state(ConsultationStates.waiting_for_contact)


@dp.message(ConsultationStates.waiting_for_contact)
async def process_contact(message: Message, state: FSMContext) -> None:
    """Сохраняем контакт и спрашиваем задачу."""
    await state.update_data(contact=message.text)
    await message.answer(
        "Понял. И последний вопрос: \n"
        "Кратко опишите вашу задачу или вопрос по AI-инструментам для бизнеса."
    )
    await state.set_state(ConsultationStates.waiting_for_task)


@dp.message(ConsultationStates.waiting_for_task)
async def process_task(message: Message, state: FSMContext, bot: Bot) -> None:
    """Сохраняем задачу, отправляем заявку админу и завершаем диалог."""
    user_data = await state.get_data()
    name = user_data.get("name", "Не указано")
    contact = user_data.get("contact", "Не указано")
    task = message.text
    user_id = message.from_user.id if message.from_user else "Неизвестно"

    # Формируем красивое сообщение для администратора
    admin_message = (
        f"🔔 <b>Новая заявка на консультацию!</b>\n\n"
        f"👤 <b>Имя:</b> {name}\n"
        f"📞 <b>Контакт:</b> {contact}\n"
        f"📝 <b>Задача:</b> {task}\n\n"
        f"🆔 ID пользователя: <code>{user_id}</code>"
    )

    try:
        # Отправляем сообщение вам (админу)
        await bot.send_message(chat_id=ADMIN_ID, text=admin_message, parse_mode="HTML")

        # Подтверждаем пользователю
        await message.answer(
            "✅ <b>Спасибо!</b>\n\n"
            "Ваша заявка успешно отправлена. Я свяжусь с вами в ближайшее время."
        )
    except Exception as e:
        logger.error(f"Ошибка отправки заявки админу: {e}")
        await message.answer(
            "⚠️ Произошла техническая ошибка при отправке заявки. "
            "Пожалуйста, попробуйте позже или напишите напрямую в канал @toolsaistack."
        )

    # Очищаем состояние, чтобы пользователь мог начать диалог заново командой /start
    await state.clear()


# ==========================================
# 5. ТОЧКА ВХОДА
# ==========================================
async def main() -> None:
    """Точка входа в приложение."""
    logger.info("Запуск бота...")

    session = IPv4AiohttpSession()
    bot = Bot(
        token=BOT_TOKEN,
        session=session,
        default=DefaultBotProperties(parse_mode="HTML"),
    )

    try:
        logger.info("Начинаю опрос серверов Telegram (Long Polling)...")
        await dp.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
