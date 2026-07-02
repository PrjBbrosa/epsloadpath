# 耦合-体组件库修复与加固 设计 spec

> 状态: 待评审
> 来源: 2026-07-03 对 `codex/coupling-body-phase-a` 分支（16 个 commit，Phase A–D 全量实现）的多角度代码审查。
> 审查产出 10 项 CONFIRMED 逻辑 bug 与一组结构性缺口，本 spec 给出成体系的修复设计。
> 配套实施计划: `docs/superpowers/plans/2026-07-03-coupling-body-remediation.md`

---

## §1 背景与问题清单

审查确认的问题按领域分组（编号在本 spec 与 plan 中通用）：

**物理符号类**

- P1 `helical_rack.py:44` 分离力 `Fr = Ft·tan(αt)` 随扭矩符号翻转；物理上分离力恒推开啮合副。负扭矩（反向打方向）时 `shaft_load.force_z_N`、`rack_load.force_w_N` 反号，污染下游全部支反力。`worm_gear.py:64` 同病。
- P2 `belt_drive.py` 负扭矩时输出负张力（T1/T2/belt_pull 全负），紧/松边不交换，无警告。
- P3 `belt_drive.py` 两带轮 `ShaftLoad.force_z_N` 同为 `+belt_pull_N`，docstring 无坐标系/正负号约定段落，违反 CLAUDE.md 端口契约要求；与 `worm_gear.py` 对配对体显式反号的先例不一致。

**轴承与参数库类**

- P4 `bearing.py` 圆柱滚子（Y=0）的轴向力在当量载荷中被静默归零：纯轴向 → P=0、S0=∞、L10=∞ 且无警告；联合载荷下 Fa 贡献恒为 0。`applicable_range` 字段无任何消费逻辑。
- P5 `BearingData` schema 无正值约束（C0=0 会除零）；`load_bearing` 每次读盘+校验无缓存；`interpolate_e_Y` 每次 `sorted()` 且末尾有不可达 return；参数库 JSON 缺 CLAUDE.md 要求的「插值和外推规则」「变更记录」字段。

**调度器类**

- P6 `graph.py execute()` 对静态输入浅拷贝后 `setdefault(...).append()` 原地污染 `_static_inputs` 中的原列表；同一 graph 实例重复 execute 时 merge 端口载荷逐次累积（实测 2→3→4）。
- P7 `graph.py _validate_connection` 对未注册 block 静默 return；block 名拼错时 add_connection 不报错，execute 阶段报误导性的「拓扑中存在环」或裸 KeyError。
- P8 `merge_as_list` 语义挂在 `Connection` 上而非端口契约：漏写 merge 标志、同端口混用 merge/非 merge 均无校验。

**UI 类**

- P9 `app.py:521 _build_dual_pinion_input` 在 UI 层用无物理出处的魔法常数编造 `DualPinionInput`（driver 扭矩=蜗杆扭矩×0.5、啮合位置 50/250、齿条支承 0/300 均无表单入口），拓扑数值以真实结果样式呈现却不可复核；同页 Stage1 与 DualPinion 两套结果并存可互相矛盾。违反 CLAUDE.md「ui/ 层不含计算逻辑」。
- P10 轴承 FIX/FLT 标签按左=FIX、右=FLT 硬编码（popup 与拓扑图两处），未读 `arrangement`；默认预设 `worm_support` 恰为 RL 布置，开箱标签即与实际定位端相反。`viewmodels.py` 已有正确判定逻辑，证明是遗漏。
- P11 轴承 popup 的 Pin 观测回归失效：WatchItem 仍指向 `brg_*` 合成 id，dual 结果字典无此键 → 永久显示 "—"；`BEARING_WATCH_MAP` 已定义但从未接线。
- P12 drawer 输入页用全局连接索引命名 merge 端口字段，齿条显示 `loads[2]/loads[8]` 而非 `loads[0]/loads[1]`。

**死代码 / 死配置**

- P13 `RackConfig.tie_rod_left/right_position_u_mm` 全程未参与计算，三处赋值 -50/350 属死配置。
- P14 `BeltDriveResult`、`RackSolveResult` 定义后全仓零引用；`build_popup_model`/`build_drawer_model`/`build_topology_block_values`/`STAGE1_DETAIL_BLOCKS` 在生产代码中不可达（仅测试供养）。

**测试缺口**

- P15 belt 仅 1 组手算样例、belt/bushing 无异常输入样例（CLAUDE.md 要求每模块 3 手算 + 1 边界 + 1 异常）；rack 的 V 向反力在全部测试中 `force_v_N ≡ 0`，V 向符号错误不会被任何测试捕获；「力/扭矩相对容差 1e-9」无测试体现。

