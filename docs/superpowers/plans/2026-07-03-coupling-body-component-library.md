# 耦合-体组件库完善 + 双小齿轮装配 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
> 本计划交由 Codex 执行。配套设计见 `docs/superpowers/specs/2026-07-03-coupling-body-component-library-design.md`。
> 2026-07-03 复审修订: 当前机器 `python3` 为 3.14 且缺 pytest；agent 执行前必须完成下方环境预检。当前派工先执行 Phase A 检查点，不跨入 B/C/D，除非 controller/用户明确放行。

**Goal:** 补齐端口类型系统 + 组件库（轴承/皮带/衬套/齿条），并把 EPS 计算链升级为双小齿轮共享齿条装配，最后打通拓扑 UI。

**Architecture:** 四类角色——源(Source)/耦合(Coupling)/体(Body)/支承元件(Element)。耦合块输出下游扭矩 + 给每个连接体一份载荷；体块汇集载荷解支承反力。端口带物理量类型，连线时强制校验。

**Tech Stack:** Python 3.12, pydantic, numpy（可选），pytest。现有 `core/` `schemas/` `modules/` `assemblies/` `ui/` 分层。

## Global Constraints

- 语言：所有注释/docstring/报告用中文，参数名/变量名用英文，参数名带单位后缀 `_mm/_N/_Nm/_deg/_rpm`。
- 单位：不引入 pint，沿用命名约定。
- 坐标系：轴 `x=轴向,y=切向,z=径向`；齿条 `U=行程,V=侧向,W=分离`。
- 效率 η∈(0,1] 为主输入；蜗杆副从 η 反推等效摩擦，用户 μ 不参与力计算。
- `core/` 不依赖 UI；`ui/` 不含计算逻辑。
- 环境预检：所有执行 agent 先运行下面命令；不要提交 `.venv/`。

```bash
export TEST_PY=.venv/bin/python
if [ ! -x "$TEST_PY" ]; then python3.12 -m venv .venv; fi
"$TEST_PY" -m pip install -e . pytest
```

- 测试命令：`PYTHONPATH=src "$TEST_PY" -m pytest tests/ -v`（本仓库未安装为可执行包，必须带 `PYTHONPATH=src`；后文所有 pytest 命令默认已执行环境预检并设置 `TEST_PY`）。
- git 操作只限定在 `EPSloadPath/` 路径内（仓库在外层 `/Users/donghang` git 根下），`git add`/`commit` 显式列文件路径。
- commit message 英文，格式 `<type>: <desc>`，每个 commit 一件事。
- 数值容差：力/扭矩相对 `1e-9`，平衡残差绝对 `1e-6`。
- `PortMismatchError`、`UnsupportedConfigurationError` 必须继承 `EPSLoadPathError`。
- `DIAGNOSTIC` 端口只供 UI/报告读取，不允许通过 `add_connection` 连线；可选输入端口不新增 schema 标志，由各 block 的 `calculate()` 容忍缺省输入。
- 本轮允许 `SCALAR` 继续承载无单位派生指标（如 `S0`、`L10_Mrev`、`L10h`），不得再承载转速、力、配置或 checks。

---

# Phase A · 端口类型系统 + 现有块审计迁移

## Task A1: 端口类型细化 + PortMismatchError

**Files:**
- Modify: `src/epsloadpath/core/ports.py`
- Modify: `src/epsloadpath/core/errors.py`
- Test: `tests/core/test_ports.py`（已存在，追加）

**Interfaces:**
- Produces: `PhysicalQuantity` 新增 `SPEED, FORCE, DISPLACEMENT, RACK_LOAD, CONFIG, DIAGNOSTIC`；`PortMismatchError(EPSLoadPathError)`；`DIAGNOSTIC` 不可连线

- [ ] **Step 1: 写失败测试**

```python
# tests/core/test_ports.py 追加
from epsloadpath.core.ports import Port, PortDirection, PhysicalQuantity


def test_new_quantities_exist():
    for q in ["SPEED", "FORCE", "DISPLACEMENT", "RACK_LOAD", "CONFIG", "DIAGNOSTIC"]:
        assert hasattr(PhysicalQuantity, q)


def test_config_only_connects_to_config():
    cfg_out = Port(name="config", direction=PortDirection.OUT, quantity=PhysicalQuantity.CONFIG)
    cfg_in = Port(name="config", direction=PortDirection.IN, quantity=PhysicalQuantity.CONFIG)
    torque_in = Port(name="t", direction=PortDirection.IN, quantity=PhysicalQuantity.TORQUE)
    assert cfg_out.can_connect_to(cfg_in)
    assert not cfg_out.can_connect_to(torque_in)


def test_speed_and_force_are_distinct():
    spd = Port(name="n", direction=PortDirection.OUT, quantity=PhysicalQuantity.SPEED)
    frc = Port(name="f", direction=PortDirection.IN, quantity=PhysicalQuantity.FORCE)
    assert not spd.can_connect_to(frc)


def test_diagnostic_ports_do_not_connect():
    diag_out = Port(name="checks", direction=PortDirection.OUT, quantity=PhysicalQuantity.DIAGNOSTIC)
    diag_in = Port(name="checks", direction=PortDirection.IN, quantity=PhysicalQuantity.DIAGNOSTIC)
    assert not diag_out.can_connect_to(diag_in)
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/core/test_ports.py -v`
Expected: FAIL（AttributeError: SPEED 等）

- [ ] **Step 3: 扩展 PhysicalQuantity**

```python
# src/epsloadpath/core/ports.py — 替换 PhysicalQuantity
class PhysicalQuantity(StrEnum):
    """端口传递的物理量类型。"""
    TORQUE = "torque"              # 扭矩 Nm
    SPEED = "speed"               # 转速 rpm
    FORCE = "force"               # 标量力 N（齿条推力、皮带张力、等效载荷）
    FORCE_3D = "force_3d"         # 三维力矢量
    DISPLACEMENT = "displacement"  # 位移 mm
    SHAFT_LOAD = "shaft_load"     # 轴载（含位置+弯矩）
    RACK_LOAD = "rack_load"       # 齿条载荷（含位置）
    BEARING_REACTION = "bearing_reaction"
    CONFIG = "config"             # 块配置参数包，仅 CONFIG↔CONFIG
    DIAGNOSTIC = "diagnostic"     # 校验/诊断输出，不参与物理连线
    SCALAR = "scalar"             # 仅兜底
```

`can_connect_to` 增加 `DIAGNOSTIC` 禁连保护，其余仍按 quantity 相等 + 方向相反判断。

```python
def can_connect_to(self, other: "Port") -> bool:
    """判断此端口能否连接到另一端口。"""
    if self.quantity == PhysicalQuantity.DIAGNOSTIC or other.quantity == PhysicalQuantity.DIAGNOSTIC:
        return False
    if self.direction == other.direction:
        return False
    return self.quantity == other.quantity
```

- [ ] **Step 4: 加 PortMismatchError**

```python
# src/epsloadpath/core/errors.py 追加
class PortMismatchError(EPSLoadPathError):
    """端口类型或方向不匹配，禁止连接。"""
```

当前 `errors.py` 已有 `EPSLoadPathError`，必须继承它，保持异常层次一致。

- [ ] **Step 5: 运行确认通过**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/core/test_ports.py -v`
Expected: PASS

- [ ] **Step 6: 提交**

```bash
git add src/epsloadpath/core/ports.py src/epsloadpath/core/errors.py tests/core/test_ports.py
git commit -m "feat: refine port quantity types and add PortMismatchError"
```

---

## Task A2: add_connection 连线校验

**Files:**
- Modify: `src/epsloadpath/assemblies/graph.py`
- Test: `tests/assemblies/test_graph.py`（追加）

**Interfaces:**
- Consumes: `Port.can_connect_to`, `PortMismatchError`, `BlockBase.get_port`
- Produces: `AssemblyGraph.add_connection` 在类型不匹配时抛 `PortMismatchError`；仅当两端 block 均已 `add_block` 时校验

- [ ] **Step 1: 写失败测试**

```python
# tests/assemblies/test_graph.py 追加
import pytest
from epsloadpath.assemblies.graph import AssemblyGraph, Connection
from epsloadpath.core.block import BlockBase, BlockMeta, BlockResult
from epsloadpath.core.errors import PortMismatchError
from epsloadpath.core.ports import Port, PortDirection, PhysicalQuantity


class SpeedSourceBlock(BlockBase):
    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="speed_source", version="0.1", description="测试转速源")

    @property
    def ports(self) -> list[Port]:
        return [Port(name="speed", direction=PortDirection.OUT, quantity=PhysicalQuantity.SPEED)]

    def calculate(self, inputs):
        return BlockResult(outputs={"speed": 1000.0})


class TorqueSinkBlock(BlockBase):
    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="torque_sink", version="0.1", description="测试扭矩输入")

    @property
    def ports(self) -> list[Port]:
        return [Port(name="torque", direction=PortDirection.IN, quantity=PhysicalQuantity.TORQUE)]

    def calculate(self, inputs):
        return BlockResult(outputs={})


class SpeedSinkBlock(BlockBase):
    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="speed_sink", version="0.1", description="测试转速输入")

    @property
    def ports(self) -> list[Port]:
        return [Port(name="speed", direction=PortDirection.IN, quantity=PhysicalQuantity.SPEED)]

    def calculate(self, inputs):
        return BlockResult(outputs={})


def test_add_connection_rejects_type_mismatch():
    g = AssemblyGraph()
    g.add_block("source", SpeedSourceBlock())
    g.add_block("sink", TorqueSinkBlock())
    # speed(SPEED) → torque(TORQUE) 类型不符
    with pytest.raises(PortMismatchError):
        g.add_connection(Connection(
            from_block="source", from_port="speed",
            to_block="sink", to_port="torque"))


def test_add_connection_accepts_matching_type():
    g = AssemblyGraph()
    g.add_block("source", SpeedSourceBlock())
    g.add_block("sink", SpeedSinkBlock())
    g.add_connection(Connection(
        from_block="source", from_port="speed",
        to_block="sink", to_port="speed"))  # 不抛错
