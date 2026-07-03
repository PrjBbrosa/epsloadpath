# 三栏联动工作台 UI 重构 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
> 配套设计见 `docs/superpowers/specs/2026-07-03-three-column-workbench-design.md`（下称 spec，节号引用其 §）。
> **本 plan 取代 `2026-07-03-coupling-body-remediation` 的 Phase D**：remediation 的 A/B/C 必须先完成（物理 bug/轴承/调度器），Phase D1–D5 作废，其修复目标（FIX/FLT 派生、轴承 Pin 接线、建模决策迁出 UI）并入本 plan（Task 4/6/7）。
> **执行纪律：每个 Task 独立 commit；Task 内 TDD 先红后绿；纯逻辑层（Task 1–6）全程 pytest 绿，不破坏现有 UI（新增并存，Task 8 切换，Task 9 删旧）。**

**Goal:** 把纵向单列 + 双层弹窗的工作台重构为三栏联动（左输入 / 中拓扑 / 右详情），单一选中态、双向联动高亮、去双击、删像素定位。

**Architecture:** 纯逻辑层（单选中 reducer、表单-拓扑映射、关键量规格、统一详情/摘要模型、extras schema）先以新增函数/文件落地并单测；拓扑渲染层加 selected/linked 高亮参数；最后 app.py 一次性切换到三栏布局与新状态结构，删死代码。真相源单一：全走 `dual_result`。

**Tech Stack:** Python 3.12, pydantic v2, NiceGUI, pytest, Playwright（冒烟）。

## Global Constraints

- 语言：所有注释/docstring/报告用中文，参数名/变量名用英文，参数名带单位后缀 `_mm/_N/_Nm/_deg/_rpm`。
- `core/` 不依赖 UI；`ui/` 不含计算逻辑（映射表、关键量规格属展示配置，非物理计算，允许在 ui/）。
- 真相源单一：拓扑/右栏详情/摘要/watch 全部由 `dual_result` 派生（spec §9）。
- 交互：单一选中态 `selected_block_id`；无双击；删 `POPUP_ANCHORS` 像素定位（spec §3）。
- 沿用 `docs/reports/_agent-memory.md` 教训：background close 排除 `[data-block]`/`.topology-popup`；watch 去重用完整语义路径；坐标/几何改动先落测试。
- 环境预检（每个执行 agent 先运行；不提交 `.venv/`）：

```bash
export TEST_PY=.venv/bin/python
if [ ! -x "$TEST_PY" ]; then python3.12 -m venv .venv; fi
"$TEST_PY" -m pip install -e . pytest
```

- 测试命令一律 `PYTHONPATH=src "$TEST_PY" -m pytest ...`。
- git 只限 `EPSloadPath/` 路径内；`git add`/`commit` 显式列文件；commit message 英文 `<type>: <desc>`，每 Task 一个 commit。

## File Structure（spec §7）

- **建** `src/epsloadpath/ui/block_form_map.py` — 表单组↔拓扑块双向映射（纯数据 + 查询）。
- **建** `src/epsloadpath/ui/detail_metrics.py` — 每块关键量规格与取值。
- **改** `src/epsloadpath/ui/topology_interaction.py` — 单选中 reducer、统一详情模型、摘要模型、反力节点分类。
- **改** `src/epsloadpath/ui/topology.py` — selected/linked 渲染、删 JS 定时器。
- **改** `src/epsloadpath/schemas/dual_pinion.py`、`src/epsloadpath/ui/presets.py` — `DualPinionExtras`。
- **改** `src/epsloadpath/ui/app.py` — 三栏布局、状态切换、联动接线。

---

## Task 1: 单一选中态 reducer + SELECTABLE_BLOCKS

**Files:**
- Modify: `src/epsloadpath/ui/topology_interaction.py`
- Test: `tests/ui/test_topology_interaction.py`（追加）

**Interfaces:**
- Produces: `TopologySelectionState.selected_block_id: str | None`（新增字段，与现有 popup/drawer 并存）；`SELECTABLE_BLOCKS: frozenset[str]`；`reduce_selection(state, *, block_id, click_type) -> TopologySelectionState`（单选中语义）。
- Consumes: 无（纯逻辑）。

- [ ] **Step 1: 写失败测试**

```python
# tests/ui/test_topology_interaction.py 追加
from epsloadpath.ui.topology_interaction import (
    TopologySelectionState, SELECTABLE_BLOCKS, reduce_selection)


def test_selectable_blocks_cover_compute_and_reaction_nodes():
    for bid in ["worm_mesh", "worm_shaft", "wheel_shaft", "rack",
                "input_pinion_mesh", "assist_pinion_mesh", "input_pinion_shaft",
                "driver_input", "motor",
                "brg_worm_L", "brg_worm_R", "brg_wheel_L", "brg_wheel_R",
                "input_brg_upper", "input_brg_lower"]:
        assert bid in SELECTABLE_BLOCKS
    # 纯示意节点不可选
    for bid in ["left_tie_rod", "right_tie_rod", "rack_preload_left", "rack_preload_right"]:
        assert bid not in SELECTABLE_BLOCKS


def test_reduce_selection_click_selects_and_toggles():
    s0 = TopologySelectionState()
    s1 = reduce_selection(s0, block_id="worm_mesh", click_type="click")
    assert s1.selected_block_id == "worm_mesh"
    # 同块再点取消
    s2 = reduce_selection(s1, block_id="worm_mesh", click_type="click")
    assert s2.selected_block_id is None
    # 换块切换
    s3 = reduce_selection(s1, block_id="rack", click_type="click")
    assert s3.selected_block_id == "rack"


def test_reduce_selection_background_clears():
    s1 = TopologySelectionState(selected_block_id="rack")
    assert reduce_selection(s1, block_id="", click_type="background").selected_block_id is None


def test_reduce_selection_ignores_non_selectable_and_dblclick():
    s0 = TopologySelectionState()
    assert reduce_selection(s0, block_id="left_tie_rod", click_type="click").selected_block_id is None
    # 双击不再有特殊语义，按 click 之外一律忽略
    assert reduce_selection(s0, block_id="worm_mesh", click_type="dblclick").selected_block_id is None
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/test_topology_interaction.py -k "selectable or reduce_selection" -v`
Expected: FAIL（`SELECTABLE_BLOCKS`/`reduce_selection` 未定义）

- [ ] **Step 3: 实现**

`topology_interaction.py`：`TopologySelectionState` 加字段（保留旧字段，Task 9 删）：