**结构缺口（本轮部分处理，其余记录为非目标）**

- S1 两支承静定求解数学在 `shaft_support` 与 `rack_support` 存在两份复制。
- S2 转速信号链在 motor 之后断裂：啮合块无转速输出端口，可选 C3（轴承寿命接装配）与 Phase 3 速度相关摩擦模型无从接线。
- S3 `RackLoad`/`ShaftLoad`、`Force3D`/`BearingReaction` 结构平行冗余。
- S4 UI 缺「装配模板选择」机制，新增模板只能复制第二套 `build_dual_*` 平行函数。

---

## §2 目标与非目标

**目标**

1. 修复全部 10 项 CONFIRMED bug（P1–P12 中的对应项）。
2. 建立并文档化「双向扭矩与符号约定」全局规范（§3），使反向转向工况有明确定义的行为。
3. 调度器把连线契约校验补到位（强制注册、merge 语义落到端口契约）。
4. 两支承静定求解收敛为单一实现。
5. UI 数值全部可从表单输入复核；删除死代码、死 schema、死配置。
6. 测试补齐到 CLAUDE.md 最低标准，新增双向扭矩与 V 向非零回归样例。

**非目标（本轮不做，记录去向）**

- 蜗杆副反拖（wheel 侧驱动）模型——需要独立的反拖效率/自锁建模，负扭矩本轮显式拒绝（§3.5）。
- `RackLoad`/`ShaftLoad` 与 `Force3D`/`BearingReaction` 的类型统一（S3）——留待载荷模型下一次演进时一并处理。
- 完整「装配模板选择」机制（S4）与 Stage1 视图全面迁移到 dual 结果——本轮只消除数值不可复核问题并加一致性回归（§7.3），模板机制留待第三个装配模板出现时设计。
- 装配级隐式求解层（residuals/solver）——Phase 2 既定路线，与本轮修复无冲突。
- 转速链（S2）列为可选 Phase E：仅在用户确认后执行。

---

## §3 全局符号与双向扭矩约定（新增规范，落入各模块 docstring）

### 3.1 扭矩符号语义

`torque_input_Nm` 为带符号量：正值 = 约定正转向（与现有测试基准一致），负值 = 反向。每个模块必须显式声明属于以下两类之一，不允许静默输出无定义结果：

- **对称支持**：输出按符号规则翻转（helical_rack、belt_drive）。
- **显式拒绝**：抛 `UnsupportedConfigurationError` 并说明缺失的模型（worm_gear，见 §3.5）。

### 3.2 分离力恒正

压力角产生的分离力与旋转方向无关，恒推开啮合副。规则：

- `helical_rack`: `Fr = |Ft|·tan(αt)`，`rack_load.force_w_N ≥ 0` 恒成立（W = 小齿轮推离齿条方向，与原 spec §3.2 定义一致）。
- `worm_gear`: `Fr = Fn·sin(αn)`，在 §3.5 的正扭矩域内 Fn>0，Fr 天然为正，公式不变。

### 3.3 切向力/轴向力带符号

`Ft`、`Fa`（及 `rack_load.force_u_N`、`force_v_N`）随扭矩符号翻转——这是行程方向与螺旋轴向力的真实物理。下游 `RackBlock`/`shaft_support` 是线性求解，天然支持带符号载荷。

### 3.4 皮带模块坐标系约定

每个带轮的 `ShaftLoad` 在**该带轮所在轴的局部坐标系**中表达，约定 `+z = 从本带轮指向对方带轮的连心线方向`。皮带合拉力把两轴拉向彼此，故两侧 `force_z_N = +belt_pull_N` 同号即自洽（区别于 worm_gear 的显式反号先例——那是 90° 交叉轴的不同几何）。此约定必须写入 `belt_drive.py` docstring 的「坐标系约定」段落。

张力计算对负扭矩的规则：`Ft_mag = |2T/d1|`，`T2 = Ft_mag/(e^{μθ}-1)`，`T1 = T2·e^{μθ}`（张力恒正）；`output_torque_Nm = sign(T_in)·Ft_mag·(d2/2)·η`（扭矩方向跟随输入）；紧边位置随转向交换，`checks` 中输出 `direction`（"forward"/"reverse"）说明当前紧边在哪一侧。

### 3.5 蜗杆副输入边界

`calculate_worm_gear_mesh` 的 η 反推摩擦模型只对蜗杆驱动（正扭矩）成立；反拖时摩擦方向反转、可能自锁，现有公式失效。规则：`torque_input_Nm <= 0` 时抛 `UnsupportedConfigurationError("蜗杆副暂不支持零/负输入扭矩（反拖需独立模型）")`。docstring「适用工况」同步更新。

