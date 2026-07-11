# 批次3B 工况与数据工作流 实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A/B 工况对比、Sweep 多曲线数据检查器 + CSV 导出、诊断面板、`.epsmodel` 模型文件化。

**Architecture:** 全部为会话状态 + dock tab 扩展:命名工况是 form_data 深拷贝快照;对比=双跑 graph;Sweep run 累积叠加进既有手写 SVG 图表;诊断由 `checks.warnings`(含批次2 轴承上抛)汇总;`.epsmodel` = version + cases + scene 占位,经 `ui.download/upload`。

**Tech Stack:** Python 3.12 + NiceGUI + pandas + pytest;无新依赖。

**Spec:** `docs/superpowers/specs/2026-07-11-stage3-workflow-enhancements-design.md` 第 5-8 节

## Global Constraints

- 注释/文档/commit 描述用中文;标识符保持英文。
- 不新增第三方依赖;不改 `modules/`、`assemblies/`、`core/`。
- 前置:批次2(`build_bearing_check_results`、scene JSON)与批次3A 已合并。
- 测试命令 `.venv/bin/python -m pytest`;每任务一次 commit。
- **开工前校准(每任务 Step 0)**:锚点全用函数名/字符串,`grep -n` 确认后动手;锚点消失即 BLOCKED。
- Δ% 与数值格式:沿用 `_format_value` 千分位;Δ% 中性色 monospace,不做红绿。

---

### Task 1: 工况快照模型与对比纯函数

**Files:**
- Create: `src/epsloadpath/ui/case_store.py`
- Modify: `src/epsloadpath/ui/app.py`(`WorkbenchState` 增加 `cases`、`compare` 字段;`_preserve_last_success_state`/`_build_computed_state` 透传)
- Test: `tests/ui/test_case_store.py`(新建)

**Interfaces:**
- Produces: `CompareState(case_a: str, case_b: str)`(frozen dataclass);`save_case(cases, name, form_data) -> dict`(返回新字典,深拷贝快照,同名覆盖);`delete_case(cases, name) -> dict`;`format_compare_value(a, b) -> str`(`"1,003.9 → 1,254.2 (+24.9%)"`;a=0 时 Δ 显示 `—`);`WorkbenchState.cases: dict[str, dict[str, Any]]`、`.compare: CompareState | None`(默认空)。Task 2/3/7 依赖。

- [ ] **Step 1: 写失败测试**(新建 `tests/ui/test_case_store.py`)

```python
"""工况快照与对比格式化测试。"""
from epsloadpath.ui.case_store import CompareState, delete_case, format_compare_value, save_case


def test_save_case_snapshots_deeply_and_overwrites_by_name():
    form = {"worm_mesh": {"torque_input_Nm": 5.0}}
    cases = save_case({}, "基准", form)
    form["worm_mesh"]["torque_input_Nm"] = 99.0
    assert cases["基准"]["worm_mesh"]["torque_input_Nm"] == 5.0  # 深拷贝隔离

    cases = save_case(cases, "基准", form)
    assert cases["基准"]["worm_mesh"]["torque_input_Nm"] == 99.0  # 同名覆盖


def test_delete_case_returns_new_dict():
    cases = save_case({}, "A", {"k": 1})
    remaining = delete_case(cases, "A")
    assert remaining == {} and "A" in cases


def test_format_compare_value_delta_and_zero_base():
    # _format_value 规则:|v|≥100 → 千分位+1位小数;<100 → 2位小数
    assert format_compare_value(1000.0, 1250.0) == "1,000.0 → 1,250.0 (+25.0%)"
    assert format_compare_value(200.0, 150.0) == "200.0 → 150.0 (-25.0%)"
    assert format_compare_value(0.0, 5.0) == "0.00 → 5.00 (—)"
```

- [ ] **Step 2: 确认失败 → 实现**(新建 `case_store.py`)

