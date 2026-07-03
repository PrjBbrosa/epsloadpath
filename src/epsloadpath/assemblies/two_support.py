"""两支承静定梁反力求解原语。

公式来源: 刚体静力平衡，对支承 1 取矩。
  R2 = -(Σ F_i·(x_i - x1) + Σ M_i) / span
  R1 = -Σ F_i - R2
假设条件: 刚性体，两支承静定。
适用工况: shaft_support（径向两平面）与 rack_support（V/W 向）共用。
"""


def solve_two_support_reactions(
    support_1_position_mm: float,
    support_2_position_mm: float,
    point_loads: list[tuple[float, float]],
    point_moments_Nmm: list[float] | None = None,
) -> tuple[float, float, float, float]:
    """求解两支承静定反力和残差。"""
    span_mm = support_2_position_mm - support_1_position_mm
    if span_mm == 0:
        raise ValueError("支承位置不能重合")

    total_force_N = sum(force_N for _, force_N in point_loads)
    total_moment_Nmm = sum(
        force_N * (position_mm - support_1_position_mm)
        for position_mm, force_N in point_loads
    ) + sum(point_moments_Nmm or [])

    support_2_reaction_N = -total_moment_Nmm / span_mm
    support_1_reaction_N = -total_force_N - support_2_reaction_N
    residual_force_N = support_1_reaction_N + support_2_reaction_N + total_force_N
    residual_moment_Nmm = support_2_reaction_N * span_mm + total_moment_Nmm
    return (
        support_1_reaction_N,
        support_2_reaction_N,
        residual_force_N,
        residual_moment_Nmm,
    )
