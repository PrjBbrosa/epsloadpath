"""DAG 拓扑管理和执行器测试。"""

from typing import Any

import pytest

from epsloadpath.core.block import BlockBase, BlockMeta, BlockResult
from epsloadpath.core.errors import PortMismatchError
from epsloadpath.core.ports import Port, PortDirection, PhysicalQuantity
from epsloadpath.assemblies.graph import AssemblyGraph, Connection


# ---------------------------------------------------------------------------
# 测试用 Block
# ---------------------------------------------------------------------------

class DoubleBlock(BlockBase):
    """输入翻倍。"""

    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="double", version="0.1", description="翻倍")

    @property
    def ports(self) -> list[Port]:
        return [
            Port(name="value_in", direction=PortDirection.IN, quantity=PhysicalQuantity.SCALAR),
            Port(name="value_out", direction=PortDirection.OUT, quantity=PhysicalQuantity.SCALAR),
        ]

    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        return BlockResult(outputs={"value_out": inputs["value_in"] * 2})


class SumListBlock(BlockBase):
    """对列表输入求和。"""

    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="sum_list", version="0.1", description="列表求和")

    @property
    def ports(self) -> list[Port]:
        return [
            Port(name="values_in", direction=PortDirection.IN, quantity=PhysicalQuantity.SCALAR, allow_multiple=True),
            Port(name="total_out", direction=PortDirection.OUT, quantity=PhysicalQuantity.SCALAR),
        ]

    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        return BlockResult(outputs={"total_out": sum(inputs["values_in"])})


class SpeedSourceBlock(BlockBase):
    """输出转速信号。"""

    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="speed_source", version="0.1", description="转速源")

    @property
    def ports(self) -> list[Port]:
        return [
            Port(name="speed_rpm", direction=PortDirection.OUT, quantity=PhysicalQuantity.SPEED),
        ]

    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        return BlockResult(outputs={"speed_rpm": inputs.get("speed_rpm", 1000.0)})


class TorqueSinkBlock(BlockBase):
    """接收扭矩信号。"""

    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="torque_sink", version="0.1", description="扭矩接收端")

    @property
    def ports(self) -> list[Port]:
        return [
            Port(name="torque_Nm", direction=PortDirection.IN, quantity=PhysicalQuantity.TORQUE),
        ]

    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        return BlockResult(outputs={"torque_Nm": inputs["torque_Nm"]})


class SpeedSinkBlock(BlockBase):
    """接收转速信号。"""

    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="speed_sink", version="0.1", description="转速接收端")

    @property
    def ports(self) -> list[Port]:
        return [
            Port(name="speed_rpm", direction=PortDirection.IN, quantity=PhysicalQuantity.SPEED),
        ]

    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        return BlockResult(outputs={"speed_rpm": inputs["speed_rpm"]})


class ForceSourceBlock(BlockBase):
    """输出测试力信号。"""

    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="force_source", version="0.1", description="测试力源")

    @property
    def ports(self) -> list[Port]:
        return [
            Port(name="out", direction=PortDirection.OUT, quantity=PhysicalQuantity.FORCE),
        ]

    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        return BlockResult(outputs={"out": 1.0})


class LoadListSinkBlock(BlockBase):
    """接收多路力信号。"""

    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="load_sink", version="0.1", description="测试多路载荷汇")

    @property
    def ports(self) -> list[Port]:
        return [
            Port(name="loads", direction=PortDirection.IN, quantity=PhysicalQuantity.FORCE, allow_multiple=True),
        ]

    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        return BlockResult(outputs={"n_loads": len(inputs["loads"])})


# ---------------------------------------------------------------------------
# 测试
# ---------------------------------------------------------------------------

def test_graph_linear_chain():
    """A→B→C 线性链，每步翻倍：5→10→20。"""
    graph = AssemblyGraph()
    graph.add_block("A", DoubleBlock())
    graph.add_block("B", DoubleBlock())
    graph.add_block("C", DoubleBlock())

    graph.add_connection(Connection(from_block="A", from_port="value_out", to_block="B", to_port="value_in"))
    graph.add_connection(Connection(from_block="B", from_port="value_out", to_block="C", to_port="value_in"))

    graph.set_input("A", "value_in", 5)

    results = graph.execute()

    assert results["A"].outputs["value_out"] == 10
    assert results["B"].outputs["value_out"] == 20
    assert results["C"].outputs["value_out"] == 40


def test_graph_detects_cycle():
    """A→B→A 环路应抛出 ValueError。"""
    graph = AssemblyGraph()
    graph.add_block("A", DoubleBlock())
    graph.add_block("B", DoubleBlock())

    graph.add_connection(Connection(from_block="A", from_port="value_out", to_block="B", to_port="value_in"))
    graph.add_connection(Connection(from_block="B", from_port="value_out", to_block="A", to_port="value_in"))

    with pytest.raises(ValueError, match="环"):
        graph.execute()


