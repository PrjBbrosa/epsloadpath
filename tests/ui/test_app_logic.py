from copy import deepcopy
import inspect

from epsloadpath.assemblies.sweep import WatchItem
import epsloadpath.ui.app as app_module
from epsloadpath.ui.watch_panel import WatchPanelState, format_watch_value
from epsloadpath.ui.app import (
    APP_CSS,
    build_initial_state,
    get_active_detail_model,
    get_active_summary,
    handle_topology_event,
    parse_topology_event_args,
    pin_watch_item,
    reset_to_default_state,
    unpin_watch_item,
    recalculate_from_form_data,
)
from epsloadpath.ui.case_store import CompareState, save_case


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


def test_dblclick_on_shaft_enters_detail_and_escape_returns():
    """双击轴块进入下钻；Esc 先返回拓扑、再取消选中，非轴块不下钻。"""
    state = build_initial_state()

    state = handle_topology_event(state, block_id="worm_shaft", click_type="dblclick")
    assert state.selection.view_mode == "shaft_detail"
    assert state.selection.detail_block_id == "worm_shaft"
    assert state.selection.selected_block_id == "worm_shaft"

    state = handle_topology_event(state, block_id="", click_type="escape")
    assert state.selection.view_mode == "topology"
    assert state.selection.selected_block_id == "worm_shaft"

    state = handle_topology_event(state, block_id="", click_type="escape")
    assert state.selection.selected_block_id is None

    state = handle_topology_event(state, block_id="rack", click_type="dblclick")
    assert state.selection.view_mode == "topology"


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


def test_recalculate_reports_unknown_bearing_designation_in_chinese():
    state = build_initial_state()
    form_data = deepcopy(state.form_data)
    form_data["worm_support"]["left_bearing"]["designation"] = "NOT_A_BEARING"

    next_state = recalculate_from_form_data(form_data, state)

    assert next_state.error_message is not None
    assert "轴承型号" in next_state.error_message
    assert "参数库" in next_state.error_message
    assert next_state.dual_result == state.dual_result


def test_recalculate_rejects_lowercase_bearing_designation_portably():
    """P3-9：小写型号经 app 重算路径也须被拒，保证 .epsmodel 跨平台一致。"""
    state = build_initial_state()
    form_data = deepcopy(state.form_data)
    form_data["worm_support"]["left_bearing"]["designation"] = "nu205"

    next_state = recalculate_from_form_data(form_data, state)

    assert next_state.error_message is not None
    assert "轴承型号" in next_state.error_message
    assert "参数库" in next_state.error_message
    assert next_state.dual_result == state.dual_result


def test_recalculate_and_failure_preserve_case_context():
    state = build_initial_state()
    state.cases = save_case({}, "基准", state.form_data)
    state.active_case_name = "基准"
    state.compare = CompareState("基准", "高载")

    recalculated = recalculate_from_form_data(deepcopy(state.form_data), state)
    invalid = deepcopy(state.form_data)
    invalid["worm_mesh"]["torque_input_Nm"] = "非法"
    failed = recalculate_from_form_data(invalid, recalculated)

    for candidate in (recalculated, failed):
        assert set(candidate.cases) == {"基准"}
        assert candidate.active_case_name == "基准"
        assert candidate.compare == CompareState("基准", "高载")


def test_can_save_current_case_ignores_residual_error_banner():
    """P2-2：非 dirty 有效解即可保存，残留历史 error_message 不应阻塞。"""
    from dataclasses import replace

    state = build_initial_state()
    assert app_module.can_save_current_case(state) is True

    # 模拟载入损坏 .epsmodel 失败后：仅写入 error_message，有效解仍在、表单未变
    with_error = replace(state, error_message="模型载入失败：坏文件", status_text="模型载入失败")
    assert app_module.is_state_dirty(with_error) is False
    assert app_module.can_save_current_case(with_error) is True

    # dirty（表单偏离已求解快照）不走此分支
    dirty = build_initial_state()
    dirty.form_data["worm_mesh"]["torque_input_Nm"] = 99.0
    assert app_module.can_save_current_case(dirty) is False

    # 无有效解不可保存
    no_result = replace(state, dual_result=None)
    assert app_module.can_save_current_case(no_result) is False


