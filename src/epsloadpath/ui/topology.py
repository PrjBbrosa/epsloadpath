"""交互式双小齿轮 EPS 拓扑图 HTML 生成模块。

基于 Porsche Engineering 风格，生成 Stage1 工作台使用的固定布局 HTML。
当前视图在 UI 语义层表达双小齿轮 EPS：

- 左侧: 输入小齿轮路径
- 右侧: 电机助力路径
- 底部: 齿条、拉杆、预紧衬套

拓扑交互层使用 dual_pinion_graph 的真实 block id。
"""

from __future__ import annotations

from dataclasses import dataclass
from html import escape
from math import isfinite
from typing import Any

from epsloadpath.ui.topology_model import TopologyScene, anchor, NodeSpec, get_dual_pinion_scene

# ---------------------------------------------------------------------------
# 布局常量
# ---------------------------------------------------------------------------
_WIDTH = 960
_HEIGHT = 800

# ---------------------------------------------------------------------------
# Porsche Engineering 风格颜色
# ---------------------------------------------------------------------------
_BG = "#f2f0ed"
_CARD_BG = "#ffffff"
_BORDER = "#d0ccc6"
_ACCENT = "#cc0000"
_TEXT_PRIMARY = "#000"
_TEXT_SECONDARY = "#888"
_TEXT_TERTIARY = "#aaa"
_BRG_FIX = "#cc0000"
_BRG_FLT = "#999"
_ZONE_LABEL = "#b8b4ad"


@dataclass(frozen=True, slots=True)
class TopologyRect:
    """拓扑节点在固定工程画布中的矩形边界。"""

    x: int
    y: int
    width: int
    height: int

    @property
    def top(self) -> int:
        return self.y

    @property
    def bottom(self) -> int:
        return self.y + self.height

    @property
    def right(self) -> int:
        return self.x + self.width


def format_value(v: float) -> str:
    """格式化拓扑与报告中的数值：与右栏一致使用千分位，|v|≥100 保留 1 位小数，其余 2 位。

    这是公开别名，供 case_store、纯 SVG 导出等跨模块复用；
    模块内部继续沿用私有名 ``_format_value``，无需改动大量既有引用。
    """
    if abs(v) >= 100:
        return f"{v:,.1f}"
    return f"{v:,.2f}"


# 模块内部保留私有名，指向同一实现，避免大面积替换内部调用点。
_format_value = format_value


