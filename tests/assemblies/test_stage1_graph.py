"""Stage1 Graph 版端到端测试。"""

import math

import pytest

from epsloadpath.assemblies.stage1_graph import build_stage1_graph


def test_stage1_graph_produces_rack_force():
    """端到端: 电机扭矩 → 蜗杆蜗轮 → 齿条推力。"""
    results = build_stage1_graph(motor_torque_Nm=10.0, motor_speed_rpm=1500.0)
    helical_result = results["helical_rack"]
    assert helical_result.outputs["rack_force_N"] > 0
    shaft_load = helical_result.outputs["shaft_load"]
    assert shaft_load.force_y_N != 0
    assert shaft_load.moment_y_Nmm != 0


def test_stage1_graph_all_shaft_residuals_zero():
    """所有轴的力矩残差应为零。"""
    results = build_stage1_graph(motor_torque_Nm=10.0, motor_speed_rpm=1500.0)
    for shaft_id in ("worm_shaft", "wheel_shaft"):
        checks = results[shaft_id].outputs["checks"]
        for key, val in checks.items():
            assert val == pytest.approx(0.0, abs=1e-6), f"{shaft_id}.{key} = {val}"


def test_stage1_graph_power_balance():
    """功率平衡: T_wheel = T_motor × i × η。"""
    results = build_stage1_graph(motor_torque_Nm=10.0, motor_speed_rpm=1500.0)
    T_out = results["worm_mesh"].outputs["output_torque_Nm"]
    i = 100.0 / (20.0 * math.tan(math.radians(15.0)))
    assert T_out == pytest.approx(10.0 * i * 0.8, rel=1e-6)


def test_stage1_graph_wheel_shaft_receives_two_loads():
    """蜗轮轴应接收两个载荷（蜗轮啮合 + 齿条啮合）。"""
    results = build_stage1_graph(motor_torque_Nm=10.0, motor_speed_rpm=1500.0)
    # wheel_shaft 的 left_reaction 和 right_reaction 应存在
    assert results["wheel_shaft"].outputs["left_reaction"] is not None
    assert results["wheel_shaft"].outputs["right_reaction"] is not None


def test_stage1_graph_motor_torque_propagates():
    """不同电机扭矩应改变输出。"""
    results_10 = build_stage1_graph(motor_torque_Nm=10.0)
    results_20 = build_stage1_graph(motor_torque_Nm=20.0)
    assert results_20["worm_mesh"].outputs["output_torque_Nm"] == pytest.approx(
        results_10["worm_mesh"].outputs["output_torque_Nm"] * 2.0, rel=1e-6
    )
