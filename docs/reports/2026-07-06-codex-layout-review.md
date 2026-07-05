# Codex 工作台布局重构实现 · Review 分析报告

- 日期: 2026-07-06
- 审阅对象: `5de4cbe..HEAD`(Codex 12 个提交,约 +3400 行)
- 审阅方法: 静态代码走查 + 离屏 Playwright 真机驱动(1920×1080 / 1440×900,无头 chromium)
- 结论: **实现质量高、可交付**。redesign plan 全部落地,并额外做了一轮 polish(页面可纵向滚动、拓扑 drag-to-pan/居中、可折叠路径分组、显性分隔条)。发现 9 项可改进点,**无阻断性缺陷**;最高为 1 项中等(Sweep 缺错误处理)。

---

## 1. 交付范围

Codex 实现了 `2026-07-05-workbench-layout-redesign` plan,并在其上追加 `2026-07-05-workbench-layout-polish` 一轮打磨:

- 新增 `workbench_layout.py`(469 行,客户端视图态脚本 + dock/工具条 HTML + 树/unpin 桥接)、`module_tree.py`(可折叠路径分组树)、`shaft_layout_map.py`(与 plan 一致)。
- `app.py` +926 行:全宽三栏 flex + 底部 dock 装配、左栏树+上下文输入、右栏只读标签、拓扑缩放/平移/轴图内嵌、Sweep/导出接线、Watch 迁 dock。
- `topology.py` +179、`sweep.py` +141。
- 测试:`test_workbench_layout.py` / `test_module_tree.py` / `test_shaft_layout_map.py` 新增,`test_app_logic/smoke/topology/sweep_ui` 更新。

**测试基线**: `pytest tests/ -q` → **265 passed**。**浏览器控制台**: 全流程 **0 error / 0 warning**。

## 2. 离屏验证结果(逐条核对验收标准)

| 验收项 | 结果 | 证据 |
|---|---|---|
| 全宽无留白(1920 & 1440) | ✅ | 右栏右缘距视口 36px;dock 满宽;中栏随窗宽吸收 |
| 三栏 + 可拖拽分隔条(12px+grip) | ✅ | 拖左 handle 栏宽 300→390(delta 90,受 220-420 约束) |
| 拓扑缩放/平移/居中 | ✅ | zoom 100%→130%;drag-pan 生效;`居中`按钮回中 |
| 选中轴内嵌受力图 | ✅ | worm_shaft 出现 FLT△/WG↓/FIX▲ SVG;worm_mesh 不出现 |
| 左树折叠分组 + active 自动展开 | ✅ | 初始仅"输入路径"展开;选 worm_shaft→"助力路径"自动展开高亮 |
| 上下文输入(仅选中块) | ✅ | 选 worm_shaft→左下"蜗杆轴支承";无长条全量表单 |
| 右栏只读三标签切换 | ✅ | worm_mesh 三标签可见,点"公式代入"→active panel=trace |
| 反力节点简化(无标签页) | ✅(设计) | brg_worm_L `content=False`,右栏仅关键量 |
| dock 三标签 + 收起 | ✅ | Watch/Sweep/导出切换;`收起`折叠成标题条 |
| Sweep 执行出曲线 | ✅ | Plotly 3 序列曲线渲染(motor/worm_mesh/rack) |
| 导出三按钮 | ✅ | 导出 Markdown / JSON / Watch CSV |
| Pin→dock Watch→Unpin 闭环 | ✅ | Pin→dock 出现 `worm_mesh.T_out`;Unpin→清空(自定义 JS 桥有效) |
| 拓扑块点击联动 | ✅ | 点 driver_input→右栏切"输入驱动" |
| 左栏折叠为 rail + 展开 | ✅ | 折叠 36px rail(flex 可见),点 rail 复原 |
| 窄屏 1440 不破版 | ✅ | 三栏+dock 无横向溢出,靠 pan/滚动承接 |

**联动/交互整体正确,视觉符合 Porsche 精密风。**

## 3. 发现清单(按严重度排序)

### F2 · Sweep 缺错误处理 + 零值边界可能非法 —— 中
- 位置: `app.py:1271 _run_sweep`、`app.py:1359 _sweep_bounds`
- 问题: `execute_sweep(graph_factory, config)`(`app.py:1293`)无 `try/except`。它按 ±50% 范围 7 步重跑求解器,若某步命中 `ValidationError` 或求解不收敛,异常将裸抛进 NiceGUI 回调,`status` 不更新,用户只见"卡住"。此外 `_sweep_bounds(0.0)` 返回 `(-1, 1)`,把天然非负参数(如某些直径/位置)扫成负值,直接触发 schema 校验失败。
- 建议: `_run_sweep` 包 `try/except`,失败写 `status.set_text(...)`;`_sweep_bounds` 对非负量做下限保护(如 `max(0, ...)` 或按参数域给最小正值)。

### F1 · `build_dock_shell_html` 生产死码 —— 低(整洁性)
- 位置: `app.py:1237`(`_ = build_dock_shell_html("watch", "", "", "")` 结果被丢弃),函数体 `workbench_layout.py:21`
- 问题: dock 实际用原生 NiceGUI 元素手工重建(为了 Pin/Unpin/Sweep/导出回调),`build_dock_shell_html` 的输出从未使用;却仍有 3 条测试(`test_workbench_layout.py`)守着它,给人"它在生产用"的错觉。注释也自认"实际内容用原生元素承载"。
- 建议: 二选一——删除该函数及其测试;或真正用它渲染 dock 骨架(把原生回调元素挂进它产出的容器)。当前状态是"测试覆盖了没人用的代码"。

