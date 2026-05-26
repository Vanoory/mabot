import json
import logging

from aiogram import Router, F
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    WebAppInfo,
    Message,
)

from bot import database as db
from bot.config import config

logger = logging.getLogger(__name__)
router = Router()


@router.callback_query(F.data == "settings_menu")
async def settings_menu(callback: CallbackQuery) -> None:
    webapp_url = config.webapp_url

    buttons = []

    if webapp_url:
        buttons.extend([
            [InlineKeyboardButton(
                text="🌅 Утренние посты",
                web_app=WebAppInfo(url=f"{webapp_url}/morning_settings.html"),
            )],
            [InlineKeyboardButton(
                text="📊 Настройки графика",
                web_app=WebAppInfo(url=f"{webapp_url}/chart_settings.html"),
            )],
            [InlineKeyboardButton(
                text="📝 Настройки постов",
                web_app=WebAppInfo(url=f"{webapp_url}/post_settings.html"),
            )],
        ])
    else:
        buttons.extend([
            [InlineKeyboardButton(text="🌅 Утренние посты", callback_data="morning_settings")],
            [InlineKeyboardButton(text="📊 Настройки графика", callback_data="chart_settings_inline")],
            [InlineKeyboardButton(text="📝 Настройки постов", callback_data="post_settings_inline")],
        ])

    buttons.extend([
        [InlineKeyboardButton(text="⏰ Расписание", callback_data="schedule_settings")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_main")],
    ])

    keyboard = InlineKeyboardMarkup(inline_keyboard=buttons)

    await callback.message.answer(
        "⚙️ **Настройки бота**\n\n"
        "Выберите раздел для настройки:",
        reply_markup=keyboard,
        parse_mode="Markdown",
    )
    await callback.answer()


@router.callback_query(F.data == "morning_settings")
async def morning_settings_inline(callback: CallbackQuery) -> None:
    user_id = callback.from_user.id
    settings = await db.get_settings("morning_settings", user_id)

    templates_info = (
        "🌅 **Настройки утренних постов**\n\n"
        "Доступные шаблоны:\n"
        "1. Доброе утро - простое приветствие\n"
        "2. Утренний обзор BTC - разбор за ночь\n"
        "3. Мотивация - мотивационный пост\n"
        "4. Планы на день - что будем делать\n"
        "5. Утро + график BTC - приветствие с графиком\n\n"
        "Отправьте номера шаблонов через запятую для настройки ротации.\n"
        "Например: 1,2,5,3"
    )

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Включить все", callback_data="morning_enable_all")],
        [InlineKeyboardButton(text="⏰ Время поста", callback_data="morning_set_time")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="settings_menu")],
    ])

    await callback.message.answer(templates_info, reply_markup=keyboard, parse_mode="Markdown")
    await callback.answer()


@router.callback_query(F.data == "morning_enable_all")
async def morning_enable_all(callback: CallbackQuery) -> None:
    user_id = callback.from_user.id
    all_keys = ["good_morning", "morning_review", "morning_motivation",
                "morning_plans", "morning_btc_chart"]

    await db.save_settings("morning_settings", user_id, {
        "templates": json.dumps(all_keys),
        "rotation_order": json.dumps(all_keys),
        "enabled": 1,
    })

    await callback.message.answer("✅ Все утренние шаблоны включены с ротацией!")
    await callback.answer()


@router.callback_query(F.data == "morning_set_time")
async def morning_set_time_prompt(callback: CallbackQuery) -> None:
    await callback.message.answer(
        "Отправьте время для утреннего поста в формате ЧЧ:ММ\n"
        "Например: 09:00"
    )
    await callback.answer()


@router.callback_query(F.data == "schedule_settings")
async def schedule_settings(callback: CallbackQuery) -> None:
    user_id = callback.from_user.id
    settings = await db.get_settings("schedule_settings", user_id)

    if not settings:
        settings = {
            "morning_time": "09:00",
            "analysis_times": '["12:00","16:00","20:00"]',
            "idea_times": '["14:00","18:00"]',
            "max_posts_per_day": 8,
            "timezone": "Europe/Moscow",
            "enabled": 1,
        }

    analysis_times = settings.get("analysis_times", "[]")
    if isinstance(analysis_times, str):
        analysis_times = json.loads(analysis_times)

    idea_times = settings.get("idea_times", "[]")
    if isinstance(idea_times, str):
        idea_times = json.loads(idea_times)

    text = (
        "⏰ **Расписание постов**\n\n"
        f"🌅 Утренний пост: {settings.get('morning_time', '09:00')}\n"
        f"📊 Разборы/сигналы: {', '.join(analysis_times)}\n"
        f"💡 Разное: {', '.join(idea_times)}\n"
        f"📋 Макс. постов в день: {settings.get('max_posts_per_day', 8)}\n"
        f"🌍 Часовой пояс: {settings.get('timezone', 'Europe/Moscow')}\n"
        f"{'✅ Включено' if settings.get('enabled', 1) else '❌ Выключено'}"
    )

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🌅 Изменить утро", callback_data="edit_morning_time")],
        [InlineKeyboardButton(text="📊 Изменить разборы", callback_data="edit_analysis_times")],
        [InlineKeyboardButton(text="💡 Изменить разное", callback_data="edit_idea_times")],
        [
            InlineKeyboardButton(text="✅ Вкл", callback_data="schedule_enable"),
            InlineKeyboardButton(text="❌ Выкл", callback_data="schedule_disable"),
        ],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="settings_menu")],
    ])

    await callback.message.answer(text, reply_markup=keyboard, parse_mode="Markdown")
    await callback.answer()


