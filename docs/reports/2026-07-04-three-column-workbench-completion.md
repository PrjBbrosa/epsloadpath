# 三栏联动工作台收口报告

## Summary

完成 remediation A/B/C 之后的三栏联动工作台收口：拓扑单击即时响应、selected/linked 高亮、DualPinionExtras 接入真实 app、右栏摘要/详情、旧 popup/drawer 路径清理。

## Scope

- Task 1 `eb112dc`: `src/epsloadpath/ui/topology.py`, `tests/ui/test_topology.py`
- Task 2 `48e67e6`: `src/epsloadpath/ui/topology_interaction.py`, `tests/ui/test_topology_interaction.py`
- Task 3 `999678c`: `src/epsloadpath/ui/app.py`, `src/epsloadpath/ui/topology_interaction.py`, `tests/ui/test_app_logic.py`
- Task 4 本次收口: `src/epsloadpath/ui/app.py`, `src/epsloadpath/ui/topology_interaction.py`, `tests/ui/test_app_logic.py`, `tests/ui/test_topology_interaction.py`, `docs/reports/2026-07-04-three-column-workbench-completion.md`

## Architecture Decisions

- 真实 UI 输入由 `Stage1Input + DualPinionExtras` 组成，`build_dual_pinion_input(stage1, extras)` 是双小齿轮输入的唯一映射入口。
- `dual_result` 是拓扑数值、右栏详情、摘要卡片和 watch panel 的单一真相源。
- 拓扑交互只保留 `TopologySelectionState.selected_block_id` 和 `linked_group`，不再维护 popup/drawer 双状态。
- 计算块显示完整 `DetailModel.content`；反力节点显示简化关键量，并从源 block 反力端口生成 pinnable watch item。
- 拓扑不再区分单击/双击，click 即时派发；旧 popup/drawer 渲染函数、active model API 和旧 app 内部 `_build_dual_pinion_input` 已删除。

## Verification

- `git grep -n "POPUP_ANCHORS\|build_dual_popup_model\|_build_dual_pinion_input\|popup_block_id\|drawer_block_id\|reduce_topology_event\|_topoClickTimer\|setTimeout\|dblclick" -- src/epsloadpath/ui`: 无输出。
- `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/ -q`: 81 passed。
- `PYTHONPATH=src .venv/bin/python -m pytest tests/ -q`: 224 passed。
- `git diff --check`: 无输出。
- UI smoke: `PYTHONPATH=src .venv/bin/python -m epsloadpath.ui.app` 启动并输出 `NiceGUI ready to go on http://127.0.0.1:8080`；随后由验证脚本主动终止进程。

## Remaining Work

- 窄屏响应式只保留基础滚动，不做完整移动端体验。
- `Stage1WorkbenchView` 仍保留给既有 viewmodel 测试和后续兼容。
- 轴承寿命 block 未接入反力节点详情。
