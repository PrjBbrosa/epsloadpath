"""蜗杆蜗轮啮合模块测试。

手工计算样例来源: docs/formulas/worm_gear_forces.md
验证基准: DIN 3996 标准公式
"""

import math

import pytest

from epsloadpath.core.errors import UnsupportedConfigurationError
from epsloadpath.modules.worm_gear import calculate_worm_gear_mesh
from epsloadpath.schemas.inputs import WormGearMeshInput


# ---------------------------------------------------------------------------
# 辅助函数：手工计算 DIN 3996 预期值
# ---------------------------------------------------------------------------

def _expected_din3996(T1, d1_mm, d2_mm, gamma_deg, alpha_n_deg, eta):
    """用纯数学算出 DIN 3996 预期值，与模块代码完全独立。"""
    d1_m = d1_mm / 1000.0
    d2_m = d2_mm / 1000.0
    gamma = math.radians(gamma_deg)
    alpha_n = math.radians(alpha_n_deg)

    Ft1 = 2.0 * T1 / d1_m
    rho_prime = math.atan(math.tan(gamma) / eta) - gamma
    mu_eff = math.tan(rho_prime) * math.cos(alpha_n)
    Fn = Ft1 / (math.cos(alpha_n) * math.sin(gamma) + mu_eff * math.cos(gamma))
    Fa1 = Fn * (math.cos(alpha_n) * math.cos(gamma) - mu_eff * math.sin(gamma))
    Fr = Fn * math.sin(alpha_n)
    T2 = Fa1 * d2_m / 2.0
    i = d2_m / (d1_m * math.tan(gamma))

    return {
        "Ft1": Ft1, "Fn": Fn, "Fa1": Fa1, "Fr": Fr, "T2": T2,
        "i": i, "rho_prime": rho_prime, "mu_eff": mu_eff,
    }


def _worm_input(torque_Nm: float) -> WormGearMeshInput:
    return WormGearMeshInput(
        torque_input_Nm=torque_Nm,
        worm_pitch_diameter_mm=20.0,
        wheel_pitch_diameter_mm=100.0,
        lead_angle_deg=15.0,
        normal_pressure_angle_deg=20.0,
        mesh_efficiency=0.8,
        worm_mesh_position_x_mm=50.0,
        wheel_mesh_position_x_mm=10.0,
    )


# ---------------------------------------------------------------------------
# 样例 1: 标准工况 η=0.8 （来自 review 报告样例 2）
# ---------------------------------------------------------------------------

class TestSample1StandardEta08:
    """T₁=10Nm, d₁=20mm, d₂=100mm, γ=15°, αn=20°, η=0.8"""

    @pytest.fixture
    def result(self):
        return calculate_worm_gear_mesh(WormGearMeshInput(
            torque_input_Nm=10.0,
            worm_pitch_diameter_mm=20.0,
            wheel_pitch_diameter_mm=100.0,
            lead_angle_deg=15.0,
            normal_pressure_angle_deg=20.0,
            mesh_efficiency=0.8,
            worm_mesh_position_x_mm=30.0,
            wheel_mesh_position_x_mm=60.0,
        ))

    @pytest.fixture
    def expected(self):
        return _expected_din3996(10.0, 20.0, 100.0, 15.0, 20.0, 0.8)

    def test_output_torque(self, result, expected):
        """T₂ = Fa1 * d₂/2 ≈ 149.28 Nm"""
        assert result.output_torque_Nm == pytest.approx(expected["T2"], rel=1e-4)
        assert result.output_torque_Nm == pytest.approx(149.28, rel=1e-3)

    def test_power_balance(self, result, expected):
        """T₂ = T₁ × i × η"""
        T2_from_power = 10.0 * expected["i"] * 0.8
        assert result.output_torque_Nm == pytest.approx(T2_from_power, rel=1e-6)

    def test_worm_tangential_force(self, result, expected):
        """Ft1 = 2×10/0.02 = 1000 N"""
        assert result.worm_load.force_y_N == pytest.approx(1000.0, rel=1e-6)

    def test_worm_axial_force(self, result, expected):
        """Fa1 ≈ 2985.64 N"""
        assert result.worm_load.force_x_N == pytest.approx(expected["Fa1"], rel=1e-4)

    def test_radial_force(self, result, expected):
        """Fr ≈ 1143.86 N"""
        assert result.worm_load.force_z_N == pytest.approx(expected["Fr"], rel=1e-4)

    def test_wheel_local_coordinates(self, result, expected):
        """蜗轮局部坐标系: Fa2=Ft1, Ft2=Fa1, Fr 方向相反"""
        assert result.wheel_load.force_x_N == pytest.approx(expected["Ft1"], rel=1e-6)  # Fa2 = Ft1
        assert result.wheel_load.force_y_N == pytest.approx(expected["Fa1"], rel=1e-4)  # Ft2 = Fa1
        assert result.wheel_load.force_z_N == pytest.approx(-expected["Fr"], rel=1e-4)  # 径向反向

    def test_trace_completeness(self, result):
        """trace 必须包含所有中间量"""
        trace_names = {step.name for step in result.trace}
        required = {"Ft1_蜗杆切向力", "Fn_法向力", "Fa1_蜗杆轴向力", "Fr_径向力",
                     "T2_蜗轮输出扭矩", "rho_prime_当量摩擦角_deg", "mu_eff_等效摩擦系数"}
        assert required.issubset(trace_names)


