"""齿条两支承 V/W 向反力求解。"""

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
    span_mm = support_2_position_u_mm - support_1_position_u_mm
    if span_mm == 0.0:
        raise ValueError("齿条支承位置不能重合")

    total_force_N = sum(getattr(load, field_name) for load in loads)
    total_moment_Nmm = sum(
        getattr(load, field_name) * (load.position_u_mm - support_1_position_u_mm)
        for load in loads
    )
    support_2_reaction_N = -total_moment_Nmm / span_mm
    support_1_reaction_N = -total_force_N - support_2_reaction_N
    residual_force_N = support_1_reaction_N + support_2_reaction_N + total_force_N
    residual_moment_Nmm = support_2_reaction_N * span_mm + total_moment_Nmm
    return support_1_reaction_N, support_2_reaction_N, residual_force_N, residual_moment_Nmm
