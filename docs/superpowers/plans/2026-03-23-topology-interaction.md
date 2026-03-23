# Stage1 拓扑图交互系统 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将静态 SVG 拓扑图升级为交互式 HTML 拓扑图，支持单击弹出、双击详情抽屉、Watch Panel、参数扫描和三层导出。

**Architecture:** 计算层新增 `assemblies/sweep.py`（扫描逻辑 + WatchItem 数据模型）。UI 层新增 6 个文件（topology/popup/drawer/watch/sweep/export），重构 `app.py` 全局迁移 Porsche Engineering 风格。渲染使用 HTML/CSS + 内嵌 SVG 连线，NiceGUI `ui.html()` 嵌入，300ms 延迟区分单击/双击。

**Tech Stack:** Python 3.12, NiceGUI, Plotly, pandas, numpy

**Spec:** `docs/superpowers/specs/2026-03-23-topology-interaction-design.md`

---

## 文件结构

### 新增文件

| 文件 | 职责 |
|------|------|
| `src/epsloadpath/assemblies/sweep.py` | `WatchItem`, `SweepConfig`, `execute_sweep()`, `extract_watch_value()` |
| `src/epsloadpath/ui/topology.py` | 交互式拓扑图 HTML 生成，Block 布局坐标，JS 事件桥接 |
| `src/epsloadpath/ui/block_popup.py` | 单击弹出卡片 HTML 生成（轴承/电机/齿条） |
| `src/epsloadpath/ui/detail_drawer.py` | 双击详情抽屉内容生成（输入/Trace/输出/校核 tab） |
| `src/epsloadpath/ui/watch_panel.py` | Watch Panel 组件（NiceGUI 渲染 + Pin/Unpin/刷新） |
| `src/epsloadpath/ui/export.py` | 三层导出（单 Block JSON/MD, Watch CSV, Sweep CSV+HTML） |
| `tests/assemblies/test_sweep.py` | sweep 计算逻辑测试 |
| `tests/ui/test_topology.py` | 拓扑图 HTML 生成测试 |
| `tests/ui/test_block_popup.py` | 弹出卡片内容测试 |
| `tests/ui/test_detail_drawer.py` | 详情抽屉内容测试 |
| `tests/ui/test_watch_panel.py` | Watch Panel 状态管理测试 |
| `tests/ui/test_sweep_ui.py` | 扫描 UI 图表生成测试 |
| `tests/ui/test_export.py` | 导出逻辑测试 |

### 修改文件

| 文件 | 变更 |
|------|------|
| `src/epsloadpath/ui/app.py` | 全局 CSS 迁移 Porsche 风格，主布局重构（拓扑图+抽屉+Watch Panel），事件绑定 |
| `src/epsloadpath/ui/viewmodels.py` | 移除 `topology_diagram` import，增加虚拟轴承映射 |

---

## Task 1: 参数扫描计算层 (`assemblies/sweep.py`)

**Files:**
- Create: `src/epsloadpath/assemblies/sweep.py`
- Test: `tests/assemblies/test_sweep.py`

- [ ] **Step 1: 写测试 — WatchItem 从结果提取值**

```python
# tests/assemblies/test_sweep.py
from epsloadpath.assemblies.sweep import WatchItem, extract_watch_value
from epsloadpath.core.block import BlockResult


def test_extract_watch_value_simple_output():
    """从 BlockResult 提取简单标量输出。"""
    results = {
        "motor": BlockResult(
            outputs={"output_torque_Nm": 3.5},
            assumptions=[],
            trace=[],
        ),
    }
    item = WatchItem(block_id="motor", port_name="output_torque_Nm", sub_field=None, label="motor.T")
    assert extract_watch_value(results, item) == 3.5


def test_extract_watch_value_nested_field():
    """从 BlockResult 提取嵌套字段（如轴承反力的 force_y_N）。"""
    from epsloadpath.schemas.outputs import BearingReaction

    reaction = BearingReaction(name="brg_L", force_x_N=0.0, force_y_N=456.7, force_z_N=0.0)
    results = {
        "worm_shaft": BlockResult(
            outputs={"left_reaction": reaction},
            assumptions=[],
            trace=[],
        ),
    }
    item = WatchItem(
        block_id="worm_shaft", port_name="left_reaction",
        sub_field="force_y_N", label="brg_worm_L.Fy",
    )
    assert extract_watch_value(results, item) == 456.7
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/assemblies/test_sweep.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'epsloadpath.assemblies.sweep'`