```

> 注意：A2 测试必须用 stub block，不能依赖 A3 的 motor/worm 端口迁移；这样 A2 在 A1 后即可独立红/绿。

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/assemblies/test_graph.py::test_add_connection_rejects_type_mismatch -v`
Expected: FAIL（未抛 PortMismatchError）

- [ ] **Step 3: 在 add_connection 加校验**

```python
# src/epsloadpath/assemblies/graph.py — 替换 add_connection
def add_connection(self, connection: Connection) -> None:
    self._validate_connection(connection)
    self._connections.append(connection)

def _validate_connection(self, conn: Connection) -> None:
    """两端 block 均已注册时，校验端口类型/方向匹配。"""
    from epsloadpath.core.errors import PortMismatchError
    from_block = self._blocks.get(conn.from_block)
    to_block = self._blocks.get(conn.to_block)
    if from_block is None or to_block is None:
        return  # 端点尚未注册，跳过（调用方需保证先 add_block）
    from_port = from_block.get_port(conn.from_port)
    to_port = to_block.get_port(conn.to_port)
    if from_port is None:
        raise PortMismatchError(f"{conn.from_block} 无输出端口 {conn.from_port}")
    if to_port is None:
        raise PortMismatchError(f"{conn.to_block} 无输入端口 {conn.to_port}")
    if not from_port.can_connect_to(to_port):
        raise PortMismatchError(
            f"端口类型不匹配: {conn.from_block}.{conn.from_port}"
            f"({from_port.quantity}) → {conn.to_block}.{conn.to_port}({to_port.quantity})")
```

- [ ] **Step 4: 运行确认通过**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/assemblies/test_graph.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/assemblies/graph.py tests/assemblies/test_graph.py
git commit -m "feat: validate port compatibility on add_connection"
```

---

## Task A3: 现有块端口迁移 + shaft_support UnsupportedConfigurationError

**Files:**
- Modify: `src/epsloadpath/modules/motor.py`, `shaft.py`, `worm_gear_block.py`, `helical_rack_block.py`
- Modify: `src/epsloadpath/assemblies/shaft_support.py`
- Modify: `src/epsloadpath/core/errors.py`（加 `UnsupportedConfigurationError`）
- Test: 相关既有测试全跑

**Interfaces:**
- Produces: 端口迁移映射——
  - motor: `torque_Nm`→TORQUE, `speed_rpm`→SPEED, `output_torque_Nm`→TORQUE, `output_speed_rpm`→SPEED
  - worm/helical: `params`→CONFIG；helical `rack_force_N`→FORCE
  - shaft: `support_config`→CONFIG, `checks`→DIAGNOSTIC

- [ ] **Step 1: 写迁移断言测试**

```python
# tests/modules/test_motor.py 追加
from epsloadpath.core.ports import PhysicalQuantity
from epsloadpath.modules.motor import MotorBlock

def test_motor_ports_use_specific_types():
    ports = {p.name: p.quantity for p in MotorBlock().ports}
    assert ports["torque_Nm"] == PhysicalQuantity.TORQUE
    assert ports["speed_rpm"] == PhysicalQuantity.SPEED
    assert ports["output_speed_rpm"] == PhysicalQuantity.SPEED
```

```python
# tests/modules/test_shaft.py 追加
from epsloadpath.core.ports import PhysicalQuantity
from epsloadpath.modules.shaft import ShaftBlock

def test_shaft_config_and_diagnostic_ports():
    ports = {p.name: p.quantity for p in ShaftBlock().ports}
    assert ports["support_config"] == PhysicalQuantity.CONFIG
    assert ports["checks"] == PhysicalQuantity.DIAGNOSTIC
```

```python
# tests/modules/test_worm_gear_block.py / test_helical_rack_block.py 追加
from epsloadpath.core.ports import PhysicalQuantity
from epsloadpath.modules.worm_gear_block import WormGearMeshBlock
from epsloadpath.modules.helical_rack_block import HelicalRackBlock

def test_existing_coupling_config_ports_are_specific():
    worm_ports = {p.name: p.quantity for p in WormGearMeshBlock().ports}
    rack_ports = {p.name: p.quantity for p in HelicalRackBlock().ports}
    assert worm_ports["params"] == PhysicalQuantity.CONFIG
    assert rack_ports["params"] == PhysicalQuantity.CONFIG
    assert rack_ports["rack_force_N"] == PhysicalQuantity.FORCE
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/modules/test_motor.py tests/modules/test_shaft.py tests/modules/test_worm_gear_block.py tests/modules/test_helical_rack_block.py -v`
Expected: FAIL

- [ ] **Step 3: 迁移各块端口**

`motor.py` ports：
```python
Port(name="torque_Nm", direction=PortDirection.IN, quantity=PhysicalQuantity.TORQUE),
Port(name="speed_rpm", direction=PortDirection.IN, quantity=PhysicalQuantity.SPEED),
Port(name="output_torque_Nm", direction=PortDirection.OUT, quantity=PhysicalQuantity.TORQUE),
Port(name="output_speed_rpm", direction=PortDirection.OUT, quantity=PhysicalQuantity.SPEED),
```
`shaft.py`：`support_config`→CONFIG，`checks`→DIAGNOSTIC（`loads` 保持 SHAFT_LOAD，两 reaction 保持 BEARING_REACTION）。
`worm_gear_block.py`：`params`→CONFIG。
`helical_rack_block.py`：`params`→CONFIG，`rack_force_N`→FORCE。

- [ ] **Step 4: shaft_support 不支持布置改 UnsupportedConfigurationError**

```python
# core/errors.py 追加
class UnsupportedConfigurationError(EPSLoadPathError):
    """请求的配置/布置暂不支持。"""
```
```python
# shaft_support.py _solve_axial_reactions 末尾
raise UnsupportedConfigurationError(f"暂不支持的支承布置: {arrangement}（当前仅 LR/RL 定-浮）")
```

- [ ] **Step 5: 全量回归（含 A2 转绿）**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/ -v`
Expected: PASS（数值无漂移；A2 两测试转绿）

- [ ] **Step 6: 写审计报告**

新建 `docs/reports/2026-07-03-component-interface-audit.md`，记录：worm/helical/shaft_support 数学审计结论（自洽、moment_z=0 物理正确）、端口迁移映射、ShaftBlock 不做扭转分析的约定。若过程中发现实锤 bug，列出并说明修复。

- [ ] **Step 7: 提交**

```bash
git add src/epsloadpath/modules/motor.py src/epsloadpath/modules/shaft.py src/epsloadpath/modules/worm_gear_block.py src/epsloadpath/modules/helical_rack_block.py src/epsloadpath/assemblies/shaft_support.py src/epsloadpath/core/errors.py tests/ docs/reports/2026-07-03-component-interface-audit.md
git commit -m "refactor: migrate existing block ports to specific quantity types"
```

**Phase A 检查点 / 当前派工终点**：执行 agent 到这里必须停止并回报。要求 `PYTHONPATH=src "$TEST_PY" -m pytest tests/ -v` 通过、审计报告已落库、最近三个 commit 分别对应 A1/A2/A3。不要进入 Phase B，除非 controller/用户明确继续。

---

# Phase B · 组件库补齐

## Task B1: CouplingBlock 基类 + 现有耦合块继承

**Files:**
- Create: `src/epsloadpath/core/coupling.py`
- Modify: `worm_gear_block.py`, `helical_rack_block.py`
- Test: `tests/core/test_coupling.py`

**Interfaces:**
- Produces: `class CouplingBlock(BlockBase)`，约定属性 `body_load_port_names: list[str]`（该耦合输出给各连接体的 load 端口名）；`meta`/`ports`/`calculate` 仍由子类实现。基类提供 `body_load_port_names` 默认从 ports 中筛 SHAFT_LOAD/RACK_LOAD 输出。

- [ ] **Step 1: 写测试**

```python
# tests/core/test_coupling.py
from epsloadpath.core.coupling import CouplingBlock
from epsloadpath.modules.worm_gear_block import WormGearMeshBlock
from epsloadpath.modules.helical_rack_block import HelicalRackBlock

def test_worm_is_coupling_with_two_body_loads():
    b = WormGearMeshBlock()
    assert isinstance(b, CouplingBlock)
    assert set(b.body_load_port_names) == {"worm_shaft_load", "wheel_shaft_load"}

def test_helical_is_coupling():
    b = HelicalRackBlock()
    assert isinstance(b, CouplingBlock)
    assert "shaft_load" in b.body_load_port_names
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/core/test_coupling.py -v`
Expected: FAIL（ImportError）

- [ ] **Step 3: 实现基类**

```python
# src/epsloadpath/core/coupling.py
"""耦合块基类。

耦合块 = 输入扭矩 → 输出下游扭矩 + 给每个连接体各一份载荷。
成员：蜗杆蜗轮、小齿轮-齿条、皮带带轮。
"""
from epsloadpath.core.block import BlockBase
from epsloadpath.core.ports import PhysicalQuantity, PortDirection


class CouplingBlock(BlockBase):
    """传动副耦合块基类。"""

    _BODY_LOAD_QUANTITIES = {PhysicalQuantity.SHAFT_LOAD, PhysicalQuantity.RACK_LOAD}

    @property
    def body_load_port_names(self) -> list[str]:
        """输出给各连接体的 load 端口名。"""
        return [
            p.name for p in self.ports
            if p.direction == PortDirection.OUT and p.quantity in self._BODY_LOAD_QUANTITIES
        ]
```

- [ ] **Step 4: 现有耦合块继承**

`WormGearMeshBlock(CouplingBlock)`、`HelicalRackBlock(CouplingBlock)`（改基类，其余不变）。

