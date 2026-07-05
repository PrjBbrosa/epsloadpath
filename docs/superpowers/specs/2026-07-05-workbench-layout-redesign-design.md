# EPS 工作台布局重构设计

- 日期: 2026-07-05
- 状态: 已评审通过, 待实施
- 前置: `docs/superpowers/specs/2026-07-04-three-column-workbench-completion-design.md`(本文在其三栏联动基础上重构布局与内容分配)

---

## 1. 背景与问题

当前三栏工作台(`src/epsloadpath/ui/app.py`)已实现拓扑单击联动、右栏详情、watch panel 等能力,但布局存在硬伤:

1. **整页被 `max-width: 1260px` 卡死**(`app.py:47`)。宽屏下内容压在 1260px 居中,两侧大片留白浪费,屏幕利用率低。
2. **中间拓扑是"死尺寸"绘制** + `topology-container { overflow: hidden }`(`app.py:212`),既不随容器放大,也**无缩放/平移**。中栏实际宽度被挤到 ≈ 540px。
3. **左栏是一长条全量输入表单**,纵向无限滚动;且选中块的输入在左栏(可编辑)与右栏(只读回显)**重复出现两次**。
4. **大量价值内容没有露脸,且接入程度不一**(实施前已核实,见 §4 状态标注):
   - 跨模块监视 `watch_panel.py` — **已接入**(`app.py:751`),但挂在右栏。
   - 参数扫描 `sweep.render_sweep_chart_html` + `assemblies/sweep.execute_sweep` — 函数齐全但**未接入 app**。
   - 导出 `export.export_block_markdown/json` + `export_watch_csv` — 函数齐全但**未接入 app**。
   - 轴受力图 `shaft_diagram.render_shaft_svg(ShaftLayout)` + schema `shaft_geometry.ShaftLayout` — 渲染器与 schema 都在,但**没有任何 block→ShaftLayout 的数据产出**,是孤儿代码。

## 2. 设计目标与约束

### 目标
- 中间拓扑成为可缩放/平移的主角,承载"载荷路径"总览。
- 三栏各司其职、消除输入重复:改参数一处、看结果一处、复核一处。
- 把已实现但未露脸的价值内容(轴图 / Watch / Sweep / 导出)全部接入。

### 布局硬约束(用户明确要求)
- **全宽铺满**: 去掉 `max-width: 1260px`,内容占满视口宽度,消除两侧大留白。
- **高级、有纪律**: 各栏定死 min/max 宽度与缩放范围;统一 8px 间距网格;Porsche Engineering 精密工程视觉(暖灰底 `#f2f0ed`、纯白卡片、1px `#d0ccc6` 边框、0 圆角、近乎无阴影、`#cc0000` 仅用于关键数值,详见 `CLAUDE.md`)。
- **左栏绝不再是一长条**: 左栏只显示"选中模块"的输入(天然短),不再全量堆叠;树区与输入区分区,各自受控,不做单条无限滚动。
- **无半空栏**: 不使用时的区域(如 dock)收起而非留空band;中栏 hero 吸收多余宽度,不让屏幕出现大面积空白。

### 非目标
- 不做窄屏/移动端完整响应式,只保留基础横向/纵向滚动兜底。
- 不改底层 `Stage1 + DualPinionExtras` 计算链与 schema。
- 本轮不新增计算模块;只做布局与既有内容的重新编排。

## 3. 布局结构

整体为 **全宽 · 三栏 + 底部 dock**,纵向分两段:上段三栏(`cols`),下段横向 dock。

```
┌─────────────────────────────────────────────────────────┐
│ 顶栏(黑) EPS Stage1 工作台        [示例参数][恢复][重算] │
├──────┬──┬───────────────────────────┬──┬─────────────────┤
│ 左   │▐▌│         中(hero)          │▐▌│  右             │
│ 导航 │  │      拓扑载荷路径 ⊕⊖       │  │  关键量 大数     │
│  +   │  │  □──□──□──□──□──□          │  │ ┌输出│公式│校核┐│
│ 选中 │  │                           │  │  输出结果 [Pin] │
│ 块   │  │  ▸选中轴: 受力示意 SVG     │  │                 │
│ 输入 │  │                           │  │                 │
├──────┴──┴───────────────────────────┴──┴─────────────────┤
│ WATCH 监视 │ SWEEP 扫描 │ 导出            [▾ 收起]        │  ← 底部 dock(可收起)
│ [worm_mesh.T_out 87.20] [worm_shaft.R_R 191.63] ...      │
└─────────────────────────────────────────────────────────┘
   ▐▌ = 可拖拽分隔条(6px)
```

