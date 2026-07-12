# 批次3A 画布与导航验收报告

日期：2026-07-12
分支：`codex/stage3a-canvas-navigation`

> 文件名修订：原文件名为 `2026-07-11-…`，与内文「日期：2026-07-12」不一致。经核查该报告对应验收提交（`docs: record stage3a acceptance`）的真实提交日期为 2026-07-12，故以真实验收日期统一为 `2026-07-12-…`。

## Summary

已完成画布 Watch 探针、轴详图下钻、统一快捷键与 Ctrl/⌘+K 命令面板；所有状态变更经现有 NiceGUI bridge 回到服务端，真实浏览器与完整测试集均通过。

## Scope

- `src/epsloadpath/ui/topology_interaction.py`
  - 扩展 `TopologySelectionState`，加入轴详图 `view_mode/detail_block_id`。
  - 增加轴块白名单和基于当前 `TopologyScene` 的命令面板候选。
- `src/epsloadpath/ui/topology.py`
  - click/dblclick 互斥仲裁。
  - 生成按 `WatchItem.block_id` 定位、堆叠、避让相邻节点且 HTML 转义的画布探针。
- `src/epsloadpath/ui/workbench_layout.py`
  - 统一键盘路由，增加 `+`、`-`、Esc 和 Ctrl/⌘+K。
  - 新增命令面板当前 DOM 控制器。
- `src/epsloadpath/ui/app.py`
  - 中栏轴详图和面包屑、探针接线、命令面板 DOM 与 refresh-safe bridge。
- `tests/ui/test_app_logic.py`、`tests/ui/test_app_smoke.py`、`tests/ui/test_topology.py`、`tests/ui/test_topology_interaction.py`、`tests/ui/test_workbench_layout.py`
  - 覆盖双击仲裁、下钻、探针布局/转义、候选来源、键盘和命令面板契约。

## Architecture Decisions

- 双击采用每个 block 独立的 220 ms click timer；`dblclick` 清除 timer 后才派发，防止 NiceGUI refresh 先吞掉双击。
- 轴详图由唯一的 `.col-mid` 容器承载；原选中即内联的 `shaftbox` 已移除。通用 bridge 保留在中栏之外，故详情模式的 Esc 仍可返回。
- 探针位于 `.topology-zoom-content`，使用世界坐标，随 Stage 2 单一矩阵变换；水平轴优先上方、竖直轴优先侧边，并以 node rect 碰撞检查避开邻块。
- 键盘路由优先级为命令面板 → Ctrl/⌘+K → 输入旁路 → 视口/选择态；palette 的 Esc 只关闭 palette，不下传为选择态 Esc。
- palette 先调用 `__epsCenterOnNode`，再派发服务端选择事件；Stage 2 的 `centerNodeId` intent 因此会被下一次 refresh 重放。服务端选择不复用普通点击的 toggle 语义，并校验 `SELECTABLE_BLOCKS`。

## Verification

| 阶段 | 结果 |
|---|---|
| Task 1 focused | `62 passed` |
| Task 1 全量 | `309 passed` |
| Task 2 focused | `38 passed` |
| Task 2 全量 | `310 passed` |
| Task 3 focused | `32 passed` |
| Task 3 全量 | `312 passed` |
| Task 4 focused | `79 passed` |
| Task 4 全量/收尾 | `315 passed` |

真实浏览器（headed Chromium，`PYTHONPATH=src ... -m epsloadpath.ui.app`）验证：

- 双击蜗杆轴进入详图；面包屑返回和裸 Esc 都能回拓扑并保留选中。齿条双击保持拓扑视图且不改变已选轴块。
- 固定蜗杆轴左右反力后，画布出现同块两行探针（`0.00`、`-2,985.6`），Watch dock 与画布值一致。
- 键盘 `+` 从 100% 到 125%，`-` 从 125% 回 100%，`F` 回 fit；文本输入框聚焦时 `F` 被正常输入而不触发 fit。
- Ctrl+K 可从输入框焦点打开；输入“蜗杆”仅筛出当前 scene 的“蜗杆轴/蜗杆蜗轮副”，ArrowDown + Enter 选择后 `centerNodeId="worm_mesh"` 在 refresh 后仍保留。随后重新计算后 Ctrl+K 仍可正常打开。
- palette Esc 关闭浮层而不取消 `worm_mesh` 选中。
- 浏览器控制台为 `0 errors / 0 warnings`。

## Task Commits

1. `b6d384f feat: add shaft detail selection events`
2. `e230394 feat: add shaft detail navigation view`
3. `272a923 feat: add canvas watch probes`
4. `46ef2e5 feat: add command palette navigation`

## Remaining Work

- 批次 3B（工况、Sweep、诊断与 `.epsmodel`）尚未实施。
- 本次为 macOS Web 模式验证；Windows/pywebview 打包环境需单独验收。
- 浏览器输入旁路检查期间，点击“恢复示例参数”后已获得“已重新计算”状态，但已编辑的轴承名称文本框仍显示旧文本；该现象不属于 3A 范围，建议在后续表单状态同步专项中复核。
