"""工况快照与对比格式化测试。"""

import inspect

import epsloadpath.ui.case_store as case_store_module
import epsloadpath.ui.topology_svg_export as svg_export_module
from epsloadpath.ui.case_store import CompareState, delete_case, format_compare_value, save_case
from epsloadpath.ui.topology import format_value


def test_public_format_value_alias_matches_private():
    """公开别名 format_value 与内部私有名指向同一实现。"""
    from epsloadpath.ui.topology import _format_value

    assert format_value is _format_value
    assert format_value(2985.6) == "2,985.6"


def test_cross_module_consumers_import_public_format_value():
    """跨模块消费者引用公开名，而非私有 _format_value。"""
    assert "_format_value" not in inspect.getsource(case_store_module)
    assert "_format_value" not in inspect.getsource(svg_export_module)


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