### 3.6 异常层次约定（澄清，不改代码结构）

在 `core/errors.py` 模块 docstring 中成文：**非法输入参数**（几何冲突、越界值）用 `ValueError`/pydantic `ValidationError`；**模型能力边界**（合法参数但当前求解器不支持）用 `UnsupportedConfigurationError`；**端口契约违反**用 `PortMismatchError`。`shaft_support` 的「轴承位置不能重合」维持 `ValueError`（属非法参数），与「不支持的布置」抛 `UnsupportedConfigurationError` 并存是有意分层。

---

## §4 模块修复设计

### 4.1 helical_rack（P1）

- `radial_force_N = abs(tangential_force_N) * tan(radians(transverse_pressure_angle_deg))`。
- `Ft`、`Fa`、`rack_force_N`（= Ft·η，带符号）不变号规则不变。
- trace 中 `Fr_径向力` 表达式改为 `|Ft|·tan(αt)`。
- docstring 增补「双向扭矩」段落（§3.1/§3.2/§3.3）。
- 新测试：负扭矩样例断言 `force_w_N > 0`、`force_u_N < 0`、`force_v_N` 反号、两支反力经 RackBlock 求解后 ΣF/ΣM 残差为零。

### 4.2 worm_gear（P1 同源 + §3.5）

- 函数入口校验 `torque_input_Nm <= 0 → UnsupportedConfigurationError`。
- docstring「适用工况」增补「仅蜗杆驱动（正输入扭矩）；反拖工况未建模」。
- 新测试：零/负扭矩抛异常样例。

### 4.3 belt_drive（P2、P3）

- 按 §3.4 实现 `Ft_mag`/张力恒正/输出扭矩符号跟随/`checks["direction"]`。
- docstring 增补「坐标系约定」段落（局部系 +z 指向对方带轮，两侧同号）与「双向扭矩」段落。
- 补测试至 CLAUDE.md 最低标准：≥3 组手算（现有 180° 样例 + 非对称包角样例 + 负扭矩样例，含计算过程注释）、1 组边界（μθ 很小）、1 组异常输入（负直径由 pydantic 拒绝，用 `pytest.raises(ValidationError)` 固化）。
- 断言不变量：`T1 - T2 == Ft_mag`、`T1, T2 > 0`（任意符号扭矩下）。

### 4.4 bearing（P4、P5 前半）

- `bearing_data.py` schema 加约束：`C_dynamic_N/C0_static_N/bore_mm/limiting_speed_rpm: gt=0`；`X/X0/Y0: ge=0`。
- `BearingData` 新增字段 `axial_capable: bool = True`；NU205.json 置 `false`。
- `calculate` 逻辑：
  - `axial_capable == False and Fa > 0` → warnings 追加「该轴承不承受轴向载荷，Fa={...}N 超出适用范围，结果不可信」。
  - `P0 <= 0`（即 Fr=Fa=0 或退化）→ `checks` 记 `"load_case": "无载"`，S0/L10 输出 `math.inf` 但 warnings 说明「零载荷工况，寿命/静安全无定义」。
  - `Fa/C0` 除法沿用 schema 约束保证 C0>0，无需运行时防护。
- 新测试：NU205 纯轴向 → 有警告；NU205 联合载荷 Fa 被忽略 → 有警告；零载 → checks 说明存在。

### 4.5 参数库与 loader（P5 后半）

- `load_bearing` 加 `functools.lru_cache(maxsize=None)`（JSON 运行期不可变；schema 校验一次）。
- `BearingData` 加 `field_validator` 校验 `e_Y_table` 按 `fa_over_c0` 严格递增，不合法直接报错（数据文件必须有序，不静默修正）；`interpolate_e_Y` 删除 `sorted()` 与不可达的末尾 return。
- schema 与三个 JSON 增加字段：`interpolation_rule: str`（固定文案「fa_over_c0 线性插值，表外钳制端点不外推」）、`changelog: list[str]`（首条为建库记录）。`revision` 保留为当前版本号。

---

## §5 调度器加固

### 5.1 execute 输入隔离（P6）

组装 block 输入时不得改写 `_static_inputs`：

```python
inputs = {
    key: list(value) if isinstance(value, list) else value
    for key, value in self._static_inputs.get(block_id, {}).items()
}
```

merge 分支维持 `inputs.setdefault(conn.to_port, []).append(value)`（此时 list 已是本次执行的私有副本）。新测试：同一 graph 实例连续 3 次 `execute()`，merge 端口收到的载荷数与首次一致；静态输入原列表长度不变。

