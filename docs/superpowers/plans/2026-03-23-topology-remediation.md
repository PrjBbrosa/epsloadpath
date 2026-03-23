# Stage1 拓扑交互修复 Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 让 Stage1 拓扑图的 popup / drawer / watch 主交互链路真正可用，并保证展示值与当前计算结果一致。

**Architecture:** 保留拓扑本体为 `ui.html()` 静态绘制，但把 popup、drawer、watch panel 改为 NiceGUI 原生组件；新增纯映射层统一从 `Stage1Input` + `Stage1Result` 构建 block 值、drawer 内容和 watch 数据，移除 UI 对默认 graph 重算的依赖。

**Tech Stack:** Python 3.12, NiceGUI, pytest, pydantic dataclasses

---

## Chunk 1: 数据真相源收敛

### Task 1: 让 block details 和 topology 值只消费当前结果

**Files:**
- Create: `src/epsloadpath/ui/topology_interaction.py`
- Modify: `src/epsloadpath/ui/viewmodels.py`
- Modify: `src/epsloadpath/ui/app.py`
- Test: `tests/ui/test_viewmodels.py`
- Test: `tests/ui/test_topology.py`

- [ ] **Step 1: 写失败测试，锁定 block details 不得再使用默认 graph 参数**

在 `tests/ui/test_viewmodels.py` 增加测试：

- 修改 `worm_mesh.worm_pitch_diameter_mm`
- 修改 `wheel_support.left_bearing.position_x_mm`
- 调用 `calculate_stage1_assembly()` 和 `build_stage1_workbench_view()`
- 断言 `view.block_details` 中 `worm_shaft_load` / `support_config` 反映的是当前输入/当前结果，而不是默认值

- [ ] **Step 2: 运行单测确认失败**

Run: `pytest tests/ui/test_viewmodels.py -q`

Expected: 新增断言失败，暴露 `build_stage1_workbench_view()` 仍在用默认 graph。

- [ ] **Step 3: 在新模块中实现当前结果快照映射**

在 `src/epsloadpath/ui/topology_interaction.py` 中实现：

- `build_stage1_block_results(input_data, result) -> dict[str, BlockResult]`
- `build_stage1_static_inputs(input_data, result) -> dict[str, dict[str, Any]]`
- `build_topology_block_values(result) -> dict[str, dict[str, float]]`

约束：

- `motor`、`rack` 可用合成 `BlockResult`
- `worm_mesh`、`helical_rack`、`worm_shaft`、`wheel_shaft` 必须来自当前 `Stage1Input` + `Stage1Result`
- 不调用 `build_stage1_graph()`
- `build_stage1_static_inputs(...)` 必须显式包含当前 `support_config` / `params` / `torque_Nm` / `speed_rpm`

- [ ] **Step 4: 改造 `viewmodels.py` 使用当前结果快照**

让 `build_stage1_workbench_view()` 改为消费当前结果快照构建 `block_details`，不再自己重算默认 graph。

实现要求：

- `_build_block_details(...)` 同时接收 graph 结构、当前 `block_results`、当前 `block_static_inputs`
- `support_config` 等输入端口也必须能在 block details 中看到当前值

- [ ] **Step 5: 修复 topology 值的单位语义**

在 `app.py` 中让 `worm_shaft` 的展示值不再使用 `torque_Nm` 包装力值。  
同时修改 `topology.py` 的 card 渲染规则，统一支持 `<metric>_<unit>` 形式的 key，例如 `fa_N`、`t_out_Nm`。

在 `tests/ui/test_topology.py` 中补测试，验证：

- metric label 会显示
- unit 解析正确
- 力值不会再被包装成 `Nm`

- [ ] **Step 6: 运行相关测试**

Run: `pytest tests/ui/test_viewmodels.py tests/ui/test_topology.py -q`

Expected: PASS

---

## Chunk 2: popup / drawer / watch 主交互闭环

### Task 2: 建立 popup 和 drawer 的纯数据模型

**Files:**
- Modify: `src/epsloadpath/ui/topology_interaction.py`
- Test: `tests/ui/test_topology_interaction.py`

