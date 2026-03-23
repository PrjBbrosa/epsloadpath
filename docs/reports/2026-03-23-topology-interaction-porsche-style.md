# Stage1 拓扑图交互系统 + Porsche Engineering 风格迁移 Report

**Date:** 2026-03-23
**Branch:** `main`
**Commits:** 11 (f0661d7 ~ 96fecbb)
**Total Lines:** 2342 lines across 16 files

---

## 1. Objectives

将 Stage1 静态 SVG 拓扑图升级为交互式 HTML 拓扑图，全局迁移 UI 风格至 Porsche Engineering 精密工程风。新增 Block 单击弹出、双击详情抽屉、Watch Panel 观测、参数扫描和三层结果导出功能。

## 2. Deliverables

### 2.1 计算层

| File | Lines | Description |
|------|-------|-------------|
| `src/epsloadpath/assemblies/sweep.py` | 63 | WatchItem/SweepConfig 数据模型 + execute_sweep 参数扫描引擎 |

### 2.2 UI 层 — 新增组件

| File | Lines | Description |
|------|-------|-------------|
| `src/epsloadpath/ui/topology.py` | 325 | 交互式 Porsche 风格拓扑图 HTML 生成，含 300ms 单击/双击区分 |
| `src/epsloadpath/ui/block_popup.py` | 100 | 轴承/电机/齿条单击弹出卡片 HTML 生成 |
| `src/epsloadpath/ui/detail_drawer.py` | 208 | 双击详情抽屉内容（输入/Trace/输出/校核 四 tab） |
| `src/epsloadpath/ui/watch_panel.py` | 61 | Watch Panel 状态管理 + HTML 渲染 |
| `src/epsloadpath/ui/sweep.py` | 75 | Plotly 扫描响应曲线 + 参数选择器 |
| `src/epsloadpath/ui/export.py` | 95 | 三层导出（单 Block JSON/MD、Watch CSV） |

### 2.3 UI 层 — 修改文件

| File | Lines | Description |
|------|-------|-------------|
| `src/epsloadpath/ui/app.py` | 677 | 全局 CSS 迁移 Porsche 风格 + 拓扑图/Watch Panel 集成 + 事件处理桩 |
| `src/epsloadpath/ui/viewmodels.py` | 449 | 移除旧拓扑 SVG 依赖，增加 BEARING_WATCH_MAP |

### 2.4 删除文件

| File | Description |
|------|-------------|
| `src/epsloadpath/ui/topology_diagram.py` | 旧静态 SVG 拓扑图，已被 `topology.py` 替代 |

### 2.5 Tests

| File | Lines | Tests |
|------|-------|-------|
| `tests/assemblies/test_sweep.py` | 88 | 3 tests — WatchItem 值提取 + 参数扫描 |
| `tests/ui/test_topology.py` | 38 | 4 tests — block 完整性、数值显示、Porsche 风格、事件脚本 |
| `tests/ui/test_block_popup.py` | 24 | 3 tests — 轴承/电机/齿条弹出卡片 |
| `tests/ui/test_detail_drawer.py` | 38 | 2 tests — tab 结构、公式内容 |
| `tests/ui/test_watch_panel.py` | 50 | 7 tests — 增删刷新清空 + 渲染 |
| `tests/ui/test_sweep_ui.py` | 19 | 2 tests — Plotly 图表生成 |
| `tests/ui/test_export.py` | 32 | 2 tests — JSON/CSV 导出 |

**总计：23 个新增测试，全量 105 个测试全部通过。**

## 3. Commit History

| Commit | Message |
|--------|---------|
| `f0661d7` | feat: add parameter sweep engine with WatchItem and SweepConfig |
| `8663377` | feat: add interactive topology HTML with Porsche Engineering style |
| `b17a8ca` | feat: add block popup card HTML generators |
| `faf78e2` | feat: add detail drawer content builder with tab structure |
| `c50851a` | feat: add three-level export (block JSON/MD, watch CSV) |
| `6970a83` | feat: add Watch Panel state and HTML renderer |
| `1d7a0ec` | refactor: decouple viewmodels from static topology SVG, add bearing watch map |
| `06547e2` | refactor: migrate APP_CSS to Porsche Engineering style |
| `5d61969` | feat: restructure app with interactive topology, watch panel, and event binding |
| `c463c81` | feat: add sweep UI with plotly chart and parameter selection |
| `96fecbb` | refactor: remove deprecated topology_diagram.py, finalize integration |

