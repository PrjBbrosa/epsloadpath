from copy import deepcopy

from epsloadpath.assemblies.sweep import WatchItem
from epsloadpath.ui.topology_interaction import TopologySelectionState, reduce_topology_event
from epsloadpath.ui.watch_panel import WatchPanelState, format_watch_value
from epsloadpath.ui.app import (
    APP_CSS,
    build_initial_state,
    get_active_drawer_model,
    get_active_popup_model,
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


def test_handle_topology_event_exposes_popup_and_drawer_models():
    state = build_initial_state()

    state = handle_topology_event(state, block_id="motor", click_type="click")
    popup = get_active_popup_model(state)
    drawer = get_active_drawer_model(state)

    assert popup is not None
    assert popup.block_id == "motor"
    assert drawer is None

    state = handle_topology_event(state, block_id="worm_shaft", click_type="dblclick")
    popup = get_active_popup_model(state)
    drawer = get_active_drawer_model(state)

    assert popup is None
    assert drawer is not None
    assert drawer.block_id == "worm_shaft"


def test_handle_topology_event_exposes_dual_pinion_nodes():
    state = build_initial_state()

    state = handle_topology_event(state, block_id="input_pinion_shaft", click_type="dblclick")
    drawer = get_active_drawer_model(state)

    assert drawer is not None
    assert drawer.block_id == "input_pinion_shaft"

    state = handle_topology_event(state, block_id="rack", click_type="click")
    popup = get_active_popup_model(state)

    assert popup is not None
    assert popup.block_id == "rack"
    assert any(field.watch_item and field.watch_item.port_name == "net_travel_force_N" for field in popup.fields)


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
