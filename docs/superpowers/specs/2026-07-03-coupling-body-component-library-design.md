# 耦合-体组件库完善 + 双小齿轮装配 设计

> 日期: 2026-07-03
> 状态: 已确认，可进入实现
> 范围: 内核端口层 + 组件库（轴承/皮带/衬套/齿条）+ 双小齿轮装配 + Stage1 拓扑 UI
> 执行者: Codex（本 spec 需自包含，不依赖对话上下文）
> 复审: 2026-07-03 已按当前仓库接口复核；实现计划先执行 Phase A 检查点，再决定是否继续 B/C/D。

---

## 1. 背景

当前平台已具备真正的「块-端口-图」内核：

- `core/block.py`：`BlockBase`（`meta` / `ports` / `calculate`）
- `core/ports.py`：`Port(name, direction, quantity)` + `can_connect_to()`
- `assemblies/graph.py`：`AssemblyGraph` 通用 DAG（`add_block` / `add_connection` / `execute` + Kahn 拓扑排序）

现有 5 个块：`MotorBlock`、`WormGearMeshBlock`、`HelicalRackBlock`、`ShaftBlock`、以及 `shaft_support` 求解器。

通读现状后确认三个结构性问题，以及一次由真实物理驱动的建模升级：

1. **`PhysicalQuantity.SCALAR` 是万能筐**：`params`（dict）、`support_config`（模型）、`speed_rpm`（float）、`checks`（dict）全标 SCALAR，导致 `can_connect_to` 形同虚设（参数 dict 能连到转速 float）。
2. **`can_connect_to` 从未被调用**：`graph.add_connection` 只做 `append`，不校验端口类型。
3. **轴承不是独立块**：`BEARING_REACTION` 端口类型和 `BearingReaction` 输出都在，但没有 `BearingBlock`；轴承反力塞在 `ShaftBlock` 内部。缺 `belt_drive`、`bushing` 两个 reference/CLAUDE 声明的块。
4. **齿条建模需升级**：真实系统是**双小齿轮啮合同一根齿条**（UI [topology.py](../../../src/epsloadpath/ui/topology.py) 早已画出左右双路径），但当前计算链只有单条助力路径，齿条只是一个标量力输出（`rack_force_N`），不是能收多路载荷、能解支承反力的「体」。

本轮把这四点一次性解决，并沉淀一套统一抽象。

---

## 2. 核心抽象：四类角色 + CouplingBlock 基类

把所有块归为四类角色，作为整个组件库和未来 Simulink 化连线的骨架：

| 角色 | 职责 | 成员 |
|---|---|---|
| **源 Source** | 输出扭矩/转速 | 电机、驾驶员输入 |
| **耦合 Coupling** | 输入扭矩 → 输出下游扭矩 + **给每个连接体各输出一份载荷** | 蜗杆蜗轮、小齿轮-齿条、皮带带轮 |
| **体 Body** | 汇集多路载荷（`merge_as_list`）+ 解支承反力 | 轴（旋转体）、齿条（平动体） |
| **支承元件 Element** | 消费反力/位移 → 算能力/寿命/力 | 轴承、衬套 |

**统一耦合契约**：每个耦合块都有 1 个下游 `output_torque_Nm`(TORQUE) + N 个 `*_load` 输出端口（每个连接体一份，各在该体局部坐标系）。

| 耦合块 | 体 A（端口） | 体 B（端口） | 坐标映射 | 轴向力 |
|---|---|---|---|---|
| 蜗杆蜗轮 | 蜗杆轴 `worm_shaft_load` | 蜗轮轴 `wheel_shaft_load` | 90° 交叉：Ft1↔Fa2, Fa1↔Ft2, Fr→−Fr | 有 |
| 小齿轮-齿条 | 小齿轮轴 `shaft_load` | 齿条 `rack_load` | 旋转→平动：Ft→U, Fr→W, Fa→V | 有（螺旋角） |
| 皮带带轮 | 主动轮轴 `driver_shaft_load` | 从动轮轴 `driven_shaft_load` | 平行轴，沿中心连线 | ≈无 |

