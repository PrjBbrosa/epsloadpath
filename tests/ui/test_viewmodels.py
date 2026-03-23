from epsloadpath.assemblies.stage1 import calculate_stage1_assembly
from epsloadpath.ui.presets import build_default_stage1_input
from epsloadpath.ui.viewmodels import build_stage1_workbench_view


def test_build_stage1_workbench_view_returns_summary_cards_and_modules():
    input_data = build_default_stage1_input()
    result = calculate_stage1_assembly(input_data)

    view = build_stage1_workbench_view(result, input_data)

    assert [card.key for card in view.summary_cards] == [
        "worm_output_torque",
        "rack_force",
        "worm_left_reaction",
        "worm_right_reaction",
        "wheel_left_reaction",
        "wheel_right_reaction",
    ]
    assert [section.key for section in view.modules] == [
        "worm_mesh",
        "helical_mesh",
        "worm_support",
        "wheel_support",
    ]
    assert view.summary_cards[0].value_text
    assert view.modules[0].trace_rows


def test_shaft_diagrams_are_generated():
    input_data = build_default_stage1_input()
    result = calculate_stage1_assembly(input_data)

    view = build_stage1_workbench_view(result, input_data)

    assert len(view.shaft_diagrams) == 2
    assert view.shaft_diagrams[0].key == "worm_shaft"
    assert view.shaft_diagrams[1].key == "wheel_shaft"
    assert "<svg" in view.shaft_diagrams[0].svg_html
    assert "<svg" in view.shaft_diagrams[1].svg_html


def test_block_details_follow_current_input_and_result_snapshot():
    input_data = build_default_stage1_input()
    input_data.worm_mesh.worm_pitch_diameter_mm = 40.0
    input_data.wheel_support.left_bearing.position_x_mm = 5.0
    result = calculate_stage1_assembly(input_data)

    view = build_stage1_workbench_view(result, input_data)

    worm_mesh_block = next(block for block in view.block_details if block.block_id == "worm_mesh")
    wheel_shaft_block = next(block for block in view.block_details if block.block_id == "wheel_shaft")

    worm_output = next(port for port in worm_mesh_block.output_ports if port.name == "worm_shaft_load")
    support_input = next(port for port in wheel_shaft_block.input_ports if port.name == "support_config")

    assert f"force_x_N={result.worm_mesh.worm_load.force_x_N:,.2f}" in worm_output.value_text
    assert "position_x_mm=5.0" in support_input.value_text
