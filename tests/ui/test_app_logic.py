from copy import deepcopy

from epsloadpath.assemblies.sweep import WatchItem
from epsloadpath.ui.topology_interaction import TopologySelectionState, reduce_topology_event
from epsloadpath.ui.watch_panel import WatchPanelState, format_watch_value
from epsloadpath.ui.app import (
    APP_CSS,
    build_initial_state,
    get_active_detail_model,
    get_active_drawer_model,
    get_active_popup_model,
    get_active_summary,
    handle_topology_event,
    parse_topology_event_args,
    pin_watch_item,
    reset_to_default_state,
    unpin_watch_item,
    recalculate_from_form_data,
)


def test_clicking_popup_block_opens_popup_and_clears_drawer():
    state = TopologySelectionState(drawer_block_id="worm_shaft")

    next_state = reduce_topology_event(state, block_id="motor", click_type="click")

    assert next_state.popup_block_id == "motor"
    assert next_state.drawer_block_id is None


def test_watch_state_missing_value_formats_as_dash():
    state = WatchPanelState()
    state.add_item(WatchItem(block_id="missing", port_name="x", sub_field=None, label="missing.x"))
    state.refresh({})

    assert format_watch_value(state.current_values["missing.x"]) == "—"


def test_handle_topology_event_updates_single_selection_and_detail_model():
    state = build_initial_state()

    state = handle_topology_event(state, block_id="motor", click_type="click")
    detail = get_active_detail_model(state)

    assert state.selection.selected_block_id == "motor"
    assert detail is not None
    assert detail.block_id == "motor"

    cleared = handle_topology_event(state, block_id="", click_type="background")

    assert cleared.selection.selected_block_id is None
    assert get_active_detail_model(cleared) is None
    assert get_active_summary(cleared)


def test_handle_topology_event_exposes_dual_pinion_detail_nodes():
    state = build_initial_state()

    state = handle_topology_event(state, block_id="input_pinion_shaft", click_type="click")
    detail = get_active_detail_model(state)

    assert detail is not None
    assert detail.block_id == "input_pinion_shaft"

    state = handle_topology_event(state, block_id="rack", click_type="click")
    detail = get_active_detail_model(state)

    assert detail is not None
    assert detail.block_id == "rack"
    assert any(field.watch_item and field.watch_item.port_name == "net_travel_force_N" for field in detail.key_metrics)


def test_dual_input_is_pure_mapping():
    from epsloadpath.ui.presets import build_default_dual_pinion_extras, build_default_stage1_input
    from epsloadpath.ui.topology_interaction import build_dual_pinion_input

    stage1 = build_default_stage1_input()
    extras = build_default_dual_pinion_extras()
    extras.driver_input_torque_Nm = 7.5

    dual = build_dual_pinion_input(stage1, extras)

    assert dual.driver_input_torque_Nm == extras.driver_input_torque_Nm
    assert dual.motor_torque_Nm == stage1.worm_mesh.torque_input_Nm
    assert dual.motor_torque_Nm != extras.driver_input_torque_Nm
    assert dual.input_pinion.torque_input_Nm == 0.0
    assert dual.assist_pinion.torque_input_Nm == 0.0
    assert dual.input_pinion.rack_mesh_position_u_mm == extras.input_pinion_rack_u_mm
    assert dual.assist_pinion.rack_mesh_position_u_mm == extras.assist_pinion_rack_u_mm
    assert dual.input_pinion_support == extras.input_pinion_support
    assert dual.rack == extras.rack
    assert dual.worm_support == stage1.worm_support


def test_parse_topology_event_args_supports_custom_event_detail_payload():
    assert parse_topology_event_args(
        {"detail": {"blockId": "motor", "clickType": "click"}}
    ) == ("motor", "click")
    assert parse_topology_event_args({"blockId": "rack", "clickType": "background"}) == (
        "rack",
        "background",
    )
    assert parse_topology_event_args(None) == ("", "")


def test_recalculate_from_form_data_refreshes_existing_watch_values():
    state = build_initial_state()
    state = pin_watch_item(
        state,
        WatchItem(block_id="motor", port_name="output_torque_Nm", sub_field=None, label="motor.T"),
    )
    form_data = deepcopy(state.form_data)
    form_data["worm_mesh"]["torque_input_Nm"] = 7.5

    next_state = recalculate_from_form_data(form_data, state)

    assert next_state.watch_state.current_values["motor.T"] == 7.5


def test_unpin_watch_item_removes_existing_watch():
    state = build_initial_state()
    state = pin_watch_item(
        state,
        WatchItem(block_id="motor", port_name="output_torque_Nm", sub_field=None, label="motor.T"),
    )

    next_state = unpin_watch_item(state, "motor.T")

    assert not next_state.watch_state.items


def test_reset_to_default_state_preserves_watch_items_and_refreshes_values():
    state = build_initial_state()
    state = pin_watch_item(
        state,
        WatchItem(block_id="motor", port_name="output_torque_Nm", sub_field=None, label="motor.T"),
    )
    form_data = deepcopy(state.form_data)
    form_data["worm_mesh"]["torque_input_Nm"] = 7.5
    state = recalculate_from_form_data(form_data, state)

    reset_state = reset_to_default_state(state)

    assert len(reset_state.watch_state.items) == 1
    assert reset_state.watch_state.current_values["motor.T"] == reset_state.input_data.worm_mesh.torque_input_Nm
    assert reset_state.selection.popup_block_id is None
    assert reset_state.selection.drawer_block_id is None


def test_app_css_allows_topology_horizontal_scroll_for_wide_layout():
    assert ".topology-container" in APP_CSS
    assert "overflow-x: auto" in APP_CSS or "overflow-x:auto" in APP_CSS


def test_recalculate_preserves_selection_and_reads_dual_extras():
    from copy import deepcopy

    from epsloadpath.ui.app import build_initial_state, handle_topology_event, recalculate_from_form_data

    state = handle_topology_event(build_initial_state(), block_id="rack", click_type="click")
    assert state.selection.selected_block_id == "rack"

    form_data = deepcopy(state.form_data)
    form_data["dual_extras"]["driver_input_torque_Nm"] = 7.5

    next_state = recalculate_from_form_data(form_data, state)

    assert next_state.error_message is None
    assert next_state.dual_input_data.driver_input_torque_Nm == 7.5
    assert next_state.selection.selected_block_id == "rack"


def test_active_detail_and_summary_switch_on_selection():
    from epsloadpath.ui.app import (
        build_initial_state,
        get_active_detail_model,
        get_active_summary,
        handle_topology_event,
    )

    idle = build_initial_state()
    assert get_active_detail_model(idle) is None
    assert len(get_active_summary(idle)) >= 1

    selected = handle_topology_event(idle, block_id="rack", click_type="click")
    detail = get_active_detail_model(selected)
    assert detail is not None
    assert detail.block_id == "rack"


def test_active_detail_clicking_selectable_block_updates_selection():
    from epsloadpath.ui.app import build_initial_state, get_active_detail_model, handle_topology_event

    selected = handle_topology_event(build_initial_state(), block_id="rack", click_type="click")

    assert selected.selection.selected_block_id == "rack"
    assert get_active_detail_model(selected).block_id == "rack"


def test_active_detail_background_clears_selection_to_summary():
    from epsloadpath.ui.app import build_initial_state, get_active_detail_model, handle_topology_event

    state = handle_topology_event(build_initial_state(), block_id="rack", click_type="click")
    cleared = handle_topology_event(state, block_id="", click_type="background")

    assert cleared.selection.selected_block_id is None
    assert get_active_detail_model(cleared) is None
