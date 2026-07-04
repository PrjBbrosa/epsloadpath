"""Stage1 拓扑交互的数据适配层。"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from pydantic import BaseModel

from epsloadpath.assemblies.dual_pinion_graph import (
    _build_dual_pinion_graph_structure,
    build_dual_pinion_graph,
)
from epsloadpath.assemblies.stage1_graph import _build_stage1_graph_structure
from epsloadpath.assemblies.sweep import WatchItem
from epsloadpath.core.block import BlockResult
from epsloadpath.core.tracing import TraceStep
from epsloadpath.schemas.dual_pinion import DualPinionExtras, DualPinionInput, DualPinionResult
from epsloadpath.schemas.inputs import Stage1Input
from epsloadpath.schemas.outputs import Stage1Result
from epsloadpath.ui.detail_drawer import DrawerContent, build_drawer_content
from epsloadpath.ui.detail_metrics import key_metrics_for_block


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

POPUP_BLOCKS = {
    "motor",
    "rack",
    "brg_worm_L",
    "brg_worm_R",
    "brg_wheel_L",
    "brg_wheel_R",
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

STAGE1_DETAIL_BLOCKS = {"worm_mesh", "helical_rack", "worm_shaft", "wheel_shaft"}
DETAIL_BLOCKS = STAGE1_DETAIL_BLOCKS | {
    "input_pinion_mesh",
    "input_pinion_shaft",
    "assist_pinion_mesh",
    "rack",
}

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

POPUP_ANCHORS: dict[str, tuple[int, int]] = {
    "motor": (536, 164),
    "rack": (480, 572),
    "brg_worm_L": (596, 170),
    "brg_worm_R": (912, 170),
    "brg_wheel_L": (820, 336),
    "brg_wheel_R": (820, 496),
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


@dataclass(slots=True)
class PopupField:
    """Popup 中的单个数值字段。"""

    label: str
    raw_value: float
    unit: str
    watch_item: WatchItem | None = None


@dataclass(slots=True)
class PopupModel:
    """拓扑 popup 视图模型。"""

    block_id: str
    title: str
    anchor_left_px: int
    anchor_top_px: int
    fields: list[PopupField] = field(default_factory=list)


@dataclass(slots=True)
class DrawerOutputRow:
    """抽屉输出行。"""

    label: str
    value_text: str
    watch_item: WatchItem | None = None


@dataclass(slots=True)
class DrawerModel:
    """拓扑 drawer 视图模型。"""

    block_id: str
    title: str
    content: DrawerContent
    output_rows: list[DrawerOutputRow] = field(default_factory=list)


@dataclass(slots=True)
class DetailModel:
    """统一详情视图模型，合并关键量、抽屉内容和 Pin 接线。"""

    block_id: str
    title: str
    is_reaction_node: bool
    key_metrics: list[PopupField] = field(default_factory=list)
    content: DrawerContent | None = None
    output_rows: list[DrawerOutputRow] = field(default_factory=list)
    source_note: str | None = None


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
    popup_block_id: str | None = None
    drawer_block_id: str | None = None


def build_stage1_block_results(
    input_data: Stage1Input,
    result: Stage1Result,
    *,
    motor_speed_rpm: float = 0.0,
) -> dict[str, BlockResult]:
    """基于当前输入和结果构建 UI 需要的 block 结果快照。"""
    motor_result = BlockResult(
        outputs={
            "output_torque_Nm": input_data.worm_mesh.torque_input_Nm,
            "output_speed_rpm": motor_speed_rpm,
        },
        assumptions=["直驱模型，无损耗"],
        trace=[
            TraceStep(name="motor_torque", expression="T_motor", value=input_data.worm_mesh.torque_input_Nm),
            TraceStep(name="motor_speed", expression="n_motor", value=motor_speed_rpm),
        ],
    )

    return {
        "motor": motor_result,
        "worm_mesh": BlockResult(
            outputs={
                "output_torque_Nm": result.worm_mesh.output_torque_Nm,
                "worm_shaft_load": result.worm_mesh.worm_load,
                "wheel_shaft_load": result.worm_mesh.wheel_load,
            },
            assumptions=result.worm_mesh.assumptions,
            trace=result.worm_mesh.trace,
        ),
        "helical_rack": BlockResult(
            outputs={
                "rack_force_N": result.helical_mesh.rack_force_N,
                "shaft_load": result.helical_mesh.shaft_load,
            },
            assumptions=result.helical_mesh.assumptions,
            trace=result.helical_mesh.trace,
        ),
        "worm_shaft": BlockResult(
            outputs={
                "left_reaction": result.worm_support.left_reaction,
                "right_reaction": result.worm_support.right_reaction,
                "checks": result.worm_support.checks,
            },
            assumptions=result.worm_support.assumptions,
            trace=result.worm_support.trace,
        ),
        "wheel_shaft": BlockResult(
            outputs={
                "left_reaction": result.wheel_support.left_reaction,
                "right_reaction": result.wheel_support.right_reaction,
                "checks": result.wheel_support.checks,
            },
            assumptions=result.wheel_support.assumptions,
            trace=result.wheel_support.trace,
        ),
        "rack": BlockResult(
            outputs={"rack_force_N": result.helical_mesh.rack_force_N},
            assumptions=result.helical_mesh.assumptions,
            trace=result.helical_mesh.trace,
        ),
        "brg_worm_L": BlockResult(
            outputs={
                "force_x_N": result.worm_support.left_reaction.force_x_N,
                "force_y_N": result.worm_support.left_reaction.force_y_N,
                "force_z_N": result.worm_support.left_reaction.force_z_N,
            },
            assumptions=result.worm_support.assumptions,
            trace=result.worm_support.trace,
        ),
        "brg_worm_R": BlockResult(
            outputs={
                "force_x_N": result.worm_support.right_reaction.force_x_N,
                "force_y_N": result.worm_support.right_reaction.force_y_N,
                "force_z_N": result.worm_support.right_reaction.force_z_N,
            },
            assumptions=result.worm_support.assumptions,
            trace=result.worm_support.trace,
        ),
        "brg_wheel_L": BlockResult(
            outputs={
                "force_x_N": result.wheel_support.left_reaction.force_x_N,
                "force_y_N": result.wheel_support.left_reaction.force_y_N,
                "force_z_N": result.wheel_support.left_reaction.force_z_N,
            },
            assumptions=result.wheel_support.assumptions,
            trace=result.wheel_support.trace,
        ),
        "brg_wheel_R": BlockResult(
            outputs={
                "force_x_N": result.wheel_support.right_reaction.force_x_N,
                "force_y_N": result.wheel_support.right_reaction.force_y_N,
                "force_z_N": result.wheel_support.right_reaction.force_z_N,
            },
            assumptions=result.wheel_support.assumptions,
            trace=result.wheel_support.trace,
        ),
    }


def build_stage1_static_inputs(
    input_data: Stage1Input,
    *,
    motor_speed_rpm: float = 0.0,
) -> dict[str, dict[str, object]]:
    """构建当前工况下的静态输入快照。"""
    worm_params = input_data.worm_mesh.model_dump(mode="json")
    worm_params.pop("torque_input_Nm", None)
    helical_params = input_data.helical_mesh.model_dump(mode="json")
    helical_params.pop("torque_input_Nm", None)

    return {
        "motor": {
            "torque_Nm": input_data.worm_mesh.torque_input_Nm,
            "speed_rpm": motor_speed_rpm,
        },
        "worm_mesh": {"params": worm_params},
        "helical_rack": {"params": helical_params},
        "worm_shaft": {"support_config": input_data.worm_support},
        "wheel_shaft": {"support_config": input_data.wheel_support},
    }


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


def build_popup_model(
    block_id: str,
    input_data: Stage1Input,
    result: Stage1Result,
    *,
    motor_speed_rpm: float = 0.0,
) -> PopupModel | None:
    """基于当前工况构建 popup 数据模型。"""
    if block_id not in POPUP_BLOCKS:
        return None

    anchor_left_px, anchor_top_px = POPUP_ANCHORS[block_id]
    if block_id == "motor":
        return PopupModel(
            block_id=block_id,
            title="Motor",
            anchor_left_px=anchor_left_px,
            anchor_top_px=anchor_top_px,
            fields=[
                PopupField(
                    label="T",
                    raw_value=input_data.worm_mesh.torque_input_Nm,
                    unit="Nm",
                    watch_item=WatchItem("motor", "output_torque_Nm", None, "motor.T"),
                ),
                PopupField(
                    label="n",
                    raw_value=motor_speed_rpm,
                    unit="rpm",
                    watch_item=WatchItem("motor", "output_speed_rpm", None, "motor.n"),
                ),
            ],
        )

    if block_id == "rack":
        return PopupModel(
            block_id=block_id,
            title="Rack · 齿条",
            anchor_left_px=anchor_left_px,
            anchor_top_px=anchor_top_px,
            fields=[
                PopupField(
                    label="F",
                    raw_value=result.helical_mesh.rack_force_N,
                    unit="N",
                    watch_item=WatchItem("rack", "rack_force_N", None, "rack.F"),
                ),
            ],
        )

    bearing_map = {
        "brg_worm_L": (result.worm_support.left_reaction, "FIX"),
        "brg_worm_R": (result.worm_support.right_reaction, "FLT"),
        "brg_wheel_L": (result.wheel_support.left_reaction, "FIX"),
        "brg_wheel_R": (result.wheel_support.right_reaction, "FLT"),
    }
    reaction, tag = bearing_map[block_id]
    return PopupModel(
        block_id=block_id,
        title=f"{reaction.name} · {tag}",
        anchor_left_px=anchor_left_px,
        anchor_top_px=anchor_top_px,
        fields=[
            PopupField(
                label="Fx",
                raw_value=reaction.force_x_N,
                unit="N",
                watch_item=WatchItem(block_id, "force_x_N", None, f"{block_id}.Fx"),
            ),
            PopupField(
                label="Fy",
                raw_value=reaction.force_y_N,
                unit="N",
                watch_item=WatchItem(block_id, "force_y_N", None, f"{block_id}.Fy"),
            ),
            PopupField(
                label="Fz",
                raw_value=reaction.force_z_N,
                unit="N",
                watch_item=WatchItem(block_id, "force_z_N", None, f"{block_id}.Fz"),
            ),
        ],
    )


def build_dual_popup_model(
    block_id: str,
    input_data: DualPinionInput,
    result: DualPinionResult | dict[str, BlockResult],
) -> PopupModel | None:
    """基于双小齿轮 graph 结果构建 popup 数据模型。"""
    del input_data
    if block_id not in POPUP_BLOCKS:
        return None

    block_results = (
        result
        if isinstance(result, dict)
        else {item: getattr(result, item) for item in DUAL_BLOCK_IDS}
    )
    anchor_left_px, anchor_top_px = POPUP_ANCHORS[block_id]
    if block_id == "motor":
        motor = block_results["motor"].outputs
        return PopupModel(
            block_id=block_id,
            title="Motor",
            anchor_left_px=anchor_left_px,
            anchor_top_px=anchor_top_px,
            fields=[
                PopupField(
                    label="T",
                    raw_value=motor["output_torque_Nm"],
                    unit="Nm",
                    watch_item=WatchItem("motor", "output_torque_Nm", None, "motor.T"),
                ),
                PopupField(
                    label="n",
                    raw_value=motor["output_speed_rpm"],
                    unit="rpm",
                    watch_item=WatchItem("motor", "output_speed_rpm", None, "motor.n"),
                ),
            ],
        )

    if block_id == "rack":
        rack = block_results["rack"].outputs
        return PopupModel(
            block_id=block_id,
            title="Rack · 齿条",
            anchor_left_px=anchor_left_px,
            anchor_top_px=anchor_top_px,
            fields=[
                PopupField(
                    label="Fnet",
                    raw_value=rack["net_travel_force_N"],
                    unit="N",
                    watch_item=WatchItem("rack", "net_travel_force_N", None, "rack.Fnet"),
                ),
            ],
        )

    bearing_map = {
        "brg_worm_L": (block_results["worm_shaft"].outputs["left_reaction"], "FIX"),
        "brg_worm_R": (block_results["worm_shaft"].outputs["right_reaction"], "FLT"),
        "brg_wheel_L": (block_results["wheel_shaft"].outputs["left_reaction"], "FIX"),
        "brg_wheel_R": (block_results["wheel_shaft"].outputs["right_reaction"], "FLT"),
    }
    reaction, tag = bearing_map[block_id]
    return PopupModel(
        block_id=block_id,
        title=f"{reaction.name} · {tag}",
        anchor_left_px=anchor_left_px,
        anchor_top_px=anchor_top_px,
        fields=[
            PopupField(
                label="Fx",
                raw_value=reaction.force_x_N,
                unit="N",
                watch_item=WatchItem(block_id, "force_x_N", None, f"{block_id}.Fx"),
            ),
            PopupField(
                label="Fy",
                raw_value=reaction.force_y_N,
                unit="N",
                watch_item=WatchItem(block_id, "force_y_N", None, f"{block_id}.Fy"),
            ),
            PopupField(
                label="Fz",
                raw_value=reaction.force_z_N,
                unit="N",
                watch_item=WatchItem(block_id, "force_z_N", None, f"{block_id}.Fz"),
            ),
        ],
    )


def build_drawer_model(
    block_id: str,
    input_data: Stage1Input,
    result: Stage1Result,
    *,
    motor_speed_rpm: float = 0.0,
) -> DrawerModel | None:
    """基于当前工况构建 drawer 数据模型。"""
    if block_id not in STAGE1_DETAIL_BLOCKS:
        return None

    block_results = build_stage1_block_results(input_data, result, motor_speed_rpm=motor_speed_rpm)
    block_static_inputs = build_stage1_static_inputs(input_data, motor_speed_rpm=motor_speed_rpm)
    current_result = block_results[block_id]
    input_info = _build_block_input_info(block_id, block_results, block_static_inputs)
    content = build_drawer_content(
        block_id=block_id,
        block_name=BLOCK_TITLES.get(block_id, block_id),
        result=current_result,
        input_info=input_info,
    )
    return DrawerModel(
        block_id=block_id,
        title=BLOCK_TITLES.get(block_id, block_id),
        content=content,
        output_rows=_build_drawer_output_rows(block_id, current_result),
    )


def build_dual_drawer_model(
    block_id: str,
    input_data: DualPinionInput,
    result: DualPinionResult | dict[str, BlockResult],
) -> DrawerModel | None:
    """基于双小齿轮 graph 结果构建 drawer 数据模型。"""
    if block_id not in COMPUTE_BLOCKS or block_id not in DUAL_BLOCK_IDS:
        return None

    block_results = build_dual_pinion_block_results(input_data, result)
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
    return DrawerModel(
        block_id=block_id,
        title=BLOCK_TITLES.get(block_id, block_id),
        content=content,
        output_rows=_build_drawer_output_rows(block_id, current_result),
    )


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
    drawer = build_dual_drawer_model(block_id, input_data, result)
    return DetailModel(
        block_id=block_id,
        title=BLOCK_TITLES.get(block_id, block_id),
        is_reaction_node=False,
        key_metrics=key_metrics,
        content=drawer.content if drawer is not None else None,
        output_rows=drawer.output_rows if drawer is not None else [],
    )


def build_bearing_fix_flags(input_data: DualPinionInput) -> dict[str, bool]:
    """按支承布置推导各轴承节点是否为 FIX。"""
    flags: dict[str, bool] = {}
    for block_id, (support_name, is_left) in _REACTION_NODE_SUPPORT.items():
        support = getattr(input_data, support_name)
        flags[block_id] = support.arrangement.locating_is_left if is_left else not support.arrangement.locating_is_left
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
    return DetailModel(
        block_id=block_id,
        title=f"{reaction.name} · {tag}",
        is_reaction_node=True,
        key_metrics=fields,
        content=None,
        output_rows=[],
        source_note=f"来源: {source_block_id}.{reaction_port}，FIX/FLT 由支承布置推导。",
    )


def reduce_topology_event(
    state: TopologySelectionState,
    *,
    block_id: str,
    click_type: str,
) -> TopologySelectionState:
    """根据桥接事件更新当前选中状态。"""
    if click_type == "background":
        return TopologySelectionState()
    if click_type == "click" and block_id in POPUP_BLOCKS:
        if state.popup_block_id == block_id:
            return TopologySelectionState()
        return TopologySelectionState(popup_block_id=block_id)
    if click_type == "dblclick" and block_id in DETAIL_BLOCKS:
        if state.drawer_block_id == block_id:
            return TopologySelectionState()
        return TopologySelectionState(drawer_block_id=block_id)
    return state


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


def _build_block_input_info(
    block_id: str,
    block_results: dict[str, BlockResult],
    block_static_inputs: dict[str, dict[str, object]],
) -> dict[str, dict[str, object]]:
    """构建 drawer 用的输入信息表。"""
    graph = _build_stage1_graph_structure()
    return _build_block_input_info_from_graph(block_id, graph, block_results, block_static_inputs)


def _build_block_input_info_from_graph(
    block_id: str,
    graph: object,
    block_results: dict[str, BlockResult],
    block_static_inputs: dict[str, dict[str, object]],
) -> dict[str, dict[str, object]]:
    """基于指定 graph 构建 drawer 用的输入信息表。"""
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
        for conn_index, conn in enumerate(graph._connections):
            if conn.to_block != block_id or conn.to_port != port.name:
                continue
            upstream = block_results.get(conn.from_block)
            if upstream is None:
                continue
            value = upstream.outputs.get(conn.from_port)
            field_prefix = port.name if not conn.merge_as_list else f"{port.name}[{conn_index}]"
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
    """把复杂值展开成可用于 drawer 的键值项。"""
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


def _build_drawer_output_rows(block_id: str, result: BlockResult) -> list[DrawerOutputRow]:
    """构建 drawer 输出行，便于 NiceGUI 原生渲染 Pin 按钮。"""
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
