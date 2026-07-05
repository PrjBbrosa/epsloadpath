# 工作台 Review Remediation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 修复 `2026-07-06` review 的 F1/F2/F4/F6/F8/F9,收口工作台布局重构(不改结构、不改计算链)。

**Architecture:** 保持现有 NiceGUI + HTML builder + `render.refresh()` 架构。为可测性,把 dock 内闭包里的两处逻辑(Sweep 执行、Watch 导出禁用判定)抽成模块级纯函数;其余为字符串/DOM 级改动 + smoke。

**Tech Stack:** Python 3.12, NiceGUI, pytest。测试沿用本仓风格:纯函数行为断言 + builder 子串断言。

## Global Constraints

- 语言:注释/docstring 中文,标识符英文;单位后缀 `_mm/_N/_Nm/_deg`。
- 不改布局骨架、缩放/平移/拖拽机制、计算链、schema。
- 测试命令前缀:`PYTHONPATH=src .venv/bin/python -m pytest`。
- commit message 英文 `<type>: <description>`,每个 commit 一件事,结尾附:
  ```
  Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>
  Claude-Session: https://claude.ai/code/session_01Ahfb8drwrnFpFwUh6FFJpo
  ```
- 装配类改动末尾必须**手动 smoke**(启动 `python -m epsloadpath.ui.app` 肉眼确认),字符串测试不足以证明交互正确。

## 文件结构

修改:
- `src/epsloadpath/ui/app.py` — F1 删导入/丢弃调用;F2 新增 `_run_sweep_safely` 并改 `_run_sweep`;F9 新增 `_watch_export_disabled` 并改导出按钮。
- `src/epsloadpath/ui/workbench_layout.py` — F1 删 `build_dock_shell_html`;F6 加缩放 `title`。
- `src/epsloadpath/ui/module_tree.py` — F4 无选中不标 ACTIVE。
- `tests/ui/test_workbench_layout.py` — F1 删测试与导入;F6 加 title 断言。
- `tests/ui/test_module_tree.py` — F4 断言。
- `tests/ui/test_app_logic.py` — F2/F9 纯函数断言。
- `docs/superpowers/specs/2026-07-05-workbench-layout-redesign-design.md` — F8 文档对齐。

---

## Task 1: F1 · 删除死码 `build_dock_shell_html`

**Files:**
- Modify: `src/epsloadpath/ui/workbench_layout.py`(删函数)
- Modify: `src/epsloadpath/ui/app.py`(删导入、删丢弃调用)
- Modify: `tests/ui/test_workbench_layout.py`(删导入、删测试)

**Interfaces:**
- Produces: `build_dock_shell_html` 不再存在于代码库;dock 渲染行为不变(原生元素承载)。

- [ ] **Step 1: 删测试(先让测试与实现同步)**

在 `tests/ui/test_workbench_layout.py`:
- 删除第 2 行导入项 `    build_dock_shell_html,`
- 删除整个 `test_dock_shell_marks_active_tab_and_panels`(约 18-27 行,含其上下空行之一)。

- [ ] **Step 2: 删实现与调用**

在 `src/epsloadpath/ui/workbench_layout.py` 删除 `build_dock_shell_html` 函数(`def build_dock_shell_html(...)` 起至其 `return (...)` 块结束,约 21-46 行)。

在 `src/epsloadpath/ui/app.py`:
- 删除顶部 import 中的 `    build_dock_shell_html,` 一行(约 50 行)。
- 在 `_render_dock` 中删除下面两行(约 1236-1237):
  ```python
      # build_dock_shell_html 负责稳定输出 dock tab/data 属性；实际内容用原生 NiceGUI 元素承载回调。
      _ = build_dock_shell_html("watch", "", "", "")
  ```

- [ ] **Step 3: 确认无残留引用**

Run: `git grep -n "build_dock_shell_html" -- src tests`
Expected: 无输出。

