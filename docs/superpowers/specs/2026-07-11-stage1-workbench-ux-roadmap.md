# Stage1 工作台 UI/UX 与画布架构改进方案（路线图）

日期：2026-07-11
状态：已评审待执行
关联计划：`docs/superpowers/plans/2026-07-11-stage1-workbench-batch1-trust-and-canvas.md`（批次1 可执行计划）

---

## 1. 背景与评估结论

Stage1 工作台（三栏布局 + 底部 dock）骨架方向正确，但存在四个结构性短板：

1. **可信度缺口**：参数修改后无脏状态提示，"重新计算"是手动的，用户可能读到过期结果；
2. **画布语义缺失**：载荷路径无方向箭头、无图例、校核警告不上画布；
3. **画布架构脆弱**：全手写像素坐标 + 魔法数连线，"适配视图"缩放是假实现（scale 恒为 1）；
4. **无坐标系统**：既无画布世界坐标模型（平移/缩放靠 scroll + CSS scale 拼凑），也无工程参考坐标系（Fx/Fy/Fz 无轴向标注）。

### 问题清单（按优先级）

**P0 — 影响结果可信度**

| # | 问题 | 位置 |
|---|------|------|
| 1 | 参数修改后无脏状态，结果不置灰、chip 不提示 | `src/epsloadpath/ui/app.py`（`_set_nested_value` 仅改 form_data） |
| 2 | 重算需手动点按钮，静态计算毫秒级却不自动重算 | `app.py:1079` `on_recalculate` |
| 3 | 载荷传递边无方向箭头（工具核心语义是载荷路径） | `topology.py:288-360` `_render_connections` |
| 4 | 校核警告只在右栏摘要有黄点，画布对应块无徽章 | `topology.py` / `topology_interaction.py` |

**P1 — 影响操作效率与理解**

| # | 问题 | 位置 |
|---|------|------|
| 5 | `fitTopology` 假实现：`var scale = 1` 写死，"100% = 适配视图"与实现不符 | `topology.py:389-397` |
| 6 | 无图例：实线/红虚线/FIX/FLT 语义靠猜 | `topology.py` |
| 7 | 不可交互节点（拉杆/预紧衬套）与可交互节点外观一致 | `topology.py:601-613` |
| 8 | "恢复示例/重新计算"按钮在顶栏与左栏重复且主次颜色矛盾 | `app.py:1193-1195`、`app.py:1617-1623` |
| 9 | 缩放工具条 reset 按钮标签"100%"与当前值标签并列，语义混乱 | `workbench_layout.py:6-17` |
| 10 | 画布数值格式（无千分位）与右栏（千分位）不一致 | `topology.py:61-67` vs `app.py:1528` |
| 11 | 拖动画布一次后 `topologyUserPanned` 永久写入 localStorage，跨会话禁用自动居中 | `workbench_layout.py:152,187` |

**P2 — 架构债，阻碍后续演进**

| # | 问题 | 位置 |
|---|------|------|
| 12 | 固定 960×800 像素画布，坐标常量手写，连线端点混用 rect 派生值与魔法数（76/252/528/340/344/596…） | `topology.py:247-269`、`317-353` |
| 13 | 无世界坐标 → 屏幕坐标变换模型；缩放中心、minimap、SVG 导出均无从谈起 | `workbench_layout.py` 视口逻辑 |
| 14 | 无工程参考坐标系：轴承详情显示 Fx/Fy/Fz 但画布无轴向指示，符号约定不可见 | `topology_interaction.py:336-355` |
| 15 | 拓扑结构硬编码于渲染函数，无法序列化/版本管理/团队共享 | `topology.py` 整体 |

---

## 2. 设计原则

1. **结果可信优先**：任何时刻屏幕上的数值要么是最新解，要么被显式标记为过期。这条优先级高于一切视觉优化。
2. **画布自解释**：方向、语义、警告在画布上直接可读，不依赖用户记忆或文档。
3. **单一真相源**：脏状态由"表单值 vs 最近成功求解快照"的比较推导，不引入平行布尔标志。
4. **尊重 reference.md 非目标**：不做完整 Simulink 替代、不做自由拖拽建模器；对标 Simulink 只借鉴交互习惯（导航手感、探针、下钻），并在公式透明、单位安全、载荷路径可视化上建立差异化优势。
5. **渐进迁移**：批次2 的坐标系重构与旧渲染并行开发，用 parity 测试保护，切换后再删旧实现。

