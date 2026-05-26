from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from mabot.models import (
    ChannelSettings,
    ChartStyle,
    PostStyle,
    ScheduleSettings,
    Signal,
    SignalStatus,
)


class Storage:
    def __init__(self, database_url: str) -> None:
        if not database_url.startswith("sqlite"):
            msg = "Only sqlite DATABASE_URL is supported by the built-in storage"
            raise ValueError(msg)
        self.path = _sqlite_path(database_url)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def init(self) -> None:
        with self.connect() as connection:
            connection.executescript(
                """
                create table if not exists channels (
                    channel_id text primary key,
                    title text not null default '',
                    settings_json text not null,
                    created_at text not null
                );
                create table if not exists channel_memory (
                    id integer primary key autoincrement,
                    channel_id text not null,
                    kind text not null,
                    text text not null,
                    created_at text not null
                );
                create table if not exists signals (
                    id integer primary key autoincrement,
                    channel_id text not null,
                    symbol text not null,
                    side text not null,
                    entry real not null,
                    stop_loss real not null,
                    take_profit real not null,
                    status text not null,
                    created_at text not null
                );
                """
            )

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def list_channels(self) -> list[ChannelSettings]:
        with closing(self.connect()) as connection:
            rows = connection.execute(
                "select settings_json from channels order by created_at"
            ).fetchall()
        return [self._settings_from_json(row["settings_json"]) for row in rows]

    def get_channel(self, channel_id: str) -> ChannelSettings | None:
        with closing(self.connect()) as connection:
            row = connection.execute(
                "select settings_json from channels where channel_id = ?",
                (channel_id,),
            ).fetchone()
        if row is None:
            return None
        return self._settings_from_json(row["settings_json"])

    def save_channel(self, settings: ChannelSettings) -> None:
        payload = json.dumps(asdict(settings), ensure_ascii=False, default=str)
        created_at = settings.created_at.isoformat()
        with closing(self.connect()) as connection:
            connection.execute(
                """
                insert into channels(channel_id, title, settings_json, created_at)
                values (?, ?, ?, ?)
                on conflict(channel_id) do update set
                    title = excluded.title,
                    settings_json = excluded.settings_json
                """,
                (settings.channel_id, settings.title, payload, created_at),
            )
            connection.commit()

    def remember_post(self, channel_id: str, kind: str, text: str) -> None:
        with closing(self.connect()) as connection:
            connection.execute(
                """
                insert into channel_memory(channel_id, kind, text, created_at)
                values (?, ?, ?, ?)
                """,
                (channel_id, kind, text, datetime.now(UTC).isoformat()),
            )
            connection.commit()

    def recent_memory(self, channel_id: str, limit: int = 12) -> list[str]:
        with closing(self.connect()) as connection:
            rows = connection.execute(
                """
                select kind, text from channel_memory
                where channel_id = ?
                order by id desc limit ?
                """,
                (channel_id, limit),
            ).fetchall()
        return [f"{row['kind']}: {row['text']}" for row in reversed(rows)]

    def add_signal(self, signal: Signal) -> int:
        with closing(self.connect()) as connection:
            cursor = connection.execute(
                """
                insert into signals(
                    channel_id, symbol, side, entry, stop_loss, take_profit, status, created_at
                )
                values (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    signal.channel_id,
                    signal.symbol,
                    signal.side,
                    signal.entry,
                    signal.stop_loss,
                    signal.take_profit,
                    signal.status,
                    signal.created_at.isoformat(),
                ),
            )
            connection.commit()
            return int(cursor.lastrowid)

    def active_signals(self) -> list[Signal]:
        with closing(self.connect()) as connection:
            rows = connection.execute("select * from signals where status = 'active'").fetchall()
        return [self._signal_from_row(row) for row in rows]

    def update_signal_status(self, signal_id: int, status: SignalStatus) -> None:
        with closing(self.connect()) as connection:
            connection.execute("update signals set status = ? where id = ?", (status, signal_id))
            connection.commit()

    def _settings_from_json(self, payload: str) -> ChannelSettings:
        data: dict[str, Any] = json.loads(payload)
        return ChannelSettings(
            channel_id=data["channel_id"],
            title=data.get("title", ""),
            symbol=data.get("symbol", "BTCUSDT"),
            schedule=ScheduleSettings(**data.get("schedule", {})),
            post_style=PostStyle(**data.get("post_style", {})),
            chart_style=ChartStyle(**data.get("chart_style", {})),
            templates=data.get("templates", []),
            auto_monitor_signals=data.get("auto_monitor_signals", True),
            posts_per_day=data.get("posts_per_day", 4),
            created_at=_parse_datetime(data.get("created_at")),
        )

    def _signal_from_row(self, row: sqlite3.Row) -> Signal:
        return Signal(
            id=row["id"],
            channel_id=row["channel_id"],
            symbol=row["symbol"],
            side=row["side"],
            entry=row["entry"],
            stop_loss=row["stop_loss"],
            take_profit=row["take_profit"],
            status=row["status"],
            created_at=_parse_datetime(row["created_at"]),
        )


def _sqlite_path(database_url: str) -> Path:
    path = database_url.replace("sqlite+aiosqlite:///", "", 1).replace("sqlite:///", "", 1)
    return Path(path)


def _parse_datetime(value: str | None) -> datetime:
    if not value:
        return datetime.now(UTC)
    return datetime.fromisoformat(value.replace("Z", "+00:00"))
