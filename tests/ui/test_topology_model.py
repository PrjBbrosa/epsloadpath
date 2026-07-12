"""topology_model 场景数据模型测试。"""
from dataclasses import replace

import pytest

from epsloadpath.ui.topology_model import (
    EdgeSpec,
    NodeSpec,
    PortSpec,
    SceneError,
    TopologyScene,
    anchor,
    validate_scene,
)


def _mini_scene() -> TopologyScene:
    node = NodeSpec(
        id="shaft",
        kind="card",
        x=100.0,
        y=200.0,
        width=80.0,
        height=300.0,
        label_cn="轴",
        ports=(
            PortSpec(id="shaft.left_mid", side="left", offset=0.5, kind="support"),
            PortSpec(id="shaft.top_center", side="top", offset=0.5, kind="load"),
            PortSpec(id="shaft.right_q1", side="right", offset=0.25, kind="load"),
            PortSpec(id="shaft.bottom_end", side="bottom", offset=1.0, kind="load"),
        ),
    )
    edge = EdgeSpec(
        id="e1", source="shaft.top_center", target="shaft.bottom_end", kind="load"
    )
    return TopologyScene(
        nodes=(node,), edges=(edge,), world_width=960.0, world_height=800.0
    )


def test_anchor_resolves_all_four_sides():
    """锚点 = 节点边 + 相对偏移,四边语义正确。"""
    scene = _mini_scene()
    assert anchor(scene, "shaft.left_mid") == (100.0, 350.0)
    assert anchor(scene, "shaft.top_center") == (140.0, 200.0)
    assert anchor(scene, "shaft.right_q1") == (180.0, 275.0)
    assert anchor(scene, "shaft.bottom_end") == (180.0, 500.0)


def test_anchor_unknown_port_raises():
    with pytest.raises(SceneError):
        anchor(_mini_scene(), "nope.port")


def test_validate_scene_rejects_duplicate_node_and_dangling_edge():
    good = _mini_scene()
    validate_scene(good)

    dup = TopologyScene(
        nodes=good.nodes + good.nodes,
        edges=good.edges,
        world_width=960.0,
        world_height=800.0,
    )
    with pytest.raises(SceneError):
        validate_scene(dup)

    dangling = TopologyScene(
        nodes=good.nodes,
        edges=(
            EdgeSpec(
                id="bad",
                source="shaft.top_center",
                target="ghost.port",
                kind="load",
            ),
        ),
        world_width=960.0,
        world_height=800.0,
    )
    with pytest.raises(SceneError):
        validate_scene(dangling)


@pytest.mark.parametrize(
    ("mutator", "message"),
    [
        (
            lambda s: TopologyScene(
                s.nodes, s.edges + (s.edges[0],), 960.0, 800.0
            ),
            "边 id",
        ),
        (
            lambda s: TopologyScene(
                (replace(s.nodes[0], width=0.0),), s.edges, 960.0, 800.0
            ),
            "尺寸",
        ),
        (
            lambda s: TopologyScene(
                (replace(s.nodes[0], x=float("nan")),), s.edges, 960.0, 800.0
            ),
            "有限",
        ),
        (
            lambda s: TopologyScene(
                (
                    replace(
                        s.nodes[0],
                        ports=(replace(s.nodes[0].ports[0], offset=1.1),),
                    ),
                ),
                (),
                960.0,
                800.0,
            ),
            "offset",
        ),
        (
            lambda s: TopologyScene(
                (
                    replace(
                        s.nodes[0],
                        ports=(replace(s.nodes[0].ports[0], side="diagonal"),),
                    ),
                ),
                (),
                960.0,
                800.0,
            ),
            "side",
        ),
    ],
)
def test_validate_scene_rejects_invalid_domain_values(mutator, message):
    with pytest.raises(SceneError, match=message):
        validate_scene(mutator(_mini_scene()))


def test_scene_json_round_trip_lossless():
    from epsloadpath.ui.topology_model import scene_from_json, scene_to_json

    scene = _mini_scene()
    restored = scene_from_json(scene_to_json(scene))
    assert restored == scene


def test_scene_from_json_rejects_bad_version_and_broken_payload():
    import json

    from epsloadpath.ui.topology_model import scene_from_json, scene_to_json

    good = json.loads(scene_to_json(_mini_scene()))
    good["version"] = 999
    with pytest.raises(SceneError):
        scene_from_json(json.dumps(good))
    with pytest.raises(SceneError):
        scene_from_json("{not json")
    with pytest.raises(SceneError):
        scene_from_json(json.dumps({"version": 1}))


_EXPECTED_ENDPOINTS = {
    "e_driver_input_shaft": ("load", (129, 156), (129, 190)),
    "e_brg_u_shaft": ("constraint", (76, 252), (88, 252)),
    "e_brg_l_shaft": ("constraint", (76, 452), (88, 452)),
    "e_input_shaft_mesh": ("load", (170, 455), (230, 455)),
    "e_input_mesh_rack": ("load", (294, 472), (294, 624)),
    "e_motor_brg": ("constraint", (528, 201), (540, 201)),
    "e_brg_worm_shaft": ("constraint", (588, 201), (602, 201)),
    "e_worm_shaft_brg_r": ("constraint", (862, 201), (870, 201)),
    "e_worm_shaft_mesh": ("load", (731, 242), (731, 278)),
    "e_worm_mesh_wheel": ("load", (731, 312), (731, 342)),
    "e_wheel_brg_l": ("constraint", (772, 366), (784, 366)),
    "e_wheel_brg_r": ("constraint", (772, 526), (784, 526)),
    "e_wheel_assist_mesh": ("load", (690, 531), (670, 531)),
    "e_assist_mesh_rack": ("load", (604, 548), (604, 624)),
    "e_rack_tie_l": ("load", (190, 672), (184, 672)),
    "e_rack_tie_r": ("load", (780, 672), (796, 672)),
    "e_rack_preload_l": ("constraint", (344, 720), (344, 734)),
    "e_rack_preload_r": ("constraint", (596, 720), (596, 734)),
}


def test_dual_pinion_scene_validates_and_reproduces_batch1_endpoints():
    """内置场景通过校验，且 18 条边锚点与批次1端点逐一相等。"""
    from epsloadpath.ui.topology_model import build_dual_pinion_scene

    scene = build_dual_pinion_scene()
    validate_scene(scene)
    assert scene.world_width == 960 and scene.world_height == 800
    assert len(scene.edges) == 18

    by_id = {edge.id: edge for edge in scene.edges}
    assert set(by_id) == set(_EXPECTED_ENDPOINTS)
    for edge_id, (kind, p1, p2) in _EXPECTED_ENDPOINTS.items():
        edge = by_id[edge_id]
        assert edge.kind == kind, edge_id
        assert anchor(scene, edge.source) == p1, edge_id
        assert anchor(scene, edge.target) == p2, edge_id


def test_dual_pinion_scene_rects_match_legacy_layout():
    """场景节点矩形与 topology.get_topology_layout_rects 现值一致。"""
    from epsloadpath.ui.topology import get_topology_layout_rects
    from epsloadpath.ui.topology_model import build_dual_pinion_scene

    scene = build_dual_pinion_scene()
    nodes = {node.id: node for node in scene.nodes}
    for key, rect in get_topology_layout_rects().items():
        node = nodes[key]
        assert (node.x, node.y, node.width, node.height) == (
            rect.x,
            rect.y,
            rect.width,
            rect.height,
        ), key
