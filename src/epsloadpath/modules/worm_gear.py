"""蜗杆蜗轮啮合载荷分析模块。

公式来源: DIN 3996:2019, Niemann Maschinenelemente Band 3
经验系数: 无硬编码经验系数，所有参数由用户输入
假设条件: 刚性啮合，忽略热变形和弹性变形，单齿啮合
适用工况: 静态/准静态，转速 < 3000 rpm，仅蜗杆驱动（正输入扭矩）；反拖未建模
简化条件: 忽略齿面磨损，忽略轴向窜动

设计决策（方案B）:
  η 为主输入，从 η 反推等效摩擦系数 μ_eff 用于 DIN 3996 力分解。
  用户提供的 μ 仅作参考对比，不参与力的计算。
  这确保力和扭矩 100% 自洽。

坐标系约定:
  蜗杆轴局部坐标系: x=轴向, y=切向, z=径向
  蜗轮轴局部坐标系: x=轴向, y=切向, z=径向
  蜗杆轴与蜗轮轴相互垂直（90° 交叉）:
    蜗杆切向方向 = 蜗轮轴向方向 (Ft1 = Fa2)
    蜗杆轴向方向 = 蜗轮切向方向 (Fa1 = Ft2)
"""

from math import atan, cos, radians, sin, tan

from epsloadpath.core.errors import UnsupportedConfigurationError
from epsloadpath.core.tracing import TraceStep
from epsloadpath.schemas.inputs import ShaftLoad, WormGearMeshInput
from epsloadpath.schemas.outputs import WormGearMeshResult