- [ ] **Step 3: 实现 WatchItem 和 extract_watch_value**

```python
# src/epsloadpath/assemblies/sweep.py
"""参数扫描和观测点数据模型。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from epsloadpath.core.block import BlockResult


@dataclass(slots=True)
class WatchItem:
    """观测点定义。"""
    block_id: str
    port_name: str
    sub_field: str | None
    label: str


def extract_watch_value(results: dict[str, BlockResult], item: WatchItem) -> Any:
    """从 DAG 执行结果中提取观测值。"""
    block_result = results[item.block_id]
    value = block_result.outputs[item.port_name]
    if item.sub_field is not None:
        value = getattr(value, item.sub_field)
    return value
```

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/assemblies/test_sweep.py -v`
Expected: PASS

- [ ] **Step 5: 写测试 — execute_sweep（用 mock block 解耦）**

```python
# tests/assemblies/test_sweep.py (追加)
import numpy as np

from epsloadpath.assemblies.sweep import SweepConfig, execute_sweep
from epsloadpath.assemblies.graph import AssemblyGraph
from epsloadpath.core.block import BlockBase, BlockMeta, BlockResult
from epsloadpath.core.ports import Port, PortDirection, PhysicalQuantity


class ScalerBlock(BlockBase):
    """测试用 block：输出 = 输入 * 2。"""

    @property
    def meta(self):
        return BlockMeta(name="scaler", version="0.1", description="test")

    @property
    def ports(self):
        return [
            Port(name="x", direction=PortDirection.IN, quantity=PhysicalQuantity.SCALAR),
            Port(name="y", direction=PortDirection.OUT, quantity=PhysicalQuantity.SCALAR),
        ]

    def calculate(self, inputs):
        return BlockResult(outputs={"y": inputs["x"] * 2}, assumptions=[], trace=[])


def test_execute_sweep_with_mock_block():
    """用简单 mock block 验证 sweep 机制。"""
    def graph_factory():
        g = AssemblyGraph()
        g.add_block("scaler", ScalerBlock())
        return g

    config = SweepConfig(
        target_block="scaler",
        target_param="x",
        start=1.0,
        end=5.0,
        steps=5,
        watch_items=[WatchItem(block_id="scaler", port_name="y", sub_field=None, label="y")],
    )

    df = execute_sweep(graph_factory, config)
    assert len(df) == 5
    assert list(df.columns) == ["x", "y"]
    np.testing.assert_array_almost_equal(df["y"].values, [2.0, 4.0, 6.0, 8.0, 10.0])
```

- [ ] **Step 6: 实现 SweepConfig 和 execute_sweep**

```python
# src/epsloadpath/assemblies/sweep.py (追加)
from collections.abc import Callable

import numpy as np
import pandas as pd

from epsloadpath.assemblies.graph import AssemblyGraph


@dataclass(slots=True)
class SweepConfig:
    """参数扫描配置。"""
    target_block: str
    target_param: str
    start: float
    end: float
    steps: int
    watch_items: list[WatchItem]


def execute_sweep(
    graph_factory: Callable[[], AssemblyGraph],
    config: SweepConfig,
) -> pd.DataFrame:
    """执行参数扫描，返回结果表。

    每次迭代创建新 graph 实例，避免修改共享状态。
    """
    values = np.linspace(config.start, config.end, config.steps)
    rows: list[dict[str, Any]] = []
    for val in values:
        graph = graph_factory()
        graph.set_input(config.target_block, config.target_param, float(val))
        results = graph.execute()
        row: dict[str, Any] = {config.target_param: float(val)}
        for item in config.watch_items:
            row[item.label] = extract_watch_value(results, item)
        rows.append(row)
    return pd.DataFrame(rows)
```

- [ ] **Step 7: 运行全部 sweep 测试确认通过**

Run: `pytest tests/assemblies/test_sweep.py -v`
Expected: ALL PASS

- [ ] **Step 8: Commit**

```bash
git add src/epsloadpath/assemblies/sweep.py tests/assemblies/test_sweep.py
git commit -m "feat: add parameter sweep engine with WatchItem and SweepConfig"
```

---

## Task 2: 拓扑图 HTML 生成 (`ui/topology.py`)

**Files:**
- Create: `src/epsloadpath/ui/topology.py`
- Test: `tests/ui/test_topology.py`

- [ ] **Step 1: 写测试 — 拓扑图 HTML 包含所有 block**

```python
# tests/ui/test_topology.py
from epsloadpath.ui.topology import render_topology_html