```python
"""命名工况快照与 A/B 对比的纯逻辑(会话内存,持久化见 .epsmodel)。"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from epsloadpath.ui.topology import _format_value


@dataclass(frozen=True, slots=True)
class CompareState:
    """A/B 对比态:两个已保存工况名。"""

    case_a: str
    case_b: str


def save_case(cases: dict[str, dict[str, Any]], name: str, form_data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """保存命名工况(深拷贝快照,同名覆盖);返回新字典不改入参。"""
    updated = dict(cases)
    updated[name] = deepcopy(form_data)
    return updated


def delete_case(cases: dict[str, dict[str, Any]], name: str) -> dict[str, dict[str, Any]]:
    """删除命名工况;返回新字典不改入参。"""
    return {k: v for k, v in cases.items() if k != name}


def format_compare_value(a: float, b: float) -> str:
    """对比展示: A → B (Δ%);A=0 时 Δ 显示 —。"""
    if a == 0.0:
        delta = "—"
    else:
        pct = (b - a) / abs(a) * 100.0
        delta = f"{pct:+.1f}%"
    return f"{_format_value(a)} → {_format_value(b)} ({delta})"
```

`WorkbenchState` 追加字段(带默认,放最后):`cases: dict[str, dict[str, Any]] = field(default_factory=dict)`、`compare: CompareState | None = None`;`_build_computed_state` 与 `_preserve_last_success_state` 透传两字段(previous 为 None 时取默认)。

- [ ] **Step 3: 通过 + 全量回归 + commit**

```bash
git add src/epsloadpath/ui/case_store.py src/epsloadpath/ui/app.py tests/ui/test_case_store.py
git commit -m "feat: 命名工况快照模型与对比格式化"
```

---

### Task 2: CASES dock tab

**Files:**
- Modify: `src/epsloadpath/ui/app.py`(`_render_dock` tabs 行加 `<button data-dock-tab="cases">工况 CASES</button>` 与对应 panel;回调 `on_save_case/on_load_case/on_delete_case/on_enter_compare/on_exit_compare`)
- Test: `tests/ui/test_app_logic.py`

**Interfaces:**
- Consumes: Task 1 全部;既有 dock tab 切换 JS(`activateTab`,`data-dock-tab` 约定);`recalculate_from_form_data`。
- Produces: dock 第 4 个 tab;载入工况 = 用快照替换 form_data 并重算。

- [ ] **Step 0: 校准** `grep -n "data-dock-tab" src/epsloadpath/ui/app.py src/epsloadpath/ui/workbench_layout.py`

- [ ] **Step 1: 写失败测试**

```python
def test_dock_has_cases_tab_and_callbacks_wired():
    source = inspect.getsource(app_module._render_dock)
    assert 'data-dock-tab="cases"' in source
    assert "保存当前工况" in source

    page_source = inspect.getsource(app_module.create_app) if hasattr(app_module, "create_app") else inspect.getsource(app_module)
    assert "on_load_case" in page_source and "save_case(" in page_source
```

(第二段按实际 page 工厂函数名校准;目标是断言回调经 `save_case/delete_case` 纯函数接线。)

- [ ] **Step 2: 确认失败 → 实现**

- tabs 行追加 cases 按钮;dock 面板区新增 cases panel:文本输入(工况名)+「保存当前工况」按钮;已存工况表(名称 / 载入 / 删除 / 设为A / 设为B);A、B 均选定后显示「进入对比」;对比中显示「退出对比」。
- 回调(page() 内,与 on_recalculate 同层):

```python
        def on_save_case(name: str) -> None:
            if not name.strip():
                return
            st = state_holder["state"]
            st.cases = save_case(st.cases, name.strip(), st.form_data)
            render.refresh()

        def on_load_case(name: str) -> None:
            st = state_holder["state"]
            snapshot = st.cases.get(name)
            if snapshot is None:
                return
            state_holder["state"] = recalculate_from_form_data(deepcopy(snapshot), st)
            state_holder["state"].cases = st.cases
            render.refresh()

        def on_delete_case(name: str) -> None:
            st = state_holder["state"]
            st.cases = delete_case(st.cases, name)
            if st.compare and name in (st.compare.case_a, st.compare.case_b):
                st.compare = None
            render.refresh()
```