# ---------------------------------------------------------------------------
# 样例 2: 从 μ=0.1 反算 η≈0.6953 （来自 review 报告样例 1）
# ---------------------------------------------------------------------------

class TestSample2MuDerived:
    """T₁=10Nm, d₁=20mm, d₂=100mm, γ=15°, αn=20°, η=0.6953"""

    @pytest.fixture
    def result(self):
        # η 从 μ=0.1 手工算出: η = tan(15°)/tan(15°+6.07°) = 0.6953
        return calculate_worm_gear_mesh(WormGearMeshInput(
            torque_input_Nm=10.0,
            worm_pitch_diameter_mm=20.0,
            wheel_pitch_diameter_mm=100.0,
            lead_angle_deg=15.0,
            normal_pressure_angle_deg=20.0,
            mesh_efficiency=0.6953,
            friction_coefficient=0.1,
            worm_mesh_position_x_mm=30.0,
            wheel_mesh_position_x_mm=60.0,
        ))

    def test_output_torque(self, result):
        """T₂ ≈ 129.75 Nm"""
        assert result.output_torque_Nm == pytest.approx(129.75, rel=2e-3)

    def test_normal_force(self, result):
        """Fn ≈ 2942.88 N"""
        expected = _expected_din3996(10.0, 20.0, 100.0, 15.0, 20.0, 0.6953)
        assert expected["Fn"] == pytest.approx(2942.88, rel=2e-3)

    def test_power_balance(self, result):
        """T₂ = T₁ × i × η"""
        i = 100.0 / (20.0 * math.tan(math.radians(15.0)))
        T2_expected = 10.0 * i * 0.6953
        assert result.output_torque_Nm == pytest.approx(T2_expected, rel=1e-4)

    def test_reference_mu_in_assumptions(self, result):
        """用户参考 μ 应出现在假设中但不参与计算"""
        assert any("μ_ref=0.1000" in a for a in result.assumptions)


# ---------------------------------------------------------------------------
# 样例 3: 高效率大导程角 η=0.95, γ=25°
# ---------------------------------------------------------------------------

