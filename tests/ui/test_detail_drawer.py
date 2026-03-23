"""详情抽屉内容构建器测试。"""

from epsloadpath.core.block import BlockResult
from epsloadpath.core.tracing import TraceStep
from epsloadpath.ui.detail_drawer import build_drawer_content


def test_drawer_content_has_all_tabs():
    result = BlockResult(
        outputs={"output_torque_Nm": 87.2},
        assumptions=["刚性啮合"],
        trace=[TraceStep(name="step1", expression="T_out = T_in * i * η", value=87.2)],
    )
    content = build_drawer_content(
        block_id="worm_mesh",
        block_name="蜗轮啮合",
        result=result,
        input_info={"input_torque_Nm": {"value": 3.5, "source": "← motor"}},
    )
    assert "输入" in content.tab_names
    assert "Trace" in content.tab_names
    assert "输出" in content.tab_names
    assert "校核" in content.tab_names


def test_drawer_trace_tab_contains_formula():
    result = BlockResult(
        outputs={"output_torque_Nm": 87.2},
        assumptions=[],
        trace=[TraceStep(name="calc_torque", expression="T_out = T_in * i * η", value=87.2)],
    )
    content = build_drawer_content(
        block_id="worm_mesh",
        block_name="蜗轮啮合",
        result=result,
        input_info={},
    )
    assert "T_out = T_in * i * η" in content.trace_html
