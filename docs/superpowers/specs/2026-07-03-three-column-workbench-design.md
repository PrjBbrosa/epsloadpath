# 三栏联动工作台 UI 重构 设计 spec

> 状态: 待评审
> 来源: 2026-07-03 用户对当前 NiceGUI 单列面板「操作逻辑」的不满 + 多轮方向收敛。
> 配套实施计划: `docs/superpowers/plans/2026-07-03-three-column-workbench.md`
> 交互原型: 见任务交付的可交互 HTML（Artifact）。
> **本设计替换 `2026-07-03-coupling-body-remediation` 的 Phase D**（见 §8）。

---

## §1 背景与目标

当前 [ui/app.py](../../../src/epsloadpath/ui/app.py) 的工作台是纵向单列布局：顶栏 → 表单（4 组横排）→ 拓扑图（只读）→ 观测面板 → 底部「模块链详情」折叠区。审查确认的操作逻辑痛点：

1. **手动重算无即时反馈**——改参数要点按钮、全页重绘（本轮保留手动重算，见 §3，不作为修复项）。
2. **单击/双击两层弹窗**——同一模块单击出 popup、双击出 drawer，信息割裂成两块，两个动作才看全；`POPUP_BLOCKS` 与 `DETAIL_BLOCKS` 是两个不重合集合，用户记不住。JS 用 300ms 定时器区分单双击，带来延迟和误触。
3. **popup 硬编码像素定位**（`POPUP_ANCHORS`），拓扑响应式缩放即飘位。
4. **表单与拓扑无联动**——改参数（顶部）与看结果（中部）视线上下跳，无视觉关联。
5. **偏离 CLAUDE.md 界面规范**——规范要求「左：模板/模块树/工况输入 · 中：拓扑 · 右：模块详情」三栏，当前是单列。

**目标**：重构为三栏联动工作台——左输入 / 中拓扑 / 右详情，单一选中态，双向联动高亮，消除双层弹窗与像素定位，信息架构对齐 CLAUDE.md 规范。

**已收敛的方向决策**（多轮确认）：
- 布局：三栏联动（左输入 / 中拓扑 / 右详情）。
- 重算：保留手动触发（不做实时防抖）。
- 右栏详情：顶部关键量（可 Pin）+ 下方分区铺开（输入/公式/结果/校核）。
- 联动：双向全联动（左栏表单组 ↔ 中栏拓扑块）。
- 全局信息：右栏双角色（没选中=全局摘要，选中=详情）+ Pin 观测常驻右栏底部；删除底部「模块链详情」折叠区。

---

## §2 三栏架构

页面根容器从 `stage1-shell`（纵向）改为 CSS grid 三栏 `workbench-grid`：`grid-template-columns: 340px minmax(0, 1fr) 380px`。

| 栏 | 职责 | 内容 | 数据来源 |
|----|------|------|----------|
| **左 · 输入** | 参数输入与重算入口 | 现有 4 组表单（蜗杆蜗轮/斜齿轮齿条/蜗杆轴支承/蜗轮轴支承）+ `dual_extras`（driver 扭矩/齿条/输入小齿轮支承）；每组带**可点击标题栏**；底部「恢复示例 / 重新计算」按钮 | `Stage1Input` + `DualPinionExtras` |
| **中 · 拓扑** | 传动链结构与选中 | `render_topology_html`；选中块加**实线描边高亮**，联动块加**浅色高亮** | `dual_result` 派生 block_values |
| **右 · 详情/摘要** | 单模块追溯 / 全局概览 | 见 §4 | 选中=`build_dual_detail_model`；摘要=各 block outputs |

窄屏（<1120px）：左栏折叠为图标条（点击展开覆盖），中栏横向滚动，右栏降为抽屉。不做更复杂的响应式（§11）。

---

## §3 交互模型

### 3.1 单一选中态

`TopologySelectionState(popup_block_id, drawer_block_id)` 两字段**坍缩为一个** `selected_block_id: str | None`。`reduce_topology_event` 简化：

```
background            → selected_block_id = None
click 且 block 可选中  → 同块再点则 None（取消），否则 = block_id
（不再有 dblclick 分支）
```

### 3.2 双向联动

- **中 → 右 + 左**：单击拓扑块 → 右栏出该块详情 + 左栏对应表单组高亮并 `scrollIntoView`。
- **左 → 中**：单击左栏表单组标题 → 中栏对应拓扑块集合加浅高亮（引导在拓扑上定位；不改选中态、不出详情——纯高亮辅助）。
- 映射见 §5。

