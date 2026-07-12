"""模块详情与轴详图下钻回归。"""

import pytest

pytestmark = pytest.mark.browser


def test_single_click_worm_shaft_detail(page):
    """单击蜗杆轴：右栏出现 R_L / R_R 支反力与三个只读标签页。"""
    page.click('[data-block="worm_shaft"]')
    page.wait_for_timeout(900)

    right = page.locator(".col-right")
    right_text = right.inner_text()
    assert "R_L" in right_text, "右栏缺少 R_L 支反力"
    assert "R_R" in right_text, "右栏缺少 R_R 支反力"

    # 三个标签页：输出结果 / 公式代入 / 校核报警
    tab_labels = page.eval_on_selector_all(
        "[data-rt-tab]", "els => els.map(e => e.textContent.trim())"
    )
    assert tab_labels == ["输出结果", "公式代入", "校核报警"], f"标签页不符：{tab_labels}"


def test_dblclick_shaft_detail_and_esc(page):
    """双击蜗杆轴进入轴详图（面包屑出现），Esc 返回拓扑且选中保留。"""
    page.dblclick('[data-block="worm_shaft"]')
    page.wait_for_timeout(1300)

    breadcrumb = page.locator(".shaft-detail-breadcrumb")
    assert breadcrumb.count() == 1, "未进入轴详图（无面包屑）"
    assert "蜗杆轴" in breadcrumb.inner_text(), "面包屑未标注蜗杆轴"

    # 详图模式下拓扑节点应不在 DOM
    assert page.locator("[data-block]").count() == 0, "详图模式仍残留拓扑节点"

    page.keyboard.press("Escape")
    page.wait_for_timeout(1000)

    # 返回拓扑：节点恢复
    assert page.locator("[data-block]").count() >= 9, "Esc 未返回拓扑视图"
    # 选中保留：右栏详情标题仍为蜗杆轴
    assert (
        page.locator(".col-right .section-title").first.inner_text() == "蜗杆轴"
    ), "返回后选中未保留"
