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
from aiogram.filters import CommandStart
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
# 2. БЕЗОПАСНАЯ ЗАГРУЗКА ТОКЕНА (.env)
# ==========================================
load_dotenv()
raw_token = os.getenv("BOT_TOKEN")

if raw_token is None:
    raise ValueError("Критическая ошибка: Переменная BOT_TOKEN не найдена в файле .env")

# Явное указание типа для удовлетворения строгой проверки Pylance
BOT_TOKEN: str = raw_token


# ==========================================
# 3. РЕШЕНИЕ ПРОБЛЕМ СЕТИ (WINDOWS + VPN)
# ==========================================
class IPv4AiohttpSession(AiohttpSession):
    """Кастомная сессия для стабильной работы через VPN на Windows."""

    async def create_session(self) -> aiohttp.ClientSession:
        connector = aiohttp.TCPConnector(
            family=socket.AF_INET,  # Принудительно только IPv4
            ttl_dns_cache=300,  # Кэш DNS-запросов на 5 минут
            limit=0,  # Снимаем лимит на количество соединений
        )
        timeout = aiohttp.ClientTimeout(total=60.0)
        return aiohttp.ClientSession(connector=connector, timeout=timeout)


# ==========================================
# 4. ИНИЦИАЛИЗАЦИЯ БОТА И ОБРАБОТЧИКИ
# ==========================================
dp = Dispatcher()


@dp.message(CommandStart())
async def command_start_handler(message: Message) -> None:
    """Обработчик команды /start."""
    # Защитная проверка от сообщений без отправителя
    if message.from_user is None:
        logger.warning("Получено сообщение без информации об отправителе.")
        return

    logger.info(f"Пользователь {message.from_user.id} запустил бота.")
    await message.answer(
        "Здравствуйте! 👋\n\n"
        "Я помощник канала ToolsAI Stack. \n"
        "Готов принять вашу заявку на консультацию по AI-инструментам для бизнеса.\n\n"
        "*(Здесь скоро появится диалог для сбора заявки)*"
    )


# ==========================================
# 5. ТОЧКА ВХОДА
# ==========================================
async def main() -> None:
    """Точка входа в приложение."""
    logger.info("Запуск бота...")

    # Используем нашу кастомную сессию для обхода проблем VPN
    session = IPv4AiohttpSession()

    bot = Bot(
        token=BOT_TOKEN,
        session=session,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    try:
        logger.info("Начинаю опрос серверов Telegram (Long Polling)...")
        await dp.start_polling(bot)
    finally:
        # Корректное закрытие сессии при остановке бота
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
