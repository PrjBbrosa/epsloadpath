"""输入 schema。"""

from enum import StrEnum
from typing import Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from epsloadpath.data.bearings.loader import bearing_designation_exists


class SupportArrangement(StrEnum):
    """两轴承支承布置。"""

    LOCATING_FLOATING_LR = "locating_floating_lr"
    LOCATING_FLOATING_RL = "locating_floating_rl"

    @property
    def locating_is_left(self) -> bool:
        """定位（固定）端是否在左轴承。"""
        return self is SupportArrangement.LOCATING_FLOATING_LR


class BearingSpec(BaseModel):
    """轴承定义。"""

    name: str
    position_x_mm: float
    designation: str | None = None

    @field_validator("designation")
    @classmethod
    def validate_designation(cls, value: str | None) -> str | None:
        """仅接受本地参数库中可求解的轴承型号。"""
        if value is None:
            return None
        designation = value.strip()
        if not designation:
            return None
        if not bearing_designation_exists(designation):
            raise ValueError(f"轴承型号 {designation!r} 不存在于参数库")
        return designation


class ShaftLoad(BaseModel):
    """轴上的集中外载（已折算到轴线）。

    力直接平移到轴线，径向偏移产生的附加弯矩通过 moment 字段表示。
    坐标系: x=轴向, y=切向, z=径向。
    弯矩符号: 右手定则，moment_y 绕 y 轴，moment_z 绕 z 轴。
    """

    name: str
    position_x_mm: float
    force_x_N: float
    force_y_N: float
    force_z_N: float
    moment_y_Nmm: float = 0.0
    moment_z_Nmm: float = 0.0


class RackLoad(BaseModel):
    """齿条上的集中载荷。

    坐标系: U=行程, V=侧向, W=分离。
    """

    name: str
    position_u_mm: float
    force_u_N: float
    force_v_N: float
    force_w_N: float


class RackConfig(BaseModel):
    """齿条刚性双支承配置。"""

    support_1_position_u_mm: float
    support_2_position_u_mm: float
    tie_rod_left_position_u_mm: float = 0.0
    tie_rod_right_position_u_mm: float = 0.0
    tie_rod_split: float = Field(default=0.5, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_support_span(self) -> "RackConfig":
        """齿条两支承位置不能重合。"""
        if self.support_1_position_u_mm == self.support_2_position_u_mm:
            raise ValueError("齿条支承位置不能重合")
        return self


class HelicalPinionRackInput(BaseModel):
    """斜齿轮齿条啮合输入。"""

    torque_input_Nm: float
    pinion_pitch_diameter_mm: float = Field(gt=0)
    helix_angle_deg: float
    transverse_pressure_angle_deg: float
    mesh_efficiency: float
    mesh_position_x_mm: float
    rack_mesh_position_u_mm: float = 0.0

    @field_validator("mesh_efficiency")
    @classmethod
    def validate_mesh_efficiency(cls, value: float) -> float:
        if not 0 < value <= 1:
            raise ValueError("效率必须位于 (0, 1] 区间内")
        return value


class WormGearMeshInput(BaseModel):
    """蜗杆蜗轮啮合输入。

    η (mesh_efficiency) 为主输入，用于 DIN 3996 力分解。
    μ (friction_coefficient) 为可选参考值，不参与力的计算。
    """

    torque_input_Nm: float
    worm_pitch_diameter_mm: float = Field(gt=0)
    wheel_pitch_diameter_mm: float = Field(gt=0)
    lead_angle_deg: float = Field(gt=0, lt=90)
    normal_pressure_angle_deg: float = Field(gt=0, lt=90)
    mesh_efficiency: float
    friction_coefficient: Optional[float] = Field(default=None, ge=0)
    worm_mesh_position_x_mm: float
    wheel_mesh_position_x_mm: float

    @field_validator("mesh_efficiency")
    @classmethod
    def validate_worm_mesh_efficiency(cls, value: float) -> float:
        if not 0 < value <= 1:
            raise ValueError("效率必须位于 (0, 1] 区间内")
        return value


class TwoBearingSupportConfig(BaseModel):
    """两轴承支承配置。"""

    left_bearing: BearingSpec
    right_bearing: BearingSpec
    arrangement: SupportArrangement


class BeltDriveConfig(BaseModel):
    """皮带带轮传动配置。"""

    driver_pitch_diameter_mm: float = Field(gt=0)
    driven_pitch_diameter_mm: float = Field(gt=0)
    wrap_angle_deg: float = Field(gt=0)
    friction_coefficient: float = Field(gt=0)
    transmission_efficiency: float = Field(gt=0, le=1)
    driver_mesh_position_x_mm: float = 0.0
    driven_mesh_position_x_mm: float = 0.0


class BushingDisplacement(BaseModel):
    """衬套三向位移。"""

    dx_mm: float
    dy_mm: float
    dz_mm: float


class BushingConfig(BaseModel):
    """衬套线性刚度配置。"""

    k_axial_N_per_mm: float = Field(ge=0)
    k_radial_N_per_mm: float = Field(ge=0)
    max_displacement_mm: float = Field(gt=0)
    preload_x_N: float = 0.0
    preload_y_N: float = 0.0
    preload_z_N: float = 0.0


class Stage1Input(BaseModel):
    """首版总装输入。"""

    worm_mesh: WormGearMeshInput
    helical_mesh: HelicalPinionRackInput
    worm_support: TwoBearingSupportConfig
    wheel_support: TwoBearingSupportConfig