def test_topology_html_contains_all_blocks():
    """拓扑图 HTML 包含所有 10 个 block 元素。"""
    html = render_topology_html(block_values={})
    for block_id in [
        "motor", "worm_shaft", "wheel_shaft", "rack",
        "worm_mesh", "helical_rack",
        "brg_worm_L", "brg_worm_R", "brg_wheel_L", "brg_wheel_R",
    ]:
        assert f'data-block="{block_id}"' in html


def test_topology_html_shows_values():
    """传入数值后 HTML 中包含数值显示。"""
    values = {"worm_shaft": {"torque_Nm": 3.5}, "wheel_shaft": {"torque_Nm": 87.2}}
    html = render_topology_html(block_values=values)
    assert "3.50" in html
    assert "87.2" in html


def test_topology_html_porsche_style():
    """验证 Porsche Engineering 风格关键 CSS 属性。"""
    html = render_topology_html(block_values={})
    assert "border-radius:0" in html or "border-radius: 0" in html
    assert "#f2f0ed" in html
    assert "#d0ccc6" in html
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/ui/test_topology.py -v`
Expected: FAIL

- [ ] **Step 3: 实现 render_topology_html**

实现 `src/epsloadpath/ui/topology.py`，包含：
- `_BLOCK_LAYOUT` 字典定义每个 block 的 `(x, y, w, h, type)` 固定坐标
- `_CONNECTION_LINES` 列表定义所有 SVG 连接线
- `render_topology_html(block_values: dict) -> str` 生成完整 HTML
- 每个 block `<div>` 带 `data-block="..."` 属性
- Porsche Engineering 风格内联 CSS：`#f2f0ed` 背景，`#d0ccc6` 边框，零圆角
- 轴承用双圆环 SVG 符号（FIX 红框 / FLT 灰框）
- 啮合用上下双线 + 缩写
- 数值 monospace 显示

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/ui/test_topology.py -v`
Expected: PASS

- [ ] **Step 5: 写测试 — JS 事件脚本包含 300ms 延迟逻辑**

```python
def test_topology_html_contains_click_handler():
    """拓扑图 HTML 包含单击/双击事件处理和 300ms 延迟。"""
    html = render_topology_html(block_values={})
    assert "onclick" in html or "click" in html
    assert "300" in html  # 300ms 延迟
    assert "dblclick" in html or "ondblclick" in html
```

- [ ] **Step 6: 添加 JS 事件脚本到 render_topology_html**

在 HTML 底部追加 `<script>` 块：
- 每个 block div 绑定 `onclick` 和 `ondblclick`
- 单击启动 300ms 计时器，双击清除计时器
- 通过 `emitEvent('block-click', {blockId, type})` 发送到 NiceGUI

- [ ] **Step 7: 运行全部拓扑图测试**

Run: `pytest tests/ui/test_topology.py -v`
Expected: ALL PASS

- [ ] **Step 8: Commit**

```bash
git add src/epsloadpath/ui/topology.py tests/ui/test_topology.py
git commit -m "feat: add interactive topology HTML with Porsche Engineering style"
```

---

## Task 3: 单击弹出卡片 (`ui/block_popup.py`)

**Files:**
- Create: `src/epsloadpath/ui/block_popup.py`
- Test: `tests/ui/test_block_popup.py`

- [ ] **Step 1: 写测试 — 轴承弹出卡片**

```python
# tests/ui/test_block_popup.py
from epsloadpath.schemas.outputs import BearingReaction
from epsloadpath.ui.block_popup import render_bearing_popup, render_motor_popup, render_rack_popup


def test_bearing_popup_contains_forces():
    """轴承弹出卡片包含三向力值。"""
    reaction = BearingReaction(name="worm_left", force_x_N=-12.3, force_y_N=456.7, force_z_N=-89.0)
    html = render_bearing_popup(reaction, arrangement_type="FIX")
    assert "-12.3" in html or "-12.30" in html
    assert "456.7" in html or "456.70" in html
    assert "FIX" in html
    assert "Pin" in html


def test_motor_popup_contains_values():
    """电机弹出卡片包含扭矩和转速。"""
    html = render_motor_popup(torque_Nm=3.5, speed_rpm=1500.0)
    assert "3.50" in html or "3.5" in html
    assert "1500" in html
    assert "Pin" in html


