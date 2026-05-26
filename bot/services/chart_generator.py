import os
import uuid
from typing import Any

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyArrowPatch
import mplfinance as mpf
import numpy as np
import pandas as pd

from bot.config import config
from bot.services.smc_analyzer import SMCAnalysis, OrderBlock, FVG, SwingPoint

CHARTS_DIR = config.charts_dir


def _hex_to_rgba(hex_color: str, alpha: float = 1.0) -> tuple[float, ...]:
    hex_color = hex_color.lstrip("#")
    r, g, b = int(hex_color[:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)
    return (r / 255, g / 255, b / 255, alpha)


def _make_style(chart_settings: dict[str, Any]) -> dict[str, Any]:
    bg = chart_settings.get("bg_color", "#131722")
    up_color = chart_settings.get("candle_up_color", "#26a69a")
    down_color = chart_settings.get("candle_down_color", "#ef5350")
    up_border = chart_settings.get("candle_up_border", "#26a69a")
    down_border = chart_settings.get("candle_down_border", "#ef5350")
    wick_up = chart_settings.get("wick_up_color", "#26a69a")
    wick_down = chart_settings.get("wick_down_color", "#ef5350")
    grid_color = chart_settings.get("grid_color", "#1e222d")
    grid_alpha = chart_settings.get("grid_alpha", 0.5)
    text_color = chart_settings.get("text_color", "#d1d4dc")
    price_label_color = chart_settings.get("price_label_color", "#131722")

    mc = mpf.make_marketcolors(
        up=up_color,
        down=down_color,
        edge={"up": up_border, "down": down_border},
        wick={"up": wick_up, "down": wick_down},
        volume={"up": up_color, "down": down_color},
    )

    style = mpf.make_mpf_style(
        marketcolors=mc,
        facecolor=bg,
        edgecolor=bg,
        figcolor=bg,
        gridcolor=grid_color,
        gridstyle="--",
        gridaxis="both",
        y_on_right=True,
        rc={
            "axes.labelcolor": text_color,
            "xtick.color": text_color,
            "ytick.color": text_color,
            "font.size": 9,
        },
    )

    return {"style": style, "grid_alpha": grid_alpha}


def _draw_order_blocks(
    ax: plt.Axes,
    df: pd.DataFrame,
    order_blocks: list[OrderBlock],
    chart_settings: dict[str, Any],
) -> None:
    ob_color = chart_settings.get("ob_color", "#787b86")
    ob_alpha = chart_settings.get("ob_alpha", 0.25)
    text_on_ob = chart_settings.get("text_on_ob", True)
    text_color = chart_settings.get("text_color", "#d1d4dc")

    for ob in order_blocks:
        if ob.index >= len(df):
            continue

        x_start = ob.index
        x_end = len(df) - 1

        color = ob_color
        alpha = ob_alpha

        rect = mpatches.Rectangle(
            (x_start - 0.5, ob.low),
            x_end - x_start + 1,
            ob.high - ob.low,
            linewidth=0.5,
            edgecolor=_hex_to_rgba(color, 0.5),
            facecolor=_hex_to_rgba(color, alpha),
        )
        ax.add_patch(rect)

        if text_on_ob and ob.label:
            ax.text(
                x_end - 1,
                (ob.high + ob.low) / 2,
                ob.label,
                color=text_color,
                fontsize=7,
                ha="right",
                va="center",
                alpha=0.8,
            )


def _draw_fvg(
    ax: plt.Axes,
    df: pd.DataFrame,
    fvgs: list[FVG],
    chart_settings: dict[str, Any],
) -> None:
    fvg_color = chart_settings.get("fvg_color", "#e91e63")
    fvg_alpha = chart_settings.get("fvg_alpha", 0.18)
    text_on_fvg = chart_settings.get("text_on_fvg", True)
    text_color = chart_settings.get("text_color", "#d1d4dc")

    for fvg in fvgs:
        if fvg.index >= len(df):
            continue

        x_start = fvg.index
        x_end = len(df) - 1

        rect = mpatches.Rectangle(
            (x_start - 0.5, fvg.low),
            x_end - x_start + 1,
            fvg.high - fvg.low,
            linewidth=0.5,
            edgecolor=_hex_to_rgba(fvg_color, 0.3),
            facecolor=_hex_to_rgba(fvg_color, fvg_alpha),
        )
        ax.add_patch(rect)

        if text_on_fvg and fvg.label:
            ax.text(
                x_end - 1,
                (fvg.high + fvg.low) / 2,
                fvg.label,
                color=text_color,
                fontsize=7,
                ha="right",
                va="center",
                alpha=0.8,
            )


def _draw_swing_points(
    ax: plt.Axes,
    df: pd.DataFrame,
    swings: list[SwingPoint],
    chart_settings: dict[str, Any],
) -> None:
    text_on_levels = chart_settings.get("text_on_levels", True)
    text_color = chart_settings.get("text_color", "#d1d4dc")

    for sp in swings:
        if sp.index >= len(df) or not sp.label:
            continue

        y = sp.price
        offset = (df["high"].max() - df["low"].min()) * 0.02

        if sp.swing_type == "high":
            y_text = y + offset
            va = "bottom"
        else:
            y_text = y - offset
            va = "top"

        if text_on_levels:
            ax.text(
                sp.index,
                y_text,
                sp.label,
                color=text_color,
                fontsize=7,
                ha="center",
                va=va,
                fontweight="bold",
                alpha=0.9,
            )


def _draw_levels(
    ax: plt.Axes,
    df: pd.DataFrame,
    chart_settings: dict[str, Any],
) -> None:
    line_color = chart_settings.get("line_color", "#787b86")
    current_price = df["close"].iloc[-1]

    ax.axhline(
        y=current_price,
        color=_hex_to_rgba(line_color, 0.6),
        linestyle="--",
        linewidth=0.7,
    )

    price_label_color = chart_settings.get("price_label_color", "#131722")
    price_label_text_color = chart_settings.get("price_label_text_color", "#d1d4dc")

    ax.annotate(
        f" {current_price:,.2f} ",
        xy=(len(df) - 1, current_price),
        fontsize=8,
        color=price_label_text_color,
        backgroundcolor=price_label_color,
        va="center",
        ha="left",
    )


def _draw_projection(
    ax: plt.Axes,
    df: pd.DataFrame,
    analysis: SMCAnalysis,
    chart_settings: dict[str, Any],
) -> None:
    line_color = chart_settings.get("line_color", "#787b86")
    current_price = df["close"].iloc[-1]
    last_idx = len(df) - 1

    if analysis.bias == "neutral":
        return

    projection_len = int(len(df) * 0.25)

    if analysis.bias == "bearish":
        nearby_obs = [ob for ob in analysis.order_blocks
                      if ob.ob_type == "bearish" and ob.low > current_price]
        if nearby_obs:
            target_ob = min(nearby_obs, key=lambda ob: ob.low)
            mid_ob = (target_ob.high + target_ob.low) / 2

            lows_below = [s for s in analysis.swing_points
                          if s.swing_type == "low" and s.price < current_price]
            target_low = min(s.price for s in lows_below) if lows_below else current_price * 0.97

            x_points = [last_idx, last_idx + projection_len * 0.3,
                        last_idx + projection_len * 0.5, last_idx + projection_len]
            y_points = [current_price, mid_ob, mid_ob * 0.995, target_low]

            ax.plot(x_points, y_points, color=_hex_to_rgba(line_color, 0.7),
                    linewidth=1, linestyle="-")

            ax.annotate("", xy=(x_points[-1], y_points[-1]),
                        xytext=(x_points[-2], y_points[-2]),
                        arrowprops=dict(arrowstyle="->", color=_hex_to_rgba(line_color, 0.7),
                                        lw=1))

    elif analysis.bias == "bullish":
        nearby_obs = [ob for ob in analysis.order_blocks
                      if ob.ob_type == "bullish" and ob.high < current_price]
        if nearby_obs:
            target_ob = max(nearby_obs, key=lambda ob: ob.high)
            mid_ob = (target_ob.high + target_ob.low) / 2

            highs_above = [s for s in analysis.swing_points
                           if s.swing_type == "high" and s.price > current_price]
            target_high = max(s.price for s in highs_above) if highs_above else current_price * 1.03

            x_points = [last_idx, last_idx + projection_len * 0.3,
                        last_idx + projection_len * 0.5, last_idx + projection_len]
            y_points = [current_price, mid_ob, mid_ob * 1.005, target_high]

            ax.plot(x_points, y_points, color=_hex_to_rgba(line_color, 0.7),
                    linewidth=1, linestyle="-")

            ax.annotate("", xy=(x_points[-1], y_points[-1]),
                        xytext=(x_points[-2], y_points[-2]),
                        arrowprops=dict(arrowstyle="->", color=_hex_to_rgba(line_color, 0.7),
                                        lw=1))


def _add_chart_header(
    fig: plt.Figure,
    symbol: str,
    timeframe: str,
    chart_settings: dict[str, Any],
) -> None:
    text_color = chart_settings.get("text_color", "#d1d4dc")
    fig.text(
        0.05, 0.96,
        f"{symbol.replace('USDT', ' / TetherUS')} · {timeframe} · Binance",
        color=text_color,
        fontsize=9,
        va="top",
        alpha=0.8,
    )


def generate_chart(
    df: pd.DataFrame,
    analysis: SMCAnalysis,
    symbol: str = "BTCUSDT",
    timeframe: str = "1h",
    chart_settings: dict[str, Any] | None = None,
) -> str:
    if chart_settings is None:
        chart_settings = {}

    os.makedirs(CHARTS_DIR, exist_ok=True)

    zoom = chart_settings.get("zoom_level", 50)
    candle_count = max(20, min(100, zoom))
    original_len = len(df)
    if original_len > candle_count:
        trim = original_len - candle_count
        df = df.iloc[-candle_count:]

        for ob in analysis.order_blocks:
            ob.index -= trim
        for fvg in analysis.fvgs:
            fvg.index -= trim
        for sp in analysis.swing_points:
            sp.index -= trim

    # Filter to only elements visible in the chart range
    current_price = df["close"].iloc[-1]
    price_range = df["high"].max() - df["low"].min()
    max_dist = price_range * 0.5

    analysis.order_blocks = [
        ob for ob in analysis.order_blocks
        if 0 <= ob.index < len(df)
        and abs((ob.high + ob.low) / 2 - current_price) < max_dist
    ]
    # Keep only the 5 most recent OBs
    analysis.order_blocks = analysis.order_blocks[-5:]

    analysis.fvgs = [
        fvg for fvg in analysis.fvgs
        if 0 <= fvg.index < len(df)
        and abs((fvg.high + fvg.low) / 2 - current_price) < max_dist
    ]
    # Keep only the 4 most recent FVGs
    analysis.fvgs = analysis.fvgs[-4:]

    analysis.swing_points = [
        sp for sp in analysis.swing_points
        if 0 <= sp.index < len(df)
    ]
    # Keep only last 6 swing points
    analysis.swing_points = analysis.swing_points[-6:]

    style_data = _make_style(chart_settings)
    show_volume = chart_settings.get("show_volume", False)

    fig, axes = mpf.plot(
        df,
        type="candle",
        style=style_data["style"],
        volume=show_volume,
        returnfig=True,
        figsize=(12, 7),
        tight_layout=True,
        xrotation=0,
        datetime_format="%H:%M" if timeframe in ("1m", "5m", "15m", "30m", "1h", "4h") else "%d",
        scale_padding={"left": 0.1, "right": 0.25, "top": 0.3, "bottom": 0.15},
    )

    ax = axes[0]

    _draw_order_blocks(ax, df, analysis.order_blocks, chart_settings)
    _draw_fvg(ax, df, analysis.fvgs, chart_settings)
    _draw_swing_points(ax, df, analysis.swing_points, chart_settings)
    _draw_levels(ax, df, chart_settings)
    _draw_projection(ax, df, analysis, chart_settings)
    _add_chart_header(fig, symbol, timeframe, chart_settings)

    # Clip y-axis to visible price range with padding
    y_min = df["low"].min()
    y_max = df["high"].max()
    pad = (y_max - y_min) * 0.08
    ax.set_ylim(y_min - pad, y_max + pad)

    filename = f"{symbol}_{timeframe}_{uuid.uuid4().hex[:8]}.png"
    filepath = os.path.join(CHARTS_DIR, filename)
    fig.savefig(filepath, dpi=150, bbox_inches="tight",
                facecolor=fig.get_facecolor(), edgecolor="none")
    plt.close(fig)

    return filepath