```python
@dataclass(slots=True)
class TopologySelectionState:
    """拓扑当前选中状态。"""

    popup_block_id: str | None = None
    drawer_block_id: str | None = None
    selected_block_id: str | None = None  # 三栏单选中态（Task 9 移除旧两字段）
```

在文件的 block 集合定义附近新增：

```python
_COMPUTE_BLOCKS = frozenset({
    "driver_input", "motor", "worm_mesh", "worm_shaft", "wheel_shaft",
    "input_pinion_mesh", "input_pinion_shaft", "assist_pinion_mesh", "rack",
})
_REACTION_NODES = frozenset({
    "brg_worm_L", "brg_worm_R", "brg_wheel_L", "brg_wheel_R",
    "input_brg_upper", "input_brg_lower",
})
SELECTABLE_BLOCKS = _COMPUTE_BLOCKS | _REACTION_NODES


def reduce_selection(
    state: TopologySelectionState, *, block_id: str, click_type: str
) -> TopologySelectionState:
    """三栏单一选中态归约：click 选中/取消，background 清空，其余忽略。"""
    if click_type == "background":
        return TopologySelectionState()
    if click_type == "click" and block_id in SELECTABLE_BLOCKS:
        if state.selected_block_id == block_id:
            return TopologySelectionState()
        return TopologySelectionState(selected_block_id=block_id)
    return state
```

- [ ] **Step 4: 运行确认通过 + 全量回归**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/ tests/ -v`
Expected: PASS（旧字段仍在，现有测试不破坏）

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/ui/topology_interaction.py tests/ui/test_topology_interaction.py
git commit -m "feat: add single-selection reducer and selectable block set"
```

---

## Task 2: 表单组 ↔ 拓扑块映射

**Files:**
- Create: `src/epsloadpath/ui/block_form_map.py`
- Test: `tests/ui/test_block_form_map.py`

**Interfaces:**
- Produces: `FORM_GROUP_TO_BLOCKS: dict[str, tuple[str, ...]]`；`blocks_for_form_group(group_key) -> tuple[str, ...]`；`form_group_for_block(block_id) -> str | None`。

- [ ] **Step 1: 写失败测试**

```python
# tests/ui/test_block_form_map.py
from epsloadpath.ui.block_form_map import (
    blocks_for_form_group, form_group_for_block, FORM_GROUP_TO_BLOCKS)


def test_worm_mesh_group_maps_to_mesh_and_motor():
    assert set(blocks_for_form_group("worm_mesh")) == {"worm_mesh", "motor"}


def test_helical_group_drives_both_pinions():
    assert set(blocks_for_form_group("helical_mesh")) == {"input_pinion_mesh", "assist_pinion_mesh"}


def test_support_groups_include_bearings():
    assert set(blocks_for_form_group("worm_support")) == {"worm_shaft", "brg_worm_L", "brg_worm_R"}
    assert set(blocks_for_form_group("wheel_support")) == {"wheel_shaft", "brg_wheel_L", "brg_wheel_R"}


def test_reverse_lookup_is_transpose():
    assert form_group_for_block("worm_mesh") == "worm_mesh"
    assert form_group_for_block("brg_wheel_R") == "wheel_support"
    assert form_group_for_block("rack") == "dual_extras.rack"
    assert form_group_for_block("input_pinion_mesh") == "helical_mesh"
    # 未知块返回 None
    assert form_group_for_block("left_tie_rod") is None


def test_unknown_group_returns_empty():
    assert blocks_for_form_group("nope") == ()
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/test_block_form_map.py -v`
Expected: FAIL（模块不存在）

- [ ] **Step 3: 实现**

```python
# src/epsloadpath/ui/block_form_map.py
"""表单组 ↔ 拓扑块双向映射（spec §5）。

用于三栏双向联动高亮：点表单组高亮对应拓扑块；点拓扑块反查所属表单组。
纯展示配置，不含物理计算。
"""

FORM_GROUP_TO_BLOCKS: dict[str, tuple[str, ...]] = {
    "worm_mesh": ("worm_mesh", "motor"),
    "helical_mesh": ("input_pinion_mesh", "assist_pinion_mesh"),
    "worm_support": ("worm_shaft", "brg_worm_L", "brg_worm_R"),
    "wheel_support": ("wheel_shaft", "brg_wheel_L", "brg_wheel_R"),
    "dual_extras.input_pinion_support": ("input_pinion_shaft", "input_brg_upper", "input_brg_lower"),
    "dual_extras.rack": ("rack",),
    "dual_extras.driver_input_torque_Nm": ("driver_input",),
}

_BLOCK_TO_FORM_GROUP: dict[str, str] = {
    block_id: group
    for group, blocks in FORM_GROUP_TO_BLOCKS.items()
    for block_id in blocks
}


def blocks_for_form_group(group_key: str) -> tuple[str, ...]:
    """表单组 → 拓扑块集合（左→中高亮）。未知组返回空。"""
    return FORM_GROUP_TO_BLOCKS.get(group_key, ())


def form_group_for_block(block_id: str) -> str | None:
    """拓扑块 → 所属表单组（中→左高亮）。未知块返回 None。"""
    return _BLOCK_TO_FORM_GROUP.get(block_id)
```

- [ ] **Step 4: 运行确认通过**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/test_block_form_map.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/ui/block_form_map.py tests/ui/test_block_form_map.py
git commit -m "feat: add bidirectional form-group to topology-block map"
```

---

## Task 3: 关键量规格与取值

**Files:**
- Create: `src/epsloadpath/ui/detail_metrics.py`
- Test: `tests/ui/test_detail_metrics.py`

**Interfaces:**
- Consumes: `BlockResult`（`epsloadpath.core.block`）、`dual_result` 各 block outputs。
- Produces: `KeyMetricSpec(label, unit, getter, watch_port=None, watch_sub=None)`（`getter: Callable[[dict], float]`；`watch_port=None` 表示该量不可 Pin，如合力）；`MetricValue(label, value, unit, watch_port, watch_sub)`；`BLOCK_KEY_METRICS: dict[str, list[KeyMetricSpec]]`；`key_metrics_for_block(block_id, outputs) -> list[MetricValue]`。
- 设计要点：`getter` 取显示值（可为 hypot 合力），`watch_port/watch_sub` 指向可被 `extract_watch_value` 精确解析的 output（标量量 watch_port=output key、watch_sub=None；分量量 watch_port=容器 key、watch_sub=字段名；合力量 watch_port=None 不可 Pin）。

- [ ] **Step 1: 写失败测试**

```python
# tests/ui/test_detail_metrics.py
import pytest
from epsloadpath.ui.detail_metrics import key_metrics_for_block, BLOCK_KEY_METRICS


