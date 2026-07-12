import math

import pytest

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
    build_topology_block_values,
    reduce_selection,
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


def test_compare_block_values_formats_pairs(minimal_dual_pinion_input):
    """对比值预格式化为 A → B (Δ%)，键集与单值版一致。"""
    from epsloadpath.ui.topology_interaction import (
        build_compare_block_values,
        build_dual_pinion_result,
        build_dual_topology_block_values,
    )

    base = build_dual_pinion_result(minimal_dual_pinion_input)
    boosted_input = minimal_dual_pinion_input.model_copy(deep=True)
    boosted_input.driver_input_torque_Nm *= 2
    boosted = build_dual_pinion_result(boosted_input)

    pairs = build_compare_block_values(base, boosted)
    singles = build_dual_topology_block_values(base)

    assert set(pairs) == set(singles)
    sample_block = next(iter(pairs))
    sample_field = next(iter(pairs[sample_block]))
    assert "→" in pairs[sample_block][sample_field]
    assert "%" in pairs[sample_block][sample_field] or "—" in pairs[sample_block][sample_field]


def test_diagnostics_model_collects_block_and_bearing_warnings(minimal_dual_pinion_input):
    from epsloadpath.core.block import BlockResult
    from epsloadpath.ui.topology_interaction import build_diagnostics_model

    results = {
        "worm_mesh": BlockResult(outputs={"checks": {"warnings": ["接近自锁边界"]}}),
        "rack": BlockResult(outputs={"checks": {"warnings": []}}),
    }
    entries = build_diagnostics_model(minimal_dual_pinion_input, results, error_message="求解失败：X")

    assert entries[0].severity == "error"
    assert any(entry.block_id == "worm_mesh" and entry.severity == "warning" for entry in entries)
    assert not any(entry.block_id == "rack" and entry.severity == "warning" for entry in entries)


def test_diagnostics_model_empty_when_all_clear(minimal_dual_pinion_input):
    from epsloadpath.ui.topology_interaction import build_diagnostics_model, build_dual_pinion_result

    result = build_dual_pinion_result(minimal_dual_pinion_input)

    assert build_diagnostics_model(minimal_dual_pinion_input, result) == []


def test_diagnostics_uses_explicit_bearing_source_label(minimal_dual_pinion_input):
    from epsloadpath.ui.topology_interaction import build_diagnostics_model, build_dual_pinion_result

    data = minimal_dual_pinion_input.model_copy(deep=True)
    data.worm_support.left_bearing.designation = "6205"
    data.motor_torque_Nm = 200.0
    entries = build_diagnostics_model(data, build_dual_pinion_result(data))

    assert any(entry.source_label == "BRG·L" for entry in entries)
    assert all("worm" not in entry.source_label.lower() for entry in entries)


def test_bearing_spec_rejects_unknown_designation_at_input_boundary():
    from epsloadpath.schemas.inputs import BearingSpec

    with pytest.raises(ValueError, match="轴承型号 .*参数库"):
        BearingSpec(name="未知", position_x_mm=0.0, designation="NOT_A_BEARING")


def test_unknown_bearing_designation_degrades_to_diagnostics_without_raising(minimal_dual_pinion_input):
    """历史或绕过 schema 的未知型号只能产生可见诊断，不能打断页面渲染。"""
    from epsloadpath.ui.topology_interaction import (
        build_block_warning_flags,
        build_dual_detail_model,
        build_diagnostics_model,
        build_dual_pinion_result,
    )

    data = minimal_dual_pinion_input.model_copy(deep=True)
    data.worm_support.left_bearing.designation = "NOT_A_BEARING"
    result = build_dual_pinion_result(data)

    flags = build_block_warning_flags(data, result)
    entries = build_diagnostics_model(data, result)
    bearing_detail = build_dual_detail_model("brg_worm_L", data, result)

    assert flags["worm_shaft"] is True
    assert any(
        entry.block_id == "worm_shaft"
        and entry.source_label == "BRG·L"
        and "不可识别" in entry.message
        for entry in entries
    )
    assert bearing_detail is not None
    assert any("不可识别" in warning for warning in bearing_detail.check_warnings)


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


def test_detail_model_uses_current_support_config_snapshot(minimal_dual_pinion_input):
    minimal_dual_pinion_input.wheel_support.left_bearing.position_x_mm = 5.0
    result = build_dual_pinion_result(minimal_dual_pinion_input)

    detail = build_dual_detail_model("wheel_shaft", minimal_dual_pinion_input, result)

    assert detail is not None
    assert detail.block_id == "wheel_shaft"
    assert detail.title == "助力小齿轮轴"
    assert detail.content is not None
    assert "support_config.left_bearing.position_x_mm" in detail.content.input_html
    assert ">5<" in detail.content.input_html


def test_detail_model_outputs_unique_watch_labels_for_support_reactions(minimal_dual_pinion_input):
    result = build_dual_pinion_result(minimal_dual_pinion_input)

    detail = build_dual_detail_model("wheel_shaft", minimal_dual_pinion_input, result)

    assert detail is not None
    labels = [row.watch_item.label for row in detail.output_rows if row.watch_item is not None]
    assert "wheel_shaft.left_reaction.force_y_N" in labels
    assert "wheel_shaft.right_reaction.force_y_N" in labels
    assert len(labels) == len(set(labels))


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