- [ ] **Step 4: 回归**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/ -q`
Expected: PASS(总数比之前少 1 条用例)。

- [ ] **Step 5: 手动 smoke(强制)**

启动 app,确认 dock 三标签(Watch/Sweep/导出)、收起、Sweep 执行、导出按钮均正常。确认后关闭。

- [ ] **Step 6: Commit**

```bash
git add src/epsloadpath/ui/workbench_layout.py src/epsloadpath/ui/app.py tests/ui/test_workbench_layout.py
git commit -m "refactor: remove unused build_dock_shell_html dead code"
```

---

## Task 2: F2 · Sweep 失败优雅处理

把 `execute_sweep` + 图表/状态更新抽成可测纯函数 `_run_sweep_safely`,捕获异常返回状态文案,闭包只做 UI 赋值。

**Files:**
- Modify: `src/epsloadpath/ui/app.py`(新增 `_run_sweep_safely`,改 `_run_sweep` 闭包)
- Test: `tests/ui/test_app_logic.py`

**Interfaces:**
- Consumes: `execute_sweep`、`render_sweep_chart_html`、`SweepConfig`(均已导入)
- Produces: `_run_sweep_safely(graph_factory, config, param, label) -> tuple[str | None, str]` —— 成功返回 `(chart_html, 完成文案)`,失败返回 `(None, "扫描失败：...")`,**不抛异常**。

- [ ] **Step 1: 写失败测试**

在 `tests/ui/test_app_logic.py` 追加:

```python
def test_run_sweep_safely_catches_failure():
    from epsloadpath.ui.app import _run_sweep_safely
    from epsloadpath.assemblies.sweep import SweepConfig, WatchItem

    def boom_factory():
        raise ValueError("boom")

    config = SweepConfig(
        target_block="motor", target_param="x", start=0.0, end=1.0, steps=3,
        watch_items=[WatchItem("motor", "output_torque_Nm", None, "motor.output_torque_Nm")],
    )
    chart, status = _run_sweep_safely(boom_factory, config, "x", "motor.x")
    assert chart is None
    assert "扫描失败" in status
    assert "boom" in status
```

- [ ] **Step 2: 运行验证失败**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_app_logic.py::test_run_sweep_safely_catches_failure -v`
Expected: FAIL(`_run_sweep_safely` 不存在)

- [ ] **Step 3: 实现纯函数并接入闭包**

在 `src/epsloadpath/ui/app.py` `_sweep_bounds` 之后新增:
```python
def _run_sweep_safely(
    graph_factory: Callable[[], Any],
    config: "SweepConfig",
    param: str,
    label: str,
) -> tuple[str | None, str]:
    """执行扫描并捕获失败,返回 (图表HTML或None, 状态文案);不向 UI 回调抛异常。"""
    try:
        df = execute_sweep(graph_factory, config)
    except Exception as exc:  # noqa: BLE001 扫描失败在 UI 内优雅降级
        return None, f"扫描失败：{exc}"
    return render_sweep_chart_html(df, param), f"已完成 {label} 扫描，共 {len(df)} 点。"
```

把 `_run_sweep` 闭包(约 1271-1295)结尾三行:
```python
                        df = execute_sweep(graph_factory, config)
                        chart_box.set_content(render_sweep_chart_html(df, chosen["param"]))
                        status.set_text(f"已完成 {chosen['label']} 扫描，共 {len(df)} 点。")
```
替换为:
```python
                        chart_html, status_text = _run_sweep_safely(
                            graph_factory, config, chosen["param"], chosen["label"]
                        )
                        if chart_html is not None:
                            chart_box.set_content(chart_html)
                        status.set_text(status_text)
```

- [ ] **Step 4: 运行验证通过**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_app_logic.py::test_run_sweep_safely_catches_failure -v`
Expected: PASS

- [ ] **Step 5: 手动 smoke(强制)**

启动 app,dock→Sweep→选参数→执行,确认正常出曲线且 status 显示"已完成…扫描";功能不回退。

- [ ] **Step 6: Commit**

```bash
git add src/epsloadpath/ui/app.py tests/ui/test_app_logic.py
git commit -m "fix: handle sweep execution failures gracefully"
```

---

## Task 3: F4 · 无选中时左树不标 ACTIVE

**Files:**
- Modify: `src/epsloadpath/ui/module_tree.py`(`build_module_tree_html`)
- Test: `tests/ui/test_module_tree.py`

**Interfaces:**
- Produces: `build_module_tree_html(selected_block_id=None, ...)` 输出**不含** `ACTIVE`、不含 `data-tree-active="1"`;有选中时其组含二者。默认展开 input 组保持不变。

- [ ] **Step 1: 写失败测试**

在 `tests/ui/test_module_tree.py` 追加:
```python
def test_no_active_group_when_nothing_selected():
    from epsloadpath.ui.module_tree import build_module_tree_html
    html = build_module_tree_html(selected_block_id=None, block_values={})
    assert "ACTIVE" not in html
    assert 'data-tree-active="1"' not in html
    # 默认仍展开 input 组:input 组不带 collapsed 类
    assert 'data-tree-group="input"' in html