def test_rack_metrics_are_pinnable_scalars():
    outputs = {"net_travel_force_N": 4000.0, "tie_rod_left_N": 2000.0, "tie_rod_right_N": 2000.0}
    metrics = key_metrics_for_block("rack", outputs)
    assert metrics[0].label == "F_net"
    assert metrics[0].value == 4000.0
    assert metrics[0].unit == "N"
    assert metrics[0].watch_port == "net_travel_force_N"  # 标量量可 Pin
    assert metrics[0].watch_sub is None
    assert [m.label for m in metrics] == ["F_net", "tie_L", "tie_R"]


def test_pinion_component_metric_has_watch_sub():
    class L:
        def __init__(self, x, z):
            self.force_x_N, self.force_z_N = x, z
    outputs = {"rack_force_N": 360.0, "shaft_load": L(-145.0, 186.0)}
    metrics = key_metrics_for_block("input_pinion_mesh", outputs)
    fa = next(m for m in metrics if m.label == "Fa")
    assert fa.value == pytest.approx(-145.0)
    assert fa.watch_port == "shaft_load" and fa.watch_sub == "force_x_N"  # 分量量带 sub_field


def test_shaft_reaction_magnitude_not_pinnable():
    class R:
        def __init__(self, x, y, z):
            self.force_x_N, self.force_y_N, self.force_z_N = x, y, z
    outputs = {"left_reaction": R(0.0, 300.0, 400.0), "right_reaction": R(0.0, 0.0, 0.0)}
    metrics = key_metrics_for_block("worm_shaft", outputs)
    assert metrics[0].label == "R_L"
    assert metrics[0].value == pytest.approx(500.0)  # hypot 合力
    assert metrics[0].watch_port is None  # 合力非单一 output，不可 Pin


def test_every_compute_block_has_metrics():
    for bid in ["driver_input", "motor", "worm_mesh", "worm_shaft", "wheel_shaft",
                "input_pinion_mesh", "assist_pinion_mesh", "input_pinion_shaft", "rack"]:
        assert bid in BLOCK_KEY_METRICS and BLOCK_KEY_METRICS[bid]
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/test_detail_metrics.py -v`
Expected: FAIL

- [ ] **Step 3: 实现**

```python
# src/epsloadpath/ui/detail_metrics.py
"""每个计算块的右栏关键量规格与取值（spec §4.3）。

纯展示配置：从 block outputs 提取用于右栏顶部「关键量」区的少量核心指标。
反力节点（brg_*）不在此表，其关键量由 build_dual_detail_model 单独处理。

watch_port/watch_sub 指向可被 extract_watch_value 精确解析的 output：
  标量量 → watch_port=output key, watch_sub=None（可 Pin）
  分量量 → watch_port=容器 key, watch_sub=字段名（可 Pin）
  合力量 → watch_port=None（非单一 output，不可 Pin）
"""
import math
from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True)
class KeyMetricSpec:
    """单个关键量规格。"""

    label: str
    unit: str
    getter: Callable[[dict[str, Any]], float]
    watch_port: str | None = None
    watch_sub: str | None = None


@dataclass(frozen=True)
class MetricValue:
    """关键量取值结果。"""

    label: str
    value: float
    unit: str
    watch_port: str | None
    watch_sub: str | None


def _reaction_magnitude(reaction: Any) -> float:
    """支承反力合力（三分量模）。"""
    return math.sqrt(
        reaction.force_x_N ** 2 + reaction.force_y_N ** 2 + reaction.force_z_N ** 2
    )


def _motor_metrics() -> list[KeyMetricSpec]:
    return [
        KeyMetricSpec("T_out", "Nm", lambda o: o["output_torque_Nm"], "output_torque_Nm"),
        KeyMetricSpec("n_out", "rpm", lambda o: o["output_speed_rpm"], "output_speed_rpm"),
    ]


def _pinion_metrics() -> list[KeyMetricSpec]:
    return [
        KeyMetricSpec("F_rack", "N", lambda o: o["rack_force_N"], "rack_force_N"),
        KeyMetricSpec("Fa", "N", lambda o: o["shaft_load"].force_x_N, "shaft_load", "force_x_N"),
        KeyMetricSpec("Fr", "N", lambda o: o["shaft_load"].force_z_N, "shaft_load", "force_z_N"),
    ]


def _shaft_metrics() -> list[KeyMetricSpec]:
    # 合力量：watch_port=None，不可 Pin（分量 Pin 请点对应轴承节点）
    return [
        KeyMetricSpec("R_L", "N", lambda o: _reaction_magnitude(o["left_reaction"])),
        KeyMetricSpec("R_R", "N", lambda o: _reaction_magnitude(o["right_reaction"])),
    ]


BLOCK_KEY_METRICS: dict[str, list[KeyMetricSpec]] = {
    "driver_input": _motor_metrics(),
    "motor": _motor_metrics(),
    "worm_mesh": [
        KeyMetricSpec("T_out", "Nm", lambda o: o["output_torque_Nm"], "output_torque_Nm"),
        KeyMetricSpec("Fa", "N", lambda o: o["worm_shaft_load"].force_x_N, "worm_shaft_load", "force_x_N"),
    ],
    "input_pinion_mesh": _pinion_metrics(),
    "assist_pinion_mesh": _pinion_metrics(),
    "worm_shaft": _shaft_metrics(),
    "wheel_shaft": _shaft_metrics(),
    "input_pinion_shaft": _shaft_metrics(),
    "rack": [
        KeyMetricSpec("F_net", "N", lambda o: o["net_travel_force_N"], "net_travel_force_N"),
        KeyMetricSpec("tie_L", "N", lambda o: o["tie_rod_left_N"], "tie_rod_left_N"),
        KeyMetricSpec("tie_R", "N", lambda o: o["tie_rod_right_N"], "tie_rod_right_N"),
    ],
}


def key_metrics_for_block(block_id: str, outputs: dict[str, Any]) -> list[MetricValue]:
    """返回 MetricValue 列表；未知块返回空。"""
    return [
        MetricValue(s.label, s.getter(outputs), s.unit, s.watch_port, s.watch_sub)
        for s in BLOCK_KEY_METRICS.get(block_id, [])
    ]
```

- [ ] **Step 4: 运行确认通过**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/test_detail_metrics.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/ui/detail_metrics.py tests/ui/test_detail_metrics.py
git commit -m "feat: add per-block key metric specs for detail panel"
```

---

## Task 4: 统一详情模型（合并 popup+drawer，含 FIX/FLT 与 Pin 接线）

