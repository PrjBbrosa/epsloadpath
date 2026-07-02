# 耦合-体组件库修复与加固 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
> 本计划交由 Codex 执行。配套设计见 `docs/superpowers/specs/2026-07-03-coupling-body-remediation-design.md`（下称 spec，问题编号 P1–P15/S1–S4 与其一致）。
> **执行纪律（上轮教训，硬性要求）：每个 Phase 检查点必须停止并回报，等 controller/用户明确放行后才能进入下一 Phase。上一轮一口气跨过全部检查点，本轮不允许。**

**Goal:** 修复 2026-07-03 审查确认的 10 项逻辑 bug，落地双向扭矩符号规范，收紧调度器端口契约，合并两支承求解，UI 数值全部可从表单复核。

**Architecture:** 四个独立 Phase：A 物理符号（模块层）→ B 轴承与参数库 → C 调度器与两支承求解 → D UI 修复与真相源收敛。A/B/C 互不依赖 UI，任何时刻可回退；D 内部再分 hotfix（D1–D3）与表单迁移（D4–D5）两段。Phase E（转速链）默认**不执行**。

**Tech Stack:** Python 3.12, pydantic v2, pytest。现有 `core/` `schemas/` `modules/` `assemblies/` `ui/` 分层。

## Global Constraints

- 语言：所有注释/docstring/报告用中文，参数名/变量名用英文，参数名带单位后缀 `_mm/_N/_Nm/_deg/_rpm`。
- 符号约定（spec §3）：扭矩带符号；分离力恒正（`|Ft|·tan(αt)`）；切向/轴向力带符号；蜗杆副非正扭矩显式拒绝；belt 每带轮局部系 `+z=指向对方带轮`。
- **数值零漂移**：不得修改任何既有测试的断言值；两支承求解合并（C4）后现有数值必须逐位一致。
- 异常约定（spec §3.6）：非法输入参数→`ValueError`/pydantic `ValidationError`；模型能力边界→`UnsupportedConfigurationError`；端口契约→`PortMismatchError`。两者均继承 `EPSLoadPathError`。
- `core/` 不依赖 UI；`ui/` 不含计算逻辑。
- 数值容差：力/扭矩相对 `1e-9`，平衡残差绝对 `1e-6`。
- 环境预检（所有执行 agent 先运行；不要提交 `.venv/`）：

```bash
export TEST_PY=.venv/bin/python
if [ ! -x "$TEST_PY" ]; then python3.12 -m venv .venv; fi
"$TEST_PY" -m pip install -e . pytest
```

- 测试命令一律 `PYTHONPATH=src "$TEST_PY" -m pytest ...`。
- git 操作只限定在 `EPSloadPath/` 路径内；`git add`/`commit` 显式列文件路径；commit message 英文 `<type>: <desc>`，每个 commit 一件事。

---

# Phase A · 物理符号与输入边界

## Task A1: helical_rack 分离力恒正（P1）

**Files:**
- Modify: `src/epsloadpath/modules/helical_rack.py`
- Test: `tests/modules/test_helical_rack.py`（追加）

**Interfaces:**
- Produces: `calculate_helical_pinion_rack_mesh` 在任意符号扭矩下 `radial_force_N ≥ 0`（`shaft_load.force_z_N`、`rack_load.force_w_N` 恒非负）；`Ft/Fa/rack_force_N` 保持带符号。

- [ ] **Step 1: 写失败测试**

```python
# tests/modules/test_helical_rack.py 追加
import math

def test_negative_torque_flips_travel_but_not_separation():
    """反向打方向：行程/侧向力反号，分离力恒正（spec §3.2/§3.3）。"""
    inp = HelicalPinionRackInput(
        torque_input_Nm=-10.0, pinion_pitch_diameter_mm=50.0,
        helix_angle_deg=20.0, transverse_pressure_angle_deg=25.0,
        mesh_efficiency=0.9, mesh_position_x_mm=90.0,
        rack_mesh_position_u_mm=120.0)
    r = calculate_helical_pinion_rack_mesh(inp)
    # 手算: Ft = 2·(-10)/0.05 = -400 N
    #       force_u = Ft·η = -360 N（行程反向）
    #       Fa = Ft·tan20° = -145.588 N（侧向反号）
    #       Fr = |Ft|·tan25° = +186.523 N（分离恒正）
    assert r.rack_load.force_u_N == pytest.approx(-360.0)
    assert r.rack_load.force_v_N == pytest.approx(-400.0 * math.tan(math.radians(20.0)))
    assert r.rack_load.force_w_N == pytest.approx(400.0 * math.tan(math.radians(25.0)))
    assert r.rack_load.force_w_N > 0
    assert r.shaft_load.force_z_N == pytest.approx(400.0 * math.tan(math.radians(25.0)))
```

（确认文件顶部有 `import math`、`import pytest` 及 `HelicalPinionRackInput`、`calculate_helical_pinion_rack_mesh` 导入，缺则补齐。）

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/modules/test_helical_rack.py::test_negative_torque_flips_travel_but_not_separation -v`
Expected: FAIL（force_w_N 为负）

- [ ] **Step 3: 修改实现**

`src/epsloadpath/modules/helical_rack.py` 第 44 行：

```python
# 修改前
radial_force_N = tangential_force_N * tan(radians(input_data.transverse_pressure_angle_deg))
# 修改后（分离力与旋转方向无关，恒推开啮合副）
radial_force_N = abs(tangential_force_N) * tan(radians(input_data.transverse_pressure_angle_deg))
```

同文件 trace 中 `Fr_径向力` 的 expression 由 `"Ft·tan(αt)"` 改为 `"|Ft|·tan(αt)"`。docstring 计算步骤第 3 行同步改为 `Fr = |Ft|·tan(αt)`，并在 docstring 增补一段：

```
双向扭矩约定:
  torque_input_Nm 带符号，正=约定正转向。Ft、Fa、rack_force 随符号翻转；
  分离力 Fr 恒正（W 方向 = 小齿轮推离齿条，见 spec §3.2）。
```

- [ ] **Step 4: 运行确认通过 + 全量回归**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/modules/test_helical_rack.py tests/ -v`
Expected: PASS（正扭矩下 `abs()` 为恒等变换，既有断言零漂移）

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/modules/helical_rack.py tests/modules/test_helical_rack.py
git commit -m "fix: keep pinion-rack separation force positive under reversed torque"
```

---

## Task A2: worm_gear 非正扭矩显式拒绝（P1 同源，spec §3.5）

**Files:**
- Modify: `src/epsloadpath/modules/worm_gear.py`
- Modify: `src/epsloadpath/core/errors.py`（仅模块 docstring，落地 spec §3.6 异常约定）
- Test: `tests/modules/test_worm_gear.py`（追加）

**Interfaces:**
- Produces: `calculate_worm_gear_mesh` 在 `torque_input_Nm <= 0` 时抛 `UnsupportedConfigurationError`。

- [ ] **Step 1: 写失败测试**

```python
# tests/modules/test_worm_gear.py 追加
import pytest
from epsloadpath.core.errors import UnsupportedConfigurationError
from epsloadpath.modules.worm_gear import calculate_worm_gear_mesh
from epsloadpath.schemas.inputs import WormGearMeshInput


def _worm_input(torque_Nm: float) -> WormGearMeshInput:
    return WormGearMeshInput(
        torque_input_Nm=torque_Nm, worm_pitch_diameter_mm=20.0,
        wheel_pitch_diameter_mm=100.0, lead_angle_deg=15.0,
        normal_pressure_angle_deg=20.0, mesh_efficiency=0.8,
        worm_mesh_position_x_mm=50.0, wheel_mesh_position_x_mm=10.0)


def test_negative_torque_rejected():
    with pytest.raises(UnsupportedConfigurationError, match="反拖"):
        calculate_worm_gear_mesh(_worm_input(-5.0))


def test_zero_torque_rejected():
    with pytest.raises(UnsupportedConfigurationError):
        calculate_worm_gear_mesh(_worm_input(0.0))
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/modules/ -k "torque_rejected" -v`
Expected: FAIL（未抛异常）

- [ ] **Step 3: 实现**

`calculate_worm_gear_mesh` 函数体最前面（单位转换之前）加：

```python
from epsloadpath.core.errors import UnsupportedConfigurationError  # 文件顶部 import

if input_data.torque_input_Nm <= 0.0:
    raise UnsupportedConfigurationError(
        "蜗杆副暂不支持零/负输入扭矩（反拖工况需独立的反拖效率/自锁模型）"
    )
