from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageColor, ImageDraw, ImageFont

from mabot.models import ChartStyle, MarketCandle, SmcZone


class ChartRenderer:
    def render(
        self,
        candles: list[MarketCandle],
        zones: list[SmcZone],
        style: ChartStyle,
        output_path: Path,
    ) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        width, height = 1280, 720
        margin_left, margin_top, margin_right, margin_bottom = 72, 42, 46, 72
        image = Image.new("RGB", (width, height), style.background)
        draw = ImageDraw.Draw(image, "RGBA")
        font = ImageFont.load_default()

        visible_count = max(35, min(len(candles), style.zoom))
        visible = candles[-visible_count:]
        high = max(candle.high for candle in visible)
        low = min(candle.low for candle in visible)
        price_span = max(high - low, 1)
        plot_width = width - margin_left - margin_right
        plot_height = height - margin_top - margin_bottom

        def x_at(index: int) -> float:
            if len(visible) <= 1:
                return margin_left
            return margin_left + index * (plot_width / (len(visible) - 1))

        def y_at(price: float) -> float:
            return margin_top + (high - price) / price_span * plot_height

        if style.background_grid:
            grid = _rgba(style.line_color, 0.18)
            for line in range(8):
                y = margin_top + plot_height * line / 7
                draw.line((margin_left, y, width - margin_right, y), fill=grid, width=1)
            for line in range(10):
                x = margin_left + plot_width * line / 9
                draw.line((x, margin_top, x, height - margin_bottom), fill=grid, width=1)

        self._draw_zones(draw, visible, candles, zones, style, x_at, y_at, margin_left, plot_width)
        self._draw_candles(draw, visible, style, x_at, y_at)
        self._draw_labels(draw, style, font, high, low, margin_left, width, height)
        image.save(output_path)
        return output_path

    def _draw_candles(
        self,
        draw: ImageDraw.ImageDraw,
        candles,
        style: ChartStyle,
        x_at,
        y_at,
    ) -> None:
        candle_width = max(4, min(16, int(820 / max(len(candles), 1))))
        for index, candle in enumerate(candles):
            x = x_at(index)
            open_y = y_at(candle.open)
            close_y = y_at(candle.close)
            high_y = y_at(candle.high)
            low_y = y_at(candle.low)
            color = style.bullish_body if candle.close >= candle.open else style.bearish_body
            draw.line((x, high_y, x, low_y), fill=ImageColor.getrgb(style.wick_color), width=2)
            top = min(open_y, close_y)
            bottom = max(open_y, close_y)
            if bottom - top < 2:
                bottom = top + 2
            draw.rounded_rectangle(
                (x - candle_width / 2, top, x + candle_width / 2, bottom),
                radius=2,
                fill=ImageColor.getrgb(color),
                outline=ImageColor.getrgb(style.border_color),
                width=1,
            )

    def _draw_zones(
        self,
        draw: ImageDraw.ImageDraw,
        visible,
        all_candles,
        zones: list[SmcZone],
        style: ChartStyle,
        x_at,
        y_at,
        margin_left: int,
        plot_width: int,
    ) -> None:
        start_offset = len(all_candles) - len(visible)
        for zone in zones:
            local_start = max(0, zone.start_index - start_offset)
            local_end = min(len(visible) - 1, zone.end_index - start_offset)
            if local_end < 0 or local_start >= len(visible):
                continue
            if zone.kind == "order_block" and not style.show_order_blocks:
                continue
            if zone.kind == "fvg" and not style.show_fvg:
                continue
            if zone.kind.startswith("swing") and not style.show_swings:
                continue

            if zone.kind in {"order_block", "fvg"}:
                color = style.order_block_color if zone.kind == "order_block" else style.fvg_color
                draw.rectangle(
                    (
                        x_at(local_start),
                        y_at(zone.high),
                        x_at(local_end) if local_end >= local_start else margin_left + plot_width,
                        y_at(zone.low),
                    ),
                    fill=_rgba(color, style.opacity),
                    outline=_rgba(color, min(style.opacity + 0.25, 1)),
                    width=2,
                )
                if style.show_text:
                    draw.text(
                        (x_at(local_start) + 4, y_at(zone.high) - 14),
                        zone.label,
                        fill=style.text_color,
                    )
            else:
                y = y_at(zone.high)
                draw.line(
                    (x_at(local_start) - 10, y, x_at(local_start) + 10, y),
                    fill=ImageColor.getrgb(style.swing_color),
                    width=2,
                )

    def _draw_labels(
        self,
        draw: ImageDraw.ImageDraw,
        style: ChartStyle,
        font,
        high: float,
        low: float,
        margin_left: int,
        width: int,
        height: int,
    ) -> None:
        draw.text(
            (margin_left, 16),
            "Real market chart + SMC markup",
            fill=style.text_color,
            font=font,
        )
        draw.text((width - 170, 16), f"H {high:.2f}", fill=style.text_color, font=font)
        draw.text((width - 170, height - 46), f"L {low:.2f}", fill=style.text_color, font=font)


def _rgba(color: str, opacity: float) -> tuple[int, int, int, int]:
    red, green, blue = ImageColor.getrgb(color)
    return red, green, blue, int(max(0, min(opacity, 1)) * 255)
