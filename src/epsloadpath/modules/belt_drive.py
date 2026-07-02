"""皮带带轮传动模块。

公式来源: Euler/capstan 带摩擦公式 T1/T2 = e^(μθ)。
经验系数来源: 输入配置中的摩擦系数 μ 与包角 θ。
假设条件: 刚性带轮，忽略带质量、离心力、滑差。
适用工况: 静态/准静态传动。
简化条件: 平行轴无轴向力，带段近似平行，轴载取 T1+T2。

坐标系约定:
  每个带轮的 ShaftLoad 在该带轮所在轴的局部坐标系中表达，
  +z = 从本带轮指向对方带轮的连心线方向。皮带合拉力把两轴拉向彼此，
  故 driver/driven 两侧 force_z_N 同为 +belt_pull_N。

双向扭矩约定:
  input_torque_Nm 带符号；张力按 |Ft| 计算恒正，紧边随转向交换
  （checks["direction"] 标注），output_torque_Nm 符号跟随输入。
"""

import math
from typing import Any

from epsloadpath.core.block import BlockMeta, BlockResult
from epsloadpath.core.coupling import CouplingBlock
from epsloadpath.core.ports import PhysicalQuantity, Port, PortDirection
from epsloadpath.core.tracing import TraceStep
from epsloadpath.schemas.inputs import BeltDriveConfig, ShaftLoad


class BeltDriveBlock(CouplingBlock):
    """皮带带轮耦合块，输出下游扭矩与两带轮轴载。"""

    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="belt_drive", version="0.1", description="Euler capstan 皮带传动")

    @property
    def ports(self) -> list[Port]:
        quantity = PhysicalQuantity
        return [
            Port(name="input_torque_Nm", direction=PortDirection.IN, quantity=quantity.TORQUE),
            Port(name="speed_rpm", direction=PortDirection.IN, quantity=quantity.SPEED),
            Port(name="config", direction=PortDirection.IN, quantity=quantity.CONFIG),
            Port(name="output_torque_Nm", direction=PortDirection.OUT, quantity=quantity.TORQUE),
            Port(name="tight_tension_N", direction=PortDirection.OUT, quantity=quantity.FORCE),
            Port(name="slack_tension_N", direction=PortDirection.OUT, quantity=quantity.FORCE),
            Port(name="driver_shaft_load", direction=PortDirection.OUT, quantity=quantity.SHAFT_LOAD),
            Port(name="driven_shaft_load", direction=PortDirection.OUT, quantity=quantity.SHAFT_LOAD),
            Port(name="checks", direction=PortDirection.OUT, quantity=quantity.DIAGNOSTIC),
        ]

    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        input_torque_Nm = inputs["input_torque_Nm"]
        config = BeltDriveConfig(**inputs["config"])

        driver_diameter_m = config.driver_pitch_diameter_mm / 1000.0
        driven_diameter_m = config.driven_pitch_diameter_mm / 1000.0
        wrap_angle_rad = math.radians(config.wrap_angle_deg)
        mu_theta = config.friction_coefficient * wrap_angle_rad
        capstan_ratio = math.exp(mu_theta)

        torque_sign = 1.0 if input_torque_Nm >= 0.0 else -1.0
        tangential_force_N = 2.0 * abs(input_torque_Nm) / driver_diameter_m
        slack_tension_N = tangential_force_N / (capstan_ratio - 1.0)
        tight_tension_N = slack_tension_N * capstan_ratio
        output_torque_Nm = (
            torque_sign
            * tangential_force_N
            * (driven_diameter_m / 2.0)
            * config.transmission_efficiency
        )
        belt_pull_N = tight_tension_N + slack_tension_N
        direction = "forward" if torque_sign > 0.0 else "reverse"

        driver_load = ShaftLoad(
            name="belt_driver",
            position_x_mm=config.driver_mesh_position_x_mm,
            force_x_N=0.0,
            force_y_N=0.0,
            force_z_N=belt_pull_N,
        )
        driven_load = ShaftLoad(
            name="belt_driven",
            position_x_mm=config.driven_mesh_position_x_mm,
            force_x_N=0.0,
            force_y_N=0.0,
            force_z_N=belt_pull_N,
        )
        warnings: list[str] = []
        if mu_theta < 0.05:
            warnings.append(f"摩擦包角 μθ={mu_theta:.4f} 很小，所需初始张力可能异常偏大")

        return BlockResult(
            outputs={
                "output_torque_Nm": output_torque_Nm,
                "tight_tension_N": tight_tension_N,
                "slack_tension_N": slack_tension_N,
                "driver_shaft_load": driver_load,
                "driven_shaft_load": driven_load,
                "checks": {
                    "warnings": warnings,
                    "belt_pull_N": belt_pull_N,
                    "mu_theta": mu_theta,
                    "direction": direction,
                },
            },
            assumptions=[
                "Euler/capstan 摩擦模型",
                "刚性带轮，忽略带质量、离心力、滑差",
                "平行轴无轴向力，轴载取 T1+T2",
                "两带轮轴载各在其局部坐标系，+z 指向对方带轮",
            ],
            trace=[
                TraceStep(name="Ft_有效切向力", expression="2*|T|/d_driver", value=tangential_force_N),
                TraceStep(name="exp_mu_theta", expression="e^(μθ)", value=capstan_ratio),
                TraceStep(name="T1_紧边张力", expression="T2*e^(μθ)", value=tight_tension_N),
                TraceStep(name="T2_松边张力", expression="Ft/(e^(μθ)-1)", value=slack_tension_N),
                TraceStep(name="T_out_输出扭矩", expression="sign(T)*Ft*d_driven/2*η", value=output_torque_Nm),
                TraceStep(name="S_轴载", expression="T1+T2", value=belt_pull_N),
            ],
        )
