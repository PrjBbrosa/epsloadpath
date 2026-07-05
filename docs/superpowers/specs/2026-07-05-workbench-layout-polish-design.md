# EPS 工作台布局与交互二轮打磨设计

- 日期: 2026-07-05
- 状态: 草案，待实施
- 前置: `docs/superpowers/specs/2026-07-05-workbench-layout-redesign-design.md`
- 输入证据: 用户截图 Image #1-#4 + 当前源码静态核对；本轮未修改运行时代码

---

## 1. 问题复述

这轮不是推翻上一轮三栏工作台，而是修补真实使用时暴露的五类体验问题：

1. **底部区域太矮**：`SWEEP 扫描` 下方画布被压在固定 dock 内，图表/控件没有纵向工作空间；用户希望像浏览器页面一样可以继续往下滚动，而不是所有内容挤在一个视口高度内。
2. **中间拓扑不能手势拖动且初始不居中**：当前只有滚动条式 overflow，没有按住空白拖动画布；缩放锚点也是左上角，默认视图显得偏。
3. **拓扑局部排版太紧**：驾驶员输入、输入小齿轮轴、蜗杆轴、齿条等文字/数值/单位在同一小卡片内堆得过近，局部红框处缺少明确的版式规则。
4. **左侧模块树缺少“包裹/分组状态”**：现在是分段平铺列表，不能按路径折叠，默认全展开导致左栏太长。
5. **左右栏拖拽不可感知或不可用**：源码里有 6px handle 和 JS，但截图中没有明显可抓取的分隔条，用户反馈左右区域无法拖动。

## 2. 当前根因

### 2.1 视口被锁死，底部 dock 只剩固定高度

`src/epsloadpath/ui/app.py` 当前 `.stage1-shell` 使用 `height: 100vh` 和纵向 flex；`.workbench-cols` 占剩余空间；`.workbench-dock` 固定 `height: 180px`、`max-height: 320px`。结果是整个工作台被压进一个视口，dock 内部只滚自己的小区域，无法形成“页面继续向下”的浏览器式空间。

### 2.2 拓扑平移只靠滚动条，没有 drag-to-pan 和居中策略

`topology.py:get_topology_bind_js()` 只负责 fit scale 与 block click；`workbench_layout.py:get_workbench_layout_js()` 只计算 scale frame 宽高，没有绑定 `.topology-scroll-area` 的 pointer drag，也没有首屏 `scrollLeft/scrollTop` 居中。`transform-origin: top left` 会让缩放后的视觉重心偏左上。

### 2.3 拓扑元素缺少排版安全区

`topology.py:_render_card()` 以 `flex-direction: column; justify-content:center` 把中文名、英文名、metric badge 放进同一个内容流。固定坐标常量中，若卡片较小，例如 `64px` 宽的竖向 shaft 或 `72px` 高的蜗杆轴，标题、英文副标、数值 badge 没有独立 band 和最小间距，容易在局部显得拥挤。

### 2.4 模块树只有 section，没有可折叠 group

`module_tree.py` 目前输出 `输入路径 / 助力路径 / 输出路径` 三段和所有子项。section 只是视觉标题，不是 native `details` 或受控 group；没有 group open/closed 状态、active path 展开策略，也没有组级 solved/selected 状态。

### 2.5 分隔条实现太隐形，缺少浏览器级验证

`render_workbench()` 已插入两个 `<div class="wb-handle" data-resize="left|right">`，`workbench_layout.py` 也有 pointerdown 逻辑。但 6px 宽、低对比、无 grip 标记，实际可发现性差；没有 Playwright 级拖拽验收锁定“拖动后左/右栏宽度变化”。

## 3. 设计原则

1. **页面可以长，不强塞一个视口**：桌面布局仍保持三栏，但允许页面纵向滚动。底部分析区默认更高，可拖拽调高；超过视口时由浏览器滚动承接。
2. **拓扑像工程图纸一样可抓取**：滚轮/按钮缩放保留，新增空白区域拖拽平移；首屏默认居中，重置视图也回到居中。
3. **拓扑排版用规则约束，不靠手感挪坐标**：卡片内部拆成 title band、subtitle band、metric band；竖向 shaft 的数值 badge 不与竖排标题争同一中心线；节点间距和 badge 间距写入测试。
4. **模块树表达系统层级**：路径 group 可折叠，默认只展开 active group；组头显示状态与摘要值，子项用于精细选中。
5. **拖拽控件显性化**：左右 gutter 变为 10-12px，有 grip 线、hover 红色反馈、`touch-action:none`；拖拽结果必须由浏览器测试证明。

## 4. 目标布局

```text
┌──────────────────────────────────────────────────────────────┐
│ 顶栏                                                         │
├───────┬═┬──────────────────────────────────────────┬═┬───────┤
│ 左栏  │ │ 中央拓扑画布                              │ │ 右栏  │
│ group │ │ [缩小][100%][放大][居中]                  │ │ 结果  │
│ tree  │ │  可拖动、默认居中、可滚动                 │ │ 复核  │
│ input │ │                                          │ │       │
├───────┴═┴──────────────────────────────────────────┴═┴───────┤
│ ═ dock resize handle                                          │
│ WATCH / SWEEP / 导出                                          │
│ SWEEP canvas 默认 420px，可拖到 720px；页面不足时浏览器滚动    │
└──────────────────────────────────────────────────────────────┘
```

