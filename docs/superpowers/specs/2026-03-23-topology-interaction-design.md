# EPS Stage1 拓扑图交互设计 v1

> 日期: 2026-03-23
> 状态: 设计稿
> 范围: Stage1 传动链拓扑图重构、Block 交互、详情面板、导出功能

---

## 1. 目标

将当前静态 SVG 拓扑图升级为交互式 HTML 拓扑图，支持：

- Porsche Engineering 精密工程风格渲染
- 单击原位弹出轻量信息（轴承、电机、齿条）
- 双击打开右侧详情抽屉（啮合、轴）
- Watch Panel 观测点钉选
- 参数扫描与响应曲线
- 三层结果导出

---

## 2. 视觉风格

遵循 CLAUDE.md `### 视觉风格 — Porsche Engineering 精密工程风` 章节定义。

**与现有 UI 的迁移策略**：全局迁移。现有 `app.py` 中的 Claude 主题 CSS（圆角、渐变、IBM Plex Sans）将被替换为 Porsche Engineering 风格。迁移范围包括 hero 区域、summary 卡片、表单面板、拓扑图等所有 UI 组件。不保留两套风格并存。

核心要素摘要：

| 要素 | 规范 |
|------|------|
| 背景 | `#f2f0ed` 暖灰 |
| Block 卡片 | `#ffffff`，`border: 1px solid #d0ccc6`，圆角 `0` |
| 强调色 | `#cc0000` 仅用于关键数值和啮合标识 |
| 字重 | 700 中文标签 / 400 英文大写分类 / 300 单位 |
| 数值 | monospace，数值与单位分行 |
| 轴承 | 双圆环符号，FIX 红框 / FLT 灰框 |
| 啮合 | 上下双线 + 缩写（WG / PR），无边框 |
| 连接线 | 结构线 `1px solid #d0ccc6`，啮合路径 `1px dashed #cc0000` opacity 0.3 |

---

## 3. 拓扑图布局

### 3.1 Block 清单

| Block ID | 类型 | 中文 | 英文分类标签 | 尺寸级别 |
|----------|------|------|-------------|---------|
| `motor` | 电机 | 电机 | MOTOR | 中 |
| `worm_shaft` | 轴 | 蜗杆轴 | WORM | 大 |
| `wheel_shaft` | 轴 | 蜗轮轴 | WHEEL | 大 |
| `rack` | 齿条 | 齿条 | RACK | 横条 |
| `worm_mesh` | 啮合 | 蜗轮啮合 | WG | 符号 |
| `helical_rack` | 啮合 | 齿条啮合 | PR | 符号 |
| `brg_worm_L` | 轴承 | 蜗杆轴承 L | FIX | 圆环 |
| `brg_worm_R` | 轴承 | 蜗杆轴承 R | FLT | 圆环 |
| `brg_wheel_L` | 轴承 | 蜗轮轴承 L | FIX | 圆环 |
| `brg_wheel_R` | 轴承 | 蜗轮轴承 R | FLT | 圆环 |

### 3.2 物理拓扑布局

```
            [BRG·L]  [BRG·R]
               |        |
  [MOTOR] ── [蜗杆轴]
                  |
               ═══WG═══
                  |
              [蜗轮轴] ── [BRG·L]
               |    |      [BRG·R]
              ═══PR═══
                  |
               [齿条]
```

布局采用固定坐标，针对 Stage1 优化。轴为中心纵向排列，啮合为水平桥接，轴承在轴的侧面。

### 3.3 渲染技术

- 使用 NiceGUI `ui.html()` 嵌入 HTML/CSS/JS
- Block 为 `<div>` 元素，绝对定位
- 连接线用内嵌 `<svg>` 的 `<line>` 元素
- 事件桥接机制：每个可交互 block 的 `<div>` 绑定 JS 事件，通过 `emitEvent()` 发送到 NiceGUI Python 端。使用 300ms 延迟计时器区分单击和双击——单击触发后启动计时器，300ms 内收到双击则取消单击处理，直接执行双击逻辑。这避免了双击时先弹出卡片再打开抽屉的闪烁问题

---

## 4. 交互设计

### 4.1 Block 分类

| 交互类型 | Block | 原因 |
|----------|-------|------|
| 单击原位弹出 | 轴承、电机、齿条 | 无计算过程，展示值即可 |
| 双击详情抽屉 | 蜗轮啮合、齿条啮合、蜗杆轴、蜗轮轴 | 有计算过程、公式链、trace |

判断标准：**该 block 是否有自己的求解过程**。轴承是虚拟展示 block（数据来源于轴的求解结果），无独立计算，原位弹出足够。

### 4.2 单击原位弹出

**触发**：单击 block

**弹出内容**：紧凑小卡片，出现在 block 旁边（不遮挡 block 本身）

**轴承弹出卡片示例**：

