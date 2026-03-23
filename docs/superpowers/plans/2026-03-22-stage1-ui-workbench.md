# Stage1 UI Workbench Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 构建一个本地可运行的 `NiceGUI` Stage1 工作台，启动即加载示例参数并显示已计算结果，支持手动修改参数后重新计算，并查看总览结果、模块摘要、`checks`、`assumptions` 与 `trace`。

**Architecture:** 保持现有计算内核不变，在 `src/epsloadpath/ui/` 下新增一个薄 UI 层。`presets.py` 负责默认输入，`viewmodels.py` 负责把 `Stage1Result` 转成展示模型，`app.py` 负责页面布局、状态与重算动作。所有错误处理都停留在 UI 层，不把 UI 依赖带入计算模块。

**Tech Stack:** Python 3.12, NiceGUI, Pydantic, pytest

---

## Chunk 1: UI 基础与默认输入

### Task 1: 引入 UI 依赖并提供可计算的默认 Stage1 输入

**Files:**
- Modify: `pyproject.toml`
- Create: `src/epsloadpath/ui/__init__.py`
- Create: `src/epsloadpath/ui/presets.py`
- Test: `tests/ui/test_presets.py`

- [ ] **Step 1: 写失败测试，锁定默认输入必须可构造且可计算**

```python
from epsloadpath.assemblies.stage1 import calculate_stage1_assembly
from epsloadpath.schemas.inputs import Stage1Input
from epsloadpath.ui.presets import build_default_stage1_input


def test_default_stage1_input_is_valid_and_calculable():
    input_data = build_default_stage1_input()

    assert isinstance(input_data, Stage1Input)

    result = calculate_stage1_assembly(input_data)

    assert result.worm_mesh.output_torque_Nm > 0
    assert result.helical_mesh.rack_force_N > 0
    assert result.worm_support.left_reaction.name == "worm_left"
    assert result.wheel_support.right_reaction.name == "wheel_right"
```

- [ ] **Step 2: 运行测试，确认失败**

Run: `pytest tests/ui/test_presets.py -v`
Expected: FAIL，提示 `epsloadpath.ui.presets` 或 `build_default_stage1_input` 不存在

- [ ] **Step 3: 最小实现默认输入与 UI 包骨架**

```python
# src/epsloadpath/ui/presets.py
from epsloadpath.schemas.inputs import (
    BearingSpec,
    HelicalPinionRackInput,
    Stage1Input,
    SupportArrangement,
    TwoBearingSupportConfig,
    WormGearMeshInput,
)


def build_default_stage1_input() -> Stage1Input:
    return Stage1Input(
        worm_mesh=WormGearMeshInput(
            torque_input_Nm=10.0,
            worm_pitch_diameter_mm=20.0,
            wheel_pitch_diameter_mm=100.0,
            lead_angle_deg=15.0,
            normal_pressure_angle_deg=20.0,
            mesh_efficiency=0.8,
            friction_coefficient=0.1,
            worm_mesh_position_x_mm=30.0,
            wheel_mesh_position_x_mm=40.0,
        ),
        helical_mesh=HelicalPinionRackInput(
            torque_input_Nm=0.0,
            pinion_pitch_diameter_mm=50.0,
            helix_angle_deg=20.0,
            transverse_pressure_angle_deg=25.0,
            mesh_efficiency=0.9,
            mesh_position_x_mm=90.0,
        ),
        worm_support=TwoBearingSupportConfig(
            left_bearing=BearingSpec(name="worm_left", position_x_mm=0.0),
            right_bearing=BearingSpec(name="worm_right", position_x_mm=100.0),
            arrangement=SupportArrangement.LOCATING_FLOATING_RL,
        ),
        wheel_support=TwoBearingSupportConfig(
            left_bearing=BearingSpec(name="wheel_left", position_x_mm=0.0),
            right_bearing=BearingSpec(name="wheel_right", position_x_mm=120.0),
            arrangement=SupportArrangement.LOCATING_FLOATING_LR,
        ),
    )
```

同时在 `pyproject.toml` 的 `dependencies` 中加入 `nicegui`。

