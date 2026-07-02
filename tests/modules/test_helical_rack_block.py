import pytest
from epsloadpath.modules.helical_rack_block import HelicalRackBlock
from epsloadpath.core.ports import PhysicalQuantity


def test_helical_rack_block_has_correct_ports():
    block = HelicalRackBlock()
    assert "input_torque_Nm" in block.input_port_names
    assert "rack_force_N" in block.output_port_names
    assert "shaft_load" in block.output_port_names
    assert "rack_load" in block.output_port_names


def test_helical_rack_ports_use_config_and_force_quantities():
    block = HelicalRackBlock()
    ports = {port.name: port for port in block.ports}

    assert ports["params"].quantity == PhysicalQuantity.CONFIG
    assert ports["rack_force_N"].quantity == PhysicalQuantity.FORCE
    assert ports["rack_load"].quantity == PhysicalQuantity.RACK_LOAD


def test_helical_rack_block_calculates_rack_force():
    block = HelicalRackBlock()
    result = block.calculate({
        "input_torque_Nm": 100.0,
        "params": {
            "pinion_pitch_diameter_mm": 50.0,
            "helix_angle_deg": 20.0,
            "transverse_pressure_angle_deg": 25.0,
            "mesh_efficiency": 0.9,
            "mesh_position_x_mm": 90.0,
        },
    })
    Ft = 2 * 100.0 / 0.05
    assert result.outputs["rack_force_N"] == pytest.approx(Ft * 0.9)
    assert result.outputs["rack_load"].force_u_N == pytest.approx(Ft * 0.9)
