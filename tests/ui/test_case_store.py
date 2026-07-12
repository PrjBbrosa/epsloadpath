"""工况快照与对比格式化测试。"""

from epsloadpath.ui.case_store import CompareState, delete_case, format_compare_value, save_case


def test_compare_state_is_frozen():
    state = CompareState("A", "B")

    assert (state.case_a, state.case_b) == ("A", "B")


def test_save_case_snapshots_deeply_and_overwrites_by_name():
    form = {"worm_mesh": {"torque_input_Nm": 5.0}}
    cases = save_case({}, "基准", form)
    form["worm_mesh"]["torque_input_Nm"] = 99.0
    assert cases["基准"]["worm_mesh"]["torque_input_Nm"] == 5.0

    cases = save_case(cases, "基准", form)
    assert cases["基准"]["worm_mesh"]["torque_input_Nm"] == 99.0


def test_delete_case_returns_new_dict():
    cases = save_case({}, "A", {"k": 1})
    remaining = delete_case(cases, "A")

    assert remaining == {}
    assert "A" in cases


def test_format_compare_value_delta_and_zero_base():
    assert format_compare_value(1000.0, 1250.0) == "1,000.0 → 1,250.0 (+25.0%)"
    assert format_compare_value(200.0, 150.0) == "200.0 → 150.0 (-25.0%)"
    assert format_compare_value(0.0, 5.0) == "0.00 → 5.00 (—)"