(进入/退出对比:设 `st.compare = CompareState(a, b)` / `None` 后 refresh;A/B 选择用两个 `ui.select` 绑定 cases 键列表。)

- [ ] **Step 3: 通过 + 全量回归 + commit**

```bash
git add src/epsloadpath/ui/app.py tests/ui/test_app_logic.py
git commit -m "feat: 工况 CASES dock 面板与保存载入删除"
```

---

### Task 3: A/B 对比计算与展示

**Files:**
- Modify: `src/epsloadpath/ui/topology_interaction.py`(新增 `build_compare_block_values`)
- Modify: `src/epsloadpath/ui/topology.py`(`_render_card` 数值带支持预格式化字符串)
- Modify: `src/epsloadpath/ui/app.py`(对比模式下拓扑列/摘要双列接线)
- Test: `tests/ui/test_topology_interaction.py`

**Interfaces:**
- Consumes: `format_compare_value`;既有 `build_dual_topology_block_values(result)`、`recalculate_from_form_data` 内部使用的求解入口(校准:直接用 `build_dual_pinion_result` + `_deserialize_form`,以 `recalculate_from_form_data` 现实现为准提取复用)。
- Produces: `build_compare_block_values(result_a, result_b) -> dict[str, dict[str, str]]`(吃两个已求解结果,块值 → 预格式化 `A → B (Δ%)` 字符串;form→result 求解由 app 层做,本函数保持纯);对比模式徽标 `对比中: A vs B` 于顶栏 chip 右侧。

- [ ] **Step 0: 校准** `grep -n "def recalculate_from_form_data\|def build_dual_topology_block_values" src/epsloadpath/ui/*.py`,确认从 form_data 到 `DualPinionResult` 的最短复用路径(提取 `_solve_form(form_data) -> DualPinionResult` 私有助手为宜)。

- [ ] **Step 1: 写失败测试**

```python
def test_compare_block_values_formats_pairs(minimal_dual_pinion_input):
    """对比值 = A→B(Δ%) 预格式化字符串,键集与单值版一致。"""
    from epsloadpath.ui.topology_interaction import (
        build_compare_block_values,
        build_dual_pinion_result,
        build_dual_topology_block_values,
    )

    base = build_dual_pinion_result(minimal_dual_pinion_input)
    boosted_input = minimal_dual_pinion_input.model_copy(deep=True)
    boosted_input.driver_input_torque_Nm *= 2
    boosted = build_dual_pinion_result(boosted_input)

    pairs = build_compare_block_values(base, boosted)
    singles = build_dual_topology_block_values(base)
    assert set(pairs) == set(singles)
    sample_block = next(iter(pairs))
    sample_field = next(iter(pairs[sample_block]))
    assert "→" in pairs[sample_block][sample_field]
    assert "%" in pairs[sample_block][sample_field] or "—" in pairs[sample_block][sample_field]
```

(注:实现签名定为 `build_compare_block_values(result_a, result_b)`——直接吃两个已求解结果,form→result 的求解由 app 层做,保持本函数纯。)

- [ ] **Step 2: 确认失败 → 实现**

```python
def build_compare_block_values(
    result_a: DualPinionResult | dict[str, BlockResult],
    result_b: DualPinionResult | dict[str, BlockResult],
) -> dict[str, dict[str, str]]:
    """A/B 两组结果 → 块值对比字符串(A → B (Δ%));键集与单值版一致。"""
    from epsloadpath.ui.case_store import format_compare_value

    values_a = build_dual_topology_block_values(result_a)
    values_b = build_dual_topology_block_values(result_b)
    merged: dict[str, dict[str, str]] = {}
    for block_id, fields_a in values_a.items():
        merged[block_id] = {
            field: format_compare_value(a, values_b.get(block_id, {}).get(field, a))
            for field, a in fields_a.items()
        }
    return merged
```