def test_solve_snapshot_negative_torque_raises_non_valueerror():
    """P2-3 复现：负扭矩抛 UnsupportedConfigurationError，且非 ValueError。

    窄捕获 (ValidationError, ValueError) 会漏掉此异常，故对比 A 端点求解
    必须宽捕获。此测试锁定复现前提。
    """
    from epsloadpath.core.errors import UnsupportedConfigurationError

    state = build_initial_state()
    form = deepcopy(state.form_data)
    form["worm_mesh"]["torque_input_Nm"] = -50.0
    import pytest

    with pytest.raises(UnsupportedConfigurationError) as excinfo:
        app_module._solve_form_snapshot(form, fallback_extras=state.extras)
    assert not isinstance(excinfo.value, ValueError)


def test_download_model_has_valueerror_fallback():
    """P2-4：_download_model 须兜底捕获 NaN/Inf 触发的裸 ValueError，不得逃逸。"""
    source = inspect.getsource(app_module._render_dock)
    assert "def _download_model" in source
    assert "except ValueError as exc:" in source
    assert "存在非法数值" in source


def test_enter_compare_a_solve_uses_broad_exception_catch():
    """P2-3：对比 A 端点求解须宽捕获，避免非 ValueError 异常逃逸回调。"""
    source = inspect.getsource(app_module.main)
    marker = source.split("_, _, result_a_input, result_a = _solve_form_snapshot", 1)[1]
    head = marker.split("else:", 1)[0]
    assert "except Exception as exc:" in head
    assert "except (ValidationError, ValueError)" not in head


def test_reset_preserves_named_cases_but_clears_case_context():
    state = build_initial_state()
    state.cases = save_case({}, "基准", state.form_data)
    state.active_case_name = "基准"
    state.compare = CompareState("基准", "高载")

    reset = reset_to_default_state(state)

    assert set(reset.cases) == {"基准"}
    assert reset.active_case_name is None
    assert reset.compare is None


def test_dock_has_cases_tab_and_callbacks_wired():
    dock_source = inspect.getsource(app_module._render_dock)
    page_source = inspect.getsource(app_module.main)

    assert 'data-dock-tab="cases"' in dock_source
    assert "保存当前工况" in dock_source
    assert "on_save_case" in page_source
    assert "save_case(" in page_source
    assert "on_enter_compare" in page_source


def test_compare_state_caches_a_result_and_reuses_current_b_result():
    """对比态不应在渲染阶段重复求解 A 或 B。"""
    state = build_initial_state()
    state.compare = CompareState("A", "B")
    state.compare_input_a = state.dual_input_data
    state.compare_result_a = state.dual_result

    assert app_module._topology_values_for_state(state)["worm_shaft"]["fa_N"]
    assert app_module._compare_summary_for_state(state) is not None


def test_recalculate_preserves_sweep_runs_but_reset_clears_them():
    from epsloadpath.ui.sweep import SweepRun
    import pandas as pd

    state = build_initial_state()
    state.sweep_runs = [
        SweepRun("run", "motor", "torque_input_Nm", "motor.torque_input_Nm", "run", pd.DataFrame(), True)
    ]

    recalculated = recalculate_from_form_data(deepcopy(state.form_data), state)
    reset = reset_to_default_state(recalculated)

    assert len(recalculated.sweep_runs) == 1
    assert reset.sweep_runs == []


def test_sweep_panel_has_csv_export():
    source = inspect.getsource(app_module._render_dock)

    assert "导出扫描 CSV" in source
    assert "sweep_runs_to_csv" in source