### 5.2 连线校验强制注册（P7）

`_validate_connection` 中「任一端未注册 → return」改为抛错：

```python
if connection.from_block not in self._blocks:
    raise PortMismatchError(f"连接引用未注册 block: {connection.from_block}（先 add_block 再 add_connection）")
```

`to_block` 同理。现有 stage1/dual 装配均先注册后连线，行为不受影响。新测试：拼错 block 名 → add_connection 即抛 `PortMismatchError`（而非 execute 时报「存在环」）。

### 5.3 merge 语义落到端口契约（P8）

- `Port` 新增字段 `allow_multiple: bool = False`（端口声明「接受多路输入合并为列表」）。
- `ShaftBlock.loads`、`RackBlock.loads` 两个 IN 端口置 `allow_multiple=True`。
- `_validate_connection` 增加两条规则：
  1. `connection.merge_as_list=True` 但 `to_port.allow_multiple=False` → `PortMismatchError`。
  2. `merge_as_list=False` 且 `to_port.allow_multiple=True` → `PortMismatchError`（多路端口必须显式 merge，防漏写）。
- 同一 `to_port` 上第二条非 merge 连接 → `PortMismatchError`（静默覆盖改为显式报错）。
- 新测试覆盖三条规则各一例；现有装配图回归不变。

---

## §6 两支承静定求解合并（S1）

新建 `src/epsloadpath/assemblies/two_support.py`：

```python
def solve_two_support_reactions(
    support_1_position_mm: float,
    support_2_position_mm: float,
    point_loads: list[tuple[float, float]],      # (position_mm, force_N)
    point_moments: list[float] | None = None,     # 集中弯矩 N·mm（shaft 用，rack 传 None）
) -> tuple[float, float, float, float]:
    """对支承1取矩解两支承反力，返回 (R1, R2, residual_F, residual_M)。"""
```

- `shaft_support._solve_radial_reactions` 与 `rack_support.solve_two_support_reaction` 改为适配层：抽取各自字段后调用该原语；`rack_support` 保留对外签名以免连锁改动。
- 支承重合校验（`ValueError("支承位置不能重合")`）移入原语，两处文案统一。
- 验收：现有 shaft/rack 全部数值测试零漂移（不修改任何既有断言值）。

---

## §7 UI 修复与真相源收敛

### 7.1 Hotfix 三项（P10、P11、P12）

- **FIX/FLT**：`SupportArrangement` 增加属性 `locating_is_left: bool`（core 层，无 UI 依赖）。`build_dual_popup_model` 的 bearing_map、`topology.py` 的 `fix=` 参数、`viewmodels.py` 现有判定全部改为从该属性派生（viewmodels 消除自己的重复判断）。popup 构建函数需要拿到对应 `TwoBearingSupportConfig`（从 `input_data` 取），据 arrangement 给左右轴承分配 FIX/FLT。旧 `build_popup_model` 是死代码，不修，直接在 §7.3 删除。
- **Pin 接线**：`build_dual_popup_model` 的轴承字段改用 `BEARING_WATCH_MAP`：`WatchItem(block_id=映射轴, port_name=映射反力端口, sub_field="force_x_N", label=f"{brg_id}.Fx")`（`extract_watch_value` 已支持 sub_field）。新测试：Pin 后 refresh，观测值非 NaN 且等于对应轴的反力分量。
- **drawer 索引**：`_build_block_input_info_from_graph` 对 merge 端口改用**该端口内的局部序号**（`loads[0]`、`loads[1]`），计数器按 `to_port` 分组而非全局 `enumerate(graph._connections)`。

### 7.2 建模决策迁出 UI（P9 前半）

- `_build_dual_pinion_input` 从 `app.py` 移除。设计约束：既要满足「ui/ 层不含计算逻辑」，又不能让 schema 层反向依赖 Stage1。备选方案对比：
  1. `DualPinionInput.from_stage1(stage1, extras)` 类方法——**不采纳**，schema 层不应知道 Stage1。
  2. **采纳方案**：表单直接持有全部双小齿轮专属参数。`schemas/dual_pinion.py` 新增 `DualPinionExtras`（纯数据模型，字段：`driver_input_torque_Nm`、`input_pinion_rack_u_mm`、`assist_pinion_rack_u_mm`、`input_pinion_support: TwoBearingSupportConfig`、`rack: RackConfig`）；`ui/presets.py` 新增 `build_default_dual_pinion_extras() -> DualPinionExtras`，默认值即当前魔法常数，字段描述注明「演示假设，需按实际车型标定」。`app.py` 表单新增「输入路径与齿条」分组暴露这些字段并把 extras 纳入 `form_data` 序列化；组装 `DualPinionInput` 的纯映射函数 `build_dual_pinion_input(stage1, extras)` 放在 `ui/topology_interaction.py`（纯字段搬运，无计算），0.5 系数消失——driver 扭矩是独立表单输入。