def test_selected_block_marks_its_group_active():
    from epsloadpath.ui.module_tree import build_module_tree_html
    html = build_module_tree_html(selected_block_id="worm_shaft", block_values={})
    assert "ACTIVE" in html
    assert 'data-tree-active="1"' in html
```

- [ ] **Step 2: 运行验证失败**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_module_tree.py::test_no_active_group_when_nothing_selected -v`
Expected: FAIL(当前无选中仍标 ACTIVE)

- [ ] **Step 3: 实现**

在 `src/epsloadpath/ui/module_tree.py` `build_module_tree_html` 中,把:
```python
    active_group = _group_for_block(selected_block_id)
    for key, title, block_ids in _TREE_SECTIONS:
        status = _group_status(key, active_group, block_ids, block_values)
        collapsed_class = "" if key == active_group else " collapsed"
        active_attr = ' data-tree-active="1"' if key == active_group else ""
```
替换为:
```python
    has_selection = selected_block_id is not None
    active_group = _group_for_block(selected_block_id)  # 无选中时默认落在 input,用于默认展开
    selected_group = active_group if has_selection else None  # 仅真有选中时才 ACTIVE/锁定
    for key, title, block_ids in _TREE_SECTIONS:
        status = _group_status(key, selected_group, block_ids, block_values)
        collapsed_class = "" if key == active_group else " collapsed"
        active_attr = ' data-tree-active="1"' if key == selected_group else ""
```
`_group_status` 无需改:`active_key=None` 时 `key == None` 恒为 False,自然落到 SOLVED/IDLE。

- [ ] **Step 4: 运行验证通过**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_module_tree.py -v`
Expected: PASS(新旧用例均通过)

- [ ] **Step 5: 手动 smoke(强制)**

启动 app:① 首屏无选中→左树无组显示 ACTIVE(输入路径仍展开但标 SOLVED/IDLE);② 点某块→其所在路径组显示 ACTIVE 并展开。

- [ ] **Step 6: Commit**

```bash
git add src/epsloadpath/ui/module_tree.py tests/ui/test_module_tree.py
git commit -m "fix: mark tree group active only when a block is selected"
```

---

## Task 4: F6 + F9 · 缩放语义提示 + 空 Watch 禁用导出

两处独立小改,合并为一个 Task。

**Files:**
- Modify: `src/epsloadpath/ui/workbench_layout.py`(`build_zoom_toolbar_html` 加 title)
- Modify: `src/epsloadpath/ui/app.py`(新增 `_watch_export_disabled`,改导出按钮)
- Test: `tests/ui/test_workbench_layout.py`、`tests/ui/test_app_logic.py`

**Interfaces:**
- Produces:
  - `build_zoom_toolbar_html()` 输出含 `title="100% = 适配视图，非 1:1 像素"`。
  - `_watch_export_disabled(watch_state) -> bool` —— 无 Pin 项返回 True。

- [ ] **Step 1: 写失败测试**

在 `tests/ui/test_workbench_layout.py` 追加:
```python
def test_zoom_toolbar_explains_fit_semantics():
    from epsloadpath.ui.workbench_layout import build_zoom_toolbar_html
    html = build_zoom_toolbar_html()
    assert "适配视图" in html
    assert "title=" in html
```
在 `tests/ui/test_app_logic.py` 追加:
```python
def test_watch_export_disabled_when_empty():
    from epsloadpath.ui.app import _watch_export_disabled
    from epsloadpath.ui.watch_panel import WatchPanelState
    from epsloadpath.assemblies.sweep import WatchItem
    empty = WatchPanelState()
    assert _watch_export_disabled(empty) is True
    empty.add_item(WatchItem("motor", "output_torque_Nm", None, "motor.output_torque_Nm"))
    assert _watch_export_disabled(empty) is False
```

- [ ] **Step 2: 运行验证失败**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_workbench_layout.py::test_zoom_toolbar_explains_fit_semantics tests/ui/test_app_logic.py::test_watch_export_disabled_when_empty -v`
Expected: FAIL

- [ ] **Step 3: 实现 F6(缩放 title)**

在 `src/epsloadpath/ui/workbench_layout.py` `build_zoom_toolbar_html`,给 `topo-zoom-level` 那个 `<span>` 加 title:把
```python
        '<span id="topo-zoom-level" class="topology-zoom-level">100%</span>'
```
替换为
```python
        '<span id="topo-zoom-level" class="topology-zoom-level" '
        'title="100% = 适配视图，非 1:1 像素">100%</span>'
```

