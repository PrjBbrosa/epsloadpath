"""由输入 schema 构造轴布局几何，供轴受力图渲染。"""

from __future__ import annotations

from epsloadpath.schemas.dual_pinion import DualPinionExtras
from epsloadpath.schemas.inputs import Stage1Input, TwoBearingSupportConfig
from epsloadpath.schemas.shaft_geometry import PointType, ShaftLayout, ShaftPoint


def _bearing_points(support: TwoBearingSupportConfig) -> list[ShaftPoint]:
    """按两支承布置生成固定端和浮动端点。"""
    if support.arrangement.locating_is_left:
        left_type = PointType.BEARING_FIXED
        right_type = PointType.BEARING_FLOATING
        left_label = "FIX"
        right_label = "FLT"
    else:
        left_type = PointType.BEARING_FLOATING
        right_type = PointType.BEARING_FIXED
        left_label = "FLT"
        right_label = "FIX"

    return [
        ShaftPoint(
            label=left_label,
            position_x_mm=support.left_bearing.position_x_mm,
            point_type=left_type,
        ),
        ShaftPoint(
            label=right_label,
            position_x_mm=support.right_bearing.position_x_mm,
            point_type=right_type,
        ),
    ]


def build_shaft_layout(
    block_id: str,
    stage1: Stage1Input,
    extras: DualPinionExtras,
) -> ShaftLayout | None:
    """构造指定轴块的 ShaftLayout；非轴块返回 None。"""
    if block_id == "worm_shaft":
        points = _bearing_points(stage1.worm_support)
        points.append(
            ShaftPoint(
                label="WG",
                position_x_mm=stage1.worm_mesh.worm_mesh_position_x_mm,
                point_type=PointType.MESH_LOAD,
            )
        )
        return ShaftLayout(name="蜗杆轴 · 受力示意", points=points)

    if block_id == "wheel_shaft":
        points = _bearing_points(stage1.wheel_support)
        points.append(
            ShaftPoint(
                label="WG",
                position_x_mm=stage1.worm_mesh.wheel_mesh_position_x_mm,
                point_type=PointType.MESH_LOAD,
            )
        )
        return ShaftLayout(name="助力小齿轮轴 · 受力示意", points=points)

    if block_id == "input_pinion_shaft":
        return ShaftLayout(
            name="输入小齿轮轴 · 支承",
            points=_bearing_points(extras.input_pinion_support),
        )

    return None