---

## 3. 批次划分

```
批次1（可信度与画布基础）→ 批次2（坐标系统重构）→ 批次3（工作流增强）
     P0 全部 + P1 全部              P2 #12-15                探针/下钻/对比/检查器
```

批次1 不依赖架构改动，全部在现有 HTML 渲染管线内完成；批次2 是批次3 大部分特性（画布探针定位、minimap、下钻视图）的地基。

---

## 4. 批次1：可信度与画布基础（已出可执行计划）

范围：P0 #1-4 + P1 #5-11，共 8 个任务。详见
`docs/superpowers/plans/2026-07-11-stage1-workbench-batch1-trust-and-canvas.md`。

核心设计决策（详细代码见计划文档）：

- **脏状态**：`WorkbenchState` 增加 `solved_form_snapshot`（最近成功求解时表单值的深拷贝）；`is_state_dirty()` 比较当前 `form_data` 与快照；`status_chip_text()` 按 错误 > 脏 > 求解状态 的优先级出文案。
- **提交即重算**：不逐键重算（NiceGUI 全量 refresh 会摧毁输入焦点），改为 blur/Enter 提交时重算；逐键时仅用纯 JS 加 `results-stale` 类置灰结果区并改 chip 文案（无服务端往返）。顶栏保留"重新计算"按钮作为兜底（select 类控件的提交路径不完全可靠）。
- **方向箭头**：SVG marker 统一定义 `#load-arrow`；红虚线传力边全部带箭头，方向 = 载荷流向（驾驶员→齿条、电机→齿条、齿条→拉杆）；灰实线保留为支承/装配约束语义。斜线连接改为沿轴中心线的正交布线。
- **真实 fit**：按 `.topology-scroll-area` 可视尺寸计算 `min(availW/960, availH/800)`，钳制在 [0.35, 1.5]。

验收标准：

- [ ] 修改任意输入字段后，未重算前结果区可见置灰 + chip 显示"输入已修改 · 结果待更新"
- [ ] 字段失焦或回车后自动重算，chip 恢复"已重新计算"
- [ ] 画布所有红虚线带方向箭头，右上角有图例
- [ ] 有 warnings 的块在画布上显示黄色"!"徽章
- [ ] 窗口缩放时画布自动适配，无横向溢出
- [ ] 全部 pytest 通过

---

## 5. 批次2：坐标系统重构（方案设计）

### 5.1 目标

- 消灭手写像素坐标和魔法数连线；
- 建立 world → screen 单一变换，支持以光标为中心缩放、真 fit、minimap、SVG 导出；
- 拓扑结构可序列化（JSON），为模型文件化和团队共享铺路；
- 补上工程参考坐标系，让 Fx/Fy/Fz 有可见的轴向定义。

### 5.2 画布世界坐标模型

新增 `src/epsloadpath/ui/topology_model.py`：

```python
@dataclass(frozen=True, slots=True)
class PortSpec:
    id: str                  # "worm_shaft.left"
    side: str                # "left" | "right" | "top" | "bottom"
    offset: float            # 0..1，沿该边的相对位置
    kind: str                # "load" | "support" | "frame"

@dataclass(frozen=True, slots=True)
class NodeSpec:
    id: str                  # 与现有 data-node 一致
    kind: str                # "card" | "bearing" | "mesh"
    x: float; y: float       # 世界坐标（左上角）
    width: float; height: float
    label_cn: str
    label_en: str = ""
    block_id: str | None = None   # 与现有 data-block 一致
    vertical: bool = False
    ports: tuple[PortSpec, ...] = ()

@dataclass(frozen=True, slots=True)
class EdgeSpec:
    id: str
    source: str              # PortSpec.id
    target: str              # PortSpec.id
    kind: str                # "load"（红虚线箭头）| "constraint"（灰实线）

@dataclass(frozen=True, slots=True)
class TopologyScene:
    nodes: tuple[NodeSpec, ...]
    edges: tuple[EdgeSpec, ...]
    world_width: float
    world_height: float
```

- 现有 `_INPUT_SHAFT` 等常量迁移为一个 `build_dual_pinion_scene() -> TopologyScene` 工厂；
- 连线端点从 `PortSpec` 锚点计算（`anchor(node, port) -> (x, y)`），彻底删除魔法数；
- `get_topology_layout_rects()` 改为从 scene 推导，现有间距测试继续有效。

### 5.3 SVG 渲染器与视口

