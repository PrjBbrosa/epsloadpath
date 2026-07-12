"""视口缩放快捷键回归：'+' 放大到 125%，'F' 回到 fit(100%)。"""

import pytest

pytestmark = pytest.mark.browser


def test_zoom_plus_and_fit(page):
    """初始 100%（fit）→ 按 '+' 变 125% → 按 'F' 回到 100%。"""
    zoom = page.locator("#topo-zoom-level")
    assert zoom.inner_text() == "100%", "初始缩放不是 100%"

    # 先聚焦画布空白处（避免命中 data-block 触发选中），再走键盘路由
    page.locator(".topology-scroll-area").first.click(position={"x": 50, "y": 50})
    page.wait_for_timeout(200)

    page.keyboard.press("+")
    page.wait_for_timeout(400)
    assert zoom.inner_text() == "125%", f"'+' 后缩放非 125%：{zoom.inner_text()}"

    page.keyboard.press("f")
    page.wait_for_timeout(400)
    assert zoom.inner_text() == "100%", f"'F' 后未回到 fit：{zoom.inner_text()}"
