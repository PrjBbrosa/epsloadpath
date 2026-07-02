"""皮带带轮 Block 测试。"""

import pytest

from epsloadpath.core.coupling import CouplingBlock
from epsloadpath.core.ports import PhysicalQuantity
from epsloadpath.modules.belt_drive import BeltDriveBlock


def _config() -> dict[str, float]:
    return {
        "driver_pitch_diameter_mm": 100.0,
        "driven_pitch_diameter_mm": 200.0,
        "wrap_angle_deg": 180.0,
        "friction_coefficient": 0.3,
        "transmission_efficiency": 0.95,
        "driver_mesh_position_x_mm": 30.0,
        "driven_mesh_position_x_mm": 40.0,
    }


def test_belt_drive_ports_and_body_loads():
    block = BeltDriveBlock()
    ports = {port.name: port.quantity for port in block.ports}

    assert isinstance(block, CouplingBlock)
    assert ports["input_torque_Nm"] == PhysicalQuantity.TORQUE
    assert ports["speed_rpm"] == PhysicalQuantity.SPEED
    assert ports["config"] == PhysicalQuantity.CONFIG
    assert ports["output_torque_Nm"] == PhysicalQuantity.TORQUE
    assert ports["tight_tension_N"] == PhysicalQuantity.FORCE
    assert ports["checks"] == PhysicalQuantity.DIAGNOSTIC
    assert set(block.body_load_port_names) == {"driver_shaft_load", "driven_shaft_load"}


def test_capstan_tensions_and_output():
    block = BeltDriveBlock()

    out = block.calculate({"input_torque_Nm": 10.0, "config": _config()}).outputs

    assert out["tight_tension_N"] == pytest.approx(327.687, abs=1e-2)
    assert out["slack_tension_N"] == pytest.approx(127.687, abs=1e-2)
    assert out["output_torque_Nm"] == pytest.approx(19.0, abs=1e-3)
    assert out["driver_shaft_load"].force_z_N == pytest.approx(455.374, abs=1e-2)
    assert out["driven_shaft_load"].force_z_N == pytest.approx(455.374, abs=1e-2)
    assert out["tight_tension_N"] - out["slack_tension_N"] == pytest.approx(200.0, abs=1e-2)


def test_low_friction_margin_warns():
    block = BeltDriveBlock()
    config = {
        "driver_pitch_diameter_mm": 100.0,
        "driven_pitch_diameter_mm": 100.0,
        "wrap_angle_deg": 1.0,
        "friction_coefficient": 0.01,
        "transmission_efficiency": 1.0,
        "driver_mesh_position_x_mm": 0.0,
        "driven_mesh_position_x_mm": 0.0,
    }

    out = block.calculate({"input_torque_Nm": 10.0, "config": config}).outputs

    assert out["slack_tension_N"] > 0.0
    assert out["checks"]["warnings"]