```
┌──────────────────┐
│ Lager A · FIX    │
│ ──────────────── │
│ Fx    -12.3   N  │
│ Fy    456.7   N  │
│ Fz    -89.0   N  │
│ ──────────────── │
│ [Pin]            │
└──────────────────┘
```

**电机弹出卡片示例**：

```
┌──────────────────┐
│ Motor            │
│ ──────────────── │
│ T      3.50  Nm  │
│ n    1500    rpm  │
│ ──────────────── │
│ [Pin]            │
└──────────────────┘
```

**收起**：单击空白区域

**样式**：白色直角卡片，`box-shadow: 0 2px 8px rgba(0,0,0,0.1)`，与拓扑图同风格

### 4.3 双击详情抽屉

**触发**：双击 block

**布局**：

```
┌──────────────────────┬──────────────────────────┐
│                      │ 蜗轮啮合 · WG Mesh       │
│   拓扑图             │ ─────────────────────── │
│   （缩窄但可见）      │  [输入] [Trace] [输出] [校核] │
│                      │                          │
│                      │  （当前 tab 内容）         │
│                      │                          │
│                      │  [导出 JSON] [导出 MD]    │
└──────────────────────┴──────────────────────────┘
```

**拓扑图缩窄比例**：约 40%，详情面板占 60%

**Tab 内容**：

| Tab | 内容 |
|-----|------|
| 输入 | 所有输入端口的参数名、值、来源（静态输入 / 上游 block） |
| Trace | 计算步骤列表，每步：步骤名、公式表达式、代入值、结果 |
| 输出 | 所有输出端口的名称、值、下游连接目标，每个值旁有 [Pin] 按钮 |
| 校核 | 残差值、假设条件列表、边界检查结果（通过/警告/超限） |

**切换**：双击另一个 block → 抽屉内容平滑切换，不关闭再打开

**关闭**：单击拓扑图空白区域 → 抽屉收起，拓扑图恢复全宽

---

## 5. Watch Panel

### 5.1 功能

- 用户从弹出卡片或详情抽屉中点击 [Pin] 按钮，将某个输出值钉到 Watch Panel
- Watch Panel 常驻在页面底部或拓扑图下方
- 每次重新计算后，Watch Panel 中的值自动刷新

### 5.2 Watch Panel 布局

```
┌─ Watch Panel ─────────────────────────────────────────────┐
│ brg_worm_L.Fy: 456.7 N  │  worm_mesh.T_out: 87.2 Nm    │
│ brg_wheel_R.Fz: -23.1 N │  helical_rack.F_rack: 4521 N │
│                                                           │
│ [Sweep All]  [导出 CSV]  [清空]                           │
└───────────────────────────────────────────────────────────┘
```

### 5.3 数据模型

```python
@dataclass
class WatchItem:
    """观测点。"""
    block_id: str       # e.g. "worm_shaft"
    port_name: str      # e.g. "left_reaction"
    sub_field: str | None  # e.g. "force_y_N"（嵌套字段）
    label: str          # 显示标签
```

每次 DAG 执行后，遍历 `watch_items` 从结果字典中提取值刷新显示。

---

## 6. 参数扫描

### 6.1 入口

- Watch Panel 中 [Sweep All] 按钮
- 或单个观测值旁的 [Sweep] 按钮

### 6.2 配置弹窗

```
┌─ 参数扫描配置 ──────────────────────────┐
│ 扫描参数: [motor.torque_Nm        ▼]   │
│ 起始值:   [1.0  ]                       │
│ 终止值:   [10.0 ]                       │
│ 步数:     [20   ]                       │
│ 观测点:   ☑ brg_worm_L.Fy              │
│           ☑ worm_mesh.T_out             │
│           ☑ helical_rack.F_rack         │
│                      [执行扫描]          │
└──────────────────────────────────────────┘
```

扫描参数下拉列表从 DAG 的所有静态输入中生成。

### 6.3 执行与输出

```python
@dataclass
class SweepConfig:
    """参数扫描配置。"""
    target_block: str
    target_param: str
    start: float
    end: float
    steps: int
    watch_items: list[WatchItem]

def execute_sweep(
    graph_factory: Callable[[], AssemblyGraph],
    config: SweepConfig,
) -> pd.DataFrame:
    """执行参数扫描，返回结果表。

    每次迭代创建新 graph 实例，避免修改共享状态。
    扫描完成后不影响主界面的 graph 对象。
    """
    values = np.linspace(config.start, config.end, config.steps)
    rows = []
    for val in values:
        graph = graph_factory()
        graph.set_input(config.target_block, config.target_param, val)
        results = graph.execute()
        row = {config.target_param: val}
        for item in config.watch_items:
            row[item.label] = extract_watch_value(results, item)
        rows.append(row)
    return pd.DataFrame(rows)
```

输出：
- Plotly 图表：X = 扫描参数，每个观测点一条曲线（subplot 或叠加）
- 结果表格（可直接导出 CSV）

