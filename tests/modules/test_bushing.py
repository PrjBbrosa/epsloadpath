"""衬套 Block 测试。"""

import pytest
from pydantic import ValidationError

from epsloadpath.core.ports import PhysicalQuantity
from epsloadpath.modules.bushing import BushingBlock


def test_bushing_ports_use_specific_quantities():
    ports = {port.name: port.quantity for port in BushingBlock().ports}

    assert ports["displacement"] == PhysicalQuantity.DISPLACEMENT
    assert ports["config"] == PhysicalQuantity.CONFIG
    assert ports["reaction"] == PhysicalQuantity.FORCE_3D
    assert ports["checks"] == PhysicalQuantity.DIAGNOSTIC


def test_linear_stiffness_radial_and_axial():
    block = BushingBlock()
    config = {"k_axial_N_per_mm": 50.0, "k_radial_N_per_mm": 100.0, "max_displacement_mm": 5.0}
    displacement = {"dx_mm": 1.0, "dy_mm": 0.0, "dz_mm": 2.0}

    out = block.calculate({"displacement": displacement, "config": config}).outputs

    assert out["reaction"].force_x_N == pytest.approx(50.0)
    assert out["reaction"].force_z_N == pytest.approx(200.0)


def test_preload_added():
    block = BushingBlock()
    config = {
        "k_axial_N_per_mm": 50.0,
        "k_radial_N_per_mm": 100.0,
        "max_displacement_mm": 5.0,
        "preload_z_N": 300.0,
    }

    out = block.calculate({"displacement": {"dx_mm": 0.0, "dy_mm": 0.0, "dz_mm": 1.0}, "config": config}).outputs

    assert out["reaction"].force_z_N == pytest.approx(400.0)


def test_over_linear_range_warns():
    block = BushingBlock()
    config = {"k_axial_N_per_mm": 50.0, "k_radial_N_per_mm": 100.0, "max_displacement_mm": 1.0}

    out = block.calculate({"displacement": {"dx_mm": 0.0, "dy_mm": 0.0, "dz_mm": 3.0}, "config": config}).outputs

    assert out["checks"]["warnings"]


def test_pure_radial_y_direction():
    """第三组手算样例: Fy = 100 * 1.5 = 150 N，其余分量为 0。"""
    block = BushingBlock()
    config = {"k_axial_N_per_mm": 50.0, "k_radial_N_per_mm": 100.0, "max_displacement_mm": 5.0}

    out = block.calculate(
        {"displacement": {"dx_mm": 0.0, "dy_mm": 1.5, "dz_mm": 0.0}, "config": config}
    ).outputs

    assert out["reaction"].force_y_N == pytest.approx(150.0)
    assert out["reaction"].force_x_N == pytest.approx(0.0)
    assert out["reaction"].force_z_N == pytest.approx(0.0)


def test_negative_stiffness_rejected():
    """异常输入样例: 负刚度由 pydantic 拒绝。"""
    block = BushingBlock()
    config = {"k_axial_N_per_mm": -1.0, "k_radial_N_per_mm": 100.0, "max_displacement_mm": 5.0}

    with pytest.raises(ValidationError):
        block.calculate(
            {"displacement": {"dx_mm": 0.0, "dy_mm": 0.0, "dz_mm": 0.0}, "config": config}
        )
