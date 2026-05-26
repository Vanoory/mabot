from groq import AsyncGroq

from bot.config import config

_client: AsyncGroq | None = None


def _get_client() -> AsyncGroq:
    global _client
    if _client is None:
        _client = AsyncGroq(api_key=config.groq_api_key)
    return _client


async def generate_text(
    prompt: str,
    system_prompt: str = "",
    temperature: float = 0.8,
    max_tokens: int = 1024,
) -> str:
    client = _get_client()
    messages: list[dict[str, str]] = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": prompt})

    response = await client.chat.completions.create(
        model=config.groq_model,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
    )
    return response.choices[0].message.content or ""


async def generate_morning_post(
    style: str,
    template_name: str,
    btc_context: str = "",
    previous_posts: str = "",
    channel_name: str = "",
) -> str:
    system_prompt = (
        "Ты - профессиональный трейдер который ведет телеграм канал по крипто трейдингу. "
        f"Название канала: {channel_name}. "
        "Пиши посты в стиле живого общения с подписчиками, как будто ты реальный человек. "
        "Не используй markdown разметку кроме bold (**текст**). "
        "Пиши на русском языке. Будь кратким и по делу."
    )

    prompt = f"""Напиши утренний пост для трейдинг канала.
Стиль поста: {style}
Тип шаблона: {template_name}

{f'Текущая ситуация на рынке BTC: {btc_context}' if btc_context else ''}
{f'Предыдущие посты (для контекста): {previous_posts}' if previous_posts else ''}

Правила:
- Пост должен быть коротким (2-4 предложения максимум)
- Если тип "доброе_утро" - просто приветствие и планы на день
- Если тип "обзор_рынка" - короткий анализ что было за ночь с BTC
- Если тип "мотивация" - короткая мотивационная фраза для трейдеров
- Добавь 1-2 уместных эмодзи
- Не используй хештеги
- Пиши от первого лица"""

    return await generate_text(prompt, system_prompt, temperature=0.9)


async def generate_analysis_post(
    symbol: str,
    market_data: str,
    smc_analysis: str,
    style: str = "analytical",
    previous_posts: str = "",
    channel_name: str = "",
) -> str:
    system_prompt = (
        "Ты - профессиональный трейдер, эксперт в Smart Money Concepts (SMC). "
        f"Название канала: {channel_name}. "
        "Ты делаешь разборы монет для своих подписчиков. "
        "Пиши простым языком, но с профессиональной терминологией SMC. "
        "Не используй markdown кроме bold. Пиши на русском."
    )

    prompt = f"""Напиши пост-разбор монеты для телеграм канала.

Монета: {symbol}
Рыночные данные: {market_data}
SMC анализ: {smc_analysis}
Стиль: {style}

{f'Предыдущие посты: {previous_posts}' if previous_posts else ''}

Правила:
- Начни с хештега монеты (#BTC, #ETH и тд)
- Опиши текущую ситуацию по SMC (ордер блоки, FVG, ликвидность, свинги)
- Укажи конкретные уровни цен
- Дай свое мнение куда может пойти цена
- 3-5 предложений максимум
- Добавь 1-2 эмодзи"""

    return await generate_text(prompt, system_prompt, temperature=0.7)


async def generate_signal_post(
    symbol: str,
    direction: str,
    entry_price: float,
    stop_loss: float,
    take_profits: list[float],
    leverage: int,
    analysis: str,
    channel_name: str = "",
) -> str:
    system_prompt = (
        "Ты - профессиональный трейдер который дает сигналы подписчикам. "
        f"Название канала: {channel_name}. "
        "Форматируй сигнал четко и структурированно. Пиши на русском."
    )

    tp_str = ", ".join(f"{tp}$" for tp in take_profits)
    prompt = f"""Напиши пост-сигнал для телеграм канала.

Монета: {symbol}
Направление: {direction}
Вход: {entry_price}$
Стоп-лосс: {stop_loss}$
Тейк-профиты: {tp_str}
Плечо: {leverage}x

Анализ на основе которого сигнал: {analysis}

Формат:
🔵/🔴 {symbol} - {direction}

• Вход: цена
• Стоп: цена
• Цели: цены
• Плечо: Xx

Краткое обоснование (1-2 предложения)

⚠️ Не финансовая рекомендация"""

    return await generate_text(prompt, system_prompt, temperature=0.5)


async def generate_idea_post(
    template_name: str,
    market_context: str = "",
    previous_posts: str = "",
    channel_name: str = "",
) -> str:
    system_prompt = (
        "Ты - трейдер который ведет телеграм канал. "
        f"Название канала: {channel_name}. "
        "Пиши посты для разбавления канала между аналитикой. "
        "Пиши на русском, кратко, живым языком."
    )

    prompt = f"""Напиши развлекательный/информационный пост для трейдинг канала.
Тип: {template_name}

{f'Контекст рынка: {market_context}' if market_context else ''}
{f'Предыдущие посты: {previous_posts}' if previous_posts else ''}

Типы постов:
- "новости" - короткий комментарий к рыночным новостям
- "мысли" - личные мысли о рынке
- "вовлечение" - пост для вовлечения подписчиков (голосование, вопрос)
- "совет" - полезный совет по трейдингу

Правила:
- 1-3 предложения
- 1-2 эмодзи
- Живой стиль общения"""

    return await generate_text(prompt, system_prompt, temperature=0.9)


async def generate_signal_update(
    symbol: str,
    direction: str,
    entry_price: float,
    current_price: float,
    pnl_percent: float,
    event: str,
    channel_name: str = "",
) -> str:
    system_prompt = (
        "Ты - трейдер который обновляет подписчиков о статусе сигналов. "
        f"Канал: {channel_name}. Пиши на русском, кратко."
    )

    prompt = f"""Напиши короткое обновление по сигналу.

Монета: {symbol}
Направление: {direction}
Вход: {entry_price}$
Текущая цена: {current_price}$
PnL: {pnl_percent:+.1f}%
Событие: {event}

Типы событий:
- "tp_hit" - достигнут тейк-профит
- "sl_hit" - сработал стоп-лосс
- "move_be" - переводим стоп в безубыток
- "update" - обычное обновление

Напиши 1-2 предложения с эмодзи."""

    return await generate_text(prompt, system_prompt, temperature=0.6)