```

docstring「适用工况」行改为 `适用工况: 静态/准静态，转速 < 3000 rpm，仅蜗杆驱动（正输入扭矩）；反拖未建模`。

同时把 `core/errors.py` 模块 docstring 替换为（spec §3.6 异常约定成文）：

```python
"""项目级异常定义。

异常使用约定:
  - 非法输入参数（几何冲突、越界值）: ValueError / pydantic ValidationError
  - 模型能力边界（参数合法但当前求解器不支持）: UnsupportedConfigurationError
  - 端口连接契约违反: PortMismatchError
"""
```

- [ ] **Step 4: 运行确认通过 + 全量回归**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/modules/worm_gear.py src/epsloadpath/core/errors.py tests/modules/test_worm_gear.py
git commit -m "fix: reject non-positive worm input torque with explicit model boundary"
```

---

## Task A3: belt_drive 双向扭矩 + 坐标系约定 + 测试补齐（P2、P3、P15）

**Files:**
- Modify: `src/epsloadpath/modules/belt_drive.py`
- Test: `tests/modules/test_belt_drive.py`（追加）

**Interfaces:**
- Produces: 任意符号扭矩下 `tight_tension_N > slack_tension_N > 0`；`output_torque_Nm` 符号跟随输入；`checks["direction"] ∈ {"forward","reverse"}`。

- [ ] **Step 1: 写失败测试**

```python
# tests/modules/test_belt_drive.py 追加
from pydantic import ValidationError


def _cfg_180():
    return {"driver_pitch_diameter_mm": 100.0, "driven_pitch_diameter_mm": 200.0,
            "wrap_angle_deg": 180.0, "friction_coefficient": 0.3,
            "transmission_efficiency": 0.95,
            "driver_mesh_position_x_mm": 30.0, "driven_mesh_position_x_mm": 40.0}


def test_reverse_torque_keeps_tensions_positive():
    """反转工况: 张力恒正，紧/松边数值与正转一致，输出扭矩反号（spec §3.4）。"""
    out = BeltDriveBlock().calculate({"input_torque_Nm": -10.0, "config": _cfg_180()}).outputs
    # 手算: |Ft|=200; e^{0.3π}=2.5663; T2=127.687; T1=327.687; Tout=-19.0
    assert out["tight_tension_N"] == pytest.approx(327.687, abs=1e-2)
    assert out["slack_tension_N"] == pytest.approx(127.687, abs=1e-2)
    assert out["slack_tension_N"] > 0
    assert out["output_torque_Nm"] == pytest.approx(-19.0, abs=1e-3)
    assert out["checks"]["direction"] == "reverse"
    assert out["driver_shaft_load"].force_z_N == pytest.approx(455.374, abs=1e-2)


def test_asymmetric_wrap_hand_calc():
    """第三组手算样例: 150° 包角、μ=0.25。
    手算: Ft = 2·8/0.08 = 200 N; μθ = 0.25·(150π/180) = 0.654498;
          e^{μθ} = 1.924114; T2 = 200/0.924114 = 216.424; T1 = 416.424;
          S = 632.848; Tout = 200·0.08·0.9 = 14.4 Nm
    """
    cfg = {"driver_pitch_diameter_mm": 80.0, "driven_pitch_diameter_mm": 160.0,
           "wrap_angle_deg": 150.0, "friction_coefficient": 0.25,
           "transmission_efficiency": 0.9,
           "driver_mesh_position_x_mm": 0.0, "driven_mesh_position_x_mm": 0.0}
    out = BeltDriveBlock().calculate({"input_torque_Nm": 8.0, "config": cfg}).outputs
    assert out["slack_tension_N"] == pytest.approx(216.424, abs=1e-2)
    assert out["tight_tension_N"] == pytest.approx(416.424, abs=1e-2)
    assert out["output_torque_Nm"] == pytest.approx(14.4, abs=1e-3)
    # 不变量: T1 - T2 == |Ft|
    assert out["tight_tension_N"] - out["slack_tension_N"] == pytest.approx(200.0, abs=1e-2)


def test_invalid_config_rejected():
    """异常输入样例: 负直径由 pydantic 拒绝。"""
    cfg = _cfg_180() | {"driver_pitch_diameter_mm": -100.0}
    with pytest.raises(ValidationError):
        BeltDriveBlock().calculate({"input_torque_Nm": 10.0, "config": cfg})
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/modules/test_belt_drive.py -v`
Expected: 新增前两个测试 FAIL（张力为负 / 无 direction 键），`test_invalid_config_rejected` 可能直接 PASS（pydantic 已有约束）

- [ ] **Step 3: 修改实现**

`belt_drive.py` `calculate` 中张力/扭矩段替换为：

```python
        torque_sign = 1.0 if input_torque_Nm >= 0.0 else -1.0
        tangential_force_N = 2.0 * abs(input_torque_Nm) / driver_diameter_m
        slack_tension_N = tangential_force_N / (capstan_ratio - 1.0)
        tight_tension_N = slack_tension_N * capstan_ratio
        output_torque_Nm = (
            torque_sign * tangential_force_N * (driven_diameter_m / 2.0)
            * config.transmission_efficiency
        )
        belt_pull_N = tight_tension_N + slack_tension_N
        direction = "forward" if torque_sign > 0.0 else "reverse"
```

`checks` 字典加 `"direction": direction`。docstring 增补段落：

```
坐标系约定:
  每个带轮的 ShaftLoad 在该带轮所在轴的局部坐标系中表达，
  约定 +z = 从本带轮指向对方带轮的连心线方向。皮带合拉力把两轴
  拉向彼此，故 driver/driven 两侧 force_z_N 同为 +belt_pull_N。
双向扭矩约定:
  input_torque_Nm 带符号；张力按 |Ft| 计算恒正，紧边随转向交换
  （checks["direction"] 标注），output_torque_Nm 符号跟随输入。
```

assumptions 列表追加 `"两带轮轴载各在其局部坐标系，+z 指向对方带轮"`。

- [ ] **Step 4: 运行确认通过 + 全量回归**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/modules/test_belt_drive.py tests/ -v`
Expected: PASS（既有正转样例数值不变）

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/modules/belt_drive.py tests/modules/test_belt_drive.py
git commit -m "fix: support signed belt torque with positive tensions and declared frames"
```

---

## Task A4: rack V 向样例 + bushing 测试补齐（P15）

**Files:**
- Test: `tests/modules/test_rack.py`、`tests/modules/test_bushing.py`（追加，无生产代码改动）

- [ ] **Step 1: 写测试**

```python
# tests/modules/test_rack.py 追加
def test_v_support_reactions_balance():
    """V 向（侧向）非零手算样例。
    手算: 支承1@0, 支承2@300; totV = 300+(-120) = 180 N;
          M = 300·50 + (-120)·250 = -15000 N·mm;
          R2 = -(-15000)/300 = 50 N; R1 = -180-50 = -230 N
    """
    b = RackBlock()
    loads = [RackLoad(name="input", position_u_mm=50.0, force_u_N=0.0, force_v_N=300.0, force_w_N=0.0),
             RackLoad(name="assist", position_u_mm=250.0, force_u_N=0.0, force_v_N=-120.0, force_w_N=0.0)]
    out = b.calculate({"loads": loads, "config": _cfg()}).outputs
    assert out["support_2_reaction"].force_y_N == pytest.approx(50.0)
    assert out["support_1_reaction"].force_y_N == pytest.approx(-230.0)
    assert abs(out["checks"]["residual_force_v_N"]) < 1e-6
    assert abs(out["checks"]["residual_moment_v_Nmm"]) < 1e-6
```

```python
# tests/modules/test_bushing.py 追加
from pydantic import ValidationError


def test_pure_radial_y_direction():
    """第三组手算样例: Fy = 100·1.5 = 150 N，其余分量为 0。"""
    cfg = {"k_axial_N_per_mm": 50.0, "k_radial_N_per_mm": 100.0, "max_displacement_mm": 5.0}
    out = BushingBlock().calculate(
        {"displacement": {"dx_mm": 0.0, "dy_mm": 1.5, "dz_mm": 0.0}, "config": cfg}).outputs
    assert out["reaction"].force_y_N == pytest.approx(150.0)
    assert out["reaction"].force_x_N == pytest.approx(0.0)
    assert out["reaction"].force_z_N == pytest.approx(0.0)


def test_negative_stiffness_rejected():
    """异常输入样例: 负刚度由 pydantic 拒绝。"""
    cfg = {"k_axial_N_per_mm": -1.0, "k_radial_N_per_mm": 100.0, "max_displacement_mm": 5.0}
    with pytest.raises(ValidationError):
        BushingBlock().calculate(
            {"displacement": {"dx_mm": 0.0, "dy_mm": 0.0, "dz_mm": 0.0}, "config": cfg})
```

