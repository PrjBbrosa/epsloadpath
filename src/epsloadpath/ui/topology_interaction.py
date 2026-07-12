"""Stage1 拓扑交互的数据适配层。"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from pydantic import BaseModel

from epsloadpath.assemblies.dual_pinion_graph import (
    _build_dual_pinion_graph_structure,
    build_dual_pinion_graph,
)
from epsloadpath.assemblies.sweep import WatchItem
from epsloadpath.core.block import BlockResult
from epsloadpath.schemas.dual_pinion import DualPinionExtras, DualPinionInput, DualPinionResult
from epsloadpath.schemas.inputs import Stage1Input
from epsloadpath.schemas.outputs import Stage1Result
from epsloadpath.ui.detail_drawer import DrawerContent, build_drawer_content
from epsloadpath.ui.detail_metrics import key_metrics_for_block
from epsloadpath.ui.topology_model import get_dual_pinion_scene


BEARING_WATCH_MAP: dict[str, tuple[str, str]] = {
    "brg_worm_L": ("worm_shaft", "left_reaction"),
    "brg_worm_R": ("worm_shaft", "right_reaction"),
    "brg_wheel_L": ("wheel_shaft", "left_reaction"),
    "brg_wheel_R": ("wheel_shaft", "right_reaction"),
    "input_brg_upper": ("input_pinion_shaft", "left_reaction"),
    "input_brg_lower": ("input_pinion_shaft", "right_reaction"),
}

_REACTION_NODE_SUPPORT: dict[str, tuple[str, bool]] = {
    "brg_worm_L": ("worm_support", True),
    "brg_worm_R": ("worm_support", False),
    "brg_wheel_L": ("wheel_support", True),
    "brg_wheel_R": ("wheel_support", False),
    "input_brg_upper": ("input_pinion_support", True),
    "input_brg_lower": ("input_pinion_support", False),
}

_BEARING_SPEC_MAP: dict[str, tuple[str, str]] = {
    "input_brg_upper": ("input_pinion_support", "left_bearing"),
    "input_brg_lower": ("input_pinion_support", "right_bearing"),
    "brg_worm_L": ("worm_support", "left_bearing"),
    "brg_worm_R": ("worm_support", "right_bearing"),
    "brg_wheel_L": ("wheel_support", "left_bearing"),
    "brg_wheel_R": ("wheel_support", "right_bearing"),
}

_BEARING_SPEED_MAP: dict[str, tuple[str, str] | None] = {
    "input_brg_upper": None,
    "input_brg_lower": None,
    "brg_worm_L": ("motor", "output_speed_rpm"),
    "brg_worm_R": ("motor", "output_speed_rpm"),
    "brg_wheel_L": None,
    "brg_wheel_R": None,
}

_BEARING_DISPLAY_NAMES = {
    "input_brg_upper": "BRG·U",
    "input_brg_lower": "BRG·L",
    "brg_worm_L": "BRG·L",
    "brg_worm_R": "BRG·R",
    "brg_wheel_L": "BRG·L",
    "brg_wheel_R": "BRG·R",
}

COMPUTE_BLOCKS: frozenset[str] = frozenset(
    {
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
)
REACTION_NODES: frozenset[str] = frozenset(_REACTION_NODE_SUPPORT)
SELECTABLE_BLOCKS: frozenset[str] = COMPUTE_BLOCKS | REACTION_NODES

BLOCK_TITLES = {
    "driver_input": "输入驱动",
    "motor": "电机",
    "worm_mesh": "蜗杆蜗轮副",
    "helical_rack": "助力齿轮齿条啮合",
    "input_pinion_mesh": "输入小齿轮齿条啮合",
    "input_pinion_shaft": "输入小齿轮轴",
    "assist_pinion_mesh": "助力齿轮齿条啮合",
    "worm_shaft": "蜗杆轴",
    "wheel_shaft": "助力小齿轮轴",
    "rack": "齿条",
}

BEARING_SOURCE_LABELS = {
    "input_brg_upper": "BRG·U",
    "input_brg_lower": "BRG·L",
    "brg_worm_L": "BRG·L",
    "brg_worm_R": "BRG·R",
    "brg_wheel_L": "BRG·L",
    "brg_wheel_R": "BRG·R",
}

FRAME_NOTES: dict[str, str] = {
    "input_pinion_shaft": "局部系：x=轴向（沿轴线向下），y=切向，z=径向。反力 Fx/Fy/Fz 均在本轴局部系。",
    "worm_shaft": "局部系：x=轴向（沿轴线向右），y=切向，z=径向。蜗杆切向=蜗轮轴向（坐标旋转 90°）。",
    "wheel_shaft": "局部系：x=轴向（沿轴线向下），y=切向，z=径向。反力 Fx/Fy/Fz 均在本轴局部系。",
}

_SUMMARY_ORDER = (
    "driver_input",
    "input_pinion_mesh",
    "input_pinion_shaft",
    "motor",
    "worm_mesh",
    "worm_shaft",
    "wheel_shaft",
    "assist_pinion_mesh",
    "rack",
)

DUAL_BLOCK_IDS = list(_SUMMARY_ORDER)

SHAFT_DETAIL_BLOCKS: tuple[str, ...] = (
    "input_pinion_shaft",
    "worm_shaft",
    "wheel_shaft",
)


def build_palette_entries() -> list[dict[str, str]]:
    """构造命令面板候选；每项都来自可被视口定位的当前场景节点。"""
    return [
        {
            "block_id": node.block_id,
            "label_cn": node.label_cn,
            "label_en": node.label_en,
        }
        for node in get_dual_pinion_scene().nodes
        if node.block_id is not None
    ]


@dataclass(slots=True)
class PopupField:
    """详情关键量中的单个数值字段。"""

    label: str
    raw_value: float
    unit: str
    watch_item: WatchItem | None = None


@dataclass(slots=True)
class DrawerOutputRow:
    """详情输出行。"""

    label: str
    value_text: str
    watch_item: WatchItem | None = None


@dataclass(slots=True)
class DetailModel:
    """统一详情视图模型，合并关键量、详情内容和 Pin 接线。"""

    block_id: str
    title: str
    is_reaction_node: bool
    key_metrics: list[PopupField] = field(default_factory=list)
    content: DrawerContent | None = None
    output_rows: list[DrawerOutputRow] = field(default_factory=list)
    source_note: str | None = None
    frame_note: str | None = None
    check_warnings: list[str] = field(default_factory=list)


@dataclass(slots=True)
class SummaryEntry:
    """右侧空闲态摘要卡片的一条概览数据。"""

    block_id: str
    title: str
    headline_label: str
    headline_value: float
    headline_unit: str
    has_warning: bool = False


@dataclass(slots=True)
class TopologySelectionState:
    """拓扑当前选中状态。"""

    selected_block_id: str | None = None
    linked_group: str | None = None
    view_mode: str = "topology"
    detail_block_id: str | None = None


def build_dual_pinion_result(input_data: DualPinionInput) -> DualPinionResult:
    """执行双小齿轮 graph，并包装为 UI 可传递的结果对象。"""
    block_results = build_dual_pinion_graph(input_data)
    return DualPinionResult(
        driver_input=block_results["driver_input"],
        input_pinion_mesh=block_results["input_pinion_mesh"],
        input_pinion_shaft=block_results["input_pinion_shaft"],
        motor=block_results["motor"],
        worm_mesh=block_results["worm_mesh"],
        worm_shaft=block_results["worm_shaft"],
        wheel_shaft=block_results["wheel_shaft"],
        assist_pinion_mesh=block_results["assist_pinion_mesh"],
        rack=block_results["rack"],
        assumptions=["双小齿轮共享齿条 graph 结果为 UI 单一真相源"],
    )


def build_dual_pinion_input(stage1: Stage1Input, extras: DualPinionExtras) -> DualPinionInput:
    """把 Stage1 表单输入与补充参数组装为 DualPinionInput（纯字段搬运，无计算）。"""
    input_pinion = stage1.helical_mesh.model_copy(
        update={
            "torque_input_Nm": 0.0,
            "rack_mesh_position_u_mm": extras.input_pinion_rack_u_mm,
        }
    )
    assist_pinion = stage1.helical_mesh.model_copy(
        update={
            "torque_input_Nm": 0.0,
            "rack_mesh_position_u_mm": extras.assist_pinion_rack_u_mm,
        }
    )
    return DualPinionInput(
        driver_input_torque_Nm=extras.driver_input_torque_Nm,
        input_pinion=input_pinion,
        input_pinion_support=extras.input_pinion_support,
        motor_torque_Nm=stage1.worm_mesh.torque_input_Nm,
        motor_speed_rpm=0.0,
        worm_mesh=stage1.worm_mesh,
        worm_support=stage1.worm_support,
        assist_pinion=assist_pinion,
        wheel_support=stage1.wheel_support,
        rack=extras.rack,
    )


def build_dual_pinion_block_results(
    input_data: DualPinionInput,
    result: DualPinionResult | dict[str, BlockResult],
) -> dict[str, BlockResult]:
    """返回双小齿轮 UI 使用的 block 结果字典。"""
    del input_data
    if isinstance(result, dict):
        return dict(result)
    return {block_id: getattr(result, block_id) for block_id in DUAL_BLOCK_IDS}


def build_summary_model(
    input_data: DualPinionInput,
    result: DualPinionResult | dict[str, BlockResult],
) -> list[SummaryEntry]:
    """按载荷路径构建右侧空闲态摘要卡片模型。"""
    block_results = build_dual_pinion_block_results(input_data, result)
    entries: list[SummaryEntry] = []
    for block_id in _SUMMARY_ORDER:
        block_result = block_results[block_id]
        headline = key_metrics_for_block(block_id, block_result.outputs)[0]
        checks = block_result.outputs.get("checks")
        entries.append(
            SummaryEntry(
                block_id=block_id,
                title=BLOCK_TITLES.get(block_id, block_id),
                headline_label=headline.label,
                headline_value=headline.value,
                headline_unit=headline.unit,
                has_warning=bool(isinstance(checks, dict) and checks.get("warnings")),
            )
        )
    return entries


def build_dual_pinion_static_inputs(input_data: DualPinionInput) -> dict[str, dict[str, object]]:
    """构建双小齿轮 graph 的静态输入快照。"""
    input_pinion_params = input_data.input_pinion.model_dump(mode="json")
    input_pinion_params.pop("torque_input_Nm", None)
    worm_params = input_data.worm_mesh.model_dump(mode="json")
    worm_params.pop("torque_input_Nm", None)
    assist_params = input_data.assist_pinion.model_dump(mode="json")
    assist_params.pop("torque_input_Nm", None)

    return {
        "driver_input": {
            "torque_Nm": input_data.driver_input_torque_Nm,
            "speed_rpm": 0.0,
        },
        "input_pinion_mesh": {"params": input_pinion_params},
        "input_pinion_shaft": {"support_config": input_data.input_pinion_support},
        "motor": {
            "torque_Nm": input_data.motor_torque_Nm,
            "speed_rpm": input_data.motor_speed_rpm,
        },
        "worm_mesh": {"params": worm_params},
        "worm_shaft": {"support_config": input_data.worm_support},
        "assist_pinion_mesh": {"params": assist_params},
        "wheel_shaft": {"support_config": input_data.wheel_support},
        "rack": {"config": input_data.rack.model_dump(mode="json")},
    }


def build_topology_block_values(result: Stage1Result) -> dict[str, dict[str, float]]:
    """构建拓扑 block 的 metric/unit 展示值。"""
    return {
        "worm_shaft": {"fa_N": result.worm_mesh.worm_load.force_x_N},
        "wheel_shaft": {"t_out_Nm": result.worm_mesh.output_torque_Nm},
    }


def build_dual_topology_block_values(
    result: DualPinionResult | dict[str, BlockResult],
) -> dict[str, dict[str, float]]:
    """构建双小齿轮拓扑 block 的 metric/unit 展示值。"""
    block_results = (
        result
        if isinstance(result, dict)
        else {block_id: getattr(result, block_id) for block_id in DUAL_BLOCK_IDS}
    )
    return {
        "input_pinion_shaft": {
            "fu_N": block_results["input_pinion_mesh"].outputs["rack_load"].force_u_N,
        },
        "worm_shaft": {
            "fa_N": block_results["worm_mesh"].outputs["worm_shaft_load"].force_x_N,
        },
        "wheel_shaft": {
            "t_out_Nm": block_results["worm_mesh"].outputs["output_torque_Nm"],
        },
        "rack": {
            "f_net_N": block_results["rack"].outputs["net_travel_force_N"],
        },
    }


def build_compare_block_values(
    result_a: DualPinionResult | dict[str, BlockResult],
    result_b: DualPinionResult | dict[str, BlockResult],
) -> dict[str, dict[str, str]]:
    """将两组已求解结果格式化为 A → B (Δ%) 拓扑指标。"""
    from epsloadpath.ui.case_store import format_compare_value

    values_a = build_dual_topology_block_values(result_a)
    values_b = build_dual_topology_block_values(result_b)
    if values_a.keys() != values_b.keys():
        raise ValueError("A/B 拓扑块集合不一致")
    compared: dict[str, dict[str, str]] = {}
    for block_id, fields_a in values_a.items():
        fields_b = values_b[block_id]
        if fields_a.keys() != fields_b.keys():
            raise ValueError(f"A/B 块 {block_id} 字段集合不一致")
        compared[block_id] = {
            field: format_compare_value(value_a, fields_b[field])
            for field, value_a in fields_a.items()
        }
    return compared


def build_dual_detail_model(
    block_id: str,
    input_data: DualPinionInput,
    result: DualPinionResult | dict[str, BlockResult],
) -> DetailModel | None:
    """基于双小齿轮结果构建统一详情模型。"""
    if block_id not in SELECTABLE_BLOCKS:
        return None

    if block_id in _REACTION_NODE_SUPPORT:
        return _build_dual_reaction_detail_model(block_id, input_data, result)

    block_results = build_dual_pinion_block_results(input_data, result)
    current_result = block_results[block_id]
    key_metrics = [
        PopupField(
            label=metric.label,
            raw_value=metric.value,
            unit=metric.unit,
            watch_item=(
                WatchItem(block_id, metric.watch_port, metric.watch_sub, f"{block_id}.{metric.label}")
                if metric.watch_port is not None
                else None
            ),
        )
        for metric in key_metrics_for_block(block_id, current_result.outputs)
    ]
    content, output_rows = _build_dual_detail_content(block_id, input_data, block_results)
    return DetailModel(
        block_id=block_id,
        title=BLOCK_TITLES.get(block_id, block_id),
        is_reaction_node=False,
        key_metrics=key_metrics,
        content=content,
        output_rows=output_rows,
        frame_note=FRAME_NOTES.get(block_id),
        check_warnings=_carrier_bearing_warnings(block_id, input_data, result),
    )


def build_bearing_fix_flags(input_data: DualPinionInput) -> dict[str, bool]:
    """按支承布置推导各轴承节点是否为 FIX。"""
    flags: dict[str, bool] = {}
    for block_id, (support_name, is_left) in _REACTION_NODE_SUPPORT.items():
        support = getattr(input_data, support_name)
        flags[block_id] = support.arrangement.locating_is_left if is_left else not support.arrangement.locating_is_left
    return flags


def build_bearing_check_results(
    input_data: DualPinionInput,
    result: DualPinionResult | dict[str, BlockResult],
) -> dict[str, BlockResult]:
    """对已指定型号的轴承调用核心 ``BearingBlock`` 推导校核结果。"""
    from epsloadpath.modules.bearing import BearingBlock

    block_results = build_dual_pinion_block_results(input_data, result)
    checks: dict[str, BlockResult] = {}
    block = BearingBlock()
    for node_id, (support_attr, bearing_attr) in _BEARING_SPEC_MAP.items():
        spec = getattr(getattr(input_data, support_attr), bearing_attr)
        if spec.designation is None:
            continue
        shaft_id, reaction_port = BEARING_WATCH_MAP[node_id]
        reaction = block_results[shaft_id].outputs[reaction_port]
        bearing_inputs: dict[str, object] = {
            "reaction": reaction,
            "config": {"designation": spec.designation},
        }
        speed_source = _BEARING_SPEED_MAP[node_id]
        if speed_source is not None:
            speed_block, speed_port = speed_source
            bearing_inputs["speed_rpm"] = block_results[speed_block].outputs[speed_port]
        try:
            checks[node_id] = block.calculate(bearing_inputs)
        except FileNotFoundError:
            # 防御历史文件、外部导入或绕过 Pydantic 直接赋值的未知型号，避免展示层 500。
            checks[node_id] = BlockResult(
                outputs={
                    "checks": {
                        "warnings": [f"轴承型号 {spec.designation!r} 不可识别，已跳过轴承校核"],
                    },
                }
            )
    return checks


@dataclass(frozen=True, slots=True)
class DiagnosticEntry:
    """一条求解错误或模块校核警告。"""

    block_id: str
    block_title: str
    source_label: str
    severity: str
    message: str


def build_diagnostics_model(
    input_data: DualPinionInput,
    result: DualPinionResult | dict[str, BlockResult] | None,
    error_message: str | None = None,
) -> list[DiagnosticEntry]:
    """汇总求解错误、模块 warnings 与带 BRG 来源的轴承 warnings。"""
    entries: list[DiagnosticEntry] = []
    if error_message:
        entries.append(DiagnosticEntry("", "求解", "", "error", error_message))
    if result is None:
        return entries
    block_results = build_dual_pinion_block_results(input_data, result)
    stale_source = "上次成功结果" if error_message else ""
    for block_id in sorted(block_results):
        checks = block_results[block_id].outputs.get("checks")
        if not isinstance(checks, dict):
            continue
        for message in checks.get("warnings") or []:
            entries.append(
                DiagnosticEntry(
                    block_id,
                    BLOCK_TITLES.get(block_id, block_id),
                    stale_source,
                    "warning",
                    str(message),
                )
            )
    if not all(shaft_id in block_results for shaft_id, _ in BEARING_WATCH_MAP.values()):
        return entries
    for node_id, check in sorted(build_bearing_check_results(input_data, result).items()):
        checks = check.outputs.get("checks")
        if not isinstance(checks, dict):
            continue
        shaft_id, _ = BEARING_WATCH_MAP[node_id]
        source_label = BEARING_SOURCE_LABELS[node_id]
        if error_message:
            source_label = f"{source_label}·上次成功结果"
        for message in checks.get("warnings") or []:
            entries.append(
                DiagnosticEntry(
                    shaft_id,
                    BLOCK_TITLES.get(shaft_id, shaft_id),
                    source_label,
                    "warning",
                    str(message),
                )
            )
    return entries


def _carrier_bearing_warnings(
    shaft_id: str,
    input_data: DualPinionInput,
    result: DualPinionResult | dict[str, BlockResult],
) -> list[str]:
    """汇总承载轴上已指定型号轴承的 warning，并保留 BRG 来源。"""
    messages: list[str] = []
    for node_id, check in build_bearing_check_results(input_data, result).items():
        carrier_id, _ = BEARING_WATCH_MAP[node_id]
        if carrier_id != shaft_id:
            continue
        checks = check.outputs.get("checks")
        if not isinstance(checks, dict):
            continue
        warnings = checks.get("warnings")
        if not isinstance(warnings, list):
            continue
        prefix = _BEARING_DISPLAY_NAMES[node_id]
        messages.extend(f"{prefix}: {warning}" for warning in warnings)
    return messages


def build_block_warning_flags(
    input_data: DualPinionInput,
    result: DualPinionResult | dict[str, BlockResult],
) -> dict[str, bool]:
    """返回各计算 block 是否存在校核警告，用于画布徽章。"""
    block_results = build_dual_pinion_block_results(input_data, result)
    flags: dict[str, bool] = {}
    for block_id, block_result in block_results.items():
        checks = block_result.outputs.get("checks")
        flags[block_id] = bool(isinstance(checks, dict) and checks.get("warnings"))
    for node_id, check in build_bearing_check_results(input_data, result).items():
        bearing_checks = check.outputs.get("checks")
        if isinstance(bearing_checks, dict) and bearing_checks.get("warnings"):
            shaft_id, _ = BEARING_WATCH_MAP[node_id]
            flags[shaft_id] = True
    return flags


def _build_dual_reaction_detail_model(
    block_id: str,
    input_data: DualPinionInput,
    result: DualPinionResult | dict[str, BlockResult],
) -> DetailModel:
    """构建轴承反力节点的简化详情。"""
    block_results = build_dual_pinion_block_results(input_data, result)
    source_block_id, reaction_port = BEARING_WATCH_MAP[block_id]
    reaction = block_results[source_block_id].outputs[reaction_port]
    is_fix = build_bearing_fix_flags(input_data)[block_id]
    tag = "FIX" if is_fix else "FLT"
    fields = [
        PopupField(
            label="Fx",
            raw_value=reaction.force_x_N,
            unit="N",
            watch_item=WatchItem(source_block_id, reaction_port, "force_x_N", f"{block_id}.Fx"),
        ),
        PopupField(
            label="Fy",
            raw_value=reaction.force_y_N,
            unit="N",
            watch_item=WatchItem(source_block_id, reaction_port, "force_y_N", f"{block_id}.Fy"),
        ),
        PopupField(
            label="Fz",
            raw_value=reaction.force_z_N,
            unit="N",
            watch_item=WatchItem(source_block_id, reaction_port, "force_z_N", f"{block_id}.Fz"),
        ),
    ]
    bearing_result = build_bearing_check_results(input_data, result).get(block_id)
    output_rows: list[DrawerOutputRow] = []
    warnings: list[str] = []
    if bearing_result is not None and "S0" in bearing_result.outputs:
        s0 = bearing_result.outputs["S0"]
        output_rows.append(DrawerOutputRow(label="S0", value_text=f"{s0:,.2f}"))
        l10h = bearing_result.outputs["L10h"]
        if l10h is None:
            speed_source = _BEARING_SPEED_MAP[block_id]
            if speed_source is None:
                l10h_text = "—（当前模型无轴转速）"
            else:
                l10h_text = "—（静态工况无寿命小时数）"
        else:
            l10h_text = f"{l10h:,.1f} h"
        output_rows.append(DrawerOutputRow(label="L10h", value_text=l10h_text))
        check_outputs = bearing_result.outputs.get("checks")
        if isinstance(check_outputs, dict):
            raw_warnings = check_outputs.get("warnings", [])
            if isinstance(raw_warnings, list):
                warnings = [str(warning) for warning in raw_warnings]
    elif bearing_result is not None:
        check_outputs = bearing_result.outputs.get("checks")
        if isinstance(check_outputs, dict):
            raw_warnings = check_outputs.get("warnings", [])
            if isinstance(raw_warnings, list):
                warnings = [str(warning) for warning in raw_warnings]
    return DetailModel(
        block_id=block_id,
        title=f"{reaction.name} · {tag}",
        is_reaction_node=True,
        key_metrics=fields,
        content=None,
        output_rows=output_rows,
        source_note=(
            f"来源: {_BEARING_DISPLAY_NAMES[block_id]} → {source_block_id}.{reaction_port}，"
            "FIX/FLT 由支承布置推导。"
        ),
        frame_note=FRAME_NOTES.get(source_block_id),
        check_warnings=warnings,
    )


def reduce_selection(
    state: TopologySelectionState,
    *,
    block_id: str,
    click_type: str,
) -> TopologySelectionState:
    """根据拓扑点击事件更新单一选中状态。"""
    if click_type == "background":
        return TopologySelectionState()
    if click_type == "click" and block_id in SELECTABLE_BLOCKS:
        if state.selected_block_id == block_id:
            return TopologySelectionState()
        return TopologySelectionState(selected_block_id=block_id)
    return state


def _build_dual_detail_content(
    block_id: str,
    input_data: DualPinionInput,
    block_results: dict[str, BlockResult],
) -> tuple[DrawerContent, list[DrawerOutputRow]]:
    """构建三栏右侧详情内容。"""
    block_static_inputs = build_dual_pinion_static_inputs(input_data)
    graph = _build_dual_pinion_graph_structure()
    current_result = block_results[block_id]
    input_info = _build_block_input_info_from_graph(block_id, graph, block_results, block_static_inputs)
    content = build_drawer_content(
        block_id=block_id,
        block_name=BLOCK_TITLES.get(block_id, block_id),
        result=current_result,
        input_info=input_info,
    )
    return content, _build_detail_output_rows(block_id, current_result)


def _build_block_input_info_from_graph(
    block_id: str,
    graph: object,
    block_results: dict[str, BlockResult],
    block_static_inputs: dict[str, dict[str, object]],
) -> dict[str, dict[str, object]]:
    """基于指定 graph 构建详情输入信息表。"""
    block = graph._blocks[block_id]
    input_info: dict[str, dict[str, object]] = {}

    for port in block.ports:
        if port.direction != "in":
            continue
        static_val = block_static_inputs.get(block_id, {}).get(port.name)
        if static_val is not None:
            _flatten_input_value(
                prefix=port.name,
                value=static_val,
                source="static",
                output=input_info,
            )
            continue
        merge_index = 0
        for conn in graph._connections:
            if conn.to_block != block_id or conn.to_port != port.name:
                continue
            upstream = block_results.get(conn.from_block)
            if upstream is None:
                continue
            value = upstream.outputs.get(conn.from_port)
            if conn.merge_as_list:
                field_prefix = f"{port.name}[{merge_index}]"
                merge_index += 1
            else:
                field_prefix = port.name
            _flatten_input_value(
                prefix=field_prefix,
                value=value,
                source=f"← {conn.from_block}.{conn.from_port}",
                output=input_info,
            )
    return input_info


def _flatten_input_value(
    *,
    prefix: str,
    value: object,
    source: str,
    output: dict[str, dict[str, object]],
) -> None:
    """把复杂值展开成可用于详情展示的键值项。"""
    if isinstance(value, BaseModel):
        for field_name in type(value).model_fields:
            _flatten_input_value(
                prefix=f"{prefix}.{field_name}",
                value=getattr(value, field_name),
                source=source,
                output=output,
            )
        return
    if isinstance(value, dict):
        for key, item in value.items():
            _flatten_input_value(prefix=f"{prefix}.{key}", value=item, source=source, output=output)
        return
    if isinstance(value, list):
        for index, item in enumerate(value):
            _flatten_input_value(prefix=f"{prefix}[{index}]", value=item, source=source, output=output)
        return
    output[prefix] = {"value": value, "source": source}


def _build_detail_output_rows(block_id: str, result: BlockResult) -> list[DrawerOutputRow]:
    """构建详情输出行，便于 NiceGUI 原生渲染 Pin 按钮。"""
    rows: list[DrawerOutputRow] = []
    for key, value in result.outputs.items():
        if isinstance(value, (int, float)):
            rows.append(
                DrawerOutputRow(
                    label=key,
                    value_text=_format_scalar(float(value)),
                    watch_item=WatchItem(block_id, key, None, f"{block_id}.{key}"),
                )
            )
            continue
        if isinstance(value, BaseModel):
            for field_name in type(value).model_fields:
                field_value = getattr(value, field_name)
                if isinstance(field_value, (int, float)):
                    rows.append(
                        DrawerOutputRow(
                            label=f"{key}.{field_name}",
                            value_text=_format_scalar(float(field_value)),
                            watch_item=WatchItem(block_id, key, field_name, f"{block_id}.{key}.{field_name}"),
                        )
                    )
    return rows


def _format_scalar(value: float) -> str:
    if math.isfinite(value):
        return f"{value:,.2f}"
    return "—"
