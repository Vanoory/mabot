from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal

ContentKind = Literal["morning", "analysis", "idea"]
SignalStatus = Literal["active", "take_profit", "stop_loss", "breakeven", "closed"]


@dataclass(slots=True)
class PostTemplate:
    id: str
    kind: ContentKind
    title: str
    image_path: str
    enabled: bool = True
    order: int = 0
    prompt_hint: str = ""


@dataclass(slots=True)
class ScheduleSettings:
    morning_time: str = "09:00"
    analysis_times: list[str] = field(default_factory=lambda: ["12:00", "18:00"])
    idea_times: list[str] = field(default_factory=lambda: ["15:00"])
    timezone: str = "Europe/Moscow"


@dataclass(slots=True)
class PostStyle:
    use_bold: bool = True
    use_quotes: bool = True
    emoji_pack: str = "minimal"
    tone: str = "уверенный, спокойный, без лишнего шума"
    language: str = "ru"


@dataclass(slots=True)
class ChartStyle:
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
    opacity: float = 0.45
    zoom: int = 80


@dataclass(slots=True)
class ChannelSettings:
    channel_id: str
    title: str = ""
    symbol: str = "BTCUSDT"
    schedule: ScheduleSettings = field(default_factory=ScheduleSettings)
    post_style: PostStyle = field(default_factory=PostStyle)
    chart_style: ChartStyle = field(default_factory=ChartStyle)
    templates: list[PostTemplate] = field(default_factory=list)
    auto_monitor_signals: bool = True
    posts_per_day: int = 4
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(slots=True)
class MarketCandle:
    open_time: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass(slots=True)
class SmcZone:
    kind: Literal["order_block", "fvg", "swing_high", "swing_low"]
    start_index: int
    end_index: int
    high: float
    low: float
    label: str


@dataclass(slots=True)
class Signal:
    id: int | None
    channel_id: str
    symbol: str
    side: Literal["long", "short"]
    entry: float
    stop_loss: float
    take_profit: float
    status: SignalStatus = "active"
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