- [ ] **Step 5: 运行确认通过 + 全量回归**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/core/test_coupling.py tests/ -v`
Expected: PASS

- [ ] **Step 6: 提交**

```bash
git add src/epsloadpath/core/coupling.py src/epsloadpath/modules/worm_gear_block.py src/epsloadpath/modules/helical_rack_block.py tests/core/test_coupling.py
git commit -m "feat: add CouplingBlock base and apply to worm/helical blocks"
```

---

## Task B2: RackLoad schema + 齿条啮合升级

**Files:**
- Modify: `src/epsloadpath/schemas/inputs.py`（加 `RackLoad`，`HelicalPinionRackInput` 加 `rack_mesh_position_u_mm`）
- Modify: `src/epsloadpath/schemas/outputs.py`（`HelicalPinionRackResult` 加 `rack_load`）
- Modify: `src/epsloadpath/modules/helical_rack.py`, `helical_rack_block.py`
- Test: `tests/modules/test_helical_rack.py`（追加）

**Interfaces:**
- Produces:
  - `RackLoad(name, position_u_mm, force_u_N, force_v_N, force_w_N)`
  - `HelicalPinionRackResult.rack_load: RackLoad`
  - 映射：`force_u = Ft·η`、`force_w = Fr`、`force_v = Fa`、`position_u = rack_mesh_position_u_mm`
  - `HelicalRackBlock` 新增 OUT 端口 `rack_load`(RACK_LOAD)

- [ ] **Step 1: 写测试**

```python
# tests/modules/test_helical_rack.py 追加
from epsloadpath.modules.helical_rack import calculate_helical_pinion_rack_mesh
from epsloadpath.schemas.inputs import HelicalPinionRackInput

def test_rack_load_mapping():
    inp = HelicalPinionRackInput(
        torque_input_Nm=10.0, pinion_pitch_diameter_mm=50.0,
        helix_angle_deg=20.0, transverse_pressure_angle_deg=25.0,
        mesh_efficiency=0.9, mesh_position_x_mm=90.0,
        rack_mesh_position_u_mm=120.0)
    r = calculate_helical_pinion_rack_mesh(inp)
    # Ft = 2*10/0.05 = 400 N; force_u = Ft*η = 360; force_v = Fa = Ft*tan20; force_w = Fr = Ft*tan25
    assert r.rack_load.force_u_N == r.rack_force_N            # 行程推力 = 齿条有效推力
    assert r.rack_load.force_v_N == r.shaft_load.force_x_N    # 侧向 = 轴向 Fa
    assert r.rack_load.force_w_N == r.shaft_load.force_z_N    # 分离 = 径向 Fr
    assert r.rack_load.position_u_mm == 120.0
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/modules/test_helical_rack.py::test_rack_load_mapping -v`
Expected: FAIL

- [ ] **Step 3: 加 RackLoad schema**

```python
# schemas/inputs.py 追加
class RackLoad(BaseModel):
    """齿条上的集中载荷。坐标系: U=行程, V=侧向, W=分离。"""
    name: str
    position_u_mm: float
    force_u_N: float
    force_v_N: float
    force_w_N: float
```
`HelicalPinionRackInput` 追加：`rack_mesh_position_u_mm: float = 0.0`。

```python
# schemas/outputs.py — HelicalPinionRackResult 追加字段
from epsloadpath.schemas.inputs import ShaftLoad, RackLoad  # 更新 import
class HelicalPinionRackResult(BaseModel):
    rack_force_N: float
    shaft_load: ShaftLoad
    rack_load: RackLoad
    assumptions: list[str] = Field(default_factory=list)
    trace: list[TraceStep] = Field(default_factory=list)
```

- [ ] **Step 4: helical_rack.py 产出 rack_load**

在 `calculate_helical_pinion_rack_mesh` 返回前构造：
```python
rack_load = RackLoad(
    name="pinion_rack",
    position_u_mm=input_data.rack_mesh_position_u_mm,
    force_u_N=rack_force_N,      # Ft·η
    force_v_N=axial_force_N,      # Fa → 侧向
    force_w_N=radial_force_N,     # Fr → 分离
)
```
并加入 `HelicalPinionRackResult(..., rack_load=rack_load)`；trace 追加 `rack_load_U/V/W` 三步。

- [ ] **Step 5: HelicalRackBlock 加端口 + 输出**

ports 追加 `Port(name="rack_load", direction=OUT, quantity=RACK_LOAD)`；`calculate` outputs 追加 `"rack_load": mesh_result.rack_load`。`params`→CONFIG 已在 A3 完成。

- [ ] **Step 6: 运行确认通过**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/modules/test_helical_rack.py -v`
Expected: PASS

- [ ] **Step 7: 提交**

```bash
git add src/epsloadpath/schemas/inputs.py src/epsloadpath/schemas/outputs.py src/epsloadpath/modules/helical_rack.py src/epsloadpath/modules/helical_rack_block.py tests/modules/test_helical_rack.py
git commit -m "feat: emit rack_load with U/V/W mapping from pinion-rack mesh"
```

---

## Task B3: 轴承数据库 + 加载器

**Files:**
- Create: `src/epsloadpath/data/__init__.py`, `src/epsloadpath/data/bearings/__init__.py`
- Create: `src/epsloadpath/data/bearings/6205.json`, `NU205.json`, `_test_ball.json`
- Create: `src/epsloadpath/data/bearings/loader.py`
- Create: `src/epsloadpath/schemas/bearing_data.py`
- Test: `tests/data/test_bearing_loader.py`

**Interfaces:**
- Produces:
  - `BearingData(designation, type, C_dynamic_N, C0_static_N, X, X0, Y0, e_Y_table, limiting_speed_rpm, source, applicable_range, review_status, revision)`；`e_Y_table: list[EYRow]`，`EYRow(fa_over_c0, e, Y)`
  - `load_bearing(designation: str) -> BearingData`
  - `interpolate_e_Y(data: BearingData, fa_over_c0: float) -> tuple[float, float]`（表外钳制到端点，不外推；单点表直接返回该点；空表抛 `ValueError`）

- [ ] **Step 1: 写测试**

```python
# tests/data/test_bearing_loader.py
import pytest
from epsloadpath.data.bearings.loader import load_bearing, interpolate_e_Y

def test_load_known_bearing():
    d = load_bearing("_test_ball")
    assert d.C_dynamic_N == 10000
    assert d.type == "ball"
    assert d.review_status  # 元数据存在

def test_missing_bearing_raises():
    with pytest.raises(Exception):
        load_bearing("does_not_exist")

def test_interpolation_midpoint():
    d = load_bearing("_test_ball")  # 表: [{0.10,e0.30,Y1.5},{0.50,e0.40,Y1.0}]
    e, Y = interpolate_e_Y(d, 0.30)  # 中点
    assert e == pytest.approx(0.35)
    assert Y == pytest.approx(1.25)

def test_interpolation_clamps_below_and_above():
    d = load_bearing("_test_ball")
    e_lo, Y_lo = interpolate_e_Y(d, 0.01)   # 低于最小 → 钳到首行
    e_hi, Y_hi = interpolate_e_Y(d, 5.0)    # 高于最大 → 钳到末行
    assert (e_lo, Y_lo) == pytest.approx((0.30, 1.5))
    assert (e_hi, Y_hi) == pytest.approx((0.40, 1.0))

def test_single_point_table_returns_that_point():
    d = load_bearing("NU205")
    assert interpolate_e_Y(d, 0.5) == pytest.approx((10.0, 0.0))

def test_empty_table_raises_clear_error():
    d = load_bearing("_test_ball").model_copy(update={"e_Y_table": []})
    with pytest.raises(ValueError, match="e_Y_table"):
        interpolate_e_Y(d, 0.1)
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/data/test_bearing_loader.py -v`
Expected: FAIL

- [ ] **Step 3: schema**

```python
# src/epsloadpath/schemas/bearing_data.py
"""轴承参数库 schema。"""
from typing import Literal
from pydantic import BaseModel

class EYRow(BaseModel):
    fa_over_c0: float
    e: float
    Y: float

class BearingData(BaseModel):
    designation: str
    type: Literal["ball", "roller"]
    bore_mm: float
    C_dynamic_N: float
    C0_static_N: float
    X: float
    X0: float
    Y0: float
    e_Y_table: list[EYRow]
    limiting_speed_rpm: float
    source: str
    applicable_range: str
    review_status: str
    revision: str
```

- [ ] **Step 4: 合成测试型号 + 两个真实型号**

```json
// src/epsloadpath/data/bearings/_test_ball.json — 干净合成 fixture
{
  "designation": "_test_ball", "type": "ball", "bore_mm": 25,
  "C_dynamic_N": 10000, "C0_static_N": 10000,
  "X": 0.5, "X0": 0.6, "Y0": 0.5,
  "e_Y_table": [
    {"fa_over_c0": 0.10, "e": 0.30, "Y": 1.5},
    {"fa_over_c0": 0.50, "e": 0.40, "Y": 1.0}
  ],
  "limiting_speed_rpm": 14000,
  "source": "合成测试数据（非真实产品）", "applicable_range": "仅用于单元测试",
  "review_status": "test-fixture", "revision": "2026-07-03"
}
```
```json
// 6205.json — 深沟球（值需标注待审核）
{
  "designation": "6205", "type": "ball", "bore_mm": 25,
  "C_dynamic_N": 14800, "C0_static_N": 7800,
  "X": 0.56, "X0": 0.6, "Y0": 0.5,
  "e_Y_table": [
    {"fa_over_c0": 0.025, "e": 0.22, "Y": 2.0},
    {"fa_over_c0": 0.040, "e": 0.24, "Y": 1.8},
    {"fa_over_c0": 0.070, "e": 0.27, "Y": 1.6},
    {"fa_over_c0": 0.130, "e": 0.31, "Y": 1.4},
    {"fa_over_c0": 0.250, "e": 0.37, "Y": 1.2}
  ],
  "limiting_speed_rpm": 14000,
  "source": "SKF 通用样本（占位，需工程审核）", "applicable_range": "室温，纯径向/联合",
  "review_status": "draft", "revision": "2026-07-03"
}
```
```json
// NU205.json — 圆柱滚子（主要承径向, Y=0）
{
  "designation": "NU205", "type": "roller", "bore_mm": 25,
  "C_dynamic_N": 28600, "C0_static_N": 27000,
  "X": 1.0, "X0": 1.0, "Y0": 0.0,
  "e_Y_table": [{"fa_over_c0": 0.0, "e": 10.0, "Y": 0.0}],
  "limiting_speed_rpm": 15000,
  "source": "SKF 通用样本（占位，需工程审核）", "applicable_range": "纯径向", 
  "review_status": "draft", "revision": "2026-07-03"
}
```
（e=10 是让 `Fa/Fr ≤ e` 恒成立，圆柱滚子取 P=Fr。）

