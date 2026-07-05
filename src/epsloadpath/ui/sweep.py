"""参数扫描 UI 组件。

提供参数扫描响应曲线的 Plotly 可视化和可扫描参数列表构建功能。
"""

from __future__ import annotations

from html import escape
from math import isfinite
from typing import Any

import pandas as pd

from epsloadpath.assemblies.graph import AssemblyGraph


_LINE_COLORS = ("#cc0000", "#006847", "#333333", "#d4a843", "#666666")


def _finite_numbers(values: pd.Series) -> list[float]:
    """将序列转成有限浮点数列表。"""
    numbers = pd.to_numeric(values, errors="coerce")
    return [float(value) for value in numbers if isfinite(float(value))]


def _expand_bounds(lower: float, upper: float) -> tuple[float, float]:
    """避免上下限相等导致坐标缩放除零。"""
    if lower == upper:
        delta = abs(lower) * 0.1 or 1.0
        return lower - delta, upper + delta
    return lower, upper


def _format_tick(value: float) -> str:
    """格式化坐标轴刻度。"""
    if abs(value) >= 1000 or (0 < abs(value) < 0.01):
        return f"{value:.2e}"
    return f"{value:.2f}".rstrip("0").rstrip(".")


def render_sweep_chart_html(df: pd.DataFrame, x_param: str) -> str:
    """生成不含脚本的参数扫描响应曲线 HTML。

    参数:
        df: execute_sweep 返回的 DataFrame
        x_param: X 轴参数名（扫描变量）

    返回:
        可直接嵌入 NiceGUI html 组件的 HTML 字符串
    """
    if df.empty or x_param not in df.columns:
        return '<div class="dock-status">没有可绘制的扫描数据。</div>'

    y_columns = [col for col in df.columns if col != x_param]
    if not y_columns:
        return '<div class="dock-status">扫描结果缺少输出序列。</div>'

    x_values = pd.to_numeric(df[x_param], errors="coerce")
    x_finite = _finite_numbers(df[x_param])
    y_finite: list[float] = []
    for col in y_columns:
        y_finite.extend(_finite_numbers(df[col]))
    if not x_finite or not y_finite:
        return '<div class="dock-status">扫描数据不包含有限数值。</div>'

    x_min, x_max = _expand_bounds(min(x_finite), max(x_finite))
    y_min, y_max = _expand_bounds(min(y_finite), max(y_finite))
    width, height = 760, 320
    left, right, top, bottom = 58, 20, 36, 48
    plot_w = width - left - right
    plot_h = height - top - bottom

    def x_pos(value: float) -> float:
        return left + (value - x_min) / (x_max - x_min) * plot_w

    def y_pos(value: float) -> float:
        return top + (y_max - value) / (y_max - y_min) * plot_h

    x_ticks = [x_min + (x_max - x_min) * index / 4 for index in range(5)]
    y_ticks = [y_min + (y_max - y_min) * index / 4 for index in range(5)]
    grid_parts = [
        f'<line x1="{x_pos(tick):.1f}" y1="{top}" x2="{x_pos(tick):.1f}" y2="{top + plot_h}" '
        'stroke="#eee9e2" stroke-width="1"/>'
        for tick in x_ticks
    ]
    grid_parts.extend(
        f'<line x1="{left}" y1="{y_pos(tick):.1f}" x2="{left + plot_w}" y2="{y_pos(tick):.1f}" '
        'stroke="#eee9e2" stroke-width="1"/>'
        for tick in y_ticks
    )

    axis_labels = [
        f'<text x="{x_pos(tick):.1f}" y="{height - 18}" text-anchor="middle">{escape(_format_tick(tick))}</text>'
        for tick in x_ticks
    ]
    axis_labels.extend(
        f'<text x="{left - 8}" y="{y_pos(tick) + 4:.1f}" text-anchor="end">{escape(_format_tick(tick))}</text>'
        for tick in y_ticks
    )
    axis_labels.append(
        f'<text x="{left + plot_w / 2:.1f}" y="{height - 3}" text-anchor="middle">{escape(x_param)}</text>'
    )
    axis_labels.append(
        f'<text transform="translate(14 {top + plot_h / 2:.1f}) rotate(-90)" text-anchor="middle">值</text>'
    )

    lines: list[str] = []
    legend: list[str] = []
    for index, col in enumerate(y_columns):
        color = _LINE_COLORS[index % len(_LINE_COLORS)]
        y_values = pd.to_numeric(df[col], errors="coerce")
        points = []
        for x_value, y_value in zip(x_values, y_values, strict=False):
            x_float = float(x_value)
            y_float = float(y_value)
            if isfinite(x_float) and isfinite(y_float):
                points.append(f"{x_pos(x_float):.1f},{y_pos(y_float):.1f}")
        if not points:
            continue
        lines.append(
            f'<polyline points="{" ".join(points)}" fill="none" stroke="{color}" stroke-width="2"/>'
        )
        for point in points:
            cx, cy = point.split(",")
            lines.append(f'<circle cx="{cx}" cy="{cy}" r="2.8" fill="#fff" stroke="{color}" stroke-width="1.5"/>')
        legend_x = left + (index % 3) * 220
        legend_y = 18 + (index // 3) * 16
        legend.append(
            f'<line x1="{legend_x}" y1="{legend_y}" x2="{legend_x + 18}" y2="{legend_y}" '
            f'stroke="{color}" stroke-width="2"/>'
            f'<text x="{legend_x + 24}" y="{legend_y + 4}">{escape(col)}</text>'
        )

    return (
        '<div class="sweep-svg-chart">'
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="参数扫描曲线">'
        '<rect x="0" y="0" width="760" height="320" fill="#fbfaf9"/>'
        f'{"".join(grid_parts)}'
        f'<rect x="{left}" y="{top}" width="{plot_w}" height="{plot_h}" fill="none" '
        'stroke="#d0ccc6" stroke-width="1"/>'
        f'{"".join(lines)}'
        f'<g class="sweep-axis-labels" fill="#666" font-size="10" font-family="SF Mono, Consolas, monospace">{"".join(axis_labels)}</g>'
        f'<g class="sweep-legend" fill="#000" font-size="10" font-family="SF Mono, Consolas, monospace">{"".join(legend)}</g>'
        "</svg>"
        "</div>"
    )


def build_sweep_param_options(graph: AssemblyGraph) -> list[dict[str, str]]:
    """从 DAG 静态输入生成可扫描参数列表。

    遍历图中所有 block 的静态输入，筛选数值类型参数作为可扫描对象。

    参数:
        graph: 已构建的 AssemblyGraph 实例

    返回:
        参数描述字典列表，每项包含 block_id、param、label、current
    """
    options: list[dict[str, str]] = []
    for block_id, inputs in graph._static_inputs.items():
        for param_name, value in inputs.items():
            if isinstance(value, (int, float)):
                options.append({
                    "block_id": block_id,
                    "param": param_name,
                    "label": f"{block_id}.{param_name}",
                    "current": str(value),
                })
    return options