## 4. Key Technical Decisions

1. **HTML/CSS 方案而非 D3.js/vis.js** — 当前是固定模板拓扑，block 数量和位置已知，不需要自动布局。HTML/CSS 方案无额外 JS 依赖，PyInstaller 打包最简单。
2. **300ms 延迟区分单击/双击** — 浏览器双击必然先触发单击，用计时器避免闪烁。
3. **graph_factory 模式** — 参数扫描每次迭代创建新 graph 实例，避免修改共享状态导致界面数据不一致。
4. **SweepConfig/WatchItem 放 assemblies/ 而非 ui/** — 遵循 CLAUDE.md 层分离规范，计算逻辑不放 UI 层。
5. **轴承作为虚拟展示 Block** — 轴承反力来自轴的求解结果，不拆成独立计算 block。通过 BEARING_WATCH_MAP 映射虚拟 ID 到实际数据路径。
6. **Porsche Engineering 风格全局迁移** — 一次性替换，不保留两套风格并存。零圆角、暖灰底、红色强调色、轴承双圆环符号。

## 5. Known Limitations

1. **事件绑定是桩函数** — `_on_block_click` 和 `_on_block_dblclick` 生成了 HTML 但未通过 NiceGUI 的 JS↔Python 桥接连接到前端。需要手动测试 `ui.run_javascript()` 的集成。
2. **详情抽屉双击未完全集成** — `_on_block_dblclick` 返回 `None`，需要从 graph 结果获取完整的 input_info 才能调用 `build_drawer_content()`。
3. **扫描配置弹窗未实现 NiceGUI dialog** — `build_sweep_param_options` 和 `render_sweep_chart_html` 已就绪，但前端触发和对话框交互还未连接。
4. **505 错误** — 用户运行时遇到 NiceGUI 505 错误，可能是新 import 的模块缺少依赖（plotly）或 app.py 重构引入的运行时问题，待排查。
5. **齿条 Block 缺少数据源** — 齿条在 DAG 中不是独立 block，其推力来自 helical_rack 的输出，弹出卡片的数据提取路径需要在 app.py 中完善。

## 6. Reflection

### What went well
- Subagent-Driven Development 流程高效，11 个 Task 无一需要返工
- Brainstorming → Visual Companion → Spec → Plan 完整流程确保了设计质量
- Porsche Engineering 风格通过浏览器 mockup 快速对齐，避免了后期风格争议
- 计算层和 UI 层严格分离，sweep 逻辑可独立测试

### What could be improved
- Task 7c（app.py 布局重构）仍然过大，包含 CSS 集成 + 布局 + 事件三件事，应进一步拆分
- JS↔Python 事件桥接部分缺少端到端验证，单元测试只验证了 HTML 生成，未验证实际交互
- 应在实施前先跑一次 `python -m epsloadpath.ui.app` 确认基线可启动

### Recurring Issues
- 与上次报告 (2026-03-22-stage1-nicegui-workbench) 相比：app.py 再次成为最大改动文件（677 行），后续应考虑拆分 app.py 的渲染逻辑到独立文件

## 7. Next Steps

| Phase/Item | Scope |
|------------|-------|
| 修复 505 错误 | 排查 NiceGUI 启动时的运行时错误，确保基本可用 |
| JS↔Python 事件桥接 | 连接 `emitEvent` 到 Python 回调，实现真正的单击弹出和双击抽屉 |
| 扫描配置对话框 | NiceGUI dialog 实现，连接 Watch Panel → Sweep → Plotly 图表 |
| 参数表单与拓扑图联动 | 修改参数后重算，拓扑图数值自动刷新 |
| 导出按钮连接 | 在详情抽屉和 Watch Panel 中接入导出逻辑 |