引入轻量基类 `CouplingBlock(BlockBase)`，固化「输入扭矩 → 输出下游扭矩 + 若干 body-load 端口」的结构；三个耦合块继承它。基类只提供公共端口声明约定和结果组装辅助，不强加具体物理。

---

## 3. 坐标系与符号约定（Codex 必须严格遵守）

沿用现有 `_mm/_N/_Nm/_deg/_rpm` 命名约定，**本轮不引入 pint**。

### 3.1 轴局部坐标系（既有，不变）

`x = 轴向`，`y = 切向`，`z = 径向`。`ShaftLoad`：力平移到轴线，径向偏置产生的附加集中弯矩用 `moment_y_Nmm`（绕 y）、`moment_z_Nmm`（绕 z）表示，右手定则。

### 3.2 齿条局部坐标系（新增）

- `U = 行程方向`（齿条平动/转向输出方向，沿齿条长度）
- `V = 侧向`（沿小齿轮轴向，斜齿轮螺旋角产生的侧推方向）
- `W = 分离方向`（垂直于 U-V，小齿轮把齿条推离啮合、预紧轭/衬套所在方向）

`RackLoad`：`position_u_mm`（沿 U 的啮合位置）、`force_u_N` / `force_v_N` / `force_w_N`。

### 3.3 小齿轮啮合 → 齿条 的力映射

小齿轮轴局部系 (Fa 轴向, Ft 切向, Fr 径向) 映射到齿条局部系：

| 小齿轮 | → 齿条 | 说明 |
|---|---|---|
| Ft（切向） | `force_u_N`（行程） | 有效转向推力 = Ft·η（效率只作用于行程推力，与现有 `rack_force_N` 一致） |
| Fr（径向） | `force_w_N`（分离） | 分离力，由齿条支承衬套/预紧轭承受 |
| Fa（轴向） | `force_v_N`（侧向） | 螺旋角侧推，由齿条导向承受 |

### 3.4 符号约定

- 助力方向：驾驶员输入小齿轮与电机助力小齿轮在齿条 U 方向的推力**同向叠加**（电机助力驾驶员）。
- 轴承/支承反力：与外载合力反向，满足 ΣF=0、ΣM=0。
- 效率 η ∈ (0, 1]，作为主输入；蜗杆副从 η 反推等效摩擦，不用用户 μ 参与力计算（既有决策，保留）。

---

## 4. Phase A · 端口类型系统改造 + 现有块审计

### 4.1 端口类型细化

`core/ports.py` 的 `PhysicalQuantity` 扩展为：

| 类型 | 含义 | 载体 |
|---|---|---|
| `TORQUE` | 扭矩 Nm | float |
| `SPEED` | 转速 rpm（**新增，从 SCALAR 拆出**） | float |
| `FORCE` | 标量力 N（齿条推力、皮带张力、等效载荷）（**新增**） | float |
| `FORCE_3D` | 三维力矢量 | 模型 |
| `DISPLACEMENT` | 位移 mm（衬套）（**新增**） | float / 3D |
| `SHAFT_LOAD` | 含位置+弯矩的轴载 | `ShaftLoad` |
| `RACK_LOAD` | 含位置的齿条载荷（**新增**） | `RackLoad` |
| `BEARING_REACTION` | 轴承反力 | `BearingReaction` |
| `CONFIG` | 块配置参数包，仅 CONFIG↔CONFIG（**新增，隔离配置与信号**） | dict / 模型 |
| `DIAGNOSTIC` | 校验/诊断输出（checks），不参与物理连线（**新增**） | dict |

`SCALAR` 保留但降级为「仅兜底」。现有物理信号和配置包必须迁到上述具体类型；允许继续使用 `SCALAR` 的场景仅限无单位/维度无关的派生指标（例如 `S0`、`L10_Mrev`、`L10h`），不得再承载转速、力、配置或 checks。

