"""轴承 Block 测试。"""

import pytest

from epsloadpath.core.ports import PhysicalQuantity
from epsloadpath.modules.bearing import BearingBlock
from epsloadpath.schemas.outputs import BearingReaction


def _run(force_x_N: float, force_y_N: float, force_z_N: float, speed_rpm: float | None = None):
    block = BearingBlock()
    inputs = {
        "reaction": BearingReaction(
            name="brg",
            force_x_N=force_x_N,
            force_y_N=force_y_N,
            force_z_N=force_z_N,
        ),
        "config": {"designation": "_test_ball"},
    }
    if speed_rpm is not None:
        inputs["speed_rpm"] = speed_rpm
    return block.calculate(inputs).outputs


def _run_with(designation: str, fx: float, fy: float, fz: float):
    block = BearingBlock()
    inputs = {
        "reaction": BearingReaction(
            name="brg",
            force_x_N=fx,
            force_y_N=fy,
            force_z_N=fz,
        ),
        "config": {"designation": designation},
    }
    return block.calculate(inputs).outputs


def test_bearing_ports_use_specific_quantities():
    ports = {port.name: port.quantity for port in BearingBlock().ports}

    assert ports["reaction"] == PhysicalQuantity.BEARING_REACTION
    assert ports["speed_rpm"] == PhysicalQuantity.SPEED
    assert ports["config"] == PhysicalQuantity.CONFIG
    assert ports["P_N"] == PhysicalQuantity.FORCE
    assert ports["checks"] == PhysicalQuantity.DIAGNOSTIC


def test_pure_radial_ball():
    out = _run(0.0, 0.0, 1000.0)

    assert out["P_N"] == pytest.approx(1000.0)
    assert out["L10_Mrev"] == pytest.approx(1000.0)
    assert out["S0"] == pytest.approx(10.0)


def test_combined_load_ball_crosses_e():
    out = _run(1000.0, 0.0, 1000.0, speed_rpm=1000.0)

    assert out["P_N"] == pytest.approx(2000.0)
    assert out["L10_Mrev"] == pytest.approx(125.0)
    assert out["L10h"] == pytest.approx(1e6 / (60.0 * 1000.0) * 125.0)
    assert out["S0"] == pytest.approx(10000.0 / 1100.0)


def test_radial_resultant_uses_fy_fz():
    out = _run(0.0, 600.0, 800.0)

    assert out["P_N"] == pytest.approx(1000.0)


def test_overload_triggers_s0_warning():
    out = _run(0.0, 0.0, 20000.0)

    assert out["S0"] < 1.0
    assert any("S0" in warning or "静" in warning for warning in out["checks"]["warnings"])


def test_no_speed_no_l10h():
    out = _run(0.0, 0.0, 1000.0)

    assert out["L10h"] is None


def test_roller_pure_axial_warns_out_of_range():
    """NU 型无挡边不承受轴向力，纯轴向载荷必须报警。"""
    out = _run_with("NU205", fx=2000.0, fy=0.0, fz=0.0)

    assert any("轴向" in warning for warning in out["checks"]["warnings"])
    assert out["checks"].get("load_case") != "无载"
    assert not any("零载荷" in warning for warning in out["checks"]["warnings"])


def test_roller_combined_load_still_warns_on_axial():
    """联合载荷下 Fa 贡献可能为 0，也必须提示适用范围。"""
    out = _run_with("NU205", fx=2000.0, fy=0.0, fz=50.0)

    assert any("轴向" in warning for warning in out["checks"]["warnings"])


def test_zero_load_case_is_labeled():
    out = _run_with("_test_ball", fx=0.0, fy=0.0, fz=0.0)

    assert out["checks"]["load_case"] == "无载"
    assert any("零载荷" in warning for warning in out["checks"]["warnings"])
