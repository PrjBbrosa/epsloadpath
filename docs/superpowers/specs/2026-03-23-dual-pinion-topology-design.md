# 双小齿轮 EPS 拓扑视图设计

> 日期: 2026-03-23
> 状态: 已确认，可进入实现
> 范围: 仅改造 Stage1 工作台中的拓扑视图与交互语义，不改底层 `Stage1` 求解链

---

## 1. 背景

当前 `Stage1` 拓扑图表达的是一条偏简化的单链路：

- `motor`
- `worm_shaft`
- `worm_mesh`
- `wheel_shaft`
- `helical_rack`
- `rack`

这套表达能承载当前求解结果，但在机械观感上更接近“蜗杆减速 + 单 pinion 输出”的抽象图，不足以表达用户想要的“双小齿轮 EPS”结构认知。

用户已经提供了目标草图，并确认希望：

1. 拓扑视图改造成双小齿轮 EPS 风格
2. 视觉语言沿用 Porsche Engineering 风格
3. 当前轮次只改 UI 拓扑层
4. 底层 `Stage1` 计算、schema、graph、trace 暂时保持不动
5. 新增但尚未接入计算链的节点先作为纯示意节点

---

## 2. 目标

本轮实现只解决以下问题：

1. 把现有拓扑图重构为“双路径”双小齿轮 EPS 视图
2. 保留现有可计算节点的 popup / drawer / watch 能力
3. 新增输入小齿轮路径、拉杆、预紧衬套等结构节点，用于表达机械结构
4. 保持 Porsche Engineering 审阅型视觉风格
5. 明确哪些连接是直接结构连接，哪些只是啮合/力传递关系

---

## 3. 非目标

以下内容不纳入本轮：

- 修改 `Stage1` 底层求解语义为真正双小齿轮 EPS
- 为新增结构节点补数值、trace、watch 或 detail drawer
- 新增任意拓扑布局引擎
- 重写 NiceGUI 主页面结构
- 引入真实浏览器 E2E 测试

---

## 4. 设计决策

### 4.1 双路径拓扑

拓扑改为两条主路径：

- 驾驶员输入路径: 输入小齿轮轴 → 齿轮齿条啮合 → 齿条
- 电机助力路径: 电机 → 蜗杆轴 → 蜗杆蜗轮副 → 助力小齿轮轴 → 齿轮齿条啮合 → 齿条

两条路径之间不再画成刚性串联。  
它们的主要耦合点只保留在齿条上。

### 4.2 可计算节点与示意节点分层

保留现有 `Stage1` 结果承载节点，但调整视觉语义：

| 现有 block id | 新视觉语义 |
|---|---|
| `motor` | 电机 |
| `worm_shaft` | 蜗杆轴 |
| `worm_mesh` | 蜗杆蜗轮副 |
| `wheel_shaft` | 助力小齿轮轴 |
| `helical_rack` | 助力齿轮齿条啮合 |
| `rack` | 齿条 |
| `brg_worm_L/R` | 蜗杆轴支承 |
| `brg_wheel_L/R` | 助力小齿轮轴支承 |

新增纯示意节点：

- `input_pinion_shaft`
- `input_brg_upper`
- `input_brg_lower`
- `input_rack_mesh`
- `left_tie_rod`
- `right_tie_rod`
- `rack_preload_left`
- `rack_preload_right`

这些新增节点本轮不承载数值，也不参与 popup / drawer / watch。

### 4.3 交互边界

现有交互能力继续只作用于已存在的真实 block id：

- popup: `motor`、`rack`、现有四个 bearing block
- drawer: `worm_shaft`、`worm_mesh`、`wheel_shaft`、`helical_rack`

新增示意节点不提供点击交互。

### 4.4 视觉语言

继续沿用 Porsche Engineering 风格：

- 背景: `#f2f0ed`
- 卡片: 白底、细灰描边、零圆角
- 字体: 中文工程感标签，英文副标题仅用于真实可计算节点
- 阴影: 极轻，不做漂浮卡片效果
- 连接: 黑/灰细线表示结构连接；红色虚线表示啮合/力传递关系

### 4.5 预紧衬套表达

按用户确认，预紧衬套采用简化表达：

- 只以直接短连接连到齿条
- 不额外单独表达其对 pinion-rack mesh 的次级影响

这样能保留结构语义，同时避免图面变复杂。

---

## 5. 工程审阅结论

基于双小齿轮 EPS 的典型机械理解，本轮拓扑应遵循：

1. 两根 pinion 轴分别与同一根齿条在不同位置啮合
2. 电机助力链只落到第二 pinion，不与输入 pinion 形成刚性直连
3. 蜗杆减速副和助力小齿轮轴应视为一条独立助力路径
4. 拉杆是齿条两端的输出结构，应独立表达
5. 预紧衬套属于齿条作用件，而不是 pinion 作用件

---

## 6. 实现方案

### 6.1 `topology.py`

重写固定坐标布局：

- 扩大画布尺寸以容纳双路径
- 把 bearing 视觉从双圆符号改为矩形工程块
- 为所有可见节点输出统一的 `data-node`
- 仅对真实交互节点保留 `data-block`

建议新增两个 helper：

- 可交互卡片渲染
- 纯示意卡片渲染

### 6.2 `topology_interaction.py`

只改 UI 语义映射，不改底层数据来源：

- `BLOCK_TITLES` 改成新的机械命名
- `POPUP_ANCHORS` 按新坐标重排
- `build_topology_block_values()` 继续只为真实节点提供数值

### 6.3 `app.py`

原则上不做结构性改动。  
只要新的 HTML 画布尺寸仍能在现有容器中正常渲染即可。

---

## 7. 测试策略

至少补以下回归：

1. 拓扑 HTML 同时包含真实交互节点和新增示意节点
2. 新增示意节点只有 `data-node`，不带 `data-block`
3. 新标签与 Porsche 风格关键样式存在
4. 真实节点的数值显示合同保持不变
5. 新视觉语义下的 drawer 标题仍能正确映射到 `wheel_shaft` / `worm_mesh` 等现有 block id

---

## 8. 验收标准

满足以下条件才视为完成：

1. 页面中部拓扑视觉上已经是双小齿轮 EPS 构型
2. 左侧输入路径、右侧助力路径和底部齿条/拉杆结构清晰可辨
3. 现有 `motor` / `worm_shaft` / `worm_mesh` / `wheel_shaft` / `helical_rack` / `rack` 的交互仍可用
4. 新增结构节点不会误弹 popup 或 drawer
5. 预紧衬套只直接作用到齿条
6. 相关测试通过
