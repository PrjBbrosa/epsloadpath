"""衬套模块。

公式来源: 线性弹性 F = k·δ。
经验系数来源: 输入配置中的轴向/径向刚度和预紧力。
假设条件: 轴向与径向刚度解耦，无迟滞、阻尼和摩擦。
适用工况: 静态/准静态小位移支承。
简化条件: 预紧力直接叠加到对应坐标分量。
"""

import math
from typing import Any

from epsloadpath.core.block import BlockBase, BlockMeta, BlockResult
from epsloadpath.core.ports import PhysicalQuantity, Port, PortDirection
from epsloadpath.core.tracing import TraceStep
from epsloadpath.schemas.inputs import BushingConfig, BushingDisplacement
from epsloadpath.schemas.outputs import Force3D


class BushingBlock(BlockBase):
    """衬套 block，输入位移并输出线性弹性反力。"""

    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="bushing", version="0.1", description="线性刚度弹性衬套")

    @property
    def ports(self) -> list[Port]:
        quantity = PhysicalQuantity
        return [
            Port(name="displacement", direction=PortDirection.IN, quantity=quantity.DISPLACEMENT),
            Port(name="config", direction=PortDirection.IN, quantity=quantity.CONFIG),
            Port(name="reaction", direction=PortDirection.OUT, quantity=quantity.FORCE_3D),
            Port(name="checks", direction=PortDirection.OUT, quantity=quantity.DIAGNOSTIC),
        ]

    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        config = BushingConfig(**inputs["config"])
        raw_displacement = inputs["displacement"]
        displacement = (
            raw_displacement
            if isinstance(raw_displacement, BushingDisplacement)
            else BushingDisplacement(**raw_displacement)
        )

        force_x_N = config.k_axial_N_per_mm * displacement.dx_mm + config.preload_x_N
        force_y_N = config.k_radial_N_per_mm * displacement.dy_mm + config.preload_y_N
        force_z_N = config.k_radial_N_per_mm * displacement.dz_mm + config.preload_z_N
        displacement_norm_mm = math.sqrt(
            displacement.dx_mm * displacement.dx_mm
            + displacement.dy_mm * displacement.dy_mm
            + displacement.dz_mm * displacement.dz_mm
        )

        warnings: list[str] = []
        if displacement_norm_mm > config.max_displacement_mm:
            warnings.append(
                f"位移 {displacement_norm_mm:.3f} mm 超过线性区上限 {config.max_displacement_mm} mm"
            )

        return BlockResult(
            outputs={
                "reaction": Force3D(
                    force_x_N=force_x_N,
                    force_y_N=force_y_N,
                    force_z_N=force_z_N,
                ),
                "checks": {
                    "warnings": warnings,
                    "displacement_mm": displacement_norm_mm,
                },
            },
            assumptions=["线性弹性 F=k·δ", "轴向/径向刚度解耦", "无迟滞和阻尼"],
            trace=[
                TraceStep(name="Fx_轴向反力", expression="k_axial*dx+F0x", value=force_x_N),
                TraceStep(name="Fy_径向反力", expression="k_radial*dy+F0y", value=force_y_N),
                TraceStep(name="Fz_径向反力", expression="k_radial*dz+F0z", value=force_z_N),
            ],
        )
