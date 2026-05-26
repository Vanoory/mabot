from dataclasses import dataclass, field

import numpy as np
import pandas as pd


@dataclass
class OrderBlock:
    index: int
    high: float
    low: float
    ob_type: str  # "bullish" or "bearish"
    strength: float = 1.0
    label: str = ""


@dataclass
class FVG:
    index: int
    high: float
    low: float
    fvg_type: str  # "bullish" or "bearish"
    label: str = ""


@dataclass
class LiquidityLevel:
    price: float
    level_type: str  # "high" or "low"
    index: int
    label: str = ""


@dataclass
class SwingPoint:
    index: int
    price: float
    swing_type: str  # "high" or "low"
    label: str = ""


@dataclass
class SMCAnalysis:
    order_blocks: list[OrderBlock] = field(default_factory=list)
    fvgs: list[FVG] = field(default_factory=list)
    liquidity_levels: list[LiquidityLevel] = field(default_factory=list)
    swing_points: list[SwingPoint] = field(default_factory=list)
    trend: str = "neutral"
    bias: str = "neutral"
    summary: str = ""


def find_swing_points(df: pd.DataFrame, lookback: int = 5) -> list[SwingPoint]:
    highs = df["high"].values
    lows = df["low"].values
    swings: list[SwingPoint] = []

    for i in range(lookback, len(df) - lookback):
        if all(highs[i] >= highs[i - j] for j in range(1, lookback + 1)) and \
           all(highs[i] >= highs[i + j] for j in range(1, lookback + 1)):
            swings.append(SwingPoint(index=i, price=highs[i], swing_type="high"))

        if all(lows[i] <= lows[i - j] for j in range(1, lookback + 1)) and \
           all(lows[i] <= lows[i + j] for j in range(1, lookback + 1)):
            swings.append(SwingPoint(index=i, price=lows[i], swing_type="low"))

    return swings


def find_order_blocks(df: pd.DataFrame, swings: list[SwingPoint]) -> list[OrderBlock]:
    opens = df["open"].values
    closes = df["close"].values
    highs = df["high"].values
    lows = df["low"].values
    obs: list[OrderBlock] = []

    for swing in swings:
        idx = swing.index
        if idx < 2 or idx >= len(df) - 1:
            continue

        if swing.swing_type == "low":
            for j in range(max(0, idx - 3), idx):
                if closes[j] < opens[j]:
                    body_size = abs(closes[j] - opens[j])
                    avg_body = np.mean(np.abs(closes[max(0, j-10):j] - opens[max(0, j-10):j]))
                    if avg_body > 0 and body_size > avg_body * 0.5:
                        obs.append(OrderBlock(
                            index=j,
                            high=highs[j],
                            low=lows[j],
                            ob_type="bullish",
                            strength=body_size / avg_body if avg_body > 0 else 1.0,
                            label="OB",
                        ))
                        break

        elif swing.swing_type == "high":
            for j in range(max(0, idx - 3), idx):
                if closes[j] > opens[j]:
                    body_size = abs(closes[j] - opens[j])
                    avg_body = np.mean(np.abs(closes[max(0, j-10):j] - opens[max(0, j-10):j]))
                    if avg_body > 0 and body_size > avg_body * 0.5:
                        obs.append(OrderBlock(
                            index=j,
                            high=highs[j],
                            low=lows[j],
                            ob_type="bearish",
                            strength=body_size / avg_body if avg_body > 0 else 1.0,
                            label="OB",
                        ))
                        break

    return obs


def find_fvg(df: pd.DataFrame) -> list[FVG]:
    highs = df["high"].values
    lows = df["low"].values
    closes = df["close"].values
    opens = df["open"].values
    fvgs: list[FVG] = []

    for i in range(2, len(df)):
        if lows[i] > highs[i - 2]:
            fvgs.append(FVG(
                index=i - 1,
                high=lows[i],
                low=highs[i - 2],
                fvg_type="bullish",
                label="FVG",
            ))

        elif highs[i] < lows[i - 2]:
            fvgs.append(FVG(
                index=i - 1,
                high=lows[i - 2],
                low=highs[i],
                fvg_type="bearish",
                label="FVG",
            ))

    return fvgs


def find_liquidity_levels(df: pd.DataFrame, swings: list[SwingPoint]) -> list[LiquidityLevel]:
    levels: list[LiquidityLevel] = []

    swing_highs = [s for s in swings if s.swing_type == "high"]
    swing_lows = [s for s in swings if s.swing_type == "low"]

    for sh in swing_highs:
        levels.append(LiquidityLevel(
            price=sh.price,
            level_type="high",
            index=sh.index,
            label="",
        ))

    for sl in swing_lows:
        levels.append(LiquidityLevel(
            price=sl.price,
            level_type="low",
            index=sl.index,
            label="",
        ))

    return levels


def determine_trend(df: pd.DataFrame, swings: list[SwingPoint]) -> str:
    if len(swings) < 4:
        return "neutral"

    recent = swings[-4:]
    highs = [s for s in recent if s.swing_type == "high"]
    lows = [s for s in recent if s.swing_type == "low"]

    if len(highs) >= 2 and len(lows) >= 2:
        if highs[-1].price > highs[0].price and lows[-1].price > lows[0].price:
            return "bullish"
        if highs[-1].price < highs[0].price and lows[-1].price < lows[0].price:
            return "bearish"

    return "neutral"


