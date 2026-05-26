import json
import logging

from aiogram import Router, F, Bot
from aiogram.filters import Command
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    FSInputFile,
)

from bot import database as db
from bot.services import post_generator, market_data

logger = logging.getLogger(__name__)
router = Router()


@router.callback_query(F.data == "test_post")
async def test_post_menu(callback: CallbackQuery) -> None:
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🌅 Утренний пост", callback_data="send_morning")],
        [InlineKeyboardButton(text="📊 Разбор монеты", callback_data="send_analysis_menu")],
        [InlineKeyboardButton(text="🎯 Сигнал", callback_data="send_signal_menu")],
        [InlineKeyboardButton(text="💡 Разное", callback_data="send_idea")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_main")],
    ])

    await callback.message.answer(
        "📮 **Отправить пост вручную**\n\nВыберите тип поста:",
        reply_markup=keyboard,
        parse_mode="Markdown",
    )
    await callback.answer()


@router.message(Command("post"))
async def cmd_post(message: Message) -> None:
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🌅 Утренний пост", callback_data="send_morning")],
        [InlineKeyboardButton(text="📊 Разбор монеты", callback_data="send_analysis_menu")],
        [InlineKeyboardButton(text="🎯 Сигнал", callback_data="send_signal_menu")],
        [InlineKeyboardButton(text="💡 Разное", callback_data="send_idea")],
    ])

    await message.answer(
        "📮 Выберите тип поста:", reply_markup=keyboard
    )


@router.callback_query(F.data == "send_morning")
async def send_morning(callback: CallbackQuery, bot: Bot) -> None:
    user_id = callback.from_user.id
    await callback.message.answer("⏳ Генерирую утренний пост...")
    await callback.answer()

    try:
        result = await post_generator.create_morning_post(user_id)
        channels = await db.get_user_channels(user_id)

        for ch in channels:
            try:
                if result.get("chart_path"):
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
                    user_id, ch["channel_id"], "morning",
                    result["text"], message_id=msg.message_id,
                )
            except Exception as e:
                logger.error(f"Failed to send to {ch['channel_id']}: {e}")
                await callback.message.answer(f"❌ Ошибка отправки в {ch.get('channel_username', ch['channel_id'])}: {e}")

        if not channels:
            await callback.message.answer(
                f"📝 Превью поста:\n\n{result['text']}\n\n"
                "⚠️ Каналы не добавлены. Добавьте канал для отправки."
            )
        else:
            await callback.message.answer("✅ Утренний пост отправлен!")

    except Exception as e:
        logger.error(f"Error generating morning post: {e}")
        await callback.message.answer(f"❌ Ошибка: {e}")


@router.callback_query(F.data == "send_analysis_menu")
async def send_analysis_menu(callback: CallbackQuery) -> None:
    symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "DOGEUSDT"]

    buttons = []
    for sym in symbols:
        buttons.append([InlineKeyboardButton(
            text=f"📊 {sym.replace('USDT', '')}",
            callback_data=f"analyze:{sym}",
        )])

    buttons.append([InlineKeyboardButton(text="🔍 Другая монета", callback_data="analyze_custom")])
    buttons.append([InlineKeyboardButton(text="🔙 Назад", callback_data="test_post")])

    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
    await callback.message.answer("Выберите монету для разбора:", reply_markup=keyboard)
    await callback.answer()


@router.callback_query(F.data.startswith("analyze:"))
async def send_analysis(callback: CallbackQuery, bot: Bot) -> None:
    user_id = callback.from_user.id
    symbol = callback.data.split(":", 1)[1]

    await callback.message.answer(f"⏳ Анализирую {symbol}...")
    await callback.answer()

    try:
        result = await post_generator.create_analysis_post(
            user_id, symbol, "4h", "analysis_basic"
        )
        channels = await db.get_user_channels(user_id)

        for ch in channels:
            try:
                if result.get("chart_path"):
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
                    user_id, ch["channel_id"], "analysis",
                    result["text"], symbol=symbol, message_id=msg.message_id,
                )

                if result.get("signal_data"):
                    sig = result["signal_data"]
                    await db.add_signal(
                        user_id, ch["channel_id"], sig["symbol"],
                        sig["direction"], sig["entry"], sig["stop_loss"],
                        sig["take_profits"], sig["leverage"], msg.message_id,
                    )

            except Exception as e:
                logger.error(f"Failed to send to {ch['channel_id']}: {e}")
                await callback.message.answer(f"❌ Ошибка: {e}")

        if not channels:
            preview = f"📝 Превью:\n\n{result['text']}"
            if result.get("chart_path"):
                await callback.message.answer_photo(
                    photo=FSInputFile(result["chart_path"]),
                    caption=preview,
                )
            else:
                await callback.message.answer(preview)
        else:
            await callback.message.answer(f"✅ Разбор {symbol} отправлен!")

    except Exception as e:
        logger.error(f"Error: {e}")
        await callback.message.answer(f"❌ Ошибка: {e}")


@router.callback_query(F.data == "analyze_custom")
async def analyze_custom_prompt(callback: CallbackQuery) -> None:
    await callback.message.answer(
        "Отправьте символ монеты (например: BTCUSDT, ETHUSDT, SOLUSDT)"
    )
    await callback.answer()