- [ ] **Step 1: 写失败测试，锁定 popup / drawer 数据构造**

新增 `tests/ui/test_topology_interaction.py`，覆盖：

- `build_popup_model("motor", input_data, result)` 返回电机扭矩/转速字段
- `build_popup_model("brg_worm_L", ...)` 返回左轴承反力字段
- `build_drawer_model("worm_shaft", ...)` 返回含输入/trace/输出/校核的 drawer 数据

- [ ] **Step 2: 运行单测确认失败**

Run: `pytest tests/ui/test_topology_interaction.py -q`

Expected: FAIL，因为模型/函数尚未实现。

- [ ] **Step 3: 实现 popup / drawer 数据模型**

在 `src/epsloadpath/ui/topology_interaction.py` 中实现：

- `PopupField`
- `PopupModel`
- `DrawerModel`
- `build_popup_model(...)`
- `build_drawer_model(...)`

要求：

- popup 支持固定 anchor 坐标
- drawer 复用 `build_drawer_content()` 生成 tab body 内容，但 tabs 容器本身仍由 NiceGUI 原生组件渲染
- Pin 候选项预先映射为 `WatchItem`

- [ ] **Step 4: 运行单测确认通过**

Run: `pytest tests/ui/test_topology_interaction.py -q`

Expected: PASS

### Task 3: 在 `app.py` 中接通 popup / drawer / watch 的原生组件渲染

**Files:**
- Modify: `src/epsloadpath/ui/app.py`
- Modify: `src/epsloadpath/ui/topology.py`
- Modify: `src/epsloadpath/ui/watch_panel.py`
- Test: `tests/ui/test_topology.py`
- Test: `tests/ui/test_watch_panel.py`
- Test: `tests/ui/test_app_logic.py`

- [ ] **Step 1: 写失败测试，锁定 watch 刷新和关闭语义**

新增 `tests/ui/test_app_logic.py`，覆盖：

- Pin 一个 watch item 后，刷新结果能更新值
- watch item 在缺失时显示 `—`
- background close 会清空 popup 和 drawer 状态
- double click 会关闭 popup 并打开 drawer

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/ui/test_app_logic.py -q`

Expected: FAIL，因为当前没有独立状态和相关逻辑。

- [ ] **Step 3: 在 `app.py` 中引入显式交互状态**

增加轻量状态字段，例如：

- `popup_model`
- `drawer_model`

并新增 helper：

- 打开/关闭 popup
- 打开/关闭 drawer
- pin / unpin watch item
- refresh watch values

- [ ] **Step 4: 将 popup / drawer / watch panel 改为 NiceGUI 原生组件**

要求：

- popup 绝对定位在拓扑容器内
- drawer 使用原生 tabs 展示 `DrawerContent`
- watch panel 使用原生 button / row / chip，不再依赖 HTML 里的 `data-unpin`
- 缺失 watch 值必须渲染为 `—`

- [ ] **Step 5: 修改 JS 桥接**

在 `src/epsloadpath/ui/topology.py` 中：

- 把 click timer 改为每个 block 自己维护
- 增加 container background click 事件
- 保持绑定幂等

- [ ] **Step 6: 运行相关测试**

Run: `pytest tests/ui/test_topology.py tests/ui/test_watch_panel.py tests/ui/test_app_logic.py -q`

Expected: PASS

---

## Chunk 3: 回归验证

### Task 4: 整体验证当前 topology 修复

**Files:**
- Modify: `progress.md`
- Modify: `findings.md`

- [ ] **Step 1: 跑 UI 相关全量测试**

Run: `pytest tests/ui -q`

Expected: 全部通过。

- [ ] **Step 2: 跑项目全量测试**

Run: `pytest -q`

Expected: 全部通过。

- [ ] **Step 3: 做一次本地 UI smoke run**

Run: `PYTHONPATH=src python3 -m epsloadpath.ui.app`

Expected: 服务启动成功，无新的运行时异常。

- [ ] **Step 4: 更新过程日志**

把修复结果、验证命令和剩余风险写入 `progress.md` / `findings.md`。
