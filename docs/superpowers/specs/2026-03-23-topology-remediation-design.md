# EPS Stage1 拓扑交互修复设计 v2

> 日期: 2026-03-23
> 状态: 待实施
> 范围: Stage1 拓扑图交互主链路修复与数据真相源收敛

---

## 1. 背景

当前拓扑图已经从静态 SVG 切到 HTML 渲染，但实际交互仍停留在半集成状态：

- 双击详情抽屉未实现
- Watch Panel 的 Pin / Unpin 没有事件闭环
- 弹出卡片没有稳定的定位和空白区关闭逻辑
- 拓扑值和 block 详情没有共享同一份计算真相源

结果是“页面能打开、测试能通过”，但用户真实点击后无法完成设计稿定义的核心路径。

---

## 2. 目标

本轮修复只解决影响“可用性”和“可信度”的主问题：

1. 单击 block 能稳定打开/切换/关闭 popup
2. 双击详情型 block 能稳定打开/切换/关闭 drawer
3. Pin / Unpin / 重算刷新 形成 Watch Panel 闭环
4. 拓扑值、popup、drawer、block details 统一基于当前 `Stage1Input` + `Stage1Result`
5. 补足能够锁定这些行为的回归测试

---

## 3. 非目标

以下内容不纳入本轮：

- 参数扫描 dialog 和响应曲线完善
- 导出链路完善
- 任意拓扑/自动布局
- 新的视觉风格探索
- 大规模前后端拆分

这些能力可以在主交互稳定后再继续。

---

## 4. 设计决策

### 4.1 单一真相源

所有拓扑交互展示只允许依赖两份输入：

- `Stage1Input`
- `Stage1Result`

不再允许 `build_stage1_workbench_view()` 通过 `build_stage1_graph()` 用硬编码默认参数重新算一遍 block 数据。  
如果 UI 需要 block 级 `BlockResult` 视图，就用当前 `input_data` + `result` 生成“快照结果”，而不是再跑一套默认 graph。

### 4.2 拓扑交互状态单独建模

新增一个轻量 UI 适配层，负责：

- 计算 topology block 的展示值
- 构建当前工况下的 block result 快照和 static input 快照
- 为 popup 构建字段和 Pin 候选项
- 为 drawer 构建 `DrawerContent` 和 Pin 候选项
- 为 Watch Panel 构建可刷新的 `BlockResult` 映射

这样 `app.py` 只负责“状态变化 + 组件拼装”，而不是同时承担数据映射、事件语义和 HTML 细节。

### 4.3 block details 的当前输入契约

block details 继续保留“按 block 看输入/输出端口”的能力，但输入端口不再依赖默认 graph 重算，而改为消费“当前 static input 快照 + 当前 result 快照”。

当前 Stage1 固定拓扑下，输入契约如下：

| Block | 当前输入来源 |
|------|--------------|
| `motor` | `torque_Nm` / `speed_rpm` 来自当前 `Stage1Input` 或约定默认速度 |
| `worm_mesh` | `input_torque_Nm` 来自当前 motor 快照；`params` 来自当前 `input_data.worm_mesh` |
| `helical_rack` | `input_torque_Nm` 来自当前 `result.worm_mesh.output_torque_Nm`；`params` 来自当前 `input_data.helical_mesh` |
| `worm_shaft` | `loads` 来自当前 `result.worm_mesh.worm_load`；`support_config` 来自当前 `input_data.worm_support` |
| `wheel_shaft` | `loads` 来自当前 `result.worm_mesh.wheel_load` + `result.helical_mesh.shaft_load`；`support_config` 来自当前 `input_data.wheel_support` |

适配层必须显式构造：

- `block_results`
- `block_static_inputs`

然后再由 `viewmodels.py` 根据 graph 结构、当前连接和这两份快照构建 `BlockDetail`。

### 4.4 popup / drawer / watch 改为 NiceGUI 原生渲染

保留拓扑本体继续使用 `ui.html(render_topology_html(...))`，因为固定布局适合静态 HTML。

但 popup、drawer、watch panel 不再依赖 HTML 字符串里的按钮事件，而改为 NiceGUI 原生组件：

- popup: Python 侧状态驱动的绝对定位浮层
- drawer: Python 侧条件渲染的右侧详情面板 + 原生 tabs
- watch panel: Python 侧 chips / rows / button

这样 Pin / Unpin / 切换 tab / 关闭操作都走 NiceGUI 正常事件，不再需要在嵌入 HTML 里再做一层桥接。

