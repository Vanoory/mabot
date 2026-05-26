from __future__ import annotations

from zoneinfo import ZoneInfo

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from mabot.models import ContentKind
from mabot.service import Publisher
from mabot.storage import Storage


class BotScheduler:
    def __init__(self, storage: Storage, publisher: Publisher) -> None:
        self.storage = storage
        self.publisher = publisher
        self.scheduler = AsyncIOScheduler()

    def start(self) -> None:
        self.refresh()
        self.scheduler.add_job(self.publisher.monitor_signals, "interval", minutes=10)
        self.scheduler.start()

    def refresh(self) -> None:
        self.scheduler.remove_all_jobs()
        for channel in self.storage.list_channels():
            timezone = ZoneInfo(channel.schedule.timezone)
            self._add_daily(channel.channel_id, "morning", channel.schedule.morning_time, timezone)
            for post_time in channel.schedule.analysis_times:
                self._add_daily(channel.channel_id, "analysis", post_time, timezone)
            for post_time in channel.schedule.idea_times:
                self._add_daily(channel.channel_id, "idea", post_time, timezone)

    def _add_daily(
        self,
        channel_id: str,
        kind: ContentKind,
        post_time: str,
        timezone: ZoneInfo,
    ) -> None:
        hour, minute = [int(part) for part in post_time.split(":", maxsplit=1)]
        self.scheduler.add_job(
            self._publish_by_id,
            CronTrigger(hour=hour, minute=minute, timezone=timezone),
            args=[channel_id, kind],
            id=f"{channel_id}:{kind}:{post_time}",
            replace_existing=True,
        )

    async def _publish_by_id(self, channel_id: str, kind: ContentKind) -> None:
        channel = self.storage.get_channel(channel_id)
        if channel is not None:
            await self.publisher.publish(channel, kind)
