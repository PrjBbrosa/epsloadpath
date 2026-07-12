import math
from epsloadpath.assemblies.sweep import WatchItem
from epsloadpath.core.block import BlockResult
from epsloadpath.ui.watch_panel import WatchPanelState, render_watch_panel_html


def test_add_item_and_deduplicate():
    state = WatchPanelState()
    item = WatchItem(block_id="motor", port_name="output_torque_Nm", sub_field=None, label="motor.T")
    state.add_item(item)
    state.add_item(item)
    assert len(state.items) == 1

def test_remove_item():
    state = WatchPanelState()
    state.add_item(WatchItem(block_id="motor", port_name="output_torque_Nm", sub_field=None, label="motor.T"))
    state.remove_item("motor.T")
    assert len(state.items) == 0

def test_refresh_updates_values():
    state = WatchPanelState()
    state.add_item(WatchItem(block_id="motor", port_name="output_torque_Nm", sub_field=None, label="motor.T"))
    results = {"motor": BlockResult(outputs={"output_torque_Nm": 3.5}, assumptions=[], trace=[])}
    state.refresh(results)
    assert state.current_values["motor.T"] == 3.5

def test_refresh_missing_block_returns_nan():
    state = WatchPanelState()
    state.add_item(WatchItem(block_id="missing", port_name="x", sub_field=None, label="missing.x"))
    state.refresh({})
    assert math.isnan(state.current_values["missing.x"])

def test_clear():
    state = WatchPanelState()
    state.add_item(WatchItem(block_id="motor", port_name="output_torque_Nm", sub_field=None, label="motor.T"))
    state.clear()
    assert len(state.items) == 0
    assert len(state.current_values) == 0

def test_render_empty_panel():
    html = render_watch_panel_html(WatchPanelState())
    assert "暂无监视项" in html
    assert "PIN" in html
    assert "No watched items" not in html

def test_render_panel_with_items():
    state = WatchPanelState()
    state.add_item(WatchItem(block_id="motor", port_name="output_torque_Nm", sub_field=None, label="motor.T"))
    state.current_values["motor.T"] = 3.5
    html = render_watch_panel_html(state)
    assert "motor.T" in html
    assert "3.50" in html


def test_render_panel_with_missing_value_shows_dash():
    state = WatchPanelState()
    state.add_item(WatchItem(block_id="missing", port_name="x", sub_field=None, label="missing.x"))
    state.refresh({})
    html = render_watch_panel_html(state)
    assert "—" in html