def test_workbench_state_carries_sweep_seq_status_and_selected_param():
    """P3-1/2/3a：WorkbenchState 增加会话级扫描编号、状态文案、选中参数字段。"""
    state = build_initial_state()
    assert state.sweep_run_seq == 0
    assert state.sweep_status_text == ""
    assert state.sweep_selected_param == ""


def test_sweep_seq_and_status_preserved_on_recalc_but_cleared_on_reset():
    """P3-1/2：扫描编号与状态文案跨重算保留、会话内单调；恢复示例时复位。"""
    from dataclasses import replace

    state = build_initial_state()
    state = replace(state, sweep_run_seq=3, sweep_status_text="已完成 x 扫描，共 7 点。",
                    sweep_selected_param="motor.torque_input_Nm")

    recalculated = recalculate_from_form_data(deepcopy(state.form_data), state)
    assert recalculated.sweep_run_seq == 3
    assert recalculated.sweep_status_text == "已完成 x 扫描，共 7 点。"
    assert recalculated.sweep_selected_param == "motor.torque_input_Nm"

    reset = reset_to_default_state(recalculated)
    assert reset.sweep_run_seq == 0
    assert reset.sweep_status_text == ""
    assert reset.sweep_selected_param == ""


def test_on_add_sweep_run_uses_monotonic_seq_not_run_count():
    """P3-1：编号取会话单调 sweep_run_seq，删除历史 run 后不与既存 run 重名。

    旧实现 `len(runs)+1` 在删除后会复用序号造成重名，CSV 行归属无法区分。
    """
    source = inspect.getsource(app_module.main)
    add_src = source.split("def on_add_sweep_run", 1)[1].split("def on_select_sweep_param", 1)[0]
    assert "sweep_run_seq + 1" in add_src
    assert "state.sweep_run_seq + 1}" in add_src or "next_seq}" in add_src
    # 旧的按当前 run 数编号已彻底移除
    assert "len(state.sweep_runs) + 1" not in inspect.getsource(app_module._render_dock)
    assert "len(state.sweep_runs) + 1" not in source


def test_on_add_sweep_run_writes_success_status_into_state():
    """P3-2：成功文案写入 sweep_status_text 由 dock 在 refresh 后渲染，不再丢失。"""
    source = inspect.getsource(app_module.main)
    add_src = source.split("def on_add_sweep_run", 1)[1].split("def on_select_sweep_param", 1)[0]
    assert "sweep_status_text=" in add_src
    assert "已完成" in add_src and "共" in add_src
    dock = inspect.getsource(app_module._render_dock)
    sweep_panel = dock.split("data-dock-panel=sweep", 1)[1].split("data-dock-panel=cases", 1)[0]
    assert "ui.label(state.sweep_status_text)" in sweep_panel
    assert 'status = ui.label("")' not in sweep_panel


def test_sweep_param_select_has_on_change_and_state_backed_selection():
    """P3-3a：扫描参数下拉加 on_change，切换即时刷新小图与叠加标注。"""
    dock = inspect.getsource(app_module._render_dock)
    assert "on_select_sweep_param" in dock
    assert "on_change=lambda event: on_select_sweep_param" in dock
    assert "state.sweep_selected_param if state.sweep_selected_param in labels" in dock
    main_src = inspect.getsource(app_module.main)
    assert "def on_select_sweep_param" in main_src


def test_import_model_clears_sweep_runs_for_cross_model_isolation():
    """P3-3b：载入 .epsmodel 清空历史扫描曲线，跨模型不可叠加。"""
    source = inspect.getsource(app_module.main)
    import_src = source.split("def on_import_model", 1)[1].split("def on_model_error", 1)[0]
    assert "sweep_runs=[]" in import_src
    assert "sweep_run_seq=0" in import_src


def test_save_case_refreshes_compare_a_cache_on_overwrite():
    """P3-4：覆盖保存命中对比 A 端点时同步刷新 A 缓存。"""
    source = inspect.getsource(app_module.main)
    save_src = source.split("def on_save_case", 1)[1].split("def on_load_case", 1)[0]
    assert "saved_name == candidate.compare.case_a" in save_src
    assert "compare_input_a = candidate.dual_input_data" in save_src
    assert "compare_result_a = candidate.dual_result" in save_src


