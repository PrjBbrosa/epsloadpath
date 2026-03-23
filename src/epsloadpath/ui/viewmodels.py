"""Stage1 工作台展示模型。"""

from dataclasses import dataclass, field

from epsloadpath.core.tracing import TraceStep
from epsloadpath.schemas.inputs import ShaftLoad, Stage1Input, SupportArrangement
from epsloadpath.schemas.outputs import (
    BearingReaction,
    HelicalPinionRackResult,
    Stage1Result,
    SupportSolveResult,
    WormGearMeshResult,
)
from epsloadpath.schemas.shaft_geometry import PointType, ShaftLayout, ShaftPoint
from epsloadpath.assemblies.stage1_graph import _build_stage1_graph_structure
from epsloadpath.core.block import BlockResult
from epsloadpath.ui.shaft_diagram import render_shaft_svg
from epsloadpath.ui.topology_interaction import BEARING_WATCH_MAP, build_stage1_block_results, build_stage1_static_inputs


@dataclass(slots=True)
class KeyValueRow:
    """键值展示行。"""

    label: str
    value_text: str


@dataclass(slots=True)
class SummaryCard:
    """顶部摘要卡片。"""

    key: str
    title: str
    value_text: str
    subtitle: str = ""


@dataclass(slots=True)
class TraceRow:
    """单步 trace 展示行。"""

    name: str
    expression: str
    value_text: str


@dataclass(slots=True)
class ModuleSection:
    """模块区块展示结构。"""

    key: str
    title: str
    input_rows: list[KeyValueRow] = field(default_factory=list)
    output_rows: list[KeyValueRow] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    trace_rows: list[TraceRow] = field(default_factory=list)


@dataclass(slots=True)
class ShaftDiagramSection:
    """轴布局示意图区块。"""

    key: str
    title: str
    svg_html: str


@dataclass(slots=True)
class BlockPortRow:
    """Block 端口展示行。"""

    name: str
    direction: str  # "IN" | "OUT"
    quantity: str
    value_text: str


@dataclass(slots=True)
class BlockDetail:
    """Block 详情展示。"""

    block_id: str
    block_name: str
    description: str
    color: str
    input_ports: list[BlockPortRow] = field(default_factory=list)
    output_ports: list[BlockPortRow] = field(default_factory=list)


@dataclass(slots=True)
class DetailSection:
    """详情折叠区块。"""

    key: str
    title: str
    rows: list[KeyValueRow] = field(default_factory=list)


@dataclass(slots=True)
class Stage1WorkbenchView:
    """Stage1 工作台完整展示模型。"""

    summary_cards: list[SummaryCard]
    topology_svg: str
    block_details: list[BlockDetail]
    shaft_diagrams: list[ShaftDiagramSection]
    modules: list[ModuleSection]
    detail_sections: list[DetailSection]


