# 工作台 Review Remediation 设计

- 日期: 2026-07-06
- 状态: 待实施
- 前置: `docs/reports/2026-07-06-codex-layout-review.md`(本文修复该 review 的 F1/F2/F4/F6/F8/F9)
- 相关: `docs/superpowers/specs/2026-07-05-workbench-layout-redesign-design.md`、`docs/superpowers/specs/2026-07-05-workbench-layout-polish-design.md`

---

## 1. 背景

`2026-07-06` 的离屏 review 确认布局重构实现质量高、可交付,但列出 9 项改进点。本轮只做**低风险收口**:修复有功能风险与整洁性问题的项,其余按工程性价比显式暂缓。不改布局结构、不改计算链。

## 2. 范围决策

### 本轮修复
| 编号 | 问题 | 严重度 | 决策 |
|---|---|---|---|
| F2 | Sweep 无错误处理,求解失败裸抛卡住 | 中 | `_run_sweep` 包 try/except,失败写 status;不再让异常穿透回调 |
| F1 | `build_dock_shell_html` 生产死码(结果被丢弃)却有测试守护 | 低 | **删除**该函数、其导入、丢弃调用与对应测试 |
| F4 | 无选中时左树仍标 `ACTIVE`,与"右栏 SUMMARY"信号冲突 | 低 | 仅当真有选中块时其所在组标 ACTIVE;无选中时默认展开 input 但不标 ACTIVE |
| F6 | 缩放"100%"语义为"适配"而非 1:1,易误解 | 低 | 缩放区加 `title` 说明("100% = 适配视图") |
| F9 | 空 Watch 仍可导出近空 CSV | 低 | 无 Pin 项时"导出 Watch CSV"按钮禁用 |
| F8 | redesign spec 的栏宽/滚动条款与实现(polish)不一致 | 文档 | 回填 redesign spec 尺寸/滚动条款,指向 polish spec |

### 本轮暂缓(附理由,记录备案)
| 编号 | 问题 | 暂缓理由 |
|---|---|---|
| F3 | Sweep 参数选项每次刷新重建图 | 重建的是微型内存 DAG,单次用户操作触发一次,开销可忽略;拆分"静态标签缓存 + 运行时读 current"会引入与 `_static_inputs` 结构耦合的额外代码,重构成本 > 收益。若后续图规模显著增大再做。 |
| F5 | 首屏多数模块藏在折叠分组 | 中栏拓扑始终显示全部块且可点、点块自动展开其组,已构成主导航路径;改回"默认全展开"会重新引入被 polish 明确否定的"左栏长条"。保持现状。 |
| F7 | 平移意图标志与程序化居中的 setTimeout 竞态 | 浏览器事件循环下 scroll 事件(渲染前微任务级)先于 `setTimeout(0)`(宏任务)触发,`programmaticCentering` 复位时机实际安全;review 与 smoke 均未观察到误居中。列为机会性加固,不在本轮。 |

## 3. 详细改动

### 3.1 F2 · Sweep 失败优雅处理
- 位置: `src/epsloadpath/ui/app.py` `_run_sweep`(约 `1271`)。
- 现状: `df = execute_sweep(graph_factory, config)` 无保护;失败异常穿透 NiceGUI 回调,`status` 不更新。
- 改法: 用 `try/except Exception as exc` 包裹 `execute_sweep` 及其后的 `chart_box.set_content`/`status.set_text`;失败时 `status.set_text(f"扫描失败:{exc}")` 并保留图表占位不变。
- `_sweep_bounds` 保持 ±50%(current>0 时 start 恒为 `0.5*current`>0;current=0 → (-1,1),对位置/扭矩等允许负值的量安全)。不额外改边界。

### 3.2 F1 · 删除死码 `build_dock_shell_html`
- 删除 `src/epsloadpath/ui/workbench_layout.py` 中 `build_dock_shell_html`(约 `21-46`)。
- 删除 `src/epsloadpath/ui/app.py` 顶部对它的导入与 `_render_dock` 中 `_ = build_dock_shell_html(...)` 丢弃调用及相邻注释(约 `1236-1237`)。
- 删除 `tests/ui/test_workbench_layout.py` 的导入项与 `test_dock_shell_marks_active_tab_and_panels`(约 `2`、`18-27`)。
- dock 由原生 NiceGUI 元素手工渲染,删除后行为不变。

### 3.3 F4 · 无选中不标 ACTIVE
- 位置: `src/epsloadpath/ui/module_tree.py` `build_module_tree_html` / `_group_status`。
- 现状: `active_group = _group_for_block(None)` 恒得 `"input"`,无选中时 input 仍标 `ACTIVE` 且 `data-tree-active="1"`。
- 改法: 引入 `has_selection = selected_block_id is not None`。
  - **状态标签**: 仅 `has_selection and key == active_group` 时返回 `ACTIVE`;否则按有无值返回 `SOLVED`/`IDLE`。
  - **默认展开**: 无选中时仍展开 `input`(保持 polish 5.4),但不加 `data-tree-active="1"`(不强制锁定,用户可折叠)。
- 语义: 只有真正选中某块时,其所在路径组才 ACTIVE + 强制展开。

### 3.4 F6 · 缩放语义提示
- 位置: `src/epsloadpath/ui/workbench_layout.py` `build_zoom_toolbar_html`。
- 改法: 给缩放区(或 `topo-zoom-level`/reset 按钮)加 `title="100% = 适配视图,非 1:1 像素"`,消除"100%"字面误解。纯提示,不改缩放逻辑。

### 3.5 F9 · 空 Watch 禁用导出
- 位置: `src/epsloadpath/ui/app.py` `_render_dock` 导出区(约 `1354`)。
- 改法: 无 Pin 项(`not state.watch_state.current_values`,或 `not state.watch_state.items`)时,"导出 Watch CSV"按钮 `.props("disable")`(或 NiceGUI 等效禁用)。有项时正常可点。

### 3.6 F8 · 回填 redesign spec 文档
- 位置: `docs/superpowers/specs/2026-07-05-workbench-layout-redesign-design.md`。
- 改法: 在其"尺寸规格"与"目标/约束"处补注:栏宽实际区间 `左 220-420 / 右 320-520`、页面改为可纵向滚动、dock 默认 420(可拖 720),并注明"以 `2026-07-05-workbench-layout-polish-design.md` 为准"。不改实现,仅文档对齐。

## 4. 验收标准

- **F2**: 构造一次必失败的扫描(或 mock `execute_sweep` 抛异常),`_run_sweep` 不抛出,status 显示"扫描失败";正常扫描仍出曲线。
- **F1**: `grep build_dock_shell_html src/ tests/` 无结果;`pytest tests/ui -q` 全绿;UI smoke dock 三标签/收起/Sweep/导出不回退。
- **F4**: 无选中时 `build_module_tree_html(selected_block_id=None, ...)` 输出不含 `ACTIVE`、不含 `data-tree-active="1"`;选中某块时其组含 `ACTIVE`。
- **F6**: 缩放工具条 HTML 含 `title=` 说明串。
- **F9**: 空 Watch 时导出 CSV 按钮带禁用属性;有 Pin 项时不禁用。
- **F8**: redesign spec 含更新后的栏宽/滚动条款并指向 polish spec。
- 全量 `pytest tests/ -q` 全绿;浏览器 smoke 0 error。

## 5. 非目标

- 不改布局结构、三栏/dock 骨架、缩放/平移/拖拽机制。
- 不改计算链、schema、求解器。
- 不处理 F3/F5/F7(见 §2 暂缓理由)。