def test_rack_popup_contains_force():
    """齿条弹出卡片包含推力值。"""
    html = render_rack_popup(rack_force_N=4521.0)
    assert "4521" in html or "4,521" in html
    assert "Pin" in html
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/ui/test_block_popup.py -v`

- [ ] **Step 3: 实现弹出卡片 HTML 生成**

```python
# src/epsloadpath/ui/block_popup.py
"""单击弹出卡片 HTML 生成。"""

from epsloadpath.schemas.outputs import BearingReaction


def render_bearing_popup(reaction: BearingReaction, arrangement_type: str) -> str:
    """生成轴承弹出卡片 HTML。"""
    return (
        f'<div class="block-popup" style="background:#fff;border:1px solid #d0ccc6;'
        f'border-radius:0;padding:12px 14px;box-shadow:0 2px 8px rgba(0,0,0,0.1);'
        f'font-family:PingFang SC,sans-serif;min-width:160px;">'
        f'<div style="font-size:10px;font-weight:700;color:#000;margin-bottom:8px;">'
        f'{reaction.name} · {arrangement_type}</div>'
        f'<div style="border-top:1px solid #d0ccc6;padding-top:8px;">'
        f'{_force_row("Fx", reaction.force_x_N)}'
        f'{_force_row("Fy", reaction.force_y_N)}'
        f'{_force_row("Fz", reaction.force_z_N)}'
        f'</div>'
        f'<div style="border-top:1px solid #d0ccc6;margin-top:8px;padding-top:8px;">'
        f'<button class="pin-btn" style="font-size:9px;color:#cc0000;background:none;'
        f'border:1px solid #cc0000;padding:2px 8px;cursor:pointer;letter-spacing:1px;">'
        f'Pin</button></div></div>'
    )


def render_motor_popup(torque_Nm: float, speed_rpm: float) -> str:
    """生成电机弹出卡片 HTML。"""
    return (
        f'<div class="block-popup" style="background:#fff;border:1px solid #d0ccc6;'
        f'border-radius:0;padding:12px 14px;box-shadow:0 2px 8px rgba(0,0,0,0.1);'
        f'min-width:140px;">'
        f'<div style="font-size:10px;font-weight:700;color:#000;margin-bottom:8px;">Motor</div>'
        f'<div style="border-top:1px solid #d0ccc6;padding-top:8px;">'
        f'{_value_row("T", torque_Nm, "Nm")}'
        f'{_value_row("n", speed_rpm, "rpm")}'
        f'</div>'
        f'<div style="border-top:1px solid #d0ccc6;margin-top:8px;padding-top:8px;">'
        f'<button class="pin-btn" style="font-size:9px;color:#cc0000;background:none;'
        f'border:1px solid #cc0000;padding:2px 8px;cursor:pointer;">Pin</button></div></div>'
    )


def render_rack_popup(rack_force_N: float) -> str:
    """生成齿条弹出卡片 HTML。"""
    return (
        f'<div class="block-popup" style="background:#fff;border:1px solid #d0ccc6;'
        f'border-radius:0;padding:12px 14px;box-shadow:0 2px 8px rgba(0,0,0,0.1);'
        f'min-width:140px;">'
        f'<div style="font-size:10px;font-weight:700;color:#000;margin-bottom:8px;">Rack · 齿条</div>'
        f'<div style="border-top:1px solid #d0ccc6;padding-top:8px;">'
        f'{_value_row("F", rack_force_N, "N")}'
        f'</div>'
        f'<div style="border-top:1px solid #d0ccc6;margin-top:8px;padding-top:8px;">'
        f'<button class="pin-btn" style="font-size:9px;color:#cc0000;background:none;'
        f'border:1px solid #cc0000;padding:2px 8px;cursor:pointer;">Pin</button></div></div>'
    )


def _force_row(label: str, value: float) -> str:
    return (
        f'<div style="display:flex;justify-content:space-between;padding:2px 0;font-size:11px;">'
        f'<span style="color:#888;">{label}</span>'
        f'<span style="font-family:SF Mono,monospace;color:#000;">{value:,.2f}</span>'
        f'<span style="color:#aaa;font-size:9px;">N</span></div>'
    )


