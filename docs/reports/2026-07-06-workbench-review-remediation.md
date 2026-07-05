# Workbench Review Remediation

- 日期: 2026-07-06
- 分支: `codex/workbench-review-remediation-20260706`

## Summary

收口 `2026-07-06` 工作台布局 review 的 F1/F2/F4/F6/F8/F9：删除未使用 dock shell 死码、让 Sweep 失败优雅降级、修正左树 ACTIVE 语义、补充缩放提示、禁用空 Watch CSV 导出，并同步 redesign spec 与 polish 后的实现尺寸。

## Scope

- `src/epsloadpath/ui/app.py`
- `src/epsloadpath/ui/workbench_layout.py`
- `src/epsloadpath/ui/module_tree.py`
- `tests/ui/test_app_logic.py`
- `tests/ui/test_app_smoke.py`
- `tests/ui/test_module_tree.py`
- `tests/ui/test_workbench_layout.py`
- `docs/superpowers/specs/2026-07-05-workbench-layout-redesign-design.md`

## Architecture Decisions

- 保持现有三栏 + dock 布局与 NiceGUI 原生按钮渲染方式，不重新引入 HTML dock shell。
- Sweep 执行通过 `_run_sweep_safely` 包装：UI 回调不再裸抛异常，失败时保留原图表区域并更新状态文案。
- 左树把“默认展开分组”和“真实选中分组”拆开：无选中时仍展开输入路径，但不显示 `ACTIVE`。
- 空 Watch CSV 导出用 `_watch_export_disabled` 做纯函数判断，便于单测覆盖闭包外的行为。
- F3/F5/F7 本轮按 spec 暂缓：分别属于低收益性能优化、已由拓扑主导航缓解的可发现性问题、未复现的边缘竞态。

## Verification

- `git grep -n "build_dock_shell_html" -- src tests` 无输出。
- `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_workbench_layout.py tests/ui/test_module_tree.py tests/ui/test_app_logic.py -q` -> `44 passed`。
- `PYTHONPATH=src .venv/bin/python -m pytest tests/ui/test_app_smoke.py::test_dock_render_wires_sweep_to_dual_pinion_graph -v` -> `1 passed`。
- `PYTHONPATH=src .venv/bin/python -m pytest tests/ -q` -> `269 passed`。
- `git diff --check` 无输出。
- NiceGUI smoke: `PYTHONPATH=src .venv/bin/python -m epsloadpath.ui.app` 启动到 `http://127.0.0.1:8080`。
- Playwright CLI smoke: 首屏左树无 `ACTIVE`、缩放百分比有“适配视图” title、空 Watch 时 `导出 Watch CSV` disabled、Pin 后 CSV 导出恢复可点、Sweep 正常生成“参数扫描曲线”。
- Python Playwright + system Chrome smoke: 同上关键断言通过，`browser_smoke_errors=0`。
- in-app Browser 本轮不可用：`agent.browsers.list()` 返回空列表，因此使用本地 Playwright/Chrome 作为页面级验证。

## Remaining Work

- F3: Sweep 参数选项缓存，后续图规模增大时再做。
- F5: 首屏折叠分组的可发现性继续观察，目前拓扑点击会自动展开对应路径。
- F7: 程序化居中与平移意图的竞态可作为机会性加固项。