- [ ] **Step 4: 运行测试，确认通过**

Run: `pytest tests/ui/test_presets.py -v`
Expected: PASS

- [ ] **Step 5: 提交这一小步**

```bash
git add pyproject.toml src/epsloadpath/ui/__init__.py src/epsloadpath/ui/presets.py tests/ui/test_presets.py
git commit -m "feat: add stage1 ui preset"
```

## Chunk 2: 展示模型

### Task 2: 把 Stage1Result 转成稳定的工作台展示结构

**Files:**
- Create: `src/epsloadpath/ui/viewmodels.py`
- Test: `tests/ui/test_viewmodels.py`

- [ ] **Step 1: 写失败测试，锁定总览卡片和模块摘要结构**

```python
from epsloadpath.assemblies.stage1 import calculate_stage1_assembly
from epsloadpath.ui.presets import build_default_stage1_input
from epsloadpath.ui.viewmodels import build_stage1_workbench_view


def test_build_stage1_workbench_view_returns_summary_cards_and_modules():
    result = calculate_stage1_assembly(build_default_stage1_input())

    view = build_stage1_workbench_view(result)

    assert [card.key for card in view.summary_cards] == [
        "worm_output_torque",
        "rack_force",
        "worm_left_reaction",
        "worm_right_reaction",
        "wheel_left_reaction",
        "wheel_right_reaction",
    ]
    assert [section.key for section in view.modules] == [
        "worm_mesh",
        "helical_mesh",
        "worm_support",
        "wheel_support",
    ]
    assert view.summary_cards[0].value_text
    assert view.modules[0].trace_rows
```

- [ ] **Step 2: 运行测试，确认失败**

Run: `pytest tests/ui/test_viewmodels.py -v`
Expected: FAIL，提示 `build_stage1_workbench_view` 或相关展示模型不存在

- [ ] **Step 3: 最小实现展示模型**

```python
from dataclasses import dataclass, field

from epsloadpath.schemas.outputs import Stage1Result


@dataclass(slots=True)
class SummaryCard:
    key: str
    title: str
    value_text: str
    subtitle: str = ""


@dataclass(slots=True)
class TraceRow:
    name: str
    expression: str
    value_text: str


@dataclass(slots=True)
class ModuleSection:
    key: str
    title: str
    input_rows: list[tuple[str, str]] = field(default_factory=list)
    output_rows: list[tuple[str, str]] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    trace_rows: list[TraceRow] = field(default_factory=list)


@dataclass(slots=True)
class Stage1WorkbenchView:
    summary_cards: list[SummaryCard]
    modules: list[ModuleSection]
    detail_rows: list[tuple[str, str]]


def build_stage1_workbench_view(result: Stage1Result) -> Stage1WorkbenchView:
    ...
```

实现时要求：
- 数值格式集中处理，避免在 `app.py` 内重复拼字符串
- 反力摘要格式固定，例如 `Fx / Fy / Fz`
- 模块顺序固定为 `worm_mesh -> helical_mesh -> worm_support -> wheel_support`

- [ ] **Step 4: 运行测试，确认通过**

Run: `pytest tests/ui/test_viewmodels.py -v`
Expected: PASS

- [ ] **Step 5: 提交这一小步**

```bash
git add src/epsloadpath/ui/viewmodels.py tests/ui/test_viewmodels.py
git commit -m "feat: add stage1 ui viewmodels"
```

## Chunk 3: 页面状态与手动重算

### Task 3: 实现可测试的工作台状态构建与重算逻辑

**Files:**
- Create: `src/epsloadpath/ui/app.py`
- Test: `tests/ui/test_app_smoke.py`

- [ ] **Step 1: 写失败测试，锁定首屏默认已算好与失败保留旧结果**

```python
from epsloadpath.ui.app import build_initial_state, recalculate_from_form_data


def test_build_initial_state_returns_example_result():
    state = build_initial_state()

    assert state.error_message is None
    assert state.result is not None
    assert state.view.summary_cards


def test_recalculate_from_form_data_keeps_last_successful_result_on_validation_error():
    state = build_initial_state()
    form_data = state.form_data
    form_data["helical_mesh"]["mesh_efficiency"] = 0.0

    next_state = recalculate_from_form_data(form_data, state)

    assert next_state.error_message is not None
    assert next_state.result == state.result
    assert next_state.view == state.view
```

