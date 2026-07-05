# Workbench Layout Redesign

## Summary

完成 Stage1 工作台布局重构：左侧模块树/输入、中央拓扑与轴系示意、右侧详情、底部 Watch/Sweep/Export dock 已按新 spec 接线，并通过单测与真实浏览器验证。

## Scope

- `docs/superpowers/specs/2026-07-05-workbench-layout-redesign-design.md`
- `docs/superpowers/plans/2026-07-05-workbench-layout-redesign.md`
- `src/epsloadpath/ui/app.py`
- `src/epsloadpath/ui/module_tree.py`
- `src/epsloadpath/ui/shaft_layout_map.py`
- `src/epsloadpath/ui/sweep.py`
- `src/epsloadpath/ui/topology.py`
- `src/epsloadpath/ui/workbench_layout.py`
- `tests/ui/test_app_logic.py`
- `tests/ui/test_app_smoke.py`
- `tests/ui/test_module_tree.py`
- `tests/ui/test_shaft_layout_map.py`
- `tests/ui/test_sweep_ui.py`
- `tests/ui/test_topology.py`
- `tests/ui/test_workbench_layout.py`

## Architecture Decisions

- 将左侧模块树、工作台布局脚本、shaft layout map 拆成独立 UI helper，避免继续把所有 HTML/JS 堆在 `app.py`。
- 左侧模块树统一使用 `data-tree-block`，由单一 document-level bridge 转发到 NiceGUI `on_select_block`，避免刷新后绑定到旧 hidden bridge。
- 拓扑缩放拆成 fit scale 与 user scale：拓扑模块只负责计算 fit scale，workbench layout 负责最终 `--topology-scale`、frame 尺寸与 localStorage 恢复。
- shaft SVG 与 topology HTML 放在同一个 `.topology-zoom-content` 缩放层，避免拓扑缩放后示意图漂移。
- Sweep 图表改成无脚本的内联 SVG，避免 NiceGUI `ui.html.set_content()` 拒绝 Plotly `<script>`。
- 1100px 以下切到自然文档流堆叠，取消桌面内部滚动/拖拽假设，避免 dock 与 transform 内容重叠。

## Verification

- `PYTHONPATH=src /Users/donghang/Documents/Codex/EPSLoadPath/.venv/bin/python -m pytest tests/ -q`
  - `250 passed in 1.39s`
- `git diff --check`
  - passed, no output
- Playwright live smoke on `http://127.0.0.1:8081`
  - 1440x900: topology scale `0.73125`, shaft SVG present, no visible overlap.
  - 1920x1080: topology scale `1`, no horizontal overflow.
  - 1024x768: columns stack to full width, no horizontal overflow, dock/right tab state restores after reload.
  - Module tree selects `蜗杆轴`; right panel tabs switch and persist.
  - Pin adds `worm_shaft.left_reaction.force_x_N` to Watch; Unpin removes it.
  - Sweep executes and renders `.sweep-svg-chart svg` without `<script>` or server error.
  - Export downloads `worm_shaft.md`, `worm_shaft.json`, and `watch.csv`.
  - Browser console warnings/errors: 0.

## Remaining Work

- 左栏在窄视口已稳定堆叠；若后续要进一步提升操作效率，可把“模块树/输入”做成左栏内部 tab，减少长列表滚动。
