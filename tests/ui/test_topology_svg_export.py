"""纯 SVG 拓扑导出器测试。"""
from dataclasses import replace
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
