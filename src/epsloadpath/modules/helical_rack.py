"""斜齿轮齿条啮合载荷分析模块。

公式来源: ISO 21771, Niemann Maschinenelemente Band 2
假设条件: 刚性啮合，忽略齿面变形
适用工况: 静态/准静态
简化条件: 单齿啮合对，忽略齿面磨损

力分解约定:
  轴载荷基于齿面上的完整切向力 Ft = 2T/d（效率损失不影响轴承载荷）。
  齿条有效推力 = Ft × η（效率损失体现在输出侧）。
  双向扭矩下 Ft、Fa、rack_force 随符号翻转；分离力 Fr 恒正。

坐标系约定（小齿轮轴局部坐标系）:
  x = 轴向（螺旋方向产生的轴向力）
  y = 切向（驱动方向）
  z = 径向（压力角方向）
"""

from math import radians, tan

from epsloadpath.core.tracing import TraceStep
from epsloadpath.schemas.inputs import HelicalPinionRackInput, RackLoad, ShaftLoad
from epsloadpath.schemas.outputs import HelicalPinionRackResult


def calculate_helical_pinion_rack_mesh(input_data: HelicalPinionRackInput) -> HelicalPinionRackResult:
    """根据小齿轮扭矩计算斜齿轮齿条啮合力。

    计算步骤:
      1. Ft = 2·T/d                     小齿轮切向力
      2. Fa = Ft·tan(β)                 轴向力（螺旋角引起）
      3. Fr = |Ft|·tan(αt)              径向分离力（压力角引起）
      4. F_rack = Ft·η                  齿条有效推力

    双向扭矩约定:
      torque_input_Nm 带符号，正=约定正转向。Ft、Fa、rack_force 随符号翻转；
      分离力 Fr 恒正（W 方向 = 小齿轮推离齿条）。
    """
    pinion_pitch_diameter_m = input_data.pinion_pitch_diameter_mm / 1000.0

    # 齿面上的完整切向力（轴上载荷的基础）
    tangential_force_N = 2.0 * input_data.torque_input_Nm / pinion_pitch_diameter_m

    # 齿条有效推力（含效率损失）
    rack_force_N = tangential_force_N * input_data.mesh_efficiency

    # 轴上载荷基于完整 Ft
    axial_force_N = tangential_force_N * tan(radians(input_data.helix_angle_deg))
    radial_force_N = abs(tangential_force_N) * tan(radians(input_data.transverse_pressure_angle_deg))

    # 附加弯矩：接触点位于分离力相反侧，平移到轴线产生 My = Fa × (-r)
    r_mm = input_data.pinion_pitch_diameter_mm / 2.0
    contact_lever_z_mm = -r_mm
    moment_y_Nmm = axial_force_N * contact_lever_z_mm

    shaft_load = ShaftLoad(
        name="helical_mesh",
        position_x_mm=input_data.mesh_position_x_mm,
        force_x_N=axial_force_N,
        force_y_N=tangential_force_N,
        force_z_N=radial_force_N,
        moment_y_Nmm=moment_y_Nmm,
    )
    rack_load = RackLoad(
        name="pinion_rack",
        position_u_mm=input_data.rack_mesh_position_u_mm,
        force_u_N=rack_force_N,
        force_v_N=axial_force_N,
        force_w_N=radial_force_N,
    )
    return HelicalPinionRackResult(
        rack_force_N=rack_force_N,
        shaft_load=shaft_load,
        rack_load=rack_load,
        assumptions=[
            "ISO 21771 标准力分解",
            "刚性啮合，忽略齿面变形",
            f"啮合效率={input_data.mesh_efficiency:.3f}（仅影响齿条推力）",
        ],
        trace=[
            TraceStep(name="Ft_切向力", expression="2·T/d", value=tangential_force_N),
            TraceStep(name="Fa_轴向力", expression="Ft·tan(β)", value=axial_force_N),
            TraceStep(name="Fr_径向力", expression="|Ft|·tan(αt)", value=radial_force_N),
            TraceStep(name="F_rack_齿条推力", expression="Ft·η", value=rack_force_N),
            TraceStep(name="rack_load_U_行程力", expression="Ft·η", value=rack_load.force_u_N),
            TraceStep(name="rack_load_V_侧向力", expression="Fa", value=rack_load.force_v_N),
            TraceStep(name="rack_load_W_分离力", expression="Fr", value=rack_load.force_w_N),
            TraceStep(name="My_附加弯矩", expression="Fa·(-r)", value=moment_y_Nmm),
        ],
    )
