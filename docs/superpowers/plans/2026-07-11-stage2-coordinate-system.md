# 批次2 坐标系统重构 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 建立 TopologyScene 世界坐标模型消灭魔法数,视口改为真变换矩阵(光标缩放/fit/平移),scene 可序列化,轴局部坐标系显性化,轴承校核 warnings 上抛徽章。

**Architecture:** HTML+变换矩阵路线(spec D2):节点 HTML 不动、坐标出自 scene、边由 port 锚点生成、视口=单一 CSS transform;就地分步迁移(spec D4),每任务保持全绿。

**Tech Stack:** Python 3.12 + NiceGUI + pytest;无新依赖。

**Spec:** `docs/superpowers/specs/2026-07-11-stage2-topology-coordinate-system-design.md`

## Global Constraints

- 注释/文档/commit 描述用中文;标识符保持英文。
- 不新增第三方依赖;不修改 `src/epsloadpath/modules/`、`assemblies/`、`core/`(Task 10 允许对 `schemas/inputs.py` 做**增量可选字段**,并从 UI 层调用既有 `BearingBlock`)。
- 世界坐标恒为 960×800;**所有节点坐标数值原样迁移**(批次2 不重排布局)。
- 测试命令统一 `.venv/bin/python -m pytest`;文档中的历史基线仅供追溯,验收门禁一律是 focused PASS + full suite `0 failed`,并记录实施时实际计数,不得因新增/收集差异修改断言凑固定总数。
- 每任务一次 commit,`feat:|fix:|refactor:|test:|docs: <中文描述>`。
- 18 条连线端点必须与批次1 输出**逐一数值相等**(本文 Task 3 端点表为唯一基准)。
- 视口矩阵 k 钳制 `[0.35, 3.0]`;缩放百分比语义 100% = fit。

---

### Task 1: topology_model 数据模型与锚点解析

**Files:**
- Create: `src/epsloadpath/ui/topology_model.py`
- Test: `tests/ui/test_topology_model.py`(新建)

**Interfaces:**
- Produces: `PortSpec(id, side, offset, kind)`、`NodeSpec(id, kind, x, y, width, height, label_cn, label_en="", block_id=None, vertical=False, ports=())`、`EdgeSpec(id, source, target, kind)`、`TopologyScene(nodes, edges, world_width, world_height)`、`SceneError(ValueError)`、`validate_scene(scene) -> None`、`anchor(scene, port_id) -> tuple[float, float]`。全部 frozen dataclass(slots)。Task 2-9 依赖这些名字。

- [ ] **Step 1: 写失败测试**(新建 `tests/ui/test_topology_model.py`)

```python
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
        x=100.0, y=200.0, width=80.0, height=300.0,
        label_cn="轴",
        ports=(
            PortSpec(id="shaft.left_mid", side="left", offset=0.5, kind="support"),
            PortSpec(id="shaft.top_center", side="top", offset=0.5, kind="load"),
            PortSpec(id="shaft.right_q1", side="right", offset=0.25, kind="load"),
            PortSpec(id="shaft.bottom_end", side="bottom", offset=1.0, kind="load"),
        ),
    )
    edge = EdgeSpec(id="e1", source="shaft.top_center", target="shaft.bottom_end", kind="load")
    return TopologyScene(nodes=(node,), edges=(edge,), world_width=960.0, world_height=800.0)


def test_anchor_resolves_all_four_sides():
    """锚点 = 节点边 + 相对偏移,四边语义正确。"""
    scene = _mini_scene()
    assert anchor(scene, "shaft.left_mid") == (100.0, 350.0)      # left: x, y+offset*h
    assert anchor(scene, "shaft.top_center") == (140.0, 200.0)    # top: x+offset*w, y
    assert anchor(scene, "shaft.right_q1") == (180.0, 275.0)      # right: x+w, y+offset*h
    assert anchor(scene, "shaft.bottom_end") == (180.0, 500.0)    # bottom: x+offset*w, y+h


def test_anchor_unknown_port_raises():
    with pytest.raises(SceneError):
        anchor(_mini_scene(), "nope.port")


def test_validate_scene_rejects_duplicate_node_and_dangling_edge():
    good = _mini_scene()
    validate_scene(good)  # 不抛

    dup = TopologyScene(nodes=good.nodes + good.nodes, edges=good.edges,
                        world_width=960.0, world_height=800.0)
    with pytest.raises(SceneError):
        validate_scene(dup)

    dangling = TopologyScene(
        nodes=good.nodes,
        edges=(EdgeSpec(id="bad", source="shaft.top_center", target="ghost.port", kind="load"),),
        world_width=960.0, world_height=800.0,
    )
    with pytest.raises(SceneError):
        validate_scene(dangling)


@pytest.mark.parametrize(
    ("mutator", "message"),
    [
        (lambda s: TopologyScene(s.nodes, s.edges + (s.edges[0],), 960.0, 800.0), "边 id"),
        (lambda s: TopologyScene((replace(s.nodes[0], width=0.0),), s.edges, 960.0, 800.0), "尺寸"),
        (lambda s: TopologyScene((replace(s.nodes[0], x=float("nan")),), s.edges, 960.0, 800.0), "有限"),
        (lambda s: TopologyScene((replace(s.nodes[0], ports=(replace(s.nodes[0].ports[0], offset=1.1),)),), (), 960.0, 800.0), "offset"),
        (lambda s: TopologyScene((replace(s.nodes[0], ports=(replace(s.nodes[0].ports[0], side="diagonal"),)),), (), 960.0, 800.0), "side"),
    ],
)
def test_validate_scene_rejects_invalid_domain_values(mutator, message):
    with pytest.raises(SceneError, match=message):
        validate_scene(mutator(_mini_scene()))
```

实现还必须覆盖非法 node/port/edge kind、非字符串 id 与非 bool `vertical`。

- [ ] **Step 2: 运行确认失败**

Run: `.venv/bin/python -m pytest tests/ui/test_topology_model.py -q`
Expected: FAIL,`ModuleNotFoundError: No module named 'epsloadpath.ui.topology_model'`

- [ ] **Step 3: 实现**(新建 `src/epsloadpath/ui/topology_model.py`)

```python
"""拓扑场景世界坐标数据模型。

节点/端口/边的纯数据定义与锚点解析,不依赖任何 UI 框架。
世界坐标系:原点画布左上角,x 向右,y 向下,单位=画布像素(960×800)。
"""
from __future__ import annotations

from dataclasses import dataclass
import math


class SceneError(ValueError):
    """场景定义错误(重复 id / 悬空引用 / 未知端口)。"""


@dataclass(frozen=True, slots=True)
class PortSpec:
    """节点端口:连线的锚点定义。"""

    id: str            # 全局唯一,约定 "<node_id>.<name>"
    side: str          # "left" | "right" | "top" | "bottom"
    offset: float      # 0..1,沿该边的相对位置
    kind: str          # "load" | "support" | "frame"


@dataclass(frozen=True, slots=True)
class NodeSpec:
    """拓扑节点(世界坐标,左上角原点)。"""

    id: str
    kind: str          # "card" | "bearing" | "mesh"
    x: float
    y: float
    width: float
    height: float
    label_cn: str
    label_en: str = ""
    block_id: str | None = None
    vertical: bool = False
    ports: tuple[PortSpec, ...] = ()


@dataclass(frozen=True, slots=True)
class EdgeSpec:
    """连线:source/target 为 PortSpec.id。kind: load=红虚线箭头, constraint=灰实线。"""

    id: str
    source: str
    target: str
    kind: str


@dataclass(frozen=True, slots=True)
class TopologyScene:
    """完整拓扑场景。"""

    nodes: tuple[NodeSpec, ...]
    edges: tuple[EdgeSpec, ...]
    world_width: float
    world_height: float


def _port_index(scene: TopologyScene) -> dict[str, tuple[NodeSpec, PortSpec]]:
    index: dict[str, tuple[NodeSpec, PortSpec]] = {}
    for node in scene.nodes:
        for port in node.ports:
            index[port.id] = (node, port)
    return index


def validate_scene(scene: TopologyScene) -> None:
    """严格校验场景领域约束;违规抛 SceneError。"""
    def finite_number(value: object, label: str) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise SceneError(f"{label} 必须是数值")
        result = float(value)
        if not math.isfinite(result):
            raise SceneError(f"{label} 必须是有限数")
        return result

    if finite_number(scene.world_width, "world_width") <= 0 or finite_number(scene.world_height, "world_height") <= 0:
        raise SceneError("场景 world 尺寸必须为正")
    node_ids = [n.id for n in scene.nodes]
    if any(not isinstance(node_id, str) or not node_id for node_id in node_ids):
        raise SceneError("节点 id 必须是非空字符串")
    if len(node_ids) != len(set(node_ids)):
        raise SceneError("场景中存在重复的节点 id")
    port_ids: list[str] = []
    for node in scene.nodes:
        if node.kind not in {"card", "bearing", "mesh"}:
            raise SceneError(f"节点 {node.id} 的 kind 非法: {node.kind}")
        if not isinstance(node.label_cn, str) or not isinstance(node.label_en, str):
            raise SceneError(f"节点 {node.id} 的 label 必须是字符串")
        if node.block_id is not None and (not isinstance(node.block_id, str) or not node.block_id):
            raise SceneError(f"节点 {node.id} 的 block_id 必须为空或非空字符串")
        if type(node.vertical) is not bool:
            raise SceneError(f"节点 {node.id} 的 vertical 必须是 bool")
        for name, value in (("x", node.x), ("y", node.y), ("width", node.width), ("height", node.height)):
            number = finite_number(value, f"节点 {node.id}.{name}")
            if name in {"width", "height"} and number <= 0:
                raise SceneError(f"节点 {node.id} 尺寸必须为正")
        for port in node.ports:
            if not isinstance(port.id, str) or not port.id:
                raise SceneError("端口 id 必须是非空字符串")
            if port.side not in {"left", "right", "top", "bottom"}:
                raise SceneError(f"端口 {port.id} 的 side 非法: {port.side}")
            if port.kind not in {"load", "support", "frame"}:
                raise SceneError(f"端口 {port.id} 的 kind 非法: {port.kind}")
            offset = finite_number(port.offset, f"端口 {port.id}.offset")
            if not 0.0 <= offset <= 1.0:
                raise SceneError(f"端口 {port.id} 的 offset 必须位于 [0, 1]")
            port_ids.append(port.id)
    if len(port_ids) != len(set(port_ids)):
        raise SceneError("场景中存在重复的端口 id")
    edge_ids = [edge.id for edge in scene.edges]
    if any(not isinstance(edge_id, str) or not edge_id for edge_id in edge_ids):
        raise SceneError("边 id 必须是非空字符串")
    if len(edge_ids) != len(set(edge_ids)):
        raise SceneError("场景中存在重复的边 id")
    known = set(port_ids)
    for edge in scene.edges:
        if edge.kind not in {"load", "constraint"}:
            raise SceneError(f"边 {edge.id} 的 kind 非法: {edge.kind}")
        for ref in (edge.source, edge.target):
            if not isinstance(ref, str) or not ref:
                raise SceneError(f"边 {edge.id} 的端口引用必须是非空字符串")
            if ref not in known:
                raise SceneError(f"边 {edge.id} 引用了不存在的端口: {ref}")


def anchor(scene: TopologyScene, port_id: str) -> tuple[float, float]:
    """解析端口的世界坐标锚点;未知端口抛 SceneError。"""
    entry = _port_index(scene).get(port_id)
    if entry is None:
        raise SceneError(f"未知端口: {port_id}")
    node, port = entry
    if port.side == "left":
        return (node.x, node.y + port.offset * node.height)
    if port.side == "right":
        return (node.x + node.width, node.y + port.offset * node.height)
    if port.side == "top":
        return (node.x + port.offset * node.width, node.y)
    if port.side == "bottom":
        return (node.x + port.offset * node.width, node.y + node.height)
    raise SceneError(f"端口 {port_id} 的 side 非法: {port.side}")
```

