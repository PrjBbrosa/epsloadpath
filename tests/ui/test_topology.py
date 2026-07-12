"""拓扑图 HTML 生成模块测试。"""

import re

from epsloadpath.ui.topology import render_topology_html


def _node_box(html: str, node_id: str) -> dict[str, int]:
    match = re.search(rf'data-node="{node_id}"[^>]*style="([^"]+)"', html)
    assert match is not None, node_id
    style = match.group(1)
    return {
        key: int(re.search(rf"{key}:(\d+)px", style).group(1))
        for key in ("left", "top", "width", "height")
    }


def test_topology_html_contains_all_blocks():
    """拓扑图 HTML 包含双小齿轮真实交互 block 元素。"""
    html = render_topology_html(block_values={})
    for block_id in [
        "motor", "input_pinion_shaft", "input_pinion_mesh",
        "worm_shaft", "wheel_shaft", "rack",
        "worm_mesh", "assist_pinion_mesh",
        "brg_worm_L", "brg_worm_R", "brg_wheel_L", "brg_wheel_R",
    ]:
        assert f'data-block="{block_id}"' in html


def test_topology_html_contains_dual_pinion_structural_nodes():
    """双小齿轮视图包含新增的纯示意结构节点。"""
    html = render_topology_html(block_values={})
    for node_id in [
        "input_pinion_shaft",
        "input_brg_upper",
        "input_brg_lower",
        "input_rack_mesh",
        "left_tie_rod",
        "right_tie_rod",
        "rack_preload_left",
        "rack_preload_right",
    ]:
        assert f'data-node="{node_id}"' in html


def test_topology_html_structural_nodes_do_not_bind_block_interaction():
    """非计算结构节点只出现在 data-node，不应进入 data-block 交互集合。"""
    html = render_topology_html(block_values={})
    assert 'data-node="input_pinion_shaft"' in html
    assert 'data-block="input_pinion_shaft"' in html
    assert 'data-node="left_tie_rod"' in html
    assert 'data-block="left_tie_rod"' not in html


def test_topology_html_uses_dual_pinion_labels():
    """新拓扑文案应表达双小齿轮 EPS 的机械语义。"""
    html = render_topology_html(block_values={})
    assert "助力小齿轮轴" in html
    assert "蜗杆蜗轮副" in html
    assert "左拉杆" in html
    assert "右拉杆" in html
    assert "预紧衬套" in html


def test_topology_html_uses_bearing_symbols_with_fix_and_float_styles():
    """轴承应渲染为小圈符号，并带 FIX/FLT 区分。"""
    html = render_topology_html(block_values={})
    assert "border-radius:50%" in html
    assert "FIX" in html
    assert "FLT" in html


def test_topology_html_renders_mesh_as_dedicated_component():
    """啮合位置应使用独立 mesh 组件，而不是普通矩形卡片。"""
    html = render_topology_html(block_values={})
    assert 'data-block="worm_mesh"' in html
    assert 'data-block="assist_pinion_mesh"' in html
    assert 'data-block="input_pinion_mesh"' in html
    assert 'data-node="input_rack_mesh"' in html
    assert "border-top:1px solid #cc0000" in html


def test_left_path_and_rack_are_interactive():
    """输入小齿轮路径和齿条应是真实可交互 block。"""
    html = render_topology_html(block_values={})

    assert 'data-block="input_pinion_mesh"' in html
    assert 'data-block="input_pinion_shaft"' in html
    assert 'data-block="rack"' in html


def test_input_bearings_are_clickable_reaction_nodes():
    """输入小齿轮上下轴承应能打开反力详情。"""
    html = render_topology_html(block_values={})

    assert 'data-block="input_brg_upper"' in html
    assert 'data-block="input_brg_lower"' in html


def test_topology_html_keeps_clear_gap_between_input_shaft_and_mesh():
    """左侧输入轴与齿轮齿条啮合之间应留出明显视觉间距。"""
    html = render_topology_html(block_values={})
    shaft = _node_box(html, "input_pinion_shaft")
    mesh = _node_box(html, "input_rack_mesh")

    assert mesh["left"] - (shaft["left"] + shaft["width"]) >= 48


