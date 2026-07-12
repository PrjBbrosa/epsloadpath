"""P2-1 回归：编辑输入后不失焦直接点按钮，按钮动作不得因 blur/click 竞态丢失。

修复前：编辑输入框后直接点"恢复示例参数"，pointerdown→focusout→重算→DOM 整树替换，
pointerup 落在已 detach 的旧按钮上导致 click 丢失，恢复从未执行。
修复后：恢复动作正常生效——状态 chip 变"示例参数"，torque 回默认 10。
"""

import pytest

pytestmark = pytest.mark.browser


def test_restore_sample_without_blur(page):
    """编辑 torque_input_Nm=777 后不失焦直接点"恢复示例参数"，应真正恢复。"""
    page.click('[data-block="worm_mesh"]')
    page.wait_for_timeout(700)

    field = page.locator(".q-field", has_text="torque_input_Nm").locator("input").first
    field.click()
    field.press("Meta+a")
    field.type("777")
    # 关键：不按 Tab、不失焦，直接点击恢复按钮
    page.click("text=恢复示例参数")
    page.wait_for_timeout(1500)

    # 状态 chip 应回到"示例参数"（而非"已重新计算"）
    assert (
        page.locator(".status-chip").first.inner_text() == "示例参数"
    ), "恢复按钮未生效（状态 chip 非'示例参数'）"

    # torque 输入应回到默认 10
    page.click('[data-block="worm_mesh"]')
    page.wait_for_timeout(700)
    value = page.locator(".q-field", has_text="torque_input_Nm").locator("input").first.input_value()
    assert value == "10", f"torque 未回到默认 10：{value!r}"