- topology.py:块值渲染处(metric band)当前吃 float 走 `_format_value`;增加兼容——值为 `str` 时直接输出(对比模式传入预格式化串)。校准 `_render_card` 中 values 消费点后做最小改动:

```python
    display = value if isinstance(value, str) else _format_value(value)
```

- app.py:对比模式下(`state.compare` 非空)`_render_topology_column` 用 A/B 快照各解一次(A 解失败则退出对比并横幅提示),`values = build_compare_block_values(result_a, result_b)`;右栏摘要在对比模式下渲染双列(A 列 / B 列,复用 `build_summary_model` 两次);顶栏 chip 右侧加 `对比中: {a} vs {b}` 徽标。

- [ ] **Step 3: 通过 + 全量回归 + commit**

```bash
git add src/epsloadpath/ui/topology_interaction.py src/epsloadpath/ui/topology.py src/epsloadpath/ui/app.py tests/ui/test_topology_interaction.py
git commit -m "feat: A/B 工况对比计算与画布/摘要双值展示"
```

---

### Task 4: Sweep 多 run 累积与叠加曲线

**Files:**
- Modify: `src/epsloadpath/ui/sweep.py`(`SweepRun` dataclass;`render_sweep_chart_html` 支持多 run 叠加)
- Modify: `src/epsloadpath/ui/app.py`(`WorkbenchState.sweep_runs: list[SweepRun]`;执行扫描改为追加;run 列表 UI:可见性 checkbox/删除)
- Test: `tests/ui/test_sweep.py`(校准既有测试文件名,无则新建)

**Interfaces:**
- Consumes: 既有 `execute_sweep`、`render_sweep_chart_html(df, x_param)`、`_LINE_COLORS`。
- Produces: `SweepRun(id, param_path, label, df, visible)`;`render_sweep_runs_chart_html(runs, x_param) -> str`(仅叠加 `visible and param_path == x_param` 的 runs,颜色循环 `_LINE_COLORS`,含图例);`overlayable_runs(runs, x_param) -> list[SweepRun]`。

- [ ] **Step 0: 校准** `grep -n "def render_sweep_chart_html\|_run_sweep_safely\|执行扫描" src/epsloadpath/ui/sweep.py src/epsloadpath/ui/app.py && ls tests/ui/ | grep -i sweep`

- [ ] **Step 1: 写失败测试**

```python
def test_sweep_runs_overlay_only_same_param_and_visible():
    import pandas as pd

    from epsloadpath.ui.sweep import SweepRun, overlayable_runs, render_sweep_runs_chart_html

    df = pd.DataFrame({"param": [1.0, 2.0], "out": [10.0, 20.0]})
    runs = [
        SweepRun(id="r1", param_path="a.b", label="run1", df=df, visible=True),
        SweepRun(id="r2", param_path="a.b", label="run2", df=df * 2, visible=True),
        SweepRun(id="r3", param_path="a.b", label="hidden", df=df, visible=False),
        SweepRun(id="r4", param_path="c.d", label="other-x", df=df, visible=True),
    ]
    assert [r.id for r in overlayable_runs(runs, "a.b")] == ["r1", "r2"]

    html = render_sweep_runs_chart_html(runs, "a.b")
    assert "run1" in html and "run2" in html
    assert "hidden" not in html and "other-x" not in html
```

- [ ] **Step 2: 确认失败 → 实现**