- 结果：拓扑上每个数值都能从表单参数复核；trace/drawer 的输入来源真实。

### 7.3 一致性与清理（P9 后半、P13、P14）

- **一致性回归**：新增测试断言同一工况下 `calculate_stage1_assembly` 与 dual graph 中 `worm_mesh/worm_shaft/wheel_shaft` 的关键输出逐项相等（相对容差 1e-9，顺带落实容差规范）——双求解本轮保留（单次静态求解为毫秒级，删除 Stage1 视图属 S4 范围），但两套结果被测试钉死为一致。
- **死代码删除**：`build_popup_model`、`build_drawer_model`、`build_topology_block_values`、`STAGE1_DETAIL_BLOCKS`、`BLOCK_TITLES["helical_rack"]` 及其测试（`build_stage1_block_results`/`build_stage1_static_inputs` 保留——viewmodels 在用）。
- **死 schema 删除**：`BeltDriveResult`、`RackSolveResult`。
- **死配置删除**：`RackConfig.tie_rod_left/right_position_u_mm` 及 conftest/app/测试中的全部赋值。
- **报告**：`docs/reports/` 记录本轮修复。

### 7.4 rack V 向测试补齐（P15 局部）

`tests/modules/test_rack.py` 新增非零 `force_v_N` 手算样例（含过程注释），断言 `support_*_reaction.force_y_N` 数值与 `residual_force_v_N/residual_moment_v_Nmm` 归零；bushing 补 1 组手算 + 异常输入样例。

---

## §8 可选扩展 Phase E: 转速链（S2，默认不执行）

仅在用户明确放行后实施：

- `WormGearMeshInput` 加 `gear_ratio: float | None = None`（蜗轮齿数/蜗杆头数）。
- `WormGearMeshBlock` 加 IN `speed_rpm`(SPEED)、OUT `output_speed_rpm`(SPEED)：两者皆有值时 `n_out = n_in / gear_ratio`，否则输出 None。
- `HelicalRackBlock` 加 IN/OUT speed 透传（小齿轮轴转速即输入转速）。
- 装配图接线 motor→worm→assist 转速链；为可选 C3（BearingBlock 接装配）铺路。

---

## §9 验收标准

1. 每项 P1–P12 修复有对应的红→绿测试（先失败后通过）。
2. `PYTHONPATH=src "$TEST_PY" -m pytest tests/ -v` 全绿；现有数值断言零漂移（§6 强约束）。
3. 负扭矩样例下：`rack_load.force_w_N > 0`；belt `T1,T2 > 0`；worm 抛 `UnsupportedConfigurationError`。
4. 同一 graph 实例连续 execute 结果一致；拼错 block 名在 add_connection 即报错。
5. 默认预设（worm RL 布置）下 UI popup 的 FIX 标在右轴承；Pin 任一轴承观测值非 NaN。
6. 拓扑图展示的每个数值可从表单字段复核；grep 确认 `_build_dual_pinion_input`、`BeltDriveResult`、`RackSolveResult`、`tie_rod_left_position_u_mm` 无残留引用。
7. 一致性回归：stage1 与 dual 的 worm 路径输出相对偏差 < 1e-9。
8. belt/bushing/rack 测试达到 CLAUDE.md 最低样例数（3 手算 + 1 边界 + 1 异常）。

---

## §10 风险与回退

- **符号修复改变现有数值？** 不会：现有测试全部使用正扭矩，`abs()` 在正域是恒等变换；负扭矩是新增行为。若第三方依赖负扭矩旧行为（无此方，全仓无负扭矩调用），以测试为准。
- **UI 表单扩展回归风险**：沿用 `docs/reports/_agent-memory.md` 教训（真相源单一、watch 去重语义路径、几何约束测试先行）；Phase D 内部先做 hotfix 三项（独立小改）再做表单迁移，两步各自可回退。
- **两支承合并数值漂移**：以「不修改任何既有断言值」为硬门槛，漂移即回退适配层实现。
- **Port 契约收紧误伤**：`allow_multiple` 校验规则 2（多路端口必须显式 merge）理论上可能拦住"单路连到多路端口"的合法用法——现有两个多路端口（shaft/rack loads）的所有连线均已带 merge 标志，无实际影响；规则文案指引修法。