def _value_row(label: str, value: float, unit: str) -> str:
    return (
        f'<div style="display:flex;justify-content:space-between;padding:2px 0;font-size:11px;">'
        f'<span style="color:#888;">{label}</span>'
        f'<span style="font-family:SF Mono,monospace;color:#000;">{value:,.2f}</span>'
        f'<span style="color:#aaa;font-size:9px;">{unit}</span></div>'
    )
```

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/ui/test_block_popup.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/epsloadpath/ui/block_popup.py tests/ui/test_block_popup.py
git commit -m "feat: add block popup card HTML generators"
```

---

## Task 4: 详情抽屉内容 (`ui/detail_drawer.py`)

**Files:**
- Create: `src/epsloadpath/ui/detail_drawer.py`
- Test: `tests/ui/test_detail_drawer.py`

- [ ] **Step 1: 写测试 — 详情抽屉 tab 内容**

```python
# tests/ui/test_detail_drawer.py
from epsloadpath.core.block import BlockResult
from epsloadpath.core.tracing import TraceStep
from epsloadpath.ui.detail_drawer import build_drawer_content


def test_drawer_content_has_all_tabs():
    """详情抽屉包含四个 tab：输入、Trace、输出、校核。"""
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
    """Trace tab 包含公式表达式。"""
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
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/ui/test_detail_drawer.py -v`

- [ ] **Step 3: 实现 build_drawer_content**

创建 `src/epsloadpath/ui/detail_drawer.py`：
- `DrawerContent` dataclass: `block_id`, `block_name`, `tab_names`, `input_html`, `trace_html`, `output_html`, `checks_html`
- `build_drawer_content()`: 从 `BlockResult` 构建四个 tab 的 HTML 内容
- Porsche 风格：零圆角，`#d0ccc6` 分隔线，monospace 数值
- 输出 tab 每个值旁有 `[Pin]` 按钮（带 `data-watch` 属性）

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/ui/test_detail_drawer.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/epsloadpath/ui/detail_drawer.py tests/ui/test_detail_drawer.py
git commit -m "feat: add detail drawer content builder with tab structure"
```

---

## Task 5: 导出逻辑 (`ui/export.py`)

**Files:**
- Create: `src/epsloadpath/ui/export.py`
- Test: `tests/ui/test_export.py`

- [ ] **Step 1: 写测试 — 单 Block JSON 导出**

```python
# tests/ui/test_export.py
import json

from epsloadpath.core.block import BlockResult
from epsloadpath.core.tracing import TraceStep
from epsloadpath.ui.export import export_block_json, export_watch_csv


def test_export_block_json():
    """单 Block 导出为有效 JSON，包含输入、trace、输出、假设。"""
    result = BlockResult(
        outputs={"output_torque_Nm": 87.2},
        assumptions=["刚性啮合"],
        trace=[TraceStep(name="step1", expression="T=3.5*5*0.8", value=87.2)],
    )
    json_str = export_block_json(
        block_id="worm_mesh",
        result=result,
        input_info={"torque_input_Nm": 3.5},
    )
    data = json.loads(json_str)
    assert data["block_id"] == "worm_mesh"
    assert data["outputs"]["output_torque_Nm"] == 87.2
    assert len(data["trace"]) == 1
    assert data["assumptions"] == ["刚性啮合"]


def test_export_watch_csv():
    """Watch Panel 导出 CSV 包含所有观测值。"""
    watch_data = {"brg_worm_L.Fy": 456.7, "worm_mesh.T_out": 87.2}
    csv_str = export_watch_csv(watch_data)
    assert "brg_worm_L.Fy" in csv_str
    assert "456.7" in csv_str
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/ui/test_export.py -v`

- [ ] **Step 3: 实现导出函数**

```python
# src/epsloadpath/ui/export.py
"""三层导出逻辑。"""

from __future__ import annotations

import csv
import io
import json
from typing import Any

from epsloadpath.core.block import BlockResult


def export_block_json(block_id: str, result: BlockResult, input_info: dict[str, Any]) -> str:
    """导出单 Block 结果为 JSON 字符串。"""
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
    """导出单 Block 结果为 Markdown 字符串。"""
    lines = [f"# {block_id}", "", "## 输入", ""]
    for k, v in input_info.items():
        lines.append(f"- **{k}**: {v}")
    lines += ["", "## 输出", ""]
    for k, v in result.outputs.items():
        lines.append(f"- **{k}**: {v}")
    lines += ["", "## 假设", ""]
    for a in result.assumptions:
        lines.append(f"- {a}")
    lines += ["", "## Trace", ""]
    lines.append("| 步骤 | 公式 | 值 |")
    lines.append("|------|------|-----|")
    for s in result.trace:
        lines.append(f"| {s.name} | {s.expression} | {s.value:.4f} |")
    return "\n".join(lines)