def test_topology_html_places_right_tie_rod_below_assist_pinion_shaft():
    """右拉杆不应与助力小齿轮轴发生垂向堆叠。"""
    html = render_topology_html(block_values={})
    assist = _node_box(html, "wheel_shaft")
    tie_rod = _node_box(html, "right_tie_rod")

    assert tie_rod["top"] >= assist["top"] + assist["height"] + 16


def test_topology_html_shows_values():
    """传入数值后 HTML 中包含数值显示。"""
    values = {"worm_shaft": {"fa_N": 3.5}, "wheel_shaft": {"t_out_Nm": 87.2}}
    html = render_topology_html(block_values=values)
    assert "3.50" in html
    assert "87.2" in html
    assert "FA" in html
    assert "T_OUT" in html
    assert ">N<" in html
    assert ">Nm<" in html


def test_topology_html_porsche_style():
    """验证 Porsche Engineering 风格关键 CSS 属性。"""
    html = render_topology_html(block_values={})
    assert "border-radius:0" in html or "border-radius: 0" in html
    assert "#f2f0ed" in html
    assert "#d0ccc6" in html


def test_topology_html_has_scale_canvas_contract():
    """拓扑内部保持固定工程坐标，外层容器可按宽度缩放。"""
    html = render_topology_html(block_values={})

    assert 'class="topology-canvas"' in html
    assert "width:960px" in html
    assert "height:800px" in html
    assert "transform-origin:top left" in html


def test_topology_bind_js_contains_click_handler():
    """拓扑图事件绑定 JS 包含即时单击、空白区关闭和桥接派发。"""
    from epsloadpath.ui.topology import get_topology_bind_js

    js = get_topology_bind_js(bridge_element_id=42)
    assert "click" in js
    assert "getHtmlElement(42)" in js
    assert "dispatchEvent(new CustomEvent('block_event'" in js
    assert "$emit(" not in js
    assert "background" in js
    assert ".topology-popup" in js


def test_topology_bind_js_treats_structural_nodes_as_non_background():
    """点击纯示意节点不应被当成背景点击处理。"""
    from epsloadpath.ui.topology import get_topology_bind_js

    js = get_topology_bind_js(bridge_element_id=42)

    assert "[data-node]" in js


def test_topology_bind_js_delegates_viewport_to_matrix_module():
    """点击绑定脚本不再承担 fit/缩放职责（移入视口矩阵模块）。"""
    from epsloadpath.ui.topology import get_topology_bind_js

    js = get_topology_bind_js(bridge_element_id=42)

    assert "fitTopology" not in js
    assert "--topology-fit-scale" not in js


def test_selected_and_linked_attributes_injected():
    """拓扑真实 block 应随选中态和联动态注入 HTML 属性。"""
    html = render_topology_html(
        {},
        selected_block_id="rack",
        linked_block_ids=("worm_mesh", "motor"),
    )

    assert re.search(r'data-block="rack"[^>]*data-selected="1"', html)
    assert len(re.findall(r'data-block="[^"]+"[^>]*data-linked="1"', html)) >= 2
    assert '[data-selected="1"]{outline:2px solid #cc0000' in html
    assert '[data-linked="1"]{background:#faf3f0!important;}' in html

    plain = render_topology_html({})
    assert re.search(r'data-block="[^"]+"[^>]*data-selected="1"', plain) is None
    assert re.search(r'data-block="[^"]+"[^>]*data-linked="1"', plain) is None


def test_topology_bind_js_emits_dblclick_events_without_click_leakage():
    """拓扑以计时器仲裁单击和双击，双击不得先刷新为单击。"""
    from epsloadpath.ui.topology import get_topology_bind_js

    js = get_topology_bind_js(bridge_element_id=1)

    assert "dblclick" in js
    assert "clickType: 'dblclick'" in js
    assert "setTimeout" in js
    assert "clearTimeout" in js