### 尺寸规格(纪律约束)

| 区域 | 默认 | 最小 | 最大 | 折叠态 |
|------|------|------|------|--------|
| 整页 | 100% 视口宽,无 max-width 上限 | 1024px | — | — |
| 左栏 col-left | 260px | 200px | 360px | 36px(竖 rail) |
| 中栏 col-mid | flex:1(吸收全部剩余宽度) | 360px | — | — |
| 右栏 col-right | 360px | 300px | 460px | — |
| 分隔条 handle | 6px | — | — | — |
| 底部 dock | 高 180px | 120px | 320px | 32px(仅标题条) |

> **实现修订(见 `2026-07-05-workbench-layout-polish-design.md`)**: 落地时经二轮打磨,栏宽区间调整为 **左 220-420px / 右 320-520px**; `.stage1-shell` 改为 `min-height: 100vh; height: auto` 允许**页面纵向滚动**;底部 dock 默认 **420px**、可拖至 **720px**。本表原值(左 200-360 / 右 300-460、单视口不滚、dock 180)以 polish 设计为准。

- 拖拽分隔条只在上表 min/max 内改变左/右栏宽,中栏始终吸收差值,保证屏幕填满、无留白。
- 超宽屏下额外宽度全部给中栏 hero(拓扑),不产生空白。
- 缩放范围: 拓扑画布 `scale` 限定 `0.4 ~ 2.0`,步进 `0.15`;提供"重置"回到 100%。

## 4. 各区域职责与内容来源

### 左栏 · 导航 + 选中块输入(可折叠)
- **展开态两分区**:
  1. 上区 = 系统模板 / 模块树 / 工况(导航)。模块项显示名称 + 头条数值。
  2. 下区 = **选中模块的可编辑输入表单**(仅该块),分区边框隔开。
- **折叠态** = 36px 竖 rail,点 rail 展开。
- 数据来源: 模块树复用现有 block 列表;输入表单复用 `block_form_map.py` / `Stage1Input + DualPinionExtras` 字段,按选中 block 过滤。
- 反"长条"约束: 因只渲染选中块输入,内容天然短;若某块字段较多,输入区内部独立滚动,不推高整栏。

### 中栏 · 拓扑载荷路径(hero,可缩放/平移)
- 拓扑复用 `topology.py` 现有双小齿轮布局与 block/mesh/轴承符号,每块显示头条载荷。
- **新增**: 缩放工具条(⊕ ⊖ 重置 + 百分比);画布 `transform: scale()`;容器 `overflow: auto` 支持平移;去掉 `overflow: hidden`。
- **新增内嵌轴图** `[需新增数据映射]`: 选中轴类块(`worm_shaft` / `wheel_shaft` / `input_pinion_shaft`)时,拓扑下方内嵌该轴受力示意(FIX/FLT 轴承符号 + 啮合力作用点 + 真实比例位置)。
  - 渲染器 `render_shaft_svg` 与 `ShaftLayout(name, points=[ShaftPoint(label, position_x_mm, point_type)])` 已就绪。
  - **本轮需新增** `build_shaft_layout(block_id, stage1, extras) -> ShaftLayout | None`:从 `Stage1Input` / `DualPinionExtras` 中读取支承输入(`left/right_bearing.position_x_mm`、支承布置 FIX/FLT)+ 啮合位置,构造 `ShaftPoint` 列表。轴图先表达几何/作用点位置,反力数值仍由右栏详情与 Watch 负责。
  - 非轴类块(mesh / 轴承 / 电机 / 齿条)不显示轴图。

### 右栏 · 选中模块结果(只读复核)
- 顶部 **关键量头条**: 复用 `detail_metrics.key_metrics_for_block`,2–3 个大数(monospace,`#cc0000`)。
- 标签页(默认"输出"):
  - **输出**: `detail_drawer._build_output_html` 输出表 + 每行 `Pin` 按钮。
  - **公式代入**: `_build_trace_html` 的 Trace(步骤 / 公式 / 代入值),复核核心。
  - **校核**: `_build_checks_html` 假设条件 + 适用边界 + 报警。
