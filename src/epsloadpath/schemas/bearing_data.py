"""轴承参数库 schema。"""

from typing import Literal

from pydantic import BaseModel, Field, model_validator


class EYRow(BaseModel):
    """轴承 Fa/C0 到 e、Y 的表格行。"""

    fa_over_c0: float = Field(ge=0)
    e: float = Field(gt=0)
    Y: float = Field(ge=0)


class BearingData(BaseModel):
    """轴承参数库单型号数据。"""

    designation: str
    type: Literal["ball", "roller"]
    bore_mm: float = Field(gt=0)
    C_dynamic_N: float = Field(gt=0)
    C0_static_N: float = Field(gt=0)
    X: float = Field(ge=0)
    X0: float = Field(ge=0)
    Y0: float = Field(ge=0)
    e_Y_table: list[EYRow]
    limiting_speed_rpm: float = Field(gt=0)
    axial_capable: bool = True
    source: str
    applicable_range: str
    interpolation_rule: str
    review_status: str
    revision: str
    changelog: list[str]

    @model_validator(mode="after")
    def validate_e_y_table_order(self) -> "BearingData":
        """校验 e_Y_table 的 Fa/C0 采样点严格递增。"""

        fa_values = [row.fa_over_c0 for row in self.e_Y_table]
        if any(current <= previous for previous, current in zip(fa_values, fa_values[1:])):
            raise ValueError("e_Y_table.fa_over_c0 必须严格递增")
        return self