### 3.3 重算

左栏底部「重新计算」按钮，手动触发 `recalculate_from_form_data`。**选中态在重算后保留**（改参数后右栏继续显示同一块的新结果）——现有 `clear_selection` 仅在「恢复示例」时触发。

### 3.4 JS 桥接简化

[topology.py](../../../src/epsloadpath/ui/topology.py) `get_topology_bind_js`：删除 300ms 单双击定时器与 `dblclick` 分支，单击直接 `emitBlockEvent(click)`，响应立即。`render_topology_html` 新增参数 `selected_block_id` 与 `linked_block_ids`，渲染时给对应 `[data-block]` 注入 `data-selected="1"` / `data-linked="1"`，CSS 出高亮样式（不依赖 JS 动态改类，refresh 时随 HTML 重绘）。

---

## §4 右栏：详情与摘要

### 4.1 双角色切换

- `selected_block_id is None` → **摘要态**：全模块关键结果概览。
- `selected_block_id` 命中 → **详情态**：该块完整追溯。
- 底部**常驻** Pin 观测区（跨模块钉住的量），两态都显示。

### 4.2 详情态布局（顶部关键量 + 下方分区铺开）

```
┌─ 蜗杆蜗轮副 ────────────┐
│ 关键量                   │  ← 醒目区，等宽大字
│ T_out  87.2 Nm   [·Pin]  │
│ Fa    455.4 N    [·Pin]  │
├──────────────────────────┤
│ ▸ 输入参数（含来源）      │  ← 垂直铺开，可滚动
│ ▸ 公式代入（trace）       │
│ ▸ 结果（outputs）         │
│ ▸ 校核 · 报警（checks）   │
└──────────────────────────┘
```

复用现有 `build_dual_drawer_model` 产出的 `DrawerContent`（input_html/trace_html/output_html/checks_html），从 4 个 tab **改为垂直分区铺开**（四段带小标题依次排列，不再点击切换）。顶部关键量区吸收原 `PopupModel` 的字段（label/value/unit/watch_item）。

### 4.3 每块的关键量规格

新增 `BLOCK_KEY_METRICS: dict[str, list[KeyMetricSpec]]`，`KeyMetricSpec(label, output_path, unit, watch_port, watch_sub)`。计算块：

| 块 | 关键量 |
|----|--------|
| `driver_input` / `motor` | T_out(`output_torque_Nm`,Nm)、n_out(`output_speed_rpm`,rpm) |
| `worm_mesh` | T_out(`output_torque_Nm`,Nm)、Fa(`worm_shaft_load.force_x_N`,N) |
| `input_pinion_mesh` / `assist_pinion_mesh` | F_rack(`rack_force_N`,N)、Fa(`shaft_load.force_x_N`,N)、Fr(`shaft_load.force_z_N`,N) |
| `worm_shaft` / `wheel_shaft` / `input_pinion_shaft` | R_L(`left_reaction` 合力,N)、R_R(`right_reaction` 合力,N) |
| `rack` | F_net(`net_travel_force_N`,N)、tie_L(`tie_rod_left_N`,N)、tie_R(`tie_rod_right_N`,N) |

反力节点（`brg_*`，无独立 BlockResult，见 §6）：Fx/Fy/Fz（来自所属轴 block 的 reaction）。

### 4.4 摘要态

`build_summary_model(dual_result) -> list[SummaryEntry]`，每个计算块一张卡：块中文名 + 头号关键量（取 §4.3 列表首项）+ 状态点（有 warnings 则琥珀）。点击卡 → 设 `selected_block_id`（等价于点拓扑块）。摘要态取代原「模块链详情」折叠区，且不再依赖 `state.view`（Stage1Result），少一处 Stage1 真相源。

---

## §5 表单组 ↔ 拓扑块映射

新建 `ui/block_form_map.py`（core 无关，纯数据 + 查询函数）。正向 `FORM_GROUP_TO_BLOCKS`：

| 表单组 key | 拓扑块集合 | 备注 |
|-----------|-----------|------|
| `worm_mesh` | `worm_mesh`, `motor` | motor 扭矩来自此组（`motor_torque_Nm = worm_mesh.torque`） |
| `helical_mesh` | `input_pinion_mesh`, `assist_pinion_mesh` | **一组驱动两路 pinion**（同一啮合参数派生两路） |
| `worm_support` | `worm_shaft`, `brg_worm_L`, `brg_worm_R` | |
| `wheel_support` | `wheel_shaft`, `brg_wheel_L`, `brg_wheel_R` | |
| `dual_extras.input_pinion_support` | `input_pinion_shaft`, `input_brg_upper`, `input_brg_lower` | |
| `dual_extras.rack` | `rack` | |
| `dual_extras.driver_input_torque_Nm` | `driver_input` | |

