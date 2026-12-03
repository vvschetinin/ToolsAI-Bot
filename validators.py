"""Модуль валидации пользовательского ввода для Telegram-бота."""

import re
import json
import os
import time
from typing import Tuple

# ==========================================
# НАСТРОЙКИ ВАЛИДАЦИИ
# ==========================================
# Ограничения длины полей
MIN_NAME_LENGTH = 2
MAX_NAME_LENGTH = 50
MIN_CONTACT_LENGTH = 3
MAX_CONTACT_LENGTH = 100
MIN_TASK_LENGTH = 15
MAX_TASK_LENGTH = 1000

# Защита от экстремально длинных сообщений на любом шаге
MAX_ANY_MESSAGE_LENGTH = 1500

# Rate-limiting
RATE_LIMIT_SECONDS = 600  # 10 минут между заявками
RATE_LIMIT_FILE = "rate_limits.json"

# Список нежелательных слов (в нижнем регистре)
STOP_WORDS = {
    "казино",
    "ставки",
    "крипта",
    "криптовалюта",
    "заработок",
    "спам",
    "накрутка",
    "халява",
    "бесплатно",
    "гарантия",
    "взлом",
}

# Паттерны для распознавания контактов
TELEGRAM_USERNAME_PATTERN = r"^@[a-zA-Z0-9_]{3,32}$"
PHONE_PATTERN = r"^\+?[0-9\s\-\(\)]{10,20}$"
EMAIL_PATTERN = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"


def check_stop_words(text: str) -> Tuple[bool, str]:
    """Проверяет наличие нежелательных слов в тексте."""
    text_lower = text.lower()
    for word in STOP_WORDS:
        if word in text_lower:
            return (
                False,
                "Описание содержит недопустимые формулировки. Пожалуйста, переформулируйте вашу задачу в деловом ключе.",
            )
    return True, ""


def check_extreme_length(text: str) -> Tuple[bool, str]:
    """Защита от экстремально длинных сообщений на любом шаге."""
    if len(text) > MAX_ANY_MESSAGE_LENGTH:
        return (
            False,
            f"Сообщение слишком длинное. Пожалуйста, сократите его до {MAX_ANY_MESSAGE_LENGTH} символов.",
        )
    return True, ""


def validate_name(text: str) -> Tuple[bool, str]:
    """Проверяет валидность имени."""
    if not text:
        return False, "Пожалуйста, введите ваше имя."

    text = text.strip()

    # Проверка длины
    if len(text) < MIN_NAME_LENGTH:
        return (
            False,
            f"Имя слишком короткое. Пожалуйста, введите ваше имя (минимум {MIN_NAME_LENGTH} символа).",
        )
    if len(text) > MAX_NAME_LENGTH:
        return (
            False,
            f"Имя слишком длинное. Пожалуйста, сократите до {MAX_NAME_LENGTH} символов.",
        )

    # Защита от экстремальной длины
    is_ok, msg = check_extreme_length(text)
    if not is_ok:
        return False, msg

    # Проверка на URL
    if "http" in text.lower() or "www." in text.lower() or "t.me" in text.lower():
        return (
            False,
            "Имя не должно содержать ссылки. Пожалуйста, введите только ваше имя.",
        )

    # Проверка на цифры
    if any(char.isdigit() for char in text):
        return False, "Имя не должно содержать цифры. Пожалуйста, введите только буквы."

    # Проверка на спецсимволы
    if not re.match(r"^[a-zA-Zа-яА-ЯёЁ\s\-]+$", text):
        return False, "Имя должно содержать только буквы. Пожалуйста, исправьте."

    # Проверка на стоп-слова
    is_clean, msg = check_stop_words(text)
    if not is_clean:
        return (
            False,
            "Имя содержит недопустимые символы или слова. Пожалуйста, введите ваше реальное имя.",
        )

    return True, ""