### 4.2 连线校验

`graph.add_connection` 增加校验：解析 `from_block.from_port` / `to_block.to_port`，取两端 `Port`，调用 `can_connect_to`；不匹配抛新异常 `PortMismatchError`（加到 `core/errors.py`，继承 `EPSLoadPathError`）。`set_input` 走静态输入，不涉及端口配对，不校验。

`DIAGNOSTIC` 是结果诊断输出，只供 UI/报告读取，不允许通过 `add_connection` 进入图内物理连线；`can_connect_to` 遇到任一端为 `DIAGNOSTIC` 必须返回 `False`。可选输入端口不新增 `required` 标记，本轮约定为：端口可声明但 `calculate()` 必须能容忍该输入缺省。

> 注意 `merge_as_list=True` 的一对多连线：多个 OUT 端口连到同一个 IN 端口，每条都要单独校验类型一致。

### 4.3 现有块审计结论（已通读，均可行）

| 块/求解器 | 结论 | 动作 |
|---|---|---|
| `worm_gear` 力分解 | η→μ_eff 反推自洽；力/扭矩闭合（`T2=Fa1·d2/2`，trace 用 `T1·i·η` 交叉验证）；`moment_z=0` 经核物理正确（偏置纯径向，切向力只产生扭矩不产生 z 弯矩） | 补端口契约文档；`params`→CONFIG；不改数学 |
| `helical_rack` | η 只作用齿条推力、轴载用完整 Ft，是有意设计 | 补文档；`params`→CONFIG；新增 `rack_load` 输出（见 §6.4）；`rack_force_N` 端口 SCALAR→FORCE |
| `shaft_support` | ΣF/ΣM 残差推导正确；LR/RL 轴向分配正确；轴承位置重合已抛错 | 不支持的支承布置改为清晰的 `UnsupportedConfigurationError`（含中文消息） |
| `Motor` 端口 | `torque_Nm`/`speed_rpm` 为 SCALAR | → TORQUE / SPEED |
| `Shaft` 端口 | `support_config`=SCALAR，`checks`=SCALAR | → CONFIG / DIAGNOSTIC |
| 全体 `params` 端口 | SCALAR | → CONFIG |

**若审计中发现新的实锤 bug，在 `docs/reports/` 报告里标出并修**；当前通读未发现数学错误，问题集中在端口类型。

`ShaftBlock` 只解横向载荷→轴承反力，不做扭转分析；扭矩走独立信号路径（source→coupling→coupling），不进体块。这是有意约定，记入文档。

---

## 5. Phase B · 组件库补齐（4 个新块 + 数据库）

所有新块继承对应角色基类，带完整 `trace` / `assumptions` / `checks`，可独立计算与测试。

### 5.1 BearingBlock（支承元件）— `modules/bearing.py`

模型：ISO 281 / SKF 静动额定。

- **端口**：IN `reaction`(BEARING_REACTION)、IN `speed_rpm`(SPEED, 可选)、IN `config`(CONFIG)；OUT `P_N`(FORCE)、`P0_N`(FORCE)、`S0`(SCALAR)、`L10_Mrev`(SCALAR)、`L10h`(SCALAR)、`checks`(DIAGNOSTIC)
- **配置（CONFIG）**：`designation`（查数据库）或内联 `C_dynamic_N` / `C0_static_N` / `bearing_type`(ball|roller) / `X` / `X0` / `Y0` / `e_Y_table`；`s0_min`（静安全阈值，默认按类型）
- **计算**：
  - `Fr = sqrt(Fy² + Fz²)`（径向合力），`Fa = abs(Fx)`（轴向）
  - 静态当量：`P0 = max(Fr, X0·Fr + Y0·Fa)`；`S0 = C0 / P0`
  - 动态当量：由 `Fa/C0` 在 `e_Y_table` 线性插值得 `e`、`Y`；若 `Fa/Fr ≤ e` 则 `P = Fr`，否则 `P = X·Fr + Y·Fa`
  - 寿命：`L10_Mrev = (C / P)^p`，`p = 3`（ball）/`10/3`（roller），单位百万转
  - 若给转速：`L10h = 1e6 / (60·n) · L10_Mrev`