@router.callback_query(F.data == "send_signal_menu")
async def send_signal_menu(callback: CallbackQuery) -> None:
    symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT"]

    buttons = []
    for sym in symbols:
        buttons.append([InlineKeyboardButton(
            text=f"🎯 {sym.replace('USDT', '')}",
            callback_data=f"signal:{sym}",
        )])
    buttons.append([InlineKeyboardButton(text="🔙 Назад", callback_data="test_post")])

    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)
    await callback.message.answer("Выберите монету для сигнала:", reply_markup=keyboard)
    await callback.answer()


@router.callback_query(F.data.startswith("signal:"))
async def send_signal(callback: CallbackQuery, bot: Bot) -> None:
    user_id = callback.from_user.id
    symbol = callback.data.split(":", 1)[1]

    await callback.message.answer(f"⏳ Ищу сетап по {symbol}...")
    await callback.answer()

    try:
        result = await post_generator.create_analysis_post(
            user_id, symbol, "4h", "signal_post"
        )

        channels = await db.get_user_channels(user_id)

        for ch in channels:
            try:
                if result.get("chart_path"):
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

                if result.get("signal_data"):
                    sig = result["signal_data"]
                    await db.add_signal(
                        user_id, ch["channel_id"], sig["symbol"],
                        sig["direction"], sig["entry"], sig["stop_loss"],
                        sig["take_profits"], sig["leverage"], msg.message_id,
                    )

                await db.add_post_history(
                    user_id, ch["channel_id"], "signal",
                    result["text"], symbol=symbol, message_id=msg.message_id,
                )

            except Exception as e:
                logger.error(f"Failed: {e}")
                await callback.message.answer(f"❌ Ошибка: {e}")

        if not channels:
            preview = f"📝 Превью сигнала:\n\n{result['text']}"
            if result.get("chart_path"):
                await callback.message.answer_photo(
                    photo=FSInputFile(result["chart_path"]),
                    caption=preview,
                )
            else:
                await callback.message.answer(preview)
        else:
            await callback.message.answer(f"✅ Сигнал по {symbol} отправлен!")

    except Exception as e:
        logger.error(f"Error: {e}")
        await callback.message.answer(f"❌ Ошибка: {e}")


@router.callback_query(F.data == "send_idea")
async def send_idea(callback: CallbackQuery, bot: Bot) -> None:
    user_id = callback.from_user.id

    await callback.message.answer("⏳ Генерирую пост...")
    await callback.answer()

    try:
        result = await post_generator.create_idea_post(user_id)
        channels = await db.get_user_channels(user_id)

        for ch in channels:
            try:
                msg = await bot.send_message(
                    chat_id=ch["channel_id"],
                    text=result["text"],
                    parse_mode="HTML",
                )
                await db.add_post_history(
                    user_id, ch["channel_id"], "idea",
                    result["text"], message_id=msg.message_id,
                )
            except Exception as e:
                logger.error(f"Failed: {e}")
                await callback.message.answer(f"❌ Ошибка: {e}")

        if not channels:
            await callback.message.answer(f"📝 Превью:\n\n{result['text']}")
        else:
            await callback.message.answer("✅ Пост отправлен!")

    except Exception as e:
        logger.error(f"Error: {e}")
        await callback.message.answer(f"❌ Ошибка: {e}")


@router.message(Command("analyze"))
async def cmd_analyze(message: Message, bot: Bot) -> None:
    parts = message.text.split()
    symbol = parts[1].upper() if len(parts) > 1 else "BTCUSDT"
    if not symbol.endswith("USDT"):
        symbol += "USDT"

    user_id = message.from_user.id
    await message.answer(f"⏳ Анализирую {symbol}...")

    try:
        result = await post_generator.create_analysis_post(user_id, symbol)
        channels = await db.get_user_channels(user_id)

        for ch in channels:
            try:
                if result.get("chart_path"):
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
                    user_id, ch["channel_id"], "analysis",
                    result["text"], symbol=symbol, message_id=msg.message_id,
                )

            except Exception as e:
                await message.answer(f"❌ Ошибка отправки: {e}")

        if result.get("chart_path"):
            await message.answer_photo(
                photo=FSInputFile(result["chart_path"]),
                caption=f"📝 Превью:\n\n{result['text']}",
            )
        else:
            await message.answer(f"📝 Превью:\n\n{result['text']}")

    except Exception as e:
        await message.answer(f"❌ Ошибка: {e}")


@router.message(Command("status"))
async def cmd_status(message: Message) -> None:
    user_id = message.from_user.id
    channels = await db.get_user_channels(user_id)
    signals = await db.get_active_signals(user_id)
    posts = await db.get_recent_posts(user_id, 5)

    text = "📊 **Статус бота**\n\n"
    text += f"📝 Каналов: {len(channels)}\n"
    text += f"🎯 Активных сигналов: {len(signals)}\n"
    text += f"📮 Последних постов: {len(posts)}\n"

    if signals:
        text += "\n**Активные сигналы:**\n"
        for sig in signals:
            text += (
                f"• {sig['symbol']} {sig['direction']} "
                f"| Вход: {sig['entry_price']} "
                f"| PnL: {sig.get('pnl_percent', 0):+.1f}%\n"
            )

    await message.answer(text, parse_mode="Markdown")
