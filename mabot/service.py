from __future__ import annotations

from pathlib import Path

from aiogram import Bot

from mabot.chart import ChartRenderer
from mabot.config import Settings
from mabot.content import ContentGenerator
from mabot.market import MarketClient, SmcAnalyzer
from mabot.models import ChannelSettings, ContentKind, SignalStatus
from mabot.storage import Storage


class Publisher:
    def __init__(
        self,
        bot: Bot,
        settings: Settings,
        storage: Storage,
        market: MarketClient,
        analyzer: SmcAnalyzer,
        renderer: ChartRenderer,
        generator: ContentGenerator,
    ) -> None:
        self.bot = bot
        self.settings = settings
        self.storage = storage
        self.market = market
        self.analyzer = analyzer
        self.renderer = renderer
        self.generator = generator

    async def publish(self, channel: ChannelSettings, kind: ContentKind) -> None:
        candles = await self.market.candles(channel.symbol)
        zones, signal, market_context = self.analyzer.analyze(candles)
        if signal is not None:
            signal.channel_id = channel.channel_id
            signal.symbol = channel.symbol
        memory = self.storage.recent_memory(channel.channel_id)
        text = await self.generator.generate(channel, kind, market_context, memory)

        if kind == "analysis":
            chart_path = self.renderer.render(
                candles,
                zones,
                channel.chart_style,
                Path("data/charts") / f"{channel.channel_id.strip('@-')}_{channel.symbol}.png",
            )
            await self.bot.send_photo(channel.channel_id, photo=chart_path, caption=text)
            if signal is not None:
                self.storage.add_signal(signal)
        else:
            await self.bot.send_message(channel.channel_id, text)
        self.storage.remember_post(channel.channel_id, kind, text)

    async def monitor_signals(self) -> None:
        for signal in self.storage.active_signals():
            channel = self.storage.get_channel(signal.channel_id)
            if channel is None or not channel.auto_monitor_signals:
                continue
            candles = await self.market.candles(signal.symbol, limit=3)
            latest = candles[-1].close
            status: SignalStatus | None = None
            if signal.side == "long":
                if latest >= signal.take_profit:
                    status = "take_profit"
                elif latest <= signal.stop_loss:
                    status = "stop_loss"
                elif latest >= signal.entry + (signal.take_profit - signal.entry) * 0.45:
                    status = "breakeven"
            else:
                if latest <= signal.take_profit:
                    status = "take_profit"
                elif latest >= signal.stop_loss:
                    status = "stop_loss"
                elif latest <= signal.entry - (signal.entry - signal.take_profit) * 0.45:
                    status = "breakeven"
            if status is None or signal.id is None:
                continue
            text = await self.generator.signal_update(channel, signal, status)
            await self.bot.send_message(signal.channel_id, text)
            self.storage.update_signal_status(signal.id, status)
            self.storage.remember_post(signal.channel_id, "signal_update", text)
