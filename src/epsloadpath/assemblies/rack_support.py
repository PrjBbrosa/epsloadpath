"""齿条两支承 V/W 向反力求解。"""

from epsloadpath.assemblies.two_support import solve_two_support_reactions
from epsloadpath.schemas.inputs import RackLoad


def solve_two_support_reaction(
    support_1_position_u_mm: float,
    support_2_position_u_mm: float,
    loads: list[RackLoad],
    field_name: str,
) -> tuple[float, float, float, float]:
    """对支承1取矩解两支承反力。

    返回 (R1, R2, residual_F, residual_M)。
    """
    if support_2_position_u_mm - support_1_position_u_mm == 0.0:
        raise ValueError("齿条支承位置不能重合")

    return solve_two_support_reactions(
        support_1_position_mm=support_1_position_u_mm,
        support_2_position_mm=support_2_position_u_mm,
        point_loads=[(load.position_u_mm, getattr(load, field_name)) for load in loads],
    )