- [ ] **Step 2: 运行确认通过**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/modules/test_rack.py tests/modules/test_bushing.py -v`
Expected: PASS（若 V 向样例失败，说明 V 向求解有实锤 bug——按 systematic-debugging 排查后修复，不得改断言值迁就实现）

- [ ] **Step 3: 提交**

```bash
git add tests/modules/test_rack.py tests/modules/test_bushing.py
git commit -m "test: add rack lateral-force sample and bushing minimum coverage"
```

**Phase A 检查点：停止并回报。** 要求全量 `pytest` 绿、4 个 commit 对应 A1–A4。等待放行后进入 Phase B。

---

# Phase B · 轴承与参数库健壮化

## Task B1: BearingData schema 约束 + axial_capable + 参数库字段（P5、P4 前置）

**Files:**
- Modify: `src/epsloadpath/schemas/bearing_data.py`
- Modify: `src/epsloadpath/data/bearings/_test_ball.json`, `6205.json`, `NU205.json`
- Test: `tests/data/test_bearing_loader.py`（追加）

**Interfaces:**
- Produces: `BearingData` 新增 `axial_capable: bool = True`、`interpolation_rule: str`、`changelog: list[str]`；数值字段正值约束；`e_Y_table` 必须按 `fa_over_c0` 严格递增否则 `ValidationError`。

- [ ] **Step 1: 写失败测试**

```python
# tests/data/test_bearing_loader.py 追加
from pydantic import ValidationError
from epsloadpath.schemas.bearing_data import BearingData


def test_nu205_declares_axial_incapable():
    d = load_bearing("NU205")
    assert d.axial_capable is False
    assert d.interpolation_rule
    assert d.changelog


def test_zero_c0_rejected():
    d = load_bearing("_test_ball")
    with pytest.raises(ValidationError):
        BearingData.model_validate(d.model_dump() | {"C0_static_N": 0.0})


def test_unsorted_e_y_table_rejected():
    d = load_bearing("_test_ball")
    rows = [r.model_dump() for r in d.e_Y_table][::-1]  # 逆序
    with pytest.raises(ValidationError, match="严格递增"):
        BearingData.model_validate(d.model_dump() | {"e_Y_table": rows})
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/data/test_bearing_loader.py -v`
Expected: FAIL（无 axial_capable 字段等）

- [ ] **Step 3: 修改 schema**

```python
# src/epsloadpath/schemas/bearing_data.py 全量替换
"""轴承参数库 schema。"""
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class EYRow(BaseModel):
    fa_over_c0: float = Field(ge=0)
    e: float = Field(gt=0)
    Y: float = Field(ge=0)


class BearingData(BaseModel):
    designation: str
    type: Literal["ball", "roller"]
    bore_mm: float = Field(gt=0)
    C_dynamic_N: float = Field(gt=0)
    C0_static_N: float = Field(gt=0)
    X: float = Field(ge=0)
    X0: float = Field(ge=0)
    Y0: float = Field(ge=0)
    e_Y_table: list[EYRow]
    limiting_speed_rpm: float = Field(gt=0)
    axial_capable: bool = True
    source: str
    applicable_range: str
    interpolation_rule: str
    review_status: str
    revision: str
    changelog: list[str] = Field(default_factory=list)

    @field_validator("e_Y_table")
    @classmethod
    def _validate_table_sorted(cls, rows: list[EYRow]) -> list[EYRow]:
        """数据文件必须按 fa_over_c0 严格递增，坏数据显式报错而非静默修正。"""
        keys = [row.fa_over_c0 for row in rows]
        if any(b <= a for a, b in zip(keys, keys[1:])):
            raise ValueError("e_Y_table 必须按 fa_over_c0 严格递增")
        return rows
```

- [ ] **Step 4: 更新三个 JSON**

每个文件追加（放在 `"review_status"` 之前，逗号注意合法 JSON）：

```json
  "axial_capable": true,
  "interpolation_rule": "fa_over_c0 线性插值，表外钳制到端点，不外推",
  "changelog": ["2026-07-03: 建库（SKF 通用样本占位，待工程审核）"],
```

`NU205.json` 的 `axial_capable` 置 `false`；`_test_ball.json` 的 changelog 文案改为 `"2026-07-03: 建库（合成测试数据）"`。

- [ ] **Step 5: 运行确认通过 + 全量回归**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/data/ tests/ -v`
Expected: PASS

- [ ] **Step 6: 提交**

```bash
git add src/epsloadpath/schemas/bearing_data.py src/epsloadpath/data/bearings tests/data/test_bearing_loader.py
git commit -m "data: harden bearing schema and add axial capability and provenance fields"
```

---

## Task B2: loader 缓存 + 删除死分支（P5）

**Files:**
- Modify: `src/epsloadpath/data/bearings/loader.py`
- Test: `tests/data/test_bearing_loader.py`（追加）

**Interfaces:**
- Produces: `load_bearing` 带 `lru_cache`（返回共享实例，调用方不得原地修改）；`interpolate_e_Y` 不再 `sorted()`、无不可达 return。

- [ ] **Step 1: 写失败测试**

```python
# tests/data/test_bearing_loader.py 追加
def test_load_bearing_is_cached():
    assert load_bearing("_test_ball") is load_bearing("_test_ball")
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/data/test_bearing_loader.py::test_load_bearing_is_cached -v`
Expected: FAIL（每次新实例）

- [ ] **Step 3: 修改 loader**

```python
# src/epsloadpath/data/bearings/loader.py 全量替换
"""轴承参数库加载与 e/Y 插值。

插值规则: fa_over_c0 线性插值，表外钳制到端点，不外推（与数据文件
interpolation_rule 字段一致）。数据加载后缓存，返回共享实例，调用方
不得原地修改（需要变体用 model_copy）。
"""
import json
from functools import lru_cache
from pathlib import Path

from epsloadpath.schemas.bearing_data import BearingData

_DATA_DIR = Path(__file__).parent


@lru_cache(maxsize=None)
def load_bearing(designation: str) -> BearingData:
    """按型号读取轴承数据（带缓存）。"""
    path = _DATA_DIR / f"{designation}.json"
    if not path.exists():
        raise FileNotFoundError(f"未找到轴承型号: {designation}")
    return BearingData.model_validate_json(path.read_text(encoding="utf-8"))


def interpolate_e_Y(data: BearingData, fa_over_c0: float) -> tuple[float, float]:
    """按 Fa/C0 线性插值 e、Y；表外钳制到端点，不外推。

    e_Y_table 已由 schema 校验严格递增，无需排序。
    """
    rows = data.e_Y_table
    if not rows:
        raise ValueError(f"轴承 {data.designation} 的 e_Y_table 为空")
    if fa_over_c0 <= rows[0].fa_over_c0 or len(rows) == 1:
        return rows[0].e, rows[0].Y
    if fa_over_c0 >= rows[-1].fa_over_c0:
        return rows[-1].e, rows[-1].Y
    for low, high in zip(rows, rows[1:]):
        if fa_over_c0 <= high.fa_over_c0:
            fraction = (fa_over_c0 - low.fa_over_c0) / (high.fa_over_c0 - low.fa_over_c0)
            return (
                low.e + fraction * (high.e - low.e),
                low.Y + fraction * (high.Y - low.Y),
            )
    raise AssertionError("不可达: fa_over_c0 已被端点钳制覆盖")
```

（末尾 `raise AssertionError` 替代静默兜底 return——控制流上不可达，一旦到达立即暴露。）

- [ ] **Step 4: 运行确认通过 + 全量回归**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/data/ tests/ -v`
Expected: PASS（既有插值/钳制/空表测试全部保持通过；空表测试用 `model_copy(update=...)` 构造，不经 validator，仍走 `if not rows` 分支）

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/data/bearings/loader.py tests/data/test_bearing_loader.py
git commit -m "perf: cache bearing library loads and drop dead interpolation branch"
```

---

## Task B3: BearingBlock 适用范围与零载检查（P4）

**Files:**
- Modify: `src/epsloadpath/modules/bearing.py`
- Test: `tests/modules/test_bearing.py`（追加）

**Interfaces:**
- Produces: `axial_capable=False` 且 `Fa>0` → warnings 含「轴向」；`P0<=0` → `checks["load_case"]=="无载"` 且 warnings 含「零载荷」。

- [ ] **Step 1: 写失败测试**

```python
# tests/modules/test_bearing.py 追加
def test_roller_pure_axial_warns_out_of_range():
    """NU 型无挡边不承受轴向力: 纯轴向必须报警而非 S0=∞ 静默通过。"""
    out = _run_with("NU205", fx=2000.0, fy=0.0, fz=0.0)
    assert any("轴向" in w for w in out["checks"]["warnings"])


def test_roller_combined_load_still_warns_on_axial():
    """联合载荷下 Fa 贡献恒为 0（Y=0），同样必须报警。"""
    out = _run_with("NU205", fx=2000.0, fy=0.0, fz=50.0)
    assert any("轴向" in w for w in out["checks"]["warnings"])


def test_zero_load_case_is_labeled():
    out = _run_with("_test_ball", fx=0.0, fy=0.0, fz=0.0)
    assert out["checks"]["load_case"] == "无载"
    assert any("零载荷" in w for w in out["checks"]["warnings"])


def _run_with(designation, fx, fy, fz):
    b = BearingBlock()
    inputs = {"reaction": BearingReaction(name="brg", force_x_N=fx, force_y_N=fy, force_z_N=fz),
              "config": {"designation": designation}}
    return b.calculate(inputs).outputs
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/modules/test_bearing.py -v`
Expected: 新增 3 个测试 FAIL

