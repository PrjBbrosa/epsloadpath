"""超限工况回归：抬高蜗杆蜗轮副输入扭矩后诊断计数应为 4。"""

import pytest

pytestmark = pytest.mark.browser


def test_overload_diagnostics_count(page, actions):
    """worm_mesh 的 torque_input_Nm 改 200 并重算后，诊断标签应显示 '诊断 (4)'。"""
    actions.set_block_torque(page, "worm_mesh", 200)

    # 诊断 dock 标签随报警条数动态变为 '诊断 (N)'
    diag_tab = page.get_by_text("诊断 (4)", exact=False)
    assert diag_tab.count() >= 1, "诊断计数未达到 (4)"