- [ ] **Step 5: loader**

```python
# src/epsloadpath/data/bearings/loader.py
"""轴承参数库加载与 e/Y 插值。"""
import json
from pathlib import Path
from epsloadpath.schemas.bearing_data import BearingData

_DATA_DIR = Path(__file__).parent

def load_bearing(designation: str) -> BearingData:
    """按型号读取轴承数据。"""
    path = _DATA_DIR / f"{designation}.json"
    if not path.exists():
        raise FileNotFoundError(f"未找到轴承型号: {designation}")
    return BearingData.model_validate_json(path.read_text(encoding="utf-8"))

def interpolate_e_Y(data: BearingData, fa_over_c0: float) -> tuple[float, float]:
    """按 Fa/C0 线性插值 e、Y；表外钳制到端点，不外推。"""
    rows = sorted(data.e_Y_table, key=lambda r: r.fa_over_c0)
    if not rows:
        raise ValueError(f"轴承 {data.designation} 的 e_Y_table 为空")
    if len(rows) == 1:
        return rows[0].e, rows[0].Y
    if fa_over_c0 <= rows[0].fa_over_c0:
        return rows[0].e, rows[0].Y
    if fa_over_c0 >= rows[-1].fa_over_c0:
        return rows[-1].e, rows[-1].Y
    for lo, hi in zip(rows, rows[1:]):
        if lo.fa_over_c0 <= fa_over_c0 <= hi.fa_over_c0:
            f = (fa_over_c0 - lo.fa_over_c0) / (hi.fa_over_c0 - lo.fa_over_c0)
            return lo.e + f * (hi.e - lo.e), lo.Y + f * (hi.Y - lo.Y)
    return rows[-1].e, rows[-1].Y  # 理论不可达
```

- [ ] **Step 6: 运行确认通过**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/data/test_bearing_loader.py -v`
Expected: PASS

- [ ] **Step 7: 提交**

```bash
git add src/epsloadpath/data tests/data src/epsloadpath/schemas/bearing_data.py
git commit -m "feat: add bearing parameter library and e/Y interpolation loader"
```

---

## Task B4: BearingBlock

**Files:**
- Create: `src/epsloadpath/modules/bearing.py`
- Test: `tests/modules/test_bearing.py`

**Interfaces:**
- Consumes: `BearingReaction`, `load_bearing`, `interpolate_e_Y`
- Produces: `BearingBlock(BlockBase)`；端口 IN `reaction`(BEARING_REACTION)/`speed_rpm`(SPEED)/`config`(CONFIG)，OUT `P_N`(FORCE)/`P0_N`(FORCE)/`S0`(SCALAR)/`L10_Mrev`(SCALAR)/`L10h`(SCALAR)/`checks`(DIAGNOSTIC)
- 公式：`Fr=√(Fy²+Fz²)`, `Fa=|Fx|`；`P0=max(Fr, X0·Fr+Y0·Fa)`, `S0=C0/P0`；`Fa/C0→(e,Y)`；`Fa/Fr≤e ⇒ P=Fr` 否则 `P=X·Fr+Y·Fa`；`L10=(C/P)^p`（ball p=3, roller p=10/3）；`L10h=1e6/(60n)·L10`

- [ ] **Step 1: 写手算基准测试**

```python
# tests/modules/test_bearing.py
import math, pytest
from epsloadpath.modules.bearing import BearingBlock
from epsloadpath.schemas.outputs import BearingReaction

def _run(fx, fy, fz, n=None):
    b = BearingBlock()
    inputs = {"reaction": BearingReaction(name="brg", force_x_N=fx, force_y_N=fy, force_z_N=fz),
              "config": {"designation": "_test_ball"}}
    if n is not None:
        inputs["speed_rpm"] = n
    return b.calculate(inputs).outputs

def test_pure_radial_ball():
    # _test_ball: C=C0=10000, Fr=1000, Fa=0 → P=1000, L10=(10)^3=1000 Mrev, S0=10
    out = _run(0.0, 0.0, 1000.0)
    assert out["P_N"] == pytest.approx(1000.0)
    assert out["L10_Mrev"] == pytest.approx(1000.0)
    assert out["S0"] == pytest.approx(10.0)

def test_combined_load_ball_crosses_e():
    # Fr=1000, Fa=1000 → Fa/C0=0.10 → e=0.30,Y=1.5; Fa/Fr=1>e
    # P=0.5*1000+1.5*1000=2000; L10=(10000/2000)^3=125; P0=max(1000,0.6*1000+0.5*1000)=1100; S0≈9.0909
    out = _run(1000.0, 0.0, 1000.0, n=1000.0)
    assert out["P_N"] == pytest.approx(2000.0)
    assert out["L10_Mrev"] == pytest.approx(125.0)
    assert out["L10h"] == pytest.approx(1e6/(60*1000)*125.0)  # ≈2083.33
    assert out["S0"] == pytest.approx(10000/1100)

def test_radial_resultant_uses_fy_fz():
    # Fy=600,Fz=800 → Fr=1000
    out = _run(0.0, 600.0, 800.0)
    assert out["P_N"] == pytest.approx(1000.0)

def test_overload_triggers_s0_warning():
    out = _run(0.0, 0.0, 20000.0)  # P=20000>C0 → S0<1
    assert out["S0"] < 1.0
    assert any("S0" in c or "静" in c for c in out["checks"].get("warnings", []))

def test_no_speed_no_l10h():
    out = _run(0.0, 0.0, 1000.0)  # 不给转速
    assert out["L10h"] is None
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/modules/test_bearing.py -v`
Expected: FAIL

- [ ] **Step 3: 实现 BearingBlock**

```python
# src/epsloadpath/modules/bearing.py
"""滚动轴承载荷/寿命模块。

公式来源: ISO 281（当量动载荷/基本额定寿命），SKF 静额定载荷。
假设条件: 忽略润滑/温度/污染修正（a1/aISO 后续扩展）。
适用工况: 静态/准静态。
坐标系: 反力 x=轴向, y/z=径向分量。
"""
import math
from typing import Any
from epsloadpath.core.block import BlockBase, BlockMeta, BlockResult
from epsloadpath.core.ports import Port, PortDirection, PhysicalQuantity
from epsloadpath.core.tracing import TraceStep
from epsloadpath.data.bearings.loader import load_bearing, interpolate_e_Y
from epsloadpath.schemas.outputs import BearingReaction

_P_EXP = {"ball": 3.0, "roller": 10.0 / 3.0}

class BearingBlock(BlockBase):
    """轴承 block — 消费支承反力，算当量载荷、静安全、L10 寿命。"""

    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="bearing", version="0.1", description="ISO 281/SKF 轴承载荷寿命")

    @property
    def ports(self) -> list[Port]:
        Q = PhysicalQuantity
        return [
            Port(name="reaction", direction=PortDirection.IN, quantity=Q.BEARING_REACTION),
            Port(name="speed_rpm", direction=PortDirection.IN, quantity=Q.SPEED),
            Port(name="config", direction=PortDirection.IN, quantity=Q.CONFIG),
            Port(name="P_N", direction=PortDirection.OUT, quantity=Q.FORCE),
            Port(name="P0_N", direction=PortDirection.OUT, quantity=Q.FORCE),
            Port(name="S0", direction=PortDirection.OUT, quantity=Q.SCALAR),
            Port(name="L10_Mrev", direction=PortDirection.OUT, quantity=Q.SCALAR),
            Port(name="L10h", direction=PortDirection.OUT, quantity=Q.SCALAR),
            Port(name="checks", direction=PortDirection.OUT, quantity=Q.DIAGNOSTIC),
        ]

    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        reaction: BearingReaction = inputs["reaction"]
        config: dict = inputs["config"]
        speed_rpm = inputs.get("speed_rpm")
        data = load_bearing(config["designation"])
        s0_min = config.get("s0_min", 1.0 if data.type == "ball" else 1.5)

        Fr = math.hypot(reaction.force_y_N, reaction.force_z_N)
        Fa = abs(reaction.force_x_N)
        C, C0 = data.C_dynamic_N, data.C0_static_N

        P0 = max(Fr, data.X0 * Fr + data.Y0 * Fa)
        S0 = C0 / P0 if P0 > 0 else math.inf

        fa_over_c0 = Fa / C0 if C0 > 0 else 0.0
        e, Y = interpolate_e_Y(data, fa_over_c0)
        if Fr <= 0:
            P = Fa * Y  # 纯轴向退化
        elif Fa / Fr <= e:
            P = Fr
        else:
            P = data.X * Fr + Y * Fa

        p = _P_EXP[data.type]
        L10_Mrev = (C / P) ** p if P > 0 else math.inf
        L10h = None
        if speed_rpm:
            L10h = 1e6 / (60.0 * speed_rpm) * L10_Mrev

        warnings: list[str] = []
        if S0 < s0_min:
            warnings.append(f"静安全 S0={S0:.2f} 低于阈值 {s0_min}")
        if speed_rpm and speed_rpm > data.limiting_speed_rpm:
            warnings.append(f"转速 {speed_rpm} 超极限 {data.limiting_speed_rpm}")

        return BlockResult(
            outputs={"P_N": P, "P0_N": P0, "S0": S0,
                     "L10_Mrev": L10_Mrev, "L10h": L10h,
                     "checks": {"warnings": warnings, "Fr_N": Fr, "Fa_N": Fa, "e": e}},
            assumptions=[f"ISO 281 当量载荷，{data.type}，来源 {data.source}",
                         "忽略润滑/温度/污染修正"],
            trace=[
                TraceStep(name="Fr_径向合力", expression="√(Fy²+Fz²)", value=Fr),
                TraceStep(name="Fa_轴向", expression="|Fx|", value=Fa),
                TraceStep(name="e_界限值", expression="插值(Fa/C0)", value=e),
                TraceStep(name="P_当量动载荷", expression="Fr 或 X·Fr+Y·Fa", value=P),
                TraceStep(name="P0_当量静载荷", expression="max(Fr, X0·Fr+Y0·Fa)", value=P0),
                TraceStep(name="S0_静安全", expression="C0/P0", value=S0),
                TraceStep(name="L10_Mrev", expression="(C/P)^p", value=L10_Mrev),
            ],
        )