- [ ] **Step 4: 运行确认通过**

Run: `.venv/bin/python -m pytest tests/ui/test_topology_model.py -q` → PASS

- [ ] **Step 5: 全量回归 + commit**

Run: `.venv/bin/python -m pytest tests/ -q` → `0 failed`(记录实际 collected/passed 数)

```bash
git add src/epsloadpath/ui/topology_model.py tests/ui/test_topology_model.py
git commit -m "feat: 拓扑场景世界坐标数据模型与锚点解析"
```

---

### Task 2: scene JSON 序列化

**Files:**
- Modify: `src/epsloadpath/ui/topology_model.py`(末尾追加)
- Test: `tests/ui/test_topology_model.py`(末尾追加)

**Interfaces:**
- Consumes: Task 1 全部类型。
- Produces: `SCENE_JSON_VERSION = 1`、`scene_to_json(scene) -> str`、`scene_from_json(text) -> TopologyScene`。Task 8(导出)与批次3B `.epsmodel` 依赖。

- [ ] **Step 1: 写失败测试**(追加)

```python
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
        scene_from_json(json.dumps({"version": 1}))  # 缺 nodes/edges/world
```

- [ ] **Step 2: 运行确认失败**

Run: `.venv/bin/python -m pytest tests/ui/test_topology_model.py -q`
Expected: FAIL,`ImportError: cannot import name 'scene_to_json'`

- [ ] **Step 3: 实现**(topology_model.py 末尾追加;文件头部补 `import json`)

```python
SCENE_JSON_VERSION = 1


def scene_to_json(scene: TopologyScene) -> str:
    """场景序列化为 JSON(version 字段用于前向兼容)。"""
    payload = {
        "version": SCENE_JSON_VERSION,
        "world": {"width": scene.world_width, "height": scene.world_height},
        "nodes": [
            {
                "id": n.id, "kind": n.kind,
                "x": n.x, "y": n.y, "width": n.width, "height": n.height,
                "label_cn": n.label_cn, "label_en": n.label_en,
                "block_id": n.block_id, "vertical": n.vertical,
                "ports": [
                    {"id": p.id, "side": p.side, "offset": p.offset, "kind": p.kind}
                    for p in n.ports
                ],
            }
            for n in scene.nodes
        ],
        "edges": [
            {"id": e.id, "source": e.source, "target": e.target, "kind": e.kind}
            for e in scene.edges
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def scene_from_json(text: str) -> TopologyScene:
    """从 JSON 恢复场景;版本不符/结构损坏抛 SceneError。"""
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SceneError(f"场景 JSON 解析失败: {exc}") from exc
    if not isinstance(payload, dict) or payload.get("version") != SCENE_JSON_VERSION:
        raise SceneError(f"场景 JSON 版本不受支持: {payload.get('version') if isinstance(payload, dict) else '?'}")
    try:
        nodes = tuple(
            NodeSpec(
                id=n["id"], kind=n["kind"],
                x=n["x"], y=n["y"],
                width=n["width"], height=n["height"],
                label_cn=n["label_cn"], label_en=n.get("label_en", ""),
                block_id=n.get("block_id"), vertical=n.get("vertical", False),
                ports=tuple(
                    PortSpec(id=p["id"], side=p["side"], offset=p["offset"], kind=p["kind"])
                    for p in n.get("ports", [])
                ),
            )
            for n in payload["nodes"]
        )
        edges = tuple(
            EdgeSpec(id=e["id"], source=e["source"], target=e["target"], kind=e["kind"])
            for e in payload["edges"]
        )
        scene = TopologyScene(
            nodes=nodes, edges=edges,
            world_width=payload["world"]["width"],
            world_height=payload["world"]["height"],
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise SceneError(f"场景 JSON 结构不完整: {exc}") from exc
    validate_scene(scene)
    return scene
```

- [ ] **Step 4: 运行确认通过 + 全量回归**

Run: `.venv/bin/python -m pytest tests/ui/test_topology_model.py -q` → PASS
Run: `.venv/bin/python -m pytest tests/ -q` → `0 failed`(记录实际计数)

- [ ] **Step 5: Commit**

```bash
git add src/epsloadpath/ui/topology_model.py tests/ui/test_topology_model.py
git commit -m "feat: 拓扑场景 JSON 序列化与版本校验"
```

---

### Task 3: build_dual_pinion_scene 全量场景定义

**Files:**
- Modify: `src/epsloadpath/ui/topology_model.py`(末尾追加)
- Test: `tests/ui/test_topology_model.py`(末尾追加)

**Interfaces:**
- Consumes: Task 1 类型。
- Produces: `build_dual_pinion_scene() -> TopologyScene`(模块级缓存 `get_dual_pinion_scene()`)。Task 4-9 依赖。

**坐标基准(逐字迁移自 `topology.py` 常量区,值不得改动):**

| 节点 id | kind | (x, y, w, h) | block_id |
|---|---|---|---|
| driver_input | card | (66, 92, 126, 64) | driver_input |
| input_brg_upper | bearing | (28, 228, 48, 48) | input_brg_upper |
| input_brg_lower | bearing | (28, 428, 48, 48) | input_brg_lower |
| input_pinion_shaft | card | (88, 190, 82, 330), vertical | input_pinion_shaft |
| input_rack_mesh | mesh | (230, 438, 128, 34) | input_pinion_mesh |
| motor | card | (400, 170, 128, 62) | motor |
| brg_worm_L | bearing | (540, 176, 48, 48) | brg_worm_L |
| worm_shaft | card | (602, 156, 260, 86) | worm_shaft |
| brg_worm_R | bearing | (870, 176, 48, 48) | brg_worm_R |
| worm_mesh | mesh | (678, 278, 124, 34) | worm_mesh |
| wheel_shaft | card | (690, 342, 82, 252), vertical | wheel_shaft |
| brg_wheel_L | bearing | (784, 342, 48, 48) | brg_wheel_L |
| brg_wheel_R | bearing | (784, 502, 48, 48) | brg_wheel_R |
| assist_pinion_mesh | mesh | (538, 514, 132, 34) | assist_pinion_mesh |
| rack | card | (190, 624, 590, 96) | rack |
| left_tie_rod | card | (16, 647, 168, 50) | — |
| right_tie_rod | card | (796, 647, 148, 50) | — |
| rack_preload_left | card | (296, 734, 96, 38) | — |
| rack_preload_right | card | (548, 734, 96, 38) | — |

**18 条边端点基准表(=批次1 `_render_connections` 输出,parity 唯一依据):**