def _rects_overlap(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> bool:
    """判断两个世界坐标矩形是否有面积重叠。"""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return not (ax + aw <= bx or bx + bw <= ax or ay + ah <= by or by + bh <= ay)


def _probe_group_origin(
    scene: TopologyScene,
    node: NodeSpec,
    width: int,
    height: int,
    placed: tuple[tuple[int, int, int, int], ...] = (),
) -> tuple[int, int]:
    """为一组探针选择不遮挡其他节点、也不与已放置探针组重叠的近邻世界坐标。

    ``placed`` 传入本次已放置的其它探针组矩形，避免相邻块的探针互相压盖。
    """
    gap = 6
    above = (int(node.x + node.width - width), int(node.y - height - gap))
    below = (int(node.x + node.width - width), int(node.y + node.height + gap))
    right = (int(node.x + node.width + gap), int(node.y))
    left = (int(node.x - width - gap), int(node.y))
    candidates = (right, left, above, below) if node.vertical else (above, below, right, left)
    occupied = [
        (int(other.x), int(other.y), int(other.width), int(other.height))
        for other in scene.nodes
        if other.id != node.id
    ]
    occupied.extend(placed)
    for x, y in candidates:
        rect = (x, y, width, height)
        if x < 0 or y < 0 or x + width > scene.world_width or y + height > scene.world_height:
            continue
        if not any(_rects_overlap(rect, other) for other in occupied):
            return x, y
    return (
        max(0, int(min(node.x + node.width - width, scene.world_width - width))),
        max(0, int(node.y)),
    )


def build_probe_labels_html(watch_state: Any) -> str:
    """生成贴附在节点旁的只读 Watch 探针，供视口矩阵一起变换。"""
    if not watch_state.items:
        return ""
    scene = get_dual_pinion_scene()
    nodes = {node.block_id: node for node in scene.nodes if node.block_id}
    grouped: dict[str, list[Any]] = {}
    for item in sorted(watch_state.items, key=lambda watch: watch.label):
        grouped.setdefault(item.block_id, []).append(item)

    parts: list[str] = []
    placed: list[tuple[int, int, int, int]] = []
    for block_id, items in grouped.items():
        node = nodes.get(block_id)
        if node is None:
            continue
        rows: list[tuple[Any, str]] = []
        for item in items:
            value = watch_state.current_values.get(item.label)
            text = _format_value(float(value)) if isinstance(value, (int, float)) and isfinite(float(value)) else "—"
            rows.append((item, text))
        group_width = min(220, max(96, max(len(item.label + text) * 6 + 14 for item, text in rows)))
        group_height = len(rows) * 20
        x, y = _probe_group_origin(scene, node, group_width, group_height, tuple(placed))
        placed.append((x, y, group_width, group_height))
        safe_block_id = escape(block_id, quote=True)
        parts.append(
            f'<div data-probe-group="{safe_block_id}" '
            f'style="position:absolute;left:{x}px;top:{y}px;width:{group_width}px;height:{group_height}px;'
            'pointer-events:none;">'
        )
        for index, (item, text) in enumerate(rows):
            parts.append(
                f'<div data-probe="1" data-probe-block="{safe_block_id}" '
                f'style="position:absolute;left:0;top:{index * 20}px;width:{group_width}px;'
                f'background:{_CARD_BG};border:1px solid {_BORDER};padding:1px 5px;box-sizing:border-box;'
                'font-size:9px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">'
                f'<span style="color:{_TEXT_SECONDARY};">{escape(item.label)}</span> '
                f'<span style="font-family:monospace;color:{_ACCENT};">{text}</span></div>'
            )
        parts.append("</div>")
    return "".join(parts)


def _split_metric_unit(key: str) -> tuple[str, str]:
    """把 `metric_unit` 形式的 key 拆成显示标签和单位。"""
    if "_" not in key:
        return key.upper(), ""
    metric, unit = key.rsplit("_", 1)
    return metric.upper(), unit


def _render_card(
    node_id: str,
    label_cn: str,
    label_en: str,
    x: int,
    y: int,
    w: int,
    h: int,
    *,
    block_id: str | None = None,
    values: dict[str, float | str] | None = None,
    vertical: bool = False,
    selected: bool = False,
    linked: bool = False,
    warning: bool = False,
) -> str:
    """生成拓扑矩形卡片。

    所有可见节点都输出 `data-node`。
    只有真实交互节点才输出 `data-block`，供 JS 绑定点击事件。
    纯示意节点输出 `data-static="1"`，视觉上降饱和（虚线边框、浅底）。
    """
    attrs = [f'data-node="{node_id}"']
    if block_id is not None:
        attrs.append(f'data-block="{block_id}"')
        if selected:
            attrs.append('data-selected="1"')
        if linked:
            attrs.append('data-linked="1"')
    else:
        attrs.append('data-static="1"')

    cursor = "pointer" if block_id is not None else "default"
    border_style = "solid" if block_id is not None else "dashed"
    card_bg = _CARD_BG if block_id is not None else "#f7f5f2"

    parts: list[str] = [
        f'<div {" ".join(attrs)} '
        f'style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;'
        f"background:{card_bg};border:1px {border_style} {_BORDER};border-radius:0;"
        f"box-shadow:0 1px 2px rgba(0,0,0,0.04);cursor:{cursor};"
        f'display:flex;flex-direction:column;align-items:stretch;justify-content:space-between;'
        f'box-sizing:border-box;'
        f'overflow:hidden;">'
    ]

    if vertical:
        parts.append(
            f'<div class="topo-card-title-band" style="flex:1;display:flex;'
            f'align-items:center;justify-content:center;min-height:0;padding:10px 0 8px;">'
            f'<div style="font-size:14px;font-weight:700;color:{_TEXT_PRIMARY};'
            f'font-family:PingFang SC,Microsoft YaHei,sans-serif;'
            f'writing-mode:vertical-rl;text-orientation:mixed;line-height:1.05;">{label_cn}</div>'
            f"</div>"
        )
    else:
        parts.append(
            f'<div class="topo-card-title-band" style="flex:1;display:flex;'
            f'flex-direction:column;align-items:center;justify-content:center;'
            f'min-height:0;padding:8px 10px 4px;">'
            f'<div style="font-size:14px;font-weight:700;color:{_TEXT_PRIMARY};'
            f'font-family:PingFang SC,Microsoft YaHei,sans-serif;text-align:center;">{label_cn}</div>'
            f'<div class="topo-card-subtitle-band" style="min-height:12px;font-size:10px;'
            f'font-weight:400;color:{_TEXT_SECONDARY};text-transform:uppercase;'
            f'letter-spacing:1.2px;text-align:center;">{label_en}</div>'
            f"</div>"
        )

    if values:
        metric_class = (
            "topo-vertical-metric-band topo-metric-band"
            if vertical
            else "topo-metric-band"
        )
        min_height = 48 if vertical else 42
        parts.append(
            f'<div class="{metric_class}" style="min-height:{min_height}px;'
            f'background:rgba(242,240,237,0.95);display:flex;'
            f'flex-direction:column;align-items:center;justify-content:center;'
            f'gap:1px;margin-top:8px;padding:3px 6px;'
            f'box-sizing:border-box;text-align:center;">'
        )
        for key, val in values.items():
            metric_label, unit = _split_metric_unit(key)
            parts.append(
                f'<div style="text-align:center;min-width:48px;">'
                f'<div style="font-size:8px;letter-spacing:1px;color:{_TEXT_TERTIARY};'
                f'font-weight:600;text-transform:uppercase;">{metric_label}</div>'
                f'<span style="font-family:monospace;font-size:13px;color:{_ACCENT};'
                f'font-weight:600;">{val if isinstance(val, str) else _format_value(val)}</span>'
                f'<span style="font-size:9px;color:{_TEXT_TERTIARY};margin-left:2px;">'
                f"{unit}</span></div>"
            )
        parts.append("</div>")

    if warning:
        parts.append(
            '<div data-warning="1" style="position:absolute;top:4px;right:4px;width:15px;height:15px;'
            'border-radius:50%;background:#d4a843;color:#fff;font-size:10px;font-weight:700;'
            'display:flex;align-items:center;justify-content:center;">!</div>'
        )
    parts.append("</div>")
    return "\n".join(parts)


def _render_bearing(
    node_id: str,
    label: str,
    x: int,
    y: int,
    *,
    fix: bool,
    block_id: str | None = None,
    selected: bool = False,
    linked: bool = False,
) -> str:
    """生成轴承小圈符号。

    FIX/FLT 通过颜色和标签区分，保持旧版拓扑的工程图风格。
    """
    attrs = [f'data-node="{node_id}"']
    if block_id is not None:
        attrs.append(f'data-block="{block_id}"')
        if selected:
            attrs.append('data-selected="1"')
        if linked:
            attrs.append('data-linked="1"')
    cursor = "pointer" if block_id is not None else "default"
    border_color = _BRG_FIX if fix else _BRG_FLT
    tag = "FIX" if fix else "FLT"
    return (
        f'<div {" ".join(attrs)} '
        f'style="position:absolute;left:{x}px;top:{y}px;width:48px;height:48px;'
        f'cursor:{cursor};display:flex;align-items:center;justify-content:center;">'
        f'<div style="width:24px;height:24px;border-radius:50%;'
        f'border:1.5px solid {border_color};display:flex;align-items:center;justify-content:center;">'
        f'<div style="width:9px;height:9px;border-radius:50%;border:1.5px solid {border_color};"></div>'
        f"</div>"
        f'<div style="position:absolute;top:-15px;left:50%;transform:translateX(-50%);'
        f'font-size:8px;color:{_TEXT_TERTIARY};font-weight:400;letter-spacing:1px;">{label}</div>'
        f'<div style="position:absolute;bottom:-15px;left:50%;transform:translateX(-50%);'
        f'font-size:8px;color:{border_color};font-weight:700;letter-spacing:1px;">{tag}</div>'
        f"</div>"
    )


def _render_mesh(
    node_id: str,
    label: str,
    x: int,
    y: int,
    w: int,
    *,
    block_id: str | None = None,
    selected: bool = False,
    linked: bool = False,
    warning: bool = False,
) -> str:
    """生成独立的啮合组件。"""
    attrs = [f'data-node="{node_id}"']
    if block_id is not None:
        attrs.append(f'data-block="{block_id}"')
        if selected:
            attrs.append('data-selected="1"')
        if linked:
            attrs.append('data-linked="1"')
    cursor = "pointer" if block_id is not None else "default"
    badge = (
        '<div data-warning="1" style="position:absolute;top:-7px;right:-4px;width:15px;height:15px;'
        'border-radius:50%;background:#d4a843;color:#fff;font-size:10px;font-weight:700;'
        'display:flex;align-items:center;justify-content:center;">!</div>'
        if warning
        else ""
    )
    return (
        f'<div {" ".join(attrs)} '
        f'style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:34px;'
        f'cursor:{cursor};display:flex;flex-direction:column;'
        f'align-items:center;justify-content:center;">'
        f'<div style="width:100%;height:0;border-top:1px solid {_ACCENT};"></div>'
        f'<div style="font-size:11px;font-weight:700;color:{_ACCENT};'
        f'letter-spacing:1.5px;margin:3px 0;text-align:center;">{label}</div>'
        f'<div style="width:100%;height:0;border-top:1px solid {_ACCENT};"></div>'
        f"{badge}"
        f"</div>"
    )


def get_topology_layout_rects() -> dict[str, TopologyRect]:
    """返回关键拓扑节点的固定布局边界，由场景模型推导。"""
    nodes: dict[str, NodeSpec] = {
        node.id: node for node in get_dual_pinion_scene().nodes
    }

    def rect(node_id: str) -> TopologyRect:
        node = nodes[node_id]
        return TopologyRect(
            int(node.x), int(node.y), int(node.width), int(node.height)
        )

    return {
        "driver_input": rect("driver_input"),
        "input_pinion_shaft": rect("input_pinion_shaft"),
        "input_rack_mesh": rect("input_rack_mesh"),
        "worm_shaft": rect("worm_shaft"),
        "worm_mesh": rect("worm_mesh"),
        "wheel_shaft": rect("wheel_shaft"),
        "assist_pinion_mesh": rect("assist_pinion_mesh"),
        "rack": rect("rack"),
    }


def _fmt_coord(value: float) -> str:
    """整值坐标使用整数串，保持批次1的渲染文本。"""
    return str(int(value)) if float(value).is_integer() else str(value)


def _render_connections() -> str:
    """由 scene 边与端口锚点生成 SVG 连线覆盖层。"""
    scene = get_dual_pinion_scene()
    lines: list[str] = []
    for edge in scene.edges:
        x1, y1 = anchor(scene, edge.source)
        x2, y2 = anchor(scene, edge.target)
        coordinates = (
            f'data-edge-id="{edge.id}" x1="{_fmt_coord(x1)}" y1="{_fmt_coord(y1)}" '
            f'x2="{_fmt_coord(x2)}" y2="{_fmt_coord(y2)}"'
        )
        if edge.kind == "load":
            lines.append(
                f'<line {coordinates} stroke="{_ACCENT}" stroke-width="1.5" '
                f'stroke-dasharray="5,4" opacity="0.85" marker-end="url(#load-arrow)"/>'
            )
        else:
            lines.append(
                f'<line {coordinates} stroke="{_BORDER}" stroke-width="1.2"/>'
            )
    marker = (
        '<defs><marker id="load-arrow" markerWidth="7" markerHeight="7" '
        'refX="6" refY="3.5" orient="auto" markerUnits="userSpaceOnUse">'
        f'<path d="M0,0 L7,3.5 L0,7 z" fill="{_ACCENT}"/></marker></defs>'
    )
    return (
        f'<svg style="position:absolute;left:0;top:0;width:{_WIDTH}px;height:{_HEIGHT}px;'
        f'pointer-events:none;" xmlns="http://www.w3.org/2000/svg">'
        + marker
        + "\n".join(lines)
        + "</svg>"
    )


def _render_zone_labels() -> str:
    """生成左右路径分区标签。"""
    return (
        # 左侧区域标签（随输入路径下移）
        f'<div style="position:absolute;left:28px;top:140px;font-size:9px;font-weight:600;'
        f'letter-spacing:2px;color:{_ZONE_LABEL};text-transform:uppercase;">'
        f'Driver Input</div>'
        # 右侧区域标签
        f'<div style="position:absolute;left:400px;top:145px;font-size:9px;font-weight:600;'
        f'letter-spacing:2px;color:{_ZONE_LABEL};text-transform:uppercase;">'
        f'Motor Assist</div>'
        # 底部区域标签
        f'<div style="position:absolute;left:420px;top:562px;font-size:9px;font-weight:600;'
        f'letter-spacing:2px;color:{_ZONE_LABEL};text-transform:uppercase;">'
        f'Output</div>'
    )


def _render_legend() -> str:
    """生成画布右上角的连线/符号图例。

    位置约束：right:16/top:16，宽约 460px，避开蜗杆轴（y≥156）与 BRG·R（x870,y176）。
    """
    item = "display:flex;align-items:center;gap:5px;"
    label = f"font-size:9px;color:{_TEXT_SECONDARY};letter-spacing:0.5px;white-space:nowrap;"
    return (
        '<div data-node="canvas_legend" style="position:absolute;right:16px;top:16px;'
        f'display:flex;gap:14px;align-items:center;background:rgba(255,255,255,0.85);'
        f'border:1px solid {_BORDER};padding:5px 10px;">'
        f'<div style="{item}">'
        f'<svg width="26" height="8"><line x1="0" y1="4" x2="19" y2="4" stroke="{_ACCENT}" '
        'stroke-width="1.5" stroke-dasharray="5,4"/>'
        f'<path d="M19,0.5 L26,4 L19,7.5 z" fill="{_ACCENT}"/></svg>'
        f'<span style="{label}">载荷传递</span></div>'
        f'<div style="{item}">'
        f'<svg width="26" height="8"><line x1="0" y1="4" x2="26" y2="4" stroke="{_BORDER}" stroke-width="1.5"/></svg>'
        f'<span style="{label}">支承/装配</span></div>'
        f'<div style="{item}">'
        f'<span style="width:10px;height:10px;border-radius:50%;border:1.5px solid {_BRG_FIX};display:inline-block;"></span>'
        f'<span style="{label}">FIX 定位端</span></div>'
        f'<div style="{item}">'
        f'<span style="width:10px;height:10px;border-radius:50%;border:1.5px solid {_BRG_FLT};display:inline-block;"></span>'
        f'<span style="{label}">FLT 浮动端</span></div>'
        f'<div style="{item}">'
        '<span style="width:12px;height:12px;border-radius:50%;background:#d4a843;color:#fff;'
        'font-size:9px;font-weight:700;display:inline-flex;align-items:center;justify-content:center;">!</span>'
        f'<span style="{label}">校核警告</span></div>'
        "</div>"
    )


def _render_axis_indicators() -> str:
    """渲染三根轴的局部系 x（轴向）指示，方向随轴的布局取向变化。

    竖直轴的指示优先放在轴右侧；若右侧标注盒与任一节点矩形相交
    （如助力小齿轮轴右侧紧邻 BRG·L/R 轴承带），则改放到轴左侧，
    保证轴向文字与所有节点矩形不相交。
    """
    scene = get_dual_pinion_scene()
    nodes = {node.id: node for node in scene.nodes}
    node_rects = [
        (int(n.x), int(n.y), int(n.width), int(n.height)) for n in scene.nodes
    ]
    axis_len = 26
    label_w = 42  # "x 轴向" 8px 字号的保守宽度估计
    label_h = 14
    groups: list[str] = []
    for shaft_id in ("input_pinion_shaft", "worm_shaft", "wheel_shaft"):
        node = nodes[shaft_id]
        self_rect = (int(node.x), int(node.y), int(node.width), int(node.height))
        others = [rect for rect in node_rects if rect != self_rect]
        if node.vertical:
            y = int(node.y + 12)
            right_line_x = int(node.x + node.width + 8)
            # 右侧标注盒：从轴右缘出发，覆盖箭头与文字
            right_box = (
                int(node.x + node.width),
                y - 2,
                (right_line_x - int(node.x + node.width)) + 4 + label_w,
                axis_len + label_h,
            )
            if not any(_rects_overlap(right_box, rect) for rect in others):
                line = (
                    f'<line x1="{_fmt_coord(right_line_x)}" y1="{_fmt_coord(y)}" '
                    f'x2="{_fmt_coord(right_line_x)}" y2="{_fmt_coord(y + axis_len)}" stroke="#888" '
                    'stroke-width="1" marker-end="url(#axis-arrow)"/>'
                )
                label = (
                    f'<text x="{_fmt_coord(right_line_x + 4)}" y="{_fmt_coord(y + 18)}" '
                    'font-size="8" fill="#888">x 轴向</text>'
                )
            else:
                left_line_x = int(node.x - 8)
                line = (
                    f'<line x1="{_fmt_coord(left_line_x)}" y1="{_fmt_coord(y)}" '
                    f'x2="{_fmt_coord(left_line_x)}" y2="{_fmt_coord(y + axis_len)}" stroke="#888" '
                    'stroke-width="1" marker-end="url(#axis-arrow)"/>'
                )
                label = (
                    f'<text x="{_fmt_coord(left_line_x - 4)}" y="{_fmt_coord(y + 18)}" '
                    'font-size="8" fill="#888" text-anchor="end">x 轴向</text>'
                )
        else:
            x, y = node.x + 12, node.y - 10
            line = (
                f'<line x1="{_fmt_coord(x)}" y1="{_fmt_coord(y)}" '
                f'x2="{_fmt_coord(x + 26)}" y2="{_fmt_coord(y)}" stroke="#888" '
                'stroke-width="1" marker-end="url(#axis-arrow)"/>'
            )
            label = (
                f'<text x="{_fmt_coord(x)}" y="{_fmt_coord(y - 4)}" '
                'font-size="8" fill="#888">x 轴向</text>'
            )
        groups.append(f'<g data-axis-for="{shaft_id}">{line}{label}</g>')
    return (
        f'<svg data-frame-axis="1" style="position:absolute;left:0;top:0;width:{_WIDTH}px;'
        f'height:{_HEIGHT}px;pointer-events:none;overflow:visible;">'
        '<defs><marker id="axis-arrow" markerWidth="6" markerHeight="6" refX="5" refY="3" '
        'orient="auto" markerUnits="userSpaceOnUse">'
        '<path d="M0,0 L6,3 L0,6 z" fill="#888"/></marker></defs>'
        + "".join(groups)
        + "</svg>"
    )


def get_topology_bind_js(bridge_element_id: int) -> str:
    """返回绑定拓扑图事件的 JS 代码（不含 <script> 标签）。"""
    return f"""
(function() {{
  var container = document.querySelector('.topology-container');
	if (!container) {{ console.warn('topology-container not found'); return; }}
	var bridge = getHtmlElement({bridge_element_id});
	if (!bridge) {{ console.warn('topology bridge not found'); return; }}
	function emitBlockEvent(detail) {{
	    bridge.dispatchEvent(new CustomEvent('block_event', {{
	      detail: detail,
      bubbles: true
    }}));
  }}
  if (!container._topoBackgroundBound) {{
    container._topoBackgroundBound = true;
    container.addEventListener('click', function(e) {{
      if (e.target.closest('[data-block], [data-node], .topology-popup')) return;
      emitBlockEvent({{blockId: '', clickType: 'background'}});
    }});
  }}
  var blocks = container.querySelectorAll('[data-block]');
  blocks.forEach(function(el) {{
    if (el._topoBound) return;
    el._topoBound = true;
    el.style.cursor = 'pointer';
    var clickTimer = null;
    el.addEventListener('click', function(e) {{
      e.stopPropagation();
      if (clickTimer !== null) window.clearTimeout(clickTimer);
      clickTimer = window.setTimeout(function() {{
        clickTimer = null;
        emitBlockEvent({{blockId: el.getAttribute('data-block'), clickType: 'click'}});
      }}, 220);
    }});
    el.addEventListener('dblclick', function(e) {{
      e.stopPropagation();
      e.preventDefault();
      if (clickTimer !== null) {{
        window.clearTimeout(clickTimer);
        clickTimer = null;
      }}
      emitBlockEvent({{blockId: el.getAttribute('data-block'), clickType: 'dblclick'}});
    }});
  }});
}})();
"""


def render_topology_html(
    block_values: dict[str, dict[str, Any]],
    *,
    selected_block_id: str | None = None,
    linked_block_ids: tuple[str, ...] = (),
    bearing_fix_flags: dict[str, bool] | None = None,
    warning_flags: dict[str, bool] | None = None,
) -> str:
    """生成双小齿轮 EPS 风格的拓扑图 HTML。"""
    linked_ids = set(linked_block_ids)
    flags = warning_flags or {}
    nodes: dict[str, NodeSpec] = {
        node.id: node for node in get_dual_pinion_scene().nodes
    }
    fix_flags = bearing_fix_flags or {
        "input_brg_upper": True,
        "input_brg_lower": False,
        "brg_worm_L": True,
        "brg_worm_R": False,
        "brg_wheel_L": True,
        "brg_wheel_R": False,
    }

    def is_selected(block_id: str | None) -> bool:
        return block_id is not None and block_id == selected_block_id

    def is_linked(block_id: str | None) -> bool:
        return block_id is not None and block_id in linked_ids and block_id != selected_block_id

    def card_args(node_id: str) -> tuple[int, int, int, int]:
        node = nodes[node_id]
        return int(node.x), int(node.y), int(node.width), int(node.height)

    def bearing_args(node_id: str) -> tuple[int, int]:
        node = nodes[node_id]
        return int(node.x), int(node.y)

    def mesh_args(node_id: str) -> tuple[int, int, int]:
        node = nodes[node_id]
        return int(node.x), int(node.y), int(node.width)

    parts: list[str] = [
        f'<div class="topology-canvas" style="position:relative;width:{_WIDTH}px;height:{_HEIGHT}px;'
        f'background:{_BG};margin:0;overflow:hidden;transform-origin:top left;">',
        "<style>"
        '[data-selected="1"]{outline:2px solid #cc0000;outline-offset:1px;}'
        '[data-linked="1"]{background:#faf3f0!important;}'
        "[data-block]:hover{box-shadow:0 0 0 2px rgba(204,0,0,0.18);}"
        "</style>",
        # 主标题
        f'<div style="position:absolute;left:28px;top:18px;font-size:10px;letter-spacing:1.6px;'
        f'color:{_TEXT_SECONDARY};text-transform:uppercase;">Topology View</div>',
        f'<div style="position:absolute;left:28px;top:36px;font-size:16px;font-weight:700;'
        f'color:{_TEXT_PRIMARY};">双小齿轮 EPS 拓扑</div>',
        _render_zone_labels(),
        _render_legend(),
        _render_axis_indicators(),
        _render_connections(),
    ]

    # ── 左侧输入路径：驾驶员输入 → 输入小齿轮轴 → 啮合，均为真实可交互 block ──
    parts.append(
        _render_card(
            "driver_input", "驾驶员输入", "DRIVER", *card_args("driver_input"),
            block_id="driver_input",
            selected=is_selected("driver_input"),
            linked=is_linked("driver_input"),
            warning=flags.get("driver_input", False),
        )
    )
    parts.append(
        _render_bearing(
            "input_brg_upper", "BRG·U", *bearing_args("input_brg_upper"),
            fix=fix_flags.get("input_brg_upper", True),
            block_id="input_brg_upper",
            selected=is_selected("input_brg_upper"),
            linked=is_linked("input_brg_upper"),
        )
    )
    parts.append(
        _render_bearing(
            "input_brg_lower", "BRG·L", *bearing_args("input_brg_lower"),
            fix=fix_flags.get("input_brg_lower", False),
            block_id="input_brg_lower",
            selected=is_selected("input_brg_lower"),
            linked=is_linked("input_brg_lower"),
        )
    )
    parts.append(
        _render_card(
            "input_pinion_shaft", "输入小齿轮轴", "", *card_args("input_pinion_shaft"),
            block_id="input_pinion_shaft",
            values=block_values.get("input_pinion_shaft"),
            vertical=True,
            selected=is_selected("input_pinion_shaft"),
            linked=is_linked("input_pinion_shaft"),
            warning=flags.get("input_pinion_shaft", False),
        )
    )
    parts.append(
        _render_mesh(
            "input_rack_mesh", "齿轮齿条啮合", *mesh_args("input_rack_mesh"),
            block_id="input_pinion_mesh",
            selected=is_selected("input_pinion_mesh"),
            linked=is_linked("input_pinion_mesh"),
            warning=flags.get("input_pinion_mesh", False),
        )
    )

    # ── 右侧助力路径：沿用现有 Stage1 block id ──
    parts.append(
        _render_card(
            "motor", "电机", "MOTOR", *card_args("motor"),
            block_id="motor",
            selected=is_selected("motor"),
            linked=is_linked("motor"),
            warning=flags.get("motor", False),
        )
    )
    parts.append(
        _render_bearing(
            "brg_worm_L", "BRG·L", *bearing_args("brg_worm_L"),
            fix=fix_flags.get("brg_worm_L", True),
            block_id="brg_worm_L",
            selected=is_selected("brg_worm_L"),
            linked=is_linked("brg_worm_L"),
        )
    )
    parts.append(
        _render_bearing(
            "brg_worm_R", "BRG·R", *bearing_args("brg_worm_R"),
            fix=fix_flags.get("brg_worm_R", False),
            block_id="brg_worm_R",
            selected=is_selected("brg_worm_R"),
            linked=is_linked("brg_worm_R"),
        )
    )
    parts.append(
        _render_card(
            "worm_shaft", "蜗杆轴", "WORM SHAFT", *card_args("worm_shaft"),
            block_id="worm_shaft",
            values=block_values.get("worm_shaft"),
            selected=is_selected("worm_shaft"),
            linked=is_linked("worm_shaft"),
            warning=flags.get("worm_shaft", False),
        )
    )
    parts.append(
        _render_mesh(
            "worm_mesh", "蜗杆蜗轮副", *mesh_args("worm_mesh"),
            block_id="worm_mesh",
            selected=is_selected("worm_mesh"),
            linked=is_linked("worm_mesh"),
            warning=flags.get("worm_mesh", False),
        )
    )
    parts.append(
        _render_card(
            "wheel_shaft", "助力小齿轮轴", "", *card_args("wheel_shaft"),
            block_id="wheel_shaft",
            values=block_values.get("wheel_shaft"),
            vertical=True,
            selected=is_selected("wheel_shaft"),
            linked=is_linked("wheel_shaft"),
            warning=flags.get("wheel_shaft", False),
        )
    )
    parts.append(
        _render_bearing(
            "brg_wheel_L", "BRG·L", *bearing_args("brg_wheel_L"),
            fix=fix_flags.get("brg_wheel_L", True),
            block_id="brg_wheel_L",
            selected=is_selected("brg_wheel_L"),
            linked=is_linked("brg_wheel_L"),
        )
    )
    parts.append(
        _render_bearing(
            "brg_wheel_R", "BRG·R", *bearing_args("brg_wheel_R"),
            fix=fix_flags.get("brg_wheel_R", False),
            block_id="brg_wheel_R",
            selected=is_selected("brg_wheel_R"),
            linked=is_linked("brg_wheel_R"),
        )
    )
    parts.append(
        _render_mesh(
            "assist_pinion_mesh", "齿轮齿条啮合", *mesh_args("assist_pinion_mesh"),
            block_id="assist_pinion_mesh",
            selected=is_selected("assist_pinion_mesh"),
            linked=is_linked("assist_pinion_mesh"),
            warning=flags.get("assist_pinion_mesh", False),
        )
    )

    # ── 底部输出结构 ──
    parts.append(_render_card("left_tie_rod", "左拉杆", "", *card_args("left_tie_rod")))
    parts.append(
        _render_card(
            "rack", "齿条", "RACK", *card_args("rack"),
            block_id="rack",
            values=block_values.get("rack"),
            selected=is_selected("rack"),
            linked=is_linked("rack"),
            warning=flags.get("rack", False),
        )
    )
    parts.append(_render_card("right_tie_rod", "右拉杆", "", *card_args("right_tie_rod")))
    parts.append(_render_card("rack_preload_left", "预紧衬套", "", *card_args("rack_preload_left")))
    parts.append(_render_card("rack_preload_right", "预紧衬套", "", *card_args("rack_preload_right")))

    parts.append("</div>")
    return "\n".join(parts)
