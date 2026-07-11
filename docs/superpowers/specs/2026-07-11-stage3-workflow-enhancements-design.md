# 批次3 设计:工作流增强

日期:2026-07-11
状态:设计定稿,待实施(依赖批次2 合并)
上游:`docs/superpowers/specs/2026-07-11-stage1-workbench-ux-roadmap.md` 第 6 节
前置:批次2(`2026-07-11-stage2-topology-coordinate-system-design.md`)提供 scene 锚点、视口矩阵、`__epsCenterOnNode` API

> 用户已授权按 roadmap 直接定稿;本文档中标 **[默认决策]** 的条目是设计者代为选定的口径,审阅时可推翻。

---

## 1. 范围与分组

roadmap 批次3 共 7 项,按依赖与主题拆成两个实施计划(各自独立分支、独立验收):

| 计划 | 内容 | roadmap 价值序 |
|------|------|:---:|
| **3A 画布与导航** | 画布探针、下钻+面包屑、快捷键+命令面板 | #1、#2、#7 |
| **3B 工况与数据工作流** | A/B 工况对比、Sweep 数据检查器、诊断面板、模型文件化 | #3、#4、#5、#6 |

3A 先行(全部依赖批次2 锚点/视口);3B 其后(依赖 3A 无硬耦合,依赖批次2 的 scene JSON)。

## 2. 3A-1 画布探针(对标 Simulink port value display)

**现状**:`WatchPanelState`(`watch_panel.py`)持有 `WatchItem(source_block_id, port, field, label)` 列表,`refresh(results)` 刷新数值;仅在 dock Watch 面板显示。

**设计**:
- Pin 过的观测值以小标签贴在画布对应块旁:新函数 `build_probe_labels(scene, watch_state) -> str`(topology.py 或新 probe 模块),按 `source_block_id` 找到 scene 节点 rect,在节点右上角外侧以世界坐标渲染小标签(monospace 数值 + 单位,白底 1px 边框,Porsche 风格);
- 同一块多个探针**垂直堆叠**(按 label 排序,偏移 = 序号 × 行高);
- 探针位于 `.topology-zoom-content` 内,随视口矩阵缩放平移,无需独立定位逻辑;
- 重算后随 `render_workbench` 全量刷新自动更新(与画布数值同一管线,无需增量刷新);
- **[默认决策]** 探针只读展示,不承载交互;增删管理仍在 dock Watch 面板(roadmap 原文如此)。点击探针不选中块(避免与节点点击区争抢)。

**测试**:HTML 子串断言(data-probe 属性、堆叠偏移、数值格式沿用 `_format_value` 千分位);无 watch 项时不渲染探针层。

## 3. 3A-2 下钻 + 面包屑

**现状**:选中轴类块时,画布下方内联渲染 `shaftbox`(`build_shaft_layout` + `render_shaft_svg`,自由体/剪力弯矩雏形)。

**设计**:
- `TopologySelectionState` 增加 `view_mode: str = "topology"`(`"topology" | "shaft_detail"`)与 `detail_block_id: str | None`;
- **双击**轴类块(input_pinion_shaft / worm_shaft / wheel_shaft)进入该轴详图视图:`get_topology_bind_js` 增加 `dblclick` 监听,派发 `clickType: "dblclick"`,服务端据此切 `view_mode`;
- 详图视图占据整个画布列:顶部面包屑 `拓扑 › 蜗杆轴`(根节点可点,返回拓扑视图),下方全尺寸渲染 `render_shaft_svg`;
- Esc 键返回拓扑视图(与 3A-3 快捷键共用监听);
- 选中态联动:进入下钻时该块保持选中,右栏详情同步;返回后选中态保留;
- **[默认决策]** 原「选中即在画布下方内联渲染 shaftbox」移除——详图归入下钻视图,画布保持纯拓扑(信息密度更清晰,双击手势与 Simulink 习惯一致)。

**测试**:selection state 纯函数直测(view_mode 切换/返回);bind JS 子串断言(dblclick);`_render_topology_column` 接线断言(view_mode 分支/面包屑 HTML);非轴类块双击不进入下钻。

## 4. 3A-3 快捷键与命令面板

