"""皮带带轮 Block 测试。"""

import pytest
from pydantic import ValidationError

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


def test_reverse_torque_keeps_tensions_positive():
    """反转工况: 张力恒正，紧/松边数值与正转一致，输出扭矩反号。"""
    out = BeltDriveBlock().calculate({"input_torque_Nm": -10.0, "config": _config()}).outputs

    # 手算: |Ft|=200; exp(0.3*pi)=2.5663; T2=127.687; T1=327.687; Tout=-19.0
    assert out["tight_tension_N"] == pytest.approx(327.687, abs=1e-2)
    assert out["slack_tension_N"] == pytest.approx(127.687, abs=1e-2)
    assert out["slack_tension_N"] > 0
    assert out["output_torque_Nm"] == pytest.approx(-19.0, abs=1e-3)
    assert out["checks"]["direction"] == "reverse"
    assert out["driver_shaft_load"].force_z_N == pytest.approx(455.374, abs=1e-2)


def test_asymmetric_wrap_hand_calc():
    """第三组手算样例: 150deg 包角、mu=0.25。

    手算: Ft = 2 * 8 / 0.08 = 200 N; mu_theta = 0.25 * (150*pi/180) = 0.654498;
          exp(mu_theta) = 1.924177; T2 = 200 / 0.924177 = 216.409; T1 = 416.409;
          S = 632.817; Tout = 200 * 0.08 * 0.9 = 14.4 Nm
    """
    config = {
        "driver_pitch_diameter_mm": 80.0,
        "driven_pitch_diameter_mm": 160.0,
        "wrap_angle_deg": 150.0,
        "friction_coefficient": 0.25,
        "transmission_efficiency": 0.9,
        "driver_mesh_position_x_mm": 0.0,
        "driven_mesh_position_x_mm": 0.0,
    }

    out = BeltDriveBlock().calculate({"input_torque_Nm": 8.0, "config": config}).outputs

    assert out["slack_tension_N"] == pytest.approx(216.409, abs=1e-2)
    assert out["tight_tension_N"] == pytest.approx(416.409, abs=1e-2)
    assert out["output_torque_Nm"] == pytest.approx(14.4, abs=1e-3)
    assert out["tight_tension_N"] - out["slack_tension_N"] == pytest.approx(200.0, abs=1e-2)


def test_invalid_config_rejected():
    """异常输入样例: 负直径由 pydantic 拒绝。"""
    config = _config() | {"driver_pitch_diameter_mm": -100.0}

    with pytest.raises(ValidationError):
        BeltDriveBlock().calculate({"input_torque_Nm": 10.0, "config": config})
