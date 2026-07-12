"""纯 SVG 拓扑导出器测试。"""
from dataclasses import replace
import re
import xml.etree.ElementTree as ET

from epsloadpath.ui.topology_model import get_dual_pinion_scene
from epsloadpath.ui.topology_svg_export import export_topology_svg


def test_export_is_wellformed_and_complete():
    """导出为合法 XML，含全部节点标签与 9 条载荷箭头线。"""
    scene = get_dual_pinion_scene()
    svg = export_topology_svg(scene, {"worm_shaft": {"fa_N": 2985.6}})

    root = ET.fromstring(svg)
    assert root.tag.endswith("svg")
    assert 'viewBox="0 0 960 800"' in svg
    for node in scene.nodes:
        assert node.label_cn in svg
    assert svg.count('marker-end="url(#exp-load-arrow)"') == 9
    assert "2,985.6" in svg
    assert "foreignObject" not in svg


def test_export_escapes_scene_and_value_text():
    scene = get_dual_pinion_scene()
    first = replace(scene.nodes[0], label_cn="输入&A<1>")
    scene = replace(scene, nodes=(first,) + scene.nodes[1:])
    svg = export_topology_svg(scene, {first.block_id: {"F<&": 1.0}})

    ET.fromstring(svg)
    assert "输入&amp;A&lt;1&gt;" in svg
    assert "F&lt;&amp;" in svg


def test_export_bearings_use_fix_flt_double_rings():
    """轴承导出为内外双环，FIX 用红、FLT 用灰，并带 6px FIX/FLT 小标注。"""
    scene = get_dual_pinion_scene()
    svg = export_topology_svg(scene)  # 默认 FIX/FLT 布置

    ET.fromstring(svg)
    assert "#cc0000" in svg  # FIX 描边
    assert "#999999" in svg  # FLT 描边
    assert 'font-size="6"' in svg  # FIX/FLT 小标注
    assert ">FIX<" in svg and ">FLT<" in svg
    # 3 定位端 + 3 浮动端
    assert svg.count(">FIX<") == 3 and svg.count(">FLT<") == 3
    # 6 个轴承 × (外圈 + 内圈)
    assert svg.count("<circle") >= 12


def test_export_fix_flags_override_switches_bearing_color():
    """传入 FIX/FLT 布置可改变轴承描边颜色。"""
    scene = get_dual_pinion_scene()
    default_svg = export_topology_svg(scene)
    swapped = export_topology_svg(
        scene,
        bearing_fix_flags={
            "input_brg_upper": False,
            "input_brg_lower": True,
            "brg_worm_L": False,
            "brg_worm_R": True,
            "brg_wheel_L": False,
            "brg_wheel_R": True,
        },
    )

    assert default_svg != swapped
    assert swapped.count(">FIX<") == 3 and swapped.count(">FLT<") == 3


def test_export_mesh_uses_double_lines_without_border_rect():
    """啮合节点导出为上下双水平线 + 红色文字，无边框矩形（对照规范）。"""
    scene = get_dual_pinion_scene()
    svg = export_topology_svg(scene)

    ET.fromstring(svg)
    assert re.search(r'<rect[^>]*stroke="#cc0000"', svg) is None  # 无红框矩形
    assert svg.count('stroke="#cc0000" stroke-width="1"/>') == 6  # 3 mesh × 上下双线
    assert 'fill="#cc0000">蜗杆蜗轮副' in svg  # mesh 文字为红色


def test_export_values_use_monospace_font():
    """导出数值文本使用 monospace 字体族。"""
    scene = get_dual_pinion_scene()
    svg = export_topology_svg(scene, {"worm_shaft": {"fa_N": 2985.6}})

    assert "SF Mono" in svg
    assert 'font-family="' in svg
