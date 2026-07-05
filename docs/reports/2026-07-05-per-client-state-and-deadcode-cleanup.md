# Per-client 状态隔离与 Stage1 死链清理

## Summary

在 Codex 修复（commit 9c56886）之上，处理 review 剩余的 #9 多标签状态污染，补齐几个次级 UI 项，并清除 Stage1 双求解死链。全量 231 测试通过，关键改动经 Playwright 实测。

## Scope

- `src/epsloadpath/ui/app.py`：per-client 状态、错误横幅置顶、门卫改判、删 Stage1 求解与字段
- `src/epsloadpath/ui/topology.py`：新增 driver_input 节点与连线
- `src/epsloadpath/ui/topology_interaction.py`：删 build_stage1_block_results/static_inputs、孤儿 import
- `src/epsloadpath/schemas/outputs.py`：删死 schema BeltDriveResult/RackSolveResult
- 删除：`src/epsloadpath/ui/viewmodels.py`、`tests/ui/test_viewmodels.py`
- `tests/ui/test_app_smoke.py`：断言改用 dual_result

## Changes

1. **#9 per-client 状态隔离**：`state_holder` 与 `@ui.refreshable render` 从 `main()` 作用域内移进 `@ui.page` 函数体，每个浏览器连接独立持有 `WorkbenchState`。实测：新标签页加载为干净基线（不再继承上个标签的输入值与选中态）。
2. **#7 错误横幅置顶**：校验/计算失败的 `error-banner` 从左栏底部移到顶栏（hero）下方，无需滚动即可看到失败原因。
3. **driver_input 拓扑节点**：拓扑左路顶部新增「驾驶员输入 DRIVER」卡片 + 连线。实测：可点击出右栏详情、左栏「驾驶员输入」组联动高亮、摘要卡「输入驱动」点击后中栏有选中反馈（此前点击无任何反馈）。
4. **Stage1 双求解死链清除**：三栏迁移后 `state.view` 仅作门卫、`state.result` 仅作非空标志，Stage1 求解链每次重算白跑一遍。本轮：门卫改判 `dual_result`；删除 `WorkbenchState.result/view` 字段、`calculate_stage1_assembly`/`build_stage1_workbench_view` 调用、`viewmodels.py` 整个模块、`build_stage1_block_results`/`build_stage1_static_inputs` 函数、死 schema `BeltDriveResult`/`RackSolveResult`。消除双求解性能浪费与双真相源。
5. **附带清理**：删本轮产生的孤儿 import（TraceStep），修正 `field` 遮蔽 `dataclasses.field`。

## Verification

- `PYTHONPATH=src pytest tests/ -q`：231 passed。
- Playwright 实测（headless）：per-client 隔离、driver 节点全链、错误置顶、拓扑完整可见（加节点后 canvas 仍不溢出）、选中/联动/输出区 Pin/loads 索引回归全部通过，无 JS 错误。
- 附带确认：输出区数值已由 `_format_scalar` 格式化为 `,.2f`（此前全精度浮点问题随 Codex 输出区 Pin 修复一并解决）。

## Remaining Work

- 未做的次级项（低优先，留后续）：双击块选中→取消的闪烁抑制；`input_pinion_support` 表单只读（功能扩展非 bug）；圆角/阴影全局对齐 Porsche 直角规范；`detail_drawer.py`/`sweep.py`/`watch_panel.py` 的预存 pyflakes 小问题（unused import、f-string 占位）。
- `RackConfig.tie_rod_left/right_position_u_mm` 死字段（remediation P13）仍在，建议随 schema 下次改动一并删。
- 多啮合载荷叠加隐含的「啮合点对置/小齿轮平行」安装相位假设仍未在 assumptions 中显式声明（review 中等项，属建模范围）。