def calculate_worm_gear_mesh(input_data: WormGearMeshInput) -> WormGearMeshResult:
    """根据蜗杆输入扭矩计算蜗杆蜗轮啮合载荷（DIN 3996）。

    计算步骤:
      1. Ft1 = 2·T₁/d₁                          蜗杆切向力
      2. ρ' = arctan(tan(γ)/η) - γ               从η反推当量摩擦角
      3. μ_eff = tan(ρ')·cos(αn)                  等效摩擦系数
      4. Fn = Ft1/(cos(αn)·sin(γ)+μ_eff·cos(γ))  法向力
      5. Fa1 = Fn·(cos(αn)·cos(γ)-μ_eff·sin(γ))  蜗杆轴向力
      6. Fr = Fn·sin(αn)                          径向力
      7. T₂ = Fa1·d₂/2                           蜗轮输出扭矩

    输入边界:
      torque_input_Nm 必须为正；零/负输入对应反拖或无驱动工况，需要独立模型。
    """
    if input_data.torque_input_Nm <= 0.0:
        raise UnsupportedConfigurationError(
            "蜗杆副暂不支持零/负输入扭矩（反拖工况需独立的反拖效率/自锁模型）"
        )

    # 单位转换
    d1_m = input_data.worm_pitch_diameter_mm / 1000.0
    d2_m = input_data.wheel_pitch_diameter_mm / 1000.0
    gamma = radians(input_data.lead_angle_deg)
    alpha_n = radians(input_data.normal_pressure_angle_deg)
    eta = input_data.mesh_efficiency

    # 步骤 1: 蜗杆切向力
    Ft1 = 2.0 * input_data.torque_input_Nm / d1_m

    # 步骤 2: 从 η 反推当量摩擦角 ρ'
    rho_prime = atan(tan(gamma) / eta) - gamma

    # 步骤 3: 等效摩擦系数
    mu_eff = tan(rho_prime) * cos(alpha_n)

    # 步骤 4: 啮合法向力 (DIN 3996)
    Fn = Ft1 / (cos(alpha_n) * sin(gamma) + mu_eff * cos(gamma))

    # 步骤 5: 蜗杆轴向力 = 蜗轮切向力
    Fa1 = Fn * (cos(alpha_n) * cos(gamma) - mu_eff * sin(gamma))

    # 步骤 6: 径向力
    Fr = Fn * sin(alpha_n)

    # 步骤 7: 蜗轮输出扭矩
    # Fa1 即蜗轮切向力 Ft2，T₂ = Ft2 * d₂/2
    output_torque_Nm = Fa1 * d2_m / 2.0

    # 蜗杆/蜗轮力的对应关系（90° 轴交叉，各用局部坐标系）
    # 蜗杆: (Fa1, Ft1, Fr)
    # 蜗轮: (Fa2=Ft1, Ft2=Fa1, -Fr)  径向力方向相反
    Fa2 = Ft1   # 蜗轮轴向力 = 蜗杆切向力
    Ft2 = Fa1   # 蜗轮切向力 = 蜗杆轴向力

    # 附加弯矩：齿面力作用在分度圆半径处，平移到轴线产生集中弯矩
    # r⃗ × F⃗ = (0, 0, r) × (Fx, Fy, Fz) → My = r·Fx（轴向力产生弯矩）
    r1_mm = input_data.worm_pitch_diameter_mm / 2.0   # 蜗杆分度圆半径
    r2_mm = input_data.wheel_pitch_diameter_mm / 2.0   # 蜗轮分度圆半径
    worm_moment_y_Nmm = Fa1 * r1_mm    # 蜗杆轴向力在蜗杆分度圆处的弯矩
    wheel_moment_y_Nmm = Fa2 * r2_mm   # 蜗轮轴向力在蜗轮分度圆处的弯矩

    worm_load = ShaftLoad(
        name="worm_mesh",
        position_x_mm=input_data.worm_mesh_position_x_mm,
        force_x_N=Fa1,             # 蜗杆轴向力
        force_y_N=Ft1,             # 蜗杆切向力（不含效率修正）
        force_z_N=Fr,              # 蜗杆径向力
        moment_y_Nmm=worm_moment_y_Nmm,  # 轴向力×蜗杆半径
    )
    wheel_load = ShaftLoad(
        name="wheel_mesh",
        position_x_mm=input_data.wheel_mesh_position_x_mm,
        force_x_N=Fa2,             # 蜗轮轴向力 = 蜗杆切向力
        force_y_N=Ft2,             # 蜗轮切向力 = 蜗杆轴向力
        force_z_N=-Fr,             # 蜗轮径向力，方向相反
        moment_y_Nmm=wheel_moment_y_Nmm,  # 轴向力×蜗轮半径
    )

    # 构建假设条件列表
    assumptions = [
        "DIN 3996 标准力分解",
        "刚性啮合，忽略热变形和弹性变形",
        "仅支持蜗杆驱动正输入扭矩；反拖工况未建模",
        f"啮合效率 η={eta:.4f}（主输入）",
        f"等效摩擦系数 μ_eff={mu_eff:.6f}（从η反推）",
    ]
    if input_data.friction_coefficient is not None:
        assumptions.append(
            f"用户参考摩擦系数 μ_ref={input_data.friction_coefficient:.4f}（未参与计算）"
        )

    # 传动比（用于验证）
    i = d2_m / (d1_m * tan(gamma))

    trace = [
        TraceStep(name="Ft1_蜗杆切向力", expression="2·T₁/d₁", value=Ft1),
        TraceStep(name="rho_prime_当量摩擦角_deg", expression="arctan(tan(γ)/η)-γ", value=rho_prime * 180 / 3.141592653589793),
        TraceStep(name="mu_eff_等效摩擦系数", expression="tan(ρ')·cos(αn)", value=mu_eff),
        TraceStep(name="Fn_法向力", expression="Ft1/(cos(αn)·sin(γ)+μ_eff·cos(γ))", value=Fn),
        TraceStep(name="Fa1_蜗杆轴向力", expression="Fn·(cos(αn)·cos(γ)-μ_eff·sin(γ))", value=Fa1),
        TraceStep(name="Fr_径向力", expression="Fn·sin(αn)", value=Fr),
        TraceStep(name="T2_蜗轮输出扭矩", expression="Fa1·d₂/2", value=output_torque_Nm),
        TraceStep(name="i_传动比", expression="d₂/(d₁·tan(γ))", value=i),
        TraceStep(name="T2_验证_功率平衡", expression="T₁·i·η", value=input_data.torque_input_Nm * i * eta),
        TraceStep(name="My_worm_附加弯矩", expression="Fa1·r₁", value=worm_moment_y_Nmm),
        TraceStep(name="My_wheel_附加弯矩", expression="Fa2·r₂", value=wheel_moment_y_Nmm),
    ]

    return WormGearMeshResult(
        output_torque_Nm=output_torque_Nm,
        worm_load=worm_load,
        wheel_load=wheel_load,
        assumptions=assumptions,
        trace=trace,
    )