**Files:**
- Modify: `src/epsloadpath/schemas/inputs.py`（`SupportArrangement.locating_is_left`，remediation D1 前置）
- Modify: `src/epsloadpath/ui/topology_interaction.py`（`DetailModel` + `build_dual_detail_model`）
- Test: `tests/ui/test_topology_interaction.py`（追加）

**Interfaces:**
- Consumes: `key_metrics_for_block`（Task 3）、`build_dual_drawer_model`（现有）、`BEARING_WATCH_MAP`（现有）、`build_dual_pinion_block_results`（现有）、`WatchItem`、`extract_watch_value`。
- Produces: `DetailModel(block_id, title, is_reaction_node, key_metrics: list[PopupField], content: DrawerContent | None, output_rows: list[DrawerOutputRow], source_note: str | None)`；`build_dual_detail_model(block_id, input_data, result) -> DetailModel | None`。

- [ ] **Step 1: 写失败测试**

```python
# tests/ui/test_topology_interaction.py 追加
import math
from epsloadpath.assemblies.sweep import extract_watch_value
from epsloadpath.schemas.inputs import SupportArrangement


def test_arrangement_locating_side():
    assert SupportArrangement.LOCATING_FLOATING_LR.locating_is_left is True
    assert SupportArrangement.LOCATING_FLOATING_RL.locating_is_left is False


def test_detail_model_compute_block_has_metrics_and_content(minimal_dual_pinion_input):
    from epsloadpath.ui.topology_interaction import build_dual_detail_model, build_dual_pinion_result
    result = build_dual_pinion_result(minimal_dual_pinion_input)
    model = build_dual_detail_model("rack", minimal_dual_pinion_input, result)
    assert model.is_reaction_node is False
    assert model.content is not None
    assert model.key_metrics[0].label == "F_net"


def test_detail_model_reaction_node_simplified_and_pinnable(minimal_dual_pinion_input):
    from epsloadpath.ui.topology_interaction import (
        build_dual_detail_model, build_dual_pinion_result,
        build_dual_pinion_block_results)
    inp = minimal_dual_pinion_input.model_copy(deep=True)
    inp.worm_support.arrangement = SupportArrangement.LOCATING_FLOATING_RL
    result = build_dual_pinion_result(inp)
    model = build_dual_detail_model("brg_worm_L", inp, result)
    assert model.is_reaction_node is True
    assert model.content is None
    assert "FLT" in model.title  # RL 布置下左轴承为浮动
    # 三个分量可 Pin 且能解析
    results = build_dual_pinion_block_results(inp, result)
    for field in model.key_metrics:
        assert not math.isnan(extract_watch_value(results, field.watch_item))


def test_bearing_fix_flags_follow_arrangement(minimal_dual_pinion_input):
    from epsloadpath.ui.topology_interaction import build_bearing_fix_flags
    inp = minimal_dual_pinion_input.model_copy(deep=True)
    inp.worm_support.arrangement = SupportArrangement.LOCATING_FLOATING_RL
    flags = build_bearing_fix_flags(inp)
    assert flags["brg_worm_L"] is False  # RL: 左浮动
    assert flags["brg_worm_R"] is True   # RL: 右定位
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/test_topology_interaction.py -k "detail_model or locating" -v`
Expected: FAIL

- [ ] **Step 3: 实现 SupportArrangement 属性**

`schemas/inputs.py` `SupportArrangement` 加：

```python
    @property
    def locating_is_left(self) -> bool:
        """定位（固定）端是否在左轴承。"""
        return self is SupportArrangement.LOCATING_FLOATING_LR
```

- [ ] **Step 4: 实现 DetailModel + build_dual_detail_model**

`topology_interaction.py` 文件顶部 import 追加 `from epsloadpath.ui.detail_metrics import key_metrics_for_block`。然后追加以下代码（反力节点归属映射 block_id → 所属 support 属性名 + 是否左端）：

```python
@dataclass(slots=True)
class DetailModel:
    """右栏详情视图模型（合并原 popup 关键量 + drawer 四段）。"""

    block_id: str
    title: str
    is_reaction_node: bool
    key_metrics: list[PopupField] = field(default_factory=list)
    content: DrawerContent | None = None
    output_rows: list[DrawerOutputRow] = field(default_factory=list)
    source_note: str | None = None


# 反力节点 → (所属 support 在 DualPinionInput 上的属性名, 是否左端)
_REACTION_NODE_SUPPORT = {
    "brg_worm_L": ("worm_support", True),
    "brg_worm_R": ("worm_support", False),
    "brg_wheel_L": ("wheel_support", True),
    "brg_wheel_R": ("wheel_support", False),
    "input_brg_upper": ("input_pinion_support", True),
    "input_brg_lower": ("input_pinion_support", False),
}


def build_dual_detail_model(
    block_id: str,
    input_data: DualPinionInput,
    result: DualPinionResult | dict[str, BlockResult],
) -> DetailModel | None:
    """构建右栏详情模型。计算块=关键量+四段；反力节点=简化详情。"""
    if block_id not in SELECTABLE_BLOCKS:
        return None
    block_results = build_dual_pinion_block_results(input_data, result)

    if block_id in _REACTION_NODE_SUPPORT:
        return _build_reaction_detail(block_id, input_data, block_results)

    outputs = block_results[block_id].outputs
    metrics = [
        PopupField(
            label=m.label,
            raw_value=m.value,
            unit=m.unit,
            watch_item=(
                WatchItem(block_id, m.watch_port, m.watch_sub, f"{block_id}.{m.label}")
                if m.watch_port is not None else None
            ),
        )
        for m in key_metrics_for_block(block_id, outputs)
    ]
    drawer = build_dual_drawer_model(block_id, input_data, result)
    return DetailModel(
        block_id=block_id,
        title=BLOCK_TITLES.get(block_id, block_id),
        is_reaction_node=False,
        key_metrics=metrics,
        content=drawer.content if drawer is not None else None,
        output_rows=drawer.output_rows if drawer is not None else [],
    )


def build_bearing_fix_flags(input_data: DualPinionInput) -> dict[str, bool]:
    """按支承布置给拓扑轴承节点派生 FIX(True)/FLT(False) 标志（remediation D1）。"""
    return {
        node: getattr(input_data, support_attr).arrangement.locating_is_left == is_left
        for node, (support_attr, is_left) in _REACTION_NODE_SUPPORT.items()
    }


def _build_reaction_detail(
    block_id: str,
    input_data: DualPinionInput,
    block_results: dict[str, BlockResult],
) -> DetailModel:
    """反力节点简化详情：Fx/Fy/Fz + FIX/FLT + 来源，无 trace/输入段。"""
    shaft_block_id, reaction_port = BEARING_WATCH_MAP[block_id]
    reaction = block_results[shaft_block_id].outputs[reaction_port]
    support_attr, is_left = _REACTION_NODE_SUPPORT[block_id]
    arrangement = getattr(input_data, support_attr).arrangement
    is_fixed = arrangement.locating_is_left == is_left
    tag = "FIX" if is_fixed else "FLT"
    metrics = [
        PopupField(
            label=f"F{axis}",
            raw_value=getattr(reaction, f"force_{axis}_N"),
            unit="N",
            watch_item=WatchItem(shaft_block_id, reaction_port, f"force_{axis}_N", f"{block_id}.F{axis}"),
        )
        for axis in ("x", "y", "z")
    ]
    return DetailModel(
        block_id=block_id,
        title=f"{reaction.name} · {tag}",
        is_reaction_node=True,
        key_metrics=metrics,
        content=None,
        source_note=f"反力来自 {shaft_block_id} 支承求解（{'定位端' if is_fixed else '浮动端'}）",
    )
```

