"""参数扫描和观测点数据模型。"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from epsloadpath.assemblies.graph import AssemblyGraph
from epsloadpath.core.block import BlockResult


@dataclass(slots=True)
class WatchItem:
    """观测点定义。"""
    block_id: str
    port_name: str
    sub_field: str | None
    label: str


def extract_watch_value(results: dict[str, BlockResult], item: WatchItem) -> Any:
    """从 DAG 执行结果中提取观测值。"""
    block_result = results[item.block_id]
    value = block_result.outputs[item.port_name]
    if item.sub_field is not None:
        value = getattr(value, item.sub_field)
    return value


@dataclass(slots=True)
class SweepConfig:
    """参数扫描配置。"""
    target_block: str
    target_param: str
    start: float
    end: float
    steps: int
    watch_items: list[WatchItem]


def execute_sweep(
    graph_factory: Callable[[], AssemblyGraph],
    config: SweepConfig,
) -> pd.DataFrame:
    """执行参数扫描，返回结果表。

    每次迭代创建新 graph 实例，避免修改共享状态。
    """
    values = np.linspace(config.start, config.end, config.steps)
    rows: list[dict[str, Any]] = []
    for val in values:
        graph = graph_factory()
        graph.set_input(config.target_block, config.target_param, float(val))
        results = graph.execute()
        row: dict[str, Any] = {config.target_param: float(val)}
        for item in config.watch_items:
            row[item.label] = extract_watch_value(results, item)
        rows.append(row)
    return pd.DataFrame(rows)