| 边 id | kind | (x1,y1) → (x2,y2) |
|---|---|---|
| e_driver_input_shaft | load | (129,156)→(129,190) |
| e_brg_u_shaft | constraint | (76,252)→(88,252) |
| e_brg_l_shaft | constraint | (76,452)→(88,452) |
| e_input_shaft_mesh | load | (170,455)→(230,455) |
| e_input_mesh_rack | load | (294,472)→(294,624) |
| e_motor_brg | constraint | (528,201)→(540,201) |
| e_brg_worm_shaft | constraint | (588,201)→(602,201) |
| e_worm_shaft_brg_r | constraint | (862,201)→(870,201) |
| e_worm_shaft_mesh | load | (731,242)→(731,278) |
| e_worm_mesh_wheel | load | (731,312)→(731,342) |
| e_wheel_brg_l | constraint | (772,366)→(784,366) |
| e_wheel_brg_r | constraint | (772,526)→(784,526) |
| e_wheel_assist_mesh | load | (690,531)→(670,531) |
| e_assist_mesh_rack | load | (604,548)→(604,624) |
| e_rack_tie_l | load | (190,672)→(184,672) |
| e_rack_tie_r | load | (780,672)→(796,672) |
| e_rack_preload_l | constraint | (344,720)→(344,734) |
| e_rack_preload_r | constraint | (596,720)→(596,734) |

- [ ] **Step 1: 写失败测试**(追加;端点表逐字进断言)

```python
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
    """内置场景通过校验,且 18 条边锚点与批次1 端点逐一相等。"""
    from epsloadpath.ui.topology_model import build_dual_pinion_scene

    scene = build_dual_pinion_scene()
    validate_scene(scene)
    assert scene.world_width == 960 and scene.world_height == 800
    assert len(scene.edges) == 18

    by_id = {e.id: e for e in scene.edges}
    assert set(by_id) == set(_EXPECTED_ENDPOINTS)
    for edge_id, (kind, p1, p2) in _EXPECTED_ENDPOINTS.items():
        edge = by_id[edge_id]
        assert edge.kind == kind, edge_id
        assert anchor(scene, edge.source) == p1, edge_id
        assert anchor(scene, edge.target) == p2, edge_id


def test_dual_pinion_scene_rects_match_legacy_layout():
    """场景节点矩形与 topology.get_topology_layout_rects 现值一致(迁移不重排)。"""
    from epsloadpath.ui.topology import get_topology_layout_rects
    from epsloadpath.ui.topology_model import build_dual_pinion_scene

    scene = build_dual_pinion_scene()
    nodes = {n.id: n for n in scene.nodes}
    for key, rect in get_topology_layout_rects().items():
        node = nodes[key]  # rects 键与 scene 节点 id 一致
        assert (node.x, node.y, node.width, node.height) == (
            rect.x, rect.y, rect.width, rect.height,
        ), key
```

- [ ] **Step 2: 运行确认失败** → `ImportError: cannot import name 'build_dual_pinion_scene'`

- [ ] **Step 3: 实现**(topology_model.py 末尾追加)

节点定义按上面坐标表逐个写 `NodeSpec`;端口按端点表反推(offset 用精确分数表达式,不写小数近似)。完整代码:

```python
def _n(node_id: str, kind: str, x: float, y: float, w: float, h: float,
       label_cn: str, *, label_en: str = "", block_id: str | None = None,
       vertical: bool = False, ports: tuple[PortSpec, ...] = ()) -> NodeSpec:
    """节点构造捷径(仅本模块内部使用)。"""
    return NodeSpec(id=node_id, kind=kind, x=x, y=y, width=w, height=h,
                    label_cn=label_cn, label_en=label_en, block_id=block_id,
                    vertical=vertical, ports=ports)


def _p(port_id: str, side: str, offset: float, kind: str = "load") -> PortSpec:
    return PortSpec(id=port_id, side=side, offset=offset, kind=kind)


def build_dual_pinion_scene() -> TopologyScene:
    """双小齿轮 EPS 拓扑的内置场景。坐标逐字迁移自批次1 常量,不重排。"""
    nodes = (
        _n("driver_input", "card", 66, 92, 126, 64, "驾驶员输入", label_en="DRIVER",
           block_id="driver_input",
           ports=(_p("driver_input.out", "bottom", 0.5),)),
        _n("input_brg_upper", "bearing", 28, 228, 48, 48, "BRG·U",
           block_id="input_brg_upper",
           ports=(_p("input_brg_upper.shaft", "right", 0.5, "support"),)),
        _n("input_brg_lower", "bearing", 28, 428, 48, 48, "BRG·L",
           block_id="input_brg_lower",
           ports=(_p("input_brg_lower.shaft", "right", 0.5, "support"),)),
        _n("input_pinion_shaft", "card", 88, 190, 82, 330, "输入小齿轮轴",
           block_id="input_pinion_shaft", vertical=True,
           ports=(
               _p("input_pinion_shaft.top", "top", 0.5),
               _p("input_pinion_shaft.brg_u", "left", 62 / 330, "support"),
               _p("input_pinion_shaft.brg_l", "left", 262 / 330, "support"),
               _p("input_pinion_shaft.mesh", "right", 265 / 330),
           )),
        _n("input_rack_mesh", "mesh", 230, 438, 128, 34, "齿轮齿条啮合",
           block_id="input_pinion_mesh",
           ports=(
               _p("input_rack_mesh.in", "left", 0.5),
               _p("input_rack_mesh.out", "bottom", 0.5),
           )),
        _n("motor", "card", 400, 170, 128, 62, "电机", label_en="MOTOR",
           block_id="motor",
           ports=(_p("motor.out", "right", 0.5, "support"),)),
        _n("brg_worm_L", "bearing", 540, 176, 48, 48, "BRG·L",
           block_id="brg_worm_L",
           ports=(
               _p("brg_worm_L.motor", "left", 25 / 48, "support"),
               _p("brg_worm_L.shaft", "right", 25 / 48, "support"),
           )),
        _n("worm_shaft", "card", 602, 156, 260, 86, "蜗杆轴", label_en="WORM SHAFT",
           block_id="worm_shaft",
           ports=(
               _p("worm_shaft.left", "left", 45 / 86, "support"),
               _p("worm_shaft.right", "right", 45 / 86, "support"),
               _p("worm_shaft.mesh", "bottom", 129 / 260),
           )),
        _n("brg_worm_R", "bearing", 870, 176, 48, 48, "BRG·R",
           block_id="brg_worm_R",
           ports=(_p("brg_worm_R.shaft", "left", 25 / 48, "support"),)),
        _n("worm_mesh", "mesh", 678, 278, 124, 34, "蜗杆蜗轮副",
           block_id="worm_mesh",
           ports=(
               _p("worm_mesh.in", "top", 53 / 124),
               _p("worm_mesh.out", "bottom", 53 / 124),
           )),
        _n("wheel_shaft", "card", 690, 342, 82, 252, "助力小齿轮轴",
           block_id="wheel_shaft", vertical=True,
           ports=(
               _p("wheel_shaft.top", "top", 0.5),
               _p("wheel_shaft.brg_l", "right", 24 / 252, "support"),
               _p("wheel_shaft.brg_r", "right", 184 / 252, "support"),
               _p("wheel_shaft.mesh", "left", 189 / 252),
           )),
        _n("brg_wheel_L", "bearing", 784, 342, 48, 48, "BRG·L",
           block_id="brg_wheel_L",
           ports=(_p("brg_wheel_L.shaft", "left", 0.5, "support"),)),
        _n("brg_wheel_R", "bearing", 784, 502, 48, 48, "BRG·R",
           block_id="brg_wheel_R",
           ports=(_p("brg_wheel_R.shaft", "left", 0.5, "support"),)),
        _n("assist_pinion_mesh", "mesh", 538, 514, 132, 34, "齿轮齿条啮合",
           block_id="assist_pinion_mesh",
           ports=(
               _p("assist_pinion_mesh.in", "right", 0.5),
               _p("assist_pinion_mesh.out", "bottom", 0.5),
           )),
        _n("rack", "card", 190, 624, 590, 96, "齿条", label_en="RACK",
           block_id="rack",
           ports=(
               _p("rack.mesh_in_l", "top", 104 / 590),
               _p("rack.mesh_in_r", "top", 414 / 590),
               _p("rack.tie_l", "left", 0.5),
               _p("rack.tie_r", "right", 0.5),
               _p("rack.preload_l", "bottom", 154 / 590, "support"),
               _p("rack.preload_r", "bottom", 406 / 590, "support"),
           )),
        _n("left_tie_rod", "card", 16, 647, 168, 50, "左拉杆",
           ports=(_p("left_tie_rod.rack", "right", 0.5),)),
        _n("right_tie_rod", "card", 796, 647, 148, 50, "右拉杆",
           ports=(_p("right_tie_rod.rack", "left", 0.5),)),
        _n("rack_preload_left", "card", 296, 734, 96, 38, "预紧衬套",
           ports=(_p("rack_preload_left.rack", "top", 0.5, "support"),)),
        _n("rack_preload_right", "card", 548, 734, 96, 38, "预紧衬套",
           ports=(_p("rack_preload_right.rack", "top", 0.5, "support"),)),
    )
    edges = (
        EdgeSpec("e_driver_input_shaft", "driver_input.out", "input_pinion_shaft.top", "load"),
        EdgeSpec("e_brg_u_shaft", "input_brg_upper.shaft", "input_pinion_shaft.brg_u", "constraint"),
        EdgeSpec("e_brg_l_shaft", "input_brg_lower.shaft", "input_pinion_shaft.brg_l", "constraint"),
        EdgeSpec("e_input_shaft_mesh", "input_pinion_shaft.mesh", "input_rack_mesh.in", "load"),
        EdgeSpec("e_input_mesh_rack", "input_rack_mesh.out", "rack.mesh_in_l", "load"),
        EdgeSpec("e_motor_brg", "motor.out", "brg_worm_L.motor", "constraint"),
        EdgeSpec("e_brg_worm_shaft", "brg_worm_L.shaft", "worm_shaft.left", "constraint"),
        EdgeSpec("e_worm_shaft_brg_r", "worm_shaft.right", "brg_worm_R.shaft", "constraint"),
        EdgeSpec("e_worm_shaft_mesh", "worm_shaft.mesh", "worm_mesh.in", "load"),
        EdgeSpec("e_worm_mesh_wheel", "worm_mesh.out", "wheel_shaft.top", "load"),
        EdgeSpec("e_wheel_brg_l", "wheel_shaft.brg_l", "brg_wheel_L.shaft", "constraint"),
        EdgeSpec("e_wheel_brg_r", "wheel_shaft.brg_r", "brg_wheel_R.shaft", "constraint"),
        EdgeSpec("e_wheel_assist_mesh", "wheel_shaft.mesh", "assist_pinion_mesh.in", "load"),
        EdgeSpec("e_assist_mesh_rack", "assist_pinion_mesh.out", "rack.mesh_in_r", "load"),
        EdgeSpec("e_rack_tie_l", "rack.tie_l", "left_tie_rod.rack", "load"),
        EdgeSpec("e_rack_tie_r", "rack.tie_r", "right_tie_rod.rack", "load"),
        EdgeSpec("e_rack_preload_l", "rack.preload_l", "rack_preload_left.rack", "constraint"),
        EdgeSpec("e_rack_preload_r", "rack.preload_r", "rack_preload_right.rack", "constraint"),
    )
    return TopologyScene(nodes=nodes, edges=edges, world_width=960.0, world_height=800.0)


_SCENE_CACHE: TopologyScene | None = None


def get_dual_pinion_scene() -> TopologyScene:
    """内置场景的模块级缓存(场景不可变,可安全复用)。"""
    global _SCENE_CACHE
    if _SCENE_CACHE is None:
        _SCENE_CACHE = build_dual_pinion_scene()
    return _SCENE_CACHE
```

