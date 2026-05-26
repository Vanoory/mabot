import logging
from typing import Any

import httpx
import pandas as pd

logger = logging.getLogger(__name__)

KUCOIN_API = "https://api.kucoin.com"

INTERVAL_MAP = {
    "1m": "1min", "5m": "5min", "15m": "15min", "30m": "30min",
    "1h": "1hour", "4h": "4hour", "1d": "1day", "1w": "1week",
}

SYMBOL_MAP_CACHE: dict[str, str] = {}


def _to_kucoin_symbol(symbol: str) -> str:
    s = symbol.upper()
    if s in SYMBOL_MAP_CACHE:
        return SYMBOL_MAP_CACHE[s]
    if "-" in s:
        return s
    for quote in ("USDT", "USDC", "BTC", "ETH"):
        if s.endswith(quote):
            result = f"{s[:-len(quote)]}-{quote}"
            SYMBOL_MAP_CACHE[s] = result
            return result
    return s


async def get_klines(
    symbol: str = "BTCUSDT",
    interval: str = "1h",
    limit: int = 100,
) -> pd.DataFrame:
    kc_symbol = _to_kucoin_symbol(symbol)
    kc_interval = INTERVAL_MAP.get(interval, "1hour")

    url = f"{KUCOIN_API}/api/v1/market/candles"
    params = {"type": kc_interval, "symbol": kc_symbol}

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(url, params=params)
        resp.raise_for_status()
        result = resp.json()

    data = result.get("data", [])
    if not data:
        raise ValueError(f"No kline data for {symbol}")

    rows = []
    for candle in data:
        rows.append({
            "timestamp": int(candle[0]),
            "open": float(candle[1]),
            "close": float(candle[2]),
            "high": float(candle[3]),
            "low": float(candle[4]),
            "volume": float(candle[5]),
        })

    df = pd.DataFrame(rows)
    df["Date"] = pd.to_datetime(df["timestamp"], unit="s")
    df.sort_values("Date", inplace=True)
    df.set_index("Date", inplace=True)

    if len(df) > limit:
        df = df.iloc[-limit:]

    return df[["open", "high", "low", "close", "volume"]]


async def get_current_price(symbol: str = "BTCUSDT") -> float:
    kc_symbol = _to_kucoin_symbol(symbol)
    url = f"{KUCOIN_API}/api/v1/market/orderbook/level1"
    params = {"symbol": kc_symbol}

    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(url, params=params)
        resp.raise_for_status()
        data = resp.json()

    return float(data["data"]["price"])


async def get_ticker_24h(symbol: str = "BTCUSDT") -> dict[str, Any]:
    kc_symbol = _to_kucoin_symbol(symbol)
    url = f"{KUCOIN_API}/api/v1/market/stats"
    params = {"symbol": kc_symbol}

    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(url, params=params)
        resp.raise_for_status()
        result = resp.json()

    d = result.get("data", {})
    return {
        "lastPrice": d.get("last", "0"),
        "priceChangePercent": str(float(d.get("changeRate", "0")) * 100),
        "highPrice": d.get("high", "0"),
        "lowPrice": d.get("low", "0"),
        "quoteVolume": d.get("volValue", "0"),
    }


async def get_top_movers(limit: int = 10) -> list[dict[str, Any]]:
    url = f"{KUCOIN_API}/api/v1/market/allTickers"

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        result = resp.json()

    tickers = result.get("data", {}).get("ticker", [])

    usdt_pairs = [
        t for t in tickers
        if t.get("symbol", "").endswith("-USDT")
        and float(t.get("volValue", 0)) > 5_000_000
    ]

    usdt_pairs.sort(
        key=lambda x: abs(float(x.get("changeRate", 0))),
        reverse=True,
    )

    return [
        {
            "symbol": t["symbol"].replace("-", ""),
            "price": float(t.get("last", 0)),
            "change_24h": float(t.get("changeRate", 0)) * 100,
            "volume": float(t.get("volValue", 0)),
        }
        for t in usdt_pairs[:limit]
    ]


async def get_btc_summary() -> str:
    try:
        ticker = await get_ticker_24h("BTCUSDT")
        price = float(ticker["lastPrice"])
        change = float(ticker["priceChangePercent"])
        high = float(ticker["highPrice"])
        low = float(ticker["lowPrice"])
        volume = float(ticker["quoteVolume"])

        direction = "вырос" if change > 0 else "упал"
        return (
            f"BTC сейчас ${price:,.0f} ({change:+.1f}% за 24ч). "
            f"За сутки {direction}. "
            f"Максимум ${high:,.0f}, минимум ${low:,.0f}. "
            f"Объем ${volume / 1e9:.1f}B."
        )
    except Exception as e:
        return f"Не удалось получить данные BTC: {e}"


WATCHLIST = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "DOGEUSDT",
    "ADAUSDT", "AVAXUSDT", "DOTUSDT", "LINKUSDT",
    "APTUSDT", "ARBUSDT", "OPUSDT", "SUIUSDT", "SEIUSDT",
]


async def scan_watchlist() -> list[dict[str, Any]]:
    results = []
    async with httpx.AsyncClient(timeout=15) as client:
        for symbol in WATCHLIST:
            try:
                kc_symbol = _to_kucoin_symbol(symbol)
                resp = await client.get(
                    f"{KUCOIN_API}/api/v1/market/stats",
                    params={"symbol": kc_symbol},
                )
                resp.raise_for_status()
                result = resp.json()
                d = result.get("data", {})
                results.append({
                    "symbol": symbol,
                    "price": float(d.get("last", 0)),
                    "change_24h": float(d.get("changeRate", 0)) * 100,
                    "volume": float(d.get("volValue", 0)),
                    "high": float(d.get("high", 0)),
                    "low": float(d.get("low", 0)),
                })
            except Exception:
                continue
    return results