```python
@dataclass(slots=True)
class SweepRun:
    """一次扫描的累积记录(会话内存)。"""

    id: str
    param_path: str
    label: str
    df: pd.DataFrame
    visible: bool = True


def overlayable_runs(runs: list[SweepRun], x_param: str) -> list[SweepRun]:
    """可叠加 runs:可见且 x 参数一致(不同 x 叠加会误导,列表中置灰)。"""
    return [r for r in runs if r.visible and r.param_path == x_param]
```

`render_sweep_runs_chart_html(runs, x_param)`:对 `overlayable_runs` 每条按序取 `_LINE_COLORS[i % len(_LINE_COLORS)]`,复用既有单曲线的坐标轴/刻度逻辑(把现 `render_sweep_chart_html` 的轴构建提取为 `_chart_frame(...)` 私有助手,单/多曲线共用,不复制粘贴),右上角图例列出 run label 与颜色块。既有 `render_sweep_chart_html` 保留(单 run 时内部走同一助手)。

app.py:执行扫描回调改为构造 `SweepRun`(id 用 `uuid4().hex[:8]`,label = `{param} #{序号}`)追加进 `state.sweep_runs` 并重渲染叠加图;run 列表渲染于图表下方(checkbox 切 visible、删除按钮、不同 x 参数的行置灰并提示「x 参数不同,不可叠加」)。

- [ ] **Step 3: 通过 + 全量回归 + commit**

```bash
git add src/epsloadpath/ui/sweep.py src/epsloadpath/ui/app.py tests/ui/test_sweep.py
git commit -m "feat: Sweep 多 run 累积与同参数叠加曲线"
```

---

### Task 5: Sweep CSV 导出

**Files:**
- Modify: `src/epsloadpath/ui/sweep.py`(`sweep_runs_to_csv`)
- Modify: `src/epsloadpath/ui/app.py`(Sweep 面板加「导出扫描 CSV」按钮,`ui.download`)
- Test: `tests/ui/test_sweep.py`

**Interfaces:**
- Consumes: Task 4 `SweepRun`。
- Produces: `sweep_runs_to_csv(runs) -> str`(仅可见 runs;列:`run_label,param_path,` + df 各列;UTF-8 带表头)。

- [ ] **Step 1: 写失败测试**

```python
def test_sweep_runs_to_csv_includes_only_visible_runs():
    import pandas as pd

    from epsloadpath.ui.sweep import SweepRun, sweep_runs_to_csv

    df = pd.DataFrame({"param": [1.0], "out": [10.0]})
    runs = [
        SweepRun(id="r1", param_path="a.b", label="run1", df=df, visible=True),
        SweepRun(id="r2", param_path="a.b", label="hidden", df=df, visible=False),
    ]
    csv_text = sweep_runs_to_csv(runs)
    assert "run_label" in csv_text.splitlines()[0]
    assert "run1" in csv_text and "hidden" not in csv_text
```

- [ ] **Step 2: 确认失败 → 实现**

```python
def sweep_runs_to_csv(runs: list[SweepRun]) -> str:
    """全部可见 runs 合并导出 CSV(逐 run 纵向拼接,标注 run_label/param_path)。"""
    frames = []
    for run in runs:
        if not run.visible:
            continue
        df = run.df.copy()
        df.insert(0, "param_path", run.param_path)
        df.insert(0, "run_label", run.label)
        frames.append(df)
    if not frames:
        return "run_label,param_path\n"
    return pd.concat(frames, ignore_index=True).to_csv(index=False)
```

app.py:Sweep 面板 run 列表旁加按钮,`ui.download(sweep_runs_to_csv(state.sweep_runs).encode("utf-8"), "sweep-runs.csv")`,无可见 run 时 disable。

- [ ] **Step 3: 通过 + 全量回归 + commit**

```bash
git add src/epsloadpath/ui/sweep.py src/epsloadpath/ui/app.py tests/ui/test_sweep.py
git commit -m "feat: Sweep 可见 runs 合并 CSV 导出"
```

---

### Task 6: 诊断面板