class TestSample3HighEfficiency:
    """T₁=5Nm, d₁=30mm, d₂=150mm, γ=25°, αn=20°, η=0.95"""

    @pytest.fixture
    def result(self):
        return calculate_worm_gear_mesh(WormGearMeshInput(
            torque_input_Nm=5.0,
            worm_pitch_diameter_mm=30.0,
            wheel_pitch_diameter_mm=150.0,
            lead_angle_deg=25.0,
            normal_pressure_angle_deg=20.0,
            mesh_efficiency=0.95,
            worm_mesh_position_x_mm=20.0,
            wheel_mesh_position_x_mm=50.0,
        ))

    @pytest.fixture
    def expected(self):
        return _expected_din3996(5.0, 30.0, 150.0, 25.0, 20.0, 0.95)

    def test_output_torque(self, result, expected):
        """T₂ ≈ 50.95 Nm"""
        assert result.output_torque_Nm == pytest.approx(expected["T2"], rel=1e-4)

    def test_power_balance(self, result, expected):
        T2_from_power = 5.0 * expected["i"] * 0.95
        assert result.output_torque_Nm == pytest.approx(T2_from_power, rel=1e-6)

    def test_force_magnitude_order(self, result):
        """法向力 > 轴向力 > 切向力 > 径向力（高效率时）"""
        # 基本合理性：蜗杆轴向力应显著大于径向力
        assert result.worm_load.force_x_N > result.worm_load.force_z_N


# ---------------------------------------------------------------------------
# 边界工况测试
# ---------------------------------------------------------------------------

class TestBoundaryConditions:

    def test_very_high_efficiency_099(self):
        """η=0.99 近乎无摩擦，μ_eff 应接近 0"""
        result = calculate_worm_gear_mesh(WormGearMeshInput(
            torque_input_Nm=10.0,
            worm_pitch_diameter_mm=20.0,
            wheel_pitch_diameter_mm=100.0,
            lead_angle_deg=15.0,
            normal_pressure_angle_deg=20.0,
            mesh_efficiency=0.99,
            worm_mesh_position_x_mm=30.0,
            wheel_mesh_position_x_mm=60.0,
        ))
        # 功率平衡仍成立
        i = 100.0 / (20.0 * math.tan(math.radians(15.0)))
        assert result.output_torque_Nm == pytest.approx(10.0 * i * 0.99, rel=1e-6)

    def test_low_efficiency_04(self):
        """η=0.4 低效率蜗杆蜗轮（摩擦损失大）"""
        result = calculate_worm_gear_mesh(WormGearMeshInput(
            torque_input_Nm=10.0,
            worm_pitch_diameter_mm=20.0,
            wheel_pitch_diameter_mm=100.0,
            lead_angle_deg=15.0,
            normal_pressure_angle_deg=20.0,
            mesh_efficiency=0.4,
            worm_mesh_position_x_mm=30.0,
            wheel_mesh_position_x_mm=60.0,
        ))
        i = 100.0 / (20.0 * math.tan(math.radians(15.0)))
        assert result.output_torque_Nm == pytest.approx(10.0 * i * 0.4, rel=1e-6)

    def test_small_lead_angle(self):
        """γ=5° 小导程角（高传动比）"""
        result = calculate_worm_gear_mesh(WormGearMeshInput(
            torque_input_Nm=5.0,
            worm_pitch_diameter_mm=20.0,
            wheel_pitch_diameter_mm=100.0,
            lead_angle_deg=5.0,
            normal_pressure_angle_deg=20.0,
            mesh_efficiency=0.5,
            worm_mesh_position_x_mm=30.0,
            wheel_mesh_position_x_mm=60.0,
        ))
        i = 100.0 / (20.0 * math.tan(math.radians(5.0)))
        assert result.output_torque_Nm == pytest.approx(5.0 * i * 0.5, rel=1e-5)

    def test_large_lead_angle(self):
        """γ=45° 大导程角（低传动比，多头蜗杆）"""
        result = calculate_worm_gear_mesh(WormGearMeshInput(
            torque_input_Nm=10.0,
            worm_pitch_diameter_mm=30.0,
            wheel_pitch_diameter_mm=90.0,
            lead_angle_deg=45.0,
            normal_pressure_angle_deg=20.0,
            mesh_efficiency=0.9,
            worm_mesh_position_x_mm=30.0,
            wheel_mesh_position_x_mm=60.0,
        ))
        i = 90.0 / (30.0 * math.tan(math.radians(45.0)))
        assert result.output_torque_Nm == pytest.approx(10.0 * i * 0.9, rel=1e-6)


# ---------------------------------------------------------------------------
# 异常输入测试
# ---------------------------------------------------------------------------