def export_watch_csv(watch_data: dict[str, float]) -> str:
    """导出 Watch Panel 当前值为 CSV 字符串。"""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["观测点", "值"])
    for label, value in watch_data.items():
        writer.writerow([label, value])
    return output.getvalue()


def _serialize_outputs(outputs: dict[str, Any]) -> dict[str, Any]:
    """将输出值序列化为 JSON 兼容格式。"""
    result: dict[str, Any] = {}
    for key, value in outputs.items():
        if isinstance(value, float):
            result[key] = value
        elif hasattr(value, "model_dump"):
            result[key] = value.model_dump()
        else:
            result[key] = str(value)
    return result
```

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/ui/test_export.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/epsloadpath/ui/export.py tests/ui/test_export.py
git commit -m "feat: add three-level export (block JSON/MD, watch CSV)"
```

---

## Task 6: Watch Panel 组件 (`ui/watch_panel.py`)

**Files:**
- Create: `src/epsloadpath/ui/watch_panel.py`
- Test: `tests/ui/test_watch_panel.py`

- [ ] **Step 1: 写测试 — WatchPanelState 增删刷新**

```python
# tests/ui/test_watch_panel.py
import math

from epsloadpath.assemblies.sweep import WatchItem
from epsloadpath.core.block import BlockResult
from epsloadpath.ui.watch_panel import WatchPanelState, render_watch_panel_html


def test_add_item_and_deduplicate():
    """添加观测点，重复 label 不重复添加。"""
    state = WatchPanelState()
    item = WatchItem(block_id="motor", port_name="output_torque_Nm", sub_field=None, label="motor.T")
    state.add_item(item)
    state.add_item(item)
    assert len(state.items) == 1


def test_remove_item():
    """移除观测点。"""
    state = WatchPanelState()
    state.add_item(WatchItem(block_id="motor", port_name="output_torque_Nm", sub_field=None, label="motor.T"))
    state.remove_item("motor.T")
    assert len(state.items) == 0


def test_refresh_updates_values():
    """刷新后 current_values 更新。"""
    state = WatchPanelState()
    state.add_item(WatchItem(block_id="motor", port_name="output_torque_Nm", sub_field=None, label="motor.T"))
    results = {"motor": BlockResult(outputs={"output_torque_Nm": 3.5}, assumptions=[], trace=[])}
    state.refresh(results)
    assert state.current_values["motor.T"] == 3.5


def test_refresh_missing_block_returns_nan():
    """block 不存在时返回 NaN。"""
    state = WatchPanelState()
    state.add_item(WatchItem(block_id="missing", port_name="x", sub_field=None, label="missing.x"))
    state.refresh({})
    assert math.isnan(state.current_values["missing.x"])


def test_clear():
    """清空所有观测点。"""
    state = WatchPanelState()
    state.add_item(WatchItem(block_id="motor", port_name="output_torque_Nm", sub_field=None, label="motor.T"))
    state.clear()
    assert len(state.items) == 0
    assert len(state.current_values) == 0


def test_render_empty_panel():
    """空面板显示提示文本。"""
    html = render_watch_panel_html(WatchPanelState())
    assert "Pin" in html


def test_render_panel_with_items():
    """有观测点时显示值。"""
    state = WatchPanelState()
    state.add_item(WatchItem(block_id="motor", port_name="output_torque_Nm", sub_field=None, label="motor.T"))
    state.current_values["motor.T"] = 3.5
    html = render_watch_panel_html(state)
    assert "motor.T" in html
    assert "3.50" in html
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/ui/test_watch_panel.py -v`
Expected: FAIL

- [ ] **Step 3: 实现 WatchPanelState**

