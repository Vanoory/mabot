import json
import logging
from datetime import datetime
from typing import Any

from bot import database as db
from bot.services import market_data, groq_client

logger = logging.getLogger(__name__)

BE_MOVE_THRESHOLD = 0.5  # move to BE after 50% of first TP reached


async def check_signals() -> list[dict[str, Any]]:
    signals = await db.get_active_signals()
    updates: list[dict[str, Any]] = []

    for signal in signals:
        try:
            current_price = await market_data.get_current_price(signal["symbol"])
            take_profits = json.loads(signal["take_profits"]) if isinstance(signal["take_profits"], str) else signal["take_profits"]

            entry = signal["entry_price"]
            stop = signal["stop_loss"]
            direction = signal["direction"]
            be_moved = signal.get("be_moved", 0)

            if direction == "Long":
                pnl = ((current_price - entry) / entry) * 100 * (signal.get("leverage", 1))
            else:
                pnl = ((entry - current_price) / entry) * 100 * (signal.get("leverage", 1))

            await db.update_signal(signal["id"], {
                "current_price": current_price,
                "pnl_percent": round(pnl, 2),
            })

            if direction == "Long" and current_price <= stop:
                await _close_signal(signal, current_price, pnl, "sl_hit")
                updates.append({
                    "signal": signal,
                    "event": "sl_hit",
                    "current_price": current_price,
                    "pnl": pnl,
                })
                continue

            if direction == "Short" and current_price >= stop:
                await _close_signal(signal, current_price, pnl, "sl_hit")
                updates.append({
                    "signal": signal,
                    "event": "sl_hit",
                    "current_price": current_price,
                    "pnl": pnl,
                })
                continue

            for i, tp in enumerate(take_profits):
                if direction == "Long" and current_price >= tp:
                    if i == len(take_profits) - 1:
                        await _close_signal(signal, current_price, pnl, "tp_hit")
                        updates.append({
                            "signal": signal,
                            "event": "tp_hit",
                            "tp_index": i + 1,
                            "current_price": current_price,
                            "pnl": pnl,
                        })
                    else:
                        updates.append({
                            "signal": signal,
                            "event": "tp_partial",
                            "tp_index": i + 1,
                            "current_price": current_price,
                            "pnl": pnl,
                        })
                    break

                if direction == "Short" and current_price <= tp:
                    if i == len(take_profits) - 1:
                        await _close_signal(signal, current_price, pnl, "tp_hit")
                        updates.append({
                            "signal": signal,
                            "event": "tp_hit",
                            "tp_index": i + 1,
                            "current_price": current_price,
                            "pnl": pnl,
                        })
                    else:
                        updates.append({
                            "signal": signal,
                            "event": "tp_partial",
                            "tp_index": i + 1,
                            "current_price": current_price,
                            "pnl": pnl,
                        })
                    break

            if not be_moved and take_profits:
                first_tp = take_profits[0]
                if direction == "Long":
                    progress = (current_price - entry) / (first_tp - entry) if first_tp != entry else 0
                else:
                    progress = (entry - current_price) / (entry - first_tp) if first_tp != entry else 0

                if progress >= BE_MOVE_THRESHOLD:
                    await db.update_signal(signal["id"], {
                        "stop_loss": entry,
                        "be_moved": 1,
                    })
                    updates.append({
                        "signal": signal,
                        "event": "move_be",
                        "current_price": current_price,
                        "pnl": pnl,
                    })

        except Exception as e:
            logger.error(f"Error checking signal {signal['id']}: {e}")

    return updates


async def _close_signal(
    signal: dict[str, Any],
    current_price: float,
    pnl: float,
    reason: str,
) -> None:
    await db.update_signal(signal["id"], {
        "status": "closed",
        "current_price": current_price,
        "pnl_percent": round(pnl, 2),
        "closed_at": datetime.utcnow().isoformat(),
        "close_reason": reason,
    })


async def format_signal_update(
    update: dict[str, Any],
    channel_name: str = "",
) -> str:
    signal = update["signal"]
    event = update["event"]

    text = await groq_client.generate_signal_update(
        symbol=signal["symbol"],
        direction=signal["direction"],
        entry_price=signal["entry_price"],
        current_price=update["current_price"],
        pnl_percent=update["pnl"],
        event=event,
        channel_name=channel_name,
    )

    return text