---

## 7. 三层导出

| 层次 | 触发位置 | 内容 | 格式 |
|------|---------|------|------|
| 单 Block | 详情抽屉 [导出] 按钮 | 输入 + trace + 输出 + 假设 | JSON / Markdown |
| Watch Panel | Watch Panel [导出 CSV] | 所有钉选观测点的当前值 | CSV |
| 参数扫描 | 扫描结果页 [导出] | 完整扫描表 + 图表 | CSV + HTML（含 Plotly 图） |

---

## 8. 文件结构变更

### 新增文件

```
src/epsloadpath/ui/
  topology.py          # 交互式拓扑图 HTML 生成 + 事件绑定
  block_popup.py       # 单击弹出卡片内容生成
  detail_drawer.py     # 双击详情抽屉内容生成
  watch_panel.py       # Watch Panel 组件
  sweep.py             # 参数扫描执行与结果展示
  export.py            # 三层导出逻辑
```

```
src/epsloadpath/assemblies/
  sweep.py             # SweepConfig + execute_sweep（计算逻辑，非 UI）
```

注意：`SweepConfig` 和 `execute_sweep` 是计算逻辑，按 CLAUDE.md 规范（"core/ 层纯计算逻辑，ui/ 层只做展示和交互"）放在 `assemblies/` 层。`ui/sweep.py` 只负责配置弹窗和结果图表渲染，调用 `assemblies/sweep.py` 执行计算。

`WatchItem` 也放在 `assemblies/sweep.py`，因为 `execute_sweep` 依赖它提取结果值。

### 修改文件

```
src/epsloadpath/ui/
  app.py               # 主布局重构：拓扑图 + 详情抽屉 + Watch Panel，全局迁移 Porsche 风格
  viewmodels.py        # 移除旧拓扑 SVG 引用，增加虚拟轴承 Block 映射
  topology_diagram.py  # 废弃（被 topology.py 替代），先保留文件，viewmodels.py 迁移后删除
```

### 不变

```
src/epsloadpath/modules/     # 模块层不改
src/epsloadpath/core/        # 核心层不改
```

---

## 9. 轴承虚拟 Block 机制

轴承在计算 DAG 中不是独立 block，反力来自 `ShaftBlock` 的求解结果。

在 UI 层，轴承作为**虚拟展示 block** 处理：

```python
def extract_bearing_display(shaft_result: BlockResult, bearing_name: str) -> dict:
    """从轴求解结果中提取轴承反力用于展示。"""
    reaction = shaft_result.outputs[f"{bearing_name}_reaction"]
    return {
        "name": reaction.name,
        "force_x_N": reaction.force_x_N,
        "force_y_N": reaction.force_y_N,
        "force_z_N": reaction.force_z_N,
    }
```

拓扑图上的轴承 block 显示这些提取值，数据源与轴 block 内部完全一致。

### 9.2 虚拟 Block 到 WatchItem 的映射

轴承 Pin 时，`WatchItem` 使用实际数据路径：

| 虚拟 Block ID | WatchItem.block_id | WatchItem.port_name | WatchItem.sub_field |
|----------------|-------------------|---------------------|---------------------|
| `brg_worm_L` | `worm_shaft` | `left_reaction` | `force_x_N` / `force_y_N` / `force_z_N` |
| `brg_worm_R` | `worm_shaft` | `right_reaction` | 同上 |
| `brg_wheel_L` | `wheel_shaft` | `left_reaction` | 同上 |
| `brg_wheel_R` | `wheel_shaft` | `right_reaction` | 同上 |

`WatchItem.label` 使用虚拟 Block 名称（如 `brg_worm_L.Fy`）方便用户识别。

---

## 10. 不在本版范围

- 拖拽自由组装
- Override 中间值覆盖
- 多工况批量对比
- 动态仿真 / ODE
- 自动布局 / 力导向图
- D3.js 等外部 JS 库

---

## 11. 技术决策摘要

| 决策 | 选择 | 理由 |
|------|------|------|
| 渲染方式 | HTML/CSS + 内嵌 SVG 连线 | 固定拓扑无需自动布局，最简方案 |
| 事件绑定 | onclick/ondblclick → NiceGUI 回调 | NiceGUI 原生支持 |
| 详情面板 | 右侧抽屉 | 保持拓扑图可见，切换 block 无需返回 |
| 轻量信息 | 原位弹出小卡片 | 轴承/电机/齿条信息量小，不值得打开抽屉 |
| 轴承建模 | 虚拟展示 block | 反力是轴的求解结果，拆成独立计算 block 增加不必要的耦合 |
| 参数扫描 | for 循环 + DataFrame | DAG 执行毫秒级，20 点瞬间完成 |
| 打包 | PyInstaller + NiceGUI native mode | 方案 A 无额外 JS 依赖，打包最简单 |