- [ ] **Step 5: 运行确认通过 + 全量回归**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/ tests/ -v`
Expected: PASS

- [ ] **Step 6: 提交**

```bash
git add src/epsloadpath/schemas/inputs.py src/epsloadpath/ui/topology_interaction.py tests/ui/test_topology_interaction.py
git commit -m "feat: add unified detail model merging metrics, drawer and reaction nodes"
```

---

## Task 5: 摘要模型

**Files:**
- Modify: `src/epsloadpath/ui/topology_interaction.py`
- Test: `tests/ui/test_topology_interaction.py`（追加）

**Interfaces:**
- Consumes: `key_metrics_for_block`、`build_dual_pinion_block_results`、`_COMPUTE_BLOCKS`、`BLOCK_TITLES`。
- Produces: `SummaryEntry(block_id, title, headline_label, headline_value, headline_unit, has_warning: bool)`；`build_summary_model(input_data, result) -> list[SummaryEntry]`（每计算块一条，顺序稳定）。

- [ ] **Step 1: 写失败测试**

```python
# tests/ui/test_topology_interaction.py 追加
def test_summary_model_one_entry_per_compute_block(minimal_dual_pinion_input):
    from epsloadpath.ui.topology_interaction import build_summary_model, build_dual_pinion_result
    result = build_dual_pinion_result(minimal_dual_pinion_input)
    entries = build_summary_model(minimal_dual_pinion_input, result)
    ids = [e.block_id for e in entries]
    assert "rack" in ids and "worm_mesh" in ids
    assert len(ids) == len(set(ids))  # 无重复
    rack_entry = next(e for e in entries if e.block_id == "rack")
    assert rack_entry.headline_label == "F_net"
    assert rack_entry.headline_unit == "N"
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/test_topology_interaction.py::test_summary_model_one_entry_per_compute_block -v`
Expected: FAIL

- [ ] **Step 3: 实现**

`topology_interaction.py` 追加：

```python
@dataclass(slots=True)
class SummaryEntry:
    """右栏摘要态的单块概览卡。"""

    block_id: str
    title: str
    headline_label: str
    headline_value: float
    headline_unit: str
    has_warning: bool = False


# 摘要卡顺序（沿载荷路径）
_SUMMARY_ORDER = (
    "driver_input", "input_pinion_mesh", "input_pinion_shaft",
    "motor", "worm_mesh", "worm_shaft", "wheel_shaft",
    "assist_pinion_mesh", "rack",
)


def build_summary_model(
    input_data: DualPinionInput,
    result: DualPinionResult | dict[str, BlockResult],
) -> list[SummaryEntry]:
    """每个计算块一张概览卡，取其头号关键量。"""
    block_results = build_dual_pinion_block_results(input_data, result)
    entries: list[SummaryEntry] = []
    for block_id in _SUMMARY_ORDER:
        outputs = block_results[block_id].outputs
        metrics = key_metrics_for_block(block_id, outputs)
        if not metrics:
            continue
        headline = metrics[0]  # MetricValue
        checks = outputs.get("checks")
        has_warning = bool(checks.get("warnings")) if isinstance(checks, dict) else False
        entries.append(SummaryEntry(
            block_id=block_id, title=BLOCK_TITLES.get(block_id, block_id),
            headline_label=headline.label, headline_value=headline.value,
            headline_unit=headline.unit, has_warning=has_warning))
    return entries
```

- [ ] **Step 4: 运行确认通过**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/test_topology_interaction.py::test_summary_model_one_entry_per_compute_block -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/ui/topology_interaction.py tests/ui/test_topology_interaction.py
git commit -m "feat: add summary model for detail panel idle state"
```

---

## Task 6: DualPinionExtras + 纯映射（remediation D4 并入）

**Files:**
- Modify: `src/epsloadpath/schemas/dual_pinion.py`（`DualPinionExtras`）
- Modify: `src/epsloadpath/ui/presets.py`（默认 extras 工厂）
- Modify: `src/epsloadpath/ui/topology_interaction.py`（`build_dual_pinion_input`）
- Test: `tests/ui/test_app_logic.py`（追加）

**Interfaces:**
- Produces: `DualPinionExtras(driver_input_torque_Nm, input_pinion_rack_u_mm, assist_pinion_rack_u_mm, input_pinion_support, rack)`；`build_default_dual_pinion_extras() -> DualPinionExtras`；`build_dual_pinion_input(stage1: Stage1Input, extras: DualPinionExtras) -> DualPinionInput`（纯字段搬运，无计算，0.5 系数消失）。

- [ ] **Step 1: 写失败测试**

```python
# tests/ui/test_app_logic.py 追加
def test_dual_input_is_pure_mapping():
    from epsloadpath.ui.presets import build_default_stage1_input, build_default_dual_pinion_extras
    from epsloadpath.ui.topology_interaction import build_dual_pinion_input
    stage1 = build_default_stage1_input()
    extras = build_default_dual_pinion_extras()
    dual = build_dual_pinion_input(stage1, extras)
    assert dual.driver_input_torque_Nm == extras.driver_input_torque_Nm
    assert dual.motor_torque_Nm == stage1.worm_mesh.torque_input_Nm
    assert dual.input_pinion.rack_mesh_position_u_mm == extras.input_pinion_rack_u_mm
    assert dual.assist_pinion.rack_mesh_position_u_mm == extras.assist_pinion_rack_u_mm
    assert dual.rack == extras.rack
    assert dual.worm_support == stage1.worm_support
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/test_app_logic.py::test_dual_input_is_pure_mapping -v`
Expected: FAIL

- [ ] **Step 3: schema**

