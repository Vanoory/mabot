from __future__ import annotations

import httpx

from mabot.catalog import templates_by_kind
from mabot.config import Settings
from mabot.models import ChannelSettings, ContentKind, Signal


class ContentGenerator:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def generate(
        self,
        channel: ChannelSettings,
        kind: ContentKind,
        market_context: str,
        memory: list[str],
    ) -> str:
        prompt = self._prompt(channel, kind, market_context, memory)
        if self.settings.groq_api_key:
            try:
                return await self._groq(prompt)
            except httpx.HTTPError:
                pass
        return self._fallback(channel, kind, market_context, memory)

    async def signal_update(self, channel: ChannelSettings, signal: Signal, status: str) -> str:
        action = {
            "take_profit": "тейк достигнут",
            "stop_loss": "стоп сработал",
            "breakeven": "переводим стоп в безубыток",
        }.get(status, "обновление по сделке")
        return _format(
            f"{channel.symbol}: {action}\n\n"
            f"Вход: {signal.entry:.2f}\n"
            f"Стоп: {signal.stop_loss:.2f}\n"
            f"Тейк: {signal.take_profit:.2f}\n\n"
            "Работаем по плану: без догонок, без эмоций, только исполнение.",
            channel,
        )

    async def _groq(self, prompt: str) -> str:
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {"Authorization": f"Bearer {self.settings.groq_api_key}"}
        payload = {
            "model": self.settings.groq_model,
            "messages": [
                {
                    "role": "system",
                    "content": "Ты автор Telegram-канала по трейдингу и SMC. Пиши по-русски.",
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.8,
            "max_tokens": 700,
        }
        async with httpx.AsyncClient(timeout=25) as client:
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"].strip()

    def _prompt(
        self,
        channel: ChannelSettings,
        kind: ContentKind,
        market_context: str,
        memory: list[str],
    ) -> str:
        templates = ", ".join(template.title for template in templates_by_kind(kind))
        memory_text = "\n".join(memory[-8:]) if memory else "Память канала пока пустая."
        return (
            f"Тип поста: {kind}.\n"
            f"Стиль канала: {channel.post_style.tone}.\n"
            f"Смайлики: {channel.post_style.emoji_pack}.\n"
            f"Примеры визуальных шаблонов: {templates}.\n"
            f"Рыночный контекст: {market_context}\n"
            f"Память канала:\n{memory_text}\n\n"
            "Сгенерируй готовый Telegram-пост. Не обещай прибыль, "
            "не используй финансовые гарантии. Если это сигнал, дай понятный план: "
            "сценарий, вход, стоп, тейк, что инвалидирует идею."
        )

    def _fallback(
        self,
        channel: ChannelSettings,
        kind: ContentKind,
        market_context: str,
        memory: list[str],
    ) -> str:
        last_context = f"\n\nКонтекст канала: {memory[-1][:220]}" if memory else ""
        if kind == "morning":
            text = (
                "Доброе утро.\n\n"
                f"Сегодня смотрю {channel.symbol} без спешки: "
                "сначала контекст, потом реакция цены. "
                f"{market_context}\n\n"
                "Главное — не торговать шум, а дождаться своего сетапа."
            )
        elif kind == "idea":
            text = (
                "Мысль на день.\n\n"
                "Хороший трейд часто выглядит скучно: зона понятна, риск заранее принят, "
                "а вход не требует уговаривать себя.\n\n"
                f"{market_context}"
            )
        else:
            text = (
                f"Разбор {channel.symbol}.\n\n"
                f"{market_context}\n\n"
                "План: жду реакцию от отмеченных зон. "
                "Если цена дает подтверждение — работаю по сценарию, "
                "если структуру ломают — идею отменяю."
            )
        return _format(text + last_context, channel)


def _format(text: str, channel: ChannelSettings) -> str:
    if channel.post_style.use_quotes:
        text = text.replace("План:", "> План:")
    if channel.post_style.use_bold:
        first_line, _, tail = text.partition("\n")
        text = f"<b>{first_line}</b>\n{tail}" if tail else f"<b>{text}</b>"
    return text