注意:`e_wheel_assist_mesh` 与 `e_rack_tie_l` 是**向左**的边(x2<x1),方向即载荷流出方向,与批次1 一致。

- [ ] **Step 4: 运行确认通过 + 全量回归** → focused PASS + full suite `0 failed`

- [ ] **Step 5: Commit**

```bash
git add src/epsloadpath/ui/topology_model.py tests/ui/test_topology_model.py
git commit -m "feat: 双小齿轮内置场景定义与批次1端点 parity 基准"
```

---

### Task 4: topology.py 节点坐标改从 scene 取

**Files:**
- Modify: `src/epsloadpath/ui/topology.py`
- Test: 既有 `tests/ui/test_topology.py` 全绿即 parity(不新增测试)

**Interfaces:**
- Consumes: `get_dual_pinion_scene()`、`NodeSpec`。
- Produces: `get_topology_layout_rects()` 改由 scene 推导(签名与返回键不变);渲染函数取坐标改经 scene 节点。

- [ ] **Step 1: 改造**

1a. topology.py 头部加 import:

```python
from epsloadpath.ui.topology_model import NodeSpec, get_dual_pinion_scene
```

1b. `get_topology_layout_rects()` 整体替换为(返回键与现状完全一致,`input_rack_mesh` 键名保留):

```python
def get_topology_layout_rects() -> dict[str, TopologyRect]:
    """返回关键拓扑节点的固定布局边界(由 scene 推导),供测试约束安全间距。"""
    nodes = {n.id: n for n in get_dual_pinion_scene().nodes}

    def rect(node_id: str) -> TopologyRect:
        n = nodes[node_id]
        return TopologyRect(int(n.x), int(n.y), int(n.width), int(n.height))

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
```

1c. `render_topology_html` 内所有 `_render_card(...)/_render_mesh(...)/_render_bearing(...)` 调用中的坐标实参,从 `*_WORM_SHAFT` 等常量改为从 `nodes = {n.id: n for n in get_dual_pinion_scene().nodes}` 取(`n.x, n.y, n.width, n.height` 转 int)。逐调用替换,**HTML 生成函数本体不改**。zone 标签/图例中引用常量处同步改 scene。

- [ ] **Step 2: 全量回归确认 parity**

Run: `.venv/bin/python -m pytest tests/ -q` → `0 failed`(若有 fail,是坐标取值不一致,修实现不改测试)

- [ ] **Step 3: Commit**

```bash
git add src/epsloadpath/ui/topology.py
git commit -m "refactor: 拓扑节点坐标改由场景模型推导"
```

---

### Task 5: 连线改 port 锚点生成并删除坐标常量

**Files:**
- Modify: `src/epsloadpath/ui/topology.py`(`_render_connections` 重写;删除 `# 布局坐标系` 常量区全部 `_INPUT_SHAFT`…`_PRELOAD_R` 常量)
- Test: `tests/ui/test_topology.py` 末尾追加

**Interfaces:**
- Consumes: `get_dual_pinion_scene()`、`anchor()`。
- Produces: `_render_connections()` 零魔法数;`_fmt_coord(v)`(整值输出 int 字符串)。

- [ ] **Step 1: 写失败测试**(追加)

```python
def test_connections_generated_from_scene_edges():
    """连线由 scene 边生成:18 条线、9 箭头,端点与批次1 基准一致。

    直接测 _render_connections() 输出——render_topology_html 全量里图例与
    轴向指示也含 <line>,会污染计数。
    """
    import re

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
        edge_id: tuple(float(v) for v in (x1, y1, x2, y2))
        for edge_id, x1, y1, x2, y2 in lines
    }
    assert len(rendered) == 18  # 重复 edge id 不得被 set 静默吞掉
    expected = {}
    for edge in scene.edges:
        x1, y1 = anchor(scene, edge.source)
        x2, y2 = anchor(scene, edge.target)
        expected[edge.id] = (x1, y1, x2, y2)
    assert rendered == expected


def test_topology_module_has_no_layout_constants_left():
    """坐标常量区已删净,坐标唯一来源是 scene。"""
    import epsloadpath.ui.topology as topo

    for name in ("_INPUT_SHAFT", "_WORM_SHAFT", "_RACK", "_TIE_ROD_L", "_PRELOAD_L", "_BRG_WORM_R"):
        assert not hasattr(topo, name), name
```

- [ ] **Step 2: 运行确认失败**(第二个测试挂:常量仍在)

- [ ] **Step 3: 实现**

3a. `_render_connections` 整体替换:

```python
def _fmt_coord(v: float) -> str:
    """整值坐标输出为 int 字符串,保持与批次1 渲染串一致。"""
    return str(int(v)) if float(v).is_integer() else str(v)


def _render_connections() -> str:
    """由 scene 边与端口锚点生成 SVG 连线覆盖层。

    边语义(与画布图例一致):
    - constraint 灰实线   = 支承/装配约束,无方向;
    - load      红虚线箭头 = 载荷传递,箭头指向载荷流出方向。
    """
    scene = get_dual_pinion_scene()
    lines: list[str] = []
    for edge in scene.edges:
        x1, y1 = anchor(scene, edge.source)
        x2, y2 = anchor(scene, edge.target)
        coords = (
            f'data-edge-id="{edge.id}" x1="{_fmt_coord(x1)}" y1="{_fmt_coord(y1)}" '
            f'x2="{_fmt_coord(x2)}" y2="{_fmt_coord(y2)}"'
        )
        if edge.kind == "load":
            lines.append(
                f'<line {coords} stroke="{_ACCENT}" stroke-width="1.5" '
                f'stroke-dasharray="5,4" opacity="0.85" marker-end="url(#load-arrow)"/>'
            )
        else:
            lines.append(f'<line {coords} stroke="{_BORDER}" stroke-width="1.2"/>')
    marker = (
        '<defs><marker id="load-arrow" markerWidth="7" markerHeight="7" '
        'refX="6" refY="3.5" orient="auto" markerUnits="userSpaceOnUse">'
        f'<path d="M0,0 L7,3.5 L0,7 z" fill="{_ACCENT}"/></marker></defs>'
    )
    return (
        f'<svg style="position:absolute;left:0;top:0;width:{_WIDTH}px;height:{_HEIGHT}px;'
        f'pointer-events:none;" xmlns="http://www.w3.org/2000/svg">'
        + marker + "\n".join(lines) + "</svg>"
    )
```

头部 import 补 `anchor`。

3b. 删除 `# 布局坐标系` 注释块与其中全部常量(Task 4 后渲染已不引用;若 grep 发现残余引用——如轴承渲染循环——一并改从 scene 节点取)。

- [ ] **Step 4: 运行确认通过 + 全量回归**

既有 `test_topology_connections_show_load_direction_arrows` / `test_topology_load_edges_use_orthogonal_routing` 必须原样通过。
Run: `.venv/bin/python -m pytest tests/ -q` → `0 failed`

- [ ] **Step 5: Commit**

