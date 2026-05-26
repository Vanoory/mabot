import logging

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton

from bot import database as db

logger = logging.getLogger(__name__)
router = Router()


@router.message(Command("start"))
async def cmd_start(message: Message) -> None:
    user_id = message.from_user.id
    username = message.from_user.username

    await db.upsert_user(user_id, username)

    await db.save_settings("morning_settings", user_id, {})
    await db.save_settings("chart_settings", user_id, {})
    await db.save_settings("post_settings", user_id, {})
    await db.save_settings("schedule_settings", user_id, {})

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 Добавить канал", callback_data="add_channel")],
        [InlineKeyboardButton(text="⚙️ Настройки", callback_data="settings_menu")],
        [InlineKeyboardButton(text="📝 Мои каналы", callback_data="my_channels")],
    ])

    await message.answer(
        "👋 Привет! Я бот для автоматического ведения трейдинг каналов.\n\n"
        "Что я умею:\n"
        "• Утренние посты\n"
        "• Анализ крипто рынка (SMC)\n"
        "• Торговые сигналы\n"
        "• Разнообразный контент\n"
        "• Мониторинг сигналов\n\n"
        "Для начала добавьте канал 👇",
        reply_markup=keyboard,
    )


@router.callback_query(F.data == "add_channel")
async def add_channel_prompt(callback: CallbackQuery) -> None:
    await callback.message.answer(
        "Отправьте мне ID или username канала (например: @mychannel или -1001234567890).\n\n"
        "Убедитесь, что бот добавлен в канал как администратор с правами на публикацию."
    )
    await callback.answer()


@router.message(F.text.startswith("@") | F.text.startswith("-100"))
async def handle_channel_input(message: Message) -> None:
    user_id = message.from_user.id
    channel_input = message.text.strip()

    channel_id = channel_input
    channel_username = None

    if channel_input.startswith("@"):
        channel_username = channel_input
        channel_id = channel_input

    success = await db.add_channel(user_id, channel_id, channel_username)

    if success:
        from bot.services.scheduler import setup_user_schedule
        await setup_user_schedule(user_id)

        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⚙️ Настроить канал", callback_data="settings_menu")],
            [InlineKeyboardButton(text="🚀 Отправить тестовый пост", callback_data="test_post")],
        ])

        await message.answer(
            f"✅ Канал {channel_input} успешно добавлен!\n\n"
            "Теперь настройте бота под себя или отправьте тестовый пост.",
            reply_markup=keyboard,
        )
    else:
        await message.answer("❌ Не удалось добавить канал. Проверьте ID и попробуйте снова.")


@router.callback_query(F.data == "my_channels")
async def show_channels(callback: CallbackQuery) -> None:
    user_id = callback.from_user.id
    channels = await db.get_user_channels(user_id)

    if not channels:
        await callback.message.answer("У вас пока нет добавленных каналов.")
        await callback.answer()
        return

    text = "📝 Ваши каналы:\n\n"
    buttons = []

    for ch in channels:
        display = ch.get("channel_username") or ch["channel_id"]
        text += f"• {display}\n"
        buttons.append([InlineKeyboardButton(
            text=f"❌ Удалить {display}",
            callback_data=f"remove_channel:{ch['channel_id']}",
        )])

    buttons.append([InlineKeyboardButton(text="➕ Добавить ещё", callback_data="add_channel")])
    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)

    await callback.message.answer(text, reply_markup=keyboard)
    await callback.answer()


@router.callback_query(F.data.startswith("remove_channel:"))
async def remove_channel(callback: CallbackQuery) -> None:
    user_id = callback.from_user.id
    channel_id = callback.data.split(":", 1)[1]

    await db.remove_channel(user_id, channel_id)
    await callback.message.answer(f"✅ Канал {channel_id} удален.")
    await callback.answer()
