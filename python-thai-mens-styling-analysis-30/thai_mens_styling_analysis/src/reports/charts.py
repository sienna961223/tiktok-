from __future__ import annotations

from pathlib import Path
import struct
import zlib

import pandas as pd


COLORS = {
    "blue": (32, 94, 180),
    "green": (36, 140, 88),
    "orange": (220, 126, 36),
    "red": (196, 64, 64),
    "grid": (225, 229, 235),
    "axis": (90, 96, 110),
    "black": (30, 34, 42),
    "white": (255, 255, 255),
}


def generate_charts(focus_df: pd.DataFrame, chart_dir: Path) -> dict[str, Path]:
    chart_dir.mkdir(parents=True, exist_ok=True)
    charts = {}
    chart_specs = {
        "销售额趋势图": ("销售额_人民币", "sales_cny_trend.png", COLORS["blue"]),
        "销量趋势图": ("销量", "units_trend.png", COLORS["green"]),
        "短视频发布数量趋势图": ("短视频月度发布数量", "video_supply_trend.png", COLORS["orange"]),
        "直播场次趋势图": ("直播月度场次", "live_supply_trend.png", COLORS["red"]),
        "月度成交均价趋势图": ("成交均价_泰铢", "avg_price_trend.png", COLORS["blue"]),
    }
    for title, (column, filename, color) in chart_specs.items():
        path = chart_dir / filename
        values = focus_df[column].tolist() if column in focus_df.columns else []
        labels = focus_df["月份"].tolist() if "月份" in focus_df.columns else []
        write_line_chart(path, values, labels, color)
        charts[title] = path
    return charts


def write_line_chart(path: Path, values: list[float], labels: list[str], color: tuple[int, int, int]) -> None:
    width, height = 920, 420
    image = bytearray(COLORS["white"] * width * height)
    margin_left, margin_right, margin_top, margin_bottom = 70, 40, 40, 70
    plot_w = width - margin_left - margin_right
    plot_h = height - margin_top - margin_bottom

    for i in range(5):
        y = margin_top + int(plot_h * i / 4)
        _line(image, width, margin_left, y, width - margin_right, y, COLORS["grid"])
    _line(image, width, margin_left, margin_top, margin_left, height - margin_bottom, COLORS["axis"])
    _line(image, width, margin_left, height - margin_bottom, width - margin_right, height - margin_bottom, COLORS["axis"])

    if not values:
        _write_png(path, width, height, image)
        return

    vals = [float(v) for v in values]
    min_v, max_v = min(vals), max(vals)
    if min_v == max_v:
        min_v = 0
        max_v = max_v or 1
    padding = (max_v - min_v) * 0.08
    min_v -= padding
    max_v += padding

    points = []
    count = len(vals)
    for idx, value in enumerate(vals):
        x = margin_left + int(plot_w * idx / max(count - 1, 1))
        y = margin_top + int((max_v - value) / (max_v - min_v) * plot_h)
        points.append((x, y))

    for p1, p2 in zip(points, points[1:]):
        _line(image, width, p1[0], p1[1], p2[0], p2[1], color, thickness=3)
    for x, y in points:
        _circle(image, width, height, x, y, 5, color)

    _write_png(path, width, height, image)


def _line(
    image: bytearray,
    width: int,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    color: tuple[int, int, int],
    thickness: int = 1,
) -> None:
    dx = abs(x1 - x0)
    dy = -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy
    while True:
        for tx in range(-(thickness // 2), thickness // 2 + 1):
            for ty in range(-(thickness // 2), thickness // 2 + 1):
                _pixel(image, width, x0 + tx, y0 + ty, color)
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy


def _circle(image: bytearray, width: int, height: int, cx: int, cy: int, radius: int, color: tuple[int, int, int]) -> None:
    for x in range(cx - radius, cx + radius + 1):
        for y in range(cy - radius, cy + radius + 1):
            if 0 <= x < width and 0 <= y < height and (x - cx) ** 2 + (y - cy) ** 2 <= radius ** 2:
                _pixel(image, width, x, y, color)


def _pixel(image: bytearray, width: int, x: int, y: int, color: tuple[int, int, int]) -> None:
    if x < 0 or y < 0:
        return
    idx = (y * width + x) * 3
    if 0 <= idx <= len(image) - 3:
        image[idx : idx + 3] = bytes(color)


def _write_png(path: Path, width: int, height: int, rgb: bytearray) -> None:
    raw = bytearray()
    row_bytes = width * 3
    for y in range(height):
        raw.append(0)
        raw.extend(rgb[y * row_bytes : (y + 1) * row_bytes])
    png = b"\x89PNG\r\n\x1a\n"
    png += _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    png += _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += _chunk(b"IEND", b"")
    path.write_bytes(png)


def _chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