`schemas/dual_pinion.py` 追加（文件头已 import `RackConfig`、`TwoBearingSupportConfig`）：

```python
class DualPinionExtras(BaseModel):
    """双小齿轮拓扑的补充输入（Stage1 表单之外的参数）。

    默认值见 ui/presets.build_default_dual_pinion_extras，为演示假设，
    需按实际车型标定。
    """

    driver_input_torque_Nm: float
    input_pinion_rack_u_mm: float
    assist_pinion_rack_u_mm: float
    input_pinion_support: TwoBearingSupportConfig
    rack: RackConfig
```

- [ ] **Step 4: presets 工厂**

`ui/presets.py` 追加（import 块加 `DualPinionExtras`、`RackConfig`）：

```python
def build_default_dual_pinion_extras() -> DualPinionExtras:
    """双小齿轮拓扑默认补充参数（演示假设，需按实际车型标定）。"""
    return DualPinionExtras(
        driver_input_torque_Nm=5.0,
        input_pinion_rack_u_mm=50.0,
        assist_pinion_rack_u_mm=250.0,
        input_pinion_support=TwoBearingSupportConfig(
            left_bearing=BearingSpec(name="input_left", position_x_mm=0.0),
            right_bearing=BearingSpec(name="input_right", position_x_mm=100.0),
            arrangement=SupportArrangement.LOCATING_FLOATING_LR,
        ),
        rack=RackConfig(
            support_1_position_u_mm=0.0,
            support_2_position_u_mm=300.0,
            tie_rod_split=0.5,
        ),
    )
```

> 注：`RackConfig` 若 remediation Task D5 已删 `tie_rod_left/right_position_u_mm` 则不填；若本 plan 先于该清理执行，则该两字段有默认值 0.0，可不填。

- [ ] **Step 5: 纯映射函数**

`ui/topology_interaction.py` 追加（import `DualPinionExtras`、`Stage1Input`）：

```python
def build_dual_pinion_input(stage1: Stage1Input, extras: DualPinionExtras) -> DualPinionInput:
    """把 Stage1 表单输入与补充参数组装为 DualPinionInput（纯字段搬运，无计算）。"""
    input_pinion = stage1.helical_mesh.model_copy(
        update={"torque_input_Nm": 0.0, "rack_mesh_position_u_mm": extras.input_pinion_rack_u_mm})
    assist_pinion = stage1.helical_mesh.model_copy(
        update={"torque_input_Nm": 0.0, "rack_mesh_position_u_mm": extras.assist_pinion_rack_u_mm})
    return DualPinionInput(
        driver_input_torque_Nm=extras.driver_input_torque_Nm,
        input_pinion=input_pinion,
        input_pinion_support=extras.input_pinion_support,
        motor_torque_Nm=stage1.worm_mesh.torque_input_Nm,
        motor_speed_rpm=0.0,
        worm_mesh=stage1.worm_mesh,
        worm_support=stage1.worm_support,
        assist_pinion=assist_pinion,
        wheel_support=stage1.wheel_support,
        rack=extras.rack,
    )
```

- [ ] **Step 6: 运行确认通过**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/test_app_logic.py::test_dual_input_is_pure_mapping tests/ -v`
Expected: PASS

- [ ] **Step 7: 提交**

```bash
git add src/epsloadpath/schemas/dual_pinion.py src/epsloadpath/ui/presets.py src/epsloadpath/ui/topology_interaction.py tests/ui/test_app_logic.py
git commit -m "feat: add DualPinionExtras and pure stage1-to-dual mapping"
```

---

## Task 7: 拓扑渲染 selected/linked 高亮 + 去双击

**Files:**
- Modify: `src/epsloadpath/ui/topology.py`
- Test: `tests/ui/test_topology.py`（追加）

**Interfaces:**
- Produces: `render_topology_html(block_values, *, selected_block_id=None, linked_block_ids=(), bearing_fix_flags=None) -> str`（新增关键字参数，默认向后兼容）；`data-selected="1"` / `data-linked="1"` 注入;`get_topology_bind_js` 删 300ms 定时器与 dblclick，单击直接 emit。

- [ ] **Step 1: 写失败测试**

```python
# tests/ui/test_topology.py 追加
def test_selected_and_linked_attributes_injected():
    from epsloadpath.ui.topology import render_topology_html
    html = render_topology_html({}, selected_block_id="rack", linked_block_ids=("worm_mesh", "motor"))
    assert 'data-selected="1"' in html
    assert html.count('data-linked="1"') >= 2
    # 未选中时无高亮属性
    plain = render_topology_html({})
    assert 'data-selected="1"' not in plain
    assert 'data-linked="1"' not in plain


def test_bind_js_has_no_dblclick_timer():
    from epsloadpath.ui.topology import get_topology_bind_js
    js = get_topology_bind_js(1)
    assert "dblclick" not in js
    assert "setTimeout" not in js
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/test_topology.py -k "selected_and_linked or dblclick" -v`
Expected: FAIL

- [ ] **Step 3: 实现渲染参数**

`topology.py` `render_topology_html` 签名改为：

```python
def render_topology_html(
    block_values: dict[str, dict[str, Any]],
    *,
    selected_block_id: str | None = None,
    linked_block_ids: tuple[str, ...] = (),
    bearing_fix_flags: dict[str, bool] | None = None,
) -> str:
```

三个 `_render_card`/`_render_mesh`/`_render_bearing` 在拼 `data-block` 属性时，同处追加高亮属性。最直接的做法：在这三个函数签名加 `selected: bool = False, linked: bool = False`，属性列表里：

```python
    if selected:
        attrs.append('data-selected="1"')
    if linked:
        attrs.append('data-linked="1"')