- **校验**：`S0 < s0_min` 报警；`n > limiting_speed_rpm` 报警；`Fr==Fa==0` 记为无载
- **假设**：ISO 281 当量载荷模型；不含润滑/温度/污染修正（a1/aISO 后续扩展）

### 5.2 BeltDriveBlock（耦合，继承 CouplingBlock）— `modules/belt_drive.py`

模型：Euler/capstan 带传动。

- **端口**：IN `input_torque_Nm`(TORQUE)、IN `speed_rpm`(SPEED, 可选)、IN `config`(CONFIG)；OUT `output_torque_Nm`(TORQUE)、`tight_tension_N`(FORCE)、`slack_tension_N`(FORCE)、`driver_shaft_load`(SHAFT_LOAD)、`driven_shaft_load`(SHAFT_LOAD)、`checks`(DIAGNOSTIC)
- **配置**：`driver_pitch_diameter_mm`、`driven_pitch_diameter_mm`、`wrap_angle_deg`(θ)、`friction_coefficient`(μ)、`transmission_efficiency`(η)、`driver_mesh_position_x_mm`、`driven_mesh_position_x_mm`
- **计算**：
  - `Ft = 2·T_in / d_driver`（有效切向力，d 换算到 m）
  - capstan：`T1/T2 = exp(μ·θ)`（θ 弧度）与 `T1 − T2 = Ft` 联立 → `T2 = Ft/(exp(μθ)−1)`，`T1 = T2·exp(μθ)`
  - 下游扭矩：`T_out = Ft · (d_driven/2) · η`
  - 轴载（平行轴、平/V 带、静态无离心、近似平行带段）：带拉力 `S = T1 + T2` 沿中心连线，径向作用于带轮位置。`driver_shaft_load` 与 `driven_shaft_load` 各取 `force_z_N = S`、`force_x_N = 0`、位置为各自 `*_mesh_position_x_mm`
- **校验**：`T2 > 0`（否则打滑报警）；`μθ` 合理性
- **假设**：Euler 摩擦、刚性带轮、忽略带质量/离心力/滑差、平行轴无轴向；带段近似平行故轴载取 `T1+T2`（保守）

### 5.3 BushingBlock（支承元件）— `modules/bushing.py`

模型：线性刚度弹性支承。

- **端口**：IN `displacement`(DISPLACEMENT, 3D: dx/dy/dz mm)、IN `config`(CONFIG)；OUT `reaction`(FORCE_3D)、`checks`(DIAGNOSTIC)
- **配置**：`k_axial_N_per_mm`、`k_radial_N_per_mm`、`preload_N`(F0, 可选，沿指定方向)、`max_displacement_mm`（线性区上限）
- **计算**：`F_x = k_axial·dx (+F0_x)`，`F_y = k_radial·dy`，`F_z = k_radial·dz (+F0_z)`
- **校验**：`|δ| > max_displacement_mm` 超线性区报警
- **假设**：线性弹性、轴向/径向刚度解耦、无迟滞/阻尼（静态）

### 5.4 RackBlock（体，平动）— `modules/rack.py`

模型：刚性齿条 1D 平动体 + 双支承反力（深度 1），与 `ShaftBlock` 同构。

