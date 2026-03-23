"""电机模块。

当前阶段: 直驱模型，输入即输出。
后续扩展: T-n 曲线、效率 map、热限制。
"""

from typing import Any

from epsloadpath.core.block import BlockBase, BlockMeta, BlockResult
from epsloadpath.core.ports import Port, PortDirection, PhysicalQuantity
from epsloadpath.core.tracing import TraceStep


class MotorBlock(BlockBase):
    """电机 block — 直驱模型。"""

    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="motor", version="0.1", description="直驱电机，输入扭矩直接输出")

    @property
    def ports(self) -> list[Port]:
        return [
            Port(name="torque_Nm", direction=PortDirection.IN, quantity=PhysicalQuantity.SCALAR),
            Port(name="speed_rpm", direction=PortDirection.IN, quantity=PhysicalQuantity.SCALAR),
            Port(name="output_torque_Nm", direction=PortDirection.OUT, quantity=PhysicalQuantity.TORQUE),
            Port(name="output_speed_rpm", direction=PortDirection.OUT, quantity=PhysicalQuantity.SCALAR),
        ]

    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        torque = inputs["torque_Nm"]
        speed = inputs["speed_rpm"]
        return BlockResult(
            outputs={"output_torque_Nm": torque, "output_speed_rpm": speed},
            assumptions=["直驱模型，无损耗"],
            trace=[
                TraceStep(name="motor_torque", expression="T_motor", value=torque),
                TraceStep(name="motor_speed", expression="n_motor", value=speed),
            ],
        )
