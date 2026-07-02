"""双小齿轮共享齿条装配测试。"""

import pytest

from epsloadpath.assemblies.dual_pinion_graph import build_dual_pinion_graph


def test_rack_superposes_two_pinion_thrusts(minimal_dual_pinion_input):
    results = build_dual_pinion_graph(minimal_dual_pinion_input)
    rack = results["rack"].outputs
    input_u_N = results["input_pinion_mesh"].outputs["rack_load"].force_u_N
    assist_u_N = results["assist_pinion_mesh"].outputs["rack_load"].force_u_N

    assert rack["net_travel_force_N"] == pytest.approx(input_u_N + assist_u_N)


def test_rack_w_reactions_balance(minimal_dual_pinion_input):
    results = build_dual_pinion_graph(minimal_dual_pinion_input)
    checks = results["rack"].outputs["checks"]

    assert abs(checks["residual_force_w_N"]) < 1e-6
    assert abs(checks["residual_moment_w_Nmm"]) < 1e-6


def test_wheel_shaft_carries_worm_and_assist(minimal_dual_pinion_input):
    results = build_dual_pinion_graph(minimal_dual_pinion_input)

    assert "wheel_shaft" in results
    assert results["wheel_shaft"].outputs["checks"]["residual_force_z_N"] == pytest.approx(0.0)