```python
# src/epsloadpath/ui/watch_panel.py
"""Watch Panel 状态管理和 HTML 渲染。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from epsloadpath.assemblies.sweep import WatchItem, extract_watch_value
from epsloadpath.core.block import BlockResult


@dataclass
class WatchPanelState:
    """Watch Panel 状态。"""
    items: list[WatchItem] = field(default_factory=list)
    current_values: dict[str, float] = field(default_factory=dict)

    def add_item(self, item: WatchItem) -> None:
        """添加观测点（去重）。"""
        if not any(i.label == item.label for i in self.items):
            self.items.append(item)

    def remove_item(self, label: str) -> None:
        """移除观测点。"""
        self.items = [i for i in self.items if i.label != label]

    def refresh(self, results: dict[str, BlockResult]) -> None:
        """从最新 DAG 结果刷新所有观测值。"""
        self.current_values = {}
        for item in self.items:
            try:
                self.current_values[item.label] = extract_watch_value(results, item)
            except (KeyError, AttributeError):
                self.current_values[item.label] = float("nan")

    def clear(self) -> None:
        """清空所有观测点。"""
        self.items.clear()
        self.current_values.clear()


def render_watch_panel_html(state: WatchPanelState) -> str:
    """生成 Watch Panel HTML。"""
    if not state.items:
        return (
            '<div style="padding:12px;color:#aaa;font-size:11px;letter-spacing:1px;">'
            'No watched items. Click [Pin] on any value to add.</div>'
        )
    items_html = ""
    for item in state.items:
        val = state.current_values.get(item.label, float("nan"))
        import math
        val_str = f"{val:,.2f}" if not math.isnan(val) else "—"
        items_html += (
            f'<div style="display:inline-flex;align-items:center;gap:8px;'
            f'padding:6px 10px;border:1px solid #d0ccc6;margin:4px;">'
            f'<span style="font-size:10px;color:#888;">{item.label}</span>'
            f'<span style="font-family:SF Mono,monospace;font-size:11px;'
            f'color:#cc0000;font-weight:400;">{val_str}</span>'
            f'<button data-unpin="{item.label}" style="font-size:8px;color:#aaa;'
            f'background:none;border:none;cursor:pointer;">✕</button></div>'
        )
    return (
        f'<div style="background:#f2f0ed;border-top:1px solid #d0ccc6;padding:10px 16px;">'
        f'<div style="font-size:9px;font-weight:700;color:#888;letter-spacing:2px;'
        f'margin-bottom:6px;">WATCH PANEL</div>'
        f'<div>{items_html}</div></div>'
    )
```

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/ui/test_watch_panel.py -v`
Expected: ALL PASS

- [ ] **Step 5: Commit**

```bash
git add src/epsloadpath/ui/watch_panel.py tests/ui/test_watch_panel.py
git commit -m "feat: add Watch Panel state and HTML renderer"
```

---

## Task 7a: viewmodels.py 迁移

**Files:**
- Modify: `src/epsloadpath/ui/viewmodels.py`

- [ ] **Step 1: 移除旧拓扑 import，增加虚拟轴承映射**

修改 `src/epsloadpath/ui/viewmodels.py`：
- 删除 `from epsloadpath.ui.topology_diagram import render_stage1_topology_svg` (第 18 行)
- 将 `topology_svg=render_stage1_topology_svg()` 改为 `topology_svg=""` (暂时空字符串，由 app.py 负责渲染交互拓扑)
- 增加 `BEARING_WATCH_MAP` 字典：虚拟轴承 ID → (shaft_block_id, port_name) 映射

```python
BEARING_WATCH_MAP: dict[str, tuple[str, str]] = {
    "brg_worm_L": ("worm_shaft", "left_reaction"),
    "brg_worm_R": ("worm_shaft", "right_reaction"),
    "brg_wheel_L": ("wheel_shaft", "left_reaction"),
    "brg_wheel_R": ("wheel_shaft", "right_reaction"),
}
```

- [ ] **Step 2: 运行现有测试确认不破坏**

Run: `pytest tests/ui/test_viewmodels.py -v`
Expected: PASS

- [ ] **Step 3: Commit**

```bash
git add src/epsloadpath/ui/viewmodels.py
git commit -m "refactor: decouple viewmodels from static topology SVG, add bearing watch map"
```

---

## Task 7b: APP_CSS 全局迁移 Porsche Engineering 风格

**Files:**
- Modify: `src/epsloadpath/ui/app.py`

- [ ] **Step 1: 替换 APP_CSS 常量**

替换 `app.py` 中的 `APP_CSS` 常量：
- 背景 `#f2f0ed`，字体 `PingFang SC`
- 所有 `border-radius` 改为 `0`
- 颜色从 `#c78a44` / `#915a1d` 迁移到 `#cc0000` / `#000`
- 移除所有渐变背景，改为纯色
- 添加 `.topology-container`、`.detail-drawer`、`.watch-panel` CSS 类
- 移除 `.hero-main` 的渐变背景，改为 `#1a1a1a` 纯深色