- [ ] **Step 3: 修改实现**

`bearing.py` `calculate` 中 warnings 段替换为：

```python
        warnings: list[str] = []
        if not bearing_data.axial_capable and axial_force_N > 0.0:
            warnings.append(
                f"该轴承不承受轴向载荷（{bearing_data.applicable_range}），"
                f"Fa={axial_force_N:.1f} N 超出适用范围，当量载荷与寿命结果不可信"
            )
        if S0 < s0_min:
            warnings.append(f"静安全 S0={S0:.2f} 低于阈值 {s0_min}")
        if speed_rpm is not None and speed_rpm > bearing_data.limiting_speed_rpm:
            warnings.append(f"转速 {speed_rpm} rpm 超过极限 {bearing_data.limiting_speed_rpm} rpm")

        checks: dict[str, Any] = {
            "warnings": warnings,
            "Fr_N": radial_force_N,
            "Fa_N": axial_force_N,
            "e": e,
            "Y": Y,
        }
        if P0_N <= 0.0:
            checks["load_case"] = "无载"
            warnings.append("零载荷工况，寿命/静安全无定义（S0/L10 输出 inf 仅为占位）")
```

`BlockResult` 的 `outputs["checks"]` 改为引用该 `checks` 变量。

- [ ] **Step 4: 运行确认通过 + 全量回归**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/modules/test_bearing.py tests/ -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/modules/bearing.py tests/modules/test_bearing.py
git commit -m "fix: warn on axial load beyond roller bearing capability and label zero-load case"
```

**Phase B 检查点：停止并回报。** 全量 `pytest` 绿、3 个 commit 对应 B1–B3。等待放行后进入 Phase C。

---

# Phase C · 调度器与两支承求解

## Task C1: execute 输入隔离（P6）

**Files:**
- Modify: `src/epsloadpath/assemblies/graph.py`
- Test: `tests/assemblies/test_graph.py`（追加）

**Interfaces:**
- Produces: `AssemblyGraph.execute()` 幂等——同一实例重复执行结果一致，且不改写 `set_input` 传入的对象。

- [ ] **Step 1: 写失败测试**

```python
# tests/assemblies/test_graph.py 追加（复用文件内已有的 SpeedSourceBlock 等 stub 风格）
class ForceSourceBlock(BlockBase):
    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="force_source", version="0.1", description="测试力源")

    @property
    def ports(self) -> list[Port]:
        return [Port(name="out", direction=PortDirection.OUT, quantity=PhysicalQuantity.FORCE)]

    def calculate(self, inputs):
        return BlockResult(outputs={"out": 1.0})


class LoadListSinkBlock(BlockBase):
    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="load_sink", version="0.1", description="测试多路载荷汇")

    @property
    def ports(self) -> list[Port]:
        return [Port(name="loads", direction=PortDirection.IN, quantity=PhysicalQuantity.FORCE)]

    def calculate(self, inputs):
        return BlockResult(outputs={"n_loads": len(inputs["loads"])})


def test_repeated_execute_is_idempotent():
    g = AssemblyGraph()
    g.add_block("src", ForceSourceBlock())
    g.add_block("sink", LoadListSinkBlock())
    g.add_connection(Connection(from_block="src", from_port="out",
                                to_block="sink", to_port="loads", merge_as_list=True))
    static_loads = [99.0]
    g.set_input("sink", "loads", static_loads)
    first = g.execute()["sink"].outputs["n_loads"]
    second = g.execute()["sink"].outputs["n_loads"]
    assert first == second == 2
    assert static_loads == [99.0]  # 调用方对象未被污染
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/assemblies/test_graph.py::test_repeated_execute_is_idempotent -v`
Expected: FAIL（second == 3，static_loads 被 append）

- [ ] **Step 3: 修改 execute**

`graph.py` `execute()` 中输入组装行替换：

```python
            # 静态输入按值隔离: list 复制一份，避免 merge append 污染 _static_inputs
            inputs = {
                key: list(value) if isinstance(value, list) else value
                for key, value in self._static_inputs.get(block_id, {}).items()
            }
```

- [ ] **Step 4: 运行确认通过 + 全量回归**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/assemblies/ tests/ -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/assemblies/graph.py tests/assemblies/test_graph.py
git commit -m "fix: isolate static list inputs so repeated graph execution stays idempotent"
```

---

## Task C2: 连线校验强制注册（P7）

**Files:**
- Modify: `src/epsloadpath/assemblies/graph.py`
- Test: `tests/assemblies/test_graph.py`（追加）

**Interfaces:**
- Produces: `add_connection` 引用未注册 block 时立即抛 `PortMismatchError`（不再静默跳过）。

- [ ] **Step 1: 写失败测试**

```python
# tests/assemblies/test_graph.py 追加
def test_connection_to_unregistered_block_fails_fast():
    g = AssemblyGraph()
    g.add_block("src", ForceSourceBlock())
    with pytest.raises(PortMismatchError, match="未注册"):
        g.add_connection(Connection(from_block="src", from_port="out",
                                    to_block="typo_sink", to_port="loads"))
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/assemblies/test_graph.py::test_connection_to_unregistered_block_fails_fast -v`
Expected: FAIL（未抛错）

- [ ] **Step 3: 修改 _validate_connection**

`graph.py` `_validate_connection` 开头的静默 return 替换为：

```python
        if connection.from_block not in self._blocks:
            raise PortMismatchError(
                f"连接引用未注册 block: {connection.from_block}（先 add_block 再 add_connection）"
            )
        if connection.to_block not in self._blocks:
            raise PortMismatchError(
                f"连接引用未注册 block: {connection.to_block}（先 add_block 再 add_connection）"
            )
```

- [ ] **Step 4: 运行确认通过 + 全量回归**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ -v`
Expected: PASS（stage1/dual 装配均先注册后连线，无回归）

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/assemblies/graph.py tests/assemblies/test_graph.py
git commit -m "fix: fail fast when a connection references an unregistered block"
```

---

## Task C3: merge 语义落到端口契约（P8）

**Files:**
- Modify: `src/epsloadpath/core/ports.py`（`Port` 加字段）
- Modify: `src/epsloadpath/assemblies/graph.py`（校验规则）
- Modify: `src/epsloadpath/modules/shaft.py`、`src/epsloadpath/modules/rack.py`（`loads` 端口声明）
- Test: `tests/core/test_ports.py`、`tests/assemblies/test_graph.py`（追加）

**Interfaces:**
- Produces: `Port.allow_multiple: bool = False`；三条校验规则——merge 连接要求端口 `allow_multiple`；多路端口必须 merge 连接；非多路端口禁止第二条连接。

- [ ] **Step 1: 写失败测试**

```python
# tests/assemblies/test_graph.py 追加
def _two_sources_one_sink() -> AssemblyGraph:
    g = AssemblyGraph()
    g.add_block("src1", ForceSourceBlock())
    g.add_block("src2", ForceSourceBlock())
    g.add_block("sink", LoadListSinkBlock())
    return g


def test_merge_requires_allow_multiple_port():
    g = AssemblyGraph()
    g.add_block("src", SpeedSourceBlock())
    g.add_block("sink", SpeedSinkBlock())  # speed 端口未声明 allow_multiple
    with pytest.raises(PortMismatchError, match="allow_multiple"):
        g.add_connection(Connection(from_block="src", from_port="speed",
                                    to_block="sink", to_port="speed", merge_as_list=True))


def test_multi_port_requires_merge_flag():
    g = _two_sources_one_sink()
    with pytest.raises(PortMismatchError, match="merge_as_list"):
        g.add_connection(Connection(from_block="src1", from_port="out",
                                    to_block="sink", to_port="loads"))  # 漏写 merge


def test_single_port_rejects_second_connection():
    g = AssemblyGraph()
    g.add_block("src1", SpeedSourceBlock())
    g.add_block("src2", SpeedSourceBlock())
    g.add_block("sink", SpeedSinkBlock())
    g.add_connection(Connection(from_block="src1", from_port="speed",
                                to_block="sink", to_port="speed"))
    with pytest.raises(PortMismatchError, match="已有连接"):
        g.add_connection(Connection(from_block="src2", from_port="speed",
                                    to_block="sink", to_port="speed"))
```

同时把本文件 `LoadListSinkBlock.ports` 的 `loads` 端口改为
`Port(name="loads", direction=PortDirection.IN, quantity=PhysicalQuantity.FORCE, allow_multiple=True)`。

