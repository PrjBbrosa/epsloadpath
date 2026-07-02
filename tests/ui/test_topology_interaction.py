from epsloadpath.assemblies.stage1 import calculate_stage1_assembly
from epsloadpath.ui.presets import build_default_stage1_input
from epsloadpath.ui.topology_interaction import (
    TopologySelectionState,
    build_dual_pinion_block_results,
    build_dual_pinion_result,
    build_drawer_model,
    build_popup_model,
    build_topology_block_values,
    reduce_topology_event,
)


def test_build_topology_block_values_use_metric_and_unit_contract():
    input_data = build_default_stage1_input()
    result = calculate_stage1_assembly(input_data)

    values = build_topology_block_values(result)

    assert values["worm_shaft"]["fa_N"] == result.worm_mesh.worm_load.force_x_N
    assert values["wheel_shaft"]["t_out_Nm"] == result.worm_mesh.output_torque_Nm


def test_dual_pinion_block_results_cover_new_ids(minimal_dual_pinion_input):
    result = build_dual_pinion_result(minimal_dual_pinion_input)
    results = build_dual_pinion_block_results(minimal_dual_pinion_input, result)

    for block_id in ["input_pinion_mesh", "input_pinion_shaft", "rack", "assist_pinion_mesh"]:
        assert block_id in results
    assert "net_travel_force_N" in results["rack"].outputs


def test_build_popup_model_for_bearing_uses_current_result():
    input_data = build_default_stage1_input()
    result = calculate_stage1_assembly(input_data)

    popup = build_popup_model("brg_worm_L", input_data, result)

    assert popup is not None
    assert popup.block_id == "brg_worm_L"
    assert any(field.label == "Fy" for field in popup.fields)
    assert any(field.raw_value == result.worm_support.left_reaction.force_y_N for field in popup.fields)


def test_build_drawer_model_uses_current_support_config_snapshot():
    input_data = build_default_stage1_input()
    input_data.wheel_support.left_bearing.position_x_mm = 5.0
    result = calculate_stage1_assembly(input_data)

    drawer = build_drawer_model("wheel_shaft", input_data, result)

    assert drawer is not None
    assert drawer.block_id == "wheel_shaft"
    assert "support_config.left_bearing.position_x_mm" in drawer.content.input_html
    assert ">5<" in drawer.content.input_html


def test_build_drawer_model_uses_dual_pinion_title_for_wheel_shaft():
    input_data = build_default_stage1_input()
    result = calculate_stage1_assembly(input_data)

    drawer = build_drawer_model("wheel_shaft", input_data, result)

    assert drawer is not None
    assert drawer.title == "助力小齿轮轴"


def test_build_drawer_model_renames_worm_mesh_for_dual_pinion_view():
    input_data = build_default_stage1_input()
    result = calculate_stage1_assembly(input_data)

    drawer = build_drawer_model("worm_mesh", input_data, result)

    assert drawer is not None
    assert drawer.title == "蜗杆蜗轮副"


def test_build_drawer_model_outputs_unique_watch_labels_for_support_reactions():
    input_data = build_default_stage1_input()
    result = calculate_stage1_assembly(input_data)

    drawer = build_drawer_model("wheel_shaft", input_data, result)

    assert drawer is not None
    labels = [row.watch_item.label for row in drawer.output_rows if row.watch_item is not None]
    assert "wheel_shaft.left_reaction.force_y_N" in labels
    assert "wheel_shaft.right_reaction.force_y_N" in labels
    assert len(labels) == len(set(labels))


def test_reduce_topology_event_background_clears_popup_and_drawer():
    state = TopologySelectionState(popup_block_id="motor", drawer_block_id="worm_shaft")

    next_state = reduce_topology_event(state, block_id="", click_type="background")

    assert next_state.popup_block_id is None
    assert next_state.drawer_block_id is None


def test_reduce_topology_event_dblclick_opens_drawer_and_clears_popup():
    state = TopologySelectionState(popup_block_id="motor")

    next_state = reduce_topology_event(state, block_id="worm_shaft", click_type="dblclick")

    assert next_state.popup_block_id is None
    assert next_state.drawer_block_id == "worm_shaft"


def test_reduce_topology_event_clicking_same_popup_block_toggles_close():
    state = TopologySelectionState(popup_block_id="motor")

    next_state = reduce_topology_event(state, block_id="motor", click_type="click")

    assert next_state.popup_block_id is None
    assert next_state.drawer_block_id is None


def test_reduce_topology_event_dblclicking_same_drawer_block_toggles_close():
    state = TopologySelectionState(drawer_block_id="worm_shaft")

    next_state = reduce_topology_event(state, block_id="worm_shaft", click_type="dblclick")

    assert next_state.popup_block_id is None
    assert next_state.drawer_block_id is None


def test_reduce_topology_event_ignores_structural_nodes():
    state = TopologySelectionState(popup_block_id="motor")

    next_state = reduce_topology_event(state, block_id="input_pinion_shaft", click_type="click")

    assert next_state == state
