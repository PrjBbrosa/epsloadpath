"""双小齿轮共享齿条装配 schema。"""

from pydantic import BaseModel, Field

from epsloadpath.core.block import BlockResult
from epsloadpath.core.tracing import TraceStep
from epsloadpath.schemas.inputs import (
    HelicalPinionRackInput,
    RackConfig,
    TwoBearingSupportConfig,
    WormGearMeshInput,
)


class DualPinionInput(BaseModel):
    """双小齿轮共享齿条装配输入。"""

    driver_input_torque_Nm: float
    input_pinion: HelicalPinionRackInput
    input_pinion_support: TwoBearingSupportConfig
    motor_torque_Nm: float
    motor_speed_rpm: float = 0.0
    worm_mesh: WormGearMeshInput
    worm_support: TwoBearingSupportConfig
    assist_pinion: HelicalPinionRackInput
    wheel_support: TwoBearingSupportConfig
    rack: RackConfig


class DualPinionExtras(BaseModel):
    """双小齿轮拓扑的补充输入（Stage1 表单之外的参数）。

    默认值见 ui/presets.build_default_dual_pinion_extras，为演示假设，
    需按实际车型标定。
    """

    driver_input_torque_Nm: float
    input_pinion_rack_u_mm: float
    assist_pinion_rack_u_mm: float
    input_pinion_support: TwoBearingSupportConfig
    rack: RackConfig


class DualPinionResult(BaseModel):
    """双小齿轮共享齿条装配结果。"""

    driver_input: BlockResult
    input_pinion_mesh: BlockResult
    input_pinion_shaft: BlockResult
    motor: BlockResult
    worm_mesh: BlockResult
    worm_shaft: BlockResult
    wheel_shaft: BlockResult
    assist_pinion_mesh: BlockResult
    rack: BlockResult
    assumptions: list[str] = Field(default_factory=list)
    trace: list[TraceStep] = Field(default_factory=list)