def test_palette_entries_cover_current_scene_blocks_only():
    """命令面板候选应与当前 scene 一一对应，不能引用历史标题 id。"""
    from epsloadpath.ui.topology_interaction import build_palette_entries
    from epsloadpath.ui.topology_model import get_dual_pinion_scene

    entries = build_palette_entries()
    expected = {node.block_id for node in get_dual_pinion_scene().nodes if node.block_id}

    assert {entry["block_id"] for entry in entries} == expected
    assert all(entry["label_cn"] and "label_en" in entry for entry in entries)
    assert "helical_rack" not in expected


def test_reduce_selection_click_selects_and_toggles():
    state = TopologySelectionState()

    selected = reduce_selection(state, block_id="motor", click_type="click")
    toggled = reduce_selection(selected, block_id="motor", click_type="click")
    switched = reduce_selection(selected, block_id="rack", click_type="click")

    assert selected.selected_block_id == "motor"
    assert toggled.selected_block_id is None
    assert switched.selected_block_id == "rack"


def test_reduce_selection_background_clears():
    state = TopologySelectionState(
        selected_block_id="motor",
        linked_group="worm_mesh",
    )

    next_state = reduce_selection(state, block_id="", click_type="background")

    assert next_state == TopologySelectionState()


def test_reduce_selection_ignores_non_selectable_and_non_click_event():
    state = TopologySelectionState(
        selected_block_id="motor",
        linked_group="worm_mesh",
    )

    non_selectable_state = reduce_selection(state, block_id="left_tie_rod", click_type="click")
    hover_state = reduce_selection(state, block_id="rack", click_type="hover")

    assert non_selectable_state == state
    assert hover_state == state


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


def test_frame_notes_attached_to_shaft_and_bearing_details(minimal_dual_pinion_input):
    from epsloadpath.ui.topology_interaction import FRAME_NOTES

    assert set(FRAME_NOTES) >= {"input_pinion_shaft", "worm_shaft", "wheel_shaft"}
    result = build_dual_pinion_result(minimal_dual_pinion_input)
    detail = build_dual_detail_model("worm_shaft", minimal_dual_pinion_input, result)

    assert detail is not None
    assert detail.frame_note is not None
    assert "x=轴向" in detail.frame_note


def test_bearing_check_results_only_for_designated_bearings(minimal_dual_pinion_input):
    """有型号的轴承产出校核结果；未填型号的跳过。"""
    from epsloadpath.ui.topology_interaction import build_bearing_check_results

    data = minimal_dual_pinion_input.model_copy(deep=True)
    data.worm_support.left_bearing.designation = "6205"
    result = build_dual_pinion_result(data)

    checks = build_bearing_check_results(data, result)
    assert "brg_worm_L" in checks
    assert "brg_worm_R" not in checks
    assert "S0" in checks["brg_worm_L"].outputs
    assert checks["brg_worm_L"].outputs["L10h"] is not None

    static_data = data.model_copy(deep=True)
    static_data.motor_speed_rpm = 0.0
    static_checks = build_bearing_check_results(
        static_data, build_dual_pinion_result(static_data)
    )
    assert static_checks["brg_worm_L"].outputs["L10h"] is None

    data.wheel_support.left_bearing.designation = "6205"
    checks = build_bearing_check_results(data, result)
    assert checks["brg_wheel_L"].outputs["L10h"] is None


def test_bearing_warnings_roll_up_to_carrier_shaft_badge(minimal_dual_pinion_input):
    """轴承警告上抛到承载轴徽章，轴承节点自身不挂。"""
    from epsloadpath.ui.topology_interaction import build_block_warning_flags

    data = minimal_dual_pinion_input.model_copy(deep=True)
    data.worm_support.left_bearing.designation = "6205"
    data.motor_torque_Nm = 200.0
    result = build_dual_pinion_result(data)

    flags = build_block_warning_flags(data, result)
    assert flags["worm_shaft"] is True
    assert flags.get("brg_worm_L") is not True


def test_bearing_warnings_surface_in_carrier_detail_checks(minimal_dual_pinion_input):
    """上抛到轴徽章的轴承 warning 也必须出现在轴详情校核报警中。"""
    data = minimal_dual_pinion_input.model_copy(deep=True)
    data.worm_support.left_bearing.designation = "6205"
    data.motor_torque_Nm = 200.0
    result = build_dual_pinion_result(data)

    detail = build_dual_detail_model("worm_shaft", data, result)

    assert detail is not None
    assert any(
        warning.startswith("BRG·L:") and "静安全 S0=" in warning
        for warning in detail.check_warnings
    )


def test_detail_input_load_indices_are_port_local(minimal_dual_pinion_input):
    result = build_dual_pinion_result(minimal_dual_pinion_input)

    detail = build_dual_detail_model("rack", minimal_dual_pinion_input, result)

    assert detail is not None
    assert detail.content is not None
    assert "loads[0].force_u_N" in detail.content.input_html
    assert "loads[1].force_u_N" in detail.content.input_html
    assert "loads[2].force_u_N" not in detail.content.input_html
    assert "loads[8].force_u_N" not in detail.content.input_html


def test_block_warning_flags_reflect_checks(minimal_dual_pinion_input):
    """警告旗标从各 block 的 checks.warnings 推导。"""
    from epsloadpath.core.block import BlockResult
    from epsloadpath.ui.topology_interaction import build_block_warning_flags

    results = {
        "worm_mesh": BlockResult(outputs={"checks": {"warnings": ["接近自锁边界"]}}),
        "rack": BlockResult(outputs={"checks": {"warnings": []}}),
        "motor": BlockResult(outputs={}),
    }

    flags = build_block_warning_flags(minimal_dual_pinion_input, results)

    assert flags == {"worm_mesh": True, "rack": False, "motor": False}
