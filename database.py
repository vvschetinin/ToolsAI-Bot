"""Модуль для работы с базой данных SQLite (заявки на консультацию)."""

import sqlite3
import csv
import os
from datetime import datetime
from typing import List, Dict, Optional

# Путь к файлу базы данных (будет создан автоматически в папке проекта)
DB_PATH = "applications.db"


def get_connection() -> sqlite3.Connection:
    """Создаёт и возвращает соединение с базой данных."""
    conn = sqlite3.connect(DB_PATH)
    # Важно: возвращаем результаты в виде словарей, а не кортежей
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """
    Инициализирует базу данных: создаёт таблицу заявок, если её ещё нет.
    Вызывается один раз при старте бота.
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                username TEXT,
                name TEXT NOT NULL,
                contact TEXT NOT NULL,
                task TEXT NOT NULL,
                status TEXT DEFAULT 'new',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        # Создаём индекс для быстрого поиска по статусу
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_status
            ON applications(status)
        """)
        conn.commit()
    finally:
        conn.close()


def save_application(
    user_id: int, username: Optional[str], name: str, contact: str, task: str
) -> int:
    """
    Сохраняет новую заявку в базу данных.

    Returns:
        ID созданной заявки (для отображения пользователю)
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO applications (user_id, username, name, contact, task, status)
            VALUES (?, ?, ?, ?, ?, 'new')
        """,
            (user_id, username, name, contact, task),
        )
        conn.commit()

        # Явная проверка для удовлетворения типизации и надёжности
        if cursor.lastrowid is None:
            raise RuntimeError("Не удалось получить ID новой заявки после сохранения")

        return cursor.lastrowid
    finally:
        conn.close()


def get_recent_applications(limit: int = 10) -> List[Dict]:
    """
    Возвращает последние N заявок (от новых к старым).

    Args:
        limit: количество заявок (по умолчанию 10)

    Returns:
        Список словарей с данными заявок
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, user_id, username, name, contact, task, status, created_at
            FROM applications
            ORDER BY created_at DESC
            LIMIT ?
        """,
            (limit,),
        )
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()


def get_statistics() -> Dict[str, int]:
    """
    Возвращает статистику по заявкам: всего и по каждому статусу.

    Returns:
        Словарь вида {'total': 15, 'new': 5, 'in_progress': 7, 'closed': 3}
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()

        # Общее количество
        cursor.execute("SELECT COUNT(*) FROM applications")
        total = cursor.fetchone()[0]

        # По статусам
        cursor.execute("""
            SELECT status, COUNT(*) as count
            FROM applications
            GROUP BY status
        """)
        by_status = {row["status"]: row["count"] for row in cursor.fetchall()}

        return {
            "total": total,
            "new": by_status.get("new", 0),
            "in_progress": by_status.get("in_progress", 0),
            "closed": by_status.get("closed", 0),
        }
    finally:
        conn.close()


def update_application_status(app_id: int, new_status: str) -> bool:
    """
    Обновляет статус заявки.

    Args:
        app_id: ID заявки
        new_status: новый статус ('new', 'in_progress', 'closed')

    Returns:
        True если заявка найдена и обновлена, False если не найдена
    """
    valid_statuses = {"new", "in_progress", "closed"}
    if new_status not in valid_statuses:
        return False

    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            UPDATE applications
            SET status = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        """,
            (new_status, app_id),
        )
        conn.commit()
        return cursor.rowcount > 0
    finally:
        conn.close()


def export_to_csv(filename: str = "applications_export.csv") -> str:
    """
    Выгружает все заявки в CSV-файл.

    Args:
        filename: имя файла для экспорта

    Returns:
        Путь к созданному файлу
    """
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, user_id, username, name, contact, task, status, created_at
            FROM applications
            ORDER BY created_at DESC
        """)
        rows = cursor.fetchall()

        # ИСПРАВЛЕНИЕ: используем utf-8-sig вместо utf-8 для корректного открытия в Excel
        with open(filename, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            # Заголовки
            writer.writerow(
                [
                    "ID",
                    "User ID",
                    "Username",
                    "Имя",
                    "Контакт",
                    "Задача",
                    "Статус",
                    "Дата создания",
                ]
            )
            # Данные
            for row in rows:
                writer.writerow(
                    [
                        row["id"],
                        row["user_id"],
                        row["username"] or "",
                        row["name"],
                        row["contact"],
                        row["task"],
                        row["status"],
                        row["created_at"],
                    ]
                )

        return filename
    finally:
        conn.close()


def get_application_by_id(app_id: int) -> Optional[Dict]:
    """Возвращает заявку по её ID (или None, если не найдена)."""
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, user_id, username, name, contact, task, status, created_at
            FROM applications
            WHERE id = ?
        """,
            (app_id,),
        )
        row = cursor.fetchone()
        return dict(row) if row else None
    finally:
        conn.close()