```python
# tests/core/test_ports.py 追加
def test_port_allow_multiple_defaults_false():
    p = Port(name="t", direction=PortDirection.IN, quantity=PhysicalQuantity.TORQUE)
    assert p.allow_multiple is False
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/core/test_ports.py tests/assemblies/test_graph.py -v`
Expected: FAIL（Port 无该字段 / 校验缺失）

- [ ] **Step 3: 实现**

`ports.py` `Port` 加字段：

```python
class Port(BaseModel):
    """模块端口定义。"""

    name: str
    direction: PortDirection
    quantity: PhysicalQuantity
    allow_multiple: bool = False  # True: 接受多路输入，executor 合并为列表
```

`graph.py` `_validate_connection` 末尾追加：

```python
        if connection.merge_as_list and not to_port.allow_multiple:
            raise PortMismatchError(
                f"端口 {connection.to_block}.{connection.to_port} 未声明 allow_multiple，"
                "禁止 merge_as_list 连接"
            )
        if not connection.merge_as_list and to_port.allow_multiple:
            raise PortMismatchError(
                f"端口 {connection.to_block}.{connection.to_port} 为多路端口，"
                "连接必须 merge_as_list=True"
            )
        already_connected = any(
            existing.to_block == connection.to_block and existing.to_port == connection.to_port
            for existing in self._connections
        )
        if already_connected and not to_port.allow_multiple:
            raise PortMismatchError(
                f"端口 {connection.to_block}.{connection.to_port} 已有连接，"
                "非多路端口禁止重复连线"
            )
```

`modules/shaft.py` 与 `modules/rack.py` 的 `loads` IN 端口声明加 `allow_multiple=True`。

- [ ] **Step 4: 运行确认通过 + 全量回归**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ -v`
Expected: PASS（stage1/dual 图的 loads 连线均已带 merge 标志）

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/core/ports.py src/epsloadpath/assemblies/graph.py src/epsloadpath/modules/shaft.py src/epsloadpath/modules/rack.py tests/core/test_ports.py tests/assemblies/test_graph.py
git commit -m "feat: move multi-input merge semantics into port contract with validation"
```

---

## Task C4: 两支承静定求解合并（S1）

**Files:**
- Create: `src/epsloadpath/assemblies/two_support.py`
- Modify: `src/epsloadpath/assemblies/shaft_support.py`、`src/epsloadpath/assemblies/rack_support.py`
- Test: 无新测试文件——以现有 shaft/rack 全部数值测试零漂移为验收

**Interfaces:**
- Produces: `solve_two_support_reactions(support_1_position_mm, support_2_position_mm, point_loads: list[tuple[float, float]], point_moments_Nmm: list[float] | None = None) -> tuple[float, float, float, float]`（返回 R1, R2, residual_F, residual_M）
- Consumes: `shaft_support._solve_radial_reactions`、`rack_support.solve_two_support_reaction` 对外签名不变，内部委托该原语。

- [ ] **Step 1: 新建原语**

```python
# src/epsloadpath/assemblies/two_support.py
"""两支承静定梁反力求解原语。

公式来源: 刚体静力平衡，对支承 1 取矩。
  R2 = -(Σ F_i·(x_i - x1) + Σ M_i) / span
  R1 = -Σ F_i - R2
假设条件: 刚性体，两支承静定。
适用工况: shaft_support（径向两平面）与 rack_support（V/W 向）共用。
"""


def solve_two_support_reactions(
    support_1_position_mm: float,
    support_2_position_mm: float,
    point_loads: list[tuple[float, float]],
    point_moments_Nmm: list[float] | None = None,
) -> tuple[float, float, float, float]:
    """对支承 1 取矩解两支承反力。

    参数:
      point_loads: (position_mm, force_N) 集中力列表
      point_moments_Nmm: 附加集中弯矩（shaft 用，rack 传 None）
    返回: (R1, R2, residual_F, residual_M)
    """
    span_mm = support_2_position_mm - support_1_position_mm
    if span_mm == 0.0:
        raise ValueError("支承位置不能重合")
    total_force_N = sum(force for _, force in point_loads)
    total_moment_Nmm = sum(
        force * (position - support_1_position_mm) for position, force in point_loads
    )
    total_moment_Nmm += sum(point_moments_Nmm or [])
    support_2_reaction_N = -total_moment_Nmm / span_mm
    support_1_reaction_N = -total_force_N - support_2_reaction_N
    residual_force_N = support_1_reaction_N + support_2_reaction_N + total_force_N
    residual_moment_Nmm = support_2_reaction_N * span_mm + total_moment_Nmm
    return support_1_reaction_N, support_2_reaction_N, residual_force_N, residual_moment_Nmm
```

- [ ] **Step 2: shaft_support 委托**

`shaft_support.py` 顶部加 `from epsloadpath.assemblies.two_support import solve_two_support_reactions`，`_solve_radial_reactions` 函数体替换为：

```python
def _solve_radial_reactions(
    left_x_mm: float,
    span_mm: float,
    loads: list[ShaftLoad],
    field_name: str,
    moment_field_name: str | None = None,
) -> tuple[float, float]:
    """求解径向反力（委托 two_support 原语，公式见该模块 docstring）。"""
    moments = (
        [getattr(load, moment_field_name) for load in loads]
        if moment_field_name is not None
        else None
    )
    left_reaction_N, right_reaction_N, _, _ = solve_two_support_reactions(
        left_x_mm,
        left_x_mm + span_mm,
        [(load.position_x_mm, getattr(load, field_name)) for load in loads],
        moments,
    )
    return left_reaction_N, right_reaction_N
```

（`_compute_moment_residual` 是对最终反力的独立校核，保留不动。）

- [ ] **Step 3: rack_support 委托**

`rack_support.py` 全量替换：

```python
"""齿条两支承 V/W 向反力求解（委托 two_support 原语）。"""

from epsloadpath.assemblies.two_support import solve_two_support_reactions
from epsloadpath.schemas.inputs import RackLoad


def solve_two_support_reaction(
    support_1_position_u_mm: float,
    support_2_position_u_mm: float,
    loads: list[RackLoad],
    field_name: str,
) -> tuple[float, float, float, float]:
    """对支承1取矩解两支承反力。返回 (R1, R2, residual_F, residual_M)。"""
    return solve_two_support_reactions(
        support_1_position_u_mm,
        support_2_position_u_mm,
        [(load.position_u_mm, getattr(load, field_name)) for load in loads],
    )
```

- [ ] **Step 4: 全量回归（零漂移硬门槛）**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ -v`
Expected: PASS，不修改任何既有断言值。任何数值漂移 → 回退本 Task 重查。

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/assemblies/two_support.py src/epsloadpath/assemblies/shaft_support.py src/epsloadpath/assemblies/rack_support.py
git commit -m "refactor: extract shared two-support statics primitive for shaft and rack"
```

**Phase C 检查点：停止并回报。** 全量 `pytest` 绿、4 个 commit 对应 C1–C4。等待放行后进入 Phase D。

---

# Phase D · UI 修复与真相源收敛

> 遵守 `docs/reports/_agent-memory.md` 教训：真相源单一、background close 排除 `[data-node]`/`.topology-popup`、watch 去重用完整语义路径、坐标改动先落几何约束测试。D1–D3 为独立 hotfix，D4–D5 为表单迁移，两段各自可回退。

## Task D1: FIX/FLT 从 arrangement 派生（P10）

**Files:**
- Modify: `src/epsloadpath/schemas/inputs.py`（`SupportArrangement` 加属性）
- Modify: `src/epsloadpath/ui/topology_interaction.py`（`build_dual_popup_model` 轴承分支；新增 `build_bearing_fix_flags`）
- Modify: `src/epsloadpath/ui/topology.py`（`render_topology_html` 接受 fix 标志）
- Modify: `src/epsloadpath/ui/app.py`（传入 fix 标志）
- Modify: `src/epsloadpath/ui/viewmodels.py`（复用属性，消除重复条件）
- Test: `tests/ui/test_topology_interaction.py`、`tests/ui/test_topology.py`（追加）

**Interfaces:**
- Produces: `SupportArrangement.locating_is_left: bool`；`build_bearing_fix_flags(input_data: DualPinionInput) -> dict[str, bool]`（键 = `brg_worm_L/R`、`brg_wheel_L/R`、`input_brg_upper/lower`）；`render_topology_html(block_values, bearing_fix_flags: dict[str, bool] | None = None)`。

- [ ] **Step 1: 写失败测试**