新增 `src/epsloadpath/ui/topology_svg.py`：整个场景渲染为单个
`<svg viewBox="0 0 960 800">`，节点用 `<g>`（rect + text，或 foreignObject 承载现有卡片 HTML），边由锚点计算。视口控制脚本维护一个矩阵 `{k, tx, ty}`：

- **zoom-to-cursor**：`t' = p - (k'/k) * (p - t)`，绑定 Ctrl/⌘ + 滚轮；
- **F 键 / 双击空白** = fit（由 world 包围盒和容器尺寸解析求 k）；
- 平移 = pointer 拖拽改 `tx/ty`（替代现在的 scrollLeft hack）；
- minimap（可选，批次3 探针落地后再评估）。

### 5.4 序列化

`TopologyScene` ↔ JSON 双向转换（pydantic 或 dataclasses+asdict），schema 示例：

```json
{
  "version": 1,
  "world": {"width": 960, "height": 800},
  "nodes": [{"id": "worm_shaft", "kind": "card", "x": 602, "y": 156, ...}],
  "edges": [{"id": "e1", "source": "worm_shaft.bottom", "target": "worm_mesh.top", "kind": "load"}]
}
```

先只做"内置模板序列化 + 从 JSON 加载渲染"，不做编辑器。

### 5.5 工程参考坐标系

- 在 `reference.md` 约定基础上定义全局系（建议沿用整车惯例：X 沿齿条轴向、Z 竖直向上），写入 `docs/formulas/` 下新文档；
- 画布左下角渲染坐标轴三元组（SVG，随视口变换）；
- 每个 block 的 `meta` 增加 `frame_note`（局部系定义与符号约定），详情面板"输出结果"tab 顶部显示；
- 轴承反力 Fx/Fy/Fz 的标签旁加轴向说明 tooltip。

### 5.6 迁移策略与测试

1. scene 模型 + SVG 渲染器并行开发，环境变量 `EPS_TOPOLOGY_RENDERER=svg|html` 切换；
2. **parity 测试**：两个渲染器对同一 scene 输出的节点包围盒、data-node/data-block 集合、选中/联动属性完全一致；
3. 现有 `test_topology.py` 的布局间距测试改为跑在 scene 之上；
4. 视口 JS 用现有 substring 断言风格 + `test_app_bind_js.py` 的 user_simulation 冒烟；
5. 切换默认渲染器 → 观察一个迭代 → 删除旧 HTML 渲染路径。

---

## 6. 批次3：工作流增强（方案概要）

每项独立成计划，按价值排序：

1. **画布探针（对标 Simulink port value display）**：Pin 过的观测值以小标签贴在画布对应块旁，重算后原地刷新；依赖批次2 的锚点系统定位。dock 的 Watch 面板保留作管理列表。
2. **下钻 + 面包屑**：双击轴类块进入该轴的自由体图/剪力弯矩图页（`shaft_diagram.py` 已有雏形），顶部面包屑返回；选中态与主拓扑联动。
3. **A/B 工况对比**：`WorkbenchState` 支持命名参数集快照；对比模式下画布块值显示 `基准值 → 对比值 (Δ%)`，右栏摘要双列。
4. **Sweep 数据检查器**：多参数、多次扫描结果叠加为多曲线（plotly），可勾选显隐、导出 CSV；替代现在的单次单曲线。
5. **诊断面板**：汇总所有块的 checks warnings、未连接端口、求解异常到 dock 新 tab，点击行跳转选中对应块。
6. **模型文件化**：批次2 的 scene JSON + 参数集合并为 `.epsmodel` 文件，支持保存/载入/最近文件列表。
7. **快捷键与命令面板**：F 适配、+/- 缩放、Esc 取消选中、Ctrl+K 按名称跳转选中块。

## 7. 风险与不做

- **不做**自由拖拽连线建模、时域仿真、有限元（reference.md 非目标）；
- 批次1 的提交即重算对 `ui.select` 类控件的 focusout 行为在不同浏览器可能不一致 —— 顶栏"重新计算"按钮保留为兜底路径；
- 批次2 foreignObject 在 WebView（打包场景）中的渲染兼容性需要在 Windows 打包环境冒烟验证（`packaging/win/`）；
- NiceGUI 全量 refresh 的性能在批次3 探针高频刷新场景可能成为瓶颈，届时评估局部刷新（`ui.refreshable` 拆分或 JS 原地更新）。
