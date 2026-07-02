"""输出 schema。"""

from pydantic import BaseModel, Field

from epsloadpath.core.tracing import TraceStep
from epsloadpath.schemas.inputs import RackLoad, ShaftLoad


class BearingReaction(BaseModel):
    """轴承反力。"""

    name: str
    force_x_N: float
    force_y_N: float
    force_z_N: float


class Force3D(BaseModel):
    """三维力向量。"""

    force_x_N: float
    force_y_N: float
    force_z_N: float


class SupportSolveResult(BaseModel):
    """两轴承支承求解结果。"""

    left_reaction: BearingReaction
    right_reaction: BearingReaction
    checks: dict[str, float] = Field(default_factory=dict)
    assumptions: list[str] = Field(default_factory=list)
    trace: list[TraceStep] = Field(default_factory=list)


class HelicalPinionRackResult(BaseModel):
    """斜齿轮齿条啮合结果。"""

    rack_force_N: float
    shaft_load: ShaftLoad
    rack_load: RackLoad
    assumptions: list[str] = Field(default_factory=list)
    trace: list[TraceStep] = Field(default_factory=list)


class WormGearMeshResult(BaseModel):
    """蜗杆蜗轮啮合结果。"""

    output_torque_Nm: float
    worm_load: ShaftLoad
    wheel_load: ShaftLoad
    assumptions: list[str] = Field(default_factory=list)
    trace: list[TraceStep] = Field(default_factory=list)


class BeltDriveResult(BaseModel):
    """皮带带轮传动结果。"""

    output_torque_Nm: float
    tight_tension_N: float
    slack_tension_N: float
    driver_shaft_load: ShaftLoad
    driven_shaft_load: ShaftLoad
    assumptions: list[str] = Field(default_factory=list)
    trace: list[TraceStep] = Field(default_factory=list)


class RackSolveResult(BaseModel):
    """齿条刚性双支承求解结果。"""

    net_travel_force_N: float
    support_1_reaction: Force3D
    support_2_reaction: Force3D
    tie_rod_left_N: float
    tie_rod_right_N: float
    checks: dict[str, float] = Field(default_factory=dict)
    assumptions: list[str] = Field(default_factory=list)
    trace: list[TraceStep] = Field(default_factory=list)


class Stage1Result(BaseModel):
    """首版总装结果。"""

    worm_mesh: WormGearMeshResult
    helical_mesh: HelicalPinionRackResult
    worm_support: SupportSolveResult
    wheel_support: SupportSolveResult
    assumptions: list[str] = Field(default_factory=list)
    trace: list[TraceStep] = Field(default_factory=list)