```python
# tests/ui/test_topology_interaction.py 追加
def test_fix_flt_follows_arrangement(minimal_dual_pinion_input):
    from epsloadpath.schemas.inputs import SupportArrangement
    from epsloadpath.ui.topology_interaction import build_bearing_fix_flags, build_dual_popup_model, build_dual_pinion_result

    inp = minimal_dual_pinion_input.model_copy(deep=True)
    inp.worm_support.arrangement = SupportArrangement.LOCATING_FLOATING_RL
    flags = build_bearing_fix_flags(inp)
    assert flags["brg_worm_L"] is False and flags["brg_worm_R"] is True
    assert flags["brg_wheel_L"] is True  # fixture 中 wheel 为 LR

    result = build_dual_pinion_result(inp)
    popup_l = build_dual_popup_model("brg_worm_L", inp, result)
    popup_r = build_dual_popup_model("brg_worm_R", inp, result)
    assert "FLT" in popup_l.title and "FIX" in popup_r.title
```

```python
# tests/ui/test_topology.py 追加
def test_topology_bearing_fix_flags_change_rendering():
    from epsloadpath.ui.topology import render_topology_html

    lr_flags = {"brg_worm_L": True, "brg_worm_R": False,
                "brg_wheel_L": True, "brg_wheel_R": False,
                "input_brg_upper": True, "input_brg_lower": False}
    rl_flags = lr_flags | {"brg_worm_L": False, "brg_worm_R": True}
    html_lr = render_topology_html({}, bearing_fix_flags=lr_flags)
    html_rl = render_topology_html({}, bearing_fix_flags=rl_flags)
    # 翻转 worm 布置必须改变渲染结果（FIX/FLT 样式随 flag 走）
    assert html_lr != html_rl
    # 不传 flags 时保持向后兼容
    assert render_topology_html({})
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/test_topology_interaction.py tests/ui/test_topology.py -v`
Expected: FAIL（无 `build_bearing_fix_flags` 等）

- [ ] **Step 3: 实现**

`schemas/inputs.py` `SupportArrangement` 加属性：

```python
class SupportArrangement(StrEnum):
    """两轴承支承布置。"""

    LOCATING_FLOATING_LR = "locating_floating_lr"
    LOCATING_FLOATING_RL = "locating_floating_rl"

    @property
    def locating_is_left(self) -> bool:
        """定位（固定）端是否在左轴承。"""
        return self is SupportArrangement.LOCATING_FLOATING_LR
```

`topology_interaction.py` 新增：

```python
def build_bearing_fix_flags(input_data: DualPinionInput) -> dict[str, bool]:
    """按支承布置给拓扑轴承节点派生 FIX/FLT 标志。"""
    return {
        "brg_worm_L": input_data.worm_support.arrangement.locating_is_left,
        "brg_worm_R": not input_data.worm_support.arrangement.locating_is_left,
        "brg_wheel_L": input_data.wheel_support.arrangement.locating_is_left,
        "brg_wheel_R": not input_data.wheel_support.arrangement.locating_is_left,
        "input_brg_upper": input_data.input_pinion_support.arrangement.locating_is_left,
        "input_brg_lower": not input_data.input_pinion_support.arrangement.locating_is_left,
    }
```

`build_dual_popup_model` 轴承分支：`bearing_map` 的固定 `"FIX"/"FLT"` 改为按 `build_bearing_fix_flags(input_data)[block_id]` 取 `"FIX" if flags[block_id] else "FLT"`（该分支不再 `del input_data`，改为实际使用）。

`topology.py` `render_topology_html(block_values, bearing_fix_flags=None)`：`bearing_fix_flags or 现有默认字典`，各 `_render_bearing(..., fix=...)` 调用改为从该字典取值（键与上面一致）。

`app.py` 渲染处改为 `render_topology_html(values, bearing_fix_flags=build_bearing_fix_flags(state.dual_input_data))`（`state.dual_result` 为 None 时沿用现状传 `{}` 与 `None`）。

`viewmodels.py` 173–220 行的四处 `worm_arr == SupportArrangement.LOCATING_FLOATING_LR` 系列条件改用 `worm_arr.locating_is_left` / `wheel_arr.locating_is_left`，语义不变。

- [ ] **Step 4: 运行确认通过 + 全量回归**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/ tests/ -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/schemas/inputs.py src/epsloadpath/ui/topology_interaction.py src/epsloadpath/ui/topology.py src/epsloadpath/ui/app.py src/epsloadpath/ui/viewmodels.py tests/ui/test_topology_interaction.py tests/ui/test_topology.py
git commit -m "fix: derive bearing FIX/FLT labels from support arrangement"
```

---

## Task D2: 轴承 Pin 观测接线（P11）

**Files:**
- Modify: `src/epsloadpath/ui/topology_interaction.py`
- Test: `tests/ui/test_topology_interaction.py`（追加）

**Interfaces:**
- Consumes: 既有 `BEARING_WATCH_MAP: dict[str, tuple[str, str]]`（`brg_* → (轴 block id, 反力端口名)`）、`WatchItem(block_id, port_name, sub_field, label)`、`extract_watch_value`。
- Produces: 轴承 popup 的 `watch_item` 可被 `build_dual_pinion_block_results` 的结果字典解析。

- [ ] **Step 1: 写失败测试**

```python
# tests/ui/test_topology_interaction.py 追加
import math

def test_bearing_popup_watch_items_resolve(minimal_dual_pinion_input):
    from epsloadpath.assemblies.sweep import extract_watch_value
    from epsloadpath.ui.topology_interaction import (
        build_dual_pinion_block_results, build_dual_pinion_result, build_dual_popup_model)

    result = build_dual_pinion_result(minimal_dual_pinion_input)
    results = build_dual_pinion_block_results(minimal_dual_pinion_input, result)
    popup = build_dual_popup_model("brg_worm_L", minimal_dual_pinion_input, result)
    values = [extract_watch_value(results, f.watch_item) for f in popup.fields]
    assert all(not math.isnan(v) for v in values)
    left = results["worm_shaft"].outputs["left_reaction"]
    assert values == [left.force_x_N, left.force_y_N, left.force_z_N]
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/test_topology_interaction.py::test_bearing_popup_watch_items_resolve -v`
Expected: FAIL（KeyError 'brg_worm_L' 被测试暴露）

- [ ] **Step 3: 实现**

`build_dual_popup_model` 轴承分支的三个 `PopupField` 改为：

```python
    shaft_block_id, reaction_port = BEARING_WATCH_MAP[block_id]
    fields = [
        PopupField(
            label=component_label,
            raw_value=getattr(reaction, f"force_{axis}_N"),
            unit="N",
            watch_item=WatchItem(
                shaft_block_id, reaction_port, f"force_{axis}_N", f"{block_id}.F{axis}"
            ),
        )
        for axis, component_label in (("x", "Fx"), ("y", "Fy"), ("z", "Fz"))
    ]
```

（watch label 保持 `brg_worm_L.Fx` 形式不变，block_id/port 指向真实轴 block——语义路径唯一，符合 watch 去重教训。）

- [ ] **Step 4: 运行确认通过 + 全量回归**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/ tests/ -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/ui/topology_interaction.py tests/ui/test_topology_interaction.py
git commit -m "fix: wire bearing popup watch items to real shaft reaction outputs"
```

---

## Task D3: drawer merge 端口局部索引（P12）

**Files:**
- Modify: `src/epsloadpath/ui/topology_interaction.py`（`_build_block_input_info_from_graph`）
- Test: `tests/ui/test_topology_interaction.py`（追加）

- [ ] **Step 1: 写失败测试**

```python
# tests/ui/test_topology_interaction.py 追加
def test_drawer_merge_ports_use_local_index(minimal_dual_pinion_input):
    from epsloadpath.ui.topology_interaction import (
        _build_dual_pinion_graph_structure, _build_block_input_info_from_graph,
        build_dual_pinion_block_results, build_dual_pinion_result,
        build_dual_pinion_static_inputs)

    result = build_dual_pinion_result(minimal_dual_pinion_input)
    block_results = build_dual_pinion_block_results(minimal_dual_pinion_input, result)
    info = _build_block_input_info_from_graph(
        "rack", _build_dual_pinion_graph_structure(), block_results,
        build_dual_pinion_static_inputs(minimal_dual_pinion_input))
    keys = list(info)
    assert any(key.startswith("loads[0].") for key in keys)
    assert any(key.startswith("loads[1].") for key in keys)
    assert not any(key.startswith("loads[2]") for key in keys)
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/test_topology_interaction.py::test_drawer_merge_ports_use_local_index -v`
Expected: FAIL（当前是 loads[2]/loads[8]）

- [ ] **Step 3: 实现**

`_build_block_input_info_from_graph` 端口循环内，把 `for conn_index, conn in enumerate(graph._connections):` 改为按端口局部计数：

```python
        merge_index = 0
        for conn in graph._connections:
            if conn.to_block != block_id or conn.to_port != port.name:
                continue
            upstream = block_results.get(conn.from_block)
            if upstream is None:
                continue
            value = upstream.outputs.get(conn.from_port)
            field_prefix = port.name if not conn.merge_as_list else f"{port.name}[{merge_index}]"
            if conn.merge_as_list:
                merge_index += 1
            _flatten_input_value(
                prefix=field_prefix,
                value=value,
                source=f"← {conn.from_block}.{conn.from_port}",
                output=input_info,
            )
```

