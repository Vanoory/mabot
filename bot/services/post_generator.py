import json
import logging
from typing import Any

from bot import database as db
from bot.services import groq_client, market_data, smc_analyzer, chart_generator

logger = logging.getLogger(__name__)

MORNING_TEMPLATES = {
    "good_morning": {
        "name": "Доброе утро",
        "description": "Простое приветствие с планами на день",
        "style": "доброе_утро",
        "preview": "morning/morn1.PNG",
    },
    "morning_review": {
        "name": "Утренний обзор BTC",
        "description": "Короткий разбор что случилось за ночь",
        "style": "обзор_рынка",
        "preview": "morning/morn3.PNG",
    },
    "morning_motivation": {
        "name": "Мотивация",
        "description": "Мотивационный пост для трейдеров",
        "style": "мотивация",
        "preview": "morning/morn4.PNG",
    },
    "morning_plans": {
        "name": "Планы на день",
        "description": "Что будем делать сегодня",
        "style": "доброе_утро",
        "preview": "morning/morn2.PNG",
    },
    "morning_btc_chart": {
        "name": "Утро + график BTC",
        "description": "Приветствие с графиком и разбором BTC",
        "style": "обзор_рынка",
        "preview": "morning/morn5.PNG",
    },
}

ANALYSIS_TEMPLATES = {
    "analysis_basic": {
        "name": "Базовый разбор",
        "description": "Разбор монеты с графиком и текстом",
        "style": "analytical",
        "preview": "posts/post1.PNG",
    },
    "analysis_detailed": {
        "name": "Детальный разбор",
        "description": "Подробный анализ с несколькими уровнями",
        "style": "detailed",
        "preview": "posts/post2.PNG",
    },
    "signal_post": {
        "name": "Сигнал",
        "description": "Полноценный торговый сигнал",
        "style": "signal",
        "preview": "posts/post3.PNG",
    },
    "quick_review": {
        "name": "Быстрый обзор",
        "description": "Короткий комментарий по монете",
        "style": "quick",
        "preview": "posts/post4.PNG",
    },
}

IDEA_TEMPLATES = {
    "market_thoughts": {
        "name": "Мысли о рынке",
        "description": "Общие мысли о ситуации на рынке",
        "style": "мысли",
        "preview": "idea/idea1.PNG",
    },
    "news_comment": {
        "name": "Комментарий к новостям",
        "description": "Реакция на рыночные новости",
        "style": "новости",
        "preview": "idea/idea2.PNG",
    },
    "engagement": {
        "name": "Вовлечение",
        "description": "Пост для вовлечения подписчиков",
        "style": "вовлечение",
        "preview": "idea/idea4.PNG",
    },
    "trading_tip": {
        "name": "Совет по трейдингу",
        "description": "Полезный совет для трейдеров",
        "style": "совет",
        "preview": "idea/idea3.PNG",
    },
}


def get_all_templates() -> dict[str, dict[str, Any]]:
    return {
        "morning": MORNING_TEMPLATES,
        "analysis": ANALYSIS_TEMPLATES,
        "ideas": IDEA_TEMPLATES,
    }


async def _get_context(user_id: int) -> str:
    posts = await db.get_recent_posts(user_id, limit=5)
    if not posts:
        return ""
    context_parts = []
    for p in posts:
        context_parts.append(f"[{p['post_type']}] {p['content'][:200]}")
    return "\n".join(context_parts)


async def create_morning_post(
    user_id: int,
    template_key: str | None = None,
) -> dict[str, Any]:
    settings = await db.get_settings("morning_settings", user_id)
    post_settings = await db.get_settings("post_settings", user_id)
    channel_name = ""

    if template_key is None:
        if settings and settings.get("rotation_order"):
            rotation = json.loads(settings["rotation_order"]) if isinstance(settings["rotation_order"], str) else settings["rotation_order"]
            if rotation:
                template_key = rotation[0]
                rotation.append(rotation.pop(0))
                await db.save_settings("morning_settings", user_id, {"rotation_order": json.dumps(rotation)})

    if template_key is None:
        template_key = "good_morning"

    template = MORNING_TEMPLATES.get(template_key, MORNING_TEMPLATES["good_morning"])
    context = await _get_context(user_id)

    btc_context = ""
    chart_path = None

    if template_key in ("morning_review", "morning_btc_chart"):
        btc_context = await market_data.get_btc_summary()

    if template_key == "morning_btc_chart":
        try:
            chart_settings = await db.get_settings("chart_settings", user_id) or {}
            df = await market_data.get_klines("BTCUSDT", "4h", 100)
            analysis = smc_analyzer.analyze(df)
            chart_path = chart_generator.generate_chart(
                df, analysis, "BTCUSDT", "4h", chart_settings
            )
        except Exception as e:
            logger.error(f"Failed to generate morning chart: {e}")

    text = await groq_client.generate_morning_post(
        style=template["style"],
        template_name=template_key,
        btc_context=btc_context,
        previous_posts=context,
        channel_name=channel_name,
    )

    text = _apply_formatting(text, post_settings)

    return {"text": text, "chart_path": chart_path, "template": template_key}