def test_load_case_clears_residual_compare_cache():
    """P3-5：退出对比时成组清理 A 缓存，对齐 on_exit_compare/on_delete_case。"""
    source = inspect.getsource(app_module.main)
    load_src = source.split("def on_load_case", 1)[1].split("def on_delete_case", 1)[0]
    assert "compare=None" in load_src
    assert "compare_input_a=None" in load_src
    assert "compare_result_a=None" in load_src


def test_save_case_confirms_before_overwriting_same_name():
    """P3-6：同名工况保存弹确认对话框，风格对齐载入模型覆盖确认。"""
    dock = inspect.getsource(app_module._render_dock)
    assert "case_overwrite_dialog" in dock
    assert "同名工况已存在" in dock
    assert "覆盖保存" in dock
    assert "name in state.cases" in dock
    assert "_on_save_case_click" in dock


def test_case_list_wrapper_uses_real_element_not_orphan_html_tags():
    """P3-7：工况列表用真实 ui.element 包裹，删除无效的独立开/闭标签对。"""
    dock = inspect.getsource(app_module._render_dock)
    assert 'ui.element("div").classes("case-list")' in dock
    assert "ui.html('<div class=\"case-list\">')" not in dock


def test_sweep_render_uses_injected_state_callback_not_page_locals():
    source = inspect.getsource(app_module._render_dock)

    assert "on_add_sweep_run(run)" in source
    assert 'state_holder["state"]' not in source


def test_dock_has_diagnostics_tab_and_selection_wiring():
    source = inspect.getsource(app_module._render_dock)

    assert 'data-dock-tab="diagnostics"' in source
    assert "build_diagnostics_model" in source
    assert "on_select_block" in source


def test_bearing_support_forms_expose_optional_designation_input():
    source = inspect.getsource(app_module._render_support_form_group)

    assert "designation" in source
    assert "_render_optional_text_field" in source


def test_export_panel_uses_model_file_dialog_and_upload():
    source = inspect.getsource(app_module._render_dock)

    assert "保存模型 .epsmodel" in source
    assert "ui.upload" in source
    assert "ui.dialog" in source
    assert "on_model_error" in source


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
    assert reset_state.selection.selected_block_id is None
    assert reset_state.selection.linked_group is None


def test_app_css_defines_matrix_viewport_topology_area():
    assert ".topology-container" in APP_CSS
    assert ".topology-scroll-area" in APP_CSS
    assert ".topology-scale-frame" not in APP_CSS
    assert ".topology-zoom-content" in APP_CSS
    assert "transform-origin: 0 0" in APP_CSS
    assert "overflow: hidden" in APP_CSS
    assert ".topology-container {\n  position: relative;" in APP_CSS
    assert ".form-group-selected" in APP_CSS
    assert ".detail-output-row" in APP_CSS


def test_app_css_is_full_width_without_1260_cap():
    assert "max-width: 1260px" not in APP_CSS
    assert ".stage1-shell" in APP_CSS


def test_app_css_defines_flex_three_columns_with_bounds_and_dock():
    assert ".workbench-cols" in APP_CSS
    assert ".col-left" in APP_CSS
    assert ".col-mid" in APP_CSS
    assert ".col-right" in APP_CSS
    assert ".wb-handle" in APP_CSS
    assert ".col-left.collapsed" in APP_CSS
    assert ".workbench-dock" in APP_CSS
    assert "min-width: 360px" in APP_CSS
    assert ".col-left,\n  .col-mid,\n  .col-right" in APP_CSS
    assert "width: 100%" in APP_CSS


def test_app_shell_allows_document_scroll_for_large_dock():
    assert "height: 100vh;" not in APP_CSS.split(".stage1-shell", 1)[1].split("}", 1)[0]
    assert "min-height: 100vh" in APP_CSS.split(".stage1-shell", 1)[1].split("}", 1)[0]
    assert "overflow: visible" in APP_CSS.split(".stage1-shell", 1)[1].split("}", 1)[0]


