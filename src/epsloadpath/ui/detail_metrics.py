"""详情面板顶部关键量配置。"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True)
class KeyMetricSpec:
    """单个关键量的展示规格。"""

    label: str
    unit: str
    getter: Callable[[dict[str, Any]], float]
    watch_port: str | None = None
    watch_sub: str | None = None


@dataclass(frozen=True)
class MetricValue:
    """单个关键量的展示值。"""

    label: str
    value: float
    unit: str
    watch_port: str | None
    watch_sub: str | None


def key_metrics_for_block(block_id: str, outputs: dict[str, Any]) -> list[MetricValue]:
    """从模块输出中提取右栏顶部关键量。"""
    specs = BLOCK_KEY_METRICS.get(block_id, [])
    return [
        MetricValue(
            label=spec.label,
            value=spec.getter(outputs),
            unit=spec.unit,
            watch_port=spec.watch_port,
            watch_sub=spec.watch_sub,
        )
        for spec in specs
    ]


def _scalar(key: str) -> Callable[[dict[str, Any]], float]:
    """生成标量输出取值函数。"""

    def getter(outputs: dict[str, Any]) -> float:
        return float(outputs[key])

    return getter


def _field(container_key: str, field_name: str) -> Callable[[dict[str, Any]], float]:
    """生成对象分量取值函数。"""

    def getter(outputs: dict[str, Any]) -> float:
        container = outputs[container_key]
        if isinstance(container, dict):
            return float(container[field_name])
        return float(getattr(container, field_name))

    return getter


def _reaction_magnitude(reaction: Any) -> float:
    """计算三向反力合力。"""
    force_x_N = _read_field(reaction, "force_x_N")
    force_y_N = _read_field(reaction, "force_y_N")
    force_z_N = _read_field(reaction, "force_z_N")
    return math.sqrt(force_x_N**2 + force_y_N**2 + force_z_N**2)


def _read_field(value: Any, field_name: str) -> float:
    """读取对象或字典字段并转为浮点数。"""
    if isinstance(value, dict):
        return float(value[field_name])
    return float(getattr(value, field_name))


def _motor_metrics() -> list[KeyMetricSpec]:
    """电机或输入驱动关键量。"""
    return [
        KeyMetricSpec("T_out", "Nm", _scalar("output_torque_Nm"), "output_torque_Nm"),
        KeyMetricSpec("n_out", "rpm", _scalar("output_speed_rpm"), "output_speed_rpm"),
    ]


def _pinion_metrics() -> list[KeyMetricSpec]:
    """小齿轮齿条啮合关键量。"""
    return [
        KeyMetricSpec("F_rack", "N", _scalar("rack_force_N"), "rack_force_N"),
        KeyMetricSpec("Fa", "N", _field("shaft_load", "force_x_N"), "shaft_load", "force_x_N"),
        KeyMetricSpec("Fr", "N", _field("shaft_load", "force_z_N"), "shaft_load", "force_z_N"),
    ]


def _shaft_metrics() -> list[KeyMetricSpec]:
    """轴支承合反力关键量，合力量不可 Pin。"""
    return [
        KeyMetricSpec("R_L", "N", lambda outputs: _reaction_magnitude(outputs["left_reaction"])),
        KeyMetricSpec("R_R", "N", lambda outputs: _reaction_magnitude(outputs["right_reaction"])),
    ]


def _worm_mesh_metrics() -> list[KeyMetricSpec]:
    """蜗杆蜗轮啮合关键量。"""
    return [
        KeyMetricSpec("T_out", "Nm", _scalar("output_torque_Nm"), "output_torque_Nm"),
        KeyMetricSpec(
            "Fa",
            "N",
            _field("worm_shaft_load", "force_x_N"),
            "worm_shaft_load",
            "force_x_N",
        ),
    ]


def _rack_metrics() -> list[KeyMetricSpec]:
    """齿条输出关键量。"""
    return [
        KeyMetricSpec("F_net", "N", _scalar("net_travel_force_N"), "net_travel_force_N"),
        KeyMetricSpec("tie_L", "N", _scalar("tie_rod_left_N"), "tie_rod_left_N"),
        KeyMetricSpec("tie_R", "N", _scalar("tie_rod_right_N"), "tie_rod_right_N"),
    ]


BLOCK_KEY_METRICS: dict[str, list[KeyMetricSpec]] = {
    "driver_input": _motor_metrics(),
    "motor": _motor_metrics(),
    "worm_mesh": _worm_mesh_metrics(),
    "worm_shaft": _shaft_metrics(),
    "wheel_shaft": _shaft_metrics(),
    "input_pinion_mesh": _pinion_metrics(),
    "assist_pinion_mesh": _pinion_metrics(),
    "input_pinion_shaft": _shaft_metrics(),
    "rack": _rack_metrics(),
}