- **端口**：IN `loads`(RACK_LOAD, `merge_as_list`)、IN `road_load_N`(FORCE, 可选外部路载)、IN `config`(CONFIG)；OUT `net_travel_force_N`(FORCE)、`support_1_reaction`(FORCE_3D)、`support_2_reaction`(FORCE_3D)、`tie_rod_left_N`(FORCE)、`tie_rod_right_N`(FORCE)、`checks`(DIAGNOSTIC)
- **配置**：`support_1_position_u_mm`、`support_2_position_u_mm`（两支承衬套/导向位置）、`tie_rod_left_position_u_mm`、`tie_rod_right_position_u_mm`、`tie_rod_split`（默认 0.5 等分）
- **计算**：
  - U（行程）：`net_travel_force_N = Σ force_u`（多小齿轮推力叠加）；`tie_rod_left = net·split`，`tie_rod_right = net·(1−split)`；若给 `road_load_N`，`checks.residual_travel = Σforce_u − road_load`
  - V、W（垂直行程）：齿条视为两支承简支梁，分别对 V、W 用与 `shaft_support._solve_radial_reactions` 同一套矩平衡数学，在两支承位置解反力（力 + 位置矩 → 支承 2 反力 → 支承 1 反力）
  - `checks`：`residual_force_v/w`、`residual_moment_v/w`（应 ≈ 0）
- **假设**：刚性齿条、纯 1D 行程、垂直双支承反力、静力平衡；不做齿条弯矩图

### 5.5 新块与本轮装配的接入关系（消歧）

| 新块 | 本轮是否接入双小齿轮装配 | 说明 |
|---|---|---|
| `RackBlock` | **是**，核心 | 汇集两路 `rack_load`，用**刚性双支承**解反力（深度 1） |
| `BearingBlock` | 可选（Phase C 末尾增量） | 把各轴支承反力接进来算寿命 |
| `BeltDriveBlock` | **否**，仅入库 | EPS 双小齿轮链无皮带；皮带属「电机→皮带→带轮」备选模板，本轮只交付独立可测的块 |
| `BushingBlock` | **否**，仅入库 | `RackBlock` 深度 1 用**刚性支承反力**（力），`BushingBlock` 是**柔性元件**（位移→力），两者是不同支承模型；柔性齿条支承的耦合属后续工作，本轮 `BushingBlock` 独立交付 |

即：本轮"接进 EPS 装配"的新块只有 `RackBlock`（+ 可选 `BearingBlock`）；`BeltDriveBlock`/`BushingBlock` 作为组件库补齐，独立测试，不强行塞进这条链。

---

## 6. Phase B 附属：数据库 + schema

### 6.1 轴承数据库 — `src/epsloadpath/data/bearings/`

每型号一个 JSON，含 CLAUDE.md 要求的完整元数据：

```json
{
  "designation": "6205",
  "type": "ball",
  "bore_mm": 25,
  "C_dynamic_N": 14800,
  "C0_static_N": 7800,
  "X": 0.56,
  "X0": 0.6,
  "Y0": 0.5,
  "e_Y_table": [
    {"fa_over_c0": 0.025, "e": 0.22, "Y": 2.0},
    {"fa_over_c0": 0.040, "e": 0.24, "Y": 1.8},
    {"fa_over_c0": 0.070, "e": 0.27, "Y": 1.6}
  ],
  "limiting_speed_rpm": 14000,
  "source": "SKF General Catalogue（占位，需审核）",
  "applicable_range": "纯径向/联合载荷，室温",
  "review_status": "draft",
  "revision": "2026-07-03"
}
```

首批放 2–3 个代表型号（≥1 球 + 1 滚子）。

### 6.2 数据库加载器 — `src/epsloadpath/data/bearings/loader.py`（或 `assemblies`/`core` 合适层）

- `load_bearing(designation) -> BearingData`（pydantic）：按型号读 JSON，带来源元数据
- `interpolate_e_Y(bearing_data, fa_over_c0) -> (e, Y)`：`e_Y_table` 线性插值；**低于最小/高于最大 `fa_over_c0` 时钳制到端点**（不外推）。本轮函数签名只返回 `(e, Y)`；如调用方需要暴露钳制状态，在 `checks`/`trace` 中记录。表为空时抛清晰异常，单点表直接返回该点。
- 缺失型号抛清晰异常