def test_dock_uses_resizable_height_variable_and_large_canvas_frame():
    assert "--dock-height" in APP_CSS
    assert "height: var(--dock-height" in APP_CSS
    assert ".dock-resize-handle" in APP_CSS
    assert ".sweep-canvas-frame" in APP_CSS
    assert "min-height: 360px" in APP_CSS


def test_resize_handles_are_visible_and_have_grip_rules():
    assert "width: 12px" in APP_CSS
    assert ".wb-handle-grip" in APP_CSS
    assert "touch-action: none" in APP_CSS
    assert "user-select: none" in APP_CSS


def test_topology_toolbar_exposes_center_control():
    from epsloadpath.ui.workbench_layout import build_zoom_toolbar_html

    html = build_zoom_toolbar_html()

    assert 'id="topo-center"' in html
    assert "居中" in html


def test_input_column_and_workbench_accept_block_selection_bridge():
    source = inspect.getsource(app_module._render_input_column)
    render_source = inspect.getsource(app_module.render_workbench)

    assert "on_select_block" in str(inspect.signature(app_module._render_input_column))
    assert "on_select_block" in str(inspect.signature(app_module.render_workbench))
    assert "build_module_tree_html" in source
    assert "get_module_tree_bind_js" in source
    assert "tree_select_event" in source
    assert "on_select_block" in render_source


def test_detail_sections_are_read_only_tabs_without_input_or_watch_panel():
    source = inspect.getsource(app_module._render_detail_content_sections)
    detail_source = inspect.getsource(app_module._render_detail_column)

    assert "data-rt-tab" in source
    assert "输出结果" in source
    assert "公式代入" in source
    assert "校核报警" in source
    assert "输入参数" not in source
    assert "_render_watch_panel" not in detail_source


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


def test_form_group_state_class_reflects_selected_topology_block():
    from epsloadpath.ui.app import form_group_state_class

    state = handle_topology_event(build_initial_state(), block_id="wheel_shaft", click_type="click")

    assert form_group_state_class(state, "wheel_support") == "form-group-selected"
    assert form_group_state_class(state, "worm_support") == ""


def test_topology_binding_is_not_delayed_by_timer():
    source = inspect.getsource(app_module._render_topology_column)

    assert "ui.timer(0.5" not in source
    assert "run_javascript" in source


def test_topology_column_branches_on_view_mode_and_inline_shaftbox_removed():
    """下钻分支渲染详图和面包屑；普通拓扑不再拼接轴详图。"""
    source = inspect.getsource(app_module._render_topology_column)

    assert "view_mode" in source
    assert "_render_shaft_detail_view" in source
    assert "shaftbox" not in source

    detail_source = inspect.getsource(app_module._render_shaft_detail_view)
    assert "面包屑" in detail_source or "breadcrumb" in detail_source
    assert "render_shaft_svg" in detail_source
    assert "拓扑" in detail_source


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


def test_clicking_selectable_block_updates_single_selection():
    from epsloadpath.ui.app import build_initial_state, get_active_detail_model, handle_topology_event

    selected = handle_topology_event(build_initial_state(), block_id="rack", click_type="click")

    assert selected.selection.selected_block_id == "rack"
    assert get_active_detail_model(selected).block_id == "rack"


def test_background_clears_selection_to_summary():
    from epsloadpath.ui.app import build_initial_state, get_active_detail_model, handle_topology_event

    state = handle_topology_event(build_initial_state(), block_id="rack", click_type="click")
    cleared = handle_topology_event(state, block_id="", click_type="background")

    assert cleared.selection.selected_block_id is None
    assert get_active_detail_model(cleared) is None


class _FakeUiNode:
    def __init__(self, root):
        self.root = root

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def classes(self, value):
        self.root.classes.append(value)
        return self

    def props(self, value):
        self.root.props.append(value)
        return self


