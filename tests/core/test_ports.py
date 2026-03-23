from epsloadpath.core.ports import Port, PortDirection, PhysicalQuantity


def test_port_creation():
    port = Port(name="torque_in", direction=PortDirection.IN, quantity=PhysicalQuantity.TORQUE)
    assert port.name == "torque_in"
    assert port.direction == PortDirection.IN


def test_ports_are_compatible_when_quantity_matches():
    out_port = Port(name="torque_out", direction=PortDirection.OUT, quantity=PhysicalQuantity.TORQUE)
    in_port = Port(name="torque_in", direction=PortDirection.IN, quantity=PhysicalQuantity.TORQUE)
    assert out_port.can_connect_to(in_port)


def test_ports_incompatible_when_quantity_differs():
    out_port = Port(name="torque_out", direction=PortDirection.OUT, quantity=PhysicalQuantity.TORQUE)
    in_port = Port(name="load_in", direction=PortDirection.IN, quantity=PhysicalQuantity.SHAFT_LOAD)
    assert not out_port.can_connect_to(in_port)


def test_ports_incompatible_when_both_same_direction():
    p1 = Port(name="a", direction=PortDirection.OUT, quantity=PhysicalQuantity.TORQUE)
    p2 = Port(name="b", direction=PortDirection.OUT, quantity=PhysicalQuantity.TORQUE)
    assert not p1.can_connect_to(p2)
