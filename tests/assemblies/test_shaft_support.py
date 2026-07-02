import pytest

from epsloadpath.assemblies.shaft_support import solve_two_bearing_support
from epsloadpath.core.errors import UnsupportedConfigurationError
from epsloadpath.schemas.inputs import BearingSpec, ShaftLoad, SupportArrangement


def test_locating_floating_lr_assigns_all_axial_reaction_to_left_bearing():
    left = BearingSpec(name="left", position_x_mm=0.0)
    right = BearingSpec(name="right", position_x_mm=100.0)
    loads = [
        ShaftLoad(
            name="wheel_mesh",
            position_x_mm=50.0,
            force_x_N=120.0,
            force_y_N=0.0,
            force_z_N=0.0,
        ),
        ShaftLoad(
            name="helical_mesh",
            position_x_mm=80.0,
            force_x_N=-30.0,
            force_y_N=0.0,
            force_z_N=0.0,
        ),
    ]

    result = solve_two_bearing_support(
        left_bearing=left,
        right_bearing=right,
        arrangement=SupportArrangement.LOCATING_FLOATING_LR,
        loads=loads,
    )

    assert result.left_reaction.force_x_N == pytest.approx(-90.0)
    assert result.right_reaction.force_x_N == pytest.approx(0.0)
    assert result.checks["residual_force_x_N"] == pytest.approx(0.0)


def test_support_solver_balances_radial_force_and_moment_in_y_direction():
    left = BearingSpec(name="left", position_x_mm=0.0)
    right = BearingSpec(name="right", position_x_mm=100.0)
    loads = [
        ShaftLoad(
            name="mesh_force",
            position_x_mm=25.0,
            force_x_N=0.0,
            force_y_N=200.0,
            force_z_N=0.0,
        ),
    ]

    result = solve_two_bearing_support(
        left_bearing=left,
        right_bearing=right,
        arrangement=SupportArrangement.LOCATING_FLOATING_LR,
        loads=loads,
    )

    assert result.left_reaction.force_y_N == pytest.approx(-150.0)
    assert result.right_reaction.force_y_N == pytest.approx(-50.0)
    assert result.checks["residual_force_y_N"] == pytest.approx(0.0)
    assert result.checks["residual_moment_z_Nmm"] == pytest.approx(0.0)


def test_support_solver_requires_distinct_bearing_positions():
    left = BearingSpec(name="left", position_x_mm=0.0)
    right = BearingSpec(name="right", position_x_mm=0.0)

    with pytest.raises(ValueError, match="轴承位置不能重合"):
        solve_two_bearing_support(
            left_bearing=left,
            right_bearing=right,
            arrangement=SupportArrangement.LOCATING_FLOATING_LR,
            loads=[],
        )


def test_support_solver_rejects_unsupported_arrangement():
    left = BearingSpec(name="left", position_x_mm=0.0)
    right = BearingSpec(name="right", position_x_mm=100.0)

    with pytest.raises(UnsupportedConfigurationError, match="暂不支持的支承布置"):
        solve_two_bearing_support(
            left_bearing=left,
            right_bearing=right,
            arrangement="fixed_fixed",
            loads=[],
        )
