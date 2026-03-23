from epsloadpath.assemblies.stage1 import calculate_stage1_assembly
from epsloadpath.schemas.inputs import Stage1Input
from epsloadpath.ui.presets import build_default_stage1_input


def test_default_stage1_input_is_valid_and_calculable():
    input_data = build_default_stage1_input()

    assert isinstance(input_data, Stage1Input)

    result = calculate_stage1_assembly(input_data)

    assert result.worm_mesh.output_torque_Nm > 0
    assert result.helical_mesh.rack_force_N > 0
    assert result.worm_support.left_reaction.name == "worm_left"
    assert result.wheel_support.right_reaction.name == "wheel_right"