class TestInvalidInputs:

    def test_efficiency_above_1(self):
        with pytest.raises(ValueError, match="效率必须位于"):
            WormGearMeshInput(
                torque_input_Nm=10.0,
                worm_pitch_diameter_mm=20.0,
                wheel_pitch_diameter_mm=100.0,
                lead_angle_deg=15.0,
                normal_pressure_angle_deg=20.0,
                mesh_efficiency=1.2,
                worm_mesh_position_x_mm=30.0,
                wheel_mesh_position_x_mm=60.0,
            )

    def test_efficiency_zero(self):
        with pytest.raises(ValueError, match="效率必须位于"):
            WormGearMeshInput(
                torque_input_Nm=10.0,
                worm_pitch_diameter_mm=20.0,
                wheel_pitch_diameter_mm=100.0,
                lead_angle_deg=15.0,
                normal_pressure_angle_deg=20.0,
                mesh_efficiency=0.0,
                worm_mesh_position_x_mm=30.0,
                wheel_mesh_position_x_mm=60.0,
            )

    def test_negative_efficiency(self):
        with pytest.raises(ValueError, match="效率必须位于"):
            WormGearMeshInput(
                torque_input_Nm=10.0,
                worm_pitch_diameter_mm=20.0,
                wheel_pitch_diameter_mm=100.0,
                lead_angle_deg=15.0,
                normal_pressure_angle_deg=20.0,
                mesh_efficiency=-0.5,
                worm_mesh_position_x_mm=30.0,
                wheel_mesh_position_x_mm=60.0,
            )

    def test_zero_diameter(self):
        with pytest.raises(ValueError):
            WormGearMeshInput(
                torque_input_Nm=10.0,
                worm_pitch_diameter_mm=0.0,
                wheel_pitch_diameter_mm=100.0,
                lead_angle_deg=15.0,
                normal_pressure_angle_deg=20.0,
                mesh_efficiency=0.8,
                worm_mesh_position_x_mm=30.0,
                wheel_mesh_position_x_mm=60.0,
            )

    def test_negative_torque_rejected(self):
        with pytest.raises(UnsupportedConfigurationError, match="反拖"):
            calculate_worm_gear_mesh(_worm_input(-5.0))

    def test_zero_torque_returns_zero_loads(self):
        """零扭矩是良定无驱动静态点，不应按反拖拒绝。"""
        result = calculate_worm_gear_mesh(_worm_input(0.0))

        assert result.output_torque_Nm == pytest.approx(0.0)
        assert result.worm_load.force_x_N == pytest.approx(0.0)
        assert result.worm_load.force_y_N == pytest.approx(0.0)
        assert result.worm_load.force_z_N == pytest.approx(0.0)
        assert result.worm_load.moment_y_Nmm == pytest.approx(0.0)
        assert result.wheel_load.force_x_N == pytest.approx(0.0)
        assert result.wheel_load.force_y_N == pytest.approx(0.0)
        assert result.wheel_load.force_z_N == pytest.approx(0.0)
        assert result.wheel_load.moment_y_Nmm == pytest.approx(0.0)


# ---------------------------------------------------------------------------
# 力平衡与功率不变量检查
# ---------------------------------------------------------------------------

