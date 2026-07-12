# 批次2 设计:拓扑坐标系统重构

日期:2026-07-11
状态:已审阅修订,可按配套计划实施
上游:`docs/superpowers/specs/2026-07-11-stage1-workbench-ux-roadmap.md` 第 5 节(P2 #12-15)
前置:批次1 已合并 main(`a9cf566`),285 tests 全绿

> 文档优先级:本文是 roadmap 第 5 节的落地设计。D2/D3/D4 已明确替代 roadmap 中“全 SVG/foreignObject、全局三元轴、双渲染器 flag”草案;执行时以本文和配套 Stage 2 Plan 为准,roadmap 仅保留问题背景与目标。

---

## 1. 目标

1. 消灭 `topology.py` 中手写像素坐标与魔法数连线(P2 #12);
2. 建立 world→screen 单一视口变换,支持以光标为中心缩放、真 fit、真平移(P2 #13);
3. 把计算内核既有的**轴局部坐标系约定**(x=轴向、y=切向、z=径向)在 UI 与文档中显性化(P2 #14);
4. 拓扑结构可序列化为 JSON(P2 #15);
5. 顺带修复批次1 遗留 #1:轴承 warnings 上抛到承载轴徽章,让校核警告徽章有真实数据源。

## 2. 已敲定的关键决策(用户确认)

| # | 决策 | 结论 | 理由 |
|---|------|------|------|
| D1 | 批次范围 | 全部 4 项 P2 一次到位 | #15 在 scene 建成后边际成本低;#14 因约定既存而变小;批次3 多项依赖 #12+#13 |
| D2 | 渲染路线 | **HTML+变换矩阵**(非 roadmap 草案的全 SVG/foreignObject) | 节点是富 HTML(中文排版/字重/徽章/data-block);`packaging/win` pywebview 老 WebView 回退下 foreignObject 有兼容风险;此路线迁移量最小、视觉零回归 |
| D3 | 坐标系口径 | **仅局部系显性化**,不加全局三元轴 | 内核与 `docs/formulas/worm_gear_forces.md:117` 已定局部系;画布是示意图非几何布局,放全局轴会误导 Fx/Fy/Fz 语义 |
| D4 | 迁移策略 | **就地分步**(每步全绿),不做双渲染器环境变量 | 已选路线下新旧共享 90% 代码,flag 期双倍维护不划算;回滚=git revert 单步 |

## 3. 架构

```
topology_model.py (新, 纯数据层)      topology.py (改造)            workbench_layout.py (改造)
┌────────────────────────┐   ┌──────────────────────────┐   ┌──────────────────────────┐
│ TopologyScene          │ → │ 卡片/啮合/轴承 HTML 生成    │ → │ 视口矩阵 {k, tx, ty}      │
│  nodes / edges / ports │   │ (结构不变, 坐标改从 scene) │   │ 单一 CSS transform 应用于  │
│ build_dual_pinion_scene│   │ 连线从 port 锚点计算        │   │ .topology-zoom-content    │
│ anchor() 锚点解析       │   └──────────────────────────┘   └──────────────────────────┘
│ scene ↔ JSON (version) │ → topology_svg_export.py (新, 纯 SVG 导出器, 无交互)
└────────────────────────┘
```

依赖单向:`topology_model` 不依赖任何 UI 框架;`topology.py` 与导出器只读 scene;视口 JS 只管矩阵,不感知 scene 内容。

## 4. 组件设计

### 4.1 `src/epsloadpath/ui/topology_model.py`(新)

frozen dataclass(slots),按 roadmap 5.2:

```python
@dataclass(frozen=True, slots=True)
class PortSpec:
    id: str                  # "worm_shaft.left"
    side: str                # "left" | "right" | "top" | "bottom"
    offset: float            # 0..1,沿该边的相对位置
    kind: str                # "load" | "support" | "frame"

@dataclass(frozen=True, slots=True)
class NodeSpec:
    id: str                  # 与现有 data-node 一致
    kind: str                # "card" | "bearing" | "mesh"
    x: float; y: float       # 世界坐标(左上角)
    width: float; height: float
    label_cn: str
    label_en: str = ""
    block_id: str | None = None
    vertical: bool = False
    ports: tuple[PortSpec, ...] = ()

@dataclass(frozen=True, slots=True)
class EdgeSpec:
    id: str
    source: str              # PortSpec.id
    target: str              # PortSpec.id
    kind: str                # "load"(红虚线箭头) | "constraint"(灰实线)

@dataclass(frozen=True, slots=True)
class TopologyScene:
    nodes: tuple[NodeSpec, ...]
    edges: tuple[EdgeSpec, ...]
    world_width: float       # 960
    world_height: float      # 800
```

- `build_dual_pinion_scene() -> TopologyScene`:现有 `_INPUT_SHAFT`/`_BRG_WORM_R`/`_TIE_ROD_L` 等常量的值原样迁入(批次2 **不重排布局**,坐标数值不变);
- `anchor(scene, port_id) -> tuple[float, float]`:由节点 rect + side + offset 解析锚点世界坐标,是连线端点的**唯一来源**;
- `scene_to_json(scene) -> str` / `scene_from_json(text) -> TopologyScene`:JSON 带 `"version": 1`,round-trip 无损。内置模板仍以代码为真相源;JSON 仅提供导出/加载能力与测试 fixture。**不做编辑器、不做文件管理 UI**(后者属批次3 #6)。
- `validate_scene(scene)` 必须严格拒绝:重复 node/port/edge id、悬空 port、非法 `side/kind`、offset 越界、非有限坐标、非正 world/node 尺寸和错误字段类型。对外 JSON 不做 Python 弱类型强转(例如字符串 `"false"` 不得被解析为 `True`)。

### 4.2 `topology.py` 改造(就地,三步中的第 1、2 步)

- `get_topology_layout_rects()` 改为从 scene 推导——既有布局间距测试原样通过,即第 1 步 parity;
- `_render_connections()` 的 18 条边(9 load + 9 solid)改为遍历 `scene.edges` + `anchor()` 生成;批次1 的箭头语义、正交布线、marker 定义不变。**parity 断言:每条边端点数值与批次1 输出逐一相等**(以批次1 渲染输出为快照基准);
- 卡片/啮合/轴承渲染函数只改坐标实参来源,HTML 结构与属性(data-node/data-block/data-static/data-warning)零变化。

### 4.3 视口变换(`workbench_layout.py` 改造,第 3 步)

淘汰 scroll+CSS 变量(`--topology-fit-scale × --topology-user-scale`)拼凑,JS 维护矩阵 `{k, tx, ty}`,以单一 `transform: translate(tx,ty) scale(k)` 应用于 `.topology-zoom-content`:

- **zoom-to-cursor**:`t' = p − (k'/k)(p − t)`(p 为光标在容器内坐标),绑定 Ctrl/⌘+滚轮;工具条 +/− 以视口中心为焦点走同一公式;
- **fit**:由 world 包围盒(960×800)与容器可视尺寸解析求 k 与居中 t;绑定 `F` 键与双击空白;顺带解决批次1 遗留 #3(画布偏小);
- **pan**:pointer 拖拽直接改 `tx/ty`(替代 scrollLeft hack);
- **refresh 重绑**:NiceGUI refresh 会替换画布/工具条 DOM。监听必须采用 document 事件委托,或对**当前元素实例**做可重复绑定;禁止用一次性全局布尔门闩捕获旧 DOM。refresh 后 wheel/pan/+/-/重置/居中必须继续可用;
- 兼容口径:`topologyUserPanned` 的 sessionStorage 语义、「重置/居中」按钮、缩放百分比显示(100%=fit)全部接到矩阵,与批次1 行为一致;旧的 `eps.wb.topologyUserScale`(localStorage)随 CSS 变量链一并删除——矩阵态挂 `window.__epsViewport`,刷新内保留、重开标签回 fit(跨会话缩放持久化价值存疑,不再保留);
- **resize 语义**:resize 前处于 fit 时重新求解 `k/tx/ty` 继续 fit;用户已主动缩放或平移时保留视图中心与用户矩阵,仅更新 `kFit` 百分比基准;
- k 钳制 `[0.35, 3.0]`(上限从 1.5 放宽:真矩阵下放大无布局副作用);
- 矩阵任一值非有限、`k<=0` 或 DOM 尺寸无效时不得继续套公式:尺寸无效则早退,状态非法则下一帧恢复 fit;
- 暴露 `window.__epsCenterOnNode(nodeId)`(平移使指定节点居中)——批次3 命令面板与探针依赖此 API。

### 4.4 局部坐标系显性化

1. 每根轴卡片旁沿轴线方向渲染小型 `x→` 轴向指示(SVG,世界坐标,随视口变换);竖直轴(输入小齿轮轴/助力小齿轮轴)箭头朝下,水平轴(蜗杆轴)朝右,与各轴 `position_x_mm` 增长方向一致;
2. 详情面板 Fx/Fy/Fz 标签加 tooltip:「x=轴向 / y=切向 / z=径向(该轴局部系)」;
3. UI 层新增 `FRAME_NOTES: dict[str, str]` 映射(`topology_interaction.py`,按 block_id 给出局部系定义与符号约定),`DetailModel` 增加可选 `frame_note` 字段,详情「输出结果」tab 顶部显示——核心 `BlockMeta` 不动(计划期决策:避免触碰 `core/`);
4. 新文档 `docs/formulas/shaft-local-frames.md`:固化约定,与 `worm_gear_forces.md:117` 同源交叉引用,含各轴正方向图示(ASCII/SVG)与蜗杆-蜗轮 90° 坐标旋转关系。

### 4.5 SVG 导出器 `src/epsloadpath/ui/topology_svg_export.py`(新)

`export_topology_svg(scene, values, warning_flags) -> str`:由同一 scene 生成自包含纯 SVG(rect+text+line,无 HTML/foreignObject/交互),用于报告与分享。字体退化为 sans-serif 通用族;不要求与画布像素级一致,要求拓扑结构、数值、边语义完整。UI 入口:dock「导出」tab 增加「导出拓扑 SVG」按钮(`ui.download`)。

### 4.6 轴承校核推导与 warnings 上抛(批次1 遗留 #1)

**事实修正**(计划期核实):双小齿轮 graph 中没有 bearing block,轴承反力只是轴输出端口;`BearingSpec` 仅有 `name + position_x_mm`,无轴承型号——即当前结果集中不存在可上抛的轴承 warnings。据此本项的完整路径:

1. `schemas/inputs.py` 的 `BearingSpec` 增加**可选**字段 `designation: str | None = None`(增量、向后兼容,schemas 不在禁改清单;`modules/`、`assemblies/`、`core/` 仍零改动);
2. 示例参数在 `ui/presets.py` 为蜗杆轴与助力轴轴承填入参数库已有型号(`6205`),输入小齿轮轴轴承留空(演示可选性);
3. UI 映射层(`topology_interaction.py`)新增 `build_bearing_check_results(input_data, result) -> dict[str, BlockResult]`:对每个**有型号**的轴承,取对应轴 reaction 调用核心 `BearingBlock.calculate({"reaction": ..., "speed_rpm": ..., "config": {"designation": ...}})`——计算仍在 `modules/bearing.py`,UI 层只做接线,符合「ui 层不含计算逻辑」。蜗杆轴速度取 `motor.output_speed_rpm`,仅在 `>0` 时得到 L10h;当前 UI 默认速度为 0,应显示 `—(静态工况无寿命小时数)`。现有 graph 没有蜗轮/助力轴转速传播,因此助力轴轴承 `L10h` 显示 `—(当前模型无轴转速)`,不得伪用电机转速;
4. `build_block_warning_flags` 扩展:轴承检查的 `checks.warnings`(静安全 S0 不足/超速/轴向超范围)按 `BEARING_WATCH_MAP` 上抛到**承载轴**的徽章旗标;轴承节点本身仍不挂徽章(保持批次1 reaction 语义);
5. 轴承反力详情构造(`_build_dual_reaction_detail_model`,若实施时提取公开 helper 则同步更新调用方)增列 S0 / L10h 与警告文本(标注 `BRG·L/R` 来源);轴的「校核报警」tab 列出来源轴承警告。

冒烟可真实触发:提高 `motor_torque_Nm`(UI 对应电机/蜗杆输入扭矩)使轴反力超出 6205 静承载(C0≈7.8 kN)→ S0<1 → 承载轴出现黄色徽章。测试阈值须先由实际输出锁定,不得通过放宽断言迁就。

## 5. 错误处理与边界

- JSON 加载:`version` 不符、重复 id、port 引用悬空、枚举/offset/尺寸/有限性/字段类型非法 → 显式 `SceneError(ValueError)`(中文报错信息),不静默降级;
- `anchor()` 对未知 port_id 抛 `SceneError(ValueError)`——建模期即暴露,不进渲染;
- 视口:容器尺寸为 0 时 fit 早退(沿批次1);矩阵值非有限数时重置为 fit;DOM refresh 后重新绑定当前元素,不得残留指向旧元素的监听;
- `build_dual_pinion_scene` 的输出在测试中强制通过严格校验。

## 6. 测试策略

沿仓库惯例(纯函数直测 + HTML/JS 子串断言 + `inspect.getsource` 接线断言):

1. **scene 模型直测**:锚点解析(四边×offset 边界)、round-trip 无损、重复 edge/非法枚举/offset/有限数/尺寸/严格 bool 类型等校验报错路径;
2. **parity**:既有测试全绿(rects 推导/连线端点/HTML 结构断言原样通过)+ 新增「18 条边端点与批次1 快照逐一相等」断言;实施时记录实际计数,门禁为 `0 failed`;
3. **视口 JS**:substring 断言(矩阵公式、Ctrl+wheel 绑定、F/双击 fit、`__epsCenterOnNode`、sessionStorage 语义、k 钳制)+ DOM replacement 冒烟(refresh 后 wheel/pan/工具条仍工作)+ resize 前后 fit 保持;
4. **导出器**:输出为 well-formed SVG(可被 `xml.etree` 解析)、含全部 node id 与 9 条 load 边;含 `&<>` 的 label/field 仍能解析且文本被转义;
5. **warnings 上抛**:构造带轴承警告的 BlockResult,断言旗标落在承载轴、轴承自身不挂;
6. 收尾**浏览器冒烟**:光标缩放锚定不漂移、F/双击 fit、拖拽平移、轴向指示随视口变换、缩放百分比与矩阵一致、导出 SVG 可打开、真实触发一次轴承警告徽章(现在有数据源了)。

## 7. 明确不做(YAGNI)

- minimap(批次3 落地探针后评估);
- 拖拽编辑器/自由建模(reference.md 非目标);
- 全局整车坐标系(D3 决策:等有真实几何需求再议);
- 模型文件管理 UI(`.epsmodel` 属批次3 #6);
- 批次1 遗留的净零编辑置灰滞留(cosmetic,批次3 顺带);
- 布局重排/美化(坐标数值原样迁移,重排是后续独立议题)。

## 8. 验收标准

- [ ] `topology.py` 不再含手写坐标常量区,全部坐标出自 `build_dual_pinion_scene`
- [ ] 连线端点全部由 `anchor()` 解析,无魔法数
- [ ] Ctrl/⌘+滚轮以光标为锚缩放(光标下的节点缩放前后不漂移)
- [ ] `F` 键、双击空白、「重置」均恢复 fit;拖拽平移流畅;任意服务端 refresh 后所有视口交互仍有效
- [ ] scene ↔ JSON round-trip 测试通过;导出 SVG 可独立打开
- [ ] 每根轴有轴向指示;Fx/Fy/Fz 有局部系 tooltip;`docs/formulas/shaft-local-frames.md` 落档
- [ ] 轴承警告可上抛至轴徽章并在浏览器中真实触发一次;蜗杆轴仅在真实 motor speed>0 时计算 L10h,默认静态/无助力轴转速时明确显示 N/A
- [ ] 全部 pytest `0 failed`,记录实际计数,既有断言无一弱化