@router.callback_query(F.data == "edit_morning_time")
async def edit_morning_time(callback: CallbackQuery) -> None:
    await callback.message.answer(
        "Отправьте новое время утреннего поста в формате ЧЧ:ММ\n"
        "Например: 08:30"
    )
    await callback.answer()


@router.callback_query(F.data == "edit_analysis_times")
async def edit_analysis_times(callback: CallbackQuery) -> None:
    await callback.message.answer(
        "Отправьте время для разборов через запятую в формате ЧЧ:ММ\n"
        "Например: 12:00,16:00,20:00"
    )
    await callback.answer()


@router.callback_query(F.data == "edit_idea_times")
async def edit_idea_times(callback: CallbackQuery) -> None:
    await callback.message.answer(
        "Отправьте время для разнообразных постов через запятую\n"
        "Например: 14:00,18:00"
    )
    await callback.answer()


@router.callback_query(F.data == "schedule_enable")
async def schedule_enable(callback: CallbackQuery) -> None:
    user_id = callback.from_user.id
    await db.save_settings("schedule_settings", user_id, {"enabled": 1})
    await callback.message.answer("✅ Расписание включено!")
    await callback.answer()


@router.callback_query(F.data == "schedule_disable")
async def schedule_disable(callback: CallbackQuery) -> None:
    user_id = callback.from_user.id
    await db.save_settings("schedule_settings", user_id, {"enabled": 0})
    await callback.message.answer("❌ Расписание выключено!")
    await callback.answer()


@router.callback_query(F.data == "chart_settings_inline")
async def chart_settings_inline(callback: CallbackQuery) -> None:
    user_id = callback.from_user.id
    settings = await db.get_settings("chart_settings", user_id) or {}

    text = (
        "📊 **Настройки графика**\n\n"
        f"🎨 Фон: {settings.get('bg_color', '#131722')}\n"
        f"📈 Свечи вверх: {settings.get('candle_up_color', '#26a69a')}\n"
        f"📉 Свечи вниз: {settings.get('candle_down_color', '#ef5350')}\n"
        f"🔳 Ордер блок: {settings.get('ob_color', '#787b86')} "
        f"(alpha: {settings.get('ob_alpha', 0.25)})\n"
        f"🟪 FVG: {settings.get('fvg_color', '#e91e63')} "
        f"(alpha: {settings.get('fvg_alpha', 0.18)})\n"
        f"📏 Зум: {settings.get('zoom_level', 50)}\n\n"
        "Для настройки через Mini App установите WEBAPP_URL."
    )

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🌙 Тёмная тема", callback_data="chart_theme_dark")],
        [InlineKeyboardButton(text="☀️ Светлая тема", callback_data="chart_theme_light")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="settings_menu")],
    ])

    await callback.message.answer(text, reply_markup=keyboard, parse_mode="Markdown")
    await callback.answer()


@router.callback_query(F.data == "chart_theme_dark")
async def chart_theme_dark(callback: CallbackQuery) -> None:
    user_id = callback.from_user.id
    await db.save_settings("chart_settings", user_id, {
        "bg_color": "#131722",
        "candle_up_color": "#26a69a",
        "candle_down_color": "#ef5350",
        "candle_up_border": "#26a69a",
        "candle_down_border": "#ef5350",
        "wick_up_color": "#26a69a",
        "wick_down_color": "#ef5350",
        "grid_color": "#1e222d",
        "text_color": "#d1d4dc",
        "ob_color": "#787b86",
        "fvg_color": "#e91e63",
    })
    await callback.message.answer("✅ Тёмная тема графика установлена!")
    await callback.answer()