## 5. 详细规格

### 5.1 页面纵向空间与底部画布

- `.stage1-shell` 从 `height: 100vh` 改成 `min-height: 100vh; height: auto; overflow: visible`。
- `.workbench-cols` 保留桌面三栏，但增加 `min-height: clamp(620px, 72vh, 900px)`，让拓扑主画布有稳定高度。
- `.workbench-dock` 默认使用 CSS 变量 `--dock-height: 420px`，范围 `180px-720px`。
- dock 顶部新增纵向 resize handle，拖动时更新 `--dock-height` 并保存到 `localStorage`。
- `SWEEP` 面板内新增 `.sweep-canvas-frame`，默认 `min-height: 360px`，图表区域不再挤在 180px 内。
- 当 dock 高度导致页面超过视口时，交给浏览器主滚动条滚动，不再把所有内容塞进内部滚动容器。

### 5.2 中央拓扑拖拽和居中

- `.topology-scroll-area` 增加拖拽平移：按住空白区或非交互节点拖动时改变 `scrollLeft/scrollTop`。
- 不抢占 block 点击：从 `[data-block]`、button、input、select、a 开始的 pointerdown 不触发平移。
- 首次渲染、缩放重置、窗口 resize 后执行居中：`scrollLeft = (scrollWidth - clientWidth) / 2`，`scrollTop = max(0, (scrollHeight - clientHeight) / 2 - 24)`。
- 缩放按钮新增“居中”控制，`topo-center` 调用同一函数。
- `localStorage` 中已有用户手动平移时，不在普通刷新中强行覆盖；只有 reset/center 明确重置。

### 5.3 拓扑排版规则

每个可视块必须满足以下规则：

- **水平卡片**：标题 band、英文 band、数值 band 三段分离；标题和数值 badge 之间最小 `8px`。
- **竖向 shaft 卡片**：竖排标题置于主视觉区，数值 badge 固定在底部独立 band；badge 高度至少 `42px`，不参与标题居中。
- **Driver / Rack 等短卡片**：标题居中，英文副标低对比，数值 badge 独立放在下半部或卡片外侧锚点；避免三行贴在一起。
- **节点间距**：交互节点与 mesh 标识最小间距 `24px`；轴承标注与相邻卡片最小间距 `12px`；红色虚线不得穿过文字 badge。
- **测试约束**：新增布局数据导出函数，测试读取节点 rect 和 text/badge rect，断言红框涉及的关键节点无重叠且满足最小间距。

### 5.4 左侧模块树折叠与包裹状态

- `module_tree.py` 改为输出三层结构：
  - `module-tree-root`
  - `module-tree-group[data-tree-group="input|assist|output"]`
  - `module-tree-item[data-tree-block="block_id"]`
- group header 是可点击折叠控制，包含：
  - 中文路径名
  - group 状态：`ACTIVE` / `SOLVED` / `IDLE`
  - 摘要值：取该 group 内第一个有 metric 的 block
- 默认展开策略：
  - 有选中 block 时，仅展开其所在 group；
  - 无选中 block 时，展开 `input`，其余收起；
  - 用户手动折叠/展开后，状态写入 `localStorage`，刷新保留。
- 左栏整体折叠 rail 保留，但与 group 折叠分开：rail 控制整栏，group 控制模块树内部层级。

### 5.5 左右栏拖拽

- `.wb-handle` 宽度改为 `12px`，内部显示两条 1px grip 线。
- handle hover/active 使用 Porsche 红低透明度，不改变布局宽度。
- JS 改为事件委托，绑定到 `.stage1-shell`；每次 refresh 后都能识别当前 DOM。
- pointer capture、`touch-action: none`、`user-select: none` 全部加上。
- 拖动左 handle 改 `--col-left-w`，范围 `220px-420px`；拖动右 handle 改 `--col-right-w`，范围 `320px-520px`；中栏吸收剩余宽度。
- Playwright 验收必须模拟 pointer drag，并断言对应列宽变化超过 `40px`。

## 6. 非目标

- 本轮不改计算链、schema、求解器或模块物理模型。
- 本轮不新增自由拖拽式拓扑编辑器；只做视图平移和布局打磨。
- 本轮不把 NiceGUI 全部迁移到前端框架；继续沿用 HTML builder + 小型 JS helper。

## 7. 验收标准

- `SWEEP` 面板默认图表区域高度不低于 `360px`；dock 可拖动到更高；页面出现浏览器主滚动条时布局不破。
- 中央拓扑首屏在 1440x900 和 1920x1080 下水平居中；按住空白区拖动会改变 `scrollLeft/scrollTop`。
- 点击 `居中` 后拓扑回到居中，点击 block 仍能正常选中。
- 红框中的 `driver_input`、`input_pinion_shaft`、`worm_shaft`、`rack` 文本与数值 badge 无重叠，且视觉间距满足规则。
- 左侧模块树默认不是全展开；路径 group 可展开/折叠，active group 自动展开。
- 左右分隔条可见、可拖动；拖动后左/右栏宽度变化并持久化。
- 现有 `Pin/Unpin`、右栏 tab、dock tab、导出、Sweep 执行不回退。
- 通过 `PYTHONPATH=src .venv/bin/python -m pytest tests/ui -q` 和浏览器 smoke。