### 4.5 topology value 的 metric / unit 契约

拓扑 block 的数值键不再用“调用方自己保证语义正确”的弱约定，而统一采用：

```text
<metric>_<unit>
```

例如：

- `fa_N`
- `fz_N`
- `t_out_Nm`

渲染规则调整为：

- `metric` 显示为小标签（如 `FA` / `T_OUT`）
- `unit` 显示为单位
- 数值来自当前结果

这样即使 `worm_shaft` 显示的是力，也不会再被误包成 `torque_Nm`。

### 4.6 事件桥接只保留高层语义

`topology.py` 的 JS 只负责从原生 DOM 发出 3 类事件：

- `click`
- `dblclick`
- `background`

不负责 popup / drawer / watch 的具体业务。

单击和双击计时器改为“每个 block 自己维护”，避免 A block 的第一次点击和 B block 的第二次点击被误判成双击。

同时增加容器空白区点击事件，用于关闭 popup 和 drawer。

### 4.7 Watch Panel 刷新策略

Watch Panel 中的值不缓存旧 graph，而是在每次：

- `on_recalculate`
- `on_reset`

之后，基于当前 `Stage1Input` + `Stage1Result` 重建 watch 结果并刷新。

如果某个观测点当前不可提取，显示 `—`，但不崩页面。

这条行为必须有回归测试锁定。

---

## 5. 结构方案

### 5.1 建议新增模块

新增 `src/epsloadpath/ui/topology_interaction.py`，集中放以下内容：

- `PopupField`
- `PopupModel`
- `DrawerModel`
- `build_stage1_block_results(...)`
- `build_stage1_static_inputs(...)`
- `build_topology_block_values(...)`
- `build_popup_model(...)`
- `build_drawer_model(...)`

职责边界：

- `topology.py`: 画图 + 发桥接事件
- `topology_interaction.py`: 当前工况到 UI 交互模型的纯映射
- `app.py`: 状态持有和界面装配

### 5.2 drawer 内容边界

`detail_drawer.py` 继续负责“内容片段”构建，保留 `build_drawer_content()` 作为当前 trace / output / checks 的复用入口。

但边界改为：

- tabs 容器、切换、关闭按钮：NiceGUI 原生组件
- tab body：允许继续使用 `DrawerContent` 中的 HTML 片段，通过 `ui.html(...)` 放入 panel

也就是说，本轮不重写抽屉内容生成器，只把“外层交互容器”从纯 HTML 字符串改为 NiceGUI 原生组件。

### 5.3 `viewmodels.py` 的调整

`build_stage1_workbench_view()` 不再直接调用 `build_stage1_graph()`。  
block 详情改为消费“当前结果快照”，保证和页面当前结果一致。

---

## 6. 测试策略

本轮以“纯函数回归 + 页面状态回归”为主，不强依赖真实浏览器驱动。

至少补以下测试：

1. 修改输入后，`build_stage1_workbench_view()` 的 block 详情同步变化
2. `build_topology_block_values()` 不再把力按扭矩单位展示
3. `build_popup_model()` / `build_drawer_model()` 能从当前结果构造正确内容
4. Watch items 在重算后能刷新为新值
5. watch item 缺失时渲染为 `—`
6. `get_topology_bind_js()` 包含 background 关闭事件与 block 级 timer

---

## 7. 验收标准

满足以下条件才视为本轮完成：

1. 单击电机、齿条、轴承可以打开 popup，再点空白区关闭
2. 双击蜗杆轴、蜗轮轴、蜗杆蜗轮、齿条啮合可以打开 drawer，再点空白区关闭
3. popup / drawer 里的 Pin 能把值加入 Watch Panel，Unpin 能移除
4. 修改输入并点击“重新计算”后，Watch Panel 数值会刷新
5. 修改几何或支承参数后，block details 与当前结果一致，不再显示旧默认值
6. watch item 缺失时显示 `—`
7. 所有相关测试通过

---

## 8. 风险

- NiceGUI 页面重渲染后，JS 绑定仍需依赖 `ui.run_javascript()` 注入，因此需要保持绑定逻辑幂等。
- popup / drawer 改成原生组件后，原有 HTML 生成器会部分保留为数据或样式参考，但不应再承担交互逻辑。
- 若后续要恢复参数扫描和导出按钮，需要继续沿用“原生组件处理业务、HTML 只负责静态绘制”的边界。
