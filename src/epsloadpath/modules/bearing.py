"""滚动轴承载荷/寿命模块。

公式来源: ISO 281 基本额定寿命与 SKF 静额定载荷当量模型。
经验系数来源: 轴承参数库中的 X、X0、Y0、e/Y 表。
假设条件: 忽略润滑、温度、污染修正。
适用工况: 静态/准静态支承反力复核。
简化条件: 反力 x 为轴向，y/z 为径向分量。
"""

import math
from typing import Any

from epsloadpath.core.block import BlockBase, BlockMeta, BlockResult
from epsloadpath.core.ports import PhysicalQuantity, Port, PortDirection
from epsloadpath.core.tracing import TraceStep
from epsloadpath.data.bearings.loader import interpolate_e_Y, load_bearing
from epsloadpath.schemas.outputs import BearingReaction

_LIFE_EXPONENT = {"ball": 3.0, "roller": 10.0 / 3.0}


class BearingBlock(BlockBase):
    """轴承 block，消费支承反力并计算当量载荷、静安全和 L10 寿命。"""

    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="bearing", version="0.1", description="ISO 281/SKF 轴承载荷寿命")

    @property
    def ports(self) -> list[Port]:
        quantity = PhysicalQuantity
        return [
            Port(name="reaction", direction=PortDirection.IN, quantity=quantity.BEARING_REACTION),
            Port(name="speed_rpm", direction=PortDirection.IN, quantity=quantity.SPEED),
            Port(name="config", direction=PortDirection.IN, quantity=quantity.CONFIG),
            Port(name="P_N", direction=PortDirection.OUT, quantity=quantity.FORCE),
            Port(name="P0_N", direction=PortDirection.OUT, quantity=quantity.FORCE),
            Port(name="S0", direction=PortDirection.OUT, quantity=quantity.SCALAR),
            Port(name="L10_Mrev", direction=PortDirection.OUT, quantity=quantity.SCALAR),
            Port(name="L10h", direction=PortDirection.OUT, quantity=quantity.SCALAR),
            Port(name="checks", direction=PortDirection.OUT, quantity=quantity.DIAGNOSTIC),
        ]

    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        reaction: BearingReaction = inputs["reaction"]
        config: dict[str, Any] = inputs["config"]
        speed_rpm = inputs.get("speed_rpm")
        bearing_data = load_bearing(config["designation"])
        s0_min = config.get("s0_min", 1.0 if bearing_data.type == "ball" else 1.5)

        radial_force_N = math.hypot(reaction.force_y_N, reaction.force_z_N)
        axial_force_N = abs(reaction.force_x_N)

        P0_N = max(
            radial_force_N,
            bearing_data.X0 * radial_force_N + bearing_data.Y0 * axial_force_N,
        )
        S0 = bearing_data.C0_static_N / P0_N if P0_N > 0.0 else math.inf

        fa_over_c0 = axial_force_N / bearing_data.C0_static_N
        e, Y = interpolate_e_Y(bearing_data, fa_over_c0)
        if radial_force_N <= 0.0:
            P_N = Y * axial_force_N
        elif axial_force_N / radial_force_N <= e:
            P_N = radial_force_N
        else:
            P_N = bearing_data.X * radial_force_N + Y * axial_force_N

        life_exponent = _LIFE_EXPONENT[bearing_data.type]
        L10_Mrev = (bearing_data.C_dynamic_N / P_N) ** life_exponent if P_N > 0.0 else math.inf
        L10h = None
        if speed_rpm is not None and speed_rpm > 0.0:
            L10h = 1e6 / (60.0 * speed_rpm) * L10_Mrev

        warnings: list[str] = []
        if not bearing_data.axial_capable and axial_force_N > 0.0:
            warnings.append("该轴承不承受轴向载荷，当前轴向力超出适用范围")
        if S0 < s0_min:
            warnings.append(f"静安全 S0={S0:.2f} 低于阈值 {s0_min}")
        if speed_rpm is not None and speed_rpm > bearing_data.limiting_speed_rpm:
            warnings.append(f"转速 {speed_rpm} rpm 超过极限 {bearing_data.limiting_speed_rpm} rpm")
        checks = {
            "warnings": warnings,
            "Fr_N": radial_force_N,
            "Fa_N": axial_force_N,
            "e": e,
            "Y": Y,
        }
        has_applied_load = radial_force_N > 0.0 or axial_force_N > 0.0
        if not has_applied_load:
            checks["load_case"] = "无载"
            warnings.append("零载荷工况，静安全和寿命按无穷大处理")
        elif P0_N <= 0.0 and not bearing_data.axial_capable:
            checks["load_case"] = "轴向载荷超适用范围"

        return BlockResult(
            outputs={
                "P_N": P_N,
                "P0_N": P0_N,
                "S0": S0,
                "L10_Mrev": L10_Mrev,
                "L10h": L10h,
                "checks": checks,
            },
            assumptions=[
                f"ISO 281 当量载荷，轴承类型={bearing_data.type}",
                f"参数来源: {bearing_data.source}",
                "忽略润滑、温度、污染修正",
            ],
            trace=[
                TraceStep(name="Fr_径向合力", expression="sqrt(Fy^2+Fz^2)", value=radial_force_N),
                TraceStep(name="Fa_轴向力", expression="abs(Fx)", value=axial_force_N),
                TraceStep(name="e_界限值", expression="插值(Fa/C0)", value=e),
                TraceStep(name="P_当量动载荷", expression="Fr 或 X*Fr+Y*Fa", value=P_N),
                TraceStep(name="P0_当量静载荷", expression="max(Fr, X0*Fr+Y0*Fa)", value=P0_N),
                TraceStep(name="S0_静安全", expression="C0/P0", value=S0),
                TraceStep(name="L10_Mrev", expression="(C/P)^p", value=L10_Mrev),
            ],
        )
