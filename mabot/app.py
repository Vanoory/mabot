from __future__ import annotations

from dataclasses import asdict

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from mabot.catalog import ROOT, scan_templates
from mabot.config import Settings
from mabot.models import ChannelSettings, ChartStyle, PostStyle, ScheduleSettings
from mabot.scheduler import BotScheduler
from mabot.storage import Storage


class ScheduleSettingsPayload(BaseModel):
    morning_time: str = "09:00"
    analysis_times: list[str] = Field(default_factory=lambda: ["12:00", "18:00"])
    idea_times: list[str] = Field(default_factory=lambda: ["15:00"])
    timezone: str = "Europe/Moscow"


class PostStylePayload(BaseModel):
    use_bold: bool = True
    use_quotes: bool = True
    emoji_pack: str = "minimal"
    tone: str = "уверенный, спокойный, без лишнего шума"
    language: str = "ru"


class ChartStylePayload(BaseModel):
    background: str = "#0b1018"
    bullish_body: str = "#23c483"
    bearish_body: str = "#ef5350"
    wick_color: str = "#b6c2d2"
    border_color: str = "#dce4ef"
    order_block_color: str = "#f59e0b"
    fvg_color: str = "#60a5fa"
    swing_color: str = "#f8fafc"
    line_color: str = "#94a3b8"
    text_color: str = "#f8fafc"
    background_grid: bool = True
    show_order_blocks: bool = True
    show_fvg: bool = True
    show_swings: bool = True
    show_text: bool = True
    opacity: float = Field(default=0.45, ge=0, le=1)
    zoom: int = Field(default=80, ge=35, le=160)


class ChannelPayload(BaseModel):
    channel_id: str = Field(min_length=2)
    title: str = ""
    symbol: str = "BTCUSDT"
    schedule: ScheduleSettingsPayload = Field(default_factory=ScheduleSettingsPayload)
    post_style: PostStylePayload = Field(default_factory=PostStylePayload)
    chart_style: ChartStylePayload = Field(default_factory=ChartStylePayload)
    auto_monitor_signals: bool = True
    posts_per_day: int = Field(default=4, ge=1, le=12)


def create_app(settings: Settings, storage: Storage, scheduler: BotScheduler) -> FastAPI:
    app = FastAPI(title="mabot")
    app.mount("/assets", StaticFiles(directory=ROOT), name="assets")

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/app", response_class=HTMLResponse)
    async def mini_app() -> str:
        return (ROOT / "mabot" / "miniapp" / "index.html").read_text(encoding="utf-8")

    @app.get("/api/templates")
    async def templates() -> list[dict]:
        return [asdict(template) for template in scan_templates()]

    @app.get("/api/channels")
    async def channels() -> list[dict]:
        return [asdict(channel) for channel in storage.list_channels()]

    @app.get("/api/channels/{channel_id:path}")
    async def channel(channel_id: str) -> dict:
        current = storage.get_channel(channel_id)
        if current is None:
            raise HTTPException(status_code=404, detail="Channel not found")
        return asdict(current)

    @app.post("/api/channels")
    async def save_channel(payload: ChannelPayload) -> dict[str, str]:
        channel = ChannelSettings(
            channel_id=payload.channel_id,
            title=payload.title,
            symbol=payload.symbol.upper(),
            schedule=ScheduleSettings(**payload.schedule.model_dump()),
            post_style=PostStyle(**payload.post_style.model_dump()),
            chart_style=ChartStyle(**payload.chart_style.model_dump()),
            templates=scan_templates(),
            auto_monitor_signals=payload.auto_monitor_signals,
            posts_per_day=payload.posts_per_day,
        )
        storage.save_channel(channel)
        scheduler.refresh()
        return {"status": "saved"}

    return app