### 6.3 新增 schema

- `schemas/inputs.py`：`RackLoad`（§3.2）、`BushingDisplacement`（3D）、`RackConfig`、`BeltDriveConfig`、`BushingConfig`
- `schemas/outputs.py`：`Force3D`，以及需要进入 typed aggregation 的结果模型（例如 `RackSolveResult`）；纯 `BlockResult.outputs` 已覆盖的 block 级结果不强制另建一套真相源
- `schemas/bearing_data.py`：`BearingData` / `EYRow`，用于 `data/bearings` JSON 校验

### 6.4 小齿轮-齿条啮合块升级

`helical_rack` 计算增加 `rack_load` 产出（§3.3 映射）：`force_u = Ft·η`、`force_w = Fr`、`force_v = Fa`，`position_u = config.rack_mesh_position_u_mm`（新增参数）。`HelicalRackBlock` 端口新增 `rack_load`(RACK_LOAD) OUT；保留 `shaft_load`(SHAFT_LOAD) OUT；`rack_force_N`(FORCE) 保留以兼容现有 Stage1/UI 过渡。

---

## 7. Phase C · 双小齿轮装配

新建 `assemblies/dual_pinion_graph.py`（不删 `stage1_graph.py`，作为演进目标；UI 迁移完成后再定弃留）。

拓扑：

```
驾驶员输入路径:
  driver_input(source) ──T──▶ input_pinion_mesh(HelicalRack 实例②)
                                   │ shaft_load ─▶ input_pinion_shaft(Shaft) ─▶ [input_brg_U/L]
                                   │ rack_load ──┐
电机助力路径:                                     ├──▶ rack(RackBlock).loads
  motor(source) ─T─▶ worm_mesh ─T─▶ assist_pinion_mesh(HelicalRack 实例①)
        worm_load ─▶ worm_shaft[brg L/R]         │ shaft_load ─▶ wheel_shaft[brg L/R]
        wheel_load ─▶ wheel_shaft                │ rack_load ──┘
```

- `input_pinion_mesh` 与 `assist_pinion_mesh` 都是既有小齿轮-齿条块的**实例**，参数/位置不同，不需新块类型
- `wheel_shaft` 继续同时承载 `worm_mesh.wheel_load` + `assist_pinion_mesh.shaft_load`（既有共享轴模式）
- `driver_input` 用 `MotorBlock`（直驱源）或新增等价 source
- `RackBlock` 汇集两路 `rack_load`，解齿条支承反力 + 净转向力
- 可选把 `input_pinion_shaft` / `worm_shaft` / `wheel_shaft` 的支承反力接 `BearingBlock` 算寿命（若纳入，作为 Phase C 末尾增量）

新增 `schemas`：`DualPinionInput` / `DualPinionResult`，与既有 `Stage1Input`/`Result` 并存。

---

## 8. Phase D · Stage1 拓扑 UI 更新

**这是回归风险最高的一层**（UI 有整套测试）。

- [topology.py](../../../src/epsloadpath/ui/topology.py)：左侧输入小齿轮轴/啮合、齿条 从「纯示意 `data-node`」升级为带 `data-block` 的真实可点节点；如需接 BearingBlock，输入路径两个轴承也升级
- [topology_interaction.py](../../../src/epsloadpath/ui/topology_interaction.py)：
  - 数据源从 `Stage1Result` 迁到 `DualPinionResult`
  - 扩 `POPUP_BLOCKS` / `DETAIL_BLOCKS` / `BLOCK_TITLES` / `POPUP_ANCHORS` / `build_*_block_results` 覆盖新块（input_pinion_mesh、input_pinion_shaft、rack 等）
  - 齿条 `rack` 获得真实 popup/drawer（净转向力、支承反力）