```

- [ ] **Step 4: 运行确认通过**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/modules/test_bearing.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/modules/bearing.py tests/modules/test_bearing.py
git commit -m "feat: add BearingBlock with ISO 281 load/life model"
```

---

## Task B5: BeltDriveBlock

**Files:**
- Create: `src/epsloadpath/modules/belt_drive.py`
- Modify: `schemas/inputs.py`（BeltDriveInput/Config）、`schemas/outputs.py`（BeltDriveResult）
- Test: `tests/modules/test_belt_drive.py`

**Interfaces:**
- Produces: `BeltDriveBlock(CouplingBlock)`；IN `input_torque_Nm`(TORQUE)/`speed_rpm`(SPEED)/`config`(CONFIG)；OUT `output_torque_Nm`(TORQUE)/`tight_tension_N`(FORCE)/`slack_tension_N`(FORCE)/`driver_shaft_load`(SHAFT_LOAD)/`driven_shaft_load`(SHAFT_LOAD)/`checks`(DIAGNOSTIC)
- 公式：`Ft=2T/d_driver`；`T2=Ft/(e^{μθ}-1)`，`T1=T2·e^{μθ}`；`T_out=Ft·(d_driven/2)·η`；轴载 `S=T1+T2`（径向）。本轮没有输入初始预紧力，因此不判定真实打滑；仅在 `μθ` 很小导致所需张力异常放大时给摩擦裕度警告。

- [ ] **Step 1: 写手算基准测试**

```python
# tests/modules/test_belt_drive.py
import math, pytest
from epsloadpath.modules.belt_drive import BeltDriveBlock

def test_capstan_tensions_and_output():
    b = BeltDriveBlock()
    cfg = {"driver_pitch_diameter_mm": 100.0, "driven_pitch_diameter_mm": 200.0,
           "wrap_angle_deg": 180.0, "friction_coefficient": 0.3,
           "transmission_efficiency": 0.95,
           "driver_mesh_position_x_mm": 30.0, "driven_mesh_position_x_mm": 40.0}
    out = b.calculate({"input_torque_Nm": 10.0, "config": cfg}).outputs
    # Ft=200; e^{0.3π}=2.5663; T2=127.687; T1=327.687; Tout=19.0; S=455.374
    assert out["tight_tension_N"] == pytest.approx(327.687, abs=1e-2)
    assert out["slack_tension_N"] == pytest.approx(127.687, abs=1e-2)
    assert out["output_torque_Nm"] == pytest.approx(19.0, abs=1e-3)
    assert out["driver_shaft_load"].force_z_N == pytest.approx(455.374, abs=1e-2)
    assert out["driven_shaft_load"].force_z_N == pytest.approx(455.374, abs=1e-2)
    # T1 - T2 == Ft
    assert out["tight_tension_N"] - out["slack_tension_N"] == pytest.approx(200.0, abs=1e-2)

def test_low_friction_margin_warns():
    b = BeltDriveBlock()
    cfg = {"driver_pitch_diameter_mm": 100.0, "driven_pitch_diameter_mm": 100.0,
           "wrap_angle_deg": 1.0, "friction_coefficient": 0.01,  # μθ→0 使 T2 极大但仍>0
           "transmission_efficiency": 1.0,
           "driver_mesh_position_x_mm": 0.0, "driven_mesh_position_x_mm": 0.0}
    out = b.calculate({"input_torque_Nm": 10.0, "config": cfg}).outputs
    assert out["slack_tension_N"] > 0  # capstan 联立下恒 >0
    assert out["checks"]["warnings"]
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/modules/test_belt_drive.py -v`
Expected: FAIL

- [ ] **Step 3: schema**

```python
# schemas/inputs.py 追加
class BeltDriveConfig(BaseModel):
    driver_pitch_diameter_mm: float = Field(gt=0)
    driven_pitch_diameter_mm: float = Field(gt=0)
    wrap_angle_deg: float = Field(gt=0)
    friction_coefficient: float = Field(gt=0)
    transmission_efficiency: float = Field(gt=0, le=1)
    driver_mesh_position_x_mm: float = 0.0
    driven_mesh_position_x_mm: float = 0.0
```
```python
# schemas/outputs.py 追加
class BeltDriveResult(BaseModel):
    output_torque_Nm: float
    tight_tension_N: float
    slack_tension_N: float
    driver_shaft_load: ShaftLoad
    driven_shaft_load: ShaftLoad
    assumptions: list[str] = Field(default_factory=list)
    trace: list[TraceStep] = Field(default_factory=list)
```

- [ ] **Step 4: 实现 BeltDriveBlock**

```python
# src/epsloadpath/modules/belt_drive.py
"""皮带带轮传动模块。

公式来源: Euler/capstan 带摩擦（T1/T2 = e^{μθ}），Niemann Band 2。
假设条件: 刚性带轮，忽略带质量/离心力/滑差；平行轴无轴向；带段近似平行故轴载取 T1+T2。
适用工况: 静态/准静态。
"""
import math
from typing import Any
from epsloadpath.core.coupling import CouplingBlock
from epsloadpath.core.block import BlockMeta, BlockResult
from epsloadpath.core.ports import Port, PortDirection, PhysicalQuantity
from epsloadpath.core.tracing import TraceStep
from epsloadpath.schemas.inputs import BeltDriveConfig, ShaftLoad

class BeltDriveBlock(CouplingBlock):
    """皮带带轮耦合块 — 输出两带轮轴载 + 下游扭矩。"""

    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="belt_drive", version="0.1", description="Euler capstan 带传动")

    @property
    def ports(self) -> list[Port]:
        Q = PhysicalQuantity
        return [
            Port(name="input_torque_Nm", direction=PortDirection.IN, quantity=Q.TORQUE),
            Port(name="speed_rpm", direction=PortDirection.IN, quantity=Q.SPEED),
            Port(name="config", direction=PortDirection.IN, quantity=Q.CONFIG),
            Port(name="output_torque_Nm", direction=PortDirection.OUT, quantity=Q.TORQUE),
            Port(name="tight_tension_N", direction=PortDirection.OUT, quantity=Q.FORCE),
            Port(name="slack_tension_N", direction=PortDirection.OUT, quantity=Q.FORCE),
            Port(name="driver_shaft_load", direction=PortDirection.OUT, quantity=Q.SHAFT_LOAD),
            Port(name="driven_shaft_load", direction=PortDirection.OUT, quantity=Q.SHAFT_LOAD),
            Port(name="checks", direction=PortDirection.OUT, quantity=Q.DIAGNOSTIC),
        ]

    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        T_in = inputs["input_torque_Nm"]
        cfg = BeltDriveConfig(**inputs["config"])
        d1 = cfg.driver_pitch_diameter_mm / 1000.0
        d2 = cfg.driven_pitch_diameter_mm / 1000.0
        theta = math.radians(cfg.wrap_angle_deg)
        mu = cfg.friction_coefficient
        eta = cfg.transmission_efficiency

        Ft = 2.0 * T_in / d1
        ex = math.exp(mu * theta)
        T2 = Ft / (ex - 1.0)
        T1 = T2 * ex
        T_out = Ft * (d2 / 2.0) * eta
        S = T1 + T2

        driver_load = ShaftLoad(name="belt_driver", position_x_mm=cfg.driver_mesh_position_x_mm,
                                force_x_N=0.0, force_y_N=0.0, force_z_N=S)
        driven_load = ShaftLoad(name="belt_driven", position_x_mm=cfg.driven_mesh_position_x_mm,
                                force_x_N=0.0, force_y_N=0.0, force_z_N=S)
        mu_theta = mu * theta
        warnings = []
        if mu_theta < 0.05:
            warnings.append(f"摩擦包角 μθ={mu_theta:.4f} 很小，所需初始张力可能异常偏大")

        return BlockResult(
            outputs={"output_torque_Nm": T_out, "tight_tension_N": T1, "slack_tension_N": T2,
                     "driver_shaft_load": driver_load, "driven_shaft_load": driven_load,
                     "checks": {"warnings": warnings, "belt_pull_N": S, "mu_theta": mu_theta}},
            assumptions=["Euler capstan 摩擦", "刚性带轮，忽略带质量/离心/滑差",
                         "平行轴无轴向，轴载=T1+T2"],
            trace=[
                TraceStep(name="Ft_有效切向力", expression="2·T/d_driver", value=Ft),
                TraceStep(name="exp_μθ", expression="e^{μθ}", value=ex),
                TraceStep(name="T1_紧边", expression="T2·e^{μθ}", value=T1),
                TraceStep(name="T2_松边", expression="Ft/(e^{μθ}-1)", value=T2),
                TraceStep(name="T_out_输出扭矩", expression="Ft·d_driven/2·η", value=T_out),
                TraceStep(name="S_带拉力轴载", expression="T1+T2", value=S),
            ],
        )
```

