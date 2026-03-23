"""参数扫描 UI 组件。

提供参数扫描响应曲线的 Plotly 可视化和可扫描参数列表构建功能。
"""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.graph_objects as go

from epsloadpath.assemblies.graph import AssemblyGraph


def render_sweep_chart_html(df: pd.DataFrame, x_param: str) -> str:
    """用 Plotly 生成参数扫描响应曲线的嵌入式 HTML。

    参数:
        df: execute_sweep 返回的 DataFrame
        x_param: X 轴参数名（扫描变量）

    返回:
        可直接嵌入 NiceGUI html 组件的 HTML 字符串
    """
    fig = go.Figure()
    y_columns = [col for col in df.columns if col != x_param]

    for col in y_columns:
        fig.add_trace(go.Scatter(
            x=df[x_param],
            y=df[col],
            mode="lines+markers",
            name=col,
            line=dict(width=1.5),
            marker=dict(size=4),
        ))

    fig.update_layout(
        template="plotly_white",
        font=dict(family="PingFang SC, sans-serif", size=11),
        plot_bgcolor="#fafaf8",
        paper_bgcolor="#f2f0ed",
        xaxis_title=x_param,
        yaxis_title="值",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=50, r=20, t=40, b=50),
        height=360,
    )

    return fig.to_html(include_plotlyjs="cdn", full_html=False)


def build_sweep_param_options(graph: AssemblyGraph) -> list[dict[str, str]]:
    """从 DAG 静态输入生成可扫描参数列表。

    遍历图中所有 block 的静态输入，筛选数值类型参数作为可扫描对象。

    参数:
        graph: 已构建的 AssemblyGraph 实例

    返回:
        参数描述字典列表，每项包含 block_id、param、label、current
    """
    options: list[dict[str, str]] = []
    for block_id, inputs in graph._static_inputs.items():
        for param_name, value in inputs.items():
            if isinstance(value, (int, float)):
                options.append({
                    "block_id": block_id,
                    "param": param_name,
                    "label": f"{block_id}.{param_name}",
                    "current": str(value),
                })
    return options
