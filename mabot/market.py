from __future__ import annotations

from datetime import UTC, datetime

import httpx

from mabot.config import Settings
from mabot.models import MarketCandle, Signal, SmcZone


class MarketClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def candles(
        self,
        symbol: str,
        interval: str = "1h",
        limit: int = 120,
    ) -> list[MarketCandle]:
        url = f"{self.settings.binance_base_url.rstrip('/')}/api/v3/klines"
        params = {"symbol": symbol.upper(), "interval": interval, "limit": limit}
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            rows = response.json()
        return [
            MarketCandle(
                open_time=datetime.fromtimestamp(row[0] / 1000, UTC),
                open=float(row[1]),
                high=float(row[2]),
                low=float(row[3]),
                close=float(row[4]),
                volume=float(row[5]),
            )
            for row in rows
        ]


class SmcAnalyzer:
    def analyze(self, candles: list[MarketCandle]) -> tuple[list[SmcZone], Signal | None, str]:
        if len(candles) < 20:
            return [], None, "Недостаточно данных для уверенного SMC-разбора."

        zones: list[SmcZone] = []
        zones.extend(self._swings(candles))
        zones.extend(self._fair_value_gaps(candles))
        zones.extend(self._order_blocks(candles))

        latest = candles[-1]
        previous = candles[-2]
        swing_high = max(candle.high for candle in candles[-20:])
        swing_low = min(candle.low for candle in candles[-20:])
        impulse_up = latest.close > previous.high and latest.close > candles[-5].close
        impulse_down = latest.close < previous.low and latest.close < candles[-5].close

        signal: Signal | None = None
        if impulse_up:
            risk = max(latest.close - swing_low, latest.close * 0.01)
            signal = Signal(
                id=None,
                channel_id="",
                symbol="",
                side="long",
                entry=latest.close,
                stop_loss=latest.close - risk,
                take_profit=latest.close + risk * 2,
            )
        elif impulse_down:
            risk = max(swing_high - latest.close, latest.close * 0.01)
            signal = Signal(
                id=None,
                channel_id="",
                symbol="",
                side="short",
                entry=latest.close,
                stop_loss=latest.close + risk,
                take_profit=latest.close - risk * 2,
            )

        context = self._context(candles, zones, signal)
        return zones[-12:], signal, context

    def _swings(self, candles: list[MarketCandle]) -> list[SmcZone]:
        zones: list[SmcZone] = []
        for index in range(2, len(candles) - 2):
            window = candles[index - 2 : index + 3]
            candle = candles[index]
            if candle.high == max(item.high for item in window):
                zones.append(
                    SmcZone("swing_high", index, index, candle.high, candle.high, "Swing High")
                )
            if candle.low == min(item.low for item in window):
                zones.append(
                    SmcZone("swing_low", index, index, candle.low, candle.low, "Swing Low")
                )
        return zones

    def _fair_value_gaps(self, candles: list[MarketCandle]) -> list[SmcZone]:
        zones: list[SmcZone] = []
        for index in range(2, len(candles)):
            left = candles[index - 2]
            right = candles[index]
            if left.high < right.low:
                zones.append(SmcZone("fvg", index - 2, index, right.low, left.high, "FVG"))
            if left.low > right.high:
                zones.append(SmcZone("fvg", index - 2, index, left.low, right.high, "FVG"))
        return zones

    def _order_blocks(self, candles: list[MarketCandle]) -> list[SmcZone]:
        zones: list[SmcZone] = []
        for index in range(4, len(candles)):
            candle = candles[index]
            previous = candles[index - 1]
            body = abs(candle.close - candle.open)
            average_range = sum(item.high - item.low for item in candles[index - 4 : index]) / 4
            if body <= average_range * 0.8:
                continue
            if candle.close > candle.open and previous.close < previous.open:
                zones.append(
                    SmcZone("order_block", index - 1, index + 6, previous.high, previous.low, "OB")
                )
            if candle.close < candle.open and previous.close > previous.open:
                zones.append(
                    SmcZone("order_block", index - 1, index + 6, previous.high, previous.low, "OB")
                )
        return zones

    def _context(
        self,
        candles: list[MarketCandle],
        zones: list[SmcZone],
        signal: Signal | None,
    ) -> str:
        latest = candles[-1]
        first = candles[-25]
        trend = "восходящий" if latest.close >= first.close else "нисходящий"
        fvg_count = len([zone for zone in zones if zone.kind == "fvg"])
        ob_count = len([zone for zone in zones if zone.kind == "order_block"])
        signal_text = "Сигнал не формирую, жду подтверждения." if signal is None else (
            f"Есть {signal.side}: вход {signal.entry:.2f}, стоп {signal.stop_loss:.2f}, "
            f"тейк {signal.take_profit:.2f}."
        )
        return (
            f"Тренд за последние 25 свечей: {trend}. Цена сейчас {latest.close:.2f}. "
            f"Найдено FVG: {fvg_count}, OB: {ob_count}. {signal_text}"
        )