- [ ] **Step 4: 运行确认通过 + 全量回归**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/ tests/ -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/ui/topology_interaction.py tests/ui/test_topology_interaction.py
git commit -m "fix: number drawer merge-port inputs with per-port local indices"
```

---

## Task D4: 建模决策迁出 UI + 表单入口（P9）

**Files:**
- Modify: `src/epsloadpath/schemas/dual_pinion.py`（加 `DualPinionExtras`）
- Modify: `src/epsloadpath/ui/presets.py`（加默认 extras 工厂）
- Modify: `src/epsloadpath/ui/topology_interaction.py`（加纯映射函数）
- Modify: `src/epsloadpath/ui/app.py`（删 `_build_dual_pinion_input`，接 extras 状态/表单/序列化）
- Test: `tests/ui/test_app_logic.py`（追加）

**Interfaces:**
- Produces:
  - `DualPinionExtras(BaseModel)`：`driver_input_torque_Nm: float`、`input_pinion_rack_u_mm: float`、`assist_pinion_rack_u_mm: float`、`input_pinion_support: TwoBearingSupportConfig`、`rack: RackConfig`
  - `presets.build_default_dual_pinion_extras() -> DualPinionExtras`
  - `topology_interaction.build_dual_pinion_input(stage1: Stage1Input, extras: DualPinionExtras) -> DualPinionInput`（纯字段搬运）
  - `WorkbenchState.extras: DualPinionExtras`；`form_data["dual_extras"]` 子字典

- [ ] **Step 1: 写失败测试**

```python
# tests/ui/test_app_logic.py 追加
def test_dual_input_is_pure_mapping_of_form_inputs():
    from epsloadpath.ui.presets import build_default_stage1_input, build_default_dual_pinion_extras
    from epsloadpath.ui.topology_interaction import build_dual_pinion_input

    stage1 = build_default_stage1_input()
    extras = build_default_dual_pinion_extras()
    dual = build_dual_pinion_input(stage1, extras)
    # 每个字段都能追溯到表单输入，无隐藏系数
    assert dual.driver_input_torque_Nm == extras.driver_input_torque_Nm
    assert dual.motor_torque_Nm == stage1.worm_mesh.torque_input_Nm
    assert dual.input_pinion.rack_mesh_position_u_mm == extras.input_pinion_rack_u_mm
    assert dual.assist_pinion.rack_mesh_position_u_mm == extras.assist_pinion_rack_u_mm
    assert dual.rack == extras.rack
    assert dual.worm_support == stage1.worm_support


def test_recalculate_reads_dual_extras_from_form():
    from epsloadpath.ui.app import build_initial_state, recalculate_from_form_data

    state = build_initial_state()
    form = deepcopy(state.form_data)
    form["dual_extras"]["driver_input_torque_Nm"] = 7.5
    new_state = recalculate_from_form_data(form, state)
    assert new_state.error_message is None
    assert new_state.dual_input_data.driver_input_torque_Nm == 7.5
```

（`deepcopy` 从 `copy` 导入；文件已有的 import 风格照抄。）

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/test_app_logic.py -v`
Expected: FAIL（无 extras 相关接口）

- [ ] **Step 3: schema 与工厂**

```python
# schemas/dual_pinion.py 追加（import RackConfig, TwoBearingSupportConfig 已在文件头）
class DualPinionExtras(BaseModel):
    """双小齿轮拓扑的补充输入（Stage1 表单之外的参数）。

    默认值见 ui/presets.build_default_dual_pinion_extras，为演示假设，
    需按实际车型标定。
    """

    driver_input_torque_Nm: float
    input_pinion_rack_u_mm: float
    assist_pinion_rack_u_mm: float
    input_pinion_support: TwoBearingSupportConfig
    rack: RackConfig
```

```python
# ui/presets.py 追加
from epsloadpath.schemas.dual_pinion import DualPinionExtras
from epsloadpath.schemas.inputs import RackConfig  # 现有 import 块内追加


def build_default_dual_pinion_extras() -> DualPinionExtras:
    """双小齿轮拓扑默认补充参数（演示假设，需按实际车型标定）。"""
    return DualPinionExtras(
        driver_input_torque_Nm=5.0,
        input_pinion_rack_u_mm=50.0,
        assist_pinion_rack_u_mm=250.0,
        input_pinion_support=TwoBearingSupportConfig(
            left_bearing=BearingSpec(name="input_left", position_x_mm=0.0),
            right_bearing=BearingSpec(name="input_right", position_x_mm=100.0),
            arrangement=SupportArrangement.LOCATING_FLOATING_LR,
        ),
        rack=RackConfig(
            support_1_position_u_mm=0.0,
            support_2_position_u_mm=300.0,
            tie_rod_split=0.5,
        ),
    )
```

- [ ] **Step 4: 纯映射函数**

```python
# ui/topology_interaction.py 追加（import DualPinionExtras）
def build_dual_pinion_input(stage1: Stage1Input, extras: DualPinionExtras) -> DualPinionInput:
    """把 Stage1 表单输入与补充参数组装为 DualPinionInput（纯字段搬运，无计算）。"""
    input_pinion = stage1.helical_mesh.model_copy(
        update={"torque_input_Nm": 0.0, "rack_mesh_position_u_mm": extras.input_pinion_rack_u_mm}
    )
    assist_pinion = stage1.helical_mesh.model_copy(
        update={"torque_input_Nm": 0.0, "rack_mesh_position_u_mm": extras.assist_pinion_rack_u_mm}
    )
    return DualPinionInput(
        driver_input_torque_Nm=extras.driver_input_torque_Nm,
        input_pinion=input_pinion,
        input_pinion_support=extras.input_pinion_support,
        motor_torque_Nm=stage1.worm_mesh.torque_input_Nm,
        motor_speed_rpm=0.0,
        worm_mesh=stage1.worm_mesh,
        worm_support=stage1.worm_support,
        assist_pinion=assist_pinion,
        wheel_support=stage1.wheel_support,
        rack=extras.rack,
    )
```

（`torque_input_Nm=0.0` 是占位——graph 组装时 `_mesh_params_without_torque` 会 pop 掉，真实扭矩由连线注入。）

- [ ] **Step 5: app.py 接线**

1. 删除 `_build_dual_pinion_input` 及其专用 import（`BearingSpec/RackConfig/TwoBearingSupportConfig` 若无他用一并删除）。
2. `WorkbenchState` 加字段 `extras: DualPinionExtras`；`_preserve_last_success_state` 透传 `extras=previous_state.extras`。
3. `_build_computed_state(input_data, extras, *, status_text, previous_state=None, clear_selection=False)`：`dual_input_data = build_dual_pinion_input(input_data, extras)`；`form_data={**_serialize_input(input_data), "dual_extras": extras.model_dump(mode="json")}`；构造 `WorkbenchState(..., extras=extras)`。
4. `build_initial_state` / `reset_to_default_state`：`_build_computed_state(build_default_stage1_input(), build_default_dual_pinion_extras(), ...)`。
5. `recalculate_from_form_data` 函数体替换为：

```python
def recalculate_from_form_data(form_data: dict[str, Any], previous_state: WorkbenchState) -> WorkbenchState:
    """根据当前表单值重新计算工作台状态。"""
    normalized_form_data = deepcopy(form_data)
    extras_data = normalized_form_data.pop("dual_extras", None)

    def _restore_extras() -> dict[str, Any]:
        """错误分支回填 dual_extras，保证表单不丢用户输入。"""
        if extras_data is not None:
            normalized_form_data["dual_extras"] = extras_data
        return normalized_form_data

    try:
        input_data = Stage1Input.model_validate(normalized_form_data)
        extras = (
            DualPinionExtras.model_validate(extras_data)
            if extras_data is not None
            else build_default_dual_pinion_extras()
        )
    except ValidationError as exc:
        return _preserve_last_success_state(
            previous_state,
            form_data=_restore_extras(),
            error_message=_format_validation_error(exc),
            status_text="校验失败",
        )
    except Exception as exc:
        return _preserve_last_success_state(
            previous_state,
            form_data=_restore_extras(),
            error_message=str(exc),
            status_text="计算失败",
        )

    return _build_computed_state(
        input_data,
        extras,
        status_text="已重新计算",
        previous_state=previous_state,
    )
```

6. `_render_form_panel` 追加分组（在现有四个分组之后）：

```python
            _render_dual_extras_form_group(ui, form_data["dual_extras"])
```

