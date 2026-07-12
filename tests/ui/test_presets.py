from epsloadpath.assemblies.stage1 import calculate_stage1_assembly
from epsloadpath.schemas.inputs import Stage1Input
from epsloadpath.ui.presets import build_default_dual_pinion_extras, build_default_stage1_input


def test_default_stage1_input_is_valid_and_calculable():
    input_data = build_default_stage1_input()

    assert isinstance(input_data, Stage1Input)

    result = calculate_stage1_assembly(input_data)

    assert result.worm_mesh.output_torque_Nm > 0
    assert result.helical_mesh.rack_force_N > 0
    assert result.worm_support.left_reaction.name == "worm_left"
    assert result.wheel_support.right_reaction.name == "wheel_right"


def test_default_bearing_designations_cover_worm_and_wheel_only():
    stage1 = build_default_stage1_input()
    extras = build_default_dual_pinion_extras()

    assert stage1.worm_support.left_bearing.designation == "6205"
    assert stage1.worm_support.right_bearing.designation == "6205"
    assert stage1.wheel_support.left_bearing.designation == "6205"
    assert stage1.wheel_support.right_bearing.designation == "6205"
    assert extras.input_pinion_support.left_bearing.designation is None
    assert extras.input_pinion_support.right_bearing.designation is None
