from epsloadpath.ui.workbench_layout import (
    build_zoom_toolbar_html,
    get_form_commit_bind_js,
    get_module_tree_bind_js,
    get_viewport_matrix_js,
    get_workbench_layout_js,
)


def test_zoom_toolbar_has_three_controls():
    html = build_zoom_toolbar_html()

    assert 'id="topo-zoom-in"' in html
    assert 'id="topo-zoom-out"' in html
    assert 'id="topo-zoom-reset"' in html
    assert 'id="topo-zoom-level"' in html


def test_zoom_toolbar_explains_fit_semantics():
    html = build_zoom_toolbar_html()

    assert "适配视图" in html
    assert "title=" in html


def test_layout_js_covers_zoom_resize_collapse_tabs_and_persistence():
    js = get_workbench_layout_js()

    assert "--topology-user-scale" not in js
    assert "--topology-fit-scale" not in js
    assert "--topology-scale" not in js
    assert "--col-left-w" in js
    assert "--col-right-w" in js
    assert "data-rt-tab" in js
    assert "data-dock-tab" in js
    assert "localStorage" in js
    assert ".col-left-rail" in js
    assert "eps.wb.dockTab" in js
    assert "eps.wb.rightTab" in js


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


def test_viewport_matrix_js_implements_zoom_to_cursor_and_fit():
    """视口矩阵：光标为中心缩放公式、fit 解析解、钳制、centerOnNode。"""
    js = get_viewport_matrix_js()

    assert "window.__epsViewport" in js
    assert "window.__epsCenterOnNode" in js
    assert "window.__epsFitTopology" in js
    assert "px - (kNew / state.k) * (px - state.tx)" in js
    assert "py - (kNew / state.k) * (py - state.ty)" in js
    assert "Math.max(0.35, Math.min(3.0" in js
    assert "translate(" in js and "scale(" in js
    assert "ctrlKey || event.metaKey" in js
    assert "area.dataset.epsViewportBound" in js
    assert "window.__epsViewportBound" not in js
    assert "Number.isFinite(state.k)" in js
    assert "var wasFit = isAtFit()" in js and "if (wasFit) { fitView()" in js
    assert "sessionStorage" in js
    assert "storage.setItem('eps.wb.topologyUserPanned'" not in js


def test_layout_js_uses_viewport_module_and_drops_css_var_chain():
    js = get_workbench_layout_js()

    assert "--topology-user-scale" not in js
    assert "--topology-scale" not in js
    assert "updateTopologyScaleFrame" not in js


def test_viewport_actions_noop_when_topology_area_detached():
    """P3-8：轴详图模式下旧闭包持有 detach 的 area；动作前实时核对，缺失即 no-op。

    否则 +/- 经旧闭包以 clientWidth=0 改共享 window.__epsViewport 矩阵，
    返回拓扑后视口与离开时不一致。
    """
    js = get_viewport_matrix_js()

    assert "function topologyDetached()" in js
    assert "document.querySelector('.topology-scroll-area')" in js
    assert "document.body.contains(area)" in js
    # 每个改矩阵的动作入口都必须先经 topologyDetached 守卫
    assert js.count("if (topologyDetached())") >= 5
    for fn in ("function fitView()", "function zoomAt(", "function centerView()",
               "function centerNode(", "function handleResize()"):
        body = js.split(fn, 1)[1].split("function ", 1)[0]
        assert "if (topologyDetached())" in body, fn


def test_viewport_binds_fit_key_with_input_bypass():
    js = get_viewport_matrix_js()

    assert "event.key === 'f' || event.key === 'F'" in js
    assert "INPUT" in js and "TEXTAREA" in js and "SELECT" in js


def test_viewport_keydown_covers_palette_zoom_and_escape():
    """键盘只由视口路由分派，palette 优先且 Ctrl/Cmd+K 不受输入焦点限制。"""
    js = get_viewport_matrix_js()

    assert "event.key === '+'" in js and "event.key === '-'" in js
    assert "clickType: 'escape'" in js
    assert "__epsPaletteActions.isOpen()" in js
    assert "isContentEditable" in js
    assert "event.key.toLowerCase() === 'k'" in js and "event.ctrlKey || event.metaKey" in js


def test_command_palette_js_filters_and_dispatches_to_current_bridge():
    """命令面板只维护当前 DOM；键盘监听必须继续由视口路由统一处理。"""
    from epsloadpath.ui.workbench_layout import get_command_palette_js

    js = get_command_palette_js(bridge_element_id=9)

    assert "palette_select_event" in js
    assert "__epsCenterOnNode" in js
    assert "__epsPaletteActions" in js and "move:" in js and "choose:" in js
    assert "document.addEventListener('keydown'" not in js
    assert "palette.dataset.epsPaletteBound" in js


def test_viewport_restores_explicit_node_center_intent_after_refresh():
    """命令面板的定位请求不依赖伪造 panned 标记，下一次 refresh 要重放。"""
    js = get_viewport_matrix_js()

    assert "state.centerNodeId = nodeId" in js
    assert "if (state.centerNodeId) { centerNode(state.centerNodeId); return; }" in js
    assert "state.centerNodeId = null" in js


def test_viewport_resize_preserves_world_center_when_user_moved_view():
    """非 fit 视图 resize 时，以旧 viewport 的世界中心反解新 tx/ty。"""
    js = get_viewport_matrix_js()

    assert "state.viewportWidth = area.clientWidth" in js
    assert "state.viewportHeight = area.clientHeight" in js
    assert "worldCenterFromViewport(state.viewportWidth, state.viewportHeight)" in js
    assert "state.tx = area.clientWidth / 2 - center.x * state.k" in js
    assert "state.ty = area.clientHeight / 2 - center.y * state.k" in js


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


def test_form_commit_bridge_js_binds_commit_and_stale_feedback():
    """左栏输入：逐键置灰即时反馈，blur/Enter 派发提交事件。"""
    js = get_form_commit_bind_js(bridge_element_id=7)

    assert "commitBridgeId = '7'" in js
    assert "dispatchEvent(new CustomEvent('form_commit_event'" in js
    assert "focusout" in js
    assert "event.key !== 'Enter'" in js
    assert "results-stale" in js
    assert "输入已修改 · 结果待更新" in js
    assert "getHtmlElement(Number(bridgeId))" in js


def test_form_commit_bridge_js_yields_to_action_button_clicks():
    """P2-1：焦点转向操作按钮时 focusout 不得触发重算，避免与 click 竞态。"""
    js = get_form_commit_bind_js(bridge_element_id=7)

    assert "isActionButton(event.relatedTarget)" in js
    assert "closest('.q-btn')" in js
    assert "lastButtonPointerDownAt" in js
    assert "addEventListener('pointerdown'" in js
    assert "event.timeStamp - lastButtonPointerDownAt < 350" in js


def test_layout_js_clears_stale_flag_on_rerender():
    """每次重渲染后清除结果过期置灰。"""
    js = get_workbench_layout_js()
    assert "classList.remove('results-stale')" in js


def test_zoom_toolbar_reset_button_labeled_as_action():
    """reset 按钮标签是动作而非目标值，避免与当前缩放值标签混淆。"""
    html = build_zoom_toolbar_html()
    assert ">重置<" in html
    assert 'title="重置缩放并居中"' in html
