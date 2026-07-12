"""拓扑纯 SVG 导出器：由 scene 生成自包含 SVG，用于报告和分享。"""
from __future__ import annotations

from html import escape

from epsloadpath.ui.topology import _format_value
from epsloadpath.ui.topology_model import TopologyScene, anchor, validate_scene

_ACCENT = "#cc0000"
_BORDER = "#d0ccc6"
_TEXT = "#000000"


def _svg_number(value: float) -> str:
    """将已验证的坐标数值写成稳定的 SVG 属性文本。"""
    return str(int(value)) if float(value).is_integer() else str(value)


def export_topology_svg(
    scene: TopologyScene,
    values: dict[str, dict[str, float]] | None = None,
    warning_flags: dict[str, bool] | None = None,
) -> str:
    """将场景导出为自包含纯 SVG；``values`` 按 block id 提供数值。"""
    validate_scene(scene)
    values = values or {}
    flags = warning_flags or {}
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
            parts.append(
                f'<circle cx="{_svg_number(cx)}" cy="{_svg_number(node.y + radius)}" '
                f'r="{_svg_number(radius - 4)}" fill="none" stroke="{_BORDER}" stroke-width="1.5"/>'
            )
            parts.append(
                f'<text x="{_svg_number(cx)}" y="{_svg_number(node.y + node.height + 10)}" '
                f'text-anchor="middle" font-size="8" fill="{_TEXT}">{escape(node.label_cn)}</text>'
            )
            continue
        fill = "#ffffff" if node.kind != "mesh" else "none"
        stroke = _ACCENT if node.kind == "mesh" else _BORDER
        parts.append(
            f'<rect x="{_svg_number(node.x)}" y="{_svg_number(node.y)}" '
            f'width="{_svg_number(node.width)}" height="{_svg_number(node.height)}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{_svg_number(cx)}" y="{_svg_number(node.y + 16)}" text-anchor="middle" '
            f'font-size="11" font-weight="bold" fill="{_TEXT}">{escape(node.label_cn)}</text>'
        )
        block_values = values.get(node.block_id or "", {})
        for index, (field, value) in enumerate(sorted(block_values.items())):
            parts.append(
                f'<text x="{_svg_number(cx)}" y="{_svg_number(node.y + 32 + index * 12)}" '
                f'text-anchor="middle" font-size="10" fill="{_ACCENT}">'
                f'{escape(str(field))}: {escape(_format_value(value))}</text>'
            )
        if flags.get(node.block_id or ""):
            marker_x = _svg_number(node.x + node.width - 6)
            marker_y = _svg_number(node.y + 6)
            parts.append(
                f'<circle cx="{marker_x}" cy="{marker_y}" r="6" fill="#d4a843"/>'
                f'<text x="{marker_x}" y="{_svg_number(node.y + 9)}" text-anchor="middle" '
                'font-size="8" fill="#fff">!</text>'
            )
    parts.append("</svg>")
    return "".join(parts)
