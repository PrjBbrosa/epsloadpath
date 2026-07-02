"""蜗杆蜗轮啮合 Block 包装。

将 calculate_worm_gear_mesh 封装为 Block 协议。
计算逻辑不变，只做接口适配。
"""

from typing import Any

from epsloadpath.core.block import BlockMeta, BlockResult
from epsloadpath.core.coupling import CouplingBlock
from epsloadpath.core.ports import Port, PortDirection, PhysicalQuantity
from epsloadpath.modules.worm_gear import calculate_worm_gear_mesh
from epsloadpath.schemas.inputs import WormGearMeshInput


class WormGearMeshBlock(CouplingBlock):
    """蜗杆蜗轮啮合 block。"""

    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="worm_gear_mesh", version="0.2", description="DIN 3996 蜗杆蜗轮啮合力分解")

    @property
    def ports(self) -> list[Port]:
        return [
            Port(name="input_torque_Nm", direction=PortDirection.IN, quantity=PhysicalQuantity.TORQUE),
            Port(name="params", direction=PortDirection.IN, quantity=PhysicalQuantity.CONFIG),
            Port(name="output_torque_Nm", direction=PortDirection.OUT, quantity=PhysicalQuantity.TORQUE),
            Port(name="worm_shaft_load", direction=PortDirection.OUT, quantity=PhysicalQuantity.SHAFT_LOAD),
            Port(name="wheel_shaft_load", direction=PortDirection.OUT, quantity=PhysicalQuantity.SHAFT_LOAD),
        ]

    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        torque = inputs["input_torque_Nm"]
        params = inputs["params"]
        mesh_input = WormGearMeshInput(torque_input_Nm=torque, **params)
        mesh_result = calculate_worm_gear_mesh(mesh_input)
        return BlockResult(
            outputs={
                "output_torque_Nm": mesh_result.output_torque_Nm,
                "worm_shaft_load": mesh_result.worm_load,
                "wheel_shaft_load": mesh_result.wheel_load,
            },
            assumptions=mesh_result.assumptions,
            trace=mesh_result.trace,
        )