- 函数 `blocks_for_form_group(group_key) -> list[str]`（左→中高亮）与 `form_group_for_block(block_id) -> str | None`（中→左高亮，转置，多对一取唯一归属）。
- 「一组驱动两路 pinion」在 UI 上明示：`helical_mesh` 组标题标注「（输入+助力两路）」，点击时两路 pinion 同时高亮。

---

## §6 可选中块分类

单击可选中的块分两类，右栏详情深度不同：

- **计算块**（有独立 `BlockResult`）：`driver_input`, `motor`, `worm_mesh`, `worm_shaft`, `wheel_shaft`, `input_pinion_mesh`, `input_pinion_shaft`, `assist_pinion_mesh`, `rack` → **完整详情**（关键量 + 输入/公式/结果/校核）。
- **反力节点**（`brg_worm_L/R`, `brg_wheel_L/R`, `input_brg_upper/lower`，无独立 BlockResult，数据来自所属轴 block 的 `left_reaction`/`right_reaction`）→ **简化详情**：Fx/Fy/Fz 三分量（可 Pin，watch 指向所属轴 block，即 remediation D2 的接线）+ FIX/FLT 标注（来自 arrangement，即 remediation D1）+ 来源说明「来自 {轴} 支承求解」。无 trace/输入/公式段。
- **纯示意节点**（`left_tie_rod`, `right_tie_rod`, `rack_preload_left/right`——只有 `data-node` 无 `data-block`）：**不可选中**，无详情。

`SELECTABLE_BLOCKS = 计算块 ∪ 反力节点`，取代现有 `POPUP_BLOCKS`/`DETAIL_BLOCKS` 两个集合。

---

## §7 数据结构与文件变化

**改**
- `ui/app.py`：根容器改三栏 grid；`WorkbenchState.selection` 用单字段；三个 render 区（`_render_input_column` / `_render_topology_column` / `_render_detail_column`）；表单组标题接 `on_select_group` 事件；重算按钮移入左栏；删底部折叠区。
- `ui/topology.py`：`render_topology_html(block_values, *, selected_block_id=None, linked_block_ids=(), bearing_fix_flags=None)`；删 JS 定时器/dblclick；CSS 加 `[data-selected]`/`[data-linked]` 高亮。
- `ui/topology_interaction.py`：`reduce_topology_event` 单选中；`build_dual_detail_model`（合并原 popup+drawer，含关键量）；`build_summary_model`；删 `PopupModel`/`build_dual_popup_model`/`POPUP_ANCHORS`；`DrawerContent` 渲染改分区铺开。

**建**
- `ui/block_form_map.py`：映射表 + 双向查询（§5）。
- `ui/detail_metrics.py`：`BLOCK_KEY_METRICS` + `KeyMetricSpec` + 关键量取值（§4.3）。

**删**
- `POPUP_ANCHORS`、`PopupModel`、`build_dual_popup_model`、`POPUP_BLOCKS`/`DETAIL_BLOCKS`（并入 `SELECTABLE_BLOCKS`）、底部「模块链详情」折叠区的渲染（app.py 中 `_render_modules`/`_render_detail_sections` 的调用）。注意：`Stage1WorkbenchView` 与 `build_stage1_workbench_view` **保留**（viewmodels 及既有测试仍依赖），仅 app.py 不再渲染其 `modules`/`detail_sections` 折叠区。

---

## §8 与 coupling-body-remediation 的整合

本设计**替换** remediation plan 的 Phase D。整合规则：

- remediation **Phase A/B/C 照原 plan 执行**（物理符号 bug、轴承/参数库、调度器/两支承——全部与 UI 无关，是本重构的前置正确性基础）。
- remediation **Phase D（D1–D5）作废**，其修复目标并入本重构：
  - **D1 FIX/FLT 从 arrangement 派生** → 并入 §6 反力节点详情 + §3.4 拓扑渲染（`bearing_fix_flags`）。
  - **D2 轴承 Pin 接线** → 并入 §6 反力节点的可 Pin 关键量（watch 指向所属轴 block）。
  - **D4 建模决策迁出 UI + `DualPinionExtras` 表单** → 本重构左栏直接承载 extras 表单，`_build_dual_pinion_input` 同样删除、改纯映射 `build_dual_pinion_input(stage1, extras)`。
  - **D3 drawer 索引** / **D5 删死代码** → 被新布局自然吸收（drawer 变右栏详情；popup/折叠区本就删除）。