```

`render_topology_html` 调用各 `_render_*` 时传 `selected=(block_id == selected_block_id)`、`linked=(block_id in linked_block_ids)`。`bearing_fix_flags` 用于 `_render_bearing` 的 `fix=`（remediation D1 的拓扑侧，键 `brg_worm_L` 等；`None` 时用现有默认）。顶部 CSS（`APP_CSS` 或拓扑内联样式）加：

```css
[data-selected="1"] { outline: 2px solid #cc0000; outline-offset: 1px; }
[data-linked="1"] { background: #faf3f0 !important; }
```

- [ ] **Step 4: 实现去双击 JS**

`get_topology_bind_js` 的 `blocks.forEach` 内块替换为（删定时器/dblclick）：

```javascript
  var blocks = container.querySelectorAll('[data-block]');
  blocks.forEach(function(el) {{
    if (el._topoBound) return;
    el._topoBound = true;
    el.style.cursor = 'pointer';
    el.addEventListener('click', function(e) {{
      e.stopPropagation();
      emitBlockEvent({{blockId: el.getAttribute('data-block'), clickType: 'click'}});
    }});
  }});
```

- [ ] **Step 5: 运行确认通过 + 全量回归**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/test_topology.py tests/ -v`
Expected: PASS（`render_topology_html` 新参数有默认值，现有调用不受影响）

- [ ] **Step 6: 提交**

```bash
git add src/epsloadpath/ui/topology.py tests/ui/test_topology.py
git commit -m "feat: render selected/linked highlight and drop dblclick timer"
```

---

## Task 8: app.py 切换到三栏布局与新状态

**Files:**
- Modify: `src/epsloadpath/ui/app.py`
- Test: `tests/ui/test_app_logic.py`（追加状态逻辑测试）

**Interfaces:**
- Consumes: Task 1–7 全部产物 + `build_dual_pinion_input`、`build_default_dual_pinion_extras`。
- Produces: `WorkbenchState.extras: DualPinionExtras`、`.selection` 用 `selected_block_id`；`get_active_detail_model(state)`、`get_active_summary(state)`；三栏渲染 `_render_input_column`/`_render_topology_column`/`_render_detail_column`；表单组标题 `on_select_group`。

- [ ] **Step 1: 写失败测试（状态逻辑）**

```python
# tests/ui/test_app_logic.py 追加
def test_recalculate_preserves_selection_and_reads_extras():
    from copy import deepcopy
    from epsloadpath.ui.app import build_initial_state, recalculate_from_form_data, handle_topology_event
    state = handle_topology_event(build_initial_state(), block_id="rack", click_type="click")
    assert state.selection.selected_block_id == "rack"
    form = deepcopy(state.form_data)
    form["dual_extras"]["driver_input_torque_Nm"] = 7.5
    new_state = recalculate_from_form_data(form, state)
    assert new_state.error_message is None
    assert new_state.dual_input_data.driver_input_torque_Nm == 7.5
    assert new_state.selection.selected_block_id == "rack"  # 重算保留选中


def test_active_detail_and_summary_switch_on_selection():
    from epsloadpath.ui.app import build_initial_state, handle_topology_event, get_active_detail_model, get_active_summary
    idle = build_initial_state()
    assert get_active_detail_model(idle) is None
    assert len(get_active_summary(idle)) >= 1  # 摘要态
    sel = handle_topology_event(idle, block_id="rack", click_type="click")
    assert get_active_detail_model(sel).block_id == "rack"
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/test_app_logic.py -k "preserves_selection or active_detail" -v`
Expected: FAIL

- [ ] **Step 3: 状态层改造**

`app.py`：
1. import 换：从 `topology_interaction` 加 `build_dual_pinion_input`、`build_dual_detail_model`、`DetailModel`、`build_summary_model`、`SummaryEntry`、`reduce_selection`、`build_bearing_fix_flags`；从 `block_form_map` 加 `blocks_for_form_group`、`form_group_for_block`；从 `schemas.dual_pinion` 加 `DualPinionExtras`；从 `presets` 加 `build_default_dual_pinion_extras`；删 `build_dual_popup_model`、`get_active_popup_model`/`get_active_drawer_model` 相关 import 与 `_build_dual_pinion_input`（本文件内定义，Task 9 删函数体）。
2. `WorkbenchState` 加 `extras: DualPinionExtras`。
3. `TopologySelectionState` 已在 Task 1 有 `selected_block_id`；本 Task 再加 `linked_group: str | None = None`（表单组标题高亮用，与选中态独立）。`handle_topology_event` 用 `reduce_selection`（返回的新 state `linked_group` 默认 None，即点拓扑块时清除表单组高亮）。
4. `get_active_popup_model`/`get_active_drawer_model` 替换为：

```python
def get_active_detail_model(state: WorkbenchState) -> DetailModel | None:
    if state.dual_result is None:
        return None
    block_id = state.selection.selected_block_id
    if not block_id:
        return None
    return build_dual_detail_model(block_id, state.dual_input_data, state.dual_result)


def get_active_summary(state: WorkbenchState) -> list[SummaryEntry]:
    if state.dual_result is None:
        return []
    return build_summary_model(state.dual_input_data, state.dual_result)
```

5. `_build_computed_state(input_data, extras, *, status_text, previous_state=None, clear_selection=False)`：`dual_input_data = build_dual_pinion_input(input_data, extras)`；`form_data = {**_serialize_input(input_data), "dual_extras": extras.model_dump(mode="json")}`；`WorkbenchState(..., extras=extras)`。`build_initial_state`/`reset_to_default_state` 传 `build_default_dual_pinion_extras()`。
6. `recalculate_from_form_data` 按 remediation D4 的 extras 解析模式（pop `dual_extras`、校验、错误分支回填），并把 `previous_state.selection` 透传给 `_build_computed_state`（非 clear_selection 时保留选中）。

- [ ] **Step 4: 三栏布局改造**

`render()` 内 `stage1-shell` 块替换为三栏 grid。关键结构（NiceGUI）：

```python
        detail_model = get_active_detail_model(state)
        summary = get_active_summary(state)
        # linked 高亮 = 选中块所属组的 blocks ∪ 表单组标题点击的 linked_group 的 blocks
        linked_ids: set[str] = set()
        if state.selection.selected_block_id:
            group = form_group_for_block(state.selection.selected_block_id)
            if group:
                linked_ids |= set(blocks_for_form_group(group))
        if state.selection.linked_group:
            linked_ids |= set(blocks_for_form_group(state.selection.linked_group))
        linked = tuple(linked_ids)

        with ui.element("div").classes("workbench-grid"):
            _render_input_column(ui, state, on_recalculate, on_reset, on_select_group)
            _render_topology_column(ui, state, linked, _handle_bridge_event)
            _render_detail_column(ui, state, detail_model, summary, on_pin, on_unpin, on_select_block)
```

其中回调：

```python
        def on_select_group(group_key: str) -> None:
            state_holder["state"] = replace(
                state, selection=replace(state.selection, linked_group=group_key))
            render.refresh()

        def on_select_block(block_id: str) -> None:
            state_holder["state"] = handle_topology_event(
                state_holder["state"], block_id=block_id, click_type="click")
            render.refresh()
```

- `_render_input_column`：现有 4 组表单 + extras 分组 `_render_dual_extras_form_group`（字段 driver 扭矩 / 两路 pinion 齿条 U 位置 / rack 支承与 split / 输入小齿轮支承）+ 底部「恢复示例 / 重新计算」按钮；每个 `_render_*_form_group` 新增可点击标题——`group-title` 外包 `ui.element("div").classes("group-title-clickable").on("click", lambda k=key: on_select_group(k))`。`helical_mesh` 组标题文案加「（输入+助力两路）」。
- `_render_topology_column(ui, state, linked, bridge_handler)`：`render_topology_html(build_dual_topology_block_values(state.dual_result), selected_block_id=state.selection.selected_block_id, linked_block_ids=linked, bearing_fix_flags=build_bearing_fix_flags(state.dual_input_data))` + bridge 元素 + `get_topology_bind_js` timer（沿用现有 bridge 绑定写法）。
- `_render_detail_column(ui, state, detail_model, summary, on_pin, on_unpin, on_select_block)`：
  - `detail_model is not None` → 顶部关键量区（每 `PopupField`：值 + 单位 +（`watch_item` 非 None 时）Pin 按钮）；`is_reaction_node` → 再渲染 `source_note`；否则 `content` 的 `input_html`/`trace_html`/`output_html`/`checks_html` 各带小标题依次 `ui.html`（分区铺开，非 tab）。
  - `detail_model is None` → 渲染 `summary`：每 `SummaryEntry` 一张卡（标题 + `headline_label headline_value headline_unit` +（`has_warning` 时琥珀点），`.on("click", lambda b=entry.block_id: on_select_block(b))`）。
  - 底部常驻 `_render_watch_panel(ui, state.watch_state, on_unpin)`。
- 删 `_render_hero` 里的重算/reset 按钮（移入左栏底部）与底部「模块链详情」`ui.expansion` 块（含 `_render_modules`/`_render_detail_sections` 调用）。

- [ ] **Step 5: 运行状态测试 + 全量回归**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/ tests/ -v`
Expected: PASS（旧 popup/drawer 测试若存在则在 Task 9 删；本步先保证状态逻辑测试与非 UI 测试绿。若旧 UI 测试引用已删函数，临时 `-k` 排除并在 Task 9 清理）

- [ ] **Step 6: UI 冒烟**

Run: `PYTHONPATH=src timeout 25 "$TEST_PY" -m epsloadpath.ui.app`（后台起服，或 Playwright）
Expected: 三栏渲染；单击 rack → 右栏详情 + 左栏齿条组高亮；点蜗杆蜗轮组标题 → 拓扑 worm_mesh/motor 高亮；改 driver 扭矩→重算→选中保留；Pin 观测非 NaN。

- [ ] **Step 7: 提交**

```bash
git add src/epsloadpath/ui/app.py tests/ui/test_app_logic.py
git commit -m "feat: switch workbench to three-column linked layout"
```

---

## Task 9: 清理死代码 + 报告

**Files:**
- Modify: `src/epsloadpath/ui/topology_interaction.py`、`src/epsloadpath/ui/app.py`
- Modify: 相关旧 UI 测试
- Create: `docs/reports/2026-07-03-three-column-workbench.md`

- [ ] **Step 1: 删死代码**

1. `topology_interaction.py`：删 `PopupModel`、`PopupField` 若仅详情用则保留（`DetailModel.key_metrics` 用 `PopupField`——**保留 `PopupField`**）、`build_dual_popup_model`、`POPUP_ANCHORS`、`POPUP_BLOCKS`、`DETAIL_BLOCKS`/`STAGE1_DETAIL_BLOCKS`（已由 `SELECTABLE_BLOCKS` 取代）、旧 `reduce_topology_event`（由 `reduce_selection` 取代）、`build_dual_popup_model` 引用。`TopologySelectionState` 删 `popup_block_id`/`drawer_block_id` 两字段。`build_dual_drawer_model` 若仅被 `build_dual_detail_model` 用则保留为内部；若无其他引用可内联。
2. `app.py`：删 `_render_popup`、`_render_detail_drawer`（详情改右栏内联渲染）、`get_active_popup_model`/`get_active_drawer_model`、`close_active_drawer`（选中态取消即回摘要，用 `reduce_selection` 背景语义）。
3. 删旧 UI 测试中引用已删符号的用例（`build_dual_popup_model`、`popup_block_id`、双击相关）。

- [ ] **Step 2: 无残留检查 + 全量回归**

Run:
```bash
grep -rn "POPUP_ANCHORS\|build_dual_popup_model\|_build_dual_pinion_input\|popup_block_id\|drawer_block_id\|reduce_topology_event\|setTimeout\|_render_modules\|_render_detail_sections" src/epsloadpath/ui --include="*.py"
```
Expected: 无输出（`reduce_topology_event`/`_render_modules` 等全部清除；`_render_modules`/`_render_detail_sections` 函数体可保留于 viewmodels 依赖处，但 app.py 不再调用——若函数仅 app 用则一并删）。

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ -v`
Expected: PASS

- [ ] **Step 3: UI 冒烟复核**

Run: `PYTHONPATH=src timeout 25 "$TEST_PY" -m epsloadpath.ui.app`（Playwright 走 spec §10 全部验收点）
Expected: §10 逐条通过。

- [ ] **Step 4: 写报告**

`docs/reports/2026-07-03-three-column-workbench.md`：Summary / Scope（文件清单）/ Architecture Decisions（单选中态、双向映射、反力节点分类、右栏双角色、去双击）/ Verification（各 Task 测试计数、冒烟结果、§10 验收逐条）/ Remaining Work（Stage1 摘要卡迁移、窄屏响应式、C3 轴承寿命接入、S3 载荷类型统一、`RackConfig.tie_rod_left/right_position_u_mm` 死字段清理——remediation P13，Phase D 作废后无人接手，建议随 schema 下次改动一并删）。

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/ui/topology_interaction.py src/epsloadpath/ui/app.py tests/ docs/reports/2026-07-03-three-column-workbench.md
git commit -m "refactor: remove popup/drawer dead code after three-column migration"
```

**本 plan 验收：** spec §10 逐条核对；`PYTHONPATH=src "$TEST_PY" -m pytest tests/ -v` 全绿；三栏联动、单选中、去双击、真相源单一全部落实。

---

## 附：执行顺序与回退

- 前置：**remediation A/B/C 必须先完成**（物理正确性基础），remediation Phase D 作废。
- Task 1–6 纯逻辑/数据/模型/schema，全 TDD 全绿，不破坏现有 UI（新增并存）。
- Task 7 拓扑渲染向后兼容（新参数默认值）。
- Task 8 是布局切换点（大 Task，冒烟为主）；Task 9 删旧。
- 回退：每 Task 独立 commit；Task 8 出问题回退到 Task 7 末尾（现有单列 UI 仍可跑，因 1–7 均为新增）。
