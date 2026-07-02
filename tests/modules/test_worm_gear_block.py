import math
import pytest
from epsloadpath.modules.worm_gear_block import WormGearMeshBlock
from epsloadpath.core.ports import PhysicalQuantity


def test_worm_gear_block_has_correct_ports():
    block = WormGearMeshBlock()
    assert "input_torque_Nm" in block.input_port_names
    assert "output_torque_Nm" in block.output_port_names
    assert "worm_shaft_load" in block.output_port_names
    assert "wheel_shaft_load" in block.output_port_names


def test_worm_gear_params_port_uses_config_quantity():
    block = WormGearMeshBlock()
    ports = {port.name: port for port in block.ports}

    assert ports["params"].quantity == PhysicalQuantity.CONFIG


def test_worm_gear_block_calculates_correctly():
    block = WormGearMeshBlock()
    result = block.calculate({
        "input_torque_Nm": 10.0,
        "params": {
            "worm_pitch_diameter_mm": 20.0,
            "wheel_pitch_diameter_mm": 100.0,
            "lead_angle_deg": 15.0,
            "normal_pressure_angle_deg": 20.0,
            "mesh_efficiency": 0.8,
            "worm_mesh_position_x_mm": 50.0,
            "wheel_mesh_position_x_mm": 10.0,
        },
    })
    i = 100.0 / (20.0 * math.tan(math.radians(15.0)))
    expected_torque = 10.0 * i * 0.8
    assert result.outputs["output_torque_Nm"] == pytest.approx(expected_torque, rel=1e-6)
    assert result.outputs["worm_shaft_load"].force_y_N == pytest.approx(1000.0)


def test_worm_gear_block_trace_not_empty():
    block = WormGearMeshBlock()
    result = block.calculate({
        "input_torque_Nm": 10.0,
        "params": {
            "worm_pitch_diameter_mm": 20.0,
            "wheel_pitch_diameter_mm": 100.0,
            "lead_angle_deg": 15.0,
            "normal_pressure_angle_deg": 20.0,
            "mesh_efficiency": 0.8,
            "worm_mesh_position_x_mm": 50.0,
            "wheel_mesh_position_x_mm": 10.0,
        },
    })
    assert len(result.trace) > 0