def build_stage1_workbench_view(result: Stage1Result, input_data: Stage1Input) -> Stage1WorkbenchView:
    """把 Stage1 计算结果和输入转换为 UI 可直接渲染的结构。"""
    graph = _build_stage1_graph_structure()
    graph_results = build_stage1_block_results(input_data, result)
    graph_static_inputs = build_stage1_static_inputs(input_data)

    return Stage1WorkbenchView(
        topology_svg="",
        block_details=_build_block_details(graph, graph_results, graph_static_inputs),
        summary_cards=[
            SummaryCard(
                key="worm_output_torque",
                title="蜗轮输出扭矩",
                value_text=f"{_format_number(result.worm_mesh.output_torque_Nm)} Nm",
                subtitle="worm_mesh",
            ),
            SummaryCard(
                key="rack_force",
                title="齿条轴向力",
                value_text=f"{_format_number(result.helical_mesh.rack_force_N)} N",
                subtitle="helical_mesh",
            ),
            _reaction_card("worm_left_reaction", "蜗杆左轴承", result.worm_support.left_reaction),
            _reaction_card("worm_right_reaction", "蜗杆右轴承", result.worm_support.right_reaction),
            _reaction_card("wheel_left_reaction", "蜗轮固定轴承", result.wheel_support.left_reaction),
            _reaction_card("wheel_right_reaction", "蜗轮浮动轴承", result.wheel_support.right_reaction),
        ],
        shaft_diagrams=_build_shaft_diagrams(result, input_data),
        modules=[
            _build_worm_mesh_section(result.worm_mesh),
            _build_helical_mesh_section(result.helical_mesh),
            _build_support_section("worm_support", "蜗杆轴支承", result.worm_support),
            _build_support_section("wheel_support", "蜗轮轴支承", result.wheel_support),
        ],
        detail_sections=[
            DetailSection(
                key="assembly_assumptions",
                title="总装假设",
                rows=[KeyValueRow(label=f"assumption_{index + 1}", value_text=item) for index, item in enumerate(result.assumptions)],
            ),
            DetailSection(
                key="assembly_trace",
                title="总装 trace",
                rows=[KeyValueRow(label=step.name, value_text=f"{step.expression} = {_format_number(step.value)}") for step in result.trace],
            ),
            DetailSection(
                key="worm_support_checks",
                title="蜗杆轴校核",
                rows=[KeyValueRow(label=key, value_text=_format_number(value)) for key, value in result.worm_support.checks.items()],
            ),
            DetailSection(
                key="wheel_support_checks",
                title="蜗轮轴校核",
                rows=[KeyValueRow(label=key, value_text=_format_number(value)) for key, value in result.wheel_support.checks.items()],
            ),
        ],
    )


def _build_shaft_diagrams(result: Stage1Result, input_data: Stage1Input) -> list[ShaftDiagramSection]:
    """构建蜗杆轴和蜗轮轴的布局示意图。"""
    worm_arr = input_data.worm_support.arrangement
    worm_layout = ShaftLayout(
        name="蜗杆轴",
        points=[
            ShaftPoint(
                label="左轴承" if worm_arr == SupportArrangement.LOCATING_FLOATING_LR else "左轴承",
                position_x_mm=input_data.worm_support.left_bearing.position_x_mm,
                point_type=PointType.BEARING_FIXED if worm_arr == SupportArrangement.LOCATING_FLOATING_LR else PointType.BEARING_FLOATING,
            ),
            ShaftPoint(
                label="啮合点",
                position_x_mm=result.worm_mesh.worm_load.position_x_mm,
                point_type=PointType.MESH_LOAD,
                radial_offset_mm=input_data.worm_mesh.worm_pitch_diameter_mm / 2.0,
            ),
            ShaftPoint(
                label="右轴承" if worm_arr == SupportArrangement.LOCATING_FLOATING_RL else "右轴承",
                position_x_mm=input_data.worm_support.right_bearing.position_x_mm,
                point_type=PointType.BEARING_FIXED if worm_arr == SupportArrangement.LOCATING_FLOATING_RL else PointType.BEARING_FLOATING,
            ),
        ],
    )

    wheel_arr = input_data.wheel_support.arrangement
    wheel_layout = ShaftLayout(
        name="蜗轮轴",
        points=[
            ShaftPoint(
                label="蜗轮啮合",
                position_x_mm=result.worm_mesh.wheel_load.position_x_mm,
                point_type=PointType.MESH_LOAD,
                radial_offset_mm=input_data.worm_mesh.wheel_pitch_diameter_mm / 2.0,
            ),
            ShaftPoint(
                label="固定轴承",
                position_x_mm=input_data.wheel_support.left_bearing.position_x_mm,
                point_type=PointType.BEARING_FIXED if wheel_arr == SupportArrangement.LOCATING_FLOATING_LR else PointType.BEARING_FLOATING,
            ),
            ShaftPoint(
                label="齿条啮合",
                position_x_mm=result.helical_mesh.shaft_load.position_x_mm,
                point_type=PointType.MESH_LOAD,
                radial_offset_mm=input_data.helical_mesh.pinion_pitch_diameter_mm / 2.0,
            ),
            ShaftPoint(
                label="浮动轴承",
                position_x_mm=input_data.wheel_support.right_bearing.position_x_mm,
                point_type=PointType.BEARING_FLOATING if wheel_arr == SupportArrangement.LOCATING_FLOATING_LR else PointType.BEARING_FIXED,
            ),
        ],
    )

    return [
        ShaftDiagramSection(key="worm_shaft", title="蜗杆轴布局", svg_html=render_shaft_svg(worm_layout)),
        ShaftDiagramSection(key="wheel_shaft", title="蜗轮轴布局", svg_html=render_shaft_svg(wheel_layout)),
    ]


