"""齿条模块。

公式来源: 刚体静力平衡 ΣF=0、ΣM=0。
经验系数来源: 输入配置中的 tie_rod_split。
假设条件: 刚性齿条，纯 1D 行程，V/W 向由双支承承受。
适用工况: 静态/准静态齿条载荷汇集。
简化条件: 不计算齿条弯矩图，不引入柔性支承位移。
"""

from typing import Any

from epsloadpath.assemblies.rack_support import solve_two_support_reaction
from epsloadpath.core.block import BlockBase, BlockMeta, BlockResult
from epsloadpath.core.ports import PhysicalQuantity, Port, PortDirection
from epsloadpath.core.tracing import TraceStep
from epsloadpath.schemas.inputs import RackConfig, RackLoad
from epsloadpath.schemas.outputs import Force3D


class RackBlock(BlockBase):
    """齿条 block，汇集多路小齿轮载荷并解双支承反力。"""

    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="rack", version="0.1", description="双支承刚性齿条平动体")

    @property
    def ports(self) -> list[Port]:
        quantity = PhysicalQuantity
        return [
            Port(
                name="loads",
                direction=PortDirection.IN,
                quantity=quantity.RACK_LOAD,
                allow_multiple=True,
            ),
            Port(name="road_load_N", direction=PortDirection.IN, quantity=quantity.FORCE),
            Port(name="config", direction=PortDirection.IN, quantity=quantity.CONFIG),
            Port(name="net_travel_force_N", direction=PortDirection.OUT, quantity=quantity.FORCE),
            Port(name="support_1_reaction", direction=PortDirection.OUT, quantity=quantity.FORCE_3D),
            Port(name="support_2_reaction", direction=PortDirection.OUT, quantity=quantity.FORCE_3D),
            Port(name="tie_rod_left_N", direction=PortDirection.OUT, quantity=quantity.FORCE),
            Port(name="tie_rod_right_N", direction=PortDirection.OUT, quantity=quantity.FORCE),
            Port(name="checks", direction=PortDirection.OUT, quantity=quantity.DIAGNOSTIC),
        ]

    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        raw_loads = inputs["loads"]
        loads = [load if isinstance(load, RackLoad) else RackLoad(**load) for load in raw_loads]
        config = RackConfig(**inputs["config"])
        road_load_N = inputs.get("road_load_N")

        net_travel_force_N = sum(load.force_u_N for load in loads)
        tie_rod_left_N = net_travel_force_N * config.tie_rod_split
        tie_rod_right_N = net_travel_force_N * (1.0 - config.tie_rod_split)

        support_1_u_mm = config.support_1_position_u_mm
        support_2_u_mm = config.support_2_position_u_mm
        R1v_N, R2v_N, residual_force_v_N, residual_moment_v_Nmm = solve_two_support_reaction(
            support_1_u_mm,
            support_2_u_mm,
            loads,
            "force_v_N",
        )
        R1w_N, R2w_N, residual_force_w_N, residual_moment_w_Nmm = solve_two_support_reaction(
            support_1_u_mm,
            support_2_u_mm,
            loads,
            "force_w_N",
        )

        checks: dict[str, float] = {
            "residual_force_v_N": residual_force_v_N,
            "residual_moment_v_Nmm": residual_moment_v_Nmm,
            "residual_force_w_N": residual_force_w_N,
            "residual_moment_w_Nmm": residual_moment_w_Nmm,
        }
        if road_load_N is not None:
            checks["residual_travel_N"] = net_travel_force_N - road_load_N

        return BlockResult(
            outputs={
                "net_travel_force_N": net_travel_force_N,
                "support_1_reaction": Force3D(
                    force_x_N=0.0,
                    force_y_N=R1v_N,
                    force_z_N=R1w_N,
                ),
                "support_2_reaction": Force3D(
                    force_x_N=0.0,
                    force_y_N=R2v_N,
                    force_z_N=R2w_N,
                ),
                "tie_rod_left_N": tie_rod_left_N,
                "tie_rod_right_N": tie_rod_right_N,
                "checks": checks,
            },
            assumptions=["刚性齿条 1D 行程", "V/W 向双支承静力平衡", "不计算齿条弯矩图"],
            trace=[
                TraceStep(name="net_travel_行程力叠加", expression="sum(force_u)", value=net_travel_force_N),
                TraceStep(name="R1w_支承1分离反力", expression="ΣMw=0", value=R1w_N),
                TraceStep(name="R2w_支承2分离反力", expression="ΣMw=0", value=R2w_N),
                TraceStep(name="tie_left_左拉杆力", expression="net*split", value=tie_rod_left_N),
                TraceStep(name="tie_right_右拉杆力", expression="net*(1-split)", value=tie_rod_right_N),
            ],
        )
