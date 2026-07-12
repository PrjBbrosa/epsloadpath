"""工况保存与 A/B 对比流程回归。

场景：保存"基准" → 抬高扭矩重算 → 保存"高载" → 进入对比 →
顶栏出现"对比中"、画布出现 Δ% → 退出对比后对比态清除。
本用例使用独立页面，工况/对比均为本连接会话级状态，与其它用例隔离。
"""

import re

import pytest

pytestmark = pytest.mark.browser


def test_case_save_and_compare_flow(page, actions):
    # 保存基准工况
    actions.open_dock(page, "工况 CASES")
    actions.save_case(page, "基准")

    # 抬高扭矩重算后保存高载工况
    actions.set_block_torque(page, "worm_mesh", 200)
    actions.open_dock(page, "工况 CASES")
    actions.save_case(page, "高载")

    # 进入对比
    page.get_by_text("进入对比", exact=False).first.click()
    page.wait_for_timeout(1500)

    # 顶栏出现"对比中：基准 vs 高载"
    hero_text = page.locator(".hero-bar").inner_text()
    assert "对比中" in hero_text, f"顶栏未进入对比态：{hero_text!r}"
    assert "基准" in hero_text and "高载" in hero_text, f"对比端点标注缺失：{hero_text!r}"

    # 画布节点出现 A → B (Δ%) 指标
    canvas_text = page.locator(".topology-zoom-content").first.inner_text()
    assert "→" in canvas_text, "画布未出现 A → B 对比箭头"
    assert re.search(r"\([+\-]\d+(\.\d+)?%\)", canvas_text), f"画布未出现 Δ% 百分比：{canvas_text[:200]!r}"

    # 退出对比
    page.get_by_text("退出对比", exact=False).first.click()
    page.wait_for_timeout(800)
    assert "对比中" not in page.locator(".hero-bar").inner_text(), "退出对比后仍显示对比态"