@router.callback_query(F.data == "chart_theme_light")
async def chart_theme_light(callback: CallbackQuery) -> None:
    user_id = callback.from_user.id
    await db.save_settings("chart_settings", user_id, {
        "bg_color": "#ffffff",
        "candle_up_color": "#26a69a",
        "candle_down_color": "#ef5350",
        "candle_up_border": "#26a69a",
        "candle_down_border": "#ef5350",
        "wick_up_color": "#26a69a",
        "wick_down_color": "#ef5350",
        "grid_color": "#e0e0e0",
        "text_color": "#333333",
        "ob_color": "#9e9e9e",
        "fvg_color": "#e91e63",
    })
    await callback.message.answer("✅ Светлая тема графика установлена!")
    await callback.answer()


@router.callback_query(F.data == "post_settings_inline")
async def post_settings_inline(callback: CallbackQuery) -> None:
    user_id = callback.from_user.id
    settings = await db.get_settings("post_settings", user_id) or {}

    text = (
        "📝 **Настройки постов**\n\n"
        f"**Bold**: {'✅' if settings.get('use_bold', True) else '❌'}\n"
        f"**Italic**: {'✅' if settings.get('use_italic', False) else '❌'}\n"
        f"**Quote**: {'✅' if settings.get('use_quote', False) else '❌'}\n"
        f"Стиль эмодзи: {settings.get('emoji_style', 'moderate')}\n"
        f"Подпись: {settings.get('signature', '—') or '—'}\n"
        f"Дисклеймер: {settings.get('disclaimer', '—') or '—'}"
    )

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="Bold ✅/❌", callback_data="toggle_bold"),
            InlineKeyboardButton(text="Quote ✅/❌", callback_data="toggle_quote"),
        ],
        [InlineKeyboardButton(text="✏️ Установить подпись", callback_data="set_signature")],
        [InlineKeyboardButton(text="⚠️ Установить дисклеймер", callback_data="set_disclaimer")],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="settings_menu")],
    ])

    await callback.message.answer(text, reply_markup=keyboard, parse_mode="Markdown")
    await callback.answer()


@router.callback_query(F.data == "toggle_bold")
async def toggle_bold(callback: CallbackQuery) -> None:
    user_id = callback.from_user.id
    settings = await db.get_settings("post_settings", user_id) or {}
    current = settings.get("use_bold", True)
    await db.save_settings("post_settings", user_id, {"use_bold": int(not current)})
    state = "выключен" if current else "включён"
    await callback.message.answer(f"Bold {state}")
    await callback.answer()


@router.callback_query(F.data == "toggle_quote")
async def toggle_quote(callback: CallbackQuery) -> None:
    user_id = callback.from_user.id
    settings = await db.get_settings("post_settings", user_id) or {}
    current = settings.get("use_quote", False)
    await db.save_settings("post_settings", user_id, {"use_quote": int(not current)})
    state = "выключен" if current else "включён"
    await callback.message.answer(f"Quote {state}")
    await callback.answer()


@router.callback_query(F.data == "set_signature")
async def set_signature_prompt(callback: CallbackQuery) -> None:
    await callback.message.answer("Отправьте текст подписи для постов:")
    await callback.answer()


@router.callback_query(F.data == "set_disclaimer")
async def set_disclaimer_prompt(callback: CallbackQuery) -> None:
    await callback.message.answer(
        "Отправьте текст дисклеймера.\n"
        "Например: ⚠️ Не финансовая рекомендация"
    )
    await callback.answer()


@router.callback_query(F.data == "back_to_main")
async def back_to_main(callback: CallbackQuery) -> None:
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 Добавить канал", callback_data="add_channel")],
        [InlineKeyboardButton(text="⚙️ Настройки", callback_data="settings_menu")],
        [InlineKeyboardButton(text="📝 Мои каналы", callback_data="my_channels")],
    ])

    await callback.message.answer("Главное меню:", reply_markup=keyboard)
    await callback.answer()


@router.message(F.web_app_data)
async def handle_webapp_data(message: Message) -> None:
    user_id = message.from_user.id
    data = json.loads(message.web_app_data.data)

    action = data.get("action", "")

    if action == "save_morning_settings":
        await db.save_settings("morning_settings", user_id, data.get("settings", {}))
        await message.answer("✅ Настройки утренних постов сохранены!")

    elif action == "save_chart_settings":
        await db.save_settings("chart_settings", user_id, data.get("settings", {}))
        await message.answer("✅ Настройки графика сохранены!")

    elif action == "save_post_settings":
        await db.save_settings("post_settings", user_id, data.get("settings", {}))
        await message.answer("✅ Настройки постов сохранены!")

    from bot.services.scheduler import setup_user_schedule
    await setup_user_schedule(user_id)