def test_probe_labels_anchor_to_blocks_stack_and_avoid_neighbors():
    """探针按 block_id 贴到场景节点，堆叠且不遮挡紧邻蜗杆轴承。"""
    from epsloadpath.assemblies.sweep import WatchItem
    from epsloadpath.ui.topology import build_probe_labels_html
    from epsloadpath.ui.watch_panel import WatchPanelState

    watch_state = WatchPanelState()
    watch_state.add_item(WatchItem("worm_shaft", "left_reaction", "force_x_N", "brg_worm_L.Fx"))
    watch_state.add_item(WatchItem("worm_shaft", "right_reaction", "force_x_N", "brg_worm_R.Fx"))
    watch_state.current_values = {"brg_worm_L.Fx": 1003.87, "brg_worm_R.Fx": 2985.6}

    html = build_probe_labels_html(watch_state)

    assert html.count('data-probe="1"') == 2
    assert 'data-probe-block="worm_shaft"' in html
    assert "1,003.9" in html and "2,985.6" in html
    assert "brg_worm_L.Fx" in html
    tops = re.findall(r'data-probe="1"[^>]*top:(\d+)px', html)
    assert len(set(tops)) == 2
    group = re.search(
        r'data-probe-group="worm_shaft"[^>]*left:(\d+)px;top:(\d+)px;width:(\d+)px;height:(\d+)px',
        html,
    )
    assert group is not None
    _, top, _, height = map(int, group.groups())
    assert top + height <= 156
    assert build_probe_labels_html(WatchPanelState()) == ""


