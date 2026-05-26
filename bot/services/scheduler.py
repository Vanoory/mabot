import json
import logging
from datetime import datetime
from typing import Any, Callable, Coroutine

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from bot import database as db
from bot.config import config

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler(timezone=config.default_timezone)

_post_callback: Callable[..., Coroutine[Any, Any, None]] | None = None
_signal_check_callback: Callable[..., Coroutine[Any, Any, None]] | None = None


def set_post_callback(callback: Callable[..., Coroutine[Any, Any, None]]) -> None:
    global _post_callback
    _post_callback = callback


def set_signal_check_callback(callback: Callable[..., Coroutine[Any, Any, None]]) -> None:
    global _signal_check_callback
    _signal_check_callback = callback


async def setup_user_schedule(user_id: int) -> None:
    settings = await db.get_settings("schedule_settings", user_id)
    if not settings or not settings.get("enabled", True):
        return

    tz = settings.get("timezone", config.default_timezone)

    job_prefix = f"user_{user_id}_"

    existing_jobs = scheduler.get_jobs()
    for job in existing_jobs:
        if job.id.startswith(job_prefix):
            scheduler.remove_job(job.id)

    morning_time = settings.get("morning_time", "09:00")
    h, m = morning_time.split(":")
    scheduler.add_job(
        _trigger_post,
        CronTrigger(hour=int(h), minute=int(m), timezone=tz),
        id=f"{job_prefix}morning",
        args=[user_id, "morning"],
        replace_existing=True,
    )

    analysis_times = settings.get("analysis_times", '["12:00","16:00","20:00"]')
    if isinstance(analysis_times, str):
        analysis_times = json.loads(analysis_times)

    for i, t in enumerate(analysis_times):
        h, m = t.split(":")
        scheduler.add_job(
            _trigger_post,
            CronTrigger(hour=int(h), minute=int(m), timezone=tz),
            id=f"{job_prefix}analysis_{i}",
            args=[user_id, "analysis"],
            replace_existing=True,
        )

    idea_times = settings.get("idea_times", '["14:00","18:00"]')
    if isinstance(idea_times, str):
        idea_times = json.loads(idea_times)

    for i, t in enumerate(idea_times):
        h, m = t.split(":")
        scheduler.add_job(
            _trigger_post,
            CronTrigger(hour=int(h), minute=int(m), timezone=tz),
            id=f"{job_prefix}idea_{i}",
            args=[user_id, "idea"],
            replace_existing=True,
        )


async def _trigger_post(user_id: int, post_type: str) -> None:
    if _post_callback:
        try:
            await _post_callback(user_id, post_type)
        except Exception as e:
            logger.error(f"Error triggering {post_type} post for user {user_id}: {e}")


async def setup_signal_monitor() -> None:
    scheduler.add_job(
        _trigger_signal_check,
        CronTrigger(minute="*/5"),
        id="signal_monitor",
        replace_existing=True,
    )


async def _trigger_signal_check() -> None:
    if _signal_check_callback:
        try:
            await _signal_check_callback()
        except Exception as e:
            logger.error(f"Error checking signals: {e}")


async def init_all_schedules() -> None:
    users = await db.get_all_users_with_channels()
    seen_users = set()
    for u in users:
        uid = u["user_id"]
        if uid not in seen_users:
            seen_users.add(uid)
            await setup_user_schedule(uid)

    await setup_signal_monitor()


def start() -> None:
    if not scheduler.running:
        scheduler.start()
        logger.info("Scheduler started")


def stop() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped")
