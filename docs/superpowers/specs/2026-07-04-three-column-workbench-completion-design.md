# 三栏联动工作台收口设计 spec

> 状态: 执行补充稿
> 日期: 2026-07-04
> 适用范围: `codex/coupling-body-phase-a` 当前工作区。
> 上游文档: `docs/superpowers/specs/2026-07-03-coupling-body-remediation-design.md`、`docs/superpowers/specs/2026-07-03-three-column-workbench-design.md`。
> 本 spec 不替代 A/B/C 或 Task 1-6 的已完成内容；它只接管剩余收口和 review 发现的缺口。

---

## 1. 全局状态

本任务最早包含两段工作：

1. remediation Phase A/B/C：物理符号 bug、轴承和参数库、调度器和两支承求解。
2. 三栏联动工作台 Task 1-9：Task 1-6 已提交为纯逻辑和 schema 层，Task 7 已写入红灯测试但实现未完成，Task 8/9 尚未执行。

当前全局 review 结论：

- A/B/C 的底层计算和调度器测试通过，可作为 UI 收口的物理正确性前置。
- Task 1-6 的纯 UI 逻辑通过，但仍是旁路模型，尚未接入真实 `app.py`。
- 当前工作区因为 Task 7 红灯测试处于非绿状态，不能作为完成态交付。

---

## 2. Findings 根因分析

### Finding A: 当前工作区全量测试红

现象:

- `tests/ui/test_topology.py` 已新增 Task 7 红灯测试。
- `render_topology_html` 仍不接受 `selected_block_id` / `linked_block_ids`。
- `get_topology_bind_js` 仍使用 300ms click timer 区分单击/双击。

根因:

- Task 7 已开始 TDD，但停在 red 阶段。
- 旧拓扑渲染函数没有统一的 block attribute 注入 helper，导致 selected/linked/bearing flags 需要一次性补入三个渲染路径：card、mesh、bearing。

解决原则:

- 保留当前红灯测试并让它转绿。
- 新参数必须默认向后兼容，现有调用 `render_topology_html(block_values)` 不需要修改即可运行。
- JS 只派发即时 `click` 和 `background`，不再产生 `dblclick`。

### Finding B: 真实 app 仍走旧 `_build_dual_pinion_input`

现象:

- 新函数 `build_dual_pinion_input(stage1, extras)` 已正确实现纯字段搬运。
- `app.py` 的 `_build_computed_state` 仍调用旧本地 `_build_dual_pinion_input(input_data)`。
- 旧函数仍把 `driver_input_torque_Nm` 写成 `input_data.worm_mesh.torque_input_Nm * 0.5`，并硬编码 pinion/rack/support 参数。

根因:

- Task 6 只落地 schema/default/mapping，没有切换 app 状态层。
- 原计划中 Task 8 才是 UI 真正切换点，当前还未执行。

解决原则:

- `WorkbenchState` 必须持有 `extras: DualPinionExtras`。
- `form_data` 必须包含 `"dual_extras"`，重算时同时解析 Stage1 输入和 extras。
- `dual_input_data` 只能由 `build_dual_pinion_input(stage1, extras)` 生成。
- 旧 `_build_dual_pinion_input` 必须在清理任务中删除，并通过 grep 验收无残留。

### Finding C: `driver_input` / `motor` 详情模型不完整

现象:

- `driver_input` 和 `motor` 在 `SELECTABLE_BLOCKS` 和 `BLOCK_KEY_METRICS` 中都是计算块。
- `build_dual_detail_model("driver_input" | "motor", ...)` 有关键量，但 `content is None`。
- 这违背原 spec: 计算块应有“关键量 + 输入/公式/结果/校核”完整详情；只有反力节点可以是简化详情。

根因:

- `build_dual_drawer_model` 使用 `DETAIL_BLOCKS` 过滤，`DETAIL_BLOCKS` 没包含 `driver_input` / `motor`。
- 现有测试只验证了 `rack` 这个计算块，没有遍历全部计算块。

解决原则:

- 引入或显式使用 `COMPUTE_BLOCKS`，让每个计算块都能构建 drawer content。
- 对 `driver_input` 和 `motor` 的静态输入信息应来自 `build_dual_pinion_static_inputs`。
- 增加测试遍历所有计算块，要求 `DetailModel.content is not None` 且 key metrics 非空。

### Finding D: 最终三栏交互尚未接入

现象:

- `app.py` 仍是 `stage1-shell` 纵向单列。
- 仍有 popup/drawer 双路径、底部模块链详情 expansion。
- 没有左栏表单组标题高亮、右栏摘要态、右栏详情态、常驻 watch panel。

根因:

- Task 8/9 尚未执行。
- 旧测试仍覆盖 popup/drawer 行为，必须在切换后同步删除或替换。

解决原则:

- Task 8 是切换点：一次性把 `app.py` 接到三栏布局、新状态、新详情模型和摘要模型。
- Task 9 是清理点：删 popup/drawer dead code 和旧测试，并写任务报告。

---

## 3. 收口设计

### 3.1 执行基线

执行 agent 必须把以下 commit 链视为已完成基线，不得重跑或重写：

- A/B/C 底座：`b3e0470`、`6fae677`、`4d47756`、`b917e08`、`a00d4ca`、`23ae8ed`、`1ee00aa`、`2ab3728`、`6b2ff90`。
- 三栏 Task 1-6：`3681592`、`6a9f79b`、`5184c1e`、`49f1724`、`936bdaf`、`6619518`。

