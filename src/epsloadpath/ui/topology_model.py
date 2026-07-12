"""拓扑场景世界坐标数据模型。

节点、端口和边的纯数据定义与锚点解析，不依赖任何 UI 框架。
世界坐标系：原点画布左上角，x 向右，y 向下，单位为画布像素（960×800）。
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import math


class SceneError(ValueError):
    """场景定义错误（重复 id、悬空引用或非法字段）。"""


@dataclass(frozen=True, slots=True)
class PortSpec:
    """节点端口：连线的锚点定义。"""

    id: str
    side: str
    offset: float
    kind: str


@dataclass(frozen=True, slots=True)
class NodeSpec:
    """拓扑节点（世界坐标，左上角原点）。"""

    id: str
    kind: str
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
    """连线：source/target 为 :class:`PortSpec` 的 id。"""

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


_NODE_KINDS = frozenset({"card", "bearing", "mesh"})
_PORT_SIDES = frozenset({"left", "right", "top", "bottom"})
_PORT_KINDS = frozenset({"load", "support", "frame"})
_EDGE_KINDS = frozenset({"load", "constraint"})


def _finite_number(value: object, label: str) -> float:
    """验证数值为有限实数，拒绝 Python ``bool`` 的弱类型行为。"""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SceneError(f"{label} 必须是数值")
    number = float(value)
    if not math.isfinite(number):
        raise SceneError(f"{label} 必须是有限数")
    return number


def _nonempty_string(value: object, label: str) -> str:
    """验证字段为非空字符串，不接受隐式强转。"""
    if not isinstance(value, str) or not value:
        raise SceneError(f"{label} 必须是非空字符串")
    return value


def _port_index(scene: TopologyScene) -> dict[str, tuple[NodeSpec, PortSpec]]:
    """建立端口索引；调用方应先通过 :func:`validate_scene` 校验场景。"""
    index: dict[str, tuple[NodeSpec, PortSpec]] = {}
    for node in scene.nodes:
        for port in node.ports:
            index[port.id] = (node, port)
    return index


def validate_scene(scene: TopologyScene) -> None:
    """严格校验场景领域约束；违规抛出 :class:`SceneError`。"""
    if not isinstance(scene, TopologyScene):
        raise SceneError("场景必须是 TopologyScene")
    if not isinstance(scene.nodes, tuple) or not isinstance(scene.edges, tuple):
        raise SceneError("场景 nodes 与 edges 必须是 tuple")
    if _finite_number(scene.world_width, "world_width") <= 0:
        raise SceneError("场景 world 尺寸必须为正")
    if _finite_number(scene.world_height, "world_height") <= 0:
        raise SceneError("场景 world 尺寸必须为正")

    node_ids: list[str] = []
    port_ids: list[str] = []
    for node in scene.nodes:
        if not isinstance(node, NodeSpec):
            raise SceneError("场景节点必须是 NodeSpec")
        node_ids.append(_nonempty_string(node.id, "节点 id"))
        if node.kind not in _NODE_KINDS:
            raise SceneError(f"节点 {node.id} 的 kind 非法: {node.kind}")
        if not isinstance(node.label_cn, str) or not isinstance(node.label_en, str):
            raise SceneError(f"节点 {node.id} 的 label 必须是字符串")
        if node.block_id is not None:
            _nonempty_string(node.block_id, f"节点 {node.id} 的 block_id")
        if type(node.vertical) is not bool:
            raise SceneError(f"节点 {node.id} 的 vertical 必须是 bool")
        if not isinstance(node.ports, tuple):
            raise SceneError(f"节点 {node.id} 的 ports 必须是 tuple")
        for name, value in (
            ("x", node.x),
            ("y", node.y),
            ("width", node.width),
            ("height", node.height),
        ):
            number = _finite_number(value, f"节点 {node.id}.{name}")
            if name in {"width", "height"} and number <= 0:
                raise SceneError(f"节点 {node.id} 尺寸必须为正")
        for port in node.ports:
            if not isinstance(port, PortSpec):
                raise SceneError(f"节点 {node.id} 的端口必须是 PortSpec")
            port_ids.append(_nonempty_string(port.id, "端口 id"))
            if port.side not in _PORT_SIDES:
                raise SceneError(f"端口 {port.id} 的 side 非法: {port.side}")
            if port.kind not in _PORT_KINDS:
                raise SceneError(f"端口 {port.id} 的 kind 非法: {port.kind}")
            offset = _finite_number(port.offset, f"端口 {port.id}.offset")
            if not 0.0 <= offset <= 1.0:
                raise SceneError(f"端口 {port.id} 的 offset 必须位于 [0, 1]")

    if len(node_ids) != len(set(node_ids)):
        raise SceneError("场景中存在重复的节点 id")
    if len(port_ids) != len(set(port_ids)):
        raise SceneError("场景中存在重复的端口 id")

    edge_ids: list[str] = []
    known_ports = set(port_ids)
    for edge in scene.edges:
        if not isinstance(edge, EdgeSpec):
            raise SceneError("场景边必须是 EdgeSpec")
        edge_ids.append(_nonempty_string(edge.id, "边 id"))
        if edge.kind not in _EDGE_KINDS:
            raise SceneError(f"边 {edge.id} 的 kind 非法: {edge.kind}")
        for ref in (edge.source, edge.target):
            _nonempty_string(ref, f"边 {edge.id} 的端口引用")
            if ref not in known_ports:
                raise SceneError(f"边 {edge.id} 引用了不存在的端口: {ref}")
    if len(edge_ids) != len(set(edge_ids)):
        raise SceneError("场景中存在重复的边 id")


def anchor(scene: TopologyScene, port_id: str) -> tuple[float, float]:
    """解析端口的世界坐标锚点；未知端口抛出 :class:`SceneError`。"""
    if not isinstance(port_id, str):
        raise SceneError("端口 id 必须是字符串")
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


SCENE_JSON_VERSION = 1


def scene_to_json(scene: TopologyScene) -> str:
    """场景序列化为 JSON，携带版本字段以支持后续兼容策略。"""
    validate_scene(scene)
    payload = {
        "version": SCENE_JSON_VERSION,
        "world": {"width": scene.world_width, "height": scene.world_height},
        "nodes": [
            {
                "id": node.id,
                "kind": node.kind,
                "x": node.x,
                "y": node.y,
                "width": node.width,
                "height": node.height,
                "label_cn": node.label_cn,
                "label_en": node.label_en,
                "block_id": node.block_id,
                "vertical": node.vertical,
                "ports": [
                    {
                        "id": port.id,
                        "side": port.side,
                        "offset": port.offset,
                        "kind": port.kind,
                    }
                    for port in node.ports
                ],
            }
            for node in scene.nodes
        ],
        "edges": [
            {
                "id": edge.id,
                "source": edge.source,
                "target": edge.target,
                "kind": edge.kind,
            }
            for edge in scene.edges
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False)


def scene_from_json(text: str) -> TopologyScene:
    """从 JSON 恢复场景；版本、结构或领域约束非法均抛出 ``SceneError``。"""
    if not isinstance(text, str):
        raise SceneError("场景 JSON 必须是字符串")
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SceneError(f"场景 JSON 解析失败: {exc}") from exc
    if not isinstance(payload, dict):
        raise SceneError("场景 JSON 根节点必须是对象")
    version = payload.get("version")
    if type(version) is not int or version != SCENE_JSON_VERSION:
        raise SceneError(f"场景 JSON 版本不受支持: {version!r}")
    try:
        world = payload["world"]
        raw_nodes = payload["nodes"]
        raw_edges = payload["edges"]
        if not isinstance(world, dict):
            raise TypeError("world 必须是对象")
        if not isinstance(raw_nodes, list) or not isinstance(raw_edges, list):
            raise TypeError("nodes/edges 必须是数组")
        nodes = tuple(
            NodeSpec(
                id=node["id"],
                kind=node["kind"],
                x=node["x"],
                y=node["y"],
                width=node["width"],
                height=node["height"],
                label_cn=node["label_cn"],
                label_en=node.get("label_en", ""),
                block_id=node.get("block_id"),
                vertical=node.get("vertical", False),
                ports=tuple(
                    PortSpec(
                        id=port["id"],
                        side=port["side"],
                        offset=port["offset"],
                        kind=port["kind"],
                    )
                    for port in node.get("ports", [])
                ),
            )
            for node in raw_nodes
        )
        edges = tuple(
            EdgeSpec(
                id=edge["id"],
                source=edge["source"],
                target=edge["target"],
                kind=edge["kind"],
            )
            for edge in raw_edges
        )
        scene = TopologyScene(
            nodes=nodes,
            edges=edges,
            world_width=world["width"],
            world_height=world["height"],
        )
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        raise SceneError(f"场景 JSON 结构不完整: {exc}") from exc
    validate_scene(scene)
    return scene