**Files:**
- Modify: `src/epsloadpath/ui/topology_interaction.py`(`DiagnosticEntry`、`build_diagnostics_model`)
- Modify: `src/epsloadpath/ui/app.py`(dock 加「诊断 DIAGNOSTICS」tab + 计数徽章 + 行点击选块)
- Test: `tests/ui/test_topology_interaction.py`

**Interfaces:**
- Consumes: `build_dual_pinion_block_results`、批次2 `build_bearing_check_results`、`BEARING_WATCH_MAP`、`BLOCK_TITLES`、`state.error_message`。
- Produces: `DiagnosticEntry(block_id, block_title, source_label, severity, message)`(frozen dataclass;severity: `"error" | "warning"`);`build_diagnostics_model(input_data, result, error_message=None) -> list[DiagnosticEntry]`(error 在前,再按 block_id 排序)。

- [ ] **Step 1: 写失败测试**

```python
def test_diagnostics_model_collects_block_and_bearing_warnings(minimal_dual_pinion_input):
    from epsloadpath.core.block import BlockResult
    from epsloadpath.ui.topology_interaction import build_diagnostics_model

    results = {
        "worm_mesh": BlockResult(outputs={"checks": {"warnings": ["接近自锁边界"]}}),
        "rack": BlockResult(outputs={"checks": {"warnings": []}}),
    }
    entries = build_diagnostics_model(minimal_dual_pinion_input, results, error_message="求解失败: X")

    severities = [e.severity for e in entries]
    assert severities[0] == "error"
    assert any(e.block_id == "worm_mesh" and e.severity == "warning" for e in entries)
    assert all(e.block_id != "rack" or e.severity == "error" for e in entries)


def test_diagnostics_model_empty_when_all_clear(minimal_dual_pinion_input):
    from epsloadpath.ui.topology_interaction import build_diagnostics_model, build_dual_pinion_result

    result = build_dual_pinion_result(minimal_dual_pinion_input)
    assert build_diagnostics_model(minimal_dual_pinion_input, result) == []
```

(第二条:示例参数无警告、无轴承型号 → 空列表;若批次2 默认参数已带 designation 且触发警告,改用无型号的 minimal fixture 断言。)

- [ ] **Step 2: 确认失败 → 实现**

```python
@dataclass(frozen=True, slots=True)
class DiagnosticEntry:
    """诊断条目:一个块(或其轴承来源)的一条警告/错误。"""

    block_id: str
    block_title: str
    source_label: str      # "" 或 "BRG·L" 等来源标注
    severity: str          # "error" | "warning"
    message: str


def build_diagnostics_model(
    input_data: DualPinionInput,
    result: DualPinionResult | dict[str, BlockResult],
    error_message: str | None = None,
) -> list[DiagnosticEntry]:
    """汇总求解错误、块级 warnings 与轴承校核 warnings(标注来源)。"""
    entries: list[DiagnosticEntry] = []
    if error_message:
        entries.append(DiagnosticEntry("", "求解", "", "error", error_message))
    block_results = build_dual_pinion_block_results(input_data, result)
    for block_id in sorted(block_results):
        checks = block_results[block_id].outputs.get("checks")
        if isinstance(checks, dict):
            for message in checks.get("warnings") or []:
                entries.append(DiagnosticEntry(
                    block_id, BLOCK_TITLES.get(block_id, block_id), "", "warning", message,
                ))
    for node_id, check in sorted(build_bearing_check_results(input_data, result).items()):
        bearing_checks = check.outputs.get("checks")
        if not isinstance(bearing_checks, dict):
            continue
        shaft_id, _ = BEARING_WATCH_MAP[node_id]
        for message in bearing_checks.get("warnings") or []:
            entries.append(DiagnosticEntry(
                shaft_id, BLOCK_TITLES.get(shaft_id, shaft_id),
                node_id.replace("brg_", "BRG·").replace("input_brg_", "BRG·"),
                "warning", message,
            ))
    return entries
```

