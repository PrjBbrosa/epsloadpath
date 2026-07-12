"""首页加载回归：拓扑渲染、Summary 概览、零 console error。"""

import pytest

pytestmark = pytest.mark.browser


def test_home_loads(page):
    """首页应渲染 9+ 个可交互拓扑节点、右栏 Summary，且控制台无 error。"""
    # 拓扑可交互节点（data-block）数量应远超 9（默认双小齿轮场景为 15 个）
    node_count = page.locator("[data-block]").count()
    assert node_count >= 9, f"拓扑节点数不足：{node_count}"

    # 右栏空闲态应出现 Summary 概览标题
    summary = page.locator(".col-right .section-title", has_text="Summary")
    assert summary.count() >= 1, "右栏未出现 Summary 概览"

    # 首屏加载不得有任何 console error
    assert page.console_errors == [], f"首页存在 console error：{page.console_errors}"
