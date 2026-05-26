from __future__ import annotations

from aiogram import Bot, Dispatcher, Router
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
    WebAppInfo,
)

from mabot.catalog import scan_templates
from mabot.config import Settings
from mabot.models import ChannelSettings
from mabot.service import Publisher
from mabot.storage import Storage


def build_dispatcher(settings: Settings, storage: Storage, publisher: Publisher) -> Dispatcher:
    router = Router()

    @router.message(Command("start"))
    async def start(message: Message) -> None:
        keyboard = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(
                        text="Открыть настройки",
                        web_app=WebAppInfo(url=settings.mini_app_url),
                    )
                ],
                [InlineKeyboardButton(text="Прислать утренний пост", callback_data="noop")],
            ]
        )
        await message.answer(
            "Бот готов вести трейдинг-канал: подключи канал, настрой стиль и расписание.",
            reply_markup=keyboard,
        )

    @router.message(Command("settings"))
    async def settings_command(message: Message) -> None:
        await start(message)

    @router.message(Command("connect_channel"))
    async def connect_channel(message: Message) -> None:
        args = _command_args(message.text)
        if not args:
            await message.answer(
                "Пришли канал: /connect_channel @channel или /connect_channel -100..."
            )
            return
        channel = ChannelSettings(
            channel_id=args,
            title=args,
            symbol=settings.default_symbol,
            templates=scan_templates(),
        )
        channel.schedule.timezone = settings.default_timezone
        storage.save_channel(channel)
        await message.answer(
            "Канал сохранен. Добавь бота админом канала и настрой стиль через Mini App."
        )

    @router.message(Command("channels"))
    async def channels(message: Message) -> None:
        rows = storage.list_channels()
        if not rows:
            await message.answer("Каналы еще не подключены.")
            return
        await message.answer("\n".join(f"• {row.channel_id} — {row.symbol}" for row in rows))

    @router.message(Command("post_now"))
    async def post_now(message: Message) -> None:
        args = _command_args(message.text).split()
        if not args:
            await message.answer("Используй: /post_now morning|analysis|idea [@channel]")
            return
        kind = args[0]
        if kind not in {"morning", "analysis", "idea"}:
            await message.answer("Тип поста: morning, analysis или idea.")
            return
        channels = storage.list_channels()
        if len(args) > 1:
            channels = [channel for channel in channels if channel.channel_id == args[1]]
        if not channels:
            await message.answer("Сначала подключи канал через /connect_channel.")
            return
        for channel in channels:
            await publisher.publish(channel, kind)
        await message.answer("Пост отправлен.")

    dispatcher = Dispatcher()
    dispatcher.include_router(router)
    return dispatcher


def make_bot(settings: Settings) -> Bot:
    return Bot(token=settings.bot_token, parse_mode=ParseMode.HTML)


def _command_args(text: str | None) -> str:
    if not text:
        return ""
    return text.partition(" ")[2].strip()