app.py:dock tabs 加 `data-dock-tab="diagnostics"`,标签文本含计数(条目 >0 时 `诊断 ({n})`);panel 渲染表格(块 / 来源 / 消息),行 `ui.button`/可点击 div → `on_select_block(entry.block_id)`(error 行 block_id 为空则不接跳转)。

- [ ] **Step 3: 通过 + 全量回归 + commit**

```bash
git add src/epsloadpath/ui/topology_interaction.py src/epsloadpath/ui/app.py tests/ui/test_topology_interaction.py
git commit -m "feat: 诊断面板汇总警告与错误并支持跳转选块"
```

---

### Task 7: .epsmodel 模型文件化

**Files:**
- Create: `src/epsloadpath/ui/model_file.py`
- Modify: `src/epsloadpath/ui/app.py`(导出 tab 加「保存模型 .epsmodel」下载 + `ui.upload` 载入;载入成功横幅、失败错误横幅)
- Test: `tests/ui/test_model_file.py`(新建)

**Interfaces:**
- Consumes: `scene_to_json/get_dual_pinion_scene`(批次2);`WorkbenchState.cases/form_data`;`recalculate_from_form_data`。
- Produces: `EPSMODEL_VERSION = 1`;`ModelFileError(ValueError)`;`dump_model(cases, active_form_data, active_case_name) -> str`;`load_model(text) -> tuple[dict[str, dict], str]`(返回 (cases, active_case) ;v1 中 scene 字段仅校验存在性不应用,文档已明示前向兼容占位)。

- [ ] **Step 1: 写失败测试**(新建)

```python
"""`.epsmodel` 模型文件序列化测试。"""
import json

import pytest

from epsloadpath.ui.model_file import ModelFileError, dump_model, load_model


def _form() -> dict:
    return {"worm_mesh": {"torque_input_Nm": 5.0}}


def test_model_round_trip():
    text = dump_model({"高载": _form()}, _form(), "当前")
    cases, active = load_model(text)
    assert active == "当前"
    assert set(cases) == {"高载", "当前"}
    assert cases["当前"]["worm_mesh"]["torque_input_Nm"] == 5.0


def test_load_model_rejects_bad_inputs():
    good = json.loads(dump_model({}, _form(), "当前"))

    bad_version = dict(good, version=99)
    with pytest.raises(ModelFileError):
        load_model(json.dumps(bad_version))

    with pytest.raises(ModelFileError):
        load_model("{broken")

    missing = {k: v for k, v in good.items() if k != "cases"}
    with pytest.raises(ModelFileError):
        load_model(json.dumps(missing))
```

- [ ] **Step 2: 确认失败 → 实现**(新建 `model_file.py`)

```python
"""`.epsmodel` 模型文件:version + 命名工况 + scene 占位(前向兼容)。

v1 载入时 scene 字段仅校验存在性、不应用(拓扑仍为内置固定模板);
「最近文件列表」不做(Web 模式无法重开本地路径),见批次3 spec 第 8 节决策。
"""
from __future__ import annotations

import json
from copy import deepcopy
from typing import Any

from epsloadpath.ui.topology_model import get_dual_pinion_scene, scene_to_json

EPSMODEL_VERSION = 1


class ModelFileError(ValueError):
    """模型文件损坏/版本不符/结构缺失。"""


def dump_model(
    cases: dict[str, dict[str, Any]],
    active_form_data: dict[str, Any],
    active_case_name: str,
) -> str:
    """当前工况自动并入 cases 后序列化。"""
    merged = dict(cases)
    merged[active_case_name] = deepcopy(active_form_data)
    payload = {
        "version": EPSMODEL_VERSION,
        "app": "epsloadpath",
        "scene": json.loads(scene_to_json(get_dual_pinion_scene())),
        "cases": merged,
        "active_case": active_case_name,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def load_model(text: str) -> tuple[dict[str, dict[str, Any]], str]:
    """解析并校验;返回 (cases, active_case)。scene 仅校验存在,不应用。"""
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ModelFileError(f"模型文件解析失败: {exc}") from exc
    if not isinstance(payload, dict) or payload.get("app") != "epsloadpath":
        raise ModelFileError("不是 epsloadpath 模型文件")
    if payload.get("version") != EPSMODEL_VERSION:
        raise ModelFileError(f"模型文件版本不受支持: {payload.get('version')}")
    for key in ("scene", "cases", "active_case"):
        if key not in payload:
            raise ModelFileError(f"模型文件缺少字段: {key}")
    cases = payload["cases"]
    active = payload["active_case"]
    if not isinstance(cases, dict) or active not in cases:
        raise ModelFileError("模型文件工况数据不完整")
    return cases, active
```

