"""轴布局几何数据模型。

定义单根轴上所有关键点（轴承、啮合点、载荷作用点），
用于 SVG 可视化和后续几何校核。
"""

from enum import StrEnum

from pydantic import BaseModel, Field


class PointType(StrEnum):
    """轴上关键点类型。"""

    BEARING_FIXED = "bearing_fixed"
    BEARING_FLOATING = "bearing_floating"
    MESH_LOAD = "mesh_load"


class ShaftPoint(BaseModel):
    """轴上一个关键点。"""

    label: str
    position_x_mm: float
    point_type: PointType
    radial_offset_mm: float = 0.0


class ShaftLayout(BaseModel):
    """单根轴的几何布局。"""

    name: str
    points: list[ShaftPoint] = Field(default_factory=list)