def test_graph_merge_as_list():
    """两个 block 的输出通过 merge_as_list 合并到同一端口。"""
    graph = AssemblyGraph()
    graph.add_block("A", DoubleBlock())
    graph.add_block("B", DoubleBlock())
    graph.add_block("S", SumListBlock())

    graph.set_input("A", "value_in", 3)
    graph.set_input("B", "value_in", 7)

    graph.add_connection(Connection(
        from_block="A", from_port="value_out",
        to_block="S", to_port="values_in",
        merge_as_list=True,
    ))
    graph.add_connection(Connection(
        from_block="B", from_port="value_out",
        to_block="S", to_port="values_in",
        merge_as_list=True,
    ))

    results = graph.execute()

    # A 输出 6，B 输出 14，合并列表求和 = 20
    assert results["S"].outputs["total_out"] == 20


def test_graph_static_input():
    """仅有静态输入、无上游连接的 block 应正常工作。"""
    graph = AssemblyGraph()
    graph.add_block("solo", DoubleBlock())
    graph.set_input("solo", "value_in", 42)

    results = graph.execute()

    assert results["solo"].outputs["value_out"] == 84


def test_add_connection_rejects_type_mismatch():
    """SPEED 输出不能连接到 TORQUE 输入。"""
    graph = AssemblyGraph()
    graph.add_block("source", SpeedSourceBlock())
    graph.add_block("sink", TorqueSinkBlock())

    with pytest.raises(PortMismatchError, match="端口类型不匹配"):
        graph.add_connection(Connection(
            from_block="source",
            from_port="speed_rpm",
            to_block="sink",
            to_port="torque_Nm",
        ))


def test_add_connection_accepts_matching_type():
    """SPEED 输出可以连接到 SPEED 输入。"""
    graph = AssemblyGraph()
    graph.add_block("source", SpeedSourceBlock())
    graph.add_block("sink", SpeedSinkBlock())

    graph.add_connection(Connection(
        from_block="source",
        from_port="speed_rpm",
        to_block="sink",
        to_port="speed_rpm",
    ))


def test_repeated_execute_is_idempotent():
    graph = AssemblyGraph()
    graph.add_block("src", ForceSourceBlock())
    graph.add_block("sink", LoadListSinkBlock())
    graph.add_connection(Connection(
        from_block="src",
        from_port="out",
        to_block="sink",
        to_port="loads",
        merge_as_list=True,
    ))
    static_loads = [99.0]
    graph.set_input("sink", "loads", static_loads)

    first = graph.execute()["sink"].outputs["n_loads"]
    second = graph.execute()["sink"].outputs["n_loads"]

    assert first == second == 2
    assert static_loads == [99.0]


def test_connection_to_unregistered_block_fails_fast():
    graph = AssemblyGraph()
    graph.add_block("src", ForceSourceBlock())

    with pytest.raises(PortMismatchError, match="未注册"):
        graph.add_connection(Connection(
            from_block="src",
            from_port="out",
            to_block="typo_sink",
            to_port="loads",
        ))


def test_merge_requires_allow_multiple_port():
    graph = AssemblyGraph()
    graph.add_block("src", SpeedSourceBlock())
    graph.add_block("sink", SpeedSinkBlock())

    with pytest.raises(PortMismatchError, match="allow_multiple"):
        graph.add_connection(Connection(
            from_block="src",
            from_port="speed_rpm",
            to_block="sink",
            to_port="speed_rpm",
            merge_as_list=True,
        ))


def test_multi_port_requires_merge_flag():
    graph = AssemblyGraph()
    graph.add_block("src", ForceSourceBlock())
    graph.add_block("sink", LoadListSinkBlock())

    with pytest.raises(PortMismatchError, match="merge_as_list"):
        graph.add_connection(Connection(
            from_block="src",
            from_port="out",
            to_block="sink",
            to_port="loads",
        ))


def test_single_port_rejects_second_connection():
    graph = AssemblyGraph()
    graph.add_block("src1", SpeedSourceBlock())
    graph.add_block("src2", SpeedSourceBlock())
    graph.add_block("sink", SpeedSinkBlock())
    graph.add_connection(Connection(
        from_block="src1",
        from_port="speed_rpm",
        to_block="sink",
        to_port="speed_rpm",
    ))

    with pytest.raises(PortMismatchError, match="已有连接"):
        graph.add_connection(Connection(
            from_block="src2",
            from_port="speed_rpm",
            to_block="sink",
            to_port="speed_rpm",
        ))
