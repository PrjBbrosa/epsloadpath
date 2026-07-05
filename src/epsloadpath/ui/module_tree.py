"""左栏模块树 HTML 生成。"""

from __future__ import annotations

from html import escape
from typing import Mapping

from epsloadpath.ui.topology_interaction import BLOCK_TITLES


_TREE_SECTIONS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("输入路径", ("driver_input", "input_pinion_mesh", "input_pinion_shaft", "input_brg_upper", "input_brg_lower")),
    ("助力路径", ("motor", "worm_mesh", "worm_shaft", "brg_worm_L", "brg_worm_R", "wheel_shaft", "brg_wheel_L", "brg_wheel_R")),
    ("输出路径", ("assist_pinion_mesh", "rack")),
)

_REACTION_LABELS = {
    "input_brg_upper": "INPUT BRG U",
    "input_brg_lower": "INPUT BRG L",
    "brg_worm_L": "BRG WORM L",
    "brg_worm_R": "BRG WORM R",
    "brg_wheel_L": "BRG WHEEL L",
    "brg_wheel_R": "BRG WHEEL R",
}


def build_module_tree_html(
    *,
    selected_block_id: str | None,
    block_values: Mapping[str, Mapping[str, float]],
) -> str:
    """构造可点击模块树，供左栏真实联动选中块。"""
    parts = [
        '<button class="col-left-rail" type="button">导航 · 输入</button>',
        '<div class="module-tree">',
        '<div class="module-tree-head">',
        '<div class="section-title">系统模板</div>',
        '<button id="left-collapse" class="left-collapse-btn" type="button">折叠</button>',
        "</div>",
        '<div class="module-tree-template">双小齿轮 EPS 传动链</div>',
        '<div class="section-title module-tree-title">模块树</div>',
    ]
    for title, block_ids in _TREE_SECTIONS:
        parts.append(f'<div class="module-tree-section"><div class="module-tree-section-title">{escape(title)}</div>')
        for block_id in block_ids:
            parts.append(_render_tree_item(block_id, selected_block_id, block_values.get(block_id, {})))
        parts.append("</div>")
    parts.append("</div>")
    return "\n".join(parts)


def _render_tree_item(block_id: str, selected_block_id: str | None, metrics: Mapping[str, float]) -> str:
    label = _REACTION_LABELS.get(block_id, BLOCK_TITLES.get(block_id, block_id))
    classes = "module-tree-item active" if block_id == selected_block_id else "module-tree-item"
    metric_html = _render_headline_metric(metrics)
    return (
        f'<button data-tree-block="{escape(block_id)}" class="{classes}" type="button">'
        f'<span class="module-tree-label">{escape(label)}</span>'
        f"{metric_html}"
        "</button>"
    )


def _render_headline_metric(metrics: Mapping[str, float]) -> str:
    if not metrics:
        return '<span class="module-tree-metric muted">--</span>'
    key, value = next(iter(metrics.items()))
    label, unit = _split_metric_unit(key)
    return (
        '<span class="module-tree-metric">'
        f'<span class="module-tree-metric-label">{escape(label)}</span>'
        f'<span class="module-tree-metric-value">{float(value):,.1f}</span>'
        f'<span class="module-tree-metric-unit">{escape(unit)}</span>'
        "</span>"
    )


def _split_metric_unit(key: str) -> tuple[str, str]:
    if "_" not in key:
        return key.upper(), ""
    metric, unit = key.rsplit("_", 1)
    return metric.upper(), unit
