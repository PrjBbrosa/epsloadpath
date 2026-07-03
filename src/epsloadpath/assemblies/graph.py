"""DAG 拓扑管理和执行器。"""

from typing import Any

from pydantic import BaseModel

from epsloadpath.core.block import BlockBase, BlockResult
from epsloadpath.core.errors import PortMismatchError
from epsloadpath.core.ports import PortDirection


class Connection(BaseModel):
    """Block 间的连接定义。"""
    from_block: str
    from_port: str
    to_block: str
    to_port: str
    merge_as_list: bool = False  # True 时多个连接合并为列表


class AssemblyGraph:
    """DAG 装配图。"""

    def __init__(self) -> None:
        self._blocks: dict[str, BlockBase] = {}
        self._connections: list[Connection] = []
        self._static_inputs: dict[str, dict[str, Any]] = {}

    def add_block(self, block_id: str, block: BlockBase) -> None:
        self._blocks[block_id] = block

    def add_connection(self, connection: Connection) -> None:
        self._validate_connection(connection)
        self._connections.append(connection)

    def _validate_connection(self, connection: Connection) -> None:
        """校验两端已注册 block 的端口兼容性。"""
        if connection.from_block not in self._blocks:
            raise PortMismatchError(f"连接起点 block 未注册: {connection.from_block}")
        if connection.to_block not in self._blocks:
            raise PortMismatchError(f"连接终点 block 未注册: {connection.to_block}")

        from_block = self._blocks[connection.from_block]
        to_block = self._blocks[connection.to_block]
        from_port = from_block.get_port(connection.from_port)
        to_port = to_block.get_port(connection.to_port)

        if from_port is None:
            raise PortMismatchError(
                f"连接端口不存在: {connection.from_block}.{connection.from_port}"
            )
        if to_port is None:
            raise PortMismatchError(
                f"连接端口不存在: {connection.to_block}.{connection.to_port}"
            )
        if from_port.direction != PortDirection.OUT or to_port.direction != PortDirection.IN:
            raise PortMismatchError(
                "端口方向不匹配: "
                f"{connection.from_block}.{connection.from_port}({from_port.direction}) -> "
                f"{connection.to_block}.{connection.to_port}({to_port.direction})"
            )
        if not from_port.can_connect_to(to_port):
            raise PortMismatchError(
                "端口类型不匹配: "
                f"{connection.from_block}.{connection.from_port}({from_port.quantity}) -> "
                f"{connection.to_block}.{connection.to_port}({to_port.quantity})"
            )
        if connection.merge_as_list and not to_port.allow_multiple:
            raise PortMismatchError(
                "merge_as_list 只能连接到 allow_multiple=True 的目标端口: "
                f"{connection.to_block}.{connection.to_port}"
            )
        if to_port.allow_multiple and not connection.merge_as_list:
            raise PortMismatchError(
                "allow_multiple=True 的目标端口必须使用 merge_as_list=True: "
                f"{connection.to_block}.{connection.to_port}"
            )
        if not to_port.allow_multiple:
            for existing in self._connections:
                if (
                    existing.to_block == connection.to_block
                    and existing.to_port == connection.to_port
                ):
                    raise PortMismatchError(
                        "目标端口已有连接，非多路端口不能重复连接: "
                        f"{connection.to_block}.{connection.to_port}"
                    )

    def set_input(self, block_id: str, port_name: str, value: Any) -> None:
        """设置静态输入（不来自其他 block 的值）。"""
        self._static_inputs.setdefault(block_id, {})[port_name] = value

    def execute(self) -> dict[str, BlockResult]:
        """按拓扑排序执行所有 block，返回每个 block 的结果。"""
        order = self._topological_sort()
        results: dict[str, BlockResult] = {}

        for block_id in order:
            block = self._blocks[block_id]
            inputs = {
                name: list(value) if isinstance(value, list) else value
                for name, value in self._static_inputs.get(block_id, {}).items()
            }

            # 从已执行的上游 block 获取输入
            for conn in self._connections:
                if conn.to_block == block_id:
                    upstream_result = results[conn.from_block]
                    value = upstream_result.outputs[conn.from_port]
                    if conn.merge_as_list:
                        inputs.setdefault(conn.to_port, []).append(value)
                    else:
                        inputs[conn.to_port] = value

            results[block_id] = block.calculate(inputs)

        return results

    def _topological_sort(self) -> list[str]:
        """Kahn 算法拓扑排序。"""
        in_degree: dict[str, int] = {bid: 0 for bid in self._blocks}
        for conn in self._connections:
            in_degree[conn.to_block] += 1

        queue = [bid for bid, deg in in_degree.items() if deg == 0]
        order: list[str] = []

        while queue:
            node = queue.pop(0)
            order.append(node)
            for conn in self._connections:
                if conn.from_block == node:
                    in_degree[conn.to_block] -= 1
                    if in_degree[conn.to_block] == 0:
                        queue.append(conn.to_block)

        if len(order) != len(self._blocks):
            raise ValueError("拓扑中存在环，无法执行")

        return order