- [ ] **Step 4: 实现 F9(空 Watch 禁用导出)**

在 `src/epsloadpath/ui/app.py` 新增(放在 `_default_sweep_watch_items` 附近):
```python
def _watch_export_disabled(watch_state: WatchPanelState) -> bool:
    """无 Pin 项时禁用 Watch CSV 导出。"""
    return not watch_state.items
```
在 `_render_dock` 导出区,把:
```python
                    ui.button("导出 Watch CSV", on_click=_download_watch_csv).props(
                        "outline dense size=sm color=grey-8"
                    )
```
替换为:
```python
                    watch_csv_props = "outline dense size=sm color=grey-8"
                    if _watch_export_disabled(state.watch_state):
                        watch_csv_props += " disable"
                    ui.button("导出 Watch CSV", on_click=_download_watch_csv).props(watch_csv_props)
```

- [ ] **Step 5: 运行验证通过**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_workbench_layout.py tests/ui/test_app_logic.py -q`
Expected: PASS

- [ ] **Step 6: 手动 smoke(强制)**

启动 app:① hover 缩放百分比出 title 提示;② 无 Pin 时"导出 Watch CSV"置灰不可点;Pin 一个后可点。

- [ ] **Step 7: Commit**

```bash
git add src/epsloadpath/ui/workbench_layout.py src/epsloadpath/ui/app.py tests/ui/test_workbench_layout.py tests/ui/test_app_logic.py
git commit -m "fix: clarify zoom label and disable empty watch csv export"
```

---

## Task 5: F8 · 回填 redesign spec 文档

纯文档对齐,无代码/测试。

**Files:**
- Modify: `docs/superpowers/specs/2026-07-05-workbench-layout-redesign-design.md`

- [ ] **Step 1: 在"尺寸规格"表后补注**

在该文件 §3"尺寸规格"表格下方,新增一段:
```markdown
> **实现修订(见 `2026-07-05-workbench-layout-polish-design.md`)**:落地时经二轮打磨,栏宽区间调整为 **左 220–420px / 右 320–520px**;`.stage1-shell` 改为 `min-height:100vh; height:auto` 允许**页面纵向滚动**;底部 dock 默认 **420px**、可拖至 **720px**。本表原值(左 200–360 / 右 300–460、单视口不滚、dock 180)以 polish 设计为准。
```

- [ ] **Step 2: 提交**

```bash
git add docs/superpowers/specs/2026-07-05-workbench-layout-redesign-design.md
git commit -m "docs: reconcile redesign spec with polish dimensions"
```

---

## Task 6: 全量回归 + 收口

- [ ] **Step 1: 全量测试**

Run: `PYTHONPATH=src .venv/bin/python -m pytest tests/ -q`
Expected: PASS(全绿;总用例数 = 原 265 − 1(删 F1 测试) + 新增若干)

- [ ] **Step 2: 全流程手动 smoke(强制)**

启动 app,逐条确认:dock 各功能不回退 / Sweep 失败能优雅提示(可临时构造失败验证)/ 首屏无 ACTIVE / 缩放 title / 空 Watch 禁用导出。

- [ ] **Step 3: 任务报告**

在 `docs/reports/2026-07-06-workbench-review-remediation.md` 写 Summary/Scope/Verification/Remaining(注明 F3/F5/F7 暂缓)。

- [ ] **Step 4: Commit**

```bash
git add docs/reports/2026-07-06-workbench-review-remediation.md
git commit -m "docs: record review remediation verification"
```

---

## Self-Review(作者自查)

- **覆盖**: spec §2 待修 6 项 → Task 1(F1)/Task 2(F2)/Task 3(F4)/Task 4(F6+F9)/Task 5(F8);暂缓 F3/F5/F7 已在 spec §2 说明,不入 plan。
- **可测性**: F2/F9 通过抽 `_run_sweep_safely`/`_watch_export_disabled` 纯函数解决闭包不可测;F4/F6 为纯 builder 断言;F1 为 grep + 回归。
- **类型一致**: `_run_sweep_safely(graph_factory, config, param, label)` 定义(Task 2)与闭包调用一致;`_watch_export_disabled(watch_state)` 定义与调用一致。
- **无占位**: 每步给出精确文件、可粘贴代码与命令。
- **风险**: Task 1 删测试后 UI 用例总数 −1,Task 6 已提示预期数变化;Task 2 成功路径未单测(依赖真实求解器),由 smoke 覆盖,失败路径(F2 核心)已单测。
