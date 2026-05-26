import asyncio
import json
import logging
import os

from aiogram import Bot, Dispatcher
from aiogram.types import FSInputFile

from bot.config import config
from bot import database as db
from bot.handlers import start, settings, manual
from bot.services import post_generator, signal_monitor, scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def send_scheduled_post(user_id: int, post_type: str) -> None:
    channels = await db.get_user_channels(user_id)
    if not channels:
        return

    bot = Bot(token=config.telegram_token)

    try:
        if post_type == "morning":
            result = await post_generator.create_morning_post(user_id)
        elif post_type == "analysis":
            watchlist = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT"]
            from bot.services.market_data import scan_watchlist
            movers = await scan_watchlist()
            best = max(movers, key=lambda x: abs(x["change_24h"])) if movers else {"symbol": "BTCUSDT"}
            result = await post_generator.create_analysis_post(user_id, best["symbol"])
        elif post_type == "idea":
            result = await post_generator.create_idea_post(user_id)
        else:
            return

        for ch in channels:
            try:
                if result.get("chart_path") and os.path.exists(result["chart_path"]):
                    msg = await bot.send_photo(
                        chat_id=ch["channel_id"],
                        photo=FSInputFile(result["chart_path"]),
                        caption=result["text"],
                        parse_mode="HTML",
                    )
                else:
                    msg = await bot.send_message(
                        chat_id=ch["channel_id"],
                        text=result["text"],
                        parse_mode="HTML",
                    )

                await db.add_post_history(
                    user_id, ch["channel_id"], post_type,
                    result["text"],
                    symbol=result.get("symbol"),
                    message_id=msg.message_id,
                )

                if result.get("signal_data"):
                    sig = result["signal_data"]
                    await db.add_signal(
                        user_id, ch["channel_id"], sig["symbol"],
                        sig["direction"], sig["entry"], sig["stop_loss"],
                        sig["take_profits"], sig["leverage"], msg.message_id,
                    )

            except Exception as e:
                logger.error(f"Failed to send {post_type} to {ch['channel_id']}: {e}")

    except Exception as e:
        logger.error(f"Error creating {post_type} post for user {user_id}: {e}")
    finally:
        await bot.session.close()


async def check_and_notify_signals() -> None:
    updates = await signal_monitor.check_signals()
    if not updates:
        return

    bot = Bot(token=config.telegram_token)

    try:
        for update in updates:
            signal = update["signal"]
            try:
                text = await signal_monitor.format_signal_update(update)

                msg = await bot.send_message(
                    chat_id=signal["channel_id"],
                    text=text,
                    reply_to_message_id=signal.get("message_id"),
                    parse_mode="HTML",
                )

                await db.add_post_history(
                    signal["user_id"],
                    signal["channel_id"],
                    f"signal_{update['event']}",
                    text,
                    symbol=signal["symbol"],
                    message_id=msg.message_id,
                )

            except Exception as e:
                logger.error(f"Failed to send signal update: {e}")

    finally:
        await bot.session.close()


async def main() -> None:
    if not config.telegram_token:
        logger.error("TELEGRAM_BOT_TOKEN is not set!")
        return

    if not config.groq_api_key:
        logger.warning("GROQ_API_KEY is not set — LLM features will not work")

    await db.init_db()

    os.makedirs(config.charts_dir, exist_ok=True)

    bot = Bot(token=config.telegram_token)
    dp = Dispatcher()

    dp.include_router(start.router)
    dp.include_router(settings.router)
    dp.include_router(manual.router)

    scheduler.set_post_callback(send_scheduled_post)
    scheduler.set_signal_check_callback(check_and_notify_signals)
    await scheduler.init_all_schedules()
    scheduler.start()

    logger.info("Bot started!")

    try:
        await dp.start_polling(bot)
    finally:
        scheduler.stop()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