```bash
git add src/epsloadpath/ui/topology.py tests/ui/test_topology.py
git commit -m "refactor: 连线由端口锚点生成并删除手写坐标常量"
```

---

### Task 6: 视口变换矩阵核心

**Files:**
- Modify: `src/epsloadpath/ui/workbench_layout.py`(新增 `get_viewport_matrix_js()`;`get_workbench_layout_js` 中删除旧缩放函数并接入新模块)
- Modify: `src/epsloadpath/ui/app.py`(APP_CSS:删 `--topology-fit-scale/--topology-user-scale/--topology-scale` 变量链与 `.topology-scale-frame` 的 `transform: scale(...)`;`.topology-zoom-content` 加 `transform-origin: 0 0`;`.topology-scroll-area` 改 `overflow: hidden`)
- Modify: `src/epsloadpath/ui/topology.py`(`get_topology_bind_js` 删除 `fitTopology` 与 resize 监听——fit 职责移入视口模块)
- Test: `tests/ui/test_workbench_layout.py`(改写批次1 视口断言 + 新增)、`tests/ui/test_topology.py`(改写 `test_topology_bind_js_computes_real_fit_scale`)

**Interfaces:**
- Produces: JS 全局 `window.__epsViewport = {k, tx, ty, kFit}`;`window.__epsCenterOnNode(nodeId)`;`window.__epsFitTopology()`。批次3A 命令面板依赖 `__epsCenterOnNode`。
- 旧函数删除清单(workbench_layout.py):`setUserScale`、`currentUserScale`、`currentFitScale`、`updateTopologyScaleFrame`、`centerTopologyView`、`bindTopologyPan`、`bindTopologyScrollIntent`、`bindZoom`;topology.py:`fitTopology` 与其 resize 绑定。

- [ ] **Step 1: 改写/新增测试**

`tests/ui/test_topology.py`:将 `test_topology_bind_js_computes_real_fit_scale` 整体替换为:

```python
def test_topology_bind_js_delegates_viewport_to_matrix_module():
    """点击绑定脚本不再承担 fit/缩放职责(移入视口矩阵模块)。"""
    from epsloadpath.ui.topology import get_topology_bind_js

    js = get_topology_bind_js(bridge_element_id=42)
    assert "fitTopology" not in js
    assert "--topology-fit-scale" not in js
```

`tests/ui/test_workbench_layout.py`:删除 `test_layout_js_keeps_pan_flag_in_session_storage_only`(平移标记断言并入下面新测试),追加:

```python
def test_viewport_matrix_js_implements_zoom_to_cursor_and_fit():
    """视口矩阵:光标为中心缩放公式、fit 解析解、钳制、centerOnNode。"""
    from epsloadpath.ui.workbench_layout import get_viewport_matrix_js

    js = get_viewport_matrix_js()
    assert "window.__epsViewport" in js
    assert "window.__epsCenterOnNode" in js
    assert "window.__epsFitTopology" in js
    # t' = p - (k'/k) * (p - t) 的两分量实现
    assert "px - (kNew / state.k) * (px - state.tx)" in js
    assert "py - (kNew / state.k) * (py - state.ty)" in js
    assert "Math.max(0.35, Math.min(3.0" in js
    assert "translate(" in js and "scale(" in js
    assert "ctrlKey || event.metaKey" in js
    assert "area.dataset.epsViewportBound" in js
    assert "window.__epsViewportBound" not in js
    assert "Number.isFinite(state.k)" in js
    assert "var wasFit = isAtFit()" in js and "if (wasFit) { fitView()" in js
    # 平移标记只在会话内生效
    assert "sessionStorage" in js
    assert "storage.setItem('eps.wb.topologyUserPanned'" not in js


def test_layout_js_uses_viewport_module_and_drops_css_var_chain():
    js = get_workbench_layout_js()
    assert "--topology-user-scale" not in js
    assert "--topology-scale" not in js
    assert "updateTopologyScaleFrame" not in js
```

- [ ] **Step 2: 运行确认失败**

- [ ] **Step 3: 实现 `get_viewport_matrix_js()`**(workbench_layout.py 新增;完整代码)

```python
def get_viewport_matrix_js() -> str:
    """拓扑视口变换矩阵脚本:状态 {k, tx, ty},单一 transform 应用。

    - 缩放锚点公式: t' = p − (k'/k)(p − t),p 为光标在视口容器内坐标;
    - fit: 由 world(960×800) 与容器可视尺寸解析求 k 并居中;
    - 平移: pointer 拖拽直接改 tx/ty;
    - 状态挂 window.__epsViewport,NiceGUI 全量刷新后重应用。
    """
    return """
(function() {
  var WORLD_W = 960, WORLD_H = 800, PADDING = 32;
  var area = document.querySelector('.topology-scroll-area');
  var content = document.querySelector('.topology-zoom-content');
  if (!area || !content) return;

  var state = window.__epsViewport;
  if (!state) {
    state = window.__epsViewport = { k: 1, tx: 0, ty: 0, kFit: 1, ready: false };
  }

  function clampK(value) {
    return Math.max(0.35, Math.min(3.0, value));
  }
  function stateIsFinite() {
    return Number.isFinite(state.k) && state.k > 0 &&
      Number.isFinite(state.tx) && Number.isFinite(state.ty) &&
      Number.isFinite(state.kFit) && state.kFit > 0;
  }
  function apply() {
    if (!stateIsFinite()) { fitView(); return; }
    content.style.transform =
      'translate(' + state.tx + 'px,' + state.ty + 'px) scale(' + state.k + ')';
    var badge = document.getElementById('topo-zoom-level');
    if (badge) badge.textContent = Math.round(state.k / state.kFit * 100) + '%';
  }
  function computeFit() {
    var availW = area.clientWidth - PADDING, availH = area.clientHeight - PADDING;
    if (availW <= 0 || availH <= 0) return null;
    return clampK(Math.min(availW / WORLD_W, availH / WORLD_H));
  }
  function fitView() {
    var kFit = computeFit();
    if (kFit === null) return;
    state.kFit = kFit;
    state.k = kFit;
    state.tx = (area.clientWidth - WORLD_W * kFit) / 2;
    state.ty = (area.clientHeight - WORLD_H * kFit) / 2;
    window.sessionStorage.removeItem('eps.wb.topologyUserPanned');
    apply();
  }
  function zoomAt(px, py, kNew) {
    if (!stateIsFinite() || !Number.isFinite(kNew)) { fitView(); return; }
    kNew = clampK(kNew);
    state.tx = px - (kNew / state.k) * (px - state.tx);
    state.ty = py - (kNew / state.k) * (py - state.ty);
    state.k = kNew;
    apply();
  }
  function centerZoom(factor) {
    zoomAt(area.clientWidth / 2, area.clientHeight / 2, state.k * factor);
  }
  function centerView() {
    state.tx = (area.clientWidth - WORLD_W * state.k) / 2;
    state.ty = (area.clientHeight - WORLD_H * state.k) / 2;
    window.sessionStorage.removeItem('eps.wb.topologyUserPanned');
    apply();
  }
  function isAtFit() {
    return stateIsFinite() &&
      window.sessionStorage.getItem('eps.wb.topologyUserPanned') !== '1' &&
      Math.abs(state.k - state.kFit) < 1e-9;
  }
  function handleResize() {
    var wasFit = isAtFit();
    var nextFit = computeFit();
    if (nextFit === null) return;
    if (wasFit) { fitView(); return; }
    state.kFit = nextFit;
    apply();
  }

  window.__epsFitTopology = fitView;
  window.__epsCenterOnNode = function(nodeId) {
    var el = content.querySelector('[data-node="' + nodeId + '"], [data-block="' + nodeId + '"]');
    if (!el) return;
    var wx = el.offsetLeft + el.offsetWidth / 2;
    var wy = el.offsetTop + el.offsetHeight / 2;
    state.tx = area.clientWidth / 2 - wx * state.k;
    state.ty = area.clientHeight / 2 - wy * state.k;
    apply();
  };
  window.__epsViewportActions = {
    fit: fitView,
    zoomIn: function() { centerZoom(1.25); },
    zoomOut: function() { centerZoom(1 / 1.25); },
    center: centerView
  };
  window.__epsViewportHandleResize = handleResize;  // 每次 refresh 更新为当前 DOM 闭包

  // NiceGUI refresh 会替换 area/content:按当前元素实例防重绑,禁止一次性全局门闩捕获旧 DOM。
  if (area.dataset.epsViewportBound !== '1') {
    area.dataset.epsViewportBound = '1';
    area.addEventListener('wheel', function(event) {
      if (!(event.ctrlKey || event.metaKey)) return;
      event.preventDefault();
      var rect = area.getBoundingClientRect();
      var factor = event.deltaY < 0 ? 1.12 : 1 / 1.12;
      zoomAt(event.clientX - rect.left, event.clientY - rect.top, state.k * factor);
    }, { passive: false });
    area.addEventListener('dblclick', function(event) {
      if (event.target.closest('[data-block]')) return;
      fitView();
    });
    area.addEventListener('pointerdown', function(event) {
      if (event.button !== 0) return;
      if (event.target.closest('button, [data-block], .topology-popup')) return;
      var startX = event.clientX, startY = event.clientY;
      var baseTx = state.tx, baseTy = state.ty;
      area.classList.add('is-panning');
      function move(m) {
        state.tx = baseTx + (m.clientX - startX);
        state.ty = baseTy + (m.clientY - startY);
        window.sessionStorage.setItem('eps.wb.topologyUserPanned', '1');
        apply();
      }
      function up() {
        area.classList.remove('is-panning');
        window.removeEventListener('pointermove', move);
        window.removeEventListener('pointerup', up);
        window.removeEventListener('pointercancel', up);
      }
      window.addEventListener('pointermove', move);
      window.addEventListener('pointerup', up);
      window.addEventListener('pointercancel', up);
    });
  }

  function bindButton(id, handler) {
    var button = document.getElementById(id);
    if (!button || button.dataset.epsViewportBound === '1') return;
    button.dataset.epsViewportBound = '1';
    button.addEventListener('click', handler);
  }
  bindButton('topo-zoom-in', window.__epsViewportActions.zoomIn);
  bindButton('topo-zoom-out', window.__epsViewportActions.zoomOut);
  bindButton('topo-zoom-reset', fitView);
  bindButton('topo-center', centerView);

  if (!window.__epsViewportResizeBound) {
    window.__epsViewportResizeBound = true;
    window.addEventListener('resize', function() {
      if (window.__epsViewportHandleResize) window.__epsViewportHandleResize();
    });
  }

  var panned = window.sessionStorage.getItem('eps.wb.topologyUserPanned') === '1';
  if (!state.ready || !stateIsFinite() || (!panned && Math.abs(state.k - state.kFit) < 1e-9)) {
    state.ready = true;
    fitView();
  } else {
    var kFit = computeFit();
    if (kFit !== null) state.kFit = kFit;
    apply();
  }
})();
"""
```