class _FakeUi:
    def __init__(self):
        self.html_fragments = []
        self.button_labels = []
        self.classes = []
        self.props = []

    def element(self, _tag):
        return _FakeUiNode(self)

    def html(self, fragment):
        self.html_fragments.append(fragment)

    def button(self, label, on_click=None):
        self.button_labels.append(label)
        assert on_click is not None
        return _FakeUiNode(self)


def test_detail_output_rows_render_native_pin_buttons():
    from epsloadpath.ui.app import _render_detail_content_sections

    state = handle_topology_event(build_initial_state(), block_id="wheel_shaft", click_type="click")
    detail = get_active_detail_model(state)
    fake_ui = _FakeUi()
    pinned = []

    assert detail is not None
    assert detail.output_rows

    _render_detail_content_sections(fake_ui, detail, lambda item: pinned.append(item))

    assert "left_reaction.force_y_N" in "".join(fake_ui.html_fragments)
    assert fake_ui.button_labels.count("Pin") >= 1


def test_run_sweep_safely_catches_failure():
    from epsloadpath.assemblies.sweep import SweepConfig
    from epsloadpath.ui.app import _run_sweep_safely

    def boom_factory():
        raise ValueError("boom")

    config = SweepConfig(
        target_block="motor",
        target_param="x",
        start=0.0,
        end=1.0,
        steps=3,
        watch_items=[WatchItem("motor", "output_torque_Nm", None, "motor.output_torque_Nm")],
    )
    chart, status = _run_sweep_safely(boom_factory, config, "motor.x")

    assert chart is None
    assert "扫描失败" in status
    assert "boom" in status


def test_watch_export_disabled_when_empty():
    from epsloadpath.ui.app import _watch_export_disabled

    empty = WatchPanelState()

    assert _watch_export_disabled(empty) is True

    empty.add_item(WatchItem("motor", "output_torque_Nm", None, "motor.output_torque_Nm"))

    assert _watch_export_disabled(empty) is False


def test_is_state_dirty_tracks_form_edits_and_recalculation():
    """脏状态由表单值与最近成功求解快照的比较推导。"""
    state = build_initial_state()
    assert app_module.is_state_dirty(state) is False

    state.form_data["worm_mesh"]["torque_input_Nm"] = 12.5
    assert app_module.is_state_dirty(state) is True

    recalculated = recalculate_from_form_data(state.form_data, state)
    assert app_module.is_state_dirty(recalculated) is False


def test_status_chip_text_prioritizes_error_then_dirty_then_status():
    """chip 文案优先级：错误 > 脏状态 > 求解状态。"""
    state = build_initial_state()
    assert app_module.status_chip_text(state) == "示例参数"

    state.form_data["worm_mesh"]["torque_input_Nm"] = 12.5
    assert app_module.status_chip_text(state) == "输入已修改 · 结果待更新"

    state.form_data["worm_mesh"]["torque_input_Nm"] = None
    failed = recalculate_from_form_data(state.form_data, state)
    assert failed.error_message is not None
    assert app_module.status_chip_text(failed) == "校验失败"


def test_hero_uses_status_chip_text_and_primary_recalculate_button():
    """顶栏使用 chip 文案函数；重新计算为主按钮（红），恢复示例为次按钮。"""
    source = inspect.getsource(app_module._render_hero)
    assert "status_chip_text(state)" in source
    assert "color=red-8" in source
    assert "unelevated dense color=amber-8" not in source


def test_input_column_has_commit_bridge_and_no_duplicate_buttons():
    """左栏接线提交桥、不再渲染重复的重算/恢复按钮。"""
    source = inspect.getsource(app_module._render_input_column)
    assert "form_commit_event" in source
    assert "get_form_commit_bind_js" in source
    assert "重新计算" not in source
    assert "恢复示例" not in source


def test_results_stale_styles_defined():
    """结果过期置灰样式已定义。"""
    assert "results-stale" in APP_CSS
