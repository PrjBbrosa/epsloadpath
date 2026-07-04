import math

from epsloadpath.assemblies.sweep import extract_watch_value
from epsloadpath.assemblies.stage1 import calculate_stage1_assembly
from epsloadpath.schemas.inputs import SupportArrangement
from epsloadpath.ui.presets import build_default_stage1_input
from epsloadpath.ui.topology_interaction import (
    SELECTABLE_BLOCKS,
    TopologySelectionState,
    build_bearing_fix_flags,
    build_dual_detail_model,
    build_dual_pinion_block_results,
    build_dual_pinion_result,
    build_drawer_model,
    build_popup_model,
    build_topology_block_values,
    reduce_selection,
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


def test_summary_model_one_entry_per_compute_block(minimal_dual_pinion_input):
    from epsloadpath.ui.topology_interaction import build_summary_model

    result = build_dual_pinion_result(minimal_dual_pinion_input)
    entries = build_summary_model(minimal_dual_pinion_input, result)
    ids = [entry.block_id for entry in entries]

    assert ids == [
        "driver_input",
        "input_pinion_mesh",
        "input_pinion_shaft",
        "motor",
        "worm_mesh",
        "worm_shaft",
        "wheel_shaft",
        "assist_pinion_mesh",
        "rack",
    ]
    assert "rack" in ids and "worm_mesh" in ids
    assert len(ids) == len(set(ids))
    rack_entry = next(entry for entry in entries if entry.block_id == "rack")
    assert rack_entry.headline_label == "F_net"
    assert rack_entry.headline_unit == "N"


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


def test_selectable_blocks_cover_compute_and_reaction_nodes():
    compute_blocks = {
        "driver_input",
        "motor",
        "worm_mesh",
        "worm_shaft",
        "wheel_shaft",
        "input_pinion_mesh",
        "input_pinion_shaft",
        "assist_pinion_mesh",
        "rack",
    }
    reaction_nodes = {
        "brg_worm_L",
        "brg_worm_R",
        "brg_wheel_L",
        "brg_wheel_R",
        "input_brg_upper",
        "input_brg_lower",
    }
    structural_nodes = {
        "left_tie_rod",
        "right_tie_rod",
        "rack_preload_left",
        "rack_preload_right",
    }

    assert SELECTABLE_BLOCKS == compute_blocks | reaction_nodes
    assert SELECTABLE_BLOCKS.isdisjoint(structural_nodes)


def test_reduce_selection_click_selects_and_toggles():
    state = TopologySelectionState()

    selected = reduce_selection(state, block_id="motor", click_type="click")
    toggled = reduce_selection(selected, block_id="motor", click_type="click")
    switched = reduce_selection(selected, block_id="rack", click_type="click")

    assert selected.selected_block_id == "motor"
    assert selected.popup_block_id is None
    assert selected.drawer_block_id is None
    assert toggled.selected_block_id is None
    assert switched.selected_block_id == "rack"


def test_reduce_selection_background_clears():
    state = TopologySelectionState(
        selected_block_id="motor",
        popup_block_id="motor",
        drawer_block_id="worm_shaft",
    )

    next_state = reduce_selection(state, block_id="", click_type="background")

    assert next_state == TopologySelectionState()


def test_reduce_selection_ignores_non_selectable_and_dblclick():
    state = TopologySelectionState(
        selected_block_id="motor",
        popup_block_id="motor",
        drawer_block_id="worm_shaft",
    )

    non_selectable_state = reduce_selection(state, block_id="left_tie_rod", click_type="click")
    dblclick_state = reduce_selection(state, block_id="rack", click_type="dblclick")

    assert non_selectable_state == state
    assert dblclick_state == state


def test_arrangement_locating_side():
    assert SupportArrangement.LOCATING_FLOATING_LR.locating_is_left is True
    assert SupportArrangement.LOCATING_FLOATING_RL.locating_is_left is False


def test_detail_model_compute_block_has_metrics_and_content(minimal_dual_pinion_input):
    result = build_dual_pinion_result(minimal_dual_pinion_input)

    detail = build_dual_detail_model("rack", minimal_dual_pinion_input, result)

    assert detail is not None
    assert detail.is_reaction_node is False
    assert detail.content is not None
    assert detail.key_metrics[0].label == "F_net"


def test_all_compute_blocks_have_full_detail_content(minimal_dual_pinion_input):
    """所有计算块都应有关键量和完整详情内容；只有反力节点是简化详情。"""
    result = build_dual_pinion_result(minimal_dual_pinion_input)
    compute_blocks = [
        "driver_input",
        "motor",
        "worm_mesh",
        "worm_shaft",
        "wheel_shaft",
        "input_pinion_mesh",
        "input_pinion_shaft",
        "assist_pinion_mesh",
        "rack",
    ]

    for block_id in compute_blocks:
        detail = build_dual_detail_model(block_id, minimal_dual_pinion_input, result)
        assert detail is not None, block_id
        assert detail.is_reaction_node is False, block_id
        assert detail.key_metrics, block_id
        assert detail.content is not None, block_id


def test_detail_model_reaction_node_simplified_and_pinnable(minimal_dual_pinion_input):
    minimal_dual_pinion_input.worm_support.arrangement = SupportArrangement.LOCATING_FLOATING_RL
    result = build_dual_pinion_result(minimal_dual_pinion_input)
    block_results = build_dual_pinion_block_results(minimal_dual_pinion_input, result)

    detail = build_dual_detail_model("brg_worm_L", minimal_dual_pinion_input, result)

    assert detail is not None
    assert detail.is_reaction_node is True
    assert "FLT" in detail.title
    assert detail.content is None
    assert [field.label for field in detail.key_metrics] == ["Fx", "Fy", "Fz"]
    for field in detail.key_metrics:
        assert field.watch_item is not None
        value = extract_watch_value(block_results, field.watch_item)
        assert not math.isnan(float(value))


def test_bearing_fix_flags_follow_arrangement(minimal_dual_pinion_input):
    minimal_dual_pinion_input.worm_support.arrangement = SupportArrangement.LOCATING_FLOATING_RL

    flags = build_bearing_fix_flags(minimal_dual_pinion_input)

    assert flags["brg_worm_L"] is False
    assert flags["brg_worm_R"] is True


def test_detail_model_input_pinion_bearing_watch_mapping(minimal_dual_pinion_input):
    result = build_dual_pinion_result(minimal_dual_pinion_input)
    block_results = build_dual_pinion_block_results(minimal_dual_pinion_input, result)

    detail = build_dual_detail_model("input_brg_upper", minimal_dual_pinion_input, result)

    assert detail is not None
    assert detail.is_reaction_node is True
    assert [field.label for field in detail.key_metrics] == ["Fx", "Fy", "Fz"]
    for field in detail.key_metrics:
        assert field.watch_item is not None
        value = extract_watch_value(block_results, field.watch_item)
        assert not math.isnan(float(value))
