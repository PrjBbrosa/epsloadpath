"""两轴承支承轴系的静力平衡求解。"""

from epsloadpath.core.errors import UnsupportedConfigurationError
from epsloadpath.core.tracing import TraceStep
from epsloadpath.assemblies.two_support import solve_two_support_reactions
from epsloadpath.schemas.inputs import BearingSpec, ShaftLoad, SupportArrangement
from epsloadpath.schemas.outputs import BearingReaction, SupportSolveResult


def solve_two_bearing_support(
    left_bearing: BearingSpec,
    right_bearing: BearingSpec,
    arrangement: SupportArrangement,
    loads: list[ShaftLoad],
) -> SupportSolveResult:
    """求解两轴承支承下的轴系反力。"""
    left_x = left_bearing.position_x_mm
    right_x = right_bearing.position_x_mm
    span_mm = right_x - left_x
    if span_mm == 0:
        raise ValueError("轴承位置不能重合")

    left_force_x_N, right_force_x_N = _solve_axial_reactions(arrangement, loads)
    # z 方向反力受 moment_y（绕 y 轴弯矩）影响
    # y 方向反力受 moment_z（绕 z 轴弯矩）影响
    left_force_y_N, right_force_y_N = _solve_radial_reactions(left_x, span_mm, loads, "force_y_N", "moment_z_Nmm")
    left_force_z_N, right_force_z_N = _solve_radial_reactions(left_x, span_mm, loads, "force_z_N", "moment_y_Nmm")

    return SupportSolveResult(
        left_reaction=BearingReaction(
            name=left_bearing.name,
            force_x_N=left_force_x_N,
            force_y_N=left_force_y_N,
            force_z_N=left_force_z_N,
        ),
        right_reaction=BearingReaction(
            name=right_bearing.name,
            force_x_N=right_force_x_N,
            force_y_N=right_force_y_N,
            force_z_N=right_force_z_N,
        ),
        checks={
            "residual_force_x_N": left_force_x_N + right_force_x_N + sum(load.force_x_N for load in loads),
            "residual_force_y_N": left_force_y_N + right_force_y_N + sum(load.force_y_N for load in loads),
            "residual_force_z_N": left_force_z_N + right_force_z_N + sum(load.force_z_N for load in loads),
            "residual_moment_z_Nmm": _compute_moment_residual(left_x, right_x, left_force_y_N, right_force_y_N, loads, "force_y_N", "moment_z_Nmm"),
            "residual_moment_y_Nmm": _compute_moment_residual(left_x, right_x, left_force_z_N, right_force_z_N, loads, "force_z_N", "moment_y_Nmm"),
        },
        assumptions=["刚性轴静力平衡", f"支承布置={arrangement.value}"],
        trace=[
            TraceStep(name="axial_left_reaction", expression="由支承布置分配轴向反力", value=left_force_x_N),
            TraceStep(name="radial_y_right_reaction", expression="ΣMz=0 求右支点 y 向反力", value=right_force_y_N),
            TraceStep(name="radial_z_right_reaction", expression="ΣMy=0 求右支点 z 向反力", value=right_force_z_N),
        ],
    )


def _solve_axial_reactions(
    arrangement: SupportArrangement,
    loads: list[ShaftLoad],
) -> tuple[float, float]:
    total_force_x_N = sum(load.force_x_N for load in loads)
    if arrangement == SupportArrangement.LOCATING_FLOATING_LR:
        return -total_force_x_N, 0.0
    if arrangement == SupportArrangement.LOCATING_FLOATING_RL:
        return 0.0, -total_force_x_N
    raise UnsupportedConfigurationError(
        f"暂不支持的支承布置: {arrangement}（当前仅 LR/RL 定-浮）"
    )


def _solve_radial_reactions(
    left_x_mm: float,
    span_mm: float,
    loads: list[ShaftLoad],
    field_name: str,
    moment_field_name: str | None = None,
) -> tuple[float, float]:
    """求解径向反力。

    对左轴承取矩 ΣM = 0:
      Σ(F_i × arm_i) + Σ(M_i) + R_right × span = 0
    其中 M_i 是齿面力径向偏移产生的附加集中弯矩。
    """
    point_loads = [(load.position_x_mm, getattr(load, field_name)) for load in loads]
    point_moments_Nmm = (
        [getattr(load, moment_field_name) for load in loads]
        if moment_field_name is not None
        else None
    )
    left_reaction_N, right_reaction_N, _, _ = solve_two_support_reactions(
        support_1_position_mm=left_x_mm,
        support_2_position_mm=left_x_mm + span_mm,
        point_loads=point_loads,
        point_moments_Nmm=point_moments_Nmm,
    )
    return left_reaction_N, right_reaction_N


def _compute_moment_residual(
    left_x_mm: float,
    right_x_mm: float,
    left_reaction_N: float,
    right_reaction_N: float,
    loads: list[ShaftLoad],
    field_name: str,
    moment_field_name: str | None = None,
) -> float:
    load_moment_Nmm = sum(getattr(load, field_name) * (load.position_x_mm - left_x_mm) for load in loads)
    if moment_field_name is not None:
        load_moment_Nmm += sum(getattr(load, moment_field_name) for load in loads)
    reaction_moment_Nmm = right_reaction_N * (right_x_mm - left_x_mm)
    return reaction_moment_Nmm + load_moment_Nmm
