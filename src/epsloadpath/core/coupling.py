"""耦合块基类。

耦合块表示输入扭矩到下游扭矩与连接体载荷的传动副。
成员包括蜗杆蜗轮、小齿轮齿条和皮带带轮。
"""

from epsloadpath.core.block import BlockBase
from epsloadpath.core.ports import PhysicalQuantity, PortDirection


class CouplingBlock(BlockBase):
    """传动副耦合块基类。"""

    _BODY_LOAD_QUANTITIES = {PhysicalQuantity.SHAFT_LOAD, PhysicalQuantity.RACK_LOAD}

    @property
    def body_load_port_names(self) -> list[str]:
        """输出给各连接体的 load 端口名。"""
        return [
            port.name
            for port in self.ports
            if port.direction == PortDirection.OUT
            and port.quantity in self._BODY_LOAD_QUANTITIES
        ]