- [ ] **Step 5: 运行确认通过**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/modules/test_belt_drive.py -v`
Expected: PASS

- [ ] **Step 6: 提交**

```bash
git add src/epsloadpath/modules/belt_drive.py src/epsloadpath/schemas/inputs.py src/epsloadpath/schemas/outputs.py tests/modules/test_belt_drive.py
git commit -m "feat: add BeltDriveBlock with capstan tension model"
```

---

## Task B6: BushingBlock

**Files:**
- Create: `src/epsloadpath/modules/bushing.py`
- Modify: `schemas/inputs.py`（BushingConfig, BushingDisplacement）、`schemas/outputs.py`（Force3D 若无则加）
- Test: `tests/modules/test_bushing.py`

**Interfaces:**
- Produces: `BushingBlock(BlockBase)`；IN `displacement`(DISPLACEMENT)/`config`(CONFIG)；OUT `reaction`(FORCE_3D)/`checks`(DIAGNOSTIC)
- 公式：`F_i = k_i·δ_i (+F0_i)`

- [ ] **Step 1: 写测试**

```python
# tests/modules/test_bushing.py
import pytest
from epsloadpath.modules.bushing import BushingBlock

def test_linear_stiffness_radial_and_axial():
    b = BushingBlock()
    cfg = {"k_axial_N_per_mm": 50.0, "k_radial_N_per_mm": 100.0, "max_displacement_mm": 5.0}
    disp = {"dx_mm": 1.0, "dy_mm": 0.0, "dz_mm": 2.0}
    out = b.calculate({"displacement": disp, "config": cfg}).outputs
    assert out["reaction"].force_x_N == pytest.approx(50.0)   # 50*1
    assert out["reaction"].force_z_N == pytest.approx(200.0)  # 100*2

def test_preload_added():
    b = BushingBlock()
    cfg = {"k_axial_N_per_mm": 50.0, "k_radial_N_per_mm": 100.0,
           "max_displacement_mm": 5.0, "preload_z_N": 300.0}
    out = b.calculate({"displacement": {"dx_mm": 0, "dy_mm": 0, "dz_mm": 1.0}, "config": cfg}).outputs
    assert out["reaction"].force_z_N == pytest.approx(400.0)  # 100*1 + 300

def test_over_linear_range_warns():
    b = BushingBlock()
    cfg = {"k_axial_N_per_mm": 50.0, "k_radial_N_per_mm": 100.0, "max_displacement_mm": 1.0}
    out = b.calculate({"displacement": {"dx_mm": 0, "dy_mm": 0, "dz_mm": 3.0}, "config": cfg}).outputs
    assert out["checks"]["warnings"]
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/modules/test_bushing.py -v`
Expected: FAIL

- [ ] **Step 3: schema**（`Force3D` 复用或新增）

```python
# schemas/outputs.py 追加（若无通用三维力）
class Force3D(BaseModel):
    force_x_N: float
    force_y_N: float
    force_z_N: float
```
```python
# schemas/inputs.py 追加
class BushingDisplacement(BaseModel):
    dx_mm: float
    dy_mm: float
    dz_mm: float


class BushingConfig(BaseModel):
    k_axial_N_per_mm: float = Field(ge=0)
    k_radial_N_per_mm: float = Field(ge=0)
    max_displacement_mm: float = Field(gt=0)
    preload_x_N: float = 0.0
    preload_y_N: float = 0.0
    preload_z_N: float = 0.0
```

- [ ] **Step 4: 实现 BushingBlock**

```python
# src/epsloadpath/modules/bushing.py
"""衬套模块 — 线性刚度弹性支承。

公式来源: 线性弹性 F=k·δ。
假设条件: 轴向/径向刚度解耦，无迟滞/阻尼（静态）。
坐标系: x=轴向, y/z=径向。
"""
import math
from typing import Any
from epsloadpath.core.block import BlockBase, BlockMeta, BlockResult
from epsloadpath.core.ports import Port, PortDirection, PhysicalQuantity
from epsloadpath.core.tracing import TraceStep
from epsloadpath.schemas.inputs import BushingConfig, BushingDisplacement
from epsloadpath.schemas.outputs import Force3D

class BushingBlock(BlockBase):
    """衬套 block — 位移 → 反力。"""

    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="bushing", version="0.1", description="线性刚度弹性衬套")

    @property
    def ports(self) -> list[Port]:
        Q = PhysicalQuantity
        return [
            Port(name="displacement", direction=PortDirection.IN, quantity=Q.DISPLACEMENT),
            Port(name="config", direction=PortDirection.IN, quantity=Q.CONFIG),
            Port(name="reaction", direction=PortDirection.OUT, quantity=Q.FORCE_3D),
            Port(name="checks", direction=PortDirection.OUT, quantity=Q.DIAGNOSTIC),
        ]

    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        cfg = BushingConfig(**inputs["config"])
        d = inputs["displacement"]
        disp = d if isinstance(d, BushingDisplacement) else BushingDisplacement(**d)
        dx, dy, dz = disp.dx_mm, disp.dy_mm, disp.dz_mm
        Fx = cfg.k_axial_N_per_mm * dx + cfg.preload_x_N
        Fy = cfg.k_radial_N_per_mm * dy + cfg.preload_y_N
        Fz = cfg.k_radial_N_per_mm * dz + cfg.preload_z_N
        mag = math.sqrt(dx * dx + dy * dy + dz * dz)
        warnings = [f"位移 {mag:.3f}mm 超线性区 {cfg.max_displacement_mm}mm"] if mag > cfg.max_displacement_mm else []
        return BlockResult(
            outputs={"reaction": Force3D(force_x_N=Fx, force_y_N=Fy, force_z_N=Fz),
                     "checks": {"warnings": warnings, "displacement_mm": mag}},
            assumptions=["线性弹性 F=k·δ", "轴向/径向解耦，无迟滞阻尼"],
            trace=[
                TraceStep(name="Fx", expression="k_a·dx+F0x", value=Fx),
                TraceStep(name="Fy", expression="k_r·dy+F0y", value=Fy),
                TraceStep(name="Fz", expression="k_r·dz+F0z", value=Fz),
            ],
        )
```

- [ ] **Step 5: 运行确认通过**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/modules/test_bushing.py -v`
Expected: PASS

- [ ] **Step 6: 提交**

```bash
git add src/epsloadpath/modules/bushing.py src/epsloadpath/schemas/inputs.py src/epsloadpath/schemas/outputs.py tests/modules/test_bushing.py
git commit -m "feat: add BushingBlock with linear stiffness model"
```

---

## Task B7: RackBlock

**Files:**
- Create: `src/epsloadpath/modules/rack.py`
- Create: `src/epsloadpath/assemblies/rack_support.py`（复用径向反力数学）
- Modify: `schemas/inputs.py`（RackConfig）、`schemas/outputs.py`（RackSupportReaction, RackSolveResult）
- Test: `tests/modules/test_rack.py`

**Interfaces:**
- Consumes: `RackLoad`（Task B2）
- Produces: `RackBlock(BlockBase)`；IN `loads`(RACK_LOAD, merge_as_list)/`road_load_N`(FORCE)/`config`(CONFIG)；OUT `net_travel_force_N`(FORCE)/`support_1_reaction`(FORCE_3D)/`support_2_reaction`(FORCE_3D)/`tie_rod_left_N`(FORCE)/`tie_rod_right_N`(FORCE)/`checks`(DIAGNOSTIC)
- 数学：U 叠加；V/W 用两支承矩平衡（同 `shaft_support._solve_radial_reactions`）

- [ ] **Step 1: 写手算基准测试**

```python
# tests/modules/test_rack.py
import pytest
from epsloadpath.modules.rack import RackBlock
from epsloadpath.schemas.inputs import RackConfig, RackLoad

def _cfg():
    return {"support_1_position_u_mm": 0.0, "support_2_position_u_mm": 300.0,
            "tie_rod_left_position_u_mm": -50.0, "tie_rod_right_position_u_mm": 350.0,
            "tie_rod_split": 0.5}

def test_travel_superposition_two_pinions():
    b = RackBlock()
    loads = [RackLoad(name="input", position_u_mm=50.0, force_u_N=1000.0, force_v_N=0.0, force_w_N=500.0),
             RackLoad(name="assist", position_u_mm=250.0, force_u_N=3000.0, force_v_N=0.0, force_w_N=800.0)]
    out = b.calculate({"loads": loads, "config": _cfg()}).outputs
    assert out["net_travel_force_N"] == pytest.approx(4000.0)   # 1000+3000
    assert out["tie_rod_left_N"] == pytest.approx(2000.0)
    assert out["tie_rod_right_N"] == pytest.approx(2000.0)

def test_w_support_reactions_balance():
    b = RackBlock()
    loads = [RackLoad(name="input", position_u_mm=50.0, force_u_N=0.0, force_v_N=0.0, force_w_N=500.0),
             RackLoad(name="assist", position_u_mm=250.0, force_u_N=0.0, force_v_N=0.0, force_w_N=800.0)]
    out = b.calculate({"loads": loads, "config": _cfg()}).outputs
    # 支承1@0, 支承2@300; totW=1300, mom=500*50+800*250=225000; R2=-750, R1=-550
    assert out["support_2_reaction"].force_z_N == pytest.approx(-750.0)
    assert out["support_1_reaction"].force_z_N == pytest.approx(-550.0)
    # ΣF、ΣM 残差≈0
    assert abs(out["checks"]["residual_force_w_N"]) < 1e-6
    assert abs(out["checks"]["residual_moment_w_Nmm"]) < 1e-6

def test_support_positions_must_not_coincide():
    with pytest.raises(ValueError, match="不能重合"):
        RackConfig(support_1_position_u_mm=0.0, support_2_position_u_mm=0.0)
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/modules/test_rack.py -v`
Expected: FAIL

- [ ] **Step 3: rack_support 反力数学**

```python
# src/epsloadpath/assemblies/rack_support.py
"""齿条两支承 V/W 向反力求解（与轴 shaft_support 同构）。"""
from epsloadpath.schemas.inputs import RackLoad

def solve_two_support_reaction(
    x1_mm: float, x2_mm: float, loads: list[RackLoad], field_name: str
) -> tuple[float, float, float, float]:
    """对支承1取矩解两支承反力。返回 (R1, R2, residual_F, residual_M)。"""
    span = x2_mm - x1_mm
    if span == 0:
        raise ValueError("齿条支承位置不能重合")
    total_F = sum(getattr(l, field_name) for l in loads)
    total_M = sum(getattr(l, field_name) * (l.position_u_mm - x1_mm) for l in loads)
    R2 = -total_M / span
    R1 = -total_F - R2
    residual_F = R1 + R2 + total_F
    residual_M = R2 * span + total_M
    return R1, R2, residual_F, residual_M
```