def _build_worm_mesh_section(result: WormGearMeshResult) -> ModuleSection:
    return ModuleSection(
        key="worm_mesh",
        title="蜗杆蜗轮啮合",
        input_rows=[
            KeyValueRow(label="worm_load_position", value_text=f"{_format_number(result.worm_load.position_x_mm)} mm"),
            KeyValueRow(label="wheel_load_position", value_text=f"{_format_number(result.wheel_load.position_x_mm)} mm"),
        ],
        output_rows=[
            KeyValueRow(label="output_torque", value_text=f"{_format_number(result.output_torque_Nm)} Nm"),
            KeyValueRow(label="worm_load", value_text=_format_load(result.worm_load)),
            KeyValueRow(label="wheel_load", value_text=_format_load(result.wheel_load)),
        ],
        assumptions=result.assumptions,
        trace_rows=_build_trace_rows(result.trace),
    )


def _build_helical_mesh_section(result: HelicalPinionRackResult) -> ModuleSection:
    return ModuleSection(
        key="helical_mesh",
        title="斜齿轮齿条啮合",
        input_rows=[
            KeyValueRow(label="mesh_position", value_text=f"{_format_number(result.shaft_load.position_x_mm)} mm"),
        ],
        output_rows=[
            KeyValueRow(label="rack_force", value_text=f"{_format_number(result.rack_force_N)} N"),
            KeyValueRow(label="shaft_load", value_text=_format_load(result.shaft_load)),
        ],
        assumptions=result.assumptions,
        trace_rows=_build_trace_rows(result.trace),
    )


def _build_support_section(key: str, title: str, result: SupportSolveResult) -> ModuleSection:
    return ModuleSection(
        key=key,
        title=title,
        output_rows=[
            KeyValueRow(label="left_reaction", value_text=_format_reaction(result.left_reaction)),
            KeyValueRow(label="right_reaction", value_text=_format_reaction(result.right_reaction)),
        ],
        assumptions=result.assumptions,
        trace_rows=_build_trace_rows(result.trace),
    )


def _reaction_card(key: str, title: str, reaction: BearingReaction) -> SummaryCard:
    return SummaryCard(
        key=key,
        title=title,
        value_text=_format_reaction(reaction),
        subtitle=reaction.name,
    )


def _build_trace_rows(trace_steps: list[TraceStep]) -> list[TraceRow]:
    return [
        TraceRow(
            name=step.name,
            expression=step.expression,
            value_text=_format_number(step.value),
        )
        for step in trace_steps
    ]


def _format_load(load: ShaftLoad) -> str:
    parts = [
        f"x={_format_number(load.position_x_mm)} mm",
        f"Fx={_format_number(load.force_x_N)} N",
        f"Fy={_format_number(load.force_y_N)} N",
        f"Fz={_format_number(load.force_z_N)} N",
    ]
    if load.moment_y_Nmm != 0.0:
        parts.append(f"My={_format_number(load.moment_y_Nmm)} Nmm")
    if load.moment_z_Nmm != 0.0:
        parts.append(f"Mz={_format_number(load.moment_z_Nmm)} Nmm")
    return " | ".join(parts)


def _format_reaction(reaction: BearingReaction) -> str:
    return (
        f"Fx={_format_number(reaction.force_x_N)} N | "
        f"Fy={_format_number(reaction.force_y_N)} N | "
        f"Fz={_format_number(reaction.force_z_N)} N"
    )


