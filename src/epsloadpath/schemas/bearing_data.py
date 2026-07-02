"""轴承参数库 schema。"""

from typing import Literal

from pydantic import BaseModel


class EYRow(BaseModel):
    """轴承 Fa/C0 到 e、Y 的表格行。"""

    fa_over_c0: float
    e: float
    Y: float


class BearingData(BaseModel):
    """轴承参数库单型号数据。"""

    designation: str
    type: Literal["ball", "roller"]
    bore_mm: float
    C_dynamic_N: float
    C0_static_N: float
    X: float
    X0: float
    Y0: float
    e_Y_table: list[EYRow]
    limiting_speed_rpm: float
    source: str
    applicable_range: str
    review_status: str
    revision: str
