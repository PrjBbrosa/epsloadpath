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


def test_new_quantities_exist():
    assert PhysicalQuantity.SPEED.value == "speed"
    assert PhysicalQuantity.FORCE.value == "force"
    assert PhysicalQuantity.DISPLACEMENT.value == "displacement"
    assert PhysicalQuantity.RACK_LOAD.value == "rack_load"
    assert PhysicalQuantity.CONFIG.value == "config"
    assert PhysicalQuantity.DIAGNOSTIC.value == "diagnostic"


def test_config_only_connects_to_config():
    config_out = Port(name="params", direction=PortDirection.OUT, quantity=PhysicalQuantity.CONFIG)
    config_in = Port(name="support_config", direction=PortDirection.IN, quantity=PhysicalQuantity.CONFIG)
    torque_in = Port(name="torque_Nm", direction=PortDirection.IN, quantity=PhysicalQuantity.TORQUE)

    assert config_out.can_connect_to(config_in)
    assert not config_out.can_connect_to(torque_in)


def test_speed_and_force_are_distinct():
    speed_out = Port(name="speed_rpm", direction=PortDirection.OUT, quantity=PhysicalQuantity.SPEED)
    force_in = Port(name="force_N", direction=PortDirection.IN, quantity=PhysicalQuantity.FORCE)

    assert not speed_out.can_connect_to(force_in)


def test_diagnostic_ports_do_not_connect():
    diagnostic_out = Port(name="checks", direction=PortDirection.OUT, quantity=PhysicalQuantity.DIAGNOSTIC)
    diagnostic_in = Port(name="checks_view", direction=PortDirection.IN, quantity=PhysicalQuantity.DIAGNOSTIC)

    assert not diagnostic_out.can_connect_to(diagnostic_in)


def test_port_allow_multiple_defaults_false():
    port = Port(name="torque_Nm", direction=PortDirection.IN, quantity=PhysicalQuantity.TORQUE)

    assert port.allow_multiple is False