- 右栏**只读**,不含可编辑输入(输入已归左栏),彻底消除左右重复。

### 底部 dock · 跨模块内容(可收起)
- 标签页:
  - **Watch 监视** `[已接入·需迁移]`: `watch_panel.render_watch_panel_html` 现挂右栏(`app.py:751`),本轮迁到 dock。
  - **Sweep 扫描** `[有函数·需接线]`: `assemblies/sweep.execute_sweep` + `SweepConfig` + `build_sweep_param_options` + `ui/sweep.render_sweep_chart_html` 已就绪但未接 app;本轮需新增参数选择 UI + 执行 + 图表嵌入。
  - **导出** `[有函数·需接线]`: `export.export_block_markdown` / `export_block_json` / `export_watch_csv` 已就绪但未接 app;本轮需新增导出按钮 + 下载。
- 一键收起为 32px 标题条,不占空间、不留空band。

## 5. 联动逻辑(单一真相源)

- `dual_result` 仍是拓扑数值、右栏、watch、dock 的单一真相源(沿用 `2026-07-04` 收口决策)。
- 选中态 `TopologySelectionState.selected_block_id` 驱动全部联动。
- 触发点二选一等价: **点中栏拓扑块** 或 **点左栏树项** → 设置选中 block →
  1. 左栏下区切换为该 block 输入表单;
  2. 右栏关键量 + 三标签切换为该 block 结果;
  3. 若为轴类块,中栏内嵌该轴受力图。
- 改左栏输入 → 触发重算 → `dual_result` 更新 → 右栏 / 拓扑数值 / dock Watch 同步刷新。

## 6. 相对现状的改动清单

| 改动 | 位置 | 说明 |
|------|------|------|
| 删除 `max-width:1260px` | `app.py` `.workbench` | 全宽铺满 |
| `.workbench-grid` 改为带 min/max 的弹性三栏 | `app.py` | 定死栏宽区间,中栏 flex 吸收 |
| 左栏改为 折叠 + 树/输入两分区 | `app.py` `_render_input_column` | 只渲染选中块输入,反"长条" |
| 拓扑容器 `overflow:hidden`→`auto` + 缩放工具条 | `app.py` / `topology.py` | 可缩放/平移 |
| 选中轴内嵌 `shaft_diagram` SVG | 新增 `build_shaft_layout` + `topology.py`/app 装配 | **需补 block→ShaftLayout 数据映射**,再接渲染器 |
| 右栏改标签页(输出/公式/校核)+ 去掉可编辑输入 | `app.py` `_render_detail_column` | 只读复核,消重复 |
| Watch 从右栏迁到底部 dock | `app.py` | 已接入,仅迁移位置 |
| 底部 dock 接线 Sweep(参数选择+执行+图) | `app.py` 新装配 + `sweep.py` | **有函数,需新接线** |
| 底部 dock 接线导出按钮 | `app.py` 新装配 + `export.py` | **有函数,需新接线** |
| 更新 `@media` 兜底 | `app.py` | 窄屏三栏转纵向堆叠 + dock 保留 |

## 7. 验收标准

- 页面在 1440px / 1920px 宽下**无左右大留白**,中栏拓扑随窗宽增大而变宽。
- 拓扑可 ⊕⊖ 缩放(40%–200%)且可拖动平移;"重置"回 100%。
- 左栏可折叠为 rail 并展开;展开态仅显示选中块输入,不出现全量长条。
- 拖拽分隔条改变左/右栏宽时,受 min/max 约束,中栏同步吸收差值。
- 选中 `worm_shaft` / `wheel_shaft` 时中栏出现对应受力 SVG;选中 mesh/轴承块时不出现。
- 右栏三标签可切换,输出行有可用 `Pin`;右栏无可编辑输入控件。
- 底部 dock 可切 Watch/Sweep/导出并可收起为标题条。
- 视觉符合 `CLAUDE.md` 色彩/字体/0 圆角规范;间距落在 8px 网格。
- `pytest tests/ -q` 全绿;UI smoke 可启动。

## 8. 保留与后续

- 保留 `Stage1WorkbenchView` 供既有 viewmodel 测试兼容。
- 轴承寿命 block 详情、端口契约(坐标系/正负号)展示为后续增量,本轮不做。
- 窄屏完整响应式为后续。
- dock 纵向拖拽调高为可选增强,若实施复杂度高可先固定高度 + 折叠。