- 执行顺序：**先完成 remediation A/B/C**，再执行本重构（本 plan 自成一体，Task 从 1 开始，只依赖 A/B/C 的产物，不与其 UI 部分冲突）。

---

## §9 测试策略

沿用 `docs/reports/_agent-memory.md` 教训：**真相源单一**（全走 `dual_result`）、background close 排除 `[data-block]`/`.topology-popup`、watch 去重用完整语义路径、坐标/几何改动先落测试。

纯函数逻辑全部单测：
- `reduce_topology_event` 单选中态（click/背景/同块取消/不可选块）。
- `block_form_map` 双向查询（正向多块、转置唯一归属、helical→两路 pinion）。
- `detail_metrics` 每块关键量取值正确（含 `left_reaction` 合力计算）。
- `build_dual_detail_model` 计算块含四段、反力节点简化详情 + 可 Pin 且 watch 可解析。
- `build_summary_model` 每计算块一卡、warnings→琥珀状态。
- `render_topology_html` selected/linked 注入 `data-selected`/`data-linked`；无 flags 向后兼容。

集成：Playwright 冒烟——单击块选中联动（右栏详情 + 左栏组高亮）、点表单组标题拓扑高亮、重算保留选中、Pin 观测非 NaN、点背景回摘要态。

---

## §10 验收标准

1. 三栏 grid 渲染；左输入 / 中拓扑 / 右详情各就位。
2. 单击任一可选中块 → 右栏出详情（计算块四段完整 / 反力节点简化）+ 左栏对应表单组高亮。**无双击交互**。
3. 点左栏表单组标题 → 中栏对应拓扑块集合高亮（helical 组高亮两路 pinion）。
4. 没选中 → 右栏摘要态（每计算块一卡，可点选）；点背景从详情回摘要。
5. 改参数 → 点「重新计算」→ 选中态保留，右栏显示新结果。
6. Pin 任一关键量（含反力节点）→ 右栏底部观测区非 NaN；默认预设（worm RL 布置）下轴承 FIX 标在右轴承。
7. `grep` 确认 `POPUP_ANCHORS`、`build_dual_popup_model`、`_build_dual_pinion_input`、300ms 定时器、底部折叠区渲染均无残留。
8. 全量 `pytest` 绿；真相源单一（拓扑/右栏/摘要/watch 全走 `dual_result`）。

---

## §11 非目标（YAGNI）

- 不做实时/防抖重算（已定手动重算）。
- 不做复杂响应式；面向宽屏（≥1120px），窄屏仅左栏折叠 + 中栏横向滚动。
- 不做拓扑自由拖拽/缩放（仍固定画布尺寸）。
- 不触碰 core/schemas 计算逻辑（除 remediation A/B/C 已规划的修复）。
- 不做 Stage1 摘要卡片区（顶部 summary_cards）的迁移——本轮聚焦拓扑交互区；`Stage1WorkbenchView` 保留但其模块链折叠区不再渲染。
- 不接入 C3 轴承寿命 block（反力节点仍取轴 reaction，不出 L10/S0）。

---

## §12 风险与回退

- **表单组标题可点击的改造**：现有表单组是输入框集合，需给每组加可点击标题栏（`_render_mesh_form_group`/`_render_support_form_group` 加标题 on_click）。风险低，标题栏是纯新增 DOM。
- **选中高亮随 refresh 重绘**：选中态改 HTML 属性而非 JS 动态改类，每次 `render.refresh` 全量重绘拓扑——单次渲染是字符串拼接，毫秒级，无性能问题；避免了 JS 与 Python 状态不一致。
- **反力节点无 BlockResult**：右栏详情构建需对 §6 两类块分支处理，`build_dual_detail_model` 返回类型统一（详情段可空）。
- **与 remediation 的执行依赖**：本重构依赖 remediation D4 的 `DualPinionExtras` 概念（本 plan 内自带实现，不依赖 remediation Phase D 已执行）；但依赖 A/B/C 的物理正确性——**必须先完成 A/B/C**，否则拓扑显示的是错的载荷。
- **回退**：三栏布局与单选中态是一次性切换，中途不可半迁移；按 plan 分 Task（布局骨架 → 单选中 → 右栏 → 联动 → 摘要 → 清理），每 Task 独立 commit，出问题回退到上一 Task。
