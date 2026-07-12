"""Stage1 UI 默认输入。"""

from epsloadpath.schemas.dual_pinion import DualPinionExtras
from epsloadpath.schemas.inputs import (
    BearingSpec,
    HelicalPinionRackInput,
    RackConfig,
    Stage1Input,
    SupportArrangement,
    TwoBearingSupportConfig,
    WormGearMeshInput,
)


def build_default_stage1_input() -> Stage1Input:
    """构造 Stage1 工作台默认示例输入。"""
    return Stage1Input(
        worm_mesh=WormGearMeshInput(
            torque_input_Nm=10.0,
            worm_pitch_diameter_mm=20.0,
            wheel_pitch_diameter_mm=100.0,
            lead_angle_deg=15.0,
            normal_pressure_angle_deg=20.0,
            mesh_efficiency=0.8,
            friction_coefficient=0.1,
            worm_mesh_position_x_mm=50.0,
            wheel_mesh_position_x_mm=10.0,
        ),
        helical_mesh=HelicalPinionRackInput(
            torque_input_Nm=0.0,
            pinion_pitch_diameter_mm=50.0,
            helix_angle_deg=20.0,
            transverse_pressure_angle_deg=25.0,
            mesh_efficiency=0.9,
            mesh_position_x_mm=90.0,
        ),
        worm_support=TwoBearingSupportConfig(
            left_bearing=BearingSpec(name="worm_left", position_x_mm=0.0, designation="6205"),
            right_bearing=BearingSpec(name="worm_right", position_x_mm=100.0, designation="6205"),
            arrangement=SupportArrangement.LOCATING_FLOATING_RL,
        ),
        wheel_support=TwoBearingSupportConfig(
            left_bearing=BearingSpec(name="wheel_left", position_x_mm=30.0, designation="6205"),
            right_bearing=BearingSpec(name="wheel_right", position_x_mm=120.0, designation="6205"),
            arrangement=SupportArrangement.LOCATING_FLOATING_LR,
        ),
    )


def build_default_dual_pinion_extras() -> DualPinionExtras:
    """双小齿轮拓扑默认补充参数（演示假设，需按实际车型标定）。"""
    return DualPinionExtras(
        driver_input_torque_Nm=5.0,
        input_pinion_rack_u_mm=50.0,
        assist_pinion_rack_u_mm=250.0,
        input_pinion_support=TwoBearingSupportConfig(
            left_bearing=BearingSpec(name="input_left", position_x_mm=0.0),
            right_bearing=BearingSpec(name="input_right", position_x_mm=100.0),
            arrangement=SupportArrangement.LOCATING_FLOATING_LR,
        ),
        rack=RackConfig(
            support_1_position_u_mm=0.0,
            support_2_position_u_mm=300.0,
            tie_rod_split=0.5,
        ),
    )
