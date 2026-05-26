from __future__ import annotations

import asyncio
import logging

import uvicorn

from mabot.app import create_app
from mabot.bot import build_dispatcher, make_bot
from mabot.chart import ChartRenderer
from mabot.config import get_settings
from mabot.content import ContentGenerator
from mabot.market import MarketClient, SmcAnalyzer
from mabot.scheduler import BotScheduler
from mabot.service import Publisher
from mabot.storage import Storage


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    settings = get_settings()
    if not settings.bot_token:
        raise RuntimeError("BOT_TOKEN is required")

    storage = Storage(settings.database_url)
    storage.init()
    bot = make_bot(settings)
    market = MarketClient(settings)
    analyzer = SmcAnalyzer()
    renderer = ChartRenderer()
    generator = ContentGenerator(settings)
    publisher = Publisher(bot, settings, storage, market, analyzer, renderer, generator)
    scheduler = BotScheduler(storage, publisher)
    scheduler.start()

    dispatcher = build_dispatcher(settings, storage, publisher)
    app = create_app(settings, storage, scheduler)
    server = uvicorn.Server(
        uvicorn.Config(app, host=settings.host, port=settings.port, log_level="info")
    )

    await asyncio.gather(server.serve(), dispatcher.start_polling(bot))


if __name__ == "__main__":
    asyncio.run(main())
