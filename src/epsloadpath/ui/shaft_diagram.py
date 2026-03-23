"""轴布局 SVG 示意图生成。

根据 ShaftLayout 数据生成内联 SVG，按真实比例展示轴上各关键点的位置关系。
"""

from epsloadpath.schemas.shaft_geometry import PointType, ShaftLayout

# SVG 布局常量
_SVG_WIDTH = 640
_SHAFT_Y = 55
_MARGIN_LEFT = 60
_MARGIN_RIGHT = 60
_DRAW_WIDTH = _SVG_WIDTH - _MARGIN_LEFT - _MARGIN_RIGHT
_SVG_HEIGHT = 110

# 颜色
_COLOR_SHAFT = "#3a4a5c"
_COLOR_BEARING_FIXED = "#c78a44"
_COLOR_BEARING_FLOAT = "#6b9b7f"
_COLOR_MESH = "#c75050"
_COLOR_TEXT = "#18212b"
_COLOR_DIM = "rgba(24,33,43,0.55)"


def render_shaft_svg(layout: ShaftLayout) -> str:
    """根据 ShaftLayout 生成内联 SVG 字符串。"""
    if not layout.points:
        return ""

    positions = [p.position_x_mm for p in layout.points]
    x_min = min(positions)
    x_max = max(positions)
    x_span = x_max - x_min
    if x_span == 0:
        x_span = 1.0  # 防止除零

    def to_svg_x(pos_mm: float) -> float:
        return _MARGIN_LEFT + (pos_mm - x_min) / x_span * _DRAW_WIDTH

    # 轴线两端略微延伸
    shaft_x1 = _MARGIN_LEFT - 15
    shaft_x2 = _MARGIN_LEFT + _DRAW_WIDTH + 15

    parts: list[str] = []
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{_SVG_WIDTH}" height="{_SVG_HEIGHT}" '
        f'viewBox="0 0 {_SVG_WIDTH} {_SVG_HEIGHT}" '
        f'style="display:block;margin:0 auto;">'
    )

    # 标题
    parts.append(
        f'<text x="{_SVG_WIDTH / 2}" y="16" text-anchor="middle" '
        f'font-size="13" font-weight="700" fill="{_COLOR_TEXT}" '
        f'font-family="IBM Plex Sans,sans-serif">{layout.name}</text>'
    )

    # 轴线
    parts.append(
        f'<line x1="{shaft_x1}" y1="{_SHAFT_Y}" x2="{shaft_x2}" y2="{_SHAFT_Y}" '
        f'stroke="{_COLOR_SHAFT}" stroke-width="3" stroke-linecap="round"/>'
    )

    # 轴端帽
    for cx in (shaft_x1, shaft_x2):
        parts.append(
            f'<line x1="{cx}" y1="{_SHAFT_Y - 8}" x2="{cx}" y2="{_SHAFT_Y + 8}" '
            f'stroke="{_COLOR_SHAFT}" stroke-width="2"/>'
        )

    # 绘制各关键点
    sorted_points = sorted(layout.points, key=lambda p: p.position_x_mm)
    for pt in sorted_points:
        sx = to_svg_x(pt.position_x_mm)
        if pt.point_type == PointType.BEARING_FIXED:
            parts.append(_bearing_fixed_symbol(sx, _SHAFT_Y, pt.label))
        elif pt.point_type == PointType.BEARING_FLOATING:
            parts.append(_bearing_floating_symbol(sx, _SHAFT_Y, pt.label))
        elif pt.point_type == PointType.MESH_LOAD:
            parts.append(_mesh_load_symbol(sx, _SHAFT_Y, pt.label))

        # 位置标注
        parts.append(
            f'<text x="{sx}" y="{_SHAFT_Y + 32}" text-anchor="middle" '
            f'font-size="10" fill="{_COLOR_DIM}" '
            f'font-family="IBM Plex Mono,monospace">{pt.position_x_mm:.0f} mm</text>'
        )

    parts.append("</svg>")
    return "\n".join(parts)


def _bearing_fixed_symbol(cx: float, cy: float, label: str) -> str:
    """固定轴承符号：实心三角 ▽ + 底线。"""
    size = 10
    # 三角形顶点在轴线，底边在下方
    x1, y1 = cx, cy
    x2, y2 = cx - size, cy + size + 4
    x3, y3 = cx + size, cy + size + 4
    return (
        f'<polygon points="{x1},{y1} {x2},{y2} {x3},{y3}" '
        f'fill="{_COLOR_BEARING_FIXED}" stroke="{_COLOR_BEARING_FIXED}" stroke-width="1.5"/>'
        f'<line x1="{cx - size - 3}" y1="{y2 + 2}" x2="{cx + size + 3}" y2="{y2 + 2}" '
        f'stroke="{_COLOR_BEARING_FIXED}" stroke-width="2"/>'
        f'<text x="{cx}" y="{cy - 10}" text-anchor="middle" '
        f'font-size="10" font-weight="600" fill="{_COLOR_BEARING_FIXED}" '
        f'font-family="IBM Plex Sans,sans-serif">{label}</text>'
    )


def _bearing_floating_symbol(cx: float, cy: float, label: str) -> str:
    """浮动轴承符号：空心三角 △ + 底部滚轮。"""
    size = 10
    x1, y1 = cx, cy
    x2, y2 = cx - size, cy + size + 4
    x3, y3 = cx + size, cy + size + 4
    roller_y = y2 + 5
    return (
        f'<polygon points="{x1},{y1} {x2},{y2} {x3},{y3}" '
        f'fill="none" stroke="{_COLOR_BEARING_FLOAT}" stroke-width="1.5"/>'
        f'<circle cx="{cx - 5}" cy="{roller_y}" r="2.5" fill="{_COLOR_BEARING_FLOAT}"/>'
        f'<circle cx="{cx + 5}" cy="{roller_y}" r="2.5" fill="{_COLOR_BEARING_FLOAT}"/>'
        f'<text x="{cx}" y="{cy - 10}" text-anchor="middle" '
        f'font-size="10" font-weight="600" fill="{_COLOR_BEARING_FLOAT}" '
        f'font-family="IBM Plex Sans,sans-serif">{label}</text>'
    )


def _mesh_load_symbol(cx: float, cy: float, label: str) -> str:
    """啮合力作用点符号：向下箭头 ↓。"""
    arrow_top = cy - 22
    arrow_bottom = cy - 4
    head_size = 5
    return (
        f'<line x1="{cx}" y1="{arrow_top}" x2="{cx}" y2="{arrow_bottom}" '
        f'stroke="{_COLOR_MESH}" stroke-width="2"/>'
        f'<polygon points="{cx},{arrow_bottom + 2} {cx - head_size},{arrow_bottom - head_size} '
        f'{cx + head_size},{arrow_bottom - head_size}" fill="{_COLOR_MESH}"/>'
        f'<text x="{cx}" y="{arrow_top - 4}" text-anchor="middle" '
        f'font-size="10" font-weight="600" fill="{_COLOR_MESH}" '
        f'font-family="IBM Plex Sans,sans-serif">{label}</text>'
    )
