from typing import Any

from epsloadpath.core.block import BlockBase, BlockMeta, BlockResult
from epsloadpath.core.ports import Port, PortDirection, PhysicalQuantity


class DummyBlock(BlockBase):
    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="dummy", version="0.1", description="测试")

    @property
    def ports(self) -> list[Port]:
        return [
            Port(name="value_in", direction=PortDirection.IN, quantity=PhysicalQuantity.SCALAR),
            Port(name="value_out", direction=PortDirection.OUT, quantity=PhysicalQuantity.SCALAR),
        ]

    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        value = inputs["value_in"] * 2
        return BlockResult(outputs={"value_out": value}, assumptions=["测试翻倍"], trace=[])


def test_block_has_meta_and_ports():
    block = DummyBlock()
    assert block.meta.name == "dummy"
    assert len(block.ports) == 2


def test_block_calculate_produces_output():
    block = DummyBlock()
    result = block.calculate({"value_in": 5.0})
    assert result.outputs["value_out"] == 10.0


def test_block_get_port_by_name():
    block = DummyBlock()
    port = block.get_port("value_in")
    assert port is not None
    assert port.direction == PortDirection.IN


def test_block_get_port_returns_none_for_missing():
    block = DummyBlock()
    assert block.get_port("nonexistent") is None


def test_block_input_port_names():
    block = DummyBlock()
    assert block.input_port_names == ["value_in"]


def test_block_output_port_names():
    block = DummyBlock()
    assert block.output_port_names == ["value_out"]
