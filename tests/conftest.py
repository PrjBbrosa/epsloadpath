"""测试共享 fixture。"""

import pytest

from epsloadpath.schemas.dual_pinion import DualPinionInput
from epsloadpath.schemas.inputs import (
    BearingSpec,
    HelicalPinionRackInput,
    RackConfig,
    SupportArrangement,
    TwoBearingSupportConfig,
    WormGearMeshInput,
)


@pytest.fixture
def minimal_dual_pinion_input():
    """最小双小齿轮共享齿条输入。"""
    worm = WormGearMeshInput(
        torque_input_Nm=10.0,
        worm_pitch_diameter_mm=20.0,
        wheel_pitch_diameter_mm=100.0,
        lead_angle_deg=15.0,
        normal_pressure_angle_deg=20.0,
        mesh_efficiency=0.8,
        worm_mesh_position_x_mm=50.0,
        wheel_mesh_position_x_mm=10.0,
    )
    assist = HelicalPinionRackInput(
        torque_input_Nm=0.0,
        pinion_pitch_diameter_mm=50.0,
        helix_angle_deg=20.0,
        transverse_pressure_angle_deg=25.0,
        mesh_efficiency=0.9,
        mesh_position_x_mm=90.0,
        rack_mesh_position_u_mm=250.0,
    )
    input_pinion = HelicalPinionRackInput(
        torque_input_Nm=0.0,
        pinion_pitch_diameter_mm=50.0,
        helix_angle_deg=20.0,
        transverse_pressure_angle_deg=25.0,
        mesh_efficiency=0.9,
        mesh_position_x_mm=90.0,
        rack_mesh_position_u_mm=50.0,
    )

    def support(left_position_x_mm: float, right_position_x_mm: float) -> TwoBearingSupportConfig:
        return TwoBearingSupportConfig(
            left_bearing=BearingSpec(name="L", position_x_mm=left_position_x_mm),
            right_bearing=BearingSpec(name="R", position_x_mm=right_position_x_mm),
            arrangement=SupportArrangement.LOCATING_FLOATING_LR,
        )

    return DualPinionInput(
        driver_input_torque_Nm=5.0,
        input_pinion=input_pinion,
        input_pinion_support=support(0.0, 100.0),
        motor_torque_Nm=10.0,
        motor_speed_rpm=1500.0,
        worm_mesh=worm,
        worm_support=support(0.0, 100.0),
        assist_pinion=assist,
        wheel_support=support(30.0, 120.0),
        rack=RackConfig(
            support_1_position_u_mm=0.0,
            support_2_position_u_mm=300.0,
            tie_rod_left_position_u_mm=-50.0,
            tie_rod_right_position_u_mm=350.0,
            tie_rod_split=0.5,
        ),
    )
