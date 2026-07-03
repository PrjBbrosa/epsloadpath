"""端口契约定义。"""

from enum import StrEnum

from pydantic import BaseModel


class PortDirection(StrEnum):
    """端口方向。"""
    IN = "in"
    OUT = "out"


class PhysicalQuantity(StrEnum):
    """端口传递的物理量类型。"""
    TORQUE = "torque"
    SPEED = "speed"
    FORCE = "force"
    DISPLACEMENT = "displacement"
    RACK_LOAD = "rack_load"
    CONFIG = "config"
    DIAGNOSTIC = "diagnostic"
    SHAFT_LOAD = "shaft_load"
    BEARING_REACTION = "bearing_reaction"
    FORCE_3D = "force_3d"
    SCALAR = "scalar"


class Port(BaseModel):
    """模块端口定义。"""

    name: str
    direction: PortDirection
    quantity: PhysicalQuantity
    allow_multiple: bool = False

    def can_connect_to(self, other: "Port") -> bool:
        """判断此端口能否连接到另一端口。"""
        diagnostic_quantities = (self.quantity, other.quantity)
        if PhysicalQuantity.DIAGNOSTIC in diagnostic_quantities:
            return False
        if self.direction == other.direction:
            return False
        return self.quantity == other.quantity
