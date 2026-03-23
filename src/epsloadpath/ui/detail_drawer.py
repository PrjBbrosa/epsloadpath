"""详情抽屉内容构建器。

用途: 单击模块后右侧抽屉展示的完整详情，包含输入、Trace、输出、校核四个标签页。
风格: Porsche Engineering 风格，零圆角，#d0ccc6 分隔线，等宽字体数值。
"""

from dataclasses import dataclass, field
from typing import Any

from epsloadpath.core.block import BlockResult


# ---------------------------------------------------------------------------
# 数据结构
# ---------------------------------------------------------------------------

@dataclass
class DrawerContent:
    """抽屉内容数据结构。"""

    block_id: str
    block_name: str
    tab_names: list[str]
    input_html: str
    trace_html: str
    output_html: str
    checks_html: str


# ---------------------------------------------------------------------------
# 主函数
# ---------------------------------------------------------------------------

def build_drawer_content(
    block_id: str,
    block_name: str,
    result: BlockResult,
    input_info: dict[str, Any],
) -> DrawerContent:
    """构建抽屉完整内容。

    参数:
        block_id: 模块唯一标识符
        block_name: 模块显示名称
        result: 模块计算结果（BlockResult）
        input_info: 输入参数字典，值可为原始值或带 source 的 dict
    返回:
        DrawerContent 数据对象
    """
    return DrawerContent(
        block_id=block_id,
        block_name=block_name,
        tab_names=["输入", "Trace", "输出", "校核"],
        input_html=_build_input_html(input_info),
        trace_html=_build_trace_html(result),
        output_html=_build_output_html(result),
        checks_html=_build_checks_html(result),
    )


# ---------------------------------------------------------------------------
# 各标签页 HTML 生成
# ---------------------------------------------------------------------------

def _build_input_html(input_info: dict[str, Any]) -> str:
    """生成输入参数表格 HTML。"""
    if not input_info:
        return _empty_tip("暂无输入参数")

    rows = ""
    for key, val in input_info.items():
        if isinstance(val, dict):
            display_val = val.get("value", "—")
            source = val.get("source", "")
        else:
            display_val = val
            source = ""

        if isinstance(display_val, float):
            formatted = f"{display_val:.4g}"
        else:
            formatted = str(display_val)

        source_span = (
            f'<span style="color:#999;font-size:10px;margin-left:6px;">{source}</span>'
            if source
            else ""
        )
        rows += (
            f'<tr style="border-bottom:1px solid #d0ccc6;">'
            f'<td style="padding:5px 8px;color:#555;font-size:11px;">{key}</td>'
            f'<td style="padding:5px 8px;font-family:SF Mono,monospace;font-size:11px;color:#000;">'
            f'{formatted}{source_span}</td>'
            f"</tr>"
        )

    return _table_wrap(rows)


def _build_trace_html(result: BlockResult) -> str:
    """生成 Trace 步骤表格 HTML。"""
    if not result.trace:
        return _empty_tip("暂无追溯步骤")

    rows = ""
    for step in result.trace:
        if isinstance(step.value, float):
            formatted_val = f"{step.value:.4g}"
        else:
            formatted_val = str(step.value)

        rows += (
            f'<tr style="border-bottom:1px solid #d0ccc6;">'
            f'<td style="padding:5px 8px;color:#555;font-size:11px;white-space:nowrap;">{step.name}</td>'
            f'<td style="padding:5px 8px;font-family:SF Mono,monospace;font-size:11px;color:#000;">'
            f'{step.expression}</td>'
            f'<td style="padding:5px 8px;font-family:SF Mono,monospace;font-size:11px;'
            f'color:#000;text-align:right;white-space:nowrap;">{formatted_val}</td>'
            f"</tr>"
        )

    header = (
        f'<tr style="border-bottom:2px solid #d0ccc6;background:#f9f7f5;">'
        f'<th style="padding:5px 8px;font-size:10px;font-weight:700;color:#555;text-align:left;">步骤</th>'
        f'<th style="padding:5px 8px;font-size:10px;font-weight:700;color:#555;text-align:left;">公式</th>'
        f'<th style="padding:5px 8px;font-size:10px;font-weight:700;color:#555;text-align:right;">值</th>'
        f"</tr>"
    )
    return _table_wrap(header + rows)


def _build_output_html(result: BlockResult) -> str:
    """生成输出结果表格 HTML，含 Pin 按钮（data-watch 属性）。"""
    if not result.outputs:
        return _empty_tip("暂无输出结果")

    rows = ""
    for key, val in result.outputs.items():
        if isinstance(val, float):
            formatted = f"{val:.4g}"
        else:
            formatted = str(val)

        pin_btn = (
            f'<button data-watch="{key}" '
            f'style="font-size:9px;color:#cc0000;background:none;border:1px solid #cc0000;'
            f'padding:1px 6px;cursor:pointer;letter-spacing:1px;border-radius:0;">'
            f"Pin</button>"
        )
        rows += (
            f'<tr style="border-bottom:1px solid #d0ccc6;">'
            f'<td style="padding:5px 8px;color:#555;font-size:11px;">{key}</td>'
            f'<td style="padding:5px 8px;font-family:SF Mono,monospace;font-size:11px;'
            f'color:#000;text-align:right;">{formatted}</td>'
            f'<td style="padding:5px 8px;text-align:center;">{pin_btn}</td>'
            f"</tr>"
        )

    return _table_wrap(rows)


def _build_checks_html(result: BlockResult) -> str:
    """生成校核信息 HTML，包含假设条件列表。"""
    parts: list[str] = []

    if result.assumptions:
        items = "".join(
            f'<li style="padding:3px 0;font-size:11px;color:#333;">{a}</li>'
            for a in result.assumptions
        )
        parts.append(
            f'<div style="margin-bottom:10px;">'
            f'<div style="font-size:10px;font-weight:700;color:#555;margin-bottom:4px;'
            f'border-bottom:1px solid #d0ccc6;padding-bottom:4px;">假设条件</div>'
            f'<ul style="margin:0;padding-left:16px;">{items}</ul>'
            f"</div>"
        )

    if not parts:
        return _empty_tip("暂无校核信息")

    return (
        f'<div style="padding:8px;font-family:PingFang SC,sans-serif;">'
        + "".join(parts)
        + "</div>"
    )


# ---------------------------------------------------------------------------
# 辅助函数
# ---------------------------------------------------------------------------

def _table_wrap(rows_html: str) -> str:
    """将行 HTML 包裹为完整表格。"""
    return (
        f'<table style="width:100%;border-collapse:collapse;'
        f'font-family:PingFang SC,sans-serif;">'
        f"{rows_html}"
        f"</table>"
    )


def _empty_tip(message: str) -> str:
    """生成空状态提示 HTML。"""
    return (
        f'<div style="padding:16px 8px;text-align:center;color:#aaa;font-size:11px;">'
        f"{message}</div>"
    )