**设计**:
- 全局键监听(纯 JS,`document.addEventListener('keydown')`,**输入框聚焦时全部旁路**——`event.target` 为 input/textarea/select 时直接 return):
  - `F` = fit(批次2 已实现,此处仅确认接线);
  - `+`/`-` = 步进缩放(视口中心为焦点);
  - `Esc` = 取消选中;若在下钻视图则先返回拓扑;
  - `Ctrl/⌘ + K` = 打开命令面板;
- **命令面板**:居中浮层,输入框 + 块列表(中文名/英文名/block_id 三字段包含匹配,**[默认决策]** 简单子串匹配不做模糊算法);↑↓ 选择、Enter 确认 → 选中该块并调批次2 的 `__epsCenterOnNode` 居中;Esc 关闭;
- **[默认决策]** 面板内容为「跳转选中块」单一命令类型,不做通用命令注册框架(YAGNI,roadmap 只要求按名称跳转)。

**测试**:JS 子串断言(键绑定/输入框旁路/`__epsCenterOnNode` 调用);面板 HTML 断言(候选列表数据来自 BLOCK_TITLES)。

## 5. 3B-1 A/B 工况对比

**设计**:
- `WorkbenchState` 增加 `cases: dict[str, dict[str, Any]]`(命名参数集 = form_data 深拷贝快照)与 `compare: CompareState | None`(`CompareState(case_a: str, case_b: str)`);
- dock 新增「工况 CASES」tab:保存当前参数为命名工况(文本框+按钮)、工况列表(载入/删除)、选 A 选 B 进入对比、退出对比;
- 对比模式下:两组参数各跑一次 `build_dual_pinion_graph`,画布块值显示 `基准值 → 对比值 (Δ%)`(`Δ% = (B−A)/|A|`,A=0 时显示 `—`);右栏摘要双列(A 列 / B 列);
- **[默认决策]** 严格 2-way 对比(不做 N-way);工况仅存会话内存(文件持久化归 3B-4 `.epsmodel`);对比模式下详情面板与 Watch 仍显示当前(B)工况单值,不做双列(控制范围,roadmap 未要求);Δ% 用中性色 monospace 不做红绿(载荷增大未必是坏事);
- 对比模式与脏状态交互:进入对比即以两个快照为准,表单编辑触发的脏状态提示照常,但重算只作用于当前工况 B。

**测试**:cases 快照/载入纯函数直测;Δ% 计算(含 A=0 边界);对比模式下块值格式断言(`→` 与 `Δ%`);退出对比恢复单值。

## 6. 3B-2 Sweep 数据检查器

**现状**:dock Sweep tab 单参数单次扫描,`render_sweep_chart_html(df, x_param)` 输出**手写 SVG 图表**(`_LINE_COLORS` 已预置 5 色),`_run_sweep_safely` 产出 DataFrame。

**设计**:
- `SweepRun` dataclass:`id, param_path, label, df, visible: bool`;`WorkbenchState` 增加 `sweep_runs: list[SweepRun]`(会话内存);
- 每次执行扫描**追加**为一条 run(不再覆盖);run 列表带可见性 checkbox 与删除按钮;
- 图表扩展:`render_sweep_chart_html` 改为接受多 run 叠加(每 run 一色,超 5 条循环色板;图例区显示 run label);**[默认决策]** 沿用既有手写 SVG 图表引擎而非引入 plotly——roadmap 原文写 plotly,但现实现是 Porsche 风格 SVG 且 `_LINE_COLORS` 本就为多曲线预留,引入 plotly 会带来视觉割裂与前端依赖,收益(hover/交互缩放)非本项刚需;
- **[默认决策]** 多 run 的 x 参数不同时,x 轴按各自参数归一化显示会误导——限制:叠加图仅显示与最新 run **同 x 参数**的 runs,其余在列表中置灰(提示「x 参数不同,不可叠加」);
- CSV 导出:全部可见 runs 合并导出(`ui.download`,列:run_label, param, x, 各输出列)。

**测试**:run 追加/删除/可见性纯函数直测;同 x 参数过滤;多曲线 SVG 子串断言(≥2 条 polyline/path 与图例);CSV 内容断言。

