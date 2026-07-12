"""命名工况快照与 A/B 对比的纯逻辑。"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from epsloadpath.ui.topology import _format_value


@dataclass(frozen=True, slots=True)
class CompareState:
    """A/B 对比态：两个已保存工况的名称。"""

    case_a: str
    case_b: str


def save_case(
    cases: dict[str, dict[str, Any]],
    name: str,
    form_data: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """保存命名工况快照；返回新字典且不修改入参。"""
    updated = dict(cases)
    updated[name] = deepcopy(form_data)
    return updated


def delete_case(cases: dict[str, dict[str, Any]], name: str) -> dict[str, dict[str, Any]]:
    """删除命名工况；返回新字典且不修改入参。"""
    return {case_name: snapshot for case_name, snapshot in cases.items() if case_name != name}


def format_compare_value(a: float, b: float) -> str:
    """格式化 A → B (Δ%)；零基准时不计算百分比。"""
    if a == 0.0:
        delta = "—"
    else:
        delta = f"{(b - a) / abs(a) * 100.0:+.1f}%"
    return f"{_format_value(a)} → {_format_value(b)} ({delta})"
