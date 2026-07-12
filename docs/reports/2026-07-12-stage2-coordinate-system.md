# 批次2 坐标系统重构验收报告

日期：2026-07-12
分支：`codex/stage2-coordinate-system`

> 文件名修订：原文件名为 `2026-07-11-…`，与内文「日期：2026-07-12」不一致。经核查该报告对应验收提交（`docs: record stage2 coordinate-system acceptance` 及后续修复）的真实提交日期均为 2026-07-12，故以真实验收日期统一为 `2026-07-12-…`。

## Summary

已完成 TopologyScene 世界坐标迁移、矩阵视口、SVG 导出、轴局部坐标系和轴承校核 warnings 上抛；复审后补齐轴详情 warning、跨 refresh 定位 intent 与 resize 世界中心保持，全量测试 308 通过。

## Scope

- 新增 `ui/topology_model.py`：不可变 scene/端口/边模型、严格校验、锚点解析、JSON round-trip 与双小齿轮内置 scene。
- 改造 `ui/topology.py`：节点矩形和 18 条连线均由 scene/port anchor 派生，移除旧手写布局常量；新增三根轴的局部 `x` 轴向指示。
- 改造 `ui/workbench_layout.py` 与 `ui/app.py`：矩阵状态 `{k, tx, ty, kFit}` 替代 CSS scale/scroll hack，支持光标缩放、平移、fit、`F` 键、按钮、DOM refresh 重绑和 `__epsCenterOnNode`。
- 新增 `ui/topology_svg_export.py` 和导出按钮：输出不含 `foreignObject` 的独立 SVG，文本做 XML 转义。
- 新增轴局部系说明、tooltip 和文档 `docs/formulas/shaft-local-frames.md`。
- `BearingSpec` 新增可选 `designation`；默认蜗杆/助力轴 4 个轴承使用 `6205`，输入小齿轮轴留空；UI 调用既有 `BearingBlock` 推导 S0/L10h，并将轴承 warning 上抛到承载轴。
- 复审修复：上抛的轴承 warning 同时进入承载轴 `DetailModel.check_warnings`，在“校核报警”tab 保留 `BRG·L/R/U` 来源。
- 复审修复：`__epsCenterOnNode` 写入显式 `centerNodeId` intent，下一次 NiceGUI refresh 在当前 DOM 重放定位；用户 zoom、pan、fit 或居中才清除该 intent。
- 复审修复：矩阵状态记录上一次 viewport 尺寸；非 fit 视图 resize 时以旧 viewport 的 world center 反解新 `tx/ty`。

## Architecture Decisions

- 保持 HTML 卡片渲染，视口仅对 `.topology-zoom-content` 应用单一 `translate(...) scale(...)`，避免 `foreignObject` 兼容风险。
- scene 校验拒绝弱类型 JSON：重复 node/port/edge、悬空端口、非法枚举、越界 offset、非有限数、非正尺寸及非 bool `vertical` 均显式报错。
- 18 条连线端点由 anchor 唯一生成，已与批次1端点基准逐条一致。
- NiceGUI refresh 以当前 `.topology-scroll-area` 实例的 `data-eps-viewport-bound` 防重绑；不使用捕获旧 DOM 的全局一次性布尔门闩。
- 蜗杆轴 L10h 仅在实际 `motor.output_speed_rpm > 0` 时计算；默认 UI 静态工况显示“静态工况无寿命小时数”，助力轴因当前 graph 无转速传播显示“当前模型无轴转速”。

## Verification

### 自动化

| 阶段 | focused / full 结果 |
|---|---|
| Task 1 | scene 模型 8 passed；全量 293 passed |
| Task 2 | scene 模型 10 passed；全量 295 passed |
| Task 3 | scene 模型 12 passed；全量 297 passed |
| Task 4 | 全量 297 passed |
| Task 5 | topology 29 passed；全量 299 passed |
| Task 6 | workbench/topology 43 passed；全量 297 passed |
| Task 7 | workbench 15 passed；全量 298 passed |
| Task 8 | SVG/app smoke 7 passed；全量 300 passed |
| Task 9 | topology/interaction 48 passed；全量 302 passed |
| Task 10 | interaction/presets 22 passed；全量 305 passed |
| 复审 P1 | interaction/workbench 38 passed；全量 308 passed |
| 收尾 | `.venv/bin/python -m pytest tests/ -q`：308 passed；`git diff --check` 通过 |

额外覆盖：XML 解析、`&<>` 文本转义、默认型号映射、正转速 L10h、静态/无速度源 N/A、真实 `motor_torque_Nm=200` 时 `S0=0.39 < 1.0` 且 warning 上抛。

### 真实浏览器冒烟

使用 `PYTHONPATH=src /Users/donghang/Documents/Codex/EPSloadPath/.venv/bin/python -m epsloadpath.ui.app` 启动 NiceGUI，并用 headed Chromium 检查：

- `+` 将视口从 100% 调至 125%，`F` 恢复至 100%；服务端 selection refresh 后新渲染的 `+` 仍能调至 125%，证明当前 DOM 实例已重新绑定。
- 双击空白、重置、居中与拖拽平移均通过真实事件路径执行；浏览器 reload 后默认回 fit。
- 三个 `x 轴向` 指示可见；蜗杆轴详情显示局部系说明；`Fx/Fy/Fz` 均带局部系 tooltip。
- `BRG·L` 详情显示 `S0=7.77` 和 `L10h=—（静态工况无寿命小时数）`；助力轴的无速度源 N/A 已由单元测试覆盖。
- 表单将真实 `torque_input_Nm` 改为 200 后重新计算，蜗杆轴和助力小齿轮轴出现黄色 `!` 徽章；随后已点“恢复示例参数”。
- “导出拓扑 SVG”实际触发下载；下载文件可被 XML 解析，根为 SVG，含 9 条 load-arrow 连线。
- 浏览器控制台：0 errors、0 warnings。
- 复审浏览器检查：调用 `__epsCenterOnNode("rack")` 后触发 selection refresh，intent 仍为 `rack`，且 rack 中心相对视口中心为 `dx=0, dy=0`；用户放大后将 viewport 从 `368×824` 调整至 `608×824`，world center 保持 `(485, 508.5714)`。

浏览器截图、下载的 SVG 和 Playwright session 文件均为验收临时产物，已在提交前清理，未纳入版本控制。

## Task Commits

1. `ed46be0 feat: add topology scene model and anchor resolution`
2. `dd2fa96 feat: add topology scene JSON serialization and validation`
3. `41402f3 feat: define dual-pinion topology scene and endpoint parity`
4. `8443874 refactor: derive topology node coordinates from scene`
5. `87ac678 refactor: generate topology connections from port anchors`
6. `adf7282 feat: add matrix viewport with cursor-centered zoom`
7. `82d3a80 feat: bind F key to fit topology viewport`
8. `2b21b7c feat: export topology as standalone SVG`
9. `7757763 feat: expose local shaft coordinate frames`
10. `03cc75b feat: derive bearing checks and roll warnings to shafts`
11. 本次复审修复提交：轴详情 warning、refresh 定位 intent、resize world-center 保持和验收报告修正。

## Remaining Work

- 批次3A 可直接使用 `window.__epsCenterOnNode`、scene JSON 与当前 viewport 契约实现探针、下钻和命令面板。
- 轴承参数库中的 `6205` 仍标记为 draft/通用样本；真实车型应在工程审核后替换为已核准型号和数据。
- 本次验证为 macOS Web 模式；Windows/pywebview 打包链路仍需在对应运行环境单独验收。