- [ ] **Step 4: 接线与删除**

4a. `get_workbench_layout_js` 中删除函数 `setUserScale/currentUserScale/currentFitScale/updateTopologyScaleFrame/centerTopologyView/bindTopologyPan/bindTopologyScrollIntent/bindZoom` 及其全部调用与 `numberFromStorage` 中仅为缩放服务的键(`eps.wb.topologyUserScale` 读写整体移除);其余布局函数(dock/树/折叠/resize handle)不动。
4b. app.py `render()` 中 `ui.run_javascript(get_workbench_layout_js())` 之后追加一行 `ui.run_javascript(get_viewport_matrix_js())`(import 同步);APP_CSS 按本任务 Files 清单删改;topology.py `get_topology_bind_js` 删除 `fitTopology` 函数、其初始调用与 resize 监听块(保留点击/背景绑定)。
4c. 若 `tests/ui/test_app_bind_js.py`/`test_app_smoke.py` 有对旧函数名的断言,按新结构更新断言(不回退实现)。

- [ ] **Step 5: 运行确认通过 + 全量回归**

Run: `.venv/bin/python -m pytest tests/ui/test_workbench_layout.py tests/ui/test_topology.py -q` → PASS
Run: `.venv/bin/python -m pytest tests/ -q` → PASS(数量:294 − 1 删除 + 2 新增 = 295 左右,以实际为准且 0 failed)

- [ ] **Step 6: Commit**

```bash
git add src/epsloadpath/ui/workbench_layout.py src/epsloadpath/ui/topology.py src/epsloadpath/ui/app.py tests/ui/test_workbench_layout.py tests/ui/test_topology.py
git commit -m "feat: 视口变换矩阵与光标为中心缩放"
```

---

### Task 7: F 键 fit 与视口收尾

**Files:**
- Modify: `src/epsloadpath/ui/workbench_layout.py`(`get_viewport_matrix_js` 内追加键绑定)
- Test: `tests/ui/test_workbench_layout.py`

**Interfaces:**
- Consumes: Task 6 的 `fitView`。
- Produces: `F` 键 fit(输入框聚焦时旁路)。批次3A 快捷键任务在此基础上扩展。

- [ ] **Step 1: 写失败测试**

```python
def test_viewport_binds_fit_key_with_input_bypass():
    from epsloadpath.ui.workbench_layout import get_viewport_matrix_js

    js = get_viewport_matrix_js()
    assert "event.key === 'f' || event.key === 'F'" in js
    assert "INPUT" in js and "TEXTAREA" in js and "SELECT" in js
```

- [ ] **Step 2: 确认失败 → 实现**

在 `get_viewport_matrix_js` 末尾追加“全局监听一次、处理器每次 refresh 更新”的动态路由,不得捕获首屏旧 DOM:

```js
    window.__epsViewportKeyHandler = function(event) {
      var tag = event.target && event.target.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' ||
          (event.target && event.target.isContentEditable)) return;
      if ((event.key === 'f' || event.key === 'F') && window.__epsViewportActions) {
        window.__epsViewportActions.fit();
      }
    };
    if (!window.__epsViewportKeyBound) {
      window.__epsViewportKeyBound = true;
      document.addEventListener('keydown', function(event) {
        if (window.__epsViewportKeyHandler) window.__epsViewportKeyHandler(event);
      });
    }
```

- [ ] **Step 3: 通过 + 全量回归 + commit**

```bash
git add src/epsloadpath/ui/workbench_layout.py tests/ui/test_workbench_layout.py
git commit -m "feat: F 键适配视图与输入框旁路"
```

---

### Task 8: 纯 SVG 导出器与导出按钮

**Files:**
- Create: `src/epsloadpath/ui/topology_svg_export.py`
- Modify: `src/epsloadpath/ui/app.py`(导出 tab `dock-actions` 追加按钮,位于「导出 Watch CSV」之后,约 app.py:1397)
- Test: `tests/ui/test_topology_svg_export.py`(新建)

**Interfaces:**
- Consumes: `get_dual_pinion_scene()`、`anchor()`、`build_dual_topology_block_values`。
- Produces: `export_topology_svg(scene, values, warning_flags=None) -> str`(自包含 SVG 文本)。

- [ ] **Step 1: 写失败测试**(新建文件)

```python
"""纯 SVG 拓扑导出器测试。"""
from dataclasses import replace
import xml.etree.ElementTree as ET

from epsloadpath.ui.topology_model import get_dual_pinion_scene
from epsloadpath.ui.topology_svg_export import export_topology_svg


def test_export_is_wellformed_and_complete():
    """导出为合法 XML,含全部节点标签与 9 条载荷箭头线。"""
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
    ET.fromstring(svg)  # 不抛
    assert "输入&amp;A&lt;1&gt;" in svg
    assert "F&lt;&amp;" in svg
```

- [ ] **Step 2: 确认失败 → 实现**(新建 `topology_svg_export.py`)

```python
"""拓扑纯 SVG 导出器:由 scene 生成自包含 SVG,用于报告/分享,无交互。

与画布渲染共享同一 scene 与锚点,不要求像素级一致,要求结构、数值、边语义完整。
"""
from __future__ import annotations

from html import escape

from epsloadpath.ui.topology import _format_value  # 千分位规则与画布一致
from epsloadpath.ui.topology_model import TopologyScene, anchor, validate_scene

_ACCENT = "#cc0000"
_BORDER = "#d0ccc6"
_TEXT = "#000000"


def export_topology_svg(
    scene: TopologyScene,
    values: dict[str, dict[str, float]] | None = None,
    warning_flags: dict[str, bool] | None = None,
) -> str:
    """场景 → 自包含 SVG 文本。values 按 block_id 提供 {字段: 数值}。"""
    validate_scene(scene)
    values = values or {}
    flags = warning_flags or {}
    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {int(scene.world_width)} {int(scene.world_height)}" '
        f'font-family="sans-serif">',
        '<defs><marker id="exp-load-arrow" markerWidth="7" markerHeight="7" '
        'refX="6" refY="3.5" orient="auto" markerUnits="userSpaceOnUse">'
        f'<path d="M0,0 L7,3.5 L0,7 z" fill="{_ACCENT}"/></marker></defs>',
        f'<rect x="0" y="0" width="{int(scene.world_width)}" height="{int(scene.world_height)}" fill="#f2f0ed"/>',
    ]
    for edge in scene.edges:
        x1, y1 = anchor(scene, edge.source)
        x2, y2 = anchor(scene, edge.target)
        if edge.kind == "load":
            parts.append(
                f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{_ACCENT}" '
                f'stroke-width="1.5" stroke-dasharray="5,4" marker-end="url(#exp-load-arrow)"/>'
            )
        else:
            parts.append(
                f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{_BORDER}" stroke-width="1.2"/>'
            )
    for node in scene.nodes:
        cx = node.x + node.width / 2
        if node.kind == "bearing":
            r = node.width / 2
            parts.append(
                f'<circle cx="{cx}" cy="{node.y + r}" r="{r - 4}" fill="none" stroke="{_BORDER}" stroke-width="1.5"/>'
            )
            parts.append(
                f'<text x="{cx}" y="{node.y + node.height + 10}" text-anchor="middle" '
                f'font-size="8" fill="{_TEXT}">{escape(node.label_cn)}</text>'
            )
            continue
        fill = "#ffffff" if node.kind != "mesh" else "none"
        stroke = _ACCENT if node.kind == "mesh" else _BORDER
        parts.append(
            f'<rect x="{node.x}" y="{node.y}" width="{node.width}" height="{node.height}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{cx}" y="{node.y + 16}" text-anchor="middle" font-size="11" '
            f'font-weight="bold" fill="{_TEXT}">{escape(node.label_cn)}</text>'
        )
        block_values = values.get(node.block_id or "", {})
        for i, (field, value) in enumerate(sorted(block_values.items())):
            parts.append(
                f'<text x="{cx}" y="{node.y + 32 + i * 12}" text-anchor="middle" '
                f'font-size="10" fill="{_ACCENT}">{escape(str(field))}: {_format_value(value)}</text>'
            )
        if flags.get(node.block_id or ""):
            parts.append(
                f'<circle cx="{node.x + node.width - 6}" cy="{node.y + 6}" r="6" fill="#d4a843"/>'
                f'<text x="{node.x + node.width - 6}" y="{node.y + 9}" text-anchor="middle" '
                'font-size="8" fill="#fff">!</text>'
            )
    parts.append("</svg>")
    return "".join(parts)
```

