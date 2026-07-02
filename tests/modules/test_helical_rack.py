"""斜齿轮齿条啮合模块测试。"""

import math

import pytest

from epsloadpath.modules.helical_rack import calculate_helical_pinion_rack_mesh
from epsloadpath.schemas.inputs import HelicalPinionRackInput


class TestHelicalRackStandard:
    """标准工况: T=100Nm, d=50mm, β=20°, αt=25°, η=0.9"""

    @pytest.fixture
    def result(self):
        return calculate_helical_pinion_rack_mesh(
            HelicalPinionRackInput(
                torque_input_Nm=100.0,
                pinion_pitch_diameter_mm=50.0,
                helix_angle_deg=20.0,
                transverse_pressure_angle_deg=25.0,
                mesh_efficiency=0.9,
                mesh_position_x_mm=40.0,
            )
        )

    def test_rack_force_includes_efficiency(self, result):
        """齿条推力 = Ft × η"""
        Ft = 2 * 100.0 / 0.05  # 4000 N
        assert result.rack_force_N == pytest.approx(Ft * 0.9)

    def test_shaft_tangential_uses_full_Ft(self, result):
        """轴上切向力 = 完整 Ft（不含效率修正）"""
        Ft = 2 * 100.0 / 0.05  # 4000 N
        assert result.shaft_load.force_y_N == pytest.approx(Ft)

    def test_shaft_axial_force(self, result):
        """轴向力 = Ft × tan(β)"""
        Ft = 2 * 100.0 / 0.05
        assert result.shaft_load.force_x_N == pytest.approx(Ft * math.tan(math.radians(20.0)))

    def test_shaft_radial_force(self, result):
        """径向力 = Ft × tan(αt)"""
        Ft = 2 * 100.0 / 0.05
        assert result.shaft_load.force_z_N == pytest.approx(Ft * math.tan(math.radians(25.0)))

    def test_position(self, result):
        assert result.shaft_load.position_x_mm == pytest.approx(40.0)

    def test_trace_completeness(self, result):
        trace_names = {step.name for step in result.trace}
        assert {"Ft_切向力", "Fa_轴向力", "Fr_径向力", "F_rack_齿条推力"}.issubset(trace_names)


def test_helical_mesh_rejects_non_positive_efficiency():
    with pytest.raises(ValueError, match="效率必须位于"):
        HelicalPinionRackInput(
            torque_input_Nm=100.0,
            pinion_pitch_diameter_mm=50.0,
            helix_angle_deg=20.0,
            transverse_pressure_angle_deg=25.0,
            mesh_efficiency=0.0,
            mesh_position_x_mm=40.0,
        )


def test_rack_load_mapping():
    result = calculate_helical_pinion_rack_mesh(
        HelicalPinionRackInput(
            torque_input_Nm=10.0,
            pinion_pitch_diameter_mm=50.0,
            helix_angle_deg=20.0,
            transverse_pressure_angle_deg=25.0,
            mesh_efficiency=0.9,
            mesh_position_x_mm=90.0,
            rack_mesh_position_u_mm=120.0,
        )
    )

    assert result.rack_load.force_u_N == pytest.approx(result.rack_force_N)
    assert result.rack_load.force_v_N == pytest.approx(result.shaft_load.force_x_N)
    assert result.rack_load.force_w_N == pytest.approx(result.shaft_load.force_z_N)
    assert result.rack_load.position_u_mm == pytest.approx(120.0)
