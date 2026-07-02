"""齿条 Block 测试。"""

import pytest

from epsloadpath.core.ports import PhysicalQuantity
from epsloadpath.modules.rack import RackBlock
from epsloadpath.schemas.inputs import RackConfig, RackLoad


def _config() -> dict[str, float]:
    return {
        "support_1_position_u_mm": 0.0,
        "support_2_position_u_mm": 300.0,
        "tie_rod_left_position_u_mm": -50.0,
        "tie_rod_right_position_u_mm": 350.0,
        "tie_rod_split": 0.5,
    }


def test_rack_ports_use_specific_quantities():
    ports = {port.name: port.quantity for port in RackBlock().ports}

    assert ports["loads"] == PhysicalQuantity.RACK_LOAD
    assert ports["road_load_N"] == PhysicalQuantity.FORCE
    assert ports["config"] == PhysicalQuantity.CONFIG
    assert ports["net_travel_force_N"] == PhysicalQuantity.FORCE
    assert ports["support_1_reaction"] == PhysicalQuantity.FORCE_3D
    assert ports["checks"] == PhysicalQuantity.DIAGNOSTIC


def test_travel_superposition_two_pinions():
    block = RackBlock()
    loads = [
        RackLoad(name="input", position_u_mm=50.0, force_u_N=1000.0, force_v_N=0.0, force_w_N=500.0),
        RackLoad(name="assist", position_u_mm=250.0, force_u_N=3000.0, force_v_N=0.0, force_w_N=800.0),
    ]

    out = block.calculate({"loads": loads, "config": _config()}).outputs

    assert out["net_travel_force_N"] == pytest.approx(4000.0)
    assert out["tie_rod_left_N"] == pytest.approx(2000.0)
    assert out["tie_rod_right_N"] == pytest.approx(2000.0)


def test_w_support_reactions_balance():
    block = RackBlock()
    loads = [
        RackLoad(name="input", position_u_mm=50.0, force_u_N=0.0, force_v_N=0.0, force_w_N=500.0),
        RackLoad(name="assist", position_u_mm=250.0, force_u_N=0.0, force_v_N=0.0, force_w_N=800.0),
    ]

    out = block.calculate({"loads": loads, "config": _config()}).outputs

    assert out["support_2_reaction"].force_z_N == pytest.approx(-750.0)
    assert out["support_1_reaction"].force_z_N == pytest.approx(-550.0)
    assert abs(out["checks"]["residual_force_w_N"]) < 1e-6
    assert abs(out["checks"]["residual_moment_w_Nmm"]) < 1e-6


def test_support_positions_must_not_coincide():
    with pytest.raises(ValueError, match="不能重合"):
        RackConfig(support_1_position_u_mm=0.0, support_2_position_u_mm=0.0)