- [ ] **Step 3: app.py 接线**

导出 tab `dock-actions` 内(「导出 Watch CSV」按钮之后)追加,并在同文件补 `_download_topology_svg` 回调(仿既有 `_download_markdown` 的 `ui.download` 用法):

```python
                    ui.button("导出拓扑 SVG", on_click=_download_topology_svg).props(
                        "outline dense size=sm color=grey-8"
                    )
```

```python
        def _download_topology_svg() -> None:
            state = state_holder["state"]
            values = (
                build_dual_topology_block_values(state.dual_result)
                if state.dual_result is not None
                else {}
            )
            flags = (
                build_block_warning_flags(state.dual_input_data, state.dual_result)
                if state.dual_result is not None
                else {}
            )
            svg = export_topology_svg(get_dual_pinion_scene(), values, flags)
            ui.download(svg.encode("utf-8"), "eps-topology.svg")
```

(import 块补 `export_topology_svg`、`get_dual_pinion_scene`;回调定义位置与既有 `_download_markdown` 同层。)

- [ ] **Step 4: 通过 + 全量回归 + commit**

```bash
git add src/epsloadpath/ui/topology_svg_export.py src/epsloadpath/ui/app.py tests/ui/test_topology_svg_export.py
git commit -m "feat: 拓扑纯 SVG 导出器与导出按钮"
```

---

### Task 9: 轴局部坐标系显性化

**Files:**
- Modify: `src/epsloadpath/ui/topology.py`(新增 `_render_axis_indicators()`,接入 `render_topology_html` parts)
- Modify: `src/epsloadpath/ui/topology_interaction.py`(新增 `FRAME_NOTES`;`DetailModel` 增加可选 `frame_note` 字段;轴/轴承 detail 构建时填入)
- Modify: `src/epsloadpath/ui/app.py`(`_render_detail_content_sections` 的 out tab 顶部渲染 frame_note;Fx/Fy/Fz 行加 title tooltip)
- Create: `docs/formulas/shaft-local-frames.md`
- Test: `tests/ui/test_topology.py`、`tests/ui/test_topology_interaction.py`

**Interfaces:**
- Consumes: scene(轴节点 vertical 标志)。
- Produces: `FRAME_NOTES: dict[str, str]`;`DetailModel.frame_note: str | None`。

- [ ] **Step 1: 写失败测试**

`tests/ui/test_topology.py` 追加:

```python
def test_axis_indicators_rendered_for_shafts():
    """三根轴各有一个局部系轴向指示(x=轴向),方向随轴取向;单一 SVG 承载避免 marker id 重复。"""
    html = render_topology_html({})
    assert html.count('data-frame-axis="1"') == 1
    assert html.count("data-axis-for=") == 3
    assert "x 轴向" in html
```

`tests/ui/test_topology_interaction.py` 追加:

```python
def test_frame_notes_attached_to_shaft_and_bearing_details(minimal_dual_pinion_input):
    from epsloadpath.ui.topology_interaction import FRAME_NOTES, build_dual_detail_model, build_dual_pinion_result

    assert set(FRAME_NOTES) >= {"input_pinion_shaft", "worm_shaft", "wheel_shaft"}
    result = build_dual_pinion_result(minimal_dual_pinion_input)
    detail = build_dual_detail_model("worm_shaft", minimal_dual_pinion_input, result)
    assert detail.frame_note is not None
    assert "x=轴向" in detail.frame_note
```

- [ ] **Step 2: 确认失败 → 实现**

2a. topology.py 新增(`_render_legend` 之后),并把 `_render_axis_indicators(),` 插入 `render_topology_html` parts 列表(`_render_legend(),` 之后):

```python
def _render_axis_indicators() -> str:
    """三根轴的局部系 x(轴向)指示,方向随轴取向;单一 SVG 承载(marker id 不重复)。"""
    scene = get_dual_pinion_scene()
    shaft_ids = ("input_pinion_shaft", "worm_shaft", "wheel_shaft")
    nodes = {n.id: n for n in scene.nodes}
    groups: list[str] = []
    for shaft_id in shaft_ids:
        n = nodes[shaft_id]
        if n.vertical:
            x, y = n.x + n.width + 8, n.y + 12
            line = f'<line x1="{x}" y1="{y}" x2="{x}" y2="{y + 26}" stroke="#888" stroke-width="1" marker-end="url(#axis-arrow)"/>'
            label = f'<text x="{x + 4}" y="{y + 18}" font-size="8" fill="#888">x 轴向</text>'
        else:
            x, y = n.x + 12, n.y - 10
            line = f'<line x1="{x}" y1="{y}" x2="{x + 26}" y2="{y}" stroke="#888" stroke-width="1" marker-end="url(#axis-arrow)"/>'
            label = f'<text x="{x}" y="{y - 4}" font-size="8" fill="#888">x 轴向</text>'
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
```

2b. topology_interaction.py 新增(BLOCK_TITLES 之后):

```python
FRAME_NOTES: dict[str, str] = {
    "input_pinion_shaft": "局部系: x=轴向(沿轴线向下), y=切向, z=径向。反力 Fx/Fy/Fz 均在本轴局部系。",
    "worm_shaft": "局部系: x=轴向(沿轴线向右), y=切向, z=径向。蜗杆切向=蜗轮轴向(坐标旋转 90°)。",
    "wheel_shaft": "局部系: x=轴向(沿轴线向下), y=切向, z=径向。反力 Fx/Fy/Fz 均在本轴局部系。",
}
```

`DetailModel` dataclass 增加字段 `frame_note: str | None = None`(放最后,带默认);`build_dual_detail_model` 与现有 `_build_dual_reaction_detail_model` 返回前用 `FRAME_NOTES.get(block_id)`(轴承用其承载轴:`BEARING_WATCH_MAP[block_id][0]`)填入。

2c. app.py `_render_detail_content_sections`:out tab 容器开头,若 `detail_model.frame_note` 非空则渲染:

```python
        frame_html = (
            f'<div class="detail-frame-note">{escape(detail_model.frame_note)}</div>'
            if detail_model.frame_note
            else ""
        )
```

APP_CSS 追加:

```css
.detail-frame-note {
  font-size: 10px;
  color: #888888;
  border-left: 2px solid #d0ccc6;
  padding: 4px 8px;
  margin-bottom: 8px;
}
```

`_render_detail_output_rows` 中 label 为 `Fx/Fy/Fz` 的行,label span 加 `title="x=轴向 / y=切向 / z=径向（该轴局部系）"`。

2d. 写 `docs/formulas/shaft-local-frames.md`:局部系定义(x=轴向/y=切向/z=径向)、三根轴的正方向约定(与 2b 文案一致)、蜗杆-蜗轮 90° 坐标旋转关系(交叉引用 `worm_gear_forces.md` 力传递表)、Fx/Fy/Fz 与 UI 显示的对应关系。

- [ ] **Step 3: 通过 + 全量回归 + commit**

```bash
git add src/epsloadpath/ui/topology.py src/epsloadpath/ui/topology_interaction.py src/epsloadpath/ui/app.py docs/formulas/shaft-local-frames.md tests/ui/test_topology.py tests/ui/test_topology_interaction.py
git commit -m "feat: 轴局部坐标系显性化(轴向指示/tooltip/frame_note/文档)"
```

---

### Task 10: 轴承校核推导与 warnings 上抛徽章

**Files:**
- Modify: `src/epsloadpath/schemas/inputs.py`(`BearingSpec` 增加 `designation: str | None = None`)
- Modify: `src/epsloadpath/ui/presets.py`(默认示例参数:蜗杆轴/助力轴 4 个轴承填 `designation="6205"`;输入小齿轮轴留空)
- Modify: `src/epsloadpath/ui/topology_interaction.py`(新增 `build_bearing_check_results`;扩展 `build_block_warning_flags`;扩展现有 `_build_dual_reaction_detail_model` 的 S0/L10h 与警告)
- Modify: `src/epsloadpath/ui/app.py`(轴承详情渲染 S0/L10h/警告;不在此处构造默认输入)
- Test: `tests/ui/test_topology_interaction.py`、`tests/ui/test_presets.py`

**Interfaces:**
- Consumes: `modules/bearing.py` 的 `BearingBlock.calculate({"reaction": BearingReaction, "speed_rpm": float | None, "config": {"designation": str}})`;`BEARING_WATCH_MAP`(轴承节点 id → (轴 block, reaction 端口))。
- Produces: `build_bearing_check_results(input_data, result) -> dict[str, BlockResult]`(键=轴承节点 id,仅含有型号的轴承);`build_block_warning_flags` 新增上抛;轴承节点 id → BearingSpec 映射 `_BEARING_SPEC_MAP`。

