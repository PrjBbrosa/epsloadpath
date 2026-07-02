"""斜齿轮齿条 Block 包装。"""

from typing import Any

from epsloadpath.core.block import BlockMeta, BlockResult
from epsloadpath.core.coupling import CouplingBlock
from epsloadpath.core.ports import Port, PortDirection, PhysicalQuantity
from epsloadpath.modules.helical_rack import calculate_helical_pinion_rack_mesh
from epsloadpath.schemas.inputs import HelicalPinionRackInput


class HelicalRackBlock(CouplingBlock):
    """斜齿轮齿条 block。"""

    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="helical_rack_mesh", version="0.2", description="ISO 21771 斜齿轮齿条啮合力分解")

    @property
    def ports(self) -> list[Port]:
        return [
            Port(name="input_torque_Nm", direction=PortDirection.IN, quantity=PhysicalQuantity.TORQUE),
            Port(name="params", direction=PortDirection.IN, quantity=PhysicalQuantity.CONFIG),
            Port(name="rack_force_N", direction=PortDirection.OUT, quantity=PhysicalQuantity.FORCE),
            Port(name="shaft_load", direction=PortDirection.OUT, quantity=PhysicalQuantity.SHAFT_LOAD),
            Port(name="rack_load", direction=PortDirection.OUT, quantity=PhysicalQuantity.RACK_LOAD),
        ]

    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        torque = inputs["input_torque_Nm"]
        params = inputs["params"]
        mesh_input = HelicalPinionRackInput(torque_input_Nm=torque, **params)
        mesh_result = calculate_helical_pinion_rack_mesh(mesh_input)
        return BlockResult(
            outputs={
                "rack_force_N": mesh_result.rack_force_N,
                "shaft_load": mesh_result.shaft_load,
                "rack_load": mesh_result.rack_load,
            },
            assumptions=mesh_result.assumptions,
            trace=mesh_result.trace,
        )