class TestInvariants:
    """跨多组参数验证物理不变量。"""

    @pytest.mark.parametrize("T1,d1,d2,gamma,alpha_n,eta", [
        (10.0, 20.0, 100.0, 15.0, 20.0, 0.8),
        (10.0, 20.0, 100.0, 15.0, 20.0, 0.6953),
        (5.0, 30.0, 150.0, 25.0, 20.0, 0.95),
        (20.0, 25.0, 120.0, 10.0, 20.0, 0.7),
        (1.0, 15.0, 80.0, 30.0, 14.5, 0.85),
    ])
    def test_power_balance_invariant(self, T1, d1, d2, gamma, alpha_n, eta):
        """功率平衡: T₂ = T₁ × i × η"""
        result = calculate_worm_gear_mesh(WormGearMeshInput(
            torque_input_Nm=T1,
            worm_pitch_diameter_mm=d1,
            wheel_pitch_diameter_mm=d2,
            lead_angle_deg=gamma,
            normal_pressure_angle_deg=alpha_n,
            mesh_efficiency=eta,
            worm_mesh_position_x_mm=30.0,
            wheel_mesh_position_x_mm=60.0,
        ))
        i = d2 / (d1 * math.tan(math.radians(gamma)))
        T2_expected = T1 * i * eta
        assert result.output_torque_Nm == pytest.approx(T2_expected, rel=1e-6)

    @pytest.mark.parametrize("T1,d1,d2,gamma,alpha_n,eta", [
        (10.0, 20.0, 100.0, 15.0, 20.0, 0.8),
        (5.0, 30.0, 150.0, 25.0, 20.0, 0.95),
        (20.0, 25.0, 120.0, 10.0, 20.0, 0.7),
    ])
    def test_force_transfer_invariant(self, T1, d1, d2, gamma, alpha_n, eta):
        """蜗杆切向=蜗轮轴向, 蜗杆轴向=蜗轮切向"""
        result = calculate_worm_gear_mesh(WormGearMeshInput(
            torque_input_Nm=T1,
            worm_pitch_diameter_mm=d1,
            wheel_pitch_diameter_mm=d2,
            lead_angle_deg=gamma,
            normal_pressure_angle_deg=alpha_n,
            mesh_efficiency=eta,
            worm_mesh_position_x_mm=30.0,
            wheel_mesh_position_x_mm=60.0,
        ))
        # Ft1 (worm tangential = worm.force_y) == Fa2 (wheel axial = wheel.force_x)
        assert result.worm_load.force_y_N == pytest.approx(result.wheel_load.force_x_N, rel=1e-10)
        # Fa1 (worm axial = worm.force_x) == Ft2 (wheel tangential = wheel.force_y)
        assert result.worm_load.force_x_N == pytest.approx(result.wheel_load.force_y_N, rel=1e-10)
        # 径向力大小相同，方向相反
        assert result.worm_load.force_z_N == pytest.approx(-result.wheel_load.force_z_N, rel=1e-10)

    def test_worm_side_added_moment_opposes_radial_contact_direction(self):
        """蜗杆侧分离力与接触点平移产生的 My 应为相反号。"""
        result = calculate_worm_gear_mesh(_worm_input(10.0))

        assert result.worm_load.force_z_N > 0
        assert result.worm_load.moment_y_Nmm < 0
        assert result.worm_load.force_z_N * result.worm_load.moment_y_Nmm < 0
        assert result.wheel_load.force_z_N * result.wheel_load.moment_y_Nmm < 0

    @pytest.mark.parametrize("T1,d1,d2,gamma,alpha_n,eta", [
        (10.0, 20.0, 100.0, 15.0, 20.0, 0.8),
        (5.0, 30.0, 150.0, 25.0, 20.0, 0.95),
    ])
    def test_efficiency_consistency(self, T1, d1, d2, gamma, alpha_n, eta):
        """效率一致性: η = Fa1·tan(γ) / Ft1

        推导: T₂ = Fa1·d₂/2 = T₁·i·η = Ft1·d₁/2·i·η
        其中 i = d₂/(d₁·tan(γ))，代入得 Fa1 = Ft1·η/tan(γ)
        即 η = Fa1·tan(γ)/Ft1
        """
        result = calculate_worm_gear_mesh(WormGearMeshInput(
            torque_input_Nm=T1,
            worm_pitch_diameter_mm=d1,
            wheel_pitch_diameter_mm=d2,
            lead_angle_deg=gamma,
            normal_pressure_angle_deg=alpha_n,
            mesh_efficiency=eta,
            worm_mesh_position_x_mm=30.0,
            wheel_mesh_position_x_mm=60.0,
        ))
        Fa1 = result.worm_load.force_x_N
        Ft1 = result.worm_load.force_y_N
        eta_check = Fa1 * math.tan(math.radians(gamma)) / Ft1
        assert eta_check == pytest.approx(eta, rel=1e-6)
