"""轴模块 — 两轴承支承静力平衡。

将 shaft_support 求解器封装为 Block。
轴本身不做计算变换，只汇集载荷并求解轴承反力。
"""

from typing import Any

from epsloadpath.assemblies.shaft_support import solve_two_bearing_support
from epsloadpath.core.block import BlockBase, BlockMeta, BlockResult
from epsloadpath.core.ports import Port, PortDirection, PhysicalQuantity
from epsloadpath.schemas.inputs import ShaftLoad, TwoBearingSupportConfig


class ShaftBlock(BlockBase):
    """轴 block — 接收载荷，求解轴承反力。"""

    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="shaft", version="0.1", description="两轴承支承轴系静力平衡求解")

    @property
    def ports(self) -> list[Port]:
        return [
            Port(
                name="loads",
                direction=PortDirection.IN,
                quantity=PhysicalQuantity.SHAFT_LOAD,
                allow_multiple=True,
            ),
            Port(name="support_config", direction=PortDirection.IN, quantity=PhysicalQuantity.CONFIG),
            Port(name="left_reaction", direction=PortDirection.OUT, quantity=PhysicalQuantity.BEARING_REACTION),
            Port(name="right_reaction", direction=PortDirection.OUT, quantity=PhysicalQuantity.BEARING_REACTION),
            Port(name="checks", direction=PortDirection.OUT, quantity=PhysicalQuantity.DIAGNOSTIC),
        ]

    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        loads: list[ShaftLoad] = inputs["loads"]
        config: TwoBearingSupportConfig = inputs["support_config"]

        support_result = solve_two_bearing_support(
            left_bearing=config.left_bearing,
            right_bearing=config.right_bearing,
            arrangement=config.arrangement,
            loads=loads,
        )

        return BlockResult(
            outputs={
                "left_reaction": support_result.left_reaction,
                "right_reaction": support_result.right_reaction,
                "checks": support_result.checks,
            },
            assumptions=support_result.assumptions,
            trace=support_result.trace,
        )
