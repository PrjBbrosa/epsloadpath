"""三层导出逻辑。

用途: 将模块计算结果导出为 JSON、Markdown 和 CSV 三种格式。
支持导出单模块完整追溯（JSON/Markdown）和观测点快照（CSV）。
"""

import csv
import io
import json
from typing import Any

from epsloadpath.core.block import BlockResult


def export_block_json(block_id: str, result: BlockResult, input_info: dict[str, Any]) -> str:
    """导出单模块计算结果为 JSON 字符串。

    参数:
        block_id: 模块唯一标识符
        result: 模块计算结果（BlockResult）
        input_info: 输入参数字典
    返回:
        格式化 JSON 字符串（UTF-8，不转义中文）
    """
    data = {
        "block_id": block_id,
        "inputs": input_info,
        "outputs": _serialize_outputs(result.outputs),
        "assumptions": result.assumptions,
        "trace": [
            {"name": s.name, "expression": s.expression, "value": s.value}
            for s in result.trace
        ],
    }
    return json.dumps(data, ensure_ascii=False, indent=2)


def export_block_markdown(block_id: str, result: BlockResult, input_info: dict[str, Any]) -> str:
    """导出单模块计算结果为 Markdown 字符串。

    参数:
        block_id: 模块唯一标识符
        result: 模块计算结果（BlockResult）
        input_info: 输入参数字典
    返回:
        Markdown 格式字符串
    """
    lines = [f"# {block_id}", "", "## 输入", ""]
    for k, v in input_info.items():
        lines.append(f"- **{k}**: {v}")
    lines += ["", "## 输出", ""]
    for k, v in result.outputs.items():
        lines.append(f"- **{k}**: {v}")
    lines += ["", "## 假设", ""]
    for a in result.assumptions:
        lines.append(f"- {a}")
    lines += ["", "## Trace", "", "| 步骤 | 公式 | 值 |", "|------|------|-----|"]
    for s in result.trace:
        lines.append(f"| {s.name} | {s.expression} | {s.value:.4f} |")
    return "\n".join(lines)


def export_watch_csv(watch_data: dict[str, float]) -> str:
    """导出观测点快照为 CSV 字符串。

    参数:
        watch_data: 观测点标签到数值的映射字典
    返回:
        CSV 格式字符串（含表头：观测点、值）
    """
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["观测点", "值"])
    for label, value in watch_data.items():
        writer.writerow([label, value])
    return output.getvalue()


def _serialize_outputs(outputs: dict[str, Any]) -> dict[str, Any]:
    """序列化输出字典，确保所有值可 JSON 化。

    参数:
        outputs: 模块输出字典
    返回:
        可序列化的字典
    """
    result: dict[str, Any] = {}
    for key, value in outputs.items():
        if isinstance(value, float):
            result[key] = value
        elif hasattr(value, "model_dump"):
            result[key] = value.model_dump()
        else:
            result[key] = str(value)
    return result
