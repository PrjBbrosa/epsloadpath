import pytest

from epsloadpath.assemblies.stage1 import calculate_stage1_assembly
from epsloadpath.modules.helical_rack import calculate_helical_pinion_rack_mesh
from epsloadpath.modules.worm_gear import calculate_worm_gear_mesh
from epsloadpath.schemas.inputs import (
    BearingSpec,
    HelicalPinionRackInput,
    Stage1Input,
    SupportArrangement,
    TwoBearingSupportConfig,
    WormGearMeshInput,
)


def _make_stage1_input() -> Stage1Input:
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
            left_bearing=BearingSpec(name="worm_left", position_x_mm=0.0),
            right_bearing=BearingSpec(name="worm_right", position_x_mm=100.0),
            arrangement=SupportArrangement.LOCATING_FLOATING_RL,
        ),
        wheel_support=TwoBearingSupportConfig(
            left_bearing=BearingSpec(name="wheel_left", position_x_mm=30.0),
            right_bearing=BearingSpec(name="wheel_right", position_x_mm=120.0),
            arrangement=SupportArrangement.LOCATING_FLOATING_LR,
        ),
    )


def test_stage1_assembly_chains_two_mesh_modules_and_solves_four_bearings():
    input_data = _make_stage1_input()
    result = calculate_stage1_assembly(input_data)

    worm_mesh_result = calculate_worm_gear_mesh(input_data.worm_mesh)
    expected_helical_result = calculate_helical_pinion_rack_mesh(
        input_data.helical_mesh.model_copy(update={"torque_input_Nm": worm_mesh_result.output_torque_Nm})
    )

    assert result.worm_mesh.output_torque_Nm == pytest.approx(worm_mesh_result.output_torque_Nm)
    assert result.helical_mesh.rack_force_N == pytest.approx(expected_helical_result.rack_force_N)
    # 轴向力分配（由支承布置决定）
    assert result.worm_support.left_reaction.force_x_N == pytest.approx(0.0)
    assert result.worm_support.right_reaction.force_x_N == pytest.approx(-worm_mesh_result.worm_load.force_x_N)
    assert result.wheel_support.right_reaction.force_x_N == pytest.approx(0.0)
    assert result.wheel_support.left_reaction.force_x_N == pytest.approx(
        -(worm_mesh_result.wheel_load.force_x_N + expected_helical_result.shaft_load.force_x_N)
    )


def test_stage1_all_residuals_near_zero():
    """所有力和力矩残差必须接近零。"""
    input_data = _make_stage1_input()
    result = calculate_stage1_assembly(input_data)

    for check_name, residual in result.worm_support.checks.items():
        assert residual == pytest.approx(0.0, abs=1e-6), f"蜗杆轴 {check_name} 残差不为零: {residual}"
    for check_name, residual in result.wheel_support.checks.items():
        assert residual == pytest.approx(0.0, abs=1e-6), f"蜗轮轴 {check_name} 残差不为零: {residual}"


def test_stage1_worm_loads_have_nonzero_moments():
    """附加弯矩应非零（齿面力不在轴线上）。"""
    input_data = _make_stage1_input()
    result = calculate_stage1_assembly(input_data)

    assert result.worm_mesh.worm_load.moment_y_Nmm != 0.0
    assert result.worm_mesh.wheel_load.moment_y_Nmm != 0.0
