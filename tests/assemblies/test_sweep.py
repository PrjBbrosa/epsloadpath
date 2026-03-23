"""参数扫描引擎测试。"""

import numpy as np

from epsloadpath.assemblies.graph import AssemblyGraph
from epsloadpath.assemblies.sweep import (
    SweepConfig,
    WatchItem,
    execute_sweep,
    extract_watch_value,
)
from epsloadpath.core.block import BlockBase, BlockMeta, BlockResult
from epsloadpath.core.ports import PhysicalQuantity, Port, PortDirection


def test_extract_watch_value_simple_output():
    """从 BlockResult 提取简单标量输出。"""
    results = {
        "motor": BlockResult(
            outputs={"output_torque_Nm": 3.5},
            assumptions=[],
            trace=[],
        ),
    }
    item = WatchItem(block_id="motor", port_name="output_torque_Nm", sub_field=None, label="motor.T")
    assert extract_watch_value(results, item) == 3.5


def test_extract_watch_value_nested_field():
    """从 BlockResult 提取嵌套字段（如轴承反力的 force_y_N）。"""
    from epsloadpath.schemas.outputs import BearingReaction

    reaction = BearingReaction(name="brg_L", force_x_N=0.0, force_y_N=456.7, force_z_N=0.0)
    results = {
        "worm_shaft": BlockResult(
            outputs={"left_reaction": reaction},
            assumptions=[],
            trace=[],
        ),
    }
    item = WatchItem(
        block_id="worm_shaft",
        port_name="left_reaction",
        sub_field="force_y_N",
        label="brg_worm_L.Fy",
    )
    assert extract_watch_value(results, item) == 456.7


class ScalerBlock(BlockBase):
    """测试用 block：输出 = 输入 * 2。"""

    @property
    def meta(self):
        return BlockMeta(name="scaler", version="0.1", description="test")

    @property
    def ports(self):
        return [
            Port(name="x", direction=PortDirection.IN, quantity=PhysicalQuantity.SCALAR),
            Port(name="y", direction=PortDirection.OUT, quantity=PhysicalQuantity.SCALAR),
        ]

    def calculate(self, inputs):
        return BlockResult(outputs={"y": inputs["x"] * 2}, assumptions=[], trace=[])


def test_execute_sweep_with_mock_block():
    """用简单 mock block 验证 sweep 机制。"""

    def graph_factory():
        g = AssemblyGraph()
        g.add_block("scaler", ScalerBlock())
        return g

    config = SweepConfig(
        target_block="scaler",
        target_param="x",
        start=1.0,
        end=5.0,
        steps=5,
        watch_items=[WatchItem(block_id="scaler", port_name="y", sub_field=None, label="y")],
    )

    df = execute_sweep(graph_factory, config)
    assert len(df) == 5
    assert list(df.columns) == ["x", "y"]
    np.testing.assert_array_almost_equal(df["y"].values, [2.0, 4.0, 6.0, 8.0, 10.0])