- [ ] **Step 4: 实现 RackBlock**

```python
# src/epsloadpath/modules/rack.py
"""齿条模块 — 平动体，汇集多路小齿轮载荷解支承反力。

假设条件: 刚性齿条，纯 1D 行程，垂直双支承反力，静力平衡。
坐标系: U=行程, V=侧向, W=分离。
"""
from typing import Any
from epsloadpath.core.block import BlockBase, BlockMeta, BlockResult
from epsloadpath.core.ports import Port, PortDirection, PhysicalQuantity
from epsloadpath.core.tracing import TraceStep
from epsloadpath.assemblies.rack_support import solve_two_support_reaction
from epsloadpath.schemas.inputs import RackConfig, RackLoad
from epsloadpath.schemas.outputs import Force3D

class RackBlock(BlockBase):
    """齿条 block — 平动体。"""

    @property
    def meta(self) -> BlockMeta:
        return BlockMeta(name="rack", version="0.1", description="双支承刚性齿条平动体")

    @property
    def ports(self) -> list[Port]:
        Q = PhysicalQuantity
        return [
            Port(name="loads", direction=PortDirection.IN, quantity=Q.RACK_LOAD),
            Port(name="road_load_N", direction=PortDirection.IN, quantity=Q.FORCE),
            Port(name="config", direction=PortDirection.IN, quantity=Q.CONFIG),
            Port(name="net_travel_force_N", direction=PortDirection.OUT, quantity=Q.FORCE),
            Port(name="support_1_reaction", direction=PortDirection.OUT, quantity=Q.FORCE_3D),
            Port(name="support_2_reaction", direction=PortDirection.OUT, quantity=Q.FORCE_3D),
            Port(name="tie_rod_left_N", direction=PortDirection.OUT, quantity=Q.FORCE),
            Port(name="tie_rod_right_N", direction=PortDirection.OUT, quantity=Q.FORCE),
            Port(name="checks", direction=PortDirection.OUT, quantity=Q.DIAGNOSTIC),
        ]

    def calculate(self, inputs: dict[str, Any]) -> BlockResult:
        loads: list[RackLoad] = inputs["loads"]
        cfg = RackConfig(**inputs["config"])
        road_load = inputs.get("road_load_N")

        net_u = sum(l.force_u_N for l in loads)
        tie_left = net_u * cfg.tie_rod_split
        tie_right = net_u * (1.0 - cfg.tie_rod_split)

        x1, x2 = cfg.support_1_position_u_mm, cfg.support_2_position_u_mm
        R1v, R2v, resFv, resMv = solve_two_support_reaction(x1, x2, loads, "force_v_N")
        R1w, R2w, resFw, resMw = solve_two_support_reaction(x1, x2, loads, "force_w_N")

        checks = {
            "residual_force_v_N": resFv, "residual_moment_v_Nmm": resMv,
            "residual_force_w_N": resFw, "residual_moment_w_Nmm": resMw,
        }
        if road_load is not None:
            checks["residual_travel_N"] = net_u - road_load

        return BlockResult(
            outputs={
                "net_travel_force_N": net_u,
                "support_1_reaction": Force3D(force_x_N=0.0, force_y_N=R1v, force_z_N=R1w),
                "support_2_reaction": Force3D(force_x_N=0.0, force_y_N=R2v, force_z_N=R2w),
                "tie_rod_left_N": tie_left, "tie_rod_right_N": tie_right,
                "checks": checks,
            },
            assumptions=["刚性齿条 1D 行程", "垂直双支承反力", "静力平衡"],
            trace=[
                TraceStep(name="net_travel_力叠加", expression="Σforce_u", value=net_u),
                TraceStep(name="R1w_支承1分离反力", expression="ΣMw=0", value=R1w),
                TraceStep(name="R2w_支承2分离反力", expression="ΣMw=0", value=R2w),
            ],
        )
```
```python
# schemas/inputs.py 追加
# 同步把 inputs.py 顶部 import 改为:
# from pydantic import BaseModel, Field, field_validator, model_validator
class RackConfig(BaseModel):
    support_1_position_u_mm: float
    support_2_position_u_mm: float
    tie_rod_left_position_u_mm: float = 0.0
    tie_rod_right_position_u_mm: float = 0.0
    tie_rod_split: float = Field(default=0.5, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_support_span(self) -> "RackConfig":
        if self.support_1_position_u_mm == self.support_2_position_u_mm:
            raise ValueError("齿条支承位置不能重合")
        return self
```

- [ ] **Step 5: 运行确认通过**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/modules/test_rack.py -v`
Expected: PASS

- [ ] **Step 6: 提交**

```bash
git add src/epsloadpath/modules/rack.py src/epsloadpath/assemblies/rack_support.py src/epsloadpath/schemas/inputs.py src/epsloadpath/schemas/outputs.py tests/modules/test_rack.py
git commit -m "feat: add RackBlock translational body with two-support reactions"
```

---

**Phase B 检查点**：`PYTHONPATH=src "$TEST_PY" -m pytest tests/ -v` 全绿；四个新块 + 数据库 + 齿条啮合升级完成。用户验收后进入 Phase C。

---

# Phase C · 双小齿轮装配

> **先建共享测试 fixture**（`tests/conftest.py`），供 C1/C2/D1 复用，避免各测试重复字面量：
>
> ```python
> # tests/conftest.py 追加
> import pytest
> from epsloadpath.schemas.dual_pinion import DualPinionInput
> from epsloadpath.schemas.inputs import (
>     HelicalPinionRackInput, WormGearMeshInput, TwoBearingSupportConfig,
>     BearingSpec, SupportArrangement, RackConfig)
>
> @pytest.fixture
> def minimal_dual_pinion_input():
>     worm = WormGearMeshInput(
>         torque_input_Nm=10.0, worm_pitch_diameter_mm=20.0, wheel_pitch_diameter_mm=100.0,
>         lead_angle_deg=15.0, normal_pressure_angle_deg=20.0, mesh_efficiency=0.8,
>         worm_mesh_position_x_mm=50.0, wheel_mesh_position_x_mm=10.0)
>     # torque_input_Nm 为占位（真实扭矩由 graph 连线注入，config 会 pop 掉它）
>     assist = HelicalPinionRackInput(
>         torque_input_Nm=0.0, pinion_pitch_diameter_mm=50.0, helix_angle_deg=20.0,
>         transverse_pressure_angle_deg=25.0, mesh_efficiency=0.9,
>         mesh_position_x_mm=90.0, rack_mesh_position_u_mm=250.0)
>     inp_pinion = HelicalPinionRackInput(
>         torque_input_Nm=0.0, pinion_pitch_diameter_mm=50.0, helix_angle_deg=20.0,
>         transverse_pressure_angle_deg=25.0, mesh_efficiency=0.9,
>         mesh_position_x_mm=90.0, rack_mesh_position_u_mm=50.0)
>     def support(l, r):
>         return TwoBearingSupportConfig(
>             left_bearing=BearingSpec(name="L", position_x_mm=l),
>             right_bearing=BearingSpec(name="R", position_x_mm=r),
>             arrangement=SupportArrangement.LOCATING_FLOATING_LR)
>     return DualPinionInput(
>         driver_input_torque_Nm=5.0,
>         input_pinion=inp_pinion, input_pinion_support=support(0.0, 100.0),
>         motor_torque_Nm=10.0, motor_speed_rpm=1500.0,
>         worm_mesh=worm, worm_support=support(0.0, 100.0),
>         assist_pinion=assist, wheel_support=support(30.0, 120.0),
>         rack=RackConfig(support_1_position_u_mm=0.0, support_2_position_u_mm=300.0,
>                         tie_rod_left_position_u_mm=-50.0, tie_rod_right_position_u_mm=350.0,
>                         tie_rod_split=0.5))
> ```

## Task C1: DualPinion schemas

**Files:**
- Create: `src/epsloadpath/schemas/dual_pinion.py`（DualPinionInput / DualPinionResult）
- Test: `tests/schemas/test_dual_pinion.py`

**Interfaces:**
- Produces: `DualPinionInput`（含 driver 输入扭矩、两路 pinion-rack 参数、worm 参数、各轴支承、rack 配置）；`DualPinionResult`（各块结果聚合，复用既有 `*Result` + `RackSolveResult`）

- [ ] **Step 1: 写 schema 构造测试**

```python
# tests/schemas/test_dual_pinion.py
def test_dual_pinion_input_constructs(minimal_dual_pinion_input):
    assert minimal_dual_pinion_input.driver_input_torque_Nm > 0
    assert minimal_dual_pinion_input.assist_pinion.rack_mesh_position_u_mm == 250.0
```
（复用 Phase C 开头的 `minimal_dual_pinion_input` conftest fixture。）

- [ ] **Step 2-4: 实现 schema（组合既有 Input 模型）+ 跑通 + 提交**

```python
# src/epsloadpath/schemas/dual_pinion.py 结构
class DualPinionInput(BaseModel):
    driver_input_torque_Nm: float
    input_pinion: HelicalPinionRackInput      # 输入小齿轮啮合
    input_pinion_support: TwoBearingSupportConfig
    motor_torque_Nm: float
    motor_speed_rpm: float = 0.0
    worm_mesh: WormGearMeshInput
    worm_support: TwoBearingSupportConfig
    assist_pinion: HelicalPinionRackInput      # 助力小齿轮啮合
    wheel_support: TwoBearingSupportConfig
    rack: RackConfig
