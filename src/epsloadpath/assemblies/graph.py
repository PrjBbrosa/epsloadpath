"""DAG 拓扑管理和执行器。"""

from typing import Any

from pydantic import BaseModel

from epsloadpath.core.block import BlockBase, BlockResult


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
        self._connections.append(connection)

    def set_input(self, block_id: str, port_name: str, value: Any) -> None:
        """设置静态输入（不来自其他 block 的值）。"""
        self._static_inputs.setdefault(block_id, {})[port_name] = value

    def execute(self) -> dict[str, BlockResult]:
        """按拓扑排序执行所有 block，返回每个 block 的结果。"""
        order = self._topological_sort()
        results: dict[str, BlockResult] = {}

        for block_id in order:
            block = self._blocks[block_id]
            inputs = dict(self._static_inputs.get(block_id, {}))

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