- [ ] **Step 2: 运行现有测试确认不破坏**

Run: `pytest tests/ui/ -v`
Expected: PASS（CSS 变更不影响逻辑测试）

- [ ] **Step 3: Commit**

```bash
git add src/epsloadpath/ui/app.py
git commit -m "refactor: migrate APP_CSS to Porsche Engineering style"
```

---

## Task 7c: app.py 布局重构和事件绑定

**Files:**
- Modify: `src/epsloadpath/ui/app.py`

- [ ] **Step 1: 重构 render() 函数 — 新布局**

重构 `app.py` 中的 `render()` 函数：
- 顶部：状态栏（Porsche 风格，非 hero）
- 中间：左拓扑图 + 右详情抽屉（默认隐藏）
- 底部：Watch Panel
- 保留右侧表单面板
- 使用 `ui.html()` 嵌入 `render_topology_html()`
- 绑定 JS 事件到 Python 回调函数

- [ ] **Step 2: 实现事件处理函数**

在 `app.py` 中添加：
- `on_block_click(block_id)`: 调用 `block_popup.py` 生成弹出卡片 HTML，用 `ui.run_javascript()` 显示
- `on_block_dblclick(block_id)`: 调用 `detail_drawer.py` 生成内容，显示右侧抽屉
- `on_pin(watch_item)`: 添加到 `WatchPanelState`
- `on_unpin(label)`: 从 `WatchPanelState` 移除
- `on_sweep()`: 弹出配置对话框，调用 `assemblies/sweep.py`

- [ ] **Step 3: 运行全量测试**

Run: `pytest tests/ -v`
Expected: PASS

- [ ] **Step 4: Commit**

```bash
git add src/epsloadpath/ui/app.py
git commit -m "feat: restructure app with interactive topology, drawer, and event binding"
```

---

## Task 8: 参数扫描 UI (`ui/sweep.py`)

**Files:**
- Create: `src/epsloadpath/ui/sweep.py`
- Test: `tests/ui/test_sweep_ui.py`

- [ ] **Step 1: 写测试 — 扫描结果图表生成**

```python
# tests/ui/test_sweep_ui.py
import pandas as pd

from epsloadpath.ui.sweep import render_sweep_chart_html


def test_sweep_chart_html_contains_plotly():
    """扫描结果图表包含 plotly div。"""
    df = pd.DataFrame({"torque_Nm": [1.0, 2.0, 3.0], "motor.T": [1.0, 2.0, 3.0]})
    html = render_sweep_chart_html(df, x_param="torque_Nm")
    assert "plotly" in html.lower() or "<div" in html


def test_sweep_chart_html_multiple_series():
    """多观测点时图表包含所有列名。"""
    df = pd.DataFrame({
        "torque_Nm": [1.0, 2.0],
        "motor.T": [1.0, 2.0],
        "brg.Fy": [100.0, 200.0],
    })
    html = render_sweep_chart_html(df, x_param="torque_Nm")
    assert "motor.T" in html
    assert "brg.Fy" in html
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/ui/test_sweep_ui.py -v`
Expected: FAIL

- [ ] **Step 3: 实现扫描 UI**

创建 `src/epsloadpath/ui/sweep.py`：
- `render_sweep_chart_html(df, x_param)`: 用 Plotly `to_html()` 生成嵌入式图表
- `build_sweep_param_options(graph)`: 从 DAG 静态输入生成可扫描参数列表
- 调用 `assemblies/sweep.py` 的 `execute_sweep()` 执行计算

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/ui/test_sweep_ui.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/epsloadpath/ui/sweep.py tests/ui/test_sweep_ui.py
git commit -m "feat: add sweep UI with plotly chart and parameter selection"
```

---

## Task 9: 集成测试和清理

**Files:**
- Modify: 多个测试文件

- [ ] **Step 1: 运行全量测试**

Run: `pytest tests/ -v`
Expected: ALL PASS

- [ ] **Step 2: 删除废弃文件**

删除 `src/epsloadpath/ui/topology_diagram.py`（确认无其他文件引用后）

- [ ] **Step 3: 运行全量测试确认无回归**

Run: `pytest tests/ -v`
Expected: ALL PASS

- [ ] **Step 4: 最终 Commit**

```bash
git add -u
git commit -m "refactor: remove deprecated topology_diagram.py, finalize integration"
```