## 7. 3B-3 诊断面板

**设计**:
- 新纯函数 `build_diagnostics_model(input_data, result) -> list[DiagnosticEntry]`(topology_interaction.py):汇总全部块的 `checks.warnings`(含批次2 已上抛的轴承警告,标注来源如 `BRG·L`)与求解异常(error_message)为条目 `DiagnosticEntry(block_id, block_title, source_label, severity, message)`;severity:`error`(求解失败)> `warning`(校核警告);
- dock 新增「诊断 DIAGNOSTICS」tab:表格(块 / 来源 / 消息),按 severity 排序;tab 标签带计数徽章(如 `诊断 (3)`,0 时不显示计数);
- 点击行 → 选中对应块(接入现有 `on_select_block`);
- **[默认决策]**「未连接端口」检测:当前固定模板装配不存在未连接端口场景,本期不做,接口预留(DiagnosticEntry.severity 支持扩展),roadmap 该子项记为模板化装配(阶段2 计算侧)到位后再补。

**测试**:diagnostics 模型纯函数直测(警告/错误/空三态、排序、轴承来源标注);tab 计数徽章断言;行点击接线断言。

## 8. 3B-4 模型文件化(.epsmodel)

**设计**:
- 文件格式(JSON,UTF-8):

```json
{
  "version": 1,
  "app": "epsloadpath",
  "scene": { "...": "批次2 scene_to_json 输出,前向兼容占位" },
  "cases": { "基准": { "...form_data..." }, "高载": { "..." } },
  "active_case": "基准"
}
```

- 保存:当前 `cases`(含未命名的当前参数,自动存为「当前」)+ scene 序列化 → `ui.download('模型名.epsmodel')`;
- 载入:`ui.upload` → 校验 `version`/`app` → 恢复 cases 与 active_case → 以 active_case 参数重算;**[默认决策]** v1 载入时 `scene` 字段仅校验不应用(拓扑仍是内置固定模板——scene 可编辑要等建模器,本字段为前向兼容预留,文档明示);
- 校验失败(版本不符/JSON 损坏/缺字段/参数 schema 不过 pydantic)→ 顶栏错误横幅中文报错,不改动当前状态;
- **[默认决策]** 不做「最近文件列表」:Web 模式无法重开本地路径,做假列表(缓存内容进 localStorage)会误导文件真相源,推迟到 native 桌面模式成为主形态时再议(roadmap 该子项裁剪,记录于此)。

**测试**:序列化 round-trip;版本/损坏/缺字段三类拒绝路径;载入后重算接线断言;与 3B-1 cases 的集成(载入覆盖会话 cases 前有确认提示)。

## 9. 明确不做(YAGNI,全批次)

- minimap(探针落地后单独评估,roadmap 原文);
- N-way 工况对比、对比结果持久化为报告;
- plotly 迁移(见 3B-2 决策);
- 通用命令注册框架(命令面板只做块跳转);
- 未连接端口诊断(等模板化装配);
- 最近文件列表(见 3B-4 决策);
- 探针拖拽重定位/探针内联编辑。

## 10. 验收标准

**3A**:
- [ ] Pin 任意值后画布对应块旁出现探针标签,重算后数值原地更新,随视口缩放平移
- [ ] 双击轴块进入详图 + 面包屑返回,Esc 可退出;非轴块双击无效果
- [ ] F/+/−/Esc/Ctrl+K 全部生效且在输入框聚焦时旁路;Ctrl+K 可按中文名跳转选中并居中块
- [ ] 全部 pytest 通过,批次2 基线无回归

**3B**:
- [ ] 可保存/载入/删除命名工况;A/B 对比下画布块值显示 `A → B (Δ%)`,右栏摘要双列;退出对比恢复
- [ ] 多次扫描叠加多曲线,可见性可切换,CSV 导出含全部可见 runs;不同 x 参数的 run 不可误叠加
- [ ] 诊断 tab 汇总全部警告并计数,点击行选中对应块
- [ ] `.epsmodel` 保存→载入 round-trip 后状态一致;三类非法文件被拒绝且不污染当前状态
- [ ] 全部 pytest 通过,3A 基线无回归