- [ ] **Step 2: 运行测试，确认失败**

Run: `pytest tests/ui/test_app_smoke.py -v`
Expected: FAIL，提示状态构建函数不存在

- [ ] **Step 3: 先实现纯 Python 状态逻辑，再接 NiceGUI 页面**

```python
from dataclasses import dataclass

from epsloadpath.assemblies.stage1 import calculate_stage1_assembly
from epsloadpath.schemas.inputs import Stage1Input
from epsloadpath.ui.presets import build_default_stage1_input
from epsloadpath.ui.viewmodels import Stage1WorkbenchView, build_stage1_workbench_view


@dataclass
class WorkbenchState:
    form_data: dict
    result: object | None
    view: Stage1WorkbenchView | None
    error_message: str | None
    status_text: str


def build_initial_state() -> WorkbenchState:
    ...


def recalculate_from_form_data(form_data: dict, previous_state: WorkbenchState) -> WorkbenchState:
    ...
```

随后在同一文件中补 `NiceGUI` 页面，要求：
- 启动即调用 `build_initial_state()`
- 顶部展示状态与两个操作按钮：`恢复示例参数`、`重新计算`
- 首屏先渲染总览卡片
- 下方渲染模块链、参数编辑区、详情折叠区
- 页面内异常提示不覆盖上次成功结果

- [ ] **Step 4: 运行测试，确认通过**

Run: `pytest tests/ui/test_app_smoke.py -v`
Expected: PASS

- [ ] **Step 5: 做一次最小启动烟测**

Run: `python -m epsloadpath.ui.app`
Expected: NiceGUI 正常启动并输出本地访问地址，无 traceback

- [ ] **Step 6: 提交这一小步**

```bash
git add src/epsloadpath/ui/app.py tests/ui/test_app_smoke.py
git commit -m "feat: add stage1 nicegui workbench"
```

## Chunk 4: 文档与总体验证

### Task 4: 补运行说明并做回归验证

**Files:**
- Create: `docs/ui/stage1-workbench.md`
- Modify: `docs/superpowers/specs/2026-03-22-stage1-ui-workbench-design.md`（如实现中有细微偏差，仅同步必要事实）

- [ ] **Step 1: 写运行说明**

文档至少包含：
- 依赖安装方式
- 本地启动命令
- 页面包含哪些区块
- 当前已知限制：仅 `Stage1`、仅手动重算、仅本地单用户

- [ ] **Step 2: 运行 UI 相关测试**

Run: `pytest tests/ui -v`
Expected: PASS

- [ ] **Step 3: 运行全量测试，确保现有计算链未被破坏**

Run: `pytest -q`
Expected: PASS

- [ ] **Step 4: 做最终手工烟测**

Run: `python -m epsloadpath.ui.app`
Expected:
- 页面能加载默认示例参数
- 首页能看到总览结果卡片
- 修改参数后点击 `重新计算` 可刷新结果
- 非法输入会显示错误并保留旧结果

- [ ] **Step 5: 提交收尾**

```bash
git add docs/ui/stage1-workbench.md docs/superpowers/specs/2026-03-22-stage1-ui-workbench-design.md
git commit -m "docs: add stage1 ui workbench usage notes"
```

## 实施注意事项

- 使用 `@superpowers/test-driven-development` 执行每个实现任务，先写失败测试再补最小实现
- 使用 `@superpowers/verification-before-completion` 做最终验证，不能跳过实际命令
- 不要把 `NiceGUI` 依赖带入 `core/`、`modules/`、`assemblies/` 或 `schemas/`
- `app.py` 中若出现大量字符串拼装，优先回收到 `viewmodels.py`
- 表单状态尽量保持为可序列化的基础类型，避免把 Pydantic 对象直接塞进控件状态
- 首版不做自动联动重算，避免 UI 状态复杂化