### F3 · Sweep 参数选项每次刷新重建 —— 低(性能)
- 位置: `app.py:1257-1259`
- 问题: 每次 `render.refresh()`(每次 Pin/选块/重算)都 `_build_dual_pinion_graph_structure()` + `_set_static_inputs()` 构图,只为列出静态参数标签;而可扫描参数集只依赖图结构(静态),与运行态无关。
- 建议: 选项列表构建一次并缓存(模块级或按结构 memo)。

### F4 · 无选中时左树仍标 "ACTIVE" —— 低(UX 一致性)
- 位置: `module_tree.py:44/66 _group_for_block(None) → "input"`
- 问题: 初始态无任何选中(右栏为 SUMMARY),但"输入路径"分组显示 `ACTIVE`。ACTIVE 暗示存在选中,与实际不符,信号误导(截图 01 可见)。
- 建议: `selected_block_id is None` 时不标 ACTIVE(或标 IDLE),仅在真有选中时高亮其组。

### F5 · 首屏多数模块藏在折叠分组内 —— 低(可发现性,已缓解)
- 位置: `module_tree.py` 默认仅展开 active/input 组
- 问题: 蜗杆轴、助力小齿轮轴等在默认折叠的"助力/输出路径"里;只看左树的用户需先展开分组才能点到。
- 缓解: 中栏拓扑始终显示全部块且可点,点块会自动展开其所在组。属可接受折衷,记录备案。

### F6 · 缩放 "100%" 语义为"适配"而非 1:1 —— 低(可读性)
- 位置: `workbench_layout.py:150-156`(渲染 scale = `fitScale × userScale`,标签显示 `userScale`)
- 问题: 标签"100%"实为"适配视图",非像素 1:1。是合理约定,但与字面直觉略有出入。
- 建议: 给缩放区加 tooltip 说明,或标签用"适配"字样。非缺陷。

### F7 · 平移意图标志与程序化居中存在竞态 —— 低(边缘)
- 位置: `workbench_layout.py:162-218`
- 问题: `bindTopologyScrollIntent` 对任何非程序化滚动置 `topologyUserPanned=1`;而 `centerTopologyView` 用 `setTimeout(...,0)` 复位 `programmaticCentering`。程序化滚动触发的 scroll 事件若落在标志复位之后,会被误记为用户平移,从而抑制后续自动居中。
- 建议: 用 rAF 后复位或计数器/时间窗判定,避免误记。

### F9 · 空 Watch 仍可导出 CSV —— 低
- 位置: `app.py:1344 _download_watch_csv`
- 问题: 无 Pin 项时导出近空 CSV。
- 建议: watch 为空时禁用该按钮或提示。

### F8 · 与 redesign spec 的偏差(信息项,需对齐文档)
Codex 在 `polish-design` 里有意调整并已记录,均为 UX 增益,非缺陷,但原 redesign spec 未同步:
- 栏宽区间 `220-420 / 320-520`(原 spec `200-360 / 300-460`)。
- 页面改为可纵向滚动 + dock 默认 420px、可拖到 720(原 spec "单视口不滚、dock 180")。
- 左树改为按路径(输入/助力/输出)可折叠分组(原 plan 为扁平树)。
- 建议: 更新 `2026-07-05-workbench-layout-redesign-design.md` 的尺寸/滚动条款,使 spec 与实现一致,避免后续对照混乱。

## 4. 人机直觉性评估

**顺手之处**: 分隔条 12px+grip 可见可抓(polish 修好了原来"隐形"问题);缩放/居中控件清晰;点拓扑块即时三联动(左输入/右结果/中轴图),心智负担低;树分组状态 ACTIVE/SOLVED/IDLE + 头条值,一眼看出各路径求解进度;页面可向下滚 + dock 加高,让 Sweep 曲线有真实工作空间。

**可打磨**: ①首屏"输入路径 ACTIVE"与"实际未选中"信号冲突(F4);②只看左树时多数模块被折叠(F5),依赖"从拓扑点"这一隐性主路径;③drag-to-pan 无提示,靠试出来(行业惯例,可接受);④"100%"语义(F6)。

## 5. 亮点(值得保留的工程实践)

- 全量 `escape()` 处理用户可见串,XSS/断字安全。
- 所有拖拽处理器均 `setPointerCapture` + 多事件 cleanup(pointerup/cancel/lostpointercapture),健壮不漏事件。
- 事件绑定用 `dataset` 幂等守卫,`render.refresh()` 反复注入不叠加监听。
- 视图态(缩放/栏宽/折叠/标签)全 localStorage 持久化,刷新保留;且走客户端不触发服务端重算——顺滑。
- scale-frame 技术正确(用未缩放 `offsetWidth × scale` 撑滚动区),缩放后滚动/平移范围准确。

## 6. 建议处理顺序

1. **F2**(中):给 Sweep 加 try/except + 边界非负保护——唯一有功能风险项。
2. **F1**(低):删除或真正启用 `build_dock_shell_html`,清掉"测有而用无"的死码。
3. **F4 / F3**(低):无选中不标 ACTIVE;Sweep 选项缓存。
4. **F8**(文档):回填 redesign spec 尺寸/滚动条款。
5. F5 / F6 / F7 / F9:记录备案,按优先级择机。

---

*验证脚本与截图留存于本会话 scratchpad(`verify_ui.py`、`ui_*.png`、`ui_report.json`)。*