def validate_contact(text: str) -> Tuple[bool, str]:
    """Проверяет валидность контакта."""
    if not text:
        return False, "Пожалуйста, укажите ваш контакт."

    text = text.strip()

    # Проверка длины
    if len(text) < MIN_CONTACT_LENGTH:
        return (
            False,
            "Контакт слишком короткий. Пожалуйста, укажите ваш Telegram @username, номер телефона или email.",
        )
    if len(text) > MAX_CONTACT_LENGTH:
        return (
            False,
            f"Контакт слишком длинный. Пожалуйста, сократите до {MAX_CONTACT_LENGTH} символов.",
        )

    # Защита от экстремальной длины
    is_ok, msg = check_extreme_length(text)
    if not is_ok:
        return False, msg

    # Проверка на стоп-слова
    is_clean, msg = check_stop_words(text)
    if not is_clean:
        return (
            False,
            "Пожалуйста, укажите корректный способ связи (username, телефон или email), а не рекламные предложения.",
        )

    # Распознавание формата
    if re.match(TELEGRAM_USERNAME_PATTERN, text):
        return True, ""
    if re.match(PHONE_PATTERN, text):
        return True, ""
    if re.match(EMAIL_PATTERN, text):
        return True, ""

    # Если формат не распознан, но текст осмысленный
    if len(text) > 5 and (" " in text or len(text) > 10):
        return True, ""

    return False, (
        "Не удалось распознать формат контакта. "
        "Пожалуйста, укажите один из вариантов:\n"
        "• Telegram: @ваш_username\n"
        "• Телефон: +7XXXXXXXXXX\n"
        "• Email: example@mail.com"
    )


def validate_task(text: str) -> Tuple[bool, str]:
    """Проверяет валидность описания задачи."""
    if not text:
        return False, "Пожалуйста, опишите вашу задачу."

    text = text.strip()

    # Проверка длины
    if len(text) < MIN_TASK_LENGTH:
        return (
            False,
            f"Описание задачи слишком короткое. Пожалуйста, опишите вашу задачу подробнее (минимум {MIN_TASK_LENGTH} символов).",
        )
    if len(text) > MAX_TASK_LENGTH:
        return (
            False,
            f"Описание задачи слишком длинное. Пожалуйста, сократите до {MAX_TASK_LENGTH} символов.",
        )

    # Защита от экстремальной длины
    is_ok, msg = check_extreme_length(text)
    if not is_ok:
        return False, msg

    # Проверка на URL
    if "http" in text.lower() or "www." in text.lower():
        return (
            False,
            "Пожалуйста, не добавляйте ссылки в описание задачи. Опишите её словами.",
        )

    # Защита от "клавиатурного спама"
    if len(set(text[:10])) < 3:
        return (
            False,
            "Похоже, вы ввели случайные символы. Пожалуйста, опишите вашу задачу осмысленно.",
        )

    # Проверка на соотношение гласных/согласных
    vowels = sum(1 for char in text.lower() if char in "аеёиоуыэюяaeiou")
    if len(text) > 20 and vowels == 0:
        return (
            False,
            "Похоже, вы ввели случайные символы. Пожалуйста, опишите вашу задачу осмысленно.",
        )

    # Проверка на стоп-слова
    is_clean, msg = check_stop_words(text)
    if not is_clean:
        return False, msg

    return True, ""


def check_rate_limit(user_id: int) -> Tuple[bool, str]:
    """Проверяет, не слишком ли часто пользователь отправляет заявки."""
    current_time = time.time()
    limits = {}

    if os.path.exists(RATE_LIMIT_FILE):
        try:
            with open(RATE_LIMIT_FILE, "r", encoding="utf-8") as f:
                limits = json.load(f)
        except json.JSONDecodeError, IOError:
            limits = {}

    last_request = limits.get(str(user_id), 0)
    time_passed = current_time - last_request

    if time_passed < RATE_LIMIT_SECONDS:
        minutes_left = int((RATE_LIMIT_SECONDS - time_passed) / 60) + 1
        return (
            False,
            f"Вы уже отправляли заявку недавно. Пожалуйста, подождите {minutes_left} мин. перед новой отправкой.",
        )

    limits[str(user_id)] = current_time
    try:
        with open(RATE_LIMIT_FILE, "w", encoding="utf-8") as f:
            json.dump(limits, f)
    except IOError:
        pass

    return True, ""