def _format_number(value: float) -> str:
    return f"{value:,.2f}"


# Block 颜色映射
_BLOCK_COLORS = {
    "motor": "#c78a44",
    "worm_mesh": "#c75050",
    "helical_rack": "#6b5b95",
    "worm_shaft": "#3a6b8c",
    "wheel_shaft": "#3a6b8c",
}

_BLOCK_NAMES = {
    "motor": "电机",
    "worm_mesh": "蜗轮啮合",
    "helical_rack": "齿条啮合",
    "worm_shaft": "蜗杆轴",
    "wheel_shaft": "蜗轮轴",
}

def _build_block_details(
    graph: object,
    graph_results: dict[str, BlockResult],
    graph_static_inputs: dict[str, dict[str, object]],
) -> list[BlockDetail]:
    """从 graph 执行结果构建每个 block 的端口详情。"""
    details: list[BlockDetail] = []

    # 按拓扑顺序展示
    block_order = ["motor", "worm_mesh", "worm_shaft", "helical_rack", "wheel_shaft"]

    for block_id in block_order:
        if block_id not in graph_results:
            continue

        block = graph._blocks[block_id]
        result = graph_results[block_id]

        # 构建输入端口信息
        input_ports: list[BlockPortRow] = []
        for port in block.ports:
            if port.direction == "in":
                # 从静态输入或上游连接获取值
                static_val = graph_static_inputs.get(block_id, {}).get(port.name)
                if static_val is not None:
                    input_ports.append(BlockPortRow(
                        name=port.name,
                        direction="IN",
                        quantity=port.quantity.value,
                        value_text=_format_port_value(static_val),
                    ))
                else:
                    # 从上游连接查找值
                    for conn in graph._connections:
                        if conn.to_block == block_id and conn.to_port == port.name:
                            upstream = graph_results.get(conn.from_block)
                            if upstream:
                                val = upstream.outputs.get(conn.from_port)
                                source = f"← {conn.from_block}.{conn.from_port}"
                                input_ports.append(BlockPortRow(
                                    name=port.name,
                                    direction="IN",
                                    quantity=port.quantity.value,
                                    value_text=f"{_format_port_value(val)}  {source}",
                                ))

        # 构建输出端口信息
        output_ports: list[BlockPortRow] = []
        for port in block.ports:
            if port.direction == "out":
                val = result.outputs.get(port.name)
                # 查找下游连接
                targets = []
                for conn in graph._connections:
                    if conn.from_block == block_id and conn.from_port == port.name:
                        targets.append(f"→ {conn.to_block}.{conn.to_port}")
                target_text = "  " + ", ".join(targets) if targets else ""
                output_ports.append(BlockPortRow(
                    name=port.name,
                    direction="OUT",
                    quantity=port.quantity.value,
                    value_text=f"{_format_port_value(val)}{target_text}",
                ))

        details.append(BlockDetail(
            block_id=block_id,
            block_name=_BLOCK_NAMES.get(block_id, block_id),
            description=block.meta.description,
            color=_BLOCK_COLORS.get(block_id, "#555"),
            input_ports=input_ports,
            output_ports=output_ports,
        ))

    return details


def _format_port_value(value: object) -> str:
    """格式化端口值为可读字符串。"""
    if value is None:
        return "—"
    if isinstance(value, float):
        return _format_number(value)
    if isinstance(value, (int, bool)):
        return str(value)
    if isinstance(value, dict):
        items = [f"{k}={v}" for k, v in value.items()]
        return "{ " + ", ".join(items) + " }"
    if isinstance(value, list):
        return f"[{len(value)} items]"
    # Pydantic model (ShaftLoad, BearingReaction etc.)
    from pydantic import BaseModel as _PydanticBase
    if isinstance(value, _PydanticBase):
        parts = []
        for field_name in type(value).model_fields:
            v = getattr(value, field_name)
            if isinstance(v, float):
                parts.append(f"{field_name}={v:,.2f}")
            else:
                parts.append(f"{field_name}={v}")
        return " | ".join(parts)
    return str(value)
