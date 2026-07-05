# 工作台布局与交互二轮打磨报告

## Summary

按截图反馈完成 EPS Stage1 Workbench 二轮布局打磨：底部分析区可纵向扩展，中央拓扑可居中和拖拽平移，左侧模块树支持路径分组折叠，左右栏分隔条可见且可拖拽，关键拓扑文字与数值间距放宽。

## Scope

- `docs/superpowers/specs/2026-07-05-workbench-layout-polish-design.md`
- `docs/superpowers/plans/2026-07-05-workbench-layout-polish.md`
- `src/epsloadpath/ui/app.py`
- `src/epsloadpath/ui/workbench_layout.py`
- `src/epsloadpath/ui/module_tree.py`
- `src/epsloadpath/ui/topology.py`
- `tests/ui/test_app_logic.py`
- `tests/ui/test_workbench_layout.py`
- `tests/ui/test_module_tree.py`
- `tests/ui/test_topology.py`

## Architecture Decisions

- 保持 `WorkbenchState`、计算链和模块 schema 不变，本轮只调整 HTML/CSS/JS 视图层。
- `.stage1-shell` 改为页面自然纵向流，底部 dock 使用 `--dock-height` 和 pointer resize，超出视口时交给浏览器主滚动条。
- 拓扑画布默认保持 100% 自然尺寸，1440 宽度下保留横向滚动范围；宽屏无溢出时通过 `.topology-scale-frame { margin-inline: auto; }` 做几何居中。
- `updateTopologyScaleFrame()` 在 `requestAnimationFrame` 后执行默认居中，避免 frame 宽高刚写入时 scroll range 尚未生效。
- 模块树由平铺列表改为 `input`、`assist`、`output` 三个可折叠 group，active group 强制展开并写入 `localStorage`。
- 拓扑卡片拆出 title band 和 metric band，metric band 顶部增加 8px 间距，避免截图中标题、英文标签、数值贴得过紧。
- 左右 gutter 加宽到 12px 并增加 grip、hover/active 反馈，拖拽宽度写入 `localStorage`。

## Verification

- `PYTHONPATH=src .venv/bin/python -m pytest tests/ui -q`
  - 结果：`120 passed in 1.67s`
- `PYTHONPATH=src .venv/bin/python -m pytest tests/ -q`
  - 结果：`265 passed in 1.54s`
- `git diff --check`
  - 结果：无输出
- Playwright CLI 浏览器 smoke，服务地址 `http://127.0.0.1:8080`
  - 1440x900 默认态：`docH=1450`，`dock=420`，拓扑 `scroll=176/176`，模块树默认仅展开 `input`
  - 左右 gutter：左栏 `300->401`，右栏 `400->501`，刷新后持久化为 `401/501`
  - 拓扑空白拖拽：`scrollLeft` 变化 `277`
  - 拓扑 block 点击：可见 block 点击后进入 `data-selected="1"`
  - 关键节点间距：`input_pinion_shaft=8px`，`worm_shaft=8px`，`rack=8px`
  - dock 顶边拖拽：`420->520`
  - 1920x1080 宽屏：中栏 `922px`，frame 几何中心偏差 `0`，滚动居中 `37/37`
  - SWEEP 执行：frame `392px`，SVG chart 已生成
  - Console：`Errors=0, Warnings=0`

## Agent Execution Notes

- 按 plan 拆分为页面/dock、拓扑 pan/center、模块树折叠、拓扑排版、resize gutter、最终浏览器 smoke 六个执行段。
- 每个实现段均安排独立 agent 实施，并安排 spec review 与 quality review；review 中发现的 dock resize 方向、pointer cleanup、active group 持久化、宽屏无溢出居中等问题均已回补。
- 最终只读 review 指出宽屏非溢出态居中缺口后，追加 `a65c741 fix: center topology canvas after layout settles` 修复并重新完成浏览器验收。

## Remaining Work

- 当前浏览器 smoke 以人工执行命令记录在报告中，尚未固化为可重复 pytest/Playwright 测试文件。
- 本轮未处理未跟踪的本地环境文件，例如 `.venv/`、`.playwright-cli/`、`.DS_Store`、本地 `AGENTS.md`。
