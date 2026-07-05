from epsloadpath.ui.workbench_layout import (
    build_dock_shell_html,
    build_zoom_toolbar_html,
    get_module_tree_bind_js,
    get_workbench_layout_js,
)


def test_zoom_toolbar_has_three_controls():
    html = build_zoom_toolbar_html()

    assert 'id="topo-zoom-in"' in html
    assert 'id="topo-zoom-out"' in html
    assert 'id="topo-zoom-reset"' in html
    assert 'id="topo-zoom-level"' in html


def test_dock_shell_marks_active_tab_and_panels():
    html = build_dock_shell_html("sweep", "W", "S", "E")

    assert 'data-dock-tab="watch"' in html
    assert 'data-dock-tab="sweep"' in html
    assert 'data-dock-tab="export"' in html
    assert 'data-dock-panel="sweep"' in html
    assert 'data-dock-tab="sweep" class="dock-tab active"' in html
    assert 'id="dock-toggle"' in html
    assert ">W<" in html and ">S<" in html and ">E<" in html


def test_layout_js_covers_zoom_resize_collapse_tabs_and_persistence():
    js = get_workbench_layout_js()

    assert "--topology-user-scale" in js
    assert "--topology-fit-scale" in js
    assert "--topology-scale" in js
    assert "--col-left-w" in js
    assert "--col-right-w" in js
    assert "data-rt-tab" in js
    assert "data-dock-tab" in js
    assert "localStorage" in js
    assert ".topology-scroll-area" in js
    assert ".topology-scale-frame" in js
    assert ".topology-zoom-content" in js
    assert ".col-left-rail" in js
    assert "eps.wb.dockTab" in js
    assert "eps.wb.rightTab" in js
    assert "0.4" in js and "2" in js


def test_layout_js_supports_dock_vertical_resize():
    js = get_workbench_layout_js()
    assert "dock-resize-handle" in js
    assert "--dock-height" in js
    assert "eps.wb.dockHeight" in js
    assert "720" in js


def test_resize_js_uses_event_delegation_and_persisted_widths():
    js = get_workbench_layout_js()
    assert "bindResizeHandles" in js
    assert "closest('.wb-handle')" in js
    assert "eps.wb.colLeft" in js
    assert "eps.wb.colRight" in js
    assert "420" in js
    assert "520" in js


def test_layout_js_uses_top_edge_dock_resize_direction():
    js = get_workbench_layout_js()

    assert "startH + startY - moveEvent.clientY" in js
    assert "startH + moveEvent.clientY - startY" not in js


def test_layout_js_cleans_dock_resize_on_cancel_and_lost_capture():
    js = get_workbench_layout_js()
    dock_js = js.split("function bindDockResize()", 1)[1].split("function readTreeGroups()", 1)[0]

    assert "dock-resize-handle" in dock_js
    assert "cleanupDockResize" in dock_js
    assert "pointercancel" in dock_js
    assert "lostpointercapture" in dock_js
    assert "hasPointerCapture" in dock_js
    assert "releasePointerCapture" in dock_js
    assert "classList.remove('active')" in dock_js
    assert "removeEventListener('pointermove', move)" in dock_js


def test_layout_js_supports_topology_drag_pan_and_centering():
    js = get_workbench_layout_js()
    assert "centerTopologyView" in js
    assert "bindTopologyPan" in js
    assert "requestAnimationFrame(function()" in js
    assert "scrollLeft" in js
    assert "scrollTop" in js
    assert "topo-center" in js
    assert "[data-block]" in js


def test_layout_js_marks_user_scroll_without_programmatic_centering():
    js = get_workbench_layout_js()
    assert "programmaticCentering" in js
    assert "eps.wb.topologyUserPanned" in js
    assert "addEventListener('scroll'" in js


def test_layout_js_cleans_topology_pan_on_cancel_and_lost_capture():
    js = get_workbench_layout_js()
    assert "pointercancel" in js
    assert "lostpointercapture" in js
    assert "cleanupPan" in js
    assert "hasPointerCapture" in js


def test_module_tree_bind_js_uses_real_nicegui_bridge_api():
    js = get_module_tree_bind_js(bridge_element_id=77)

    assert "data-tree-block" in js
    assert "tree_select_event" in js
    assert "treeBridgeId = '77'" in js
    assert "getHtmlElement(Number(bridgeId))" in js
    assert "dispatchEvent(new CustomEvent('tree_select_event'" in js
    assert "$emit(" not in js
    assert "getElement(" not in js


def test_layout_js_persists_module_tree_group_open_state():
    js = get_workbench_layout_js()
    assert "data-tree-group-toggle" in js
    assert "eps.wb.treeGroups" in js
    assert "data-tree-active" in js
    assert "classList.remove('collapsed')" in js
    assert "classList.toggle('collapsed'" in js
    assert "writeTreeGroups(groups)" in js
    assert "writeTreeGroups(next)" in js