app.py:导出 tab 加「保存模型」按钮(`ui.download(dump_model(state.cases, state.form_data, "当前").encode("utf-8"), "eps-model.epsmodel")`);`ui.upload`(限 1 文件)回调:`load_model` → 覆盖前若 `state.cases` 非空先 `ui.notify` 确认(NiceGUI dialog);成功后 `state.cases = cases`、以 `cases[active]` 走 `recalculate_from_form_data`(pydantic 校验失败自然落入既有错误横幅路径,当前状态不被污染——先解再赋值);失败 `ModelFileError` → 顶栏错误横幅。

- [ ] **Step 3: 通过 + 全量回归 + commit**

```bash
git add src/epsloadpath/ui/model_file.py src/epsloadpath/ui/app.py tests/ui/test_model_file.py
git commit -m "feat: .epsmodel 模型文件保存与载入"
```

---

### Task 8: 批次3B 整体回归与冒烟

**Files:**
- Create: `docs/reports/2026-07-11-stage3b-case-data-workflows.md`

- [ ] **Step 1: 全量回归** → 0 failed
- [ ] **Step 2: 浏览器冒烟**
  1. 保存「基准」→ 改扭矩重算 → 保存「高载」→ 设 A=基准 B=高载 → 进入对比:画布块值 `A → B (Δ%)`、摘要双列、顶栏对比徽标;退出恢复单值;
  2. 删除参与对比的工况 → 对比自动退出;
  3. 执行两次不同参数值的扫描 → 双曲线叠加 + 图例;取消一条可见性 → 单曲线;换 x 参数再扫 → 旧 runs 置灰不可叠加;导出 CSV 打开核对;
  4. 触发轴承警告(抬扭矩)→ 诊断 tab 计数与条目(含 BRG 来源标注)→ 点行选中承载轴;恢复示例 → 计数消失;
  5. 保存 .epsmodel → 恢复示例 → 载入该文件 → 工况与参数还原、自动重算;载入损坏 JSON → 错误横幅、当前状态不变。
- [ ] **Step 3: 写验收报告(对照 spec 3B 验收标准)+ commit**

```bash
git add docs/reports/2026-07-11-stage3b-case-data-workflows.md
git commit -m "docs: 批次3B 工况与数据工作流验收报告"
```

---

## 执行注意事项

1. 任务顺序:1→2→3 串行(工况链);4→5 串行(Sweep 链);6 依赖批次2 的 `build_bearing_check_results`;7 依赖 1;全部共享 app.py,统一串行执行。
2. `WorkbenchState` 在 Task 1 加字段后,`_preserve_last_success_state`/`_build_computed_state`/`reset_to_default_state` 的透传必须同步,否则错误态会丢工况——测试要覆盖(校验失败后 cases 仍在)。
3. 对比模式与脏状态的交互以 spec 第 5 节口径为准:重算只作用于当前工况 B。
4. 每任务 Step 0 校准锚点;`tests/ui/test_sweep.py` 若已存在则追加,不覆盖。