工作区中 `tests/ui/test_topology.py` 的 Task 7 红灯测试是有意 WIP，应由 Task 1 接手并转绿。

### 3.2 文件边界

剩余实现只允许触碰：

- `src/epsloadpath/ui/topology.py`
- `src/epsloadpath/ui/topology_interaction.py`
- `src/epsloadpath/ui/app.py`
- `tests/ui/test_topology.py`
- `tests/ui/test_topology_interaction.py`
- `tests/ui/test_app_logic.py`
- `docs/reports/2026-07-04-three-column-workbench-completion.md`

除非测试暴露真实问题，不再改 core/modules/assemblies/schemas 计算层。

### 3.3 数据流

最终数据流必须单一：

```text
Stage1Input + DualPinionExtras
  -> build_dual_pinion_input(stage1, extras)
  -> build_dual_pinion_result(dual_input)
  -> dual_result
  -> topology values / detail model / summary model / watch panel
```

`Stage1Result` 可以保留用于已有 viewmodel 或兼容测试，但三栏拓扑、右栏摘要、右栏详情和 watch 刷新不得从 `Stage1Result` 取值。

### 3.4 交互状态

最终只保留一个拓扑选中字段：

```python
TopologySelectionState.selected_block_id: str | None
TopologySelectionState.linked_group: str | None
```

- 点击拓扑 block：通过 `reduce_selection` 更新 `selected_block_id`，并清空 `linked_group`。
- 点击背景：清空 selected 和 linked。
- 点击左栏表单组标题：只设置 `linked_group`，不改变 `selected_block_id`。
- 点击右栏摘要卡：等价于点击对应拓扑 block。

### 3.5 详情完整性

所有计算块都必须满足：

- `build_dual_detail_model(block_id, dual_input, dual_result)` 非 None。
- `is_reaction_node is False`。
- `key_metrics` 非空。
- `content` 非 None。

反力节点必须满足：

- `is_reaction_node is True`。
- `content is None`。
- `key_metrics` 为 Fx/Fy/Fz，且每个 `watch_item` 可被 `extract_watch_value` 解析为非 NaN。
- 标题包含由支承布置推导的 `FIX` 或 `FLT`。

### 3.6 拓扑渲染

`render_topology_html` 最终签名：

```python
def render_topology_html(
    block_values: dict[str, dict[str, Any]],
    *,
    selected_block_id: str | None = None,
    linked_block_ids: tuple[str, ...] = (),
    bearing_fix_flags: dict[str, bool] | None = None,
) -> str:
    ...
```

要求：

- 对真实 `data-block` 注入 `data-selected="1"` / `data-linked="1"`。
- 纯示意节点不注入交互属性。
- `bearing_fix_flags=None` 保持旧默认 FIX/FLT 渲染。
- 传入 `bearing_fix_flags` 时，所有轴承节点按 flags 渲染。
- JS 不出现 `dblclick`、`setTimeout`、`_topoClickTimer`、`300` click timer。

### 3.7 三栏 UI

三栏布局必须提供：

- 左栏：Stage1 四组表单 + `dual_extras` 表单 + 重算/reset 按钮。
- 中栏：拓扑 HTML，接收 selected/linked/fix flags。
- 右栏：无选中时摘要；有选中时详情；底部常驻 watch panel。

右栏详情使用 `DetailModel`，分区依次铺开：

1. 关键量
2. 输入参数
3. 公式/trace
4. 输出
5. 校核/报警
6. 反力节点来源说明

不再使用 popup 定位或 drawer tab。

---

## 4. 验收标准

1. A/B/C 分层测试保持通过：`PYTHONPATH=src .venv/bin/python -m pytest tests/modules/ tests/data/ tests/assemblies/ tests/core/ -q`。
2. 全量测试通过：`PYTHONPATH=src .venv/bin/python -m pytest tests/ -q`。
3. `git grep` 在 `src/epsloadpath/ui` 中找不到：
   - `POPUP_ANCHORS`
   - `build_dual_popup_model`
   - `_build_dual_pinion_input`
   - `popup_block_id`
   - `drawer_block_id`
   - `reduce_topology_event`
   - `_topoClickTimer`
   - `setTimeout`
   - `dblclick`
4. `app.py` 中不再渲染底部模块链详情 expansion。
5. 改 `form_data["dual_extras"]["driver_input_torque_Nm"]` 后重算，`state.dual_input_data.driver_input_torque_Nm` 等于新值，选中态保留。
6. `driver_input`、`motor`、`worm_mesh`、`rack` 等所有计算块都有完整详情 content。
7. UI 冒烟可启动，并完成：点 rack 出详情、点背景回摘要、点 helical 组高亮两路 pinion、Pin 反力节点不为 NaN。

---

## 5. 非目标

- 不重做 remediation A/B/C。
- 不重写 `detail_drawer.py` 的 HTML 生成机制，只复用其 `DrawerContent`。
- 不做实时重算。
- 不做复杂窄屏响应式。
- 不清理 `.DS_Store`、`.venv/`、`docs/superpowers/prototypes/` 等既有未跟踪文件。

---

## 6. 回退策略

- Task 1 只修拓扑渲染和 JS，默认参数保持兼容，可独立回退。
- Task 2 只修详情模型覆盖，不改 app。
- Task 3 是 app 切换点，失败时回退到 Task 2。
- Task 4 清理旧代码和报告，失败时回退到 Task 3。
