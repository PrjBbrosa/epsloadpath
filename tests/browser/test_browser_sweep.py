"""参数扫描回归：连续执行两次扫描后，图例出现两条 run（'· 1'、'· 2'）。"""

import pytest

pytestmark = pytest.mark.browser


def test_sweep_two_runs_legend(page, actions):
    """执行扫描两次，叠加小图图例应含 '· 1' 与 '· 2' 两条 run。"""
    actions.open_dock(page, "SWEEP 扫描")

    run_button = page.get_by_text("执行扫描", exact=False)
    run_button.first.click()
    page.wait_for_timeout(2500)
    page.get_by_text("执行扫描", exact=False).first.click()
    page.wait_for_timeout(2500)

    # 图例为 SVG <text>，标签形如 '<param_path> · <序号>'
    legend_texts = page.eval_on_selector_all(
        "svg text", "els => els.map(e => e.textContent).filter(Boolean)"
    )
    joined = "\n".join(legend_texts)
    assert "· 1" in joined, f"图例缺少第 1 条 run：{legend_texts}"
    assert "· 2" in joined, f"图例缺少第 2 条 run：{legend_texts}"