- [ ] **Step 1: 写失败测试**

```python
def test_bearing_check_results_only_for_designated_bearings(minimal_dual_pinion_input):
    """有型号的轴承产出校核结果;未填型号的跳过。"""
    from epsloadpath.ui.topology_interaction import build_bearing_check_results, build_dual_pinion_result

    data = minimal_dual_pinion_input.model_copy(deep=True)
    data.worm_support.left_bearing.designation = "6205"
    result = build_dual_pinion_result(data)

    checks = build_bearing_check_results(data, result)
    assert "brg_worm_L" in checks
    assert "brg_worm_R" not in checks
    assert "S0" in checks["brg_worm_L"].outputs
    assert checks["brg_worm_L"].outputs["L10h"] is not None  # motor_speed_rpm=1500

    static_data = data.model_copy(deep=True)
    static_data.motor_speed_rpm = 0.0
    static_checks = build_bearing_check_results(static_data, build_dual_pinion_result(static_data))
    assert static_checks["brg_worm_L"].outputs["L10h"] is None

    data.wheel_support.left_bearing.designation = "6205"
    checks = build_bearing_check_results(data, result)
    assert checks["brg_wheel_L"].outputs["L10h"] is None  # 当前 graph 不传播助力轴转速


def test_bearing_warnings_roll_up_to_carrier_shaft_badge(minimal_dual_pinion_input):
    """轴承警告上抛到承载轴徽章;轴承节点自身不挂。"""
    from epsloadpath.ui.topology_interaction import build_block_warning_flags, build_dual_pinion_result

    data = minimal_dual_pinion_input.model_copy(deep=True)
    data.worm_support.left_bearing.designation = "6205"
    data.motor_torque_Nm = 200.0  # graph 真正的蜗杆扭矩入口;worm_mesh.torque_input_Nm 会被剔除
    result = build_dual_pinion_result(data)

    flags = build_block_warning_flags(data, result)
    assert flags["worm_shaft"] is True
    assert flags.get("brg_worm_L") is not True
```

(先用实际 `S0` 输出锁定能稳定触发的最小 torque,再把数值写死;不得改错字段或放宽断言。)

- [ ] **Step 2: 确认失败 → 实现**

2a. `BearingSpec` 增加可选字段(schemas/inputs.py):

```python
class BearingSpec(BaseModel):
    """轴承定义。"""

    name: str
    position_x_mm: float
    designation: str | None = None  # 轴承型号(参数库键);为空则跳过校核推导
```

2b. topology_interaction.py 新增:

```python
_BEARING_SPEC_MAP: dict[str, tuple[str, str]] = {
    "input_brg_upper": ("input_pinion_support", "left_bearing"),
    "input_brg_lower": ("input_pinion_support", "right_bearing"),
    "brg_worm_L": ("worm_support", "left_bearing"),
    "brg_worm_R": ("worm_support", "right_bearing"),
    "brg_wheel_L": ("wheel_support", "left_bearing"),
    "brg_wheel_R": ("wheel_support", "right_bearing"),
}

_BEARING_SPEED_MAP: dict[str, tuple[str, str] | None] = {
    "input_brg_upper": None,
    "input_brg_lower": None,
    "brg_worm_L": ("motor", "output_speed_rpm"),
    "brg_worm_R": ("motor", "output_speed_rpm"),
    "brg_wheel_L": None,  # 当前 WormGearMeshBlock 无转速输出,不得伪用 motor speed
    "brg_wheel_R": None,
}


def build_bearing_check_results(
    input_data: DualPinionInput,
    result: DualPinionResult | dict[str, BlockResult],
) -> dict[str, BlockResult]:
    """对有型号的轴承调用核心 BearingBlock 推导校核(UI 层只接线,计算在 modules/bearing.py)。"""
    from epsloadpath.modules.bearing import BearingBlock

    block_results = build_dual_pinion_block_results(input_data, result)
    checks: dict[str, BlockResult] = {}
    block = BearingBlock()
    for node_id, (support_attr, bearing_attr) in _BEARING_SPEC_MAP.items():
        spec = getattr(getattr(input_data, support_attr), bearing_attr)
        if spec.designation is None:
            continue
        shaft_id, reaction_port = BEARING_WATCH_MAP[node_id]
        reaction = block_results[shaft_id].outputs[reaction_port]
        bearing_inputs = {"reaction": reaction, "config": {"designation": spec.designation}}
        speed_source = _BEARING_SPEED_MAP[node_id]
        if speed_source is not None:
            speed_block, speed_port = speed_source
            bearing_inputs["speed_rpm"] = block_results[speed_block].outputs[speed_port]
        checks[node_id] = block.calculate(bearing_inputs)
    return checks
```

2c. `build_block_warning_flags` 在返回前追加上抛(签名不变):

```python
    for node_id, check in build_bearing_check_results(input_data, result).items():
        bearing_checks = check.outputs.get("checks")
        if isinstance(bearing_checks, dict) and bearing_checks.get("warnings"):
            shaft_id, _ = BEARING_WATCH_MAP[node_id]
            flags[shaft_id] = True
    return flags
```

2d. 扩展现有 `_build_dual_reaction_detail_model`:有校核结果时追加 S0 与 L10h 展示(`watch_item=None`;当前 `PopupField`/`DrawerOutputRow` 已是 Optional,不要重复改类型)。L10h 为 `None` 时:蜗杆轴且 motor speed=0 显示 `—（静态工况无寿命小时数）`,其余无速度源显示 `—（当前模型无轴转速）`;把 `checks.warnings` 放入 `DetailModel` 新增的 `check_warnings: list[str]`(默认空),由 app.py 详情「校核报警」区渲染。来源文案保留 `BRG·L/R/U`。

2e. 默认示例参数:在 `ui/presets.py:build_default_stage1_input()` 的 `worm_support`/`wheel_support` 四个 `BearingSpec(...)` 加 `designation="6205"`;`build_default_dual_pinion_extras()` 的 `input_pinion_support` 不填。`tests/ui/test_presets.py` 精确断言四个型号与输入轴两个 `None`。

- [ ] **Step 3: 通过 + 全量回归 + commit**

Run: `.venv/bin/python -m pytest tests/ -q` → PASS(注意:2e 改默认参数后若既有快照类测试受影响——如 serialize 断言——按新字段更新断言)

```bash
git add src/epsloadpath/schemas/inputs.py src/epsloadpath/ui/presets.py src/epsloadpath/ui/topology_interaction.py src/epsloadpath/ui/app.py tests/ui/test_topology_interaction.py tests/ui/test_presets.py
git commit -m "feat: 轴承校核推导与警告上抛承载轴徽章"
```

---

### Task 11: 批次2 整体回归与冒烟验证

**Files:**
- Create: `docs/reports/2026-07-11-stage2-coordinate-system.md`

- [ ] **Step 1: 全量回归** `.venv/bin/python -m pytest tests/ -q` → 0 failed

- [ ] **Step 2: 浏览器冒烟**(启动:`PYTHONPATH=src .venv/bin/python -m epsloadpath.ui.app`)

1. Ctrl/⌘+滚轮缩放:光标下节点缩放前后不漂移;
2. `F` 键 / 双击空白 / 「重置」→ fit 且居中;缩放百分比 100%;
3. 拖拽平移流畅;刷新(同标签)平移保持;新标签自动 fit;
4. 工具条 +/− 步进,「居中」保持 k 只回中心;
5. 三根轴的 `x 轴向` 指示可见且随缩放平移变换;
6. 轴承(如 BRG WORM L)详情:S0/L10h 行可见;默认 UI 的 motor speed=0 时蜗杆轴显示静态 N/A,助力轴显示无转速源 N/A;fixture/API 正速度测试证明蜗杆轴 L10h 可计算;Fx/Fy/Fz 悬停出现局部系 tooltip;轴详情顶部 frame_note 可见;
7. 抬高电机/蜗杆输入扭矩(`motor_torque_Nm` 对应表单字段,先按测试锁定值)→ 承载轴出现黄色「!」徽章(真实数据源验证);恢复示例;
8. 「导出拓扑 SVG」下载文件并用浏览器打开确认完整;
9. 窗口缩放无横向溢出。

- [ ] **Step 3: 写验收报告 + commit**

报告含:任务清单对照 spec 验收标准逐条勾选、冒烟结果、遗留问题、批次3 入口。

```bash
git add docs/reports/2026-07-11-stage2-coordinate-system.md
git commit -m "docs: 批次2 坐标系统重构验收报告"
```

---

## 执行注意事项

1. **任务顺序**:1→2→3→4→5 严格串行(数据模型→场景→坐标→连线);6→7 串行;8/9/10 相互独立但都依赖 5(共享 topology.py,仍串行执行避免冲突);11 收尾。
2. **parity 神圣**:Task 3 端点表与 Task 5 渲染断言是本批次的安全网,任何「差一点」都是实现错误,不得改基准迁就实现。
3. **既有测试改写白名单**:仅 Task 6 明确列出的视口断言允许改写;其余既有断言不得弱化。测试总数以实施时实际收集为准。
4. **开工前校准**:各任务引用的行号会随前序任务漂移,以函数名/字符串锚点定位;发现锚点消失即 BLOCKED 上报,不猜。