def _rects_overlap(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return not (ax + aw <= bx or bx + bw <= ax or ay + ah <= by or by + bh <= ay)


def test_probe_group_origin_avoids_previously_placed_group():
    """相邻块探针：候选位应同时避开场景节点与已放置的其它探针组。"""
    from epsloadpath.ui.topology import _probe_group_origin
    from epsloadpath.ui.topology_model import get_dual_pinion_scene

    scene = get_dual_pinion_scene()
    motor = next(node for node in scene.nodes if node.block_id == "motor")

    first = _probe_group_origin(scene, motor, 120, 20)
    blocker = (first[0], first[1], 120, 20)
    # 把首选位当作已放置的其它探针组传入，必须换到不重叠的新位
    second = _probe_group_origin(scene, motor, 120, 20, (blocker,))

    assert second != first
    assert not _rects_overlap((second[0], second[1], 120, 20), blocker)


def test_probe_groups_avoid_mutual_overlap_for_adjacent_blocks():
    """同时 pin 电机与蜗杆左轴承(相邻块)时，两组探针不得互相压盖。

    修复前 ``_probe_group_origin`` 的 occupied 只含场景节点、不含已放置探针组，
    该组合实测重叠；修复后逐组放置时累积已放置矩形，两组必须分离。
    """
    from epsloadpath.assemblies.sweep import WatchItem
    from epsloadpath.ui.topology import build_probe_labels_html
    from epsloadpath.ui.watch_panel import WatchPanelState

    watch_state = WatchPanelState()
    watch_state.add_item(WatchItem("motor", "output_torque_Nm", None, "motor.output_torque_Nm"))
    watch_state.add_item(WatchItem("brg_worm_L", "left_reaction", "force_x_N", "brg_worm_L.Fx"))
    watch_state.current_values = {"motor.output_torque_Nm": 3.5, "brg_worm_L.Fx": 1003.87}

    html = build_probe_labels_html(watch_state)
    groups = re.findall(
        r'data-probe-group="[^"]+"[^>]*left:(\d+)px;top:(\d+)px;width:(\d+)px;height:(\d+)px',
        html,
    )
    assert len(groups) == 2
    rect_a, rect_b = [tuple(map(int, group)) for group in groups]
    assert not _rects_overlap(rect_a, rect_b)


def test_axis_indicator_labels_clear_of_all_nodes():
    """三根轴的轴向文字盒与所有节点矩形不相交（尤其助力小齿轮轴右侧 BRG·L/R 带）。"""
    from epsloadpath.ui.topology import _render_axis_indicators
    from epsloadpath.ui.topology_model import get_dual_pinion_scene

    html = _render_axis_indicators()
    scene = get_dual_pinion_scene()
    node_rects = [(int(n.x), int(n.y), int(n.width), int(n.height)) for n in scene.nodes]

    label_w, label_h = 42, 18
    for shaft_id in ("input_pinion_shaft", "worm_shaft", "wheel_shaft"):
        segment = re.search(rf'data-axis-for="{shaft_id}">(.*?)</g>', html, re.S).group(1)
        text = re.search(r'<text x="(-?\d+)" y="(-?\d+)"([^>]*)>', segment)
        tx, ty, attrs = int(text.group(1)), int(text.group(2)), text.group(3)
        if 'text-anchor="end"' in attrs:
            box = (tx - label_w, ty - label_h, label_w, label_h)
        else:
            box = (tx, ty - label_h, label_w, label_h)
        assert not any(_rects_overlap(box, rect) for rect in node_rects), (shaft_id, box)


def test_wheel_shaft_axis_indicator_moves_to_left_side():
    """助力小齿轮轴轴向指示因右侧紧邻轴承带而改放到轴左侧（text-anchor=end）。"""
    from epsloadpath.ui.topology import _render_axis_indicators
    from epsloadpath.ui.topology_model import get_dual_pinion_scene

    html = _render_axis_indicators()
    wheel = next(n for n in get_dual_pinion_scene().nodes if n.id == "wheel_shaft")
    segment = re.search(r'data-axis-for="wheel_shaft">(.*?)</g>', html, re.S).group(1)
    tx = int(re.search(r'<text x="(-?\d+)"', segment).group(1))
    assert 'text-anchor="end"' in segment
    assert tx < wheel.x  # 文字锚点位于轴左缘之外


def test_probe_labels_escape_watch_label_html():
    """探针标签是数据而非 HTML，特殊字符必须转义。"""
    from epsloadpath.assemblies.sweep import WatchItem
    from epsloadpath.ui.topology import build_probe_labels_html
    from epsloadpath.ui.watch_panel import WatchPanelState

    watch_state = WatchPanelState(
        items=[WatchItem("worm_shaft", "left_reaction", "force_x_N", "<probe>&")],
        current_values={"<probe>&": 0.0},
    )

    html = build_probe_labels_html(watch_state)

    assert "&lt;probe&gt;&amp;" in html
    assert "<probe>" not in html


def test_topology_bearing_fix_flags_change_rendering():
    """传入 FIX/FLT flags 时拓扑轴承样式应跟随支承布置。"""
    lr_flags = {
        "input_brg_upper": True,
        "input_brg_lower": False,
        "brg_worm_L": True,
        "brg_worm_R": False,
        "brg_wheel_L": True,
        "brg_wheel_R": False,
    }
    rl_flags = lr_flags | {"brg_worm_L": False, "brg_worm_R": True}

    html_lr = render_topology_html({}, bearing_fix_flags=lr_flags)
    html_rl = render_topology_html({}, bearing_fix_flags=rl_flags)

    assert html_lr != html_rl
    assert render_topology_html({})


def test_topology_cards_use_separate_text_and_metric_bands():
    html = render_topology_html(
        {
            "input_pinion_shaft": {"fu_N": 180.0},
            "worm_shaft": {"fa_N": 2985.6},
            "rack": {"f_net_N": 5554.2},
        }
    )

    assert "topo-card-title-band" in html
    assert "topo-card-subtitle-band" in html
    assert "topo-metric-band" in html
    assert "topo-vertical-metric-band" in html
    assert "margin-top:8px" in html


def test_topology_layout_keeps_key_nodes_with_safe_gaps():
    from epsloadpath.ui.topology import get_topology_layout_rects

    rects = get_topology_layout_rects()

    assert rects["driver_input"].bottom <= rects["input_pinion_shaft"].top - 24
    assert rects["worm_shaft"].bottom <= rects["worm_mesh"].top - 18
    assert rects["rack"].top >= rects["assist_pinion_mesh"].bottom + 32
    assert rects["input_pinion_shaft"].width >= 78


def test_topology_connections_show_load_direction_arrows():
    """载荷传递边全部带方向箭头：驾驶员→齿条、电机路径→齿条、齿条→拉杆。"""
    html = render_topology_html({})

    assert '<marker id="load-arrow"' in html
    assert html.count('marker-end="url(#load-arrow)"') == 9
    # 支承/装配实线不带箭头
    assert 'stroke="#d0ccc6" stroke-width="1.2" marker-end' not in html


def test_topology_load_edges_use_orthogonal_routing():
    """传力边沿部件中心线正交布线，不再出现斜向魔法落点。"""
    html = render_topology_html({})
    # 旧实现中输入啮合→齿条的斜线落点 x=340（起点 x=294），重写后应消失
    assert 'x1="294" y1="472" x2="340"' not in html


def test_topology_canvas_renders_legend():
    """画布右上角图例解释边语义、FIX/FLT 与警告徽章。"""
    html = render_topology_html({})

    assert 'data-node="canvas_legend"' in html
    assert "载荷传递" in html
    assert "支承/装配" in html
    assert "FIX 定位端" in html
    assert "FLT 浮动端" in html
    assert "校核警告" in html


def test_warning_badges_rendered_for_flagged_blocks():
    """有校核警告的块在画布上渲染黄色徽章；图例中的示例不计入。"""
    html = render_topology_html({}, warning_flags={"worm_mesh": True, "rack": True})
    assert html.count('data-warning="1"') == 2

    plain = render_topology_html({})
    assert 'data-warning="1"' not in plain


def test_static_nodes_visually_muted_and_interactive_nodes_hoverable():
    """纯示意节点降饱和虚线边框并标记 data-static；可交互块有 hover 高亮。"""
    html = render_topology_html({})

    assert re.search(r'data-node="left_tie_rod" data-static="1"', html)
    assert re.search(r'data-node="rack_preload_left" data-static="1"', html)
    assert re.search(r'data-node="rack"[^>]*data-static="1"', html) is None
    assert "border:1px dashed" in html
    assert "[data-block]:hover" in html


def test_metric_values_use_thousands_separator():
    """画布数值与右栏一致使用千分位。"""
    html = render_topology_html(
        {
            "worm_shaft": {"fa_N": 2985.6},
            "rack": {"f_net_N": 5554.2},
            "input_pinion_shaft": {"fu_N": 87.5},
        }
    )
    assert "2,985.6" in html   # ≥100 → 千分位 + 1 位小数
    assert "5,554.2" in html
    assert "87.50" in html     # <100 → 2 位小数


def test_connections_generated_from_scene_edges():
    """连线由 scene 边生成：18 条线、9 箭头，端点与批次1基准一致。"""
    from epsloadpath.ui.topology import _render_connections
    from epsloadpath.ui.topology_model import anchor, get_dual_pinion_scene

    html = _render_connections()
    lines = re.findall(
        r'<line data-edge-id="([^"]+)" x1="([\d.]+)" y1="([\d.]+)" '
        r'x2="([\d.]+)" y2="([\d.]+)"[^>]*/>',
        html,
    )
    assert len(lines) == 18
    assert html.count('marker-end="url(#load-arrow)"') == 9

    scene = get_dual_pinion_scene()
    rendered = {
        edge_id: tuple(float(value) for value in (x1, y1, x2, y2))
        for edge_id, x1, y1, x2, y2 in lines
    }
    assert len(rendered) == 18
    expected = {}
    for edge in scene.edges:
        x1, y1 = anchor(scene, edge.source)
        x2, y2 = anchor(scene, edge.target)
        expected[edge.id] = (x1, y1, x2, y2)
    assert rendered == expected


def test_topology_module_has_no_layout_constants_left():
    """坐标常量区已删净，坐标唯一来源是 scene。"""
    import epsloadpath.ui.topology as topology

    for name in (
        "_INPUT_SHAFT",
        "_WORM_SHAFT",
        "_RACK",
        "_TIE_ROD_L",
        "_PRELOAD_L",
        "_BRG_WORM_R",
    ):
        assert not hasattr(topology, name), name


def test_axis_indicators_rendered_for_shafts():
    """三根轴各有一个局部系轴向指示，单一 SVG 承载避免 marker id 重复。"""
    html = render_topology_html({})

    assert html.count('data-frame-axis="1"') == 1
    assert html.count("data-axis-for=") == 3
    assert "x 轴向" in html