```
`DualPinionResult` 聚合：`worm_mesh`, `input_pinion_mesh`, `assist_pinion_mesh`（HelicalPinionRackResult）、`worm_support`/`wheel_support`/`input_pinion_support`（SupportSolveResult）、`rack`（RackSolveResult/RackBlock outputs）。

```bash
git add src/epsloadpath/schemas/dual_pinion.py tests/schemas/test_dual_pinion.py
git commit -m "feat: add dual-pinion assembly schemas"
```

---

## Task C2: dual_pinion_graph 装配 + 装配级回归

**Files:**
- Create: `src/epsloadpath/assemblies/dual_pinion_graph.py`
- Test: `tests/assemblies/test_dual_pinion_assembly.py`

**Interfaces:**
- Consumes: 全部块 + `AssemblyGraph`
- Produces: `build_dual_pinion_graph(inp: DualPinionInput) -> dict[str, BlockResult]`；block id：`driver_input`, `input_pinion_mesh`, `input_pinion_shaft`, `motor`, `worm_mesh`, `worm_shaft`, `wheel_shaft`, `assist_pinion_mesh`, `rack`

- [ ] **Step 1: 写装配回归测试**

```python
# tests/assemblies/test_dual_pinion_assembly.py
import pytest
from epsloadpath.assemblies.dual_pinion_graph import build_dual_pinion_graph
from epsloadpath.schemas.dual_pinion import DualPinionInput

def test_rack_superposes_two_pinion_thrusts(minimal_dual_pinion_input):
    results = build_dual_pinion_graph(minimal_dual_pinion_input)
    rack = results["rack"].outputs
    input_u = results["input_pinion_mesh"].outputs["rack_load"].force_u_N
    assist_u = results["assist_pinion_mesh"].outputs["rack_load"].force_u_N
    assert rack["net_travel_force_N"] == pytest.approx(input_u + assist_u)

def test_rack_w_reactions_balance(minimal_dual_pinion_input):
    results = build_dual_pinion_graph(minimal_dual_pinion_input)
    checks = results["rack"].outputs["checks"]
    assert abs(checks["residual_force_w_N"]) < 1e-6
    assert abs(checks["residual_moment_w_Nmm"]) < 1e-6

def test_wheel_shaft_carries_worm_and_assist(minimal_dual_pinion_input):
    results = build_dual_pinion_graph(minimal_dual_pinion_input)
    assert "wheel_shaft" in results  # 同时承载 worm.wheel_load + assist.shaft_load
```

- [ ] **Step 2: 运行确认失败**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/assemblies/test_dual_pinion_assembly.py -v`
Expected: FAIL

- [ ] **Step 3: 实现装配图**

按 §7 拓扑用 `AssemblyGraph` 组装（参考既有 `stage1_graph.py` 写法）：
- `add_block` 九个块（`driver_input`/`motor` 用 `MotorBlock`；两路 pinion 用 `HelicalRackBlock`；`rack` 用 `RackBlock`）
- 连接（均经 A2 端口校验）：
  - `driver_input.output_torque_Nm → input_pinion_mesh.input_torque_Nm`
  - `input_pinion_mesh.shaft_load → input_pinion_shaft.loads`(merge)
  - `input_pinion_mesh.rack_load → rack.loads`(merge)
  - `motor.output_torque_Nm → worm_mesh.input_torque_Nm`
  - `worm_mesh.output_torque_Nm → assist_pinion_mesh.input_torque_Nm`
  - `worm_mesh.worm_shaft_load → worm_shaft.loads`(merge)
  - `worm_mesh.wheel_shaft_load → wheel_shaft.loads`(merge)
  - `assist_pinion_mesh.shaft_load → wheel_shaft.loads`(merge)
  - `assist_pinion_mesh.rack_load → rack.loads`(merge)
- `set_input` 从 `DualPinionInput` 填各静态输入（config 走 CONFIG 端口）
- **关键**：pinion/worm 的 `params` config 必须 `pop("torque_input_Nm")`（镜像既有 `build_stage1_static_inputs` §topology_interaction.py:210-213）——否则 mesh 块 `calculate` 里 `HelicalPinionRackInput(torque_input_Nm=torque, **params)` 会因重复关键字报错。用 `inp.assist_pinion.model_dump(mode="json")` 后 `pop` 掉 torque。

- [ ] **Step 4: 运行确认通过**

Run: `PYTHONPATH=src "$TEST_PY" -m pytest tests/assemblies/test_dual_pinion_assembly.py -v`
Expected: PASS

- [ ] **Step 5: 提交**

```bash
git add src/epsloadpath/assemblies/dual_pinion_graph.py tests/assemblies/test_dual_pinion_assembly.py tests/conftest.py
git commit -m "feat: build dual-pinion shared-rack assembly graph"
```

---

## Task C3（可选增量）: 轴承寿命接入装配

**Files:** Modify `dual_pinion_graph.py`, Test 追加

- [ ] 在各轴 `*_reaction` 输出后接 `BearingBlock`（`brg_input_U/L`, `brg_worm_L/R`, `brg_wheel_L/R`），config 用 `_test_ball` 或 `6205`，speed 用相应转速；断言 `L10h`/`S0` 存在。提交 `feat: wire bearing life blocks into dual-pinion assembly`。

**Phase C 检查点**：全量 `pytest` 绿，双小齿轮装配可执行、叠加与平衡通过。用户验收后进入 Phase D。

---

# Phase D · Stage1 拓扑 UI 更新（回归风险最高，单独隔离）

> 遵守 `docs/reports/_agent-memory.md` 教训：真相源单一、background close 排除 `[data-node]`/`.topology-popup`、watch 去重用完整语义路径、画布 `overflow-x:auto`、坐标改动先落几何约束测试。

## Task D1: topology_interaction 迁移到 DualPinionResult

**Files:**
- Modify: `src/epsloadpath/ui/topology_interaction.py`
- Modify: `src/epsloadpath/ui/viewmodels.py`（若持有 Stage1Result 真相源）
- Test: `tests/ui/test_topology_interaction.py`（改）

**Interfaces:**
- Produces: `build_dual_pinion_block_results(inp: DualPinionInput, result: DualPinionResult) -> dict[str, BlockResult]` 覆盖新 block id（`input_pinion_mesh`, `input_pinion_shaft`, `rack` 等）；`POPUP_BLOCKS`/`DETAIL_BLOCKS`/`BLOCK_TITLES`/`POPUP_ANCHORS` 扩充

- [ ] **Step 1: 写测试**（镜像既有 `build_stage1_block_results` 测试）

```python
# tests/ui/test_topology_interaction.py 追加
def test_dual_pinion_block_results_cover_new_ids(minimal_dual_pinion_input):
    from epsloadpath.ui.topology_interaction import (
        build_dual_pinion_result, build_dual_pinion_block_results)
    result = build_dual_pinion_result(minimal_dual_pinion_input)  # 装配→DualPinionResult 适配
    results = build_dual_pinion_block_results(minimal_dual_pinion_input, result)
    for bid in ["input_pinion_mesh", "input_pinion_shaft", "rack", "assist_pinion_mesh"]:
        assert bid in results
    assert "net_travel_force_N" in results["rack"].outputs
```

> `build_dual_pinion_result(inp)` 是本任务新增的适配函数：调用 `build_dual_pinion_graph(inp)`，把各 block 结果映射进 `DualPinionResult`。若选择让 UI 直接消费 `dict[str, BlockResult]`（跳过 `DualPinionResult` 中间层），删除该函数并让测试直接用装配结果字典。

- [ ] **Step 2-4:** 实现映射（镜像现有 `build_stage1_block_results` §topology_interaction.py:104-201 的结构，把 `Stage1Result` 字段换成 `DualPinionResult`，新增 rack 的 `net_travel_force_N`/支承反力行）；跑通；`rack` 加入 `DETAIL_BLOCKS`，`input_pinion_*` 加入相应集合并给 `POPUP_ANCHORS` 坐标。

- [ ] **Step 5: 提交** `feat: migrate topology interaction to dual-pinion results`

---

## Task D2: topology.py 左路径 + 齿条升级为真实可点

**Files:**
- Modify: `src/epsloadpath/ui/topology.py`
- Test: `tests/ui/test_topology.py`（改）

- [ ] **Step 1: 写测试**：左侧 `input_pinion_shaft`/`input_rack_mesh`、`rack` 输出 `data-block`（非仅 `data-node`）；示意结构节点仍仅 `data-node`。

```python
# tests/ui/test_topology.py 追加
def test_left_path_and_rack_are_interactive():
    from epsloadpath.ui.topology import render_topology_html
    html = render_topology_html({})  # 或带 block_values
    assert 'data-block="input_pinion_mesh"' in html
    assert 'data-block="rack"' in html
```

- [ ] **Step 2-4:** 给左侧输入小齿轮啮合/轴、齿条卡片加 `block_id`（复用既有 `_render_card`/`_render_mesh` 的 `block_id` 参数，§topology.py:55-118）；跑通。

- [ ] **Step 5: 提交** `feat: make input pinion path and rack interactive in topology`

---

## Task D3: UI 冒烟 + 全量回归

- [ ] **Step 1:** 运行 `PYTHONPATH=src "$TEST_PY" -m pytest tests/ui/ tests/ -v`，修复所有因数据源迁移产生的回归（真相源单一、popup/drawer 映射、background close 边界）。
- [ ] **Step 2:** 冒烟 `PYTHONPATH=src "$TEST_PY" -m epsloadpath.ui.app`（若环境允许），确认页面渲染、左路径/齿条可点、popup/drawer 正确。
- [ ] **Step 3:** 写任务报告 `docs/reports/2026-07-03-coupling-body-component-library.md`（Summary/Scope/Architecture Decisions/Verification/Remaining Work）。
- [ ] **Step 4: 提交** `docs: dual-pinion component library task report`

**Phase D 检查点 / 全项目验收**：见 spec §12。`PYTHONPATH=src "$TEST_PY" -m pytest tests/ -v` 全绿。

---

## 附：执行顺序与回退

- 严格 A→B→C→D；每个 Phase 末尾检查点，`pytest` 全绿 + 用户验收后再进入下一 Phase。
- A/B/C 不触碰 UI，任何时刻可回退；D 单独隔离 UI 回归风险。
- 每个 Task 独立 commit；Task 内 TDD：先写测试→跑失败→最小实现→跑通→提交。