```python
def _render_dual_extras_form_group(ui: Any, values: dict[str, Any]) -> None:
    """「输入路径与齿条」表单分组（演示假设参数，需按实际车型标定）。"""
    with ui.element("div").classes("form-group"):
        ui.html('<div class="group-title">输入路径与齿条</div>')
        _render_number_field(ui, "driver_input_torque_Nm", values, ("driver_input_torque_Nm",), values["driver_input_torque_Nm"])
        _render_number_field(ui, "input_pinion_rack_u_mm", values, ("input_pinion_rack_u_mm",), values["input_pinion_rack_u_mm"])
        _render_number_field(ui, "assist_pinion_rack_u_mm", values, ("assist_pinion_rack_u_mm",), values["assist_pinion_rack_u_mm"])
        ui.html('<div class="subgroup-title">rack</div>')
        _render_number_field(ui, "support_1_position_u_mm", values["rack"], ("support_1_position_u_mm",), values["rack"]["support_1_position_u_mm"])
        _render_number_field(ui, "support_2_position_u_mm", values["rack"], ("support_2_position_u_mm",), values["rack"]["support_2_position_u_mm"])
        _render_number_field(ui, "tie_rod_split", values["rack"], ("tie_rod_split",), values["rack"]["tie_rod_split"])
    _render_support_form_group(ui, "input_pinion_support", "输入小齿轮轴支承", values["input_pinion_support"])
```

- [ ] **Step 6: 运行确认通过 + 全量回归**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/ tests/ -v`
Expected: PASS

- [ ] **Step 7: 冒烟**

Run: `PYTHONPATH=src timeout 20 "$TEST_PY" -m epsloadpath.ui.app`（或后台起服并 curl）
Expected: NiceGUI 正常启动；表单出现「输入路径与齿条」分组；改 driver 扭矩→重新计算→拓扑 rack Fnet 变化。

- [ ] **Step 8: 提交**

```bash
git add src/epsloadpath/schemas/dual_pinion.py src/epsloadpath/ui/presets.py src/epsloadpath/ui/topology_interaction.py src/epsloadpath/ui/app.py tests/ui/test_app_logic.py
git commit -m "feat: expose dual-pinion extras in form and move modeling defaults out of UI"
```

---

## Task D5: 死代码清理 + 一致性回归 + 报告（P9 后半、P13、P14）

**Files:**
- Modify: `src/epsloadpath/ui/topology_interaction.py`、`src/epsloadpath/schemas/outputs.py`、`src/epsloadpath/schemas/inputs.py`
- Modify: `tests/ui/test_topology_interaction.py`、`tests/conftest.py`、`tests/modules/test_rack.py`、`src/epsloadpath/ui/app.py`（如有 tie_rod 残留赋值）
- Create: `tests/ui/test_consistency.py`
- Create: `docs/reports/2026-07-03-coupling-body-remediation.md`

- [ ] **Step 1: 写一致性回归测试（先于删除，保证删除不破坏行为）**

```python
# tests/ui/test_consistency.py
"""Stage1 与 dual graph 双求解并存期间的数值一致性钉子（spec §7.3）。"""
import pytest

from epsloadpath.assemblies.dual_pinion_graph import build_dual_pinion_graph
from epsloadpath.assemblies.stage1 import calculate_stage1_assembly
from epsloadpath.ui.presets import build_default_dual_pinion_extras, build_default_stage1_input
from epsloadpath.ui.topology_interaction import build_dual_pinion_input

REL = 1e-9


def test_stage1_and_dual_worm_path_agree():
    stage1_input = build_default_stage1_input()
    stage1 = calculate_stage1_assembly(stage1_input)
    dual = build_dual_pinion_graph(
        build_dual_pinion_input(stage1_input, build_default_dual_pinion_extras()))

    assert dual["worm_mesh"].outputs["output_torque_Nm"] == pytest.approx(
        stage1.worm_mesh.output_torque_Nm, rel=REL)
    for side in ("left_reaction", "right_reaction"):
        dual_r = dual["worm_shaft"].outputs[side]
        stage1_r = getattr(stage1.worm_support, side)
        assert dual_r.force_x_N == pytest.approx(stage1_r.force_x_N, rel=REL, abs=1e-12)
        assert dual_r.force_y_N == pytest.approx(stage1_r.force_y_N, rel=REL, abs=1e-12)
        assert dual_r.force_z_N == pytest.approx(stage1_r.force_z_N, rel=REL, abs=1e-12)
```

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/test_consistency.py -v` → PASS（如 FAIL 即发现两套模型已分叉，先修复分叉再继续）。

> 注意：dual 图的 wheel_shaft 除蜗轮啮合载荷外还叠加了 assist_pinion 载荷，与 Stage1 的 wheel_support（仅蜗轮载荷）物理定义不同，**不**纳入一致性断言，只比对 worm 路径。

- [ ] **Step 2: 删除死代码/死 schema/死配置**

1. `ui/topology_interaction.py` 删除：`build_popup_model`、`build_drawer_model`、`build_topology_block_values`、`STAGE1_DETAIL_BLOCKS`（`DETAIL_BLOCKS` 改为字面集合 `{"worm_mesh", "worm_shaft", "wheel_shaft", "input_pinion_mesh", "input_pinion_shaft", "assist_pinion_mesh", "rack"}`，`build_dual_drawer_model` 的 `or block_id not in DUAL_BLOCK_IDS` 条件随之删除）、`BLOCK_TITLES["helical_rack"]` 条目。`build_stage1_block_results`/`build_stage1_static_inputs` **保留**（viewmodels 在用）。
2. `schemas/outputs.py` 删除 `BeltDriveResult`、`RackSolveResult`。
3. `schemas/inputs.py` `RackConfig` 删除 `tie_rod_left_position_u_mm`、`tie_rod_right_position_u_mm`；同步删除 `tests/conftest.py`、`tests/modules/test_rack.py::_cfg`、`src/epsloadpath/ui/`（若有残留）中的对应赋值。
4. `tests/ui/test_topology_interaction.py` 删除仅覆盖已删函数的测试。

- [ ] **Step 3: 无残留检查 + 全量回归**

Run:
```bash
grep -rn "build_popup_model\|build_drawer_model\|build_topology_block_values\|BeltDriveResult\|RackSolveResult\|tie_rod_left_position\|tie_rod_right_position\|STAGE1_DETAIL_BLOCKS\|_build_dual_pinion_input" src/ tests/ --include="*.py"
```
Expected: 无输出。

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ -v`
Expected: PASS

- [ ] **Step 4: 写任务报告**

`docs/reports/2026-07-03-coupling-body-remediation.md`：Summary / Scope / Architecture Decisions（符号约定、端口契约、two_support 原语、extras 迁移）/ Verification（各 Phase 测试计数、冒烟结果、一致性回归）/ Remaining Work（S3 载荷类型统一、S4 模板机制、Phase E 转速链、蜗杆反拖模型）。

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/ui/topology_interaction.py src/epsloadpath/schemas/outputs.py src/epsloadpath/schemas/inputs.py tests/ docs/reports/2026-07-03-coupling-body-remediation.md
git commit -m "refactor: remove dead stage1 builders, schemas and rack config fields"
```

**Phase D 检查点 / 本计划验收：** spec §9 逐条核对；`PYTHONPATH=src "$TEST_PY" -m pytest tests/ -v` 全绿。**停止并回报，Phase E 默认不执行。**

---

# Phase E ·（可选，默认不执行）转速链

> 仅在用户明确放行后实施（spec §8）。

## Task E1: 蜗杆副转速传递

**Files:**
- Modify: `src/epsloadpath/schemas/inputs.py`（`WormGearMeshInput` 加 `gear_ratio: float | None = None`，`Field(default=None, gt=0)`）
- Modify: `src/epsloadpath/modules/worm_gear_block.py`（加 IN `speed_rpm`(SPEED)、OUT `output_speed_rpm`(SPEED)：`speed_rpm` 与 `gear_ratio` 均有值时输出 `speed_rpm / gear_ratio`，否则输出 `None`）
- Modify: `src/epsloadpath/modules/helical_rack_block.py`（IN/OUT speed 透传）
- Modify: `src/epsloadpath/assemblies/dual_pinion_graph.py`（motor.output_speed_rpm → worm_mesh.speed_rpm → assist_pinion_mesh 链）
- Test: `tests/modules/test_worm_gear_block.py`、`tests/assemblies/test_dual_pinion_assembly.py`（追加：给定 motor 1500 rpm、ratio 20 → assist 端 75 rpm；未给 ratio → None 且不报错）

按 TDD 五步执行，commit `feat: propagate speed chain through worm and pinion blocks`。

---

## 附：执行顺序与回退

- 严格 A→B→C→D；**每个 Phase 末尾检查点必须等用户放行**；E 默认跳过。
- A/B/C 不触碰 UI；D1–D3 为独立小修，D4–D5 才动表单与状态结构，各自独立 commit 可单独回退。
- 全程零漂移原则：任何既有断言值都不允许改动；测试失败时先怀疑新代码，用 systematic-debugging 定位，禁止改断言迁就实现。
