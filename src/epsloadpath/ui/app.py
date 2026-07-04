"""Stage1 NiceGUI 工作台。"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field, replace
import logging
import os
import tempfile
from typing import Any, Callable, Iterable, Sequence

from pydantic import ValidationError

from epsloadpath.assemblies.stage1 import calculate_stage1_assembly
from epsloadpath.assemblies.sweep import WatchItem
from epsloadpath.core.block import BlockResult
from epsloadpath.schemas.dual_pinion import DualPinionExtras, DualPinionInput, DualPinionResult
from epsloadpath.schemas.inputs import (
    BearingSpec,
    RackConfig,
    Stage1Input,
    SupportArrangement,
    TwoBearingSupportConfig,
)
from epsloadpath.schemas.outputs import Stage1Result
from epsloadpath.ui.block_form_map import blocks_for_form_group, form_group_for_block
from epsloadpath.ui.presets import build_default_dual_pinion_extras, build_default_stage1_input
from epsloadpath.ui.topology import render_topology_html, get_topology_bind_js
from epsloadpath.ui.topology_interaction import (
    DetailModel,
    DrawerModel,
    PopupModel,
    SummaryEntry,
    TopologySelectionState,
    build_bearing_fix_flags,
    build_dual_detail_model,
    build_dual_drawer_model,
    build_dual_pinion_block_results,
    build_dual_pinion_input,
    build_dual_pinion_result,
    build_dual_popup_model,
    build_dual_topology_block_values,
    build_summary_model,
    reduce_selection,
    reduce_topology_event,
)
from epsloadpath.ui.viewmodels import (
    DetailSection,
    KeyValueRow,
    ModuleSection,
    Stage1WorkbenchView,
    build_stage1_workbench_view,
)
from epsloadpath.ui.watch_panel import WatchPanelState, format_watch_value

APP_CSS = """
body {
  background: #f2f0ed;
  color: #000;
  font-family: "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "Noto Sans SC", sans-serif;
}
.stage1-shell {
  max-width: 1260px;
  margin: 0 auto;
  padding: 32px 9px 56px;
}
.hero-bar {
  display: grid;
  grid-template-columns: auto 1fr;
  align-items: center;
  gap: 8px 16px;
  padding: 7px 18px;
  margin-bottom: 15px;
  background: #1a1a1a;
  border: 1px solid #d0ccc6;
  border-radius: 5px;
}
.hero-bar-title {
  font-size: 24px;
  font-weight: 700;
  color: #fff;
  letter-spacing: 0.15em;
}
.hero-bar-status-row {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
}
.status-chip {
  display: inline-flex;
  align-items: center;
  padding: 3px 17px;
  border-radius: 4px;
  background: rgba(255, 255, 255, 0.08);
  color: rgba(255, 255, 255, 0.7);
  font-size: 12px;
  font-weight: 500;
}
.module-card,
.detail-card,
.form-card {
  border-radius: 5px;
  border: 1px solid #d0ccc6;
  box-shadow: 0 8px 20px rgba(0,0,0,0.1);
}
.module-card,
.detail-card,
.form-card {
  background: #ffffff;
  padding: 10px;
}
.section-title {
  font-size: 13px;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  font-weight: 700;
  color: #cc0000;
  margin-bottom: 12px;
}
.module-name {
  font-size: 22px;
  font-weight: 700;
  margin-bottom: 14px;
}
.kv-grid {
  display: grid;
  grid-template-columns: minmax(140px, 0.45fr) minmax(0, 1fr);
  gap: 8px 12px;
}
.kv-label {
  font-size: 12px;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: #888;
}
.kv-value {
  font-family: "SF Mono", "Fira Code", "Consolas", monospace;
  font-size: 13px;
  color: #000;
}
.assumption-pill {
  display: inline-flex;
  align-items: center;
  padding: 6px 10px;
  border-radius: 5px;
  background: rgba(204, 0, 0, 0.08);
  color: #cc0000;
  font-size: 12px;
  margin-right: 8px;
  margin-bottom: 8px;
}
.trace-box {
  display: grid;
  gap: 8px;
  margin-top: 12px;
}
.trace-row {
  display: grid;
  grid-template-columns: minmax(120px, 0.28fr) minmax(0, 0.42fr) minmax(0, 0.3fr);
  gap: 10px;
  padding: 10px 12px;
  border-radius: 5px;
  background: rgba(0, 0, 0, 0.03);
  font-family: "SF Mono", "Fira Code", "Consolas", monospace;
  font-size: 12px;
}
.form-card {
  margin-bottom: 15px;
}
.form-horizontal {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 15px;
}
.workbench-grid {
  display: grid;
  grid-template-columns: 340px minmax(0, 1fr) 380px;
  gap: 16px;
  align-items: start;
}
.workbench-column {
  min-width: 0;
}
.workbench-grid .form-horizontal {
  grid-template-columns: 1fr;
}
.group-title-clickable {
  cursor: pointer;
  border-bottom: 1px solid rgba(204, 0, 0, 0.14);
}
.form-group {
  padding: 13px;
  border-radius: 5px;
  background: #faf8f5;
}
.group-title {
  font-size: 16px;
  font-weight: 700;
  margin-bottom: 10px;
}
.subgroup-title {
  font-size: 14px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: #888;
  margin: 12px 0 8px;
}
.error-banner {
  padding: 12px 14px;
  border-radius: 5px;
  background: rgba(204, 0, 0, 0.08);
  color: #cc0000;
  border: 1px solid rgba(204, 0, 0, 0.16);
  font-size: 13px;
  margin-bottom: 12px;
  white-space: pre-wrap;
}
.topology-container {
  position: relative;
  background: #f2f0ed;
  border: 1px solid #d0ccc6;
  padding: 16px;
  overflow-x: auto;
  overflow-y: hidden;
}
.topology-stage {
  display: grid;
  gap: 0;
  align-items: stretch;
  margin-bottom: 16px;
}
.topology-popup {
  position: absolute;
  min-width: 220px;
  background: #fff;
  border: 1px solid #d0ccc6;
  padding: 12px;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.08);
  z-index: 4;
}
.popup-title {
  font-size: 11px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: #888;
  margin-bottom: 8px;
  font-weight: 700;
}
.popup-row {
  display: grid;
  grid-template-columns: 40px minmax(0, 1fr) auto;
  gap: 8px;
  align-items: center;
  padding: 6px 0;
  border-bottom: 1px solid rgba(0, 0, 0, 0.06);
}
.popup-row:last-child {
  border-bottom: none;
}
.popup-label {
  font-size: 10px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: #888;
}
.popup-value {
  font-family: "SF Mono", "Fira Code", "Consolas", monospace;
  font-size: 12px;
  color: #000;
}
.detail-drawer {
  background: #fff;
  border-left: 1px solid #d0ccc6;
  padding: 20px;
  overflow-y: auto;
}
.drawer-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}
.drawer-title {
  font-size: 16px;
  font-weight: 700;
  color: #000;
}
.drawer-output-list {
  display: grid;
  gap: 8px;
}
.drawer-output-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto auto;
  gap: 10px;
  align-items: center;
  padding: 8px 0;
  border-bottom: 1px solid rgba(0, 0, 0, 0.06);
}
.drawer-output-label {
  font-size: 11px;
  color: #555;
}
.drawer-output-value {
  font-family: "SF Mono", "Fira Code", "Consolas", monospace;
  font-size: 12px;
  color: #000;
}
.detail-section {
  border-top: 1px solid #d0ccc6;
  padding-top: 10px;
  margin-top: 12px;
}
.summary-card {
  border: 1px solid #d0ccc6;
  background: #fff;
  padding: 10px;
  margin-bottom: 8px;
  cursor: pointer;
}
.watch-panel {
  background: #f2f0ed;
  border-top: 1px solid #d0ccc6;
  padding: 10px 16px;
}
.watch-header {
  font-size: 9px;
  font-weight: 700;
  color: #888;
  letter-spacing: 2px;
  margin-bottom: 6px;
}
.watch-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.watch-chip {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  border: 1px solid #d0ccc6;
  background: #fff;
}
.watch-chip-label {
  font-size: 10px;
  color: #888;
}
.watch-chip-value {
  font-family: "SF Mono", "Fira Code", "Consolas", monospace;
  font-size: 12px;
  color: #cc0000;
}
@media (max-width: 1100px) {
  .form-horizontal {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .workbench-grid {
    grid-template-columns: 1fr;
  }
  .workbench-grid .form-horizontal {
    grid-template-columns: 1fr;
  }
  .topology-stage {
    grid-template-columns: 1fr !important;
  }
  .detail-drawer {
    border-left: none;
    border-top: 1px solid #d0ccc6;
  }
}
"""


@dataclass(slots=True)
class WorkbenchState:
    """工作台状态。"""

    input_data: Stage1Input
    extras: DualPinionExtras
    dual_input_data: DualPinionInput
    form_data: dict[str, Any]
    result: Stage1Result | None
    dual_result: DualPinionResult | None
    view: Stage1WorkbenchView | None
    error_message: str | None
    status_text: str
    selection: TopologySelectionState = field(default_factory=TopologySelectionState)
    watch_state: WatchPanelState = field(default_factory=WatchPanelState)


def build_initial_state() -> WorkbenchState:
    """构造首屏默认已计算状态。"""
    return _build_computed_state(
        build_default_stage1_input(),
        build_default_dual_pinion_extras(),
        status_text="示例参数",
    )


def recalculate_from_form_data(form_data: dict[str, Any], previous_state: WorkbenchState) -> WorkbenchState:
    """根据当前表单值重新计算工作台状态。"""
    normalized_form_data = deepcopy(form_data)
    extras_data = normalized_form_data.pop(
        "dual_extras",
        previous_state.extras.model_dump(mode="json"),
    )
    try:
        input_data = Stage1Input.model_validate(normalized_form_data)
        extras = DualPinionExtras.model_validate(extras_data)
    except ValidationError as exc:
        restored_form = {**normalized_form_data, "dual_extras": extras_data}
        return _preserve_last_success_state(
            previous_state,
            form_data=restored_form,
            error_message=_format_validation_error(exc),
            status_text="校验失败",
        )
    except Exception as exc:
        restored_form = {**normalized_form_data, "dual_extras": extras_data}
        return _preserve_last_success_state(
            previous_state,
            form_data=restored_form,
            error_message=str(exc),
            status_text="计算失败",
        )

    try:
        return _build_computed_state(
            input_data,
            extras,
            status_text="已重新计算",
            previous_state=previous_state,
        )
    except Exception as exc:
        restored_form = {**normalized_form_data, "dual_extras": extras_data}
        return _preserve_last_success_state(
            previous_state,
            form_data=restored_form,
            error_message=str(exc),
            status_text="计算失败",
        )


def reset_to_default_state(previous_state: WorkbenchState | None = None) -> WorkbenchState:
    """恢复到默认示例状态。"""
    return _build_computed_state(
        build_default_stage1_input(),
        build_default_dual_pinion_extras(),
        status_text="示例参数",
        previous_state=previous_state,
        clear_selection=True,
    )


def parse_topology_event_args(args: Any) -> tuple[str, str]:
    """解析拓扑桥接事件的 block_id / click_type。"""
    if not isinstance(args, dict):
        return "", ""
    payload = args.get("detail", args)
    if not isinstance(payload, dict):
        return "", ""
    block_id = payload.get("blockId", "")
    click_type = payload.get("clickType", "")
    return (
        block_id if isinstance(block_id, str) else "",
        click_type if isinstance(click_type, str) else "",
    )


def handle_topology_event(state: WorkbenchState, *, block_id: str, click_type: str) -> WorkbenchState:
    """根据拓扑桥接事件更新三栏单一选中态。"""
    next_selection = reduce_selection(state.selection, block_id=block_id, click_type=click_type)
    if click_type == "click":
        next_selection = replace(next_selection, linked_group=None)
    return replace(state, selection=next_selection)


def get_active_detail_model(state: WorkbenchState) -> DetailModel | None:
    """返回当前选中块的右栏详情；未选中时返回 None。"""
    if state.dual_result is None or state.selection.selected_block_id is None:
        return None
    return build_dual_detail_model(
        state.selection.selected_block_id,
        state.dual_input_data,
        state.dual_result,
    )


def get_active_summary(state: WorkbenchState) -> list[SummaryEntry]:
    """返回右栏摘要态模型。"""
    if state.dual_result is None:
        return []
    return build_summary_model(state.dual_input_data, state.dual_result)


def _linked_block_ids_for_state(state: WorkbenchState) -> tuple[str, ...]:
    """根据选中块和左栏表单组生成拓扑浅高亮 block 集合。"""
    linked: set[str] = set()
    if state.selection.selected_block_id is not None:
        group_key = form_group_for_block(state.selection.selected_block_id)
        if group_key is not None:
            linked.update(blocks_for_form_group(group_key))
    if state.selection.linked_group is not None:
        linked.update(blocks_for_form_group(state.selection.linked_group))
    if state.selection.selected_block_id is not None:
        linked.discard(state.selection.selected_block_id)
    return tuple(sorted(linked))


def get_active_popup_model(state: WorkbenchState) -> PopupModel | None:
    """解析当前激活 popup。"""
    if state.dual_result is None:
        return None
    block_id = state.selection.popup_block_id
    if not block_id:
        return None
    return build_dual_popup_model(block_id, state.dual_input_data, state.dual_result)


def get_active_drawer_model(state: WorkbenchState) -> DrawerModel | None:
    """解析当前激活 drawer。"""
    if state.dual_result is None:
        return None
    block_id = state.selection.drawer_block_id
    if not block_id:
        return None
    return build_dual_drawer_model(block_id, state.dual_input_data, state.dual_result)


def pin_watch_item(state: WorkbenchState, item: WatchItem) -> WorkbenchState:
    """把观测点加入 watch panel，并基于当前结果刷新。"""
    next_watch_state = _clone_watch_state(state.watch_state)
    next_watch_state.add_item(item)
    if state.result is not None:
        next_watch_state.refresh(_build_block_results_for_state(state))
    return replace(state, watch_state=next_watch_state)


def unpin_watch_item(state: WorkbenchState, label: str) -> WorkbenchState:
    """移除观测点并刷新 watch panel。"""
    next_watch_state = _clone_watch_state(state.watch_state)
    next_watch_state.remove_item(label)
    if state.result is not None:
        next_watch_state.refresh(_build_block_results_for_state(state))
    return replace(state, watch_state=next_watch_state)


def close_active_drawer(state: WorkbenchState) -> WorkbenchState:
    """关闭当前 drawer。"""
    return replace(
        state,
        selection=TopologySelectionState(popup_block_id=state.selection.popup_block_id),
    )


def _build_computed_state(
    input_data: Stage1Input,
    extras: DualPinionExtras,
    *,
    status_text: str,
    previous_state: WorkbenchState | None = None,
    clear_selection: bool = False,
) -> WorkbenchState:
    result = calculate_stage1_assembly(input_data)
    dual_input_data = build_dual_pinion_input(input_data, extras)
    dual_result = build_dual_pinion_result(dual_input_data)
    watch_state = _clone_watch_state(previous_state.watch_state) if previous_state is not None else WatchPanelState()
    if previous_state is None or clear_selection:
        selection = TopologySelectionState()
    else:
        selection = previous_state.selection
    watch_state.refresh(build_dual_pinion_block_results(dual_input_data, dual_result))
    return WorkbenchState(
        input_data=input_data,
        extras=extras,
        dual_input_data=dual_input_data,
        form_data={
            **_serialize_input(input_data),
            "dual_extras": extras.model_dump(mode="json"),
        },
        result=result,
        dual_result=dual_result,
        view=build_stage1_workbench_view(result, input_data),
        error_message=None,
        status_text=status_text,
        selection=selection,
        watch_state=watch_state,
    )


def _preserve_last_success_state(
    previous_state: WorkbenchState,
    *,
    form_data: dict[str, Any],
    error_message: str,
    status_text: str,
) -> WorkbenchState:
    return WorkbenchState(
        input_data=previous_state.input_data,
        extras=previous_state.extras,
        dual_input_data=previous_state.dual_input_data,
        form_data=form_data,
        result=previous_state.result,
        dual_result=previous_state.dual_result,
        view=previous_state.view,
        error_message=error_message,
        status_text=status_text,
        selection=previous_state.selection,
        watch_state=_clone_watch_state(previous_state.watch_state),
    )


def _clone_watch_state(source: WatchPanelState) -> WatchPanelState:
    return WatchPanelState(items=list(source.items), current_values=dict(source.current_values))


def _build_block_results_for_state(state: WorkbenchState) -> dict[str, BlockResult]:
    if state.dual_result is None:
        return {}
    return build_dual_pinion_block_results(state.dual_input_data, state.dual_result)


def _build_dual_pinion_input(input_data: Stage1Input) -> DualPinionInput:
    """从当前 Stage1 表单输入派生拓扑用双小齿轮输入。"""
    input_pinion = input_data.helical_mesh.model_copy(
        update={"torque_input_Nm": 0.0, "rack_mesh_position_u_mm": 50.0}
    )
    assist_pinion = input_data.helical_mesh.model_copy(
        update={"torque_input_Nm": 0.0, "rack_mesh_position_u_mm": 250.0}
    )
    input_support = TwoBearingSupportConfig(
        left_bearing=BearingSpec(name="input_left", position_x_mm=0.0),
        right_bearing=BearingSpec(name="input_right", position_x_mm=100.0),
        arrangement=SupportArrangement.LOCATING_FLOATING_LR,
    )
    return DualPinionInput(
        driver_input_torque_Nm=input_data.worm_mesh.torque_input_Nm * 0.5,
        input_pinion=input_pinion,
        input_pinion_support=input_support,
        motor_torque_Nm=input_data.worm_mesh.torque_input_Nm,
        motor_speed_rpm=0.0,
        worm_mesh=input_data.worm_mesh,
        worm_support=input_data.worm_support,
        assist_pinion=assist_pinion,
        wheel_support=input_data.wheel_support,
        rack=RackConfig(
            support_1_position_u_mm=0.0,
            support_2_position_u_mm=300.0,
            tie_rod_left_position_u_mm=-50.0,
            tie_rod_right_position_u_mm=350.0,
            tie_rod_split=0.5,
        ),
    )


_APP_TITLE = "EPS Stage1 Workbench"


def _prepare_cache_env() -> tuple[str, str]:
    """在系统临时目录下准备 matplotlib/缓存目录并写入环境变量（Win/Mac 通用）。"""
    tmp_root = tempfile.gettempdir()
    mpl_dir = os.path.join(tmp_root, "epsloadpath-mpl")
    cache_dir = os.path.join(tmp_root, "epsloadpath-cache")
    os.environ.setdefault("MPLCONFIGDIR", mpl_dir)
    os.environ.setdefault("XDG_CACHE_HOME", cache_dir)
    os.makedirs(os.environ["MPLCONFIGDIR"], exist_ok=True)
    os.makedirs(os.environ["XDG_CACHE_HOME"], exist_ok=True)
    return os.environ["MPLCONFIGDIR"], os.environ["XDG_CACHE_HOME"]


def _run_kwargs(native: bool) -> dict[str, Any]:
    """构造 ui.run 参数：native 桌面窗口 或 本地 Web（show=False，等同旧行为）。"""
    kwargs: dict[str, Any] = {"title": _APP_TITLE, "reload": False}
    if native:
        # native 模式经 pywebview 弹原生窗口，自动挑空闲端口，无需 host/show
        kwargs["native"] = True
    else:
        kwargs["host"] = "127.0.0.1"
        kwargs["show"] = False
    return kwargs


def main(*, native: bool = False) -> None:
    """启动 NiceGUI 工作台。native=True 时以独立桌面窗口运行（打包场景）。"""
    _prepare_cache_env()

    try:
        from nicegui import ui
        from nicegui import run as nicegui_run
    except ModuleNotFoundError as exc:
        raise SystemExit("缺少 nicegui 依赖，请先安装项目依赖后再启动 UI。") from exc

    original_setup = nicegui_run.setup

    def safe_setup() -> None:
        try:
            original_setup()
        except PermissionError:
            nicegui_run.process_pool = None
            logging.warning("当前环境不允许创建 NiceGUI 进程池，已降级为无线程池 CPU worker 模式。")

    nicegui_run.setup = safe_setup
    ui.add_css(APP_CSS, shared=True)
    state_holder = {"state": build_initial_state()}

    def on_reset() -> None:
        state_holder["state"] = reset_to_default_state(state_holder["state"])
        render.refresh()

    def on_recalculate() -> None:
        state_holder["state"] = recalculate_from_form_data(
            state_holder["state"].form_data,
            state_holder["state"],
        )
        render.refresh()

    @ui.page("/")
    def page() -> None:
        render()

    @ui.refreshable
    def render() -> None:
        state = state_holder["state"]
        detail_model = get_active_detail_model(state)
        summary = get_active_summary(state)
        linked_block_ids = _linked_block_ids_for_state(state)

        def on_pin(item: WatchItem) -> None:
            state_holder["state"] = pin_watch_item(state_holder["state"], item)
            render.refresh()

        def on_unpin(label: str) -> None:
            state_holder["state"] = unpin_watch_item(state_holder["state"], label)
            render.refresh()

        def on_select_group(group_key: str) -> None:
            state_holder["state"] = replace(
                state_holder["state"],
                selection=replace(state_holder["state"].selection, linked_group=group_key),
            )
            render.refresh()

        def on_select_block(block_id: str) -> None:
            state_holder["state"] = handle_topology_event(
                state_holder["state"],
                block_id=block_id,
                click_type="click",
            )
            render.refresh()

        def _handle_bridge_event(e: Any) -> None:
            block_id, click_type = parse_topology_event_args(e.args)
            state_holder["state"] = handle_topology_event(
                state_holder["state"],
                block_id=block_id,
                click_type=click_type,
            )
            render.refresh()

        with ui.element("div").classes("stage1-shell"):
            _render_hero(ui, state, on_reset, on_recalculate)
            if state.view is not None:
                with ui.element("div").classes("workbench-grid"):
                    _render_input_column(ui, state, on_recalculate, on_reset, on_select_group)
                    _render_topology_column(ui, state, linked_block_ids, _handle_bridge_event)
                    _render_detail_column(ui, state, detail_model, summary, on_pin, on_unpin, on_select_block)

    ui.run(**_run_kwargs(native))


def _render_input_column(
    ui: Any,
    state: WorkbenchState,
    on_recalculate: Callable[[], None],
    on_reset: Callable[[], None],
    on_select_group: Callable[[str], None],
) -> None:
    """渲染三栏左侧输入列。"""
    with ui.element("div").classes("workbench-column form-card"):
        ui.html('<div class="section-title">Input</div>')
        _render_form_panel(ui, state, on_recalculate, on_select_group=on_select_group)
        _render_dual_extras_form_group(ui, state.form_data["dual_extras"], on_select_group)
        with ui.row().classes("w-full gap-2"):
            ui.button("恢复示例", on_click=on_reset).props("outline color=grey-8")
            ui.button("重新计算", on_click=on_recalculate).props("color=red-8")
        if state.error_message:
            ui.html(f'<div class="error-banner">{state.error_message}</div>')


def _render_topology_column(
    ui: Any,
    state: WorkbenchState,
    linked_block_ids: tuple[str, ...],
    bridge_handler: Callable[[Any], None],
) -> None:
    """渲染三栏中间拓扑列。"""
    with ui.element("div").classes("workbench-column topology-container"):
        values = build_dual_topology_block_values(state.dual_result) if state.dual_result is not None else {}
        ui.html(
            render_topology_html(
                values,
                selected_block_id=state.selection.selected_block_id,
                linked_block_ids=linked_block_ids,
                bearing_fix_flags=build_bearing_fix_flags(state.dual_input_data),
            )
        )
        bridge = ui.element("div").style("display:none")
        bridge.on("block_event", bridge_handler, ["detail"])
        bind_js = get_topology_bind_js(bridge.id)
        ui.timer(0.5, lambda js=bind_js: ui.run_javascript(js), once=True)


def _render_detail_column(
    ui: Any,
    state: WorkbenchState,
    detail_model: DetailModel | None,
    summary: list[SummaryEntry],
    on_pin: Callable[[WatchItem], None],
    on_unpin: Callable[[str], None],
    on_select_block: Callable[[str], None],
) -> None:
    """渲染三栏右侧详情/摘要与常驻观测区。"""
    with ui.element("div").classes("workbench-column detail-card"):
        if detail_model is None:
            ui.html('<div class="section-title">Summary</div>')
            for entry in summary:
                with ui.element("div").classes("summary-card").on(
                    "click",
                    lambda _event, block_id=entry.block_id: on_select_block(block_id),
                ):
                    warning = '<span style="color:#d4a843;">●</span>' if entry.has_warning else ""
                    ui.html(
                        f'<div class="group-title">{entry.title} {warning}</div>'
                        f'<div class="kv-value">{entry.headline_label}: '
                        f"{entry.headline_value:,.2f} {entry.headline_unit}</div>"
                    )
        else:
            ui.html(f'<div class="section-title">{detail_model.title}</div>')
            for field in detail_model.key_metrics:
                with ui.element("div").classes("popup-row"):
                    ui.html(f'<div class="popup-label">{field.label}</div>')
                    ui.html(
                        f'<div class="popup-value">{field.raw_value:,.2f} '
                        f'<span style="color:#888;font-size:10px;">{field.unit}</span></div>'
                    )
                    if field.watch_item is not None:
                        ui.button(
                            "Pin",
                            on_click=lambda _event, item=field.watch_item: on_pin(item),
                        ).props("outline dense size=sm color=red-8")
            if detail_model.source_note:
                ui.html(f'<div class="detail-section">{detail_model.source_note}</div>')
            if detail_model.content is not None:
                _render_detail_content_sections(ui, detail_model)
        _render_watch_panel(ui, state.watch_state, on_unpin)


def _render_detail_content_sections(ui: Any, detail_model: DetailModel) -> None:
    """把 DrawerContent 四段改为右栏垂直铺开。"""
    assert detail_model.content is not None
    sections = [
        ("输入参数", detail_model.content.input_html),
        ("公式代入", detail_model.content.trace_html),
        ("输出结果", detail_model.content.output_html),
        ("校核报警", detail_model.content.checks_html),
    ]
    for title, html in sections:
        with ui.element("div").classes("detail-section"):
            ui.html(f'<div class="subgroup-title">{title}</div>')
            ui.html(html)


def _render_popup(ui: Any, popup: PopupModel, on_pin: Callable[[WatchItem], None]) -> None:
    with ui.element("div").classes("topology-popup").style(
        f"left:{popup.anchor_left_px}px;top:{popup.anchor_top_px}px;"
    ):
        ui.html(f'<div class="popup-title">{popup.title}</div>')
        for field in popup.fields:
            with ui.element("div").classes("popup-row"):
                ui.html(f'<div class="popup-label">{field.label}</div>')
                ui.html(
                    f'<div class="popup-value">{field.raw_value:,.2f} '
                    f'<span style="color:#888;font-size:10px;">{field.unit}</span></div>'
                )
                if field.watch_item is not None:
                    ui.button(
                        "Pin",
                        on_click=lambda _event, item=field.watch_item: on_pin(item),
                    ).props("outline dense size=sm color=red-8")


def _render_detail_drawer(
    ui: Any,
    drawer: DrawerModel,
    on_pin: Callable[[WatchItem], None],
    on_close: Callable[[], None],
) -> None:
    with ui.element("div").classes("detail-drawer"):
        with ui.element("div").classes("drawer-header"):
            ui.html(f'<div class="drawer-title">{drawer.title}</div>')
            ui.button("关闭", on_click=on_close).props("flat dense color=grey-7")

        with ui.tabs().classes("w-full") as tabs:
            input_tab = ui.tab("输入")
            trace_tab = ui.tab("Trace")
            output_tab = ui.tab("输出")
            checks_tab = ui.tab("校核")

        with ui.tab_panels(tabs, value=input_tab).classes("w-full"):
            with ui.tab_panel(input_tab):
                ui.html(drawer.content.input_html)
            with ui.tab_panel(trace_tab):
                ui.html(drawer.content.trace_html)
            with ui.tab_panel(output_tab):
                _render_drawer_output_rows(ui, drawer, on_pin)
            with ui.tab_panel(checks_tab):
                ui.html(drawer.content.checks_html)


def _render_drawer_output_rows(ui: Any, drawer: DrawerModel, on_pin: Callable[[WatchItem], None]) -> None:
    if not drawer.output_rows:
        ui.html(drawer.content.output_html)
        return

    with ui.element("div").classes("drawer-output-list"):
        for row in drawer.output_rows:
            with ui.element("div").classes("drawer-output-row"):
                ui.html(f'<div class="drawer-output-label">{row.label}</div>')
                ui.html(f'<div class="drawer-output-value">{row.value_text}</div>')
                if row.watch_item is not None:
                    ui.button(
                        "Pin",
                        on_click=lambda _event, item=row.watch_item: on_pin(item),
                    ).props("outline dense size=sm color=red-8")


def _render_watch_panel(ui: Any, state: WatchPanelState, on_unpin: Callable[[str], None]) -> None:
    with ui.element("div").classes("watch-panel"):
        ui.html('<div class="watch-header">WATCH PANEL</div>')
        if not state.items:
            ui.label("No watched items. Click [Pin] on any value to add.").classes("text-sm text-grey-6")
            return
        with ui.element("div").classes("watch-list"):
            for item in state.items:
                value_text = format_watch_value(state.current_values.get(item.label, float("nan")))
                with ui.element("div").classes("watch-chip"):
                    ui.html(f'<div class="watch-chip-label">{item.label}</div>')
                    ui.html(f'<div class="watch-chip-value">{value_text}</div>')
                    ui.button(
                        "Unpin",
                        on_click=lambda _event, label=item.label: on_unpin(label),
                    ).props("flat dense size=sm color=grey-7")


def _render_hero(ui: Any, state: WorkbenchState, on_reset: Any, on_recalculate: Any) -> None:
    with ui.element("div").classes("hero-bar"):
        ui.html('<div class="hero-bar-title">EPS Stage1 工作台</div>')
        with ui.element("div").classes("hero-bar-status-row"):
            ui.html(f'<div class="status-chip">{state.status_text}</div>')
            ui.button("恢复示例参数", on_click=on_reset).props("unelevated dense color=amber-8 size=sm")
            ui.button("重新计算", on_click=on_recalculate).props("outline dense color=grey-8 size=sm")







def _render_modules(ui: Any, modules: Iterable[ModuleSection]) -> None:
    for module in modules:
        with ui.element("div").classes("module-card"):
            ui.html('<div class="section-title">模块链结果</div>')
            ui.html(f'<div class="module-name">{module.title}</div>')
            if module.input_rows:
                ui.label("输入摘要").classes("text-sm font-semibold text-grey-8")
                _render_kv_rows(ui, module.input_rows)
            if module.output_rows:
                ui.label("输出摘要").classes("text-sm font-semibold text-grey-8 mt-3")
                _render_kv_rows(ui, module.output_rows)
            if module.assumptions:
                with ui.element("div").classes("mt-3"):
                    ui.label("假设").classes("text-sm font-semibold text-grey-8 mb-2")
                    for item in module.assumptions:
                        ui.html(f'<span class="assumption-pill">{item}</span>')
            if module.trace_rows:
                with ui.element("div").classes("trace-box"):
                    ui.label("Trace").classes("text-sm font-semibold text-grey-8")
                    for row in module.trace_rows:
                        ui.html(
                            '<div class="trace-row">'
                            f"<div>{row.name}</div>"
                            f"<div>{row.expression}</div>"
                            f"<div>{row.value_text}</div>"
                            "</div>"
                        )


def _render_detail_sections(
    ui: Any,
    detail_sections: Iterable[DetailSection],
    error_message: str | None,
) -> None:
    with ui.element("div").classes("detail-card"):
        ui.html('<div class="section-title">解释详情</div>')
        if error_message:
            ui.html(f'<div class="error-banner">{error_message}</div>')
        for section in detail_sections:
            with ui.expansion(section.title, value=False).classes("w-full"):
                _render_kv_rows(ui, section.rows)


def _render_form_panel(
    ui: Any,
    state: WorkbenchState,
    on_recalculate: Any,
    *,
    on_select_group: Callable[[str], None] | None = None,
) -> None:
    form_data = state.form_data
    del on_recalculate
    with ui.element("div").classes("form-horizontal"):
        _render_mesh_form_group(
            ui,
            "worm_mesh",
            "蜗杆蜗轮啮合",
            form_data["worm_mesh"],
            on_select_group=on_select_group,
        )
        _render_mesh_form_group(
            ui,
            "helical_mesh",
            "斜齿轮齿条啮合",
            form_data["helical_mesh"],
            on_select_group=on_select_group,
        )
        _render_support_form_group(
            ui,
            "worm_support",
            "蜗杆轴支承",
            form_data["worm_support"],
            on_select_group=on_select_group,
        )
        _render_support_form_group(
            ui,
            "wheel_support",
            "蜗轮轴支承",
            form_data["wheel_support"],
            on_select_group=on_select_group,
        )


def _render_dual_extras_form_group(
    ui: Any,
    extras_data: dict[str, Any],
    on_select_group: Callable[[str], None],
) -> None:
    """渲染双小齿轮补充输入。"""
    with ui.element("div").classes("form-group"):
        _render_group_title(ui, "驾驶员输入", "dual_extras.driver_input_torque_Nm", on_select_group)
        _render_number_field(
            ui,
            "Driver torque [Nm]",
            extras_data,
            ("driver_input_torque_Nm",),
            extras_data["driver_input_torque_Nm"],
        )

        _render_group_title(ui, "小齿轮位置（输入+助力两路）", "helical_mesh", on_select_group)
        _render_number_field(
            ui,
            "Input rack U [mm]",
            extras_data,
            ("input_pinion_rack_u_mm",),
            extras_data["input_pinion_rack_u_mm"],
        )
        _render_number_field(
            ui,
            "Assist rack U [mm]",
            extras_data,
            ("assist_pinion_rack_u_mm",),
            extras_data["assist_pinion_rack_u_mm"],
        )

        _render_group_title(ui, "输入小齿轮支承", "dual_extras.input_pinion_support", on_select_group)
        support = extras_data["input_pinion_support"]
        ui.html(
            '<div class="kv-label">默认支承</div>'
            f'<div class="kv-value">{support["left_bearing"]["name"]} / '
            f'{support["right_bearing"]["name"]} · {support["arrangement"]}</div>'
        )

        _render_group_title(ui, "齿条支承", "dual_extras.rack", on_select_group)
        rack = extras_data["rack"]
        _render_number_field(
            ui,
            "Rack support 1 [mm]",
            rack,
            ("support_1_position_u_mm",),
            rack["support_1_position_u_mm"],
        )
        _render_number_field(
            ui,
            "Rack support 2 [mm]",
            rack,
            ("support_2_position_u_mm",),
            rack["support_2_position_u_mm"],
        )
        _render_number_field(ui, "Tie rod split [-]", rack, ("tie_rod_split",), rack["tie_rod_split"])


def _render_mesh_form_group(
    ui: Any,
    key: str,
    title: str,
    values: dict[str, Any],
    *,
    on_select_group: Callable[[str], None] | None = None,
) -> None:
    with ui.element("div").classes("form-group"):
        _render_group_title(ui, title, key, on_select_group)
        for field_name, value in values.items():
            _render_number_field(
                ui,
                label=field_name,
                form_data=values,
                path=(field_name,),
                value=value,
            )


def _render_support_form_group(
    ui: Any,
    key: str,
    title: str,
    values: dict[str, Any],
    *,
    on_select_group: Callable[[str], None] | None = None,
) -> None:
    with ui.element("div").classes("form-group"):
        _render_group_title(ui, title, key, on_select_group)
        ui.html('<div class="subgroup-title">left bearing</div>')
        _render_text_field(ui, "name", values["left_bearing"], ("name",), values["left_bearing"]["name"])
        _render_number_field(
            ui,
            "position_x_mm",
            values["left_bearing"],
            ("position_x_mm",),
            values["left_bearing"]["position_x_mm"],
        )
        ui.html('<div class="subgroup-title">right bearing</div>')
        _render_text_field(ui, "name", values["right_bearing"], ("name",), values["right_bearing"]["name"])
        _render_number_field(
            ui,
            "position_x_mm",
            values["right_bearing"],
            ("position_x_mm",),
            values["right_bearing"]["position_x_mm"],
        )
        ui.html('<div class="subgroup-title">arrangement</div>')
        ui.select(
            label="arrangement",
            options=[arrangement.value for arrangement in SupportArrangement],
            value=values["arrangement"],
            on_change=lambda event: _set_nested_value(values, ("arrangement",), event.value),
        ).props("outlined dense").classes("w-full")


def _render_group_title(
    ui: Any,
    title: str,
    group_key: str,
    on_select_group: Callable[[str], None] | None,
) -> None:
    """渲染可联动拓扑高亮的表单组标题。"""
    if on_select_group is None:
        ui.html(f'<div class="group-title">{title}</div>')
        return
    with ui.element("div").classes("group-title group-title-clickable").on(
        "click",
        lambda _event, key=group_key: on_select_group(key),
    ):
        ui.html(title)


def _render_number_field(
    ui: Any,
    label: str,
    form_data: dict[str, Any],
    path: Sequence[str],
    value: Any,
) -> None:
    ui.number(
        label=label,
        value=value,
        on_change=lambda event, current_path=tuple(path): _set_nested_value(form_data, current_path, event.value),
    ).props("outlined dense").classes("w-full")


def _render_text_field(
    ui: Any,
    label: str,
    form_data: dict[str, Any],
    path: Sequence[str],
    value: str,
) -> None:
    ui.input(
        label=label,
        value=value,
        on_change=lambda event, current_path=tuple(path): _set_nested_value(form_data, current_path, event.value),
    ).props("outlined dense").classes("w-full")


def _render_kv_rows(ui: Any, rows: Iterable[KeyValueRow]) -> None:
    with ui.element("div").classes("kv-grid"):
        for row in rows:
            ui.html(f'<div class="kv-label">{row.label}</div>')
            ui.html(f'<div class="kv-value">{row.value_text}</div>')


def _serialize_input(input_data: Stage1Input) -> dict[str, Any]:
    return input_data.model_dump(mode="json")


def _set_nested_value(container: dict[str, Any], path: Sequence[str], value: Any) -> None:
    current: dict[str, Any] = container
    for key in path[:-1]:
        current = current[key]
    current[path[-1]] = value


def _format_validation_error(exc: ValidationError) -> str:
    return "\n".join(
        f"{'.'.join(str(item) for item in error['loc'])}: {error['msg']}"
        for error in exc.errors()
    )


if __name__ in {"__main__", "__mp_main__"}:
    main()