def determine_bias(
    df: pd.DataFrame,
    trend: str,
    obs: list[OrderBlock],
    fvgs: list[FVG],
) -> str:
    current_price = df["close"].iloc[-1]

    bullish_obs_below = [ob for ob in obs if ob.ob_type == "bullish" and ob.high < current_price]
    bearish_obs_above = [ob for ob in obs if ob.ob_type == "bearish" and ob.low > current_price]

    bullish_fvgs_below = [f for f in fvgs if f.fvg_type == "bullish" and f.high < current_price]
    bearish_fvgs_above = [f for f in fvgs if f.fvg_type == "bearish" and f.low > current_price]

    bull_score = len(bullish_obs_below) + len(bullish_fvgs_below)
    bear_score = len(bearish_obs_above) + len(bearish_fvgs_above)

    if trend == "bullish":
        bull_score += 2
    elif trend == "bearish":
        bear_score += 2

    if bull_score > bear_score:
        return "bullish"
    if bear_score > bull_score:
        return "bearish"
    return "neutral"


def analyze(df: pd.DataFrame) -> SMCAnalysis:
    swings = find_swing_points(df, lookback=3)
    obs = find_order_blocks(df, swings)
    fvgs = find_fvg(df)
    liquidity = find_liquidity_levels(df, swings)
    trend = determine_trend(df, swings)
    bias = determine_bias(df, trend, obs, fvgs)

    current_price = df["close"].iloc[-1]

    nearby_obs = []
    for ob in obs:
        dist = abs(current_price - (ob.high + ob.low) / 2) / current_price
        if dist < 0.03:
            nearby_obs.append(ob)

    nearby_fvgs = []
    for fvg in fvgs:
        dist = abs(current_price - (fvg.high + fvg.low) / 2) / current_price
        if dist < 0.03:
            nearby_fvgs.append(fvg)

    summary_parts = [f"Тренд: {trend}, Bias: {bias}"]
    summary_parts.append(f"Текущая цена: {current_price:.2f}")

    if nearby_obs:
        for ob in nearby_obs[-3:]:
            summary_parts.append(
                f"{'Бычий' if ob.ob_type == 'bullish' else 'Медвежий'} OB: "
                f"{ob.low:.2f}-{ob.high:.2f}"
            )

    if nearby_fvgs:
        for fvg in nearby_fvgs[-3:]:
            summary_parts.append(
                f"{'Бычий' if fvg.fvg_type == 'bullish' else 'Медвежий'} FVG: "
                f"{fvg.low:.2f}-{fvg.high:.2f}"
            )

    if liquidity:
        nearest_high = None
        nearest_low = None
        for lvl in liquidity:
            if lvl.level_type == "high" and lvl.price > current_price:
                if nearest_high is None or lvl.price < nearest_high.price:
                    nearest_high = lvl
            elif lvl.level_type == "low" and lvl.price < current_price:
                if nearest_low is None or lvl.price > nearest_low.price:
                    nearest_low = lvl

        if nearest_high:
            summary_parts.append(f"Ликвидность сверху: {nearest_high.price:.2f}")
        if nearest_low:
            summary_parts.append(f"Ликвидность снизу: {nearest_low.price:.2f}")

    for sp in swings[-4:]:
        label = "HH" if sp.swing_type == "high" else "LL"
        sp.label = label

    return SMCAnalysis(
        order_blocks=obs,
        fvgs=fvgs,
        liquidity_levels=liquidity,
        swing_points=swings,
        trend=trend,
        bias=bias,
        summary="\n".join(summary_parts),
    )


def generate_signal_from_analysis(
    df: pd.DataFrame,
    analysis: SMCAnalysis,
    symbol: str,
) -> dict | None:
    current_price = df["close"].iloc[-1]

    if analysis.bias == "neutral":
        return None

    if analysis.bias == "bullish":
        bull_obs = [ob for ob in analysis.order_blocks
                    if ob.ob_type == "bullish" and ob.high < current_price]
        if not bull_obs:
            return None

        nearest_ob = max(bull_obs, key=lambda ob: ob.high)
        entry = nearest_ob.high
        stop = nearest_ob.low * 0.998
        risk = entry - stop

        bear_obs_above = [ob for ob in analysis.order_blocks
                          if ob.ob_type == "bearish" and ob.low > current_price]
        highs_above = [s for s in analysis.swing_points
                       if s.swing_type == "high" and s.price > current_price]

        targets = sorted(
            [ob.low for ob in bear_obs_above] + [s.price for s in highs_above]
        )[:3]

        if not targets:
            targets = [entry + risk * 2, entry + risk * 3]

        return {
            "symbol": symbol,
            "direction": "Long",
            "entry": round(entry, 2),
            "stop_loss": round(stop, 2),
            "take_profits": [round(t, 2) for t in targets],
            "leverage": 10,
            "analysis": analysis.summary,
        }

    else:
        bear_obs = [ob for ob in analysis.order_blocks
                    if ob.ob_type == "bearish" and ob.low > current_price]
        if not bear_obs:
            return None

        nearest_ob = min(bear_obs, key=lambda ob: ob.low)
        entry = nearest_ob.low
        stop = nearest_ob.high * 1.002
        risk = stop - entry

        bull_obs_below = [ob for ob in analysis.order_blocks
                          if ob.ob_type == "bullish" and ob.high < current_price]
        lows_below = [s for s in analysis.swing_points
                      if s.swing_type == "low" and s.price < current_price]

        targets = sorted(
            [ob.high for ob in bull_obs_below] + [s.price for s in lows_below],
            reverse=True,
        )[:3]

        if not targets:
            targets = [entry - risk * 2, entry - risk * 3]

        return {
            "symbol": symbol,
            "direction": "Short",
            "entry": round(entry, 2),
            "stop_loss": round(stop, 2),
            "take_profits": [round(t, 2) for t in targets],
            "leverage": 10,
            "analysis": analysis.summary,
        }
