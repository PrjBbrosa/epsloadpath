"""Watch Panel 状态管理和 HTML 渲染。"""
from __future__ import annotations
import math
from dataclasses import dataclass, field
from typing import Any
from epsloadpath.assemblies.sweep import WatchItem, extract_watch_value
from epsloadpath.core.block import BlockResult


@dataclass
class WatchPanelState:
    """Watch Panel 状态。"""
    items: list[WatchItem] = field(default_factory=list)
    current_values: dict[str, float] = field(default_factory=dict)

    def add_item(self, item: WatchItem) -> None:
        if not any(i.label == item.label for i in self.items):
            self.items.append(item)

    def remove_item(self, label: str) -> None:
        self.items = [i for i in self.items if i.label != label]

    def refresh(self, results: dict[str, BlockResult]) -> None:
        self.current_values = {}
        for item in self.items:
            try:
                self.current_values[item.label] = extract_watch_value(results, item)
            except (KeyError, AttributeError):
                self.current_values[item.label] = float("nan")

    def clear(self) -> None:
        self.items.clear()
        self.current_values.clear()


def format_watch_value(value: float) -> str:
    """格式化 watch 值，缺失时显示破折号。"""
    return f"{value:,.2f}" if not math.isnan(value) else "—"


def render_watch_panel_html(state: WatchPanelState) -> str:
    """生成 Watch Panel HTML。"""
    if not state.items:
        return (
            '<div style="padding:12px;color:#aaa;font-size:11px;letter-spacing:1px;">'
            'No watched items. Click [Pin] on any value to add.</div>'
        )
    items_html = ""
    for item in state.items:
        val = state.current_values.get(item.label, float("nan"))
        val_str = format_watch_value(val)
        items_html += (
            f'<div style="display:inline-flex;align-items:center;gap:8px;'
            f'padding:6px 10px;border:1px solid #d0ccc6;margin:4px;">'
            f'<span style="font-size:10px;color:#888;">{item.label}</span>'
            f'<span style="font-family:SF Mono,monospace;font-size:11px;'
            f'color:#cc0000;font-weight:400;">{val_str}</span>'
            f'<button data-unpin="{item.label}" style="font-size:8px;color:#aaa;'
            f'background:none;border:none;cursor:pointer;">✕</button></div>'
        )
    return (
        f'<div style="background:#f2f0ed;border-top:1px solid #d0ccc6;padding:10px 16px;">'
        f'<div style="font-size:9px;font-weight:700;color:#888;letter-spacing:2px;'
        f'margin-bottom:6px;">WATCH PANEL</div>'
        f'<div>{items_html}</div></div>'
    )