async def create_analysis_post(
    user_id: int,
    symbol: str = "BTCUSDT",
    timeframe: str = "4h",
    template_key: str = "analysis_basic",
) -> dict[str, Any]:
    chart_settings = await db.get_settings("chart_settings", user_id) or {}
    post_settings = await db.get_settings("post_settings", user_id)
    context = await _get_context(user_id)

    df = await market_data.get_klines(symbol, timeframe, 100)
    analysis = smc_analyzer.analyze(df)

    ticker = await market_data.get_ticker_24h(symbol)
    market_info = (
        f"Цена: {float(ticker['lastPrice']):.2f}, "
        f"Изменение 24ч: {float(ticker['priceChangePercent']):+.1f}%, "
        f"Объем: ${float(ticker['quoteVolume']) / 1e6:.1f}M"
    )

    chart_path = chart_generator.generate_chart(
        df, analysis, symbol, timeframe, chart_settings
    )

    template = ANALYSIS_TEMPLATES.get(template_key, ANALYSIS_TEMPLATES["analysis_basic"])

    if template_key == "signal_post":
        signal_data = smc_analyzer.generate_signal_from_analysis(df, analysis, symbol)
        if signal_data:
            text = await groq_client.generate_signal_post(
                symbol=signal_data["symbol"],
                direction=signal_data["direction"],
                entry_price=signal_data["entry"],
                stop_loss=signal_data["stop_loss"],
                take_profits=signal_data["take_profits"],
                leverage=signal_data["leverage"],
                analysis=signal_data["analysis"],
            )
            return {
                "text": _apply_formatting(text, post_settings),
                "chart_path": chart_path,
                "template": template_key,
                "signal_data": signal_data,
            }

    text = await groq_client.generate_analysis_post(
        symbol=symbol.replace("USDT", ""),
        market_data=market_info,
        smc_analysis=analysis.summary,
        style=template["style"],
        previous_posts=context,
    )

    text = _apply_formatting(text, post_settings)

    return {"text": text, "chart_path": chart_path, "template": template_key}


async def create_idea_post(
    user_id: int,
    template_key: str | None = None,
) -> dict[str, Any]:
    settings = await db.get_settings("post_settings", user_id)
    context = await _get_context(user_id)

    if template_key is None:
        if settings and settings.get("idea_rotation"):
            rotation = json.loads(settings["idea_rotation"]) if isinstance(settings["idea_rotation"], str) else settings["idea_rotation"]
            if rotation:
                template_key = rotation[0]
                rotation.append(rotation.pop(0))
                await db.save_settings("post_settings", user_id, {"idea_rotation": json.dumps(rotation)})

    if template_key is None:
        template_key = "market_thoughts"

    template = IDEA_TEMPLATES.get(template_key, IDEA_TEMPLATES["market_thoughts"])

    btc_summary = await market_data.get_btc_summary()

    text = await groq_client.generate_idea_post(
        template_name=template["style"],
        market_context=btc_summary,
        previous_posts=context,
    )

    text = _apply_formatting(text, settings)

    return {"text": text, "chart_path": None, "template": template_key}


def _apply_formatting(text: str, post_settings: dict[str, Any] | None) -> str:
    if not post_settings:
        return text

    use_bold = post_settings.get("use_bold", True)
    use_quote = post_settings.get("use_quote", False)
    signature = post_settings.get("signature", "")
    disclaimer = post_settings.get("disclaimer", "")

    if not use_bold:
        text = text.replace("**", "")

    if use_quote and not text.startswith(">"):
        lines = text.split("\n")
        quoted = []
        in_block = False
        for line in lines:
            if not in_block and line.strip() and not line.startswith("#"):
                in_block = True
            if in_block and line.strip():
                quoted.append(f"> {line}")
                in_block = False
            else:
                quoted.append(line)
        text = "\n".join(quoted)

    if signature:
        text = f"{text}\n\n{signature}"

    if disclaimer:
        text = f"{text}\n\n{disclaimer}"

    return text