- 遵守 `_agent-memory.md` 既有教训：真相源单一（同一份 `DualPinionInput`/`Result`）、background close 排除 `[data-node]` 与 `.topology-popup`、watch 去重用完整语义路径、画布加 `overflow-x:auto` 兜底、坐标改动先落几何约束测试

---

## 9. 测试策略

遵守 CLAUDE.md：每个新块 ≥3 组手算可复核样例 + 1 组边界 + 1 组异常输入。另加：

- **端口层**：`SPEED`/`FORCE`/`CONFIG`/`RACK_LOAD` 等新类型创建；`can_connect_to` 正/负例；`add_connection` 错连抛 `PortMismatchError`；`merge_as_list` 多连校验
- **BearingBlock**：纯径向 P=Fr；联合载荷跨 e 值两侧；L10/L10h 手算基准；S0/超速报警；数据库插值边界钳制
- **BeltDriveBlock**：ΣF（T1−T2=Ft）；capstan 张力手算；`T2>0` 打滑边界；双轴载输出
- **BushingBlock**：F=k·δ 三向；预紧；超线性区报警
- **RackBlock**：双小齿轮 U 叠加；V/W 支承反力 ΣF/ΣM≈0；单/多载荷
- **蜗杆蜗轮/齿条迁移回归**：端口迁移后数值不漂移；新 `rack_load` 映射正确
- **双小齿轮装配级**：两路推力叠加、齿条支反力、整链拓扑执行
- **UI 回归**：新块 popup/drawer、真相源一致、background close 边界、几何约束

数值容差：力/扭矩相对 1e-9、平衡残差绝对 1e-6 N / 1e-6 Nmm（沿用现有风格，测试中明确）。

---

## 10. 分期与检查点

A→B→C→D 顺序依赖，每层之间设**复核检查点**（本地 `pytest` 全绿 + 用户验收后再进入下一层）：

1. **Phase A**：端口细化 + 校验 + 审计 + 现有块迁移。产出审计报告 `docs/reports/2026-07-03-*.md`
2. **Phase B**：4 个新块 + 数据库 + schema + 齿条啮合升级。每块独立测试通过
3. **Phase C**：双小齿轮装配图 + 装配级回归
4. **Phase D**：拓扑 UI 迁移到 DualPinion + UI 回归

Phase A/B 不动 UI，保证随时可回退；Phase C 不动 UI；Phase D 单独隔离 UI 风险。

---

## 11. 非目标（本轮明确排除）

- 引入 `pint` 单位层（保持命名约定，独立后续项）
- 固定-固定（轴向静不定）支承
- 齿条弯矩图 / 柔性齿条
- 轴承 a1/aISO 修正寿命、润滑/污染模型
- 皮带离心力、滑差、带质量、多楔精细模型
- 控制器助力分配律（U 方向路载分配由工况显式给定）
- 自由拖拽建模器 / React Flow 连线编辑器

---

## 12. 验收标准

1. `PhysicalQuantity` 细化完成，全仓无残留「误用 SCALAR」（仅允许无单位派生指标继续用 `SCALAR`）；`add_connection` 强制端口校验，错连抛 `PortMismatchError`，`DIAGNOSTIC` 不可连线
2. 现有 5 块端口迁移完成、数值回归无漂移；审计报告落库
3. `BearingBlock`/`BeltDriveBlock`/`BushingBlock`/`RackBlock` 四块齐全，各带 trace/checks 与手算基准测试
4. `data/bearings/` ≥2 型号 + 插值加载器（边界钳制、缺失型号报错）通过测试
5. 小齿轮-齿条啮合块输出 `rack_load`，坐标映射（Ft→U / Fr→W / Fa→V）经测试
6. 双小齿轮装配图可执行：两路推力在齿条 U 向叠加，齿条 V/W 支承反力满足 ΣF/ΣM≈0
7. Stage1 拓扑 UI 迁移到双小齿轮真实计算，左侧输入路径与齿条可点、popup/drawer 正确，真相源单一
8. 通过计划中定义的 Python 3.12 测试命令全绿
