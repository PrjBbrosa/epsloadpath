"""拓扑纯 SVG 导出器：由 scene 生成自包含 SVG，用于报告和分享。

导出对照工作台 HTML 渲染与 CLAUDE.md 拓扑规范：

- 轴承：外圈 + 内圈双环；FIX 用 ``#cc0000`` 描边、FLT 用 ``#999999`` 描边，
  并在下方附 6px 大写 FIX/FLT 小标注。
- 啮合：上下双水平线 + 中间红色缩写文字，无边框、无填充（规范明确）。
- 数值：使用 monospace 字体族（"SF Mono", "Fira Code", "Consolas", monospace）。
"""
from __future__ import annotations

from html import escape

from epsloadpath.ui.topology import format_value
from epsloadpath.ui.topology_model import TopologyScene, anchor, validate_scene

_ACCENT = "#cc0000"
_BORDER = "#d0ccc6"
_TEXT = "#000000"
_BRG_FIX = "#cc0000"
_BRG_FLT = "#999999"
_MONO = "'SF Mono', 'Fira Code', 'Consolas', monospace"

# 与工作台 HTML 渲染保持一致的默认 FIX/FLT 支承布置。
_DEFAULT_BEARING_FIX_FLAGS: dict[str, bool] = {
    "input_brg_upper": True,
    "input_brg_lower": False,
    "brg_worm_L": True,
    "brg_worm_R": False,
    "brg_wheel_L": True,
    "brg_wheel_R": False,
}


def _svg_number(value: float) -> str:
    """将已验证的坐标数值写成稳定的 SVG 属性文本。"""
    return str(int(value)) if float(value).is_integer() else str(value)


def export_topology_svg(
    scene: TopologyScene,
    values: dict[str, dict[str, float]] | None = None,
    warning_flags: dict[str, bool] | None = None,
    bearing_fix_flags: dict[str, bool] | None = None,
) -> str:
    """将场景导出为自包含纯 SVG。

    ``values`` 按 block id 提供数值；``bearing_fix_flags`` 指定各轴承的 FIX/FLT 布置，
    缺省时采用与工作台一致的默认布置。
    """
    validate_scene(scene)
    values = values or {}
    flags = warning_flags or {}
    fix_flags = bearing_fix_flags or _DEFAULT_BEARING_FIX_FLAGS
    width = _svg_number(scene.world_width)
    height = _svg_number(scene.world_height)
    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        'font-family="sans-serif">',
        '<defs><marker id="exp-load-arrow" markerWidth="7" markerHeight="7" '
        'refX="6" refY="3.5" orient="auto" markerUnits="userSpaceOnUse">'
        f'<path d="M0,0 L7,3.5 L0,7 z" fill="{_ACCENT}"/></marker></defs>',
        f'<rect x="0" y="0" width="{width}" height="{height}" fill="#f2f0ed"/>',
    ]

    def _warning_badge(node) -> None:
        if not flags.get(node.block_id or ""):
            return
        marker_x = _svg_number(node.x + node.width - 6)
        marker_y = _svg_number(node.y + 6)
        parts.append(
            f'<circle cx="{marker_x}" cy="{marker_y}" r="6" fill="#d4a843"/>'
            f'<text x="{marker_x}" y="{_svg_number(node.y + 9)}" text-anchor="middle" '
            'font-size="8" fill="#fff">!</text>'
        )

    for edge in scene.edges:
        x1, y1 = anchor(scene, edge.source)
        x2, y2 = anchor(scene, edge.target)
        coordinates = (
            f'x1="{_svg_number(x1)}" y1="{_svg_number(y1)}" '
            f'x2="{_svg_number(x2)}" y2="{_svg_number(y2)}"'
        )
        if edge.kind == "load":
            parts.append(
                f'<line {coordinates} stroke="{_ACCENT}" stroke-width="1.5" '
                'stroke-dasharray="5,4" marker-end="url(#exp-load-arrow)"/>'
            )
        else:
            parts.append(
                f'<line {coordinates} stroke="{_BORDER}" stroke-width="1.2"/>'
            )
    for node in scene.nodes:
        cx = node.x + node.width / 2
        if node.kind == "bearing":
            radius = node.width / 2
            cy = node.y + radius
            is_fix = bool(fix_flags.get(node.block_id or "", False))
            stroke = _BRG_FIX if is_fix else _BRG_FLT
            tag = "FIX" if is_fix else "FLT"
            # 外圈
            parts.append(
                f'<circle cx="{_svg_number(cx)}" cy="{_svg_number(cy)}" '
                f'r="{_svg_number(radius - 4)}" fill="none" stroke="{stroke}" stroke-width="1.5"/>'
            )
            # 内圈
            parts.append(
                f'<circle cx="{_svg_number(cx)}" cy="{_svg_number(cy)}" '
                f'r="{_svg_number(max(radius / 4, 3))}" fill="none" stroke="{stroke}" stroke-width="1.5"/>'
            )
            # 型号标签（上方）
            parts.append(
                f'<text x="{_svg_number(cx)}" y="{_svg_number(node.y - 4)}" '
                f'text-anchor="middle" font-size="8" fill="{_TEXT}">{escape(node.label_cn)}</text>'
            )
            # FIX/FLT 小标注（下方，6px 大写）
            parts.append(
                f'<text x="{_svg_number(cx)}" y="{_svg_number(node.y + node.height + 8)}" '
                f'text-anchor="middle" font-size="6" letter-spacing="1" fill="{stroke}">{tag}</text>'
            )
            continue
        if node.kind == "mesh":
            # 上下双水平线 + 中间红色缩写文字，无边框无填充
            top_y = _svg_number(node.y)
            bottom_y = _svg_number(node.y + node.height)
            x1 = _svg_number(node.x)
            x2 = _svg_number(node.x + node.width)
            parts.append(
                f'<line x1="{x1}" y1="{top_y}" x2="{x2}" y2="{top_y}" '
                f'stroke="{_ACCENT}" stroke-width="1"/>'
            )
            parts.append(
                f'<line x1="{x1}" y1="{bottom_y}" x2="{x2}" y2="{bottom_y}" '
                f'stroke="{_ACCENT}" stroke-width="1"/>'
            )
            parts.append(
                f'<text x="{_svg_number(cx)}" y="{_svg_number(node.y + node.height / 2 + 4)}" '
                f'text-anchor="middle" font-size="11" font-weight="bold" '
                f'fill="{_ACCENT}">{escape(node.label_cn)}</text>'
            )
            _warning_badge(node)
            continue
        # card 节点：白底矩形 + 中文名 + monospace 数值
        parts.append(
            f'<rect x="{_svg_number(node.x)}" y="{_svg_number(node.y)}" '
            f'width="{_svg_number(node.width)}" height="{_svg_number(node.height)}" '
            f'fill="#ffffff" stroke="{_BORDER}" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{_svg_number(cx)}" y="{_svg_number(node.y + 16)}" text-anchor="middle" '
            f'font-size="11" font-weight="bold" fill="{_TEXT}">{escape(node.label_cn)}</text>'
        )
        block_values = values.get(node.block_id or "", {})
        for index, (field, value) in enumerate(sorted(block_values.items())):
            parts.append(
                f'<text x="{_svg_number(cx)}" y="{_svg_number(node.y + 32 + index * 12)}" '
                f'text-anchor="middle" font-size="10" font-family="{_MONO}" fill="{_ACCENT}">'
                f'{escape(str(field))}: {escape(format_value(value))}</text>'
            )
        _warning_badge(node)
    parts.append("</svg>")
    return "".join(parts)
