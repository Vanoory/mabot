import json
import os
from datetime import datetime
from typing import Any

import aiosqlite

from bot.config import config

DB_PATH = config.db_path


async def get_db() -> aiosqlite.Connection:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA journal_mode=WAL")
    await db.execute("PRAGMA foreign_keys=ON")
    return db


async def init_db() -> None:
    db = await get_db()
    try:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS channels (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            channel_id TEXT NOT NULL,
            channel_username TEXT,
            added_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (user_id) REFERENCES users(user_id),
            UNIQUE(user_id, channel_id)
        );

        CREATE TABLE IF NOT EXISTS morning_settings (
            user_id INTEGER PRIMARY KEY,
            templates TEXT DEFAULT '[]',
            rotation_order TEXT DEFAULT '[]',
            enabled INTEGER DEFAULT 1,
            post_time TEXT DEFAULT '09:00',
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        );

        CREATE TABLE IF NOT EXISTS chart_settings (
            user_id INTEGER PRIMARY KEY,
            bg_color TEXT DEFAULT '#131722',
            candle_up_color TEXT DEFAULT '#26a69a',
            candle_down_color TEXT DEFAULT '#ef5350',
            candle_up_border TEXT DEFAULT '#26a69a',
            candle_down_border TEXT DEFAULT '#ef5350',
            wick_up_color TEXT DEFAULT '#26a69a',
            wick_down_color TEXT DEFAULT '#ef5350',
            ob_color TEXT DEFAULT '#787b86',
            ob_alpha REAL DEFAULT 0.25,
            fvg_color TEXT DEFAULT '#e91e63',
            fvg_alpha REAL DEFAULT 0.18,
            line_color TEXT DEFAULT '#787b86',
            text_on_ob INTEGER DEFAULT 1,
            text_on_fvg INTEGER DEFAULT 1,
            text_on_levels INTEGER DEFAULT 1,
            text_color TEXT DEFAULT '#d1d4dc',
            zoom_level INTEGER DEFAULT 50,
            show_volume INTEGER DEFAULT 0,
            price_label_color TEXT DEFAULT '#131722',
            price_label_text_color TEXT DEFAULT '#d1d4dc',
            grid_color TEXT DEFAULT '#1e222d',
            grid_alpha REAL DEFAULT 0.5,
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        );

        CREATE TABLE IF NOT EXISTS post_settings (
            user_id INTEGER PRIMARY KEY,
            analysis_templates TEXT DEFAULT '[]',
            idea_templates TEXT DEFAULT '[]',
            analysis_rotation TEXT DEFAULT '[]',
            idea_rotation TEXT DEFAULT '[]',
            use_bold INTEGER DEFAULT 1,
            use_italic INTEGER DEFAULT 0,
            use_quote INTEGER DEFAULT 1,
            emoji_style TEXT DEFAULT 'moderate',
            signature TEXT DEFAULT '',
            disclaimer TEXT DEFAULT '',
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        );

        CREATE TABLE IF NOT EXISTS schedule_settings (
            user_id INTEGER PRIMARY KEY,
            morning_time TEXT DEFAULT '09:00',
            analysis_times TEXT DEFAULT '["12:00","16:00","20:00"]',
            idea_times TEXT DEFAULT '["14:00","18:00"]',
            max_posts_per_day INTEGER DEFAULT 8,
            timezone TEXT DEFAULT 'Europe/Moscow',
            enabled INTEGER DEFAULT 1,
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        );

        CREATE TABLE IF NOT EXISTS signals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            channel_id TEXT NOT NULL,
            message_id INTEGER,
            symbol TEXT NOT NULL,
            direction TEXT NOT NULL,
            entry_price REAL,
            stop_loss REAL,
            take_profits TEXT DEFAULT '[]',
            leverage INTEGER DEFAULT 1,
            status TEXT DEFAULT 'active',
            current_price REAL,
            pnl_percent REAL DEFAULT 0,
            be_moved INTEGER DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now')),
            closed_at TEXT,
            close_reason TEXT,
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        );

        CREATE TABLE IF NOT EXISTS post_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            channel_id TEXT NOT NULL,
            post_type TEXT NOT NULL,
            content TEXT NOT NULL,
            symbol TEXT,
            message_id INTEGER,
            created_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (user_id) REFERENCES users(user_id)
        );
        """)
        await db.commit()
    finally:
        await db.close()


async def upsert_user(user_id: int, username: str | None = None) -> None:
    db = await get_db()
    try:
        await db.execute(
            "INSERT INTO users (user_id, username) VALUES (?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET username=excluded.username",
            (user_id, username),
        )
        await db.commit()
    finally:
        await db.close()


async def add_channel(user_id: int, channel_id: str, channel_username: str | None = None) -> bool:
    db = await get_db()
    try:
        await db.execute(
            "INSERT OR IGNORE INTO channels (user_id, channel_id, channel_username) VALUES (?, ?, ?)",
            (user_id, channel_id, channel_username),
        )
        await db.commit()
        return True
    except Exception:
        return False
    finally:
        await db.close()


async def get_user_channels(user_id: int) -> list[dict[str, Any]]:
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT * FROM channels WHERE user_id = ?", (user_id,)
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]
    finally:
        await db.close()


async def remove_channel(user_id: int, channel_id: str) -> None:
    db = await get_db()
    try:
        await db.execute(
            "DELETE FROM channels WHERE user_id = ? AND channel_id = ?",
            (user_id, channel_id),
        )
        await db.commit()
    finally:
        await db.close()


async def get_settings(table: str, user_id: int) -> dict[str, Any] | None:
    db = await get_db()
    try:
        cursor = await db.execute(f"SELECT * FROM {table} WHERE user_id = ?", (user_id,))
        row = await cursor.fetchone()
        return dict(row) if row else None
    finally:
        await db.close()


async def save_settings(table: str, user_id: int, data: dict[str, Any]) -> None:
    db = await get_db()
    try:
        existing = await get_settings(table, user_id)
        if existing:
            sets = ", ".join(f"{k} = ?" for k in data)
            vals = list(data.values()) + [user_id]
            await db.execute(f"UPDATE {table} SET {sets} WHERE user_id = ?", vals)
        else:
            data["user_id"] = user_id
            cols = ", ".join(data.keys())
            placeholders = ", ".join("?" for _ in data)
            await db.execute(f"INSERT INTO {table} ({cols}) VALUES ({placeholders})", list(data.values()))
        await db.commit()
    finally:
        await db.close()


async def add_signal(
    user_id: int, channel_id: str, symbol: str, direction: str,
    entry_price: float, stop_loss: float, take_profits: list[float],
    leverage: int = 1, message_id: int | None = None,
) -> int:
    db = await get_db()
    try:
        cursor = await db.execute(
            "INSERT INTO signals (user_id, channel_id, symbol, direction, entry_price, "
            "stop_loss, take_profits, leverage, message_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (user_id, channel_id, symbol, direction, entry_price, stop_loss,
             json.dumps(take_profits), leverage, message_id),
        )
        await db.commit()
        return cursor.lastrowid  # type: ignore[return-value]
    finally:
        await db.close()


async def get_active_signals(user_id: int | None = None) -> list[dict[str, Any]]:
    db = await get_db()
    try:
        if user_id:
            cursor = await db.execute(
                "SELECT * FROM signals WHERE user_id = ? AND status = 'active'", (user_id,)
            )
        else:
            cursor = await db.execute("SELECT * FROM signals WHERE status = 'active'")
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]
    finally:
        await db.close()


async def update_signal(signal_id: int, data: dict[str, Any]) -> None:
    db = await get_db()
    try:
        sets = ", ".join(f"{k} = ?" for k in data)
        vals = list(data.values()) + [signal_id]
        await db.execute(f"UPDATE signals SET {sets} WHERE id = ?", vals)
        await db.commit()
    finally:
        await db.close()


async def add_post_history(
    user_id: int, channel_id: str, post_type: str,
    content: str, symbol: str | None = None, message_id: int | None = None,
) -> None:
    db = await get_db()
    try:
        await db.execute(
            "INSERT INTO post_history (user_id, channel_id, post_type, content, symbol, message_id) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, channel_id, post_type, content, symbol, message_id),
        )
        await db.commit()
    finally:
        await db.close()


async def get_recent_posts(user_id: int, limit: int = 10) -> list[dict[str, Any]]:
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT * FROM post_history WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
            (user_id, limit),
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]
    finally:
        await db.close()


async def get_all_users_with_channels() -> list[dict[str, Any]]:
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT u.user_id, u.username, c.channel_id, c.channel_username "
            "FROM users u JOIN channels c ON u.user_id = c.user_id"
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]
    finally:
        await db.close()
